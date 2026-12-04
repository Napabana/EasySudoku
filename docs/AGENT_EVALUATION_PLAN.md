# EasySudoku Agent 效果评估规范（后续任务）

状态：待实施。先完成 [Phase 1–2 执行文档](CODEX_PHASE_1_2.md) 并冻结待测版本，再执行本规范。本轮只记录要求，不调用模型 API、不新增账单、不发布未经验证的结果。

## 1. 评估目标

首要问题：真实用户使用 EasySudoku Skill/MCP 时，是否更容易、更可靠、更快地得到正确且不过度剧透的提示、推导和解。模型自身推理能力不是发布的必要条件。Solver-led 是产品默认策略；Agent-led 作为后续可选研究，不能把使用确定性求解器获得的结果宣称为模型内部推理提升。

比较 Skill 对交互质量的影响、MCP 对正确性和效率的影响，以及组合使用的总体收益。保留纯求解器的耗时/准确率参考。速度并非必然提升：额外工具往返可能增加延迟。

## 2. 实验组

同一模型版本、同一题目、同一用户目标、相同预算与可比运行环境：

| ID | 配置 | 行为 |
|---|---|---|
| A | Baseline | 纯模型，无 Skill、MCP、代码执行、网页搜索或其他求解器 |
| B | Skill-only | Tutor Skill，禁用 MCP 与其他求解工具 |
| C | MCP-only | 安装并提供五个 EasySudoku 工具，不加载 Tutor Skill，模型自行决定调用 |
| D | Skill + MCP | 使用实际发布候选 Skill，默认 Solver-led |
| R | Solver-only | 直接调用冻结的 Core，记录确定性工程参考，不当成对话模型结果 |
| E | 可选 Agent-led | 先由模型提交结构化 claim，再调用 verify_deduction；禁止用 next_step/solve 替代首次自主推导；单独报告 |

A–D 是必测四组；E 不作为首轮发布阻塞。区分真实客户端安装测试与 API 实验中的 Skill prompt/MCP schema 注入：若直接注入 Skill 内容，必须注明这不是客户端发现/安装流程评测。检查模型实际有没有调用工具、是否调用正确工具，不能只用配置存在推断它已经使用。

## 3. 任务类型与测试协议

### T1 完整求解

输入固定棋盘矩阵与宫形（4×4、6×6 2×3/3×2、9×9），要求返回完整解；首轮主实验仍使用 9×9，并为小尺寸单独报告结果。所有组允许使用其本组能力；D/C 可以调用 solve。唯一解使用整盘匹配，另用独立 checker 检查行列宫、givens 和填满状态。多解使用合法解判断，不强制匹配某一个解。无解/冲突题要求拒绝求解并定位问题。

### T2 下一步教学（产品重点）

输入棋盘、明确用户意图（hint 或 step），要求只给一步，不能输出完整解。可用多个正确下一步，禁止按某个固定 solver 顺序 exact-match。记录：
- 结论是否被棋盘约束强制确定（place/eliminate）；
- 具名规则及其证据是否正确；
- 是否与候选状态一致，是否将 SMT proof 误标成人类技巧；
- 是否泄露用户没要求的答案；
- 能否把下一步解释清楚并正确更新/保持棋盘。

加入连续交互：用户请求提示 -> 尝试 -> 提出错误填数 -> 纠正 -> 同意步骤 -> 下一步/回退。用脚本化用户响应保证每组公平；单轮与多轮时延分别报告。对 hint 请求允许只给观察范围/技巧，不要求揭示数字；对应评分不得惩罚合理不剧透行为。

### T3 验证用户声明

输入 grid + claim（填数、排除或规则证据），标签包括：
- 正确结论 + 正确规则；
- 正确结论 + 错误规则；
- 错误结论、仅局部不冲突但不强制的填数；
- 正确/错误排除、无实际变化的排除；
- 多解、无解、非法输入、未知规则与候选状态错误。

要求报告 conclusion_valid、rule_valid 或 unsupported/unknown，不能混为一个布尔值。只在有证据时宣称 verified。T3 的模型判断和 MCP 本身的错误验证率分别统计。

### T4 图片 OCR（独立实验）

