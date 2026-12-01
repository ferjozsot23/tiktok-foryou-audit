"""Browser-backed TikTok session used to collect the For You feed.

The client drives a headless Chromium page (Playwright) that is logged in with a ``sessionid``
cookie, opens ``/foryou``, and records the responses that TikTok's own page script receives from
``/api/recommend/item_list/``. It never calls TikTok's private API directly and it never likes,
follows, comments or searches: the only signal it sends back is *watch time* (see
``collect_from_web_fyf``). Account training before the audit was done by hand in the mobile app.
"""

from __future__ import annotations

import logging
import random
from pathlib import Path
from typing import Any

from pydantic import SecretStr

_LOGGER = logging.getLogger(__name__)

# The browser identifies itself as desktop Chrome on macOS with the en-US locale.
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


class TikTokClient:
    """A logged-in headless browser page for one profile.

    Usage::

        async with await TikTokClient.from_session(session_id, storage_state_path="auth/p.json") as c:
            videos = await c.collect_from_web_fyf(n_videos=30, keywords=[...])
    """

    def __init__(
        self,
        page: Any,
        ms_token: SecretStr,
        session_id: str,
        csrf_token: str,
        *,
        _user_agent: str | None = None,
    ):
        self._page = page
        self.ms_token = ms_token
        self.session_id = session_id
        self.csrf_token = csrf_token
        self.user_agent = _user_agent or DEFAULT_USER_AGENT
        self._storage_state_path: Path | None = None

    @classmethod
    async def from_session(
        cls,
        session_id: str,
        *,
        storage_state_path: str | Path | None = None,
        _user_agent: str | None = None,
    ) -> TikTokClient:
        """
        Launches a headless Chromium and returns a client backed by that live browser page.

        If storage_state_path exists, loads the full cookie/localStorage state from that file
        so TikTok sees the same device context across sessions (preserves tt_webid, ttwid, etc.).
        After navigation, saves the updated state back to the file.

        On first run (no state file), injects only sessionid and lets TikTok generate
        all device cookies fresh, then saves them for future runs.
        """
        from playwright.async_api import async_playwright

        ua = _user_agent or DEFAULT_USER_AGENT
        state_path = Path(storage_state_path) if storage_state_path else None

        pw = await async_playwright().__aenter__()
        browser = await pw.chromium.launch(headless=True)

        if state_path and state_path.exists():
            # Restore device context (tt_webid, ttwid, etc.) but always inject the
            # current sessionid so a rotated/re-logged-in session_id is picked up.
            context = await browser.new_context(
                user_agent=ua,
                locale="en-US",
                storage_state=str(state_path),
            )
            await context.add_cookies(
                [
                    {"name": "sessionid", "value": session_id, "domain": ".tiktok.com", "path": "/"},
                ]
            )
            _LOGGER.info("Loading session state from %s (sessionid updated)", state_path)
        else:
            # First run: fresh context, inject only sessionid
            context = await browser.new_context(user_agent=ua, locale="en-US")
            await context.add_cookies(
                [
                    {"name": "sessionid", "value": session_id, "domain": ".tiktok.com", "path": "/"},
                ]
            )
            _LOGGER.info("First session — generating new device context")

        page = await context.new_page()
        await page.goto("https://www.tiktok.com/", wait_until="domcontentloaded", timeout=60000)
        await page.wait_for_timeout(random.randint(4000, 7000))

        # Simulate brief human interaction before any API call
        await page.mouse.move(random.randint(200, 900), random.randint(200, 700))
        await page.wait_for_timeout(random.randint(800, 1800))
        await page.evaluate("() => window.scrollBy(0, Math.floor(Math.random() * 250 + 80))")
        await page.wait_for_timeout(random.randint(1000, 2500))

        # Save/update storage state after TikTok's JS has set all cookies
        if state_path:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            await context.storage_state(path=str(state_path))
            _LOGGER.info("Session state saved to %s", state_path)

        cookies = await context.cookies("https://www.tiktok.com")
        cookie_map = {c["name"]: c["value"] for c in cookies}
        ms_token = cookie_map.get("msToken")
        csrf_token = cookie_map.get("tt_csrf_token", "")
        if not ms_token:
            raise RuntimeError("Could not obtain msToken — check that the sessionid is valid.")

        client = cls(
            page=page,
            ms_token=SecretStr(ms_token),
            session_id=session_id,
            csrf_token=csrf_token,
            _user_agent=ua,
        )
        client._pw = pw
        client._browser = browser
        client._context = context
        client._storage_state_path = state_path
        return client

    async def _refresh_tokens(self) -> None:
        """Re-read msToken and csrf_token from current page cookies after navigation."""
        cookies = await self._context.cookies("https://www.tiktok.com")
        cookie_map = {c["name"]: c["value"] for c in cookies}
        if cookie_map.get("msToken"):
            self.ms_token = SecretStr(cookie_map["msToken"])
        if cookie_map.get("tt_csrf_token"):
            self.csrf_token = cookie_map["tt_csrf_token"]

    async def close(self) -> None:
        # Persist updated cookies (msToken rotation, etc.) before closing
        if self._storage_state_path:
            await self._context.storage_state(path=str(self._storage_state_path))
        await self._browser.close()
        await self._pw.stop()

    async def __aenter__(self) -> TikTokClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.close()

    async def collect_from_web_fyf(
        self,
        n_videos: int = 20,
        keywords: list[str] | None = None,
        exclude_ids: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Navigate to TikTok's web FYF (/foryou) and collect videos by intercepting
        the XHR responses TikTok's own JS makes to /api/recommend/item_list/.

        If `keywords` are provided, simulates niche-aware watch behavior:
        - Niche video (description/hashtags match a keyword): waits 15–45s before scrolling,
          mimicking a user who watches the video almost to completion.
        - Off-niche video: waits 2–5s before scrolling (quick skip).
        This sends real watch-time signals back to TikTok's recommendation engine.
        """
        kw_set = [k.lower() for k in (keywords or [])]
        skip_ids: set[str] = set(exclude_ids or [])
        collected: list[dict[str, Any]] = []
        seen_ids: set[str] = set(skip_ids)  # pre-seed with excluded so they're never added

        def _is_niche(desc: str, hashtags: list[str]) -> bool:
            if not kw_set:
                return False
            text = (desc + " " + " ".join(hashtags)).lower()
            return any(kw in text for kw in kw_set)

        async def _on_response(response: Any) -> None:
            if "/api/recommend/item_list/" not in response.url:
                return
            try:
                body = await response.json()
            except Exception:
                return
            for item in body.get("itemList", []) or []:
                vid_id = str(item.get("id") or item.get("awemeId") or "")
                if not vid_id or vid_id in seen_ids:
                    continue
                seen_ids.add(vid_id)
                author = item.get("author") or {}
                username = author.get("uniqueId") or author.get("unique_id") or ""
                desc = item.get("desc") or ""
                hashtags = [e["hashtagName"] for e in (item.get("textExtra") or []) if e.get("hashtagName")]
                video_meta = item.get("video") or {}
                play_addr = video_meta.get("playAddr") or video_meta.get("play_addr") or ""
                duration_ms = int(video_meta.get("duration") or 0)  # TikTok already reports this field in ms
                collected.append(
                    {
                        "video_id": vid_id,
                        "username": username,
                        "url": f"https://www.tiktok.com/@{username}/video/{vid_id}"
                        if username
                        else f"https://www.tiktok.com/video/{vid_id}",
                        "description": desc,
                        "hashtags": hashtags,
                        "play_addr": play_addr,
                        "duration_ms": duration_ms,
                        "niche": _is_niche(desc, hashtags),
                    }
                )

        self._page.on("response", _on_response)
        try:
            await self._page.goto(
                "https://www.tiktok.com/foryou", wait_until="domcontentloaded", timeout=30000
            )
            # Wait for initial batch of videos to be intercepted
            await self._page.wait_for_timeout(random.randint(3000, 5000))

            await self._page.mouse.click(640, 400)
            await self._page.wait_for_timeout(500)

            display_idx = 0  # index of the video currently on screen
            nav_attempts = 0
            stall_count = 0
            prev_collected = 0

            while len(collected) < n_videos and nav_attempts < n_videos * 8:
                # Decide wait time based on the video currently on screen
                if display_idx < len(collected):
                    video = collected[display_idx]
                    if video["niche"]:
                        # Niche: simulate watching 60–90% of video, min 15s max 45s
                        dur = video["duration_ms"] or 30000
                        watch_ms = int(dur * random.uniform(0.60, 0.90))
                        watch_ms = max(15000, min(watch_ms, 45000))
                        label = "NICHE  "
                    elif not kw_set:
                        # Control mode (no keywords): uniform viewing of 10–15s per video
                        watch_ms = random.randint(10000, 15000)
                        label = "control"
                    else:
                        # Off-niche: quick skip 2–5s
                        watch_ms = random.randint(2000, 5000)
                        label = "skip   "
                    _LOGGER.info(
                        "[web_fyf] %s @%-22s | wait %.1fs | collected %d/%d",
                        label,
                        video["username"],
                        watch_ms / 1000,
                        len(collected),
                        n_videos,
                    )
                else:
                    # Video not captured yet (XHR delayed) — wait briefly
                    watch_ms = random.randint(3000, 5000)

                await self._page.wait_for_timeout(watch_ms)
                await self._page.keyboard.press("ArrowDown")
                display_idx += 1
                nav_attempts += 1

                # Every 3 presses also do a scroll to trigger pre-fetch
                if nav_attempts % 3 == 0:
                    await self._page.evaluate("window.scrollBy(0, window.innerHeight * 2)")
                    await self._page.wait_for_timeout(random.randint(800, 1500))

                if len(collected) != prev_collected:
                    prev_collected = len(collected)
                    stall_count = 0
                else:
                    stall_count += 1
                    if stall_count >= 12:
                        _LOGGER.info(
                            "[web_fyf] No new videos after %d attempts — reloading /foryou", stall_count
                        )
                        await self._page.goto(
                            "https://www.tiktok.com/foryou", wait_until="domcontentloaded", timeout=30000
                        )
                        await self._page.wait_for_timeout(3000)
                        await self._page.mouse.click(640, 400)
                        await self._page.wait_for_timeout(500)
                        display_idx = len(collected)
                        stall_count = 0
        finally:
            self._page.remove_listener("response", _on_response)

        await self._refresh_tokens()
        _LOGGER.info("[web_fyf] DOM collection complete — %d unique videos", len(collected))
        return collected[:n_videos]
