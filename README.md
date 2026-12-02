# Dreamy AI — Global Trading Intelligence

Codex builds (`AGENTS.md`), Claude Code reviews (`CLAUDE.md`), Git connects them.

## Setup
```bash
cp .env.example .env            # fill in locally, never commit
pip install -e ".[dev]" && pytest -q
docker compose up -d            # TimescaleDB + Redis
npm i -g @openai/codex @anthropic-ai/claude-code
chmod +x scripts/review.sh
```
GitHub: add secret `ANTHROPIC_API_KEY`, protect `main` (require CI to pass).

## Loop
Codex codes on a branch → `scripts/review.sh` (Claude) → fix until `VERDICT: APPROVED` → PR → CI (tests + Claude) → merge. All reviews are kept in `reviews/`.
