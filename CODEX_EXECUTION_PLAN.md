# EasySudoku：Codex 自主开发执行计划

**用途：** 将本文件放在 EasySudoku 仓库根目录，交给 Codex 执行。\
**目标：** 完成可独立安装的 EasySudoku Tutor Skill 和本地 STDIO
MCP，使人类与 AI Agent 都能调用同一套可靠的数独求解与验证能力。\
**执行要求：** 自主完成代码、测试、文档和本地验收；全部通过后提交并推送
GitHub。

------------------------------------------------------------------------

## 0. 给 Codex 的执行约定

这是一个长任务。请完成文档中的实现，不要只输出计划。

1.  不要在普通技术决策上询问用户。依据现有代码和本文件作出保守、可逆的决定。
2.  每完成一个阶段，更新
    `docs/IMPLEMENTATION_STATUS.md`，记录状态、变更文件、真实测试命令和结果、遗留问题、下一步。上下文中断时先读取该文件。
3.  不要只创建空目录、模板或 TODO；必须交付可运行实现和测试。
4.  不得伪造测试、安装、CI 或部署结果。
5.  不重写整个项目，不为目录美观大规模搬迁代码。优先增加最小共享 Core
    服务层。
6.  保留现有 Web UI、FastAPI、OCR、Z3、规则引擎和 API 兼容性。
7.  本任务不做手机端/PWA、不做 UI 大改、不做远程 HTTP
    MCP、不增加账号、数据库或云端图片存储。
8.  MCP 第一版必须是**本地 STDIO 服务**，不依赖 Render 网站，不通过 HTTP
    调用线上网站，也不要求启动 FastAPI。
9.  Skill 和 MCP 必须独立可用；组合使用时提供更完整、经过验证的体验。
10. LLM 不进入求解核心运行时路径。模型负责
    Vision、自然语言理解、提出推理假设和讲解；确定性 Core
    负责数独计算、验证和求解。
11. 默认使用 Agent 自身 Vision 识别图片。不得上传图片到第三方 OCR
    服务。现有本地 OpenCV/ONNX OCR 保留给 Web；是否作为 MCP
    可选工具按依赖和模型许可要求决定。
12. 不得覆盖、删除或重置本地已有修改、文件、分支或配置。禁止
    `git reset --hard`、`git clean -fd`、force push。
13. 所有本地验收通过后，才提交并推送本任务改动。只 stage
    本任务相关文件。
14. 只有遇到凭据缺失、远端权限不足、无法安全解决的 Git
    冲突或数据丢失风险时才暂停。其他问题自行处理。

------------------------------------------------------------------------

## 1. 产品定义与目标行为

### 产品定位

**EasySudoku 是一个由确定性约束求解器提供验证能力、支持人类交互和 AI
Agent 调用的可解释数独求解工具。**

三种使用形态：

-   **Web UI：** 人类打开网站，上传图片/手动输入，查看逐步推导。
-   **EasySudoku Tutor Skill：** 指导 AI
    识别、确认、逐步求解数独，并以教学方式引导用户。
-   **EasySudoku MCP：** 为 Agent
    提供本地可执行的棋盘校验、候选数、推导验证和求解工具。

三者共用同一套确定性 Core。

### 职责边界

  -------------------------------------------------------------------------------------
  组件                       职责
  -------------------------- ----------------------------------------------------------
  LLM / Vision               图片理解、棋盘转录、自然语言交流、提出推理假设、解释结果

  Tutor Skill                定义工作流程、工具调用时机、教学交互和失败处理

  MCP                        将 Core 能力暴露为结构化工具

  EasySudoku Core            棋盘校验、候选数、规则推导、Z3 验证、完整求解

  FastAPI                    为现有 Web UI 提供 HTTP API

  Vue UI                     输入、纠错、展示、历史回放
  -------------------------------------------------------------------------------------

Skill 不自己实现求解器；MCP 不管理对话；Core 不依赖 FastAPI、MCP
SDK、Vue 或 LLM。

