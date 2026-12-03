
## 2026-12-03 02:36  初版治理层：门户/门禁/同步/备份/隧道

     M .gitignore
    ?? changes/
    ?? kb-system/

## 2026-12-03 02:37  kb: 同步治理层与内容更新（5 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/meta/index.json
     M kb-system/portal/portal.err
     M kb-system/scripts/install_schedule.sh
     M kb-system/scripts/kb_push.sh
    ?? kb-system/scripts/kb_push_launch.py

## 2026-12-03 02:38  kb: 同步治理层与内容更新（3 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/meta/index.json
     M kb-system/portal/portal.err
     M kb-system/scripts/install_schedule.sh

## 2026-12-03 02:38  修复自动提交噪音：索引幂等 + 忽略 portal 运行日志

     M .gitignore
     M kb-system/CHANGELOG.md
    D  kb-system/portal/portal.err
    D  kb-system/portal/portal.out
     M kb-system/scripts/kb_index.py

## 2026-12-03 02:39  修 git add 忽略路径告警

     M kb-system/CHANGELOG.md
     M kb-system/scripts/kb_push.sh

## 2026-12-03 09:20  kb: 同步治理层与内容更新（2 项文件变化）

     M kb-system/CHANGELOG.md
    ?? kb-system/portal/
    ?? kb-system/scripts/kb_tunnel_lhr.sh

## 2026-12-03 09:21  公网隧道切到 localhost.run（cloudflared 429 兜底）+ 安装脚本与 README 同步

     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/meta/manifest.json
     M kb-system/scripts/install_schedule.sh

## 2026-12-03 09:21  推送脚本：标签单独推，远端同名标签不再阻塞分支同步

     M kb-system/CHANGELOG.md
     M kb-system/meta/manifest.json
     M kb-system/scripts/kb_push.sh

## 2026-12-03 09:22  推送脚本：同分钟连推时标签自动补秒，避免撞名

     M kb-system/CHANGELOG.md
     M kb-system/meta/manifest.json
     M kb-system/scripts/kb_push.sh

## 2026-12-03 09:35  新增 URL 守护：隧道换域名自动同步 URL.txt 与页脚（kb_url_watch.py + launchd）

     M kb-system/CHANGELOG.md
     D kb-system/portal/URL.txt.tmp
     M kb-system/scripts/install_schedule.sh
     M kb-system/scripts/kb_tunnel_lhr.sh
    ?? kb-system/scripts/kb_url_watch.py
