# 5x5x影院 FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import gzip
import html as html_lib
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as SpiderBase
except Exception:
    class SpiderBase(object):
        pass

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
PAGE_SIZE = 23
RECT = 1.62
MEDIA_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".webm",
    ".ts",
    ".mpd"
)

PUBLISH_URLS = [
    "https://5x5x.tv"
]
DEFAULT_DOMAINS = [
    "https://www.xkvwcr.vip",
    "https://www.5ur5fx.vip",
    "https://www.js3beb.vip",
    "https://www.grko8wh.vip",
    "https://www.8lk5cso.vip",
    "https://www.51miscl.vip",
    "https://www.uqhf6f3.vip",
    "https://uqhf6f3.vip"
]

CLASSES = [
    {
        "type_name": "🇨🇳 大陆视频",
        "type_id": "/category/1/"
    },
    {
        "type_name": "🇯🇵 日韩精选",
        "type_id": "/category/2/"
    },
    {
        "type_name": "🇺🇸 欧美高清",
        "type_id": "/category/3/"
    },
    {
        "type_name": "🎨 动漫精品",
        "type_id": "/category/4/"
    },
    {
        "type_name": "三级经典",
        "type_id": "/category/5/"
    },
    {
        "type_name": "🔥 热门黑料",
        "type_id": "/tags/%e7%83%ad%e9%97%a8%e9%bb%91%e6%96%99/"
    },
    {
        "type_name": "💬 中文字幕",
        "type_id": "/tags/%e4%b8%ad%e6%96%87%e5%ad%97%e5%b9%95/"
    },
    {
        "type_name": "📸 网红主播",
        "type_id": "/tags/%e7%bd%91%e7%ba%a2%e4%b8%bb%e6%92%ad/"
    },
    {
        "type_name": "✨ 高清无码",
        "type_id": "/tags/%e9%ab%98%e6%b8%85%e6%97%a0%e7%a0%81/"
    }
]


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


