#!/usr/bin/env bash
# Build SimAI in analytical mode.
#
# We do not use SimAI's own scripts/build.sh, because on a normal (non-root)
# machine it fails or misreports:
#   - it returns 0 even when the build fails and leaves a dangling
#     bin/SimAI_analytical symlink;
#   - its middle layer (astra-sim-alibabacloud/build.sh) runs
#     `mkdir -p /etc/astra-sim/...` (needs root) and `cd ""`, which exits on
#     recent bash versions.
# Instead we call the innermost analytical build script directly and create the
# bin/ link ourselves, which is all the upstream chain does for this mode.
#
# GCC 15 enables libstdc++ assertions (_GLIBCXX_ASSERTIONS) in unoptimised
# builds, and SimAI's Debug build then aborts at exit on an out-of-range
# vector access. -D_GLIBCXX_NO_ASSERTIONS restores the behaviour of older
# compilers; it has no effect on GCC <= 14. Tested: g++ 13.3 (results
# byte-identical to the committed runs); the same steps run by hand with
# g++ 15.2 as a non-root user on the Duke CS cluster.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIMAI="$ROOT/third_party/SimAI"
ANA="$SIMAI/astra-sim-alibabacloud/build/simai_analytical"
BIN="$SIMAI/bin/SimAI_analytical"

cd "$ROOT"
git submodule update --init third_party/SimAI third_party/aicb
# Analytical mode needs only the SimCCL nested submodule (Sys.hh includes SimCCL/mock/*).
# ns-3-alibabacloud, SimAI-CLEM and SimAI's internal aicb are not needed.
git -C "$SIMAI" submodule update --init SimCCL

export CXXFLAGS="${CXXFLAGS:-} -D_GLIBCXX_NO_ASSERTIONS"
cd "$ANA"
bash ./build.sh -lr          # clean previous build (and its CMake cache)
bash ./build.sh -c

mkdir -p "$SIMAI/bin" "$SIMAI/results"
ln -sfn "$ANA/build/simai_analytical/SimAI_analytical" "$BIN"

if [[ ! -x "$(readlink -f "$BIN" 2>/dev/null || true)" ]]; then
    echo "ERROR: build finished but $BIN is missing or dangling — see compiler output above." >&2
    exit 1
fi
echo "OK: $(readlink -f "$BIN")"
