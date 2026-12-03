#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_entry.py —— 公网入口调度：谁活着，地址簿就指向谁。

背景：现在有两条免账号隧道同时挂着
  cf  : Cloudflare quick tunnel（快，但偶尔被 429 限流）  -> portal/URL-cf.txt
  lhr : localhost.run 免费 SSH 隧道（稳，但免费档被限速）  -> portal/URL-lhr.txt
两条的域名都不是固定的，所以同伴不能记死地址，只能看地址簿。

本脚本每 20 秒做一次：
  1. 当前地址还通 -> 什么都不改（避免来回抖）
  2. 当前不通   -> 按 cf -> lhr 顺序探 /health，第一个 200 的写进 URL.txt 与 ADDRESS.txt
  3. 两条都不通 -> 只在日志里说一句，不动地址簿（保留最后一次可用的记录给人查）

用法：
    python3 kb_entry.py            # 常驻（launchd 用）
    python3 kb_entry.py --once     # 只跑一次
"""
import os
import sys
import time
import urllib.request

KB = os.environ.get("KB_DIR") or os.path.expanduser(
    "~/Documents/cuiyuanke-workbench/工作区/工作/共享知识库系统/01-知识库改动/kb-system"
)
PORTAL = os.path.join(KB, "portal")
URL = os.path.join(PORTAL, "URL.txt")
ADDR = os.path.join(PORTAL, "ADDRESS.txt")
CANDS = [("cf", "URL-cf.txt"), ("lhr", "URL-lhr.txt"), ("fixed", "URL-fixed.txt")]
TIMEOUT = 8


def read(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def probe(url):
    try:
        with urllib.request.urlopen(url + "/health", timeout=TIMEOUT) as r:
            return r.status == 200
    except Exception:
        return False


def write(url, chan):
    tmp = URL + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(url + chr(10))
    os.replace(tmp, URL)
    body = time.strftime("%Y-%m-%d %H:%M:%S") + chr(10) + url + chr(10) + "通道: " + chan + chr(10)
    tmp2 = ADDR + ".tmp"
    with open(tmp2, "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(tmp2, ADDR)


def candidates():
    out = []
    for chan, fn in CANDS:
        u = read(os.path.join(PORTAL, fn))
        if u.startswith("http"):
            out.append((chan, u.rstrip("/")))
    return out


def tick(verbose=True):
    cands = candidates()
    if not cands:
        return None
    cur = read(URL)
    for chan, u in cands:
        if u == cur and probe(u):
            return u
    for chan, u in cands:
        if probe(u):
            write(u, chan)
            if verbose:
                print(time.strftime("%Y-%m-%d %H:%M:%S"), "入口 ->", u, "(" + chan + ")", flush=True)
            return u
    if verbose:
        print(time.strftime("%Y-%m-%d %H:%M:%S"), "两条通道都不通，地址簿保持不变", flush=True)
    return None


def main():
    if "--once" in sys.argv:
        tick()
        return
    while True:
        try:
            tick()
        except Exception as e:  # 单次异常不许把常驻进程带走
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "tick 异常:", e, flush=True)
        time.sleep(20)


main()
