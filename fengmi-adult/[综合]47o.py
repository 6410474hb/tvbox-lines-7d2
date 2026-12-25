# 47O福利社 FongMi 爬虫 v1.0.0（nl373，2026-12-22）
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

_DEFAULT_HOST = ("http"+"s://www.47o.net")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_FEED = "沉浸连刷"
_LIST_PAGE_SIZE = 42
_SEARCH_PAGE_SIZE = 42
_FEED_PAGE_SIZE = 20
_FEED_MAX = 70

_TYPES = (
    ("feed", "沉浸连刷"),
    ("all", "全部"),
    ("movie-wm", "无码流出"),
    (("movie-hd"+"m"), "H动漫"),
    ("movie-gc", "国产片"),
    ("movie-rh", "日韩片"),
    ("movie-om", "欧美片"),
    (("m"+"ovie-rywn"), "人妖伪娘")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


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
        self._search_cache = {}
        self._short_cache = {}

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
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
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
        self._search_cache = {}
        self._short_cache = {}
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(".mp4") or path.endswith(".mp4/") or path.endswith(".m3u8")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self._search_cache = {}
        self._short_cache = {}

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
            ('U'+'ser-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": ('te'+'xt/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'),
            ("Acc"+"ept-Language"): ("zh"+"-CN,zh;q=0.9,en;q=0.8"),
            ("Accept-E"+"ncoding"): ('gzi'+'p, deflate'),
            ("Connecti"+"on"): ('keep-ali'+'ve')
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
                    ("ca"+"llTimeout"): timeout_ms,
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
                enc = resp_headers.get(("Conte"+"nt-Encoding"), "") or ""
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

    def _parse_movie_cards(self, page_html):
        cards = []
        seen = {}
        raw = 0
        blocks = str(page_html or "").split(("movi"+"e-catalog-card"))
        for block in blocks[1:]:
            link = re.search(r'href="/movie/list/([A-Za-z0-9]+)"', block)
            if not link:
                continue
            raw += 1
            vid = link.group(1)
            if vid in seen:
                continue
            title = re.search(
                r'class="movie-catalog-title"[^>]*>([^<]+)<',
                block
            )
            name = self._clean(title.group(1)) if title else ""
            if not name:
                continue
            seen[vid] = True
            img = re.search(r'<img src="([^"]+)"', block)
            meta = re.findall(
                r'class="movie-catalog-meta">\s*<span>([^<]+)</span>',
                block
            )
            cards.append({
                "vod_id": "m_" + vid,
                "vod_name": name,
                "vod_pic": self._abs_url(img.group(1)) if img else "",
                ('v'+'od_remarks'): format_remarks(
                    _BRAND,
                    self._clean(meta[0]) if meta else ""
                ),
                "style": {"type": "rect", "ratio": 1.8}
            })
        return {"cards": cards, "raw": raw}

    def _parse_search_cards(self, page_html):
        cards = []
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        seen = {}
        blocks = str(page_html or "").split(("media-"+"card"))
        for block in blocks[1:]:
            link = re.search(r'/movie/list/([A-Za-z0-9]+)', block)
            if not link:
                continue
            vid = link.group(1)
            if vid in seen:
                continue
            title = re.search(
                r'class="media-title"[^>]*>([^<]+)<',
                block
            )
            name = self._clean(title.group(1)) if title else ""
            if not name:
                continue
            seen[vid] = True
            img = re.search(r'<img src="([^"]+)"', block)
            kicker = re.search(
                r'class="media-kicker">([^<]+)<',
                block
            )
            cards.append({
                "vod_id": "m_" + vid,
                "vod_name": name,
                "vod_pic": self._abs_url(img.group(1)) if img else "",
                ("vod_"+"remarks"): format_remarks(
                    _BRAND,
                    self._clean(kicker.group(1)) if kicker else ""
                ),
                "style": {"type": "rect", "ratio": 1.8}
            })
        return cards

    def _movie_list_url(self, tid, page):
        if tid == "all":
            path = "/movie"
        else:
            path = ('/m'+'ovie/category/') + urllib.parse.quote(str(tid), safe="")
        if page > 1:
            path = path + "/page/%d" % page
        return self.siteUrl + path

    def _fetch_movie_list(self, tid, page, deadline):
        res = self._fetch(self._movie_list_url(tid, page), deadline)
        if res["code"] == 404:
            if page > 1:
                return {"cards": [], "raw": 0, ('pagecoun'+'t'): page - 1}
            raise RuntimeError("列表请求失败（HTTP 404）")
        parsed = self._parse_movie_cards(res["text"])
        if not parsed["cards"]:
            if page <= 1:
                raise RuntimeError("列表解析失败，站点结构可能已变化")
            return {"cards": [], "raw": 0, ("pagecou"+"nt"): page - 1}
        last_pages = re.findall(r"/page/(\d+)", res["text"])
        pagecount = page
        if last_pages:
            pagecount = max([int(x) for x in last_pages] + [page])
        elif parsed["raw"] >= _LIST_PAGE_SIZE:
            pagecount = page + 1
        return {
            "cards": parsed["cards"],
            "raw": parsed["raw"],
            ('p'+'agecount'): pagecount
        }

    def _short_items_from_html(self, page_html):
        text = str(page_html or "")
        seed = ""
        config = re.search(r'\{"mode":"recommend"[^<]*\}', text)
        if config:
            try:
                seed = str(json.loads(config.group(0)).get("seed") or "")
            except Exception:
                seed = ""
        items = []
        for match in re.finditer(
            r"<script(?![^>]+src)[^>]*>([\s\S]*?)</script>",
            text
        ):
            body = match.group(1).strip()
            if body.startswith("[{"):
                try:
                    data = json.loads(body)
                except Exception:
                    continue
                if isinstance(data, list) and data:
                    items = data
                    break
        return {"items": items, "seed": seed}

    def _short_card(self, item, stamp):
        sid = str(item.get("id") or "")
        name = self._clean(item.get("title") or item.get(('d'+'escription')))
        if not name:
            name = self._clean(item.get(('author_'+'name'))) or "短视频"
        duration = self._to_int(item.get(("dur"+"ation_seconds")), 0)
        meta = ""
        if duration > 0:
            meta = "%d:%02d" % (duration // 60, duration % 60)
        return {
            "vod_id": ('feed@@s_'+'%s@@%d') % (sid, stamp),
            "vod_name": name,
            "vod_pic": self._abs_url(item.get("cover") or ""),
            ("vod_r"+"emarks"): format_remarks(_BRAND, meta),
            "style": {"type": "rect", "ratio": 0.56}
        }

    def _fetch_short_pool(self, want, deadline):
        state = self._short_cache.get("state")
        if state is None:
            res = self._fetch(self.siteUrl + ("/sho"+"rt-video"), deadline)
            if res["code"] == 404:
                raise RuntimeError("短视频列表请求失败（HTTP 404）")
            got = self._short_items_from_html(res["text"])
            pool = []
            seen = {}
            for item in got["items"]:
                sid = str(item.get("id") or "")
                if sid and sid not in seen:
                    seen[sid] = True
                    pool.append(item)
            if not pool:
                raise RuntimeError("短视频解析失败，站点结构可能已变化")
            state = {
                "pool": pool,
                "seen": seen,
                "seed": got["seed"],
                "has_more": True,
                "ts": time.time()
            }
            self._short_cache = {"state": state}
        pool = state["pool"]
        seen = state["seen"]
        seed = state["seed"]
        has_more = state["has_more"]
        while len(pool) < want and has_more:
            last_id = str(pool[-1].get("id") or "")
            url = self.siteUrl + ("/api/s"+"hort-video/feed?limit=30&before=")
            url = url + urllib.parse.quote(last_id, safe="")
            if seed:
                url = url + "&seed=" + urllib.parse.quote(seed, safe="")
            feed_res = self._fetch(url, deadline)
            if feed_res["code"] == 404:
                raise RuntimeError("短视频续流请求失败（HTTP 404）")
            try:
                data = json.loads(feed_res["text"])
            except Exception:
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            if not isinstance(data, dict) or not isinstance(data.get("data"), list):
                state["seed"] = seed
                state["has_more"] = has_more
                state["ts"] = time.time()
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            rows = data["data"]
            seed = str(data.get("seed") or seed)
            has_more = data.get("has_more") is not False
            if not rows:
                if has_more:
                    state["seed"] = seed
                    state["has_more"] = has_more
                    state["ts"] = time.time()
                    raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
                break
            added = 0
            for item in rows:
                if not isinstance(item, dict):
                    continue
                sid = str(item.get("id") or "")
                if sid and sid not in seen:
                    seen[sid] = True
                    pool.append(item)
                    added += 1
            state["seed"] = seed
            state["has_more"] = has_more
            state["ts"] = time.time()
            if added == 0 and has_more:
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            if added == 0:
                break
        state["seed"] = seed
        state["has_more"] = has_more
        state["ts"] = time.time()
        return {"pool": list(pool), "has_more": has_more}

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({
                "type_id": type_id,
                ("type_n"+"ame"): type_name
            })
        return {"class": classes}

    def homeVideoContent(self):
        deadline = time.monotonic() + 11.0
        got = self._fetch_movie_list("all", 1, deadline)
        return {
            "list": got["cards"],
            "page": 1,
            ("pa"+"gecount"): 1,
            "limit": int(_LIST_PAGE_SIZE),
            "total": int(len(got["cards"]))
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_int(pg, 1)
        if page < 1:
            page = 1
        tid = str(tid or "all")
        deadline = time.monotonic() + 11.0
        if tid == "feed":
            want = page * _FEED_PAGE_SIZE
            got = self._fetch_short_pool(want, deadline)
            pool = got["pool"]
            start = (page - 1) * _FEED_PAGE_SIZE
            rows = pool[start:start + _FEED_PAGE_SIZE]
            stamp = int(time.time())
            items = [self._short_card(item, stamp) for item in rows]
            if got["has_more"] or len(pool) > want:
                pagecount = page + 1
            elif rows:
                pagecount = page
            else:
                pagecount = page - 1 if page > 1 else 1
            return {
                "list": items,
                "page": int(page),
                ("pagec"+"ount"): int(pagecount),
                "limit": int(_FEED_PAGE_SIZE),
                "total": int(len(items))
            }
        got = self._fetch_movie_list(tid, page, deadline)
        items = got["cards"]
        return {
            "list": items,
            "page": int(page),
            ("page"+"count"): int(got[('p'+'agecount')]),
            "limit": int(_LIST_PAGE_SIZE),
            "total": int(len(items))
        }

    def searchContent(self, key, quick, pg="1"):
        page = self._to_int(pg, 1)
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": 1,
                ("pageco"+"unt"): 1,
                "limit": int(_SEARCH_PAGE_SIZE),
                "total": 0
            }
        cached = self._search_cache.get(keyword)
        cards = None
        if cached and time.time() - cached[0] < 300:
            cards = cached[1]
        if cards is None:
            deadline = time.monotonic() + 11.0
            url = self.siteUrl + ("/sea"+"rch/movie/?s=")
            url = url + urllib.parse.quote(keyword, safe="")
            res = self._fetch(url, deadline)
            if res["code"] == 404:
                return {
                    "list": [],
                    "page": int(page),
                    ('pa'+'gecount'): int(page - 1 if page > 1 else 1),
                    "limit": int(_SEARCH_PAGE_SIZE),
                    "total": 0,
                    "msg": "未找到相关影片"
                }
            cards = self._parse_search_cards(res["text"])
            if cards:
                if len(self._search_cache) >= 4:
                    self._search_cache = {}
                self._search_cache[keyword] = (time.time(), cards)
        total = len(cards)
        pagecount = (total + _SEARCH_PAGE_SIZE - 1) // _SEARCH_PAGE_SIZE
        if pagecount < 1:
            pagecount = 1
        start = (page - 1) * _SEARCH_PAGE_SIZE
        items = cards[start:start + _SEARCH_PAGE_SIZE]
        out = {
            "list": items,
            "page": int(page),
            ('pagecoun'+'t'): int(pagecount),
            "limit": int(_SEARCH_PAGE_SIZE),
            "total": int(total)
        }
        if total == 0 and page <= 1:
            out["msg"] = "未找到相关影片"
        return out

    def _brand_block(self):
        divider = ""
        for _i in range(28):
            divider += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            divider
        ]

    def _parse_movie_detail(self, page_html):
        text = str(page_html or "")
        title_m = re.search(
            r'property="og:title"\s+content="([^"]+)"',
            text
        )
        title = self._clean(title_m.group(1)) if title_m else ""
        title = re.sub(r"-47O福利社$", "", title).strip()
        img_m = re.search(
            r'property="og:image"\s+content="([^"]+)"',
            text
        )
        facts = {}
        for match in re.finditer(
            r"<dt>([^<]+)</dt>\s*<dd>([\s\S]*?)</dd>",
            text
        ):
            facts[self._clean(match.group(1))] = self._clean(match.group(2))
        intro = ""
        intro_m = re.search(
            r'class="movie-inline-intro">\s*<h2>简介</h2>\s*<p>([\s\S]*?)</p>',
            text
        )
        if intro_m:
            intro = self._clean(intro_m.group(1))
        category = ""
        cat_m = re.search(
            r'href="/movie/category/[^"]+"[^>]*>([^<]+)</a>',
            text
        )
        if cat_m:
            category = self._clean(cat_m.group(1))
        episodes = []
        for match in re.finditer(
            r'class="movie-episode[^"]*"\s+href="/movie/play/([A-Za-z0-9]+)/(\d+)"[^>]*>\s*<span>([^<]+)</span>',
            text
        ):
            episodes.append({
                "vid": match.group(1),
                "epid": match.group(2),
                "name": self._clean(match.group(3)) or "正片"
            })
        return {
            "title": title,
            "poster": self._abs_url(img_m.group(1)) if img_m else "",
            "duration": facts.get("片长", ""),
            "actor": facts.get("演员", ""),
            "intro": intro,
            "category": category,
            "episodes": episodes
        }

    def _movie_detail(self, vid, deadline):
        url = self.siteUrl + ("/movie/"+"list/") + urllib.parse.quote(vid, safe="")
        res = self._fetch(url, deadline)
        if res["code"] == 404:
            return {"list": [], "msg": "未找到该影片"}
        info = self._parse_movie_detail(res["text"])
        if not info["title"]:
            raise RuntimeError("详情解析失败，站点结构可能已变化")
        if not info["episodes"]:
            raise RuntimeError("详情未给出播放项，站点结构可能已变化")
        episodes = []
        for ep in info["episodes"]:
            value = "m_%s_%s" % (ep["vid"], ep["epid"])
            episodes.append(self._clean_ep_name(ep["name"]) + "$" + value)
        brand_lines = self._brand_block()
        if info["intro"]:
            body = self._sanitize_body(info["intro"])
            vod_content = "\n".join(brand_lines + [body])
        else:
            body_lines = [
                "标题: " + self._sanitize_body(info["title"]),
                "分类: " + (info["category"] or "电影"),
                "片源: " + _LINE_MAIN,
                "编号: " + str(vid)
            ]
            vod_content = "\n".join(brand_lines + body_lines)
        actor = self.brandActor
        if info["actor"]:
            actor = self._sanitize_body(info["actor"]) + " " + self.brandActor
        poster = info["poster"]
        item = {
            "vod_id": "m_" + vid,
            "vod_name": info["title"],
            "vod_pic": poster,
            "vod_bg": poster,
            ('v'+'od_background'): poster,
            ('v'+'od_banner'): poster,
            ('vod_act'+'or'): actor,
            ("vod"+"_director"): self.brandDirector,
            ('vod_rema'+'rks'): format_remarks(_BRAND, info["duration"]),
            ("vod_c"+"ontent"): vod_content,
            ("vod_"+"play_from"): _LINE_MAIN,
            ("vod_pl"+"ay_url"): "#".join(episodes),
            "style": {"type": "rect", "ratio": 1.8}
        }
        return {"list": [item]}

    def _short_detail(self, raw_id, first_sid, deadline):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        state = self._short_cache.get("state") or {}
        cached = state.get("pool") or []
        cache_ts = state.get("ts") or 0
        if cached:
            first_item = None
            for item in cached:
                if str(item.get("id") or "") == first_sid:
                    first_item = item
            if first_item is not None:
                if len(cached) < _FEED_MAX and state.get("has_more"):
                    got = self._fetch_short_pool(_FEED_MAX, deadline)
                    cached = got["pool"]
                    for item in cached:
                        if str(item.get("id") or "") == first_sid:
                            first_item = item
                pool = [first_item]
                for item in cached:
                    if str(item.get("id") or "") != first_sid:
                        pool.append(item)
                return self._short_detail_item(raw_id, first_sid, pool)
        url = self.siteUrl + ("/short"+"-video?video=")
        url = url + urllib.parse.quote(first_sid, safe="")
        res = self._fetch(url, deadline)
        if res["code"] == 404:
            return {"list": [], "msg": "未找到该影片"}
        got = self._short_items_from_html(res["text"])
        pool = []
        seen = {}
        for item in got["items"]:
            sid = str(item.get("id") or "")
            if sid and sid not in seen:
                seen[sid] = True
                pool.append(item)
        if not pool or str(pool[0].get("id") or "") != first_sid:
            raise RuntimeError("短视频详情解析失败，站点结构可能已变化")
        seed = got["seed"]
        has_more = True
        while len(pool) < _FEED_MAX and has_more:
            last_id = str(pool[-1].get("id") or "")
            feed_url = self.siteUrl + ("/a"+"pi/short-video/feed?limit=30&before=")
            feed_url = feed_url + urllib.parse.quote(last_id, safe="")
            if seed:
                feed_url = feed_url + "&seed=" + urllib.parse.quote(seed, safe="")
            feed_res = self._fetch(feed_url, deadline)
            if feed_res["code"] == 404:
                raise RuntimeError("短视频续流请求失败（HTTP 404）")
            try:
                data = json.loads(feed_res["text"])
            except Exception:
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            if not isinstance(data, dict) or not isinstance(data.get("data"), list):
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            rows = data["data"]
            seed = str(data.get("seed") or seed)
            has_more = data.get("has_more") is not False
            if not rows:
                if has_more:
                    raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
                break
            added = 0
            for item in rows:
                if not isinstance(item, dict):
                    continue
                sid = str(item.get("id") or "")
                if sid and sid not in seen:
                    seen[sid] = True
                    pool.append(item)
                    added += 1
            if added == 0 and has_more:
                raise RuntimeError("短视频续流解析失败，站点结构可能已变化")
            if added == 0:
                break
        pool = pool[:_FEED_MAX]
        seen = {}
        for item in pool:
            seen[str(item.get("id") or "")] = True
        if not self._short_cache.get("state"):
            self._short_cache = {"state": {
                "pool": list(pool),
                "seen": seen,
                "seed": seed,
                "has_more": has_more,
                "ts": time.time()
            }}
        return self._short_detail_item(raw_id, first_sid, pool)

    def _short_detail_item(self, raw_id, first_sid, pool):
        pool = pool[:_FEED_MAX]
        first = pool[0]
        tail = pool[1:]
        random.shuffle(tail)
        pool = [first] + tail
        episodes = []
        for item in pool:
            name = self._clean(item.get("title") or item.get(("descr"+"iption")))
            if not name:
                name = self._clean(item.get(("auth"+"or_name"))) or "短视频"
            episodes.append(
                self._clean_ep_name(name) + "$s_" + str(item.get("id"))
            )
        title = self._clean(first.get("title") or first.get(('d'+'escription')))
        if not title:
            title = self._clean(first.get(("author"+"_name"))) or "短视频"
        duration = self._to_int(first.get(("dura"+"tion_seconds")), 0)
        meta = ""
        if duration > 0:
            meta = "%d:%02d" % (duration // 60, duration % 60)
        brand_lines = self._brand_block()
        body_lines = [
            "标题: " + self._sanitize_body(title),
            "分类: 短视频",
            "片源: " + _LINE_FEED,
            "编号: " + str(first_sid)
        ]
        author = self._clean(first.get(('au'+'thor_name')))
        actor = self.brandActor
        if author:
            actor = self._sanitize_body(author) + " " + self.brandActor
        poster = self._abs_url(first.get("cover") or "")
        item = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ('vod_back'+'ground'): poster,
            ("vod_ban"+"ner"): poster,
            ('v'+'od_actor'): actor,
            ('v'+'od_director'): self.brandDirector,
            ('vod_rem'+'arks'): format_remarks(_BRAND, meta),
            ("vod"+"_content"): "\n".join(brand_lines + body_lines),
            ('vod_play'+'_from'): _LINE_FEED,
            ("vod_p"+"lay_url"): "#".join(episodes),
            "style": {"type": "rect", "ratio": 0.56}
        }
        return {"list": [item]}

    def _detail(self, video_id, deadline):
        raw_id = str(video_id or "").strip()
        if raw_id.startswith("feed@@"):
            match = re.match(r"^feed@@s_(\d+)@@\d+$", raw_id)
            if not match:
                raise RuntimeError("连刷条目无效，请重新进入分类")
            return self._short_detail(raw_id, match.group(1), deadline)
        match = re.match(r"^m_([A-Za-z0-9]+)$", raw_id)
        if match:
            return self._movie_detail(match.group(1), deadline)
        match = re.match(r"^s_(\d+)$", raw_id)
        if match:
            stamp = int(time.time())
            feed_id = ("feed"+"@@s_%s@@%d") % (match.group(1), stamp)
            return self._short_detail(feed_id, match.group(1), deadline)
        return {"list": [], "msg": "未找到该影片"}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        msgs = []
        deadline = time.monotonic() + 11.0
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

    def _play_result(self, url):
        path = urllib.parse.urlsplit(url).path.lower().rstrip("/")
        if not path.endswith(".mp4") and not path.endswith(".m3u8"):
            ext = ".m3u8" if "m3u8" in path else ".mp4"
            separator = "&" if "?" in url else "?"
            url = url + separator + "format=" + ext
        headers = {
            ("User-A"+"gent"): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        return {"parse": 0, "url": url, "header": headers}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        deadline = time.monotonic() + 11.0
        movie = re.match(r"^m_([A-Za-z0-9]+)_(\d+)$", raw_id)
        if movie:
            url = self.siteUrl + ("/movie"+"/play/")
            url = url + urllib.parse.quote(movie.group(1), safe="")
            url = url + "/" + movie.group(2)
            try:
                res = self._fetch(url, deadline)
            except Exception as err:
                msg = str(err) or type(err).__name__
                return {"parse": 0, "msg": "取链失败: " + msg}
            if res["code"] == 404:
                return {"parse": 0, "msg": "未找到该影片"}
            config_m = re.search(r'data-config="([^"]+)"', res["text"])
            if not config_m:
                return {"parse": 0, "msg": "播放地址解析失败，站点结构可能已变化"}
            try:
                config = json.loads(
                    base64.b64decode(config_m.group(1)).decode("utf-8")
                )
            except Exception:
                return {"parse": 0, "msg": "播放地址解析失败，站点结构可能已变化"}
            if not isinstance(config, dict):
                return {"parse": 0, "msg": "播放地址解析失败，站点结构可能已变化"}
            play_url = ""
            sources = config.get("sources") or []
            for source in sources:
                if not isinstance(source, dict):
                    continue
                for ep in source.get("episodes") or []:
                    if not isinstance(ep, dict):
                        continue
                    if str(ep.get("id") or "") == movie.group(2):
                        play_url = str(ep.get("play_url") or "")
                        break
                if play_url:
                    break
            if not play_url.startswith("http"):
                return {"parse": 0, "msg": "站方未给出播放地址，可能需要登录或已下架"}
            return self._play_result(play_url)
        short = re.match(r"^s_(\d+)$", raw_id)
        if short:
            url = self.siteUrl + ("/s"+"hort-video?video=") + short.group(1)
            try:
                res = self._fetch(url, deadline)
            except Exception as err:
                msg = str(err) or type(err).__name__
                return {"parse": 0, "msg": "取链失败: " + msg}
            if res["code"] == 404:
                return {"parse": 0, "msg": "未找到该影片"}
            got = self._short_items_from_html(res["text"])
            for item in got["items"]:
                if str(item.get("id") or "") == short.group(1):
                    play_url = str(item.get("play_url") or "")
                    if play_url.startswith("http"):
                        return self._play_result(play_url)
                    return {"parse": 0, "msg": "站方未给出播放地址，可能需要登录或已下架"}
            return {"parse": 0, "msg": "播放地址解析失败，站点结构可能已变化"}
        return {"parse": 0, "msg": "播放条目无效，请重新进入详情"}

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def proxy(self, params):
        return [404, ("text/"+"plain"), b"Proxy not configured"]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
