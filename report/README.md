# Final report (LaTeX)

`paper.tex` (+ `bibs.bib`) uses the course template's preamble unchanged. Outline and section owners: `docs/report_outline.md`.

## Build

```bash
cd report && latexmk -pdf paper.tex
```

Needs a TeX Live with `libertine`, `zi4` (inconsolata), `tikz`, `booktabs`. On Overleaf, upload `report/` **and** `plots/` with the same relative layout (figures are loaded from `../plots/`). `paper.pdf` and LaTeX build files are git-ignored.

## How the draft works

- Open work is marked `\todo{...}` (rendered in red) with the owner, e.g. `\todo{... (B)}`. Find them with `grep -n 'todo{' report/paper.tex`.
- Each section starts with `%` comments listing what it must cover (from the outline).
- Figures come straight from `plots/*.pdf` through `\plotfig{name}`. A missing figure shows a red placeholder box. After the MoE runs, `python3 scripts/plot.py` writes `fig_ep.pdf`, `fig_gbs_moe.pdf` and adds the DeepSeek curves to `fig_bandwidth`, `fig_breakdown` and `fig_efficiency`; recompiling picks them up.
- Numbers in the text must come from `results/summary.csv` / `plots/tables.md`, and every run must be in `docs/experiment_log.md` (CLAUDE.md rules 1–2).

## Working on it together

- `git pull` before editing and push soon after, to avoid conflicts in `paper.tex`.
- Edit only your own sections/TODOs unless agreed; leave a `%` comment if you change someone else's text.
