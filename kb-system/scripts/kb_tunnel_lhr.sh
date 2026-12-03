#!/bin/bash
# kb_tunnel_lhr.sh — 公网通道（SSH 反向隧道，localhost.run，无需账号）
#
# 为什么有这条：cloudflared quick tunnel 在部分网络出口会被 Cloudflare 限流
# （日志 "quick tunnel provisioning failed with status 429"），此时没有可用的公网地址。
# 这条通道走 ssh -R，出口只需放通 22/443，拿到的域名形如 https://xxxx.app.lhr.life。
# 域名每次重连都会变，脚本会把最新地址写进 kb-system/portal/URL.txt。
#
# 用法：直接运行（前台常驻，launchd 用 KeepAlive 拉起）
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# 装在 ~/.local/bin 时 HERE 不是仓库，改为从固定位置找仓库
KB="${KB_DIR:-$HOME/Documents/cuiyuanke-workbench/工作区/工作/共享知识库系统/01-知识库改动/kb-system}"
PORTFILE="$KB/portal/PORT.txt"
URLFILE="$KB/portal/URL.txt"
ADDRFILE="$KB/portal/ADDRESS.txt"
LOGFILE="$KB/portal/tunnel-lhr.log"

PORT=7801
[ -f "$PORTFILE" ] && PORT="$(tr -dc '0-9' < "$PORTFILE")"
mkdir -p "$KB/portal"

# 日志超过 2MB 就轮转一次
if [ -f "$LOGFILE" ] && [ "$(wc -c < "$LOGFILE" | tr -d ' ')" -gt 2097152 ]; then
  mv -f "$LOGFILE" "$LOGFILE.1"
fi

printf '%s 启动%n' "" >/dev/null 2>&1
echo "$(date '+%Y-%m-%d %H:%M:%S') start lhr tunnel -> 127.0.0.1:$PORT" >> "$LOGFILE"

ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new \
    -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
    -o ExitOnForwardFailure=yes -T \
    -R 80:127.0.0.1:"$PORT" nokey@localhost.run 2>&1 |
while IFS= read -r line; do
  echo "$(date '+%Y-%m-%d %H:%M:%S') $line" >> "$LOGFILE"
  u="$(printf '%s' "$line" | grep -oE 'https://[a-z0-9]+\.(app\.lhr\.life|lhr\.life)' | head -1)"
  if [ -n "$u" ]; then
    # 目标文件可能被 kb_guard lock 改成只读；mv 偶发失败会留下 .tmp 而 URL.txt 停在旧域名
    chmod u+w "$URLFILE" 2>/dev/null || true
    printf '%s\n' "$u" > "$URLFILE.tmp" 2>/dev/null || true
    if mv -f "$URLFILE.tmp" "$URLFILE" 2>/dev/null; then
      # 地址簿（进仓库、同伴可查）也顺手更新，别等 kb_url_watch 兜底
      chmod u+w "$ADDRFILE" 2>/dev/null || true
      printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$u" > "$ADDRFILE.tmp" 2>/dev/null || true
      mv -f "$ADDRFILE.tmp" "$ADDRFILE" 2>/dev/null || echo "$(date '+%Y-%m-%d %H:%M:%S') WARN 写 ADDRESS.txt 失败: $u" >> "$LOGFILE"
      echo "$(date '+%Y-%m-%d %H:%M:%S') URL $u" >> "$LOGFILE"
    else
      echo "$(date '+%Y-%m-%d %H:%M:%S') WARN 写 URL.txt 失败: $u" >> "$LOGFILE"
    fi
  fi
done

echo "$(date '+%Y-%m-%d %H:%M:%S') ssh exited" >> "$LOGFILE"
exit 1