### 必须支持的三种安装状态

**仅 Skill：** - 使用模型自身 Vision 和推理。 -
引导用户确认识别结果，默认一次讲一步。 - 没有 MCP
时可以继续帮助，但必须说明没有经过 EasySudoku Core
验证，不能伪称已验证。

**仅 MCP：** - Agent 可以直接调用工具，不依赖 Skill。 -
工具返回明确结构化结果和错误状态。

**Skill + MCP：** - Skill 指导 Agent 先验证棋盘，再逐步求解。 - 默认调用
`next_step` 获取确定性推导。 - Agent 或用户提出结论时调用
`verify_deduction`。 - 只有工具明确返回验证成功，才称为"已由 EasySudoku
验证"。

------------------------------------------------------------------------

## 2. 仓库审计与保护

仓库：`https://github.com/Napabana/EasySudoku`

已知基线：

-   Backend：Python、FastAPI、Z3。
-   Frontend：Vue 3、TypeScript、Vite、Tailwind、vue-i18n。
-   OCR：OpenCV + ONNX。
-   Solver：`smt_engine.py`、`heuristic_engine.py`。
-   API：`/health`、`/version`、`/upload`、`/next-step`、`/hint-cell`、`/solve`。
-   Tests：`test_phase1.py`、`test_phase2.py`、`test_phase3.py`、`test_demo.py`、`test_api.py`
    和 `frontend/tests/e2e/`。
-   CI：`.github/workflows/ci.yml` 已覆盖
    Python、前端、Playwright、Docker 和容器健康检查。
-   Dockerfile 显式 COPY 后端文件和模型；新增运行时模块时必须检查 COPY
    列表。
-   仓库已有 README 和多份 docs。

开始前必须执行并记录：

``` bash
pwd
git status --short --branch
git branch --show-current
git remote -v
git log -5 --oneline --decorate
```

随后读取现有 `AGENTS.md`、README、`main.py`、两个 solver
文件、`vision.py`、requirements、Dockerfile、CI，并运行现有测试作为基线。

用户说明本地已有 `AGENTS.md` 尚未
push：必须保留并审查它，不得覆盖。若工作区有其他未提交内容，保留它们，只提交本任务相关文件。不要擅自切换分支或重置工作区。

------------------------------------------------------------------------

## 3. 目标架构：共享 Core，本地 MCP

``` text
                  LLM / Agent
                 /           \
          Tutor Skill       MCP Client
                               |
                         Local STDIO MCP
                               |
                         EasySudoku Core
                         /      |      \
                   Validation Candidates Solver
                                      |
                                Z3 + Human Rules

       Existing Vue UI -> FastAPI -> same EasySudoku Core
```

要求：

-   FastAPI 和 MCP 调用同一套 Core 函数。
-   MCP 不访问 Render，不调用浏览器，不请求自己的线上 API。
-   MCP 不依赖网站、外部 OCR、外部 LLM 或云服务。
-   Core 不依赖 FastAPI、MCP SDK 或 LLM SDK。
-   不得复制出第二套候选数或推理实现。

优先新增 `sudoku_core.py` 作为共享服务层，复用现有 `smt_engine.py` 和
`heuristic_engine.py`。只有确有必要才创建 `easysudoku_core/`
包；若迁移代码，保留现有导入兼容性。不要为美观大规模重构。

建议 Core 函数：

``` python
validate_grid(grid)
get_candidates(grid, row=None, col=None)
verify_deduction(grid, claim)
get_next_step(grid)
solve_grid(grid, check_uniqueness=True)
```

函数签名可以调整，但文档、API、MCP 和测试必须统一。

------------------------------------------------------------------------

## 4. 统一数据契约

### Grid

-   9×9 整数矩阵。
-   `0` 表示空格，`1..9` 表示数字。
-   内部坐标统一 0-based；面向用户展示使用 1-based（R3C5）。
-   拒绝不规则矩阵、布尔值、浮点数、字符串数字和越界值。
-   所有入口检查行、列、宫重复。

