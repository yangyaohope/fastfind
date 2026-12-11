#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FastFind Lite - 离线、零依赖的文件名即时搜索工具（aarch64 / 任意架构可用）

适用环境: 银河麒麟 V10 SP1、统信 UOS 及其它国产 Linux，任意 CPU 架构
         (aarch64 / x86_64 / loongarch64 / mips64el 均可)
依赖:     仅 Python 3 标准库 (需 Python >= 3.6)，无需 root、无需联网、无需编译

用法:
    python3 fastfind.py index  --root /home --root /data      建立/重建索引
    python3 fastfind.py search "报告" --limit 100              命令行搜索
    python3 fastfind.py serve --port 8765                     启动浏览器版界面
    python3 fastfind.py serve --refresh 10                     每 10 分钟自动刷新索引
    python3 fastfind.py                                        无参数 = 自动建索引 + 启动界面

搜索语法:
    报告                 名称包含"报告" (大小写不敏感)
    报告 2025              同时包含两个词 (AND)
    *.pdf  202?年          通配符 (* 与 ?)
    re:^report-\\d{4}\\.pdf$  正则表达式 (以 re: 开头)

索引数据库: ~/.local/share/fastfind/index.db
索引目录配置: ~/.local/share/fastfind/roots.txt
"""

import argparse
import fnmatch
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

APP_NAME = "fastfind"
DATA_DIR = os.path.join(os.path.expanduser("~"), ".local", "share", APP_NAME)
DB_PATH = os.path.join(DATA_DIR, "index.db")
ROOTS_PATH = os.path.join(DATA_DIR, "roots.txt")
PORT_PATH = os.path.join(DATA_DIR, "port")

SKIP_DIRNAMES = set([
    ".cache", ".ccache", ".mozilla", ".config/Chromium", "node_modules",
    "__pycache__", ".git", ".svn", ".hg", ".local/share/Trash",
    "Trash-1000", ".thumbnails", ".gvfs", ".wine", ".ansible",
])

_CACHE = []
_CACHE_LOCK = threading.Lock()
_ROOTS_CACHE = []
_REINDEX_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()
_STATE = {"running": False, "built": "", "msg": "", "indexed": 0}
_SERVER = None


def human_size(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "-"
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if n < 1024 or unit == "TB":
            return ("%d %s" % (int(n), unit)) if unit == "B" else ("%.1f %s" % (n, unit))
        n /= 1024.0
    return "-"


def stamp():
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())


def load_roots():
    if os.path.isfile(ROOTS_PATH):
        try:
            with open(ROOTS_PATH, "r", encoding="utf-8", errors="ignore") as fh:
                roots = [line.strip() for line in fh if line.strip() and not line.strip().startswith("#")]
            if roots:
                return roots
        except OSError:
            pass
    return [os.path.expanduser("~")]


def save_roots(roots):
    os.makedirs(DATA_DIR, exist_ok=True)
    cleaned = []
    for r in roots:
        r = os.path.abspath(os.path.expanduser(r.strip()))
        if r not in cleaned:
            cleaned.append(r)
    if not cleaned:
        cleaned = [os.path.expanduser("~")]
    with open(ROOTS_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(cleaned) + "\n")
    return cleaned


def _prune(dirpath, name):
    full = os.path.join(dirpath, name)
    if name in SKIP_DIRNAMES:
        return True
    for prefix in ("/proc", "/sys", "/dev", "/run", "/snap", "/var/lib/docker"):
        if full == prefix or full.startswith(prefix + "/"):
            return True
    return False


def build_index(roots, verbose=True):
    """全量扫描 roots，生成 SQLite 文件名索引（只 lstat，不读文件内容）。"""
    os.makedirs(DATA_DIR, exist_ok=True)
    tmp_db = DB_PATH + ".building"
    if os.path.exists(tmp_db):
        try:
            os.remove(tmp_db)
        except OSError:
            pass
    con = sqlite3.connect(tmp_db)
    con.execute("PRAGMA journal_mode = OFF")
    con.execute("PRAGMA synchronous = OFF")
    con.execute("CREATE TABLE files (name TEXT, path TEXT, size INTEGER, mtime INTEGER, isdir INTEGER, lname TEXT)")
    cur = con.cursor()
    buf = []
    total = 0

    def flush():
        if buf:
            cur.executemany("INSERT INTO files VALUES (?,?,?,?,?,?)", buf)
            con.commit()
            del buf[:]

    for root in roots:
        root = os.path.abspath(os.path.expanduser(root))
        if not os.path.isdir(root):
            if verbose:
                print("  跳过不存在的目录: %s" % root)
            continue
        if verbose:
            print("  正在扫描: %s" % root)
        try:
            walker = os.walk(root, topdown=True, followlinks=False, onerror=lambda e: None)
            for dirpath, dirnames, filenames in walker:
                dirnames[:] = [d for d in dirnames if not _prune(dirpath, d)]
                for name in dirnames:
                    p = os.path.join(dirpath, name)
                    try:
                        st = os.lstat(p)
                        buf.append((name, p, 0, int(st.st_mtime), 1, name.lower()))
                        total += 1
                    except OSError:
                        continue
                for name in filenames:
                    p = os.path.join(dirpath, name)
                    try:
                        st = os.lstat(p)
                        buf.append((name, p, st.st_size, int(st.st_mtime), 0, name.lower()))
                        total += 1
                    except OSError:
                        continue
                if len(buf) >= 5000:
                    flush()
                if verbose and total and total % 50000 == 0:
                    sys.stdout.write("\r  已索引 %d 条 ..." % total)
                    sys.stdout.flush()
        except Exception as exc:
            if verbose:
                print("  扫描中断 (%s): %s" % (root, exc))
        flush()

    con.execute("CREATE INDEX IF NOT EXISTS idx_lname ON files(lname)")
    con.commit()
    con.close()
    os.replace(tmp_db, DB_PATH)  # 原子替换，重建期间旧索引仍可查询
    with _STATE_LOCK:
        _STATE["built"] = stamp()
        _STATE["indexed"] = total
    if verbose:
        print("\r  索引完成, 共 %d 条 -> %s" % (total, DB_PATH))
    return total


def load_index():
    """把索引一次性读入内存，之后每次查询都是毫秒级。"""
    global _CACHE
    if not os.path.isfile(DB_PATH):
        _CACHE = []
        return 0
    con = sqlite3.connect(DB_PATH)
    try:
        rows = con.execute("SELECT name, path, size, mtime, isdir, lname FROM files").fetchall()
    except sqlite3.Error:
        rows = []
    con.close()
    with _CACHE_LOCK:
        _CACHE = rows
    return len(rows)


def reindex_worker(roots):
    """后台重建索引：建完再原子替换 + 重载内存，全程不阻塞查询。"""
    with _REINDEX_LOCK:
        with _STATE_LOCK:
            if _STATE["running"]:
                return
            _STATE["running"] = True
            _STATE["msg"] = "正在重建索引 ..."
        try:
            n = build_index(roots, verbose=False)
            load_index()
            with _STATE_LOCK:
                _STATE["msg"] = "重建完成，共 %d 条" % n
        except Exception as exc:
            with _STATE_LOCK:
                _STATE["msg"] = "重建失败: %s" % exc
        finally:
            with _STATE_LOCK:
                _STATE["running"] = False


def start_reindex(roots):
    t = threading.Thread(target=reindex_worker, args=(list(roots),), daemon=True)
    t.start()
    return True


def do_search(query, limit=500, under=None, sort="name"):
    """返回 (结果列表, 命中总数)。"""
    with _CACHE_LOCK:
        rows = list(_CACHE)
    query = (query or "").strip()
    if not query:
        return [], 0

    is_regex = query.startswith("re:")
    pattern = None
    wildcard = None
    terms = []
    if is_regex:
        try:
            pattern = re.compile(query[3:], re.I)
        except re.error:
            return [], 0
    elif "*" in query or "?" in query:
        wildcard = query.lower()
    else:
        terms = [t.lower() for t in query.split() if t]

    if under:
        under = os.path.abspath(os.path.expanduser(under)).rstrip("/").lower()
    matched = []
    for row in rows:
        name, path, size, mtime, isdir, lname = row
        if under:
            pl = path.lower()
            if not (pl == under or pl.startswith(under + "/")):
                continue
        if is_regex:
            ok = pattern.search(name) is not None
        elif wildcard is not None:
            ok = fnmatch.fnmatchcase(lname, wildcard)
        else:
            ok = all(t in lname for t in terms)
        if ok:
            matched.append(row)

    if sort == "mtime":
        matched.sort(key=lambda r: -r[3])
    elif sort == "size":
        matched.sort(key=lambda r: -r[2])
    else:
        matched.sort(key=lambda r: r[5])
    return matched[:limit], len(matched)


HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FastFind · 离线文件名搜索</title>
<style>
:root { color-scheme: light dark; }
* { box-sizing: border-box; }
body { margin: 0; padding: 22px 26px 30px; font: 14px/1.55 -apple-system, "Noto Sans CJK SC", "WenQuanYi Micro Hei", "Microsoft YaHei", sans-serif; }
h1 { font-size: 19px; font-weight: 650; margin: 0 0 2px; letter-spacing: .3px; }
.sub { opacity: .65; font-size: 12.5px; margin-bottom: 16px; }
.bar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }
input[type=text], select { padding: 10px 12px; font-size: 15px; border: 1px solid #8886; border-radius: 8px; background: transparent; color: inherit; font-family: inherit; }
#q { flex: 1; min-width: 260px; }
#under { width: 200px; font-size: 13px; }
select { font-size: 13px; }
button { padding: 9px 13px; border: 1px solid #8886; border-radius: 8px; background: transparent; color: inherit; cursor: pointer; font-family: inherit; font-size: 13px; }
button:hover { opacity: .72; }
button.primary { border-color: #4a8cf7; color: #4a8cf7; }
#stat { font-size: 12.5px; opacity: .72; margin: 0; min-height: 20px; flex: 1; }
.statusline { display: flex; align-items: center; gap: 12px; margin: 6px 0 10px; }
.statusline button { white-space: nowrap; padding: 5px 10px; font-size: 12px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { text-align: left; padding: 7px 8px; border-bottom: 1px solid #8883; vertical-align: top; }
th { font-weight: 600; opacity: .75; position: sticky; top: 0; background: Canvas; }
tbody tr:hover { background: #8881; }
td.path { word-break: break-all; opacity: .72; font-family: monospace; font-size: 12px; }
td.name { word-break: break-all; }
a { color: inherit; text-decoration: underline; cursor: pointer; white-space: nowrap; }
.hint { font-size: 12px; opacity: .58; margin-top: 16px; line-height: 1.8; }
.foot { margin-top: 18px; display: flex; justify-content: space-between; align-items: center; }
</style>
</head>
<body>
<h1>FastFind · 离线文件名搜索</h1>
<div class="sub">本机运行 · 不联网 · 数据不出机器 · 仅监听 127.0.0.1</div>
<div class="bar">
  <input type="text" id="q" placeholder="输入文件名关键词，例如：报告 / *.pdf / 报告 2025 / re:^log" autofocus>
  <input type="text" id="under" placeholder="限定目录（可空），如 /data">
  <select id="sort">
    <option value="name">按名称</option>
    <option value="mtime">按修改时间</option>
    <option value="size">按大小</option>
  </select>
  <button id="rebuild" class="primary">重建索引</button>
</div>
<div class="statusline">
  <div id="stat">正在加载索引 ...</div>
  <button id="setroots" title="图形化设置要索引的目录，不用敲命令">设置索引目录</button>
</div>
<table><thead><tr>
  <th style="width:26%">名称</th><th>路径</th>
  <th style="width:88px">大小</th><th style="width:140px">修改时间</th><th style="width:170px">操作</th>
</tr></thead><tbody id="rows"></tbody></table>
<div class="hint">
语法：空格分隔多个词 = 同时包含；<code>*</code> 与 <code>?</code> 为通配符；<code>re:</code> 开头为正则。<br>
双击结果行 = 打开文件；「目录」= 打开所在文件夹；「复制」= 复制完整路径。新建文件后点「重建索引」或开启自动刷新。
</div>
<div class="foot">
  <span class="hint" id="meta"></span>
  <button id="quit">退出程序</button>
</div>
<script>
var timer = null, polling = null;
function esc(s) { return String(s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
function search() {
  var q = document.getElementById('q').value;
  var under = document.getElementById('under').value;
  var sort = document.getElementById('sort').value;
  var url = '/api/search?q=' + encodeURIComponent(q) + '&under=' + encodeURIComponent(under) +
            '&sort=' + encodeURIComponent(sort) + '&limit=500';
  fetch(url).then(function(r){ return r.json(); }).then(function(d){
    document.getElementById('stat').textContent = q
      ? ('命中 ' + d.total + ' 条，显示前 ' + d.items.length + ' 条 · 索引共 ' + d.indexed + ' 条')
      : ('索引共 ' + d.indexed + ' 条 · 输入关键词开始搜索');
    var h = '';
    d.items.forEach(function(it){
      var e = encodeURIComponent(it.path);
      h += '<tr ondblclick="openIt(\\'' + e + '\\',0)">' +
        '<td class="name">' + esc(it.name) + '</td>' +
        '<td class="path">' + esc(it.path) + '</td>' +
        '<td>' + esc(it.size) + '</td><td>' + esc(it.mtime) + '</td><td>' +
        '<a onclick="openIt(\\'' + e + '\\',0)">打开</a> · ' +
        '<a onclick="openIt(\\'' + e + '\\',1)">目录</a> · ' +
        '<a onclick="copyIt(\\'' + e + '\\')">复制</a></td></tr>';
    });
    document.getElementById('rows').innerHTML = h;
  }).catch(function(e){ document.getElementById('stat').textContent = '查询失败: ' + e; });
}
function openIt(p, folder) {
  fetch('/api/open?path=' + p + '&folder=' + folder).then(function(r){ return r.json(); }).then(function(d){
    if (!d.ok) { document.getElementById('stat').textContent = d.msg || '打开失败'; }
  });
}
function copyIt(p) {
  var s = decodeURIComponent(p);
  if (navigator.clipboard) { navigator.clipboard.writeText(s); }
  else { var t=document.createElement('textarea'); t.value=s; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); }
  document.getElementById('stat').textContent = '已复制路径：' + s;
}
function refreshMeta() {
  fetch('/api/stats').then(function(r){ return r.json(); }).then(function(d){
    window.__roots = d.roots || [];
    document.getElementById('meta').textContent = '索引目录：' + window.__roots.join('、') +
      (d.built ? ' · 建库时间 ' + d.built : '') + (d.auto_refresh ? ' · 自动刷新每 ' + d.auto_refresh + ' 分钟' : '');
    if (d.reindexing) { document.getElementById('stat').textContent = d.msg || '正在重建索引 ...'; }
  });
}
function pollReindex() {
  clearInterval(polling);
  polling = setInterval(function(){
    fetch('/api/reindex_status').then(function(r){ return r.json(); }).then(function(d){
      if (!d.running) { clearInterval(polling); document.getElementById('stat').textContent = d.msg || '完成'; search(); refreshMeta(); }
      else { document.getElementById('stat').textContent = d.msg || '正在重建索引 ...'; }
    });
  }, 900);
}
document.getElementById('q').addEventListener('input', function(){ clearTimeout(timer); timer = setTimeout(search, 110); });
document.getElementById('under').addEventListener('input', function(){ clearTimeout(timer); timer = setTimeout(search, 180); });
document.getElementById('sort').addEventListener('change', search);
document.getElementById('rebuild').addEventListener('click', function(){
  document.getElementById('stat').textContent = '已提交重建任务，索引较大时请稍候 ...';
  fetch('/api/reindex').then(function(){ pollReindex(); });
});
document.getElementById('setroots').addEventListener('click', function(){
  var cur = (window.__roots || []).join('  ');
  var v = window.prompt('要索引的目录，多个用空格或换行分隔。资料放在数据盘时把 /data 之类路径加进来。', cur);
  if (v === null) return;
  fetch('/api/set_roots', {method:'POST', headers:{'Content-Type':'application/json'},
                           body: JSON.stringify({paths: v})})
    .then(function(r){ return r.json(); }).then(function(d){
      if (!d.ok) { window.alert(d.msg || '设置失败'); return; }
      document.getElementById('stat').textContent = '目录已保存，正在重建索引 ...';
      pollReindex();
    });
});
document.getElementById('quit').addEventListener('click', function(){
  if (!confirm('退出 FastFind？之后需要重新从开始菜单启动。')) return;
  fetch('/api/quit').then(function(){ document.body.innerHTML = '<h1>FastFind 已退出</h1><p>可以关闭此标签页。</p>'; });
});
refreshMeta(); search();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "FastFindLite/1.0"

    def log_message(self, fmt, *args):
        return

    def _send(self, code, ctype, body):
        if not isinstance(body, bytes):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj):
        self._send(200, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", HTML)
        elif u.path == "/api/stats":
            with _STATE_LOCK:
                built, msg, running = _STATE["built"], _STATE["msg"], _STATE["running"]
            with _CACHE_LOCK:
                indexed = len(_CACHE)
            self._json({"indexed": indexed, "roots": _ROOTS_CACHE, "built": built,
                         "reindexing": running, "msg": msg,
                         "auto_refresh": getattr(self.server, "refresh_minutes", 0)})
        elif u.path == "/api/search":
            q = qs.get("q", [""])[0]
            under = qs.get("under", [""])[0]
            sort = qs.get("sort", ["name"])[0]
            if sort not in ("name", "mtime", "size"):
                sort = "name"
            try:
                limit = int(qs.get("limit", ["500"])[0])
            except ValueError:
                limit = 500
            items, total = do_search(q, limit=limit, under=under or None, sort=sort)
            out = []
            for name, path, size, mtime, isdir, _lname in items:
                out.append({
                    "name": name,
                    "path": path,
                    "size": "-" if isdir else human_size(size),
                    "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime)),
                })
            with _CACHE_LOCK:
                indexed = len(_CACHE)
            self._json({"total": total, "indexed": indexed, "items": out})
        elif u.path == "/api/open":
            path = qs.get("path", [""])[0]
            folder = qs.get("folder", ["0"])[0] == "1"
            with _CACHE_LOCK:
                known = any(r[1] == path for r in _CACHE)
            if not known:
                self._json({"ok": False, "msg": "路径不在索引中，已拒绝"})
                return
            if folder:
                path = os.path.dirname(path) or path
            if not os.path.exists(path):
                self._json({"ok": False, "msg": "路径已不存在，请重建索引"})
                return
            try:
                subprocess.Popen(["xdg-open", path],
                                  stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
                self._json({"ok": True})
            except OSError as exc:
                self._json({"ok": False, "msg": "调用 xdg-open 失败: %s" % exc})
        elif u.path == "/api/reindex":
            start_reindex(_ROOTS_CACHE)
            self._json({"ok": True, "started": True})
        elif u.path == "/api/reindex_status":
            with _STATE_LOCK:
                self._json({"running": _STATE["running"], "msg": _STATE["msg"],
                            "built": _STATE["built"], "indexed": len(_CACHE)})
        elif u.path == "/api/quit":
            self._json({"ok": True})
            if _SERVER is not None:
                threading.Thread(target=_SERVER.shutdown, daemon=True).start()
        else:
            self._send(404, "text/plain; charset=utf-8", "not found")

    def do_POST(self):
        """图形化设置索引目录：POST /api/set_roots  {"paths": "/home /data"}"""
        global _ROOTS_CACHE
        u = urlparse(self.path)
        if u.path != "/api/set_roots":
            self._send(404, "text/plain; charset=utf-8", "not found")
            return
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            data = json.loads(raw.decode("utf-8", "replace"))
            paths = data.get("paths", "")
        except (ValueError, OSError):
            self._json({"ok": False, "msg": "请求格式错误"})
            return
        if isinstance(paths, list):
            parts = [str(p).strip() for p in paths if str(p).strip()]
        else:
            parts = [p.strip() for p in re.split(r"[\s,;]+", str(paths)) if p.strip()]
        if not parts:
            self._json({"ok": False, "msg": "请至少填写一个目录"})
            return
        missing = [p for p in parts if not os.path.isdir(os.path.expanduser(p))]
        if missing:
            self._json({"ok": False, "msg": "目录不存在：" + "、".join(missing)})
            return
        roots = save_roots(parts)
        _ROOTS_CACHE = roots
        start_reindex(roots)
        self._json({"ok": True, "roots": roots, "msg": "已保存并正在重建索引"})


def auto_refresh_loop(roots, minutes):
    while True:
        time.sleep(minutes * 60)
        try:
            reindex_worker(roots)
        except Exception:
            pass


def cmd_serve(args):
    global _ROOTS_CACHE, _SERVER
    roots = args.root if args.root else load_roots()
    _ROOTS_CACHE = save_roots(roots)
    start = time.time()
    if args.rebuild or not os.path.isfile(DB_PATH):
        print("首次使用，正在建立文件名索引（只扫目录、不读文件内容，不联网）...")
        build_index(_ROOTS_CACHE)
        print("建库耗时 %.1f 秒" % (time.time() - start))
    else:
        with _STATE_LOCK:
            _STATE["built"] = "上次运行建立（本次未重建，可在界面点「重建索引」）"
    n = load_index()
    print("索引载入 %d 条；索引目录：%s" % (n, ", ".join(_ROOTS_CACHE)))

    server = None
    last_err = None
    for port in range(args.port, args.port + 12):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError as exc:
            last_err = exc
    if server is None:
        print("端口 %d~%d 都被占用，无法启动：%s" % (args.port, args.port + 11, last_err))
        return 1
    server.daemon_threads = True
    server.refresh_minutes = args.refresh
    _SERVER = server
    # 记录真实端口，供 start.sh 在端口顺延时也能打开正确的独立窗口
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(PORT_PATH, "w", encoding="utf-8") as fh:
            fh.write(str(server.server_address[1]))
    except OSError:
        pass
    url = "http://127.0.0.1:%d/" % server.server_address[1]
    print("已启动：%s" % url)
    print("按 Ctrl+C 退出；也可在网页右下角点「退出程序」。")
    if args.refresh > 0:
        threading.Thread(target=auto_refresh_loop,
                         args=(list(_ROOTS_CACHE), args.refresh), daemon=True).start()
        print("已开启自动刷新：每 %d 分钟重建一次索引。" % args.refresh)
    if not args.no_browser:
        try:
            import webbrowser
            webbrowser.open(url)
        except Exception:
            pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出。")
    finally:
        server.server_close()
    return 0


def main():
    ap = argparse.ArgumentParser(description="FastFind Lite - 离线零依赖文件名搜索")
    sub = ap.add_subparsers(dest="cmd")

    p_idx = sub.add_parser("index", help="建立/重建索引")
    p_idx.add_argument("--root", action="append", default=[], help="要索引的目录，可重复指定，如 --root /home --root /data")

    p_search = sub.add_parser("search", help="命令行搜索")
    p_search.add_argument("query", help="关键词")
    p_search.add_argument("--root", action="append", default=[], help="重建索引时使用的目录")
    p_search.add_argument("--under", default="", help="只在某个子目录下搜索")
    p_search.add_argument("--limit", type=int, default=100)
    p_search.add_argument("--sort", choices=["name", "mtime", "size"], default="name")
    p_search.add_argument("--rebuild", action="store_true", help="先重建索引再搜索")

    p_serve = sub.add_parser("serve", help="启动浏览器界面")
    p_serve.add_argument("--root", action="append", default=[], help="要索引的目录，可重复指定")
    p_serve.add_argument("--port", type=int, default=8765, help="起始端口，占用时自动顺延")
    p_serve.add_argument("--rebuild", action="store_true", help="强制重建索引")
    p_serve.add_argument("--refresh", type=int, default=0, metavar="MIN",
                         help="每 MIN 分钟自动重建索引（0=关闭，建议 10~30）")
    p_serve.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")

    args = ap.parse_args()
    if args.cmd is None:
        args = p_serve.parse_args(["serve"])

    if args.cmd == "index":
        roots = save_roots(args.root if args.root else load_roots())
        print("索引目录：%s" % ", ".join(roots))
        build_index(roots)
    elif args.cmd == "search":
        if args.root:
            save_roots(args.root)
        if args.rebuild or not os.path.isfile(DB_PATH):
            build_index(load_roots())
        load_index()
        items, total = do_search(args.query, limit=args.limit, under=args.under or None, sort=args.sort)
        for name, path, size, mtime, isdir, _l in items:
            print("%s\t%s" % (human_size(size) if not isdir else "<DIR>", path))
        print("-- 命中 %d 条，显示 %d 条 --" % (total, len(items)))
    else:
        sys.exit(cmd_serve(args))


if __name__ == "__main__":
    main()
