# iKanX FongMi 爬虫 v1.0.0（Pax，2026-12-07）
import gzip
import json
import re
import time
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://ikanx.com"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
RETRY_CODES = (429, 500, 502, 503, 504)
ASPECT = 1.49
BAR28 = chr(0x2501) * 28
BRAND_DIRECTOR = "影视"
BRAND_ACTOR = "TG群: @channel"
CHANNEL_ORDER = [
    "zh-sub",
    "uncensored",
    "jav",
    "cn-studio",
    "western",
    "erotic",
    "vr",
    "milf",
    "busty",
    "uniform",
    "slut",
    "squirt",
    "lesbian",
    "group",
    "sm",
]
CHANNEL_NAMES = {
    "zh-sub": "中文字幕",
    "uncensored": "无码",
    "jav": "日本有码",
    "cn-studio": "国产传媒",
    "western": "欧美",
    "erotic": "三级伦理",
    "vr": "VR",
    "milf": "人妻熟女",
    "busty": "巨乳",
    "uniform": "制服丝袜",
    "slut": "痴女",
    "squirt": "潮吹",
    "lesbian": "女同",
    "group": "多人",
    "sm": "SM",
}
SORT_OPTIONS = [
    ("最新", "latest"),
    ("热门", "hot"),
]
LEN_OPTIONS = [
    ("全部", ""),
    ("30分钟内", "short"),
    ("30-90分钟", "medium"),
    ("90分钟以上", "long"),
]
SUB_OPTIONS = [
    ("全部", ""),
    ("中字", "1"),
]
UNC_OPTIONS = [
    ("全部", ""),
    ("无码", "1"),
]


def _text(value):
    if value is None:
        return ""
    text = str(value)
    text = re.sub(r"<[^>]*>", " ", text)
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&nbsp;", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _clean_ep_name(name):
    cleaned = _text(name)
    cleaned = cleaned.replace("$", "").replace("#", "")
    return cleaned.strip()


def _is_clean(value):
    if not value:
        return True
    return "导演" not in value and "導演" not in value


def _format_duration(seconds):
    try:
        total = int(seconds)
    except Exception:
        return ""
    if total <= 0:
        return ""
    hours = total // 3600
    minutes = (total % 3600) // 60
    secs = total % 60
    if hours > 0:
        return "%d:%02d:%02d" % (hours, minutes, secs)
    return "%d:%02d" % (minutes, secs)


def _format_remarks(code, duration):
    parts = []
    if code:
        parts.append(str(code).strip())
    dur = _format_duration(duration)
    if dur:
        parts.append(dur)
    return " | ".join(parts)


def _img_mime(head):
    if not head:
        return ""
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if head[:4] == b"GIF8":
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[:4] == b"RIFF" and head[8:12] == b"AVIF":
        return "image/avif"
    return ""


def _opt_list(pairs):
    out = []
    for name, val in pairs:
        out.append({"n": name, "v": val})
    return out


