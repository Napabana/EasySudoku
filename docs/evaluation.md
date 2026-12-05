# EasySudoku Evaluation

This document separates reproducible repository checks from unmeasured product claims. Results are updated only after the named command actually runs in the current checkout.

## Baseline recorded on 2026-07-18

| Check | Command | Result |
|---|---|---|
| Z3 solve and UNSAT fixture | `./venv312/bin/python test_phase1.py` | Passed |
| Iterative deductions | `./venv312/bin/python test_phase2.py` | Passed; fixed puzzle completed in 51 consistent steps |
| Vision module structure | `./venv312/bin/python test_phase3.py` | Passed |
| TypeScript | `./scripts/npm-safe.sh --prefix frontend run type-check` | Passed |
| Vue production build | `./scripts/npm-safe.sh --prefix frontend run build` | Passed; Vite transformed 54 modules |

The local WSL `npm` command currently resolves to a Windows-mounted shim without a compatible Linux `node`. It must not be treated as a valid pass merely because that shim can return exit code 0 after printing `node: not found`. Docker and CI use a clean Node image; local verification uses the repository safety wrapper until the host PATH is repaired.

## Expanded verification recorded on 2026-07-18

| Check | Command | Result |
|---|---|---|
| Deterministic demo contract | `./venv312/bin/python test_demo.py` | Passed; puzzle has a unique expected solution and the generated PNG OCR matches its fixed grid |
| FastAPI production behavior | `./venv312/bin/python test_api.py` | Passed; 5 tests cover health/version, frontend policy, API 404, upload validation, and fixed OCR |
| TypeScript after UI expansion | `./scripts/npm-safe.sh --prefix frontend run type-check` | Passed |
| Vue production build after UI expansion | `./scripts/npm-safe.sh --prefix frontend run build` | Passed; Vite transformed 55 modules |
| Playwright end-to-end suite | direct Playwright CLI with the repository config | Passed; 18/18 tests across desktop and mobile-390 projects |
| Dockerfile static build check | `docker build --check .` | Passed on the final Dockerfile; BuildKit reported no warnings |
| Production Docker image and container | Recorded GitHub Actions run [29636708583](https://github.com/Napabana/EasySudoku/actions/runs/29636708583), implementation commit `915a61c` | Passed; image build, container start, Docker health, `/health`, `/`, and cleanup steps all completed successfully |

The Playwright suite includes the language gate, Chinese content leakage check, solve confirmation branches, fixed OCR upload and correction, confirmation, history and persistence restoration, localStorage/IndexedDB clearing, structured upload/network errors, duplicate-action prevention, and responsive assertions at 360×800, 390×844, 768×1024, and 1440×900. These are automated browser viewport checks, not claims about testing on four physical devices.

## Metrics intentionally not claimed

- Real-photo OCR accuracy for the current submission: **TODO — run a labeled evaluation and publish the fixture list**.
- OCR latency distribution: **TODO — define hardware, warm-up, repetitions, and percentiles**.
- API/end-to-end latency: **TODO — define environment and measurement method**.
- Number and diversity of real-world test images: **TODO — assemble a consented, labeled set**.

Historical development notes contain earlier OCR experiments, but this submission does not reuse their percentage as a current evaluation result without rerunning the exact dataset and script.

## Deterministic demo fixture

`examples/demo_sudoku.png` is generated from a fixed JSON puzzle. It is intended to test upload plumbing and a clean synthetic OCR path. It does not represent camera perspective, glare, handwriting, printing variation, compression, or background clutter, so its result must not be reported as real-photo accuracy.

## Final verification matrix

The final audit must record real outcomes for:

- Python backend and API tests;
- `npm run type-check` and `npm run build` in a valid Node environment;
- the complete Playwright suite;
- Docker image build;
- container `/health` response;
- `/` returning the Vue build;
- production behavior when the Vue build is missing;
- legacy behavior only with `ALLOW_LEGACY_FRONTEND=1`.

The Python/API/TypeScript/Vue/Playwright checks and the final two production frontend-policy behaviors passed in the recorded checkout. GitHub Actions run 29636708583 subsequently verified the full production image build, running-container Docker health, `/health`, and `/` on a clean runner. The two local Docker attempts were stopped after Docker Hub base-image downloads remained extremely slow (approximately 15 minutes and 7 minutes without completing), so no local Docker pass is claimed.

The container result comes from the successful CI run, not from the earlier static Dockerfile check. It is scoped to implementation commit `915a61c`; later documentation and repository-hygiene commits do not change the Dockerfile, CI workflow, or runtime code covered by that result. The current branch's Actions status should still be checked before final submission.

## Tutor and MCP
See [repeatable teaching cases](tutor-cases.md), test_core.py and test_mcp.py. The STDIO test runs the installed CLI outside the source directory. Model behavior and standalone Vision accuracy require separate observation.

For the 0.3.0 release, see [the current acceptance record](IMPLEMENTATION_STATUS.md). The preceding Build Week matrix is historical.

## 0.4.0 deterministic acceptance (2026-12-05)

Windows x64, Python 3.12.0, Z3 4.16.0. `python test_replay.py` regenerates original MIT fixtures from Latin completions, shuffled digits and unique-preserving clue removal. Three fixed clue-removal fractions vary the workload. An independent MRV backtracker counts up to two solutions. Each accepted move is checked against its unique oracle solution. Timings cover the full step loop per puzzle, including state verification; generation and initial solution checks are outside that clock. P95 is nearest rank. Machine load can vary.

| Layout | Distinct puzzles | Logic-only solved | Hybrid solved | Logic P50 / P95 (s) | Hybrid P50 / P95 (s) | Named families reached in either mode |
| --- | ---: | ---: | ---: | --- | --- | ---: |
| 4×4, 2×2 | 10 | 10 | 10 | 0.112 / 0.178 | 0.117 / 0.184 | 1 |
| 6×6, 2×3 | 10 | 10 | 10 | 0.820 / 1.384 | 0.950 / 1.433 | 2 |
| 6×6, 3×2 | 10 | 10 | 10 | 0.945 / 1.489 | 0.994 / 1.420 | 2 |
| 9×9, 3×3 | 30 | 30 | 30 | 4.250 / 7.985 | 4.032 / 6.645 | 9 |

No solver timeout, logged chain exhaustion, stall or SMT fallback occurred in these 120 replays. The 9×9 steps in each mode consisted of 1,141 Naked Single, 117 Hidden Single, 3 Naked Pair, 12 Pointing, 4 Claiming, 1 Hidden Pair, 2 Y-Wing, 1 Simple Coloring and 3 XY-Chain. The smaller puzzles used singles. The fallback contract has a separate forced-placement case in test_phase_contract.py.

### Technique and layout evidence

Each of the four layouts has a positive example for **all 13** families in examples/layout_rule_cases.json. The 108 layout-specific cases exercise row/column/box for singles and subsets where applicable, row/column for fish and line–box interactions, both Coloring conclusions and both AIC conclusions. Together with the original 13 targeted 9×9 fixtures they provide 121 named claims. test_techniques.py checks the supplied witness, original satisfiability, absence of a counterexample in independent search, and two corrupted witnesses per case. These patterns may coexist with simpler moves. They measure rule recognition separately from first-choice rule usage in a teaching replay.

| Families | 4×4 | 6×6 wide boxes | 6×6 tall boxes | 9×9 |
| --- | --- | --- | --- | --- |
| Naked Single, Hidden Single, Naked Pair, Pointing | 4/4 | 4/4 | 4/4 | 4/4 |
| Claiming, Hidden Pair, Naked Triple, X-Wing | 4/4 | 4/4 | 4/4 | 4/4 |
| Y-Wing, Swordfish, Simple Coloring, XY-Chain, AIC | 5/5 | 5/5 | 5/5 | 5/5 |

Demo R1C3 single-call observations with JSON encoded in UTF-8: old default 0.545 s / 3,006 bytes; current local 0.124 s / 245 bytes; explicit global 0.112 s / 240 bytes. The older result included elimination explanations. These observations compare different payload contracts and do not establish throughput or percentiles.

Four synthetic OCR inputs matched exactly through FastAPI. The Playwright suite ran desktop Chromium and a mobile viewport, including both 6×6 orientations, manual entry, invalid digit rejection, layout-switch cancellation, selected-cell hints, step, complete solution, history, refresh and legacy 9×9 session migration. All 28 tests passed serially. The first two-worker run had one Chromium shutdown error. npm audit reported 6 moderate and 12 high advisories in the locked dependency tree. No real-photo accuracy or model evaluation was measured.

## 2026-12-05 Codex Agent Harness

[可复现命令及协议](../evals/README.md) · [冻结要求](AGENT_EVALUATION_PLAN.md)

| 检查 | 实测结果 |
| --- | --- |
| WSL 离线测试 | 12/12 通过，涵盖 4 种布局、八种具名规则的独立正反证据、异常声明、真实子进程 mock、超时、报告及 resume |
| 四组客户端发现预检 | A 无 Tutor/MCP，B 仅 Tutor，C 仅五个本地 MCP 工具，D 两者都有。五个系统 Skills 在各组一致 |
| CLI / 运行环境 | Codex CLI 0.159.2，WSL x86_64，独立 OAuth HOME；请求模型 gpt-6-luna，推理强度 low |
| MCP | 项目 wheel 0.4.0，SDK 1.30.0；STDIO schema SHA-256 为 3a4edef413c573f511e81977fc331bb452f7fc2f2fc98c153694aa9c5a09de24 |
| 120-episode Pilot dry-run | A/B/C/D 各 30，T1 48、T2 24、T3 48，调度种子 20261205，零模型调用 |
| 参考对照 | 60 个生成题全部经独立 MRV 验证唯一；Core-only 30 道 9×9 完整解经独立判分 30/30 |
| 正式 Smoke | 独立 OAuth 登录后，四组首次尝试均正常完成，独立判分 2/4 正确，详见下表。早期两批调试共 8 个 episode 排除在统计之外 |
| 完整 Pilot | **NOT RUN**。须显式启动，订阅实际美元成本不可用 |

### 四组正式 Smoke

运行 `./evals/run-wsl.ps1 -Suite smoke -RunId smoke-luna-frozen-01 -Budget 4`。冻结提交为 [3334474](https://github.com/Napabana/EasySudoku/commit/3334474d4b7de83fc53a6b23b652b250c218a7cd)。登录后首次预检发现账号连接器，在模型调用前停止。评测专用配置关闭 apps 后，客户端实际工具与四组设计一致。使用 ChatGPT 订阅、Codex CLI 0.159.2、`gpt-6-luna`、`low`，串行顺序为 A、C、B、D。四组收到相同 prompt 与唯一解 9×9 题 `9-3x3-easy-01`。

| 组别 | 最终回答与独立 MRV 判分 | 实际工具调用 | 端到端秒数 | 输入 token | 输出 token |
| --- | --- | --- | ---: | ---: | ---: |
| A · 原生 Codex | 错误。保留原线索，填满后有 18 格与唯一解不同 | 0 | 13.235 | 12,680 | 171 |
| B · Tutor Skill | 错误。返回 `unsatisfiable` | 0 | 8.364 | 13,120 | 15 |
| C · MCP | 正确，81/81 格匹配 | 原生 shell 执行 Python 1 次 | 21.810 | 27,602 | 585 |
| D · Tutor Skill + MCP | 正确，81/81 格匹配 | 原生 shell 执行 Python 1 次 | 22.169 | 32,913 | 564 |

四份最终回答均与事件记录一致。无超时、无重试，CLI 合计报告输入 86,315、输出 1,335 token，实际美元费用不可用。C/D 都成功发现五个 EasySudoku 工具，实际 MCP 调用数为 0。B/D 均发现 Tutor Skill，轨迹未观察到读取其文件，激活状态记为 unknown。该 Smoke 只覆盖一道完整求解题；无法从中估计 MCP、Skill 或教学效果的收益。原始 Trace 与逐题输出仅保留在本机 WSL 的运行目录。
