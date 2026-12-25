# 午夜剧场 FongMi 爬虫 v1.1.1（Roman，2026-12-01）

import re
import json
import base64
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    DEFAULT_HOST = "https://due.wyjc9.xyz"
    FALLBACK_HOSTS = [
        "https://bra.wyjc7.quest",
    ]
    DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    BRAND = "影视"
    LINE_NAME = "正片"
    RELATED_LINE = "相关推荐"
    CARD_REMARKS = "影视 | 高清"
    DETAIL_REMARKS = "影视 | 高清正片"
    SUMMARY_BODY = "【影片信息】午夜剧场专属高清线路，秒播流畅观看。"
    DETAIL_EMPTY_MSG = "详情页面为空"
    PLAY_FAIL_MSG = "未能定位有效播放资源"
    POSTER_RATIO = 1.78
    PAGE_SIZE = 84
    HOME_SIZE = 24
    TIMEOUT_MS = 8000

    CLASSES = [
        ("/vodtype/21.html", "国产精品"),
        ("/vodtype/22.html", "无码专区"),
        ("/vodtype/23.html", "中文字幕"),
        ("/vodtype/20.html", "美女写真"),
        ("/vodtype/26.html", "亚洲情色"),
        ("/vodtype/25.html", "人妻熟女"),
        ("/vodtype/27.html", "制服丝袜"),
        ("/vodtype/28.html", "SM捆绑"),
        ("/vodtype/30.html", "三级伦理"),
        ("/vodtype/24.html", "强奸乱伦"),
        ("/vodtype/29.html", "自淫系列"),
    ]

    IMG_OK = re.compile(r"\.(?:jpe?g|png|webp|gif)(?:[?#]|$)", re.I)
    CARD_RE = re.compile(r"<a[^>]+href=['\"](/\d+\.html)['\"][^>]*>([\s\S]*?)</a>", re.I)
    STREAM_RE = re.compile(r"\.(?:m3u8|mp4)(?:[?#]|$)", re.I)
    MEDIA_SUFFIXES = [
        ".m3u8",
        ".mp4",
        ".flv",
        ".ts",
        ".mkv",
        ".webm",
        ".mov",
        ".mpd",
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.host = self.DEFAULT_HOST
        self._home_host = self.DEFAULT_HOST

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend:
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        custom = ""
        if isinstance(cfg, dict):
            custom = str(cfg.get("host", "") or "").strip()
        if custom and custom.startswith("http"):
            self.host = custom.rstrip("/")
        else:
            self.host = self.DEFAULT_HOST
        self._home_host = self.host
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return (".m3u8" in low) or (".mp4" in low) or (".flv" in low) or (".mpd" in low)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _enc(self, s):
        return quote(str(s or ""), safe="!*'()")

    def _unescape(self, s):
        out = str(s or "")
        out = out.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        out = out.replace("&quot;", '"')
        out = re.sub(r"&#0?39;", "'", out)
        out = out.replace("&nbsp;", " ")
        return out

    def _abs_url(self, u, host):
        s = str(u or "").strip().replace("\\/", "/")
        if not s:
            return ""
        if s.startswith("//"):
            return "https:" + s
        if s.startswith("http"):
            return s
        if s.startswith("/"):
            return host + s
        return host + "/" + s

    def _format_poster(self, raw, host):
        if not raw:
            return ""
        pic = self._abs_url(str(raw).strip().replace("&amp;", "&"), host)
        if not pic:
            return ""
        return pic + "@Referer=" + self._enc(host + "/") + "&User-Agent=" + self._enc(self.DEFAULT_UA)

    def _fetch(self, url, referer=None):
        headers = {
            "User-Agent": self.DEFAULT_UA,
            "Referer": referer or (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "X-Requested-With": "XMLHttpRequest",
        }
        known = []
        for cand in [self.host, self._home_host] + list(self.FALLBACK_HOSTS):
            if cand and cand not in known:
                known.append(cand)
        rest = None
        for prefix in known:
            if url.startswith(prefix):
                tail = url[len(prefix):]
                if tail == "" or tail[0] in "/?#":
                    rest = tail
                    break
        for base in known:
            target = base + rest if rest is not None else url
            try:
                resp = self.net.req(target, {
                    "headers": headers,
                    "timeout": self.TIMEOUT_MS,
                    "buffer": 3,
                })
            except Exception:
                continue
            if not isinstance(resp, dict):
                continue
            if resp.get("error"):
                continue
            code = resp.get("code", 0)
            if not isinstance(code, int):
                code = 0
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                text = raw
            elif isinstance(raw, (bytes, bytearray)):
                text = bytes(raw).decode("utf-8", "replace")
            else:
                text = ""
            if base != self.host:
                self.host = base
            return code, text, base
        return -1, "", self.host

    def _url_path(self, u):
        s = str(u or "").split("?")[0].split("#")[0]
        m = re.match(r"https?://[^/]+(/.*)?$", s, re.I)
        if m:
            return m.group(1) or "/"
        return s

    def _has_detail_evidence(self, doc):
        s = doc or ""
        stream = bool(
            re.search(r"const\s+rawUrl\s*=", s, re.I)
            or re.search(r"player_data|player_aaaa|mac_player_data", s, re.I)
            or re.search(r"<video[^>]+src=['\"][^'\"]+['\"]", s, re.I)
            or re.search(r"['\"]https?://[^'\"]+\.(?:m3u8|mp4)[^'\"]*['\"]", s, re.I)
        )
        if stream:
            return True
        related = self.RELATED_LINE in s
        if related and "类型：" in s:
            return True
        tm = re.search(r"<title>([\s\S]*?)</title>", s, re.I)
        if related and tm and tm.group(1).strip().startswith("正在播放"):
            return True
        return False

    def _parse_cards(self, html, host):
        items = []
        if not html:
            return items
        seen = set()
        for m in self.CARD_RE.finditer(html):
            href = m.group(1)
            whole = m.group(0)
            open_tag = whole[:whole.index(">") + 1]
            inner = m.group(2)
            title = ""
            tm = re.search(r"title=['\"]([^'\"]+)['\"]", open_tag, re.I)
            if tm:
                title = tm.group(1)
            pic = ""
            im = re.search(r"<img[^>]+>", inner, re.I)
            if im:
                alt = re.search(r"alt=['\"]([^'\"]+)['\"]", im.group(0), re.I)
                if not title and alt:
                    title = alt.group(1)
                sm = re.search(r"src=['\"]([^'\"]+)['\"]", im.group(0), re.I)
                if sm and self.IMG_OK.search(sm.group(1).strip()):
                    pic = sm.group(1).strip()
            clean_href = self._abs_url(href, host)
            if clean_href in seen:
                continue
            if not title:
                continue
            title = self._unescape(title.strip())
            if not title or title == "午夜剧场":
                continue
            seen.add(clean_href)
            pic_abs = self._abs_url(pic, host) if pic else ""
            vod_id = clean_href + "@@" + pic_abs if pic_abs else clean_href
            items.append({
                "vod_id": vod_id,
                "vod_name": title,
                "vod_pic": self._format_poster(pic_abs, host) if pic_abs else "",
                "vod_remarks": self.CARD_REMARKS,
                "style": {
                    "type": "rect",
                    "ratio": self.POSTER_RATIO,
                },
            })
        return items

    def homeContent(self, filter):
        classes = []
        for cid, name in self.CLASSES:
            classes.append({
                "type_id": cid,
                "type_name": name,
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        status, doc, host = self._fetch(self.host + self.CLASSES[0][0], self.host + "/")
        if status != 200:
            return {
                "list": [],
            }
        return {
            "list": self._parse_cards(doc, host)[:self.HOME_SIZE],
        }

    def _page_result(self, page, items):
        n = len(items)
        if n == 0:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": self.PAGE_SIZE,
                "total": 0,
            }
        if n >= self.PAGE_SIZE:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": self.PAGE_SIZE,
            "total": (page - 1) * self.PAGE_SIZE + n,
        }

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        category_id = str(tid or "").strip() or self.CLASSES[0][0]
        path = category_id if category_id.startswith("/") else ("/" + category_id)
        if page > 1:
            path = path.replace(".html", "-" + str(page) + ".html", 1)
        status, doc, host = self._fetch(self.host + path, self.host + "/")
        items = self._parse_cards(doc, host) if status == 200 else []
        return self._page_result(page, items)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result(page, [])
        enc = self._enc(keyword)
        if page > 1:
            path = "/s/" + enc + "/page/" + str(page) + ".html"
        else:
            path = "/s/" + enc + ".html"
        status, doc, host = self._fetch(self.host + path, self.host + "/")
        items = self._parse_cards(doc, host) if status == 200 else []
        return self._page_result(page, items)

    def _detail_title(self, html):
        m = re.search(r"<title>([\s\S]*?)</title>", html, re.I)
        if not m:
            return ""
        t = self._unescape(m.group(1).strip())
        t = re.sub(r"^正在播放\s*[:：]\s*", "", t)
        t = re.sub(r"\s*[-–—]\s*午夜剧场\s*$", "", t)
        return t.strip()

    def _brand_block(self, host):
        lines = [
            "影视交流群: @channel",
            "当前主站: " + host,
            "━" * 28,
        ]
        return "\n".join(lines)

    def _episode_name(self, name):
        return str(name).replace("$", "_").replace("#", "_")

    def _detail(self, video_id):
        raw = str(video_id or "")
        if not raw.strip():
            raise ValueError(self.DETAIL_EMPTY_MSG)
        page_part = raw.split("@@")[0]
        card_poster = raw.split("@@", 1)[1] if "@@" in raw else ""
        target = page_part if page_part.startswith("http") else self._abs_url(page_part, self.host)
        status, doc, host = self._fetch(target, self.host + "/")
        if status != 200 or not doc:
            raise ValueError(self.DETAIL_EMPTY_MSG)
        if not self._has_detail_evidence(doc):
            status, doc, host = self._fetch(target, self.host + "/")
            if status != 200 or not doc or not self._has_detail_evidence(doc):
                raise ValueError(self.DETAIL_EMPTY_MSG)
        title = self._detail_title(doc) or "精彩正片"
        vod_pic_raw = ""
        if card_poster and self.IMG_OK.search(card_poster):
            vod_pic_raw = card_poster
        if not vod_pic_raw:
            for im in re.finditer(r"<img[^>]+>", doc, re.I):
                alt = re.search(r"alt=['\"]([^'\"]+)['\"]", im.group(0), re.I)
                if alt and self._unescape(alt.group(1).strip()) == title:
                    sm = re.search(r"src=['\"]([^'\"]+)['\"]", im.group(0), re.I)
                    if sm and self.IMG_OK.search(sm.group(1).strip()):
                        vod_pic_raw = self._abs_url(sm.group(1).strip(), host)
                        break
        genres = []
        gm = re.search(r"类型：[\s\S]{0,120}?>([^<>]{2,20})<", doc, re.I)
        if gm:
            genres.append(self._unescape(gm.group(1).strip()))
        year = ""
        ym = re.search(r"时间：[\s\S]{0,120}?(\d{4})-\d{2}-\d{2}", doc, re.I)
        if ym:
            year = ym.group(1)
        page_url = self._abs_url(page_part, host)
        poster = self._format_poster(vod_pic_raw, host) if vod_pic_raw else ""
        poster_plain = self._abs_url(str(vod_pic_raw).strip().replace("&amp;", "&"), host) if vod_pic_raw else ""
        content = self._brand_block(host) + "\n" + self.SUMMARY_BODY
        main_eps = [
            self._episode_name(title) + "$" + json.dumps({"playUrl": page_url}, ensure_ascii=False),
        ]
        ridx = doc.find(self.RELATED_LINE)
        if ridx >= 0:
            for card in self._parse_cards(doc[ridx:], host):
                if self._url_path(card["vod_id"].split("@@")[0]) != self._url_path(page_url):
                    main_eps.append(self._episode_name(card["vod_name"]) + "$" + "rel:" + card["vod_id"])
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster_plain,
            "vod_background": poster_plain,
            "vod_banner": poster_plain,
            "vod_year": year,
            "vod_remarks": self.DETAIL_REMARKS,
            "vod_actor": "",
            "vod_director": "",
            "vod_content": content,
            "vod_play_from": self.LINE_NAME,
            "vod_play_url": "#".join(main_eps),
        }
        if genres:
            vod["vod_class"] = ",".join(genres)
        return {
            "list": [vod],
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        vods = []
        for video_id in ids:
            try:
                resp = self._detail(video_id)
            except ValueError as e:
                return {
                    "list": [],
                    "msg": str(e),
                }
            vods.extend(resp.get("list", []))
        return {
            "list": vods,
        }

    def _b64_decode_utf8(self, s):
        try:
            raw = str(s or "")
            raw += "=" * (-len(raw) % 4)
            return base64.b64decode(raw).decode("utf-8", "replace")
        except Exception:
            return ""

    def _decode_play_url(self, u, enc):
        out = str(u or "")
        try:
            if str(enc) == "1":
                out = unquote(out)
            elif str(enc) == "2":
                d = self._b64_decode_utf8(out)
                if d:
                    out = unquote(d)
        except Exception:
            pass
        return out.replace("\\/", "/")

    def _extract_player_url(self, html):
        s = str(html or "")
        rm = re.search(r"const\s+rawUrl\s*=\s*['\"]([^'\"]+)['\"]", s, re.I)
        if rm:
            return rm.group(1).strip()
        pm = re.search(r"(?:player_data|player_aaaa|mac_player_data)[\s\S]*?['\"]url['\"]\s*:\s*['\"]([^'\"]+)['\"]", s, re.I)
        if pm:
            em = re.search(r"(?:player_data|player_aaaa|mac_player_data)[\s\S]*?['\"]encrypt['\"]\s*:\s*(\d+)", s, re.I)
            return self._decode_play_url(pm.group(1), em.group(1) if em else "0")
        vm = re.search(r"<video[^>]+src=['\"]([^'\"]+)['\"]", s, re.I)
        if vm:
            return vm.group(1).strip()
        mm = re.search(r"['\"](https?://[^'\"]+\.m3u8[^'\"]*)['\"]", s, re.I)
        if mm:
            return mm.group(1).strip()
        mp = re.search(r"['\"](https?://[^'\"]+\.mp4[^'\"]*)['\"]", s, re.I)
        if mp:
            return mp.group(1).strip()
        return ""

    def _play_headers(self):
        return {
            "User-Agent": self.DEFAULT_UA,
            "Referer": self.host + "/",
        }

    def _play_result(self, url):
        result = {
            "parse": 0,
            "url": url,
            "header": self._play_headers(),
        }
        path = str(url or "").split("?")[0].split("#")[0].rstrip("/").lower()
        has_suffix = False
        for suffix in self.MEDIA_SUFFIXES:
            if path.endswith(suffix):
                has_suffix = True
                break
        if not has_suffix:
            result["format"] = "hls"
        return result

    def _play_fail(self):
        return {
            "parse": 0,
            "url": "",
            "msg": self.PLAY_FAIL_MSG,
        }

    def _resolve_page(self, page_url):
        if not page_url or not str(page_url).startswith("http"):
            return self._play_fail()
        page_url = str(page_url)
        if self.STREAM_RE.search(page_url):
            return self._play_result(page_url)
        status, doc, host = self._fetch(page_url, self.host + "/")
        if status == -1:
            return self._play_fail()
        u = self._extract_player_url(doc)
        if u and u.startswith("http"):
            target = self._abs_url(u, host)
            return self._play_result(target)
        return {
            "parse": 1,
            "url": page_url,
            "header": self._play_headers(),
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if raw.startswith("rel:"):
            target = raw[4:].strip()
            if not target:
                return self._play_fail()
            page = target.split("@@")[0]
            if not page.startswith("http"):
                page = self._abs_url(page, self.host)
            return self._resolve_page(page)
        if raw.startswith("{"):
            try:
                obj = json.loads(raw)
            except Exception:
                obj = None
            if isinstance(obj, dict):
                if obj.get("notice"):
                    return {
                        "parse": 0,
                        "msg": str(obj["notice"]),
                    }
                page = str(obj.get("playUrl") or obj.get("url") or "")
                return self._resolve_page(page)
            return self._play_fail()
        if raw.startswith("http"):
            return self._resolve_page(raw)
        return self._play_fail()

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

