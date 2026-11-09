#!/usr/bin/env python3
"""Live demo: GPT-3 175B on 1024 H100s at 100 / 200 / 400 Gbit/s per GPU.

Runs the two E1 points again (AICB workload generation + SimAI analytical),
prints the time breakdown, and checks that the results are identical to the
committed ones in raw/E1/ (the simulator is deterministic).

Usage (from the repository root, after scripts/build_simai.sh):
    python3 scripts/demo.py                  # outputs to a temp dir, nothing written to the repo
    python3 scripts/demo.py --keep           # also keep outputs in raw/demo/<timestamp>/
    python3 scripts/demo.py --bw 100 400     # fewer points (default: 100 200 400)
"""
import argparse
import csv
import filecmp
import glob
import os
import shutil
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_sweep as rs  # noqa: E402  (shared pipeline: compute file -> AICB -> SimAI)

REPO = rs.ROOT
KEYS = ["dp_us", "dp_ep_us", "tp_us", "ep_us", "pp_us", "bubble_us",
        "comp_us", "exposed_comm_us", "iter_us"]
PAPER = "SimAI paper (H100, Fig. 10): 200->400 Gbit/s = 19%"


def bar(parts, total, width=50):
    """One-line stacked bar: C = compute, T = TP comm, D = DP comm, . = PP + bubble."""
    out = ""
    for ch, v in parts:
        out += ch * round(width * v / total)
    return out[:width].ljust(width)


def reference(rid):
    """Committed E1 result for this run id: (EndToEnd.csv path, summary row)."""
    hits = sorted(glob.glob(os.path.join(REPO, "raw", "E1", "*", rid, "EndToEnd.csv")))
    row = None
    with open(os.path.join(REPO, "results", "summary.csv")) as f:
        for r in csv.DictReader(f):
            if r["run"] == rid:
                row = r
    return (hits[-1] if hits else None), row


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bw", type=int, nargs="+", default=[100, 200, 400], choices=[100, 200, 400])
    p.add_argument("--keep", action="store_true", help="keep outputs in raw/demo/<timestamp>/")
    a = p.parse_args()

    simai = os.path.join(REPO, "third_party", "SimAI")
    aicb = os.path.join(REPO, "third_party", "aicb")
    if not os.path.exists(os.path.join(simai, "bin", "SimAI_analytical")):
        sys.exit("SimAI_analytical not built: run scripts/build_simai.sh first")

    prov = rs.provenance(simai, aicb, rs.ensure_aicb_patch(aicb))
    tmp = tempfile.mkdtemp(prefix="simai-demo-")
    rs.ROOT = tmp  # run_sweep writes raw/<exp>/<ts>/<run>/ under ROOT; keep the repo untouched

    cfg = [rs.run(rs.GPT175, gpu="H100", bw=b) for b in a.bw]
    by_bw = {d["bw"]: d for d in cfg}
    print("=" * 72)
    print("GPT-3 175B training iteration on 1024 GPUs (SimAI analytical mode)")
    print("  TP 8, PP 8, DP 16 | global batch 1536, seq 2048 | 8 GPUs + 8 NICs per host")
    print("  compute: FLOP model, H100 peak x efficiency 0.5 (estimate, not measured)")
    print(f"  per-GPU network bandwidth: {', '.join(f'{b} Gbit/s' for b in a.bw)}")
    print(f"  repo {prov['repo'][:12]} | SimAI {prov['SimAI'][:7]} | AICB {prov['aicb'][:7]} + patch")
    print("=" * 72)
    print(f"running {len(cfg)} simulations in parallel (AICB workload generation, then SimAI)...")

    t0 = time.time()
    rows = {}
    with ThreadPoolExecutor(len(cfg)) as ex:
        futs = {ex.submit(rs.one, "E1", d, simai, aicb, prov): d for d in cfg}
        for f in as_completed(futs):
            d = futs[f]
            rows[d["bw"]] = f.result()
            print(f"  [{time.time() - t0:5.1f} s] {d['bw']} Gbit/s done")

    print()
    print("Iteration time breakdown (s)        C=compute  T=TP comm  D=DP comm  .=PP+bubble")
    scale = max(r["iter_us"] for r in rows.values()) / 1e6
    for b in a.bw:
        r = rows[b]
        s = {k: r[k] / 1e6 for k in KEYS}
        parts = [("C", s["comp_us"]), ("T", s["tp_us"]), ("D", s["dp_us"] + s["dp_ep_us"]),
                 (".", s["pp_us"] + s["bubble_us"])]
        print(f"  {b:>3} Gbit/s  {s['iter_us']:6.3f}  |{bar(parts, scale)}|")
        print(f"              compute {s['comp_us']:.3f}  TP {s['tp_us']:.3f}  "
              f"DP {s['dp_us'] + s['dp_ep_us']:.3f}  PP+bubble {s['pp_us'] + s['bubble_us']:.3f}")

    print()
    bws = sorted(a.bw)
    for lo, hi in zip(bws, bws[1:]):
        t_lo, t_hi = rows[lo]["iter_us"], rows[hi]["iter_us"]
        print(f"  {lo} -> {hi} Gbit/s: iteration {(t_lo / t_hi - 1) * 100:.1f}% faster "
              f"(saves {(t_lo - t_hi) / 1e6:.3f} s; only the DP gradient sync depends on the NIC)")
    print(f"  {PAPER}")

    print()
    print("Reproducibility check against the committed results (raw/E1/):")
    all_ok = True
    for b in a.bw:
        rid = rs.run_id("E1", by_bw[b])
        ref_csv, ref_row = reference(rid)
        new_csv = glob.glob(os.path.join(tmp, "raw", "E1", "*", rid, "EndToEnd.csv"))[0]
        same_nums = ref_row is not None and all(int(ref_row[k]) == rows[b][k] for k in KEYS)
        same_file = ref_csv is not None and filecmp.cmp(ref_csv, new_csv, shallow=False)
        ok = same_nums and same_file
        all_ok &= ok
        where = os.path.relpath(ref_csv, REPO) if ref_csv else "no committed result found"
        print(f"  {b:>3} Gbit/s: {'IDENTICAL' if ok else 'DIFFERENT'} "
              f"(summary numbers {'match' if same_nums else 'differ'}, "
              f"EndToEnd.csv {'byte-identical' if same_file else 'differs'}) vs {where}")

    if a.keep:
        dest = os.path.join(REPO, "raw", "demo", rs.TS)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copytree(os.path.join(tmp, "raw", "E1", rs.TS), dest)
        print(f"\noutputs kept in {os.path.relpath(dest, REPO)}/ (commit them, per CLAUDE.md)")
    else:
        print(f"\noutputs in {tmp} (not kept; use --keep to save them under raw/demo/)")
    print(f"total wall time {time.time() - t0:.0f} s")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
