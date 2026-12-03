#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_ingest.py —— 知识库智能更新流水线（五步）

用法:
  kb_ingest.py --text "一段新内容" [--title 标题] [--group 分组] [--apply]
  kb_ingest.py --file /tmp/new.md [--title 标题] [--apply] [--json]

五步:
  1 查重     与 references/ 全部小节比对，判 新增 / 需修改 / 已存在
  2 定位     给出目标文档路径 + 归类理由（也可 --group 指定）
  3 组稿     按目标文档既有标题层级生成 markdown 块
  4 预览     打印变更包（类型/路径/要点），并落盘 changes/<时间>-<slug>/
  5 校验     --apply 才合并进 references/，随后 kb_guard build + kb_lint + 回读

默认不合并：只生成变更包与预览。

写入纪律（C4/C5）：--apply 必须同时给 --confirm <确认码>，确认码=预览里的那一个。
确认码由拟写入正文算出，正文一变确认码就变，所以「确认过的内容」与「写入的内容」必然同一份。
没有确认码或对不上，一律拒绝写入，退出码 2。
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(HERE)
REPO = os.path.dirname(KB)
REFS = os.path.join(REPO, "references")
CHANGES = os.path.join(REPO, "changes")
PY = sys.executable
FENCE = chr(96) * 3

GROUPS = [
    ("01-事前申请与费用报账", ["事前申请", "出差申请", "差旅", "招待", "一般费用", "报销单"]),
    ("02-员工押金与借还款业务", ["借款", "押金", "还款", "核销", "冲销", "往来"]),
    ("03-发票·预算·审批·凭证·支付", ["发票", "税额", "红冲", "预算", "审批", "驳回",
                                      "凭证", "记账", "科目", "支付", "付款", "资金"]),
    ("04-基础资料与页面交互", ["主数据", "组织", "人员", "供应商", "标准", "座位",
                               "职级", "打印", "附件", "移动端", "页面"]),
    ("05-项目组对接与运维台账", ["卡点", "报错", "提示", "失败", "无法", "待实测",
                                 "对接人", "分流", "运维"]),
]
DEFAULT_GROUP = "05-项目组对接与运维台账"
LAT = re.compile(r"[a-zA-Z][a-zA-Z0-9_]{2,}")


def norm(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[#>*" + chr(96) + r"|_\-]", " ", s)
    return s


def tokens(s):
    s = norm(s)
    out = set()
    for run in re.findall(r"[\u4e00-\u9fff]+", s):
        if len(run) == 1:
            out.add(run)
        for i in range(len(run) - 1):
            out.add(run[i:i + 2])
    for w in LAT.findall(s):
        out.add(w.lower())
    return out


def load_docs():
    docs = []
    for root, dirs, files in os.walk(REFS):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "系统截图"]
        for fn in sorted(files):
            if not fn.endswith(".md"):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, REPO)
            try:
                text = open(p, encoding="utf-8").read()
            except Exception:
                continue
            docs.append({"path": rel, "abs": p, "text": text,
                         "lines": text.split("\n")})
    return docs


def split_sections(doc):
    secs = []
    cur = {"title": "（文件开头）", "line": 1, "buf": []}
    for i, line in enumerate(doc["lines"], 1):
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            if cur["buf"]:
                secs.append(cur)
            cur = {"title": m.group(2).strip(), "line": i, "buf": [line]}
        else:
            cur["buf"].append(line)
    if cur["buf"]:
        secs.append(cur)
    for s in secs:
        s["text"] = "\n".join(s["buf"])
        s["tok"] = tokens(s["text"])
        s["doc"] = doc["path"]
    return secs


def best_matches(qtok, secs, top=3):
    scored = []
    for s in secs:
        if not s["tok"]:
            continue
        inter = len(qtok & s["tok"])
        if not inter:
            continue
        contain = inter / max(1, len(qtok))
        jac = inter / len(qtok | s["tok"])
        scored.append({"score": round(contain, 3), "jaccard": round(jac, 4),
                       "contain": round(contain, 3), "doc": s["doc"],
                       "title": s["title"], "line": s["line"]})
    scored.sort(key=lambda x: (-x["score"], -x["jaccard"]))
    return scored[:top]


def pick_group(text):
    hits = {}
    for g, kws in GROUPS:
        n = sum(text.count(k) for k in kws)
        if n:
            hits[g] = (n, kws)
    if not hits:
        return DEFAULT_GROUP, "无关键词命中，按默认归入卡点库所在分组"
    g = max(hits, key=lambda k: hits[k][0])
    n, kws = hits[g]
    detail = "、".join("%s×%d" % (k, text.count(k)) for k in kws if text.count(k))
    return g, "关键词命中 " + detail


