# Architecture

React/Vite sends same-origin `/api` requests; Nginx proxies them to FastAPI. SQLite on a persistent volume stores contributors, sessions, messages, knowledge, structured metadata and safety decisions. FTS5 search and details filter for contributor-approved, consented and unrestricted entries. A labelled sample observation is seeded on first start.

An interview requires capture consent and receives a random session token; only its hash is stored. The contributor must separately approve publication. Submitted entries remain restricted until a qualified operator with database access records a safety decision through the local review CLI. The CLI records identity and rationale but cannot verify qualifications; the deployment operator must control database and container access.

The default interview and retrieval are deterministic. Optional Gemini use requires a key and separate explicit consent: a learner can permit selection from up to 50 approved entries in the selected language, and a contributor can separately permit interview text to be sent for choosing between predefined questions for the same field. Learner answers retain original source text. Missing keys or provider errors fall back to keyless output. No semantic recall or translation is guaranteed.
