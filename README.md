# 费用报账与商旅智能客服 Skill（`feibao-smart-support`）

本仓库是一个**跨 AI 通用的标准 Agent Skill**，内置费用报账与商旅一线支持知识库、干净脱敏的原始系统底图，以及按需动态画红框的标注脚本，供费报团队成员共享与共同维护。

## 目录结构

```text
feibao-smart-support/
├── SKILL.md                  # AI 主指令与答题规范（极简直给、防脑补、动态画红框）
├── README.md                 # 安装与团队协作说明
├── scripts/
│   └── annotate.py           # 基于原始底图按需动态画红框（不污染原图）
└── references/               # 完整知识库（20 篇 Markdown + 脱敏原始系统底图）
```

## 团队成员如何安装给自己的 AI

将本仓库克隆到对应 AI 工具的 Skills 目录即可生效：

- **Antigravity / Codex（通用 `.agents` 目录）**：
  ```bash
  git clone <本仓库地址> ~/.agents/skills/feibao-smart-support
  ```
- **Cursor**：
  ```bash
  git clone <本仓库地址> ~/.cursor/skills/feibao-smart-support
  ```
- **Claude Code**：
  ```bash
  git clone <本仓库地址> ~/.claude/skills/feibao-smart-support
  ```

## 多人共同维护流程（PR 审核制）

> `main` 是正式分支，**任何人都不要直接往 `main` 提交**。统一走：**新建分支 → 提交 → 发起 PR → 仓库主审核 → 合并**。

1. **同步最新代码**：
   ```bash
   cd ~/.agents/skills/feibao-smart-support
   git pull origin main
   ```
2. **从 `main` 新建分支**（命名 `updates/日期-主题`）：
   ```bash
   git checkout -b updates/2026-12-02-境外住宿超标 main
   ```
3. **改内容**：
   - 新口径先写 `updates/日期-主题/change.md`，配图放同目录 `assets/`；
   - 确认后再落到 `references/` 下对应 Markdown 文档；
   - 新增截图一律先脱敏（遮挡姓名/手机号/银行卡号/身份证号），保持**无红框原始底图**存入 `references/系统截图/`，不要把红框直接画死在原图上。
4. **提交并推分支**（**不要推 `main`**）：
   ```bash
   git add .
   git commit -m "docs: 补充xxx业务口径/截图"
   git push origin HEAD
   ```
5. **在 GitHub 发起 Pull Request**：base 选 `main`，按模板写清「改了什么 / 依据 / 是否实测」。
6. **仓库主审核后合并**：看 `change.md` 和文件 diff → Approve → Merge → 删除分支。合并后其他人 `git pull` 即同步。

> 不会命令行的同事：直接在 GitHub 网页打开要改的文件点铅笔编辑，提交时选 **Create a new branch for this commit and start a pull request**，同样会走 PR 审核，不会被直接写进 `main`。

## 动态画红框脚本用法

需要 Python 3 + Pillow（`pip install pillow`）：

```bash
python3 scripts/annotate.py \
  -i references/系统截图/境内差旅报销_费用分摊模块.png \
  -o /tmp/annotated.png \
  -b 0.72,0.18,0.85,0.26
```
