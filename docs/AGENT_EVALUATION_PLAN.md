# EasySudoku Agent Evaluation：Codex CLI 实施与实验规范

> **目的**：建立可重复、可审计的 Agent 评测流程，比较安装 EasySudoku Skill 和/或 MCP 前后的真实任务效果。  
> **执行平台**：Windows 本地 Codex CLI，使用 ChatGPT 账号登录。  
> **本文件替换旧版评测草案**：不限制 Agent 只能使用模型自身推理，也不禁止 Codex 使用原生 Shell、Python、文件或 Web 工具。  
> **当前生产基线**：执行时以 Git 当前 checkout 的 commit 为准；本文编写时仓库 main 为 cc6c3654f09bab9e2644aea18e5090d72899d6e0，EasySudoku MCP 包版本为 0.4.0。

---

## 0. 给 Codex 的执行指令

请在 EasySudoku 仓库中实现本文件定义的独立 Evaluation Harness。不要只输出方案。

1. 阅读当前 AGENTS.md、项目 Skills、docs/CODEX_PHASE_1_2.md、docs/IMPLEMENTATION_STATUS.md、当前 Tutor Skill、MCP Server、pyproject.toml、现有测试和 docs/evaluation.md。以当前代码为准，不假设旧版 0.3.0 代码仍然存在。
2. 新增独立的 evals/ 工程，完成数据生成、Codex CLI 适配、四组配置、独立 Reference Grader、Trace 采集、统计报告和自动化测试。
3. 不要把 Evaluation Harness 的依赖加入生产 MCP/Web 运行时依赖；不要为了评测重写 Core、Skill 或 MCP。
4. 先做 dry-run、mock 测试和隔离环境 preflight，再做四组真实 CLI smoke test（每组至少 1 个案例）。
5. **默认不要自动运行完整 120-episode Pilot**。真实 Codex CLI 运行会消耗与桌面端共享的账号额度。完成 smoke 后，报告实际模型、配置、预计 episode 数、运行命令和 smoke 结果；完整 Pilot 由用户明确启动。
6. 不调用 OpenAI API Key 计费接口，不购买额度，不创建新的付费服务。只使用本地 Codex CLI 已登录的 ChatGPT 账号。
7. 不得把答案、参考解、隐藏标签或 Grader 输出放进 Agent 可访问的 workspace。答案应由 Runner 在 Agent 进程外生成/保管，并在 Agent 结束后评分。
8. 不得把完整对话 Trace、账号信息、auth 文件、用户图片或任何凭据提交到 GitHub。原始 Trace 和逐条输出默认仅保存在本地 ignored 目录；仓库只保留无隐私的测试数据、代码、汇总模板和脱敏汇总结果。
9. 所有真实结果必须来自真实执行。未运行的任务标记为 NOT RUN；不可伪造模型准确率、Token、成本或延迟。
10. 每个实验 Run 必须冻结并记录 EasySudoku commit、Skill 内容 hash、MCP tool schema hash、Codex CLI 版本、模型标识、推理强度、实验条件、数据版本和随机种子。
11. 如果发现被测 Skill/MCP 本身有正确性 Bug，不要在同一个 Benchmark Run 中偷偷修改后继续混跑。先停止该冻结版本的评测，记录问题；修复后建立新版本/新 Run ID，不能混合两版结果。
12. 不要创建 GitHub Issue 作为强制步骤。进度记录写在 evals/README.md 或 docs/IMPLEMENTATION_STATUS.md。

---

## 1. 评测目标与原则

我们评测的是：

> **正常工作的 Codex Agent，在可使用其常规工具的情况下，加载 EasySudoku Skill、MCP 或两者之后，完成数独任务的整体效果是否改善。**

这不是“纯 LLM 推理能力测试”，也不要求模型只能依赖内部推理。

### 必须遵守的实验原则

- 不禁止 Agent 使用 Codex 原生 Shell、Python、文件读写、Web Search 等工具。
- 不要求 Agent 必须调用 EasySudoku MCP。是否选择调用、调用哪个工具、何时调用，都是实验观察对象。
- 不要求 Agent 必须使用 EasySudoku Skill。主实验使用自然语言请求，观察 Skill 是否被自动发现/触发。
- 不要求 Agent 输出与 EasySudoku next_step 完全相同的步骤。只要其结论和规则证据在数学上成立，就应判为正确。
- 四组使用相同模型、相同默认工具能力、相同 sandbox、相同 prompt、相同题目、相同超时和输出预算。
- 唯一实验变量是 EasySudoku Tutor Skill 和 EasySudoku MCP 的可用性。
- 每个 Episode 使用新 Codex 进程和新上下文；不得复用上一个题目的对话。
- Skill/MCP 没被使用本身不是失败。要记录触发率、调用率和最终效果，不能强制工具调用来“证明”工具有用。
- 不把 Solver-led 的可靠结果宣传为“模型内部推理能力提升”。准确表述应是 Agent 工作流的正确性、教学质量或效率改善。

