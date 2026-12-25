# NudiTok FongMi 爬虫 v1.0.0（Pax，2026-12-07）

import gzip
import json
import random
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://nuditok.com"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ASPECT = 0.5625
PAGE_SIZE = 20
TIMEOUT_MS = 8000
RETRY_CODES = [
    451,
    403,
    429,
]
BAR28 = "━" * 28
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
LINE_NAME = "正片"
TOP_TAGS = [
    "amateur",
    "nsfw",
    "solo",
    "brunette",
    "explicit",
    "nude",
    "blonde",
    "tease",
    "sexy",
    "bigass",
    "shavedpussy",
    "petite",
    "naked",
    "pov",
    "cam",
    "bigboobs",
    "naturalbigtits",
    "tattoo",
    "stripping",
    "smalltits",
]
FULL_HASH_RE = re.compile(r"^[0-9a-f]{16}$")
SHORT_HASH_RE = re.compile(r"^[0-9A-Za-z]{4}$")


def _text(raw):
    if raw is None:
        return ""
    text = str(raw)
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&nbsp;", " ")
    return text.strip()


def _is_clean(text):
    return "导演" not in (text or "")


def _clean_ep_name(text):
    name = _text(text)
    name = re.sub(r"[\r\n\t]+", " ", name)
    name = name.replace("$", "")
    name = name.replace("#", "")
    name = re.sub(r"\s+", " ", name).strip()
    return name[:60]


