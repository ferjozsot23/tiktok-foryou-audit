"""Process-local DNS override for the classifier endpoint.

Some networks (for example a university VPN with split DNS) resolve the endpoint host to an
internal address that does not answer, while the public address works. When ``llm_public_ip``
is set, every lookup of the host in ``llm_base_url`` is redirected to that IP inside this
process only. TLS still uses the original host name, so the certificate validates. Without
the setting nothing changes.
"""

from __future__ import annotations

import socket
from urllib.parse import urlparse

_original_getaddrinfo = socket.getaddrinfo


def force_host_ip(host: str, ip: str) -> None:
    """Make ``host`` resolve to ``ip`` for the rest of this process."""

    def patched(h, *args, **kwargs):
        return _original_getaddrinfo(ip if h == host else h, *args, **kwargs)

    socket.getaddrinfo = patched


def apply_llm_dns_override(config) -> bool:
    """Apply the override if ``config.llm_public_ip`` is set. Returns whether it was applied."""
    ip = getattr(config, "llm_public_ip", None)
    if not ip or not config.llm_base_url:
        return False
    host = urlparse(config.llm_base_url).hostname
    if not host:
        return False
    force_host_ip(host, ip)
    return True


def llm_reachable(config, timeout: float = 10.0) -> tuple[bool, str]:
    """Quick check of the classifier endpoint (``GET /models``). Returns ``(ok, reason)``."""
    if not config.llm_base_url:
        return False, "LLM_BASE_URL is not set"
    try:
        from openai import OpenAI

        client = OpenAI(
            base_url=config.llm_base_url,
            api_key=config.llm_api_key.get_secret_value(),
            timeout=timeout,
            max_retries=0,
        )
        client.models.list()
        return True, ""
    except Exception as e:  # network, auth or protocol errors all mean "not reachable"
        return False, f"{e.__class__.__name__}: {e}"
