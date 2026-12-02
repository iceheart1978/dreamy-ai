# Dreamy AI — Codex (Lead Developer)

You write all code. Claude Code reviews it independently. Loop for every change:

1. Work on a branch `feat/<phase>-<topic>`, never on `main`.
2. Write tests first (`tests/`), then code (`src/dreamy/`). Run `pytest -q`.
3. Run `scripts/review.sh` — Claude reviews the diff against `main` and writes `reviews/<time>-<sha>.md`.
4. `VERDICT: REJECTED` → fix every BLOCKER/MAJOR item, commit, go back to step 3 (max 3 rounds, then ask the owner).
5. `VERDICT: APPROVED` → commit the review file, push, open a PR. CI re-runs tests + Claude review before merge.

Rules: no real money; never commit or print API keys (`.env` only); no change to a live strategy without backtest + approval; every change goes through Git.
Current phase: see `docs/ROADMAP.md`.
