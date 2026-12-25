# 抖音吃瓜 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import gzip
import json
import random
import re
import zlib
from urllib.parse import quote
from urllib.parse import unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://dychigua.com"
DEFAULT_PIC_CDN = "https://pic.gyezbp.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
BRAND = "影视"
PLAY_FROM = "默认线路"
TIMEOUT_MS = 8000
PAGE_SIZE = 20
POSTER_RATIO = 2.03
MAX_PROXY_BYTES = 20 * 1024 * 1024

CATEGORIES = [
    ("feed_stream", "🔥 沉浸连刷"),
    ("root_home", "全部最新"),
    ("newUpdate", "今日推荐"),
    ("rmdg", "混剪PMV"),
    ("hwcg", "主题大赛"),
    ("hjll", "热搜吃瓜"),
    ("whmx", "网红黑料"),
    ("xsxy", "校园学生"),
    ("fcmg", "每日大赛"),
    ("snsn", "声控ASMR"),
    ("tqzj", "网黄合集"),
    ("shsj", "原创投稿"),
    ("flkp", "福利看片"),
    ("qqbk", "cos写真"),
]

FEED_POOL = [
    "newUpdate",
    "rmdg",
    "hwcg",
    "hjll",
    "whmx",
    "xsxy",
    "fcmg",
    "snsn",
    "root_home",
]

AD_KEYWORDS = [
    "重金求稿",
    "变现",
    "高价收购",
    "商务合作",
    "吃瓜导航",
    "我要投稿",
    "关于我们",
    "求瓜",
]

BLOCK_SKIP = (
    "xqbj-recommand",
    "swiper-slide",
    "post-card-ads",
    "ad-card",
)

PIC_ATTRS = (
    "data-original",
    "data-src",
    "data-bg",
    "data-banner",
    "data-thumb",
)

STREAM_SUFFIXES = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".avi",
    ".ts",
    ".mpd",
    ".m4a",
)

