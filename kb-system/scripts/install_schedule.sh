#!/bin/bash
# install_schedule.sh — 装/卸三个 launchd 任务：定时自动上传、门户常驻、公网隧道常驻。
# 用法: ./install_schedule.sh install | uninstall | status
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KB="$(dirname "$HERE")"
REPO="$(dirname "$KB")"
LA="$HOME/Library/LaunchAgents"
PY="$(command -v python3)"
MODE="${1:-status}"

mkdir -p "$LA"

write_plist(){  # $1=label $2=body
  printf '%s\n' "$2" > "$LA/$1.plist"
  printf '%s' "$LA/$1.plist"
}

case "$MODE" in
  install)
    # 1) 每 30 分钟自动上传（有改动才提交，无改动静默退出）
    PLIST="$(write_plist com.feibao.kbpush "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>com.feibao.kbpush</string>
  <key>ProgramArguments</key><array>
    <string>$PY</string><string>$KB/scripts/kb_push_launch.py</string><string>--auto</string>
  </array>
  <key>WorkingDirectory</key><string>$HOME/Library/Logs</string>
  <key>StartInterval</key><integer>1800</integer>
  <key>RunAtLoad</key><false/>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/feibao-kbpush.out</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/feibao-kbpush.err</string>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
</dict></plist>")"
    launchctl unload "$PLIST" 2>/dev/null
    launchctl load "$PLIST" && echo "✓ 定时上传已装: 每 1800 秒检查一次（无改动静默跳过）"

    # 2) 登录后自动起门户（KeepAlive，崩了自动拉起）
    PLIST2="$(write_plist com.feibao.portal "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>com.feibao.portal</string>
  <key>ProgramArguments</key><array>
    <string>$PY</string><string>$KB/scripts/portal.py</string>
  </array>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$KB/portal/portal.out</string>
  <key>StandardErrorPath</key><string>$KB/portal/portal.err</string>
</dict></plist>")"
    launchctl unload "$PLIST2" 2>/dev/null
    launchctl load "$PLIST2" && echo "✓ 门户常驻已装: 登录自启、崩溃自拉（端口 7801）"

    # 3) 公网隧道常驻：localhost.run（SSH 反向隧道，免账号；cloudflared quick tunnel 被 429 限流时的主通道）
    cp -f "$KB/scripts/kb_tunnel_lhr.sh" "$HOME/.local/bin/feibao-tunnel-lhr.sh" 2>/dev/null || true
    chmod +x "$HOME/.local/bin/feibao-tunnel-lhr.sh" 2>/dev/null || true
    PLIST3="$(write_plist com.feibao.kbtunnel-lhr "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>com.feibao.kbtunnel-lhr</string>
  <key>ProgramArguments</key><array>
    <string>/bin/bash</string><string>$HOME/.local/bin/feibao-tunnel-lhr.sh</string>
  </array>
  <key>WorkingDirectory</key><string>$HOME/Library/Logs</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>15</integer>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/feibao-tunnel-lhr.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/feibao-tunnel-lhr.err</string>
</dict></plist>")"
    launchctl unload "$PLIST3" 2>/dev/null
    launchctl load "$PLIST3" && echo "✓ 公网隧道常驻已装（localhost.run）: 登录自启、掉线自拉；地址写 kb-system/portal/URL.txt"
    launchctl unload "$LA/com.feibao.kbtunnel.plist" 2>/dev/null && rm -f "$LA/com.feibao.kbtunnel.plist" && echo "· 已移除旧的 cloudflared 隧道任务（改为按需手动启动）" || true

    # 4) 公网域名同步守护：隧道换域名后 10 秒内把 URL.txt 改成新地址
    PLIST4="$(write_plist com.feibao.kburlwatch "<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\"><dict>
  <key>Label</key><string>com.feibao.kburlwatch</string>
  <key>ProgramArguments</key><array>
    <string>$PY</string><string>$KB/scripts/kb_url_watch.py</string>
  </array>
  <key>WorkingDirectory</key><string>$HOME/Library/Logs</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>10</integer>
  <key>StandardOutPath</key><string>$HOME/Library/Logs/feibao-urlwatch.log</string>
  <key>StandardErrorPath</key><string>$HOME/Library/Logs/feibao-urlwatch.err</string>
</dict></plist>")"
    launchctl unload "$PLIST4" 2>/dev/null
    launchctl load "$PLIST4" 2>/dev/null && echo "· 旧域名守护已临时装上（下一步由双通道调度接管）" || true
    # 5) 公网入口双通道（cloudflared quick + localhost.run）+ 地址调度：plist 由 python 生成，避免 shell 引号转义出错
    "$PY" "$KB/scripts/kb_install_entry.py" install
    ;;
  uninstall)
    for l in com.feibao.kbpush com.feibao.portal com.feibao.kbtunnel com.feibao.kbtunnel-lhr com.feibao.kburlwatch com.feibao.kbtunnel-cfq com.feibao.kbentry; do
      launchctl unload "$LA/$l.plist" 2>/dev/null && echo "已卸载 $l"
      rm -f "$LA/$l.plist"
    done
    ;;
  status)
    for l in com.feibao.kbpush com.feibao.portal com.feibao.kbtunnel-lhr com.feibao.kburlwatch com.feibao.kbtunnel-cfq com.feibao.kbentry; do
      if launchctl list | grep -q "$l"; then
        echo "$l: 已加载"
      else
        echo "$l: 未加载"
      fi
    done
    [ -f "$KB/backups/push.log" ] && { echo "--- 最近 3 次推送 ---"; tail -3 "$KB/backups/push.log"; }
    ;;
  *)
    echo "用法: $0 {install|uninstall|status}"
    ;;
esac
