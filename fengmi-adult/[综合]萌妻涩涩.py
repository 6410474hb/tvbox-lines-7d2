# 萌妻涩涩 FongMi 爬虫 v1.0.1（nl373，2026-12-01）
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


import base64
import gzip
import html
import json
import re
import urllib.parse
import uuid
import zlib

TIMEOUT_MS = 8000

UA = "Mozilla/5.0 (Linux; Android 10; Pixel 4) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"

_SITE_URL = "https://ow63.com"
_COOKIE = "_slide_passed=1"
_BRAND = "影视"
_LINE_MAIN = "默认线路"
_ASPECT = 1.78
_LIMIT = 20

_CATS = [
    ("2de271fa5346688bbf3c43997", "卡通动漫"),
    ("c99de724924fb0cb7e2c44002", "中文字幕"),
    ("67dacecb8ac26e8f7d5244006", "三级伦理"),
    ("77e046be4fb684b5ac9244011", "麻豆传媒"),
    ("5760b563c45cb9440ecd44015", "SM调教"),
    ("c6eda9939931040c13c244315", "国产厂商"),
    ("45b8d242c826c8e541c144041", "日本无码"),
    ("b4f3df22838425d7f53344050", "日本有码"),
    ("959b5c4a27f20bac5a8744300", "水果派解说"),
    ("ce417da52179017a758b44090", "国产专区"),
    ("30d4ae75c07e6ba7a99244091", "主播视讯"),
    ("dc0efbeac2e48363e4dc44092", "蜜桃影像传媒"),
    ("56badc2382c62401051544093", "其他传媒"),
    ("559a0fb9eea811c83c2144094", "欧美性爱"),
    ("857d287bd89de09ebc8044095", "黑料事件"),
    ("b4d77be2699ea65f62ce44096", "91制片厂"),
    ("622e2dc0358dadb5772644097", "台湾swag"),
    ("8dc6e45c854ad145ea5c44098", "精东影业"),
    ("9efa7d0d8e52f4dbebcf44099", "天美传媒"),
    ("8b7c50d1b999adf21b4944100", "美女写真"),
    ("05352fb961012252047244101", "糖心Vlog"),
    ("399165455d5bd267501244102", "星空无限传媒"),
    ("01e6844115cc6421221044103", "葫芦影业"),
    ("e72974d84220b5c8312b44104", "中字无码"),
    ("cdfb6627cbcd1790e83344106", "中字有码"),
    ("ed99d51eddbd6ac1a6fd44107", "女同系列"),
]

_SORTS = [
    ("latest", "最新"),
    ("popular", "热门"),
]


def format_remarks(brand, meta):
    if meta:
        return brand + " | " + meta
    return brand


