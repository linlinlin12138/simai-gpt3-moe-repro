#!/usr/bin/env bash
# Build SimAI in analytical mode.
# Upstream scripts/build.sh returns 0 even when the build fails and leaves a
# dangling bin/SimAI_analytical symlink, so we verify the binary afterwards.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIMAI="$ROOT/third_party/SimAI"
BIN="$SIMAI/bin/SimAI_analytical"

cd "$ROOT"
git submodule update --init third_party/SimAI third_party/aicb
# Analytical mode needs only the SimCCL nested submodule (Sys.hh includes SimCCL/mock/*).
# ns-3-alibabacloud, SimAI-CLEM and SimAI's internal aicb are not needed.
git -C "$SIMAI" submodule update --init SimCCL

cd "$SIMAI"
./scripts/build.sh -c analytical

if [[ ! -x "$(readlink -f "$BIN" 2>/dev/null || true)" ]]; then
    echo "ERROR: build finished but $BIN is missing or dangling — see compiler output above." >&2
    exit 1
fi
echo "OK: $(readlink -f "$BIN")"
