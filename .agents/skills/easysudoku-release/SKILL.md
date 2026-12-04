---
name: easysudoku-release
description: 发布 EasySudoku 版本、验证安装包与部署时使用。
---

核对当前分支、SSH 登录账号、作者邮箱、暂存范围、CHANGELOG 和 README。实际安装发布包并调用 MCP。完整本地验收通过后普通推送，按提交 SHA 跟踪 CI。以 /version 的 commit 判断线上版本；将尚未验证的部署单独记录。