### 状态语义

至少区分：

-   `valid`、`invalid_format`、`conflict`、`unsatisfiable`。
-   `unique_solution`、`multiple_solutions`。
-   `deduction_found`、`no_deduction_found`。
-   `verified`、`rejected`、`unsupported_rule`。

特别注意：`no_deduction_found` 不等于无解。

### `validate_grid`

返回格式合法性、直接冲突、可解性、最多计数到 2
的解数量、唯一性和冲突位置。例如：

``` json
{
  "status": "valid",
  "valid_format": true,
  "has_conflicts": false,
  "is_satisfiable": true,
  "solution_count": 1,
  "is_unique": true,
  "conflicts": []
}
```

唯一解检查只需找到最多两个解，不要枚举全部解。

### `get_candidates`

-   不指定坐标时返回所有空格候选数。
-   指定坐标时只返回该格候选数。
-   已填格子不能返回普通候选数。
-   棋盘有冲突时返回明确状态，不返回看似有效的候选数。
-   与现有前端和求解器的候选数逻辑保持一致。

### `next_step`

-   复用现有 Hidden Single、Naked Pair 和 Z3 推导逻辑。
-   不擅自改变现有规则优先级。
-   返回结构化
    `rule_type`、`difficulty`、`target_cell`、`value`、`explanation_key`、`explanation_params`、`candidate_changes`、`verification_type`
    和更新后的棋盘。
-   返回结论必须再经过独立验证。
-   无步骤时返回 `no_deduction_found`。

### `solve`

-   返回一个完整解（如果存在）。
-   同时区分无解、唯一解、多解。
-   不得因为 `solve_full()` 找到一个解就声称题目唯一。
-   保持现有 `/solve` 响应兼容，必要时在 API 层做适配。

------------------------------------------------------------------------

## 5. `verify_deduction`：关键新能力

目标：验证 Agent
或人类提出的结论，而不是只检查"数字放进去有没有直接冲突"。

建议输入：

``` json
{
  "action": "place",
  "row": 2,
  "col": 4,
  "value": 7,
  "rule_type": "hidden_single",
  "unit_type": "row",
  "unit_index": 2
}
```

排除候选数示例：

``` json
{
  "action": "eliminate",
  "row": 2,
  "col": 4,
  "value": 5,
  "rule_type": "naked_pair",
  "pair_cells": [
    {"row": 2, "col": 1},
    {"row": 2, "col": 7}
  ]
}
```

### A. 结论验证：必须实现

先确认原始棋盘合法且至少有一个解，避免无解棋盘导致 UNSAT 空真。

对于 `place`： 1. 目标格必须为空，数字在 1..9。 2.
数字必须是当前候选数。 3. 用 Z3 检查增加 `target_cell != value` 后是否
UNSAT。 4. 只有原始棋盘 SAT、增加不等式后
UNSAT，才能认定该值在所有解中都成立。

对于 `eliminate`： 1. 目标格必须为空，数字在 1..9。 2.
数字必须是当前候选数。 3. 用 Z3 检查增加 `target_cell == value` 后是否
UNSAT。 4. 只有原始棋盘 SAT、增加等式后
UNSAT，才能认定该候选数确实不可能。

### B. 规则验证：必须支持现有主要规则

至少实现：

-   `naked_single`：目标格候选数恰好一个，且与声称数字一致。
-   `hidden_single`：指定行、列或宫中，该数字只有目标格一个可放置位置。
-   `naked_pair`：两个证据格在同一单元；两者候选集均恰好等于同一组两个数字；目标格也在该单元且不是证据格；被排除数字属于该数对。

要求：

-   `rule_type` 缺省时可以只验证结论。
-   若调用者提供 `rule_type`，但规则不受支持，不得返回完整
    `verified=true`。
-   结论正确但规则错误：`conclusion_valid=true`、`rule_valid=false`。
-   结论正确但规则不支持：`rule_valid=null`、`status=unsupported_rule`。
-   不得只根据 AI 的自然语言理由判断规则正确。
-   不得把"当前格子可以填这个数字"误判为"这个数字必然正确"。

