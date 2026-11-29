#!/usr/bin/env bash
# Builds out/OBS-Buttons.zip. Runs the JavaScript tools inside a temporary
# container, so nothing needs to be installed on this computer.
set -euo pipefail
cd "$(dirname "$0")"

podman run --rm -v "$PWD":/plugin:Z -w /plugin docker.io/library/node:22 bash -c \
  "npm install -g pnpm@9 >/dev/null && pnpm install --frozen-lockfile && pnpm exec tsc --noEmit && pnpm run build"

rm -rf out
mkdir -p "out/OBS Buttons/dist"
cp main.py plugin.json package.json LICENSE "out/OBS Buttons/"
cp dist/index.js "out/OBS Buttons/dist/"
(cd out && zip -qr OBS-Buttons.zip "OBS Buttons")
echo "Done: $PWD/out/OBS-Buttons.zip"
