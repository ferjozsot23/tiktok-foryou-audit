# Frozen prompts

`v4_prompt.py` and `v4_structured_prompt.py` are the prompts that scored every video in the study. **Do not edit them**: `tests/test_prompts.py` checks the SHA-256 of `SYSTEM_PROMPT`
and `results/frozen_manifest.json` records the file hashes. They are written in Spanish on purpose (the videos are Spanish).
The only change since the data were collected is the `import` line of `v4_structured_prompt.py` (it now points to the packaged module); the prompt text is identical.
The module docstrings still show the original development paths.
