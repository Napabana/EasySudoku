# Roadmap

当前已交付共享 Core、独立本地 STDIO MCP、Tutor Skill、Vue 教学、历史记录、OCR 与 Z3 引擎。0.3.0 实施与验收见 [实施记录](IMPLEMENTATION_STATUS.md)。

## P0：当前开发任务（Phase 1–2）

- [ ] 修复局部候选/全局可行值混淆、规则验证与结论验证语义。
- [ ] 支持可持续的纯候选排除状态、无剧透提示和明确的逻辑/SMT 模式。
- [ ] 扩展 Naked Single、Hidden Single、Naked Pair、Pointing Pair/Triple、Claiming、Hidden Pair、Naked Triple、X-Wing。
- [ ] 完成独立参考验证、确定性回归、真实 MCP 安装和原有 Web/CI 验收。

唯一执行依据：[CODEX_PHASE_1_2.md](CODEX_PHASE_1_2.md)。以产品可用性、正确性和可靠教学为优先，不强制模型自主推理。

## P1：后续评估与发布

- [ ] 实现并运行 [AGENT_EVALUATION_PLAN.md](AGENT_EVALUATION_PLAN.md) 中的四组对照实验，分别测准确率、延迟、成本、教学质量和工具错误。
- [ ] 根据真实结果修正 Skill/MCP；评估后再决定 PyPI、Skill 目录和组合插件的正式发布。
- [ ] 补充标注实拍 OCR 的独立评估。

## P2：未来范围（本轮不实现）

- [ ] 基于真实覆盖率扩展 Y-Wing、Swordfish、XY-Chain、AIC 等高级规则。
- [ ] 支持 4×4（2×2 宫）和 6×6（明确 2×3 或 3×2 宫布局）数独；将棋盘尺寸、符号域和宫拓扑参数化，独立设计测试和数据契约。现有 9×9 默认行为及安装保持兼容。
- [ ] 再评估其他数独变体（如对角线、Killer 等额外约束），不默认将标准数独规则应用到变体。
- [ ] 可选 Agent-led 自主推理与外部验证/纠错研究。
- [ ] Web 候选排除链完整可视化、移动端/PWA 等体验优化。

未实施事项不得记录为已发布功能。
