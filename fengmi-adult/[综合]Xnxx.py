# Xnxx FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import datetime
import gzip
import html
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = "影视"
TG = "TG群: @channel"
DIRECTOR = "影视"
PLAY_FROM = "默认线路"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
SITE = "https://www.xnxx.com"
RECT = 1.77
TIMEOUT_MS = 8000

CLASSES = [
    ("todays", "今日精选"),
    ("best", "精选"),
    ("hits", "热门"),
    ("tag:familial_relations", "家庭"),
    ("tag:hardcore", "硬核"),
    ("tag:milf", "熟妇"),
    ("tag:doggystyle", "后入"),
    ("tag:teen", "青春少女 (18+)"),
    ("tag:big+dick", "大屌"),
    ("tag:latina", "拉丁裔"),
    ("tag:missionary", "传教士"),
    ("tag:black_woman", "黑人女孩"),
    ("tag:wife", "人妻"),
    ("tag:mature", "熟女"),
    ("tag:orgasm", "高潮"),
    ("tag:big_ass", "大屁股"),
    ("tag:masturbation", "自慰"),
    ("tag:ai", "AI"),
    ("tag:deepthroat", "深喉"),
    ("tag:lesbian", "女同"),
    ("tag:cum+in+mouth", "口爆"),
    ("tag:anal", "肛交"),
    ("tag:stepdaughter", "继女"),
    ("tag:cuckold", "绿帽/换妻"),
    ("tag:pussy+licking", "舔阴"),
    ("tag:creampie", "内射"),
    ("tag:natural+tits", "天然大胸"),
]

CARD_OPEN_RE = re.compile(r'<div[^>]*id="video[-_](?:thumb-)?([a-z0-9]+)"[^>]*>')
HREF_RE = re.compile(r'<a[^>]*href="(/video-[^"]+)"')
POSTER_RE = re.compile(r'data-src="([^"]+)"')
TITLE_RE = re.compile(r'<a[^>]*title="([^"]*)"')
META_RE = re.compile(r'class="metadata">([\s\S]*?)</(?:p|div)>')
DUR_RE = re.compile(r"(\d+\s*h\s*)?(\d+\s*min|\d+\s*sec)")
QUAL_RE = re.compile(r'<span class="video-hd">[\s\S]*?(\d+p)')
LD_RE = re.compile(r'<script type="application/ld\+json">([\s\S]*?)</script>')
OGIMG_RE = re.compile(r'<meta property="og:image" content="([^"]+)"')
KEYWORD_RE = re.compile(r'<a[^>]*class="[^"]*is-keyword[^"]*"[^>]*>([^<]+)</a>')
HLS_RE = re.compile(r"setVideoHLS\('([^']+)'")
HIGH_RE = re.compile(r"setVideoUrlHigh\('([^']+)'")
LOW_RE = re.compile(r"setVideoUrlLow\('([^']+)'")
ISO_DUR_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")
VIDEO_EXTS = (
    ".m3u8",
    ".mp4",
    ".m4a",
    ".mp3",
    ".flv",
    ".mkv",
    ".ts",
    ".mpd"
)


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


def prev_month_str():
    now = datetime.datetime.now()
    y = now.year
    m = now.month - 1
    if m < 1:
        m = 12
        y -= 1
    return "%04d-%02d" % (y, m)


def iso8601_to_seconds(text):
    m = ISO_DUR_RE.match(str(text or "").strip())
    if not m:
        return 0
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    return h * 3600 + mi * 60 + s


def format_duration(seconds):
    seconds = int(seconds or 0)
    if seconds <= 0:
        return ""
    h = seconds // 3600
    mi = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return "%d:%02d:%02d" % (h, mi, s)
    return "%d:%02d" % (mi, s)


