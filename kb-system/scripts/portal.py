#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""portal — 共享知识库门户（零依赖，Python 标准库）。

启动: python3 portal.py [--port 7801] [--bind 0.0.0.0]
配置: kb-system/.secrets/portal.json  {"user","pass","port","bind"}
页面: /            首页（版本条 + 分组目录 + 搜索框）
      /search?q=   检索结果（按小节命中）
      /doc?p=      文档正文（Markdown 渲染，图片可点开）
      /img?p=      图片
      /raw?p=      原始 Markdown
      /api/status  机器可读状态
      /health      健康检查（不鉴权）
鉴权: HTTP Basic，全站生效；密码在 .secrets/portal.json，不进 git。
"""
import base64
import gzip
import hashlib
import html
import json
import os
import posixpath
import re
import secrets
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
KB = os.path.dirname(HERE)
REPO = os.path.dirname(KB)
SECRETS = os.path.join(KB, ".secrets", "portal.json")
IDX = os.path.join(KB, "meta", "index.json")
URLFILE = os.path.join(KB, "portal", "URL.txt")
REFS = os.path.join(REPO, "references")
FENCE = chr(96) * 3

STATE = {"records": [], "docs": [], "built": 0.0, "version": "", "commit_date": "", "images": 0}
LOCK = threading.Lock()


def load_cfg():
    os.makedirs(os.path.dirname(SECRETS), exist_ok=True)
    if os.path.exists(SECRETS):
        with open(SECRETS, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    else:
        cfg = {}
    changed = False
    if not cfg.get("pass"):
        cfg["pass"] = secrets.token_urlsafe(9)
        changed = True
    cfg.setdefault("user", "kb")
    cfg.setdefault("port", 7801)
    cfg.setdefault("bind", "0.0.0.0")
    if changed:
        with open(SECRETS, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        os.chmod(SECRETS, 0o600)
    return cfg


def sha11(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()[:11]


def git_info():
    import subprocess
    try:
        r = subprocess.run(["git", "-C", REPO, "log", "-1", "--format=%h|%ad|%s", "--date=format:%Y-%m-%d %H:%M"],
                           capture_output=True, text=True, timeout=10)
        parts = r.stdout.strip().split("|")
        if len(parts) == 3:
            return parts[0], parts[1], parts[2]
    except Exception:
        pass
    return "", "", ""


def split_sections(text):
    """按 ## / ### 切段，返回 [(标题, 正文)]，首段标题为全文标题。"""
    lines = text.splitlines()
    title = ""
    for l in lines[:20]:
        if l.startswith("# "):
            title = l[2:].strip()
            break
    sections = []
    cur_title = "（开头）"
    cur = []
    for l in lines:
        if re.match(r"^#{2,4}\s+", l):
            if any(x.strip() for x in cur):
                sections.append((cur_title, "\n".join(cur)))
            cur_title = re.sub(r"^#{2,4}\s+", "", l).strip()
            cur = []
        else:
            cur.append(l)
    if any(x.strip() for x in cur):
        sections.append((cur_title, "\n".join(cur)))
    return title, sections


def build_index(force=False):
    if not os.path.exists(IDX):
        return
    idx_mtime = os.path.getmtime(IDX)
    with open(IDX, "r", encoding="utf-8") as f:
        idx = json.load(f)
    newest = idx_mtime
    for d in idx.get("docs", []):
        p = os.path.join(REPO, d["path"])
        if os.path.exists(p):
            newest = max(newest, os.path.getmtime(p))
    with LOCK:
        if not force and STATE["records"] and STATE["built"] >= newest:
            return
    records = []
    docs = []
    for d in idx.get("docs", []):
        p = os.path.join(REPO, d["path"])
        if not os.path.exists(p):
            continue
        text = open(p, "r", encoding="utf-8", errors="replace").read()
        title, sections = split_sections(text)
        docs.append({"path": d["path"], "title": d.get("title") or title,
                     "group": d.get("group", ""), "group_name": d.get("group_name", ""),
                     "sections": len(sections), "bytes": d.get("bytes", 0),
                     "owner": d.get("owner", ""), "status": d.get("status", "active"),
                     "reviewed": d.get("reviewed", "")})
        for st, body in sections:
            records.append({"path": d["path"], "doc": d.get("title") or title,
                            "group": d.get("group", ""), "group_name": d.get("group_name", ""),
                            "section": st, "body": body, "text": body.lower()})
    h, when, subj = git_info()
    with LOCK:
        STATE["records"] = records
        STATE["docs"] = docs
        STATE["built"] = time.time()
        STATE["version"] = h
        STATE["commit_date"] = when
        STATE["commit_subject"] = subj
        STATE["images"] = idx.get("image_count", 0)
        STATE["total_bytes"] = idx.get("total_bytes", 0)


