#!/usr/bin/env python3
"""Run the study's experiment sweeps with AICB + SimAI-Analytical.

For every configuration this script
  1. writes a FLOP-based compute file (scripts/gen_compute.py),
  2. generates the training workload with AICB (third_party/aicb, with
     patches/aicb-per-layer-compute.patch applied automatically),
  3. simulates one iteration with SimAI_analytical,
  4. stores everything in raw/<exp>/<YYYYmmdd-HHMMSS>/<run>/ (meta.txt,
     cmd.txt, compute.txt, workload.txt.gz, EndToEnd.csv, log.txt.gz) and
     upserts a row in results/summary.csv.

Usage: python3 scripts/run_sweep.py --simai third_party/SimAI [--exp E1 E2] [--jobs 2]
"""
import argparse
import csv
import datetime
import hashlib
import shlex
import socket
import glob
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TS = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")  # one stamp per invocation
PATCH = os.path.join(ROOT, "patches", "aicb-per-layer-compute.patch")
PATCH_MARKER = 'current_section.startswith("L_")'

WORLD = 1024
BWS = [100, 200, 400]          # per-GPU network bandwidth, Gbit/s
NVLINK_BUSBW = 360             # GB/s, as in SimAI's own example (H100/H20 NVLink)
NIC_EFF = 1.0                  # team convention: -nic = line rate / 8 (100/200/400 Gbit/s -> 12.5/25/50 GB/s)

GPT175 = dict(model="gpt", name="GPT3_175B", layers=96, hidden=12288, heads=96,
              ffn=0, vocab=50257, seq=2048, gbs=1536, pp=8)
DSV2 = dict(model="deepseek", name="DeepSeekV2_236B", layers=60, hidden=5120, heads=128,
            ffn=1536, vocab=102400, seq=4096, gbs=2304, pp=4,
            experts=160, topk=6, shared=2, dense_layers=1, q_lora=1536, kv_lora=512)


def run(cfg, **kw):
    d = dict(cfg)
    d.update(kw)
    d.setdefault("tp", 8 if d["model"] == "gpt" else 1)
    d.setdefault("ep", 1)
    d.setdefault("gpu", "H100")
    d.setdefault("eff", 0.5)
    d.setdefault("bw", 400)
    d.setdefault("gps", 8)     # GPUs per host = NVLink domain size
    d.setdefault("pp_o", 1)    # SimAI -pp_o: PP comm overlap ratio (SimAI default 1 = fully hidden)
    return d


def experiments():
    E = {}
    # E1  Replication of SimAI 5.1: iteration time vs per-GPU bandwidth.
    E["E1"] = [run(GPT175, gpu=g, bw=b) for g in ["H100", "H20"] for b in BWS]
    # E2  Replication of SimAI 5.2: TP size vs host size (TP <= GPUs per host).
    #     TP 1 and 2 are excluded: the paper notes GPT-3 175B does not fit with TP < 4
    #     (team decision 2026-11-09). TP must also divide the 96 heads and 1024 GPUs.
    E["E2"] = [run(GPT175, tp=t, gps=g) for g in [8, 16, 32, 64]
               for t in [4, 8, 16, 32] if t <= g]
    # E3  Update: same bandwidth sweep for the MoE model.
    E["E3"] = [run(DSV2, ep=32, gpu=g, bw=b) for g in ["H100", "H20"] for b in BWS]
    # E4  Update: MoE analogue of E2, EP size vs host size, at each bandwidth.
    E["E4"] = [run(DSV2, ep=e, gps=g, bw=b) for b in BWS for g in [8, 16, 32, 64]
               for e in [8, 16, 32]]
    # E5  Sensitivity of E1/E3 to the assumed compute efficiency (H100).
    E["E5"] = [run(c, ep=(32 if c is DSV2 else 1), eff=f, bw=b)
               for c in [GPT175, DSV2] for f in [0.3, 0.7] for b in BWS]
    # E6  The paper does not state its global batch size; fewer micro-batches
    #     per iteration means more DP gradient traffic per unit of compute.
    E["E6"] = [run(GPT175, gpu=g, gbs=n, bw=b) for g in ["H100", "H20"]
               for n in [128, 256, 512, 1024, 2048] for b in BWS]
    # E7  Diagnostic for the E1 discrepancy: expose PP point-to-point traffic
    #     (-pp_o 0) instead of SimAI's default full overlap. Not a main result.
    E["E7"] = [run(GPT175, gpu=g, bw=b, pp_o=0) for g in ["H100", "H20"] for b in BWS]
    # E8  Sensitivity of E3 to the DeepSeek global batch size (team decision
    #     2026-11-10): main results use GBS 2304; one extra GBS of 9216 (4x).
    #     DP = 1024 / (TP 1 x PP 4) = 256, so 2304 -> 9 and 9216 -> 36 micro batches.
    E["E8"] = [run(DSV2, ep=32, gpu=g, gbs=9216, bw=b) for g in ["H100", "H20"] for b in BWS]
    return E


