#!/bin/bash
# kb_setup_named_tunnel.sh —— 把公网入口切成 Cloudflare 命名隧道（固定域名，不再随重连变化）
# 用法: kb_setup_named_tunnel.sh <根域名> [子域名前缀]
#   例: kb_setup_named_tunnel.sh example.com kb    → https://kb.example.com
# 前置: 该域名已托管到 Cloudflare（NS 指向 Cloudflare 给的两个域名服务器），并跑过一次 cloudflared tunnel login
set -u

DOMAIN="${1:-}"
NAME="${2:-kb}"
FQDN="${NAME}.${DOMAIN}"
CF="$HOME/.local/bin/cloudflared"
TUNNEL="feibao-kb"
PORT="7801"

if [ -z "$DOMAIN" ]; then
  echo "用法: kb_setup_named_tunnel.sh <根域名> [子域名前缀]"
  echo "  例: kb_setup_named_tunnel.sh example.com kb"
  exit 2
fi
if [ ! -x "$CF" ]; then echo "找不到 cloudflared: $CF"; exit 2; fi
if [ ! -f "$HOME/.cloudflared/cert.pem" ]; then
  echo "还没登录 Cloudflare。先跑（会打开浏览器，选你要用的那个域名）："
  echo "  $CF tunnel login"
  echo "登录成功后重新执行本脚本。"
  exit 3
fi

# 1) 建隧道（已存在则复用）
if ! "$CF" tunnel list 2>/dev/null | awk '{print $2}' | grep -qx "$TUNNEL"; then
  "$CF" tunnel create "$TUNNEL" || { echo "创建隧道失败"; exit 4; }
fi
UUID=$("$CF" tunnel list 2>/dev/null | awk -v n="$TUNNEL" '$2==n{print $1}' | head -1)
if [ -z "$UUID" ]; then echo "拿不到隧道 UUID"; exit 4; fi
echo "隧道: $TUNNEL ($UUID)"

# 2) 绑定域名
"$CF" tunnel route dns "$TUNNEL" "$FQDN" || echo "WARN: DNS 路由可能已存在，继续"

# 3) 写运行配置
CFG="$HOME/.cloudflared/config-kb.yml"
{
  echo "tunnel: $UUID"
  echo "credentials-file: $HOME/.cloudflared/$UUID.json"
  echo "ingress:"
  echo "  - hostname: $FQDN"
  echo "    service: http://127.0.0.1:$PORT"
  echo "  - service: http_status:404"
} > "$CFG"

# 4) 停旧通道（localhost.run 随机域名）
launchctl bootout "gui/$(id -u)/com.feibao.kbtunnel-lhr" 2>/dev/null
OLD="$HOME/Library/LaunchAgents/com.feibao.kbtunnel-lhr.plist"
if [ -f "$OLD" ]; then mv "$OLD" "$OLD.disabled"; fi

# 5) 装新通道（常驻，断了自动拉）
LPL="$HOME/Library/LaunchAgents/com.feibao.kbtunnel-cf.plist"
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"
cat > "$LPL" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.feibao.kbtunnel-cf</string>
  <key>ProgramArguments</key><array>
    <string>$CF</string><string>tunnel</string><string>--no-autoupdate</string>
    <string>--config</string><string>$CFG</string><string>run</string>
  </array>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/feibao-tunnel-cf.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/feibao-tunnel-cf.err</string>
</dict></plist>
PLIST
launchctl bootout "gui/$(id -u)/com.feibao.kbtunnel-cf" 2>/dev/null
launchctl bootstrap "gui/$(id -u)" "$LPL"
launchctl enable "gui/$(id -u)/com.feibao.kbtunnel-cf"

# 6) 记录地址并验证
URL="https://$FQDN"
KB=$(cd "$(dirname "$0")/.." && pwd)
printf '%s\n' "$URL" > "$KB/portal/URL.txt"
printf '%s %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$URL" > "$KB/portal/ADDRESS.txt"

echo "已切到固定域名: $URL"
for i in 1 2 3 4 5 6 7 8 9 10; do
  sleep 3
  code=$(curl -s -o /dev/null -m 8 -w '%{http_code}' "$URL/health")
  echo "  第 ${i} 次探测 /health -> $code"
  if [ "$code" = "200" ]; then
    echo "验证通过：$URL （账号 kb，密码见 kb-system/.secrets/portal.json）"
    exit 0
  fi
done
echo "探测未通过，看日志: $HOME/Library/Logs/feibao-tunnel-cf.err"
exit 5