def search(q, limit=60):
    q = q.strip().lower()
    if not q:
        return []
    terms = [t for t in re.split(r"\s+", q) if t]
    hits = []
    with LOCK:
        recs = list(STATE["records"])
    for r in recs:
        hay = (r["section"] + "\n" + r["body"]).lower()
        if all(t in hay for t in terms):
            first = hay.find(terms[0])
            snippet = r["body"]
            pos = snippet.lower().find(terms[0])
            if pos > 60:
                snippet = "…" + snippet[max(0, pos - 40):pos + 160]
            else:
                snippet = snippet[:200]
            score = hay.count(terms[0]) + (5 if q in r["section"].lower() else 0)
            hits.append({"path": r["path"], "doc": r["doc"], "group_name": r["group_name"],
                         "section": r["section"], "snippet": snippet.strip(), "score": score})
    hits.sort(key=lambda x: -x["score"])
    return hits[:limit]


def esc(s):
    return html.escape(s, quote=True)


IMGBASE = {"dir": ""}
IMG_CACHE = {}
IMG_CACHE_LOCK = threading.Lock()


def img_src(src):
    if src.startswith(("http://", "https://", "data:")):
        return src
    t = posixpath.normpath(posixpath.join(IMGBASE["dir"], src.replace("%20", " ")))
    # 带 w 参数：门户按需缩放后再传。原图 170KB 穿免费隧道要几十秒，
    # 缩到 1400px 宽约 40-60KB，点开大图也能秒开；要看原图像素走 /img 不带 w。
    return "/img?p=" + urllib.parse.quote(t) + "&w=1200"


def inline(s):
    s = esc(s)
    # 图片必须先于链接处理，否则 ![](...) 会被链接规则吃掉
    s = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+&quot;[^&]*&quot;)?\)",
               lambda m: '<img src="' + img_src(m.group(2)) + '" alt="' + m.group(1) + '" loading="lazy">', s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: '<a href="' + m.group(2) + '" target="_blank">' + m.group(1) + "</a>", s)
    s = re.sub(r"&lt;(https?://[^&]+)&gt;", r'<a href="\1" target="_blank">\1</a>', s)
    return s


