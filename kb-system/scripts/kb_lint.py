#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_lint — 五项门禁检查。

  1 结构   每篇 md 有 H1 标题、无空文件、在 meta/index.json 有登记
  2 引用   markdown 里的本地图片/链接目标必须存在
  3 红线   研发词（F12 / DevTools / traceId / SQL / 接口编码 / 转费报实施）
  4 敏感   手机号、身份证、银行卡（错误级）；邮箱（警告级）
  5 删除   单次提交删除 md>0 篇或图片>3 张 → 阻断

用法:
  kb_lint.py                 跑全部检查
  kb_lint.py --allow-pii     放行敏感信息（仍打印清单，供人工确认）
  kb_lint.py --force-delete  放行删除熔断（必须同时写 reason 到 change.md）
  kb_lint.py --json          机器可读输出

退出码: 0 通过 / 1 有 ERROR / 2 用法错误
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
INDEX = os.path.join(ROOT, "meta", "index.json")

REDLINE = [
    ("F12", r"\bF12\b"),
    ("DevTools", r"DevTools"),
    ("traceId", r"traceId|trace_id"),
    ("SQL", r"\bSQL\b"),
    ("接口编码", r"接口编码|接口code|code值"),
    ("转费报实施", r"转费报实施|转实施组|找实施组"),
]
# 这些文件是规则本身，允许出现红线词（在讲"禁止用它"）
REDLINE_ALLOW = [
    "SKILL.md",
    "references/00-智能客服回答规则.md",
    "references/05-项目组对接与运维台账/待实测清单.md",
    "updates/",
    "kb-system/",
]