def run_id(exp, d):
    s = f"{exp}_{d['name']}_{d['gpu']}_e{d['eff']}_tp{d['tp']}_ep{d['ep']}_gps{d['gps']}_gbs{d['gbs']}_bw{d['bw']}"
    if d["pp_o"] != 1:
        s += f"_ppo{d['pp_o']}"
    return s.replace(".", "p")


def sh(cmd, cwd, log):
    with open(log, "a") as f:
        f.write("$ " + " ".join(cmd) + "\n")
        f.flush()
        r = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}), see {log}")


def git_rev(path):
    r = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def ensure_aicb_patch(aicb):
    """Apply the per-layer compute patch to the AICB checkout (idempotent).

    Without it AICB adds the L_* per-layer times of gen_compute.py into the
    attention/MLP totals (DeepSeek compute double-counted, ~2.6-3x)."""
    utils = os.path.join(aicb, "utils", "utils.py")
    if PATCH_MARKER not in open(utils).read():
        subprocess.run(["git", "-C", aicb, "apply", PATCH], check=True)
    if PATCH_MARKER not in open(utils).read():
        sys.exit(f"AICB patch not applied: {PATCH}")
    return hashlib.sha256(open(PATCH, "rb").read()).hexdigest()[:12]


def provenance(simai, aicb, patch_sha):
    dirty = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--", ".", ":!raw", ":!results"],
                           capture_output=True, text=True).stdout.strip()
    return {
        "timestamp": TS,
        "host": socket.gethostname(),
        "repo": git_rev(ROOT) + (" (dirty)" if dirty else ""),
        "SimAI": git_rev(simai),
        "SimCCL": git_rev(os.path.join(simai, "SimCCL")),
        "aicb": git_rev(aicb),
        "aicb_patch": f"patches/aicb-per-layer-compute.patch sha256:{patch_sha}",
    }


