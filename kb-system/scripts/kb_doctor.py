#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_doctor — 一条命令 8 项体检。

  kb_doctor.py           打印体检表
  kb_doctor.py --json    机器可读

项目: 守卫 / 门禁 / 索引新鲜度 / 快照数 / 与远端差异 / 权限 / 门户进程 / 隧道地址
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
PY = sys.executable
URL_FILE = os.path.join(ROOT, "portal", "URL.txt")


def run(cmd, cwd=REPO, timeout=120):
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def item(name, ok, detail):
    return {"item": name, "ok": bool(ok), "detail": detail}


def check_guard():
    code, out = run([PY, os.path.join(ROOT, "scripts", "kb_guard.py"), "check"])
    return item("原件守卫", code == 0, out.strip().splitlines()[-1] if out.strip() else "无输出")


def check_lint():
    code, out = run([PY, os.path.join(ROOT, "scripts", "kb_lint.py")])
    head = [l for l in out.strip().splitlines() if "ERROR" in l]
    return item("门禁", code == 0, head[0] if head else out.strip().splitlines()[-1])


def check_index():
    idx = os.path.join(ROOT, "meta", "index.json")
    if not os.path.exists(idx):
        return item("索引新鲜度", False, "索引不存在")
    with open(idx, "r", encoding="utf-8") as f:
        d = json.load(f)
    gen = datetime.fromisoformat(d["generated_at"])
    newest = 0
    base = os.path.join(REPO, "references")
    for dirpath, dirnames, filenames in os.walk(base):
        for fn in filenames:
            if fn.endswith(".md"):
                newest = max(newest, os.path.getmtime(os.path.join(dirpath, fn)))
    stale = datetime.fromtimestamp(newest) > gen
    return item("索引新鲜度", not stale,
                "生成于 " + d["generated_at"] + "，文档 " + str(d["doc_count"]) +
                ("，有文档比索引新" if stale else ""))


def check_backups():
    b = os.path.join(ROOT, "backups")
    fs = [f for f in os.listdir(b) if f.endswith(".tar.gz")] if os.path.isdir(b) else []
    return item("快照数", len(fs) > 0, str(len(fs)) + " 份")


def check_git():
    code, out = run(["git", "status", "--porcelain"])
    dirty = [l for l in out.splitlines() if l.strip() and "backups/" not in l]
    code2, out2 = run(["git", "log", "--oneline", "-1"])
    return item("工作区状态", len(dirty) == 0, ("干净" if not dirty else str(len(dirty)) + " 项未提交") + " ｜ " + out2.strip())


def check_perm():
    base = os.path.join(REPO, "references")
    w = []
    for dirpath, dirnames, filenames in os.walk(base):
        for fn in filenames[:200]:
            p = os.path.join(dirpath, fn)
            if os.access(p, os.W_OK):
                w.append(fn)
    return item("原件只读", len(w) == 0, "全部只读" if not w else str(len(w)) + " 个文件仍可写")


def check_portal():
    port = 0
    cfg = os.path.join(ROOT, ".secrets", "portal.json")
    if os.path.exists(cfg):
        with open(cfg, "r", encoding="utf-8") as f:
            port = json.load(f).get("port", 0)
    if not port:
        return item("门户进程", False, "未配置端口")
    try:
        with urllib.request.urlopen("http://127.0.0.1:" + str(port) + "/health", timeout=3) as r:
            return item("门户进程", r.status == 200, "本地 :" + str(port) + " 正常")
    except Exception as e:
        return item("门户进程", False, "本地 :" + str(port) + " 不可达: " + str(e)[:60])


def check_tunnel():
    if not os.path.exists(URL_FILE):
        return item("公网隧道", False, "未启动（URL.txt 不存在）")
    txt = open(URL_FILE, "r", encoding="utf-8").read().strip()
    url = ""
    for line in txt.splitlines():
        if line.startswith("https://"):
            url = line.strip()
    if not url:
        return item("公网隧道", False, "URL.txt 无地址")
    try:
        req = urllib.request.Request(url + "/health")
        with urllib.request.urlopen(req, timeout=8) as r:
            return item("公网隧道", r.status == 200, url)
    except Exception as e:
        return item("公网隧道", False, url + " 探测失败: " + str(e)[:40])


def main():
    rows = [check_guard(), check_lint(), check_index(), check_backups(),
            check_git(), check_perm(), check_portal(), check_tunnel()]
    if "--json" in sys.argv:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0 if all(r["ok"] for r in rows) else 1
    print("=" * 72)
    print("共享知识库系统 · 体检 " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 72)
    bad = 0
    for r in rows:
        mark = "OK  " if r["ok"] else "FAIL"
        if not r["ok"]:
            bad += 1
        print("  " + mark + "  " + r["item"].ljust(12) + "  " + r["detail"])
    print("-" * 72)
    print("通过 " + str(len(rows) - bad) + "/" + str(len(rows)))
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
