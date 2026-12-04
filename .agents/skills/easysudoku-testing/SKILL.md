---
name: easysudoku-testing
description: 验收 EasySudoku 的求解、安装、教学或 Web 改动时使用。
---

从 docs/IMPLEMENTATION_STATUS.md 恢复进度。对照 .github/workflows/ci.yml 执行受影响的 Python、真实 STDIO、干净安装、Vue、Playwright 和容器检查。检查多解、无解、错误规则和旧响应。记录失败输入与命令，修复后重跑。保留原有断言。