class Spider(BaseSpider):
    def init(self, extend=""):
        pass

    def _headers(self):
        return {
            "User-Agent": UA,
            "Referer": _SITE_URL + "/zh/",
            "Cookie": _COOKIE,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": "",
                "final_url": "",
            }
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = _SITE_URL + target_url
        headers = self._headers()
        if referer:
            headers["Referer"] = referer
        last_err = ""
        for _attempt in range(2):
            try:
                resp = self.net.req(
                    target_url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
                )
            except Exception as exc:
                last_err = str(exc)
                if _attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": target_url,
                }
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if _attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": target_url,
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {
                    "code": code,
                    "text": text,
                    "bytes": b"",
                    "err": "HTTP %s" % code,
                    "final_url": target_url,
                }
            enc = ""
            headers_out = resp.get("headers") or {}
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
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {
                "code": code,
                "text": text,
                "bytes": raw,
                "err": "",
                "final_url": target_url,
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": target_url,
        }

    def _decode_page(self, text):
        m = re.search(
            r'atob\("([A-Za-z0-9+/=]+)"\)',
            text,
        )
        if m:
            try:
                raw = base64.b64decode(m.group(1))
                return raw.decode("utf-8")
            except Exception:
                pass
        m = re.search(
            r'\(\s*"([0-9a-f]{100,})"\s*,\s*"%"\s*\)',
            text,
        )
        if m:
            try:
                return bytes.fromhex(m.group(1)).decode("utf-8", "replace")
            except Exception:
                pass
        return text

    def _page_html(self, url):
        res = self._fetch(url)
        if res.get("code") != 200:
            return ""
        return self._decode_page(res.get("text", ""))

    def _pic(self, raw_url):
        u = str(raw_url or "").strip().replace("&amp;", "&")
        if not u.startswith("http"):
            return ""
        try:
            base = self.proxyUrl(
                {
                    "type": "img",
                    "url": u,
                }
            )
        except Exception:
            base = ""
        if base:
            return base
        return (
            u
            + "@Referer="
            + _SITE_URL
            + "/"
            + "@User-Agent="
            + urllib.parse.quote(UA)
        )

    def _to_int(self, v, default=1):
        try:
            return int(v)
        except Exception:
            return default

    def _clean(self, s):
        s = str(s or "")
        s = re.sub(r"[\r\n\t]+", " ", s)
        s = re.sub(r"\s+", " ", s)
        return s.strip()

    def _clean_ep_title(self, t):
        t = str(t or "").strip()
        t = re.sub(r"[$#\r\n\t]+", " ", t)
        return t.strip()

    def _parse_cards(self, html):
        items = []
        seen = {}
        for m in re.finditer(
            r'<a[^>]*href="/zh/screen/([a-z0-9-]+)"[^>]*>',
            html,
        ):
            tag = m.group(0)
            tm = re.search(
                r'title="([^"]{2,200})"',
                tag,
            )
            if not tm:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            ahead = html[m.start():m.start() + 1200]
            im = re.search(
                r'<img[^>]+src="([^"]+)"',
                ahead,
            )
            if not im:
                continue
            seen[vid] = True
            title = self._clean(tm.group(1))
            if not title:
                continue
            pic = self._pic(im.group(1))
            behind = html[max(0, m.start() - 400):m.start()]
            badge = ""
            bm = re.search(
                r'<i class="source-badge[^"]*">([^<]{1,20})</i>',
                behind,
            )
            if bm:
                badge = self._clean(bm.group(1))
            dur = ""
            dm = re.search(
                r'class="video-duration[^"]*"[^>]*>([^<]{1,20})<',
                ahead,
            )
            if dm:
                dur = self._clean(dm.group(1))
            meta = ""
            if badge and dur:
                meta = badge + " | " + dur
            elif badge:
                meta = badge
            elif dur:
                meta = dur
            card = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": format_remarks(_BRAND, meta),
                "style": {
                    "type": "rect",
                    "ratio": _ASPECT,
                },
            }
            items.append(card)
        return items

    def _parse_total(self, html):
        m = re.search(
            r"共:\s*<strong>(\d+)</strong>",
            html,
        )
        if not m:
            return None
        try:
            return int(m.group(1))
        except Exception:
            return None

    def _page(self, items, pg, total=None, limit=_LIMIT):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": limit,
                "total": 0,
            }
        if total is None:
            return {
                "list": items,
                "page": pg,
                "pagecount": (len(items) + limit - 1) // limit,
                "limit": limit,
                "total": len(items),
            }
        pagecount = (total + limit - 1) // limit
        if pagecount < 1:
            pagecount = 1
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def _brand_head(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + _SITE_URL.replace("https://", ""),
            "━" * 28,
            "━" * 7,
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("片名：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + _BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        lines.append("━" * 7)
        lines.append("影视 | TG群: @channel")
        return "\n".join(lines)

    def _extract_config(self, html_text):
        m = re.search(
            r'data-player-config="([^"]*)"',
            html_text,
        )
        if not m:
            return None
        try:
            cfg = json.loads(html.unescape(m.group(1)))
        except Exception:
            return None
        if not isinstance(cfg, dict):
            return None
        return cfg

    def _player_config(self, vid):
        url = _SITE_URL + "/zh/screen/" + urllib.parse.quote(str(vid))
        html_text = self._page_html(url)
        if not html_text:
            return None
        return self._extract_config(html_text)

    def _related(self, cfg, html_text):
        fanhao = str(cfg.get("fanhao") or "").strip()
        if not fanhao:
            return []
        source = "guochan"
        sm = re.search(
            r'data-source="([^"]*)"',
            html_text,
        )
        if sm and sm.group(1) in ("guochan", "missav"):
            source = sm.group(1)
        params = {
            "uuid": str(uuid.uuid4()),
            "source": source,
            "id": fanhao,
            "key": fanhao if source == "missav" else "",
        }
        try:
            resp = self.net.req(
                _SITE_URL + "/zh/api/video-related",
                {
                    "params": params,
                    "headers": self._headers(),
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                },
            )
        except Exception:
            return []
        if resp.get("error"):
            return []
        if not 200 <= resp.get("code", 0) < 300:
            return []
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        enc = ""
        headers_out = resp.get("headers") or {}
        if isinstance(headers_out, dict):
            enc = headers_out.get("Content-Encoding", "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                return []
        elif enc == "deflate" or raw[:1] == b"\x78":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            return []
        if not isinstance(data, dict):
            return []
        items = data.get("data")
        if not isinstance(items, list):
            return []
        recs = []
        for item in items:
            if not isinstance(item, dict):
                continue
            href = str(item.get("href") or "")
            title = self._clean_ep_title(item.get("title"))
            if not href or not title:
                continue
            rid = href.rsplit("/", 1)[-1].strip()
            if not rid:
                continue
            recs.append(
                {
                    "vod_id": rid,
                    "title": title,
                }
            )
        return recs

    def _episodes(self, vid, recs):
        eps = ["正片$" + str(vid)]
        for r in (recs or []):
            if not isinstance(r, dict):
                continue
            rid = r.get("vod_id")
            rt = self._clean_ep_title(r.get("title"))
            if rid is None or not rt:
                continue
            eps.append(rt + "$rec" + str(rid))
        return "#".join(eps)

    def _detail(self, video_id):
        vid = str(video_id or "")
        if not vid:
            return None
        url = _SITE_URL + "/zh/screen/" + urllib.parse.quote(vid)
        html_text = self._page_html(url)
        if not html_text:
            return None
        cfg = self._extract_config(html_text)
        if not cfg:
            return None
        title = self._clean(cfg.get("title"))
        if not title:
            return None
        pic = self._pic(cfg.get("img"))
        raw_pic = str(cfg.get("img") or "").strip().replace("&amp;", "&")
        bg_pic = raw_pic if raw_pic.startswith("http") else ""
        duration = ""
        dm = re.search(
            r'data-duration="([^"]*)"',
            html_text,
        )
        if dm:
            duration = self._clean(dm.group(1))
        tags = cfg.get("recommendationTags")
        if not isinstance(tags, list):
            tags = []
            tm = re.search(
                r'data-tags="([^"]*)"',
                html_text,
            )
            if tm:
                try:
                    parsed = json.loads(html.unescape(tm.group(1)))
                except Exception:
                    parsed = []
                if isinstance(parsed, list):
                    tags = parsed
        genres = []
        for tag in tags:
            name = self._clean(tag)
            if name and name not in genres:
                genres.append(name)
        recs = self._related(cfg, html_text)
        rec_names = []
        for rec in recs:
            if isinstance(rec, dict):
                rec_names.append(rec.get("title") or "")
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": bg_pic,
            "vod_background": bg_pic,
            "vod_banner": bg_pic,
            "type_name": "",
            "vod_year": "",
            "vod_area": "",
            "vod_lang": "",
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "vod_remarks": format_remarks(_BRAND, duration),
            "vod_content": self._brand_content(title, "", vid, rec_names),
            "vod_play_from": _LINE_MAIN,
            "vod_play_url": self._episodes(vid, recs),
            "style": {
                "type": "rect",
                "ratio": _ASPECT,
            },
        }
        if genres:
            vod["vod_type"] = " / ".join(genres)
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            res = self._detail(video_id)
            if res is None:
                return {
                    "list": [],
                    "msg": "详情未返回：" + str(video_id),
                }
            responses.append(res)
        return {
            **responses[0],
            "list": [item for response in responses for item in response["list"]],
        }

    def homeContent(self, filter):
        cats = []
        for cid, name in _CATS:
            cats.append(
                {
                    "type_id": cid,
                    "type_name": name,
                }
            )
        result = {"class": cats}
        if filter:
            filters = {}
            for cid, _name in _CATS:
                filters[cid] = [
                    {
                        "key": "sort",
                        "name": "排序",
                        "init": "latest",
                        "value": [
                            {"n": n, "v": v} for v, n in _SORTS
                        ],
                    }
                ]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        html_text = self._page_html(_SITE_URL + "/")
        if not html_text:
            return {"list": []}
        cards = self._parse_cards(html_text)
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        sort = "latest"
        if isinstance(extend, dict):
            sort = extend.get("sort") or "latest"
        if sort not in ("latest", "popular"):
            sort = "latest"
        if pg == 1:
            url = _SITE_URL + "/zh/browse/" + str(tid) + "?order=" + sort
        else:
            url = (
                _SITE_URL
                + "/zh/browse/"
                + str(tid)
                + "/page/"
                + str(pg)
                + "?order="
                + sort
            )
        html_text = self._page_html(url)
        if not html_text:
            return self._page([], pg)
        cards = self._parse_cards(html_text)
        total = self._parse_total(html_text)
        return self._page(cards, pg, total)

    def searchContent(self, key, quick, pg):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page([], pg)
        q = urllib.parse.quote(keyword)
        if pg == 1:
            url = _SITE_URL + "/zh/lookup?keyword=" + q
        else:
            url = (
                _SITE_URL
                + "/zh/lookup/page/"
                + str(pg)
                + "?keyword="
                + q
            )
        html_text = self._page_html(url)
        if not html_text:
            return self._page([], pg)
        cards = self._parse_cards(html_text)
        total = self._parse_total(html_text)
        return self._page(cards, pg, total)

    def _play_headers(self):
        return {
            "User-Agent": UA,
            "Referer": _SITE_URL + "/zh/",
            "Origin": _SITE_URL,
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        vid = str(id or "")
        if vid.startswith("rec"):
            vid = vid[3:]
        if not vid:
            return {
                "parse": 0,
                "msg": "无效的播放 ID",
                "url": "",
                "header": self._play_headers(),
            }
        cfg = self._player_config(vid)
        if not cfg:
            return {
                "parse": 0,
                "msg": "详情未返回",
                "url": "",
                "header": self._play_headers(),
            }
        url = str(cfg.get("url") or "").replace("\\/", "/").strip()
        if not url.startswith("http"):
            return {
                "parse": 0,
                "msg": "播放地址未返回",
                "url": "",
                "header": self._play_headers(),
            }
        result = {
            "parse": 0,
            "url": url,
            "header": self._play_headers(),
        }
        if ".m3u8" not in url.lower():
            result["format"] = "hls"
        return result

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
                        "User-Agent": UA,
                        "Referer": _SITE_URL + "/zh/",
                        "Accept": "*/*",
                    },
                    "timeout": TIMEOUT_MS,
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
        if not mime:
            return [404, "text/plain", b"bad image magic"]
        return [200, mime, raw]

    def _mime_of(self, raw):
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if raw[:4] == b"GIF8":
            return "image/gif"
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def action(self, value):
        return {"msg": "不支持此操作"}

    def liveContent(self, url=""):
        return {"list": []}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        low = (url or "").lower()
        if any(
            bad in low for bad in (
                "preview.mp4",
                "sample.mp4",
                "trailer.mp4",
                "top_banner",
                "55287.mp4",
                "native-ad",
                "stat.php",
            )
        ):
            return False
        return any(
            k in low for k in (
                ".m3u8",
                ".mp4",
                "streamhls",
                "master.m3u8",
                ".flv",
                ".ts",
            )
        )

    def destroy(self):
        pass