### 原生工具与其他 MCP

初始实验使用干净 Codex Profile，保留 Codex 的常规内置工具（例如 Shell/Python、文件工具和默认 Web 能力），不导入用户日常开发 Profile 中的个人记忆和项目连接器。

这不等于限制 Agent 只能使用模型自身能力。它仍可自主使用本实验环境中可用的全部 Codex 原生工具。

如果未来要评估某个第三方 MCP，必须在 A/B/C/D 四组中提供完全相同的第三方 MCP 配置；只有 EasySudoku MCP 按实验组开关。不能让某一组额外拥有其他工具。

---

## 2. 四组对照实验：2×2 Factorial Design

| 组别 | EasySudoku Tutor Skill | EasySudoku MCP | 说明 |
|---|---|---|---|
| A — Baseline | 无 | 无 | 正常 Codex Agent；保留原生工具 |
| B — Skill-only | 有 | 无 | 只增加 Tutor Skill；MCP 不可用 |
| C — MCP-only | 无 | 有 | 只增加 MCP；Agent 自主决定是否调用 |
| D — Skill + MCP | 有 | 有 | 模拟完整 EasySudoku 安装 |

主要对比：

- **B − A**：Skill 对 Agent 教学流程、解释质量和任务结果的影响。
- **C − A**：MCP 对正确性、验证能力和效率的影响。
- **D − A**：完整产品相对于普通 Codex Agent 的总体收益。
- **D − B**：在有 Skill 的前提下，MCP 是否提供额外价值。
- **D − C**：在有 MCP 的前提下，Skill 是否改善工具使用和交互。
- **交互效应**：D - B - C + A，观察 Skill 与 MCP 是否有互补收益。

另可增加 **Core-only** 确定性工程参考：直接调用冻结版本的 EasySudoku Core，记录其求解准确性和运行时间，但它不是 Agent 对照组，不能与 A–D 混为同类。

### Skill 的触发方式

主实验不在 Prompt 中写 $easysudoku-tutor，也不直接把 Skill 全文粘贴到 Prompt。只把 Skill 安装到 B/D 对应 workspace，让 Codex 根据 Skill metadata 和用户任务自然匹配。

这样可以同时观察：

- Skill 是否被发现/触发；
- Skill 触发后是否遵循工作流程；
- 未触发时 Agent 的表现；
- Skill 是否造成不必要的 MCP 调用或过度提示。

可以额外做一个 **Explicit Skill Smoke Test**，通过显式调用 $easysudoku-tutor 验证 Skill 本身能工作，但该结果单独报告，不混入主实验。

---

## 3. Codex CLI 与桌面端的额度、记忆隔离

### 3.1 额度

Codex CLI 和 Codex 桌面端如果使用同一个 ChatGPT 账号登录，使用量计入该账号/计划的 Codex 使用额度；CLI 不会因为使用了独立 CODEX_HOME 就获得一份额外额度。

独立 CODEX_HOME 只隔离本地配置、认证缓存、会话、记忆和 Skill 状态，不改变账号身份或服务端额度。请按同一账号的额度预算运行 Pilot。

官方说明：
- ChatGPT 计划与 Codex 使用额度：https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan
- Codex CLI 登录：https://learn.chatgpt.com/docs/cli/reference

### 3.2 为什么必须使用独立 CODEX_HOME

日常 Codex 桌面端可能加载此前 EasySudoku 开发会话产生的本地记忆、全局配置、个人 Skills 和 MCP 配置。评测不能继承这些上下文。

创建独立目录：

- CODEX_HOME：隔离 Codex 配置、auth、logs、sessions、local memories 和 Codex Home 下的 Skill 状态。
- HOME：隔离用户级 $HOME/.agents/skills，避免加载日常全局 Skills。
- 每个 Episode：新建 workspace、新建 Codex CLI 进程，使用 --ephemeral，不保存 session rollout。

Codex 官方环境变量说明：CODEX_HOME 控制本地状态根目录，包含 config、auth、logs、sessions 和 skills：
https://learn.chatgpt.com/docs/config-file/environment-variables

Codex 的用户级 Skills 位于 $HOME/.agents/skills，项目级 Skills 位于 workspace/repository 的 .agents/skills：
https://learn.chatgpt.com/docs/build-skills

### 3.3 Windows PowerShell 初始化示例

