# Test report

- `py -m pytest -q backend`: 25 passed on 2026-11-30, with three deprecation warnings, including correction, reviewer credentials, Indic search and consent-gated provider checks.
- `node --test frontend/voice.test.mjs`: one voice-engine test file passed on 2026-11-30; this uses controlled browser API substitutes, not a microphone.
- `npm.cmd run build --prefix frontend`: passed on 2026-11-30.
- `py tests/browser_workflow.py`: passed on 2026-11-30 in headless Microsoft Edge with a temporary SQLite database, no Gemini key, and local API/Vite servers. It checks consent, seven answers, approval, restricted visibility, an isolated review, restart, search and learner retrieval. It also checks keyboard traversal, focus styles with emulated forced colors, and overflow at a 200% equivalent viewport width on seven views. It does not exercise real microphone capture.
- `py frontend/voice-ui.test.py`: passed on 2026-11-30 using simulated browser speech APIs.
- A hash-checked Python dependency lock was generated. Windows `pip install --dry-run --ignore-installed --require-hashes -r backend/requirements.lock` resolved successfully; Linux x86-64 Python 3.11 wheels were also downloaded with hash verification. The Docker installation remains unverified.
- `npm.cmd audit --audit-level=high --prefix frontend`: no known vulnerabilities on 2026-11-30.

Docker and WSL were not installed. Compose startup, Nginx proxying, reviewer rate limiting and Docker volume persistence were not run. A dummy invalid Gemini key returned fallback; a valid key was unavailable. Real microphone permission and recognition were not run. An Edge axe-core WCAG-tag scan reported no violations on seven tested views; this is not a full accessibility audit. Screen reader, full keyboard, actual 200% zoom and forced-colors checks remain unrun.