返回至少包括：

`status`、`verified`、`conclusion_valid`、`rule_valid`、`verification_method`、`reason_code`、`message`。

`verified=true` 只允许在结论通过、且调用者要求验证的规则也通过时返回。

------------------------------------------------------------------------

## 6. 本地 STDIO MCP

### 实现要求

-   使用官方 Python MCP SDK，优先采用 `FastMCP`。
-   使用 STDIO transport。
-   直接调用 Core，不调用 FastAPI/Render。
-   stdout 只用于 MCP 协议；普通日志写 stderr。
-   工具参数、返回值和错误语义必须清楚。
-   不暴露任意 Python、Shell、URL 请求或文件写入能力。
-   为 MCP 提供独立、最小依赖和可安装 CLI entry
    point：`easysudoku-mcp`。
-   优先用 `uv` 实现用户无需手动建虚拟环境的安装/启动流程。
-   可以新增 `pyproject.toml` 或等价标准包配置；确认从 Git
    仓库安装时确实包含 MCP 和 Core 模块。
-   在干净环境中实际测试安装命令，不能只在开发者已有 venv 中测试。

### 第一版必须提供五个 Tools

  Tool                 参数                        功能
  -------------------- --------------------------- ----------------------------
  `validate_grid`      `grid`                      格式、冲突、可解性、唯一性
  `get_candidates`     `grid`，可选 `row`、`col`   候选数字
  `verify_deduction`   `grid`、结构化 `claim`      验证结论和规则
  `next_step`          `grid`                      返回下一步确定性推导
  `solve`              `grid`                      完整解和唯一性

MCP 工具名必须与 Skill、README、测试完全一致。

README 应提供经当前 Codex CLI
官方文档核实的安装命令。目标命令形式如下，若实际 CLI
语法不同则按官方文档修正：

``` bash
codex mcp add easysudoku -- uvx --from git+https://github.com/Napabana/EasySudoku.git easysudoku-mcp
```

同时提供 TOML 配置备选。不得猜测配置字段。

### OCR 的处理

默认流程：

``` text
User image -> Agent Vision -> 9x9 Grid -> EasySudoku MCP
```

因此 MCP 基础安装不需要 OpenCV、NumPy 或 ONNX。现有 OCR 继续供 Web UI
使用。

只有实现成本很低且不会增加基础安装负担时，才增加可选
`recognize_sudoku_image`： - 只能本地执行，不调用网络 OCR。 - OCR
依赖必须可选。 -
文件大小、类型和路径必须校验；不递归扫描，不任意写文件。 -
不得重新打包或宣称 ONNX 权重拥有 MIT/Apache 许可。`models/MODEL_CARD.md`
已说明模型权重许可尚未单独确认。 -
若许可或模型打包不明确，第一版不实现该可选工具，使用 Agent Vision 即可。

### MCP 测试

覆盖五个工具的
schema、正常调用、错误参数、冲突、无解、推理验证正反例、STDIO
真实工具调用、干净环境安装，以及 stdout 不被普通日志污染。Skill 不安装时
MCP 仍须独立使用。

------------------------------------------------------------------------

## 7. EasySudoku Tutor Skill

创建：

``` text
.agents/skills/easysudoku-tutor/SKILL.md
```

使用标准 Skill YAML frontmatter，至少包含 `name: easysudoku-tutor`
和准确的触发描述。

### 必须指导 Agent 完成的流程

1.  **理解目标**：默认逐步教学；只有用户明确要求才展示完整答案。
2.  **识别图片**：默认使用模型 Vision；转成 9×9 Grid，空格为
    0；不确定的数字不得猜测。
3.  **展示确认**：将识别结果展示给用户；MCP 可用时调用
    `validate_grid`；冲突、无解或多解时说明情况并请求纠正。
4.  **寻找下一步**：MCP 可用时优先调用 `next_step`；用户或 Agent
    提出结论时调用 `verify_deduction`。
