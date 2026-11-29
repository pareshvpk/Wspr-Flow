# SkillVault

**Expertise Should Never Retire.** SkillVault is a multilingual, voice-assisted prototype for preserving and sharing practical knowledge. Its keyless path uses React, FastAPI and SQLite. No `.env` file, API key, or paid service is required to start the application.

## Start with Docker

Install Docker and Compose, then run `docker compose up --build` and open http://localhost:3000. Nginx forwards `/api/` to FastAPI. SQLite is stored in the `skillvault-data` volume; removing that volume deletes its records. The initial build needs access to package registries.

For local development, use Python 3.11 and Node: run `py -m pip install --require-hashes -r backend/requirements.lock`, then `py -m uvicorn backend.main:app --reload` from the repository root. In `frontend`, run `npm ci` and `npm run dev`; Vite proxies `/api` to the backend. On non-Windows systems replace `py` with `python3`.

## Share and learn

The contributor consents before the interview, answers seven prompts, reviews the transcript and explicitly approves it. The submission is stored but remains restricted. A qualified reviewer with authorized database access must inspect and review it before it can appear in public search; see [the demo workflow](docs/DEMO_WORKFLOW.md). The review CLI records a name and rationale but cannot establish that the operator is qualified. A clearly labelled sample observation is included; it is not a real expert contribution.

Public library and learner searches return only consented, contributor-approved and safety-reviewed records. Keyless answers quote stored content. Voice input and read-aloud use browser APIs where available; text entry remains available. Recognition may depend on an online browser service. Core labels and consent text are available in English, Hindi and Tamil; some interface text remains English.

## Optional enhanced retrieval

Set `GEMINI_API_KEY` in the environment, or copy `.env.example` to `.env` and set it locally. Never commit a real key. A learner must separately consent to sending their question and up to 50 approved records in the selected language to the provider. A contributor may separately opt in to sharing interview text to select between predefined questions for the same field. Learner answers retain original record text. Invalid keys, timeouts or provider errors fall back to keyless output. This integration does not translate or generate arbitrary interview questions; learner candidate selection is limited to the most recent 50 records in the selected language.

## Security and limitations

Session tokens protect interview changes and approval. No reviewer account exists by default. A database administrator provisions each qualified reviewer locally using `python -m backend.review create-reviewer USERNAME`; the CLI prompts twice for a unique secret of at least 32 characters. Reviewer HTTP requests use `X-Review-User` and `X-Review-Token`, and decisions require a JSON `rationale`. Use HTTPS or localhost and protect the credential. The administrator can disable an account using `python -m backend.review disable-reviewer USERNAME`; prior audit records remain. The Docker Nginx configuration limits reviewer request rates, but direct backend access bypasses that limit. Database/container administrators can bypass the API, so protect those resources and restrict reviewer access. Do not deploy to an untrusted network or use sensitive personal information without additional controls. Direct corrections retain the previous text in revision history and require fresh approval and safety review. Existing pre-token sessions cannot be resumed. See [known limitations](docs/KNOWN_LIMITATIONS.md) and [architecture](docs/ARCHITECTURE.md).

## Verification

Run `py -m pytest -q backend`, `node --test frontend/voice.test.mjs`, and `npm.cmd run build --prefix frontend` (or `npm run build --prefix frontend`). The optional browser workflow requires Python Playwright, Microsoft Edge, and free ports 8000/5173: `py tests/browser_workflow.py`. Docker verification: `docker compose up --build -d`, visit port 3000, request `http://localhost:3000/api/health`, restart the containers, and confirm the submitted data remains. See [test report](docs/TEST_REPORT.md) for what was actually run.
