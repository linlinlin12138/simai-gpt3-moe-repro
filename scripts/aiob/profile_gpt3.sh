#!/usr/bin/env bash
# Profile GPT-3 175B computation times with AICB's AIOB on the local GPU and
# generate SimAI workloads, one per TP size. Run on the GPU machine from the
# repository root, inside the environment described in scripts/aiob/README.md.
#
# Usage:  scripts/aiob/profile_gpt3.sh [TP ...]        (default: 4 8 16 32)
#
# Fixed settings (paper Table / Section 5): GPT-3 175B, 1024 GPUs, PP 8,
# global batch 1536, micro batch 1, seq 2048, bf16, no flash-attn.
# Output: workloads/gpt3_175b/aiob_<gpu>/tp<N>/{workload.txt,aiob_comp.txt,gen.md}
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
AICB="$ROOT/third_party/aicb"
if [[ $# -gt 0 ]]; then TPS=("$@"); else TPS=(4 8 16 32); fi

WORLD=1024; PP=8; GBS=1536; MBS=1; SEQ=2048; EPOCHS=10

python "$ROOT/scripts/aiob/check_env.py"

# The NGC container has no git, so the sbatch wrapper passes these in.
REPO_COMMIT="${REPO_COMMIT:-$(git -C "$ROOT" rev-parse HEAD 2>/dev/null || echo unknown)}"
AICB_COMMIT="${AICB_COMMIT:-$(git -C "$AICB" rev-parse HEAD 2>/dev/null || echo unknown)}"

GPU_NAME="$(nvidia-smi --query-gpu=name --format=csv,noheader -i 0)"
GPU_SLUG="$(echo "$GPU_NAME" | tr '[:upper:]' '[:lower:]' | sed -E 's/nvidia//; s/[^a-z0-9]+/_/g; s/^_+|_+$//g')"
OUTBASE="$ROOT/workloads/gpt3_175b/aiob_${GPU_SLUG}"
echo "GPU: $GPU_NAME -> $OUTBASE"

for TP in "${TPS[@]}"; do
    OUT="$OUTBASE/tp${TP}"
    mkdir -p "$OUT"
    # Call the generator directly: AICB's scripts/megatron_workload_with_aiob.sh
    # hard-codes tensor_model_parallel_size=8 for "-m 175" AFTER parsing the
    # command line, silently ignoring --tensor_model_parallel_size.
    # Model shape = the script's "175" case (gpt_175B: 96 layers, hidden 12288, 96 heads).
    ARGS=(--frame=Megatron --model_name=gpt_175B --num_layers=96 --hidden_size=12288
          --num_attention_heads=96 --world_size=$WORLD --tensor_model_parallel_size=$TP
          --pipeline_model_parallel=$PP --global_batch=$GBS --micro_batch=$MBS
          --seq_length=$SEQ --max_position_embeddings=$SEQ --vocab_size=50257
          --epoch_num=$EPOCHS --use-distributed-optimizer --aiob_enable)
    echo "=== TP=$TP ==="
    rm -rf "$AICB/results/aiob_outputs" "$AICB/results/workload"
    ( cd "$AICB" && python -m workload_generator.SimAI_training_workload_generator "${ARGS[@]}" ) 2>&1 | tee "$OUT/generate.log"

    shopt -s nullglob
    COMP=("$AICB"/results/aiob_outputs/*.txt); WL=("$AICB"/results/workload/*.txt)
    shopt -u nullglob
    if [[ ${#COMP[@]} -ne 1 || ${#WL[@]} -ne 1 ]]; then
        echo "ERROR: expected exactly one AIOB output and one workload for TP=$TP (got ${#COMP[@]} / ${#WL[@]}); see $OUT/generate.log" >&2
        exit 1
    fi
    cp "${COMP[0]}" "$OUT/aiob_comp.txt"
    if ! head -1 "${WL[0]}" | grep -q "model_parallel_NPU_group: $TP "; then
        echo "ERROR: generated workload header does not say TP=$TP: $(head -1 "${WL[0]}")" >&2
        exit 1
    fi
    cp "${WL[0]}" "$OUT/workload.txt"
    {
        echo "# GPT-3 175B, TP=$TP — AIOB-profiled workload"
        echo
        echo "- Date: $(date -Iseconds)"
        echo "- Host: $(hostname)"
        echo "- GPU: $GPU_NAME"
        echo '- nvidia-smi:'
        echo '```'; nvidia-smi --query-gpu=name,driver_version,memory.total,clocks.max.sm,power.limit --format=csv; echo '```'
        echo "- Python/torch: $(python -c 'import sys,torch;print(sys.version.split()[0], torch.__version__, "CUDA", torch.version.cuda)')"
        echo "- Repo commit: $REPO_COMMIT"
        echo "- AICB commit: $AICB_COMMIT"
        echo "- apex: ${APEX_COMMIT:-unknown}"
        echo "- Container: ${AIOB_SIF:-unknown}"
        echo "- Command (from third_party/aicb/):"
        echo '```bash'; echo "python -m workload_generator.SimAI_training_workload_generator ${ARGS[*]}"; echo '```'
        echo "- Files: aiob_comp.txt (AIOB per-kernel times, from results/aiob_outputs/),"
        echo "  workload.txt (SimAI workload, from results/workload/), generate.log"
    } > "$OUT/gen.md"
done
rm -rf "$AICB/results/aiob_outputs" "$AICB/results/workload"
echo "Done. Commit and push: git add workloads/gpt3_175b/aiob_${GPU_SLUG}"
