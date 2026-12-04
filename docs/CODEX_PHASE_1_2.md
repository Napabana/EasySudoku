# EasySudoku Phase 1–2：推理语义修复、多尺寸数独与高级逻辑技巧

- 状态：待执行；不是已完成的功能声明。
- 基线：`5dd8524d1d053e35dd81813f307cd5a5f408cebf`（2026-12-04，0.3.0）。
- 本轮目标：优先提高实际使用的正确性、可解释性、无剧透教学和稳定性；不以提升模型自身推理能力为目标。
- 后续模型评估：[AGENT_EVALUATION_PLAN.md](AGENT_EVALUATION_PLAN.md)。本轮不运行付费模型实验。
- 本轮范围：标准 4×4、6×6、9×9 数独，统一棋盘拓扑、五工具、Tutor Skill、Web 与基础/高级逻辑技巧。额外约束变体（对角线、Killer 等）仍不实现，见 [ROADMAP.md](ROADMAP.md)。

## 0. Codex 执行指令

这是一个自主长任务，请实际完成 Phase 1、Phase 2A、Phase 2B、Phase 2C 和最终集成验收，不要只生成方案。先在 9×9 上修复语义，再抽象棋盘拓扑，再扩展基础和高级规则，最后完成 Web、Skill、MCP 的跨尺寸验收。每一阶段通过后继续下一阶段；不要因扩大范围而跳过验证。先读取本文件、现有 AGENTS.md、项目开发 Skills、README、architecture、evaluation、IMPLEMENTATION_STATUS 与 ADR，并检查当前代码和 Git 状态。以当前工作树为准，不覆盖用户本地修改。

- 不在普通实现细节上询问用户；按本文件保守决策并记录理由。
- 逐阶段更新 IMPLEMENTATION_STATUS，记录真实命令、结果、失败原因、剩余事项；会话中断后从记录恢复。
- 保留现有 Vue/FastAPI/Web OCR、独立本地 STDIO MCP、GitHub CI、安装方法；尽量小范围改动。
- 优先 Solver-led：Core 提供可靠的下一步，Skill 控制交互和提示，模型负责识别和讲解；不强制模型先自行推理或反复纠错。
- 不新增外部 OCR、LLM API、远程 MCP、账户、数据库、移动端/PWA；不开始正式模型评估或对外发布。
- 禁止 reset --hard、clean -fd、force push，禁止覆盖用户工作区或提交密钥、图片、缓存和无关文件。
- 本地验收全部通过后可正常提交并 push 到现有 upstream；若当前为 main 且 upstream 为 origin/main，允许普通推送 main。先 fetch，安全同步远端（含本文档提交）；冲突或权限确实无法解决才停止。不得因为需要用户决策而跳过普通开发工作。
- 不伪造 CI、部署、性能、模型准确率、许可证或安装测试结果。GitHub Issues 本轮不强制；不批量创建 Issue。

## 1. 基线审计与复现

检查 sudoku_core.py、smt_engine.py、heuristic_engine.py、mcp_server/__init__.py、main.py、pyproject.toml、test_core.py、test_mcp.py、test_api.py、现有 Vue 类型/API adapter/Playwright 测试与 Tutor SKILL.md。记录基线 SHA、Python/Node/MCP SDK/Z3 版本和测试结果。

将下列问题先变成可复现的失败测试（或明确的兼容性契约测试）：

1. MCP get_candidates 当前返回可出现在完整解中的全局可行值，而非普通 pencil marks。唯一解题中可能泄露所有答案。demo_grid 的 R1C3 局部候选为 [1,2,4]，全局可行值为 [4]。
2. get_next_step 目前调用 verify_deduction 时仅传 place/row/col/value，没有独立验证规则证据。
3. Naked Pair 生成器可直接产生放置步骤，验证器却仅支持其 eliminate 形式。
4. Naked Single 有验证逻辑，但未成为独立生成规则。
5. 仅能返回直接填数的步骤，不能持续记录纯候选排除；Naked Pair 在排除后未立即填数时会丢失有效推导。
6. 结论验证与规则验证的区别不足以通过一个 verified 布尔值表达；无规则、未知规则、规则错误、solver_unknown 必须区分。
7. 求解与候选验证目前可能重复构建/调用 Z3；全局候选返回较长的排除解释。记录真实运行时间和输出大小，不预设优化效果。
8. 当前 Skill 的提示流程可能访问全局候选而泄露答案；多轮候选排除、提示层级和工具失败策略需要明确定义。

