# SimAI GPT-3 / MoE 复现

课程项目：用 [SimAI](https://github.com/aliyun/SimAI) 的 **analytical 模式**和 [AICB](https://github.com/aliyun/aicb) 生成的 workload，

1. 复现 **GPT-3 175B** 在不同 **per-GPU 带宽**和 **TP 大小**下的训练迭代时间；
2. 对 **DeepSeek-style MoE** workload 重复同一组实验，比较 dense 和 MoE 模型对网络带宽的敏感度。

## 依赖版本

两个上游项目以 git submodule 的形式固定在 `third_party/` 下：

| 子模块 | 上游 | 固定 commit | commit 日期 |
|---|---|---|---|
| `third_party/SimAI` | https://github.com/aliyun/SimAI | `a57d765c5478f319c5f5ab6fdc53f9cc7f461743` | 2026-09-20 |
| `third_party/aicb` | https://github.com/aliyun/aicb | `23eec3c48ca2d2d93dd888a4c7b22ab4421e782f` | 2025-12-27 |
| `third_party/SimAI/SimCCL`（SimAI 的嵌套子模块） | https://github.com/aliyun/SimCCL | `fd7cd57d16f9bd42e3ccb70911c977e18ec294b9` | 2026-08-12 |

SimCCL 的版本由 SimAI 那个 commit 决定，不需要单独固定。每次运行时，`raw/` 下的 `meta.txt` 都会记录这三个 hash。

## 目录结构

```
configs/      集群配置（cluster/）和模型配置（model/）
workloads/    AICB 生成的 workload 文件（gpt3_175b/、deepseek_moe/）
scripts/      编译、单次运行和 sweep 脚本
raw/          原始输出：raw/<实验名>/<YYYYmmdd-HHMMSS>/（见 raw/README.md）
plots/        图表（只跟踪 pdf/svg，png 被 .gitignore 排除）
docs/         笔记、报告草稿
third_party/  SimAI、AICB 子模块
```

## 环境要求

已测试的环境：

| 组件 | 版本 |
|---|---|
| OS | Ubuntu 24.04 x86_64 |
| 编译器 | g++ 13.3 |
| CMake | 3.28 |
| make / git | 系统自带 |
| Python | 3.13（暂时只给脚本用；AICB 生成 workload 的依赖 **TODO**） |

analytical 模式**不需要 GPU**，也不需要 ns-3。上游官方推荐 Ubuntu 20.04 + GCC 9.4，但上面这套更新的工具链也能编译通过。

## 快速开始

### 1. 克隆

```bash
git clone https://github.com/linlinlin12138/simai-gpt3-moe-repro.git
```

```bash
cd simai-gpt3-moe-repro
```

不需要 `--recursive`。SimAI 的嵌套子模块（ns-3、SimAI-CLEM 等）很大，analytical 模式也用不到，下面的编译脚本只会拉需要的那一个。

### 2. 编译 SimAI analytical 模式

```bash
./scripts/build_simai.sh
```

这个脚本做了三件事：

1. `git submodule update --init third_party/SimAI third_party/aicb`
2. `git -C third_party/SimAI submodule update --init SimCCL`：analytical 编译需要 `SimCCL/mock/*.h`，不初始化就会报 `fatal error: SimCCL/mock/MockNcclChannel.h: No such file or directory`
3. `cd third_party/SimAI && ./scripts/build.sh -c analytical`，然后**检查二进制是否真的生成了**

编译产物是 `third_party/SimAI/bin/SimAI_analytical`，一个符号链接，指向 `astra-sim-alibabacloud/build/...`。4 核机器上大约需要 1 分钟。

### 3. 冒烟测试

```bash
./scripts/smoke_test.sh
```

这一步用 SimAI 自带的 `example/workload_analytical.txt` 运行上游 README 里的示例命令（9216 GPU，`-nv 360 -nic 48.5`），大约 12 秒。正常的话汇总行应该是：

```
File name, Expose DP comm, Expose DP_EP comm, Expose TP comm, Expose_EP_comm, Expose_PP_comm, bubble time, total comp, total exposed comm, Total time
smoke_test-, 40332 (0.53%), 1067010 (14.14%), 326686 (4.33%), 1222811 (16.21%), 0 (0.00%), 345984 (4.59%), 4542795 (60.20%), 2656839 (35.21%), 7545619
```

参考输出已提交在 `raw/smoke_test/` 下。

## 运行一个实验

### 单次运行

```bash
scripts/run_analytical.sh <实验名> <workload 文件> [SimAI_analytical 的参数...]
```

例如（**占位**，workload 还没生成）：

```bash
scripts/run_analytical.sh gpt3_175b_tp8_nic50 workloads/gpt3_175b/tp8.txt -g 1024 -g_p_s 8 -n_p_s 8 -nv 360 -nic 50
```

输出会写到 `raw/gpt3_175b_tp8_nic50/<时间戳>/`，里面有 `cmd.txt`、`meta.txt`、`stdout.log.gz`、`workload.txt` 和 `results/*-EndToEnd.csv`。

`SimAI_analytical` 里和带宽相关的主要参数：

| 参数 | 含义 |
|---|---|
| `-g` | GPU 总数 |
| `-g_p_s` | 每台服务器的 GPU 数 |
| `-n_p_s` | 每台服务器的 NIC 数 |
| `-nv` | 机内 NVLink busbw（GB/s） |
| `-nic` | 机间 NIC busbw（GB/s），**per-GPU 带宽 sweep 主要扫这个参数** |
| `-dp_o` / `-tp_o` / `-ep_o` / `-pp_o` | 各类通信的 overlap 比例 |

> 注意：在当前固定的 SimAI 版本里，`-busbw xxx.yaml` 这种手动指定 busbw 的方式**已经不支持**（见上游 README）。带宽只能通过 `-nv`、`-nic`、`-n_p_s` 设置。

### 用 AICB 生成 workload

**TODO（占位）**：用 `third_party/aicb` 为 GPT-3 175B 和 DeepSeek-style MoE 生成不同 TP 下的 SimAI workload，放到 `workloads/<model>/`。命令和模型配置会记录在 `configs/model/`。

### 参数 sweep

**TODO（占位）**：`scripts/sweep.sh`，遍历 {模型} × {TP} × {per-GPU NIC 带宽}。

### 画图

**TODO（占位）**：从 `raw/*/*/results/*-EndToEnd.csv` 汇总数据，在 `plots/` 下生成图表。

## 已知问题

在固定版本上遇到的上游问题，详见 [docs/simai_notes.md](docs/simai_notes.md)：

- 上游 `scripts/build.sh` **编译失败时也返回 0**，并留下一个悬空的 `bin/SimAI_analytical` 符号链接。用 `scripts/build_simai.sh` 编译可以避免这个问题。
- `SimAI_analytical` 依赖**当前工作目录**：它从 `./astra-sim-alibabacloud/inputs/ratio/*.csv` 读取带宽系数表，结果写到 `./results/`。如果不在 SimAI 根目录下运行，会出现 `terminate called ... Failed to open file`。`scripts/run_analytical.sh` 已经处理好了这一点。
