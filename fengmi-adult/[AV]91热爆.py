# 91热爆 FongMi 爬虫 v1.0.0（nl373，2026-12-01）
import gzip
import json
import re
import zlib

from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE_NAME = "91热爆"
BRAND = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
LINE_MAIN = "默认线路"
DEFAULT_SITE = "https://rb.jnyk08.icu"
DEFAULT_API = "https://api.vuecloudrb.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 24
SEARCH_LIMIT = 20
PIC_RATIO = 1.78
TIMEOUT_MS = 8000

STATIC_CATEGORIES = [
    ("all", "推荐"),
    ("new", "最新"),
    ("hot", "热门"),
]

SNAPSHOT_CATEGORIES = [
    ("31", "韩国主播"),
    ("28", "FC2視頻"),
    ("21", "日韩自拍"),
    ("36", "探花约炮"),
    ("12", "厕所偷拍"),
    ("8", "日本有码"),
    ("7", "日本无码"),
    ("29", "亞洲SM"),
    ("24", "印度视频"),
    ("14", "国模私拍"),
    ("32", "男同性恋"),
    ("23", "华语AV"),
    ("11", "人妖视频"),
    ("3", "偷拍视频"),
    ("2", "中文字幕"),
    ("26", "街拍抄底"),
    ("33", "摄像头偷拍"),
    ("17", "短视频"),
    ("10", "网红主播"),
    ("22", "SM重口味"),
    ("1", "国产自拍"),
    ("5", "欧美自拍"),
    ("15", "日本高清"),
    ("4", "动漫视频"),
    ("20", "91视频"),
    ("13", "韩国BJ"),
    ("16", "JVID视频"),
    ("18", "欧美小视频"),
    ("30", "SWAG"),
    ("9", "日韩三级"),
    ("6", "港台三级"),
    ("19", "无码短片"),
    ("27", "OnlyFans"),
    ("25", "街头扒衣"),
    ("34", "AV解说"),
    ("35", "国产吃瓜"),
    ("37", "AI短剧"),
]

