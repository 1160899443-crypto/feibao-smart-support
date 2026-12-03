#!/bin/bash
# kb_push — 一键上传。顺序固定：守卫 -> 索引 -> 门禁 -> 快照 -> 台账 -> 提交 -> 打标 -> 推送
# 用法:
#   kb_push.sh                     正常推送，自动生成提交信息
#   kb_push.sh --msg "说明文字"     指定提交信息
#   kb_push.sh --auto              定时任务用：没有改动就静默退出（退出码 0）
#   kb_push.sh --allow-pii         放行敏感信息（会记录）
#   kb_push.sh --force-delete      放行删除熔断（必须配合 --msg 写理由）
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
KB="$(dirname "$HERE")"
REPO="$(dirname "$KB")"
PY="/usr/bin/python3"
LOG="$KB/backups/push.log"
MSG=""
AUTO=0
PII=""
DEL=""

while [ $# -gt 0 ]; do
  case "$1" in
    --msg) MSG="$2"; shift 2 ;;
    --auto) AUTO=1; shift ;;
    --allow-pii) PII="--allow-pii"; shift ;;
    --force-delete) DEL="--force-delete"; shift ;;
    *) echo "未知参数: $1"; exit 2 ;;
  esac
done

mkdir -p "$KB/backups"
exec 2> >(tee -a "$LOG" >&2)

step() { printf "\n[%s] %s\n" "$(date +%H:%M:%S)" "$1"; }

cd "$REPO" || exit 1
BRANCH="$(git rev-parse --abbrev-ref HEAD)"
if [ "$BRANCH" != "main" ]; then
  echo "当前分支是 $BRANCH，不是 main；先切回 main 再推"
  exit 1
fi

DIRTY="$(git status --porcelain | grep -v '^?? kb-system/backups/' | grep -v '^?? kb-system/.secrets/' | head -50)"
if [ -z "$DIRTY" ] && [ "$AUTO" = "1" ]; then
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] 无改动，跳过" >> "$LOG"
  exit 0
fi

step "1/8 原件守卫检查"
if ! "$PY" "$HERE/kb_guard.py" check; then
  echo "守卫不通过：原件有未登记变更，已中止。误改用 git checkout -- <文件> 还原。"
  exit 1
fi

step "2/8 重建索引"
"$PY" "$HERE/kb_index.py" || exit 1

step "3/8 门禁检查"
if ! "$PY" "$HERE/kb_lint.py" $PII $DEL; then
  echo "门禁不通过，已中止。改完再推。"
  exit 1
fi

step "4/8 生成快照"
STAMP="$(date +%Y%m%d-%H%M%S)"
SNAP="$KB/backups/$STAMP.tar.gz"
tar -czf "$SNAP" --exclude='.git' --exclude='backups' --exclude='.secrets' \
    references SKILL.md updates README.md kb-system/meta 2>/dev/null
echo "快照: $SNAP ($(du -h "$SNAP" | cut -f1))"
ls -1t "$KB"/backups/*.tar.gz 2>/dev/null | tail -n +11 | xargs -I{} rm -f {}

step "5/8 写变更台账"
if [ -z "$MSG" ]; then
  NCHG="$(git status --porcelain | grep -v 'backups/' | grep -v '.secrets/' | wc -l | tr -d ' ')"
  MSG="kb: 同步治理层与内容更新（$NCHG 项文件变化）"
fi
{
  echo ""
  echo "## $(date '+%Y-%m-%d %H:%M')  $MSG"
  echo ""
  git status --porcelain | grep -v 'backups/' | grep -v '.secrets/' | sed 's/^/    /'
} >> "$KB/CHANGELOG.md"

step "6/8 提交"
# 忽略规则已写在 .gitignore；这里不能再带 ':!path' 排除式，否则新版 git 会对被忽略路径报 warning
git -c advice.addIgnoredFile=false add -A -- .
if git diff --cached --quiet; then
  echo "没有可提交的改动"
else
  git -c user.name="cuiyuanke" -c user.email="1160899443-crypto@users.noreply.github.com" \
      commit -q -m "$MSG" || exit 1
  echo "已提交: $(git rev-parse --short HEAD) $MSG"
fi

step "7/8 打版本标"
TAG="kb-$(date +%Y%m%d-%H%M)"
# 同一分钟内连推两次会撞名；撞到已存在的标签就补秒，保证标签指向本次提交
if git rev-parse -q --verify "refs/tags/$TAG" >/dev/null 2>&1; then
  [ "$(git rev-parse "$TAG^{commit}")" != "$(git rev-parse HEAD)" ] && TAG="$TAG-$(date +%S)"
fi
git tag -f "$TAG" >/dev/null 2>&1
echo "tag: $TAG"

step "8/8 推送到 GitHub"
PROXY="$(git config --get http.proxy)"
[ -z "$PROXY" ] && PROXY="http://127.0.0.1:7897"
if git -c http.proxy="$PROXY" push -q origin main 2>&1; then
  echo "推送成功: origin/main"
else
  echo "推送失败：检查代理与凭据（gh auth status）。本地提交与快照都在，网络恢复后重跑本脚本即可。"
  exit 1
fi
# 标签单独推：远端若已有同名标签（历史 tag 被改过）不阻塞分支同步
if git -c http.proxy="$PROXY" push -q origin "refs/tags/$TAG" 2>&1; then
  echo "标签已推送: $TAG"
else
  echo "标签 $TAG 未推送（远端已有同名标签），分支已同步，不影响使用"
fi

echo ""
echo "完成。远端: $(git remote get-url origin)"
echo "本次 HEAD: $(git log --oneline -1)"