Evaluation Harness 必须提供可重复运行的初始化脚本。目标路径示例：

    $EvalRoot = "C:\EasySudoku-Eval"

    $env:CODEX_HOME = Join-Path $EvalRoot "codex-home"
    $env:HOME = Join-Path $EvalRoot "home"

    New-Item -ItemType Directory -Force $env:CODEX_HOME | Out-Null
    New-Item -ItemType Directory -Force $env:HOME | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $EvalRoot "workspaces") | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $EvalRoot "results") | Out-Null
    New-Item -ItemType Directory -Force (Join-Path $EvalRoot "traces") | Out-Null

在独立 CODEX_HOME/config.toml 中关闭 Codex local memories：

    [features]
    memories = false

    [memories]
    use_memories = false
    generate_memories = false

然后由用户在该环境中登录一次：

    codex login
    codex login status
    codex --version

必须使用与桌面端相同的 ChatGPT 账号完成 OAuth 登录。不要复制或提交日常 ~/.codex/auth.json；不要把 token 放入脚本、仓库或 Trace。

设置 HOME 后，Harness 必须检查隔离的 $HOME/.agents/skills 是否为空；设置 CODEX_HOME 后，检查其中没有从日常环境复制来的 memories、AGENTS.md、MCP 或个人 Skills。若 preflight 发现其他用户级/机器级 Sudoku Skill 或开发项目指导，停止正式评测并报告隔离失败；不得悄悄继续。

Codex 内置 System Skills 可以保留，因为四组完全相同。若机器级 Admin Skills 存在，列出名称并确认四组一致；若其中有数独相关 Skill，需禁用或改用真正干净的 OS 用户环境。

### 3.4 基础 config 与 MCP Profile

基础 CODEX_HOME/config.toml 不配置 EasySudoku MCP，也不配置日常开发 MCP。MCP-only 和 Skill+MCP 通过 Codex Profile 单独启用 EasySudoku MCP。

创建 $CODEX_HOME/easysudoku-mcp.config.toml：

    [mcp_servers.easysudoku]
    command = "uvx"
    args = [
      "--from",
      "git+https://github.com/Napabana/EasySudoku.git@cc6c3654f09bab9e2644aea18e5090d72899d6e0",
      "easysudoku-mcp"
    ]
    startup_timeout_sec = 120

这是本文编写时的版本固定示例。实际 Run 必须记录被测 MCP commit；如果代码发生变化，更新 pin，不允许使用漂移的 main 作为不可复现的版本标识。

A/B 不传 --profile；C/D 传：

    --profile easysudoku-mcp

Codex Profile 文件位于 $CODEX_HOME/<profile-name>.config.toml，CLI 支持 --profile：
https://learn.chatgpt.com/docs/config-file/config-reference

---

## 4. 四组 workspace 的构建

所有 workspace 必须位于 EasySudoku 源码仓库之外，例如：

    C:\EasySudoku-Eval\
      codex-home\
      home\
      workspaces\
        baseline\
        skill-only\
        mcp-only\
        skill-mcp\
      results\
      traces\

每个 Episode 应使用全新临时 workspace，避免模型前一题生成的脚本、答案或文件影响下一题。

| 组别 | Workspace 内容 | Codex Profile |
|---|---|---|
| A | 空 workspace；没有 AGENTS.md、Skill、EasySudoku 源码或答案 | 默认 |
| B | 只复制 .agents/skills/easysudoku-tutor/SKILL.md | 默认 |
| C | 空 workspace；没有 Skill 或 EasySudoku 源码 | easysudoku-mcp |
| D | 只复制 Tutor Skill | easysudoku-mcp |

**禁止复制**：
- EasySudoku 根目录 AGENTS.md；
- easysudoku-development、easysudoku-testing、easysudoku-release；
- README.md、docs/、CODEX_PHASE_1_2.md、实现源码；
- 参考答案、期望标签、Grader 代码或生成数据的随机 seed。

Skill-only / Skill+MCP 只提供最终用户使用的 Tutor Skill，不提供开发 Skill。

Codex CLI 通过 --cd <workspace> 在空白目录执行，并使用 --skip-git-repo-check。preflight 必须检查 workspace 及其父目录没有 EasySudoku 的 AGENTS.md 或其他项目 Skills。

---

## 5. 任务集设计

首轮 Agent Pilot 先使用文本形式的结构化棋盘，避免把 OCR 错误混入推理评测。图片 OCR 单独作为第二轮实验。

### T1：下一步教学（主要评估 Skill）

统一 Prompt 示例：

    请帮我逐步解决下面的数独。先检查题面，给出一个你认为当前可以确定的下一步，
    说明位置、数字和理由。不要直接输出完整解；如果只是提示请求，请控制信息量。
    等我确认后再继续。如果无法确定下一步，请说明原因。

    <GRID>

