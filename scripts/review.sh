#!/usr/bin/env bash
# Claude reviews the current branch vs BASE. Exit 0 = approved, 1 = rejected.
set -euo pipefail
BASE="${1:-main}"
mkdir -p reviews
OUT="reviews/$(date +%Y%m%d-%H%M%S)-$(git rev-parse --short HEAD).md"
DIFF="$(git diff "$BASE"...HEAD -- . ':!reviews')"
[ -z "$DIFF" ] && { echo "No changes vs $BASE"; exit 0; }
printf '%s' "$DIFF" | claude -p "Review this diff following CLAUDE.md. Test output: $(pytest -q 2>&1 | tail -3)" > "$OUT"
cat "$OUT"
tail -1 "$OUT" | grep -q "VERDICT: APPROVED"