CATEGORIES = STATIC_CATEGORIES + SNAPSHOT_CATEGORIES


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _mime_of(data):
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:4] == b"GIF8":
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _maybe_decompress(raw, headers):
    enc = ""
    if isinstance(headers, dict):
        enc = headers.get("Content-Encoding", "") or ""
        if isinstance(enc, list):
            enc = enc[0] if enc else ""
    if raw[:2] == b"\x1f\x8b" or enc == "gzip":
        try:
            return gzip.decompress(raw)
        except Exception:
            return raw
    if enc == "deflate":
        try:
            return zlib.decompress(raw)
        except Exception:
            pass
        try:
            return zlib.decompress(raw, -zlib.MAX_WBITS)
        except Exception:
            return raw
    return raw


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_SITE
        self._ua = UA
        self.brandActor = BRAND_ACTOR
        self.brandDirector = BRAND_DIRECTOR
        self._custom_host = ""
        self._host_ready = False

    def init(self, extend=""):
        custom = ""
        ext = extend
        if isinstance(ext, dict):
            custom = str(ext.get("host") or "").strip()
        elif isinstance(ext, str) and ext.strip():
            text = ext.strip()
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        custom = str(parsed.get("host") or "").strip()
                except Exception:
                    custom = ""
            if not custom:
                custom = text
        if custom.startswith("http"):
            self._custom_host = custom.rstrip("/")
            self.siteUrl = self._custom_host
        self._host_ready = False
        return None

    def _probe_host(self, host):
        try:
            resp = self.net.req(host + "/", {
                "headers": {
                    "User-Agent": self._ua
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return None
        if resp.get("error"):
            return None
        code = resp.get("code", 0)
        if 200 <= code < 500:
            return host
        return None

    def _get_host(self):
        if self._custom_host:
            self.siteUrl = self._custom_host
            return self.siteUrl
        if self._host_ready:
            return self.siteUrl
        winner = self._probe_host(DEFAULT_SITE)
        if winner:
            self.siteUrl = winner
        else:
            self.siteUrl = DEFAULT_SITE
        self._host_ready = True
        return self.siteUrl

    def _api_get(self, path, params):
        host = self._get_host()
        url = DEFAULT_API + path
        headers = {
            "User-Agent": self._ua,
            "Referer": host + "/",
            "Origin": host
        }
        try:
            resp = self.net.req(url, {
                "params": params,
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return {}
        if resp.get("error"):
            return {}
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return {}
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = _maybe_decompress(raw, resp.get("headers") or {})
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("utf-8", "replace")
        try:
            data = json.loads(text)
        except Exception:
            return {}
        if isinstance(data, dict):
            return data
        return {}

    def _fmt_time(self, value):
        try:
            if isinstance(value, str) and "." in value:
                total = int(float(value))
            else:
                total = int(value)
        except Exception:
            try:
                total = int(str(value).strip())
            except Exception:
                total = 0
        if total < 0:
            total = 0
        h = total // 3600
        m = (total % 3600) // 60
        s = total % 60
        if h:
            return "%02d:%02d:%02d" % (h, m, s)
        return "%02d:%02d" % (m, s)

    def _extract_rows(self, data):
        arr = data
        if isinstance(arr, dict):
            rows = arr.get("data")
            if not isinstance(rows, list):
                rows = None
                sub_new = arr.get("list_new")
                if isinstance(sub_new, dict):
                    if isinstance(sub_new.get("data"), list):
                        rows = sub_new.get("data")
                if rows is None:
                    sub_hot = arr.get("list_hot")
                    if isinstance(sub_hot, dict):
                        if isinstance(sub_hot.get("data"), list):
                            rows = sub_hot.get("data")
                if rows is None:
                    rows = []
            return rows
        if isinstance(arr, list):
            return arr
        return []

    def _poster_url(self, poster):
        pic = str(poster or "").strip()
        if not pic:
            return ""
        if pic.startswith("data:"):
            return ""
        if pic.startswith("http"):
            return self.proxyUrl({
                "type": "img",
                "url": pic
            })
        return pic

    def _to_items(self, data):
        out = []
        for item in self._extract_rows(data):
            if not isinstance(item, dict):
                continue
            vid = item.get("video_id") or item.get("id") or ""
            if not vid:
                continue
            vid = str(vid)
            title = item.get("title") or item.get("name") or vid
            title = str(title)
            poster = item.get("video_img") or item.get("screenshot1") or ""
            poster = str(poster)
            duration = self._fmt_time(item.get("duration") or 0)
            vod_id = "%s@@%s@@%s@@%s" % (
                vid,
                quote(title, safe=""),
                quote(poster, safe=""),
                quote(duration, safe="")
            )
            out.append({
                "vod_id": vod_id,
                "vod_name": title,
                "vod_pic": self._poster_url(poster),
                "vod_remarks": format_remarks("影视", duration),
                "style": {
                    "type": "rect",
                    "ratio": PIC_RATIO
                }
            })
        return out

    def _page_form(self, items, page):
        if items:
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": PAGE_SIZE,
                "total": len(items)
            }
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": 0
        }

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATEGORIES:
            classes.append({
                "type_id": cid,
                "type_name": cname
            })
        return {"class": classes}

    def homeVideoContent(self):
        data = self._api_get("/videos/index_byall", {
            "page": 1,
            "size": 24,
            "categories": 0,
            "sort": "post_date"
        })
        content = data.get("content") or {}
        rows = content.get("list_new") or {}
        return {"list": self._to_items(rows)}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "all")
        if (tid == "new" or tid == "hot") and page > 1:
            return self._page_form([], page)
        data = {}
        if tid == "all":
            res = self._api_get("/videos/index", {
                "page": page,
                "size": 24
            })
            data = res.get("content") or {}
        elif tid == "new":
            res = self._api_get("/videos/index_byall", {
                "page": page,
                "size": 24,
                "categories": 0,
                "sort": "post_date"
            })
            data = (res.get("content") or {}).get("list_new") or {}
        elif tid == "hot":
            res = self._api_get("/videos/index_byall", {
                "page": page,
                "size": 24,
                "categories": 0,
                "sort": "video_viewed"
            })
            data = (res.get("content") or {}).get("list_hot") or {}
        elif tid.startswith("tag_"):
            res = self._api_get("/videos/list_bytags", {
                "page": page,
                "size": 24,
                "categories": 0,
                "sort": "post_date",
                "tags": tid[4:]
            })
            data = res.get("content") or {}
        else:
            res = self._api_get("/videos/index", {
                "page": page,
                "size": 24,
                "categories": tid,
                "sort": "post_date"
            })
            data = res.get("content") or {}
        return self._page_form(self._to_items(data), page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        kw = str(key or "").strip()
        if not kw:
            return self._page_form([], page)
        res = self._api_get("/videos/search", {
            "keyword": kw,
            "page": page,
            "limit": SEARCH_LIMIT
        })
        data = res.get("content") or {}
        return self._page_form(self._to_items(data), page)

    def _brand_head(self):
        host = self._get_host()
        host = host.replace("https://", "")
        host = host.replace("http://", "")
        return [
            "影视官方交流群：@channel",
            "当前主站：" + host,
            "━" * 28,
            "━" * 7
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("片名：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        lines.append("━" * 7)
        lines.append("影视 | TG群: @channel")
        return "\n".join(lines)

    def _related(self, vid):
        try:
            res = self._api_get("/videos/related", {
                "page": 1,
                "id": vid
            })
        except Exception:
            return []
        rows = self._extract_rows(res.get("content") or {})
        out = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            rid = item.get("video_id") or item.get("id") or ""
            if not rid:
                continue
            title = item.get("title") or item.get("name") or rid
            out.append((str(rid), str(title)))
        return out

    def _detail(self, raw_id):
        raw = str(raw_id or "").strip()
        if not raw:
            return {"list": [], "msg": "缺少影片 ID"}
        parts = raw.split("@@")
        vid = parts[0]
        ref_title = unquote(parts[1]) if len(parts) > 1 else ""
        ref_poster = unquote(parts[2]) if len(parts) > 2 else ""
        ref_duration = unquote(parts[3]) if len(parts) > 3 else ""
        if not vid:
            return {"list": [], "msg": "缺少影片 ID"}
        res = self._api_get("/videos/detail", {"id": vid})
        c = res.get("content") or {}
        if not isinstance(c, dict):
            c = {}
        name = str(c.get("title") or ref_title or vid)
        poster = str(c.get("video_img") or ref_poster or "")
        cat_list = []
        cats = c.get("categories")
        if isinstance(cats, list):
            for cat in cats:
                if isinstance(cat, dict) and cat.get("title"):
                    cat_list.append(str(cat.get("title")).strip())
        if c.get("duration"):
            duration = self._fmt_time(c.get("duration"))
        else:
            duration = ref_duration
        year = ""
        if c.get("post_date"):
            year = str(c.get("post_date"))[:4]
        if not c and not ref_title and not ref_poster:
            return {"list": [], "msg": "详情未返回"}
        recs = self._related(vid)
        rec_names = []
        for rec_vid, rec_title in recs:
            rec_names.append(rec_title)
        type_name = "、".join(cat_list)
        content = self._brand_content(name, type_name, vid, rec_names)
        episodes = []
        episodes.append("正片$" + vid)
        for rec_vid, rec_title in recs:
            ep_name = re.sub(r"[$#]", "", rec_title).strip()
            if not ep_name:
                continue
            ep_value = rec_vid + "@@@" + ep_name
            episodes.append(ep_name + "$" + ep_value)
        vod = {
            "vod_id": raw,
            "vod_name": name,
            "vod_pic": self._poster_url(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_remarks": format_remarks("影视", duration),
            "vod_year": year,
            "vod_type": ",".join(cat_list),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": content,
            "vod_play_from": LINE_MAIN,
            "vod_play_url": "#".join(episodes),
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO
            }
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        return {**responses[0], "list": [item for response in responses for item in response["list"]]}

    def _parse_int_prefix(self, text):
        m = re.match(r"\s*([+-]?\d+)", str(text or ""))
        if not m:
            return None
        try:
            return int(m.group(1))
        except Exception:
            return None

    def _raw_m3u8(self, vid):
        n = self._parse_int_prefix(vid)
        if n is None:
            if len(vid) > 3:
                base = vid[:len(vid) - 3] + "000"
            else:
                base = "000"
        else:
            base = str((n // 1000) * 1000)
        return "https://delivery.douyinpaly.com/hls/contents/videos/" + base + "/" + vid + "/" + vid + ".mp4/index.m3u8"

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if "@@@" in raw:
            raw = raw.split("@@@", 1)[0]
        vid = raw
        if not vid:
            return {"parse": 0, "msg": "缺少影片 ID"}
        url = self._raw_m3u8(vid)
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": self._ua
            }
        }

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return [502, "text/plain", b"proxy fetch failed"]
        if resp.get("error"):
            return [502, "text/plain", b"proxy fetch failed"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, "text/plain", b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = _maybe_decompress(raw, resp.get("headers") or {})
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = _mime_of(raw)
        if not mime:
            return [404, "text/plain", b"bad image magic"]
        return [200, mime, raw]

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def destroy(self):
        return None

