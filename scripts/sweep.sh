#!/usr/bin/env bash
# TODO: bandwidth x TP sweep (placeholder)
# Plan:
#   for model in gpt3_175b deepseek_moe; do
#     for tp in 1 2 4 8; do                 # each TP needs its own AICB-generated workload
#       for nic in 25 50 100 200 400; do    # per-GPU NIC busbw (GB/s)
#         scripts/run_analytical.sh ${model}_tp${tp}_nic${nic} workloads/${model}/tp${tp}.txt \
#           -g <N> -g_p_s 8 -n_p_s 8 -nv <NVLink GB/s> -nic ${nic}
#       done
#     done
#   done
echo "sweep.sh: not implemented yet" >&2; exit 1
