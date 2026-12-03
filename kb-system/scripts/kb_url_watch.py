#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_url_watch.py — 盯住隧道日志，把最新的公网域名同步进 portal/URL.txt。

为什么要单独一个进程：localhost.run 的免费隧道每次重连/被降速后都会换域名，
写域名的那段逻辑挂在 ssh 的管道里，一旦 ssh 被系统踢掉重连、或日志里域名只出现在
不带 https:// 的行里，URL.txt 就会停在旧域名上，用户拿到的链接直接打不开。

用法：
    python3 kb_url_watch.py            # 常驻，每 10 秒看一眼（launchd 用）
    python3 kb_url_watch.py --once     # 只同步一次（脚本里顺手调用）
"""
import os
import re
import sys
import time

KB = os.environ.get("KB_DIR") or os.path.expanduser(
    "~/Documents/cuiyuanke-workbench/工作区/工作/共享知识库系统/01-知识库改动/kb-system"
)
LOG = os.path.join(KB, "portal", "tunnel-lhr.log")
URL = os.path.join(KB, "portal", "URL.txt")
# 地址簿：URL.txt 不进仓库（每次换域名都变），ADDRESS.txt 进仓库，
# 同伴可以拿 raw 链接随时查"当前有效地址"，不用问人。
ADDR = os.path.join(KB, "portal", "ADDRESS.txt")
TAIL = 200000  # 只读日志尾部 200KB，日志轮转到 2MB 也不怕

# 域名形如 463f3eb1032644.app.lhr.life；日志里有时带 https://，有时不带，两种都认
PAT = re.compile(r"(?:https://)?([a-z0-9][a-z0-9-]{3,}\.(?:app\.)?lhr\.life)")


def latest_host():
    try:
        with open(LOG, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - TAIL))
            text = f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return None
    hosts = PAT.findall(text)
    return hosts[-1] if hosts else None


def current():
    try:
        with open(URL, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def write(url):
    tmp = URL + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(url + chr(10))
    os.replace(tmp, URL)  # 原子替换：读的一方永远看不到半个域名
    body = time.strftime("%Y-%m-%d %H:%M:%S") + chr(10) + url + chr(10)
    tmp2 = ADDR + ".tmp"
    with open(tmp2, "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(tmp2, ADDR)


def addr_ok(url):
    """ADDRESS.txt 的最后一非空行是不是这个地址。

    以前这里只判断 os.path.exists(ADDR)：只要文件存在就早退，
    于是 ADDRESS.txt 会永远停在第一次写入的域名上（URL.txt 被别的脚本改过也不会跟着变）。
    """
    try:
        with open(ADDR, encoding="utf-8") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
    except FileNotFoundError:
        return False
    return bool(lines) and lines[-1] == url


def sync(verbose=True):
    host = latest_host()
    if not host:
        return None
    url = "https://" + host
    if url == current() and addr_ok(url):
        return url
    write(url)
    if verbose:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), "URL ->", url, flush=True)
    return url


def main():
    once = "--once" in sys.argv
    last = None
    while True:
        try:
            got = sync()
            if got != last and got:
                last = got
        except Exception as exc:  # 单次失败不能让守夜进程退出
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "warn:", exc, flush=True)
        if once:
            return
        time.sleep(10)


if __name__ == "__main__":
    main()