class Spider(SpiderBase):
    def __init__(self):
        super(Spider, self).__init__()
        self.publishUrls = list(PUBLISH_URLS)
        self.defaultDomains = list(DEFAULT_DOMAINS)
        self.siteUrl = self.defaultDomains[0]
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = UA
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        cached_domain = None
        try:
            cached_domain = self.local.get("spider_active_domain_5x5x")
        except Exception:
            cached_domain = None
        if cached_domain and str(cached_domain).startswith("http"):
            self.siteUrl = str(cached_domain).strip().rstrip("/")
        else:
            self._check_drift_domain()
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def _probe_ok(self, url, timeout_ms):
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        }
        try:
            resp = self.net.req(
                url,
                {
                    "headers": headers,
                    "timeout": timeout_ms,
                    "buffer": 3
                }
            )
        except Exception:
            return None
        if resp.get("error"):
            return None
        if resp.get("code") != 200:
            return None
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            return raw
        try:
            return raw.decode("utf-8")
        except Exception:
            return raw.decode("latin1", errors="ignore")

    def _save_domain(self, domain):
        self.siteUrl = domain
        try:
            self.local.set("spider_active_domain_5x5x", domain)
        except Exception:
            pass

    def _check_drift_domain(self):
        cand_domains = []
        custom_domain = self.options.get("domain") or self.options.get("host")
        if custom_domain:
            if not str(custom_domain).startswith("http"):
                custom_domain = "https://" + str(custom_domain).strip()
            cand_domains.append(str(custom_domain).rstrip("/"))
        for d in self.defaultDomains:
            if d not in cand_domains:
                cand_domains.append(d)
        for domain in cand_domains:
            if self._probe_ok(domain, 4000) is not None:
                self._save_domain(domain)
                return
        for pub_url in self.publishUrls:
            html_text = self._probe_ok(pub_url, 5000)
            if html_text is None:
                continue
            found_urls = re.findall(r'https?://[a-zA-Z0-9_\-\.]+\.(?:vip|com|top|tv|me|xyz)', html_text)
            for u in found_urls:
                clean_u = u.rstrip("/")
                if "5x5x.tv" in clean_u:
                    continue
                if self._probe_ok(clean_u, 4000) is not None:
                    self._save_domain(clean_u)
                    return

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "err": ""
            }
        if target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,ja;q=0.7",
            "Connection": "close"
        }
        for attempt in range(2):
            try:
                resp = self.net.req(
                    target_url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                        "cookie": True
                    }
                )
            except Exception as e:
                if attempt == 0:
                    self._check_drift_domain()
                    if target_url.startswith("http"):
                        p = urllib.parse.urlparse(target_url)
                        target_url = self.siteUrl + p.path + ("?" + p.query if p.query else "")
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": str(e)
                }
            if resp.get("error"):
                if attempt == 0:
                    self._check_drift_domain()
                    if target_url.startswith("http"):
                        p = urllib.parse.urlparse(target_url)
                        target_url = self.siteUrl + p.path + ("?" + p.query if p.query else "")
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": str(resp.get("error"))
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or headers_out.get("content-encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b"):
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif str(enc).lower() == "deflate":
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
                "err": ""
            }
        return {
            "code": -1,
            "text": "",
            "err": "timeout"
        }

    def homeContent(self, filter):
        return {
            "class": CLASSES
        }

    def homeVideoContent(self):
        return {
            "list": []
        }

    def _parse_cards(self, html_text, fallback_name="精彩视频"):
        videos = []
        seen_ids = set()
        blocks = re.split(r'<a\s+(?:[^>]*\s+)?href=', html_text, flags=re.I)
        for block in blocks[1:]:
            href_m = re.match(r'["\']?([^"\'\s>]+)["\']?', block)
            if not href_m:
                continue
            href = href_m.group(1).strip()
            if not href.startswith("/vd/") or href in seen_ids:
                continue
            pic_m = re.search(r'data-src=["\']?([^"\'\s>]+)["\']?', block, re.I)
            pic = pic_m.group(1).strip() if pic_m else ""
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = self.siteUrl + pic
            title = ""
            title_m = re.search(r'class=["\']?card-title["\']?[^>]*>([\s\S]*?)</div>', block, re.I)
            if title_m:
                title = title_m.group(1).strip()
            else:
                alt_m = re.search(r'alt=["\']?([^"\'\s>]+)["\']?', block, re.I)
                if alt_m:
                    title = alt_m.group(1).strip()
            title = re.sub(r'<[^>]+>', '', title).strip()
            raw_duration = ""
            dur_m = re.search(r'class=["\']?(?:duration|badge|card-remark|time)["\']?[^>]*>([\s\S]*?)</span>', block, re.I)
            if dur_m:
                raw_duration = re.sub(r'<[^>]+>', '', dur_m.group(1)).strip()
            remarks = format_remarks("影视", raw_duration if raw_duration else "高清")
            if href and (title or pic):
                seen_ids.add(href)
                videos.append(
                    {
                        "vod_id": href,
                        "vod_name": html_lib.unescape(title) if title else fallback_name,
                        "vod_pic": pic if pic else "https://dummyimage.com/600x338/1a1a1a/ffffff.png&text=No+Pic",
                        "vod_remarks": remarks,
                        "style": {
                            "type": "rect",
                            "ratio": RECT
                        }
                    }
                )
        return videos

    def categoryContent(self, tid, pg, filter, extend):
        slug = str(tid).strip()
        pg_num = int(pg) if str(pg).isdigit() else 1
        if pg_num < 1:
            pg_num = 1
        target_path = slug
        if pg_num > 1:
            if target_path.endswith("/"):
                target_path = "%spage/%d/" % (target_path, pg_num)
            else:
                target_path = "%s/page/%d/" % (target_path, pg_num)
        res = self._fetch(target_path)
        html_text = res.get("text", "")
        videos = self._parse_cards(html_text)
        if not videos:
            return {
                "page": pg_num,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "list": []
            }
        total = 0
        total_m = re.search(r'共\s*(\d+)\s*个视频', html_text)
        if total_m:
            total = int(total_m.group(1))
        if total > 0:
            page_count = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if page_count < pg_num:
                page_count = pg_num
        else:
            page_count = pg_num + 1 if len(videos) >= 15 else pg_num
        return {
            "page": pg_num,
            "pagecount": page_count,
            "limit": PAGE_SIZE,
            "total": total,
            "list": videos
        }

    def _extract_play(self, html_text):
        m3u8_url = ""
        mp4_url = ""
        m3u8_m = re.search(r'data-m3u8=["\']?([^"\'\s>]+)["\']?', html_text, re.I)
        if m3u8_m and m3u8_m.group(1).strip():
            m3u8_url = m3u8_m.group(1).strip()
        mp4_m = re.search(r'data-mp4=["\']?([^"\'\s>]+)["\']?', html_text, re.I)
        if mp4_m and mp4_m.group(1).strip():
            mp4_url = mp4_m.group(1).strip()
            if not mp4_url.startswith("http"):
                base_m = re.search(r'data-dl-base=["\']?([^"\'\s>]+)["\']?', html_text, re.I)
                if base_m and base_m.group(1).strip().startswith("http"):
                    mp4_url = base_m.group(1).strip().rstrip("/") + "/" + mp4_url.lstrip("/")
                elif mp4_url.startswith("//"):
                    mp4_url = "https:" + mp4_url
                elif mp4_url.startswith("/"):
                    mp4_url = self.siteUrl + mp4_url
                else:
                    mp4_url = ""
        if not m3u8_url and not mp4_url:
            gen_m = re.search(r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']', html_text, re.I)
            if gen_m:
                m3u8_url = gen_m.group(1).strip()
        return m3u8_url, mp4_url

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        if not raw_id:
            raise ValueError("缺少影片 ID")
        detail_url = raw_id if raw_id.startswith("http") else self.siteUrl + raw_id
        res = self._fetch(detail_url)
        html_text = res.get("text", "")
        if res.get("code") != 200 or not html_text:
            raise ValueError("未找到该影片")
        m3u8_url, mp4_url = self._extract_play(html_text)
        play_entries = []
        if m3u8_url:
            clean_m3u8 = m3u8_url.replace("$", "").replace("#", "")
            play_entries.append("M3U8极速直链$%s" % clean_m3u8)
        if mp4_url:
            clean_mp4 = mp4_url.replace("$", "").replace("#", "")
            play_entries.append("MP4备用直链$%s" % clean_mp4)
        if not play_entries:
            raise ValueError("暂无可播线路")
        title_m = re.search(r'<title>(.*?)</title>', html_text, re.I)
        vod_name = title_m.group(1).split("-")[0].strip() if title_m else "精彩影视"
        vod_name = html_lib.unescape(vod_name)
        poster = ""
        poster_m = re.search(r'data-poster=["\']?([^"\'\s>]+)["\']?', html_text, re.I)
        if poster_m:
            poster = poster_m.group(1).strip()
            if poster.startswith("//"):
                poster = "https:" + poster
            elif poster.startswith("/"):
                poster = self.siteUrl + poster
        cat_name = ""
        cat_m = re.search(r'href=/category/[^ >]+[^>]*class=tag-badge[^>]*>([^<]+)', html_text, re.I)
        if cat_m:
            cat_name = html_lib.unescape(cat_m.group(1).strip())
        related = []
        rel_idx = html_text.find("相关推荐")
        if rel_idx >= 0:
            rel_cards = self._parse_cards(html_text[rel_idx:])
            for card in rel_cards:
                if card["vod_id"] == raw_id:
                    continue
                related.append(card)
        for card in related:
            ep_name = _clean_ep_name(card["vod_name"])
            if not ep_name:
                ep_name = "相关推荐"
            play_entries.append(ep_name + "$" + card["vod_id"])
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7))
        ]
        body_lines = [
            "标题：" + vod_name.replace("导演", ""),
            "分类：" + cat_name,
            "片源：默认线路",
            "编号：" + raw_id
        ]
        rel_names = "、".join([c["vod_name"].replace("导演", "") for c in related[:6]])
        if rel_names:
            body_lines.append("相关推荐：" + rel_names)
        content = "\n".join(brand_lines) + "\n" + "\n".join(body_lines)
        return {
            "list": [
                {
                    "vod_id": raw_id,
                    "vod_name": vod_name,
                    "vod_pic": poster,
                    "vod_bg": poster,
                    "vod_background": poster,
                    "vod_banner": poster,
                    "vod_actor": self.brandActor,
                    "vod_director": self.brandDirector,
                    "vod_remarks": format_remarks("影视", "1080P直链"),
                    "vod_content": content,
                    "vod_play_from": "默认线路",
                    "vod_play_url": "#".join(play_entries)
                }
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = [
                self._detail(video_id) for video_id in ids
            ]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags=None):
        real_url = str(id or "").strip()
        if not real_url:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/"
        }
        path = urllib.parse.urlsplit(real_url).path.lower()
        if path.endswith(MEDIA_EXTS):
            return {
                "parse": 0,
                "url": real_url,
                "header": headers
            }
        detail_path = ""
        if real_url.startswith("/vd/"):
            detail_path = real_url
        elif "/vd/" in real_url:
            detail_path = urllib.parse.urlsplit(real_url).path
        if detail_path:
            res = self._fetch(detail_path)
            html_text = res.get("text", "")
            m3u8_url, mp4_url = self._extract_play(html_text)
            play = m3u8_url or mp4_url
            if play:
                result = {
                    "parse": 0,
                    "url": play,
                    "header": headers
                }
                play_path = urllib.parse.urlsplit(play).path.lower()
                if not play_path.endswith(MEDIA_EXTS):
                    result["format"] = "hls"
                return result
            return {
                "parse": 0,
                "msg": "未找到播放地址"
            }
        if real_url.startswith("http"):
            return {
                "parse": 0,
                "msg": "暂不支持该播放地址"
            }
        return {
            "parse": 0,
            "msg": "播放地址无效"
        }

    def searchContent(self, key, quick=False, pg="1"):
        pg_num = int(pg) if str(pg).isdigit() else 1
        if pg_num < 1:
            pg_num = 1
        kw = str(key or "").strip()
        if not kw:
            return {
                "page": pg_num,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "list": []
            }
        url = self.siteUrl + "/api/search/video?keyword=" + urllib.parse.quote(kw, safe="") + "&page=" + str(pg_num)
        res = self._fetch(url)
        videos = []
        total = 0
        total_pages = 1
        if res.get("code") == 200 and res.get("text"):
            try:
                data = json.loads(res["text"])
            except Exception:
                data = {}
            if isinstance(data, dict) and data.get("code") == 0 and isinstance(data.get("data"), dict):
                payload = data["data"]
                raw_total = payload.get("total")
                if isinstance(raw_total, int) and not isinstance(raw_total, bool):
                    total = raw_total
                raw_pages = payload.get("total_pages")
                if isinstance(raw_pages, int) and not isinstance(raw_pages, bool) and raw_pages > 0:
                    total_pages = raw_pages
                for it in payload.get("list") or []:
                    if not isinstance(it, dict) or not it.get("id"):
                        continue
                    pic = str(it.get("litpic") or "")
                    if pic.startswith("//"):
                        pic = "https:" + pic
                    elif pic.startswith("/"):
                        pic = self.siteUrl + pic
                    meta = str(it.get("typename") or "").strip() or "搜索"
                    videos.append(
                        {
                            "vod_id": "/vd/" + str(it["id"]) + "/",
                            "vod_name": html_lib.unescape(str(it.get("title") or kw)),
                            "vod_pic": pic if pic else "https://dummyimage.com/600x338/1a1a1a/ffffff.png&text=Search",
                            "vod_remarks": format_remarks("影视", meta),
                            "style": {
                                "type": "rect",
                                "ratio": RECT
                            }
                        }
                    )
        if not videos:
            return {
                "page": pg_num,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "list": []
            }
        if total_pages < pg_num:
            total_pages = pg_num
        return {
            "page": pg_num,
            "pagecount": total_pages,
            "limit": len(videos),
            "total": total,
            "list": videos
        }

    def action(self, action):
        if action == "toast":
            return {
                "msg": "影视正在为您极速解析"
            }
        return {
            "msg": "ok"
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

    def destroy(self):
        self.options = {}
        return None

