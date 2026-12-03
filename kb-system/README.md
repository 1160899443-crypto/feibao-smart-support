# kb-system —— 共享知识库的治理层

这个目录是**唯一允许新增文件的地方**（除了 references/ 里按变更包合并正文）。
范本原件（references/、SKILL.md、README.md、scripts/、updates/）由朋友的仓库提供，本目录只做三件事：
**守住原件、把改动收进变更包、把成果推上 GitHub。**

---

## 一、一分钟上手

```bash
cd /Users/cuiyuanke/Documents/cuiyuanke-workbench/工作区/工作/共享知识库系统/01-知识库改动

./kb-system/scripts/portal.py                 # 起门户（默认 7801，账号密码见下）
./kb-system/scripts/kb_tunnel_lhr.sh          # 起公网隧道（localhost.run，免账号），地址写进 portal/URL-lhr.txt
./kb-system/scripts/kb_push.sh --msg "说明"   # 改完了，一键校验+快照+提交+推送
./kb-system/scripts/kb_doctor.py              # 体检，8 项，红了就照提示修
```

门户账号密码在这个文件里（不进 git）：

```bash
cat kb-system/.secrets/portal.json
```

---

## 二、目录职责

| 目录 | 放什么 | 谁写 |
|---|---|---|
| references/ | 20 篇知识正文 + 121 张截图 | **只由合并写**，禁止手改 |
| SKILL.md | 给 AI 装的说明书（七条红线） | 禁止手改 |
| scripts/ | 范本自带脚本 | 禁止手改 |
| updates/ | 范本自带的更新记录 | 禁止手改 |
| **kb-system/** | 治理层：清单、门禁、门户、快照、日志 | 本次新增，随便加 |
| **changes/** | 每次改动的变更包（改了哪篇、为什么、谁核过） | 人写，一改一个目录 |

单向数据流：**人写 changes/ → 合并进 references/ → 重建清单 → 门禁 → 推送**。
反向不存在：没有人直接编辑 references/ 然后指望系统兜住。

---

## 三、十一个脚本干什么

| 脚本 | 一句话 | 常用 |
|---|---|---|
| kb_guard.py | 给原件记指纹，改了就报警；可上只读锁 | ```build``` / ```check``` / ```lock``` |
| kb_lint.py | 五项门禁：结构、图片引用、红线词、敏感信息、删除熔断 | 直接跑，--json 给机器 |
| kb_index.py | 生成 meta/index.json（门户和门禁都读它） | 改完 references 必跑 |
| kb_push.sh | 八步一条龙：守卫→索引→门禁→快照→日志→提交→打标→推送 | --auto 给定时任务用 |
| kb_sync.py | 看上游有没有新东西 / 拉下来 | check、pull |
| kb_rollback.py | 回到某个提交 / 打救援分支 / 整包还原 | list、tag、snap、undo |
| kb_doctor.py | 八项体检，一条命令看全身 | 出问题先跑它 |
| portal.py | 只读门户：检索、浏览、看图 | 7801 |
| kb_tunnel_lhr.sh | 公网隧道主通道：SSH 反向隧道到 localhost.run，免账号、不掉 429 | 直接跑，Ctrl-C 结束 |
| kb_tunnel.sh | 公网隧道备用通道：cloudflared quick tunnel | start / stop / url |
| kb_entry.py | 地址调度：盯两条隧道，按「活着 + 不慢」挑一个写进地址簿 | 常驻（launchd），--once 手动跑一轮 |
| kb_url_watch.py | 上一代地址监听，已被 kb_entry.py 取代并卸载 | 仅留档 |
| kb_ingest.py | 智能更新五步：查重→定位→组稿→预览→合并校验 | --text / --file，加 --apply 才写 |

---

## 四、日常三种场景

**A. 只是看**
浏览器开 http://本机IP:7801 ，或 portal/URL.txt 里的公网地址，输入账号密码。

> 公网地址每次隧道重启会变（localhost.run 免费域名是随机的），以 portal/URL.txt 为准；门户页脚也印着当前地址。

**B. 要改一篇**
1. 复制 changes/_template/ 成 changes/$(date +%Y%m%d)-简述/
2. 在包里写 change.md：改哪篇、改什么、依据是什么、谁核过
3. 按包改 references/ 里那一篇（这是唯一允许直接改 references 的时刻）
4. 跑 ```./kb-system/scripts/kb_push.sh --msg "改了XX"```
   —— 它会依次校验、生成快照、写 CHANGELOG、提交、打 tag、推送，任何一步不过就停在原地。

**C. 同步朋友的更新**
```bash
./kb-system/scripts/kb_sync.py check     # 看上游有没有新提交
./kb-system/scripts/kb_sync.py pull      # 拉下来（工作区脏会拒绝，先 push）
./kb-system/scripts/kb_index.py          # 重建清单
```

---

## 五、出事了怎么办

| 现象 | 处置 |
|---|---|
| 门禁报红线词 | 看提示的文件行号，改成本地复刻站的等价说法（不提 F12/DevTools/接口编码） |
| 门禁报敏感信息 | 截图或正文里有手机号/身份证/卡号，打码重截；确认无误可 --allow-pii 降级 |
| 守卫报漂移 | references 被手改了。```kb_guard.py check``` 看是哪几篇，确认是有意的就走变更包，不是就 ```git checkout -- references/``` |
| 推不上去 | 先 ```kb_doctor.py``` 看代理；git 必须走 http://127.0.0.1:7897 |
| 门户打不开 | ```kb_doctor.py``` 看进程与 /health；```tail kb-system/portal/portal.err``` |
| 改坏了想回退 | ```kb_rollback.py list``` 找提交，```kb_rollback.py tag <sha>```（会先建救援分支） |
| 快照还原 | ```kb_rollback.py snap <tar.gz 路径>``` |

---

## 六、为什么推的是 fork

原仓库 1111111zhu/feibao-smart-support 是朋友的，本账号只有读权限（permissions.push=false）。
所以工作副本是 fork：**1160899443-crypto/feibao-smart-support**，upstream 指向原仓库。
要合回原仓库，在 GitHub 上开 Pull Request，由仓库所有者合并。

---

## 七、公网访问通道（三条，当前跑「双通道 + 自动切换」）

同伴在自己网络里访问，同伴侧零安装。三条通道都只把 127.0.0.1:7801 反代出去，鉴权仍在门户这一层（HTTP Basic）。

| 通道 | 谁在跑 | 特点 |
|---|---|---|
| cf（免账号 quick） | `kb_tunnel_cfq.sh`，launchd 任务 com.feibao.kbtunnel-cfq | 域名形如 `https://xxx.trycloudflare.com`；快，但 Cloudflare 会间歇 429 |
| lhr（免账号 SSH） | `kb_tunnel_lhr.sh`，launchd 任务 com.feibao.kbtunnel-lhr | 域名形如 `https://xxx.app.lhr.life`；稳，但免费档会被限速（日志里每分钟慢 45–60 秒） |
| fixed（命名隧道） | `kb_setup_named_tunnel.sh <根域名> kb`，launchd 任务 com.feibao.kbtunnel-cf | 域名永久固定；**前置**：域名托管到 Cloudflare + `cloudflared tunnel login`；当前未装（2026-12-03 用户选择先不买域名） |

### 7.1 地址调度：kb_entry.py（谁活就用谁）

两条免账号通道都保证不了单条长期可用，所以**同时跑**，由 `kb_entry.py`（launchd 任务 com.feibao.kbentry，每 20 秒一轮）决定地址簿指向谁：

1. 候选地址从三份通道文件 + 两份隧道日志尾部（`tunnel-cfq.log` / `tunnel-lhr.log`，只读末 400KB）+ 当前 `URL.txt` 现取现拼——**日志比文件可信**，文件常停在已死域名上。
2. 先探当前地址：通且不慢就什么都不改；通但比另一条慢 3 秒以上、且慢过 6 秒，才切换（带 10 分钟冷却，写 `portal/.last-speed-switch`），避免地址来回抖。
3. 当前不通时先给它一次 25 秒复查（免费隧道到对端常 10 秒以上，8 秒会误判成死），复查仍不通再按候选顺序探，第一个 200 的写进 `URL.txt` 与 `ADDRESS.txt`。
4. 全都不通 → 只记日志，地址簿保留最后一次可用值。

排障：`python3 kb-system/scripts/kb_entry.py --once` 立刻跑一轮并打印「当前入口」；加 `KB_DEBUG=1` 打印每个候选的探活耗时。

各通道只写自己的文件：cf 写 `portal/URL-cf.txt`，lhr 写 `portal/URL-lhr.txt`（都在 .gitignore 里）。只有 kb_entry.py 写 `URL.txt` 与 `ADDRESS.txt`——**地址簿只有一个写者**，这是 2026-12-03 两个写者互相覆盖之后定下的规矩。

### 7.2 同伴怎么拿地址（唯一入口）

- `kb-system/portal/ADDRESS.txt`：**进仓库**，三行（时间 / 地址 / 通道），同伴随时看
  `https://raw.githubusercontent.com/1160899443-crypto/feibao-smart-support/main/kb-system/portal/ADDRESS.txt`
- `kb-system/portal/URL.txt`：本机当前地址，不进 git（每次换域名都变）。
- 账号是 Basic 的 kb，密码在 `.secrets/portal.json`（0600，不进 git）；换域名不影响密码。

### 7.3 2026-12-03 踩过的两个坑

1. `kb_url_watch.py` 只判断 ADDRESS.txt 存不存在就早退，地址簿永远停在第一次写入的域名上 → 改为比对最后一行地址（addr_ok()）。该脚本已被 kb_entry.py 取代并卸载。
2. 隧道脚本被复制到 `~/.local/bin` 后再运行，脚本里用 `dirname $0/..` 推 KB，推出 `~/.local`，日志与 URL-cf.txt 全写到不存在的 `~/.local/portal/` → 报 `line 17: .../portal/tunnel-cfq.log: No such file or directory`，cf 通道永远拿不到地址。修法：KB 固定按 `$KB_DIR` 或仓库绝对路径解析，并先 `mkdir -p "$KB/portal"`。

3. 装机副本会过期：`~/.local/bin/feibao-tunnel-lhr.sh` 是 09:34 的旧版，仍往 `URL.txt` 写，和仓库版打架；它由 launchd 上下文执行时 `mv` 还报 `Operation not permitted`（交互 shell 里同一条命令却成功）。**根治**：两个隧道 plist 的 `ProgramArguments` 直接指向仓库里的 `kb-system/scripts/kb_tunnel_*.sh`，不再经过 `~/.local/bin` 副本——仓库改了即刻生效，不存在「装的那份和仓库那份不一样」。

### 7.4 慢网络优化：gzip + 图片按需缩放（2026-12-03）

免费隧道真正的瓶颈是**上行字节数**（实测 cf 约 6–8 KB/s），不是延迟。所以门户改成「先减重、再谈快」：

| 改动 | 效果（实测） |
|---|---|
| 文本响应 gzip（>1KB 的 text/json，加 `Vary: Accept-Encoding`） | 一篇 68,494B 的文档 → 18,160B（3.8×） |
| 图片链接自动带 `&w=1200`，服务端用 Pillow 缩放后**转 JPEG q82** | 1298px 截图 172,320B → 80,719B；经 cf 从 21–27s 降到 3.5s，经 lhr 从 502 变成 6.1s |
| 静态资源 `Cache-Control: max-age=604800`（缩略图）/ `86400`（文档与图片） | 同伴第二次打开不再重新下载 |
| `<img loading="lazy">` | 一页 26 张图只加载当前视口那几张 |

坑：**PNG 缩放后反而更大**（同一张图缩到 1400px 是 306KB、1000px 是 184KB，比原图还大——截图文字边缘的抗锯齿噪点压不下去）。所以缩略图一律转 JPEG；要看原图像素就去掉 `w` 参数走原图。

### 7.5 想「一个地址永不变」

只有 fixed 通道能做到：买域名（.top/.xyz 首年约 ¥10–30）→ NS 改成 Cloudflare 给的两个 → `cloudflared tunnel login` → 跑 `kb_setup_named_tunnel.sh <根域名> kb`，脚本自动建隧道、绑 DNS、停 lhr、装 com.feibao.kbtunnel-cf、写地址簿并探测 /health，200 才算成功。

## 八、智能更新（kb_ingest.py，五步）

来了一条新内容，不要直接手改 references/，先让脚本判一遍：

```bash
PY=/Users/cuiyuanke/.local/bin/python3
# 只预览，不写正文（默认行为）
$PY kb-system/scripts/kb_ingest.py --text "一段新内容" --title 标题
# 预览末尾会给「确认码」；复核同意后才带上它写入
$PY kb-system/scripts/kb_ingest.py --text "一段新内容" --title 标题 --apply --confirm 3f9a1c2d
```

| 步 | 干什么 | 判定 / 产出 |
|---|---|---|
| ① 查重 | 与 references/ 全部小节做中文二元词比对 | 重合 ≥0.60 判「已存在」并给出文件:行号；0.30–0.60 或词形 ≥0.18 判「需修改」；其余判「新增」 |
| ② 定位 | 关键词归组到 01–05 | 输出目标路径与归类理由，可 --group 覆盖 |
| ③ 组稿 | 跟着目标文档的标题层级走 | 改既有文档用其主用层级；新建文档补一级标题（门禁 E1 要求） |
| ④ 预览 | 落 changes/<时间>-<slug>/ | change.md（填好的变更包）+ proposed.md（拟写入正文） |
| ⑤ 校验 | 仅 --apply | 追加→回读命中→kb_index→kb_guard build→kb_lint，四项全 0 才算成，末了把文件重新上只读锁 |

默认只到第 ④ 步，正文不动。这条规矩是有意的：**先把预览摆到人眼前，再由人决定合不合**。

## 九、写入纪律（硬规则：没你点头，一个字节都不许进 references/）

公共知识库的正文属于「宁可慢、不可错」的部分，所以写入被做成三道锁，任何人（包括我）都绕不过去：

1. **先预览**：`kb_ingest.py --text "…" --title "…"` 只生成 `changes/<时间>-<标题>/` 变更包，references/ 不动。
2. **拿确认码**：预览第 ④ 步会打印「确认码：xxxxxxxx」（8 位）。它由**拟写入正文**算出，正文改一个字确认码就变——所以「你同意的那份」和「真正写进去的」必然是同一份。
3. **复核同意才写**：`--apply --confirm xxxxxxxx`。不带确认码、或确认码对不上，一律 **退出码 2、拒绝写入**，并告诉你正确的确认码是什么。

写入成功后自动落 `.approved`（确认码 / 时间 / 目标文件），再跑 索引 → 守卫 → 门禁 三道，最后把文件重新上只读锁（0444）。

不允许的做法：

- 跳过预览直接改 references/（守卫会报未登记变更，推送前也拦）；
- 把别人留下的变更包直接合并，不问你；
- 用脚本批量往 references/ 追加正文；
- 「顺手」把待合并的变更包一起推上去当已生效内容。

## 十、文件清单

```
kb-system/
  README.md              本文件
  scripts/               13 个脚本（含 kb_ingest.py、kb_entry.py、kb_tunnel_cfq.sh、kb_install_entry.py）
  meta/index.json        文档清单（门户、门禁共用）
  meta/manifest.json     原件指纹
  meta/sync-report.md    上游同步报告
  backups/*.tar.gz       每次推送前的快照（最近 10 份）
  backups/push.log       推送日志（谁、什么时候、推了什么）
  portal/URL.txt         公网地址（不进 git，每次换域名都变）
  portal/ADDRESS.txt     地址簿（进 git，同伴可拿 raw 链接查当前地址）
  portal/URL-cf.txt      cf 通道拿到的地址（不进 git，由 kb_entry 读取）
  portal/URL-lhr.txt     lhr 通道拿到的地址（不进 git，由 kb_entry 读取）
  portal/tunnel-cfq.log  quick tunnel 日志
  portal/tunnel.log      云隧道日志（cloudflared 备用通道）
  portal/tunnel-lhr.log  SSH 隧道日志（localhost.run 主通道，超 2MB 自动轮转）
  .secrets/portal.json   门户账号密码（0600，不进 git）
changes/
  _template/change.md    变更包模板
  <时间>-<标题>/         每个待复核变更：change.md + proposed.md + .confirm（复核通过后多一个 .approved）
CHANGELOG.md             每次推送自动追加一行
```
