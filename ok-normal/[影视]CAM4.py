# 作者: Passwd Word
#!/usr/bin/env python3
"""
CAM4 (www.cam4.com) 抓源服务 (仅标准库)

逆向结论 (2026-10-23 实测全链路通):
  列表 (匿名, 无需登录/Cookie):
    GET https://www.cam4.com/directoryCams?directoryJson=true&online=true
        &url=true&gender=female&page=N
    -> {"totalCount": ~947 (female), "users": [60 条/页, 页数固定 60]}
       字段: username / snapshotImageLink(封面) / viewers / countryCode /
             resolution("720:1280" 宽:高, 判 HD) / showType(NORMAL|
             PRIVATE_SHOW) / broadcastType / statusMessage / hlsPreviewUrl
    gender 必须小写 female/male; country=fr|us 小写国家码可组合过滤;
    offset/limit/sort 等参数无效, 已实测.
  取流:
    不用拼、不用二次接口: 列表条目的 hlsPreviewUrl 就是完整 HLS master:
      https://cam4-hls.xcdnpro.com/<srv>/cam4-origin-live/
        <username>-<srv>-<会话UUID>_aac/playlist.m3u8
    master 单 variant -> 相对 chunklist.m3u8 -> media_<seq>.ts 真 MPEG-TS.
    UUID 是广播会话 ID, 整场不变, 主播重开播才换; /live 播放时实时查列表
    刷新 (缓存 120 秒, miss 时逐页扫到找到为止).
  限制实测 (决定直连/代理的关键):
    master / chunklist / .ts 全部无签名、无 token、无过期参数;
    无 Referer / 无 Cookie / 无 Origin / 无 UA / 假 UA / 假 Referer
    拉分片均 200 且 sha256 与基线一致 -> 不绑 IP、不验来源.
    *** 唯一例外: .ts 带任意 Cookie 头一律 404 (m3u8 不敏感) ***
    浏览器直连天然安全 (cam4.com 的 cookie 按域隔离, 不会发给
    xcdnpro.com); 只有自建代理预取时才需注意不带 Cookie.
    => 本服务默认直连: /live 直接 302 到 hlsPreviewUrl, 分片播放器
       直拉 CDN, 不走 /p/ 代理, 省服务器流量.
       保留 ?proxy=1 / --proxy-mode 兜底: 服务端拉清单改写 /p/,
       代理请求只带 UA, 绝不带 Cookie/Referer.

订阅地址 (默认端口 19922):
  http://<IP>:19922/all.m3u          默认 female 前 5 页 = 300 条
                                     (?pages=N 页数; ?gender=female|male|all;
                                      ?country=fr 只出某国)
  http://<IP>:19922/live/<username>.m3u8   播放时实时解析, 默认 302 直连
                                     (?proxy=1 走本机 /p/ 代理模式)
  http://<IP>:19922/status           诊断
用法:
  python3 cam4.py                    服务模式 (APTV 直接跑)
  python3 cam4.py --list             打印第一页列表调试
  python3 cam4.py --print-url <username>  打印某主播的 master 直链
  python3 cam4.py --out cam4.m3u     一次性写出订阅文件
"""
import argparse, json, os, re, signal, sys, threading, time
import urllib.request, urllib.error, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ---------------- 用户配置 (可改这里, 或用参数/环境变量覆盖) ----------------
PORT           = 19922
DEFAULT_SERVE  = True
DIRECT         = True   # 实测 m3u8/ts 不受限制 -> 默认直连; False=走 /p/ 代理
PROXY          = ""     # 上游代理 例 http://127.0.0.1:7890; 空=跟随环境变量
GENDER         = "female"
PAGES          = 5      # /all.m3u 默认页数 (60 条/页)
LIST_CACHE_SEC = 300    # 列表缓存秒数
ROOM_CACHE_SEC = 120    # username -> hlsPreviewUrl 缓存秒数
# ---------------------------------------------------------------------------

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
API = "https://www.cam4.com/directoryCams"

COUNTRY_CN = {
    "fr": "法国", "us": "美国", "co": "哥伦比亚", "ro": "罗马尼亚",
    "ua": "乌克兰", "ru": "俄罗斯", "de": "德国", "gb": "英国",
    "es": "西班牙", "it": "意大利", "br": "巴西", "mx": "墨西哥",
    "ar": "阿根廷", "ph": "菲律宾", "in": "印度", "ca": "加拿大",
    "au": "澳大利亚", "nl": "荷兰", "pl": "波兰", "ve": "委内瑞拉",
    "pe": "秘鲁", "cl": "智利", "ec": "厄瓜多尔", "pt": "葡萄牙",
    "se": "瑞典", "gr": "希腊", "hu": "匈牙利", "cz": "捷克",
}

_cfg = {"proxy": PROXY, "direct": DIRECT}

