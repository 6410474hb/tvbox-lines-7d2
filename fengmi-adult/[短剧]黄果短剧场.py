# 黄果短剧场 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import re
import json
import gzip
import zlib
import urllib.parse
from urllib.parse import urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 50
COUNT_RE = re.compile(r"共\s*\d+\s*(?:集|首|部|个|条|话|片段)|解析汇聚")


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "黄果短剧场"
        self.siteUrl = "https://huangguo.video"
        self.cookie = "hg_age=1"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/27.0.1 Mobile/15E148 Safari/604.1"
        self.options = {}
        self.classes = [
            ("1", "MV/音乐剧"),
            ("2", "短片"),
            ("3", "连续剧"),
            ("4", "片段")
        ]
        self.tagOpts = [
            ("全部", ""),
            ("都市", "1"),
            ("人妻", "2"),
            ("校园", "5"),
            ("职场", "6"),
            ("古风", "7"),
            ("乱伦", "8"),
            ("NTR", "9"),
            ("玄幻", "40")
        ]
        self.classFilters = [
            {
                "key": "rating",
                "name": "尺度",
                "init": "",
                "value": [
                    {"n": "全部", "v": ""},
                    {"n": "安全", "v": "safe"},
                    {"n": "裸露", "v": "nude"},
                    {"n": "限制级", "v": "explicit"}
                ]
            },
            {
                "key": "tags",
                "name": "标签",
                "init": "",
                "value": [{"n": n, "v": v} for n, v in self.tagOpts]
            },
            {
                "key": "sort",
                "name": "排序",
                "init": "",
                "value": [
                    {"n": "最新发布", "v": "latest"},
                    {"n": "最热", "v": "hot"}
                ]
            }
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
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
        return raw.decode("utf-8", errors="replace")

    def _fetch2(self, url, referer=""):
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.siteUrl + url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer or (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Cookie": self.cookie
        }
        last_code = 0
        for attempt in range(2):
            try:
                resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception:
                resp = None
            if resp is not None and not resp.get("error"):
                code = int(resp.get("code") or 0)
                last_code = code
                text = self._decode_body(resp)
                if text.strip():
                    return code, text
            if attempt < 1:
                try:
                    self.net.sleep(500)
                except Exception:
                    pass
        return last_code, ""

    def _fetch(self, url, referer=""):
        return self._fetch2(url, referer)[1]

    def _unescape(self, s):
        out = str(s or "")
        out = out.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        out = out.replace("&quot;", '"').replace("&#39;", "'").replace("&#039;", "'").replace("&nbsp;", " ")
        out = out.replace("&#10;", "\n").replace("&#xA;", "\n").replace("&#xa;", "\n")
        return out

    def _clean_text(self, s):
        return re.sub(r"\s+", " ", self._unescape(re.sub(r"<[^>]+>", "", str(s or "")))).strip()

    def _remarks(self, parts):
        clean = []
        for p in parts or []:
            t = str(p or "").strip()
            if t:
                clean.append(t)
        return format_remarks(self.brandName, " · ".join(clean))

    def _parse_list(self, html):
        items = []
        seen = set()
        raw_count = 0
        for m in re.finditer(r'<article class="(?:video-card|search-content-card)[^"]*">([\s\S]*?)</article>', html or ""):
            raw_count += 1
            block = m.group(1)
            lm = re.search(r'<a\s+href="(/(?:video|series)/[^"]+)"', block)
            if not lm:
                continue
            path = lm.group(1).strip()
            if path.startswith("/video/"):
                vid = "video:" + path[7:].strip("/")
            else:
                vid = "series:" + path[8:].strip("/")
            if vid in seen:
                continue
            img_m = re.search(r'<img[^>]+src="([^"]+)"', block)
            cover = img_m.group(1).strip() if img_m else ""
            if cover.startswith("/"):
                cover = self.siteUrl + cover
            title = ""
            alt_m = re.search(r'<img[^>]+alt="([^"]*)"', block)
            if alt_m:
                title = alt_m.group(1).strip()
            if not title:
                t_m = re.search(r'<p[^>]*class="[^"]*(?:text-cream|font-display)[^"]*"[^>]*>([^<]+)</p>', block)
                if t_m:
                    title = t_m.group(1).strip()
            tag_m = re.search(r'<span class="absolute bottom-2 right-2[^"]*">([^<]+)</span>', block)
            sub_m = re.search(r'<p class="mt-2[^"]*font-mono-meta[^"]*">([\s\S]*?)</p>', block)
            sub = self._clean_text(sub_m.group(1)) if sub_m else ""
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": self._unescape(title),
                "vod_pic": cover,
                "vod_remarks": self._remarks([tag_m.group(1).strip() if tag_m else "", sub])
            })
        return items, raw_count

    def _extract_title(self, html):
        m = re.search(r"<title>([\s\S]*?)</title>", html or "")
        if not m:
            return ""
        return re.sub(r"\s*[-–|·]\s*黄果剧场.*$", "", m.group(1).strip()).strip()

    def _extract_cover(self, html):
        m = re.search(r'<meta\s+property="og:image"\s+content="([^"]+)"', html or "")
        if m:
            return m.group(1).strip()
        m = re.search(r'data-poster="([^"]+)"', html or "")
        if m:
            pic = m.group(1).strip()
            return pic if pic.startswith("http") else (self.siteUrl + pic)
        return ""

    def _extract_intro(self, html):
        m = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html or "")
        return m.group(1).strip() if m else ""

    def _extract_hls(self, html):
        m = re.search(r'data-hls="([^"]+)"', html or "")
        if not m:
            return ""
        url = m.group(1).strip()
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.siteUrl + url
        return url

    def _extract_episodes(self, html):
        eps = []
        seen = set()
        for m in re.finditer(r'<a[^>]+class="[^"]*ep-chip[^"]*"[^>]+href="(/video/[^"]+)"[^>]*>([^<]+)</a>', html or ""):
            path = m.group(1).strip()
            ep_id = path[7:].strip("/")
            if ep_id in seen:
                continue
            seen.add(ep_id)
            eps.append({"name": m.group(2).strip(), "ep_id": ep_id, "url": self.siteUrl + path})
        if not eps:
            for m in re.finditer(r'<a[^>]+href="(/video/[^"]+)"[^>]*class="[^"]*group[^"]*"[^>]*>([\s\S]*?)</a>', html or ""):
                p = m.group(1).strip()
                ep_id = p[7:].strip("/")
                if ep_id in seen:
                    continue
                nm = re.search(r'<p[^>]*class="[^"]*font-display[^"]*"[^>]*>([^<]+)</p>', m.group(2))
                seen.add(ep_id)
                eps.append({"name": nm.group(1).strip() if nm else ("第" + str(len(eps) + 1) + "集"), "ep_id": ep_id, "url": self.siteUrl + p})
        return eps

    def _extract_series_url(self, html):
        m = re.search(r'data-series-url="([^"]+)"', html or "")
        if not m:
            return ""
        url = m.group(1).strip()
        return url if url.startswith("http") else (self.siteUrl + url)

    def _mp4_from_m3u8(self, master_url, referer):
        if not master_url:
            return ""
        content = self._fetch(master_url, referer=referer or "")
        if not content:
            return ""
        m = re.search(r"https?://[^\s\"'<>\\]+\.mp4[^\s\"'<>\\]*", content)
        if m:
            return m.group(0)
        base = "/".join(master_url.split("/")[:-1])
        sub_urls = []
        for line in content.split("\n"):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("http") and ".m3u8" in line:
                sub_urls.append(line)
            elif ".m3u8" in line:
                sub_urls.append(base + "/" + line.lstrip("/"))
        priority = ["720p", "1080p", "480p", "360p"]

        def score(u):
            for j, p in enumerate(priority):
                if p in u:
                    return j
            return 99

        sub_urls.sort(key=score)
        for sub in sub_urls:
            sub_content = self._fetch(sub, referer=referer or "")
            if not sub_content:
                continue
            mm = re.search(r"https?://[^\s\"'<>\\]+\.mp4[^\s\"'<>\\]*", sub_content)
            if mm:
                return mm.group(0)
            sub_base = "/".join(sub.split("/")[:-1])
            for sline in sub_content.split("\n"):
                sline = sline.strip()
                if not sline or sline.startswith("#"):
                    continue
                if ".mp4" in sline:
                    if sline.startswith("http"):
                        return sline
                    if sline.startswith("/"):
                        return self.siteUrl + sline
                    return sub_base + "/" + sline
        return ""

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _list_result(self, items, page, raw_count=0):
        if not items:
            return self._empty(page)
        pagecount = page + 1 if raw_count >= PAGE_SIZE else page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 0}

    def homeContent(self, filter=False):
        classes = [{"type_id": cid, "type_name": name} for cid, name in self.classes]
        result = {"class": classes}
        if filter:
            result["filters"] = dict((cid, self.classFilters) for cid, _ in self.classes)
        return result

    def homeVideoContent(self):
        html = self._fetch("/videos")
        items, raw_count = self._parse_list(html)
        return {"list": items[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        q = ["category=" + str(tid or "1")]
        if isinstance(extend, dict):
            if extend.get("rating"):
                q.append("rating=" + urllib.parse.quote(str(extend["rating"]), safe=""))
            if extend.get("tags"):
                q.append("tags=" + urllib.parse.quote(str(extend["tags"]), safe=""))
            if extend.get("sort"):
                q.append("sort=" + urllib.parse.quote(str(extend["sort"]), safe=""))
        if page > 1:
            q.append("page=" + str(page))
        html = self._fetch("/videos?" + "&".join(q))
        items, raw_count = self._parse_list(html)
        return self._list_result(items, page, raw_count)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        if not str(key or "").strip():
            return self._empty(page)
        path = "/search?q=" + urllib.parse.quote(str(key), safe="")
        if page > 1:
            path += "&page=" + str(page)
        items, raw_count = self._parse_list(self._fetch(path))
        return self._list_result(items, page, raw_count)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _clean_intro(self, raw):
        lines = []
        for line in str(raw or "").splitlines():
            t = re.sub(r"\s+", " ", line).strip()
            if not t:
                continue
            if "导演" in t:
                continue
            if COUNT_RE.search(t):
                continue
            lines.append(t)
        body = re.sub(r"\s+", " ", " ".join(lines)).strip()
        if not body:
            return ""
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _structured_body(self, parts):
        clean = []
        for p in parts:
            t = self._summary_field(p)
            if t:
                clean.append(t)
        body = " · ".join(clean)
        while body and ("导演" in body or COUNT_RE.search(body)):
            segs = body.split(" · ")
            kept = [s for s in segs if "导演" not in s and not COUNT_RE.search(s)]
            if len(kept) == len(segs):
                break
            body = " · ".join(kept)
        if "导演" in body or COUNT_RE.search(body):
            return ""
        return body

    def _content(self, intro_raw, parts):
        lines = self._brand_block()
        body = self._clean_intro(intro_raw)
        if not body:
            body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _detail(self, video_id):
        raw = str(video_id or "").strip()
        if not raw:
            raise ValueError("未找到该视频")
        kind = "video"
        real_id = raw
        if raw.startswith("video:"):
            kind = "video"
            real_id = raw[6:]
        elif raw.startswith("series:"):
            kind = "series"
            real_id = raw[7:]
        if not real_id:
            raise ValueError("未找到该视频")
        url = self.siteUrl + "/" + kind + "/" + real_id
        code, html = self._fetch2(url)
        if code == 404:
            raise ValueError("未找到该视频")
        if not html:
            raise RuntimeError("黄果短剧场详情请求失败")
        if "Attention Required" in html[:2000] or "challenge-platform" in html[:4000]:
            raise RuntimeError("黄果短剧场详情被 Cloudflare 挑战拦截")
        title = self._extract_title(html)
        pic_raw = self._extract_cover(html)
        pic = pic_raw if pic_raw.startswith("http") else ""
        intro = self._extract_intro(html)
        episodes = []
        if kind == "series":
            for ep in self._extract_episodes(html):
                name = re.sub(r"[$#]", "", str(ep["name"])).strip() or "正片"
                val = json.dumps({"videoPage": ep["url"]}, ensure_ascii=False)
                episodes.append(name + "$" + val)
            if not episodes:
                if not title and not pic:
                    raise ValueError("未找到该视频")
                raise RuntimeError("黄果短剧场剧集页无选集，接口异常")
        else:
            series_url = self._extract_series_url(html)
            if series_url:
                s_html = self._fetch(series_url)
                for ep in self._extract_episodes(s_html):
                    name = re.sub(r"[$#]", "", str(ep["name"])).strip() or "正片"
                    val = json.dumps({"videoPage": ep["url"]}, ensure_ascii=False)
                    episodes.append(name + "$" + val)
            if not episodes:
                vurl = self._extract_hls(html)
                if vurl:
                    val = json.dumps({"directUrl": vurl}, ensure_ascii=False)
                    episodes.append("正片$" + val)
                elif title or pic:
                    val = json.dumps({"videoPage": url}, ensure_ascii=False)
                    episodes.append("正片$" + val)
                else:
                    raise ValueError("未找到该视频")
        if not title:
            title = real_id
        parts = [
            "标题：%s" % title,
            "片源：%s" % self.lineName,
            "编号：%s" % raw
        ]
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": self._remarks(["共" + str(len(episodes)) + "集"]),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": self._content(self._unescape(intro), parts),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _play_result(self, url, headers):
        path = urlsplit(str(url or "")).path.lower()
        result = {"parse": 0, "url": url, "header": headers}
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        video_page = ""
        direct_url = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                video_page = str(data.get("videoPage") or "")
                direct_url = str(data.get("directUrl") or "")
        except Exception:
            pass
        headers = {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Cookie": self.cookie}
        if direct_url:
            if ".m3u8" in direct_url:
                mp4 = self._mp4_from_m3u8(direct_url, self.siteUrl + "/")
                return self._play_result(mp4 or direct_url, headers)
            return self._play_result(direct_url, headers)
        if video_page:
            html = self._fetch(video_page)
            master = self._extract_hls(html)
            if master:
                mp4 = self._mp4_from_m3u8(master, video_page)
                play_headers = {"User-Agent": self._ua, "Referer": video_page, "Origin": self.siteUrl, "Cookie": self.cookie}
                return self._play_result(mp4 or master, play_headers)
            return {"parse": 1, "playUrl": "", "url": video_page, "header": headers}
        return {"parse": 1, "playUrl": "", "url": "", "header": headers, "msg": "播放参数无效"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

