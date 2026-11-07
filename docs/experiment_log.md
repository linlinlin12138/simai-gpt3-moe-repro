# Experiment Log

One entry per run (or per sweep). Every entry must allow the run to be reproduced exactly:
date, git commit, config paths, SimAI/AICB versions, command, output directory.
Numbers quoted here must be copied from files under `raw/`, never estimated.

Template:

```
## <YYYY-MM-DD> <experiment name>
- Who:
- Purpose:
- Repo commit:
- SimAI / SimCCL / AICB:
- Configs:
- Workload:
- Command:
- Output:
- Result:
- Notes / discrepancies:
```

---

## 2026-11-06 smoke_test

- Who: A (with AI assistance)
- Purpose: verify that SimAI analytical mode builds and runs in this environment.
- Repo commit: none — run before the first commit (`meta.txt` records `no-commit (dirty)`). The scripts used are identical to those in commit `9451948`.
- SimAI / SimCCL / AICB: `a57d765` / `fd7cd57` / `23eec3c`
- Configs: none (cluster parameters passed on the command line)
- Workload: `third_party/SimAI/example/workload_analytical.txt` (bundled SimAI example)
- Command: `scripts/smoke_test.sh`, which runs
  `SimAI_analytical -w example/workload_analytical.txt -g 9216 -nv 360 -nic 48.5 -n_p_s 8 -g_p_s 8`
- Output: `raw/smoke_test/20261106-200946/`
- Result: exit code 0. Summary row: total comp 4542795 (60.20%), total exposed comm 2656839 (35.21%), Total time 7545619 (unit to be confirmed; likely μs, see `docs/simai_notes.md`).
- Notes: an earlier attempt aborted with `Failed to open file` because SimAI_analytical reads `astra-sim-alibabacloud/inputs/ratio/*.csv` relative to the working directory; fixed in `scripts/run_analytical.sh` before this run.
