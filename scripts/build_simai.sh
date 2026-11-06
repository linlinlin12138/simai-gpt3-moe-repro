#!/usr/bin/env bash
# 编译 SimAI analytical 模式。
# 上游 scripts/build.sh 在编译失败时仍返回 0，并留下一个悬空的
# bin/SimAI_analytical 符号链接，所以这里会再检查一次二进制是否真的存在。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SIMAI="$ROOT/third_party/SimAI"
BIN="$SIMAI/bin/SimAI_analytical"

cd "$ROOT"
git submodule update --init third_party/SimAI third_party/aicb
# analytical 模式只需要 SimCCL 这一个嵌套子模块（Sys.hh 会 include SimCCL/mock/*）。
# ns-3-alibabacloud / SimAI-CLEM / SimAI 内部的 aicb 都不需要。
git -C "$SIMAI" submodule update --init SimCCL

cd "$SIMAI"
./scripts/build.sh -c analytical

if [[ ! -x "$(readlink -f "$BIN" 2>/dev/null || true)" ]]; then
    echo "ERROR: build finished but $BIN is missing or dangling — see compiler output above." >&2
    exit 1
fi
echo "OK: $(readlink -f "$BIN")"
