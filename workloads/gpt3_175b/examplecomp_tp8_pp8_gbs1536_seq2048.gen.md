# examplecomp_tp8_pp8_gbs1536_seq2048.txt

**Pipeline test only — not valid for replication results.** Computation times are copied
verbatim from AICB's `workload/aiob_inputs/Example.txt` (measured on an unknown GPU for an
unknown, probably ~7B, model); they are NOT GPT-3 175B kernel times.

- AICB commit: 23eec3c
- Generated: 2026-11-07, from `third_party/aicb/`, no GPU, torch not installed
- Command:

```bash
sh scripts/megatron_workload_with_aiob.sh -m 175 --world_size 1024 \
  --tensor_model_parallel_size 8 --pipeline_model_parallel 8 --frame Megatron \
  --global_batch 1536 --micro_batch 1 --seq_length 2048 \
  --aiob_enable --comp_filepath workload/aiob_inputs/Example.txt
```

- AICB output name: `results/workload/None-gpt_175B-world_size1024-tp8-pp8-ep1-gbs1536-mbs1-seq2048-MOE-False-GEMM-False-flash_attn-False.txt`
