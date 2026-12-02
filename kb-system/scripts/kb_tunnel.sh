#!/bin/bash
# kb_tunnel.sh — 公网隧道：让同伴在自己的网络也能访问门户，同伴侧不装任何东西。
#
# 原理：cloudflared quick tunnel，把本机 127.0.0.1:PORT 映射成一个 https 域名。
#      域名每次启动都会变（免费 quick tunnel 特性），启动后写入 kb-system/portal/URL.txt。
# 用法： ./kb_tunnel.sh start    启动并记录地址（后台常驻）
#        ./kb_tunnel.sh stop     停止
#        ./kb_tunnel.sh url      只显示当前地址
#        ./kb_tunnel.sh status   进程与地址状态
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KB="$(dirname "$HERE")"
REPO="$(dirname "$KB")"
# launchd 不能直接 exec ~/Documents 下的可执行文件（macOS 权限限制，表现为 exit 78），
# 因此二进制放 ~/.local/bin，仓库内只留符号链接。
BIN="$HOME/.local/bin/cloudflared"
LINK="$KB/bin/cloudflared"
PORTFILE="$KB/portal/PORT.txt"
URLFILE="$KB/portal/URL.txt"
LOGFILE="$KB/portal/tunnel.log"
PIDFILE="$KB/portal/tunnel.pid"
PROXY="http://127.0.0.1:7897"

PORT=7801
[ -f "$PORTFILE" ] && PORT="$(cat "$PORTFILE")"

mkdir -p "$KB/portal" "$KB/bin"

say(){ printf '%s\n' "$*"; }

ensure_bin(){
  [ -x "$BIN" ] && return 0
  say "[1/2] 未找到 cloudflared，开始下载 darwin-arm64 版本（走代理 ${PROXY}）…"
  local url="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-darwin-arm64.tgz"
  local tmp="$(mktemp -d)"
  if curl -fsSL -x "$PROXY" --connect-timeout 15 --max-time 300 -o "$tmp/cf.tgz" "$url"; then
    tar -xzf "$tmp/cf.tgz" -C "$tmp" || { say "解压失败"; rm -rf "$tmp"; return 1; }
    mkdir -p "$(dirname "$BIN")"
    mv "$tmp/cloudflared" "$BIN" && chmod +x "$BIN" && ln -sfn "$BIN" "$LINK"
    rm -rf "$tmp"
    say "      下载完成: $BIN ($("$BIN" --version 2>/dev/null | head -1))"
  else
    rm -rf "$tmp"
    say "      ✗ 下载失败。手动下载 cloudflared-darwin-arm64.tgz 后把可执行文件放到 $BIN"
    return 1
  fi
}

running(){ [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE" 2>/dev/null)" 2>/dev/null; }

# macOS 的 /etc/resolv.conf 常把路由器 IPv6 地址当首个解析器，它对 argotunnel.com 的
# SRV 查询会返回无法解析的报文，cloudflared 边缘发现直接失败（日志: cannot unmarshal DNS message）。
# 前置检查：首个 nameserver 必须是公网 DNS，否则给出可直接抄的修法。
check_dns(){
  local first
  first="$(grep -E '^nameserver' /etc/resolv.conf 2>/dev/null | head -1 | awk '{print $2}')"
  case "$first" in
    ""|fe80*|127.*|192.168.*|10.*|172.1[6-9].*|172.2[0-9].*|172.3[01].*)
      say "⚠ 首个 DNS 解析器是 '$first'，cloudflared 边缘发现可能失败。"
      say "  修法（一次性，可回滚）："
      say "  sudo cp /etc/resolv.conf /tmp/resolv.bak"
      say "  printf 'nameserver 223.5.5.5\\nnameserver 8.8.8.8\\nnameserver 192.168.1.1\\n' | sudo tee /etc/resolv.conf"
      return 1
      ;;
  esac
  return 0
}

latest_url() {
  # 依次看三个日志：launchd 常驻写 ~/Library/Logs，手动 start 写 portal/tunnel.log
  for f in $(ls -t "$HOME/Library/Logs/feibao-tunnel.err" "$HOME/Library/Logs/feibao-tunnel.log" "$LOGFILE" 2>/dev/null); do
    u="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$f" 2>/dev/null | tail -1)"
    if [ -n "$u" ]; then echo "$u"; return 0; fi
  done
  return 1
}

case "${1:-status}" in
  start)
    if running; then say "隧道已在运行 (pid $(cat "$PIDFILE"))，地址: $([ -f "$URLFILE" ] && grep -m1 '^https://' "$URLFILE" || echo 未知)"; exit 0; fi
    ensure_bin || exit 1
    check_dns || say "  仍要继续尝试启动（若 45 秒内拿不到地址，先按上面修 DNS）"
    say "[2/2] 启动隧道 → http://127.0.0.1:$PORT"
    : > "$LOGFILE"
    # GODEBUG=netdns=go：强制 Go 用纯解析器读 /etc/resolv.conf，绕开系统解析器对 SRV 的处理
    GODEBUG=netdns=go nohup "$BIN" tunnel --no-autoupdate --url "http://127.0.0.1:$PORT" >> "$LOGFILE" 2>&1 &
    echo $! > "$PIDFILE"
    # 等日志里出现 trycloudflare.com 地址，最多 45 秒
    for i in $(seq 1 45); do
      URL="$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOGFILE" 2>/dev/null | head -1)"
      if [ -n "$URL" ]; then
        {
          echo "# 公网入口（cloudflared quick tunnel）"
          echo "# 生成时间: $(date '+%Y-%m-%d %H:%M:%S')"
          echo "# 注意: quick tunnel 地址在重启后会变，同伴拿到新地址后旧书签失效。"
          echo "$URL"
        } > "$URLFILE"
        say ""
        say "✓ 公网地址: $URL"
        say "  账号密码见 $KB/.secrets/portal.json"
        say "  同伴直接在浏览器打开即可，不用装任何东西。"
        exit 0
      fi
      sleep 1
    done
    say "✗ 45 秒内没拿到地址，前 20 行日志："
    head -20 "$LOGFILE"
    exit 1
    ;;
  stop)
    if running; then kill "$(cat "$PIDFILE")" 2>/dev/null; rm -f "$PIDFILE"; say "已停止隧道"; else say "隧道未在运行"; fi
    ;;
  url)
    # 优先用日志里最新的地址（launchd 常驻时只有日志，没有 PID/URL 文件）
    U="$(latest_url)"
    if [ -n "$U" ]; then echo "$U"; echo "$U" > "$URLFILE"; else grep -m1 '^https://' "$URLFILE" 2>/dev/null || say "尚无公网地址"; fi
    ;;
  status)
    if running; then say "运行中 pid=$(cat "$PIDFILE")"; else say "未运行（若是 launchd 常驻，用 launchctl list | grep kb）"; fi
    say "地址: $(latest_url || echo 无)"
    say "端口: $PORT"
    ;;
  *)
    say "用法: $0 {start|stop|url|status}"
    ;;
esac