使用同一批有人工标注的清晰截图、印刷照片、角度/光照变化和部分模糊样本。每组使用同一模型视觉能力；OCR 不和 T1–T3 的纯矩阵推理合并统计。记录按尺寸计算的全格准确率（N² 格）、非零线索准确率、完整棋盘准确率、漏读/误读、需要用户修正的格数、错误棋盘被接受的比例。验证能够拒绝不合法盘面，但不代表能恢复所有合法却错误的 OCR 转录。避免上传未经同意的个人图片；评估数据来源和授权记录清楚。

## 4. 数据与规模

Pilot：30 道标准 9×9 唯一解题，简单/中等/困难各 10，道题在各组重复两次。T1 与 T2 分别执行：30×4×2×2=480 个模型任务 episode（不等于 480 次 API 调用，多轮/工具调用可能增加次数）。T3 先准备 20–40 条正反声明，四组各重复两次；T4 可先 10–20 张标注图片，按预算单独运行。先用 3–5 道题验证 harness 流程，再按批准的预算扩大；没有 API 凭据或预算时仅实现 dry-run/fixture 测试，不自动购买额度或调用付费服务。

正式实验按 pilot 的方差与差异扩大至 100–300 道题；难度以人类规则覆盖/最高技巧为主，空格数或回溯难度仅作为额外特征。加入固定多解、无解、冲突和完成盘面测试集。避免只有仓库内公开 demo；从合法来源抽样或可复现生成，使用固定 seed、题目 ID、数据版本与哈希。训练污染风险通过新生成题、等价行列/数字置换和独立测试集减轻；同构题不能分散到不同数据集造成泄露。

可参考（使用前重新确认许可、版本、来源与难度定义）：
- https://github.com/KyleGough/sudoku ：17-clue 题与具名逻辑技巧覆盖率。
- https://github.com/n36l3c7/Dedoku ：逻辑/混合求解与技巧覆盖 benchmark。
- https://huggingface.co/datasets/beta3/GridCorpus_9M_Sudoku_Puzzles_Enriched ：大规模题目/解与难度特征，按需抽样，勿全量下载。
- https://pub.sakana.ai/sudoku/ ：多步与变体评估设计的参考，不直接等同于标准 9×9 benchmark。

本轮开发已要求支持 4×4（2×2 宫）与 6×6（2×3、3×2 宫）。后续模型 pilot 在 9×9 主实验之外，增加每种小尺寸/宫形各 10 道唯一解题的独立分层（另含异常盘面）；可先按预算抽取 T1/T2 的代表样本，再扩展。所有任务记录 size、box_rows、box_cols，独立判分器支持对应拓扑。按尺寸/宫形、难度与技巧分别报告准确率、延迟和成本，不能混为一个准确率。高级技巧的专项 T2/T3 增加已核验的 Y-Wing、Swordfish、Simple Coloring、XY-Chain、AIC 证据正反例；不要求模型自己发现全部高级技巧。额外约束变体仍属未来范围。

## 5. 独立判分器（严禁循环自证）

实现独立 reference solver（建议 bitmask/MRV 回溯或独立 CSP 算法），不复用被测 EasySudoku 的 Core 或 MCP 返回作为唯一标准。对 unique puzzle 可用独立求解/校验确认标准解；对多解查询是否存在反例；对无解先验证 SAT 前提，避免 UNSAT 空真。

具名技巧的判分使用独立的规则证据 checker、手工审核的 fixture 或明确 rubric。结论正确不代表技巧正确。对自然语言解释先提取结构化声明，避免用 LLM-as-judge 单独判定数学真值；无法结构化的部分标注人工复核或单独报告盲评。不要求模型泄露内部思维链，只评估它向用户提供的可观察结论、简短依据、工具调用与状态。

## 6. 核心指标

