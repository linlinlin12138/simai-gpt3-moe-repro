# Final report outline (due Dec 8)

Template: `docs/514 Project/template.tar.bz2` (two-column, 10 pt; appendix "Supplementary Material").
LaTeX skeleton: `report/paper.tex` + `report/bibs.bib` (course template preamble, sections with TODOs, figures from `plots/`). Build: `cd report && latexmk -pdf paper.tex`.
No page limit is stated; aim for about 6–8 pages plus the appendix.
Owner: **A** = Tianyi (replication), **B** = Xiaoyu (MoE update), **A+B** = joint.
Rubric weights in brackets. ⚠ marks content that depends on MoE runs not done yet (E3, E4, E5-DeepSeek, E8).

Course requirements for replicate-and-update reports (project description, §2.1), each mapped below:
(R1) positioning table with 3–5 related papers + why the chosen results matter;
(R2) state whether the replication matches; if not, why, and what was done to rule out own mistakes;
(R3) step-by-step re-run instructions;
(R4) if using the authors' code, explain how it works;
(R5) for the update, what we expected and what we found; discuss AICB's balanced-expert assumption; "do the same design choices still hold?";
(R6) AI-use statement (CLAUDE.md).

---

## Abstract — A+B (½ column)

- Question: is extra per-GPU network bandwidth worth it, and does the answer change for MoE?
- Method in one sentence: SimAI analytical + AICB, GPT-3 175B on 1024 GPUs, then DeepSeek-V2.
- Replication result: trend reproduced (100→200 ≈ 1.9× the gain of 200→400), magnitude smaller than the paper, with two identified causes.
- ⚠ MoE result in one sentence.

## 1. Introduction — A [Problem Definition 10%] (≈ ¾ page)

- Motivation: network is a key cost and bottleneck in LLM training; building test clusters is expensive, so simulators guide host design (SimAI §5.1: H100 and H20 host design decisions).
- Why these results are worth checking (R1): they drove a real capital-expenditure decision (H20 hosts got 200 Gbit/s); diminishing returns is a strong, testable claim.
- Why MoE: expert all-to-all traffic is a different communication pattern from GPT-3's TP/DP collectives; it may change the value of bandwidth.
- Contributions (bullets): replication with documented setup; root-cause analysis of the gap (GBS sensitivity, SimAI analytical ignores PP traffic); ⚠ MoE comparison; fully reproducible artefact (byte-identical re-runs).

## 2. Background and related work — A (≈ ½ page) (R1)

- Data, tensor, pipeline, expert parallelism; which traffic each one generates (DP gradient sync once per iteration; TP collectives per layer; PP point-to-point; EP all-to-all).
- Positioning table (start from Table 1 of the proposal): SimAI, ASTRA-sim 2.0, vTrain, Daydream, our study. Consider adding one MoE-specific work (e.g. the DeepSeek-V2 paper for the model, or a MoE communication study) to reach 5.
- One paragraph on why the chosen results are important (R1).

## 3. Methodology — A, MoE part B [Technical Approach 20%] (≈ 1–1¼ pages)

### 3.1 How SimAI analytical works (R4) — A
- Workload file from AICB: per-layer compute times + collectives (type, size, group).
- Communication time = size / busbw; busbw from `-nv` (intra-host) and `-nic` (inter-host) with built-in ratio tables; exposed vs overlapped time; bubble.
- Our code reading: PP exposed time divides by `pp_overlap_ratio` and never uses `-nic` (`Layer.cc`; `docs/simai_notes.md`).
- Units: EndToEnd.csv in μs (sanity check in the E1 log entry).

### 3.2 Pipeline — A
- `run_sweep.py`: FLOP compute file → AICB workload → SimAI → `raw/` + `results/summary.csv`. Figure: the 4-step diagram from the mid-demo slides.

### 3.3 Computation-time model — A
- No GPU profiling possible (AIOB needs a GPU); FLOP model `gen_compute.py`, efficiency 0.5 fixed **before** the runs (decision entry 2026-11-09), H100 989 / H20 148 TFLOPS.
- Justification + sensitivity (E5) + known bias (underestimates compute → overstates bandwidth sensitivity).

### 3.4 Configurations — A (GPT-3), B (DeepSeek)
- GPT-3 table (README "Experiment configuration (GPT-3 175B replication)"): what comes from the paper vs our choices (GBS 1536 from Megatron-LM — **verify citation**; `-nv 360`; E2 at H100 / 400 Gbit/s).
- DeepSeek-V2 table (README, MoE section): TP 1, PP 4, EP 32, GBS 2304; sequence parallel forced by AICB; per-layer compute patch (why it was needed: double counting found in review).
- B: justify sweeping **EP** (E4) instead of TP for DeepSeek (TP 1 throughout) — CLAUDE.md says "TP sweeps"; explain the deviation.

## 4. Replication results — A [Implementation 20% + Evaluation 20%] (≈ 1½ pages) (R2)

### 4.1 Bandwidth (E1) — Fig. `fig_bandwidth`, `fig_breakdown`
- Table: ours vs paper (8.0% / 4.1% H100; 1.4% / 0.7% H20 vs 19%, 11% / 6%). Use B's `docs/paper_fig10_check.md` for the H100 100→200 figure reading (label it "read from figure").
- Verdict (R2): **trend matches, magnitude does not.** Breakdown: only DP sync depends on `-nic`; savings 0.641 s then 0.320 s.

