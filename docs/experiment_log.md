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

### Commit hash mapping (history rewrite on 2026-11-08)

On 2026-11-08 the committer field of the commits below was changed from the team member to `Claude <noreply@anthropic.com>` so that GitHub shows them as verified. Authors, messages and file contents are unchanged (`git diff old new` is empty for every pair). Older hashes recorded in this log and in `raw/*/meta.txt` (which must not be edited) map as follows:

| Old hash | New hash | Commit |
|---|---|---|
| `c2ae45a` | `82f6a99` | docs: add experiment log, fix bandwidth units |
| `31141d6` | `49ecd49` | Add AICB pipeline test for GPT-3 175B |
| `a47a7ac` | `6d36660` | Log failed probe of bundled A100 workload |
| `52b7542` | `351c3d1` | Add AIOB profiling scripts |
| `5604423` | `1e3a15c` | Document GPT-3 175B configuration / GBS=1536 |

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

## 2026-11-07 pipeline_test_gpt3_examplecomp_bw200g

- Who: A (with AI assistance)
- Purpose: end-to-end plumbing test (AICB workload generation without a GPU → SimAI analytical). **Not a replication result.**
- Repo commit: `c2ae45a` (workload file and this log entry were uncommitted at run time)
- SimAI / SimCCL / AICB: `a57d765` / `fd7cd57` / `23eec3c`
- Configs: none (cluster parameters on the command line)
- Workload: `workloads/gpt3_175b/examplecomp_tp8_pp8_gbs1536_seq2048.txt` — GPT-3 175B, 1024 GPUs, TP8 PP8, GBS 1536, MBS 1, seq 2048; generation command in `workloads/gpt3_175b/examplecomp_tp8_pp8_gbs1536_seq2048.gen.md`
- Command: `scripts/run_analytical.sh pipeline_test_gpt3_examplecomp_bw200g workloads/gpt3_175b/examplecomp_tp8_pp8_gbs1536_seq2048.txt -g 1024 -g_p_s 8 -n_p_s 8 -nv 360 -nic 25`
- Output: `raw/pipeline_test_gpt3_examplecomp_bw200g/20261107-164954/`
- Result: exit code 0, ~35 s wall time. Summary row: total comp 15217397 (92.08%), total exposed comm 1215615 (7.36%), Total time 16526837.
- Notes / discrepancies:
  - No GPU is available, so AIOB cannot profile kernels. Computation times were taken with `--comp_filepath workload/aiob_inputs/Example.txt`. AICB copies these per-kernel times verbatim (e.g. `Emb` = 799 → 799000 in the workload); they are not rescaled to GPT-3 175B shapes. AICB's README pairs this file with `-m 7`, so it most likely reflects a ~7B model on an unknown GPU. The compute/communication split above is therefore not meaningful for the replication.
  - `-nv 360` is copied from the SimAI README example, not derived from the paper's H100/H20 hosts.

## 2026-11-07 probe_gpt3_a100_bundled_bw200g (FAILED)

- Who: A (with AI assistance)
- Purpose: check whether AICB's bundled A100 GPT-3 175B workload can be used for the TP8 bandwidth sweep.
- Repo commit: `31141d6` (workload copy uncommitted at run time)
- SimAI / SimCCL / AICB: `a57d765` / `fd7cd57` / `23eec3c`
- Workload: `workloads/gpt3_175b/aicb_bundled_A100_tp8_pp1_mbs1.txt` (verbatim copy, see `.gen.md` next to it)
- Command: `scripts/run_analytical.sh probe_gpt3_a100_bundled_bw200g workloads/gpt3_175b/aicb_bundled_A100_tp8_pp1_mbs1.txt -g 1024 -g_p_s 8 -n_p_s 8 -nv 360 -nic 25`
- Output: `raw/probe_gpt3_a100_bundled_bw200g/20261107-170239/`
- Result: **failed**, exit code 136 (SIGFPE). No EndToEnd.csv produced.
- Notes: stdout prints `*****Warining: Input workload format mismatch. It may cause simulation error. Pleased use the latest AICB to generate.*****` before crashing. The file uses the old header format (no `ep`/`pp`/`vpp`/`ga`/`all_gpus`) and holds only 12 of GPT-3's 96 layers. Not usable without modification; next step pending a decision.

## 2026-11-08 Decision: global batch size = 1536 (not a run)