# ---------------- 通用 HTTP ----------------
# 铁律: 请求 cam4 / xcdnpro 绝不带 Cookie (.ts 带 Cookie 直接 404),
# 也不带 Referer (实测不需要). 只带普通 UA.
def _build_opener():
    proxy = _cfg.get("proxy") or ""
    if proxy:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({"http": proxy, "https": proxy}))
    return urllib.request.build_opener()  # 默认读环境变量代理, 无 CookieJar

_opener = _build_opener()

def http_get(url, timeout=15, range_hdr=None):
    h = {"User-Agent": UA}
    if range_hdr:
        h["Range"] = range_hdr
    req = urllib.request.Request(url, headers=h)
    with _opener.open(req, timeout=timeout) as r:
        return r.status, r.read(), dict(r.headers)

def http_get_json(url, timeout=20):
    _, body, _ = http_get(url, timeout=timeout)
    return json.loads(body.decode("utf-8", errors="ignore"))

# ---------------- 列表 ----------------
_cache_lock = threading.Lock()
_list_cache = {}   # (gender, country, page) -> (ts, [room,...], total)
_room_cache = {}   # username.lower() -> (ts, hls_url)
_m3u_cache = {}    # key -> (ts, text)

def fetch_page(gender="female", country="", page=1):
    key = (gender, country, page)
    with _cache_lock:
        hit = _list_cache.get(key)
        if hit and time.time() - hit[0] < LIST_CACHE_SEC:
            return hit[1], hit[2]
    q = {"directoryJson": "true", "online": "true", "url": "true", "page": page}
    if gender and gender != "all":
        q["gender"] = gender
    if country:
        q["country"] = country.lower()
    url = API + "?" + urllib.parse.urlencode(q)
    j = http_get_json(url)
    total = int(j.get("totalCount") or 0)
    rooms = []
    for it in j.get("users") or []:
        uname = str(it.get("username") or "").strip()
        hls = str(it.get("hlsPreviewUrl") or "").strip()
        if not uname or not hls:
            continue
        res = str(it.get("resolution") or "")
        hd = False
        m = re.match(r"(\d+):(\d+)", res)
        if m and max(int(m.group(1)), int(m.group(2))) >= 720:
            hd = True
        room = {
            "username": uname, "hls": hls,
            "cover": str(it.get("snapshotImageLink") or ""),
            "viewers": it.get("viewers") or 0,
            "country": str(it.get("countryCode") or "").lower(),
            "resolution": res, "hd": hd,
            "show_type": str(it.get("showType") or ""),
            "topic": str(it.get("statusMessage") or "").strip(),
        }
        rooms.append(room)
        with _cache_lock:
            _room_cache[uname.lower()] = (time.time(), hls)
    with _cache_lock:
        _list_cache[key] = (time.time(), rooms, total)
    return rooms, total

def resolve_hls(username, max_pages=10):
    """username -> 最新 hlsPreviewUrl. 缓存新鲜直接用; 否则逐页扫列表找."""
    key = username.lower()
    with _cache_lock:
        hit = _room_cache.get(key)
        if hit and time.time() - hit[0] < ROOM_CACHE_SEC:
            return hit[1]
    for gender in (GENDER, "all"):
        for page in range(1, max_pages + 1):
            try:
                rooms, total = fetch_page(gender=gender, page=page)
            except Exception as e:
                print(f"[resolve] page {page} fail: {e!r}", flush=True)
                break
            for r in rooms:
                if r["username"].lower() == key:
                    return r["hls"]
            if page * 60 >= total:
                break
    with _cache_lock:
        hit = _room_cache.get(key)
        if hit:
            return hit[1]  # 实在找不到新的, 用旧缓存兜底 (同场广播内有效)
    raise RuntimeError(f"room not found or offline: {username}")

# ---------------- m3u 构建 ----------------
def _clean(s, limit=90):
    return re.sub(r"[\r\n,]+", " ", s or "").strip()[:limit]

def _extinf(room, group, base_url, proxy_mode=False):
    uname = room["username"]
    name = uname
    if room["hd"]:
        name += " [HD]"
    if room["show_type"] == "PRIVATE_SHOW":
        name = "[私秀] " + name
    logo = room["cover"].replace('"', "")
    live = f'{base_url}/live/{urllib.parse.quote(uname)}.m3u8'
    if proxy_mode:
        live += "?proxy=1"
    return (f'#EXTINF:-1 tvg-id="{uname}" tvg-logo="{logo}" '
            f'group-title="{group}",{_clean(name)}\n{live}')

def _group_of(room):
    cc = room["country"]
    return COUNTRY_CN.get(cc, cc.upper() if cc else "全球")