def slugify(title):
    s = re.sub(r"[^\w\u4e00-\u9fff]+", "-", title).strip("-")
    return s[:40] or "untitled"


def heading_level(doc):
    lv = [len(m.group(1)) for m in
          (re.match(r"^(#{2,4})\s+", l) for l in doc["lines"]) if m]
    if not lv:
        return 2
    return Counter(lv).most_common(1)[0][0]


def build_block(target_doc, title, body):
    body = body.strip()
    if body.startswith("#"):
        return body + "\n"
    if target_doc is None:
        # 新文档：门禁 E1 要求一级标题，故整篇带 #
        return "# %s\n\n%s\n" % (title, body)
    lv = "#" * heading_level(target_doc)
    return "%s %s\n\n%s\n" % (lv, title, body)


def confirm_token(block):
    return hashlib.sha256(block.encode("utf-8")).hexdigest()[:8]


def write_change_pkg(kind, target, group, reason, block, qtext, hits, title):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    d = os.path.join(CHANGES, stamp + "-" + slugify(title))
    os.makedirs(d, exist_ok=True)
    L = []
    L.append("# 变更包：%s" % title)
    L.append("")
    L.append("- 日期：%s" % time.strftime("%Y-%m-%d %H:%M"))
    L.append("- 提出人：用户（会话内提供）")
    L.append("- 执行人：kb_ingest.py 自动生成，待人工复核")
    L.append("- 变更类型：%s" % kind)
    L.append("- 确认码：%s（用户复核后写入时必须原样带回，否则拒绝写入）" % confirm_token(block))
    L.append("- 涉及文档：%s" % target)
    L.append("- 归类理由：%s（分组 %s）" % (reason, group))
    L.append("- 结论来源：用户原话（会话原文，未做外部推断）")
    L.append("")
    L.append("## 1. 为什么要改")
    L.append("")
    L.append("用户提供的原始内容：")
    L.append("")
    L.append("> " + qtext.strip().replace("\n", "\n> "))
    L.append("")
    L.append("查重结果（前 3 条）：")
    for h in hits:
        L.append("- %s §%s（第 %d 行），重合度 %s / 词形相似 %s"
                 % (h["doc"], h["title"], h["line"], h["contain"], h["jaccard"]))
    L.append("")
    L.append("## 2. 改成什么")
    L.append("")
    L.append(FENCE + "markdown")
    L.append(block.rstrip())
    L.append(FENCE)
    L.append("")
    L.append("## 3. 影响面")
    L.append("")
    L.append("- [ ] 同一说法在别的文档里也出现过（见上表重合度 ≥0.3 的条目）")
    L.append("- [ ] 涉及截图需要重截")
    L.append("- [ ] 涉及标准表（差旅标准/座位等级）需要同步")
    L.append("- [ ] 需要通知项目组")
    L.append("")
    L.append("## 4. 核验")
    L.append("")
    L.append("- 谁核的：待填")
    L.append("- 怎么核的：kb_lint.py 门禁 + 人工读一遍")
    L.append("- 核验日期：待填")
    L.append("")
    L.append("## 5. 合并记录")
    L.append("")
    L.append("- 提交：待推送")
    L.append("- 推送时间：待推送")
    L.append("- 快照文件：kb_push.sh 自动生成")
    open(os.path.join(d, "change.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    open(os.path.join(d, "proposed.md"), "w", encoding="utf-8").write(block)
    open(os.path.join(d, ".confirm"), "w", encoding="utf-8").write(confirm_token(block) + chr(10))
    return d


def run(cmd):
    p = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--file")
    ap.add_argument("--title")
    ap.add_argument("--group")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--confirm", help="预览里的确认码；--apply 时必须一致，否则拒绝写入")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    raw = a.text or ""
    if a.file:
        raw = open(a.file, encoding="utf-8").read()
    if not raw.strip():
        print("没有内容：用 --text 或 --file 提供")
        return 2
    title = a.title or (raw.strip().split("\n")[0].lstrip("# ").strip()[:30] or "未命名条目")

    docs = load_docs()
    secs = []
    for d in docs:
        secs.extend(split_sections(d))
    qtok = tokens(raw)
    hits = best_matches(qtok, secs, 3)
    top = hits[0] if hits else {"contain": 0.0, "jaccard": 0.0, "doc": "", "title": "", "line": 0}

    if top["contain"] >= 0.60:
        kind = "已存在无需改动"
    elif top["contain"] >= 0.30 or top["jaccard"] >= 0.18:
        kind = "需修改既有文档"
    else:
        kind = "新增"

    group, reason = pick_group(raw)
    if a.group:
        group = a.group
        reason = "命令行指定"

    if kind in ("需修改既有文档", "已存在无需改动"):
        target = top["doc"]
        target_doc = next(d for d in docs if d["path"] == target)
    else:
        target = os.path.join("references", group, slugify(title) + ".md")
        target_doc = None

    if kind == "已存在无需改动":
        block = ""
    elif kind == "新增":
        block = build_block(None, title, raw)
    else:
        block = build_block(target_doc, title, raw)

    result = {"kind": kind, "group": group, "reason": reason, "target": target,
              "title": title, "hits": hits, "chars": len(raw)}

    if kind == "已存在无需改动":
        result["message"] = "内容已在知识库中，位置见 hits[0]，未生成变更包"
        if a.json:
            print(json.dumps(result, ensure_ascii=False, indent=1))
        else:
            print("类型：已存在，无需改动")
            print("位置：%s §%s（第 %d 行），重合度 %s"
                  % (top["doc"], top["title"], top["line"], top["contain"]))
        return 0

    pkg = write_change_pkg(kind, target, group, reason, block, raw, hits, title)
    result["change_pkg"] = os.path.relpath(pkg, REPO)
    token = confirm_token(block)
    result["confirm"] = token

    if a.apply:
        got = (a.confirm or "").strip().lower()
        if got != token:
            result.update({"applied": False, "refused": "confirm_mismatch"})
            if a.json:
                print(json.dumps(result, ensure_ascii=False, indent=1))
            else:
                print("① 判断：%s" % kind)
                print("② 定位：%s（分组 %s；%s）" % (target, group, reason))
                print("⑤ 拒绝写入：未拿到确认码。变更包已留在 %s"
                      % os.path.relpath(pkg, REPO))
                print("   复核通过后执行：--apply --confirm %s（收到：%s）"
                      % (token, got or "无"))
            return 2
        with open(os.path.join(pkg, ".approved"), "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"token": token, "at": time.strftime("%Y-%m-%d %H:%M:%S"),
                                 "repo": REPO, "target": target}, ensure_ascii=False) + chr(10))

        abs_t = os.path.join(REPO, target)
        os.makedirs(os.path.dirname(abs_t), exist_ok=True)
        old = ""
        if os.path.exists(abs_t):
            os.chmod(abs_t, 0o644)
            old = open(abs_t, encoding="utf-8").read()
        with open(abs_t, "a", encoding="utf-8") as f:
            f.write(("\n" if old else "") + block)
        new = open(abs_t, encoding="utf-8").read()
        added = len(new.split("\n")) - len(old.split("\n"))
        key = title.strip()
        found = key in new
        rc0, out0 = run([PY, os.path.join(HERE, "kb_index.py")])
        rc1, out1 = run([PY, os.path.join(HERE, "kb_guard.py"), "build"])
        rc2, out2 = run([PY, os.path.join(HERE, "kb_lint.py")])
        os.chmod(abs_t, 0o444)
        result.update({"applied": True, "lines_added": added, "readback_ok": found,
                       "index_rc": rc0, "index_tail": out0.strip().split("\n")[-2:],
                       "guard_rc": rc1, "lint_rc": rc2,
                       "guard_tail": out1.strip().split("\n")[-2:],
                       "lint_tail": out2.strip().split("\n")[-4:]})

    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        ok = (not a.apply) or (result.get("guard_rc") == 0 and result.get("lint_rc") == 0)
        return 0 if ok else 1

    print("① 判断：%s" % kind)
    print("② 定位：%s（分组 %s；%s）" % (target, group, reason))
    for h in hits:
        print("   查重：%s §%s L%d 重合 %s" % (h["doc"], h["title"], h["line"], h["contain"]))
    print("③ 组稿：%d 字，%d 行" % (len(block), block.count("\n")))
    print("④ 预览：变更包 %s" % os.path.relpath(pkg, REPO))
    print("   确认码：%s（我复核同意后，才用 --apply --confirm %s 写入）" % (token, token))
    print("----- 拟写入内容 -----")
    print(block.rstrip())
    print("----- 预览结束 -----")
    if a.apply:
        print("⑤ 校验：写入 %d 行，回读%s，索引 rc=%s，守卫 rc=%s，门禁 rc=%s"
              % (result["lines_added"], "命中" if result["readback_ok"] else "未命中",
                 result["index_rc"], result["guard_rc"], result["lint_rc"]))
        for l in result["index_tail"]:
            print("   索引| " + l)
        for l in result["guard_tail"]:
            print("   守卫| " + l)
        for l in result["lint_tail"]:
            print("   门禁| " + l)
    else:
        print("⑤ 未写入（默认只暂存）。确认后加 --apply 合并进 references/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
