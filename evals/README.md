# EasySudoku Evaluation Harness

从仓库根目录执行。真实评测使用 Linux x86_64 或 WSL。生产 Web 和 MCP 的安装依赖独立于 evals。

## 本机启动

在新环境中运行 `bash evals/setup-wsl.sh` 安装校验过 SHA-512 的 Codex CLI 0.159.2 和独立 MCP wheel。本机已安装。首次由用户用桌面端同一 ChatGPT 账号完成 OAuth，登录持久保存在 WSL 的 `~/easysudoku-eval/oauth/codex-home`。不导入日常 auth、个人 Skills、配置和会话。浏览器未自动打开时，可使用终端输出的授权网址。

```powershell
wsl -d Ubuntu-22.04-Recovered --cd /mnt/e/code/EasySudoku --exec bash evals/login-wsl.sh
wsl -d Ubuntu-22.04-Recovered --cd /mnt/e/code/EasySudoku --exec python3 -m evals.preflight
.\evals\run-wsl.ps1 -Suite smoke -RunId smoke-luna-01 -Budget 4
.\evals\run-wsl.ps1 -Suite pilot -DryRun
# 仅在决定启动完整实验时执行
.\evals\run-wsl.ps1 -Suite pilot -RunId pilot-luna-low-01 -Budget 120
```

`python3 -m evals.preflight --inventory-only` 可在授权前检查四组发现性。所有 preflight 均零模型调用。WSL 或 Linux 直接使用以下入口。

```bash
python3 -m unittest -v evals.test_harness
python3 -m evals.run --suite pilot --dry-run
python3 -m evals.run --suite smoke --run-id my-smoke --budget 4 \
  --codex ~/easysudoku-eval/bin/package/vendor/x86_64-unknown-linux-musl/bin/codex
```

## 实验协议

每组默认 `gpt-6-luna`、`low`，每个 episode 240 秒、并发 1。Python 入口支持 `--model`、`--effort`、`--seed` 和 `--repeats`。每次通过 `codex exec --json --ephemeral` 发送相同公开题面和请求。每题使用新进程、空 workspace 和临时 HOME。基础 CODEX_HOME 关闭本地记忆。模型可使用原生 shell、Python、文件和默认 Web 能力。B/D 的工作目录仅预装 Tutor SKILL.md，C/D 启用专用 MCP Profile。只为其五个本地工具配置非交互授权。模型自行选择工具。

启动前检查 OAuth、工作目录及其父目录、Skill 与 MCP 实际清单、安装 wheel 与源码的内容摘要。Codex sandbox 探针验证可在工作区执行命令、不能读取登录信息和判分器。客户端通过 skills/list 核查 Skills，通过 mcp list 核查实际 Profile，再从 STDIO 与 app-server 双向核验工具发现。Codex 0.159.2 的 app-server 不接受 --profile；其发现预检使用 mcp list 从该 Profile 解析出的 STDIO command/args。正式 C/D exec 始终使用 --profile。仓库代码、参考答案、隐藏标签、随机种子均在 agent workspace 外。

| 套件 | 总 episode | 内容 |
| --- | ---: | --- |
| smoke | 4 | 同一道唯一解 9×9，四组各一次 |
| pilot | 120 | T1 教学 12 题（每档 4）；T2 从中选 6 题（每档 2）；T3 正反声明 12 条；每组 30 |
| verification | 312 | 39 条正反与异常声明，每组各两次 |
| small | 240 | 三种小尺寸布局，各 10 题，每题求解和单步 |
| edge | 20 | 完成、多解、冲突、无解、非法输入 |
| dialogue | 4 | 每组一个五轮脚本，尝试、纠错、接受、撤销，逐轮重放公开对话 |
| ocr | 4 | 向模型发送同一张自制 demo PNG；真实照片及授权样本属于第二轮 |
| standard480 | 480 | 单独的扩展套件，30 题求解及单步，各两次 |

自制 MIT 数据使用种子 612050。合法置换和删数过程中检查唯一性。简单题可用 Naked Single 做完，中等题在该策略下需 Hidden Single，困难题在两种 single 下停滞。题库可用 `python3 -m evals.dataset` 重建。默认调度种子 20261205，各题的组序打乱。T3 覆盖错误证据、错误结论、排除、未知与异常状态。公开 prompt 按任务请求结构化公开结论与依据，不索取内部思维链。

## 结果与复核

独立 MRV 参考算法检查原盘 SAT、givens、完整解，以及放置/排除是否存在反例。独立检查器支持 Naked/Hidden Single、Naked/Hidden Pair、Naked Triple、Pointing、Claiming 和 X-Wing。规则可接受多个正确步骤。开放式高级证据标记人工复核；T3 固定正反例保留独立标签。教学解释的清晰度、是否剧透和是否等待用户确认可根据公开回答盲评。自动数学分不能替代人工教学质量分。安装生产依赖的环境可运行 `python -m evals.reference_run` 获取 Core-only 确定性对照。

私有运行目录为 `~/easysudoku-eval/runs/<RunId>/`。manifest 保存 CLI 版本、请求模型、推理强度、SHA、Wheel/Skill/schema 摘要、环境、种子、题面哈希和预算。原始 stdout JSONL、stderr、final.md、带单调时钟的脱敏 JSONL 和逐题结果仅留本地。报告记录首次尝试，包括失败，另报全部尝试及重试结果。可靠观察到读取 Skill 时才标记激活，否则记 unknown。MCP 使用按实际事件计算。报告给出六种配对比较和按棋盘聚类的 bootstrap 区间。单题 Smoke 不给置信区间。延迟包含 CLI 冷启动、工具往返和最终输出；安装及预检在计时外。Token 使用 CLI 原始字段，服务端快照、单项费用、工具 schema token 或模型独占时间无法获得时记 N/A。

相同命令与 RunId 可续跑，已完成题目不重复执行。工作进程锁防止同一 OAuth 配置被同时改写。每题最多一次显式重试，失败尝试永久保留。--budget 是尝试次数上限；为正式 Pilot 设置 120 将不预留额外尝试。若研究设计允许重试，首次启动时设置较高上限并在恢复时传 -Retry。相同 RunId 的输入、版本和参数必须匹配。连续多轮的一个 episode 可能消耗多次模型请求。订阅登录与桌面共享额度。

重建报告使用 `python3 -m evals.report ~/easysudoku-eval/runs/<RunId>`。输出 summary.csv、summary.json、report.md 和 comparison.svg。GitHub CI 只跑离线测试、dry-run 和生产回归。参见[评测规范](../docs/AGENT_EVALUATION_PLAN.md)和[实测记录](../docs/evaluation.md)。
