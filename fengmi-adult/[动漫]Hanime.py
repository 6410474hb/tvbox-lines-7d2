# Hanime1 FongMi 爬虫 v1.0.0（nl373，2026-12-01）

import base64
import gzip
import json
import re
import urllib.parse
import zlib
from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider(object):
        pass

_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)
_SITE_NAME = "Hanime1"
_DEFAULT_HOST = "https://www.hanime101.com"
_NAV_URLS = [
    "https://x99dh.cc",
    "https://x99dh.one",
]
_MIRROR_HOSTS = [
    "https://www.hanime101.com",
    "https://hanime1.me",
    "https://www.hanime1.me",
    "https://hanime1.com",
]
_CACHE_KEY = "hanime1_dynamic_site_url"
_TIMEOUT_MS = 8000
_PROBE_TIMEOUT_MS = 5000
_CANDIDATES_KEY = "hanime1_nav_candidates"
_DISCOVERY_INDEX_KEY = "hanime1_discovery_index"
_NAV_INDEX_KEY = "hanime1_nav_index"
_LINE_NAMES = [
    "默认线路",
    "默认线路·720P",
    "默认线路·480P",
]
_RESOLUTIONS = [
    "1080p",
    "720p",
    "480p",
]
_CATEGORIES = [
    {"type_id": "裏番", "type_name": "里番"},
    {"type_id": "泡麵番", "type_name": "泡面番"},
    {"type_id": "Motion Anime", "type_name": "Motion Anime"},
    {"type_id": "3DCG", "type_name": "3DCG"},
    {"type_id": "2.5D", "type_name": "2.5D"},
    {"type_id": "2D動畫", "type_name": "2D动画"},
    {"type_id": "AI生成", "type_name": "AI生成"},
    {"type_id": "MMD", "type_name": "MMD"},
    {"type_id": "Cosplay", "type_name": "Cosplay"},
    {"type_id": "新番預告", "type_name": "新番预告"},
]
_SORTS = [
    "最新上市",
    "最新上傳",
    "本日排行",
    "本週排行",
    "本月排行",
    "讚好比例",
    "時長最長",
    "他們在看",
]
_DURATIONS = [
    "",
    "1 分鐘 +",
    "5 分鐘 +",
    "10 分鐘 +",
    "20 分鐘 +",
    "30 分鐘 +",
    "60 分鐘 +",
    "0 - 10 分鐘",
    "0 - 20 分鐘",
]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self._site_checked = False

    def init(self, extend=""):
        host = ""
        if isinstance(extend, dict):
            host = str(extend.get("host", "") or "").strip()
        elif isinstance(extend, str) and extend.strip():
            try:
                data = json.loads(extend)
            except Exception:
                data = {}
            if isinstance(data, dict):
                host = str(data.get("host", "") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
            self._site_checked = True
            return None
        self._fast_init_host()
        return None

    def _fast_init_host(self):
        try:
            cached = self.local.get(_CACHE_KEY, "")
        except Exception:
            cached = ""
        if cached and self._check_host_alive(cached, _PROBE_TIMEOUT_MS):
            self.siteUrl = cached.rstrip("/")
            self._site_checked = True
            return True
        return False

    def _fetch(self, url, referer="", failover=True, attempts=2, timeout_ms=_TIMEOUT_MS):
        headers = {
            "User-Agent": self._ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,*/*;q=0.8"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if referer is None:
            pass
        elif referer:
            headers["Referer"] = referer
        else:
            headers["Referer"] = self.siteUrl + "/enter"
        last = {"code": 0, "text": "", "err": "no attempt"}
        for attempt in range(attempts):
            try:
                resp = self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": timeout_ms,
                        "buffer": 3,
                    },
                )
            except Exception as err:
                last = {"code": 0, "text": "", "err": str(err)}
                if failover and attempt == 0:
                    self._refresh_site_url()
                continue
            if resp.get("error"):
                last = {"code": 0, "text": "", "err": str(resp.get("error"))}
                if failover and attempt == 0:
                    self._refresh_site_url()
                continue
            code = int(resp.get("code", 0) or 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            raw = self._decompress(raw, resp.get("headers", {}))
            text = raw.decode("utf-8", errors="ignore")
            last = {"code": code, "text": text, "err": ""}
            if 200 <= code < 300:
                return last
            if code in (404, 451, 500, 502, 503):
                if failover and attempt == 0:
                    self._refresh_site_url()
                    new_url = self._swap_host(url)
                    if new_url and new_url != url:
                        url = new_url
                        continue
            return last
        return last

    def _decompress(self, raw, headers):
        if not raw:
            return raw
        if raw[:2] == b"\x1f\x8b":
            try:
                return gzip.decompress(raw)
            except Exception:
                return raw
        enc = ""
        if isinstance(headers, dict):
            for key, value in headers.items():
                if key.lower() == "content-encoding":
                    enc = str(value).lower()
                    break
        if "deflate" in enc:
            try:
                return zlib.decompress(raw)
            except Exception:
                pass
            try:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
            except Exception:
                return raw
        return raw

    def _swap_host(self, url):
        try:
            parts = urllib.parse.urlparse(url)
            base = urllib.parse.urlparse(self.siteUrl)
            if not parts.netloc or not base.netloc:
                return ""
            return urllib.parse.urlunparse(
                (
                    base.scheme or "https",
                    base.netloc,
                    parts.path,
                    parts.params,
                    parts.query,
                    parts.fragment,
                )
            )
        except Exception:
            return ""

    def _refresh_site_url(self):
        candidates = self._stored_candidates()
        if not candidates:
            return self._refresh_candidates_from_nav()
        try:
            index = self.local.get(_DISCOVERY_INDEX_KEY, 0)
        except Exception:
            index = 0
        try:
            index = int(index)
        except Exception:
            index = 0
        if index < 0 or index >= len(candidates):
            index = 0
        host = candidates[index]
        if index + 1 >= len(candidates):
            try:
                self.local.set(_CANDIDATES_KEY, [])
            except Exception:
                pass
            try:
                self.local.set(_DISCOVERY_INDEX_KEY, 0)
            except Exception:
                pass
        else:
            try:
                self.local.set(_DISCOVERY_INDEX_KEY, index + 1)
            except Exception:
                pass
        if self._check_host_alive(host, _PROBE_TIMEOUT_MS):
            self.siteUrl = host.rstrip("/")
            self._site_checked = True
            try:
                self.local.set(_CACHE_KEY, host)
            except Exception:
                pass
            return True
        return False

    def _stored_candidates(self):
        try:
            candidates = self.local.get(_CANDIDATES_KEY, [])
        except Exception:
            candidates = []
        if not isinstance(candidates, list):
            return []
        out = []
        for host in candidates:
            host = str(host or "").strip()
            if host.startswith("http") and host not in out:
                out.append(host)
        return out

    def _refresh_candidates_from_nav(self):
        try:
            nav_index = self.local.get(_NAV_INDEX_KEY, 0)
        except Exception:
            nav_index = 0
        try:
            nav_index = int(nav_index)
        except Exception:
            nav_index = 0
        if nav_index < 0 or nav_index >= len(_NAV_URLS):
            nav_index = 0
        nav_url = _NAV_URLS[nav_index]
        try:
            self.local.set(_NAV_INDEX_KEY, (nav_index + 1) % len(_NAV_URLS))
        except Exception:
            pass
        text = self._fetch_nav(nav_url)
        if not text:
            return False
        entry = self._nav_hanime_entry(text)
        if not entry:
            return False
        hosts = self._entry_hosts(entry)
        if not hosts:
            return False
        try:
            self.local.set(_CANDIDATES_KEY, hosts)
        except Exception:
            pass
        try:
            self.local.set(_DISCOVERY_INDEX_KEY, 0)
        except Exception:
            pass
        return False

    def _entry_hosts(self, entry):
        hosts = []
        main = str(entry.get("url", "") or "").strip()
        if main:
            host = main.split("/enter")[0].rstrip("/")
            if host.startswith("http") and host not in hosts:
                hosts.append(host)
        for item in entry.get("urls", []) or []:
            if isinstance(item, dict):
                item = str(item.get("url", "") or "").strip()
            else:
                item = str(item or "").strip()
            if not item:
                continue
            host = item.split("/enter")[0].rstrip("/")
            if host.startswith("http") and host not in hosts:
                hosts.append(host)
        for host in _MIRROR_HOSTS:
            if host not in hosts:
                hosts.append(host)
        return hosts

    def _fetch_nav(self, url):
        headers = {
            "User-Agent": self._ua,
            "Accept": (
                "text/html,application/xhtml+xml,application/xml;"
                "q=0.9,*/*;q=0.8"
            ),
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        try:
            resp = self.net.req(
                url,
                {
                    "headers": headers,
                    "timeout": _PROBE_TIMEOUT_MS,
                    "buffer": 3,
                },
            )
        except Exception:
            return ""
        if resp.get("error"):
            return ""
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = self._decompress(raw, resp.get("headers", {}))
        return raw.decode("utf-8", errors="ignore")

    def _nav_hanime_entry(self, text):
        for token in re.findall(r"[A-Za-z0-9+/=]{200,}", text):
            try:
                raw = base64.b64decode(token, validate=False)
            except Exception:
                continue
            decoded = raw.decode("utf-8", errors="ignore")
            data = None
            try:
                data = json.loads(decoded)
            except Exception:
                data = None
            if data is None:
                try:
                    data = json.loads(urllib.parse.unquote(decoded))
                except Exception:
                    continue
            if not isinstance(data, list):
                continue
            for entry in data:
                if not isinstance(entry, dict):
                    continue
                name = str(entry.get("name", "") or "")
                url = str(entry.get("url", "") or "")
                if "hanime" in name.lower() or "hanime" in url.lower():
                    return entry
        return None

    def _check_host_alive(self, host, timeout_ms=_TIMEOUT_MS):
        probe = host.rstrip("/") + "/search?" + urllib.parse.urlencode(
            {"genre": "裏番", "page": "1"}
        )
        resp = self._fetch(
            probe, referer=host.rstrip("/") + "/enter",
            failover=False, attempts=1, timeout_ms=timeout_ms,
        )
        if resp.get("code", 0) != 200:
            return False
        return "/watch?v=" in (resp.get("text", "") or "")

    def _clean_text(self, text):
        if not text:
            return ""
        text = re.sub(r"\s+", " ", str(text))
        return text.strip()

    def _clean_episode_name(self, name):
        name = self._clean_text(name)
        name = name.replace("$", "").replace("#", "")
        return name.strip()

    def _clean_name(self, name):
        name = self._clean_text(name)
        name = re.sub(r"\s+-\s+[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", "", name)
        return name.strip()

    def _escape_html(self, text):
        text = str(text or "")
        text = text.replace("&", "&amp;")
        text = text.replace("<", "&lt;")
        text = text.replace(">", "&gt;")
        return text

    def _mime_of(self, raw):
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if raw[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _pic_ratio(self, pic):
        if "/image/cover/" in pic:
            return 0.68
        if "/image/thumbnail/" in pic:
            return 1.78
        return None

    def _pic(self, url):
        if not url or not url.startswith("http"):
            return ""
        return self.proxyUrl({"type": "img", "url": url})

    def _filters_for_category(self):
        sort_filter = {
            "key": "sort",
            "name": "排序",
            "value": [
                {"n": s, "v": s}
                for s in _SORTS
            ],
        }
        duration_filter = {
            "key": "duration",
            "name": "时长",
            "value": [
                {"n": ("全部" if d == "" else d), "v": d}
                for d in _DURATIONS
            ],
        }
        return [sort_filter, duration_filter]

    def homeContent(self, filter):
        classes = [
            {"type_id": c["type_id"], "type_name": c["type_name"]}
            for c in _CATEGORIES
        ]
        filters = {}
        if filter:
            for c in _CATEGORIES:
                filters[c["type_id"]] = self._filters_for_category()
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        return {"list": []}

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _extend_filters(self, extend):
        sort = ""
        duration = ""
        data = {}
        if isinstance(extend, dict):
            data = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                data = json.loads(extend)
            except Exception:
                data = {}
        if isinstance(data, dict):
            sort = str(data.get("sort", "") or "")
            duration = str(data.get("duration", "") or "")
        return sort, duration

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        sort, duration = self._extend_filters(extend)
        params = {"genre": tid, "page": str(page)}
        if sort:
            params["sort"] = sort
        if duration:
            params["duration"] = duration
        url = self.siteUrl + "/search?" + urllib.parse.urlencode(params)
        resp = self._fetch(url)
        text = resp.get("text", "") or ""
        cards = self._parse_cards(text)
        return self._page_result(cards, page, text)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        params = {"query": key, "page": str(page)}
        url = self.siteUrl + "/search?" + urllib.parse.urlencode(params)
        resp = self._fetch(url)
        text = resp.get("text", "") or ""
        cards = self._parse_cards(text)
        return self._page_result(cards, page, text)

    def _anchor_title(self, anchor):
        title = (anchor.get("title") or "").strip()
        if title:
            return self._clean_text(title)
        alt = (anchor.get("alt") or "").strip()
        if alt:
            return self._clean_text(alt)
        divs = anchor.xpath('.//div[contains(@class, "title")]')
        if divs:
            text = "".join(divs[0].itertext()).strip()
            if text:
                return self._clean_text(text)
        return ""

    def _parse_cards(self, text):
        cards = []
        if not text:
            return cards
        try:
            root = etree.HTML(text)
        except Exception:
            return cards
        if root is None:
            return cards
        seen = set()
        for anchor in root.xpath('.//a[contains(@href, "/watch?v=")]'):
            href = anchor.get("href") or ""
            match = re.search(r"v=(\d+)", href)
            if not match:
                continue
            vid = match.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            title = self._anchor_title(anchor)
            if not title:
                continue
            pic = ""
            imgs = anchor.xpath(".//img")
            if imgs:
                pic = (imgs[0].get("src") or "").strip()
                if pic.startswith("//"):
                    pic = "https:" + pic
            duration = ""
            dur_nodes = anchor.xpath('.//div[contains(@class, "duration")]')
            if dur_nodes:
                duration = "".join(dur_nodes[0].itertext()).strip()
            remarks = "影视"
            if duration:
                remarks = "影视 | " + duration
            card = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._pic(pic) if pic else "",
                "vod_remarks": remarks,
                "vod_year": "2026",
            }
            ratio = self._pic_ratio(pic)
            if ratio:
                card["style"] = {"type": "rect", "ratio": ratio}
            cards.append(card)
        return cards

    def _page_result(self, cards, page, text):
        if not cards:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        pages = [int(n) for n in re.findall(r"page=(\d+)", text or "")]
        if pages:
            pagecount = max(pages)
        elif len(cards) >= 12:
            pagecount = page + 1
        else:
            pagecount = page
        if pagecount < page:
            pagecount = page
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": len(cards),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            items = []
            for vid in ids:
                items.append(self._detail(str(vid)))
        except Exception as err:
            return {"list": [], "msg": str(err)}
        return {"list": items}

    def _og_text(self, root, prop):
        values = root.xpath('.//meta[@property="%s"]/@content' % prop)
        if values:
            return values[0].strip()
        return ""

    def _page_related(self, root, vid):
        related = []
        seen = set()
        xpath = (
            './/div[contains(@class, "related-video-width") '
            'or contains(@class, "horizontal-card")]'
        )
        for div in root.xpath(xpath):
            if div.xpath('ancestor::div[@id="playlist-scroll"]'):
                continue
            anchors = div.xpath('.//a[contains(@href, "/watch?v=")]')
            if not anchors:
                continue
            href = anchors[0].get("href") or ""
            match = re.search(r"v=(\d+)", href)
            if not match:
                continue
            rid = match.group(1)
            if rid == vid or rid in seen:
                continue
            title = self._anchor_title(anchors[0])
            if not title:
                continue
            seen.add(rid)
            related.append(
                {"id": rid, "name": self._clean_episode_name(title)}
            )
            if len(related) >= 39:
                break
        return related

    def _playlist_duration(self, root, vid):
        xpath = (
            './/div[@id="playlist-scroll"]//a[contains(@href, "v=%s")]'
            '/ancestor::div[contains(@class, "thumb-container")]'
            '//div[contains(@class, "duration")]/text()'
        ) % vid
        nodes = root.xpath(xpath)
        if nodes:
            return nodes[0].strip()
        return ""

    def _vod_content(self, name, desc, related, vid):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        desc = (desc or "").strip()
        if desc:
            lines.append(self._escape_html(desc))
        else:
            lines.append(self._escape_html(name))
            lines.append("分类：动漫")
            lines.append("片源：" + self.siteUrl)
            lines.append("编号：" + vid)
            if related:
                top = [r["name"] for r in related[:6]]
                lines.append("相关推荐：" + "、".join(top))
        return "\n".join(lines)

    def _episodes(self, name, vid, related):
        main_name = self._clean_episode_name(name)
        if not main_name:
            main_name = "正片"
        lines = []
        for res in _RESOLUTIONS:
            parts = [main_name + "$" + "/watch?v=" + vid + "@" + res]
            for item in related:
                item_name = item["name"]
                if not item_name:
                    continue
                parts.append(
                    item_name + "$" + "/watch?v=" + item["id"] + "@" + res
                )
            lines.append("#".join(parts))
        return "$$$".join(lines)

    def _detail(self, vid):
        url = self.siteUrl + "/watch?v=" + vid
        resp = self._fetch(url)
        if resp.get("code", 0) != 200:
            raise RuntimeError(
                "详情页 HTTP " + str(resp.get("code", 0))
            )
        text = resp.get("text", "") or ""
        if not text:
            raise RuntimeError("详情页为空")
        try:
            root = etree.HTML(text)
        except Exception:
            root = None
        if root is None:
            raise RuntimeError("详情页解析失败")
        name = self._og_text(root, "og:title")
        if not name:
            title_nodes = root.xpath("//title/text()")
            if title_nodes:
                name = title_nodes[0].strip()
        if not name:
            raise RuntimeError("详情页无标题")
        name = self._clean_name(name)
        if not name:
            raise RuntimeError("详情页无标题")
        pic_url = self._og_text(root, "og:image")
        desc = self._og_text(root, "og:description")
        related = self._page_related(root, vid)
        duration = self._playlist_duration(root, vid)
        remarks = "影视"
        if duration:
            remarks = "影视 | " + duration
        content = self._vod_content(name, desc, related, vid)
        pic = self._pic(pic_url) if pic_url else ""
        vod = {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_type": "动漫",
            "vod_year": "2026",
            "vod_area": "日本",
            "vod_remarks": remarks,
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "vod_content": content,
            "vod_play_from": "$$$".join(_LINE_NAMES),
            "vod_play_url": self._episodes(name, vid, related),
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
        }
        ratio = self._pic_ratio(pic_url)
        if ratio:
            vod["style"] = {"type": "rect", "ratio": ratio}
        return vod

    def _page_sources(self, text):
        sources = []
        seen = set()
        for match in re.finditer(
            r'<source[^>]*src=["\']([^"\']+)["\']', text, re.I
        ):
            src = match.group(1).strip()
            if not src or src in seen:
                continue
            seen.add(src)
            res = ""
            res_match = re.search(r"-(1080p|720p|480p)\.mp4", src, re.I)
            if res_match:
                res = res_match.group(1).lower()
            sources.append({"res": res, "url": src})
        if not sources:
            for match in re.finditer(
                r'"(https?://[^"\']+\.mp4[^"\']*)"', text, re.I
            ):
                src = match.group(1)
                if src not in seen:
                    seen.add(src)
                    sources.append({"res": "", "url": src})
        return sources

    def _pick_source(self, sources, res):
        order = [res, "1080p", "720p", "480p"]
        for want in order:
            for item in sources:
                if item.get("res", "") == want:
                    return item.get("url", "")
        if sources:
            return sources[0].get("url", "")
        return ""

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        target = raw
        res = "1080p"
        if "@" in raw:
            target, res = raw.rsplit("@", 1)
            target = target.strip()
            res = res.strip().lower()
        if res not in _RESOLUTIONS:
            res = "1080p"
        if target.startswith("http") and self.isVideoFormat(target):
            headers = {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/",
                "Origin": self.siteUrl,
            }
            return {"parse": 0, "url": target, "header": headers}
        vid = ""
        match = re.search(r"v=(\d+)", target)
        if match:
            vid = match.group(1)
        elif re.match(r"^\d+$", target):
            vid = target
        if not vid:
            return {"parse": 0, "msg": "无效的播放 ID"}
        watch_url = self.siteUrl + "/watch?v=" + vid
        resp = self._fetch(watch_url)
        if resp.get("code", 0) != 200:
            return {"parse": 0, "msg": "播放页请求失败"}
        text = resp.get("text", "") or ""
        sources = self._page_sources(text)
        if not sources:
            return {"parse": 0, "msg": "未找到可播放地址"}
        play_url = self._pick_source(sources, res)
        if not play_url:
            return {"parse": 0, "msg": "未找到可播放地址"}
        headers = {
            "User-Agent": self._ua,
            "Referer": watch_url,
            "Origin": self.siteUrl,
        }
        return {"parse": 0, "url": play_url, "header": headers}

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(
                url,
                {
                    "headers": {
                        "User-Agent": self._ua,
                        "Referer": self.siteUrl + "/",
                        "Accept": "*/*",
                    },
                    "timeout": _TIMEOUT_MS,
                    "buffer": 3,
                },
            )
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
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = self._mime_of(raw)
        if mime:
            return [200, mime, raw]
        return [404, "text/plain", b"bad image magic"]

    def liveContent(self, url=""):
        return {"list": []}

    def action(self, action):
        return {"msg": "不支持此操作"}

    def destroy(self):
        return None

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        if not url:
            return False
        return bool(
            re.search(
                r"\.(mp4|m3u8|mov|mkv|flv|ts|webm|avi)([?#]|$)",
                str(url),
                re.I,
            )
        )

