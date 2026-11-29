# Demonstration

1. Start the app as described in the README. Search the library for `sample` to see the labelled sample observation.
2. Choose Share knowledge, provide a pseudonym and experience, then explicitly consent. Answer the seven prompts using text or supported browser speech. Review the transcript and explicitly approve it. Note the reference ID; the submission stays restricted.
3. An authorized administrator provisions a qualified reviewer with `docker compose exec api python -m backend.review create-reviewer USERNAME`, entering a unique secret when prompted. The reviewer inspects the record with `docker compose exec api python -m backend.review show ID --reviewer USERNAME`. After an actual safety assessment, the reviewer may run `docker compose exec api python -m backend.review approve ID --reviewer USERNAME --rationale "Reason"`. The CLI prompts for the reviewer secret. A reviewer can re-restrict it with `restrict` and the same arguments. Never represent a demo decision as a real qualified review.
4. Search for distinctive words from the reviewed contribution or ask a question in Learner Mode. Only contributor-approved and safety-reviewed entries appear. The local Python equivalent uses `py -m backend.review` and the same `SKILLVAULT_DB` environment value as the server.

## Recording outline (under three minutes)

Use fictional, low-risk sample content and explain that any review shown is a demonstration, not a qualified safety assessment. Prepare the reviewer account before recording and do not show its secret.

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | Home screen | “SkillVault helps preserve practical experience and make reviewed contributions easier to find.” |
| 0:20–1:10 | Share knowledge, consent and interview | “A contributor chooses to participate and shares their experience using text or supported browser voice.” Show a few answers; edit or speed up the recording to stay under three minutes. |
| 1:10–1:35 | Transcript and approval | “The contributor reviews and approves the transcript. It is still restricted until a safety review.” Show the confirmation and reference ID. |
| 1:35–2:00 | Library before review, then the reviewer workflow | Search for the contribution and show it is absent. Show a clearly labelled demonstration review, using the CLI steps above and a test account. Do not claim it is an actual qualified assessment. |
| 2:00–2:30 | Library and learner mode | Search for the reviewed sample and ask a question. Show the source text in the answer. |
| 2:30–2:50 | Home or library | “The core app runs without an AI key. Optional AI and browser voice depend on external services or browser support.” |

Export the recording at three minutes or less and upload it as public or unlisted. Watch the final video once to verify that the interface, text and any narration are readable and accurate.
