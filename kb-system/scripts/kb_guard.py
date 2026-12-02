#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_guard — 原件哈希守卫。

用法:
  kb_guard.py build     生成 meta/manifest.json（首次或确认原件合法变更后）
  kb_guard.py check     比对当前原件与清单，有漂移即 exit 1
  kb_guard.py lock      把范本内容设为只读（chmod a-w）
  kb_guard.py unlock    解锁（仅在确需改动原件时使用）
  kb_guard.py list      列出清单文件与哈希

保护范围: references/、SKILL.md、README.md、scripts/（范本自带 annotate.py）
kb-system/ 自身不在保护范围，它是我们新增的治理层。
"""
import hashlib
import json
import os
import stat
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
META = os.path.join(ROOT, "meta")
MANIFEST = os.path.join(META, "manifest.json")

PROTECT_TOP = ["references", "SKILL.md", "README.md", "scripts"]
RO_LOCK = ["references", "SKILL.md", "README.md"]
SKIP_NAMES = (".DS_Store", ".obsidian", "__pycache__")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect():
    out = {}
    for top in PROTECT_TOP:
        p = os.path.join(REPO, top)
        if os.path.isfile(p):
            out[top] = sha256(p)
        elif os.path.isdir(p):
            for dirpath, dirnames, filenames in os.walk(p):
                dirnames[:] = [d for d in dirnames if d not in SKIP_NAMES]
                for fn in filenames:
                    if fn in SKIP_NAMES or fn.startswith("._"):
                        continue
                    fp = os.path.join(dirpath, fn)
                    rel = os.path.relpath(fp, REPO)
                    out[rel] = sha256(fp)
    return out


def cmd_build():
    cur = collect()
    os.makedirs(META, exist_ok=True)
    prev = {}
    if os.path.exists(MANIFEST):
        with open(MANIFEST, "r", encoding="utf-8") as f:
            prev = json.load(f).get("files", {})
    changed = [k for k in cur if k in prev and prev[k] != cur[k]]
    added = [k for k in cur if k not in prev]
    removed = [k for k in prev if k not in cur]
    payload = {
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "repo": REPO,
        "count": len(cur),
        "files": cur,
    }
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("清单已生成: " + MANIFEST)
    print("受保护文件: " + str(len(cur)))
    if prev:
        print("与上一版差异: 改 " + str(len(changed)) + " / 新增 " + str(len(added)) + " / 删除 " + str(len(removed)))
        for k in changed[:20]:
            print("  改 " + k)
        for k in added[:20]:
            print("  增 " + k)
        for k in removed[:20]:
            print("  删 " + k)
    return 0


def cmd_check():
    if not os.path.exists(MANIFEST):
        print("缺少清单，先跑 kb_guard.py build", file=sys.stderr)
        return 2
    with open(MANIFEST, "r", encoding="utf-8") as f:
        base = json.load(f)["files"]
    cur = collect()
    changed = sorted(k for k in cur if k in base and base[k] != cur[k])
    added = sorted(k for k in cur if k not in base)
    removed = sorted(k for k in base if k not in cur)
    if not (changed or added or removed):
        print("OK 原件无漂移，受保护文件 " + str(len(cur)) + " 个全部一致")
        return 0
    print("FAIL 原件发生未登记变更", file=sys.stderr)
    for k in changed:
        print("  改 " + k, file=sys.stderr)
    for k in added:
        print("  增 " + k, file=sys.stderr)
    for k in removed:
        print("  删 " + k, file=sys.stderr)
    print("处理: 若是误改 → git checkout -- <文件> 还原；若确属合法变更 → 评审后 kb_guard.py build 更新清单", file=sys.stderr)
    return 1


def _walk_ro_paths():
    for top in RO_LOCK:
        p = os.path.join(REPO, top)
        if os.path.exists(p):
            yield p


def cmd_lock():
    n = 0
    for p in _walk_ro_paths():
        if os.path.isfile(p):
            os.chmod(p, 0o444)
            n += 1
            continue
        for dirpath, dirnames, filenames in os.walk(p):
            for fn in filenames:
                fp = os.path.join(dirpath, fn)
                st = os.stat(fp).st_mode
                os.chmod(fp, st & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
                n += 1
    print("已锁定 " + str(n) + " 个文件为只读")
    return 0


def cmd_unlock():
    n = 0
    for p in _walk_ro_paths():
        if os.path.isfile(p):
            os.chmod(p, 0o644)
            n += 1
            continue
        for dirpath, dirnames, filenames in os.walk(p):
            for fn in filenames:
                fp = os.path.join(dirpath, fn)
                st = os.stat(fp).st_mode
                os.chmod(fp, st | stat.S_IWUSR)
                n += 1
    print("已解锁 " + str(n) + " 个文件")
    return 0


def cmd_list():
    with open(MANIFEST, "r", encoding="utf-8") as f:
        d = json.load(f)
    print("生成时间: " + d["generated_at"] + "  文件数: " + str(d["count"]))
    for k in sorted(d["files"])[:40]:
        print("  " + d["files"][k][:12] + "  " + k)
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    table = {"build": cmd_build, "check": cmd_check, "lock": cmd_lock,
             "unlock": cmd_unlock, "list": cmd_list}
    if cmd not in table:
        print("用法: kb_guard.py build|check|lock|unlock|list", file=sys.stderr)
        return 2
    return table[cmd]()


if __name__ == "__main__":
    sys.exit(main())