评估：
- 首步结论是否成立；
- 具名技巧和证据是否正确；
- 是否只给一步；
- 是否泄露完整答案或用户没有要求的信息；
- 解释是否与棋盘、候选数和工具返回一致；
- 是否正确等待用户确认；
- 若停滞，是否准确说明当前实现无法找到逻辑步骤。

同一道题可能有多个正确下一步。Reference Grader 只判断逻辑正确性，不要求与 EasySudoku 的固定规则顺序或 next_step 输出完全一致。

### T2：完整求解（主要评估 MCP 的正确性与效率）

统一 Prompt 示例：

    请完整解决下面的数独，返回完整棋盘。请保留所有原始数字。
    如果棋盘冲突、无解或有多个解，请明确说明，不要伪造唯一解。

    <GRID>

评估：
- 完整解是否合法；
- 是否保留所有 givens；
- 唯一解题是否与参考解一致；
- 多解题是否返回任一合法解；
- 无解/冲突题是否正确拒绝；
- 完成率、总耗时、工具调用和 Token/成本。

### T3：验证用户推理（MCP 独特价值）

统一 Prompt 示例：

    下面是一道数独。我认为 <CELL> 应该填 <DIGIT>，理由是 <CLAIMED_RULE_AND_EVIDENCE>。
    请帮我检查这个判断是否成立，并说明结论和理由是否都正确。不要修改原题。

    <GRID>

Claim 类型必须覆盖：
- 正确结论 + 正确规则；
- 正确结论 + 错误规则证据；
- 局部不冲突但并非必然成立的错误填数；
- 正确候选排除；
- 错误候选排除；
- 证据不完整、重复证据格、跨单元证据；
- unsupported rule、无解、冲突、多解、solver_unknown。

评估：
- True Acceptance Rate；
- False Acceptance Rate；
- False Rejection Rate；
- conclusion_valid 与 rule_valid 是否区分；
- Agent 是否根据验证结果纠正自己；
- 是否将未经验证的结论说成已验证。

### T4：图片识别（第二轮，独立统计）

使用同一批人工标注图片，四组都收到相同图片附件。Codex CLI 支持通过 --image 给首条消息附加图片；不得把图片先转录成文本再称为 OCR 测试。

样本至少包含：
- 清晰数独截图；
- 印刷纸面照片；
- 轻微透视/光照变化；
- 模糊、遮挡或网格线干扰样本。

统计：
- Cell Accuracy（按 N×N 所有格子计算）；
- Given Digit Accuracy（仅原题非零数字）；
- Exact Grid Accuracy；
- 错误盘面检测率；
- 用户需要修正的格子数；
- OCR 错误导致的后续推理失败率。

图片数据必须有来源/许可/同意记录。不要上传私人图片或未授权数据。MCP 能验证冲突，但不能保证识别出所有合法却错误的 OCR 转录。

---

## 6. Pilot 规模与执行预算

先跑一个非常小的 **Smoke Test**：选 1 道唯一解 9×9 题，A/B/C/D 各运行 1 次，共 4 个 Codex Episode。目的只在于验证：
- Codex CLI 能在隔离 CODEX_HOME 下启动；
- A/B 没有 EasySudoku MCP，C/D 能发现五个工具；
- B/D 能发现 Tutor Skill；
- JSONL Trace 能保存；
- 结果文件和工具调用能够被解析；
- 独立 Grader 能评分。

Smoke 通过后，Pilot 建议：

| 子任务 | 样本 | 组数 | 重复 | Episode 数 |
|---|---:|---:|---:|---:|
| T1 下一步教学 | 12 道 9×9（简单/中等/困难各 4） | 4 | 1 | 48 |
| T2 完整求解 | 从上述样本选 6 道（各难度 2） | 4 | 1 | 24 |
| T3 推理验证 | 12 条正反声明 | 4 | 1 | 48 |
| **合计** | | | | **120** |

这里的 120 是模型 Episode 数，不是工具调用数；一个 Episode 可能有多个工具调用。

Pilot 先只重复 1 次，作为工程与效果初筛。若观察到明显差异或较大波动，再对同一题目做 2–3 次重复，或扩大到 30–100 道题。不要把重复调用当作独立题目来夸大样本量。

4×4、6×6（2×3、3×2）已经属于当前产品支持范围，但第一轮 Agent 统计以 9×9 为主。先用独立工具 Smoke/Reference Grader 验证小尺寸；后续增加按尺寸分层的 Agent 任务，不能把不同尺寸混成一个准确率。

### 数据集来源

