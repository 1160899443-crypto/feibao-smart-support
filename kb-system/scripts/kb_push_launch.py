#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定时上传启动器：由 launchd 直接拉起 python（python 有全盘访问，bash 会被 TCC 拦住），
再由 python 去调 kb_push.sh。日志写 kb-system/backups/launchd-push.log。"""
import os, subprocess, sys, time

KB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(KB)
LOG = os.path.join(KB, "backups", "launchd-push.log")
SCRIPT = os.path.join(KB, "scripts", "kb_push.sh")


def log(msg):
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def main():
    args = ["--auto"] + [a for a in sys.argv[1:] if a != "--auto"]
    try:
        r = subprocess.run(["/bin/bash", SCRIPT] + args, cwd=REPO,
                           capture_output=True, text=True, timeout=600)
        tail = (r.stdout or "").strip().splitlines()[-6:]
        log("launcher rc=%d %s" % (r.returncode, " | ".join(tail)))
        if r.returncode != 0:
            log("launcher stderr: %s" % (r.stderr or "").strip()[-500:])
        return r.returncode
    except Exception as e:
        log("launcher 异常: %r" % (e,))
        return 1


if __name__ == "__main__":
    sys.exit(main())