### 4.2 Why the magnitude differs (R2: ruling out our own mistakes)
- Checks of our own setup: SimAI's bundled example reproduced (smoke test); unit sanity check (≈420 TFLOPS/GPU); determinism (byte-identical re-runs); consistency (E2 TP8/8-GPU = E1 point); AICB TP-override bug found and avoided; DeepSeek double-counting found and fixed.
- Cause 1 — global batch not stated: E6 + `fig_gbs`; absolute saving constant, relative gain falls with GBS; paper's numbers fall between GBS 128 and 256 in our model; B's figure reading (paper ≈1.7 s per iteration vs our 8.0 s) points the same way. **Do not claim the paper used that GBS.**
- Cause 2 — PP traffic ignored by SimAI analytical: E7 diagnostic invalid, source-code evidence.
- Not the cause — efficiency assumption: E5 + `fig_efficiency` (ratio 1.89–1.95; even at 0.7 the gain is 5.5%).

### 4.3 TP size (E2) — Fig. `fig_tp`
- Matches Fig. 11: bigger hosts faster; too-large TP slower.
- Differs: TP 4 fastest because memory is not modelled; caption's "larger than 4" read both ways.

## 5. Update: DeepSeek-style MoE — B [Evaluation 20%] (≈ 1½ pages) (R5)

- ⚠ Expectation stated **before** results (write this paragraph now): EP all-to-all is per layer and crosses hosts, so MoE iteration time should depend more on `-nic` than GPT-3's once-per-iteration DP sync.
- ⚠ E3 bandwidth sweep vs E1: `fig_bandwidth` (four curves), `fig_breakdown` (EP all-to-all share). Does 100→200 still give ~2× the gain of 200→400?
- ⚠ E4 EP size × GPUs per host: `fig_ep`. Which design choices change?
- ⚠ E8 GBS sensitivity: `fig_gbs_moe`. Address the confound: GPT-3 GBS 1536 (96 micro batches / pipeline) vs DeepSeek 2304 (9) — compare with E6.
- ⚠ E5 DeepSeek part: robustness to the efficiency assumption.
- Answer explicitly: **do the same design choices still hold?**
- Balanced-expert limitation (R5): AICB splits tokens evenly; skew makes the all-to-all uneven (hot experts → stragglers), so real gains from bandwidth could be larger or smaller; we cannot quantify it in this setup.

## 6. Limitations and threats to validity — A+B (≈ ½ page)

Start from the experiment-log entry "known limitations of the E1–E6 configuration":
FLOP-model compute (no GPU measurement); `-nv 360` assumed; PP traffic ignored; memory not modelled; GBS and E2 GPU/bandwidth chosen by us; balanced experts (MoE); analytical mode only (no congestion; packet-level ns-3 mode not used).

## 7. Conclusion — A+B (¼ page)

- One sentence each: replication verdict, explanation of the gap, ⚠ MoE answer, what a cluster designer should take away.

## Teamwork statement — A+B (short paragraph) [Teamwork 5%]

- Who did what (A: SimAI setup, replication E1/E2/E5/E6, root-cause analysis, demo; B: AICB/DeepSeek workload, sweep and plotting scripts, MoE E3/E4/E8, figure reading of the paper).

## AI-use statement — A+B (R6)

- Which tools were used and for what (code, debugging, writing help); what the team verified itself; that all numbers come from committed runs.

## References

- SimAI (NSDI'25), ASTRA-sim 2.0, vTrain, Daydream, AICB, Megatron-LM (Narayanan et al., SC'21 — verify GBS 1536 and the ~50%-of-peak figure), DeepSeek-V2, GPT-3.

## Appendix: Supplementary Material (R3)

- Step-by-step re-run instructions: copy README "Quick start" + "Reproducing all results" (commands, runtimes, figure ↔ experiment table).
- Exact versions: SimAI `a57d765`, SimCCL `fd7cd57`, AICB `23eec3c` + patch, Python packages (`requirements.txt`), final repo commit/tag.
- Pointer to `docs/experiment_log.md` for every run and decision.

---

## Figures and tables checklist

| Item | Source | Status |
|---|---|---|
| Fig: pipeline diagram | mid-demo slide 3 | redraw for the paper |
| Fig: bandwidth speedup | `plots/fig_bandwidth.pdf` | GPT done; ⚠ needs E3 |
| Fig: time breakdown | `plots/fig_breakdown.pdf` | GPT done; ⚠ needs E3 |
| Fig: GBS sensitivity | `plots/fig_gbs.pdf` | done |
| Fig: TP sweep | `plots/fig_tp.pdf` | done |
| Fig: EP sweep | `plots/fig_ep.pdf` | ⚠ needs E4 |
| Fig: MoE GBS | `plots/fig_gbs_moe.pdf` | ⚠ needs E3 + E8 |
| Fig: efficiency sensitivity | `plots/fig_efficiency.pdf` | GPT done; ⚠ needs E5-DeepSeek |
| Table: ours vs paper | `plots/tables.md` + paper text | done |
| Table: positioning | proposal Table 1 | extend to 5 papers |
| Table: configurations | README | done |