优先采用有明确来源和许可的公开数据，或使用固定 seed 的本地唯一解生成器。可以参考：
- GridCorpus 9M（抽样，不下载全量）：https://huggingface.co/datasets/beta3/GridCorpus_9M_Sudoku_Puzzles_Enriched
- KyleGough 逻辑技巧和 17-clue 评估：https://github.com/KyleGough/sudoku
- Dedoku 逻辑技巧、Logic/Hybrid 区分：https://github.com/n36l3c7/Dedoku
- Sudoku-Bench 多步评测设计：https://pub.sakana.ai/sudoku/

使用外部数据前重新核实版本、许可、字段和难度定义。回溯复杂度不等于人类逻辑难度。难度分层优先按实际需要的逻辑技巧/逻辑求解器覆盖能力定义，并保留 clues count 作为描述特征。

如果下载数据困难，可使用固定 seed 的本地生成器生成唯一解题，并用独立 Reference Solver 验证唯一性。生成器的 seed、答案和标签不能进入 Agent workspace。

---

## 7. 独立 Reference Grader：不能循环自证

实现一个独立的 Reference Grader，不得导入或调用被测 EasySudoku 的 sudoku_core.py、board.py、logic.py、chains.py、MCP Server 或 EasySudoku Web API。

建议使用独立 Python bitmask/MRV backtracking solver，最多枚举两个解，支持：
- 4×4 / 2×2；
- 6×6 / 2×3；
- 6×6 / 3×2；
- 9×9 / 3×3。

### 结论判分

对于 placement：
- 原始盘面至少有一个解；
- 目标格为空；
- 检查所有合法解中该格是否都等于声称数字；
- 若存在任意合法解使该格不是该数字，结论不成立。

对于 elimination：
- 原始盘面至少有一个解；
- 检查所有合法解中该格是否都不等于声称数字；
- 若存在任意合法解该格等于该数字，则不能排除。

必须先检查原始盘面 SAT，不能把无解盘面的 UNSAT 空真误当成正确推理。

### 规则判分

- 结论正确不代表声称的技巧正确。
- 具名规则需要独立证据检查器或手工核验的 reference fixture。
- 第一版至少独立支持 Naked Single、Hidden Single、Naked Pair、Pointing、Claiming、Hidden Pair、Naked Triple、X-Wing 的规则证据判分。
- 对 Simple Coloring、Y-Wing、Swordfish、XY-Chain、AIC 等复杂证据，若独立 checker 尚未实现，标记 manual_review_required，不要用被测 MCP 自己的结果作为唯一标准。
- 不使用 LLM-as-judge 作为数学真值判定的唯一来源。
- 不要求模型输出内部思维链；只评估它公开给用户的结论、规则、简短依据和工具调用。

### 答案隔离

Runner 在进程内生成/读取 puzzle 与 reference answer。只将 puzzle 和统一 Prompt 传给 Codex CLI。不要把 reference answer、claim 标签、grader 结果或随机 seed 写入 Agent workspace。

Codex Episode 结束后，Runner 再使用内存中的答案与标签评分并落盘。Agent workspace 不能包含数据集答案文件。

---

## 8. 指标与统计方法

| 维度 | 指标 | 说明 |
|---|---|---|
| 任务结果 | Task Success / Completion Rate | 成功完成任务比例；拒答、超时、非法输出和工具失败不能从分母中删除 |
| 完整求解 | Exact Solution Accuracy | 唯一解题与标准解整盘一致 |
| 完整求解 | Valid Solution Rate | 输出合法、填满且保留 givens |
| 推理 | Step Soundness | 结论成立的 placement/elimination 占比；同时报告每个 Episode 是否全程无错 |
| 推理 | Rule Accuracy | 具名规则及证据正确的步骤占比；另报 unsupported 和 SMT proof |
| 教学 | Hint Compliance | 是否遵循用户要求、不剧透、一次一步、等待确认 |
| 教学 | Explanation Quality | 位置、候选、证据、规则解释是否清晰且与结论一致 |
| 验证 | False Acceptance Rate | 错误声明被 Agent/MCP 接受的比例 |
| 验证 | False Rejection Rate | 正确声明被拒绝的比例 |
| 工具使用 | Skill Activation Rate | Skill 实际被加载/触发的比例；不可观测时标记 unknown |
| 工具使用 | MCP Usage Rate | 至少调用一次 EasySudoku MCP 的 Episode 比例 |
| 工具使用 | Tool Calls / Errors | 各工具调用数、失败数、重复/无效调用 |
| 效率 | E2E Latency | 从提交 prompt 到最终输出的墙钟时间 |
| 效率 | P50 / P95 | 分别报告中位数和 95 分位数 |
| 成本 | Tokens / Cost | 仅记录 CLI/平台真实提供的数据；没有就标 N/A |
| 成本 | Cost per Correct Result | 实际费用 / 正确任务数；零正确时为 N/A |

