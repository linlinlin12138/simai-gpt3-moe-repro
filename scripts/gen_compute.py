#!/usr/bin/env python3
"""Write an AIOB-format compute description file from a FLOP model.

AIOB normally measures kernel times on a real GPU. We have no GPU, so we
estimate each kernel's time as FLOPs / (peak_tflops * efficiency) and write
the result in the same text format AICB reads with --comp_filepath.

Times in the file are microseconds per micro-batch on one GPU, after
tensor-parallel sharding. AICB uses the "attention" sum for the attention
block and the "mlp" sum for the MLP block, and charges each layer
forward + input-grad + weight-grad, i.e. ~3x the forward time.
"""
import argparse

# Dense BF16 tensor-core peak, TFLOPS (vendor datasheets, no sparsity).
GPU_PEAK_TFLOPS = {"A100": 312.0, "H100": 989.0, "H20": 148.0}
# HBM bandwidth, TB/s, used only for the small memory-bound embedding op.
GPU_HBM_TBPS = {"A100": 2.0, "H100": 3.35, "H20": 4.0}


def gpt_flops(a):
    b, s, h, t = a.micro_batch, a.seq_length, a.hidden_size, a.tp
    ffn = a.ffn_hidden_size or 4 * h
    attn = (8 * b * s * h * h + 4 * b * s * s * h) / t
    mlp = (4 * b * s * h * ffn) / t
    logit = (2 * b * s * h * a.vocab_size) / t
    return attn, mlp, logit


def deepseek_flops(a):
    b, s, h, t = a.micro_batch, a.seq_length, a.hidden_size, a.tp
    nh = a.num_attention_heads
    qk = a.qk_nope_dim + a.qk_rope_dim
    if a.q_lora_rank > 0:
        q = 2 * b * s * h * a.q_lora_rank + 2 * b * s * a.q_lora_rank * nh * qk
    else:
        q = 2 * b * s * h * nh * qk
    kv = 2 * b * s * h * (a.kv_lora_rank + a.qk_rope_dim) \
        + 2 * b * s * a.kv_lora_rank * nh * (a.qk_nope_dim + a.v_head_dim)
    core = 2 * b * s * s * nh * qk + 2 * b * s * s * nh * a.v_head_dim
    out = 2 * b * s * nh * a.v_head_dim * h
    attn = (q + kv + core + out) / t
    # SwiGLU expert = 3 matmuls. Balanced routing: each GPU processes its own
    # tokens times (topk routed + shared) experts.
    expert = 6 * b * s * h * a.ffn_hidden_size / t
    mlp = expert * (a.topk + a.n_shared_expert)
    logit = (2 * b * s * h * a.vocab_size) / t
    q_down = 2 * b * s * h * a.q_lora_rank if a.q_lora_rank > 0 else 0
    q_up = q - q_down
    kv_down = 2 * b * s * h * (a.kv_lora_rank + a.qk_rope_dim)
    kv_up = kv - kv_down
    # Exact per-layer forward FLOPs, keyed by the layer names AICB emits.
    # AICB halves "column"/"row" layer times, so those are doubled here.
    # AICB charges mlp_moelayer only fwd + input-grad (weight-grad is 1 ns),
    # so routed-expert time is scaled by 1.5 to keep fwd+bwd = 3x fwd.
    # Shared experts appear as mlp_column + mlp_row (each halved).
    per_layer = {
        "attention_linear_q_lora": q_down / t,
        "attention_q_column": 2 * q_up / t,
        "attention_linear_kv_lora": kv_down / t,
        "attention_kv_column": 2 * kv_up / t,
        "attention_o_row": 2 * (core + out) / t,
        "mlp_column": expert * a.n_shared_expert,
        "mlp_row": expert * a.n_shared_expert,
        "mlp_moelayer": 1.5 * expert * a.topk,
    }
    return attn, mlp, logit, per_layer


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", choices=["gpt", "deepseek"], required=True)
    p.add_argument("--gpu", choices=sorted(GPU_PEAK_TFLOPS), required=True)
    p.add_argument("--efficiency", type=float, default=0.5,
                   help="fraction of peak achieved by matmuls")
    p.add_argument("--tp", type=int, required=True)
    p.add_argument("--micro_batch", type=int, default=1)
    p.add_argument("--seq_length", type=int, required=True)
    p.add_argument("--hidden_size", type=int, required=True)
    p.add_argument("--ffn_hidden_size", type=int, default=0)
    p.add_argument("--num_attention_heads", type=int, required=True)
    p.add_argument("--vocab_size", type=int, default=50257)
    p.add_argument("--topk", type=int, default=8)
    p.add_argument("--n_shared_expert", type=int, default=1)
    p.add_argument("--q_lora_rank", type=int, default=1536)
    p.add_argument("--kv_lora_rank", type=int, default=512)
    p.add_argument("--qk_nope_dim", type=int, default=128)
    p.add_argument("--qk_rope_dim", type=int, default=64)
    p.add_argument("--v_head_dim", type=int, default=128)
    p.add_argument("-o", "--out", required=True)
    a = p.parse_args()

    if a.model == "gpt":
        attn, mlp, logit = gpt_flops(a)
        per_layer = {}
    else:
        attn, mlp, logit, per_layer = deepseek_flops(a)
    flops_per_us = GPU_PEAK_TFLOPS[a.gpu] * 1e12 * a.efficiency / 1e6
    emb_us = 2 * a.micro_batch * a.seq_length * a.hidden_size / (GPU_HBM_TBPS[a.gpu] * 1e6)

    sections = {
        "Emb": emb_us,
        "atten_total": attn / flops_per_us,
        "mlp_total": mlp / flops_per_us,
        "logit_time": logit / flops_per_us,
        # optimizer step; small next to the layers, kept nonzero
        "param_time": 100.0,
    }
    # needs patches/aicb-per-layer-compute.patch
    sections.update({f"L_{k}": v / flops_per_us for k, v in per_layer.items()})
    with open(a.out, "w") as f:
        f.write("train_iter:1\n")
        for name, us in sections.items():
            v = max(1, round(us))
            f.write(f"{name}:\n    time_gpu_max: {v}\n    time_gpu_min: {v}\n    time_gpu_avg: {v}\n")
    print(f"{a.out}: " + ", ".join(f"{k}={max(1, round(v))}us" for k, v in sections.items()))


if __name__ == "__main__":
    main()
