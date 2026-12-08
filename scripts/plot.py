#!/usr/bin/env python3
"""Make the report figures and tables from results/summary.csv.

Usage: python3 scripts/plot.py          -> plots/*.pdf|png, plots/tables.md
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "plots")
# Validated categorical order (blue, orange, aqua, yellow); markers add a
# second channel so identity never rests on color alone.
C = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100"]
M = ["o", "s", "^", "D"]
INK, MUTED, GRID = "#1f1f1e", "#6b6a64", "#e4e3de"

plt.rcParams.update({
    "font.size": 8, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.6, "axes.spines.top": False,
    "axes.spines.right": False, "lines.linewidth": 2, "lines.markersize": 5,
    "legend.frameon": False, "figure.dpi": 150,
})
SINGLE = (3.4, 2.3)   # one column of the two-column template


def compute_note(d):
    """Footnote naming the compute-time source actually used by the plotted rows."""
    effs = ", ".join(f"{e:g}" for e in sorted(d["eff"].unique()))
    return f"compute: FLOP-model estimate, eff={effs} (preliminary; not AIOB-measured)"


def save(fig, name, d):
    fig.tight_layout()
    fig.text(0.01, 0.005, compute_note(d), fontsize=5.5, color=MUTED)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), bbox_inches="tight")
    plt.close(fig)


def short(m):
    return {"GPT3_175B": "GPT-3 175B", "DeepSeekV2_236B": "DeepSeek-V2"}[m]


def fig_bandwidth(df, tables):
    d = df[df.exp.isin(["E1", "E3"])].copy()
    fig, ax = plt.subplots(figsize=SINGLE)
    rows, ends = [], []
    for i, ((m, g), s) in enumerate(d.groupby(["model", "gpu"], sort=False)):
        s = s.sort_values("bw_gbps")
        base = s.iter_us.iloc[0]
        sp = base / s.iter_us
        ax.plot(s.bw_gbps, sp, color=C[i], marker=M[i], label=f"{short(m)}, {g}")
        ends.append([sp.iloc[-1], sp.iloc[-1], s.bw_gbps.iloc[-1], C[i]])
        t = s.iter_us.values / 1e6
        rows.append(f"| {short(m)} | {g} | {t[0]:.2f} | {t[1]:.2f} | {t[2]:.2f} | "
                    f"{(t[0] / t[1] - 1) * 100:.1f}% | {(t[1] / t[2] - 1) * 100:.1f}% |")
    # end-of-line labels: push apart labels that would overlap (in data units)
    ends.sort(key=lambda e: e[0])
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * 0.06
    for k in range(1, len(ends)):
        ends[k][1] = max(ends[k][1], ends[k - 1][1] + gap)
    for val, ypos, x, col in ends:
        ax.annotate(f"{val:.2f}x", (x, val), xytext=(x * 1.04, ypos), textcoords="data",
                    va="center", color=col, fontsize=7)
    ax.set_xscale("log", base=2)
    ax.set_xticks([100, 200, 400], ["100", "200", "400"])
    ax.set_xlim(85, 560)
    ax.set_xlabel("Per-GPU network bandwidth (Gbit/s)")
    ax.set_ylabel("Speedup over 100 Gbit/s")
    ax.legend(loc="upper left")
    save(fig, "fig_bandwidth", d)
    tables.append("### Iteration time vs per-GPU bandwidth (E1, E3)\n\n"
                  "| Model | GPU | 100G (s) | 200G (s) | 400G (s) | 100→200 gain | 200→400 gain |\n"
                  "|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")


def fig_breakdown(df, tables):
    d = df[df.exp.isin(["E1", "E3"]) & (df.gpu == "H100")].copy()
    parts = [("comp_us", "Compute"), ("tp_us", "TP comm"), ("dp_all", "DP comm"),
             ("ep_us", "EP all-to-all"), ("other", "PP + bubble")]
    d["dp_all"] = d.dp_us + d.dp_ep_us
    d["other"] = d.pp_us + d.bubble_us
    fig, ax = plt.subplots(figsize=SINGLE)
    labels, x = [], 0
    pos = []
    for m, s in d.groupby("model", sort=False):
        for _, r in s.sort_values("bw_gbps").iterrows():
            bottom = 0
            for j, (k, _) in enumerate(parts):
                v = r[k] / 1e6
                ax.bar(x, v, bottom=bottom, width=0.7, color=(C + ["#9a9990"])[j],
                       edgecolor="white", linewidth=1)
                bottom += v
            pos.append(x)
            labels.append(f"{int(r.bw_gbps)}")
            x += 1
        ax.annotate(short(m), (x - 2, 0), xycoords=("data", "axes fraction"),
                    xytext=(0, -24), textcoords="offset points", ha="center", color=INK)
        x += 0.6
    ax.set_xticks(pos, labels)
    ax.set_ylabel("Time per iteration (s)")
    ax.set_xlabel("Per-GPU bandwidth (Gbit/s)", labelpad=16)
    ax.grid(axis="x", visible=False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=(C + ["#9a9990"])[j]) for j in range(len(parts))]
    ax.legend(handles, [p[1] for p in parts], ncol=3, loc="lower center",
              bbox_to_anchor=(0.5, 1.0), fontsize=7)
    save(fig, "fig_breakdown", d)
    rows = []
    for _, r in d.sort_values(["model", "bw_gbps"]).iterrows():
        tot = r.iter_us
        rows.append(f"| {short(r.model)} | {int(r.bw_gbps)} | " + " | ".join(
            f"{r[k] / tot * 100:.1f}%" for k, _ in parts) + " |")
    tables.append("### Time breakdown, H100 (exposed communication)\n\n"
                  "| Model | Gbit/s | " + " | ".join(p[1] for p in parts) + " |\n"
                  "|---|---|" + "---|" * len(parts) + "\n" + "\n".join(rows) + "\n")


def fig_parallel(df, tables, exp, col, xlabel, name):
    d = df[df.exp == exp]
    bws = sorted(d.bw_gbps.unique())
    fig, axes = plt.subplots(1, len(bws), figsize=(SINGLE[0] * len(bws) / 1.4, SINGLE[1]),
                             sharey=True, squeeze=False)
    rows = []
    for ax, bw in zip(axes[0], bws):
        for i, (g, s) in enumerate(d[d.bw_gbps == bw].groupby("gps")):
            s = s.sort_values(col)
            ax.plot(s[col], s.iter_us / 1e6, color=C[i], marker=M[i], label=f"{g} GPUs/host")
            best = s.loc[s.iter_us.idxmin()]
            rows.append(f"| {bw} | {g} | " + ", ".join(
                f"{int(a)}: {b / 1e6:.2f}" for a, b in zip(s[col], s.iter_us)) +
                f" | {int(best[col])} |")
        if col == "tp" and (d[col] <= 4).any():
            # SimAI paper, Fig. 11 caption: GPT-3 175B needs TP "larger than 4" (GPU memory).
            # SimAI analytical does not model memory, so TP 4 runs but may be infeasible.
            ax.axvspan(2 ** 1.5, 2 ** 2.5, color=GRID, alpha=0.7, zorder=0, lw=0)
            ax.text(4, ax.get_ylim()[1], "TP 4: may not\nfit in memory\n(not modelled)",
                    ha="center", va="top", fontsize=5.5, color=MUTED)
        ax.set_xscale("log", base=2)
        ticks = sorted(d[col].unique())
        ax.set_xticks(ticks, [str(t) for t in ticks])
        ax.set_xticks([], minor=True)
        ax.set_xlim(min(ticks) / 2 ** 0.6, max(ticks) * 2 ** 0.3)
        ax.set_xlabel(xlabel)
        if len(bws) > 1:
            ax.set_title(f"{bw} Gbit/s per GPU", color=INK, fontsize=8)
    axes[0][0].set_ylabel("Iteration time (s)")
    if col == "tp":
        axes[0][0].legend(loc="upper left", bbox_to_anchor=(0.33, 1.0), fontsize=6.5)
    else:
        h, l = axes[0][0].get_legend_handles_labels()
        fig.legend(h, l, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=len(l), fontsize=7)
    save(fig, name, d)
    tables.append(f"### {exp}: iteration time (s) by {col.upper()} and host size\n\n"
                  f"| Gbit/s | GPUs/host | {col.upper()}: time (s) | best {col.upper()} |\n"
                  "|---|---|---|---|\n" + "\n".join(rows) + "\n")


def fig_gbs(df, tables):
    base = df[(df.exp == "E1") & (df.gbs == 1536)]
    d = pd.concat([df[df.exp == "E6"], base])
    fig, axes = plt.subplots(1, 2, figsize=(SINGLE[0] * 1.5, SINGLE[1]), sharey=True)
    rows = []
    # Values reported in the SimAI paper, Section 5.1.
    paper = {"H100": {"200→400": 19}, "H20": {"100→200": 11, "200→400": 6}}
    for ax, g in zip(axes, ["H100", "H20"]):
        s = d[d.gpu == g]
        p = s.pivot_table(index="gbs", columns="bw_gbps", values="iter_us")
        g1 = (p[100] / p[200] - 1) * 100
        g2 = (p[200] / p[400] - 1) * 100
        ax.plot(p.index, g1, color=C[0], marker=M[0], label="100→200 Gbit/s")
        ax.plot(p.index, g2, color=C[1], marker=M[1], label="200→400 Gbit/s")
        for k, v in paper[g].items():
            ax.axhline(v, color=C[0] if k.startswith("100") else C[1], ls="--", lw=1)
            ax.text(p.index.max(), v, f"paper: {v}%", va="bottom", ha="right",
                    color=C[0] if k.startswith("100") else C[1], fontsize=6.5)
        if 1536 in p.index:   # our main configuration (team decision)
            ax.axvline(1536, color=MUTED, ls=":", lw=1)
            ax.text(1536, ax.get_ylim()[1], "our GBS ", rotation=90, va="top", ha="right",
                    color=MUTED, fontsize=6.5)
        ax.set_xscale("log", base=2)
        ticks = [n for n in p.index if n != 1536]  # 1536 sits too close to 2048; marked by the dotted line
        ax.set_xticks(ticks, [str(i) for i in ticks])
        ax.set_xticks([], minor=True)
        ax.set_xlabel("Global batch size (sequences)")
        ax.set_title(g, color=INK, fontsize=8)
        for n in p.index:
            rows.append(f"| {g} | {n} | {g1[n]:.1f}% | {g2[n]:.1f}% |")
    axes[0].set_ylabel("Iteration-time gain (%)")
    axes[1].legend(loc="upper left")    # H20 panel: empty above the curves, clear of the GBS marker
    save(fig, "fig_gbs", d)
    tables.append("### GPT-3 175B bandwidth gains vs global batch size (E6 + E1)\n\n"
                  "| GPU | Global batch | 100→200 | 200→400 |\n|---|---|---|---|\n"
                  + "\n".join(rows) + "\n")


def fig_eff(df, tables):
    d = df[df.exp.isin(["E1", "E3", "E5"]) & (df.gpu == "H100")]
    rows = []
    fig, ax = plt.subplots(figsize=SINGLE)
    for i, (m, s) in enumerate(d.groupby("model", sort=False)):
        p = s.pivot_table(index="eff", columns="bw_gbps", values="iter_us")
        sp = p[100] / p[400]
        ax.plot(p.index, sp, color=C[i], marker=M[i], label=short(m))
        for e in p.index:
            rows.append(f"| {short(m)} | {e} | {(p[100][e] / p[200][e] - 1) * 100:.1f}% | "
                        f"{(p[200][e] / p[400][e] - 1) * 100:.1f}% |")
    ax.set_xlabel("Assumed matmul efficiency (fraction of peak)")
    ax.set_ylabel("Speedup, 100 → 400 Gbit/s")
    ax.legend()
    save(fig, "fig_efficiency", d)
    tables.append("### Sensitivity to the compute-efficiency assumption, H100 (E5)\n\n"
                  "| Model | Efficiency | 100→200 | 200→400 |\n|---|---|---|---|\n"
                  + "\n".join(rows) + "\n")


def fig_gbs_moe(df, tables):
    """E8: DeepSeek-V2 bandwidth gains at the main GBS (2304, from E3) vs GBS 9216 (E8)."""
    d = df[df.exp.isin(["E3", "E8"]) & (df.model == "DeepSeekV2_236B")]
    gpus = [g for g in ["H100", "H20"] if g in set(d.gpu)]
    fig, axes = plt.subplots(1, len(gpus), figsize=(SINGLE[0] * 1.5, SINGLE[1]), sharey=True, squeeze=False)
    rows = []
    gbs_list = sorted(d.gbs.unique())
    width = 0.8 / len(gbs_list)
    for ax, g in zip(axes[0], gpus):
        p = d[d.gpu == g].pivot_table(index="gbs", columns="bw_gbps", values="iter_us")
        for j, n in enumerate(gbs_list):
            g1 = (p.loc[n, 100] / p.loc[n, 200] - 1) * 100
            g2 = (p.loc[n, 200] / p.loc[n, 400] - 1) * 100
            xs = [k + (j - (len(gbs_list) - 1) / 2) * width for k in range(2)]
            label = f"GBS {n}" + (" (main)" if n == 2304 else "")
            bars = ax.bar(xs, [g1, g2], width=width * 0.95, color=C[j], label=label)
            for b, v in zip(bars, [g1, g2]):
                ax.annotate(f"{v:.1f}%", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2),
                            textcoords="offset points", ha="center", va="bottom", fontsize=6.5, color=INK)
            rows.append(f"| {g} | {n} | {p.loc[n, 100] / 1e6:.2f} | {p.loc[n, 200] / 1e6:.2f} | "
                        f"{p.loc[n, 400] / 1e6:.2f} | {g1:.1f}% | {g2:.1f}% |")
        ax.set_xticks([0, 1], ["100→200", "200→400"])
        ax.set_xlabel("Bandwidth step (Gbit/s)")
        ax.set_title(f"DeepSeek-V2, {g}", color=INK, fontsize=8)
        ax.grid(axis="x", visible=False)
    axes[0][0].set_ylabel("Iteration-time gain (%)")
    axes[0][-1].legend(loc="upper right")   # H20 panel: empty above its short bars
    save(fig, "fig_gbs_moe", d)
    tables.append("### DeepSeek-V2 bandwidth gains vs global batch size (E3 + E8)\n\n"
                  "| GPU | Global batch | 100G (s) | 200G (s) | 400G (s) | 100→200 | 200→400 |\n"
                  "|---|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    df = pd.read_csv(os.path.join(ROOT, "results", "summary.csv"))
    tables = ["# Result tables (generated by scripts/plot.py)\n"]
    have = set(df.exp)
    if "E1" in have:          # adds DeepSeek (E3) curves once they exist
        fig_bandwidth(df, tables)
        fig_breakdown(df, tables)
    if "E2" in have:
        fig_parallel(df, tables, "E2", "tp", "Tensor-parallel size", "fig_tp")
    if "E4" in have:
        fig_parallel(df, tables, "E4", "ep", "Expert-parallel size", "fig_ep")
    if {"E1", "E6"} <= have:
        fig_gbs(df, tables)
    if {"E1", "E5"} <= have:  # adds DeepSeek once E3/E5 MoE rows exist
        fig_eff(df, tables)
    if {"E3", "E8"} <= have:
        fig_gbs_moe(df, tables)
    with open(os.path.join(OUT, "tables.md"), "w") as f:
        f.write("\n".join(tables))
    print("figures in", OUT)


if __name__ == "__main__":
    main()
