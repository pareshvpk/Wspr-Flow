# Test report

- `py -m pytest -q backend`: 19 passed, with deprecation warnings, including correction, reviewer credentials, Indic search and consent-gated provider checks.
- `node --test frontend/voice.test.mjs`: one voice-engine test file passed; this uses controlled browser API substitutes, not a microphone.
- `npm.cmd run build --prefix frontend`: passed.
- `py tests/browser_workflow.py`: passed in headless Microsoft Edge with a temporary SQLite database, no Gemini key, and local API/Vite servers. It checks consent, seven answers, approval, restricted visibility, an isolated review, restart, search and learner retrieval. It does not exercise real microphone capture.
- A hash-checked Python dependency lock was generated. Windows `pip install --dry-run --ignore-installed --require-hashes -r backend/requirements.lock` resolved successfully; Linux x86-64 Python 3.11 wheels were also downloaded with hash verification. The Docker installation remains unverified.
- `npm audit --audit-level=high`: no known vulnerabilities after the Vite update.

Docker and WSL were not installed. Compose startup, Nginx proxying, reviewer rate limiting and Docker volume persistence were not run. A dummy invalid Gemini key returned fallback; a valid key was unavailable. Real microphone permission and recognition were not run. An Edge axe-core WCAG-tag scan reported no violations on seven tested views; this is not a full accessibility audit. Screen reader, full keyboard, actual 200% zoom and forced-colors checks remain unrun.
