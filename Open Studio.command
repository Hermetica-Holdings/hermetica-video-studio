#!/bin/sh
set -eu
cd "$(dirname "$0")"
if command -v uv >/dev/null 2>&1; then
  exec uv run --frozen hermetica-video studio
fi
for candidate in "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv; do
  if [ -x "$candidate" ]; then
    exec "$candidate" run --frozen hermetica-video studio
  fi
done
echo "Install uv from https://docs.astral.sh/uv/getting-started/installation/ and open this launcher again."
exit 1