PII_ERROR = [
    ("手机号", r"(?<!\d)1[3-9]\d{9}(?!\d)"),
    ("身份证", r"(?<!\d)\d{17}[\dXx](?!\d)"),
    ("银行卡", r"(?<!\d)\d{16,19}(?!\d)"),
]
PII_WARN = [("邮箱", r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")]

IMG_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")

errors = []
warns = []


def err(check, path, line, msg):
    errors.append({"check": check, "path": path, "line": line, "msg": msg})


def warn(check, path, line, msg):
    warns.append({"check": check, "path": path, "line": line, "msg": msg})


def md_files():
    out = []
    base = os.path.join(REPO, "references")
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in (".obsidian",)]
        for fn in filenames:
            if fn.endswith(".md"):
                out.append(os.path.join(dirpath, fn))
    return sorted(out)


def rel(p):
    return os.path.relpath(p, REPO)


def load_index():
    if not os.path.exists(INDEX):
        return None
    with open(INDEX, "r", encoding="utf-8") as f:
        return json.load(f)


def check_structure(files):
    idx = load_index()
    keys = set()
    if idx:
        for d in idx.get("docs", []):
            keys.add(d["path"])
    for p in files:
        relp = rel(p)
        try:
            text = open(p, "r", encoding="utf-8").read()
        except UnicodeDecodeError:
            err(1, relp, 0, "文件不是 UTF-8，无法解析")
            continue
        if not text.strip():
            err(1, relp, 0, "空文件")
            continue
        if not re.search(r"^#\s+", text, re.M):
            err(1, relp, 0, "缺少一级标题（# 标题）")
        if idx is not None and relp not in keys:
            err(1, relp, 0, "未在 meta/index.json 登记（新增文档需补登记）")


def check_refs(files):
    for p in files:
        relp = rel(p)
        lines = open(p, "r", encoding="utf-8").read().splitlines()
        for i, line in enumerate(lines, 1):
            for m in list(IMG_RE.finditer(line)) + list(LINK_RE.finditer(line)):
                t = m.group(1).strip()
                if not t or t.startswith(("http://", "https://", "mailto:", "#", "ftp://")):
                    continue
                t = t.split(" ")[0].strip("<>")
                t = t.replace("%20", " ")
                target = os.path.normpath(os.path.join(os.path.dirname(p), t))
                if not os.path.exists(target):
                    kind = "图片" if m.group(0).startswith("!") else "链接"
                    err(2, relp, i, kind + "目标不存在: " + t)


def allowed_redline(relp):
    return any(relp == a or relp.startswith(a) for a in REDLINE_ALLOW)


def check_redline(files, extra):
    scope = list(files) + extra
    for p in scope:
        relp = rel(p)
        if allowed_redline(relp):
            continue
        try:
            lines = open(p, "r", encoding="utf-8").read().splitlines()
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(lines, 1):
            for name, pat in REDLINE:
                if re.search(pat, line):
                    err(3, relp, i, "出现研发词「" + name + "」: " + line.strip()[:60])


def check_pii(files, allow):
    for p in files:
        relp = rel(p)
        if relp.startswith("kb-system/"):
            continue
        try:
            lines = open(p, "r", encoding="utf-8").read().splitlines()
        except UnicodeDecodeError:
            continue
        for i, line in enumerate(lines, 1):
            # 先剔除 URL 与已打码片段再扫：URL 里的长数字串是单据 ID，不是证件号
            scan = re.sub(r"https?://\S+", " ", line)
            scan = re.sub(r"\S*\*{3,}\S*", " ", scan)
            for name, pat in PII_ERROR:
                m = re.search(pat, scan)
                if m:
                    masked = m.group(0)[:3] + "*" * 5 + m.group(0)[-2:]
                    msg = "疑似" + name + ": " + masked
                    if allow:
                        warn(4, relp, i, msg + "（已放行）")
                    else:
                        err(4, relp, i, msg)
            for name, pat in PII_WARN:
                m = re.search(pat, scan)
                if m:
                    warn(4, relp, i, "含邮箱: " + m.group(0)[:40])


def git_deleted():
    try:
        out = subprocess.run(["git", "-C", REPO, "status", "--porcelain"],
                             capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    dels = []
    for line in out.splitlines():
        if len(line) > 3 and line[0] in "DR" or line.startswith(" D") or line.startswith("D "):
            p = line[3:].strip().strip('"')
            if p:
                dels.append(p)
    return dels


def check_delete(force):
    dels = git_deleted()
    mds = [d for d in dels if d.endswith(".md")]
    imgs = [d for d in dels if re.search(r"\.(png|jpe?g|gif|webp)$", d, re.I)]
    if mds or len(imgs) > 3:
        msg = "删除熔断: md " + str(len(mds)) + " 篇 / 图片 " + str(len(imgs)) + " 张"
        if force:
            warn(5, "-", 0, msg + "（已 --force-delete 放行）")
        else:
            err(5, "-", 0, msg + "；确需删除请带 --force-delete 并在 change.md 写理由")
        for d in dels[:10]:
            print("    待删: " + d, file=sys.stderr)


def main():
    args = sys.argv[1:]
    allow_pii = "--allow-pii" in args
    force_delete = "--force-delete" in args
    as_json = "--json" in args

    files = md_files()
    extra = []
    # 变更包可能在仓库根 changes/（约定位置），也可能在 kb-system/changes/（兼容旧路径）
    for changes_dir in (os.path.join(REPO, "changes"), os.path.join(REPO, "kb-system", "changes")):
        if not os.path.isdir(changes_dir):
            continue
        for dirpath, dirnames, filenames in os.walk(changes_dir):
            dirnames[:] = [d for d in dirnames if d not in ("_template",)]
            for fn in filenames:
                if fn.endswith(".md"):
                    extra.append(os.path.join(dirpath, fn))

    check_structure(files)
    check_refs(files)
    check_redline(files, extra)
    check_pii(files + extra, allow_pii)
    check_delete(force_delete)

    if as_json:
        print(json.dumps({"errors": errors, "warns": warns}, ensure_ascii=False, indent=1))
        return 1 if errors else 0

    print("扫描文档: " + str(len(files)) + " 篇（外加变更包 " + str(len(extra)) + " 篇）")
    print("ERROR " + str(len(errors)) + " 项 / WARN " + str(len(warns)) + " 项")
    for e in errors:
        print("  [E" + str(e["check"]) + "] " + e["path"] + ":" + str(e["line"]) + "  " + e["msg"])
    for w in warns[:30]:
        print("  [W" + str(w["check"]) + "] " + w["path"] + ":" + str(w["line"]) + "  " + w["msg"])
    if len(warns) > 30:
        print("  ... 其余 " + str(len(warns) - 30) + " 条警告从略")
    if errors:
        print("门禁未通过，禁止提交")
        return 1
    print("门禁通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