def _year_from_ms(value):
    try:
        ms = int(value)
    except Exception:
        return ""
    if ms <= 0:
        return ""
    try:
        sec = ms // 1000
        return str(time.gmtime(sec).tm_year)
    except Exception:
        return ""


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self.proxy_url = ""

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
        for suffix in (".m3u8", ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".flv", ".ts", ".webm"):
            if suffix in url:
                return True
        return False

    def _pic(self, url):
        if not url or not str(url).startswith("http"):
            return ""
        return self.proxyUrl({"type": "img", "url": str(url)})

    def _abs(self, url):
        if not url:
            return ""
        url = str(url).strip()
        if url.startswith("http"):
            return url
        if url.startswith("/"):
            return self.host + url
        return url

    def _api_headers(self, referer):
        ref = referer or (self.host + "/")
        return {
            "User-Agent": USER_AGENT,
            "Referer": ref,
            "Accept": "application/json",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
            "X-Requested-With": "XMLHttpRequest",
            "Connection": "keep-alive",
        }

    def _fetch_json(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        options = {
            "headers": self._api_headers(referer),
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
                headers_out = resp.get("headers") or {}
                enc = ""
                if isinstance(headers_out, dict):
                    enc = headers_out.get("Content-Encoding", "") or ""
                    if isinstance(enc, list):
                        enc = enc[0] if enc else ""
                if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                try:
                    data = json.loads(raw.decode("utf-8", "ignore"))
                except Exception:
                    raise ValueError("bad json")
                if not isinstance(data, dict):
                    raise ValueError("bad json")
                return data
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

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

    def _to_page(self, pg):
        try:
            value = int(pg)
        except Exception:
            return 1
        if value < 1:
            return 1
        return value

    def _page_meta(self, pg, items, has_more):
        if has_more:
            pagecount = pg + 1
        else:
            pagecount = pg
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": len(items) if items else 20,
            "total": 0,
        }

    def _feed_url(self, channel, sort, len_v, sub, unc, page):
        params = {}
        params["channel"] = channel
        params["sort"] = sort or "latest"
        if len_v:
            params["len"] = len_v
        if sub:
            params["sub"] = sub
        if unc:
            params["unc"] = unc
        if page and page > 1:
            params["page"] = str(page)
        query = urllib.parse.urlencode(params)
        return "%s/api/x/feed?%s" % (self.host, query)

    def _search_url(self, keyword, page):
        params = {}
        params["q"] = keyword
        if page and page > 1:
            params["page"] = str(page)
        query = urllib.parse.urlencode(params)
        return "%s/api/x/search?%s" % (self.host, query)

    def _video_url(self, source, vid):
        return "%s/api/x/video/%s/%s" % (
            self.host,
            urllib.parse.quote(str(source), safe=""),
            urllib.parse.quote(str(vid), safe=""),
        )

    def _more_url(self, source, vid):
        return "%s/api/x/video/%s/%s/more" % (
            self.host,
            urllib.parse.quote(str(source), safe=""),
            urllib.parse.quote(str(vid), safe=""),
        )

    def _map_items(self, items):
        out = []
        for it in items or []:
            if not isinstance(it, dict):
                continue
            source = str(it.get("source") or "").strip()
            vid = str(it.get("id") or "").strip()
            if not source or not vid:
                continue
            key = "%s:%s" % (source, vid)
            title = _text(it.get("title") or "")
            if not title:
                continue
            cover = str(it.get("cover") or "").strip()
            code = str(it.get("code") or "").strip()
            remarks = _format_remarks(code, it.get("duration"))
            out.append({
                "vod_id": key,
                "vod_name": title,
                "vod_pic": self._pic(cover),
                "vod_remarks": remarks,
                "style": {
                    "type": "rect",
                    "ratio": ASPECT,
                },
            })
        return out

    def _filter_rows(self):
        rows = []
        rows.append({
            "key": "sort",
            "name": "排序",
            "init": "latest",
            "value": _opt_list(SORT_OPTIONS),
        })
        rows.append({
            "key": "len",
            "name": "时长",
            "init": "",
            "value": _opt_list(LEN_OPTIONS),
        })
        rows.append({
            "key": "sub",
            "name": "字幕",
            "init": "",
            "value": _opt_list(SUB_OPTIONS),
        })
        rows.append({
            "key": "unc",
            "name": "无码",
            "init": "",
            "value": _opt_list(UNC_OPTIONS),
        })
        return rows

    def homeContent(self, filter):
        classes = []
        for slug in CHANNEL_ORDER:
            classes.append({
                "type_id": slug,
                "type_name": CHANNEL_NAMES[slug],
            })
        result = {
            "class": classes,
        }
        if filter:
            filters = {}
            for slug in CHANNEL_ORDER:
                filters[slug] = self._filter_rows()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        channel = CHANNEL_ORDER[0]
        url = self._feed_url(channel, "latest", "", "", "", 1)
        referer = "%s/c/%s" % (self.host, channel)
        data = self._fetch_json(url, referer=referer)
        items = self._map_items(data.get("items"))
        meta = self._page_meta(1, items, bool(data.get("hasMore")))
        meta["list"] = items
        return meta

    def categoryContent(self, tid, pg, filter, extend):
        if not isinstance(extend, dict):
            extend = {}
        page = self._to_page(pg)
        tid = str(tid or "")
        if tid not in CHANNEL_NAMES:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        sort = str(extend.get("sort") or "latest").strip()
        if sort not in ("latest", "hot"):
            sort = "latest"
        len_v = str(extend.get("len") or "").strip()
        if len_v not in ("short", "medium", "long"):
            len_v = ""
        sub = str(extend.get("sub") or "").strip()
        if sub != "1":
            sub = ""
        unc = str(extend.get("unc") or "").strip()
        if unc != "1":
            unc = ""
        url = self._feed_url(tid, sort, len_v, sub, unc, page)
        referer = "%s/c/%s" % (self.host, tid)
        data = self._fetch_json(url, referer=referer)
        items = self._map_items(data.get("items"))
        meta = self._page_meta(page, items, bool(data.get("hasMore")))
        meta["list"] = items
        return meta

    def searchContent(self, key, quick, pg):
        keyword = (key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        page = self._to_page(pg)
        url = self._search_url(keyword, page)
        referer = "%s/search?q=%s" % (self.host, urllib.parse.quote(keyword, safe=""))
        data = self._fetch_json(url, referer=referer)
        items = self._map_items(data.get("items"))
        meta = self._page_meta(page, items, bool(data.get("hasMore")))
        meta["list"] = items
        return meta

    def _split_key(self, key):
        key = str(key or "").strip()
        if ":" not in key:
            return "", ""
        source, vid = key.split(":", 1)
        return source.strip(), vid.strip()

    def _build_summary(self, title, category, line_name, vid, related):
        lines = []
        lines.append("影视交流群: @channel")
        lines.append("当前主站: " + self.host)
        lines.append(BAR28)
        lines.append("标题：" + title)
        lines.append("分类：" + category)
        lines.append("片源：" + line_name)
        lines.append("编号：" + vid)
        if related:
            shown = related[:6]
            names = []
            for r in shown:
                names.append(r["title"])
            if names:
                lines.append("相关推荐：" + "、".join(names))
        return "\n".join(lines)

    def _parse_video(self, data, vid_key, more):
        source, vid = self._split_key(vid_key)
        title = _text(data.get("title") or "")
        if not title:
            raise ValueError("未找到该影片")
        cover = str(data.get("cover") or "").strip()
        code = str(data.get("code") or "").strip()
        duration = data.get("duration")
        channel = str(data.get("channel") or "").strip()
        type_name = CHANNEL_NAMES.get(channel, "")
        if not type_name:
            type_name = _text(data.get("typeName") or "")
        actors = []
        raw_actors = data.get("actors")
        if isinstance(raw_actors, list):
            for name in raw_actors:
                name = _text(name)
                if name:
                    actors.append(name)
        year = _year_from_ms(data.get("updatedAt"))
        episodes = data.get("episodes")
        if not isinstance(episodes, list) or not episodes:
            raise ValueError("未找到该影片")
        main_url = ""
        main_name = "第1集"
        first_ep = episodes[0]
        if isinstance(first_ep, dict):
            main_url = str(first_ep.get("url") or "").strip()
            ep_name = _clean_ep_name(first_ep.get("name") or "")
            if ep_name:
                main_name = ep_name
        if not main_url:
            raise ValueError("未找到该影片")
        related = []
        if isinstance(more, dict):
            rel_items = more.get("related")
            if not isinstance(rel_items, list) or not rel_items:
                rel_items = more.get("series")
            if isinstance(rel_items, list):
                seen = set()
                for it in rel_items:
                    if not isinstance(it, dict):
                        continue
                    r_source = str(it.get("source") or "").strip()
                    r_vid = str(it.get("id") or "").strip()
                    if not r_source or not r_vid:
                        continue
                    r_key = "%s:%s" % (r_source, r_vid)
                    if r_key == vid_key or r_key in seen:
                        continue
                    seen.add(r_key)
                    r_title = _text(it.get("title") or "")
                    if not r_title:
                        continue
                    if not _is_clean(r_title):
                        continue
                    related.append({
                        "source": r_source,
                        "id": r_vid,
                        "title": r_title,
                    })
        main_eps = []
        main_eps.append("%s$%s" % (main_name, main_url))
        for r in related:
            clean_title = _clean_ep_name(r["title"])
            api_url = self._video_url(r["source"], r["id"])
            main_eps.append("%s$%s@@@%s" % (clean_title, api_url, clean_title))
        from_names = []
        url_parts = []
        from_names.append("默认线路")
        url_parts.append("#".join(main_eps))
        alternates = []
        if isinstance(more, dict):
            alt_items = more.get("alternates")
            if isinstance(alt_items, list):
                for alt in alt_items:
                    if not isinstance(alt, dict):
                        continue
                    a_source = str(alt.get("source") or "").strip()
                    a_vid = str(alt.get("id") or "").strip()
                    if not a_source or not a_vid:
                        continue
                    a_label = _text(alt.get("label") or "")
                    if not a_label:
                        a_label = a_source
                    alternates.append({
                        "source": a_source,
                        "id": a_vid,
                        "label": a_label,
                    })
        for alt in alternates:
            alt_url = self._video_url(alt["source"], alt["id"])
            from_names.append(alt["label"])
            url_parts.append("%s$%s" % ("第1集", alt_url))
        actor_list = list(actors)
        actor_list.append(BRAND_ACTOR)
        vod_actor = "，".join(actor_list)
        remarks = _format_remarks(code, duration)
        summary = self._build_summary(title, type_name, "默认线路", vid_key, related)
        item = {
            "vod_id": vid_key,
            "vod_name": title,
            "vod_pic": self._pic(cover),
            "vod_bg": self._abs(cover),
            "vod_background": self._abs(cover),
            "vod_banner": self._abs(cover),
            "vod_actor": vod_actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": remarks,
            "vod_content": summary,
            "type_name": type_name,
            "vod_year": year,
            "vod_play_from": "$$$".join(from_names),
            "vod_play_url": "$$$".join(url_parts),
        }
        return item

    def _detail(self, vid_key):
        source, vid = self._split_key(vid_key)
        if not source or not vid:
            raise ValueError("未找到该影片")
        try:
            data = self._fetch_json(
                self._video_url(source, vid),
                referer="%s/v/%s/%s" % (self.host, source, vid),
            )
        except Exception as e:
            msg = str(e)
            if "404" in msg:
                raise ValueError("未找到该影片")
            raise
        more = {}
        try:
            more = self._fetch_json(
                self._more_url(source, vid),
                referer="%s/v/%s/%s" % (self.host, source, vid),
            )
        except Exception:
            more = {}
        return self._parse_video(data, vid_key, more)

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

    def _video_first_url(self, source, vid):
        data = self._fetch_json(
            self._video_url(source, vid),
            referer="%s/v/%s/%s" % (self.host, source, vid),
        )
        episodes = data.get("episodes")
        if not isinstance(episodes, list) or not episodes:
            return ""
        first = episodes[0]
        if not isinstance(first, dict):
            return ""
        return str(first.get("url") or "").strip()

    def _resolve_first_episode(self, vid_key):
        source, vid = self._split_key(vid_key)
        if not source or not vid:
            return {
                "parse": 0,
                "url": "",
                "msg": "相关视频编号无效",
            }
        try:
            url = self._video_first_url(source, vid)
        except Exception as e:
            msg = str(e)
            if "404" in msg:
                msg = "未找到该影片"
            return {
                "parse": 0,
                "url": "",
                "msg": msg[:120] or "详情加载失败",
            }
        if not url:
            return {
                "parse": 0,
                "url": "",
                "msg": "该影片暂无可用线路",
            }
        header = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
        }
        if ".m3u8" in url.lower():
            return {
                "parse": 0,
                "url": url,
                "header": header,
            }
        return {
            "parse": 1,
            "url": url,
            "header": header,
        }

    def _play_url(self, url):
        header = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
        }
        if "/api/x/video/" in url:
            m = re.search(r"/api/x/video/([^/]+)/([^/?#]+)", url)
            if not m:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "播放解析失败",
                }
            source = urllib.parse.unquote(m.group(1))
            vid = urllib.parse.unquote(m.group(2))
            try:
                real_url = self._video_first_url(source, vid)
            except Exception as e:
                msg = str(e)
                if "404" in msg:
                    msg = "未找到该影片"
                return {
                    "parse": 0,
                    "url": "",
                    "msg": msg[:120] or "播放解析失败",
                }
            if not real_url:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "播放解析失败",
                }
            if ".m3u8" in real_url.lower():
                return {
                    "parse": 0,
                    "url": real_url,
                    "header": header,
                }
            return {
                "parse": 1,
                "url": real_url,
                "header": header,
            }
        if ".m3u8" in url.lower():
            return {
                "parse": 0,
                "url": url,
                "header": header,
            }
        return {
            "parse": 1,
            "url": url,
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
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "相关视频编号无效",
                }
            return self._resolve_first_episode(vid)
        if "@@@" in value:
            play_url = value.split("@@@", 1)[0].strip()
            if not play_url:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "播放地址无效",
                }
            return self._play_url(play_url)
        if value.startswith("/api/x/video/"):
            return self._play_url(self.host + value)
        if value.startswith("http"):
            return self._play_url(value)
        if ":" in value:
            return self._resolve_first_episode(value)
        return {
            "parse": 0,
            "url": "",
            "msg": "播放地址无效",
        }

    def liveContent(self, url):
        return ""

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

    def action(self, action):
        return {}

    def destroy(self):
        return None