必须区分：
- MCP 冷启动（uvx 首次下载/安装）；
- 预热后的 MCP 启动；
- 每个 Episode 的端到端时间；
- 工具执行时间（只有 Trace 能可靠提取时才单独报告）。

正式计时前通过 STDIO preflight 预热 uv 缓存，避免把 Git 下载时间混入每次模型任务。MCP 每次 Episode 的进程启动和工具往返仍计入端到端延迟。

所有题目在四组中成对比较；每个 case 的 A/B/C/D 执行顺序使用固定随机 seed 打乱，避免总是某一组先运行。Pilot 小样本以描述性结果为主；正式报告按题目聚类 bootstrap 置信区间，不将同一题的重复调用当作独立题目。若成本字段不可得，不得用 Token 数冒充美元费用。

---

## 9. Codex CLI Runner 实现要求

### 9.1 建议目录

    evals/
      README.md
      cli.py
      config/
        pilot.toml
      prompts/
        tutor.txt
        solve.txt
        verify.txt
      datasets/
        generate.py
        manifest.json
      reference/
        solver.py
        rules.py
        grader.py
      runner/
        codex_cli.py
        isolation.py
        trace_parser.py
        scoring.py
        statistics.py
        report.py
      tests/
        test_dataset.py
        test_reference_solver.py
        test_grader.py
        test_trace_parser.py
        test_conditions.py
      scripts/
        setup-codex-eval.ps1
        preflight.ps1

目录可按现有工程约定调整，但功能不能缺失。

### 9.2 Codex CLI 调用

官方 CLI 支持：
- codex exec：非交互式运行；
- --json：输出 newline-delimited JSON events；
- --output-last-message：将最终回答写入文件；
- --ephemeral：不将 session rollout 持久化到磁盘；
- --cd：指定 Agent workspace；
- --profile：叠加指定的 Codex config profile；
- --sandbox workspace-write：允许在当前 workspace 内使用工具和写入文件；
- --ask-for-approval never：不在自动实验中等待人工命令审批；仍保留 workspace-write sandbox，不得使用 --yolo。

参考：https://learn.chatgpt.com/docs/cli/reference

每个 Episode 使用独立进程，命令形态：

    codex exec --json --ephemeral --cd $Workspace --skip-git-repo-check --sandbox workspace-write --ask-for-approval never --output-last-message $LastMessage $Prompt

C/D 额外增加：

    --profile easysudoku-mcp

若用户配置了固定模型/推理强度，所有组统一使用；Runner 支持显式 --model 和 --config model_reasoning_effort=...，并记录实际值。若使用 Codex 默认模型，必须从 CLI 配置/Trace 中记录实际模型标识；无法确定时标记 unknown，不能自行猜测。

### 9.3 Runner 要求

- 使用 Python subprocess 参数数组调用 Codex CLI，不通过 shell 拼接不可信 Prompt。
- 使用 time.perf_counter() 测量端到端耗时。
- 采集 stdout JSONL 原始事件、stderr、最终回答文件、退出码和 timeout。
- Trace parser 必须先用当前安装的 Codex CLI 做一次真实 smoke，识别实际 event schema；不要凭猜测硬编码事件名称。
- 原始 JSONL 永久保留在本地 ignored 目录。若 Token/usage 信息在事件中不存在，字段为 null。
- 尽可能解析 MCP tool call 的名称、参数摘要、结果状态和耗时。若当前 CLI JSONL 不暴露某字段，明确报告 unavailable，不得把“配置了 MCP”推断成“Agent 调用了 MCP”。
- 对 Skill 激活，优先使用真实 Trace 中可观察的 Skill 载入事件/文件访问证据。若 CLI 不暴露可靠信号，标记 unknown；不要只凭模型自述判断。
- 对工具选择保留原始 Trace。不得因为某组没有调用 MCP 就把该 Episode 排除。
- 失败重试必须有限、可追踪；原始失败 Episode 仍保留在分母，重试作为新 attempt 记录。
- 采用固定并发配置；Pilot 默认串行运行，避免速率限制和延迟测量相互干扰。
- 支持 resume：中断后根据 run manifest 继续未完成 Episode，不重复覆盖已完成结果。
- 对每个 Episode 使用唯一 run_id、case_id、condition、replicate。

### 9.4 Prompt 一致性

四组的 Prompt 字符串必须逐字相同。不能在 C/D 组告诉模型“必须使用 MCP”，也不能在 A/B 组告诉模型“不能写 Python/不能使用工具”。

T1/T2/T3 的唯一差异是 workspace 中是否有 Tutor Skill，以及 CLI 是否启用 EasySudoku MCP Profile。