def build_all_m3u(base_url, pages=PAGES, gender=GENDER, country="",
                  proxy_mode=False):
    ck = f"all:{pages}:{gender}:{country}:{proxy_mode}"
    with _cache_lock:
        hit = _m3u_cache.get(ck)
        if hit and time.time() - hit[0] < LIST_CACHE_SEC:
            return hit[1]
    lines = ["#EXTM3U"]
    seen = set()
    for page in range(1, pages + 1):
        try:
            rooms, total = fetch_page(gender=gender, country=country, page=page)
        except Exception as e:
            print(f"[all] page {page} fail: {e!r}", flush=True)
            break
        for r in rooms:
            if r["username"].lower() in seen:
                continue
            seen.add(r["username"].lower())
            group = _group_of(r) if not country else _group_of(r)
            lines.append(_extinf(r, group, base_url, proxy_mode))
        if page * 60 >= total:
            break
    text = "\n".join(lines) + "\n"
    with _cache_lock:
        _m3u_cache[ck] = (time.time(), text)
    print(f"[all] built entries={len(seen)} gender={gender} pages<={pages}",
          flush=True)
    return text

# ---------------- 代理模式 (兜底, 默认不用) ----------------
def _rewrite_playlist(text, upstream_url, base_url):
    out = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("#"):
            # URI="..." 属性 (密钥/初始化段) 也改写
            def _sub(m):
                abs_u = urllib.parse.urljoin(upstream_url, m.group(2))
                return (f'{m.group(1)}"{base_url}/p/?u='
                        f'{urllib.parse.quote(abs_u, safe="")}"')
            out.append(re.sub(r'(URI=)"([^"]+)"', _sub, s))
        else:
            abs_u = urllib.parse.urljoin(upstream_url, s)
            out.append(f"{base_url}/p/?u={urllib.parse.quote(abs_u, safe='')}")
    return "\n".join(out) + "\n"

def fetch_playlist_proxy(url, base_url, depth=0):
    _, body, _ = http_get(url, timeout=15)
    text = body.decode("utf-8", errors="ignore")
    if "#EXTM3U" not in text:
        raise ValueError("bad playlist")
    return _rewrite_playlist(text, url, base_url)

def status_dict():
    with _cache_lock:
        st = {"service": "cam4", "port": PORT,
              "mode": "direct" if _cfg["direct"] else "proxy",
              "rooms_cached": len(_room_cache),
              "list_pages_cached": len(_list_cache),
              "proxy": _cfg.get("proxy") or "(env/direct)",
              "note": "m3u8/ts 实测不受限制 (无签名/不绑IP); .ts 切勿带 Cookie"}
    try:
        _, total = fetch_page(gender=GENDER, page=1)
        st["female_total_online"] = total
    except Exception as e:
        st["list_error"] = repr(e)[:150]
    return st

