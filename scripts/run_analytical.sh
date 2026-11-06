#!/usr/bin/env bash
# Run one SimAI analytical simulation; all output goes to raw/<experiment>/<timestamp>/.
#
# Usage:
#   scripts/run_analytical.sh <experiment> <workload file> [extra SimAI_analytical args...]
# Example:
#   scripts/run_analytical.sh gpt3_175b_tp8_nic50 workloads/gpt3_175b/tp8.txt \
#       -g 1024 -g_p_s 8 -n_p_s 8 -nv 360 -nic 50
#
# The output directory raw/<experiment>/<YYYYmmdd-HHMMSS>/ contains:
#   cmd.txt                            exact command that was run
#   meta.txt                           commit hashes of repo + submodules, host, time, exit code
#   stdout.log.gz                      simulator stdout/stderr (gzip-compressed)
#   results/<experiment>-EndToEnd.csv  SimAI per-layer results and summary
#   workload.txt                       copy of the workload used (for reproducibility)
set -euo pipefail

if [[ $# -lt 2 ]]; then
    sed -n '2,15p' "$0"; exit 1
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

# SimAI_analytical depends on the working directory in two ways:
#   1) it writes results to ./results/<prefix>EndToEnd.csv
#   2) it reads bandwidth ratio tables from astra-sim-alibabacloud/inputs/ratio/{nic,nvlink,ata}_ratio.csv
# So we run inside the output directory with a temporary symlink for (2), removed afterwards.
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
# stdout is verbose (~2.6 MB for the example), so compress it; drop an empty simccl.log
gzip -9 stdout.log
[[ -s simccl.log ]] || rm -f simccl.log

if [[ $RC -ne 0 ]] || ! ls results/*EndToEnd.csv >/dev/null 2>&1; then
    echo "FAILED (rc=$RC): see ${OUT#$ROOT/}/stdout.log.gz" >&2
    exit 1
fi
echo "${OUT#$ROOT/}"