XQBJ_RE = re.compile(r'<div[^>]+class=["\'][^"\']*xqbj-recommand[^"\']*["\'][\s\S]*?</div>\s*</div>\s*</div>', re.I)
ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
WIDGET_RE = re.compile(r'<div[^>]+class=["\'][^"\']*(?:widget|sidebar)[^"\']*["\'][\s\S]*?</div>', re.I)
POSTCARD_RE = re.compile(r'<div[^>]+class=["\'][^"\']*post-card[^"\']*["\'][^>]*>[\s\S]*?</div>\s*</div>', re.I)
ANCHOR_BLOCK_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?["\'][^>]*>([\s\S]*?)</a>', re.I)
CARD_ID_RE = re.compile(r'id=["\']post-card-(\d+)["\']', re.I)
ARCHIVES_ID_RE = re.compile(r"/archives/(\d+)/", re.I)
TITLE_H_RE = re.compile(r"<h[234][^>]*>([\s\S]*?)</h[234]>", re.I)
TITLE_SUFFIX_RE = re.compile(r"\s*(?:热搜\s*HOT|HOT|置顶|独家|NEW|吃瓜\s*HOT|爆料\s*HOT)\s*$", re.I)
DATE_ITEMPROP_RE = re.compile(r'itemprop=["\']datePublished["\'][^>]+content=["\'](\d{4}-\d{2}-\d{2})', re.I)
DATE_CN_RE = re.compile(r"(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)")
DATE_DASH_RE = re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})")
BANNER_FN_RE = re.compile(r"loadBannerDirect\s*\(\s*['\"]([^'\"]+)['\"]", re.I)
LOADIMG_FN_RE = re.compile(r"loadImage\s*\(\s*['\"]([^'\"]+)['\"]", re.I)
BG_URL_RE = re.compile(r'style=["\'][^"\']*background(?:-image)?\s*:\s*url\((["\']?)([^"\')]+)\1\)', re.I)
IMG_SRC_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
ARTICLE_VIDEOS_RE = re.compile(r'id=["\']article-videos["\'][^>]+data-url=(["\'])([\s\S]*?)\1', re.I)
DATA_URL_RE = re.compile(r'data-url=(["\'])([\s\S]*?)\1', re.I)
URL_SCAN_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
TRAILING_JUNK_RE = re.compile(r"[\s\]\}]+$")
DATACONFIG_RE = re.compile(r"data-config=([\"'])([\s\S]*?)\1", re.I)
CFG_URL_RE = re.compile(r'["\']url["\']\s*:\s*["\']([^"\']+)["\']', re.I)
VIDEO_TAG_RE = re.compile(r"<video[^>]+>", re.I)
VIDEO_SRC_RE = re.compile(r'(?:data-hls-src|data-src|src)=["\']([^"\']+)["\']', re.I)
QUOTED_STREAM_RE = re.compile(r'[\"\'](https?:[\\/]+[^"\'\s]+\.(?:m3u8|mp4)[^"\'\s]*)[\"\']', re.I)
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
DESC_RE = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', re.I)
OG_IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']*)["\']', re.I)
POST_CONTENT_RE = re.compile(r'<div[^>]+class=["\'][^"\']*post-content[^"\']*["\'][^>]*>([\s\S]*?)(?:<div[^>]+class=["\'][^"\']*(?:post-footer|post-tags|comments)["\']|</article>)', re.I)
SUBLINK_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?["\'][^>]*>([\s\S]*?)</a>', re.I)
SUBLINK_SIMPLE_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?["\'][^>]*>', re.I)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")


def strip_tags(text):
    if not text:
        return ""
    return WS_RE.sub(" ", TAG_RE.sub("", str(text))).strip()


def clean_title(raw):
    if not raw:
        return ""
    t = strip_tags(raw)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#039;", "'").replace("&nbsp;", " ")
    t = TITLE_SUFFIX_RE.sub("", t)
    return t.strip()


def clean_stream_url(raw):
    if not raw:
        return ""
    clean = str(raw)
    clean = clean.replace("\\u0068ttps", "https").replace("\\u0068ttp", "http")
    clean = clean.replace("\\/", "/").replace('\\"', '"')
    clean = clean.replace("&quot;", "").replace("'", "").replace('"', "")
    clean = TRAILING_JUNK_RE.sub("", clean)
    clean = clean.strip()
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


def clean_desc(desc):
    lines = []
    for line in str(desc or "").split("\n"):
        text = line.strip()
        if not text:
            continue
        if "导演" in text:
            continue
        lines.append(text)
    return "\n".join(lines)


def img_mime(data):
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data.startswith(b"GIF8"):
        return "image/gif"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.host = DEFAULT_HOST
        self.img_worker = ""

    def init(self, extend=""):
        host = ""
        worker = ""
        ext = extend
        if isinstance(ext, str) and ext.strip():
            text = ext.strip()
            if text.startswith("http"):
                host = text
            else:
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        host = str(data.get("host") or "")
                        worker = str(data.get("imgWorker") or "")
                except Exception:
                    pass
        elif isinstance(ext, dict):
            host = str(ext.get("host") or "")
            worker = str(ext.get("imgWorker") or "")
        if host.startswith("http"):
            self.host = host.rstrip("/")
        if worker.startswith("http"):
            self.img_worker = worker.rstrip("/")
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        for suf in STREAM_SUFFIXES:
            if suf in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def action(self, action):
        return {"msg": "抖音吃瓜"}

    def liveContent(self, url=""):
        return ""

    def _headers(self):
        return {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _abs_url(self, url):
        target = str(url or "")
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.host + target
        return target

    def _decode_body(self, resp):
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            return raw
        data = bytes(raw)
        headers = resp.get("headers") or {}
        enc = ""
        if isinstance(headers, dict):
            for key in headers:
                if str(key).lower() == "content-encoding":
                    enc = headers[key]
                    break
        if isinstance(enc, list):
            enc = enc[0] if enc else ""
        enc = str(enc or "").lower()
        if data.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        try:
            return data.decode("utf-8")
        except Exception:
            return data.decode("utf-8", "ignore")

    def _fetch_raw_once(self, target):
        try:
            resp = self.net.req(
                target,
                {
                    "headers": self._headers(),
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                },
            )
        except Exception as exc:
            return {"code": 0, "text": "", "error": str(exc)}
        if resp.get("error"):
            return {"code": 0, "text": "", "error": str(resp.get("error"))}
        code = resp.get("code", 0)
        try:
            code = int(code)
        except Exception:
            code = 0
        return {"code": code, "text": self._decode_body(resp), "error": ""}

    def _fetch_raw(self, url):
        target = self._abs_url(url)
        result = self._fetch_raw_once(target)
        if result["code"] == 0 and target.startswith("https://"):
            retry = self._fetch_raw_once("http://" + target[8:])
            if retry["code"] != 0:
                return retry
            return result
        return result

    def _fetch(self, url):
        result = self._fetch_raw(url)
        if 200 <= result["code"] < 400 and result["text"]:
            return result["text"]
        return ""

    def _fetch_many(self, urls):
        def mapper(url, index):
            return self._fetch(url)
        try:
            return self.net.map(urls, mapper, 4)
        except Exception:
            return [self._fetch(url) for url in urls]

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_form(self, items, page):
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if len(items) >= PAGE_SIZE:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _error_page(self, page, result, what):
        if result["code"] == 0:
            msg = "%s读取失败：网络错误" % what
        else:
            msg = "%s读取失败：HTTP %s" % (what, result["code"])
        form = self._page_form([], page)
        form["msg"] = msg
        return form

    def _poster_raw_url(self, raw_pic):
        if not raw_pic:
            return ""
        p = str(raw_pic).strip().strip("'\"").replace("&amp;", "&")
        if p.startswith("//"):
            p = "https:" + p
        elif p.startswith("http://") or p.startswith("https://"):
            pass
        elif p.startswith("/upload") or p.startswith("upload"):
            if not p.startswith("/"):
                p = "/" + p
            p = DEFAULT_PIC_CDN + p
        elif p.startswith("/"):
            p = self.host + p
        return p

    def _format_poster(self, raw_pic):
        p = self._poster_raw_url(raw_pic)
        if not p:
            return ""
        if self.img_worker:
            return self.img_worker + "/?url=" + quote(p, safe="")
        if hasattr(self, "proxyUrl"):
            return self.proxyUrl({"type": "img", "url": p})
        suffix = "@Referer=" + quote(self.host + "/", safe="")
        suffix = suffix + "&User-Agent=" + quote(UA, safe="")
        return p + suffix

    def proxy(self, params):
        params = params or {}
        if str(params.get("type") or "") != "img":
            return [404, "text/plain", b"", {}]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b"", {}]
        resp = None
        for attempt in range(2):
            try:
                resp = self.net.req(
                    url,
                    {
                        "headers": {
                            "User-Agent": UA,
                            "Referer": self.host + "/",
                            "Accept": "image/avif,image/webp,image/*,*/*;q=0.8",
                        },
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
                )
            except Exception:
                resp = None
                continue
            if resp.get("error"):
                resp = None
                continue
            break
        if resp is None:
            return [502, "text/plain", b"", {}]
        code = resp.get("code", 0)
        if not 200 <= int(code or 0) < 300:
            return [502, "text/plain", b"", {}]
        data = resp.get("content", b"")
        if isinstance(data, str):
            data = data.encode("utf-8")
        data = bytes(data)
        if not data or len(data) > MAX_PROXY_BYTES:
            return [502, "text/plain", b"", {}]
        mime = img_mime(data)
        if not mime:
            return [502, "text/plain", b"", {}]
        return [200, mime, data, {}]

    def _extract_card_pic(self, block):
        m = BANNER_FN_RE.search(block)
        if m and m.group(1):
            return m.group(1).strip()
        m = LOADIMG_FN_RE.search(block)
        if m and m.group(1):
            return m.group(1).strip()
        for attr in PIC_ATTRS:
            m = re.search(attr + r'=["\']([^"\']+)["\']', block, re.I)
            if m and m.group(1):
                val = m.group(1).strip()
                low = val.lower()
                if "logo" not in low and ".svg" not in low:
                    return val
        m = BG_URL_RE.search(block)
        if m and m.group(2):
            return m.group(2).strip()
        m = IMG_SRC_RE.search(block)
        if m and m.group(1):
            src = m.group(1).strip()
            low = src.lower()
            if "logo" not in low and "avatar" not in low and ".svg" not in low:
                return src
        return ""

    def _parse_card_list(self, html_text, is_feed):
        items = []
        seen = set()
        clean = XQBJ_RE.sub("", str(html_text or ""))
        clean = ASIDE_RE.sub("", clean)
        clean = WIDGET_RE.sub("", clean)
        blocks = [m.group(0) for m in POSTCARD_RE.finditer(clean)]
        if not blocks:
            blocks = [m.group(0) for m in ANCHOR_BLOCK_RE.finditer(clean)]
        for inner in blocks:
            if any(mark in inner for mark in BLOCK_SKIP):
                continue
            m_id = CARD_ID_RE.search(inner) or ARCHIVES_ID_RE.search(inner)
            if not m_id:
                continue
            aid = m_id.group(1).strip()
            if aid in seen or aid == "139553":
                continue
            m_title = TITLE_H_RE.search(inner)
            if m_title:
                name = clean_title(m_title.group(1))
            else:
                raw_txt = strip_tags(inner)
                name = clean_title(raw_txt[:60]) if raw_txt else ("热点爆料 " + aid)
            if not name:
                continue
            if any(word in name for word in AD_KEYWORDS):
                continue
            seen.add(aid)
            post_date = ""
            m_dt = DATE_ITEMPROP_RE.search(inner)
            if m_dt:
                post_date = m_dt.group(1).strip()
            else:
                m_cn = DATE_CN_RE.search(inner)
                if m_cn:
                    post_date = WS_RE.sub("", m_cn.group(1)).strip()
                else:
                    m_dash = DATE_DASH_RE.search(inner)
                    if m_dash:
                        post_date = m_dash.group(1).strip()
            pic = self._format_poster(self._extract_card_pic(inner))
            if is_feed:
                remarks = "影视 | 连刷起播"
                vod_id = "feed@@" + aid + "@@" + quote(name, safe="")
            else:
                remarks = "影视 | " + (post_date if post_date else "现场实录")
                vod_id = aid + "@@" + quote(name, safe="")
            items.append({
                "aid": aid,
                "title": name,
                "vod": {
                    "vod_id": vod_id,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remarks,
                    "style": {
                        "type": "rect",
                        "ratio": POSTER_RATIO,
                    },
                },
            })
        return items

    def _extract_video_urls(self, html_content):
        html_content = html_content or ""
        seen = set()
        result = []
        m_container = ARTICLE_VIDEOS_RE.search(html_content) or DATA_URL_RE.search(html_content)
        if m_container and m_container.group(2):
            raw_val = m_container.group(2)
            raw_val = raw_val.replace("&quot;", '"').replace("&amp;", "&")
            raw_val = raw_val.replace("&#039;", "'").replace("&lt;", "<").replace("&gt;", ">")
            raw_val = raw_val.strip()
            video_list = []
            if raw_val.startswith("["):
                try:
                    parsed_list = json.loads(raw_val)
                    if isinstance(parsed_list, list):
                        video_list = parsed_list
                except Exception:
                    video_list = URL_SCAN_RE.findall(raw_val)
            elif raw_val:
                video_list = [raw_val]
            for v in video_list:
                if not isinstance(v, str):
                    continue
                v_clean = clean_stream_url(v)
                if v_clean and v_clean not in seen and "logo" not in v_clean.lower():
                    seen.add(v_clean)
                    result.append(v_clean)
        if not result:
            for m in DATACONFIG_RE.finditer(html_content):
                raw_cfg = m.group(2)
                raw_cfg = raw_cfg.replace("&quot;", '"').replace("&amp;", "&")
                raw_cfg = raw_cfg.replace("&#039;", "'").replace("&lt;", "<").replace("&gt;", ">")
                v_url = ""
                try:
                    parsed = json.loads(raw_cfg)
                    if isinstance(parsed, dict):
                        video = parsed.get("video")
                        if isinstance(video, dict) and video.get("url"):
                            v_url = video.get("url")
                except Exception:
                    m_url = CFG_URL_RE.search(raw_cfg)
                    if m_url:
                        v_url = m_url.group(1)
                v_url = clean_stream_url(v_url)
                if v_url and v_url not in seen and "logo" not in v_url.lower():
                    seen.add(v_url)
                    result.append(v_url)
        if not result:
            for m in VIDEO_TAG_RE.finditer(html_content):
                m_src = VIDEO_SRC_RE.search(m.group(0))
                if m_src and m_src.group(1):
                    s_url = clean_stream_url(m_src.group(1))
                    if s_url and s_url not in seen:
                        seen.add(s_url)
                        result.append(s_url)
        if not result:
            for m in QUOTED_STREAM_RE.finditer(html_content):
                c_url = clean_stream_url(m.group(1))
                if c_url and c_url not in seen and "logo" not in c_url.lower():
                    seen.add(c_url)
                    result.append(c_url)
        return result

    def _episodes_from_html(self, html_content, prefix, aid):
        episodes = []
        urls = self._extract_video_urls(html_content)
        for i, u in enumerate(urls):
            num = i + 1
            name = prefix + " " + (("0" + str(num)) if num < 10 else str(num))
            name = name.replace("$", "_").replace("#", "_")
            value = json.dumps({"playUrl": u, "aid": aid}, ensure_ascii=False)
            episodes.append(name + "$" + value)
        return episodes

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATEGORIES:
            classes.append({
                "type_id": cid,
                "type_name": cname,
            })
        return {"class": classes}

    def homeVideoContent(self):
        result = self._fetch_raw(self.host + "/")
        if not 200 <= result["code"] < 400:
            if result["code"] == 0:
                return {"list": [], "msg": "首页读取失败：网络错误"}
            return {"list": [], "msg": "首页读取失败：HTTP %s" % result["code"]}
        items = self._parse_card_list(result["text"], False)[:12]
        return {"list": [it["vod"] for it in items]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "").strip("/")
        if not cid:
            cid = "feed_stream"
        is_feed = cid == "feed_stream"
        if is_feed or cid in ("root_home", "index", "home"):
            url = (self.host + "/page/" + str(page) + "/") if page > 1 else (self.host + "/")
        else:
            url = (self.host + "/category/" + cid + "/" + str(page) + "/") if page > 1 else (self.host + "/category/" + cid + "/")
        result = self._fetch_raw(url)
        if not 200 <= result["code"] < 400:
            return self._error_page(page, result, "分类")
        items = self._parse_card_list(result["text"], is_feed)
        if is_feed and items:
            random.shuffle(items)
        return self._page_form([it["vod"] for it in items], page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_form([], page)
        enc = quote(keyword, safe="")
        url = (self.host + "/search/" + enc + "/" + str(page) + "/") if page > 1 else (self.host + "/search/" + enc + "/")
        result = self._fetch_raw(url)
        if not 200 <= result["code"] < 400:
            return self._error_page(page, result, "搜索")
        items = self._parse_card_list(result["text"], False)
        return self._page_form([it["vod"] for it in items], page)

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7)),
        ]
        return "\n".join(lines)

    def _summary(self, desc, title, aid):
        block = self._brand_block()
        clean = clean_desc(desc)
        if clean:
            return block + "\n" + clean
        fallback = [
            "标题：" + title,
            "分类：",
            "片源：" + self.host,
            "编号：" + aid,
        ]
        return block + "\n" + "\n".join(fallback)

    def _detail_cover(self, html, aid):
        meta = re.search(
            r'<meta itemprop="image" content="([^"]+)"',
            html or "",
        )
        if meta and meta.group(1).strip():
            return self._format_poster(meta.group(1).strip())
        cards = self._parse_card_list(html, False)
        for card in cards:
            pic = card["vod"].get("vod_pic") or ""
            if card["aid"] == aid and pic and "/image/" in unquote(pic):
                return pic
        cover = ""
        m_cover = BANNER_FN_RE.search(html)
        if m_cover and m_cover.group(1):
            cover = m_cover.group(1).strip()
        if not cover:
            m_cover = LOADIMG_FN_RE.search(html)
            if m_cover and m_cover.group(1):
                cover = m_cover.group(1).strip()
        if not cover:
            m_cover = OG_IMAGE_RE.search(html)
            if m_cover and m_cover.group(1):
                cover = m_cover.group(1).strip()
        return self._format_poster(cover) if cover else ""

    def _detail(self, video_id):
        raw = str(video_id or "")
        is_feed = raw.startswith("feed@@")
        parts = raw.split("@@")
        ref_title = ""
        if is_feed:
            aid = parts[1] if len(parts) > 1 else ""
            if len(parts) > 2:
                ref_title = unquote(parts[2])
        elif len(parts) > 1:
            aid = parts[0]
            ref_title = unquote(parts[1])
        else:
            aid = raw
        aid = aid.strip("/")
        if not aid.isdigit():
            return {"list": [], "msg": "未找到该影片"}
        result = self._fetch_raw(self.host + "/archives/" + aid + "/")
        if result["code"] == 0:
            return {"list": [], "msg": "详情读取失败：网络错误"}
        if result["code"] == 404:
            return {"list": [], "msg": "未找到该影片"}
        if not 200 <= result["code"] < 400:
            return {"list": [], "msg": "详情读取失败：HTTP %s" % result["code"]}
        html = result["text"]
        title = ref_title if ref_title else ("热点爆料 " + aid)
        m_h1 = H1_RE.search(html)
        h1_text = ""
        if m_h1:
            h1_text = clean_title(m_h1.group(1))
            title = h1_text
        if "页面没有找到" in h1_text:
            return {"list": [], "msg": "未找到该影片"}
        desc = ""
        m_desc = DESC_RE.search(html)
        if m_desc:
            desc = m_desc.group(1).strip()
        poster = self._detail_cover(html, aid)
        if is_feed:
            vod = self._feed_detail(raw, aid, title, desc, poster)
            return {"list": [vod]}
        vod = self._normal_detail(raw, aid, title, desc, poster, html)
        if vod is None:
            return {"list": [], "msg": "未找到该影片"}
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        for video_id in ids:
            try:
                response = self._detail(str(video_id))
            except Exception as exc:
                return {"list": [], "msg": "详情读取失败：%s" % exc}
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "未找到该影片"}
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def _feed_detail(self, video_id, aid, title, desc, poster):
        episodes = []
        first_name = ("01 · " + title).replace("$", "_").replace("#", "_")
        first_value = json.dumps({"aid": aid, "feedFetch": 1}, ensure_ascii=False)
        episodes.append(first_name + "$" + first_value)
        pool = FEED_POOL[:]
        random.shuffle(pool)
        urls = []
        for sec in pool[:3]:
            r_page = random.randint(1, 3)
            if sec == "root_home":
                url = (self.host + "/page/" + str(r_page) + "/") if r_page > 1 else (self.host + "/")
            else:
                url = (self.host + "/category/" + sec + "/" + str(r_page) + "/") if r_page > 1 else (self.host + "/category/" + sec + "/")
            urls.append(url)
        pages = self._fetch_many(urls)
        targets = []
        seen = {aid}
        for sample_html in pages:
            if sample_html:
                for card in self._parse_card_list(sample_html, False):
                    card_aid = card["aid"]
                    if card_aid not in seen and card_aid != "139553":
                        seen.add(card_aid)
                        targets.append({"aid": card_aid, "title": card["title"]})
            if len(targets) >= 70:
                break
        random.shuffle(targets)
        for t in targets:
            seq = len(episodes) + 1
            seq_str = ("0" + str(seq)) if seq < 10 else str(seq)
            name = (seq_str + " · " + t["title"]).replace("$", "_").replace("#", "_")
            value = json.dumps({"aid": t["aid"], "feedFetch": 1}, ensure_ascii=False)
            episodes.append(name + "$" + value)
        vod = {
            "vod_id": video_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": "影视 | 连刷流 " + str(len(episodes)) + " 条",
            "vod_content": self._summary(desc, title, aid),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def _normal_detail(self, video_id, aid, title, desc, poster, html):
        episodes = self._episodes_from_html(html, "片段", aid)
        if not episodes:
            m_content = POST_CONTENT_RE.search(html)
            post_body = m_content.group(1) if m_content else html
            sub_tasks = []
            seen_sub = set()
            for m_sub in SUBLINK_RE.finditer(post_body):
                sub_id = m_sub.group(1).strip()
                if sub_id == aid or sub_id in seen_sub or sub_id == "139553":
                    continue
                seen_sub.add(sub_id)
                sub_title = clean_title(m_sub.group(2))
                if sub_title:
                    label = sub_title.replace("$", "").replace("#", "")[:22]
                else:
                    label = "TOP " + str(len(sub_tasks) + 1)
                sub_tasks.append({"id": sub_id, "label": label})
                if len(sub_tasks) >= 6:
                    break
            sub_urls = [self.host + "/archives/" + task["id"] + "/" for task in sub_tasks]
            sub_pages = self._fetch_many(sub_urls)
            for task, sub_html in zip(sub_tasks, sub_pages):
                if sub_html:
                    episodes.extend(self._episodes_from_html(sub_html, task["label"], task["id"]))
                if len(episodes) >= 10:
                    break
        if not episodes:
            return None
        if len(episodes) > 1:
            remarks = "影视 | 共" + str(len(episodes)) + "个片段"
        else:
            remarks = "影视 | 正片实录"
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": remarks,
            "vod_content": self._summary(desc, title, aid),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def _play_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        low = str(url or "").lower()
        has_suffix = False
        for suf in STREAM_SUFFIXES:
            if suf in low:
                has_suffix = True
                break
        if not has_suffix:
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Origin": self.host,
        }
        pid = id
        data = None
        try:
            parsed = json.loads(pid)
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = None
        if data is not None and data.get("playUrl"):
            return self._play_result(str(data["playUrl"]), headers)
        if data is not None and data.get("feedFetch"):
            aid = str(data.get("aid") or "")
            if not aid.isdigit():
                return {"parse": 0, "msg": "无效的播放标识"}
            result = self._fetch_raw(self.host + "/archives/" + aid + "/")
            if result["code"] == 0:
                return {"parse": 0, "msg": "播放解析失败：网络错误"}
            if result["code"] == 404:
                return {"parse": 0, "msg": "未找到该影片"}
            if not 200 <= result["code"] < 400:
                return {"parse": 0, "msg": "播放解析失败：HTTP %s" % result["code"]}
            page_html = result["text"]
            m_h1 = H1_RE.search(page_html)
            if m_h1 and "页面没有找到" in clean_title(m_h1.group(1)):
                return {"parse": 0, "msg": "未找到该影片"}
            urls = self._extract_video_urls(page_html)
            if urls:
                return self._play_result(urls[0], headers)
            for m_sub in SUBLINK_SIMPLE_RE.finditer(page_html):
                next_aid = m_sub.group(1)
                if next_aid != aid and next_aid != "139553":
                    sub_html = self._fetch(self.host + "/archives/" + next_aid + "/")
                    sub_urls = self._extract_video_urls(sub_html)
                    if sub_urls:
                        return self._play_result(sub_urls[0], headers)
            return {
                "parse": 1,
                "url": self.host + "/archives/" + aid + "/",
                "header": headers,
            }
        if isinstance(pid, str) and pid.startswith("http"):
            return self._play_result(pid, headers)
        return {"parse": 0, "msg": "无效的播放标识"}

