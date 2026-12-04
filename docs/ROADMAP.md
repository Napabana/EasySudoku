# Roadmap

当前已交付共享 Core、独立本地 STDIO MCP、Tutor Skill、Vue 教学、历史记录、OCR 与 Z3 引擎。0.3.0 实施与验收见 [实施记录](IMPLEMENTATION_STATUS.md)。

## P0：当前开发任务（Phase 1–2）

- [x] Phase 1：修复局部/全局候选、结论/规则验证、持续候选排除、无剧透提示及错误处理。
- [x] Phase 2A：统一 BoardSpec，支持标准 4×4（2×2 宫）、6×6（2×3/3×2 宫）和 9×9（3×3 宫）；Core、MCP、Skill、Web 手动输入与选定尺寸 OCR 共用拓扑，保留 9×9 兼容性。
- [x] Phase 2B：Naked Single、Hidden Single、Naked Pair、Pointing Pair/Triple、Claiming、Hidden Pair、Naked Triple、X-Wing。
- [x] Phase 2C：Y-Wing、Swordfish、Simple Coloring、XY-Chain、有限链型 AIC；每项提供结构化证据、独立验证、正反例及搜索预算。
- [x] 四种布局至少 60 道唯一解题的确定性回归；独立参考验证、真实 MCP 安装、Web 与 CI 完整验收。

唯一执行依据：[CODEX_PHASE_1_2.md](CODEX_PHASE_1_2.md)。以产品可用性、正确性和可靠教学为优先，不强制模型自主推理。本地证据见 [evaluation.md](evaluation.md)，CI 与线上 SHA 单独核验。

## P1：后续评估与发布

- [ ] 实现并运行 [AGENT_EVALUATION_PLAN.md](AGENT_EVALUATION_PLAN.md) 中的四组对照实验，按尺寸、宫形、难度与技巧分别统计正确率、延迟、成本、教学质量和工具错误。
- [ ] 根据实际结果修正 Skill/MCP；再决定 PyPI、Skill 目录和组合插件的正式发布。
- [ ] 补充各尺寸标注实拍 OCR 的独立评估。

## P2：未来范围（本轮不实现）

- [ ] 更复杂的唯一性技巧、通用 Forcing Chains 等尚未列入本轮的高级技巧。
- [ ] 其他数独变体（对角线、Killer 等额外约束），单独定义规则与验证。
- [ ] 可选 Agent-led 自主推理与外部验证/纠错研究。
- [ ] Web 候选排除链完整可视化、移动端和 PWA。

未实施事项不得记录为已发布功能。