5.  **解释**：说明位置、数字、规则和候选数变化；解释必须与结构化结果一致。
6.  **引导用户**：默认一次一步；用户想自己思考时先给提示；询问是否继续。
7.  **更新棋盘**：用户确认后更新 Grid；修改原始数字后重新验证。
8.  **完成**：棋盘填满后验证完整解；区分唯一解和多解。

### 降级行为

MCP 不可用时，Skill 仍应使用模型 Vision
和自身推理继续帮助，但明确标记"未经过 EasySudoku Core
验证"。不得伪造工具调用或验证结果。`no_deduction_found` 不得解释为无解。

### Skill 验证案例

至少提供：清晰图片、模糊图片、错误输入、用户提出错误推导、逐步教学、完整求解、MCP
不可用七种流程案例。使用结构检查和可复现案例，不得虚报真实模型评测结果。

------------------------------------------------------------------------

## 8. Codex 项目开发 Skills

除面向最终用户的 `easysudoku-tutor` 外，创建三个项目开发 Skill：

``` text
.agents/skills/
  easysudoku-development/SKILL.md
  easysudoku-testing/SKILL.md
  easysudoku-release/SKILL.md
```

-   **development**：先读代码和架构；小范围修改；保持 API 兼容；同步更新
    Schema、测试和文档；不绕过确定性验证。
-   **testing**：按影响范围运行 Core、API、MCP、前端和 E2E
    测试；失败时定位原因；不得删除测试或降低断言掩盖问题。
-   **release**：检查 Git、版本、CHANGELOG、README、安装包、MCP
    启动、CI、部署状态；只提交本任务文件；禁止 force push。

------------------------------------------------------------------------

## 9. 项目管理文档

必须新增或更新：

### `docs/ROADMAP.md`

记录当前目标、已完成能力、正在实现能力、后续计划和明确不做事项。控制优先级，不堆积无序想法。

### `docs/CHANGELOG.md`

采用版本记录，区分
Added、Changed、Fixed、Removed、Security。只记录实际完成的内容。

### ADR

创建：

``` text
docs/decisions/
  0001-shared-core-for-web-and-mcp.md
  0002-local-stdio-mcp.md
  0003-skill-mcp-separation-and-verification.md
```

每份包含 Context、Decision、Alternatives、Consequences。记录共享
Core、本地 STDIO、Skill/MCP 分离和推理验证语义等决策。

### `docs/IMPLEMENTATION_STATUS.md`

作为长任务进度的唯一事实来源。每阶段更新状态、修改文件、真实测试结果、未解决问题和下一步。

### README

完整说明产品定位、Web/Skill/MCP 三种用法、Skill 独立安装、MCP
独立安装、组合安装、Codex 配置、五个工具、开发测试、能力边界。保留现有
OCR 来源、许可和评估限制。

------------------------------------------------------------------------

## 10. CI/CD 与 Hooks

### CI

先扩展现有 `.github/workflows/ci.yml`，不要重复创建同类工作流。增加： -
Core 新测试。 - MCP 单元测试和 STDIO 集成测试。 - Python
包构建与干净环境安装检查。 - Skill frontmatter/目录结构检查。 - 工具名与
README/Skill 一致性检查。

继续运行现有 Python、TypeScript、Vue Build、Playwright、Docker Build
和容器健康检查。

### CD / Render

-   检查当前 Render 部署方式。
-   优先使用 Render 原生 GitHub 自动部署，并确保仅在 CI 检查通过后部署。
-   保留现有 Docker 部署。
-   如果 After CI Checks Pass 只能在 Dashboard
    设置，完成仓库侧工作，并在最终报告中准确指出这项外部设置；不得假称已配置。
-   不得把 Deploy Hook、API Token 或其他凭据写入仓库。
-   在可安全实现的情况下，部署后检查线上
    `/health`、`/version`、`/`。只有获得可靠 commit
    标识时才声称线上版本对应本次提交。

### Git Hooks

