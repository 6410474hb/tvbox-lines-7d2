# CHX站 FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import gzip
import json
import re
import urllib.parse
import zlib
from urllib.parse import quote
from urllib.parse import unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 8000
POSTER_RATIO = 1.78
VIDEO_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".avi",
    ".ts",
    ".mpd",
)
REDIRECT_CODES = (
    301,
    302,
    303,
    307,
    308,
)


def _format_remarks(brand, meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _header_value(headers, name):
    if not isinstance(headers, dict):
        return ""
    value = headers.get(name, "")
    if not value:
        value = headers.get(name.lower(), "")
    if isinstance(value, list):
        return value[0] if value else ""
    return value or ""


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "CHX站"
        self.hosts = [
            "https://chinaxmovie.com",
            "http://chinaxmovie.com",
        ]
        self.hostIndex = 0
        self.customHost = ""
        self.cacheKeyHost = "butterfly_chx_host"
        self.tgGroup = "https://t.me/channel"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.categories = [
            {"type_id": "domestic-media", "type_name": "国产传媒"},
            {"type_id": "japanese-av", "type_name": "日本AV"},
            {"type_id": "uncensored-videos", "type_name": "无码视频"},
            {"type_id": "chinese-subtitles", "type_name": "中文字幕"},
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            ext_str = extend.strip()
            if ext_str.startswith("http"):
                self.customHost = ext_str.rstrip("/")
            else:
                try:
                    self.options = json.loads(ext_str)
                except Exception:
                    self.options = {}
        host = self.options.get("host", "") if isinstance(self.options, dict) else ""
        if isinstance(host, str) and host.strip().startswith("http"):
            self.customHost = host.strip().rstrip("/")
        if self.customHost and self.customHost not in self.hosts:
            self.hosts.insert(0, self.customHost)
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        if any(bad in low for bad in ("preview.mp4", "sample.mp4", "trailer.mp4", "native-ad")):
            return False
        return any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _current_host(self):
        if self.customHost:
            return self.customHost
        try:
            cached = self.local.get(self.cacheKeyHost)
            if isinstance(cached, str) and cached.startswith("http"):
                return cached.rstrip("/")
        except Exception:
            pass
        return self.hosts[self.hostIndex % len(self.hosts)]

    def _rotate_host(self):
        if self.customHost:
            return self.customHost
        self.hostIndex = (self.hostIndex + 1) % len(self.hosts)
        next_h = self.hosts[self.hostIndex]
        try:
            self.local.set(self.cacheKeyHost, next_h)
        except Exception:
            pass
        return next_h

    def _origin_of(self, url):
        m = re.match(r"^(https?://[^/]+)", str(url or ""), re.I)
        return m.group(1) if m else ""

    def _abs_url(self, u, host=""):
        s = str(u or "").strip()
        if not s:
            return ""
        base = host if host else self._current_host()
        if s.startswith("//"):
            return "https:" + s
        if s.startswith("/"):
            return "%s%s" % (base, s)
        if s.startswith("http"):
            return s
        return "%s/%s" % (base, s)

    def _unescape_html(self, s):
        text = str(s or "")
        text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        text = text.replace("&quot;", '"').replace("&#039;", "'").replace("&#39;", "'").replace("&nbsp;", " ")
        return text

    def _strip_tags(self, s):
        text = re.sub(r"<[^>]+>", "", str(s or ""))
        return re.sub(r"\s+", " ", self._unescape_html(text)).strip()

    def _format_poster(self, raw_pic, host=""):
        if not raw_pic:
            return ""
        base = host if host else self._current_host()
        full = self._abs_url(str(raw_pic).strip().replace("&amp;", "&"), base)
        if not full.startswith("http"):
            return ""
        return full

    def _clean_title(self, title):
        t = re.sub(r"\s+", " ", str(title or "")).strip()
        t = re.sub(r"(高清)?在线(观看|播放)$", "", t)
        t = re.sub(r"\s*视频缩图\s*$", "", t)
        t = re.sub(r"[\u200b-\u200f\ufeff]", "", t).strip()
        return t

    def _clean_episode_name(self, text):
        t = self._strip_tags(text)
        t = t.replace("$", "").replace("#", "")
        t = re.sub(r"\s+", " ", t).strip()
        return t[:24]

    def _clean_m3u8_url(self, raw_str):
        if not raw_str:
            return ""
        m = re.search(r'(https?://(?:(?!localhost|127\.0\.0\.1)[^\s"\'\$<>])+\.m3u8[^\s"\'\$<>]*)', str(raw_str), re.I)
        if m:
            return m.group(1).replace("\\u002F", "/").replace("\\/", "")
        return ""

    def _fetch_page(self, target, referer=""):
        host = self._current_host()
        candidates = [host]
        for h in self.hosts:
            if h not in candidates:
                candidates.append(h)
        last_code = 0
        for idx, cand_host in enumerate(candidates):
            full_url = str(target or "").strip()
            if full_url.startswith("//"):
                full_url = "https:" + full_url
            elif full_url.startswith("/"):
                full_url = "%s%s" % (cand_host, full_url)
            elif not full_url.startswith("http"):
                full_url = "%s/%s" % (cand_host, full_url)
            headers = {
                "User-Agent": self._ua,
                "Referer": referer if referer else ("%s/" % cand_host),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "X-Requested-With": "XMLHttpRequest",
                "Connection": "keep-alive",
            }
            url = full_url
            resp = None
            code = 0
            failed = False
            for hop in range(6):
                try:
                    resp = self.net.req(
                        url,
                        {
                            "headers": headers,
                            "timeout": TIMEOUT_MS,
                            "buffer": 3,
                            "cookie": True,
                            "redirect": 0,
                        },
                    )
                except Exception:
                    failed = True
                    break
                if resp.get("error"):
                    failed = True
                    break
                code = resp.get("code", 0)
                if code in REDIRECT_CODES:
                    location = _header_value(resp.get("headers") or {}, "Location")
                    if location and hop < 5:
                        url = urllib.parse.urljoin(url, location)
                        continue
                break
            if failed or resp is None:
                self._rotate_host()
                continue
            last_code = code
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            enc = _header_value(resp.get("headers") or {}, "Content-Encoding")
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
            text = raw.decode("utf-8", errors="ignore")
            if code >= 400 and len(text) < 200:
                self._rotate_host()
                continue
            active_host = self._origin_of(url) or cand_host
            if idx > 0:
                try:
                    self.local.set(self.cacheKeyHost, active_host)
                except Exception:
                    pass
            return {
                "text": text,
                "host": active_host,
                "code": code,
            }
        return {
            "text": "",
            "host": host,
            "code": last_code,
        }

    def _parse_cards(self, html, host):
        text = str(html or "")
        if not text:
            return []
        blocks = []
        if 'class="thumbnail' in text or "class='thumbnail" in text:
            parts = re.split(r'(?=<div[^>]*class=["\'][^"\']*thumbnail[^"\']*["\'])', text, flags=re.I)
            blocks = [p for p in parts if 'thumbnail' in p[:120].lower()]
        if not blocks:
            blocks = re.findall(r'<div[^>]*class=["\'][^"\']*thumbnail[^"\']*["\'][^>]*>[\s\S]*?</div>\s*</div>', text, re.I)
        items = []
        seen = set()
        for block in blocks:
            hm = re.search(r'href=["\'](/vodplay/[a-zA-Z0-9_\-]+)["\']', block, re.I)
            if not hm:
                continue
            href = hm.group(1).strip()
            if href in seen:
                continue
            pic = ""
            pm = re.search(r'<img[^>]+(?:data-src|src)=["\']([^"\']+)["\']', block, re.I)
            if pm:
                pic = pm.group(1).strip()
            title = ""
            am = re.search(r'<img[^>]+alt=["\']([^"\']+)["\']', block, re.I)
            if am:
                title = am.group(1).strip()
            if not title:
                xm = re.search(r'<a[^>]*class=["\'][^"\']*text-secondary[^"\']*["\'][^>]*>([\s\S]*?)</a>', block, re.I)
                if xm:
                    title = self._strip_tags(xm.group(1))
            title = self._clean_title(title)
            if not title or len(title) <= 1:
                continue
            seen.add(href)
            rm = re.search(r'<span[^>]*class=["\'][^"\']*(?:bottom-1|text-nord5|remarks|pic-text)[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            raw_remark = self._strip_tags(rm.group(1)) if rm else ""
            meta = raw_remark if raw_remark else "高清"
            items.append(
                {
                    "vod_id": href,
                    "vod_name": title,
                    "vod_pic": self._format_poster(pic, host),
                    "vod_remarks": _format_remarks(self.brandName, meta),
                    "style": {
                        "type": "rect",
                        "ratio": POSTER_RATIO,
                    },
                }
            )
        return items

    def _extract_stream(self, html):
        text = str(html or "")
        s = ""
        m = re.search(r'player_aaaa\s*=\s*\{[\s\S]*?["\']url["\']\s*:\s*["\']([^"\']+)["\'][\s\S]*?\}', text, re.I)
        if m:
            s = m.group(1).replace("\\/", "/").strip()
        if not s or (".m3u8" not in s.lower() and ".mp4" not in s.lower()):
            m2 = re.search(r'["\']url["\']\s*:\s*["\'](https?:\\?/\\?/[^"\']+\.m3u8[^"\']*)["\']', text, re.I)
            if m2:
                s = m2.group(1).replace("\\/", "/").strip()
        if not s:
            bm = re.search(r'<div[^>]*class=["\'][^"\']*stui-player__video[^"\']*["\'][^>]*>([\s\S]*?)</div>', text, re.I)
            if bm:
                m3 = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', bm.group(1), re.I)
                if m3:
                    s = m3.group(1).strip()
        cleaned = self._clean_m3u8_url(s)
        return cleaned if cleaned else s

    def _pagecount(self, html, page):
        candidates = []
        for value in re.findall(r'>/ (\d+)</span>', html or ""):
            try:
                candidates.append(int(value))
            except Exception:
                pass
        for value in re.findall(r'/vodtype/[a-zA-Z0-9_\-]+-(\d+)', html or ""):
            try:
                candidates.append(int(value))
            except Exception:
                pass
        if candidates:
            return max(candidates + [page])
        return page + 1

    def homeContent(self, filter):
        result = {"class": self.categories}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        r = self._fetch_page("/")
        items = self._parse_cards(r.get("text", ""), r.get("host", ""))[:24]
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        slug = str(tid or self.categories[0]["type_id"]).strip("/").replace("vodtype/", "")
        path = ("/vodtype/%s" % slug) if page <= 1 else ("/vodtype/%s/page/%d/" % (slug, page))
        r = self._fetch_page(path)
        html = r.get("text", "")
        items = self._parse_cards(html, r.get("host", ""))
        if not items and page > 1:
            fallback_path = "/vodtype/%s-%d.html" % (slug, page)
            r2 = self._fetch_page(fallback_path)
            html = r2.get("text", "")
            items = self._parse_cards(html, r2.get("host", ""))
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        return {
            "list": items,
            "page": page,
            "pagecount": self._pagecount(html, page),
            "limit": len(items),
            "total": 0,
        }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        kw = self._strip_tags(key)
        if not kw:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        enc_kw = urllib.parse.quote(kw)
        if page <= 1:
            path = "/vodsearch/-------------.html?wd=%s" % enc_kw
        else:
            path = "/vodsearch/%s----------%d---.html" % (enc_kw, page)
        r = self._fetch_page(path)
        html = r.get("text", "")
        items = self._parse_cards(html, r.get("host", ""))
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        return {
            "list": items,
            "page": page,
            "pagecount": self._pagecount(html, page),
            "limit": len(items),
            "total": 0,
        }

    def _brand_content(self, title, site_url, video_id, rec_names):
        block = []
        block.append("影视官方交流群：@channel")
        block.append("当前主站：" + site_url)
        block.append("━" * 28)
        block.append("━" * 7)
        lines = []
        lines.append("标题：" + title)
        lines.append("分类：" + "CHX站")
        lines.append("片源：" + site_url)
        lines.append("编号：" + str(video_id))
        lines.append("相关推荐：" + "、".join(rec_names[:6]))
        return "\n".join(block) + "\n" + "\n".join(lines)

    def _detail(self, video_id):
        path = str(video_id or "").strip()
        if not path:
            raise ValueError("未找到该影片")
        r = self._fetch_page(path)
        html = r.get("text", "")
        active_host = r.get("host", self._current_host())
        if r.get("code", 0) >= 400 or not html:
            raise ValueError("未找到该影片")
        tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = self._clean_title(self._strip_tags(tm.group(1))) if tm else "精彩视频"
        if not title:
            title = "精彩视频"
        stream = self._extract_stream(html)
        pm = re.search(r'<meta\s+property=["\']og:image["\']\s+content=["\']([^"\']+)["\']', html, re.I)
        if not pm:
            pm = re.search(r'<img[^>]+(?:data-original|data-src|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']', html, re.I)
        pic = pm.group(1).strip() if pm else ""
        clean_bg = self._abs_url(pic.replace("&amp;", "&"), active_host) if pic else ""
        related = []
        rec_names = []
        for item in self._parse_cards(html, active_host):
            href = str(item.get("vod_id") or "")
            if href == path:
                continue
            related.append(item)
            rec_names.append(str(item.get("vod_name") or ""))
            if len(related) >= 24:
                break
        if not clean_bg and related:
            clean_bg = str(related[0].get("vod_pic") or "")
        play_payload = ("stream@@%s" % stream) if stream else ("path@@%s" % path)
        episodes = []
        episodes.append("正片$%s" % play_payload)
        rec_idx = 1
        for item in related:
            href = str(item.get("vod_id") or "")
            r_title = str(item.get("vod_name") or "")
            label = self._clean_episode_name(r_title)
            if not label:
                label = "推荐"
            episodes.append("%02d·%s$path@@%s@@@%s" % (rec_idx, label, href, quote(r_title)))
            rec_idx += 1
        vod = {
            "vod_id": path,
            "vod_name": title,
            "vod_pic": clean_bg,
            "vod_bg": clean_bg,
            "vod_background": clean_bg,
            "vod_banner": clean_bg,
            "type_name": "CHX站",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": _format_remarks(self.brandName, "超清正片"),
            "vod_content": self._brand_content(title, active_host, path, rec_names),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e),
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": "未找到该影片",
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        desc_title = ""
        if "@@@" in raw_id:
            raw_id, raw_title = raw_id.split("@@@", 1)
            desc_title = unquote(raw_title)
            raw_id = raw_id.strip()
        host = self._current_host()
        target_url = ""
        if raw_id.startswith("stream@@"):
            target_url = self._abs_url(raw_id[len("stream@@"):].strip(), host)
        elif raw_id.startswith("path@@"):
            page_path = raw_id[len("path@@"):].strip()
            r = self._fetch_page(page_path)
            s = self._extract_stream(r.get("text", ""))
            if s:
                target_url = self._abs_url(s, r.get("host", host))
        else:
            if ".m3u8" in raw_id.lower() or ".mp4" in raw_id.lower():
                target_url = self._abs_url(raw_id, host)
            else:
                r = self._fetch_page(raw_id)
                s = self._extract_stream(r.get("text", ""))
                if s:
                    target_url = self._abs_url(s, r.get("host", host))
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % host,
            "Origin": host,
        }
        if target_url and target_url.startswith("http"):
            result = {
                "parse": 0,
                "url": target_url,
                "header": headers,
            }
            path = urllib.parse.urlsplit(target_url).path.lower()
            if not path.endswith(VIDEO_EXTS):
                result["format"] = "hls"
            if desc_title:
                result["desc"] = desc_title
            return result
        result = {
            "parse": 0,
            "msg": "未找到播放地址",
        }
        if desc_title:
            result["desc"] = desc_title
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
        ]

