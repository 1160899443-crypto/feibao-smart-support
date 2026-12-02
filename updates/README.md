# updates —— 知识库增量修改区

本目录**只放对知识库的修改与新增内容**（含 AI 生成物），`references/`、`scripts/`、`SKILL.md` 保持原样，避免生成内容混入正式知识库。

## 目录规范

```text
updates/
├── README.md                 # 本说明
├── _template/change.md       # 变更说明模板
└── YYYY-MM-DD-主题/          # 每次修改建一个
    ├── change.md             # 改了什么、为什么改、依据
    └── assets/               # 标注图/截图（原始底图仍引用 references/系统截图/）
```

## 流程（PR 审核制）

1. 新口径、纠错、新增问答一律先落在 `updates/YYYY-MM-DD-主题/`，**不直接改 `references/`**。
2. `change.md` 写清：影响哪篇文档、改了什么、依据（系统实测 / 配置表 / ONES 工单号）。
3. 从 `main` 新建分支 `updates/YYYY-MM-DD-主题`，把本目录与 `references/` 的改动一起提交。
4. 推送分支并在 GitHub 发起 **Pull Request**（**不要直接推 `main`**），由仓库主审核。
5. 审核通过后把 `change.md` 状态改为「已合并」，合并 PR；其他人 `git pull` 即同步。

## 约定

- 原始截图不改、不覆盖；需要红框先用 `scripts/annotate.py` 输出到本目录 `assets/`。
- 文件名用中文主题，日期用 `YYYY-MM-DD`。
