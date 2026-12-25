# 禁果短剧 FongMi 爬虫 v1.1.1（Rocky，2026-12-05）
import gzip
import json
import re
import secrets
import time
import urllib.parse
from urllib.parse import urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 24

COUNT_PATTERN = re.compile(
    r"(共\s*\d+\s*(集|首|部|个|条|话|片段)|全\s*\d+\s*(集|部)|解析汇聚)"
)


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    HOST = "https://jinguoduanju.app"
    UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
    CLASSES = [
        ("latest", "最新上线"), ("heat", "热度排行"), ("landing", "精选推荐"), ("nav_2", "全部短剧"),
        ("nav_7", "原创精品"), ("nav_3", "单体作品"), ("nav_6", "动漫改编"), ("nav_5", "影视改编"),
    ]
    CLASS_FILTERS = [
        {"key": "sort", "name": "排序", "init": "", "value": [
            {"n": "最新", "v": "latest"}, {"n": "最热", "v": "heat"},
        ]},
        {"key": "length", "name": "集数", "init": "", "value": [
            {"n": "全部", "v": ""}, {"n": "多集", "v": "multi"}, {"n": "单集", "v": "single"},
        ]},
        {"key": "tag", "name": "题材标签", "init": "", "value": [
            {"n": "全部", "v": ""}, {"n": "魔改", "v": "魔改"}, {"n": "都市", "v": "都市"},
            {"n": "职场", "v": "职场"}, {"n": "奇幻", "v": "奇幻"}, {"n": "古装", "v": "古装"}, {"n": "动漫", "v": "动漫"},
        ]},
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "禁果短剧"
        self.siteUrl = self.HOST
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.token = ""
        self.token_ts = 0
        self.device = ""
        self.landing_cache = None
        self.options = {}

    def init(self, extend=""):
        self.siteUrl = self.HOST
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        self.token = ""
        self.token_ts = 0
        self.device = secrets.token_hex(16)
        self.landing_cache = None
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _decode(self, raw, headers):
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        raw = raw or b""
        enc = ""
        if isinstance(headers, dict):
            enc = headers.get("Content-Encoding") or headers.get("content-encoding") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw and (str(enc).lower() == "gzip" or raw[:2] == b"\x1f\x8b"):
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return raw.decode("utf-8", "replace") if raw else ""

    def _fetch(self, url, method="GET", body=None, token=""):
        headers = {
            "User-Agent": self.UA,
            "Referer": self.siteUrl + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip",
        }
        if token:
            headers["Authorization"] = "Bearer " + token
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        if method == "POST":
            options["method"] = "POST"
            options["body"] = json.dumps(body or {})
            headers["Content-Type"] = "application/json;charset=UTF-8"
        for attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception:
                resp = None
            if isinstance(resp, dict) and not resp.get("error"):
                code = int(resp.get("code") or 0)
                return code, self._decode(resp.get("content"), resp.get("headers"))
            if attempt == 0:
                self.net.sleep(500)
        return 0, ""

    def _ensure_token(self):
        now = time.time()
        if self.token and now - self.token_ts < 3600:
            return self.token
        status, text = self._fetch(self.siteUrl + "/api/v1/auth/device", method="POST",
                                   body={"deviceId": "h5:" + self.device, "channelCode": "", "attributionToken": ""})
        tok = ""
        if text:
            try:
                d = json.loads(text)
                if isinstance(d, dict) and d.get("token"):
                    tok = str(d["token"]).strip()
            except Exception:
                pass
        if tok:
            self.token = tok
            self.token_ts = now
        return tok

    def _api_get(self, path, query=None, retry=False):
        tok = self._ensure_token()
        parts = []
        if query:
            for k, v in query.items():
                if v is not None and str(v) != "":
                    parts.append(urllib.parse.quote(str(k), safe="") + "=" + urllib.parse.quote(str(v), safe=""))
        url = self.siteUrl + "/api/v1" + path + (("?" + "&".join(parts)) if parts else "")
        status, text = self._fetch(url, token=tok)
        if status == 401 and not retry:
            self.token = ""
            self.token_ts = 0
            return self._api_get(path, query, retry=True)
        if not text:
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    def _fix_cover(self, u):
        raw = str(u or "").strip()
        if not raw:
            return ""
        if re.match(r"^https?://", raw, re.I):
            return raw
        if raw.startswith("//"):
            return "https:" + raw
        return self.siteUrl + "/" + raw.lstrip("/")

    def _card(self, it):
        if not isinstance(it, dict):
            return None
        vid = str(it.get("id") or "").strip()
        if not vid:
            return None
        title = str(it.get("title") or vid).strip()
        cover = self._fix_cover(it.get("coverUrl") or it.get("cover"))
        parts = []
        if it.get("episodeCount"):
            parts.append("全" + str(it.get("episodeCount")) + "集")
        tags = it.get("tags") if isinstance(it.get("tags"), list) else []
        if tags:
            parts.append(" · ".join(str(t) for t in tags[:2]))
        meta = " · ".join(parts) if parts else "连载中"
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_remarks": format_remarks(self.brandName, meta),
            "style": {"type": "rect", "ratio": 0.56},
        }

    def _card_list(self, arr):
        out = []
        if isinstance(arr, list):
            for it in arr:
                card = self._card(it)
                if card:
                    out.append(card)
        return out

    def _landing_all(self):
        if self.landing_cache is not None:
            return self.landing_cache
        data = self._api_get("/landing")
        all_items = []
        if isinstance(data, dict):
            if isinstance(data.get("dramas"), list):
                all_items = data["dramas"]
        elif isinstance(data, list):
            all_items = data
        self.landing_cache = all_items
        return all_items

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _page_slice(self, all_items, page):
        total = len(all_items)
        if total == 0:
            return self._empty(page)
        start = (page - 1) * PAGE_SIZE
        items = self._card_list(all_items[start:start + PAGE_SIZE])
        if not items:
            return self._empty(page)
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name} for cid, name in self.CLASSES]
        result = {"class": classes}
        if filter:
            result["filters"] = dict((cid, self.CLASS_FILTERS) for cid, _ in self.CLASSES)
        return result

    def homeVideoContent(self):
        return {"list": self._card_list(self._landing_all()[:PAGE_SIZE])}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        slug = str(tid or "latest").strip()
        if slug == "landing":
            return self._page_slice(self._landing_all(), page)
        ext = extend if isinstance(extend, dict) else {}
        q = {"sort": str(ext.get("sort") or ("heat" if slug == "heat" else "latest"))}
        if slug.startswith("nav_"):
            q["navigationId"] = slug.split("_")[1]
        if ext.get("length"):
            q["length"] = str(ext["length"])
        data = self._api_get("/dramas", q)
        all_items = data if isinstance(data, list) else []
        tag_filter = str(ext.get("tag") or "").strip()
        if tag_filter:
            filtered = []
            for it in all_items:
                tags = it.get("tags") if isinstance(it, dict) and isinstance(it.get("tags"), list) else []
                if tag_filter in [str(t) for t in tags]:
                    filtered.append(it)
            all_items = filtered
        return self._page_slice(all_items, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        if not str(key or "").strip():
            return self._empty(page)
        data = self._api_get("/dramas", {"sort": "latest", "q": str(key)})
        all_items = data if isinstance(data, list) else []
        return self._page_slice(all_items, page)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _clean_intro(self, raw):
        kept = []
        for line in str(raw or "").split("\n"):
            text = re.sub(r"\s+", " ", line).strip()
            if not text:
                continue
            if "导演" in text:
                continue
            if COUNT_PATTERN.search(text):
                continue
            kept.append(text)
        body = " ".join(kept).strip()
        if not body:
            return ""
        if "导演" in body or COUNT_PATTERN.search(body):
            return ""
        return body

    def _structured_body(self, title, category, source_name, number, related_names):
        segments = []
        segments.append("标题：" + self._summary_field(title))
        if category:
            segments.append("分类：" + self._summary_field(category))
        segments.append("片源：" + self._summary_field(source_name))
        segments.append("编号：" + self._summary_field(number))
        if related_names:
            names = [self._summary_field(name) for name in related_names[:6]]
            names = [name for name in names if name]
            if names:
                segments.append("相关推荐：" + "、".join(names))
        kept = []
        for seg in segments:
            if COUNT_PATTERN.search(seg):
                continue
            kept.append(seg)
        body = " · ".join(kept)
        if "导演" in body or COUNT_PATTERN.search(body):
            return ""
        return body

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise ValueError("empty video id")
        tok = self._ensure_token()
        url = self.siteUrl + "/api/v1/dramas/" + urllib.parse.quote(vid, safe="")
        status, text = self._fetch(url, token=tok)
        if status == 401:
            self.token = ""
            self.token_ts = 0
            tok = self._ensure_token()
            status, text = self._fetch(url, token=tok)
        data = None
        if text:
            try:
                data = json.loads(text)
            except Exception:
                data = None
        if status == 404:
            raise ValueError("未找到该视频")
        if not isinstance(data, dict):
            raise RuntimeError("详情接口异常：HTTP %s" % status)
        drama = data.get("drama") if isinstance(data.get("drama"), dict) else {}
        if not drama:
            raise ValueError("未找到该视频")
        eps = data.get("episodes") if isinstance(data.get("episodes"), list) else []
        title = str(drama.get("title") or vid).strip()
        cover = self._fix_cover(drama.get("coverUrl") or drama.get("cover"))
        tags = [str(t) for t in drama.get("tags")] if isinstance(drama.get("tags"), list) else []
        desc = str(data.get("description") or drama.get("description") or "")
        episodes = []
        for i, ep in enumerate(eps):
            if not isinstance(ep, dict):
                continue
            n = str(ep.get("number") or (i + 1)).strip()
            ep_id = str(ep.get("id") or "").strip()
            t_name = str(ep.get("title") or ("第" + n + "集")).strip().replace("$", "").replace("#", "")
            if not t_name:
                t_name = "第" + n + "集"
            val = json.dumps({"dramaId": vid, "epNum": n, "epId": ep_id}, ensure_ascii=False)
            episodes.append(t_name + "$" + val)
        if not episodes:
            raise RuntimeError("详情无选集，接口异常")
        content_lines = self._brand_block()
        body = self._clean_intro(desc)
        if not body:
            body = self._structured_body(title, "、".join(tags[:3]) if tags else "", self.lineName, vid, [])
        if body:
            content_lines.append(body)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(self.brandName, "全" + str(len(episodes)) + "集"),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": "\n".join(content_lines),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes),
            "style": {"type": "rect", "ratio": 0.56},
        }
        if tags:
            vod["type_name"] = tags[0]
            vod["vod_tag"] = tags[0]
            vod["vod_class"] = ",".join(tags)
        return {"list": [vod]}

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

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "playUrl": "", "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        drama_id = ""
        ep_num = "1"
        ep_id = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                drama_id = str(data.get("dramaId") or "").split(":")[0]
                ep_num = str(data.get("epNum") or "1")
                ep_id = str(data.get("epId") or "")
        except Exception:
            pass
        headers = {"User-Agent": self.UA, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        if not drama_id:
            return {"parse": 1, "playUrl": "", "url": "", "header": headers}
        if not ep_id:
            data = self._api_get("/dramas/" + urllib.parse.quote(drama_id, safe=""))
            eps = data.get("episodes") if isinstance(data, dict) and isinstance(data.get("episodes"), list) else []
            for ep in eps:
                if isinstance(ep, dict) and (str(ep.get("number") or "") == ep_num or str(ep.get("id") or "") == ep_num):
                    ep_id = str(ep.get("id") or "")
                    break
            if not ep_id and eps and isinstance(eps[0], dict):
                ep_id = str(eps[0].get("id") or "")
        video_url = ""
        if ep_id:
            play = self._api_get("/episodes/" + urllib.parse.quote(ep_id, safe="") + "/play")
            if isinstance(play, dict):
                video_url = str(play.get("videoUrl") or "").strip()
        if not video_url:
            return {"parse": 1, "playUrl": "", "url": "", "header": headers}
        if re.search(r"\.mp4($|\?)", video_url, re.I):
            return self._play_result(video_url, headers)
        return self._play_result(video_url, headers)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

