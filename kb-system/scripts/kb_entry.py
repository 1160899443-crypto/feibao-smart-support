#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_entry.py —— 公网入口调度：谁活着、谁快，地址簿就指向谁。

背景：现在有两条免账号隧道同时挂着
  cf  : Cloudflare quick tunnel（域名随机，偶尔 429/QUIC 抖动）   -> portal/URL-cf.txt
  lhr : localhost.run 免费 SSH 隧道（域名随机，免费档会限速）      -> portal/URL-lhr.txt
两条的域名都不是固定的，所以同伴不能记死地址，只能看地址簿 ADDRESS.txt。

本脚本每 20 秒做一次：
  1. 收集候选：三份通道文件（cf / lhr / fixed）+ 两份隧道日志里最近发布过的域名 + URL.txt 里的当前地址
  2. 逐个探 /health，记下耗时
  3. 选择规则：
     - 当前地址活着且耗时 <= SLOW_OK 秒  -> 不动（避免来回抖）
     - 当前地址活着但很慢（隧道抖动常见 10s+），另有快 3 秒以上的通道 -> 切过去（10 分钟内最多切一次）
     - 当前地址不通 -> 取所有活着的通道里最快的
     - 全都不通 -> 只在日志里说一句，地址簿保持最后一次可用记录，供人排查
  4. 变了就同时写 URL.txt（本机）与 ADDRESS.txt（进仓库，给别人看）

为什么不全信通道文件：包装脚本写文件可能失败（launchd 子进程里 mv 报
Operation not permitted，实测于 2026-12-03），日志里明明有域名，文件却停在旧值。
日志是隧道的原话，比转手写的文件可信，所以日志也算候选来源。

用法：
    python3 kb_entry.py            # 常驻（launchd 用）
    python3 kb_entry.py --once     # 只跑一次，打印决策结果
    KB_DEBUG=1 python3 kb_entry.py --once   # 打印每个候选的探活明细
"""
import os
import re
import socket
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
LOGS = [("cf", "tunnel-cfq.log"), ("lhr", "tunnel-lhr.log")]

TIMEOUT = 12         # 普通候选探活上限
CUR_TIMEOUT = 25     # 当前地址的复查上限：免费隧道抖到 13s 是常事，8s 就判死会误切地址
SLOW_OK = 6.0        # 当前地址慢于这个值，就去看有没有更快的
SWITCH_GAP = 3.0     # 比当前快这么多才值得切
SWITCH_COOLDOWN = 600  # 两次"因为慢而切换"之间至少隔 10 分钟
LOGFETCH_BYTES = 400 * 1024  # 只读日志尾部，别把 20MB 日志整个读进内存

SWITCH_FILE = os.path.join(PORTAL, ".last-speed-switch")
URL_RE = re.compile(r"https://[a-z0-9]+(?:-[a-z0-9]+)*\.(?:trycloudflare\.com|(?:app\.)?lhr\.life)")


def read(p):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except FileNotFoundError:
        return ""


def tail_text(path, limit=LOGFETCH_BYTES):
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - limit))
            return f.read().decode("utf-8", "replace")
    except OSError:
        return ""


def probe(url, timeout=None):
    """返回 (是否 200, 耗时秒)；失败时耗时是 None。"""
    t0 = time.time()
    try:
        with urllib.request.urlopen(url + "/health", timeout=timeout or TIMEOUT) as r:
            ok = r.status == 200
            dt = time.time() - t0
            return (ok, dt)
    except Exception as e:
        if os.environ.get("KB_DEBUG"):
            print("  探活失败", url, type(e).__name__, e, flush=True)
        return (False, None)


def lan_ip():
    """本机局域网地址。UDP connect 不发包，只让内核告诉我们出口网卡的 IP；
    换网段（今天就从 192.168.1.x 变成 10.30.39.x）时这里会自动跟着变。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        return ip if ip and not ip.startswith("127.") else ""
    except OSError:
        return ""
    finally:
        s.close()


