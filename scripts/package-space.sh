#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
(cd web && npm run build)
mkdir -p artifacts/space
cp -R web/dist/. artifacts/space/
cp scripts/space-readme.md artifacts/space/README.md
printf 'Reviewable deployment bundle: artifacts/space\n'