- Who: A (with AI assistance)
- Decision: all GPT-3 175B workloads use global batch size 1536 (micro batch 1, seq 2048).
- Why: the SimAI paper does not state a batch size anywhere (the word "batch" does not appear in the paper text). Megatron-LM (Narayanan et al., SC'21, Table 1) trains GPT-3 175B on 1024 GPUs with TP 8 / PP 8 using batch 1536, which matches the SimAI paper's TP 8 / PP 8 setting. It is also consistent with GPT-3's ~3.2M tokens per batch at seq 2048. 2048 was considered but has no published source for this configuration.
- Impact: a larger global batch amortizes DP communication and shrinks the pipeline bubble, so it lowers bandwidth sensitivity. This choice must be stated in the report.
- Follow-up (optional): TP 8 bandwidth sweep with global batch 2048 as a sensitivity check, reusing the AIOB `aiob_comp.txt` via `--comp_filepath` (no GPU needed).
- Already consistent: `scripts/aiob/profile_gpt3.sh` (GBS=1536) and `workloads/gpt3_175b/examplecomp_tp8_pp8_gbs1536_seq2048.txt`.

## 2026-11-09 Decision: computation-time model and workload flags (not a run; recorded before any formal sweep)

- Who: A (with AI assistance); to be confirmed with B
- Context: AIOB profiling needs a GPU (`compsci-gpu` queue on the Duke CS cluster). Until measured times exist, and possibly for the final results if no GPU becomes available, computation times come from the FLOP model in `scripts/gen_compute.py` (B): time = FLOPs / (peak BF16 TFLOPS × efficiency).
- Decisions, fixed **before** looking at any formal sweep result:
  1. **Main results use efficiency = 0.5.** Rationale: large-model Megatron training reports roughly half of peak (Narayanan et al., SC'21 — exact MFU figure to be verified against the paper before citing).
  2. **Efficiency 0.3 and 0.7 are sensitivity runs only.** They are never chosen as the headline result, whichever one is closer to the SimAI paper's 19% / 11% / 6%.
  3. **GPUs modelled: H100 and H20** (the paper's Figure 10 GPUs), using vendor dense BF16 peaks (989 / 148 TFLOPS).
  4. **Workload flags:** no `--use_flash_attn` for either model. **GPT-3 175B: no `--enable_sequence_parallel`** (matches `scripts/aiob/profile_gpt3.sh` and Megatron-LM's GPT-3 setup). **DeepSeek-V2: `--enable_sequence_parallel` on**, because AICB refuses MoE without it (`AssertionError: moe must be enabled with sequence parallel`, found 2026-11-09 when a no-SP DeepSeek test run failed). All DeepSeek runs use TP = 1, where sequence parallelism adds no TP communication, so the GPT/MoE communication comparison is not affected; `run_sweep.py` asserts TP = 1 for DeepSeek.
- Labelling: every figure and table built from FLOP-model times must say so (e.g. "compute: FLOP model, eff = 0.5"). Known bias: the model counts only GEMMs/attention FLOPs (no layernorm, softmax, element-wise ops, launch overhead), so it underestimates compute and therefore **overstates** bandwidth sensitivity.
- If AIOB times on RTX PRO 6000 (or A6000) become available: use them to check the FLOP model on the same GPU (measured vs. modelled per-layer time) and report the comparison. Any recalibrated efficiency must be logged here as a new decision, with the measured data it comes from.

## 2026-11-09 E1 — GPT-3 175B iteration time vs per-GPU bandwidth (FLOP-model compute)

- Who: A (with AI assistance)
- Purpose: replicate SimAI paper §5.1 / Figure 10.
- Repo commit: `d612539` (clean; every `meta.txt` records it). SimAI / SimCCL / AICB: `a57d765` / `fd7cd57` / `23eec3c` + `patches/aicb-per-layer-compute.patch` (sha256 `0d8b4ca80c44`).
- Configs: GPT-3 175B, 1024 GPUs, TP 8, PP 8, GBS 1536, MBS 1, seq 2048, 8 GPUs + 8 NICs per host, `-nv 360`, `-nic` = Gbps/8; compute from `scripts/gen_compute.py`, efficiency 0.5 (fixed in the 2026-11-09 decision entry before this run); SimAI overlap options at defaults (`-dp_o 0 -tp_o 0 -ep_o 0 -pp_o 1`).
- Command: `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E1 E2 --jobs 2` (E1 and E2 in one invocation)
- Output: `raw/E1/20261109-155813/<run>/`, rows in `results/summary.csv`
- Result (iteration time, s; "gain" = t_low / t_high − 1):

| GPU | 100 Gbps | 200 Gbps | 400 Gbps | 100→200 | 200→400 | Paper |
|---|---|---|---|---|---|---|
| H100 | 8.684 | 8.043 | 7.723 | 8.0% | 4.1% | 200→400: 19% |
| H20 | 47.456 | 46.816 | 46.495 | 1.4% | 0.7% | 100→200: 11%, 200→400: 6% |

- Breakdown (H100, s): compute 6.784 at all bandwidths; exposed TP comm 0.575 (intra-host NVLink, constant); exposed DP comm 1.281 / 0.641 / 0.320 (halves exactly with each doubling); PP comm exposed 0; bubble 0.044.
- Sanity check of units: 1536 × 2048 tokens × 6 × 175e9 FLOPs / 7.723 s / 1024 GPUs ≈ 420 TFLOPS per GPU ≈ 42% of the H100 peak, consistent with efficiency 0.5 plus communication. This confirms the EndToEnd.csv times are in μs.
- **Discrepancy with the paper:** the qualitative trend matches (100→200 helps more than 200→400, and H20 benefits less than H100), but the gains are several times smaller than reported. Candidate explanations, **not yet tested**:
  1. Only DP traffic depends on `-nic` here. PP point-to-point traffic crosses hosts (PP 8 with 8 GPUs per host) but SimAI's default `-pp_o 1` treats it as fully overlapped, so it is never exposed.
  2. DP gradient sync happens once per iteration and is amortized over 96 micro batches (GBS 1536 / DP 16). The paper does not state its batch size; a smaller GBS would raise bandwidth sensitivity (planned check: E6).
  3. The FLOP model underestimates compute, which would *increase* bandwidth sensitivity, so it does not explain gains that are too small.
- Next steps: E6 (GBS sensitivity); a variant with `-pp_o 0`; E5 (efficiency sensitivity). Do not change the main configuration to match the paper.

## 2026-11-09 E2 — GPT-3 175B iteration time vs TP size and GPUs per host (FLOP-model compute)

- Who: A (with AI assistance)
- Purpose: replicate SimAI paper §5.2 / Figure 11(b).
- Repo commit, versions, command: as E1 (same invocation).
- Configs: as E1, except TP ∈ {4, 8, 16, 32} with TP ≤ GPUs per host, GPUs per host ∈ {8, 16, 32, 64}, NICs per host = GPUs per host, **H100 at 400 Gbps**. The paper does not state the GPU type or bandwidth for Figure 11; H100 / 400 Gbps is our choice (`run_sweep.py` default). TP 1–2 excluded (team decision 2026-11-09).
- Output: `raw/E2/20261109-155813/<run>/`, rows in `results/summary.csv`
- Result (iteration time, s):

| GPUs/host | TP 4 | TP 8 | TP 16 | TP 32 |
|---|---|---|---|---|
| 8 | 7.477 | 7.723 | – | – |
| 16 | 7.313 | 7.563 | 8.148 | – |
| 32 | 7.230 | 7.483 | 8.072 | 9.300 |
| 64 | 7.234 | 7.443 | 8.035 | 9.267 |

- Breakdown: compute ≈ 6.78 s for every TP (the FLOP model scales perfectly with TP); exposed TP comm 0.282 / 0.575 / 1.188 / 2.431 s for TP 4 / 8 / 16 / 32; exposed DP comm falls as hosts get larger.
- Consistency check: TP 8 / 8 GPUs per host gives 7.723 s, identical to E1 H100 at 400 Gbps (same configuration).
- **Comparison with the paper (Figure 11):**
  - Matches: for a fixed TP, more GPUs per host is faster (e.g. TP 8: 7.723 → 7.563 → 7.483 → 7.443 s); TP larger than needed is slower (TP 16 and 32 are worse than TP 8 at every host size).
  - Differs: **TP 4 is fastest at every host size**, while the paper reports TP 8 as optimal for GPT-3 175B on an 8-GPU host. The paper's caption says TP "should be larger than 4" for GPT-3 175B because of GPU memory. SimAI analytical does not model memory, so TP 4 appears feasible here. If "larger than 4" means TP ≥ 8, TP 4 must be excluded and TP 8 is then the best feasible choice, as in the paper. The caption is ambiguous (TP ≥ 4 vs. TP > 4); report both readings.
  - The FLOP model keeps GEMM efficiency constant across TP. Real kernels get less efficient as TP shrinks the matrices, so the model probably understates the penalty of large TP.

## 2026-11-09 E5 (GPT-3 part) — sensitivity of E1 to the assumed compute efficiency

- Who: A (with AI assistance)
- Purpose: sensitivity analysis required by CLAUDE.md rule 1(c) for the FLOP compute model.
- Repo commit: `ec52d0d` (clean; adds `--models` to `run_sweep.py`). SimAI / SimCCL / AICB / patch as E1.
- Configs: as E1 H100 (TP 8, PP 8, 8 GPUs per host, GBS 1536), efficiency 0.3 and 0.7. Efficiency 0.5 is taken from E1 (identical configuration).
- Command: `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E5 --models GPT3_175B --jobs 2`
- Output: `raw/E5/20261109-161146/<run>/`, rows in `results/summary.csv`. DeepSeek part of E5 not run (MoE config not final).
- Result (H100, iteration time in s):

| Efficiency | 100 Gbps | 200 Gbps | 400 Gbps | 100→200 | 200→400 | Ratio of gains | Compute (s) |
|---|---|---|---|---|---|---|---|
| 0.3 | 13.235 | 12.594 | 12.274 | 5.1% | 2.6% | 1.95 | 11.307 |
| 0.5 (E1) | 8.684 | 8.043 | 7.723 | 8.0% | 4.1% | 1.92 | 6.784 |
| 0.7 | 6.734 | 6.093 | 5.773 | 10.5% | 5.5% | 1.89 | 4.845 |

- Interpretation:
  - The qualitative conclusion is robust to the efficiency assumption: 100→200 gives about twice the gain of 200→400 at every efficiency.
  - Absolute gains scale with efficiency (faster compute leaves more exposed communication), but even at 0.7 the H100 200→400 gain (5.5%) is far below the paper's 19%. The efficiency assumption alone does not explain the E1 discrepancy; this supports investigating PP overlap and GBS (next).
  - Exposed DP communication is identical (1.281 s at 100 Gbps) at all efficiencies, as expected: it does not depend on compute.
