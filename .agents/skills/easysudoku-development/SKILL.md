---
name: easysudoku-development
description: 维护 EasySudoku 求解器、Web API 或 MCP 数据契约时使用。
---

阅读 sudoku_core.py、调用方和相关回归测试。坐标从零开始，教学展示从一开始。保留 Web 兼容字段与启发式优先级。复用既有规则，修改契约时同步测试、Skill 和 README。推导先检查原盘 SAT，再验证反命题。
