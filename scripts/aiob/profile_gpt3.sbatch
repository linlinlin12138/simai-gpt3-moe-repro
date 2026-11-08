#!/usr/bin/env bash
# Batch job: AIOB-profile GPT-3 175B on one GPU and generate SimAI workloads.
# Prerequisite: scripts/aiob/cluster_setup.sh has finished.
#
# Submit from the repository root:
#   sbatch scripts/aiob/profile_gpt3.sbatch                 # RTX PRO 6000, TP 4 8 16 32
#   sbatch --gres=gpu:a6000:1 scripts/aiob/profile_gpt3.sbatch
#   sbatch scripts/aiob/profile_gpt3.sbatch 8               # only TP 8
# Log: aiob-<jobid>.log in the repository root.
#SBATCH --job-name=aiob-gpt3
#SBATCH --partition=compsci-gpu
#SBATCH --gres=gpu:rtx_pro_6000:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=32G
#SBATCH --time=01:00:00
#SBATCH --output=aiob-%j.log
set -euo pipefail

ROOT="${SLURM_SUBMIT_DIR:-$(pwd)}"
BASE="${AIOB_BASE:-/usr/project/xtmp/$USER/aiob}"
SIF="$BASE/pytorch_25.05.sif"
[[ -f "$SIF" ]] || { echo "missing $SIF — run scripts/aiob/cluster_setup.sh first" >&2; exit 1; }

echo "job $SLURM_JOB_ID on $(hostname), $(date -Iseconds)"
nvidia-smi

cd "$ROOT"
apptainer exec --nv --bind /usr/project/xtmp \
    --env PYTHONUSERBASE="$BASE/pyuser" \
    --env REPO_COMMIT="$(git rev-parse HEAD)" \
    --env AICB_COMMIT="$(git -C third_party/aicb rev-parse HEAD)" \
    --env APEX_COMMIT="$(cat "$BASE/apex_commit.txt" 2>/dev/null || echo unknown)" \
    --env AIOB_SIF="nvcr.io/nvidia/pytorch:25.05-py3" \
    "$SIF" bash scripts/aiob/profile_gpt3.sh "$@"

echo "finished $(date -Iseconds)"
