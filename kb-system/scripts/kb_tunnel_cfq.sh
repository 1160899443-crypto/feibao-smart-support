#!/bin/bash
# kb_tunnel_cfq.sh —— Cloudflare 免费 quick tunnel（免账号，域名随机）
# 拿到的地址写进 portal/URL-cf.txt，由 kb_entry.py 统一决定地址簿指向哪条通道。
# 为什么留这条：localhost.run 免费档会被限速（日志里每分钟慢 45-60 秒），
# Cloudflare quick 有时快有时被 429，两条一起跑，谁通就用谁。
# 装在 ~/.local/bin 时脚本不在仓库里，KB 必须按固定位置解析，否则会写到 ~/.local/portal
KB="${KB_DIR:-$HOME/Documents/cuiyuanke-workbench/工作区/工作/共享知识库系统/01-知识库改动/kb-system}"
mkdir -p "$KB/portal" 2>/dev/null
PORT=7801
CF="$HOME/.local/bin/cloudflared"
OUT="$KB/portal/URL-cf.txt"
LOG="$KB/portal/tunnel-cfq.log"

if [ ! -x "$CF" ]; then echo "找不到 cloudflared: $CF" >&2; exit 1; fi
echo "$(date '+%F %T') 启动 cloudflared quick tunnel -> 127.0.0.1:$PORT" >> "$LOG"

"$CF" tunnel --no-autoupdate --url "http://127.0.0.1:$PORT" 2>&1 |
while IFS= read -r line; do
  echo "$(date '+%F %T') $line" >> "$LOG"
  u="$(printf '%s' "$line" | grep -oE 'https://[a-z0-9-]+\.trycloudflare\.com' | head -1)"
  if [ -n "$u" ]; then
    printf '%s\n' "$u" > "$OUT.tmp" 2>/dev/null && mv -f "$OUT.tmp" "$OUT" 2>/dev/null
    echo "$(date '+%F %T') URL $u" >> "$LOG"
  fi
done

echo "$(date '+%F %T') cloudflared 退出" >> "$LOG"
exit 1
