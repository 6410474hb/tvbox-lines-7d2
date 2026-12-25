# 妻社 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import re
import json
import gzip
import zlib
import hashlib
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
VERSION = "V1.1"
DISCOVER = [
    "https://qsh5.xuanyipai.com/api.php",
    "https://qsh5.newfangchan.cn/api.php",
    "https://qs.qsazap2025by2.com/api.php"
]
FALLBACK_HOST = "h51.qisheh526222.org"
UA = ("Mozilla/5.0 (Linux; Android 14; Redmi K70) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
CATS = [
    ("0", "推荐"),
    ("2", "妻友圈"),
    ("4", "夫妻认证交友"),
    ("5", "夫妻交换"),
    ("6", "调教露出"),
    ("7", "素质单男"),
    ("9", "淫妻分享"),
    ("11", "绿帽献妻"),
    ("22", "经验分享"),
    ("25", "母狗公示榜"),
    ("44", "妻社私密树洞")
]
CAT_NAMES = dict(CATS)
PAGE_SIZE_INDEX = 20
PAGE_SIZE_THREAD = 100
PAGE_SIZE_SEARCH = 10
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
MEDIA_SUFFIXES = (".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".mov", ".avi", ".wmv", ".mpd")
COUNT_PATTERN = re.compile(r"共\s*\d+\s*(集|首|部|个|条|话|片段)")


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self._host = None
        self._cache = {}
        self.extend = ""
        self.options = {}

    def init(self, extend=""):
        self.extend = extend or ""
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith(MEDIA_SUFFIXES)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _gunzip(self, raw):
        if not raw:
            return b""
        if raw[:2] != b"\x1f\x8b":
            return raw
        try:
            return gzip.decompress(raw)
        except Exception:
            pass
        try:
            d = zlib.decompressobj(31)
            out = d.decompress(raw)
            out += d.flush()
            return out
        except Exception:
            return b""

    def _http(self, url, headers=None):
        hd = {
            "User-Agent": UA,
            "Accept-Encoding": "gzip"
        }
        if headers:
            hd.update(headers)
        options = {
            "headers": hd,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
            "cookie": True
        }
        for attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception:
                if attempt == 0:
                    continue
                return None
            if resp.get("error"):
                if attempt == 0:
                    continue
                return None
            if not 200 <= resp.get("code", 0) < 300:
                if attempt == 0:
                    continue
                return None
            raw = resp.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            resp_headers = resp.get("headers") or {}
            enc = ""
            if isinstance(resp_headers, dict):
                enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            enc = str(enc).lower()
            decode_failed = False
            if raw[:2] == b"\x1f\x8b" or enc == "gzip":
                decoded = self._gunzip(raw)
                if decoded:
                    raw = decoded
                elif raw:
                    decode_failed = True
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        decode_failed = True
            if decode_failed:
                if attempt == 0:
                    continue
                return None
            try:
                return json.loads(raw.decode("utf-8", "ignore"))
            except Exception:
                if attempt == 0:
                    continue
                return None
        return None

    def _discover_host(self):
        if self._host:
            return self._host
        for u in DISCOVER:
            r = self._http(u)
            if isinstance(r, dict) and r.get("domain"):
                self._host = r["domain"]
                return self._host
        self._host = FALLBACK_HOST
        return self._host

    def _sign(self, action):
        host = self._discover_host()
        s = "url=%s&version=%s&time=DATA&domain=%s" % (action, VERSION, host)
        return hashlib.md5(s.encode("utf-8")).hexdigest()

    def _api(self, action, params=None):
        host = self._discover_host()
        q = {
            "sign": self._sign(action),
            "version": VERSION,
            "token": "",
            "pushcid": "",
            "devicebrand": "Xiaomi",
            "platform": "h5"
        }
        if params:
            q.update(params)
        qs = "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in q.items())
        url = "https://%s/source/plugin/qsts_app/index.php/%s?%s" % (host, action, qs)
        return self._http(url)

    def _site_url(self):
        return "https://" + (self._host or FALLBACK_HOST)

    def _abs_url(self, url):
        u = str(url or "").strip()
        if not u:
            return ""
        if u.startswith("https://") or u.startswith("http://"):
            return u
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return "https://" + (self._host or FALLBACK_HOST) + u
        return u

    def _videos_of(self, t):
        videos = []
        cover = ""
        try:
            atts = ((t.get("attachData") or {}).get("data") or [])
        except Exception:
            atts = []
        for a in atts:
            if not isinstance(a, dict):
                continue
            url = self._abs_url(a.get("defurl") or a.get("attachment") or "")
            if a.get("isimage") == "1" or a.get("isimage") == 1:
                if url and not cover:
                    cover = url
                continue
            if not url:
                continue
            if "m3u8" in url:
                orig = None
                ext = ""
                if url.endswith(".m3u8/ts.m3u8"):
                    orig = url[:-len(".m3u8/ts.m3u8")]
                    m = re.search(r"\.([A-Za-z0-9]+)$", orig)
                    ext = (m.group(1).upper() if m else "原片")
                videos.append({
                    "m3u8": url,
                    "orig": orig,
                    "ext": ext
                })
            elif re.search(r"\.(mp4|mov|avi|mkv|flv|wmv)$", url, re.I):
                m = re.search(r"\.([A-Za-z0-9]+)$", url)
                videos.append({
                    "m3u8": None,
                    "orig": url,
                    "ext": (m.group(1).upper() if m else "原片")
                })
        return videos, cover

    def _meta_text(self, t):
        views = t.get("views") or ""
        replies = t.get("replies") or ""
        meta = ""
        if views:
            meta = "浏览%s" % views
        if replies:
            meta = (meta + " · " if meta else "") + "回复%s" % replies
        return meta

    def _vod(self, t):
        if not isinstance(t, dict):
            return None
        tid = str(t.get("tid") or "")
        if not tid:
            return None
        videos, cover = self._videos_of(t)
        if not videos:
            return None
        self._cache[tid] = t
        fid = str(t.get("fid") or "")
        subject = (t.get("subject") or "").strip() or tid
        return {
            "vod_id": "vod/" + tid + "@@" + fid,
            "vod_name": subject,
            "vod_pic": cover,
            "vod_remarks": format_remarks("影视", self._meta_text(t)),
            "style": {
                "type": "rect",
                "ratio": 1.78
            }
        }

    def _list_from(self, items):
        out = []
        for t in items or []:
            v = self._vod(t)
            if v:
                out.append(v)
        return out

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page, size):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": size,
            "total": 0
        }

    def _server_page(self, cards, page, size, next_page):
        if not cards:
            return self._empty(page, size)
        pagecount = page + 1 if next_page else page
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": size,
            "total": 0
        }

    def _local_page(self, items, page, size):
        start = (page - 1) * size
        sliced = items[start:start + size]
        if not sliced:
            return self._empty(page, size)
        pagecount = (len(items) + size - 1) // size
        return {
            "list": sliced,
            "page": page,
            "pagecount": pagecount,
            "limit": size,
            "total": 0
        }

    def _next_page(self, data, raw_items, size):
        value = data.get("nextPage") if isinstance(data, dict) else None
        if isinstance(value, bool):
            return value
        return len(raw_items or []) >= size

    def homeContent(self, filter):
        return {
            "class": [
                {
                    "type_id": i,
                    "type_name": n
                }
                for i, n in CATS
            ]
        }

    def homeVideoContent(self):
        items = []
        seen = set()
        for pg in ("1", "2", "3"):
            r = self._api("post.getIndexList", {"page": pg})
            page_items = []
            if isinstance(r, dict) and isinstance(r.get("data"), dict):
                page_items = r["data"].get("list") or []
            for t in page_items:
                tid = str(t.get("tid") or "")
                if tid and tid not in seen:
                    seen.add(tid)
                    items.append(t)
            if not page_items:
                break
        return {"list": self._list_from(items)}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        if str(tid) == "0":
            r = self._api("post.getIndexList", {"page": str(page)})
            data = r.get("data") if isinstance(r, dict) else None
            items = []
            if isinstance(data, dict):
                items = data.get("list") or []
            next_page = self._next_page(data, items, PAGE_SIZE_INDEX)
            return self._server_page(self._list_from(items), page, PAGE_SIZE_INDEX, next_page)
        params = {
            "fid": str(tid),
            "page": str(page),
            "perpage": "100"
        }
        r = self._api("postlist.getThreadList", params)
        data = r.get("data") if isinstance(r, dict) else None
        items = []
        if isinstance(data, dict):
            items = data.get("list") or []
        next_page = self._next_page(data, items, PAGE_SIZE_THREAD)
        return self._server_page(self._list_from(items), page, PAGE_SIZE_THREAD, next_page)

    def _split_vod_id(self, raw):
        s = str(raw or "")
        if s.startswith("vod/"):
            s = s[4:]
        if "@@" in s:
            tid, fid = s.split("@@", 1)
            return tid, fid
        return s, ""

    def _find_in_forum(self, fid, tid):
        for pg in ("1", "2"):
            params = {
                "fid": fid,
                "page": pg,
                "perpage": "100"
            }
            r = self._api("postlist.getThreadList", params)
            items = []
            if isinstance(r, dict) and isinstance(r.get("data"), dict):
                items = r["data"].get("list") or []
            for t in items:
                if str(t.get("tid") or "") == tid:
                    return t
            if not items:
                break
        return None

    def _find_in_index(self, tid):
        for pg in ("1", "2", "3"):
            r = self._api("post.getIndexList", {"page": pg})
            items = []
            if isinstance(r, dict) and isinstance(r.get("data"), dict):
                items = r["data"].get("list") or []
            for t in items:
                if str(t.get("tid") or "") == tid:
                    return t
            if not items:
                break
        return None

    def _banned(self, text):
        value = str(text or "")
        if "导演" in value:
            return True
        if "解析汇聚" in value:
            return True
        return bool(COUNT_PATTERN.search(value))

    def _fold(self, text):
        return re.sub(r"\s+", " ", str(text or "")).strip()

    def _clean_intro(self, message):
        text = re.sub(r"<[^>]+>", "", str(message or ""))
        lines = []
        for line in text.splitlines():
            folded = self._fold(line)
            if not folded:
                continue
            if self._banned(folded):
                continue
            lines.append(folded)
        joined = " ".join(lines).strip()
        if not joined:
            return ""
        if self._banned(joined):
            return ""
        return joined

    def _structured(self, title, cat_name, tid):
        parts = []
        title_text = self._fold(title).replace("导演", "导·演")
        if title_text:
            parts.append("标题：%s" % title_text)
        cat_text = self._fold(cat_name).replace("导演", "导·演")
        if cat_text:
            parts.append("分类：%s" % cat_text)
        parts.append("片源：妻社")
        parts.append("编号：%s" % tid)
        while parts and self._banned(" · ".join(parts)):
            parts.pop()
        return " · ".join(parts)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self._site_url(),
            rule
        ]

    def _build_content(self, title, cat_name, message, tid):
        lines = self._brand_block()
        intro = self._clean_intro(message)
        if intro:
            lines.append(intro)
        else:
            body = self._structured(title, cat_name, tid)
            if body:
                lines.append(body)
        return "\n".join(lines)

    def _detail(self, video_id):
        raw = str(video_id or "")
        tid, fid = self._split_vod_id(raw)
        t = self._cache.get(tid)
        if t is None and fid:
            t = self._find_in_forum(fid, tid)
        if t is None:
            t = self._find_in_index(tid)
        if t is None:
            raise ValueError("未找到该影片")
        videos, cover = self._videos_of(t)
        if not videos:
            raise ValueError("未找到该影片")
        self._cache[tid] = t
        plays = []
        for i, v in enumerate(videos):
            if v.get("m3u8"):
                name = ("视频%s" % (i + 1)).replace("$", "").replace("#", "")
                plays.append("%s$%s" % (name, v["m3u8"]))
            if v.get("orig"):
                name = ("视频%s-%s" % (i + 1, v.get("ext") or "原片")).replace("$", "").replace("#", "")
                plays.append("%s$%s" % (name, v["orig"]))
        subject = (t.get("subject") or "").strip() or tid
        fid2 = str(t.get("fid") or fid or "")
        cat_name = CAT_NAMES.get(fid2, "")
        actor = (t.get("author") or "").strip() or BRAND_ACTOR
        item = {
            "vod_id": raw or tid,
            "vod_name": subject,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_actor": actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks("影视", self._meta_text(t)),
            "vod_content": self._build_content(subject, cat_name, t.get("message"), tid),
            "type_name": cat_name,
            "vod_play_from": "妻社",
            "vod_play_url": "#".join(plays)
        }
        return {"list": [item]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        query = str(key or "").strip()
        if not query:
            return self._empty(page, PAGE_SIZE_INDEX)
        params = {
            "page": str(page),
            "perpage": "10",
            "keywords": query,
            "isUser": "false",
            "type": "all"
        }
        r = self._api("cearch.search", params)
        if isinstance(r, dict) and r.get("code") == 200 and isinstance(r.get("data"), dict):
            threads = r["data"].get("threads") or []
            out = self._list_from(threads)
            if out:
                next_page = self._next_page(r["data"], threads, PAGE_SIZE_SEARCH)
                return self._server_page(out, page, PAGE_SIZE_SEARCH, next_page)
        out = []
        for p in ("1", "2", "3"):
            rr = self._api("post.getIndexList", {"page": p})
            items = []
            if isinstance(rr, dict) and isinstance(rr.get("data"), dict):
                items = rr["data"].get("list") or []
            for t in items:
                hay = str(t.get("subject") or "") + str(t.get("message") or "")
                if query in hay:
                    v = self._vod(t)
                    if v:
                        out.append(v)
            if out:
                break
        return self._local_page(out, page, PAGE_SIZE_INDEX)

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        url = str(id or "").strip()
        if not url:
            return {
                "parse": 0,
                "msg": "未取得播放地址"
            }
        headers = {
            "User-Agent": UA,
            "Referer": self._site_url() + "/"
        }
        result = {
            "parse": 0,
            "url": url,
            "header": headers
        }
        path = urlsplit(url).path.lower()
        if not path.endswith(MEDIA_SUFFIXES):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "不支援此操作"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