def md_to_html(text, doc_rel):
    lines = text.splitlines()
    base_dir = posixpath.dirname(doc_rel)
    IMGBASE["dir"] = base_dir
    out = []
    i = 0
    in_code = False
    code_buf = []
    table_buf = []
    list_buf = []
    ol_buf = []

    def flush_table():
        if not table_buf:
            return
        rows = [r for r in table_buf if not re.match(r"^\|?[\s:-]+\|[\s:|-]*$", r)]
        cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
        if cells:
            out.append("<table><thead><tr>" + "".join("<th>" + inline(c) + "</th>" for c in cells[0]) + "</tr></thead><tbody>")
            for row in cells[1:]:
                out.append("<tr>" + "".join("<td>" + inline(c) + "</td>" for c in row) + "</tr>")
            out.append("</tbody></table>")
        table_buf.clear()

    def flush_list():
        if list_buf:
            out.append("<ul>" + "".join("<li>" + inline(x) + "</li>" for x in list_buf) + "</ul>")
            list_buf.clear()
        if ol_buf:
            out.append("<ol>" + "".join("<li>" + inline(x) + "</li>" for x in ol_buf) + "</ol>")
            ol_buf.clear()

    for ln in lines:
        if ln.strip().startswith(FENCE):
            flush_table(); flush_list()
            if in_code:
                out.append("<pre><code>" + esc("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_buf.append(ln)
            continue
        s = ln.rstrip()
        if not s.strip():
            flush_table(); flush_list()
            continue
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            flush_table(); flush_list()
            lvl = min(len(m.group(1)), 5)
            out.append("<h" + str(lvl) + ">" + inline(m.group(2)) + "</h" + str(lvl) + ">")
            continue
        if re.match(r"^\s*\|.*\|\s*$", s):
            flush_list()
            table_buf.append(s)
            continue
        m = re.match(r"^\s*[-*]\s+(.*)$", s)
        if m:
            flush_table()
            list_buf.append(m.group(1))
            continue
        m = re.match(r"^\s*\d+[.)]\s+(.*)$", s)
        if m:
            flush_table()
            ol_buf.append(m.group(1))
            continue
        if s.startswith(">"):
            flush_table(); flush_list()
            out.append("<blockquote>" + inline(s.lstrip("> ").strip()) + "</blockquote>")
            continue
        if re.match(r"^-{3,}$", s) or re.match(r"^\*{3,}$", s):
            flush_table(); flush_list()
            out.append("<hr>")
            continue
        flush_table(); flush_list()
        out.append("<p>" + inline(s) + "</p>")
    if in_code and code_buf:
        out.append("<pre><code>" + esc("\n".join(code_buf)) + "</code></pre>")
    flush_table(); flush_list()

    return "\n".join(out)


CSS = """
:root{--ink:#1f2d3d;--sub:#5b6b7c;--line:#e3e8ef;--brand:#2e5c8a;--bg:#f7f9fb;--card:#fff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.7 -apple-system,"PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}
a{color:var(--brand);text-decoration:none}
a:hover{text-decoration:underline}
header{background:var(--card);border-bottom:1px solid var(--line);position:sticky;top:0;z-index:9}
.bar{max-width:1180px;margin:0 auto;padding:10px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-weight:700;font-size:16px;letter-spacing:.5px;color:var(--brand)}
.ver{font-size:12px;color:var(--sub);border:1px solid var(--line);border-radius:20px;padding:2px 10px;background:#fbfcfe}
.ver b{color:var(--ink);font-weight:600}
.search{margin-left:auto;display:flex;gap:8px}
input[type=search]{width:290px;padding:7px 12px;border:1px solid var(--line);border-radius:8px;font-size:14px;background:#fbfcfe}
input[type=search]:focus{outline:none;border-color:#9db8d2;background:#fff}
button{padding:7px 16px;border:0;border-radius:8px;background:var(--brand);color:#fff;font-size:14px;cursor:pointer}
button:hover{background:#274e77}
.wrap{max-width:1180px;margin:0 auto;padding:22px 20px 60px;display:grid;grid-template-columns:258px 1fr;gap:26px}
aside{position:sticky;top:64px;align-self:start;max-height:calc(100vh - 90px);overflow:auto}
.navgrp{margin-bottom:16px}
.navgrp h4{margin:0 0 6px;font-size:12px;color:var(--sub);font-weight:600;letter-spacing:.4px}
.navgrp a{display:block;padding:5px 9px;border-radius:7px;font-size:13.5px;color:#33475b}
.navgrp a:hover{background:#eef3f9;text-decoration:none}
.navgrp a.on{background:#e6eef7;color:var(--brand);font-weight:600}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:22px 26px}
h1{font-size:22px;margin:0 0 12px;line-height:1.35}
h2{font-size:17px;margin:26px 0 10px;padding-left:10px;border-left:4px solid var(--brand)}
h3{font-size:15px;margin:20px 0 8px;color:#274e77}
p{margin:8px 0}
ul,ol{margin:8px 0 8px 22px;padding:0}
li{margin:3px 0}
table{border-collapse:collapse;width:100%;margin:12px 0;font-size:13.5px}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:left;vertical-align:top}
th{background:#f0f4f8;font-weight:600}
tbody tr:nth-child(even){background:#fafcfe}
img{max-width:100%;border:1px solid var(--line);border-radius:8px;margin:8px 0;cursor:zoom-in;background:#fff}
blockquote{margin:10px 0;padding:8px 14px;background:#f4f7fa;border-left:3px solid #b9cde0;color:#40536a}
pre{background:#f5f7f9;border:1px solid var(--line);border-radius:8px;padding:12px;overflow:auto;font-size:13px}
code{font-family:Menlo,Consolas,monospace;font-size:13px}
.meta{font-size:12.5px;color:var(--sub);border-top:1px dashed var(--line);margin-top:24px;padding-top:12px;display:flex;gap:18px;flex-wrap:wrap}
.hit{border-bottom:1px solid var(--line);padding:12px 0}
.hit:last-child{border-bottom:0}
.hit .t{font-weight:600}
.hit .s{font-size:13px;color:var(--sub);margin-top:4px;word-break:break-word}
.hit .g{font-size:12px;color:#8b9aab}
mark{background:#fff2a8;padding:0 2px;border-radius:2px}
.empty{color:var(--sub);padding:30px 0;text-align:center}
footer{max-width:1180px;margin:0 auto;padding:0 20px 40px;color:#8b9aab;font-size:12px}
@media(max-width:860px){.wrap{grid-template-columns:1fr}aside{position:static;max-height:none}}
"""


PAGE = """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title><style>__CSS__</style></head><body>
<header><div class="bar">
<span class="logo">费用报账 · 共享知识库</span>
<span class="ver">版本 <b>__VER__</b> ｜ __DATE__ ｜ 文档 <b>__DOCS__</b> 篇 · 图 <b>__IMGS__</b> 张</span>
<form class="search" action="/search"><input type="search" name="q" placeholder="搜卡点、模块、错误提示…" value="__Q__"><button>检索</button></form>
</div></header>
<div class="wrap"><aside>__NAV__</aside><main class="card">__BODY__</main></div>
<footer>内部资料，仅限项目组使用 ｜ 内容以 references/ 原件为准，门户只做只读呈现 ｜ __TUNNEL__</footer>
</body></html>"""


def nav_html(cur):
    with LOCK:
        docs = list(STATE["docs"])
    groups = {}
    for d in docs:
        groups.setdefault((d["group"], d["group_name"]), []).append(d)
    parts = []
    for (gid, gname) in sorted(groups):
        parts.append('<div class="navgrp"><h4>' + esc(gid) + " · " + esc(gname) + "</h4>")
        for d in groups[(gid, gname)]:
            on = " on" if d["path"] == cur else ""
            parts.append('<a class="' + on.strip() + '" href="/doc?p=' + urllib.parse.quote(d["path"]) + '">' +
                         esc(d["title"]) + "</a>")
        parts.append("</div>")
    return "".join(parts)


def page(title, body, cur="", q=""):
    with LOCK:
        ver = STATE["version"] or "未初始化"
        date = STATE["commit_date"]
        nd = len(STATE["docs"])
        ni = STATE["images"]
    tunnel = ""
    if os.path.exists(URLFILE):
        for line in open(URLFILE, "r", encoding="utf-8").read().splitlines():
            if line.startswith("https://"):
                tunnel = '公网入口 <a href="' + line.strip() + '" target="_blank">' + line.strip() + "</a>"
    h = PAGE.replace("__CSS__", CSS).replace("__TITLE__", esc(title))
    h = h.replace("__VER__", esc(ver)).replace("__DATE__", esc(date))
    h = h.replace("__DOCS__", str(nd)).replace("__IMGS__", str(ni))
    h = h.replace("__NAV__", nav_html(cur)).replace("__BODY__", body)
    h = h.replace("__Q__", esc(q)).replace("__TUNNEL__", tunnel)
    return h.encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    server_version = "kb-portal/1.0"
    cfg = {}

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))

    def auth_ok(self):
        h = self.headers.get("Authorization", "")
        if not h.startswith("Basic "):
            return False
        try:
            raw = base64.b64decode(h[6:]).decode("utf-8")
        except Exception:
            return False
        u, _, p = raw.partition(":")
        return u == self.cfg.get("user") and secrets.compare_digest(p, self.cfg.get("pass", ""))

    def deny(self):
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="kb", charset="UTF-8"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write("需要账号密码".encode("utf-8"))

    def send(self, code, body, ctype="text/html; charset=utf-8", cache=False, max_age=86400):
        # 公网隧道 RTT 常在 1-3 秒，正文不压缩时 68KB 的文档页要传好几秒。
        # 文本类响应一律按需 gzip：同伴端浏览器自带解压，肉眼可见地快一截。
        gz = False
        if (isinstance(body, bytes) and len(body) > 1024
                and "gzip" in self.headers.get("Accept-Encoding", "").lower()
                and (ctype.startswith("text/") or ctype.startswith("application/json"))):
            body = gzip.compress(body, 6)
            gz = True
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if gz:
            self.send_header("Content-Encoding", "gzip")
            self.send_header("Vary", "Accept-Encoding")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", ("public, max-age=" + str(max_age)) if cache else "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(path.query)
        if path.path == "/health":
            self.send(200, b"ok", "text/plain; charset=utf-8")
            return
        if not self.auth_ok():
            self.deny()
            return
        build_index()
        try:
            if path.path == "/":
                self.home()
            elif path.path == "/search":
                self.do_search(qs.get("q", [""])[0])
            elif path.path == "/doc":
                self.doc(qs.get("p", [""])[0])
            elif path.path == "/img":
                self.asset(qs.get("p", [""])[0], image=True, qs=qs)
            elif path.path == "/raw":
                self.asset(qs.get("p", [""])[0], image=False)
            elif path.path == "/api/status":
                with LOCK:
                    payload = {"version": STATE["version"], "commit_date": STATE["commit_date"],
                               "docs": len(STATE["docs"]), "images": STATE["images"],
                               "sections": len(STATE["records"]), "bytes": STATE.get("total_bytes", 0)}
                self.send(200, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            else:
                self.send(404, page("未找到", '<div class="empty">页面不存在</div>'))
        except BrokenPipeError:
            pass

    def home(self):
        with LOCK:
            docs = list(STATE["docs"])
            nd = len(docs)
            total = STATE.get("total_bytes", 0)
            nsec = len(STATE["records"])
        rows = []
        for d in sorted(docs, key=lambda x: (-x["sections"], x["title"])):
            rows.append("<tr><td><a href=\"/doc?p=" + urllib.parse.quote(d["path"]) + "\">" + esc(d["title"]) +
                        "</a></td><td>" + esc(d["group_name"]) + "</td><td>" + str(d["sections"]) +
                        "</td><td>" + str(round(d["bytes"] / 1024)) + " KB</td></tr>")
        body = ("<h1>费用报账知识库 · 门户</h1>"
                "<p style=\"color:#5b6b7c\">共 " + str(nd) + " 篇文档、" + str(nsec) + " 个可检索小节、" +
                str(round(total / 1024)) + " KB 正文。搜索框支持多个关键词（空格分隔，全部命中才返回）。</p>"
                "<h2>文档总览</h2><table><thead><tr><th>文档</th><th>分组</th><th>小节</th><th>体量</th></tr></thead><tbody>" +
                "".join(rows) + "</tbody></table>"
                "<h2>怎么用</h2><ul>"
                "<li>找具体卡点：直接搜错误提示原文、菜单名或单据类型，例如「无痕」「座位等级」「发票查验」。</li>"
                "<li>看完整流程：左栏按 00-05 分组点进去，正文里的截图可点开放大。</li>"
                "<li>要改口径：不要直接改这里。按 <a href=\"/doc?p=" + urllib.parse.quote("kb-system/README.md") + "\">治理层说明</a> 走变更包流程。</li>"
                "</ul>")
        self.send(200, page("费用报账知识库 · 门户", body))

    def do_search(self, q):
        hits = search(q)
        if not q.strip():
            body = '<div class="empty">输入关键词开始检索</div>'
        elif not hits:
            body = '<div class="empty">没有命中小节。试试只保留一个关键词，或换用界面上的原名（例如「借款核销」）。</div>'
        else:
            parts = ["<h2>「" + esc(q) + "」命中 " + str(len(hits)) + " 个小节</h2>"]
            for h in hits:
                snip = esc(h["snippet"])
                for t in [x for x in re.split(r"\s+", q) if x]:
                    snip = re.sub("(" + re.escape(esc(t)) + ")", r"<mark>\1</mark>", snip, flags=re.I)
                parts.append('<div class="hit"><div class="t"><a href="/doc?p=' + urllib.parse.quote(h["path"]) +
                             "#s-" + urllib.parse.quote(h["section"][:30]) + '">' + esc(h["doc"]) + " › " +
                             esc(h["section"]) + '</a></div><div class="g">' + esc(h["group_name"]) +
                             '</div><div class="s">' + snip + "</div></div>")
            body = "".join(parts)
        self.send(200, page("检索: " + q, body, q=q))

    def doc(self, relp):
        relp = urllib.parse.unquote(relp)
        full = os.path.normpath(os.path.join(REPO, relp))
        if not full.startswith(REPO) or not os.path.exists(full):
            self.send(404, page("未找到", '<div class="empty">文档不存在: ' + esc(relp) + "</div>"))
            return
        text = open(full, "r", encoding="utf-8", errors="replace").read()
        body = md_to_html(text, relp)
        with LOCK:
            meta = next((d for d in STATE["docs"] if d["path"] == relp), None)
        footer = ""
        if meta:
            footer = ('<div class="meta"><span>分组: ' + esc(meta["group_name"]) + "</span>" +
                      "<span>小节: " + str(meta["sections"]) + "</span>" +
                      "<span>体量: " + str(round(meta["bytes"] / 1024)) + " KB</span>" +
                      "<span>维护人: " + esc(meta["owner"] or "待指定") + "</span>" +
                      "<span>状态: " + esc(meta["status"]) + "</span>" +
                      '<span><a href="/raw?p=' + urllib.parse.quote(relp) + '">看原文</a></span></div>')
        self.send(200, page((meta["title"] if meta else relp) + " · 知识库", body + footer, cur=relp))

    def asset(self, relp, image=True, qs=None):
        relp = urllib.parse.unquote(relp)
        full = os.path.normpath(os.path.join(REPO, relp))
        if not full.startswith(REPO) or not os.path.exists(full):
            self.send(404, b"not found", "text/plain; charset=utf-8")
            return
        ext = os.path.splitext(full)[1].lower()
        ctype = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                 "gif": "image/gif", "webp": "image/webp", "md": "text/plain; charset=utf-8"}.get(ext[1:], "application/octet-stream")
        if image and qs:
            try:
                want = int(qs.get("w", ["0"])[0])
            except (ValueError, IndexError):
                want = 0
            if want and ext in (".png", ".jpg", ".jpeg", ".webp"):
                got = thumb(full, want, ext)
                if got:
                    self.send(200, got[0], got[1], cache=True, max_age=604800)
                    return
        with open(full, "rb") as f:
            data = f.read()
        self.send(200, data, ctype, cache=image)


