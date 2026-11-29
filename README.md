<div align="center">

# ✳ SkillVault

**Expertise should never retire.**

A multilingual, voice-assisted prototype for preserving practical knowledge and sharing it after contributor approval and safety review.

[![Prototype](https://img.shields.io/badge/status-prototype-d38652)](#known-limitations)
[![Start](https://img.shields.io/badge/start-Docker%20Compose-2496ed?logo=docker&logoColor=white)](#quick-start)
[![Frontend](https://img.shields.io/badge/frontend-React-149eca?logo=react&logoColor=white)](#tools-used)
[![Backend](https://img.shields.io/badge/backend-FastAPI-009688?logo=fastapi&logoColor=white)](#tools-used)
[![Storage](https://img.shields.io/badge/storage-SQLite-003b57?logo=sqlite&logoColor=white)](#architecture)
[![AI](https://img.shields.io/badge/AI-optional-5c745f)](#optional-ai-features)

[download](https://github.com/pareshvpk/Wspr-Flow/archive/refs/heads/main.zip) / [quick start](#quick-start) / [how it works](#how-it-works) / [evidence](#evidence-at-a-glance) / [tools](#tools-used) / [limitations](#known-limitations)

![Animated workflow: consent, capture, approve, review and learn](docs/workflow.gif)

</div>

## Quick start

### Option 1: Docker (recommended)

1. Install [Docker Desktop](https://www.docker.com/products/docker-desktop/) or Docker Engine with the Compose plugin, and start Docker.
2. [Download the ZIP](https://github.com/pareshvpk/Wspr-Flow/archive/refs/heads/main.zip), extract it, and open a terminal in the extracted folder. Or clone with Git:

   ```sh
   git clone https://github.com/pareshvpk/Wspr-Flow.git
   cd Wspr-Flow
   ```

3. Build and start the app:

   ```sh
   docker compose up --build
   ```

4. Open **[http://localhost:3000](http://localhost:3000)**. Stop it with `Ctrl+C`; run `docker compose down` to remove the containers. The named volume retains the database unless you explicitly remove the volume.

No `.env` file or API key is needed. The first build downloads images and packages, so it needs network access. Port 3000 must be free.

### Option 2: Run locally

Install Python 3.11 and Node.js (Node 20 is used in the Docker build). From the project root, in one terminal:

```sh
python -m pip install --require-hashes -r backend/requirements.lock
python -m uvicorn backend.main:app --reload
```

In a second terminal:

```sh
cd frontend
npm ci
npm run dev
```

Open the local URL printed by Vite, normally [http://localhost:5173](http://localhost:5173). On Windows, use `py` in place of `python` if needed. Dependency installation requires network access unless the packages are already cached.

## What SkillVault is

Practical experience often lives in conversations. SkillVault guides a contributor through a structured interview, stores their words, and makes eligible contributions searchable for learners. The default path uses React, FastAPI and SQLite; it needs no `.env` file, API key or paid AI service to start.

## How it works

```mermaid
flowchart LR
    A["🤝 Consent"] --> B["🎙️ Seven interview answers"]
    B --> C["📝 Contributor reviews and approves"]
    C --> D["🔒 Restricted contribution"]
    D --> E{"🛡️ Qualified safety review"}
    E -->|Approved| F["📚 Searchable library"]
    E -->|Restricted| D
    F --> G["🔍 Learner searches or asks"]
    G --> H["📖 Answer grounded in stored content"]
```

1. **Share:** A contributor gives consent and records answers using text or supported browser speech.
2. **Approve:** They review and explicitly approve the transcript. It remains restricted until a qualified reviewer assesses it.
3. **Learn:** Learners search approved, unrestricted records. Keyless answers quote stored contributions; they do not invent procedures or diagnoses.

Try searching for `sample` to see the clearly labelled demonstration record. For the complete contributor and reviewer steps, see the [demo workflow](docs/DEMO_WORKFLOW.md).

### Architecture

```mermaid
flowchart LR
    U["👤 Browser"] -->|"localhost:3000"| N["🌐 Nginx + React"]
    N -->|"/api/"| F["⚡ FastAPI"]
    F --> S[("🗃️ SQLite + FTS5")]
    F -. "Optional; separate consent" .-> G["✨ Gemini API"]
    U -. "Browser support varies" .-> V["🎙️ Speech APIs"]
```

## Tools used

| | Tool | Role |
|---|---|---|
| ⚛️ | React, TypeScript, Vite | Interface and local frontend development |
| ⚡ | Python, FastAPI, Uvicorn | API, validation and application logic |
| 🗃️ | SQLite and FTS5 | Persistent records and text search |
| 🌐 | Nginx | Serves the frontend and proxies `/api/` |
| 🎙️ | Browser Web Speech APIs | Optional speech recognition and read-aloud |
| 🐳 | Docker and Compose | Container builds and one-command startup |
| ✨ | Gemini API | Optional, consent-gated enhancements; keyless fallback |
| 🧪 | pytest, Node test runner, Playwright | Backend, voice and browser workflow checks |

## Features at a glance

| Capability | Prototype behavior |
|---|---|
| 🤝 Consent | Required before capture; publication needs separate contributor approval |
| 🛡️ Safety | New submissions remain restricted pending qualified review |
| 🔍 Search | Only approved, consented, unrestricted records appear |
| 🗣️ Languages | Core labels and consent text in English, Hindi and Tamil; some text remains English |
| 🔌 Offline operation | Core keyless workflow runs without an AI service after dependencies are installed |
| 🧠 Optional AI | Separately consented provider selection; falls back to keyless output |

## Evidence at a glance

The checks below describe the prototype, not production readiness. The detailed historical results and their boundaries are in the [test report](docs/TEST_REPORT.md).

| Claim | Evidence | Boundary |
|---|---|---|
| The keyless backend has automated coverage | `py -m pytest -q backend`: 25 passed on the local environment | Docker startup was not exercised in that run |
| The frontend builds | `npm run build --prefix frontend` passed locally | A build alone does not verify every browser interaction |
| Voice logic has automated coverage | `node --test frontend/voice.test.mjs` passed locally | Uses browser API substitutes, not a real microphone |
| A contributor-to-learner path has been exercised | The [test report](docs/TEST_REPORT.md) records a headless browser workflow | It does not validate actual microphone permissions or recognition |

## Share and learn

The contributor consents before the interview, answers seven prompts, reviews the transcript and explicitly approves it. The submission is stored but remains restricted. A qualified reviewer with authorized database access must inspect and review it before it can appear in public search; see [the demo workflow](docs/DEMO_WORKFLOW.md). The review CLI records a name and rationale but cannot establish that the operator is qualified. A clearly labelled sample observation is included; it is not a real expert contribution.

Public library and learner searches return only consented, contributor-approved and safety-reviewed records. Keyless answers quote stored content. Voice input and read-aloud use browser APIs where available; text entry remains available. Recognition may depend on an online browser service. Core labels and consent text are available in English, Hindi and Tamil; some interface text remains English.

## Optional AI features

Set `GEMINI_API_KEY` in the environment, or copy `.env.example` to `.env` and set it locally. Never commit a real key. A learner must separately consent to sending their question and up to 50 approved records in the selected language to the provider. A contributor may separately opt in to sharing interview text to select between predefined questions for the same field. Learner answers retain original record text. Invalid keys, timeouts or provider errors fall back to keyless output. Learner candidate selection is limited to the most recent 50 records in the selected language. The backend also includes an optional translation workflow requiring external-sharing consent, contributor approval and reviewer approval; it is not an automatic translation feature in the main interface.

## Security and reviewer access

Session tokens protect interview changes and approval. No reviewer account exists by default. A database administrator provisions each qualified reviewer locally using `python -m backend.review create-reviewer USERNAME`; the CLI prompts twice for a unique secret of at least 32 characters. Reviewer HTTP requests use `X-Review-User` and `X-Review-Token`, and decisions require a JSON `rationale`. Use HTTPS or localhost and protect the credential. The administrator can disable an account using `python -m backend.review disable-reviewer USERNAME`; prior audit records remain. The Docker Nginx configuration limits reviewer request rates, but direct backend access bypasses that limit. Database/container administrators can bypass the API, so protect those resources and restrict reviewer access. Do not deploy to an untrusted network or use sensitive personal information without additional controls. Direct corrections retain the previous text in revision history and require fresh approval and safety review. Existing pre-token sessions cannot be resumed. See [known limitations](docs/KNOWN_LIMITATIONS.md) and [architecture](docs/ARCHITECTURE.md).

## Known limitations

| Area | Current boundary |
|---|---|
| 🐳 Docker | Compose startup, Nginx proxying and volume persistence have not been verified in the current environment. |
| 🎙️ Voice | Browser support varies; recognition may use an online service. Real microphone and permission behavior have not been validated. |
| 🌐 Language | Some interface text and voice errors remain English; translation is not automatic in the main interface. |
| 🛡️ Review | The operator must select qualified reviewers and protect database access; the prototype does not verify reviewer qualifications. |
| 🔐 Deployment | Additional security controls are needed before use on an untrusted network or with sensitive personal information. |
| 📝 Corrections | Corrections require fresh contributor approval and safety review. Consent withdrawal is not implemented. |

See [known limitations](docs/KNOWN_LIMITATIONS.md) for details.

## Repository guide

| Location | Purpose |
|---|---|
| [`frontend/`](frontend/) | React interface, browser voice engine and frontend checks |
| [`backend/`](backend/) | FastAPI, SQLite, interview, review and optional AI code |
| [`tests/`](tests/) | Browser workflow check |
| [`docs/`](docs/) | Architecture, demo workflow, limitations, test report and pitch draft |
| [`docker-compose.yml`](docker-compose.yml) | Application services, port and persistent volume |

## Verification

Run `py -m pytest -q backend`, `node --test frontend/voice.test.mjs`, and `npm.cmd run build --prefix frontend` (or `npm run build --prefix frontend`). The optional browser workflow requires Python Playwright, Microsoft Edge, and free ports 8000/5173: `py tests/browser_workflow.py`. Docker verification: `docker compose up --build -d`, visit port 3000, request `http://localhost:3000/api/health`, restart the containers, and confirm the submitted data remains. See [test report](docs/TEST_REPORT.md) for what was actually run.
