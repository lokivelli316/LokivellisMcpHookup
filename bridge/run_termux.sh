#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export FORGE_ORIGIN="${FORGE_ORIGIN:-http://127.0.0.1:8796}"

if [[ -z "${FORGE_TOKEN_FILE:-}" ]]; then
  candidate="$(find "$HOME" -maxdepth 5 -type f -path '*/termux_forge_control_plane/data/control_token' -print -quit 2>/dev/null || true)"
  if [[ -n "$candidate" ]]; then
    export FORGE_TOKEN_FILE="$candidate"
    printf '[lvx] Forge token file detected: %s\n' "$FORGE_TOKEN_FILE"
  else
    printf '[lvx] Forge mutation token not detected. Read-only Forge lane will remain available if Forge is running.\n'
  fi
fi

if command -v curl >/dev/null 2>&1 && curl -fsS "${FORGE_ORIGIN}/api/status" >/dev/null 2>&1; then
  printf '[lvx] Forge reachable at %s\n' "$FORGE_ORIGIN"
else
  printf '[lvx] Forge not reachable at %s. Bridge will expose Forge as HOLD until it is started.\n' "$FORGE_ORIGIN"
fi

if [[ -n "${SUPABASE_URL:-}" && -n "${SUPABASE_PUBLISHABLE_KEY:-}" && -n "${SUPABASE_ACCESS_TOKEN:-}" ]]; then
  printf '[lvx] Supabase seat lane credentials are configured in this shell.\n'
else
  printf '[lvx] Supabase seat lane HOLD: authenticated seat credentials are not fully configured.\n'
fi

exec python3 bridge/server.py --bind 127.0.0.1 --port "${LVX_PLAYGROUND_PORT:-8765}"
