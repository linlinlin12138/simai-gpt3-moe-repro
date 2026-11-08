# AIOB profiling on a GPU machine

SimAI analytical takes computation times from the workload file. AICB's AIOB measures them by
running the model's kernels on **one local GPU** (shapes already sharded by TP), so this step
must run on a GPU machine. Everything else (SimAI, sweeps) runs on CPU.

Status: `profile_gpt3.sh` was dry-run on CPU with stubbed GPU output (file handling, TP sanity
check). `cluster_setup.sh` / `profile_gpt3.sbatch` and the GPU environment have **not been tested yet**.

## Duke CS cluster (recommended path)

GPUs are only on compute nodes (`compsci-gpu` partition: `gpu:rtx_pro_6000`, `gpu:a6000`); login nodes have none.
Large files go to `/usr/project/xtmp/$USER/aiob` (home quota is 100 GB).

1. On the login node, clone and set up (no GPU needed; pulls ~20 GB, builds apex for sm_86 + sm_120):

```bash
git clone https://github.com/linlinlin12138/simai-gpt3-moe-repro.git && cd simai-gpt3-moe-repro
```

```bash
git submodule update --init third_party/aicb
```

```bash
tmux new -s setup
```

```bash
scripts/aiob/cluster_setup.sh
```

   It must end with `imports OK`. (If the login node kills long builds, run it inside a CPU-only `srun` job instead.)

2. Submit the GPU job (queues until a GPU is free, runs unattended, ~1 h limit):

```bash
sbatch scripts/aiob/profile_gpt3.sbatch
```

   Check: `squeue -u $USER`. Log: `aiob-<jobid>.log` in the repository root. A6000 instead: `sbatch --gres=gpu:a6000:1 scripts/aiob/profile_gpt3.sbatch`.

3. Push the results to a separate branch and tell Claude, who merges them into `main`:

```bash
git add workloads/gpt3_175b/aiob_* && git commit -m "AIOB-profiled GPT-3 175B workloads" && git push origin HEAD:aiob-results
```

The generic (non-cluster) steps follow below.

## 1. Get the repository (AICB only — SimAI is not needed here)

```bash
git clone https://github.com/linlinlin12138/simai-gpt3-moe-repro.git
```

```bash
cd simai-gpt3-moe-repro && git submodule update --init third_party/aicb
```

## 2. Environment

Use the NVIDIA PyTorch container that AICB's own Dockerfile is based on (`nvcr.io/nvidia/pytorch:25.05-py3`, CUDA 12.9, supports Blackwell / sm_120).
Do **not** install AICB's `requirements.txt` (vllm, DeepGEMM, ... are only for inference / DeepSeek).

Docker:

```bash
docker run --gpus all -it --rm -v "$PWD":/work -w /work nvcr.io/nvidia/pytorch:25.05-py3
```

Apptainer / Singularity (typical on clusters):

```bash
apptainer exec --nv --bind "$PWD":/work --pwd /work docker://nvcr.io/nvidia/pytorch:25.05-py3 bash
```

Inside the container:

```bash
pip install einops
```

```bash
python scripts/aiob/check_env.py
```

If the two apex checks fail, build apex with the needed extensions (takes 10–30 min; `12.0` = RTX PRO 6000 Blackwell):

```bash
TORCH_CUDA_ARCH_LIST="12.0" pip install -v --no-build-isolation --config-settings "--build-option=--cpp_ext" --config-settings "--build-option=--cuda_ext" --config-settings "--build-option=--fast_layer_norm" git+https://github.com/NVIDIA/apex.git
```

Then rerun `check_env.py` until it prints `ALL REQUIRED CHECKS PASSED`.

## 3. Profile GPT-3 175B

```bash
scripts/aiob/profile_gpt3.sh
```

Default TP sizes: 4 8 16 32 (pass others as arguments). Fixed: 1024 GPUs, PP 8, global batch 1536,
micro batch 1, seq 2048, bf16, no flash-attn, 10 profiling iterations.

Output per TP: `workloads/gpt3_175b/aiob_<gpu>/tp<N>/`

| File | Content |
|---|---|
| `aiob_comp.txt` | AIOB per-kernel times (min/max/avg, μs) |
| `workload.txt` | SimAI workload with these times embedded |
| `gen.md` | date, GPU, driver, torch/CUDA versions, commits, exact command |
| `generate.log` | full generator output |

## 4. Bring the results back

```bash
git add workloads/gpt3_175b/aiob_* && git commit -m "Add AIOB-profiled GPT-3 175B workloads" && git push
```

## Notes

- The script calls `python -m workload_generator.SimAI_training_workload_generator` directly instead of
  AICB's `scripts/megatron_workload_with_aiob.sh`, because that wrapper overrides
  `--tensor_model_parallel_size` with 8 for `-m 175` (see `docs/simai_notes.md`). It also checks that
  each generated workload header reports the requested TP.
- The GPU is an RTX PRO 6000, not the H100/H20 used in the paper; this is a known deviation
  to discuss in the report.
