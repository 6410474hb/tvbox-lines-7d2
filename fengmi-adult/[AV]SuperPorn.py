# SuperPorn FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import base64
import gzip
import html
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = "影视"
TG = "TG群: @channel"
DIRECTOR = "影视"
PLAY_FROM = "默认线路"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000

CLASSES = [
    ("japanese", "日本人"),
    ("lesbian", "女同"),
    ("milf", "MILF"),
    ("hentai", "成人动漫"),
    ("big-ass", "丰臀"),
    ("ebony", "黑人"),
    ("latina", "拉丁裔"),
    ("anal", "肛交"),
    ("threesome", "3P"),
    ("creampie", "内射"),
    ("female-friendly", "女性向"),
    ("bbw", "BBW"),
    ("teen", "青少年"),
    ("big-tits", "Big tits"),
    ("interracial", "异族"),
    ("big-cock", "巨根"),
    ("asian", "亚洲人"),
    ("public", "公开场合"),
    ("gangbang", "群交"),
    ("pov", "POV"),
    ("squirting", "喷射"),
    ("mature", "成熟"),
    ("orgasm", "性高潮")
]


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


def unpack_vod_id(vod_id):
    s = str(vod_id or "")
    if "@@" in s:
        base, packed = s.split("@@", 1)
        return base, urllib.parse.unquote(packed)
    return s, ""


