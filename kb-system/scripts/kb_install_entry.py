#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""kb_install_entry.py —— 装/卸「双通道 + 地址调度」这两个 launchd 任务。

为什么单独一个脚本：plist 里全是引号，塞进 install_schedule.sh 要写成堆的反斜杠引号，
改一次错一次。这里用 python 直接生成 XML，写完顺手 plutil -lint 校验，再 bootstrap。

用法：
    python3 kb_install_entry.py install
    python3 kb_install_entry.py uninstall
    python3 kb_install_entry.py status
"""
import os
import subprocess
import sys

HOME = os.path.expanduser("~")
LA = os.path.join(HOME, "Library", "LaunchAgents")
KB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
UID = str(os.getuid())
LOGS = os.path.join(HOME, "Library", "Logs")

LABELS = ["com.feibao.kbtunnel-cfq", "com.feibao.kbentry"]


def plist_text(label, args, keepalive, throttle, run_at_load, out, err):
    L = []
    L.append('<?xml version="1.0" encoding="UTF-8"?>')
    L.append('<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">')
    L.append('<plist version="1.0"><dict>')
    L.append('  <key>Label</key><string>' + label + '</string>')
    L.append('  <key>ProgramArguments</key><array>')
    for a in args:
        L.append('    <string>' + a + '</string>')
    L.append('  </array>')
    L.append('  <key>WorkingDirectory</key><string>' + LOGS + '</string>')
    L.append('  <key>RunAtLoad</key>' + ('<true/>' if run_at_load else '<false/>'))
    L.append('  <key>KeepAlive</key>' + ('<true/>' if keepalive else '<false/>'))
    if throttle:
        L.append('  <key>ThrottleInterval</key><integer>' + str(throttle) + '</integer>')
    L.append('  <key>StandardOutPath</key><string>' + out + '</string>')
    L.append('  <key>StandardErrorPath</key><string>' + err + '</string>')
    L.append('</dict></plist>')
    return chr(10).join(L) + chr(10)


def write_plist(label, text):
    os.makedirs(LA, exist_ok=True)
    path = os.path.join(LA, label + ".plist")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    r = subprocess.run(["plutil", "-lint", path], capture_output=True, text=True)
    if r.returncode != 0:
        print("plist 语法错误:", path, r.stdout.strip(), r.stderr.strip())
        return None
    return path


def load(label, path):
    subprocess.run(["launchctl", "bootout", "gui/" + UID + "/" + label], capture_output=True)
    r = subprocess.run(["launchctl", "bootstrap", "gui/" + UID, path], capture_output=True, text=True)
    if r.returncode != 0:
        print("加载失败", label, r.stderr.strip())
        return False
    subprocess.run(["launchctl", "enable", "gui/" + UID + "/" + label], capture_output=True)
    subprocess.run(["launchctl", "kickstart", "-k", "gui/" + UID + "/" + label], capture_output=True)
    return True


def install():
    # 1) cloudflared quick tunnel：快，偶尔 429
    src = os.path.join(KB, "scripts", "kb_tunnel_cfq.sh")
    dst = os.path.join(HOME, ".local", "bin", "feibao-tunnel-cfq.sh")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(src, encoding="utf-8") as f:
        body = f.read()
    with open(dst, "w", encoding="utf-8") as f:
        f.write(body)
    os.chmod(dst, 0o755)

    t1 = plist_text("com.feibao.kbtunnel-cfq", ["/bin/bash", dst], True, 15, True,
                    os.path.join(LOGS, "feibao-tunnel-cfq.log"),
                    os.path.join(LOGS, "feibao-tunnel-cfq.err"))
    p1 = write_plist("com.feibao.kbtunnel-cfq", t1)
    if p1 and load("com.feibao.kbtunnel-cfq", p1):
        print("✓ cloudflared quick 通道已装（地址写 portal/URL-cf.txt）")

    # 2) 地址调度：谁活着地址簿指谁
    t2 = plist_text("com.feibao.kbentry", [PY, os.path.join(KB, "scripts", "kb_entry.py")], True, 10, True,
                    os.path.join(LOGS, "feibao-entry.log"),
                    os.path.join(LOGS, "feibao-entry.err"))
    p2 = write_plist("com.feibao.kbentry", t2)
    if p2 and load("com.feibao.kbentry", p2):
        print("✓ 地址调度已装（每 20 秒探一次，写 URL.txt 与 ADDRESS.txt）")

    # 3) 旧的单通道域名守护退场（它的活已经被 kb_entry 接管）
    old = os.path.join(LA, "com.feibao.kburlwatch.plist")
    if os.path.exists(old):
        subprocess.run(["launchctl", "bootout", "gui/" + UID + "/com.feibao.kburlwatch"], capture_output=True)
        os.remove(old)
        print("· 已卸载旧任务 com.feibao.kburlwatch（由 kb_entry 接管）")


def uninstall():
    for label in LABELS:
        path = os.path.join(LA, label + ".plist")
        subprocess.run(["launchctl", "bootout", "gui/" + UID + "/" + label], capture_output=True)
        if os.path.exists(path):
            os.remove(path)
        print("已卸载", label)


def status():
    for label in LABELS + ["com.feibao.kburlwatch"]:
        r = subprocess.run(["launchctl", "print", "gui/" + UID + "/" + label], capture_output=True, text=True)
        state = "未装"
        pid = ""
        for line in r.stdout.splitlines():
            s = line.strip()
            if s.startswith("state = "):
                state = s.split("=", 1)[1].strip()
            if s.startswith("pid = "):
                pid = s.split("=", 1)[1].strip()
        print(label + ": " + state + ((" pid=" + pid) if pid else ""))
    for name in ["URL-cf.txt", "URL-lhr.txt", "URL.txt", "ADDRESS.txt"]:
        p = os.path.join(KB, "portal", name)
        try:
            with open(p, encoding="utf-8") as f:
                print(name + " = " + f.read().strip().replace(chr(10), " | "))
        except FileNotFoundError:
            print(name + " = (无)")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "status"
    if mode == "install":
        install()
    elif mode == "uninstall":
        uninstall()
    else:
        status()
