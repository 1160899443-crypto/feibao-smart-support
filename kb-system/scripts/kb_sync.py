#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_sync — 上游同步与差异报告。

  kb_sync.py check    只拉不合并，报告 upstream(main) 相比本地改了什么
  kb_sync.py pull     上游领先且本地无未提交改动时 fast-forward 合并
  kb_sync.py diff     列出本地相对上游的差异（我们自己的改动）

上游 = 朋友的原始仓库（origin 是 fork，upstream 是原仓库）。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
REPORT = os.path.join(ROOT, "meta", "sync-report.md")


def run(args, check=False):
    r = subprocess.run(["git", "-C", REPO] + args, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit("git " + " ".join(args) + " 失败: " + (r.stderr or r.stdout))
    return r


def proxied(args):
    return ["-c", "http.proxy=" + proxy_url()] + args


def proxy_url():
    r = subprocess.run(["git", "-C", REPO, "config", "--get", "http.proxy"],
                       capture_output=True, text=True)
    return r.stdout.strip() or "http://127.0.0.1:7897"


def fetch():
    run(proxied(["fetch", "--quiet", "upstream", "main", "--prune"]), check=True)
    run(proxied(["fetch", "--quiet", "origin", "main", "--prune"]), check=True)


def short(sha):
    return sha.strip()[:7]


def write_report(lines):
    body = "\n".join(lines) + "\n"
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(body)
    print(body)
    print("报告已写入: " + REPORT)


def cmd_check():
    fetch()
    ahead = run(["rev-list", "--count", "upstream/main..HEAD"]).stdout.strip()
    behind = run(["rev-list", "--count", "HEAD..upstream/main"]).stdout.strip()
    lines = ["# 上游同步报告", "",
             "本地 " + short(run(["rev-parse", "HEAD"]).stdout) +
             " ｜ upstream/main " + short(run(["rev-parse", "upstream/main"]).stdout), "",
             "- 领先上游: " + ahead + " 个提交（我们的改动）",
             "- 落后上游: " + behind + " 个提交（朋友的新内容）", ""]
    if behind != "0":
        lines.append("## 上游新增提交")
        lines.append("")
        for l in run(["log", "--oneline", "HEAD..upstream/main"]).stdout.strip().splitlines():
            lines.append("- " + l)
        lines.append("")
        lines.append("## 上游改了哪些文件")
        lines.append("")
        for l in run(["diff", "--stat", "HEAD...upstream/main"]).stdout.strip().splitlines():
            lines.append("- " + l)
        lines.append("")
        lines.append("**注意**: 若上游改的文件与本地 changes/ 主题重叠，需人工判断以哪边为准；本工具不自动合并正文。")
    else:
        lines.append("本地已包含上游全部内容，无需同步。")
    write_report(lines)
    return 0


def dirty():
    out = run(["status", "--porcelain"]).stdout
    return bool([l for l in out.splitlines() if not l.startswith("??")])


def cmd_pull():
    fetch()
    behind = run(["rev-list", "--count", "HEAD..upstream/main"]).stdout.strip()
    if behind == "0":
        print("已是最新，无需合并")
        return 0
    if dirty():
        print("本地有未提交改动，先提交或 stash 再合并；已生成差异报告，请人工处理", file=sys.stderr)
        cmd_check()
        return 1
    r = run(proxied(["merge", "--ff-only", "upstream/main"]))
    if r.returncode != 0:
        print("fast-forward 失败，需要人工合并: " + (r.stderr or r.stdout), file=sys.stderr)
        return 1
    print("已合并上游 " + behind + " 个提交")
    print("提醒: 原件哈希已变，执行 kb_guard.py build 后重新 lock")
    return 0


def cmd_diff():
    fetch()
    r = run(["diff", "--stat", "upstream/main...HEAD"])
    print(r.stdout or "本地与上游无差异")
    return 0


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    table = {"check": cmd_check, "pull": cmd_pull, "diff": cmd_diff}
    if cmd not in table:
        print("用法: kb_sync.py check|pull|diff", file=sys.stderr)
        return 2
    return table[cmd]()


if __name__ == "__main__":
    sys.exit(main())
