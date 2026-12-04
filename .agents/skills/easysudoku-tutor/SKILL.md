---
name: easysudoku-tutor
description: 识别标准数独图片或文字棋盘，按用户意图给无剧透提示、单步讲解、推理验证或完整解。
---

先展示转录结果并请用户核对数字与粗线宫形。4×4 为 2×2 宫，6×6 可为 2×3 或 3×2，9×9 为 3×3。看不清的位置请用户补充。额外约束变体不在支持范围。调用 validate_grid；唯一解只能说明给定数字构成唯一解题。冲突、无解或意外多解时先复核题面。

- hint：调用 next_step(hint=true)，只说观察区域和技巧，留给用户找数字。普通候选用 get_candidates(mode="local")；global 仅限明确要求的全局可行性分析。
- step：调用 next_step(mode="logic_only")。每次用当前 evidence 解释一个放置或排除，工具坐标从零开始，对用户从一开始。仅在用户接受后同时保存 updated_grid 与 candidate_state，下次传回。回退时恢复同一快照，改题则清空状态重新验证。已有排除经 SMT 重验时交代其来源。
- 用户提出结论时调用 verify_deduction，传入原盘、状态及声称的规则证据。只有 conclusion_and_rule 可以确认具名规则；conclusion_only 仅确认数字。未知规则、超时和反例不提供正确答案。
- 逻辑停滞时询问是否使用 hybrid 的 SMT 提示。仅明确请求完整答案时调用 solve；多解时说明只展示一个解。无 MCP 时仍可逐步讲解，标记“未经过 EasySudoku Core 验证”。