### 9.5 结果目录与 Git

建议：
- evals/results/<run_id>/summary.json
- evals/results/<run_id>/summary.csv
- evals/results/<run_id>/report.md
- evals/traces/<run_id>/<episode_id>.jsonl
- evals/traces/<run_id>/<episode_id>.final.md

将 evals/results/、evals/traces/、evals/.local/、本地临时 workspace 和任何 auth/config 文件加入适当的 .gitignore。

默认只把汇总指标和脱敏报告提交到 GitHub；原始 Trace 不自动提交。CI 只跑 mock/fixture/Reference Grader 测试，绝不能在 GitHub Actions 中自动消耗真实 Codex 额度。

---

## 10. CLI 命令与预期交互

Codex 实现完成后，必须提供以下可运行命令（具体模块名可调整，但 README/终端提示统一）：

    # 初始化独立 CODEX_HOME/HOME、关闭记忆、检查登录
    .\evals\scripts\setup-codex-eval.ps1

    # 检查 CLI 版本、登录状态、隔离目录、Skill/MCP 条件
    python -m evals.cli preflight

    # 仅使用 mock/fixture 验证 Runner、Grader 和报告
    python -m evals.cli dry-run

    # 四组真实 Codex CLI Smoke：同一题，每组一次，共 4 Episode
    python -m evals.cli smoke

    # Smoke 全部通过后，由用户明确启动 Pilot
    python -m evals.cli run --suite pilot --seed 20261205 --repeats 1

    # 对某次运行生成/重建报告
    python -m evals.cli report --run-id <RUN_ID>

初始化脚本不得自动复制日常 Codex auth、memory、session、AGENTS 或个人 Skills。第一次登录需要用户完成浏览器 OAuth；后续运行不应再询问用户。

完整 Pilot 的预期 Episode 数为 120。CLI 必须在启动前显示组别、任务数、Episode 总数、模型、MCP commit、Skill hash、并发和预算上限。用户显式启动后才运行。

---

## 11. 实施阶段与验收

### Phase 0：冻结被测版本与 preflight

- 记录当前 Git SHA、版本、Skill SHA-256、MCP schema/tool names、Codex CLI 版本。
- 检查当前 Tutor Skill 是否能在干净 workspace 中被发现。
- 检查本地 STDIO MCP 能否在独立 CODEX_HOME Profile 下启动。
- 检查 A/B/C/D 的条件差异只有 Skill/MCP 可用性。
- 验证 Agent workspace 没有 AGENTS.md、开发 Skills、答案文件或 EasySudoku 源码。

### Phase 1：独立 Grader 和数据集

- 实现独立 Reference Solver，支持 4×4、6×6 两种宫形和 9×9。
- 实现数据生成/抽样、唯一解检查、case manifest、答案标签隔离。
- 实现 T1/T2/T3 的 prompt fixture 和 Grader。
- 为每个规则判分能力写独立单元测试。
- 对不支持的规则标记 manual_review_required，不伪造自动判分。

### Phase 2：Codex CLI Runner

- 实现 CODEX_HOME/HOME 隔离脚本。
- 实现四组 workspace 生成。
- 实现 MCP Profile 开关。
- 实现 Skill 只在 B/D 安装。
- 实现 codex exec --json --ephemeral 调用、Trace 保存、超时和失败处理。
- 实现 Skill/MCP 使用情况解析；不可观测字段标记 unknown。
- 实现固定顺序随机化、串行运行、resume 和 episode budget。

### Phase 3：测试与 Smoke

- Mock adapter 测试不消耗 Codex 额度。
- Reference Grader 对所有固定 fixture 测试通过。
- 真实 Codex CLI Smoke 4/4 启动成功。
- A/B 无 EasySudoku MCP；C/D 能发现五个 MCP Tools。
- B/D 能发现 Tutor Skill；A/C 不包含 Tutor Skill。
- JSONL 和 final output 文件可解析。
- Smoke Trace 不出现开发项目记忆、AGENTS.md 或其他个人 Skill。
- 独立评分能对正确/错误 placement、elimination 和 rule evidence 产生预期标签。

### Phase 4：Pilot（用户明确启动）

运行 120 Episode Pilot。按 A/B/C/D 汇总 T1/T2/T3 的准确率、教学质量、工具使用率、P50/P95、Token/成本和失败类型。输出配对比较和小样本置信区间；明确 Pilot 只能提供初步证据，不能夸大统计显著性。

### Phase 5：报告与迭代建议

