# KissJAV FongMi 爬虫 v1.0.0（nl373，2026-12-22）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import gzip as gzip_lib
import html as html_lib
import json
import random
import re
import time
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://kissjav.li")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_RELATED = "相关推荐"
_LINE_FEED = "沉浸连刷"
_LIST_PAGE_SIZE = 30
_SEARCH_PAGE_SIZE = 20
_FEED_MAX = 70
_RELATED_MAX = 24

_TYPES = (
    ("feed", "沉浸连刷"),
    ("latest", "最新"),
    ("hot", "今日热门"),
    ("viewed", "最多观看"),
    ("vip", "KVIP"),
    ("jvip", "JVIP"),
    (("korean-p"+"orn"), ("K"+"orean Porn")),
    (('k'+'orean-bj'), ('Ko'+'rean BJ')),
    ("fc2ppv", "FC2PPV"),
    ("jav", ("Unc"+"ensored")),
    ("myfans", "MyFans"),
    ("china", "CHINA"),
    (("as"+"ian-leak"), ("Asian Le"+"ak")),
    ("mib", "MIB")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.options = {}

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
            if host:
                host = host.rstrip("/")
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
        if isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(".mp4") or path.endswith(".mp4/") or path.endswith(".m3u8")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<script[\s\S]*?</script>", " ", t, flags=re.I)
        t = re.sub(r"<style[\s\S]*?</style>", " ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        t = t.strip()
        return t or "正片"

    def _sanitize_body(self, text):
        t = str(text or "")
        t = t.replace("导演", "执导")
        t = t.replace("━", "")
        t = re.sub(r"共\s*\d+\s*[集条个部篇]", "", t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _abs_url(self, url):
        u = str(url or "").strip()
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http://") or u.startswith("https://"):
            return u
        if u.startswith("/"):
            return self.siteUrl + u
        return self.siteUrl + "/" + u

    def _fetch(self, url, deadline):
        headers = {
            ('Use'+'r-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": ("text/htm"+"l,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
            ('Accept-L'+'anguage'): ('zh-CN,z'+'h;q=0.9,en;q=0.8'),
            ('Accept-E'+'ncoding'): ('gzi'+'p, deflate'),
            ("Conne"+"ction"): ('keep'+'-alive')
        }
        last_err = ""
        for attempt in range(2):
            remaining = deadline - time.monotonic()
            if remaining <= 0.5:
                raise RuntimeError("请求超时预算不足")
            timeout_ms = int(min(_TIMEOUT_MS, remaining * 0x3e8))
            try:
                resp = self.net.req(url, {
                    "headers": headers,
                    "timeout": timeout_ms,
                    ("call"+"Timeout"): timeout_ms,
                    "buffer": 3
                })
            except Exception as err:
                last_err = str(err)
                if attempt == 0:
                    continue
                raise RuntimeError(last_err or "网络请求失败")
            if not isinstance(resp, dict):
                last_err = "网络请求失败"
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            code = resp.get("code", 0)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if code == 404:
                return {"code": 404, "text": ""}
            if not 200 <= code < 300:
                if code in (403, 429, 451) and attempt == 0:
                    continue
                raise RuntimeError("HTTP %s" % code)
            resp_headers = resp.get("headers") or {}
            enc = ""
            if isinstance(resp_headers, dict):
                enc = resp_headers.get(('Co'+'ntent-Encoding'), "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip_lib.decompress(raw)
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
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {"code": code, "text": text}
        raise RuntimeError(last_err or "网络请求失败")

    def _parse_cards(self, page_html):
        cards = []
        seen = {}
        raw = 0
        blocks = str(page_html or "").split(('thumb th'+'umb_rel'))
        for block in blocks[1:]:
            link = re.search(
                r'href="[^"]*/video/(\d+)/([^"/]*)/"\s+title="([^"]*)"',
                block
            )
            if not link:
                continue
            raw += 1
            vid = link.group(1)
            if vid in seen:
                continue
            name = self._clean(link.group(3))
            if not name:
                continue
            seen[vid] = True
            img = re.search(r'data-original="([^"]+)"', block)
            dur = re.search(r'class="time">([^<]+)<', block)
            slug = link.group(2)
            vod_id = vid + "/" + slug if slug else vid
            cards.append({
                "vod_id": vod_id,
                "vod_name": name,
                "vod_pic": self._abs_url(img.group(1)) if img else "",
                ("vod_rem"+"arks"): format_remarks(
                    _BRAND,
                    self._clean(dur.group(1)) if dur else ""
                ),
                "style": {"type": "rect", "ratio": 1.78}
            })
        return {"cards": cards, "raw": raw}

    def _list_url(self, tid, page, sort_by):
        if tid in ("latest", "hot", "viewed", "feed"):
            path = ('/'+'latest-updates/%d/') % page
        else:
            path = ('/'+'categories/%s/%d/') % (
                urllib.parse.quote(str(tid), safe=""),
                page
            )
        url = self.siteUrl + path
        if sort_by:
            url += ('?sort_b'+'y=') + urllib.parse.quote(str(sort_by), safe="")
        return url

    def _fetch_list(self, tid, page, sort_by, deadline):
        res = self._fetch(self._list_url(tid, page, sort_by), deadline)
        if res["code"] == 404:
            if page > 1:
                return {"cards": [], "raw": 0}
            raise RuntimeError("列表请求失败（HTTP 404）")
        parsed = self._parse_cards(res["text"])
        if not parsed["cards"] and page <= 1:
            raise RuntimeError("列表解析失败，站点结构可能已变化")
        return parsed

    def _page_result(self, items, page, raw, full_size):
        if raw == 0:
            pagecount = page - 1 if page > 1 else 1
        elif raw >= full_size:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": int(page),
            ("pag"+"ecount"): int(pagecount),
            "limit": int(full_size),
            "total": int(len(items))
        }

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({
                "type_id": type_id,
                ('type_nam'+'e'): type_name
            })
        result = {"class": classes}
        if filter:
            sort_values = [
                {"n": "最新", "v": ""},
                {"n": "最多观看", "v": ("video"+"_viewed")},
                {"n": "今日热门", "v": ("vide"+"o_viewed_today")},
                {"n": "最长", "v": "duration"},
                {"n": "最高评分", "v": "rating"},
                {"n": "最多收藏", "v": ("most_f"+"avourited")},
                {"n": "最多评论", "v": ("most_c"+"ommented")}
            ]
            filters = {}
            for type_id, type_name in _TYPES:
                if type_id == "feed":
                    continue
                init = ""
                if type_id == "hot":
                    init = ("vi"+"deo_viewed_today")
                if type_id == "viewed":
                    init = ("video"+"_viewed")
                filters[type_id] = [{
                    "key": "sort_by",
                    "name": "排序",
                    "init": init,
                    "value": sort_values
                }]
            result["filters"] = filters
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return result

    def homeVideoContent(self):
        deadline = time.monotonic() + 11.0
        got = self._fetch_list("latest", 1, "", deadline)
        return {
            "list": got["cards"],
            "page": 1,
            ("page"+"count"): 1,
            "limit": int(_LIST_PAGE_SIZE),
            "total": int(len(got["cards"]))
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_int(pg, 1)
        if page < 1:
            page = 1
        tid = str(tid or "latest")
        sort_by = None
        if isinstance(extend, dict) and isinstance(extend.get("sort_by"), str):
            sort_by = extend.get("sort_by")
        if sort_by is None:
            sort_by = ""
            if tid == "hot":
                sort_by = ('v'+'ideo_viewed_today')
            if tid == "viewed":
                sort_by = ("video_"+"viewed")
        deadline = time.monotonic() + 11.0
        got = self._fetch_list(tid, page, sort_by, deadline)
        items = got["cards"]
        if tid == "feed":
            stamp = int(time.time())
            feed_items = []
            for card in items:
                num_id = card["vod_id"].split("/")[0]
                feed_items.append({
                    "vod_id": ("feed"+"@@m_%s@@%d") % (num_id, stamp),
                    "vod_name": card["vod_name"],
                    "vod_pic": card["vod_pic"],
                    ('vo'+'d_remarks'): card[('vod_rema'+'rks')],
                    "style": card["style"]
                })
            items = feed_items
        return self._page_result(items, page, got["raw"], _LIST_PAGE_SIZE)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_int(pg, 1)
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": 1,
                ("pagecou"+"nt"): 1,
                "limit": int(_SEARCH_PAGE_SIZE),
                "total": 0
            }
        deadline = time.monotonic() + 11.0
        url = self.siteUrl + "/search/" + urllib.parse.quote(keyword, safe="") + "/%d/" % page
        res = self._fetch(url, deadline)
        if res["code"] == 404:
            out = {
                "list": [],
                "page": int(page),
                ('p'+'agecount'): int(page - 1 if page > 1 else 1),
                "limit": int(_SEARCH_PAGE_SIZE),
                "total": 0
            }
            if page <= 1:
                out["msg"] = "未找到相关影片"
            return out
        parsed = self._parse_cards(res["text"])
        out = self._page_result(
            parsed["cards"],
            page,
            parsed["raw"],
            _SEARCH_PAGE_SIZE
        )
        if not parsed["cards"] and page <= 1:
            out["msg"] = "未找到相关影片"
        return out

    def _parse_detail(self, page_html, vid):
        text = str(page_html or "")
        title_m = re.search(r'property="og:title"\s+content="([^"]+)"', text)
        img_m = re.search(r'property="og:image"\s+content="([^"]+)"', text)
        dur_m = re.search(
            r'"duration":\s*"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"',
            text
        )
        duration = ""
        if dur_m:
            hours = self._to_int(dur_m.group(1), 0)
            minutes = self._to_int(dur_m.group(2), 0)
            seconds = self._to_int(dur_m.group(3), 0)
            if hours > 0:
                duration = ('%'+'d:%02d:%02d') % (hours, minutes, seconds)
            else:
                duration = "%d:%02d" % (minutes, seconds)
        related = []
        marker = text.find(('list_vi'+'deos_related_videos_items'))
        if marker >= 0:
            parsed = self._parse_cards(text[marker:])
            for card in parsed["cards"]:
                if card["vod_id"].split("/")[0] != str(vid):
                    related.append(card)
        return {
            "title": self._clean(title_m.group(1)) if title_m else "",
            "poster": self._abs_url(img_m.group(1)) if img_m else "",
            "duration": duration,
            "related": related[:_RELATED_MAX]
        }

    def _fetch_detail(self, vid, slug, deadline):
        tail = "x"
        if slug:
            tail = urllib.parse.quote(slug, safe="-._~")
        url = self.siteUrl + "/video/" + urllib.parse.quote(str(vid), safe="") + "/" + tail + "/"
        res = self._fetch(url, deadline)
        if res["code"] == 404:
            return None
        return res["text"]

    def _detail_item(self, vod_id, vid, info, play_from, play_url):
        divider = ""
        for _i in range(28):
            divider += "━"
        brand_lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            divider
        ]
        body_lines = [
            "标题: " + self._sanitize_body(info["title"]),
            "分类: 视频",
            "片源: " + play_from.split("$$$")[0],
            "编号: " + str(vid)
        ]
        if info["related"]:
            names = []
            for card in info["related"][:6]:
                names.append(self._sanitize_body(card["vod_name"]))
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            body_lines.append("相关推荐: " + "、".join(names))
        vod_content = "\n".join(brand_lines + body_lines)
        poster = info["poster"]
        return {
            "vod_id": str(vod_id),
            "vod_name": info["title"] or ("影片 " + str(vid)),
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod"+"_background"): poster,
            ('vod_bann'+'er'): poster,
            ("vod_a"+"ctor"): self.brandActor,
            ("vod_"+"director"): self.brandDirector,
            ("vod_re"+"marks"): format_remarks(_BRAND, info["duration"]),
            ("vod_co"+"ntent"): vod_content,
            ("vo"+"d_play_from"): play_from,
            ("vod_p"+"lay_url"): play_url,
            "style": {"type": "rect", "ratio": 1.78}
        }

    def _detail(self, video_id, deadline):
        raw_id = str(video_id or "").strip()
        if raw_id.startswith("feed@@"):
            match = re.match(r"^feed@@m_(\d+)@@\d+$", raw_id)
            if not match:
                raise RuntimeError("连刷条目无效，请重新进入分类")
            first_id = match.group(1)
            fetched = []
            seen = {}
            for page in range(1, 4):
                got = self._fetch_list("latest", page, "", deadline)
                for card in got["cards"]:
                    num_id = card["vod_id"].split("/")[0]
                    if num_id in seen:
                        continue
                    seen[num_id] = True
                    fetched.append(card)
                if got["raw"] < _LIST_PAGE_SIZE:
                    break
            first_card = None
            for card in fetched:
                if card["vod_id"].split("/")[0] == first_id:
                    first_card = card
            if first_card is not None:
                remarks = first_card[("vod_"+"remarks")]
                duration = ""
                if " | " in remarks:
                    duration = remarks.split(" | ", 1)[1]
                info = {
                    "title": first_card["vod_name"],
                    "poster": first_card["vod_pic"],
                    "duration": duration,
                    "related": []
                }
            else:
                first_html = self._fetch_detail(first_id, "", deadline)
                if first_html is None:
                    return {"list": [], "msg": "未找到该影片"}
                info = self._parse_detail(first_html, first_id)
                first_card = {
                    "vod_id": first_id,
                    "vod_name": info["title"] or ("影片 " + first_id)
                }
            pool = [first_card]
            for card in fetched:
                if len(pool) >= _FEED_MAX:
                    break
                if card["vod_id"].split("/")[0] != first_id:
                    pool.append(card)
            tail = pool[1:]
            random.shuffle(tail)
            pool = [pool[0]] + tail
            episodes = []
            for card in pool:
                episodes.append(
                    self._clean_ep_name(card["vod_name"]) + "$" + card["vod_id"]
                )
            item = self._detail_item(
                raw_id,
                first_id,
                info,
                _LINE_FEED,
                "#".join(episodes)
            )
            return {"list": [item]}
        match = re.search(r"(\d+)(?:/([^/]+))?/?$", raw_id)
        if not match:
            return {"list": [], "msg": "未找到该影片"}
        vid = match.group(1)
        slug = match.group(2) or ""
        page_html = self._fetch_detail(vid, slug, deadline)
        if page_html is None:
            return {"list": [], "msg": "未找到该影片"}
        info = self._parse_detail(page_html, vid)
        if not info["title"]:
            raise RuntimeError("详情解析失败，站点结构可能已变化")
        play_from = _LINE_MAIN
        play_value = vid + "/" + slug if slug else vid
        play_url = "正片$" + play_value
        if info["related"]:
            related_eps = []
            for card in info["related"]:
                related_eps.append(
                    self._clean_ep_name(card["vod_name"]) + "$" + card["vod_id"]
                )
            play_from = play_from + "$$$" + _LINE_RELATED
            play_url = play_url + "$$$" + "#".join(related_eps)
        item = self._detail_item(vid, vid, info, play_from, play_url)
        return {"list": [item]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        deadline = time.monotonic() + 11.0
        merged = []
        msgs = []
        for video_id in ids:
            response = self._detail(video_id, deadline)
            if response.get("list"):
                merged.extend(response["list"])
            elif response.get("msg"):
                msgs.append(str(response["msg"]))
        if msgs and not merged:
            return {"list": [], "msg": msgs[0]}
        if msgs:
            return {"list": merged, "msg": "；".join(msgs)}
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        match = re.search(r"(\d+)(?:/([^/]+))?/?$", str(id or "").strip())
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if not match:
            return {"parse": 0, "msg": "播放条目无效，请重新进入详情"}
        vid = match.group(1)
        slug = match.group(2) or ""
        deadline = time.monotonic() + 11.0
        try:
            page_html = self._fetch_detail(vid, slug, deadline)
        except Exception as err:
            return {"parse": 0, "msg": "取链失败: " + (str(err) or type(err).__name__)}
        if page_html is None:
            return {"parse": 0, "msg": "未找到该影片"}
        candidates = []
        hd = re.search(r"video_url_hd:\s*'([^']+)'", page_html)
        sd = re.search(r"video_url:\s*'([^']+)'", page_html)
        if hd and hd.group(1) and hd.group(1) != "MQ==":
            candidates.append(hd.group(1))
        if sd and sd.group(1):
            candidates.append(sd.group(1))
        if not candidates:
            return {"parse": 0, "msg": "站方未给出播放地址，可能需要登录或已下架"}
        url = ""
        for candidate in candidates:
            try:
                decoded = base64.b64decode(candidate).decode("utf-8")
            except Exception:
                continue
            if decoded.startswith("http://") or decoded.startswith("https://"):
                url = decoded
                break
        if not url:
            return {"parse": 0, "msg": "播放地址解析失败，站点结构可能已变化"}
        path = urllib.parse.urlsplit(url).path.lower().rstrip("/")
        if not path.endswith(".mp4") and not path.endswith(".m3u8"):
            ext = ".m3u8" if "m3u8" in path else ".mp4"
            separator = "&" if "?" in url else "?"
            url = url + separator + "format=" + ext
        headers = {
            ('U'+'ser-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        return {"parse": 0, "url": url, "header": headers}

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def proxy(self, params):
        return [404, ("text/p"+"lain"), b"Proxy not configured"]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
