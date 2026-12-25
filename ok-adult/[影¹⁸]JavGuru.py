# coding=utf-8
# !/usr/bin/python
# JavGuru TVBox Python Spider  v6  免 VPN + 解析线路
# 播放策略：auto(默认，直链优先→AI 解析兜底) / ai(强制解析) / off(只走直链)
import sys
import os
import re
import json
import time
import base64
import threading
from urllib.parse import quote, urlparse, parse_qs, urlencode, urljoin

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import requests
except Exception:
    requests = None

from base.spider import Spider as BaseSpider

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

HOST = "https://jav.guru"

ROUTES_HTML = [
    "{url}",
    "https://api.allorigins.win/raw?url={q}",
    "https://api.codetabs.com/v1/proxy?quest={q}",
    "https://corsproxy.io/?url={q}",
    "https://cors.eu.org/{url}",
    "https://test.cors.workers.dev/?{url}",
]

ROUTES_IMG = [
    "{url}",
    "https://wsrv.nl/?url={q}&output=jpg",
    "https://api.allorigins.win/raw?url={q}",
    "https://api.codetabs.com/v1/proxy?quest={q}",
]

ROUTES_VIDEO = [
    "{url}",
    "https://api.allorigins.win/raw?url={q}",
    "https://api.codetabs.com/v1/proxy?quest={q}",
]

# AI 解析接口（末尾必须带 ?url= ，目标会被 URL 编码后拼接）
PARSE_APIS = [
    "https://jx.xmflv.com/?url=",
    "https://jx.playerjy.com/?url=",
    "https://jx.jsonplayer.com/player/?url=",
    "https://jx.yparse.com/index.php?url=",
    "https://jx.aidouer.net/?url=",
    "https://okjx.cc/?url=",
]

GATE = {
    "xd": ("SB", "https://javclan.com/e/%s"),
    "td": ("VO", "https://javlesbians.com/e/%s"),
    "hd": ("DD", "https://vide0.net/e/%s"),
    "od": ("JK", "https://maxstream.org/embed-%s.html"),
    "ed": ("LU", "https://streamhihi.com/e/%s"),
    "rd": ("EA", "https://javplaya.com/embed/%s"),
}

DOMAINS = {
    "SB": ["javclan.com", "sbembed.com", "sbplay.org"],
    "DD": ["vide0.net", "playmogo.com", "dood.to", "d000d.com", "ds2play.com"],
    "JK": ["maxstream.org", "maxstream.live"],
    "LU": ["streamhihi.com", "luluvdo.com", "lulustream.com"],
    "EA": ["javplaya.com"],
    "VO": ["javlesbians.com", "voe.sx"],
}

CLASSES = [
    {"type_id": "cat:jav", "type_name": "JAV"},
    {"type_id": "cat:decensored", "type_name": "无码破解"},
    {"type_id": "cat:english-subbed", "type_name": "字幕"},
    {"type_id": "cat:amateur", "type_name": "素人"},
    {"type_id": "cat:4k", "type_name": "4K"},
    {"type_id": "idx:actress", "type_name": "女优索引"},
    {"type_id": "idx:studio", "type_name": "厂牌索引"},
    {"type_id": "idx:series", "type_name": "系列索引"},
    {"type_id": "tag:big-tits", "type_name": "巨乳"},
    {"type_id": "tag:creampie", "type_name": "中出"},
    {"type_id": "tag:anal", "type_name": "肛交"},
    {"type_id": "tag:married", "type_name": "人妻"},
    {"type_id": "tag/solowork", "type_name": "单体"},
    {"type_id": "tag/pov", "type_name": "主观"},
    {"type_id": "hot", "type_name": "热榜"},
]

SORTS = [
    {"n": "最新", "v": "orderby=date&order=DESC"},
    {"n": "本月热门", "v": "orderby=views-monthly&order=DESC"},
    {"n": "总播放", "v": "orderby=views&order=DESC"},
    {"n": "点赞", "v": "orderby=likes&order=DESC"},
    {"n": "评论", "v": "orderby=comment_count&order=DESC"},
    {"n": "发行日", "v": "orderby=rdate&order=DESC"},
]

