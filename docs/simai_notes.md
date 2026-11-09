# SimAI analytical notes

Based on SimAI `a57d765`.

## Build

- Only the nested submodule `SimCCL` is required: `astra-sim-alibabacloud/astra-sim/system/Sys.hh` contains `#include "SimCCL/mock/MockNcclChannel.h"`.
- `ns-3-alibabacloud`, `SimAI-CLEM` and SimAI's internal `aicb` are not used by the analytical mode.
- `scripts/build.sh -c analytical` does not check make's exit status, so it returns 0 even when the build fails, and it still creates a dangling symlink.

## Runtime dependency on the working directory

Two relative paths are hard-coded in the source:

| Purpose | Defined in | Path |
|---|---|---|
| Bandwidth ratio tables | `astra-sim/system/calbusbw.h` | `astra-sim-alibabacloud/inputs/ratio/{nic,nvlink,ata}_ratio.csv` |
| Output | `network_frontend/analytical/AnalyticalAstra.cc` | `./results/<-r prefix>EndToEnd.csv` |

If the ratio tables cannot be found, the program throws `std::runtime_error("Failed to open file")` after printing the ring information and exits with 134 (SIGABRT).

`scripts/run_analytical.sh` works around this by creating a temporary symlink `astra-sim-alibabacloud -> third_party/SimAI/astra-sim-alibabacloud` inside `raw/<exp>/<ts>/` and removing it after the run.

## Output CSV

`results/<prefix>EndToEnd.csv`:

- Rows 1–2 are the summary: `Expose DP comm, Expose DP_EP comm, Expose TP comm, Expose_EP_comm, Expose_PP_comm, bubble time, total comp, total exposed comm, Total time`, each followed by its share of the total time.
- From row 3 on, per-layer details: fwd/wg/ig compute time, exposed communication time, total communication time, and algbw/busbw for each layer.
- **Time unit**: in the example, the summary has `total comp = 4542795`, while stdout ends with `all passes finished at time: 4542800844` — a factor of about 1000. So the CSV unit is **most likely μs** and stdout is in ns. This still needs to be confirmed against the source before the real analysis.

## Bandwidth options

- The current version does not parse `-busbw <yaml>`. busbw is computed automatically from `-nv`, `-nic`, `-n_p_s` and the built-in ratio tables.
- In the example output, the DP communication busbw is 48.50, equal to `-nic`, and the embedding (intra-node) busbw is 360, equal to `-nv`. This indicates that `-nic` and `-nv` are used directly as busbw.

## AICB (`23eec3c`)

- `scripts/megatron_workload_with_aiob.sh` parses the command line first and then, in the
  `case $model_size` block, re-assigns `tensor_model_parallel_size` for `-m 175` (8), `22` (8), `7` (4),
  `moe` (4) and the DeepSeek presets (1). **`--tensor_model_parallel_size` is silently ignored for these
  presets.** Found when a TP=16 dry run produced a header with `model_parallel_NPU_group: 8`.
  `scripts/aiob/profile_gpt3.sh` therefore calls `python -m workload_generator.SimAI_training_workload_generator`
  directly and checks the TP in each generated header.
- The generator runs on CPU without torch. `--aiob_enable` without `--comp_filepath` profiles kernels on the
  local GPU (needs torch + CUDA + apex `--cuda_ext --fast_layer_norm`); results go to `results/aiob_outputs/`.
- `--comp_filepath` times are inserted verbatim (×1000, μs → ns) and not rescaled to the target model.
- The bundled `workload/simAI/model_workload/*_A100.txt` files use the old header format and crash SimAI
  `a57d765` (SIGFPE).

## Pipeline-parallel communication in analytical mode (SimAI `a57d765`)

`astra-sim/workload/Layer.cc` (lines ~504 and ~734):

```
Expose_PP_time = (2 * vpp * GA * (pp_commsize * GBps / pp_overlap_ratio * 1e9) / FREQ);
Expose_PP_time *= (1 - pp_overlap_ratio);
```

- `GBps` is `1.0 / (1024*1024*1024)` (a unit constant), so the "bandwidth" in this formula is `pp_overlap_ratio` itself. Exposed PP time never depends on `-nic`/`-nv`.
- Default `-pp_o 1` → exposed PP time is exactly 0.
- `-pp_o 0` → division by zero; the result is reported as 0 (see experiment_log, E7).
- Consequence for this project: bandwidth sweeps in analytical mode only affect collectives (DP/TP/EP), not PP point-to-point traffic.