def thumb(full, want, ext):
    """按宽度缩放图片并缓存（键含 mtime，原图改了自动失效）。失败返回 None。"""
    try:
        key = (full, os.path.getmtime(full), want, ext)
    except OSError:
        return None
    with IMG_CACHE_LOCK:
        hit = IMG_CACHE.get(key)
    if hit:
        return hit
    try:
        import io
        from PIL import Image
        im = Image.open(full)
        if im.width > want:
            h = max(1, round(im.height * want / float(im.width)))
            im = im.resize((want, h), Image.LANCZOS)
        # 截图缩放后一律转 JPEG：PNG 在缩放后反而更大（文字边缘抗锯齿噪点
        # 无法被 deflate 吃掉，1298px 截图缩到 1400px 从 172KB 涨到 306KB）。
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg = Image.new("RGB", im.size, (255, 255, 255))
            bg.paste(im, mask=im.split()[-1])
            im = bg
        else:
            im = im.convert("RGB")
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=82, optimize=True)
        out, ct = buf.getvalue(), "image/jpeg"
    except Exception:
        return None
    with IMG_CACHE_LOCK:
        if len(IMG_CACHE) > 120:
            IMG_CACHE.clear()
        IMG_CACHE[key] = (out, ct)
    return (out, ct)


def main():
    cfg = load_cfg()
    port = cfg["port"]
    bind = cfg["bind"]
    args = sys.argv[1:]
    if "--port" in args:
        port = int(args[args.index("--port") + 1])
    if "--bind" in args:
        bind = args[args.index("--bind") + 1]
    build_index(force=True)
    Handler.cfg = cfg
    srv = ThreadingHTTPServer((bind, port), Handler)
    srv.daemon_threads = True
    with LOCK:
        print("门户已启动: http://" + bind + ":" + str(port) + "  文档 " + str(len(STATE["docs"])) +
              " 篇 / 小节 " + str(len(STATE["records"])) + " 个")
    print("账号: " + cfg["user"] + "  密码: " + cfg["pass"])
    srv.serve_forever()


if __name__ == "__main__":
    main()