先保存基线测试与少量确定性性能记录，再修改；不为了让测试通过而删减原有断言。

## 2. Phase 1：修复推理语义（发布阻塞项）

### 2.1 坐标、棋盘和候选语义

Phase 1 先保持标准 9×9 grid（整数 0..9）并修复语义，Phase 2A 再将所有相关接口推广到 4×4、6×6、9×9。0 代表空格；内外坐标分别为零基和一基，box index 行优先。禁止布尔值、浮点、字符串数字、不规则数组、越界坐标和重复证据格。

保留现有五个 MCP 工具名。为 get_candidates 增加明确模式（建议 mode="local" | "global"，默认 local；若选择其他名称须同步 Skill、Schema 和 README）：

| 模式 | 含义 | 使用场景 |
|---|---|---|
| local | 行列宫直接约束允许的局部候选 | 普通教学、推理证据、默认提示 |
| logical | 可选：local 减去已验证的历史排除 | 连续逻辑推导；若不单设模式，在 local + state 中表达 |
| global | 能出现在至少一个满足全部原题约束的解中的值 | 显式请求的 SMT 分析，不作普通提示 |

返回中标明 candidate_scope / mode。局部候选不调用完整解枚举来缩减集合；不得将 global 值称作 Naked Single 的局部证据。默认局部候选可返回紧凑的结构化坐标和数字，只有按需才给详细解释。对无解或错误盘面返回相应状态；SAT 校验可单独执行并记录，不混淆候选来源。

兼容现有 Web：旧 /hint-cell 和原有依赖 global candidates 的路径保持原有语义，通过显式模式调用共享 Core。不要静默改变旧 HTTP 字段；README/CHANGELOG 明确说明 MCP 默认行为的有意变更。对唯一解示例测试 local [1,2,4] 与 global [4]。

### 2.2 结论证明与规则证明

保留独立的 verify_deduction，并扩展结构化 claim/evidence。原始棋盘必须 SAT，才能证明推导。对 place(r,c,v) 检查 grid ∧ cell != v 是否 UNSAT；对 eliminate(r,c,v) 检查 grid ∧ cell == v 是否 UNSAT。UNKNOWN、超时、无解不能当成证明成功。不能只检查“不冲突”或“与某个解相同”来证明必填。

返回至少保留 status、verified、conclusion_valid、rule_valid、reason_code、verification_method，并新增明确的 proof_scope（建议 conclusion_only / conclusion_and_rule / none）。无规则时允许结论证明通过，但 rule_valid=null；有规则时只有结论和规则均通过才能声称该规则推导已验证。未知规则返回 unsupported_rule，不得静默通过；错误规则与错误结论分别报告。无法确定时用明确状态及 null，而非错误地断言 false 或 true。

next_step 必须将生成的具名规则、单元与证据传入同一规则验证器，再独立验证所有 placement/elimination。若证据缺失、规则校验失败或生成步骤没有进展，不得返回已验证的人类逻辑步骤；返回明确失败或尝试下一个可验证规则。SMT fallback 只证明结论，不得冒充某个人类技巧。

修正当前 1-based explanation_params 与 0-based 工具参数的转换；新增结构化 evidence 字段，不从中文说明或 RnCn 字符串反向解析核心证据。

对 Naked Pair 同时支持：
- 纯排除：两个不同证据格属于同一单元、各有完全相同的两个当前局部/逻辑候选；目标为其他空格，被删除数字属于该数对且原本存在于目标候选中。
- 排除后放置：上述证据成立，且排除后目标仅余声称数字；可作为一个复合步骤验证，或分为排除和 Naked Single 两个已验证步骤。
- 任意重复、跨单元、候选集合不匹配、无实际删除的证据均不得通过。

对局部已经不存在的候选排除，应明确报告 already_excluded/no_progress 或已有直接冲突依据，而不是误称新增的逻辑动作。

### 2.3 可持续候选状态与统一 Step

