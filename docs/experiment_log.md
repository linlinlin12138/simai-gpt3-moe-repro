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

## 2026-11-09 E7 — diagnostic: PP communication exposed (`-pp_o 0`) — **INVALID, SimAI bug**

- Who: A (with AI assistance)
- Purpose: test hypothesis 1 of the E1 discrepancy (PP traffic hidden by SimAI's default `-pp_o 1`).
- Repo commit: `bd6b66b` (clean). Versions / patch as E1.
- Configs: E1 with `-pp_o 0` (H100 and H20, 100/200/400 Gbps).
- Command: `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E7 --jobs 2`
- Output: `raw/E7/20261109-161359/<run>/` (kept per the raw-data rule; rows are in `results/summary.csv` with `pp_o = 0`).
- Result: all six iteration times are **identical to E1** (e.g. H100: 8.684 / 8.043 / 7.723 s), and exposed PP comm is 0.
- Debugging: `cmd.txt` and the log confirm `-pp_o 0` was passed. In SimAI `a57d765`, `astra-sim/workload/Layer.cc` lines 734–735 compute
  `Expose_PP_time = 2·vpp·GA·(pp_commsize · GBps / pp_overlap_ratio · 1e9) / FREQ` and then multiply by `(1 − pp_overlap_ratio)`, where `GBps` is the constant 1/2³⁰ (`system/Common.hh`). So:
  - `-pp_o 0` divides by zero; the non-finite value ends up as 0 → **E7 results are an artefact, not a measurement of exposed PP traffic.**
  - For any `-pp_o`, exposed PP time does **not depend on `-nic`**: the overlap ratio takes the place of a bandwidth in the formula.
- Conclusion: in this SimAI analytical version, per-GPU network bandwidth affects collective communication (DP, TP, EP) only; pipeline point-to-point traffic never responds to `-nic`. With PP 8 on 8-GPU hosts, the paper's setup sends PP traffic over the NICs, so this is a structural reason why our bandwidth gains are smaller than the paper's. Report it as a limitation of the analytical mode; do not "fix" it by adding PP time by hand.

## 2026-11-09 E6 — sensitivity of the bandwidth gains to the global batch size

- Who: A (with AI assistance)
- Purpose: test hypothesis 2 of the E1 discrepancy (DP sync amortized by a large GBS). Sensitivity analysis only; the main configuration stays GBS 1536.
- Repo commit: `bd6b66b` (clean). Versions / patch as E1.
- Configs: as E1 (H100 and H20, efficiency 0.5, TP 8, PP 8, 8 GPUs per host), GBS ∈ {128, 256, 512, 1024, 2048} × 100/200/400 Gbps. GBS 1536 is taken from E1.
- Command: `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E6 --jobs 2`
- Output: `raw/E6/20261109-161854/<run>/`, rows in `results/summary.csv`
- Result (gain = t_low / t_high − 1):

| GBS | H100 100→200 | H100 200→400 | H20 100→200 | H20 200→400 |
|---|---|---|---|---|
| 128 | 48.4% | 31.9% | 13.5% | 7.2% |
| 256 | 33.1% | 19.8% | 7.5% | 3.9% |
| 512 | 20.3% | 11.3% | 3.9% | 2.0% |
| 1024 | 11.4% | 6.1% | 2.0% | 1.0% |
| 1536 (E1) | 8.0% | 4.1% | 1.4% | 0.7% |
| 2048 | 6.1% | 3.2% | 1.0% | 0.5% |

- Observations:
  - The absolute saving per bandwidth doubling is independent of GBS (0.641 s for 100→200 and 0.320 s for 200→400, for both GPUs): only the once-per-iteration DP sync depends on `-nic`. GBS changes the compute it is amortized over.
  - 100→200 always gives about twice the gain of 200→400, at every GBS.
  - The paper's values (H100 200→400: 19%; H20: 11% / 6%) fall between GBS 128 and 256 in our model. **This does not mean the paper used that GBS.** The same effect could come from PP traffic that our analytical mode cannot expose (E7). The main configuration is not changed (CLAUDE.md rule 6).
- Figures: `plots/fig_gbs.pdf` (gains vs GBS with the paper's values as reference lines and our GBS marked).

## 2026-11-09 Figures for E1, E2, E5, E6

- Command: `python3 scripts/plot.py` (reads `results/summary.csv`; E7 rows are excluded by the per-figure experiment filters).
- Output: `plots/fig_bandwidth.pdf`, `fig_breakdown.pdf`, `fig_tp.pdf`, `fig_gbs.pdf`, `fig_efficiency.pdf`, `plots/tables.md` (PNG versions are regenerated locally and git-ignored).
- Every figure carries the footnote "compute: FLOP-model estimate, eff=… (preliminary; not AIOB-measured)". In `fig_tp`, TP 4 is shaded with the note that it may not fit in GPU memory (paper Fig. 11 caption), which SimAI analytical does not model.

## 2026-11-09 Note: known limitations of the E1–E6 configuration (not a run)

- Who: A (with AI assistance)
- These apply to every GPT-3 175B result above and must be stated in the report:
  1. **Compute times are a FLOP-model estimate** (efficiency 0.5, sensitivity 0.3/0.7 in E5); the model counts GEMM and attention FLOPs only, so it underestimates compute and overstates bandwidth sensitivity.
  2. **Intra-host NVLink busbw `-nv 360` GB/s** is used for both H100 and H20. It is copied from SimAI's own README example, not derived from the H100/H20 NVLink specifications. It sets the speed of intra-host traffic (the TP collectives, since TP ≤ GPUs per host), so it shifts the exposed TP time in E1/E2 (0.575 s at TP 8). The exposed DP time in E1 halves exactly with each doubling of `-nic`, so the bandwidth trend itself is unaffected. Not swept.
  3. **Pipeline point-to-point traffic never depends on `-nic`** in SimAI analytical (E7 entry; `docs/simai_notes.md`).
  4. **GPU memory is not modelled**, so infeasible configurations (TP 4 for GPT-3 175B per the paper's Fig. 11 caption) still produce results (E2 entry).
  5. **Global batch size 1536 and E2's H100 / 400 Gbit/s** are our choices; the paper states neither (decision entries above; E6 quantifies the GBS effect).
  6. **No communication overlap** (added 2026-12-02): no run passes `-dp_o`/`-tp_o`/`-ep_o`, so SimAI's defaults (0) expose all DP, TP and EP communication (`AstraParamParse.hh`), while real frameworks usually overlap the gradient synchronisation with the backward pass. This overstates the exposed DP time and hence the bandwidth gains. Checked: no `cmd.txt` under `raw/E*/` contains an overlap option.

## 2026-11-10 Decision: DeepSeek-V2 global batch size (not a run; recorded before any formal MoE sweep)

- Who: A and B (agreed together; written with AI assistance)
- Decision:
  1. **All DeepSeek-V2 main results (E3, E4, E5 DeepSeek part) use global batch 2304** (micro batch 1, seq 4096). With 1024 GPUs, TP 1, PP 4 the DP size is 256, so each iteration has 9 micro batches per pipeline.
  2. **Sensitivity check: E8 = E3 repeated at GBS 9216** (4×; 36 micro batches), H100 and H20 × 100 / 200 / 400 Gbit/s, 6 points. No other GBS values.
- Why: no paper we replicate states a DeepSeek-V2 training batch size; 2304 was B's proposed value and is now confirmed by both team members. E6 showed that bandwidth sensitivity depends strongly on GBS for GPT-3, so one larger GBS is checked for the MoE model as well.
- Not changed: GPT-3 main GBS stays 1536. The comparison between GPT-3 and DeepSeek is between their respective main configurations; differences in GBS (and in micro batches per iteration) must be stated when the two are compared.
- Code: `scripts/run_sweep.py` E8 added in the same commit as this entry; `configs/model/deepseek_v2_236b.json` note updated.

## 2026-12-02 Correction: Megatron-LM citations (not a run)

- Who: A (with AI assistance), checked against the paper PDF (Narayanan et al., SC'21; copy from microsoft.com, since arXiv is blocked in this environment).
- The 2026-11-08 GBS decision entry says Megatron-LM's **Table 1** trains GPT-3 175B on 1024 GPUs **with TP 8 / PP 8** using batch 1536. That is **not accurate**:
  - Table 1 ("Weak-scaling throughput for GPT models ranging from 1 billion to 1 trillion parameters") has no 175B row; the nearest row is 145.6B (TP 8, PP 8, 1536 GPUs, batch 2304, 148 teraFLOP/s, 47%).
  - Batch 1536 for GPT-3 175B is in §5.1 ("n = 1024 A100 GPUs using batch size 1536, we achieve X = 140 teraFLOP/s per GPU ... the time required to train this model is 34 days") and in Table 2 (ZeRO-3 comparison: 174.6B model, batch 1536; PTD-P model-parallel size 96).
  - TP 8 / PP 8 comes from the SimAI paper's model table, not from Megatron-LM.
- The **decision itself stands** (GBS 1536 is Megatron-LM's batch size for GPT-3 175B); only the attribution changes. README, report and handoff are corrected.
- The 2026-11-09 efficiency entry cites "roughly half of peak": Table 1 reports 43–52% of the A100's 312 teraFLOP/s peak (the paper: "52% of peak device throughput for the largest model, and 44% ... for the smallest model"); 140 teraFLOP/s for GPT-3 175B in §5.1 is 45%. These are end-to-end numbers including communication, so the decision (efficiency 0.5) stands.

## 2026-12-08 E3, E4, E5 (DeepSeek part), E8 — DeepSeek-V2 MoE sweeps (FLOP-model compute)

- Who: A (run through Claude Code, at A's request on the report due date; B's experiments, configuration unchanged from the 2026-11-10 decision). Earlier results with the same numbers were shown in the 2026-11-17 presentation, but no raw output for them was committed; these runs are the committed record, and E3 reproduces the presented numbers exactly (52.2% / 35.3% H100, 14.0% / 7.5% H20; EP all-to-all 6.47 s, compute 3.42 s at 100 Gbit/s on H100).
- Repo commit: `e44881f` (clean; every `meta.txt` records it). SimAI / SimCCL / AICB: `a57d765` / `fd7cd57` / `23eec3c` + `patches/aicb-per-layer-compute.patch` (sha256 `0d8b4ca80c44`). Machine: cloud VM, Ubuntu 24.04, g++ 13.3, 2 cores; `scripts/demo.py` printed IDENTICAL for all three E1 points on this machine before the runs.
- Configs: `configs/model/deepseek_v2_236b.json` — DeepSeek-V2 236B, 1024 GPUs, TP 1, PP 4, EP 32 (E3/E5/E8), GBS 2304 (E8: 9216), MBS 1, seq 4096, `-nv 360`, `-nic` = Gbps/8, efficiency 0.5 (E5: 0.3 / 0.7), SimAI overlap options at defaults. E4: EP 8/16/32 × 8/16/32/64 GPUs per host × 100/200/400 Gbit/s, H100.
- Commands (wall time on 2 cores):
  - `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E3 --jobs 2` (1.5 min) → `raw/E3/20261208-155003/`
  - `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E8 --jobs 2` (6 min) → `raw/E8/20261208-155148/`
  - `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E5 --models DeepSeekV2_236B --jobs 2` (0.5 min) → `raw/E5/20261208-155753/`
  - `python3 scripts/run_sweep.py --simai third_party/SimAI --exp E4 --jobs 2` (2 min) → `raw/E4/20261208-155824/`
  - `python3 scripts/plot.py` (all figures and `plots/tables.md` regenerated)
- Result E3 (iteration time, s; gain = t_low / t_high − 1):

| GPU | 100 Gbps | 200 Gbps | 400 Gbps | 100→200 | 200→400 | ratio |
|---|---|---|---|---|---|---|
| H100 | 11.132 | 7.315 | 5.407 | 52.2% | 35.3% | 1.48 |
| H20 | 31.005 | 27.188 | 25.280 | 14.0% | 7.5% | 1.87 |

- Breakdown E3 (H100, s, 100/200/400): compute 3.422 constant; exposed EP all-to-all 6.473 / 3.237 / 1.618; DP 0.285 / 0.142 / 0.071; expert-DP 0.732 / 0.366 / 0.183; bubble 0.219 / 0.148 / 0.112. All communication halves per doubling; at 100 Gbit/s EP all-to-all is 58% of the iteration. Absolute savings per doubling (3.82 s, 1.91 s) still halve, but the relative gain diminishes less than for GPT-3 (ratio 1.48 vs 1.92 on H100) because communication is a much larger share.
- Result E8 (GBS 9216): H100 40.826 / 27.299 / 20.536 s → 49.6% / 32.9%; H20 119.076 / 105.549 / 98.785 s → 12.8% / 6.8%. Unlike GPT-3 (E6), quadrupling the batch barely changes the relative gains: EP all-to-all occurs per micro batch and grows with the batch together with compute (25.89 s vs 13.70 s compute on H100 at 100 Gbit/s).
- Result E5 DeepSeek (H100): eff 0.3: 13.463 / 9.646 / 7.738 s → 39.6% / 24.7%; eff 0.7: 10.133 / 6.316 / 4.407 s → 60.4% / 43.3% (eff 0.5: 52.2% / 35.3%). The 200→400 gain stays far above GPT-3's at every efficiency.
- Result E4 (H100, iteration time s at 100 Gbit/s; rows EP, columns GPUs/host 8/16/32/64): EP 8: 7.032 / 5.412 / 4.607 / 4.239; EP 16: 9.603 / 5.431 / 4.627 / 4.259; EP 32: 11.132 / 8.716 / 4.631 / 4.266. When the EP group fits in one host (EP ≤ GPUs/host) EP all-to-all is 0.29–0.32 s; when it spans hosts it is 4.25–6.47 s. At 400 Gbit/s the spread shrinks (3.96–5.41 s). Remaining differences between host sizes at fixed EP come from the expert-DP gradient sync (e.g. 2.96 s for EP 8 on 8-GPU hosts vs 0.37 s on 64-GPU hosts at 100 Gbit/s). Full table in `results/summary.csv`, figure `plots/fig_ep.pdf`. GPU memory is not modelled, so feasibility of each placement is not checked.
- Limitations as in the E1–E6 note, plus: balanced expert load (AICB assumption); `-ep_o 0` exposes all EP communication.
