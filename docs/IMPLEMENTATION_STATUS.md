# EasySudoku 实施记录

## Phase 0 · 2026-12-04
工作目录 E:/code/EasySudoku。启动时 git status --short --branch 为 main...origin/master [gone]，AGENTS.md 和 CODEX_EXECUTION_PLAN.md 未跟踪。git branch --show-current 为 main，git remote -v 为 git@Napabana:Napabana/EasySudoku.git。git log -5 起始历史为 639f9da、9536469、ec40af3、8e8e856。ssh -T git@Napabana 已获 GitHub 确认。公开远端 main 比本地领先七次提交，git merge --ff-only --no-overwrite-ignore FETCH_HEAD 快进到 98c26cd；本地说明保留。原 master upstream 已失效，发布时使用 main。
已读取生产 FastAPI、Vue、求解器、OCR、README、Docker 和 CI。venv/Scripts/python.exe 运行 test_phase1.py、test_phase2.py、test_phase3.py、test_demo.py 均通过。初始环境缺少 httpx，系统 Node 16 低于前端要求，Docker 引擎初始未启动。正在补齐依赖，完整验收见后续记录。下一步为项目规范。

## Phase 1 · 项目规范
校准 AGENTS.md，新增三个开发 Skill、ROADMAP、CHANGELOG 和三份 ADR。基于当前生产入口核对目录与职责。下一步实现 Core 与 API 回归。

## Phase 2 · 共享 Core
新增 sudoku_core.py、test_core.py，适配 main.py 与 Dockerfile，调整有限域建模及数对排除。venv/Scripts/python.exe test_core.py 三组测试通过，test_api.py 五项通过，覆盖示例 OCR 和响应兼容。下一步验证独立 MCP 安装。

## Phase 3 · 本地 MCP
新增 pyproject.toml、mcp_server 和 test_mcp.py。python -m build 生成 sdist 和 wheel；独立临时 venv 安装 wheel 后，python test_mcp.py <独立 CLI> 通过。初版裸 dict 缺少 SDK 的 structuredContent，已修为带值类型的字典，重跑通过。真实管道发现并调用五工具，测试冲突、无解、正反推导、schema 错误及 stdout。下一步验收导师交互。

## Phase 4 · Tutor
新增 Tutor SKILL.md 和 docs/tutor-cases.md 七个可复现案例。独立验收实际读取 demo_sudoku.png，转录与 fixture 一致；仅 Skill 模式展示盘面请用户核对，保留答案。组合模式 STDIO 校验原盘唯一，给出 R3C7=5 的行隐性唯一数；附规则参数独立验证通过。用户提出 R1C3=1 时返回 counterexample。其余案例属于可复练用例，非模型准确率统计。下一步为 CI 与发布检查。

## Phase 5 · 文档与检查
README 新增三种安装、五工具、TOML、Hook 和 Render 说明；更新架构、评估、CI、Docker COPY，新增 Stop 与 pre-commit Hook。codex-cli 0.159.2 的 mcp add --help、features list 与官方 MCP/Hooks/Skills 文档核对。python scripts/check_skills.py 已通过。Render 的 After CI Checks Pass 需在服务设置确认。仓库未提供已验证线上地址。下一步完整本地验收、SSH 推送和 CI。

Codex app-server initialize + skills/list 在本仓库实际发现四个 easysudoku Skills。空盘 next_step 和全盘候选在约 1.2 秒完成（单次本机观察）。

## Phase 6 · 本地验收与发布
- Python 3.12 依次运行 python test_phase1.py、test_phase2.py、test_phase3.py、test_demo.py、test_api.py（6 项）、test_core.py（4 组），均通过。python scripts/check_skills.py 通过。完整盘、全空盘、多解盘、无解盘、错误证据和旧 API 均有覆盖。
- python -m build 构建 sdist，再从 sdist 构建 wheel。在独立临时环境安装该 wheel 后 python test_mcp.py <CLI> 通过；另用独立 uv 缓存运行 python test_mcp.py <uvx> --from <本地源码目录> easysudoku-mcp 通过。Windows 跨卷构建 setuptools 遇到 WinError 87，切换至 Hatchling 后两个入口均通过。
- Node 24、锁定 npm 依赖；在 frontend 运行 node node_modules/vue-tsc/bin/vue-tsc.js --noEmit、node node_modules/vite/bin/vite.js build 通过。以锁定的完整 Chromium 执行 node node_modules/playwright/cli.js test --workers=2，桌面和移动项目 20/20 通过。
- GitHub 仓库主页列出了 https://easysudoku.onrender.com/。已核实 Napabana 的 GitHub 数字 ID，仓库级作者和提交者均设置为该账号专属 noreply 邮箱。SSH 443 使用已知 github.com 主机密钥并认证为 Napabana。
- 容器构建第一次遇到 Debian HTTP 502，改用 HTTPS 后依赖安装成功；大 wheel 下载中断触发 pip 哈希拒绝，正在通过支持续传的 pip 重试。容器确认前不发布。