实现纯 eliminate 与 place 两种动作，允许一个步骤包含同一规则产生的多个实际排除。统一结构至少包含：

    {
      "action": "eliminate",
      "rule_type": "naked_pair",
      "difficulty": "intermediate",
      "evidence": {"unit_type":"row","unit_index":0,
                   "cells":[{"row":0,"col":1},{"row":0,"col":7}],
                   "digits":[2,7]},
      "placements": [],
      "eliminations": [{"row":0,"col":3,"value":2}],
      "updated_grid": "...同一棋盘...",
      "candidate_state": "...更新后的已验证排除...",
      "verification": {"conclusion_valid":true,"rule_valid":true,
                       "verified":true,"proof_scope":"conclusion_and_rule"}
    }

示意 JSON 非实际样例；实现须给出明确可用的 Schema、版本与可复现 fixture。place 同样有结构化目标和规则证据。保留现有 step、row/col/value 等兼容字段（只在有对应填数时赋值），不得伪造纯排除步骤的填数。

MCP 继续无状态：允许 next_step/get_candidates/verify_deduction 接收可选、显式传回的 candidate_state 或等价的可序列化状态。优先实现简单的已验证排除列表，在当前 grid 上重算 local candidates；不信任客户端传入的任意候选掩码。对仍可能成立的错误排除，必须拒绝；对过时或已被填数/局部约束覆盖的排除，明确规范化。每个有效历史排除必须具备可靠证明（可重放规则证据或经确定性约束检查）；禁止仅因输入声称 verified=true 就接受。禁止形成空候选集或无解状态却继续推导。只用经过验证的当前候选作为规则证据。区分用户提供的历史 SMT 排除与纯人类规则链：不能把依赖全局求解信息的链称为 logic-only。

确保逐步调用可持续：一次纯排除后下一次不得重复返回同一排除；填数后重算受影响候选并保留仍有效的历史排除；回退/修改原始题面后重新校验或清空状态。若使用状态 schema，文档须给出完整两次调用示例、归一化规则和失败行为。不要引入隐式全局会话状态。

Web 兼容：保留当前旧 /next-step 的 placement 响应契约，由共享 Core 适配到合法填数（如需要先在内部执行排除链，必须保留真实依据，不能虚构单一规则）；完整排除链优先提供给 MCP。若现有 UI 不能消费纯排除，不强制本轮大改 Vue，也不得把纯排除作为伪造的旧 placement 响应。记录 Web 与 MCP 的具体能力差异；未来再做候选状态 UI。新增能力不得使原有 Web 推导回归。

### 2.4 安全提示、错误处理和运行效率

- 默认 Solver-led，一轮一个步骤；支持 hint / explain / solve 等明确意图。用户只想提示时先给观察区域或技巧，不揭示目标数值、不输出全局候选或完整解。调用 next_step 可以让模型内部获知答案，但 Skill 必须避免将其直接输出到 hint 用户；如 MCP 客户端会公开工具结果，应说明边界，优先增加不含答案的结构化 hint 输出（可用 next_step 的显式 hint 模式，不必新增工具）。
- 用户提出填数/排除时调用 verify_deduction；只有结论与规则均通过才声称规则正确。结论正确、依据错误时纠正依据。反例默认仅给失败原因，不返回完整解或隐含正确数字；显式求解/调试模式才允许更详细反例。
- validate_grid 区分直接冲突、无解、多解、唯一解；图片 OCR 仍需核对，SAT/唯一性不能证明图像转录正确。空棋盘、多解、已填满、合法但无下一步、UNKNOWN/timeout 分别处理。
- 新增合理的单次求解/工具时间预算（可配置，文档注明单位和默认值），对昂贵循环设总预算；不能靠超时将未知分类为 UNSAT。减少重复 solver 构建、重复证明和冗长工具返回；是否缓存由实测决定。同步 CPU 运算不得无意长期阻塞 MCP event loop；优先简单安全方案，不引入复杂并发架构。
- MCP 的五个工具对输入、返回状态、坐标、局部/全局候选、提示/完整解边界有可读 docstring。工具 Schema 与 Skill 一致，必要时改成类型化结果；严格保持 STDIO stdout 干净，普通日志走 stderr。工具调用不访问外部网络、不读任意本地文件。

## 3. Phase 2A：统一 4×4、6×6、9×9 棋盘拓扑

### 3.1 规则与兼容性

本轮支持标准行、列、宫唯一性数独（不同尺寸不是额外约束变体）：