-   使用少量快速检查，至少包括 `git diff --cached --check`。
-   不要在每次 commit 时运行完整 Playwright/Docker。
-   提供安装本地 Hook 的脚本或说明。
-   不覆盖用户已有 `.git/hooks`。

### Codex Hooks

-   先核实当前 Codex 版本支持的 Hook schema。
-   只配置轻量的任务结束检查，例如 diff 检查和未执行测试提醒。
-   不要每次编辑文件都运行全套测试。
-   无法确认 schema 时，不生成猜测的无效配置。

------------------------------------------------------------------------

## 11. 验收标准

### Core

-   [ ] 9×9、类型、范围校验正确。
-   [ ] 行/列/宫冲突定位正确。
-   [ ] 可解、无解、唯一解、多解区分正确。
-   [ ] 候选数正确。
-   [ ] `next_step` 结果经过验证。
-   [ ] 无下一步不等于无解。

### `verify_deduction`

-   [ ] Forced placement 正反例。
-   [ ] Candidate elimination 正反例。
-   [ ] 无解棋盘不会误报验证成功。
-   [ ] Naked Single、Hidden Single、Naked Pair 正反例。
-   [ ] 结论正确但规则错误时能区分。
-   [ ] 不支持的规则不会返回完整验证成功。

### MCP

-   [ ] 五个工具均可发现并实际调用。
-   [ ] STDIO 正常，stdout 无普通日志。
-   [ ] 不启动 FastAPI、不连接 Render 也能工作。
-   [ ] 干净环境按 README 安装和启动。
-   [ ] 无 Skill 时 MCP 仍独立可用。

### Skill

-   [ ] Codex 能识别 Skill。
-   [ ] Skill 单独使用能指导识别、确认、逐步教学。
-   [ ] Skill + MCP 会先验证棋盘。
-   [ ] 用户提出推理时调用 `verify_deduction`。
-   [ ] MCP 不可用时正确降级，不伪造验证。

### Web 回归

-   [ ] 原有 Python/API 测试通过。
-   [ ] 前端类型检查、构建和 Playwright 通过。
-   [ ] Docker Build 和容器 `/health` 通过。
-   [ ] 首页及 `/upload`、`/next-step`、`/hint-cell`、`/solve` 兼容。

### 三个端到端场景

-   **仅
    Skill**：图片识别、展示棋盘、请求确认、逐步教学；明确没有外部验证。
-   **仅 MCP**：MCP Client 连接本地服务，实际调用五个工具。
-   **Skill + MCP**：Agent
    识别图片、验证棋盘、获取下一步、解释；用户提出数字后验证该结论。

------------------------------------------------------------------------

## 12. 实施阶段与交付物

### Phase 0：审计和基线

读取 AGENTS.md 和关键代码，运行现有测试，创建
`docs/IMPLEMENTATION_STATUS.md`。先确认工作区安全。

### Phase 1：项目规范

完善 AGENTS.md；创建三个开发 Skill、ROADMAP、CHANGELOG、三份 ADR
和状态文件。

### Phase 2：共享 Core

实现统一 Grid 校验、候选数、唯一性检查、`verify_deduction`；FastAPI
最小适配；补充单元和 API 回归测试。

### Phase 3：本地 MCP

实现五个 Tools、STDIO、CLI entry
point、最小依赖、干净环境安装说明和集成测试。

### Phase 4：Tutor Skill

完成独立 Skill、MCP 调用流程、降级行为、七种案例和安装说明。

### Phase 5：文档、CI/CD、Hooks

更新 README/architecture/evaluation；扩展现有 CI；配置快速 Git
Hook、经核实的 Codex Hook；完成可实现的 Render 部署后检查。

### Phase 6：完整验收、提交、推送

执行所有 Core、MCP、Skill、Web、Playwright、Docker 测试；检查
diff、密钥、无关文件；更新文档；提交并推送；等待远端
Actions；检查线上状态并如实记录。

------------------------------------------------------------------------

## 13. Git 提交与推送规则

