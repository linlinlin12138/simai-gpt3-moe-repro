#!/usr/bin/env bash
# One-time setup on the Duke CS cluster. Needs NO GPU (run on the login node or a CPU job).
#   1) pull the NGC PyTorch container to xtmp
#   2) build apex (cuda_ext + fast_layer_norm) into a user prefix on xtmp,
#      for both A6000 (sm_86) and RTX PRO 6000 (sm_120)
#
# Usage (from the repository root):  scripts/aiob/cluster_setup.sh
# Re-running is safe: finished steps are skipped.
set -euo pipefail

BASE="${AIOB_BASE:-/usr/project/xtmp/$USER/aiob}"
SIF="$BASE/pytorch_25.05.sif"
PYUSER="$BASE/pyuser"
APEX_SRC="$BASE/apex"
IMAGE="docker://nvcr.io/nvidia/pytorch:25.05-py3"
mkdir -p "$BASE" "$PYUSER"
export APPTAINER_CACHEDIR="$BASE/apptainer_cache"
export APPTAINER_TMPDIR="$BASE/apptainer_tmp"
mkdir -p "$APPTAINER_CACHEDIR" "$APPTAINER_TMPDIR"

# 1) container
if [[ ! -f "$SIF" ]]; then
    echo "== pulling $IMAGE -> $SIF (large download, ~20 GB) =="
    apptainer pull "$SIF" "$IMAGE"
else
    echo "== container exists: $SIF =="
fi

run() {
    apptainer exec --bind /usr/project/xtmp --env PYTHONUSERBASE="$PYUSER" \
        --env PIP_BREAK_SYSTEM_PACKAGES=1 "$SIF" "$@"
}

# 2) python deps
run pip install --user --quiet einops

# 3) apex — skip if both extensions already import
if run python -c "import apex.contrib.layer_norm.layer_norm, scaled_upper_triang_masked_softmax_cuda" 2>/dev/null; then
    echo "== apex extensions already available =="
else
    if [[ ! -d "$APEX_SRC/.git" ]]; then
        git clone https://github.com/NVIDIA/apex.git "$APEX_SRC"
    fi
    echo "== building apex $(git -C "$APEX_SRC" rev-parse --short HEAD) (10-30 min) =="
    run env TORCH_CUDA_ARCH_LIST="8.6;12.0" MAX_JOBS="${MAX_JOBS:-4}" \
        pip install --user -v --no-build-isolation \
        --config-settings "--build-option=--cpp_ext" \
        --config-settings "--build-option=--cuda_ext" \
        --config-settings "--build-option=--fast_layer_norm" \
        "$APEX_SRC" 2>&1 | tee "$BASE/apex_build.log" | tail -5
fi
git -C "$APEX_SRC" rev-parse HEAD > "$BASE/apex_commit.txt" 2>/dev/null || true

echo "== import check (no GPU needed) =="
run python -c "import torch, einops, apex.contrib.layer_norm.layer_norm, scaled_upper_triang_masked_softmax_cuda; print('torch', torch.__version__, 'CUDA', torch.version.cuda, '- imports OK')"
echo "Setup done. Next: sbatch scripts/aiob/profile_gpt3.sbatch"
