# Twitter精选 FongMi 爬虫 v1.0.0（nl373，2026-12-01）
import re
import json
import urllib.parse
import gzip
import zlib
import html as html_mod
import random

TIMEOUT_MS = 8000

_BRAND = "影视"
_LINE_MAIN = "默认线路"
_LINE_FEED = "默认线路$$$沉浸连刷"

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "Twitter精选"
        self.siteUrl = "https://pektino.com"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.categories = [
            {"type_id": "feed_stream", "type_name": "🔥 沉浸连刷"},
            {"type_id": "daily", "type_name": "每日精选"},
            {"type_id": "weekly", "type_name": "每周热门"},
            {"type_id": "monthly", "type_name": "每月排行"},
            {"type_id": "all", "type_name": "历史最佳"}
        ]

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host_raw = options.get("host") or options.get("web_url") or ""
            host = str(host_raw).strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
        self.options = options
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        if any(
            bad in low
            for bad in (
                "preview.mp4",
                "sample.mp4",
                "trailer.mp4",
                "native-ad"
            )
        ):
            return False
        return any(
            ext in low
            for ext in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".mkv",
                ".ts",
                ".mpd"
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _to_int(self, v, default=1):
        try:
            return int(v)
        except Exception:
            return default

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", "final_url": ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url

        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else ("%s/zh-CN" % self.siteUrl),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }

        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(target_url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                })
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {"code": code, "text": text, "bytes": b"", "err": "HTTP %s" % code, "final_url": target_url}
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
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {"code": code, "text": text, "bytes": raw, "err": "", "final_url": target_url}

        return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}

    def _fetch_html(self, url, must_contain=None, referer=None):
        res = self._fetch(url, referer=referer)
        if res.get("code", 0) != 200:
            return ""
        html_data = res.get("text", "")
        if not must_contain or must_contain in html_data:
            return html_data
        return ""

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        text = html_mod.unescape(text)
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("$", " ")
        text = text.replace("#", " ")
        text = re.sub(r"[\r\n\t]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _clean_ep_name(text):
        t = str(text or "").strip()
        t = t.replace("@@@", " ")
        t = re.sub(r"[$#\r\n\t]+", " ", t).strip()
        return t

    def _abs_url(self, url):
        if not url:
            return ""
        url = url.strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.siteUrl, url)

    @staticmethod
    def _mime_of(data):
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:4] == b"GIF8":
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        try:
            return self.proxyUrl({"type": "img", "url": url})
        except Exception:
            return "%s@Referer=%s@User-Agent=%s" % (
                url,
                self.siteUrl + "/",
                urllib.parse.quote(self._ua, safe="")
            )

    def _parse_cards_raw(self, html_text):
        cards = []
        if not html_text:
            return cards
        seen_ids = set()
        pattern = r'<a[^>]+href="[^"]*(?:/zh-CN)?/(?:movies?|shorts)/[^"]+"[^>]*>[\s\S]*?</a>'
        for m in re.finditer(pattern, html_text, re.I):
            block = m.group(0)
            href_m = re.search(
                r'href="([^"]*(?:/zh-CN)?/(?:movies?|shorts)/([^"/]+)/?)"',
                block,
                re.I
            )
            if not href_m:
                continue
            vid = href_m.group(2).strip()
            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)
            img_m = re.search(r'(?:src|data-src|poster)="([^"]+)"', block, re.I)
            pic = ""
            if img_m:
                pic = self._proxy_pic(img_m.group(1))
            dur_m = re.search(r"(\d+:\d+(?::\d+)?)", block)
            dur = dur_m.group(1) if dur_m else ""
            title = vid
            alt_m = re.search(r'alt="([^"]+)"', block, re.I)
            if alt_m:
                clean_alt = re.sub(
                    r"X\s*\(Twitter\)\s*adult\s*video\s*",
                    "",
                    alt_m.group(1),
                    flags=re.I
                )
                clean_alt = self._clean(clean_alt)
                if clean_alt:
                    title = clean_alt
            if title == vid:
                title = "精选影片 %s" % vid
            cards.append({
                "vid": vid,
                "title": title,
                "pic": pic,
                "dur": dur
            })
        return cards

    def _extract_stream_from_html(self, html_text, vid=""):
        if not html_text:
            return ""
        clean_text = html_text.replace("\\/", "/")
        clean_text = clean_text.replace('\\"', '"')
        clean_text = clean_text.replace("\\\\", "\\")
        raw_mp4s = re.findall(
            r'https?://video\.twimg\.com/[^"\'\s<>\\]+\.mp4(?:\?[^"\'\s<>\\]*)?',
            clean_text,
            re.I
        )
        valid = []
        for u in raw_mp4s:
            cu = u.replace("\\", "").strip()
            if cu.startswith("http"):
                if "localhost" not in cu:
                    if "127.0.0.1" not in cu:
                        if cu not in valid:
                            valid.append(cu)
        if vid:
            for u in valid:
                if vid in u:
                    return u
        return valid[0] if valid else ""

    def _fetch_movie_html(self, vid):
        if str(vid).startswith("http"):
            return self._fetch(vid)
        res = self._fetch("%s/zh-CN/movies/%s" % (self.siteUrl, vid))
        if not res.get("text") or res.get("code") == 404:
            res = self._fetch("%s/zh-CN/movie/%s" % (self.siteUrl, vid))
        return res

    def _page(self, cards, pg, limit=20):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": limit,
                "total": 0
            }
        return {
            "list": cards,
            "page": pg,
            "pagecount": pg + 1,
            "limit": limit,
            "total": len(cards)
        }

    def _brand_head(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("标题：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + _BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        return "\n".join(lines)

    def homeContent(self, filter):
        result = {"class": self.categories}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        res = self._fetch("%s/zh-CN" % self.siteUrl)
        raw_cards = self._parse_cards_raw(res.get("text", ""))[:12]
        items = []
        for c in raw_cards:
            items.append({
                "vod_id": c["vid"],
                "vod_name": c["title"],
                "vod_pic": c["pic"],
                "vod_remarks": format_remarks("影视", c["dur"]),
            })
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        clean_tid = str(tid or "daily").strip("/")
        if clean_tid == "feed_stream":
            pool_sections = ["weekly", "monthly", "all", "daily"]
            random.shuffle(pool_sections)
            raw_cards = []
            for sec in pool_sections:
                base_p = random.randint(1, 5)
                if sec == "daily":
                    target_url = "%s/zh-CN" % self.siteUrl
                else:
                    target_url = "%s/zh-CN/%s" % (self.siteUrl, sec)
                if base_p > 1:
                    target_url = "%s?page=%d" % (target_url, base_p)
                res = self._fetch(target_url)
                cards = self._parse_cards_raw(res.get("text", ""))
                if cards:
                    raw_cards = cards
                    break
            if not raw_cards:
                fallback_res = self._fetch("%s/zh-CN" % self.siteUrl)
                raw_cards = self._parse_cards_raw(fallback_res.get("text", ""))
            if not raw_cards:
                return self._page([], pg)
            random.shuffle(raw_cards)
            items = []
            for c in raw_cards:
                items.append({
                    "vod_id": "feed@@%s" % c["vid"],
                    "vod_name": c["title"],
                    "vod_pic": c["pic"],
                    "vod_remarks": format_remarks("影视", "连刷起播"),
                })
            return self._page(items, pg)
        if clean_tid == "daily":
            target_url = "%s/zh-CN" % self.siteUrl
        else:
            target_url = "%s/zh-CN/%s" % (self.siteUrl, clean_tid)
        if pg > 1:
            target_url = "%s?page=%d" % (target_url, pg)
        res = self._fetch(target_url)
        raw_cards = self._parse_cards_raw(res.get("text", ""))
        if not raw_cards:
            return self._page([], pg)
        items = []
        for c in raw_cards:
            items.append({
                "vod_id": c["vid"],
                "vod_name": c["title"],
                "vod_pic": c["pic"],
                "vod_remarks": format_remarks("影视", c["dur"]),
            })
        return self._page(items, pg)

    def _detail(self, video_id):
        vid_raw = str(video_id or "").strip()
        if not vid_raw:
            return {"list": [], "msg": "缺少影片 ID"}
        if vid_raw.startswith("feed@@"):
            return self._feed_detail(vid_raw[6:])
        vid = vid_raw
        res = self._fetch_movie_html(vid)
        html_text = res.get("text", "")
        if not html_text:
            return {"list": [], "msg": "详情页拉取失败"}
        title = "精选影片"
        title_m = re.search(r"<title>([^<]+)</title>", html_text, re.I)
        if title_m:
            parsed_t = self._clean(title_m.group(1).split(" - ")[0])
            if parsed_t:
                title = parsed_t
        pic = ""
        pic_m = re.search(r'property="og:image"\s+content="([^"]+)"', html_text, re.I)
        if pic_m:
            pic = self._abs_url(pic_m.group(1))
        rec_cards = self._parse_cards_raw(html_text)
        main_stream = self._extract_stream_from_html(html_text, vid)
        if main_stream:
            main_payload = "stream@@%s" % main_stream
        else:
            main_payload = "vid@@%s" % vid
        episodes = ["正片$%s" % main_payload]
        rec_names = []
        rec_idx = 1
        for rc in rec_cards:
            if rc["vid"] == vid:
                continue
            rec_names.append(rc["title"])
            ep_prefix = ("0%d" % rec_idx) if rec_idx < 10 else str(rec_idx)
            clean_rec_t = self._clean(rc["title"])[:14]
            episodes.append("%s·%s$vid@@%s" % (ep_prefix, clean_rec_t, rc["vid"]))
            rec_idx += 1
            if rec_idx > 30:
                break
        content = self._brand_content(title, "Twitter精选", vid, rec_names)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._proxy_pic(pic),
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "type_name": "Twitter精选",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks("影视", "推荐%d部" % (len(episodes) - 1)),
            "vod_content": content,
            "vod_play_from": _LINE_MAIN,
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def _feed_detail(self, start_vid):
        start_vid = str(start_vid or "").strip()
        if not start_vid:
            return {"list": [], "msg": "缺少影片 ID"}
        first_resp = self._fetch_movie_html(start_vid)
        first_html = first_resp.get("text", "")
        if not first_html:
            return {"list": [], "msg": "详情页拉取失败"}
        first_stream = self._extract_stream_from_html(first_html, start_vid)
        pic = ""
        pic_m = re.search(r'property="og:image"\s+content="([^"]+)"', first_html, re.I)
        if pic_m:
            pic = self._abs_url(pic_m.group(1))
        random_pool = []
        seen_pool_ids = set()
        seen_pool_ids.add(start_vid)
        rec_cards = self._parse_cards_raw(first_html)
        for rc in rec_cards:
            if rc["vid"] not in seen_pool_ids:
                seen_pool_ids.add(rc["vid"])
                random_pool.append((rc["vid"], rc["title"]))
        sections = ["weekly", "monthly", "all", "daily"]
        random.shuffle(sections)
        for sec in sections[:2]:
            pg_num = random.randint(1, 5)
            if sec == "daily":
                t_url = "%s/zh-CN" % self.siteUrl
            else:
                t_url = "%s/zh-CN/%s" % (self.siteUrl, sec)
            if pg_num > 1:
                t_url = "%s?page=%d" % (t_url, pg_num)
            page_res = self._fetch(t_url)
            for pc in self._parse_cards_raw(page_res.get("text", "")):
                if pc["vid"] not in seen_pool_ids:
                    seen_pool_ids.add(pc["vid"])
                    random_pool.append((pc["vid"], pc["title"]))
            if len(random_pool) >= 60:
                break
        random.shuffle(random_pool)
        if first_stream:
            start_payload = "stream@@%s" % first_stream
        else:
            start_payload = "vid@@%s" % start_vid
        episodes = ["🔥 沉浸首发$%s" % start_payload]
        for idx, pool_item in enumerate(random_pool[:60]):
            r_vid = pool_item[0]
            ep_num = ("0%d" % (idx + 1)) if (idx + 1) < 10 else str(idx + 1)
            episodes.append("连刷 %s$vid@@%s" % (ep_num, r_vid))
        rec_names = []
        for pool_item in random_pool[:6]:
            rec_names.append(pool_item[1])
        content = self._brand_content(
            "🔥 沉浸连刷·全屏自适应",
            "连刷精选",
            start_vid,
            rec_names
        )
        vod = {
            "vod_id": "feed@@%s" % start_vid,
            "vod_name": "🔥 沉浸连刷·全屏自适应",
            "vod_pic": self._proxy_pic(pic),
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "type_name": "连刷精选",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks("影视", "连刷%d集" % len(episodes)),
            "vod_content": content,
            "vod_play_from": _LINE_FEED,
            "vod_play_url": "#".join(episodes) + "$$$" + "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        return {**responses[0], "list": [item for response in responses for item in response["list"]]}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        stream_url = ""
        target_vid = ""
        if raw_id.startswith("stream@@"):
            stream_url = raw_id[len("stream@@"):].strip()
        elif raw_id.startswith("vid@@"):
            target_vid = raw_id[len("vid@@"):].strip()
        elif raw_id.startswith("http"):
            stream_url = raw_id
        else:
            target_vid = raw_id
        if not stream_url and target_vid:
            page_res = self._fetch_movie_html(target_vid)
            stream_url = self._extract_stream_from_html(
                page_res.get("text", ""),
                target_vid
            )
        if not stream_url:
            if target_vid:
                fallback_page = "%s/zh-CN/movies/%s" % (self.siteUrl, target_vid)
            else:
                fallback_page = self.siteUrl
            return {
                "parse": 1,
                "url": fallback_page,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/zh-CN"
                }
            }
        return {
            "parse": 0,
            "url": stream_url,
            "header": {
                "User-Agent": self._ua
            }
        }

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        keyword = self._clean(key)
        if not keyword:
            return self._page([], pg)
        search_url = "%s/zh-CN/search?tag=%s" % (
            self.siteUrl,
            urllib.parse.quote(keyword)
        )
        if pg > 1:
            search_url = "%s&page=%d" % (search_url, pg)
        res = self._fetch(search_url)
        raw_cards = self._parse_cards_raw(res.get("text", ""))
        if not raw_cards:
            return self._page([], pg)
        items = []
        for c in raw_cards:
            items.append({
                "vod_id": c["vid"],
                "vod_name": c["title"],
                "vod_pic": c["pic"],
                "vod_remarks": format_remarks("影视", c["dur"]),
            })
        return self._page(items, pg)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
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

