"""Check that this machine can run AICB's AIOB kernel profiling (Megatron / GPT path).

Run inside the GPU environment:  python scripts/aiob/check_env.py
Exits non-zero if anything required is missing.
"""
import importlib
import sys

ok = True


def check(label, fn):
    global ok
    try:
        msg = fn()
        print(f"[ OK ] {label}" + (f": {msg}" if msg else ""))
    except Exception as e:  # noqa: BLE001
        ok = False
        print(f"[FAIL] {label}: {type(e).__name__}: {e}")


def torch_info():
    import torch
    assert torch.cuda.is_available(), "torch.cuda.is_available() is False"
    p = torch.cuda.get_device_properties(0)
    return (f"torch {torch.__version__}, CUDA {torch.version.cuda}, "
            f"GPU '{p.name}', sm_{p.major}{p.minor}, {p.total_memory / 2**30:.0f} GiB")


def bf16_matmul():
    import torch
    a = torch.randn(4096, 4096, device="cuda", dtype=torch.bfloat16)
    (a @ a).sum().item()
    return "bf16 GEMM ran"


check("torch + CUDA device", torch_info)
check("bf16 GEMM on device", bf16_matmul)
check("apex FastLayerNormFN (apex --fast_layer_norm)",
      lambda: importlib.import_module("apex.contrib.layer_norm.layer_norm").FastLayerNormFN and "")
check("scaled_upper_triang_masked_softmax_cuda (apex --cuda_ext)",
      lambda: importlib.import_module("scaled_upper_triang_masked_softmax_cuda") and "")
check("einops", lambda: importlib.import_module("einops") and "")
check("numpy", lambda: importlib.import_module("numpy") and "")
try:
    importlib.import_module("flash_attn")
    print("[info] flash_attn available (not required; we profile without --use_flash_attn)")
except Exception:  # noqa: BLE001
    print("[info] flash_attn not installed (not required)")

print("\nALL REQUIRED CHECKS PASSED" if ok else "\nSOME REQUIRED CHECKS FAILED — see scripts/aiob/README.md")
sys.exit(0 if ok else 1)