def json_bracket_extract(text, start):
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return ""


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE
        self.hosts = [SITE]
        self._host_idx = 0
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        path = urllib.parse.urlsplit(url).path.lower()
        return any(path.endswith(ext) for ext in VIDEO_EXTS)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _get_host(self):
        if isinstance(self.options, dict):
            h = (
                self.options.get("host")
                or self.options.get("siteUrl")
                or self.options.get("web_url")
                or self.options.get("request_url")
                or ""
            )
            if h:
                return h.rstrip("/")
        return self.hosts[self._host_idx]

    def _fetch(self, url, referer=""):
        if not url:
            return {
                "code": 0,
                "text": "",
                "err": ""
            }
        if url.startswith("//"):
            url = "https:" + url
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        last_err = ""
        for attempt in range(2):
            try:
                response = self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                )
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": str(e)
                }
            if response.get("error"):
                last_err = str(response.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err
                }
            code = response.get("code", 0)
            raw = response.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = response.get("headers") or {}
            enc = headers_out.get("Content-Encoding", "")
            if not enc:
                enc = headers_out.get("content-encoding", "")
            if isinstance(enc, list):
                if enc:
                    enc = enc[0]
                else:
                    enc = ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                raw = gzip.decompress(raw)
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            if code in (451, 403, 429) and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            return {
                "code": code,
                "text": text,
                "err": ""
            }
        return {
            "code": -1,
            "text": "",
            "err": last_err
        }

    def _parse_cards(self, text, host):
        items = []
        seen = set()
        if not text:
            return items
        opens = []
        for m in CARD_OPEN_RE.finditer(text):
            opens.append((m.group(1), m.start(), m.end()))
        for i in range(len(opens)):
            eid, start, end = opens[i]
            if eid in seen:
                continue
            chunk_end = opens[i + 1][1] if i + 1 < len(opens) else min(len(text), end + 4000)
            chunk = text[end:chunk_end]
            hm = HREF_RE.search(chunk)
            if not hm or not hm.group(1):
                continue
            pm = POSTER_RE.search(chunk)
            if not pm or not pm.group(1):
                continue
            poster = pm.group(1).strip()
            if poster.startswith("//"):
                poster = "https:" + poster
            elif not poster.startswith("http"):
                poster = urllib.parse.urljoin(host, poster)
            title = eid
            tm = TITLE_RE.search(chunk)
            if tm and tm.group(1):
                title = html.unescape(tm.group(1)).strip()
            if not title:
                title = eid
            dur = ""
            quality = ""
            mm = META_RE.search(chunk)
            if mm and mm.group(1):
                meta_text = re.sub(r"<[^>]+>", " ", mm.group(1))
                meta_text = re.sub(r"\s+", " ", meta_text).strip()
                dm = DUR_RE.search(meta_text)
                if dm and dm.group(0):
                    dur = re.sub(r"\s+", "", dm.group(0))
                qm = QUAL_RE.search(mm.group(1))
                if qm and qm.group(1):
                    quality = qm.group(1)
            meta = dur
            if quality:
                meta = (dur + " · " + quality) if dur else quality
            seen.add(eid)
            items.append({
                "vod_id": urllib.parse.urljoin(host, hm.group(1)),
                "vod_name": title,
                "vod_pic": poster,
                "vod_actor": TG,
                "vod_remarks": format_remarks(BRAND, meta),
                "style": {
                    "type": "rect",
                    "ratio": RECT
                }
            })
        return items

    def _list_url(self, tid, page, host):
        if tid == "todays":
            if page <= 1:
                return host + "/todays-selection"
            return host + "/todays-selection/" + str(page - 1)
        if tid == "hits":
            if page <= 1:
                return host + "/hits"
            return host + "/hits/" + str(page - 1)
        if tid == "best":
            mon = prev_month_str()
            if page <= 1:
                return host + "/best/" + mon + "/"
            return host + "/best/" + mon + "/" + str(page - 1)
        if tid.startswith("tag:"):
            tag = tid[4:]
            if page <= 1:
                return host + "/search/" + tag
            return host + "/search/" + tag + "/" + str(page - 1)
        if page <= 1:
            return host + "/todays-selection"
        return host + "/todays-selection/" + str(page - 1)

    def _pagecount(self, text, route_prefix, page, has_cards):
        if not has_cards:
            return 1
        nums = []
        for m in re.finditer(re.escape(route_prefix) + r"/(\d+)", text or ""):
            try:
                n = int(m.group(1))
                if n < 1000:
                    nums.append(n)
            except Exception:
                continue
        if nums:
            return max(max(nums) + 1, page)
        return page + 1

    def homeContent(self, filter):
        result = {
            "class": [
                {
                    "type_id": tid,
                    "type_name": name
                }
                for tid, name in CLASSES
            ]
        }
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        host = self._get_host()
        res = self._fetch(host + "/todays-selection")
        items = self._parse_cards(res.get("text", ""), host) if res.get("code") == 200 else []
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = urllib.parse.unquote(str(tid)).strip()
        host = self._get_host()
        url = self._list_url(tid, page, host)
        res = self._fetch(url)
        text = res.get("text", "") if res.get("code") == 200 else ""
        items = self._parse_cards(text, host)
        if tid == "todays":
            prefix = "/todays-selection"
        elif tid == "best":
            prefix = "/best/" + prev_month_str()
        elif tid == "hits":
            prefix = "/hits"
        elif tid.startswith("tag:"):
            prefix = "/search/" + tid[4:]
        else:
            prefix = "/todays-selection"
        pagecount = self._pagecount(text, prefix, page, bool(items))
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 0
        }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        key = (key or "").strip()
        if not key:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        host = self._get_host()
        q = urllib.parse.quote(key, safe="")
        if page <= 1:
            url = host + "/search/" + q
        else:
            url = host + "/search/" + q + "/" + str(page - 1)
        res = self._fetch(url)
        text = res.get("text", "") if res.get("code") == 200 else ""
        items = self._parse_cards(text, host)
        pagecount = self._pagecount(text, "/search/" + q, page, bool(items))
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 0
        }

    def _extract_play(self, text):
        if not text:
            return ""
        m = HLS_RE.search(text)
        if m and m.group(1):
            return m.group(1).strip()
        m = HIGH_RE.search(text)
        if m and m.group(1):
            return m.group(1).strip()
        m = LOW_RE.search(text)
        if m and m.group(1):
            return m.group(1).strip()
        m = LD_RE.search(text)
        if m and m.group(1):
            try:
                ld = json.loads(m.group(1))
                cu = ld.get("contentUrl") or ""
                if cu:
                    return cu.strip()
            except Exception:
                pass
        return ""

    def _detail(self, video_id):
        url = urllib.parse.unquote(str(video_id)).strip()
        if url.startswith("//"):
            url = "https:" + url
        elif not url.startswith("http"):
            url = urllib.parse.urljoin(self._get_host(), url)
        host = self._get_host()
        res = self._fetch(url)
        text = res.get("text", "") if res.get("code") == 200 else ""
        if not text:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        ld = {}
        m = LD_RE.search(text)
        if m and m.group(1):
            try:
                ld = json.loads(m.group(1))
            except Exception:
                ld = {}
        title = ""
        if ld.get("name"):
            title = html.unescape(str(ld.get("name"))).strip()
        if not title:
            tm = re.search(r"<title>([^<]*)</title>", text)
            if tm and tm.group(1):
                title = html.unescape(tm.group(1)).strip()
        if not title:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        if not self._extract_play(text):
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        desc = ""
        if ld.get("description"):
            desc = html.unescape(str(ld.get("description"))).strip()
        poster = ""
        om = OGIMG_RE.search(text)
        if om and om.group(1):
            poster = om.group(1).strip()
        if not poster and ld.get("thumbnailUrl"):
            thumbs = ld.get("thumbnailUrl")
            if isinstance(thumbs, list) and thumbs:
                poster = str(thumbs[0]).strip()
            elif isinstance(thumbs, str):
                poster = thumbs.strip()
        if poster.startswith("//"):
            poster = "https:" + poster
        elif poster and not poster.startswith("http"):
            poster = urllib.parse.urljoin(host, poster)
        dur = format_duration(iso8601_to_seconds(ld.get("duration", "")))
        genres = []
        for g in KEYWORD_RE.findall(text):
            g = html.unescape(g).strip()
            if g and g not in genres:
                genres.append(g)
        related = []
        ridx = text.find("var video_related")
        if ridx >= 0:
            arr_start = text.find("[", ridx)
            arr_text = json_bracket_extract(text, arr_start) if arr_start >= 0 else ""
            if arr_text:
                try:
                    rel = json.loads(arr_text)
                    for r in rel:
                        u = r.get("u") or ""
                        t = r.get("tf") or r.get("t") or ""
                        if not u or not t:
                            continue
                        related.append((urllib.parse.urljoin(host, u), html.unescape(str(t)).strip()))
                except Exception:
                    related = []
            if not related:
                fallback = re.findall(
                    r'"eid"\s*:\s*"([a-z0-9]+)"[^}]*?"u"\s*:\s*"([^"]+)"[^}]*?"tf"\s*:\s*"([^"]+)"',
                    text
                )
                for eid, u, t in fallback:
                    u = u.replace("\\/", "/")
                    related.append((urllib.parse.urljoin(host, u), html.unescape(t).strip()))
        episodes = ["正片$%s" % url]
        for rurl, rtitle in related:
            label = clean_ep_name(rtitle) or "相关"
            episodes.append("%s$%s@@@%s" % (label, rurl, rtitle))
        brand_block = "\n".join([
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7))
        ])
        if desc:
            content = brand_block + "\n" + desc
        else:
            rel_names = "、".join([r[1] for r in related[:6]])
            content_lines = [
                "标题：" + title,
                "分类：" + (genres[0] if genres else ""),
                "片源：" + PLAY_FROM,
                "编号：" + url,
                "相关推荐：" + rel_names
            ]
            content = brand_block + "\n" + "\n".join(content_lines)
        vod = {
            "vod_id": url,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": TG,
            "vod_director": DIRECTOR,
            "vod_remarks": format_remarks(BRAND, dur if dur else (genres[0] if genres else "")),
            "vod_content": content,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": "找不到该影片"
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def _play_result(self, play, referer):
        headers = {
            "User-Agent": UA,
            "Referer": referer
        }
        result = {
            "parse": 0,
            "url": play,
            "header": headers
        }
        path = urllib.parse.urlsplit(play).path.lower()
        if not path.endswith(VIDEO_EXTS):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if not raw:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        raw = urllib.parse.unquote(raw)
        detail_url = raw
        if "@@@" in raw:
            detail_url = raw.split("@@@", 1)[0].strip()
        host = self._get_host()
        if detail_url.startswith("http") and ".m3u8" not in detail_url.lower() and ".mp4" not in detail_url.lower():
            res = self._fetch(detail_url, referer=host + "/")
            text = res.get("text", "") if res.get("code") == 200 else ""
            play = self._extract_play(text)
            if not play:
                return {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
            return self._play_result(play, detail_url)
        if detail_url.startswith("http") and (".m3u8" in detail_url.lower() or ".mp4" in detail_url.lower()):
            return self._play_result(detail_url, host + "/")
        return {
            "parse": 0,
            "msg": "未找到播放地址"
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

