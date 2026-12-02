# 变更说明：维护流程改为 PR 审核制

- 日期：2026-12-02
- 修改人：费报组
- 影响文档：`README.md`、`updates/README.md`、`.github/pull_request_template.md`
- 变更类型：流程
- 状态：待审核

## 改了什么

`main` 改为只接收 PR：所有人（含仓库主）先从 `main` 建分支 `updates/日期-主题`，提交后发起 Pull Request，仓库主审核通过再合并；不再直接向 `main` 提交。同时新增 PR 模板，固定写清「改了什么 / 影响文档 / 依据 / 自检」。

## 为什么改（依据）

- 用户确认（2026-12-02）：避免误改或覆盖正式知识库，所有更新走 PR 留痕，可回溯、可回滚。

## 合并位置

- `README.md`「多人共同维护流程（PR 审核制）」
- `updates/README.md`「流程（PR 审核制）」
- 新增 `.github/pull_request_template.md`
