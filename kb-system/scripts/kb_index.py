#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_index — 生成旁挂元数据索引 meta/index.json（不动原件一个字节）。

每篇文档记录: 路径、分组、标题、小节数、字节数、修改时间、哈希、
               维护人(owner)、状态(status)、最后复核(reviewed)、标签(tags)。
owner/status/reviewed 是人工字段，脚本只补机器字段，不覆盖人工字段。
"""
import hashlib
import json
import os
import re
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
INDEX = os.path.join(ROOT, "meta", "index.json")

GROUP_NAMES = {
    "00": "回答规则",
    "01": "事前申请与费用报账",
    "02": "押金与借还款",
    "03": "发票·预算·审批·凭证·支付",
    "04": "基础资料与页面交互",
    "05": "项目组对接与运维台账",
}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def group_of(relpath):
    m = re.match(r"references/(\d\d)-", relpath)
    if m:
        return m.group(1), GROUP_NAMES.get(m.group(1), m.group(1))
    return "00", GROUP_NAMES["00"]


def manual_fields(old, relpath):
    for d in old.get("docs", []):
        if d.get("path") == relpath:
            return {k: d.get(k) for k in ("owner", "status", "reviewed", "tags") if k in d}
    return {}


def build():
    old = {}
    if os.path.exists(INDEX):
        with open(INDEX, "r", encoding="utf-8") as f:
            old = json.load(f)
    docs = []
    images = 0
    base = os.path.join(REPO, "references")
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d != ".obsidian"]
        for fn in sorted(filenames):
            fp = os.path.join(dirpath, fn)
            relp = os.path.relpath(fp, REPO)
            if re.search(r"\.(png|jpe?g|gif|webp)$", fn, re.I):
                images += 1
                continue
            if not fn.endswith(".md"):
                continue
            text = open(fp, "r", encoding="utf-8").read()
            h1 = re.search(r"^#\s+(.+)$", text, re.M)
            sections = re.findall(r"^###\s+(.+)$", text, re.M)
            gid, gname = group_of(relp)
            rec = {
                "path": relp,
                "group": gid,
                "group_name": gname,
                "title": h1.group(1).strip() if h1 else os.path.splitext(fn)[0],
                "sections": len(sections),
                "section_titles": [s.strip() for s in sections],
                "bytes": len(text.encode("utf-8")),
                "chars": len(text),
                "mtime": datetime.fromtimestamp(os.path.getmtime(fp)).isoformat(timespec="seconds"),
                "sha256": sha(fp),
            }
            rec.update(manual_fields(old, relp))
            rec.setdefault("owner", "")
            rec.setdefault("status", "active")
            rec.setdefault("reviewed", "")
            rec.setdefault("tags", [])
            docs.append(rec)
    docs.sort(key=lambda d: d["path"])
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "source": os.path.relpath(base, REPO),
        "doc_count": len(docs),
        "image_count": images,
        "total_bytes": sum(d["bytes"] for d in docs),
        "groups": [{"id": k, "name": v} for k, v in sorted(GROUP_NAMES.items())],
        "docs": docs,
    }
    os.makedirs(os.path.dirname(INDEX), exist_ok=True)
    # generated_at 每次都变；内容没变就不重写，避免定时任务产生纯噪音提交
    a = dict(old); b = dict(payload)
    a.pop("generated_at", None); b.pop("generated_at", None)
    if old and a == b:
        print("索引未变化，不重写: " + INDEX)
    else:
        with open(INDEX, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=1)
        print("索引已生成: " + INDEX)
    print("文档 " + str(len(docs)) + " 篇 / 图片 " + str(images) + " 张 / 正文 " +
          str(payload["total_bytes"]) + " 字节")


if __name__ == "__main__":
    build()
