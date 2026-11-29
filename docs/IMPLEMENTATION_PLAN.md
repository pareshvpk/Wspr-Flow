# Implementation plan and ownership

## API contract

All requests use same-origin `/api`. `GET /health` reports health; `GET /config` reports keyless mode and whether a provider is configured (not whether the key is valid). `POST /contributors` creates an attribution; `POST /sessions` requires capture consent and returns a one-time session token. `POST /sessions/{id}/messages` and `/publish` require `X-Session-Token`; publication also requires `approved: true` and stores the record restricted. `GET /knowledge` supports `q`, `profession`, `category`, and `language`; detail and `POST /learner/query` return only contributor-approved, safety-reviewed records. Learner queries accept a separate `external_ai_consent` flag. Provider failure returns a keyless result and status.

Qualified operators with database access provision individual reviewer credentials using `python -m backend.review`; no reviewer exists by default. The HTTP review API requires the provisioned username and token. Review decisions are recorded separately from contributor approval. Protect credentials, transport, SQLite and container access; account provisioning does not verify individual qualifications.

## Work ownership

- Frontend: `frontend/**`, except voice engine.
- Voice: `frontend/src/voice.ts` and `frontend/voice.test.mjs`.
- Backend/database: `backend/**`, except interview and provider modules.
- Interview/retrieval: `backend/interview.py` and `backend/test_interview.py`.
- Provider: `backend/provider.py` and `backend/test_provider.py`.
- DevOps/security: root Docker/config files and `tests/**`.
- Orchestrator: `AGENTS.md`, `docs/**`, integration fixes and README.

Coordinate before editing another owner's files. Keep existing data and safety restrictions intact. Validate integration, then record actual test results and any unavailable checks.
