# SimAI analytical 使用笔记

基于 SimAI `a57d765`。

## 编译

- 只需要嵌套子模块 `SimCCL`。`astra-sim-alibabacloud/astra-sim/system/Sys.hh` 里有 `#include "SimCCL/mock/MockNcclChannel.h"`。
- `ns-3-alibabacloud`、`SimAI-CLEM` 和 SimAI 内部的 `aicb` 在 analytical 模式下都用不到。
- `scripts/build.sh -c analytical` 不检查 make 的返回值，所以编译失败时它也返回 0，还会创建一个悬空的符号链接。

## 运行时依赖当前目录

源码里写死了两处相对路径：

| 用途 | 定义位置 | 路径 |
|---|---|---|
| 带宽系数表 | `astra-sim/system/calbusbw.h` | `astra-sim-alibabacloud/inputs/ratio/{nic,nvlink,ata}_ratio.csv` |
| 输出 | `network_frontend/analytical/AnalyticalAstra.cc` | `./results/<-r 前缀>EndToEnd.csv` |

找不到系数表时，程序会在打印完 ring 信息后抛出 `std::runtime_error("Failed to open file")`，并以 134（SIGABRT）退出。

`scripts/run_analytical.sh` 的做法是在 `raw/<exp>/<ts>/` 里临时创建一个符号链接 `astra-sim-alibabacloud -> third_party/SimAI/astra-sim-alibabacloud`，运行结束后删除。

## 输出 CSV

`results/<prefix>EndToEnd.csv`：

- 第 1–2 行是汇总：`Expose DP comm, Expose DP_EP comm, Expose TP comm, Expose_EP_comm, Expose_PP_comm, bubble time, total comp, total exposed comm, Total time`，每一项后面带占总时间的百分比。
- 第 3 行起是逐层明细：每层的 fwd/wg/ig 计算时间、暴露的通信时间、总通信时间，以及 algbw/busbw。
- **时间单位**：示例里汇总行的 `total comp = 4542795`，stdout 最后打印 `all passes finished at time: 4542800844`，两者相差约 1000 倍。所以 CSV 的单位**很可能是 μs**，stdout 是 ns。正式分析之前还需要对照源码确认。

## 带宽参数

- 当前版本不解析 `-busbw <yaml>`。busbw 由 `-nv`、`-nic`、`-n_p_s` 加上内置的系数表自动计算。
- 示例输出里 DP 通信的 busbw 是 48.50，等于 `-nic`；embedding（机内）的 busbw 是 360，等于 `-nv`。这说明 `-nic` 和 `-nv` 是直接作为 busbw 使用的。
