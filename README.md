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

## 多人共同维护流程

1. **同步最新知识库**：
   ```bash
   cd ~/.agents/skills/feibao-smart-support
   git pull
   ```
2. **补充/修订口径或新增原始截图**：
   - 修改 `references/` 下对应 Markdown 文档；
   - 新增截图一律先脱敏（遮挡姓名/手机号/银行卡号/身份证号），保持**无红框原始底图**存入 `references/系统截图/`，不要把红框直接画死在原图上。
3. **提交共享给全员**：
   ```bash
   git add .
   git commit -m "docs: 补充xxx业务口径/截图"
   git push
   ```
   > 不熟悉命令行的同事，也可以直接在 GitHub 网页端打开 `references/` 下对应 `.md` 文件点击编辑图标在线修改并 Commit。

## 动态画红框脚本用法

需要 Python 3 + Pillow（`pip install pillow`）：

```bash
python3 scripts/annotate.py \
  -i references/系统截图/境内差旅报销_费用分摊模块.png \
  -o /tmp/annotated.png \
  -b 0.72,0.18,0.85,0.26
```