用户明确希望本地验收通过后直接推送 GitHub：

-   在当前分支工作，不擅自切换。
-   当前分支为 `main` 且 upstream 为 `origin/main`
    时，验收通过后直接推送 `main`。
-   当前分支为其他分支时，推送当前分支到其 upstream；没有 upstream
    时，在确认 `origin` 存在后设置 upstream。
-   不强制要求个人项目创建 PR。
-   禁止 `--force` 和 `--force-with-lease`。
-   远端领先时先 fetch；可安全 fast-forward/rebase
    才继续；冲突无法安全解决时停止。
-   只 stage 本任务文件，不提交无关本地改动。
-   不提交 `.env`、API Key、Token、用户图片、缓存、虚拟环境或本机配置。
-   可以按阶段创建本地提交，但所有验收通过后才最终 push。
-   Push 后检查远端 Actions；不能凭 push 成功就声称 CI 通过。

提交信息按实际阶段组织，例如：

``` text
docs: add EasySudoku implementation plan
feat(core): add shared validation and deduction verification
feat(mcp): add local stdio sudoku tools
feat(skill): add EasySudoku tutor skill
ci: verify mcp package and skill integration
docs: document installation and release workflow
```

------------------------------------------------------------------------

## 14. 最终交付清单

必须留下以下能力和文件（目录可调整，但功能不可缺失）：

``` text
AGENTS.md
.agents/skills/
  easysudoku-tutor/SKILL.md
  easysudoku-development/SKILL.md
  easysudoku-testing/SKILL.md
  easysudoku-release/SKILL.md
mcp_server/
sudoku_core.py 或等价 Core 包
pyproject.toml 或等价可安装包配置
docs/
  ROADMAP.md
  CHANGELOG.md
  IMPLEMENTATION_STATUS.md
  decisions/
README.md
.github/workflows/ci.yml
```

最终报告必须包含：

1.  各 Phase 完成情况。
2.  Core、Skill、MCP 的实际架构。
3.  Skill 独立、MCP 独立、组合安装的准确命令。
4.  五个 MCP 工具的实际参数和返回语义。
5.  所有真实测试命令和结果。
6.  分支、commit SHA、push 状态、GitHub Actions 链接。
7.  线上部署检查结果。
8.  未完成事项及原因。

------------------------------------------------------------------------

## GitHub Issues 的使用原则

这是个人本地开发项目，GitHub Issues
**不是每个任务的强制流程**。本次长任务以 `docs/IMPLEMENTATION_STATUS.md`
作为执行状态和跨会话恢复依据，不需要为每个 Phase 或每个子任务创建
Issue。

只有在以下情况才创建 GitHub Issue： -
一个独立需求需要跨多个开发周期跟踪； - 一个暂时无法解决的 Bug
需要保留上下文； - 未来需要与其他贡献者协作或公开讨论。

不要为了显得流程完整而批量创建
Issue。小问题直接修复；本次执行进度写入状态文档；架构选择写入
ADR；版本变化写入 CHANGELOG。

------------------------------------------------------------------------

## 15. 完成定义

只有同时满足以下条件才算完成：

-   Web 和 MCP 共用同一套 Core。
-   `verify_deduction` 能分别验证结论正确性与规则正确性。
-   MCP 是可独立安装的本地 STDIO 服务，不依赖网站。
-   Skill 是可独立安装的数独导师 Skill。
-   Skill 和 MCP 独立、组合三种模式均有明确行为。
-   Agent Vision 是默认图片识别方式，本地 OCR 不是 MCP 强制依赖。
-   现有 Web/API/OCR/历史功能没有回归。
-   AGENTS、项目 Skills、ROADMAP、CHANGELOG、ADR、README 齐全。
-   CI 覆盖新增能力。
-   本地完整验收通过。
-   改动已提交并成功推送 GitHub。
-   远端 CI 状态已检查并如实记录。

**不要以"代码写完"作为完成标准。以可安装、可调用、可验证、可测试、可推送作为完成标准。**
