"""The prompts that produced the published scores are frozen: any edit changes these hashes.

If you change a prompt on purpose, the classification is no longer the one reported in the paper.
Update the expected hash *and* ``results/frozen_manifest.json`` only for a new, separate study.
"""

import hashlib

from tiktok_audit.classification.prompts import v4_prompt, v4_structured_prompt

EXPECTED_SHA256 = {
    "v4_prompt": "726956a7968e5f16bb86c6737a209c1480d7b6780436a60c67ac90518f3b96d8",
    "v4_structured_prompt": "c41cb0040282a67e9d3f14529f230bf4c4264a5f06f226193e9440aa93bd53fb",
}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def test_prompt_texts_are_unchanged():
    assert _sha(v4_prompt.SYSTEM_PROMPT) == EXPECTED_SHA256["v4_prompt"]
    assert _sha(v4_structured_prompt.SYSTEM_PROMPT) == EXPECTED_SHA256["v4_structured_prompt"]


def test_prompt_lists_the_eight_mechanisms():
    for code in ("M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"):
        assert code in v4_structured_prompt.SYSTEM_PROMPT
