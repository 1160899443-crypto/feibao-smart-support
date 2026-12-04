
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

## 2026-12-03 09:44  新增智能更新流水线 kb_ingest.py 与地址簿 ADDRESS.txt

     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/scripts/kb_url_watch.py
    ?? "changes/20261203-094339-\350\264\271\347\224\250\345\210\206\346\221\212\351\207\215\346\226\260\347\224\237\346\210\220\345\220\216\350\241\214\346\225\260\347\277\273\345\200\215/"
    ?? kb-system/portal/
    ?? kb-system/scripts/kb_ingest.py

## 2026-12-03 09:59  写入纪律：kb_ingest 增加确认码闸门，未确认拒绝写入

     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/scripts/kb_ingest.py

## 2026-12-03 10:34  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
    ?? kb-system/scripts/kb_setup_named_tunnel.sh

## 2026-12-03 10:38  地址簿修复 + 通道文档：ADDRESS.txt 跟随最新域名；补 Cloudflare 固定域名切换路径

     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/portal/ADDRESS.txt
     M kb-system/scripts/kb_tunnel_lhr.sh
     M kb-system/scripts/kb_url_watch.py

## 2026-12-03 10:43  公网入口改双通道：cf quick + lhr 并行，kb_entry 每 20 秒挑活通道写地址簿

     M .gitignore
     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/portal/ADDRESS.txt
     M kb-system/scripts/install_schedule.sh
     M kb-system/scripts/kb_tunnel_lhr.sh
    ?? kb-system/scripts/kb_entry.py
    ?? kb-system/scripts/kb_install_entry.py
    ?? kb-system/scripts/kb_tunnel_cfq.sh

## 2026-12-03 11:04  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 13:06  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 13:15  地址簿修复：当前通道可用时同步 ADDRESS.txt；候选补上 URL.txt 里的地址

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt
     M kb-system/scripts/kb_entry.py

## 2026-12-03 13:37  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 13:52  可用性加固：地址调度按耗时选路+日志候选、隧道plist直连仓库脚本、门户gzip与图片JPEG缩略图

     M .gitignore
     M kb-system/CHANGELOG.md
     M kb-system/README.md
     M kb-system/portal/ADDRESS.txt
     M kb-system/scripts/kb_entry.py
     M kb-system/scripts/portal.py

## 2026-12-03 13:53  地址簿加局域网行；隧道安装脚本直连仓库副本（去掉 ~/.local/bin 漂移源）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt
     M kb-system/scripts/install_schedule.sh
     M kb-system/scripts/kb_entry.py
     M kb-system/scripts/kb_install_entry.py

## 2026-12-03 14:37  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 15:07  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 15:37  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 16:08  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 18:38  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 19:40  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 20:10  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-03 20:40  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 01:24  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 01:55  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 02:25  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 02:55  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 03:25  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 03:55  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 04:25  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 08:57  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 09:27  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 09:57  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 10:38  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 11:08  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 13:31  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 14:01  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 14:31  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 15:01  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 15:31  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt

## 2026-12-04 16:02  kb: 同步治理层与内容更新（1 项文件变化）

     M kb-system/CHANGELOG.md
     M kb-system/portal/ADDRESS.txt