发布前实测 Render 首页、/health、/version 均为 HTTP 200。健康状态 ok，版本 0.2.0，git_commit=null。此结果属于推送前基线。Git 上游已通过已认证 SSH 修复为 origin/main。

最终本地验收通过。第二次完整浏览器运行 20/20（43.8 秒）；额外在新 Web venv 用 requirements-dev.txt 安装的独立依赖运行 test_api.py，6/6。四个 Skill 通过 quick_validate.py。docker build -t easysudoku:release-check . 成功，临时容器状态 healthy；/health、Vue 首页、/version 0.3.0、POST /upload 对示例图片及 /solve 的响应均验证通过。容器 npm ci 报告现有锁文件的 18 条审计提示（6 moderate、12 high），未执行跨版本依赖升级。下一步按 SHA 跟踪普通推送后的 Actions 和 Render。

### 发布验收完成
实现提交 [7904a01](https://github.com/Napabana/EasySudoku/commit/7904a01b4f33aa85358981071d4021988c1e9ff6) 已通过 Napabana SSH 普通推送至 main。commit 作者与提交者均为 Napabana。发布后，使用 README 的 uvx --from git+https://github.com/Napabana/EasySudoku.git easysudoku-mcp 启动远端源码，实际解析到 7904a01，五工具协议测试通过。[GitHub Actions #6](https://github.com/Napabana/EasySudoku/actions/runs/47306789330) 最终为 success，含生产镜像及健康检查。

Render 首页、/health、/version 均返回 200，健康状态 ok，/version.git_commit 与实现提交完全相同。线上 application_version 为 0.2.0，本地生产镜像和 MCP 包为 0.3.0。代码允许 APP_VERSION 环境变量覆盖默认值，未检查 Dashboard 中的实际变量配置。此次线上 SHA 在 Actions 完结前已可见，因此无法确认现有服务启用了 After CI Checks Pass；该开关位于 Render 服务设置。本次功能交付与本地、远端验收完成。

## 0.4 开发 · d68a987
2026-12-05，main 从 5dd8524 安全快进，无已跟踪改动。Python 3.12.0、Z3 4.16.0、MCP SDK 1.26.0、Node 24.22.1。旧 test_core 四组通过。单次 demo R1C3 旧接口 0.545 秒、JSON 3006 字节，仅返回 [4]；下一步 verified=true 而 rule_valid=null。新 test_phase_contract 在旧版确认失败。
Phase 1：局部/全局分离、显式状态重验、反命题证明、结构化规则证据及 hint 模式已接入 Core/MCP。python -m unittest test_core test_phase_contract 五组通过；原 test_api.py 六项通过。Web hint 显式请求 global。下一步核对四种布局、OCR 与持久化。

Phase 2A：新增 board.py 拓扑与统一 Z3 编码；四种布局的 test_layouts.py 通过（API 求解、单步、候选、OCR、状态隔离）。原 test_demo.py 通过。密集合成图发现固定裁边截断 7 的上横，改为从格边缘灰度投影定位网格线后四种布局均完整匹配。Vue 类型检查通过。后续浏览器和 STDIO 全流程在集成阶段验证。

Phase 2B：logic.py 已按顺序实现八类规则，examples/rule_cases.json 保存固定种子 2806 的合法题面和结构化证据。test_techniques.py 的八类正例各经独立 MRV 反例查询，并验证两种错误证据被拒绝，通过。下一步高级链。

Phase 2C：五类高级规则、共轭着色与有限 AIC 逐跳重放已接入。额外的 108 个按布局和方向固定的见证，连同首批 13 例，均通过 test_techniques 独立搜索、Z3 证明及错误证据检查。四种布局均有全部 13 类的真实正例。完整固定语料 60 题 × 2 模式回放通过；见 evaluation.md。进入最终工程验收。

本地集成：test_phase1/2/3、demo、API 六项、test_core 四项及新增布局/证据/语义六组全部通过，示例题 51 步还原。真实 STDIO 四种布局各调用五工具，独立 wheel 安装与 stdout 检查通过，安装环境 MCP 1.30.0，未安装 FastAPI/OpenCV。项目环境 MCP 1.26.0；四个 Skill manifest 检查通过。TypeScript、Vite 生产构建通过；Playwright 初次移动端关闭浏览器失败一项，补充提示、撤销、完整求解和旧会话测试后，单 worker 完整 28/28。Docker 镜像实测 healthy、0.4.0，首页、示例图片上传及求解通过。依赖审计 6 moderate、12 high，保留锁文件。远端提交与部署待核验。
最终兼容性复查保留了旧 get_cell_candidates 的 witnessed 关键字，并始终重新验证；全盘 global 查询在已证唯一解时复用该解，空标准盘使用数字置换对称性。重新构建的镜像 healthy、0.4.0，直接对该容器执行 Playwright 28/28（1.4 分钟）。最终 sdist/wheel 和新环境 STDIO（含超时）通过。Codex app-server 的 skills/list 在仓库实际发现四个项目 Skill。暂存差异空白与凭据模式检查通过，wheel 元数据仅声明 mcp 与 z3-solver，无 OCR 权重。

最终源码重新运行 test_replay.py，120/120 回放全部完成，evaluation.md 已更新为此次全程计时。README 的 uvx 本地源码安装入口也通过真实 STDIO 全套检查。
首个实现提交 0d5d546 已经 Napabana SSH 普通推送。按该远端 SHA 使用 uvx 安装并运行五工具测试通过。Actions #10 在 FastAPI 首次响应 /health 时失败。干净环境复现 FastAPI 0.165.1 搭配 OpenTelemetry API 1.46.0 的 get_logger 参数错误。requirements.txt 约束兼容的 1.44–1.45 系列。仅更换至 1.45.3 后同环境的原始 Python/API 测试、四种布局、13 类证据及超时契约全部通过。新镜像 healthy。另经 Chromium 对四种布局分别实际上传有粗宫线的合成图片，逐格核对渲染值，再手动改正并确认，4/4 通过。

兼容性修复提交 [f11eda3](https://github.com/Napabana/EasySudoku/commit/f11eda30b22fa712834cb2fe1855e28b8b279c31) 已正常推送。对修复镜像的桌面及移动浏览器回归 28/28（1.2 分钟）。[Actions #11](https://github.com/Napabana/EasySudoku/actions/runs/47387093659) success，包括完整后端、Web、wheel 安装、Playwright、生产容器构建和健康检查。
2026-12-04 17:32 UTC 检查线上：Render 首页 200，/health=ok，/version 仍为 0.2.0、d68a987。带独立查询参数，CF-Cache-Status 为 DYNAMIC。该时刻新版本尚未对外提供。后续以 /version.git_commit 与实际页面的布局选择器核验。

### 0.4 最终交付

验收记录提交 [f0141dd](https://github.com/Napabana/EasySudoku/commit/f0141ddb28549cf4a9288699864d863c75412ad2) 已在 [Actions #12](https://github.com/Napabana/EasySudoku/actions/runs/47388151633) 完整通过。从 GitHub 按该 SHA 使用 uvx 独立安装，正常与强制超时的真实 STDIO 测试均通过。

Render 随后完成切换。首页 HTTP 200，/health=ok，/version.git_commit 与 f0141dd 完整 SHA 相同。在线中文页面依次选择四种宫布局，渲染 16、36、36、81 格；在线 4×4 下一步返回 R1C1=1，完整解逐格正确。/version.version 与 /health.application_version 仍为 0.2.0，源码默认值、已测本地镜像与 wheel 均为 0.4.0。未读取或修改 Render Dashboard 配置。实际部署以 SHA 和功能验证为准。

Phase 1、2A、2B、2C 及工程验收完成。后续工作为真实照片评估、依赖审计跟踪和独立的 Agent 评估计划。本轮没有付费模型实验或包目录发布。

2026-12-05 本地 OCR 修复：sudo-difficult.jpg 中浅色、倾斜格线被误判成线索，复现时 59 个空格有 25 个误填。切格保留小幅内缩边距后，经 /upload 原图对照 81/81，22 个线索、59 个空格均正确。已添加浅色格线与相邻真实 1 的回归用例。

## 2026-12-05 Agent Evaluation Harness

依据 GitHub main 的评测规范 9507afb，构建 WSL 独立 OAuth / HOME、原生 Codex CLI 0.159.2、命名 MCP Profile、独立 MRV 与八种规则证据判分、逐条 Trace 和统计。设置 gpt-6-luna / low。Codex 客户端四组实测发现与设计一致，仅 B/D 有 Tutor，仅 C/D 有全部五工具，四组均有相同的五个内置 Skills。MCP 0.4.0 安装模块摘要与源码匹配，SDK 1.30.0。运行目录在 WSL，仓库不含认证信息、逐条输出或原始轨迹。

WSL unittest 12/12、Ruff 通过，PowerShell 入口实际 dry-run 120 项（48 教学、24 完整解、48 验证），每组 30。冻结数据的 60 个独立题面均经 MRV 确认为唯一解；Core-only 30 题 30/30。旧本地草案调试的 8 个订阅 episode 使用了临时登录副本，全部排除。

独立 OAuth 登录后，预检拦截了账号自动加载的连接器。提交 3334474 关闭评测配置的 apps，重新核对 A/B/C/D 工具与 Skill 清单，WSL 离线回归 12/12 通过。正式运行 `smoke-luna-frozen-01` 用 gpt-6-luna / low 完成 4/4 个 episode，零超时、零重试。独立复核 2/4 正确：A 错 18 格，B 误报无解，C/D 均用原生 Python 得到唯一解。实际 MCP 调用为 0。详见[分组结果](evaluation.md#四组正式-smoke)。完整 Pilot 未启动。