def _fold_one_line(text):
    text = _text(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _img_mime(raw):
    if raw[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if raw[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _clean_title(video):
    desc = _fold_one_line(video.get("description") or "")
    title = desc
    idx = desc.find(" #")
    if idx >= 0:
        title = desc[:idx].strip()
    if not title:
        username = _text(video.get("username") or "")
        if username:
            title = "@" + username
    if not title:
        title = "NudiTok"
    return title[:80]


def _format_duration(seconds):
    try:
        total = int(round(float(seconds or 0)))
    except Exception:
        total = 0
    if total < 0:
        total = 0
    minutes = total // 60
    secs = total % 60
    return "%d:%02d" % (minutes, secs)


def _format_remarks(video):
    dur = _format_duration(video.get("duration"))
    likes = video.get("likes")
    if likes is None:
        likes = 0
    try:
        likes = int(likes)
    except Exception:
        likes = 0
    return "%s · %d赞" % (dur, likes)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self._feed_seed = None
        self._cursors = {}
        self._search_slug = ""
        self._search_key = ""

    def init(self, extend=""):
        ext = (extend or "").strip()
        if not ext:
            return
        host = ""
        if ext.startswith("{"):
            try:
                data = json.loads(ext)
                if isinstance(data, dict):
                    host = str(data.get("host") or "").strip()
            except Exception:
                host = ""
        elif ext.startswith("http"):
            host = ext
        if host:
            self.host = host.rstrip("/")
        return

    def isVideoFormat(self, url):
        url = (url or "").lower()
        for ext in (".m3u8", ".mp4", ".flv", ".ts"):
            if ext in url:
                return True
        return False

    def manualVideoCheck(self):
        return True

    def _headers(self, referer=""):
        return {
            "User-Agent": USER_AGENT,
            "Referer": referer or (self.host + "/"),
            "Accept": "application/json, */*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def _get_json(self, path):
        url = self.host + path
        data = self.net.json(url, {
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
        })
        return data

    def _post_json(self, path, body):
        url = self.host + path
        data = self.net.json(url, {
            "method": "POST",
            "postType": "json",
            "data": body,
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
        })
        return data

    def _fetch_bytes(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        options = {
            "headers": {
                "User-Agent": USER_AGENT,
                "Referer": ref,
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "Connection": "keep-alive",
            },
            "timeout": timeout,
            "buffer": 3,
        }
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self.net.req(url, options)
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            code = int(resp.get("code", 0) or 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            if code == 200:
                return raw
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _abs(self, url):
        url = (url or "").strip()
        if not url:
            return ""
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        return url

    def _pic(self, url):
        url = self._abs(url)
        if not url:
            return ""
        return self.proxyUrl({
            "type": "img",
            "url": url,
        })

    def _seed(self):
        if self._feed_seed is None:
            self._feed_seed = random.randint(0, 2147483647)
        return self._feed_seed

    def _card(self, video):
        if not isinstance(video, dict):
            return None
        vid = str(video.get("hash") or "").strip()
        if not vid:
            return None
        title = _clean_title(video)
        poster = str(video.get("preview_url") or video.get("cover_url") or "")
        poster = poster.strip()
        item = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_remarks": _format_remarks(video),
            "style": {
                "type": "rect",
                "ratio": ASPECT,
            },
        }
        return item

    def _cards(self, videos):
        items = []
        for video in videos or []:
            item = self._card(video)
            if item:
                items.append(item)
        return items

    def _feed_page(self, page):
        offset = (page - 1) * PAGE_SIZE
        body = {
            "offset": offset,
            "limit": PAGE_SIZE,
            "exclude_ids": [],
            "mode": "foryou",
            "seed": self._seed(),
            "exclude_frozen": True,
        }
        data = self._post_json("/api/v1/videos/feed", body)
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            return [], False
        videos = inner.get("videos") or []
        has_more = bool(inner.get("has_more"))
        return videos, has_more

    def _tag_page(self, slug, page):
        offset = (page - 1) * PAGE_SIZE
        path = "/api/v1/tags/%s/videos?offset=%d&limit=%d" % (
            urllib.parse.quote(slug, safe=""),
            offset,
            PAGE_SIZE,
        )
        data = self._get_json(path)
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            return [], False
        videos = inner.get("videos") or []
        has_more = bool(inner.get("has_more"))
        return videos, has_more

    def _trending_page(self, kind, page):
        if kind == "today":
            base = "/api/v1/videos/trending/today"
        elif kind == "week":
            base = "/api/v1/videos/trending/this-week"
        else:
            base = "/api/v1/videos/trending"
        cursor = ""
        if page > 1:
            cursor = str(self._cursors.get((kind, page)) or "")
        path = base + "?per_page=%d" % PAGE_SIZE
        if cursor:
            path = path + "&cursor=" + urllib.parse.quote(cursor, safe="")
        data = self._get_json(path)
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            return [], False
        videos = inner.get("videos") or []
        next_cursor = inner.get("next_cursor") or ""
        has_more = bool(inner.get("has_more"))
        if next_cursor:
            self._cursors[(kind, page + 1)] = str(next_cursor)
        return videos, has_more

    def _to_page(self, pg):
        try:
            value = int(pg)
        except Exception:
            return 1
        if value < 1:
            return 1
        return value

    def _page_meta(self, pg, items, has_more=None):
        if has_more is None:
            if len(items) >= PAGE_SIZE:
                pagecount = pg + 1
            else:
                pagecount = pg
        else:
            if has_more:
                pagecount = pg + 1
            else:
                pagecount = pg
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = 0
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _build_summary(self, title, category, line_name, vid, related, synopsis):
        lines = []
        lines.append("影视交流群: @channel")
        lines.append("当前主站: " + self.host)
        lines.append(BAR28)
        body = ""
        if synopsis:
            body = _fold_one_line(synopsis)
        if body and _is_clean(body):
            lines.append(body)
        else:
            lines.append("标题：" + title)
            lines.append("分类：" + category)
            lines.append("片源：" + line_name)
            lines.append("编号：" + vid)
            if related:
                shown = related[:6]
                names = []
                for r in shown:
                    name = _clean_ep_name(_clean_title(r))
                    if name:
                        names.append(name)
                if names:
                    lines.append("相关推荐：" + "、".join(names))
        return "\n".join(lines)

    def _related(self, video):
        username = str(video.get("username") or "").strip()
        own_hash = str(video.get("hash") or "").strip()
        related = []
        if username:
            try:
                path = "/api/v1/users/%s/videos" % urllib.parse.quote(username, safe="")
                data = self._get_json(path)
                inner = data.get("data") if isinstance(data, dict) else None
                if isinstance(inner, dict):
                    videos = inner.get("videos") or []
                    for v in videos:
                        if not isinstance(v, dict):
                            continue
                        h = str(v.get("hash") or "").strip()
                        if not h or h == own_hash:
                            continue
                        related.append(v)
            except Exception:
                related = []
        if not related:
            tags = video.get("tags") or []
            if tags:
                slug = str(tags[0]).strip()
                if slug:
                    try:
                        videos, has_more = self._tag_page(slug, 1)
                        for v in videos:
                            if not isinstance(v, dict):
                                continue
                            h = str(v.get("hash") or "").strip()
                            if not h or h == own_hash:
                                continue
                            related.append(v)
                    except Exception:
                        pass
        return related[:12]

    def _detail(self, vid):
        vid = str(vid or "").strip()
        if not vid:
            raise ValueError("缺少视频编号")
        path = "/api/v1/videos/%s" % urllib.parse.quote(vid, safe="")
        data = self._get_json(path)
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            raise ValueError("未找到该影片")
        video = inner
        title = _clean_title(video)
        poster = str(video.get("preview_url") or video.get("cover_url") or "")
        poster = poster.strip()
        video_url = str(video.get("video_url") or "").strip()
        if not video_url:
            raise ValueError("该影片暂无播放地址")
        username = str(video.get("username") or "").strip()
        tags = video.get("tags") or []
        category = ""
        if tags:
            category = str(tags[0]).strip()
        if not category:
            category = "短视频"
        related = self._related(video)
        related = [r for r in related if _is_clean(_clean_title(r))]
        main_name = _clean_ep_name(title)
        if not main_name:
            main_name = "正片"
        eps = []
        eps.append("%s$%s" % (main_name, video_url))
        for r in related:
            r_title = _clean_ep_name(_clean_title(r))
            if not r_title:
                continue
            r_url = str(r.get("video_url") or "").strip()
            if not r_url:
                continue
            eps.append("%s$%s@@@%s" % (r_title, r_url, r_title))
        synopsis = _fold_one_line(video.get("description") or "")
        summary = self._build_summary(title, category, LINE_NAME, vid, related, synopsis)
        actor_list = []
        if username:
            actor_list.append("@" + username)
        actor_list.append(BRAND_ACTOR)
        vod_actor = "，".join(actor_list)
        item = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": self._abs(poster),
            "vod_background": self._abs(poster),
            "vod_banner": self._abs(poster),
            "vod_actor": vod_actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": _format_remarks(video),
            "vod_content": summary,
            "type_name": category,
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(eps),
        }
        return item

    def homeContent(self, filter):
        classes = []
        classes.append({
            "type_id": "feed_stream",
            "type_name": "🔥 沉浸连刷",
        })
        classes.append({
            "type_id": "trending",
            "type_name": "热门",
        })
        classes.append({
            "type_id": "trending_today",
            "type_name": "今日热门",
        })
        classes.append({
            "type_id": "trending_week",
            "type_name": "本周热门",
        })
        for slug in TOP_TAGS:
            classes.append({
                "type_id": "tag:" + slug,
                "type_name": "#" + slug,
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        videos, has_more = self._feed_page(1)
        items = self._cards(videos)
        meta = self._page_meta(1, items, has_more)
        meta["list"] = items
        return meta

    def categoryContent(self, tid, pg, filter, extend):
        if not isinstance(extend, dict):
            extend = {}
        page = self._to_page(pg)
        tid = str(tid or "")
        videos = []
        has_more = False
        if tid == "feed_stream":
            videos, has_more = self._feed_page(page)
        elif tid == "trending":
            videos, has_more = self._trending_page("all", page)
        elif tid == "trending_today":
            videos, has_more = self._trending_page("today", page)
        elif tid == "trending_week":
            videos, has_more = self._trending_page("week", page)
        elif tid.startswith("tag:"):
            slug = tid[4:]
            if not slug:
                raise ValueError("分类不存在")
            videos, has_more = self._tag_page(slug, page)
        else:
            raise ValueError("分类不存在")
        items = self._cards(videos)
        meta = self._page_meta(page, items, has_more)
        meta["list"] = items
        return meta

    def searchContent(self, key, quick, pg="1"):
        keyword = (key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        page = self._to_page(pg)
        slug = ""
        if page > 1:
            if self._search_key == keyword.lower() and self._search_slug:
                slug = self._search_slug
            elif keyword.lower() in TOP_TAGS:
                slug = keyword.lower()
        if slug:
            videos, has_more = self._tag_page(slug, page)
            items = self._cards(videos)
            meta = self._page_meta(page, items, has_more)
            meta["list"] = items
            return meta
        path = "/api/v1/tags/search?q=" + urllib.parse.quote(keyword, safe="")
        data = self._get_json(path)
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        videos = list(inner.get("videos") or [])
        tags = inner.get("tags") or []
        found = ""
        for t in tags:
            if not isinstance(t, dict):
                continue
            tslug = str(t.get("normalized") or t.get("name") or t.get("slug") or "").strip()
            if tslug and tslug.lower() == keyword.lower():
                found = tslug
                break
        if found:
            self._search_slug = found
            self._search_key = keyword.lower()
            extra, has_more = self._tag_page(found, 1)
            seen = set()
            for v in videos:
                if isinstance(v, dict):
                    seen.add(str(v.get("hash") or ""))
            for v in extra:
                if not isinstance(v, dict):
                    continue
                h = str(v.get("hash") or "")
                if h and h not in seen:
                    seen.add(h)
                    videos.append(v)
            items = self._cards(videos)
            meta = self._page_meta(1, items, has_more)
            meta["list"] = items
            return meta
        items = self._cards(videos)
        meta = self._page_meta(1, items, False)
        meta["list"] = items
        return meta

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        items = []
        for vid in ids:
            try:
                item = self._detail(str(vid))
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e)[:120] or "详情加载失败",
                }
            items.append(item)
        return {
            "list": items,
        }

    def _resolve_by_hash(self, vid, header):
        try:
            path = "/api/v1/videos/%s" % urllib.parse.quote(vid, safe="")
            data = self._get_json(path)
        except Exception as e:
            return {
                "parse": 0,
                "url": "",
                "msg": str(e)[:120] or "视频加载失败",
            }
        inner = data.get("data") if isinstance(data, dict) else None
        if not isinstance(inner, dict):
            return {
                "parse": 0,
                "url": "",
                "msg": "未找到该影片",
            }
        video_url = str(inner.get("video_url") or "").strip()
        if not video_url:
            return {
                "parse": 0,
                "url": "",
                "msg": "该影片暂无播放地址",
            }
        return {
            "parse": 0,
            "url": video_url,
            "header": header,
        }

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if not value:
            return {
                "parse": 0,
                "url": "",
                "msg": "缺少播放地址",
            }
        header = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
        }
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "相关视频编号无效",
                }
            return self._resolve_by_hash(vid, header)
        if "@@@" in value:
            url = value.split("@@@", 1)[0].strip()
            if url.startswith("http"):
                return {
                    "parse": 0,
                    "url": url,
                    "header": header,
                }
            return {
                "parse": 0,
                "url": "",
                "msg": "播放地址无效",
            }
        if value.startswith("http"):
            return {
                "parse": 0,
                "url": value,
                "header": header,
            }
        if FULL_HASH_RE.match(value) or SHORT_HASH_RE.match(value):
            return self._resolve_by_hash(value, header)
        return {
            "parse": 0,
            "url": "",
            "msg": "播放地址无效",
        }

    def proxy(self, params):
        if not isinstance(params, dict):
            return [404, "text/plain", b""]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b""]
        try:
            raw = self._fetch_bytes(url, referer=self.host + "/")
        except Exception:
            return [404, "text/plain", b""]
        if len(raw) > 20971520:
            return [413, "text/plain", b""]
        mime = _img_mime(raw[:16])
        if not mime:
            return [404, "text/plain", b""]
        return [200, mime, raw]

    def liveContent(self, url):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        self._cursors = {}
        self._search_slug = ""
        self._search_key = ""

