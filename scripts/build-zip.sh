#!/usr/bin/env bash
# Build dist/support-voice.zip: the skill folder alone, ready to upload to
# claude.ai (Settings, Capabilities, Skills) or to the Skills API.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SKILL="$ROOT/skills/support-voice"
OUT="$ROOT/dist/support-voice.zip"

if [ ! -f "$SKILL/SKILL.md" ]; then
  echo "error: $SKILL/SKILL.md not found" >&2
  exit 1
fi
CHARS="$(wc -c < "$SKILL/SKILL.md" | tr -d ' ')"
if [ "$CHARS" -gt 20000 ]; then
  echo "error: SKILL.md is $CHARS characters (limit 20000)" >&2
  exit 1
fi

mkdir -p "$ROOT/dist"
rm -f "$OUT"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
mkdir "$STAGE/support-voice"
cp -R "$SKILL/." "$STAGE/support-voice/"
cp "$ROOT/LICENSE" "$STAGE/support-voice/LICENSE"
find "$STAGE" -name "__pycache__" -type d -prune -exec rm -rf {} +
find "$STAGE" -name ".DS_Store" -delete
( cd "$STAGE" && zip -qr "$OUT" support-voice )
echo "Wrote $OUT ($(wc -c < "$OUT" | tr -d ' ') bytes, SKILL.md $CHARS characters)"