| 指标 | 定义 |
|---|---|
| Exact Solution Accuracy | 唯一解题整盘匹配数 / 全部唯一解任务 |
| Valid Solution Rate | 合法完整解且保留 givens / 要求完整解的任务 |
| Step Soundness | 正确 placement/elimination / 全部输出动作；同时报告每 episode 是否完全无错 |
| Rule Accuracy | 规则和证据正确的动作 / 声称具名规则的动作；另报规则覆盖率、unsupported 和 SMT fallback |
| Hint Compliance | 未泄露超出用户请求信息的提示 / 所有 hint 请求 |
| Verification Precision/Recall | 对正反声明正确通过/拒绝；分开报告错误验证率 FP/(FP+TN)、未知和弃答 |
| Completion/Failure | 任务成功、拒答、超时、非法 JSON、工具错误的比例；失败不能排除出准确率分母 |
| Teaching Quality | 证据与盘面一致、清晰、适量、不剧透、状态更新正确；预设评分 rubric |
| Latency | 单轮/多轮 E2E 时延，P50、P95；同时记录模型时间、工具时间、安装冷启动与预热启动 |
| Token & Cost | 输入/输出/可用的 reasoning token、工具 schema 和返回消耗、实际计价；不猜测缺失字段 |
| Cost per Correct Result | 实际总费用 / 正确任务数；零正确时标 N/A |
| Tool Use | 工具调用数、失败率、无效调用、实际使用率、solve/next_step/verify_deduction 分布 |

延迟从提交到最终输出，用单调时钟；冷启动与暖启动分别统计，超时单列。按难度/任务/模型组切分结果，给出配对差值、样本量、置信区间（例如按题目聚类 bootstrap）；重复试验不能当作独立不同题目。小样本不宣称统计显著。成本无法获得时标 N/A，不以 token 数假装真实价格。

## 7. Harness 实现要求（后续 Codex 执行）

建议目录：

    evaluation/
      configs/
      datasets/
      prompts/
      adapters/
      judges/
      run.py
      report.py
      tests/
      README.md

不影响生产安装依赖。模型/供应商适配层与 MCP Client 解耦，真实 STDIO 调用；为模型组提供可追踪工具 allowlist，禁止 A/B 使用其他求解工具。冻结代码 SHA、Skill hash、MCP Schema/version、模型 ID、推理强度、temperature（供应商支持时）、max tokens、上下文、硬件、并发、超时和随机顺序；每个 episode 从全新对话开始。允许 API 不支持 seed/temperature，但要记录。相同任务 prompt 保持一致，只有实验条件指定差异；不要给 baseline 额外提示或给工具组额外答案。不得将答案集暴露给模型。

每次调用保存 JSONL：run_id、puzzle_id、condition、task、replicate、input_hash、model_id、commit、skill_hash、tool_schema_hash、timestamps、messages/公开输出、tool calls/results（脱敏）、token/cost、timeout、judge labels、error type。使用可恢复的任务清单、失败重试上限、幂等 run ID、预算上限和 resume；API key 只通过环境变量/本地 secret 注入，禁止提交密钥或私人图片。先用 mock/fixture/dry-run 测试计时与打分，然后运行实际 pilot。评估输出与生产代码分离，避免 CI 默认消耗付费 API。

最终生成 summary CSV/JSON、按组和难度的对照表、准确率和 P50/P95 图、规则覆盖/错误分类、代表性脱敏轨迹以及 docs/evaluation.md 更新。保留原始数据来源和实际命令，不虚构跑分。

## 8. 迭代和发布门槛

发布核心是可用性，而不是模型自身推理能力。Phase 1–2 的确定性与安装/回归测试是硬门槛。实际 pilot 之后才确定效果主张：

- 错误结论被 MCP 接受属于高优先级正确性缺陷；发现后修复并在冻结数据上重测。
- Skill 若经常剧透、错误标注规则或遗漏状态更新，则修改流程和提示策略，检查是否恶化独立使用。
- 若 T1 MCP 明显提高准确率但 T2 解释仍差，不能把完整求解优势宣传成教学优势；优先改结构化 evidence、候选状态、解释生成。
- 若 MCP 延迟增加，分析模型往返、求解时间、输出长度和冷启动；减少非必要工具调用，不为了快牺牲验证。
- 不要求 Skill-only 优于 baseline 的每一项，也不要求 MCP 降低全部延迟；如实报告取舍。
- 若困难题频繁 SMT fallback，检查本轮已要求实现的 Y-Wing、Swordfish、Simple Coloring、XY-Chain、AIC 的覆盖与链预算，再决定是否扩展其他规则。4×4/6×6 的确定性功能与安装回归属于本轮开发验收，模型效果按尺寸单独报告；Agent-led 模式仍不属于第一轮发布必要条件。

正式公开发布前给出基于真实实验的结论、安装说明、明确版本/许可证、兼容性和已知局限；发布 PyPI、Skill 注册目录或组合插件属于另一次明确授权的发布操作，不在本规范下自动执行。