def one(exp, d, simai, aicb, prov):
    rid = run_id(exp, d)
    out = os.path.join(ROOT, "raw", exp, TS, rid)
    os.makedirs(out, exist_ok=True)
    log = os.path.join(out, "log.txt")
    open(log, "w").close()
    cmds = []

    comp = os.path.join(out, "compute.txt")
    c = [sys.executable, os.path.join(HERE, "gen_compute.py"), "--model", d["model"],
         "--gpu", d["gpu"], "--efficiency", str(d["eff"]), "--tp", str(d["tp"]),
         "--seq_length", str(d["seq"]), "--hidden_size", str(d["hidden"]),
         "--num_attention_heads", str(d["heads"]), "--vocab_size", str(d["vocab"]), "-o", comp]
    if d["model"] == "deepseek":
        c += ["--ffn_hidden_size", str(d["ffn"]), "--topk", str(d["topk"]),
              "--n_shared_expert", str(d["shared"]), "--q_lora_rank", str(d["q_lora"]),
              "--kv_lora_rank", str(d["kv_lora"])]
    sh(c, ROOT, log)
    cmds.append(("repo root", c))

    # Unique model name -> unique AICB output file, safe with --jobs > 1.
    mname = rid
    g = [sys.executable, "-m", "workload_generator.SimAI_training_workload_generator",
         f"--world_size={WORLD}", f"--tensor_model_parallel_size={d['tp']}",
         f"--pipeline_model_parallel={d['pp']}", f"--global_batch={d['gbs']}",
         "--micro_batch=1", f"--num_layers={d['layers']}", f"--seq_length={d['seq']}",
         f"--hidden_size={d['hidden']}", f"--num_attention_heads={d['heads']}",
         f"--model_name={mname}", f"--vocab_size={d['vocab']}",
         f"--max_position_embeddings={d['seq']}", "--use-distributed-optimizer",
         "--aiob_enable", f"--comp_filepath={comp}"]
    if d["model"] == "gpt":
        g += ["--frame=Megatron"]
    else:
        # AICB asserts "moe must be enabled with sequence parallel". All DeepSeek
        # runs use TP=1, where sequence parallelism adds no TP communication, so
        # this does not break comparability with the GPT runs (which have no SP).
        assert d["tp"] == 1, "DeepSeek runs assume TP=1 (SP is forced on by AICB)"
        g += ["--enable_sequence_parallel"]
        g += ["--frame=DeepSeek", f"--ffn_hidden_size={d['ffn']}", "--moe_enable",
              "--moe_grouped_gemm", f"--expert_model_parallel_size={d['ep']}",
              f"--num_experts={d['experts']}", f"--moe_router_topk={d['topk']}",
              f"--n_shared_expert={d['shared']}", f"--n_dense_layers={d['dense_layers']}",
              f"--q_lora_rank={d['q_lora']}", f"--kv_lora_rank={d['kv_lora']}", "--swiglu"]
    sh(g, aicb, log)
    cmds.append(("third_party/aicb", g))
    wl = glob.glob(os.path.join(aicb, "results", "workload", f"*-{mname}-*.txt"))
    assert len(wl) == 1, wl
    workload = os.path.join(out, "workload.txt")
    shutil.move(wl[0], workload)

    nic = d["bw"] / 8 * NIC_EFF
    s = [os.path.join(simai, "bin", "SimAI_analytical"), "-w", workload, "-g", str(WORLD),
         "-g_p_s", str(d["gps"]), "-n_p_s", str(d["gps"]), "-nv", str(NVLINK_BUSBW),
         "-nic", f"{nic:g}", "-pp_o", f"{d['pp_o']:g}", "-r", rid + "-"]
    sh(s, simai, log)  # SimAI reads ratio tables relative to its root
    cmds.append(("third_party/SimAI", s))
    res = os.path.join(simai, "results", rid + "-EndToEnd.csv")
    shutil.move(res, os.path.join(out, "EndToEnd.csv"))
    # keep the workload as evidence, compressed (~10 MB -> <1 MB)
    subprocess.run(["gzip", "-f", workload], check=True)

    with open(os.path.join(out, "EndToEnd.csv")) as f:
        f.readline()
        vals = [v.strip().split(" ")[0] for v in f.readline().split(",")[1:]]
    keys = ["dp_us", "dp_ep_us", "tp_us", "ep_us", "pp_us", "bubble_us",
            "comp_us", "exposed_comm_us", "iter_us"]
    row = {"exp": exp, "run": rid, "model": d["name"], "gpu": d["gpu"], "eff": d["eff"],
           "tp": d["tp"], "pp": d["pp"], "ep": d["ep"], "gps": d["gps"], "bw_gbps": d["bw"],
           "gbs": d["gbs"], "seq": d["seq"], "pp_o": d["pp_o"]}
    row.update({k: int(v) for k, v in zip(keys, vals)})
    with open(os.path.join(out, "meta.txt"), "w") as f:
        f.write(f"experiment: {exp}\nrun: {rid}\n")
        for k, v in prov.items():
            f.write(f"{k}: {v}\n")
        for k in ["model", "gpu", "eff", "tp", "pp", "ep", "gps", "bw", "gbs", "seq", "pp_o"]:
            f.write(f"{k}: {d[k]}\n")
    with open(os.path.join(out, "cmd.txt"), "w") as f:
        for cwd, cmd in cmds:
            f.write(f"# cwd: {cwd}\n{shlex.join(cmd)}\n\n")
    subprocess.run(["gzip", "-f", log], check=True)  # SimAI logs are verbose
    print(f"{rid}: {row['iter_us'] / 1e6:.3f} s", flush=True)
    return row


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--simai", required=True, help="path to the built SimAI checkout")
    p.add_argument("--exp", nargs="*", default=None, help="subset, e.g. E1 E3")
    p.add_argument("--aicb", default=os.path.join(ROOT, "third_party", "aicb"),
                   help="AICB checkout (default: the pinned submodule)")
    p.add_argument("--models", nargs="*", default=None,
                   help="only these model names, e.g. GPT3_175B (default: all)")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    simai = os.path.abspath(a.simai)
    aicb = os.path.abspath(a.aicb)
    prov = provenance(simai, aicb, ensure_aicb_patch(aicb))
    E = experiments()
    todo = [(e, d) for e in (a.exp or E) for d in E[e]
            if a.models is None or d["name"] in a.models]
    print(f"{len(todo)} runs")
    with ThreadPoolExecutor(a.jobs) as ex:
        rows = list(ex.map(lambda t: one(t[0], t[1], simai, aicb, prov), todo))

    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    path = os.path.join(ROOT, "results", "summary.csv")
    old = []
    if os.path.exists(path):
        with open(path) as f:
            done = {r["run"] for r in rows}
            old = [r for r in csv.DictReader(f) if r["run"] not in done]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(old + rows)
    print("wrote", path)


if __name__ == "__main__":
    main()