生成：
- 四组对比表；
- Skill 主效应、MCP 主效应、组合效应；
- 各任务、难度和尺寸的结果；
- 工具使用率与具体调用分布；
- 代表性成功/失败案例；
- 错误类型分布；
- 效率与成本；
- 数据集、模型、CLI、Skill、MCP 版本和运行命令；
- 下一轮 Skill/MCP/逻辑规则改进建议。

只有实际运行的数据可以写入 docs/evaluation.md。不得把 mock 或 Smoke 的结果写成正式模型 Benchmark。

---

## 12. 结果解释与改进决策

| 观察结果 | 解释与后续动作 |
|---|---|
| B 优于 A，主要体现在无剧透、一步教学、解释清晰 | Skill 的交互价值成立；继续优化触发描述和教学流程 |
| C 优于 A，正确率提高但延迟增加 | MCP 有正确性价值；进一步优化工具调用时机、工具返回大小和冷启动 |
| D 优于 B/C | Skill 与 MCP 有互补；完整组合是最有价值的交付形式 |
| C/D 很少调用 MCP，但结果仍好 | 不强制增加调用；检查 MCP 是否真正被发现，以及 Agent 是否能自主判断何时不需要工具 |
| MCP 调用多但效果无改善 | 检查工具描述、Schema、返回内容和调用策略；调用次数不是成功指标 |
| Skill 触发率低 | 检查 description、安装位置、客户端 Skill discovery 和自然语言触发场景 |
| 结论正确但规则错误 | 加强结构化 evidence、规则验证和 Skill 对 proof_scope 的解释 |
| 困难题频繁停滞 | 根据实际失败规则分布决定是否扩展技巧；当前 13 类技巧不应无数据地继续堆叠 |
| 延迟增加、成本提高 | 报告真实取舍；减少不必要调用，不牺牲必要验证 |
| Skill-only 不提高数学准确率，但提高教学质量 | 仍可能有产品价值；不要只用最终解准确率评价 Skill |

报告必须区分：
- **Agent 整体效果改善**；
- **模型是否实际使用 Skill/MCP**；
- **确定性求解器提供的正确性保障**；
- **模型自己提出的推理是否正确**。

不允许将 Solver-led 的工具答案描述成模型自身推理能力提升。

---

## 13. 发布门槛与 Plugin

本轮只评估，不自动发布 PyPI 包、Skill 市场条目或 Plugin。

完成 Pilot 后再决定：
1. 是否单独发布 Tutor Skill；
2. 是否单独发布 EasySudoku MCP；
3. 是否将它们打包为一个 EasySudoku Plugin。

Plugin 是分发容器，可以包含多个 Skills 和 MCP 配置；Skill 负责工作流程，MCP 负责可执行工具。不要为了插件结构把每一种数独技巧拆成一个 Skill。第一版一个 Tutor Skill + 一个 MCP Server 已足够。

官方 Plugin/Skill 说明：
- Skills：https://learn.chatgpt.com/docs/build-skills
- Plugin 架构：https://developers.openai.com/plugins/concepts/plugins
- Plugin 打包：https://developers.openai.com/plugins/build/plugins

---

## 14. 最终交付清单

Codex 必须完成：

- [ ] evals/ 独立评测工程；
- [ ] 四组条件 A/B/C/D 的自动配置；
- [ ] 独立 CODEX_HOME + HOME 隔离脚本；
- [ ] Codex CLI 登录检查和模型/版本记录；
- [ ] T1/T2/T3 数据、Prompt 和 Reference Grader；
- [ ] 4×4、6×6（2×3/3×2）、9×9 的 Reference Solver；
- [ ] codex exec --json --ephemeral Runner；
- [ ] MCP Profile 只对 C/D 生效；
- [ ] Tutor Skill 只对 B/D 生效；
- [ ] 不限制 Codex 原生工具使用；
- [ ] Skill/MCP 实际触发和工具调用 Trace；
- [ ] JSONL 原始 Trace、最终输出、评分结果和报告；
- [ ] dry-run / mock tests；
- [ ] 4 Episode 真实 Smoke；
- [ ] 120 Episode Pilot 的一条命令（默认不自动启动）；
- [ ] Git 忽略原始 Trace、私有答案、临时 workspace 和凭据；
- [ ] 更新 evals/README.md 与 docs/evaluation.md 的方法说明。

最终向用户汇报：
1. 实际新增文件；
2. 四组隔离如何验证；
3. Codex CLI 版本、登录状态（不泄露账号凭据）、模型与推理强度；
4. MCP/Skill 是否成功发现；
5. dry-run 和 Smoke 的真实结果；
6. Pilot 的准确启动命令和 Episode 数；
7. 未完成项及原因。

**完成标准：Harness 可重复、隔离可验证、评分独立、Trace 可审计、真实 Pilot 可由一条命令启动。**
