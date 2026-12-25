# 套路影视 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import gzip
import json
import re
import urllib.parse
import zlib
from urllib.parse import quote, unquote, urljoin, urlsplit

from base.spider import Spider as BaseSpider

HOST = "https://www.taoluyingshi.vip"
UA = "Mozilla/5.0 (Linux; Android 14; Redmi K70) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
MAIN_LINE = "套路影视"
TIMEOUT_MS = 8000
PAGE_SIZE_HOME = 48
PAGE_SIZE_SECTION = 16
PAGE_SIZE_TYPE = 32
PAGE_SIZE_SEARCH = 16
CATS_LOGIN = [
    ("0", "推荐"),
    ("1", "福利片"),
    ("2", "直播回放"),
    ("3", "異趣直播"),
    ("4", "艾踩視頻"),
    ("20", "调教视频"),
    ("new", "今日更新"),
]
CATS_GUEST = [
    ("0", "推荐"),
    ("2", "直播回放"),
    ("20", "调教视频"),
    ("4", "艾踩視頻"),
    ("new", "今日更新"),
]
SEC_MAP = {"2": "13", "20": "20", "4": "24"}
LOGIN_TIDS = ("1", "2", "3", "4", "20")
COUNT_RE = re.compile(r"共\s*\d+\s*(集|首|部|个|条|话|片段)")


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = HOST
        self.tgGroup = "https://t.me/channel"
        self.brandActor = BRAND_ACTOR
        self.brandDirector = BRAND_DIRECTOR
        self._ua = UA
        self.options = {}
        self._cookie = ""

    def init(self, extend=""):
        options = {}
        raw = ""
        if isinstance(extend, dict):
            options = extend
        elif extend:
            raw = str(extend)
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    options = parsed
            except Exception:
                options = {}
        self.options = options
        cookie = str(options.get("cookie") or "").strip()
        host = str(options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        if cookie and ("user_check=" in cookie or "PHPSESSID=" in cookie):
            self._cookie = cookie
        elif raw and ("user_check=" in raw or "PHPSESSID=" in raw):
            self._cookie = raw.strip()
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self._cookie = ""
        return None

    def _gunzip(self, raw):
        if not raw:
            return b""
        if raw[:2] != b"\x1f\x8b":
            return raw
        try:
            return gzip.decompress(raw)
        except Exception:
            pass
        try:
            d = zlib.decompressobj(31)
            out = d.decompress(raw)
            out += d.flush()
            return out
        except Exception:
            return b""

    def _http(self, url):
        for _ in range(2):
            headers = {
                "User-Agent": self._ua,
                "Accept-Encoding": "gzip",
                "Referer": self.siteUrl + "/",
            }
            if self._cookie:
                headers["Cookie"] = self._cookie
            try:
                resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception:
                continue
            if resp.get("error"):
                continue
            if not 200 <= resp.get("code", 0) < 300:
                continue
            raw = resp.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            if raw:
                txt = self._gunzip(raw).decode("utf-8", "ignore")
                if txt:
                    return txt
        return ""

    def _clean_img(self, raw, base):
        u = str(raw or "").strip().replace("&amp;", "&")
        if not u:
            return ""
        try:
            return urljoin(base, u)
        except Exception:
            return u

    def _pack_vid(self, vid, title, poster, cat):
        return (
            "vod/" + str(vid)
            + "@@" + quote(str(title or ""), safe="")
            + "@@" + quote(str(poster or ""), safe="")
            + "@@" + quote(str(cat or ""), safe="")
        )

    def _unpack_vid(self, packed):
        s = str(packed or "")
        if s.startswith("vod/"):
            s = s[4:]
        parts = s.split("@@")
        vid = parts[0] if len(parts) > 0 else ""
        title = unquote(parts[1]) if len(parts) > 1 else ""
        poster = unquote(parts[2]) if len(parts) > 2 else ""
        cat = unquote(parts[3]) if len(parts) > 3 else ""
        return vid, title, poster, cat

    def _card(self, vid, title, poster, cat):
        item = {
            "vod_id": self._pack_vid(vid, title, poster, cat),
            "vod_name": title,
            "vod_remarks": format_remarks("影视", ""),
        }
        if poster:
            item["vod_pic"] = poster
        return item

    def _parse_list(self, html, base, cat):
        items = {}
        order = []
        anchors = list(re.finditer(
            r'<a href="/index\.php/vod/play/id/(\d+)/sid/1/nid/1\.html"',
            html))
        for idx, m in enumerate(anchors):
            vid = m.group(1)
            end = anchors[idx + 1].start() if idx + 1 < len(anchors) else len(html)
            seg = html[m.start():end]
            if vid not in items:
                items[vid] = {"title": "", "poster": ""}
                order.append(vid)
            it = items[vid]
            if not it["title"]:
                tm = re.search(r'title="([^"]+)"', seg[:400])
                if tm:
                    it["title"] = tm.group(1).strip()
                else:
                    sm = re.search(r"<strong>([^<]+)</strong>", seg)
                    if sm:
                        it["title"] = sm.group(1).strip()
            if not it["poster"]:
                cm = re.search(r'data-original="([^"]+)"', seg)
                if cm:
                    it["poster"] = self._clean_img(cm.group(1), base)
        out = []
        for vid in order:
            rec = items[vid]
            if not rec["title"]:
                continue
            out.append(self._card(vid, rec["title"], rec["poster"], cat))
        return out

    def _parse_home_sections(self, html, base, cat):
        more = [(m.start(), m.group(1)) for m in
                re.finditer(r"vod/type/id/(\d+)\.html\"[^>]*>更多", html)]
        secs = {}
        anchors = [(m.start(), m.group(1)) for m in
                   re.finditer(r'<a href="/index\.php/vod/play/id/(\d+)/sid/1/nid/1\.html"', html)]
        covers = [c for c in re.findall(r'data-original="([^"]+)"', html)]
        for idx, (pos, vid) in enumerate(anchors):
            sec = None
            for mpos, tid in more:
                if mpos < pos:
                    sec = tid
                else:
                    break
            if sec is None:
                continue
            tm = re.search(r'title="([^"]+)"', html[pos:pos + 300])
            title = tm.group(1) if tm else ""
            cover = self._clean_img(covers[idx], base) if idx < len(covers) else ""
            secs.setdefault(sec, []).append(self._card(vid, title.strip(), cover, cat))
        for tid in secs:
            seen = set()
            uniq = []
            for v in secs[tid]:
                if v["vod_id"] not in seen:
                    seen.add(v["vod_id"])
                    uniq.append(v)
            secs[tid] = uniq
        return secs

    def _player(self, vid, nid):
        url = "%s/index.php/vod/player/id/%s/sid/1/nid/%s.html" % (
            self.siteUrl, vid, nid)
        html = self._http(url)
        if not html:
            return None
        m = re.search(r"player_aaaa\s*=\s*(\{.*?\})\s*;?\s*</script>", html, re.S)
        if not m:
            return None
        try:
            return json.loads(m.group(1))
        except Exception:
            return None

    @staticmethod
    def _page(items, pg, size):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        total = len(items)
        start = (page - 1) * size
        return {
            "list": items[start:start + size],
            "page": page,
            "pagecount": max(1, (total + size - 1) // size),
            "limit": size,
            "total": total,
        }

    @staticmethod
    def _page_meta(html):
        seg = html or ""
        idx = seg.find('id="page"')
        if idx == -1:
            return 0, 0
        seg = seg[idx:idx + 4000]
        pages = [int(x) for x in re.findall(r"page/(\d+)", seg)]
        cur = 0
        cm = re.search(r'page-current display">(\d+)</span>', seg)
        if cm:
            cur = int(cm.group(1))
        return (max(pages) if pages else 0), cur

    def _page_server(self, items, pg, size, html=""):
        try:
            page = max(1, int(pg))
        except (TypeError, ValueError):
            page = 1
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": size, "total": 0}
        max_page, cur_page = self._page_meta(html)
        if cur_page and cur_page != page:
            return {"list": [], "page": page, "pagecount": 1, "limit": size, "total": 0}
        if max_page >= page:
            pagecount = max_page
        elif len(items) >= size:
            pagecount = page + 1
        else:
            pagecount = page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": size, "total": 0}

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule,
        ]

    @staticmethod
    def _banned(text):
        if "导演" in text:
            return True
        if "解析汇聚" in text:
            return True
        return COUNT_RE.search(text) is not None

    @staticmethod
    def _clean_element(value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        if not text:
            return ""
        text = text.replace("导演", "导·演")
        if "解析汇聚" in text:
            return ""
        if COUNT_RE.search(text):
            return ""
        return text

    def _purify_intro(self, raw):
        text = re.sub(r"<br\s*/?>", "\n", str(raw or ""), flags=re.I)
        text = re.sub(r"<[^>]+>", " ", text)
        kept = []
        for line in text.splitlines():
            clean = re.sub(r"\s+", " ", line).strip()
            if not clean:
                continue
            if self._banned(clean):
                continue
            kept.append(clean)
        joined = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if not joined:
            return ""
        if self._banned(joined):
            return ""
        return joined

    def _structured(self, title, cat, vid, related):
        parts = []
        clean_title = self._clean_element(title)
        if clean_title:
            parts.append("标题：" + clean_title)
        clean_cat = self._clean_element(cat)
        if clean_cat:
            parts.append("分类：" + clean_cat)
        parts.append("片源：套路影视")
        clean_vid = self._clean_element(vid)
        if clean_vid:
            parts.append("编号：" + clean_vid)
        names = []
        for name in related or []:
            clean_name = self._clean_element(name)
            if clean_name:
                names.append(clean_name)
            if len(names) >= 6:
                break
        if names:
            parts.append("相关推荐：" + "、".join(names))
        parts = [part for part in parts if not self._banned(part)]
        return " · ".join(parts)

    def _build_content(self, title, cat, vid, intro, related):
        lines = self._brand_block()
        body = self._purify_intro(intro)
        if not body:
            body = self._structured(title, cat, vid, related)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def homeContent(self, filter):
        cats = CATS_LOGIN if self._cookie else CATS_GUEST
        return {"class": [{"type_id": i, "type_name": n} for i, n in cats]}

    def homeVideoContent(self):
        html = self._http(self.siteUrl + "/")
        return {"list": self._parse_list(html, self.siteUrl + "/", "推荐")}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = max(1, int(pg))
        except (TypeError, ValueError):
            pg = 1
        tid = str(tid)
        if tid == "new":
            if pg > 1:
                return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE_HOME, "total": 0}
            html = self._http(self.siteUrl + "/index.php/label/new.html")
            items = self._parse_list(html, self.siteUrl + "/index.php/label/new.html", "今日更新")
            return self._page(items, pg, PAGE_SIZE_HOME)
        if tid == "0":
            if pg > 1:
                return {"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE_HOME, "total": 0}
            html = self._http(self.siteUrl + "/")
            items = self._parse_list(html, self.siteUrl + "/", "推荐")
            return self._page(items, pg, PAGE_SIZE_HOME)
        if self._cookie and tid in LOGIN_TIDS:
            if pg <= 1:
                url = "%s/index.php/vod/type/id/%s.html" % (self.siteUrl, tid)
            else:
                url = "%s/index.php/vod/type/id/%s/page/%s.html" % (self.siteUrl, tid, pg)
            html = self._http(url)
            if "没有权限" in html:
                self._cookie = ""
                return self.categoryContent(tid, pg, filter, extend)
            cat = ""
            for i, n in CATS_LOGIN:
                if i == tid:
                    cat = n
            items = self._parse_list(html, url, cat)
            return self._page_server(items, pg, PAGE_SIZE_TYPE, html)
        html = self._http(self.siteUrl + "/")
        secs = self._parse_home_sections(html, self.siteUrl + "/", "推荐")
        sec = SEC_MAP.get(tid, tid)
        return self._page(secs.get(sec, []), pg, PAGE_SIZE_SECTION)

    def _detail(self, video_id):
        vid, packed_title, packed_poster, packed_cat = self._unpack_vid(video_id)
        if not vid:
            raise ValueError("未找到该影片")
        plays = []
        name = ""
        actor = ""
        intro = ""
        nid = 1
        for _ in range(12):
            d = self._player(vid, nid)
            if not d or not d.get("url"):
                break
            vd = d.get("vod_data") or {}
            if not name:
                name = vd.get("vod_name") or ""
                actor = vd.get("vod_actor") or ""
                intro = vd.get("vod_content") or ""
            plays.append("第%s集$%s" % (nid, d["url"]))
            nxt = d.get("link_next") or ""
            nm = re.search(r"/nid/(\d+)\.html", nxt)
            if not nm:
                break
            nid = int(nm.group(1))
            if nid <= len(plays):
                break
        if not plays:
            raise ValueError("未找到该影片")
        title = name or packed_title or vid
        poster = packed_poster
        vod = {
            "vod_id": self._pack_vid(vid, packed_title or title, poster, packed_cat),
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": actor.strip() if actor else BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks("影视", ""),
            "vod_content": self._build_content(title, packed_cat, vid, intro, []),
            "vod_play_from": MAIN_LINE,
            "vod_play_url": "#".join(plays),
        }
        if packed_cat:
            vod["type_name"] = packed_cat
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

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = max(1, int(pg))
        except (TypeError, ValueError):
            pg = 1
        q = urllib.parse.quote(str(key or ""), safe="")
        if pg <= 1:
            url = "%s/index.php/vod/search/wd/%s.html" % (self.siteUrl, q)
        else:
            url = "%s/index.php/vod/search/wd/%s/page/%s.html" % (self.siteUrl, q, pg)
        html = self._http(url)
        items = self._parse_list(html, url, "搜索")
        return self._page_server(items, pg, PAGE_SIZE_SEARCH, html)

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        url = str(id or "").strip()
        if not url:
            return {"parse": 0, "msg": "未取得播放地址"}
        result = {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/",
            },
        }
        path = urlsplit(url).path.lower()
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "不支援此操作"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

