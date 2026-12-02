#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_rollback — 回滚工具。

  kb_rollback.py list                 列出可回滚的 tag 与快照
  kb_rollback.py tag <kb-xxx>         把工作区与历史退回到该 tag（保留原状态的备份分支）
  kb_rollback.py snap <tarball>       只解回 references/ 与 SKILL.md 的内容
  kb_rollback.py undo                 撤销上一次 push（本地退回 HEAD~1，远端需 --force）

回滚前一律先打一个 rescue 分支，避免越滚越糟。
"""
import os
import shutil
import subprocess
import sys
import tarfile
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
BACKUPS = os.path.join(ROOT, "backups")


def run(args, check=False):
    r = subprocess.run(["git", "-C", REPO] + args, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit("git " + " ".join(args) + " 失败: " + (r.stderr or r.stdout))
    return r


def cmd_list():
    print("== 版本 tag ==")
    print(run(["tag", "-l", "kb-*", "--sort=-creatordate"]).stdout.strip() or "(无)")
    print("")
    print("== 本地快照（backups/）==")
    if os.path.isdir(BACKUPS):
        fs = sorted((f for f in os.listdir(BACKUPS) if f.endswith(".tar.gz")), reverse=True)
        for f in fs:
            size = os.path.getsize(os.path.join(BACKUPS, f)) // 1024 // 1024
            print("  " + f + "  " + str(size) + " MB")
        if not fs:
            print("  (无)")
    return 0


def rescue():
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    br = "rescue-" + stamp
    run(["branch", br, "HEAD"], check=True)
    print("已建救援分支: " + br + "（回滚错了可用它找回）")
    return br


def cmd_tag(tag):
    if not tag:
        print("用法: kb_rollback.py tag kb-20261203-1400", file=sys.stderr)
        return 2
    rescue()
    run(["reset", "--hard", tag], check=True)
    print("工作区已退回到 " + tag)
    print("提醒: 原件哈希已变，执行 kb_guard.py build 后重新 lock；推送需 git push --force-with-lease")
    return 0


def cmd_snap(path):
    if not path or not os.path.exists(path):
        print("快照不存在: " + str(path), file=sys.stderr)
        return 2
    rescue()
    with tarfile.open(path, "r:gz") as tf:
        tf.extractall(REPO)
    print("已从快照还原: " + path)
    print("提醒: 执行 kb_guard.py build 更新清单")
    return 0


def cmd_undo():
    rescue()
    run(["reset", "--hard", "HEAD~1"], check=True)
    print("本地已退回上一个提交；远端仍领先，确认无误后执行:")
    print("  git push --force-with-lease origin main")
    return 0


def main():
    if len(sys.argv) < 2:
        return cmd_list()
    cmd = sys.argv[1]
    if cmd == "list":
        return cmd_list()
    if cmd == "tag":
        return cmd_tag(sys.argv[2] if len(sys.argv) > 2 else "")
    if cmd == "snap":
        return cmd_snap(sys.argv[2] if len(sys.argv) > 2 else "")
    if cmd == "undo":
        return cmd_undo()
    print("用法: kb_rollback.py list|tag <t>|snap <f>|undo", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
