#!/usr/bin/env bash
# 运行一次 SimAI analytical 仿真，所有输出写到 raw/<实验名>/<时间戳>/ 下。
#
# 用法：
#   scripts/run_analytical.sh <实验名> <workload 文件> [SimAI_analytical 的其他参数...]
# 示例：
#   scripts/run_analytical.sh gpt3_175b_tp8_nic50 workloads/gpt3_175b/tp8.txt \
#       -g 1024 -g_p_s 8 -n_p_s 8 -nv 360 -nic 50
#
# 生成的目录 raw/<实验名>/<YYYYmmdd-HHMMSS>/ 包含：
#   cmd.txt      实际执行的完整命令
#   meta.txt     主仓库和子模块的 commit hash、主机名、时间
#   stdout.log.gz 仿真器的 stdout/stderr（gzip 压缩）
#   results/<实验名>-EndToEnd.csv   SimAI 生成的逐层结果和汇总
#   workload.txt 本次使用的 workload 副本（保证可复现）
set -euo pipefail

if [[ $# -lt 2 ]]; then
    sed -n '2,12p' "$0"; exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$ROOT/third_party/SimAI/bin/SimAI_analytical"
EXP="$1"; shift
WORKLOAD="$(realpath "$1")"; shift

[[ -x "$(readlink -f "$BIN" 2>/dev/null || true)" ]] || { echo "SimAI_analytical not built; run scripts/build_simai.sh" >&2; exit 1; }
[[ -f "$WORKLOAD" ]] || { echo "workload not found: $WORKLOAD" >&2; exit 1; }

TS="$(date +%Y%m%d-%H%M%S)"
OUT="$ROOT/raw/$EXP/$TS"
mkdir -p "$OUT/results"
cp "$WORKLOAD" "$OUT/workload.txt"

{
    echo "experiment: $EXP"
    echo "timestamp:  $TS"
    echo "host:       $(hostname)"
    echo "repo:       $(git -C "$ROOT" rev-parse --verify -q HEAD || echo no-commit)$(git -C "$ROOT" diff --quiet HEAD -- . ':!raw' 2>/dev/null || echo ' (dirty)')"
    echo "SimAI:      $(git -C "$ROOT/third_party/SimAI" rev-parse HEAD)"
    echo "SimCCL:     $(git -C "$ROOT/third_party/SimAI/SimCCL" rev-parse HEAD 2>/dev/null || echo none)"
    echo "aicb:       $(git -C "$ROOT/third_party/aicb" rev-parse HEAD)"
    echo "workload:   ${WORKLOAD#$ROOT/}"
} > "$OUT/meta.txt"

# SimAI_analytical 有两处依赖当前目录：
#   1) 结果写到 ./results/<prefix>EndToEnd.csv
#   2) 读取带宽系数表 astra-sim-alibabacloud/inputs/ratio/{nic,nvlink,ata}_ratio.csv
# 因此在输出目录里运行，并临时符号链接 (2)，运行结束后删除。
CMD=("$BIN" -w "$WORKLOAD" -r "${EXP}-" "$@")
printf '%q ' "${CMD[@]}" > "$OUT/cmd.txt"; echo >> "$OUT/cmd.txt"

cd "$OUT"
ln -s "$ROOT/third_party/SimAI/astra-sim-alibabacloud" astra-sim-alibabacloud
trap 'rm -f "$OUT/astra-sim-alibabacloud"' EXIT
set +e
"${CMD[@]}" > stdout.log 2>&1
RC=$?
set -e
echo "exit_code:  $RC" >> meta.txt
# stdout 很冗长（示例约 2.6 MB），压缩后再保存；删除空的 simccl.log
gzip -9 stdout.log
[[ -s simccl.log ]] || rm -f simccl.log

if [[ $RC -ne 0 ]] || ! ls results/*EndToEnd.csv >/dev/null 2>&1; then
    echo "FAILED (rc=$RC): see ${OUT#$ROOT/}/stdout.log.gz" >&2
    exit 1
fi
echo "${OUT#$ROOT/}"