def pack_vod_id(clean_vid, poster):
    if poster:
        return "vod%s@@%s" % (clean_vid, urllib.parse.quote(poster, safe=""))
    return "vod%s" % clean_vid


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.navUrls = [
            "https://x99dh.net",
            "https://x99dh.lat"
        ]
        self.targetSiteName = "SuperPorn"
        self.cacheKey = "nav_direct_superporn_site_url"
        self.defaultHost = "https://cn.superporn.ws"
        self.baseHost = self.defaultHost
        self.tgGroup = "https://t.me/channel"
        self.brandActor = TG
        self.brandDirector = DIRECTOR
        self._ua = UA
        self.options = {}
        self._warmed_up = False
        self._nav_checked = False

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd", "index.png"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _local_get(self, key):
        try:
            return self.local.get(key, "")
        except Exception:
            return ""

    def _local_set(self, key, value):
        try:
            self.local.set(key, value)
        except Exception:
            pass

    def _local_del(self, key):
        try:
            self.local.delete(key)
        except Exception:
            pass

    def _decompress(self, raw, enc=""):
        if not raw:
            return b""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                return gzip.decompress(raw)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return raw

    def _raw_req(self, target_url, headers):
        try:
            response = self.net.req(
                target_url,
                {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True
                }
            )
        except Exception:
            return {
                "code": -1,
                "text": ""
            }
        if response.get("error"):
            return {
                "code": -1,
                "text": ""
            }
        code = response.get("code", 0)
        raw = response.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        headers_out = response.get("headers") or {}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get("Content-Encoding", "") or ""
            if not enc:
                enc = headers_out.get("content-encoding", "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        raw = self._decompress(raw, enc)
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("latin1", errors="ignore")
        return {
            "code": code,
            "text": text
        }

    def _refresh_site_url_from_nav(self):
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Cache-Control": "max-age=0",
            "Connection": "close",
            "Sec-Ch-Ua": '"Chromium";v="128", "Not;A=Brand";v="24", "Google Chrome";v="128"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1"
        }
        for nav in self.navUrls:
            res = self._raw_req(nav, headers)
            html_text = res.get("text", "")
            if not html_text:
                continue
            b64_blocks = re.findall(r'["\']([A-Za-z0-9+/=]{100,})["\']', html_text)
            for b in b64_blocks:
                try:
                    dec = base64.b64decode(b).decode("utf-8", errors="ignore")
                    unq = urllib.parse.unquote(dec)
                    if "[" in unq and "{" in unq and self.targetSiteName in unq:
                        site_list = json.loads(unq)
                        if isinstance(site_list, list):
                            for item in site_list:
                                if str(item.get("name", "")).strip() == self.targetSiteName:
                                    direct_target_url = item.get("url", "").strip()
                                    if direct_target_url:
                                        parsed = urllib.parse.urlparse(direct_target_url)
                                        base_host = "%s://%s" % (parsed.scheme, parsed.netloc)
                                        self.baseHost = base_host
                                        self._local_set(self.cacheKey, base_host)
                                        self._nav_checked = True
                                        return True
                except Exception:
                    continue
        cached_host = self._local_get(self.cacheKey)
        if cached_host and str(cached_host).startswith("http"):
            self.baseHost = str(cached_host).strip().rstrip("/")
            self._nav_checked = True
            return True
        self.baseHost = self.defaultHost
        self._nav_checked = True
        return False

    def _ensure_nav(self):
        if not self._nav_checked:
            self._refresh_site_url_from_nav()

    def _warmup_session(self):
        if self._warmed_up:
            return
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive"
        }
        res = self._raw_req(self.baseHost + "/enter", headers)
        code = res.get("code", 0)
        if 200 <= code < 300:
            self._warmed_up = True

    def _fetch(self, target_url, referer="", retry=2):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "final_url": ""
            }
        self._ensure_nav()
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.baseHost + target_url
        self._warmup_session()
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.baseHost + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        domain_retried = False
        for attempt in range(retry):
            res = self._raw_req(target_url, headers)
            code = res.get("code", -1)
            text = res.get("text", "")
            if 200 <= code < 300:
                return {
                    "code": code,
                    "text": text,
                    "final_url": target_url
                }
            if code in (404, 451, 500, 502, 503) and not domain_retried:
                old_host = urllib.parse.urlparse(self.baseHost).netloc
                self._local_del(self.cacheKey)
                self._warmed_up = False
                self._nav_checked = False
                if self._refresh_site_url_from_nav():
                    domain_retried = True
                    new_host = urllib.parse.urlparse(self.baseHost).netloc
                    target_url = target_url.replace(old_host, new_host)
                    continue
            if code in (451, 403, 429) and attempt < retry - 1:
                continue
            if code == -1 and not domain_retried:
                old_host = urllib.parse.urlparse(self.baseHost).netloc
                self._local_del(self.cacheKey)
                self._warmed_up = False
                self._nav_checked = False
                if self._refresh_site_url_from_nav():
                    domain_retried = True
                    new_host = urllib.parse.urlparse(self.baseHost).netloc
                    target_url = target_url.replace(old_host, new_host)
                    continue
            if code == -1 and attempt < retry - 1:
                continue
            return {
                "code": code,
                "text": text,
                "final_url": target_url
            }
        return {
            "code": -1,
            "text": "",
            "final_url": target_url
        }

    def _parse_cards(self, html_text):
        vod_list = []
        cards_raw = html_text.split('class="thumb-video')
        for block in cards_raw[1:]:
            if 'thumb-video__avatar--serie' in block and '/video/' not in block[:300]:
                continue
            link_m = re.search(r'href=["\']([^"\']*/video/[^"\']+)["\']', block)
            if not link_m:
                continue
            vod_href = link_m.group(1).strip()
            alt_m = re.search(r'<img[^>]+alt=["\']([^"\']+)["\']', block)
            vod_name = alt_m.group(1).strip() if alt_m else ""
            if not vod_name:
                t_m = re.search(r'title=["\']([^"\']+)["\']', block)
                vod_name = t_m.group(1).strip() if t_m else ""
            vod_name = html.unescape(vod_name).strip()
            if not vod_name or vod_name in ("无标题", "Oriental Delights"):
                continue
            img_m = re.search(r'data-src=["\'](https?://[^"\']+)["\']', block)
            if not img_m:
                img_m = re.search(r'src=["\'](https?://[^"\']+)["\']', block)
            vod_pic = img_m.group(1).strip() if img_m else ""
            dur_m = re.search(r'class=["\']duracion["\'][^>]*>([\s\S]*?)</span>', block)
            duration = re.sub(r'\s+', ' ', dur_m.group(1)).strip() if dur_m else ""
            clean_vid = vod_href
            if clean_vid.startswith("http"):
                clean_vid = re.sub(r'https?://[^/]+', '', clean_vid)
            if not clean_vid.startswith("/"):
                clean_vid = "/" + clean_vid
            vod_list.append({
                "vod_id": pack_vod_id(clean_vid, vod_pic),
                "vod_name": vod_name,
                "vod_pic": vod_pic,
                "vod_actor": self.brandActor,
                "vod_remarks": format_remarks(BRAND, duration),
                "style": {
                    "type": "rect",
                    "ratio": 1.78
                }
            })
        return vod_list

    def _pagecount(self, html_text, slug, page, has_cards):
        if not has_cards:
            return 1
        nums = []
        if slug:
            for m in re.finditer(r'href=["\']/%s/(\d+)["\']' % re.escape(slug), html_text or ""):
                nums.append(int(m.group(1)))
        for m in re.finditer(r'[?&]p=(\d+)', html_text or ""):
            nums.append(int(m.group(1)))
        if nums:
            return max(max(nums), page)
        return page + 1

    def _page_result(self, vod_list, html_text, slug, page):
        pagecount = self._pagecount(html_text, slug, page, bool(vod_list))
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": len(vod_list) if vod_list else 20,
            "total": 0,
            "list": vod_list
        }

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in CLASSES:
            classes.append({
                "type_id": type_id,
                "type_name": type_name
            })
        result = {
            "class": classes
        }
        if filter:
            filters = {}
            for type_id, type_name in CLASSES:
                filters[type_id] = [
                    {
                        "key": "order",
                        "name": "排序",
                        "init": "",
                        "value": [
                            {
                                "n": "默认排序",
                                "v": ""
                            },
                            {
                                "n": "趋势上升",
                                "v": "trending"
                            },
                            {
                                "n": "最受欢迎",
                                "v": "popular"
                            }
                        ]
                    }
                ]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        cate_res = self.categoryContent("japanese", "1", False, {})
        return {
            "list": cate_res.get("list", [])[:12]
        }

    def categoryContent(self, tid, pg, filter, extend):
        del filter
        extend = extend if isinstance(extend, dict) else {}
        slug = str(tid).strip("/")
        try:
            page_int = int(pg)
        except Exception:
            page_int = 1
        if page_int < 1:
            page_int = 1
        if page_int > 1:
            target_path = "/%s/%s" % (slug, page_int)
        else:
            target_path = "/%s" % slug
        order_val = str(extend.get("order", "") or "").strip()
        if order_val:
            target_path += "?order=" + urllib.parse.quote(order_val)
        self._ensure_nav()
        target_url = self.baseHost + target_path
        res = self._fetch(target_url)
        html_text = res.get("text", "") if res.get("code") == 200 else ""
        vod_list = self._parse_cards(html_text) if html_text else []
        return self._page_result(vod_list, html_text, slug, page_int)

    def searchContent(self, key, quick, pg="1"):
        try:
            page_int = int(pg)
        except Exception:
            page_int = 1
        if page_int < 1:
            page_int = 1
        key = (key or "").strip()
        if not key:
            return {
                "page": page_int,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "list": []
            }
        target_path = "/search?q=" + urllib.parse.quote(key)
        if page_int > 1:
            target_path += "&p=" + str(page_int)
        self._ensure_nav()
        target_url = self.baseHost + target_path
        res = self._fetch(target_url)
        html_text = res.get("text", "") if res.get("code") == 200 else ""
        vod_list = self._parse_cards(html_text) if html_text else []
        return self._page_result(vod_list, html_text, "", page_int)

    def _detail(self, video_id):
        raw_id = str(video_id)
        base_id, packed_poster = unpack_vod_id(raw_id)
        path = base_id[3:] if base_id.startswith("vod/") else base_id
        if not path.startswith("/"):
            path = "/" + path
        self._ensure_nav()
        target_url = self.baseHost + path
        res = self._fetch(target_url)
        html_text = res.get("text", "")
        if res.get("code") != 200 or not html_text:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        source_m = re.search(r'<source[^>]+src=["\']([^"\']+)["\']', html_text, re.I)
        direct_stream_url = source_m.group(1).strip() if source_m else ""
        if not direct_stream_url:
            js_stream_m = re.search(r'["\'](https?://[^"\']+\.mp4[^"\']*)["\']', html_text, re.I)
            if js_stream_m:
                direct_stream_url = js_stream_m.group(1).strip()
        iframe_m = re.search(r'<iframe[^>]+src=["\']([^"\']*/embed/[^"\']*)["\']', html_text, re.I)
        embed_url = iframe_m.group(1).strip() if iframe_m else ""
        title_m = re.search(r'<h1[^>]*>([\s\S]*?)</h1>', html_text, re.I)
        if not title_m:
            title_m = re.search(r'<title>([^<]+)</title>', html_text, re.I)
        raw_title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip() if title_m else "视频详情"
        raw_title = html.unescape(raw_title).strip()
        pic_m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
        if not pic_m:
            pic_m = re.search(r'poster=["\']([^"\']+)["\']', html_text, re.I)
        vod_pic = pic_m.group(1).strip() if pic_m else ""
        if not vod_pic:
            vod_pic = packed_poster
        desc_m = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
        vod_desc = desc_m.group(1).strip() if desc_m else ""
        vod_desc = html.unescape(vod_desc).strip()
        play_from_list = []
        play_url_list = []
        if direct_stream_url:
            play_from_list.append(PLAY_FROM)
            play_url_list.append("%s$%s" % (clean_ep_name("正片"), direct_stream_url))
            if embed_url:
                play_from_list.append("内核嗅探")
                play_url_list.append("%s$%s" % (clean_ep_name("备用"), embed_url))
        elif embed_url:
            play_from_list.append(PLAY_FROM)
            play_url_list.append("%s$%s" % (clean_ep_name("正片"), embed_url))
        else:
            play_from_list.append(PLAY_FROM)
            play_url_list.append("%s$%s" % (clean_ep_name("正片"), target_url))
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.baseHost,
            "━" * 28,
            "━" * 7
        ]
        if vod_desc:
            body = vod_desc.replace("导演", "")
        else:
            body = "\n".join([
                "标题：" + raw_title,
                "分类：",
                "片源：" + PLAY_FROM,
                "编号：" + path,
                "相关推荐："
            ])
        full_desc = "\n".join(brand_lines) + "\n" + body
        escaped_intro = full_desc.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        vod = {
            "vod_id": raw_id,
            "vod_name": raw_title,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(BRAND, "1080P超清"),
            "vod_content": escaped_intro,
            "vod_play_from": "$$$".join(play_from_list),
            "vod_play_url": "$$$".join(play_url_list)
        }
        return {
            "list": [vod]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": str(response.get("msg") or "找不到该影片")
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        url = str(id or "").strip()
        if not url:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        headers = {
            "User-Agent": self._ua,
            "Referer": self.baseHost + "/"
        }
        is_embed = "/embed/" in url or "/video/" in url
        if is_embed:
            return {
                "parse": 1,
                "playUrl": "",
                "url": url,
                "header": headers
            }
        result = {
            "parse": 0,
            "url": url,
            "header": headers
        }
        low = url.lower()
        known_suffix = any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd", "/mp4/"))
        if not known_suffix:
            result["format"] = "hls"
        return result

    def action(self, action):
        if action == "toast":
            return {
                "msg": "当前有效发布域: %s" % self.baseHost
            }
        return {
            "msg": "蝴蝶蜘蛛运行就绪"
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