| 棋盘 | 数字域 | 宫高×宫宽 | 宫数量 |
|---|---|---|---|
| 4×4 | 1..4 | 2×2 | 4 |
| 6×6 | 1..6 | 2×3（默认）或 3×2（显式指定） | 6 |
| 9×9 | 1..9 | 3×3 | 9 |

建立一个不可变、集中校验的 BoardSpec 或等价对象，包含 size、box_rows、box_cols、digits、units、peers 和坐标映射；内部以 grid 形状推断 size，无参数的旧 9×9 调用不变。6×6 未指定宫形时使用文档明确的 2×3 默认；Skill 处理图像时必须核对粗线布局，不得将 3×2 误判为默认。MCP、Core 和新 Web 路径都接受可选明确 spec（字段命名一致），校验尺寸和宫拓扑；只接受上述支持组合，不接受任意尺寸、非矩形宫或冲突 spec。宫编号为行优先：box_index=(row // box_rows)*(size // box_cols)+col // box_cols。所有 grid、candidate_state、evidence、验证报告都应与对应 spec 绑定；不能将 6×6 两种宫形的状态互用。

将 Z3 变量域、Distinct 约束、UNSAT Core 标签、局部候选、全局可行值、单元遍历、规则生成/验证、求解唯一性、回放与错误信息统一参数化。消除生产求解路径中隐含的 9、3、81、27 等固定值；旧入口、导入与 9×9 API 兼容性通过适配保留。不得复制三个求解器，也不以回溯替代生产 Z3。每个尺寸的独立参考判分器也支持两种 6×6 拓扑。

### 3.2 产品交付范围

- 五个现有 MCP 工具均支持三种尺寸和两种 6×6 宫形；现有 9×9 调用无需改参数，返回明确 spec，非法组合有结构化错误。真实 STDIO 测试必须覆盖每种布局的 validate、candidates、verify、next_step、solve。
- Tutor Skill 自动根据文本/图像确定尺寸、数字域与宫形；不确定时询问用户，展示对应大小的转录棋盘。候选排除、提示、规则证明、回退、降级和完整求解均沿用统一流程。不要假装已经识别额外约束变体。
- Web：新增简洁的尺寸与 6×6 宫形选择，三种尺寸均支持手动输入、纠错、候选数、提示、逐步填数、完整求解、清空、历史回放及刷新恢复。网格、宫分隔线、数字输入范围、状态持久化和双语文案按 spec 动态变化；旧 9×9 session 可迁移/恢复，切换尺寸需避免无意覆盖题目。保留旧 HTTP 契约，必要时新增兼容参数或版本化接口；不得伪造纯排除填数步骤。完整候选排除链的 Web 可视化仍可后续完善。
- Web 本地 OCR：保留 9×9 默认识别，支持用户先选尺寸/宫形再上传；将切格等与尺寸相关逻辑参数化，沿用现有 ONNX 数字分类器，不重训、不新增外部 OCR。至少用各尺寸和宫形的可复现合成图片验证转录，并保留人工修正入口。若真实照片效果未测，不宣传准确率；若某新尺寸识别链未通过合成验收，明确列为未完成，禁止悄悄使用 9×9 切格或声称支持。Skill 的模型 Vision 路径与本地 OCR 独立。
- 不重做移动端、不做自动尺寸识别（Web 可由用户选择）、不引入对角线/Killer 等额外约束。优先最小 UI 变更与共享逻辑，不重写 Vue。

Phase 2A 验收：四种布局（4×4、6×6 2×3、6×6 3×2、9×9）的规则校验、唯一/多解、局部/全局候选、验证、状态隔离和 Web/MCP 基本流程通过；9×9 基线全部回归后进入技巧扩展。

## 4. Phase 2B：扩展基础与中级人类逻辑技巧

先完成 Phase 1 与 Phase 2A 并通过针对性测试，再扩展技巧。采用小型可组合规则函数：输入当前局部/已验证逻辑候选，返回结构化候选动作及证据；同一规则的生成与校验共享明确的数据契约，但测试使用独立预期证据。所有动作先经过独立 Z3 结论验证，具名规则同时经过规则证据验证。

本轮必须实现、验证并测试：

| 顺序 | 技巧 | 主要动作 |
|---|---|---|
| 1 | Naked Single（显性唯一数） | place |
| 2 | Hidden Single（隐性唯一数） | place |
| 3 | Naked Pair（显性数对） | eliminate，可产生后续 place |
| 4 | Pointing Pair/Triple（宫指向行/列） | eliminate |
| 5 | Claiming / Box-Line Reduction（行/列限制到宫） | eliminate |
| 6 | Hidden Pair（隐性数对） | eliminate |
| 7 | Naked Triple（显性三数） | eliminate |
| 8 | X-Wing（矩形四角） | eliminate |

明确 Pointing 与 Claiming 的方向：前者某宫某数字的候选全部位于同一行/列，排除该行/列在宫外的候选；后者某行/列某数字的候选全部位于同一宫，排除该宫的行/列外候选。Hidden Pair 要求两个数字在一个单元内只可能出现在同两格；Naked Triple 要求三格候选并集恰为三个数字；X-Wing 需要两行（或两列）同一数字的候选恰在相同两列（或两行），排除对应列（或行）其他位置。所有规则只删除真正存在的候选，不能修改 givens。测试包含行、列、宫方向及无效证据的变体。

按难度从简单到复杂尝试；一次成功后从基础规则重新开始。稳定的顺序用于复现与教学，但不要求只有一个合法步骤。新增 mode="logic_only" 和 mode="hybrid"（名称可调整）：logic_only 在已实现的人类规则耗尽时明确报告 stalled/no_deduction_found，不使用全局解伪造技巧；hybrid 可使用现有 Z3 fallback，但必须标明 smt_verification 及 conclusion_only。默认教学优先人类规则；停滞后向用户明确说明是否采用 SMT 提示。不要默认猜测。

## 5. Phase 2C：高级逻辑技巧（本轮必做）

在统一候选状态、规则证据、推理生成/验证及基础技巧稳定后，增加下列五类技巧；总计 13 类规则家族（Pointing Pair/Triple 算一类）。禁止以 SMT 找答案再贴上高级技巧标签。

| 顺序 | 技巧 | 生成/校验核心证据 |
|---|---|---|
| 9 | Y-Wing / XY-Wing | pivot 双候选 {x,y}；两个不同双候选翼格 {x,z}、{y,z} 均与 pivot 互为 peer；目标可见两翼，且有 z，删除 z |
| 10 | Swordfish | 某数字在三条不同 base 行（或列）上的全部候选均位于三条 cover 列（或行），每条 base 至少两个候选且并集恰为三条 cover；删除 cover 中 base 外该数字 |
| 11 | Simple Coloring | 某数字的共轭强链接图（单元内恰有两个候选）；正确二着色；支持同色 peer 冲突导致该颜色不成立，以及目标同时可见两色导致目标候选删除 |
| 12 | XY-Chain | 一条双候选格链，每相邻两格互为 peer 并共享指定连接数字；链内连接数字交替，首尾共享待排除数字；目标可见两个端点且不是证据格，删除该数字 |
| 13 | AIC（Alternating Inference Chains） | 使用候选 literal 节点与可复核的强/弱链接，验证有限交替推理链；至少支持双端点同数字的外部排除和候选假设导出矛盾的有效链型 |

高级技巧要求：
- 证据结构化，包含候选坐标、数字、单元、base/cover、链接类型与每条链接成立依据；证据必须在当前 local 或已验证逻辑候选上成立。强链接表示至少一端为真（如单元内某数字恰剩两位置，或双候选格），弱链接表示两端不能同真（如同格不同数字、peer 同数字）；不得将强链接与弱链接混用、跨不同候选数字错误连接、仅凭 Z3 结论就接受链。
- Simple Coloring 必须验证全部使用的共轭边、着色一致性、实际冲突或双颜色可见证据。XY-Chain 必须验证连续链与端点关系，不允许靠一串无关双候选格证明结论。
- AIC 只需支持上述明确链型，不承诺完整 AIC/Forcing Chain 算法覆盖。用 literal implication graph 或等价显式逻辑验证每一跳：strong 支持 ¬A→B，weak 支持 A→¬B；明确路径起始假设、结尾结论和目标排除如何推出，规则验证器重放证据而非相信链名称。设置可配置深度、节点/搜索次数及时间上限；超限返回 stalled/unknown 或尝试其他已验证规则，绝不返回无依据的推导。
- 每类高级规则至少一个可达且 SAT 的真实 9×9 正例（合法棋盘与经过证明的候选历史）及至少两个不同反例；不能只在人工构造且可能无解的候选矩阵上通过。覆盖行列对称与链中的错误边/错误端点/重复节点等情形；独立参考算法证明动作成立。
- 所有规则在通用 BoardSpec 上运行；若某尺寸/状态没有非平凡适用情形，可报告 not_applicable/stalled 并证明不生成错误动作，不能通过伪造小尺寸 fixture 宣称覆盖。4×4/6×6 对适用技巧应提供真实正例；所有尺寸必须无错误推导和可完成 hybrid 求解。逐条记录按尺寸、技巧的覆盖率与未覆盖原因。
- 默认从简单到复杂，每次实际进展后重启基础扫描。高级链搜索必须有预算；不要求 logic_only 解完所有题。Hybrid 允许 Z3 验证式回退，并明确标注不是人类技巧。
- 可以研究 Dedoku（https://github.com/n36l3c7/Dedoku）与 KyleGough/sudoku（https://github.com/KyleGough/sudoku），复用前核实许可、版本、正确性及归属；不强制引入整套第三方求解器。复杂唯一性技巧（如 Unique Rectangle）、任意 Forcing Chain、Jellyfish 等未列技巧仍放后续，不在本轮无限扩大范围。

## 6. Tutor Skill 调整

修改 .agents/skills/easysudoku-tutor/SKILL.md，保持独立安装与无 MCP 降级；同时适量添加 references/（仅在有明确用途时），不要让触发 prompt 过长。

- 首选 Solver-led：识别 -> 确认原题 -> validate_grid -> 根据用户意图获得一个 next_step -> 用已验证的 evidence 解释 -> 用户同意后更新 grid/state。
- 默认逐步教学；明确区分三档交互：hint（只给观察范围和技巧）、step（一个结论及真实理由）、solve（仅用户明确请求时给完整解）。
- 用户提出推理时校验其 conclusion 和 rule；必要时让用户明确证据，不把 SAT 合法性误说成强制结论。
- 对 pure elimination 维护 candidate_state；用户回退或改题后重新初始化/校验；避免重复同一步。
- 默认不调用 global candidates，不泄露完整解，不把 SMT 结果包装为具名规则，不把 no_deduction_found 当作无解。
- 无 MCP 时仍给审慎、可核对的教学，清楚标记未经过 EasySudoku Core 验证；不伪造调用。Agent-led 自主提议与重试优化属于后续研究，不作为本轮默认流程。
- 明确支持标准 4×4（2×2 宫）、6×6（2×3 或 3×2 宫）、9×9（3×3 宫）；根据输入核对尺寸和宫形。高级技巧用实际结构化证据解释，不能伪称完整 AIC 或全技巧覆盖。对额外约束变体提示暂不支持。
- 更新 docs/tutor-cases.md：局部候选不剧透、纯排除后继续、规则错误、结论-only、无解、多解、逻辑停滞、SMT fallback、错误 OCR、独立 Skill 和独立 MCP。案例测试不是模型准确率实验。

## 7. 确定性测试与验收（不消耗模型 API）

### 7.1 Core

- 对每个新增规则提供至少一个正例和两个反例（不同证据或不满足规则）；覆盖各适用方向。针对纯排除的测试不得要求立即填数。
- 验证所有返回的 placement/elimination：原盘 SAT、反命题 UNSAT、规则证据正确。测试错误结论、正确结论错误规则、未知规则、无解空真、solver_unknown/timeout。
- 独立参考算法（仅测试/评估模块，不替代生产 Z3）检查完整解和必要性。可用独立 bitmask + MRV 回溯并限制最多两个解；针对多解的反例查询检查指定值/不等值可满足性。不能以 EasySudoku 自身作为唯一裁判。
- 对局部候选、全局候选、历史排除、回退、原题修改和重复步骤建立测试。拒绝注入不合法的候选状态。
- 每种技巧有真实非空动作；无变化不算成功。完整回放检查 givens 不变、状态单调进展、无循环、所有动作有效、最终合法。
- 记录简单/中等/困难、唯一解/多解/无解/空盘的固定 fixture；至少 30 道 9×9、10 道 4×4、10 道 6×6 2×3、10 道 6×6 3×2 的不同唯一解题（合计至少 60 道）用于确定性回归，每种布局另有多解、无解、直接冲突、空盘、完整盘面和非法尺寸/宫形样本；各尺寸的 fixture 不必覆盖不适用的高级技巧。固定随机种子和来源/许可，不要求下载大数据集。
- 按尺寸/宫形对 logic_only 与 hybrid 单独记录解题率、规则覆盖率、高级链预算耗尽次数、SMT fallback 数量、耗时（P50/P95、失败/超时、测量环境）。这是 Core 的工程评估，不是 LLM benchmark；不要求 logic_only 解决所有困难题。
- 相比基线记录性能变化；若明显退化先定位，再选择优化或如实记录合理取舍。不要承诺未实测的加速。

### 7.2 MCP、安装与 Skill

- 保留五工具真实 STDIO 测试并覆盖新 Schema、local/global、纯排除状态往返、规则验证、未知/超时、非法状态、跨尺寸/宫形状态注入、四种支持布局、不支持棋盘尺寸。
- 以干净临时环境构建并安装 wheel，验证 CLI、工具发现与调用；检查基础依赖不包含 FastAPI、OpenCV 或 OCR 权重，未连接 Render。
- Skill frontmatter、工具引用一致性检查继续通过；有条件时验证 Codex 能发现 Skill。仅案例模拟不能证明 LLM 行为可靠。
- 旧 API/前端/Playwright/Docker 全部回归：现有命令以 CI 和当前仓库为准。保持 Web 可用性，尤其 /upload、/hint-cell、/next-step、/solve。新增四种布局的 Web 手动输入、宫分隔线、合法输入域、提示、完整求解、回放/刷新、旧 session 恢复、OCR 合成图片与切换尺寸回归；MCP 与 Web 对同一 spec 的求解语义一致。
- 扩展现有 CI 而非重建；快速固定 fixture 进入每次 CI，大样本/耗时测试可提供独立脚本，不拖慢默认开发。
- 若 npm 审计仍提示风险，记录实际风险并单独跟踪，不为此随意跨版本升级。不要关闭检查掩盖问题。

## 8. 文档、版本和提交

更新 README（新工具参数、真实安装方式、提示模式、候选语义、完整 state 示例、兼容性与局限）、docs/architecture.md、docs/evaluation.md（只填实际结果）、docs/tutor-cases.md、docs/CHANGELOG.md、docs/ROADMAP.md、docs/IMPLEMENTATION_STATUS.md；新增 ADR 说明局部/全局候选与显式状态、BoardSpec/6×6 宫形默认值与兼容性、高级链证据和预算的设计取舍。若接口默认语义发生不兼容变化，按现有 0.x 版本策略合理升级（建议 0.4.0），同步实际版本来源与 /version/Docker 默认值，文档写明迁移方式；不假称已经发布 PyPI。

现有实现提交的 CI 已有成功记录；本轮从本地真实回归开始。最终全量本地测试、安装、Docker 容器 health 和 diff/secret 检查通过后正常 commit/push。确认 GitHub Actions 与提交 SHA 对应；若 Render 未配置 CI 后部署或无法读取 Dashboard，记录实际情况，不擅自修改凭据或服务设置。检查线上 /health、/version、首页；区分应用版本与 git_commit。

完成报告：
1. Phase 1、2A、2B、2C 具体实现、文件与兼容性变化。
2. 13 类技巧覆盖、证据结构与 state 使用方式，以及按四种布局的支持矩阵、Web/OCR 验收结果和链搜索边界。
3. 新旧候选语义、推理验证与提示例子。
4. 实际测试、独立参考校验、性能记录和未完成项。
5. commit SHA、push、远端 CI 与部署状态。
6. 留给后续评估文档的接口和固定 fixture。

**完成定义：** Web、Skill、本地 MCP 共用支持四种布局的 Core，现有 9×9 行为不回归；局部候选不会泄露全局答案；具名规则的结论和证据均验证；纯排除可连续使用；13 类技巧均有真实正反测试（不适用的小尺寸如实注明）；Skill 能清楚区分提示/步骤/完整解及未验证状态；三种尺寸 Web 基本流程与明确尺寸 OCR 合成验收通过；至少 60 道确定性题目回归通过；全部本地验收通过并按规则推送。若任何硬门槛无法满足，记录具体阻塞而非将部分实现标记为完成。不要提前执行第二份文档的付费模型实验，不要自动对外发布。
