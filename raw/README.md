# raw/

原始仿真输出，由 `scripts/run_analytical.sh` 生成，**不要手动修改**。

目录结构：`raw/<实验名>/<YYYYmmdd-HHMMSS>/`

| 文件 | 内容 |
|---|---|
| `cmd.txt` | 实际执行的完整命令 |
| `meta.txt` | 主仓库和子模块的 commit hash、主机名、退出码 |
| `stdout.log.gz` | 仿真器的 stdout/stderr（gzip 压缩，用 `zless` 查看） |
| `workload.txt` | 本次运行使用的 workload 副本 |
| `results/<实验名>-EndToEnd.csv` | SimAI 的逐层结果和汇总行 |

以上文件都会进 git。`.gitignore` 只排除 core dump 和 `*.html`（`-v` 可视化输出）。