# ---------------- HTTP 服务 ----------------
class Handler(BaseHTTPRequestHandler):
    server_version = "Cam4Scraper/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def _base(self):
        host = self.headers.get("Host") or f"127.0.0.1:{PORT}"
        return f"http://{host}"

    def _send(self, code, body, ctype, extra=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def _redirect(self, url):
        self.send_response(302)
        self.send_header("Location", url)
        self.send_header("Content-Length", "0")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()

    def _send_range(self, data, ctype):
        rng = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if m and (m.group(1) or m.group(2)):
            start = int(m.group(1)) if m.group(1) else 0
            end = int(m.group(2)) if m.group(2) else len(data) - 1
            end = min(end, len(data) - 1)
            if start > end:
                self._send(416, b"", ctype)
                return
            chunk = data[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(chunk)))
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            if self.command != "HEAD":
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            return
        self._send(200, data, ctype, {"Accept-Ranges": "bytes"})

    def do_HEAD(self):
        self._route()

    def do_GET(self):
        self._route()

    def do_POST(self):
        self._send(405, "method not allowed", "text/plain; charset=utf-8")

    def _route(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        base = self._base()
        try:
            if path in ("/", "/index.html"):
                self._send(200, _index_html(), "text/html; charset=utf-8")
            elif path == "/all.m3u":
                pages = int(qs.get("pages", [PAGES])[0])
                gender = qs.get("gender", [GENDER])[0]
                country = qs.get("country", [""])[0]
                proxy_mode = qs.get("proxy", ["0"])[0] == "1" or not _cfg["direct"]
                text = build_all_m3u(base, pages=pages, gender=gender,
                                     country=country, proxy_mode=proxy_mode)
                self._send(200, text, "application/x-mpegURL; charset=utf-8")
            elif re.fullmatch(r"/live/[^/]+\.m3u8", path):
                uname = urllib.parse.unquote(path[len("/live/"):-len(".m3u8")])
                hls = resolve_hls(uname)
                use_proxy = qs.get("proxy", ["0"])[0] == "1" or not _cfg["direct"]
                if use_proxy:
                    text = fetch_playlist_proxy(hls, base)
                    print(f"[live] {uname} via proxy", flush=True)
                    self._send(200, text, "application/x-mpegURL; charset=utf-8",
                               {"Cache-Control": "no-cache"})
                else:
                    print(f"[live] {uname} 302 direct", flush=True)
                    if self.command == "HEAD":
                        self._send(200, "", "application/x-mpegURL")
                    else:
                        self._redirect(hls)
            elif path == "/p/":
                u = qs.get("u", [""])[0]
                if not u:
                    self._send(400, "missing u", "text/plain")
                    return
                if ".m3u8" in urllib.parse.urlparse(u).path:
                    text = fetch_playlist_proxy(u, base)
                    self._send(200, text, "application/x-mpegURL; charset=utf-8",
                               {"Cache-Control": "no-cache"})
                else:
                    # 分片: 只带 UA, 绝不带 Cookie (带了上游 404)
                    _, body, _ = http_get(u, timeout=20)
                    self._send_range(body, "video/MP2T")
            elif path == "/status":
                self._send(200, json.dumps(status_dict(), ensure_ascii=False,
                                           indent=1),
                           "application/json; charset=utf-8")
            elif path == "/health":
                self._send(200, "ok", "text/plain")
            else:
                self._send(404, "not found", "text/plain; charset=utf-8")
        except Exception as e:
            print(f"[err] {path}: {e!r}", flush=True)
            try:
                self._send(502, f"upstream error: {e}",
                           "text/plain; charset=utf-8")
            except Exception:
                pass

def _index_html():
    return f"""<!doctype html><html lang="zh"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>CAM4 抓源服务</title>
<style>body{{font-family:system-ui;margin:16px;line-height:1.6}}a{{color:#06c}}</style>
</head><body><h2>CAM4 抓源服务</h2>
<p>订阅: <a href="/all.m3u">/all.m3u</a> (默认 female 前 {PAGES} 页;
?pages=N / ?gender=male / ?country=fr 可调) · 状态: <a href="/status">/status</a></p>
<p>单播: /live/&lt;username&gt;.m3u8 默认 302 直连上游 (实测 m3u8/ts 不受限制);
?proxy=1 走本机代理兜底。</p>
</body></html>"""

def main():
    ap = argparse.ArgumentParser(description="CAM4 抓源服务")
    ap.add_argument("--port", type=int,
                    default=int(os.environ.get("PORT") or os.environ.get("SERVER_PORT")
                                or os.environ.get("HTTP_PORT") or PORT))
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--proxy", default=os.environ.get("CAM4_PROXY", PROXY))
    ap.add_argument("--proxy-mode", action="store_true",
                    help="默认走 /p/ 代理 (默认直连, 实测不受限制)")
    ap.add_argument("--pages", type=int, default=PAGES)
    ap.add_argument("--gender", default=GENDER)
    ap.add_argument("--out", default="")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--print-url", default="")
    ap.add_argument("--no-serve", action="store_true")
    a = ap.parse_args()
    _cfg["proxy"] = a.proxy
    if a.proxy_mode:
        _cfg["direct"] = False
    global _opener
    _opener = _build_opener()

    if a.list:
        rooms, total = fetch_page(gender=a.gender, page=1)
        for r in rooms:
            print(f'{r["username"]:>22}  {r["viewers"]:>5}  '
                  f'{r["country"]:>2}  {r["resolution"]:>9}  {r["show_type"]}')
        print(f"本页 {len(rooms)} 条, {a.gender} 总在线 {total}")
        return
    if a.print_url:
        print(resolve_hls(a.print_url))
        return
    if a.out:
        text = build_all_m3u(f"http://127.0.0.1:{a.port}", pages=a.pages,
                             gender=a.gender)
        open(a.out, "w", encoding="utf-8").write(text)
        print(f"已写出 {a.out} ({text.count('#EXTINF')} 条)")
        return
    if a.no_serve or not DEFAULT_SERVE:
        print("DEFAULT_SERVE off; use --out/--list/--print-url")
        return

    httpd = ThreadingHTTPServer((a.bind, a.port), Handler)

    def _shutdown(signum, frame):
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    try:
        signal.signal(signal.SIGINT, _shutdown)
        signal.signal(signal.SIGTERM, _shutdown)
    except Exception:
        pass  # APTV worker 线程下 signal 注册会抛错, 跳过不影响服务
    print(f"[cam4] http://{a.bind}:{a.port}/all.m3u | /live/<username>.m3u8 "
          f"| /status | mode={'direct' if _cfg['direct'] else 'proxy'}",
          flush=True)
    try:
        httpd.serve_forever()
    finally:
        httpd.server_close()
        print("[cam4] stopped", flush=True)

if __name__ == "__main__":
    main()
