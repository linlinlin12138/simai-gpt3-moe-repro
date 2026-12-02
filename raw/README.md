# raw/

Raw simulation outputs. **Do not edit by hand.** Every run is listed in `docs/experiment_log.md`.

## Experiments run with `scripts/run_sweep.py` (E1–E8)

Layout: `raw/<exp>/<YYYYmmdd-HHMMSS>/<run_id>/` (one timestamp per invocation)

| File | Content |
|---|---|
| `meta.txt` | repo / SimAI / SimCCL / AICB commits, AICB patch hash, host, all run parameters |
| `cmd.txt` | the exact commands (compute model, AICB generator, SimAI) with their working directories |
| `compute.txt` | compute-time file from `scripts/gen_compute.py` (AIOB format) |
| `workload.txt.gz` | AICB workload used for the run |
| `EndToEnd.csv` | SimAI's per-layer results and summary rows (times in μs) |
| `log.txt.gz` | stdout/stderr of all three steps |

The summary row of every run is also in `results/summary.csv`.

## Early runs with `scripts/run_analytical.sh` (smoke test, pipeline tests, probes)

Layout: `raw/<experiment>/<YYYYmmdd-HHMMSS>/`

| File | Content |
|---|---|
| `cmd.txt` | the exact command that was run |
| `meta.txt` | commit hashes of this repo and the submodules, hostname, exit code |
| `stdout.log.gz` | simulator stdout/stderr (gzip-compressed; view with `zless`) |
| `workload.txt` | copy of the workload used for this run |
| `results/<experiment>-EndToEnd.csv` | SimAI's per-layer results and summary rows |

All files are tracked by git. `.gitignore` only excludes core dumps and `*.html` (output of the `-v` visualization option).
