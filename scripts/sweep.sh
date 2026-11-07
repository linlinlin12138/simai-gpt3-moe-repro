#!/usr/bin/env bash
# TODO: bandwidth x TP sweep (placeholder)
#
# Per-GPU network bandwidth follows the SimAI paper (Section 5.1, Figure 10):
# 100 / 200 / 400 Gbit/s. SimAI_analytical's -nic takes GB/s, so:
#   100 Gbps -> -nic 12.5,  200 Gbps -> -nic 25,  400 Gbps -> -nic 50
#
# Plan:
#   for model in gpt3_175b deepseek_moe; do
#     for tp in 4 8 16; do                         # each TP needs its own AICB-generated workload
#       for bw_gbps in 100 200 400; do
#         nic=$(echo "$bw_gbps / 8" | bc -l)
#         scripts/run_analytical.sh ${model}_tp${tp}_bw${bw_gbps}g workloads/${model}/tp${tp}.txt \
#           -g 1024 -g_p_s <GPUs per host> -n_p_s <NICs per host> -nv <NVLink GB/s> -nic ${nic}
#       done
#     done
#   done
echo "sweep.sh: not implemented yet" >&2; exit 1