def write(url, chan):
    """写 URL.txt（本机当前地址）与 ADDRESS.txt（进仓库给别人看）。

    ADDRESS.txt 固定四行：时间 / 公网地址 / 通道 / 局域网地址。
    同伴不在同一网络时看第二行，在同一局域网时看第四行（第 2 行解析只认 lines[1]，
    所以第 4 行是纯附加信息，不会影响既有脚本）。
    """
    ip = lan_ip()
    lines = [time.strftime("%Y-%m-%d %H:%M:%S"), url, "通道: " + chan]
    if ip:
        lines.append("局域网: http://" + ip + ":7801")
    for path, body in (
        (URL, url + chr(10)),
        (ADDR, chr(10).join(lines) + chr(10)),
    ):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(body)
            f.flush()
        os.replace(tmp, path)


def addr_url():
    lines = [x for x in read(ADDR).splitlines() if x.strip()]
    return lines[1].strip() if len(lines) > 1 else ""


def ensure_addr(url, chan):
    """当前通道可用时也要保证 ADDRESS.txt 指向它——否则地址簿会停在旧域名。"""
    if addr_url() != url or lan_ip() not in read(ADDR):
        write(url, chan)


def log_domains():
    """从隧道日志尾部抓最近出现过的域名，新的在前，去重。"""
    out = []
    for chan, fn in LOGS:
        text = tail_text(os.path.join(PORTAL, fn))
        for u in reversed(URL_RE.findall(text)):
            item = (chan, u.rstrip("/"))
            if item not in out:
                out.append(item)
        if len(out) > 8:
            break
    return out[:8]


def candidates():
    out = []
    for chan, fn in CANDS:
        u = read(os.path.join(PORTAL, fn))
        if u.startswith("http"):
            item = (chan, u.strip().rstrip("/"))
            if item not in out:
                out.append(item)
    for item in log_domains():
        if item not in out:
            out.append(item)
    cur = read(URL)
    if cur.startswith("http"):
        cur = cur.rstrip("/")
        if all(u != cur for _, u in out):
            out.append(("cur", cur))
    return out


def cooldown_left():
    try:
        last = float(read(SWITCH_FILE) or 0)
    except ValueError:
        return 0
    return max(0, int(SWITCH_COOLDOWN - (time.time() - last)))


def tick(verbose=True):
    cands = candidates()
    if not cands:
        if verbose:
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "没有任何候选地址（通道未启动？）", flush=True)
        return None

    cur = read(URL).rstrip("/")
    alive = []  # [(耗时, chan, url)]
    for chan, u in cands:
        ok, dt = probe(u)
        if not ok and u == cur:
            # 当前地址第一次不通，用更长超时复查一次：真实抖动常落在 12-20 秒
            ok, dt = probe(u, CUR_TIMEOUT)
        if ok:
            alive.append((dt, chan, u))
        elif verbose and os.environ.get("KB_DEBUG"):
            print("  不通", chan, u, flush=True)

    if not alive:
        if verbose:
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "所有通道都不通，地址簿保持不变", flush=True)
        return None

    alive.sort()
    best_dt, best_chan, best = alive[0]
    cur_dt = next((dt for dt, _, u in alive if u == cur), None)

    if cur_dt is None:
        write(best, best_chan)
        if verbose:
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "当前地址不通，切到", best, "(" + best_chan + ")", "%.1fs" % best_dt, flush=True)
        return best

    ensure_addr(cur, next(chan for _, chan, u in alive if u == cur))

    if cur_dt > SLOW_OK and best_dt + SWITCH_GAP < cur_dt:
        if cooldown_left() > 0:
            if verbose and os.environ.get("KB_DEBUG"):
                print("  当前 %.1fs 偏慢，但有冷却 %ds，先不切" % (cur_dt, cooldown_left()), flush=True)
            return cur
        write(best, best_chan)
        try:
            with open(SWITCH_FILE, "w", encoding="utf-8") as f:
                f.write(str(int(time.time())))
        except OSError:
            pass
        if verbose:
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "当前 %.1fs 偏慢，切到" % cur_dt, best, "(" + best_chan + ") %.1fs" % best_dt, flush=True)
        return best

    if verbose and os.environ.get("KB_DEBUG"):
        print("  保持", cur, "%.1fs" % cur_dt, flush=True)
    return cur


def main():
    if "--once" in sys.argv:
        u = tick()
        if u:
            print("当前入口:", u)
        return
    while True:
        try:
            tick()
        except Exception as e:  # 单次异常不许把常驻进程带走
            print(time.strftime("%Y-%m-%d %H:%M:%S"), "tick 异常:", e, flush=True)
        time.sleep(20)


main()