GENRES = [
    {"n": "全部", "v": ""},
    {"n": "JAV", "v": "jav"},
    {"n": "素人", "v": "amateur"},
    {"n": "FC2", "v": "fc2"},
    {"n": "字幕", "v": "english-subbed"},
    {"n": "4K", "v": "4k"},
    {"n": "破解", "v": "decensored"},
]

CASTS = [
    {"n": "全部", "v": ""},
    {"n": "单人", "v": "single"},
    {"n": "多人", "v": "multi"},
]

IDX_MAP = {
    "idx:actress": ("/jav-actress-list/", "actress", "A"),
    "idx:studio": ("/jav-studio-list/", "studio", "S"),
    "idx:series": ("/jav-series/", "series", "S"),
}

try:
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
except Exception:
    BaseHTTPRequestHandler = object
    ThreadingHTTPServer = object


def b64e(s):
    return base64.urlsafe_b64encode(s.encode("utf-8")).decode().rstrip("=")


def b64d(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "ignore")


class ProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    request_queue_size = 64

    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.serve(head=True)

    def do_GET(self):
        self.serve(head=False)

    def serve(self, head=False):
        sp = self.server.spider
        q = parse_qs(urlparse(self.path).query)
        if "u" not in q:
            self.send_error(400)
            return
        target = b64d(q["u"][0])
        referer = b64d(q["r"][0]) if "r" in q else HOST + "/"
        kind = q["k"][0] if "k" in q else "video"

        cached = sp.img_cache.get(target)
        if cached:
            self.emit(200, cached[0], cached[1], head)
            return

        try:
            r = sp.fetch(target, kind=kind, referer=referer, stream=True)
        except Exception:
            self.send_error(502)
            return

        if r.status_code >= 400:
            self.send_error(r.status_code)
            return

        ctype = (r.headers.get("Content-Type") or "").lower()
        is_hls = "mpegurl" in ctype or target.split("?")[0].endswith(".m3u8")

        if is_hls:
            text = r.content.decode("utf-8", "ignore")
            body = self.rewrite_playlist(text, target, referer).encode("utf-8")
            self.emit(200, "application/vnd.apple.mpegurl", body, head)
            return

        body = r.content
        ct = r.headers.get("Content-Type") or "application/octet-stream"

        if ct.startswith("image/") and r.status_code == 200 and len(body) < 900000:
            if len(sp.img_cache) > 300:
                sp.img_cache.clear()
            sp.img_cache[target] = (ct, body)

        self.send_response(r.status_code)
        self.send_header("Content-Type", ct)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        if ct.startswith("image/"):
            self.send_header("Cache-Control", "public, max-age=86400")
        cr = r.headers.get("Content-Range")
        if cr:
            self.send_header("Content-Range", cr)
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def emit(self, code, ctype, body, head=False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def wrap(self, url, referer, kind="video"):
        return "/p?u=%s&r=%s&k=%s" % (b64e(url), b64e(referer), kind)

    def rewrite_playlist(self, text, base, referer):
        out = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                out.append(line)
                continue
            if s.startswith("#"):
                out.append(re.sub(
                    r'(URI)="([^"]+)"',
                    lambda m: '%s="%s"' % (m.group(1), self.wrap(urljoin(base, m.group(2)), referer)),
                    line))
                continue
            out.append(self.wrap(urljoin(base, s), referer))
        return "\n".join(out) + "\n"


class Spider(BaseSpider):

    def __init__(self):
        self.s = requests.Session() if requests else None
        self.img_cache = {}
        self.port = 0
        self.server = None
        self.host = HOST
        self.route = 0
        self.fails = 0
        self.calls = 0
        self.parse_mode = "auto"
        self.parse_apis = list(PARSE_APIS)

    def getName(self):
        return "JavGuru"

    def init(self, extend=""):
        try:
            self.extend = json.loads(extend) if extend else {}
        except Exception:
            self.extend = {}
        self.host = (self.extend.get("host") or HOST).rstrip("/")
        self.custom = (self.extend.get("proxy") or "").strip()

        mode = str(self.extend.get("parse") or "auto").lower()
        self.parse_mode = mode if mode in ("auto", "ai", "off") else "auto"

        apis = self.extend.get("parse_api")
        if isinstance(apis, str) and apis.strip():
            self.parse_apis = [a.strip() for a in apis.split(",") if a.strip()]
        elif isinstance(apis, list) and apis:
            self.parse_apis = [str(a).strip() for a in apis if str(a).strip()]

        if self.s:
            self.s.headers.update({
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": HOST + "/",
            })
        self.start_proxy()
        self.probe()

    def start_proxy(self):
        if self.server:
            return self.port
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", 0), ProxyHandler)
            srv.daemon_threads = True
            srv.spider = self
            self.port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.server = srv
        except Exception:
            self.port = 0
        return self.port

    # ---------------- 多通道路由 ----------------
    def routes(self, kind):
        if kind == "img":
            return ROUTES_IMG
        if kind == "html":
            return ROUTES_HTML
        return ROUTES_VIDEO

    def route_url(self, url, kind, i):
        tpl = self.routes(kind)[i]
        if self.custom and i == len(self.routes(kind)) - 1:
            tpl = self.custom
        return tpl.replace("{q}", quote(url, safe="")).replace("{url}", url)

    def fetch(self, url, kind="html", referer=None, stream=False,
              allow_redirect=True, timeout=(6, 25)):
        if not self.s:
            raise RuntimeError("requests missing")

        self.calls += 1
        if self.calls % 10 == 0:
            self.route = 0

        headers = {
            "User-Agent": UA,
            "Referer": referer or HOST + "/",
            "Accept": "image/avif,image/webp,image/*,video/*,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }

        n = len(self.routes(kind))
        last = None
        for k in range(n):
            i = (self.route + k) % n
            try:
                r = self.s.get(self.route_url(url, kind, i), headers=headers,
                               timeout=timeout, stream=stream,
                               allow_redirects=allow_redirect)
                ok = r.status_code < 400
                if ok and not stream:
                    ok = len(r.content) > 0
                if ok:
                    r.encoding = "utf-8"
                    if i != self.route:
                        self.route, self.fails = i, 0
                    return r
                last = r
            except Exception as e:
                last = e
            self.fails += 1
        raise RuntimeError("all routes failed: %s" % last)

    def probe(self):
        try:
            r = self.fetch(self.host + "/")
            return "<html" in r.text.lower()
        except Exception:
            return False

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return ".m3u8" in u or ".mp4" in u or ".flv" in u

    def manualVideoCheck(self):
        return True

    def clean(self, txt):
        if not txt:
            return ""
        txt = re.sub(r"<[^>]+>", "", txt)
        for a, b in (("&amp;", "&"), ("&#8217;", "'"), ("&quot;", '"'),
                     ("&#039;", "'"), ("&lt;", "<"), ("&gt;", ">"), ("&nbsp;", " ")):
            txt = txt.replace(a, b)
        return re.sub(r"\s+", " ", txt).strip()

    def pic(self, url, referer=None):
        if not url:
            return ""
        if url.startswith("http://127.0.0.1"):
            return url
        port = self.start_proxy()
        if not port:
            return url
        return "http://127.0.0.1:%d/p?u=%s&r=%s&k=img" % (
            port, b64e(url), b64e(referer or self.host + "/"))

    def proxy_url(self, url, referer, kind="video"):
        port = self.start_proxy()
        if not port:
            return ""
        return "http://127.0.0.1:%d/p?u=%s&r=%s&k=%s" % (
            port, b64e(url), b64e(referer or HOST + "/"), kind)

    # ---------------- 列表解析 ----------------
    def parse_list(self, html):
        vods, seen = [], set()
        for blk in html.split('class="inside-article"')[1:]:
            m = re.search(
                r'<div class="imgg">\s*<a href="([^"]+)"[^>]*>\s*<img[^>]+src="([^"]+)"',
                blk, re.S)
            if not m:
                continue
            url, pic = m.group(1), m.group(2)
            if url in seen:
                continue
            seen.add(url)
            t = re.search(r'<h2>\s*<a[^>]*title="([^"]*)"', blk, re.S)
            if not t:
                t = re.search(r'<h2>\s*<a[^>]*>(.*?)</a>', blk, re.S)
            name = self.clean(t.group(1)) if t else ""
            if not name:
                ai = re.search(r'<img[^>]+alt="([^"]*)"', blk, re.S)
                name = self.clean(ai.group(1)) if ai else "无标题"
            d = re.search(r'<div class="date">\s*([^<]*)</div>', blk)
            vods.append({
                "vod_id": url,
                "vod_name": name,
                "vod_pic": self.pic(pic, url),
                "vod_remarks": self.clean(d.group(1)) if d else "",
            })
        return vods

    def parse_index(self, html, kind, prefix, referer):
        vods, seen = [], set()
        pat = r'<a href="[^"]*/%s/([^"/]+)/"[^>]*>\s*(?:<img[^>]+src="([^"]+)"[^>]*>\s*)?(?:<[^>]+>\s*)*([^<]{1,80})</a>' % kind
        for m in re.finditer(pat, html, re.S):
            slug, pic, name = m.group(1), m.group(2) or "", self.clean(m.group(3))
            if not name or slug in seen:
                continue
            seen.add(slug)
            vods.append({
                "vod_id": "%s|%s/%s/%s/" % (prefix, self.host, kind, slug),
                "vod_name": name,
                "vod_pic": self.pic(pic, referer),
                "vod_remarks": "",
            })
        return vods

    def build_url(self, base, pg, params):
        url = base
        if pg and int(pg) > 1:
            url = base.rstrip("/") + "/page/%s/" % pg
        q = {k: v for k, v in (params or {}).items() if v}
        if q:
            url += ("&" if "?" in url else "?") + urlencode(q)
        return url

    # ---------------- 首页 / 分类 / 搜索 ----------------
    def homeContent(self, filter):
        self.start_proxy()
        result = {"class": CLASSES, "filters": {}}
        try:
            result["list"] = self.parse_list(self.fetch(self.host + "/").text)
        except Exception:
            result["list"] = []
        if filter:
            f = [
                {"key": "genre", "name": "类型", "value": GENRES},
                {"key": "cast", "name": "人数", "value": CASTS},
                {"key": "sort", "name": "排序", "value": SORTS},
            ]
            for c in CLASSES:
                tid = c["type_id"]
                if tid.startswith("cat:") or tid.startswith("tag"):
                    result["filters"][tid] = f
        return json.dumps(result, ensure_ascii=False)

    def homeVideoContent(self):
        self.start_proxy()
        try:
            return json.dumps({"list": self.parse_list(self.fetch(self.host + "/").text)},
                              ensure_ascii=False)
        except Exception:
            return json.dumps({"list": []}, ensure_ascii=False)

    def categoryContent(self, tid, pg, filter, extend):
        self.start_proxy()
        params = {}
        if isinstance(extend, dict):
            params = {"genre": extend.get("genre", ""),
                      "cast": extend.get("cast", ""),
                      "sort": extend.get("sort", "")}

        if tid in IDX_MAP:
            path, kind, prefix = IDX_MAP[tid]
            url = self.build_url(self.host + path, pg, {})
            try:
                vods = self.parse_index(self.fetch(url).text, kind, prefix, url)
            except Exception:
                vods = []
            return json.dumps({"list": vods, "page": int(pg), "pagecount": 9999,
                               "limit": len(vods) or 20, "total": 9999999},
                              ensure_ascii=False)

        if tid == "hot":
            base = self.host + "/most-watched-rank/"
        elif tid.startswith("cat:"):
            base = self.host + "/category/%s/" % tid[4:]
        elif tid.startswith("tag:"):
            base = self.host + "/tag/%s/" % tid[4:]
        elif tid.startswith("tag/"):
            base = self.host + "/tag/%s/" % tid[4:]
        else:
            base = self.host + "/"

        url = self.build_url(base, pg, params)
        try:
            vods = self.parse_list(self.fetch(url).text)
        except Exception:
            vods = []
        return json.dumps({"list": vods, "page": int(pg), "pagecount": 9999,
                           "limit": len(vods) or 20, "total": 9999999},
                          ensure_ascii=False)

    def searchContent(self, key, quick, pg="1"):
        self.start_proxy()
        url = self.host + "/?s=%s" % quote(key)
        if int(pg) > 1:
            url += "&paged=%s" % pg
        try:
            vods = self.parse_list(self.fetch(url).text)
        except Exception:
            vods = []
        return json.dumps({"list": vods, "page": int(pg)}, ensure_ascii=False)

    # ---------------- 混淆解码 ----------------
    def decode_param(self, s):
        out = []
        for i in range(0, len(s), 2):
            p = s[i:i + 2]
            try:
                out.append(chr(int((p[1] + p[0]) if len(p) == 2 else p, 16)))
            except Exception:
                continue
        return "".join(reversed(out))

    def gate_to_embed(self, searcho):
        try:
            q = parse_qs(urlparse(searcho).query)
        except Exception:
            return None
        for k, (label, tpl) in GATE.items():
            if k not in q:
                continue
            vid = self.decode_param(q[k][0])
            if not vid:
                continue
            if k == "od":
                vid = vid.replace("embed-", "").replace(".html", "").strip()
            elif k == "ed":
                vid = re.sub(r"^e/", "", vid).strip()
            elif k == "rd":
                vid = re.sub(r"^embed/", "", vid).strip()
            return label, tpl % vid
        return None

    # ---------------- 详情 ----------------
    def build_detail(self, url, note=""):
        self.start_proxy()
        html = self.fetch(url).text

        title = ""
        m = re.search(r'<h1 class="titl">(.*?)</h1>', html, re.S)
        if not m:
            m = re.search(r"<title>(.*?)</title>", html, re.S)
        if m:
            title = self.clean(m.group(1)).replace(" ⋆ Jav Guru ⋆ Japanese porn Tube", "")

        pic = ""
        p = re.search(r'<div class="large-screenimg">\s*<img[^>]+src="([^"]+)"', html, re.S)
        if p:
            pic = p.group(1)

        code = self.clean((re.search(r"Code:\s*</span></strong>([^<]+)", html) or [None, ""])[1])
        actress = ",".join(re.findall(r'/actress/[^"]+">([^<]+)</a>', html))
        tags = ",".join(re.findall(r'/tag/[^"]+" rel="tag">([^<]+)</a>', html))
        studio = self.clean((re.search(r"Studio:\s*</strong>\s*<a[^>]*>([^<]+)</a>", html) or [None, ""])[1])
        label = self.clean((re.search(r"Label:\s*</strong>\s*<a[^>]*>([^<]+)</a>", html) or [None, ""])[1])
        rel = (re.search(r"Release Date:\s*</span></strong>([\d-]+)", html) or [None, ""])[1]

        plays, seen = [], set()
        searchos = []
        for b in re.findall(r'"iframe_url":"([A-Za-z0-9+/=]+)"', html):
            try:
                searcho = base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-8", "ignore")
            except Exception:
                continue
            if "searcho" not in searcho:
                continue
            searchos.append(searcho)
            g = self.gate_to_embed(searcho)
            if not g or g[0] in seen:
                continue
            seen.add(g[0])
            plays.append("%s$%s" % (g[0], g[1]))
        if not plays:
            plays.append("线路$%s" % url)

        # AI 解析组：目标做 URL 编码，供客户端与解析接口直接拼接
        ai = []
        for i, s in enumerate(searchos[:6]):
            ai.append("AI%d$%s" % (i + 1, quote(s, safe="")))

        dl = []
        for href in re.findall(r'<li id="dl_jav_free"><a[^>]+href="([^"]+)"', html):
            href = href.replace("&amp;", "&")
            dl.append(("k2s" if "k2s" in href.lower() else "下载") + "$" + href)

        groups = ["jav.guru"]
        urls = ["#".join(plays)]
        if ai:
            groups.append("AI解析")
            urls.append("#".join(ai))
        if dl:
            groups.append("下载")
            urls.append("#".join(dl))

        vod = {
            "vod_id": url,
            "vod_name": (note + " " + title).strip() if note else (title or code or "未知"),
            "vod_pic": self.pic(pic, url),
            "vod_year": rel[:4] if rel else "",
            "vod_area": "日本",
            "vod_actor": actress,
            "vod_director": "",
            "vod_remarks": code,
            "type_name": tags,
            "vod_content": "编号: %s\n发行: %s\n厂牌: %s\n女优: %s\n标签: %s" % (
                code, rel, studio or label, actress, tags),
            "vod_play_from": "$$$".join(groups),
            "vod_play_url": "$$$".join(urls),
        }
        return vod

    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, list) else ids
        try:
            if raw[:2] in ("A|", "S|"):
                page = raw[2:]
                html = self.fetch(page).text
                cards = self.parse_list(html)
                if not cards:
                    return json.dumps({"list": []}, ensure_ascii=False)
                name = self.clean((re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S) or [None, ""])[1])
                vod = self.build_detail(cards[0]["vod_id"], note=name)
                vod["vod_id"] = cards[0]["vod_id"]
                return json.dumps({"list": [vod]}, ensure_ascii=False)
            return json.dumps({"list": [self.build_detail(raw)]}, ensure_ascii=False)
        except Exception:
            return json.dumps({"list": []}, ensure_ascii=False)

    # ---------------- 解包 eval(p,a,c,k,e,d) ----------------
    def unpack(self, js):
        m = re.search(
            r"}\s*\(\s*(['\"])(.*?)\1\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(['\"])(.*?)\5\.split\('\|'\)",
            js, re.S)
        if not m:
            return ""
        payload, base, count, words = m.group(2), int(m.group(3)), int(m.group(4)), m.group(6).split("|")
        chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"

        def enc(num):
            if num == 0:
                return "0"
            s = ""
            while num > 0:
                s = chars[num % base] + s
                num //= base
            return s

        table = {}
        for i in range(count):
            k = enc(i)
            table[k] = words[i] if i < len(words) and words[i] else k
        return re.sub(r"\b\w+\b", lambda x: table.get(x.group(0), x.group(0)), payload)

    def first(self, text, *pats):
        for p in pats:
            m = re.search(p, text, re.S)
            if m:
                return m.group(1).replace("\\/", "/")
        return ""

    # ---------------- 各线路解析 ----------------
    def try_domains(self, line, path_tpl, pats, referer=HOST + "/"):
        for dom in DOMAINS.get(line, []):
            embed = path_tpl % dom
            try:
                html = self.fetch(embed, kind="html", referer=referer).text
            except Exception:
                continue
            for chunk in html.split("\n"):
                if "eval(function(p,a,c,k,e,d)" in chunk:
                    v = self.first(self.unpack(chunk), *pats)
                    if v:
                        return (v if not v.startswith("/") else "https://" + dom + v), "https://" + dom + "/"
            v = self.first(html, *pats)
            if v:
                return (v if not v.startswith("/") else "https://" + dom + v), "https://" + dom + "/"
        return None, None

    def resolve_dood(self, eid):
        for dom in DOMAINS["DD"]:
            try:
                r = self.fetch("https://%s/e/%s" % (dom, eid), kind="html", referer=HOST + "/")
            except Exception:
                continue
            pm = re.search(r"(/pass_md5/[^'\"<>\s]+)", r.text)
            if not pm:
                continue
            final = "https://%s/e/%s" % (dom, eid)
            base_stream = self.fetch("https://" + dom + pm.group(1), kind="html",
                                     referer=final).text.strip()
            if not base_stream or "RELOAD" in base_stream:
                continue
            if "cloudflarestorage." in base_stream:
                return base_stream, "https://" + dom + "/"
            tk = re.search(r"token=([^&'\"<>\s]+)", r.text)
            return "%s123456789?token=%s&expiry=%d" % (
                base_stream, tk.group(1) if tk else "123456789",
                int(time.time() * 1000)), "https://" + dom + "/"
        return None, None

    def resolve_voe(self, eid):
        pats = (r'''["']hls["']\s*:\s*["']([^"']+)''',
                r'''<source[^>]+src=["']([^"']+\.(?:m3u8|mp4)[^"']*)''')
        for dom in DOMAINS["VO"]:
            try:
                html = self.fetch("https://%s/e/%s" % (dom, eid), kind="html").text
            except Exception:
                continue
            m = re.search(r"window\.location\.href\s*=\s*['\"]([^'\"]+)", html)
            if m:
                try:
                    html = self.fetch(m.group(1), kind="html").text
                except Exception:
                    continue
            v = self.first(html, *pats)
            if v:
                return v, "https://" + dom + "/"
        return None, None

    def resolve_any(self, embed):
        u = embed.lower()
        tail = embed.rstrip("/").split("/")[-1]
        if "javclan" in u or "sbembed" in u or "sbplay" in u:
            return self.try_domains("SB", "https://%s/e/" + tail,
                                    (r'''["']hls4["']\s*:\s*["']([^"']+)''',
                                     r'''["']hls3["']\s*:\s*["']([^"']+)''',
                                     r'''sources\s*:\s*\[\s*\{\s*file\s*:\s*["']([^"']+)'''))
        if "vide0" in u or "playmogo" in u or "dood" in u or "d000d" in u or "ds2play" in u:
            return self.resolve_dood(tail)
        if "maxstream" in u:
            return self.try_domains("JK", "https://%s/embed-" + tail,
                                    (r'''file\s*:\s*["']([^"']+\.m3u8[^"']*)''',
                                     r'''["']hls["']\s*:\s*["']([^"']+)'''))
        if "streamhihi" in u or "luluvdo" in u or "lulustream" in u:
            return self.try_domains("LU", "https://%s/e/" + tail,
                                    (r'''sources\s*:\s*\[\s*\{\s*file\s*:\s*["']([^"']+)''',
                                     r'''file\s*:\s*["']([^"']+\.m3u8[^"']*)'''))
        if "javplaya" in u:
            return self.try_domains("EA", "https://%s/embed/" + tail,
                                    (r'''file\s*:\s*["']([^"']+\.m3u8[^"']*)''',
                                     r'''["']hls["']\s*:\s*["']([^"']+)'''))
        if "javlesbians" in u or "voe.sx" in u:
            return self.resolve_voe(tail)
        return None, None

    # ---------------- 播放 ----------------
    def parse_reply(self, flag, target):
        idx = 0
        if flag and flag.upper().startswith("AI") and flag[2:].isdigit():
            idx = max(0, int(flag[2:]) - 1)
        if idx >= len(self.parse_apis):
            idx = 0
        api = self.parse_apis[idx] if self.parse_apis else ""
        if not api:
            return None
        return json.dumps({
            "parse": 1,
            "playUrl": api,
            "url": target,
            "header": "User-Agent: %s\nReferer: %s" % (UA, HOST + "/"),
        }, ensure_ascii=False)

    def playerContent(self, flag, pid, vipFlags):
        target = pid
        header = "User-Agent: %s\nReferer: %s" % (UA, HOST + "/")

        # 下载线路
        if "jav.guru/?r=" in target or "jav.guru?r=" in target:
            try:
                r = self.fetch(target, kind="html", referer=HOST + "/", allow_redirect=False)
                loc = r.headers.get("Location")
                if loc:
                    return json.dumps({"parse": 1, "playUrl": "", "url": loc,
                                       "header": header}, ensure_ascii=False)
            except Exception:
                pass
            return json.dumps({"parse": 1, "playUrl": "", "url": target,
                               "header": header}, ensure_ascii=False)

        # 手动点了 AI 线路：直接交给解析
        if flag and str(flag).upper().startswith("AI"):
            r = self.parse_reply(flag, target)
            if r:
                return r

        searcho = target
        if "searcho" not in target:
            # 传进来的是 embed 直链时，还原成 searcho 供解析使用
            searcho = ""

        embed = target
        if "searcho" in target:
            g = self.gate_to_embed(target)
            if g:
                embed = g[1]

        # 强制解析
        if self.parse_mode == "ai":
            r = self.parse_reply(flag, target)
            if r:
                return r

        url, referer = "", HOST + "/"
        if self.parse_mode != "ai":
            try:
                url, referer = self.resolve_any(embed)
            except Exception:
                url, referer = None, None

        if url:
            if url.startswith("//"):
                url = "https:" + url
            p = self.proxy_url(url, referer)
            if p:
                return json.dumps({"parse": 0, "playUrl": "", "url": p, "jx": 0,
                                   "header": header}, ensure_ascii=False)
            return json.dumps({"parse": 0, "playUrl": "", "url": url, "jx": 0,
                               "header": "User-Agent: %s\nReferer: %s" % (UA, referer)},
                              ensure_ascii=False)

        # auto 兜底：自动落到 AI 解析
        if self.parse_mode == "auto":
            r = self.parse_reply(flag, target)
            if r:
                return r

        # 最后兜底：把 embed 页交给客户端嗅探（走本机代理）
        p = self.proxy_url(embed, referer)
        return json.dumps({"parse": 1, "playUrl": "", "url": p or embed,
                           "header": header}, ensure_ascii=False)

    def destroy(self):
        try:
            if self.server:
                self.server.shutdown()
        except Exception:
            pass
        return True