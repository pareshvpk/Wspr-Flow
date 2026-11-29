# SkillVault project rules

- Keep the application runnable without `.env`, API keys, network access, or paid services.
- Frontend calls `/api`; Nginx proxies `/api/` to FastAPI.
- SQLite is authoritative. Never return drafts or safety-restricted records from learner search.
- Capture only after consent and publish only after explicit contributor approval.
- Never invent a diagnosis or procedure. Keyless output must quote or summarize stored, approved content.
- Keep ownership boundaries in `docs/IMPLEMENTATION_PLAN.md`; do not edit another owner's files without coordinating.
- Report what was run; do not claim unexecuted checks passed.
