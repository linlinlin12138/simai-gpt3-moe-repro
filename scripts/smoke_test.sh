#!/usr/bin/env bash
# 用 SimAI 自带的示例 workload 检查环境是否可用（命令与上游 README 一致）。
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT=$("$ROOT/scripts/run_analytical.sh" smoke_test \
    "$ROOT/third_party/SimAI/example/workload_analytical.txt" \
    -g 9216 -nv 360 -nic 48.5 -n_p_s 8 -g_p_s 8)
echo "results in $OUT"
sed -n '1,2p' "$ROOT/$OUT"/results/*EndToEnd.csv
