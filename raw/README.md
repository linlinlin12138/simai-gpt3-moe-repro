# raw/

Raw simulation outputs produced by `scripts/run_analytical.sh`. **Do not edit by hand.**

Layout: `raw/<experiment>/<YYYYmmdd-HHMMSS>/`

| File | Content |
|---|---|
| `cmd.txt` | the exact command that was run |
| `meta.txt` | commit hashes of this repo and the submodules, hostname, exit code |
| `stdout.log.gz` | simulator stdout/stderr (gzip-compressed; view with `zless`) |
| `workload.txt` | copy of the workload used for this run |
| `results/<experiment>-EndToEnd.csv` | SimAI per-layer results and summary rows |

All of the above are tracked by git. `.gitignore` only excludes core dumps and `*.html` (output of the `-v` visualization option).
