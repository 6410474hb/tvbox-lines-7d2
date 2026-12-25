# coding: utf-8
#小迷弟

from base.spider import Spider as BaseSpider
import json
import re
import time
import urllib.parse

try:
    import ssl
    import http.cookiejar
    import urllib.request
    _HAS_URLLIB = True
except Exception:
    _HAS_URLLIB = False

UA = ("Mozilla/5.0 (Linux; Android 14; 22127RK46C) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

FILTERS = {
    "day": "Day",
    "week": "Week",
    "month": "Month",
    "all": "All",
    "rising": "Rising",
}

CLASSES = [
    {"type_id": "day", "type_name": "今日热门"},
    {"type_id": "week", "type_name": "本周热门"},
    {"type_id": "month", "type_name": "本月热门"},
    {"type_id": "all", "type_name": "最热总榜"},
    {"type_id": "rising", "type_name": "上升榜"},
    {"type_id": "video", "type_name": "视频"},
    {"type_id": "random", "type_name": "随机"},
    {"type_id": "tags", "type_name": "标签"},
    {"type_id": "models", "type_name": "模特"},
]


def _clean(text, limit=120):
    text = re.sub(r"<[^>]+>", "", str(text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _dur(sec):
    try:
        sec = int(sec or 0)
    except Exception:
        return ""
    if sec <= 0:
        return ""
    if sec >= 3600:
        return "%d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)
    return "%d:%02d" % (sec // 60, sec % 60)


def _big(num):
    try:
        num = float(num or 0)
    except Exception:
        return "0"
    if num >= 100000000:
        return "%.1f亿" % (num / 100000000.0)
    if num >= 10000:
        return "%.1f万" % (num / 10000.0)
    return "%d" % num


class Spider(BaseSpider):
    def __init__(self):
        self.api = "https://api.leakgallery.com/"
        self.cdn = "https://cdn.leakgallery.com/"
        self.host = "https://leakgallery.com"
        self.token = ""
        self.token_ts = 0
        self.cache = {}
        self.jar = None
        self.opener = None
        self.session_warm = False

    def init(self, extend=""):
        self.extend = extend or ""
        return

    def getName(self):
        return "LeakGallery"

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8|webm|mov)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.cache.clear()
        self.jar = None
        self.opener = None

    # ---------------- HTTP 通道 ----------------
    def _headers(self, ref=None, json_body=False, extra=None):
        h = {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Origin": self.host,
            "Referer": ref or (self.host + "/zh/"),
        }
        if self.token:
            h["X-App-Token"] = self.token
        if json_body:
            h["Content-Type"] = "application/json;charset=UTF-8"
        if extra:
            h.update(extra)
        return h

    def _py_opener(self):
        """标准库兜底客户端：自建 cookie 会话（部分壳的 fetch 不保存 Set-Cookie）。"""
        if self.opener is not None or not _HAS_URLLIB:
            return self.opener
        try:
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            self.jar = http.cookiejar.CookieJar()
            self.opener = urllib.request.build_opener(
                urllib.request.HTTPSHandler(context=ctx),
                urllib.request.HTTPCookieProcessor(self.jar),
            )
        except Exception:
            self.opener = None
        return self.opener

    def _py_request(self, url, headers=None, data=None, timeout=25):
        opener = self._py_opener()
        if opener is None:
            return None
        h = dict(headers or {})
        h.setdefault("Accept-Encoding", "gzip")
        if isinstance(data, str):
            data = data.encode("utf-8")
        try:
            req = urllib.request.Request(url, data=data)
            for key, value in h.items():
                req.add_header(key, value)
            resp = opener.open(req, timeout=timeout)
            raw = resp.read()
            if "gzip" in str(resp.headers.get("Content-Encoding") or "").lower():
                try:
                    import gzip
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            try:
                return raw.decode("utf-8", "replace")
            except Exception:
                return str(raw)
        except Exception:
            return None

    def _raw(self, url, headers=None, data=None):
        """先走壳的 fetch/post，拿不到有效内容再走标准库会话。"""
        text = None
        try:
            if data is None:
                text = self.fetch(url, headers=headers)
            else:
                text = self.post(url, data=data, headers=headers)
        except Exception:
            text = None
        if isinstance(text, bytes):
            try:
                text = text.decode("utf-8", "replace")
            except Exception:
                text = ""
        if text and str(text).strip()[:1] in ("{", "["):
            return str(text)
        return self._py_request(url, headers=headers, data=data)

    def _bootstrap(self, force=False):
        """建立会话并取 APP_TOKEN（30 分钟内复用）。"""
        if self.token and not force and time.time() - self.token_ts < 1800:
            return
        # 先备好 DDOS-Guard 会话（91 字节请求，几乎无成本），首页失败时可直接走会话通道
        self._warm_session()
        try:
            html = self._raw(self.host + "/zh", headers={
                "User-Agent": UA,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Referer": self.host + "/",
            })
            m = re.search(r'<script id="ng-state" type="application/json">(.*?)</script>', str(html or ""), re.S)
            if m:
                state = json.loads(m.group(1))
                token = state.get("APP_TOKEN") or ""
                if token:
                    self.token = token
                    self.token_ts = time.time()
                    return
        except Exception:
            pass
        self.token_ts = time.time()

    def _json(self, text):
        if isinstance(text, (dict, list)):
            return text
        text = str(text or "").strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    def _warm_session(self, force=False):
        """访问一次 robots.txt（91 字节）建立 DDOS-Guard 会话：
        服务端会在任意 2xx 响应上下发 __ddg1_ / __ddgid_ 等 cookie，有效期约一年。
        只在壳的 fetch 拿不到数据（403/空）时才需要。"""
        if self.session_warm and not force:
            return
        if force:
            self.jar = None
            self.opener = None
        self.session_warm = True
        self._py_request(self.host + "/robots.txt", headers={
            "User-Agent": UA,
            "Accept": "text/plain,*/*",
        })

    def _call(self, path, params=None, body=None, ref=None):
        self._bootstrap()
        url = self.api + path.lstrip("/")
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        payload = json.dumps(body, ensure_ascii=False) if body is not None else None
        headers = self._headers(ref, json_body=body is not None)
        for attempt in (0, 1, 2):
            text = self._raw(url, headers=headers, data=payload)
            data = self._json(text)
            if data is not None:
                return data
            # 403 / 空响应：DDOS-Guard 会话失效，重建 cookie（必要时重取 token）后重试
            if attempt == 0:
                self._warm_session()
            elif attempt == 1:
                self._warm_session(force=True)
                if not self.token:
                    self._bootstrap(force=True)
            headers = self._headers(ref, json_body=body is not None)
        return None

    def _cache_get(self, key, ttl=180):
        item = self.cache.get(key)
        if item and time.time() - item[0] < ttl:
            return item[1]
        return None

    def _cache_put(self, key, value):
        self.cache[key] = (time.time(), value)
        if len(self.cache) > 240:
            self.cache.clear()
            self.cache[key] = (time.time(), value)

    def _abs(self, path):
        path = str(path or "").strip()
        if not path:
            return ""
        if path.startswith(("http://", "https://")):
            return path
        return self.cdn + path.lstrip("/")

    # ---------------- 数据整形 ----------------
    def _row(self, item):
        if not isinstance(item, dict):
            return None
        identity = item.get("id")
        if not identity:
            return None
        profile = item.get("profile") if isinstance(item.get("profile"), dict) else {}
        username = profile.get("username") or ""
        title = _clean(item.get("caption_title"), 90) or ("%s #%s" % (username, identity))
        pic = self._abs(item.get("thumbnail_path") or item.get("file_path"))
        duration = _dur(item.get("duration"))
        if item.get("is_video"):
            remark = ("视频 " + duration).strip() if duration else "视频"
        else:
            remark = "图集"
        if username:
            remark = "%s · %s" % (username, remark)
        return {
            "vod_id": str(identity),
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remark,
            "vod_year": "",
            "vod_content": _clean(item.get("caption_description"), 300),
        }

    def _rows(self, items):
        rows, seen = [], set()
        for item in items or []:
            row = self._row(item)
            if not row or row["vod_id"] in seen:
                continue
            seen.add(row["vod_id"])
            rows.append(row)
        return rows

    def _page(self, rows, page, size=40):
        has_next = len(rows) >= 20
        return {
            "page": page,
            "pagecount": page + 1 if has_next else page,
            "limit": size,
            "total": (page - 1) * size + len(rows) + (size if has_next else 0),
            "list": rows,
        }

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        return {
            "class": [{"type_id": c["type_id"], "type_name": c["type_name"]} for c in CLASSES],
            "filters": {},
            "list": [],
        }

    def homeVideoContent(self):
        cached = self._cache_get("home", 120)
        if cached is not None:
            return cached
        # 首屏先用免鉴权的「最赞榜」，不必等 token/会话，进源更快
        rows = []
        try:
            data = self._json(self._raw(self.api + "most-liked", headers=self._headers()))
            if isinstance(data, list):
                rows = self._rows(data)[:30]
        except Exception:
            rows = []
        if not rows:
            data = self._call("popular/media/Day/1")
            rows = self._rows(data)[:30] if isinstance(data, list) else []
        result = {"list": rows}
        if rows:
            self._cache_put("home", result)
        return result

    # ---------------- 分类 ----------------
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "").strip()
        try:
            page = max(1, int(pg))
        except Exception:
            page = 1

        if tid == "tags":
            return self._tags_page(page)
        if tid == "models":
            return self._models_page(page)
        if tid.startswith("tag:"):
            return self._tag_media(urllib.parse.unquote(tid[4:]), page)
        if tid.startswith("mdl:"):
            return self._model_media(urllib.parse.unquote(tid[4:]), page)
        if tid == "random":
            return self._random_page()
        if tid == "video":
            return self._video_page()

        key = "cat|%s|%d" % (tid, page)
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        name = FILTERS.get(tid, "All")
        data = self._call("popular/media/%s/%d" % (name, page))
        rows = self._rows(data) if isinstance(data, list) else []
        result = self._page(rows, page)
        self._cache_put(key, result)
        return result

    def _tags_page(self, page):
        data = self._cache_get("tags", 3600)
        if data is None:
            data = self._call("tag") or []
            self._cache_put("tags", data)
        rows = []
        for tag in data if isinstance(data, list) else []:
            if not isinstance(tag, dict) or not tag.get("slug"):
                continue
            rows.append({
                "vod_id": "tag:" + str(tag.get("slug")),
                "vod_name": str(tag.get("slug")).replace("-", " ").title(),
                "vod_pic": self._abs(tag.get("cover")),
                "vod_tag": "folder",
                "vod_remarks": "%s · %s" % (tag.get("family") or "标签", _big(tag.get("media_count"))),
            })
        return {"page": page, "pagecount": 1, "limit": len(rows), "total": len(rows), "list": rows}

    def _models_page(self, page):
        key = "models|%d" % page
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        data = self._call("popular/newest-profiles/%d" % page)
        rows = []
        for item in data if isinstance(data, list) else []:
            if not isinstance(item, dict) or not item.get("username"):
                continue
            rows.append({
                "vod_id": "mdl:" + str(item.get("username")),
                "vod_name": str(item.get("username")),
                "vod_pic": self._abs(item.get("profile_pic") or item.get("banner_pic")),
                "vod_tag": "folder",
                "vod_remarks": "新模特",
            })
        result = self._page(rows, page)
        self._cache_put(key, result)
        return result

    def _tag_media(self, slug, page):
        key = "tagm|%s|%d" % (slug, page)
        cached = self._cache_get(key)
        if cached is not None:
            return cached
        data = self._call("tag/%s/%d" % (urllib.parse.quote(slug), page))
        items = (data.get("items") if isinstance(data, dict) else data) or []
        result = self._page(self._rows(items), page)
        self._cache_put(key, result)
        return result

    def _model_media(self, username, page):
        key = "mm|%s" % username
        cached = self._cache_get(key, 600)
        if cached is not None:
            return cached
        data = self._call("profile/%s" % urllib.parse.quote(username))
        items = (data.get("medias") if isinstance(data, dict) else data) or []
        rows = self._rows(items)
        result = {"page": 1, "pagecount": 1, "limit": len(rows), "total": len(rows), "list": rows}
        if rows:
            self._cache_put(key, result)
        return result

    def _random_page(self):
        data = self._call("random/media")
        rows = self._rows(data) if isinstance(data, list) else []
        return {"page": 1, "pagecount": 1, "limit": len(rows), "total": len(rows), "list": rows}

    def _video_page(self):
        cached = self._cache_get("video", 600)
        if cached is not None:
            return cached
        data = self._call("search/advanced", body={"search": "", "type": "video"})
        items = (data.get("items") if isinstance(data, dict) else []) or []
        rows = self._rows([x for x in items if isinstance(x, dict) and x.get("is_video")])
        result = {"page": 1, "pagecount": 1, "limit": len(rows), "total": len(rows), "list": rows}
        self._cache_put("video", result)
        return result

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        try:
            identity = str(ids[0] if isinstance(ids, (list, tuple)) else ids).strip()
        except Exception:
            identity = ""
        identity = identity.split("$")[-1].strip()
        if not identity.isdigit():
            return {"list": []}
        media_id = int(identity)

        key = "media|%d" % media_id
        item = self._cache_get(key, 600)
        if item is None:
            item = self._call("media/%d" % media_id) or {}
            if isinstance(item, dict) and item.get("id"):
                self._cache_put(key, item)
        if not isinstance(item, dict):
            item = {}

        profile = item.get("profile") if isinstance(item.get("profile"), dict) else {}
        username = profile.get("username") or ""
        title = _clean(item.get("caption_title"), 90)
        file_path = item.get("file_path") or ""
        is_video = bool(item.get("is_video"))
        url = self._abs(file_path)
        thumb = self._abs(item.get("thumbnail_path") or file_path)
        added = str(item.get("added") or "")
        duration = _dur(item.get("duration"))

        lines = []
        if username:
            lines.append("模特：%s" % username)
        if added:
            lines.append("发布：%s" % added)
        stats = []
        if item.get("views_count") is not None:
            stats.append("观看 %s" % _big(item.get("views_count")))
        if item.get("likes_count") is not None:
            stats.append("点赞 %s" % _big(item.get("likes_count")))
        if duration:
            stats.append("时长 %s" % duration)
        if stats:
            lines.append(" · ".join(stats))
        desc = _clean(item.get("caption_description"), 400)
        if desc:
            lines.append(desc)

        detail = {
            "vod_id": str(media_id),
            "vod_name": title or ("%s #%d" % (username, media_id) if username else "#%d" % media_id),
            "vod_pic": thumb or url,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": ("视频 " + duration).strip() if is_video else "图集",
            "vod_actor": username,
            "vod_director": "LeakGallery",
            "vod_content": "\n".join(lines),
            "vod_play_from": "",
            "vod_play_url": "",
        }

        if not url:
            detail["vod_remarks"] = "无媒体源"
            return {"list": [detail]}

        if is_video:
            detail["vod_play_from"] = "视频"
            detail["vod_play_url"] = "正片$" + url
        else:
            detail["vod_play_from"] = "图集"
            detail["vod_play_url"] = "原图$pics://" + url

        return {"list": [detail]}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        if "$" in raw:
            raw = raw.split("$")[-1].strip()
        if raw.startswith("pics://"):
            return {"parse": 0, "playUrl": "", "url": raw, "header": ""}
        if raw.startswith(("http://", "https://")):
            return {"parse": 0, "playUrl": "", "url": raw,
                    "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        return {"parse": 0, "playUrl": "", "url": "", "header": "", "error": "无法识别的播放地址"}

    # ---------------- 搜索（模特） ----------------
    def searchContent(self, key, quick, pg="1"):
        word = str(key or "").strip()
        if not word:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 0, "total": 0}
        data = self._call("search?limit=20", body={"search": word})
        rows = []
        for model in data if isinstance(data, list) else []:
            if not isinstance(model, dict) or not model.get("username"):
                continue
            rows.append({
                "vod_id": "mdl:" + str(model.get("username")),
                "vod_name": str(model.get("username")),
                "vod_pic": self._abs(model.get("profile_pic") or model.get("banner_pic")),
                "vod_tag": "folder",
                "vod_remarks": "模特 · 观看 %s" % _big(model.get("all_time_views")),
            })
        return {"page": 1, "pagecount": 1, "limit": len(rows), "total": len(rows), "list": rows}

    # ---------------- 本地代理 ----------------
    def localProxy(self, param):
        return None
