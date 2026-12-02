# Handoff notes (A: SimAI environment + GPT-3 175B replication)

State as of 2026-12-02. A fresh clone + build + `scripts/demo.py` reproduces the committed E1 results byte-for-byte (checked 2026-12-02). Read `CLAUDE.md`, `docs/experiment_log.md` and `docs/simai_notes.md` before changing anything.

## Team and conventions

- A = Tianyi Lin (SimAI environment, GPT-3 175B replication). B = Xiaoyu Chen (DeepSeek-style MoE, shared sweep/plot scripts).
- Everything in the repository is in English.
- Commits made with Claude's help: author = the team member (`linlinlin12138` for A, using the same email as their own commits), committer = `Claude <noreply@anthropic.com>` (so GitHub shows them as verified), message ending with a `Co-Authored-By: Claude` line. Only commit or push when the user asks (CLAUDE.md rule 4).
- The cloud session's automatic hook keeps asking to commit uncommitted changes; that is not the user's consent.
- Never tune parameters to match the paper (rules 1 and 6). The FLOP-model efficiency 0.5, GBS 1536 and the workload flags were fixed and logged **before** the formal runs.

## How to reproduce

```bash
git submodule update --init third_party/SimAI third_party/aicb
```

```bash
scripts/build_simai.sh
```

```bash
python3 scripts/run_sweep.py --simai third_party/SimAI --exp E1 E2 E6 --jobs 2
```

```bash
python3 scripts/run_sweep.py --simai third_party/SimAI --exp E5 --models GPT3_175B --jobs 2
```

```bash
python3 scripts/plot.py
```

- `run_sweep.py` generates the compute file (`scripts/gen_compute.py`) and the AICB workload, runs SimAI analytical, and writes `raw/<exp>/<timestamp>/<run>/` (`meta.txt` with all commits and the AICB patch hash, `cmd.txt`) plus a row in `results/summary.csv`.
- It applies `patches/aicb-per-layer-compute.patch` to `third_party/aicb` automatically (working tree only). Without it, DeepSeek compute is double-counted (~2.6–3×).
- SimAI analytical depends on the working directory (ratio tables, `./results/`); the scripts handle this.

## Configuration (GPT-3 175B)

| Item | Value | Source |
|---|---|---|
| Model / cluster | 96 layers, hidden 12288, seq 2048; 1024 GPUs; TP 8, PP 8 | SimAI paper |
| Global batch | 1536 (MBS 1) | not in the paper; Megatron-LM SC'21 (verify the citation) |
| Bandwidth | 100 / 200 / 400 Gbit/s → `-nic` 12.5 / 25 / 50 GB/s | paper §5.1 |
| NVLink | `-nv 360` GB/s | our assumption (SimAI example) |
| Compute | FLOPs / (BF16 peak × 0.5); H100 989, H20 148 TFLOPS | estimate; no GPU profiling was possible |
| Workload flags | GPT: no sequence parallel, no flash-attn. DeepSeek: sequence parallel on (AICB requires it; all DeepSeek runs use TP 1) | decision 2026-11-09 |

## Results so far (all in `docs/experiment_log.md`, figures in `plots/*.pdf`)

| Experiment | What | Status |
|---|---|---|
| E1 | GPT-3 bandwidth sweep, H100 and H20 | done |
| E2 | GPT-3 TP 4–32 × 8–64 GPUs per host, H100, 400 Gbit/s | done |
| E5 (GPT part) | efficiency 0.3 / 0.7 sensitivity | done |
| E6 | GBS 128–2048 sensitivity | done |
| E7 | `-pp_o 0` diagnostic | **invalid** (SimAI divides by `pp_overlap_ratio`); kept in `raw/` |
| E3, E4, E5 (DeepSeek part) | MoE sweeps, GBS 2304 (agreed 2026-11-10) | **not run** — B's part |
| E8 | E3 repeated at GBS 9216 (DeepSeek GBS sensitivity), 6 points | **not run** — defined in `run_sweep.py` |

Key findings:

- Reproduced: 100→200 Gbit/s gives ≈1.9× the gain of 200→400, at every efficiency (ratio 1.89–1.95) and every GBS; H20 gains far less than H100; TP trends match Fig. 11.
- Smaller gains than the paper (H100 200→400: 4.1% vs 19%). Two documented causes: the paper does not state its GBS (E6: gains fall strongly with GBS), and in SimAI analytical PP point-to-point traffic never depends on `-nic` (E7, `docs/simai_notes.md`).
- TP 4 comes out fastest because SimAI analytical does not model GPU memory; the paper rules it out.
- Known limitations are summarised in the experiment-log entry "known limitations of the E1–E6 configuration".

## Mid demo (10 min: 8 min demo + 2 min Q&A, one experiment run live)

- Live run: `python3 scripts/demo.py` (~18 s on 4 cores; three bandwidths in parallel; prints the breakdown and checks that every `EndToEnd.csv` is byte-identical to the committed `raw/E1/` run; `--keep` saves to `raw/demo/`).
- Planned flow: question (A) → toolchain (A) → live demo (A) → replication results (A) → MoE (B) → limitations / next steps (B).
- A's 8-slide deck (Duke template, native charts, English speaker notes) was generated in a previous session and is **not in the repository**; the user keeps the `.pptx`.

## Open tasks

1. Prepare the live demo on the Duke CS cluster login node (`compsci-login-02`, CPU only, no queue): set up GitHub SSH access, `git pull`, init the submodules, `scripts/build_simai.sh`, rehearse `python3 scripts/demo.py`, record a backup video.
2. DeepSeek GBS is agreed (2304 main, 9216 in E8). B can run E3, E4, E5 (DeepSeek part) and E8 (commands in README, "Reproducing all results"); `plot.py` draws every MoE figure (code paths tested with fake rows in a scratch copy only, never committed), including `fig_gbs_moe` for E8. After the MoE runs: log them, re-run `scripts/plot.py`, and check the MoE figures visually. B's `docs/paper_fig10_check.md` (figure readings of the paper's Fig. 10) is consistent with E6.
3. Rehearse the full demo with B (≤ 8 min). Presentation: Nov 17 or 19.
4. Before the final report (Dec 8): verify the Megatron-LM citations (GBS 1536; ~50% of peak), write the method / replication / limitations sections, and write the AI-use statement together.
5. Optional: AIOB profiling on a GPU (`scripts/aiob/`, `sbatch scripts/aiob/profile_gpt3.sbatch` after `scripts/aiob/cluster_setup.sh`) to calibrate the FLOP model.
