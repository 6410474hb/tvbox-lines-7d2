# 黑料网 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import base64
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

DEFAULT_HOST = "https://heiliao.com"
DEFAULT_PIC_CDN = "https://pic.hdhwqx.cn"
DEFAULT_IMG_WORKER = "https://chigua-img-proxy.yishengheqiu7679.workers.dev"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
BRAND_NAME = "黑料网"
PAGE_SIZE = 15
CARD_RATIO = 2.96
TIMEOUT_MS = 15000
AD_HASH = "8336b0b0b849e19984729790e6d2a7a0"

CATEGORIES = [
    ("feed_stream", "🔥 沉浸连刷"),
    ("root_home", "全部最新"),
    ("hlcg", "最新黑料"),
    ("jrrs", "今日热瓜"),
    ("jqrm", "热门黑料"),
    ("lsdg", "经典黑料"),
    ("xycg", "校园黑料"),
    ("ysdj", "成人短剧"),
    ("fczq", "反差专区"),
    ("whhl", "网红黑料"),
    ("mxcw", "明星丑闻"),
    ("mrds", "每日大赛"),
    ("ycsq", "原创社区"),
    ("djbl", "独家爆料"),
    ("yqby", "有求必应"),
    ("ttsq", "推特社区"),
    ("shxw", "社会新闻"),
    ("jqxs", "黑料小说"),
    ("thzq", "探花专区"),
    ("whhj", "网黄合集"),
    ("cpcd", "厕拍抄底"),
    ("gchl", "官场爆料"),
    ("qqqw", "全球奇闻"),
    ("ttzz", "成人动漫"),
    ("hlkt", "黑料课堂"),
    ("hlbg", "黑料爆改"),
    ("syzy", "深夜综艺"),
    ("sjb", "体育直播"),
    ("mrrb", "日榜黑料"),
    ("zbjx", "周榜精选"),
    ("ybrg", "月榜热瓜"),
]

FEED_POOL = [
    "hlcg",
    "jrrs",
    "jqrm",
    "xycg",
    "fczq",
    "whhl",
    "root_home",
    "mrds",
]

AD_KEYWORDS = [
    "重金求稿",
    "变现",
    "高价收购",
    "商务合作",
    "吃瓜导航",
    "我要投稿",
    "关于我们",
    "嫩模空降",
    "回家地址",
    "我要爆料",
    "赚钱福利",
    "加入我们",
    "使用帮助",
    "了解黑料",
    "用户协议",
    "隐私政策",
    "18 USC",
    "USC2257",
    "我要求瓜",
    "原创招募",
    "招募详情",
    "免责声明",
    "联系我们",
    "官方信息",
    "联系官方",
    "回家路",
    "常见问题",
    "现金红包",
    "APP下载",
    "发布页",
    "导航",
    "红包",
    "消息中心",
    "防走丢",
    "永久域名",
]
TITLE_BANNED = (
    "阅读更多",
    "查看全文",
    "点击查看完整爆料",
)
PIC_ATTRS = (
    "data-original",
    "data-src",
    "data-cover",
    "data-poster",
    "data-thumb",
    "data-bg",
    "data-image",
    "data-url",
    "src",
)

ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
FOOTER_RE = re.compile(r"<footer[\s\S]*?</footer>", re.I)
HEADER_RE = re.compile(r"<header[\s\S]*?</header>", re.I)
NAV_RE = re.compile(r"<nav[\s\S]*?</nav>", re.I)
LINK_RE = re.compile(r'<a[^>]+href=["\']([^"\']*/archives/(\d+)(?:\.html|/?)[^"\']*)["\'][^>]*>([\s\S]*?)</a>', re.I)
TITLE_ATTR_RE = re.compile(r'title=["\']([^"\']+)["\']', re.I)
ALT_ATTR_RE = re.compile(r'alt=["\']([^"\']+)["\']', re.I)
H_SLICE_RE = re.compile(r"<h[1-6][^>]*>([\s\S]*?)</h[1-6]>", re.I)
CLASS_TITLE_RE = re.compile(r'class=["\'][^"\']*(?:title|headline|name|video-item-title)[^"\']*["\'][^>]*>([\s\S]*?)</[^>]+>', re.I)
DATE_ITEMPROP_RE = re.compile(r'itemprop=["\']datePublished["\'][^>]+content=["\'](\d{4}-\d{2}-\d{2})', re.I)
DATE_MIX_RE = re.compile(r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2})")
QUOTED_IMG_RE = re.compile(r'[\"\'](https?://[^"\'\s<>]+\.(?:jpe?g|png|webp)[^"\'\s<>]*)[\"\']', re.I)
BG_URL_RE = re.compile(r'background(?:-image)?\s*:\s*url\((["\']?)([^"\')]+)\1\)', re.I)
REL_IMG_RE = re.compile(r'[\"\'](/(?:upload|image|hc)[^"\'\s<>]+\.(?:jpe?g|png|webp)[^"\'\s<>]*)[\"\']', re.I)
ARTICLE_VIDEOS_RE = re.compile(r'id=["\']article-videos["\'][^>]+data-url=(["\'])([\s\S]*?)\1', re.I)
DATA_URL_RE = re.compile(r'data-url=(["\'])([\s\S]*?)\1', re.I)
URL_SCAN_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
QUOTED_STREAM_RE = re.compile(r'[\"\'](https?:[\\/]+[^"\'\s]+\.(?:m3u8|mp4)[^"\'\s]*)[\"\']', re.I)
FINGERPRINT_RE = re.compile(r"(?:\.cn|\.cc|\.com|\.net|\.org|\.vip)(?::\d+)?(/[^?#]+)", re.I)
H1_POST_TITLE_RE = re.compile(r'<h1[^>]*class=["\'][^"\']*post-title[^"\']*["\'][^>]*>([\s\S]*?)</h1>', re.I)
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
OG_TITLE_RE = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']*)["\']', re.I)
TITLE_TAG_RE = re.compile(r"<title>([\s\S]*?)(?:-|\||_)", re.I)
DESC_RE = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', re.I)
OG_IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']*)["\']', re.I)
POST_BODY_RE = re.compile(r'<div[^>]+class=["\'][^"\']*(?:post-content|entry-content|article-content)[^"\']*["\'][^>]*>([\s\S]*?)(?:<div[^>]+class=["\'][^"\']*(?:post-footer|post-tags|comments)["\']|</article>)', re.I)
SUBLINK_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?(?:\.html)?["\'][^>]*>([\s\S]*?)</a>', re.I)
SUBLINK_SIMPLE_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)/?(?:\.html)?["\'][^>]*>', re.I)
DATA_PAGE_RE = re.compile(r'data-page=["\'](\d+)["\']', re.I)
PAGE_HREF_RE = re.compile(r"/page/(\d+)/")
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CRLF_TAB_RE = re.compile(r"[\r\n\t]+")
LEAD_JUNK_RE = re.compile(r"^[^<]*?>")
LEAD_CLASS_RE = re.compile(r'^class=["\'][^"\']*["\']\s*>?', re.I)
TRAILING_JUNK_RE = re.compile(r"[\s\]\}]+$")
NOISE_RES = [
    re.compile(r"热搜\s*HOT", re.I),
    re.compile(r"HOT", re.I),
    re.compile(r"置顶", re.I),
    re.compile(r"独家", re.I),
    re.compile(r"NEW", re.I),
    re.compile(r"吃瓜\s*HOT", re.I),
    re.compile(r"爆料\s*HOT", re.I),
    re.compile(r"^热\s*", re.I),
    re.compile(r"^置顶\s*", re.I),
]


def clean_title(raw):
    if not raw:
        return ""
    t = str(raw)
    t = LEAD_JUNK_RE.sub("", t, count=1)
    t = TAG_RE.sub("", t)
    t = LEAD_CLASS_RE.sub("", t, count=1)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#39;", "'")
    t = CRLF_TAB_RE.sub(" ", t)
    t = WS_RE.sub(" ", t).strip()
    for noise in NOISE_RES:
        t = noise.sub("", t)
    return t.strip()


def clean_stream_url(raw):
    if not raw:
        return ""
    clean = str(raw)
    clean = clean.replace("\\u0068ttps", "https").replace("\\u0068ttp", "http")
    clean = clean.replace("\\/", "/")
    clean = clean.replace("&quot;", "").replace("'", "").replace('"', "")
    clean = clean.strip()
    clean = TRAILING_JUNK_RE.sub("", clean)
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


def clean_content_text(value):
    return str(value or "").replace("导演", "")


def encode_episode(payload):
    raw = json.dumps(payload, ensure_ascii=False)
    encoded = base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")
    return encoded.rstrip("=")


def decode_episode(raw):
    text = str(raw or "").strip()
    if not text:
        return None
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except Exception:
            return None
        if isinstance(payload, dict):
            return payload
        return None
    padded = text + "=" * (-len(text) % 4)
    try:
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(decoded.decode("utf-8"))
    except Exception:
        return None
    if isinstance(payload, dict):
        return payload
    return None


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self.img_worker = DEFAULT_IMG_WORKER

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
        if not low:
            return False
        bad_marks = (
            "sample.mp4",
            "preview.mp4",
            "trailer.mp4",
            "native-ad",
        )
        for mark in bad_marks:
            if mark in low:
                return False
        good_marks = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".avi",
            ".ts",
            ".mpd",
        )
        for mark in good_marks:
            if mark in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def _fetch_once(self, url, referer=None):
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        try:
            resp = self.net.req(
                url,
                {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                },
            )
        except Exception as exc:
            return 0, "", str(exc)
        if resp.get("error"):
            return 0, "", str(resp.get("error"))
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        resp_headers = resp.get("headers") or {}
        encoding = ""
        if isinstance(resp_headers, dict):
            encoding = resp_headers.get("Content-Encoding", "") or ""
            if isinstance(encoding, list):
                encoding = encoding[0] if encoding else ""
        if raw.startswith(b"\x1f\x8b") or encoding == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        elif encoding == "deflate":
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
        return code, text, ""

    def _fetch2(self, url, referer=None):
        target = url
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.host + target
        code, text, err = self._fetch_once(target, referer)
        if text:
            return code, text, ""
        if code == 0 and target.startswith("https://"):
            code2, text2, err2 = self._fetch_once("http://" + target[8:], referer)
            if text2:
                return code2, text2, ""
            return code2, text2, err2 or err
        return code, text, err

    def _fetch(self, url, referer=None):
        code, text, err = self._fetch2(url, referer)
        return text

    def _fetch_archives2(self, aid, referer=None):
        code, html, err = self._fetch2(self.host + "/archives/" + aid + "/", referer)
        if code == 200 and html:
            return html, self.host + "/archives/" + aid + "/"
        if code == 404:
            raise LookupError("未找到该影片")
        code2, html2, err2 = self._fetch2(self.host + "/archives/" + aid + ".html", referer)
        if code2 == 200 and html2:
            return html2, self.host + "/archives/" + aid + ".html"
        if code2 == 404:
            raise LookupError("未找到该影片")
        if code == 0 and code2 == 0:
            raise RuntimeError("详情请求失败：%s" % (err2 or err or "network error"))
        raise RuntimeError("详情请求失败：HTTP %s" % (code2 or code))

    def _fetch_archives(self, aid, referer=None):
        try:
            html, detail_url = self._fetch_archives2(aid, referer)
            return html
        except LookupError:
            return ""
        except RuntimeError:
            return ""

    def _format_img_url(self, raw_pic):
        if not raw_pic:
            return ""
        p = str(raw_pic).strip()
        if p[:1] in ("'", '"'):
            p = p[1:]
        if p[-1:] in ("'", '"'):
            p = p[:-1]
        if p.startswith("//"):
            clean = "https:" + p
        elif p.startswith("http://") or p.startswith("https://"):
            clean = p
        elif p.startswith(
            (
                "/upload",
                "upload",
                "/image",
                "image",
                "/hc",
                "hc",
            )
        ):
            if not p.startswith("/"):
                p = "/" + p
            clean = DEFAULT_PIC_CDN + p
        elif p.startswith("/"):
            clean = self.host + p
        else:
            clean = p
        return self.img_worker + "?url=" + quote(clean, safe="")

    def _extract_card_pic(self, block):
        for m in QUOTED_IMG_RE.finditer(block):
            cand = m.group(1).strip()
            low = cand.lower()
            if "logo" not in low and "avatar" not in low and "icon" not in low and "placeholder" not in low:
                return cand
        m_bg = BG_URL_RE.search(block)
        if m_bg:
            cand_bg = m_bg.group(2).strip()
            low_bg = cand_bg.lower()
            if "logo" not in low_bg and "avatar" not in low_bg and "placeholder" not in low_bg and ".svg" not in low_bg:
                return cand_bg
        m_rel = REL_IMG_RE.search(block)
        if m_rel:
            return DEFAULT_PIC_CDN + m_rel.group(1).strip()
        for attr in PIC_ATTRS:
            m_attr = re.search(attr + r'=["\']([^"\']+)["\']', block, re.I)
            if m_attr:
                cand_attr = m_attr.group(1).strip()
                low_attr = cand_attr.lower()
                if cand_attr and "logo" not in low_attr and "placeholder" not in low_attr and ".svg" not in low_attr and not low_attr.startswith("data:"):
                    return cand_attr
        return ""

    def _parse_cards(self, html_text, is_feed):
        items = []
        seen = set()
        clean = ASIDE_RE.sub("", str(html_text or ""))
        clean = FOOTER_RE.sub("", clean)
        clean = HEADER_RE.sub("", clean)
        clean = NAV_RE.sub("", clean)
        for m in LINK_RE.finditer(clean):
            aid = m.group(2).strip()
            if aid in seen or aid == "139553":
                continue
            full_anchor = m.group(0)
            inner = m.group(3)
            best_title = ""
            m_t = TITLE_ATTR_RE.search(full_anchor)
            if m_t:
                cand = clean_title(m_t.group(1))
                if len(cand) >= 4:
                    best_title = cand
            if not best_title:
                m_a = ALT_ATTR_RE.search(full_anchor)
                if m_a:
                    cand = clean_title(m_a.group(1))
                    if len(cand) >= 4:
                        best_title = cand
            if not best_title:
                cand = clean_title(inner)
                if len(cand) >= 4 and cand not in TITLE_BANNED:
                    best_title = cand
            slice_block = clean[m.start():m.start() + 800]
            if not best_title:
                m_h = H_SLICE_RE.search(slice_block)
                if m_h:
                    cand = clean_title(m_h.group(1))
                    if len(cand) >= 4:
                        best_title = cand
            if not best_title:
                m_c = CLASS_TITLE_RE.search(slice_block)
                if m_c:
                    cand = clean_title(m_c.group(1))
                    if len(cand) >= 4:
                        best_title = cand
            if not best_title or len(best_title) < 4:
                continue
            if any(word in best_title for word in AD_KEYWORDS):
                continue
            pic = self._extract_card_pic(full_anchor)
            if not pic:
                pic = self._extract_card_pic(slice_block)
            post_date = ""
            m_dt = DATE_ITEMPROP_RE.search(slice_block)
            if m_dt:
                post_date = m_dt.group(1).strip()
            else:
                m_mix = DATE_MIX_RE.search(slice_block)
                if m_mix:
                    post_date = m_mix.group(1).replace("年", "-").replace("月", "-")
                    if post_date.endswith("日"):
                        post_date = post_date[:-1]
                    post_date = post_date.strip()
            seen.add(aid)
            if is_feed:
                remarks = "影视 | 连刷起播"
                vod_id = "feed@@" + aid + "@@" + quote(best_title, safe="")
            else:
                remarks = "影视 | " + (post_date if post_date else "现场实录")
                vod_id = aid + "@@" + quote(best_title, safe="")
            items.append(
                {
                    "aid": aid,
                    "title": best_title,
                    "vod": {
                        "vod_id": vod_id,
                        "vod_name": best_title,
                        "vod_pic": self._format_img_url(pic),
                        "vod_remarks": remarks,
                        "style": {
                            "type": "rect",
                            "ratio": CARD_RATIO,
                        },
                    },
                }
            )
        return items

    def _extract_streams(self, html_content):
        html_content = html_content or ""
        raw_candidates = []

        m_cont = ARTICLE_VIDEOS_RE.search(html_content) or DATA_URL_RE.search(html_content)
        if m_cont:
            raw_val = m_cont.group(2).strip().replace("&quot;", '"')
            if raw_val.startswith("["):
                try:
                    arr = json.loads(raw_val)
                    if isinstance(arr, list):
                        for el in arr:
                            if isinstance(el, str):
                                raw_candidates.append(el)
                            elif isinstance(el, (int, float)):
                                raw_candidates.append(str(el))
                except Exception:
                    raw_candidates.extend(URL_SCAN_RE.findall(raw_val))
            elif raw_val:
                raw_candidates.append(raw_val)

        if not raw_candidates:
            for m in QUOTED_STREAM_RE.finditer(html_content):
                raw_candidates.append(m.group(1))

        pool = []
        seen_fp = set()
        for cand in raw_candidates:
            c = clean_stream_url(cand)
            if not c or AD_HASH in c:
                continue
            m_fp = FINGERPRINT_RE.search(c)
            if m_fp:
                fingerprint = m_fp.group(1).lower()
            else:
                fingerprint = c.split("?")[0].lower()
            if fingerprint in seen_fp:
                continue
            seen_fp.add(fingerprint)
            pool.append(c)
        return pool

    def _extract_page_title(self, html, default_name):
        if not html:
            return default_name
        m = H1_POST_TITLE_RE.search(html) or H1_RE.search(html) or OG_TITLE_RE.search(html) or TITLE_TAG_RE.search(html)
        if m and m.group(1):
            t = clean_title(m.group(1))
            if t and len(t) >= 2 and "点击查看完整爆料" not in t:
                return t
        return default_name

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATEGORIES:
            classes.append(
                {
                    "type_id": cid,
                    "type_name": cname,
                }
            )
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        html = self._fetch(self.host + "/")
        items = self._parse_cards(html, False)[:18]
        return {
            "list": [it["vod"] for it in items],
        }

    def _exact_pagecount(self, html_text):
        pages = []
        for m in DATA_PAGE_RE.finditer(html_text or ""):
            try:
                pages.append(int(m.group(1)))
            except Exception:
                pass
        for m in PAGE_HREF_RE.finditer(html_text or ""):
            try:
                pages.append(int(m.group(1)))
            except Exception:
                pass
        if not pages:
            return None
        return max(pages)

    def _page_form(self, items, page, pagecount_exact=None):
        if pagecount_exact:
            pagecount = pagecount_exact
        elif items:
            pagecount = page + 1
        else:
            pagecount = page if page > 1 else 1
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if str(pg).isdigit() else 1
        if page < 1:
            page = 1
        cid = str(tid or "").strip("/")
        if not cid:
            cid = "feed_stream"
        is_feed = cid == "feed_stream"
        if is_feed or cid == "root_home":
            urls = [(self.host + "/page/" + str(page) + "/")] if page > 1 else [self.host + "/"]
        else:
            if page > 1:
                urls = [
                    self.host + "/" + cid + "/page/" + str(page) + "/",
                    self.host + "/" + cid + "/?page=" + str(page),
                ]
            else:
                urls = [
                    self.host + "/" + cid + "/",
                    self.host + "/" + cid,
                ]
        items = []
        pagecount_exact = None
        for url in urls:
            html = self._fetch(url)
            if html:
                items = self._parse_cards(html, is_feed)
                if items:
                    pagecount_exact = self._exact_pagecount(html)
                    break
        if is_feed and items:
            random.shuffle(items)
        return self._page_form([it["vod"] for it in items], page, pagecount_exact)

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() else 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        enc = quote(keyword, safe="")
        url = (self.host + "/search/" + enc + "/page/" + str(page) + "/") if page > 1 else (self.host + "/search/" + enc + "/")
        html = self._fetch(url)
        items = self._parse_cards(html, False)
        return self._page_form([it["vod"] for it in items], page, self._exact_pagecount(html))

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]
        return "\n".join(lines)

    def _summary(self, desc, title, aid, related_titles):
        block = self._brand_block()
        clean_desc = ""
        if desc:
            kept = []
            for line in str(desc).splitlines():
                if "导演" in line:
                    continue
                kept.append(line)
            clean_desc = "\n".join(kept).strip()
            clean_desc = clean_desc.replace("导演", "")
        if clean_desc:
            return block + "\n" + clean_desc
        fallback = [
            "标题：" + clean_content_text(title),
            "分类：",
            "片源：" + self.host,
            "编号：" + aid,
        ]
        if related_titles:
            clean_rels = []
            for rel_title in related_titles[:6]:
                clean_rels.append(clean_content_text(rel_title))
            fallback.append("相关推荐：" + "、".join(clean_rels))
        return block + "\n" + "\n".join(fallback)

    def _related_titles(self, html, aid):
        titles = []
        seen = set()
        seen.add(aid)
        for m in SUBLINK_RE.finditer(html or ""):
            sub_id = m.group(1).strip()
            if sub_id in seen or sub_id == "139553":
                continue
            label = clean_title(m.group(2))
            label = label.replace("点击查看完整版", "").strip()
            label = label.replace("点击查看完整爆料", "").strip()
            if not label or len(label) < 4:
                continue
            if label.startswith("上一篇") or label.startswith("下一篇"):
                continue
            if any(word in label for word in AD_KEYWORDS):
                continue
            seen.add(sub_id)
            titles.append(label)
            if len(titles) >= 6:
                break
        return titles

    def _detail(self, raw_id):
        raw = str(raw_id or "")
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
        if aid.lower().endswith(".html"):
            aid = aid[:-5]
        if not aid:
            raise LookupError("未找到该影片")

        html, detail_url = self._fetch_archives2(aid)

        title = ref_title
        if not title:
            title = self._extract_page_title(html, "热点爆料 " + aid)

        desc = ""
        m_desc = DESC_RE.search(html)
        if m_desc:
            desc = m_desc.group(1).strip()

        cover = self._extract_card_pic(html)
        if not cover:
            m_pic = OG_IMAGE_RE.search(html)
            if m_pic and "placeholder" not in m_pic.group(1):
                cover = m_pic.group(1).strip()
        poster = self._format_img_url(cover) if cover else ""
        related_titles = self._related_titles(html, aid)

        if is_feed:
            vod = self._feed_detail(aid, title, desc, poster, raw)
        else:
            vod = self._normal_detail(aid, title, desc, poster, html, detail_url, raw, related_titles)
        return {
            "list": [vod],
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        try:
            responses = []
            for video_id in ids:
                responses.append(self._detail(video_id))
        except LookupError as exc:
            return {
                "list": [],
                "msg": str(exc),
            }
        except RuntimeError as exc:
            return {
                "list": [],
                "msg": str(exc),
            }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _feed_detail(self, aid, title, desc, poster, raw_id):
        episode_strs = []
        first_name = ("01 · " + title).replace("$", "_").replace("#", "_")
        episode_strs.append(
            first_name
            + "$"
            + encode_episode(
                {
                    "aid": aid,
                    "feedFetch": 1,
                }
            )
        )

        pool = FEED_POOL[:]
        random.shuffle(pool)
        targets = []
        seen = {aid}
        for sec in pool[:3]:
            r_page = random.randint(1, 3)
            if sec == "root_home":
                url = (self.host + "/page/" + str(r_page) + "/") if r_page > 1 else (self.host + "/")
            else:
                url = (self.host + "/" + sec + "/page/" + str(r_page) + "/") if r_page > 1 else (self.host + "/" + sec + "/")
            sample_html = self._fetch(url)
            if sample_html:
                for card in self._parse_cards(sample_html, False):
                    card_aid = card["aid"]
                    if card_aid not in seen and card_aid != "139553":
                        seen.add(card_aid)
                        targets.append(
                            {
                                "aid": card_aid,
                                "title": card["title"],
                            }
                        )
            if len(targets) >= 70:
                break

        random.shuffle(targets)
        for t in targets:
            seq = len(episode_strs) + 1
            seq_str = ("0" + str(seq)) if seq < 10 else str(seq)
            name = (seq_str + " · " + t["title"]).replace("$", "_").replace("#", "_")
            episode_strs.append(
                name
                + "$"
                + encode_episode(
                    {
                        "aid": t["aid"],
                        "feedFetch": 1,
                    }
                )
            )

        related_titles = []
        for t in targets[:6]:
            related_titles.append(t["title"])
        vod = {
            "vod_id": raw_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": "影视 | 连刷流 " + str(len(episode_strs)) + " 条",
            "vod_content": self._summary(desc, title, aid, related_titles),
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episode_strs),
        }
        return vod

    def _normal_detail(self, aid, title, desc, poster, html, detail_url, raw_id, related_titles):
        episodes = []
        streams = self._extract_streams(html)
        for i, u in enumerate(streams):
            num = i + 1
            name = "正片 " + (("0" + str(num)) if num <= 9 else str(num))
            name = name.replace("$", "_").replace("#", "_")
            episodes.append(
                {
                    "name": name,
                    "value": encode_episode(
                        {
                            "mediaUrl": u,
                            "aid": aid,
                        }
                    ),
                }
            )

        if not episodes:
            m_body = POST_BODY_RE.search(html)
            post_body = m_body.group(1) if m_body else html
            sub_tasks = []
            seen_sub = set()
            for m_sub in SUBLINK_RE.finditer(post_body):
                sub_id = m_sub.group(1).strip()
                if not sub_id or sub_id == aid or sub_id in seen_sub or sub_id == "139553":
                    continue
                seen_sub.add(sub_id)
                label = clean_title(m_sub.group(2))
                if not label or label == "点击查看完整爆料":
                    label = "黑料正片 " + sub_id
                sub_tasks.append(
                    {
                        "id": sub_id,
                        "label": label,
                    }
                )
                if len(sub_tasks) >= 25:
                    break
            for task in sub_tasks:
                try:
                    sub_html = self._fetch_archives(task["id"], referer=detail_url)
                    if sub_html:
                        real_title = self._extract_page_title(sub_html, task["label"])
                        sub_streams = self._extract_streams(sub_html)
                        for si, su in enumerate(sub_streams):
                            ep_title = real_title
                            if len(sub_streams) > 1:
                                ep_title = ep_title + " P" + str(si + 1)
                            ep_title = ep_title.replace("$", "_").replace("#", "_")
                            episodes.append(
                                {
                                    "name": ep_title,
                                    "value": encode_episode(
                                        {
                                            "mediaUrl": su,
                                            "aid": task["id"],
                                        }
                                    ),
                                }
                            )
                except Exception:
                    pass

        if not episodes:
            raise RuntimeError("未解析到播放地址")

        ep_strs = [ep["name"] + "$" + ep["value"] for ep in episodes]
        remarks = ("影视 | 共" + str(len(episodes)) + "段") if episodes else "影视 | 现场实录"
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": remarks,
            "vod_content": self._summary(desc, title, aid, related_titles),
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(ep_strs),
        }
        return vod

    def _direct_result(self, stream_url):
        result = {
            "parse": 0,
            "url": stream_url,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Origin": self.host,
            },
        }
        if ".m3u8" not in stream_url.lower():
            result["format"] = "hls"
        return result

    def _fail_result(self, msg):
        return {
            "parse": 0,
            "url": "",
            "msg": msg,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Origin": self.host,
            },
        }

    def playerContent(self, flag, pid, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        data = decode_episode(pid)

        if data is not None and data.get("feedFetch"):
            aid = str(data.get("aid") or "")
            page_html = self._fetch_archives(aid)
            if not page_html:
                return self._fail_result("播放页请求失败")
            streams = self._extract_streams(page_html)
            if streams:
                return self._direct_result(streams[0])
            for m_sub in SUBLINK_SIMPLE_RE.finditer(page_html):
                next_aid = m_sub.group(1)
                if next_aid != aid and next_aid != "139553":
                    sub_html = self._fetch(self.host + "/archives/" + next_aid + "/")
                    if sub_html:
                        sub_streams = self._extract_streams(sub_html)
                        if sub_streams:
                            return self._direct_result(sub_streams[0])
            return self._fail_result("未解析到播放地址")

        if data is not None and data.get("mediaUrl"):
            return self._direct_result(str(data["mediaUrl"]))

        if isinstance(pid, str) and pid.startswith("http"):
            low = pid.lower()
            if ".m3u8" in low or ".mp4" in low:
                return self._direct_result(pid)
            page_html = self._fetch(pid)
            streams = self._extract_streams(page_html)
            if streams:
                return self._direct_result(streams[0])
            return self._fail_result("未解析到播放地址")

        return self._fail_result("未找到播放地址")

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {
            "msg": "ok",
        }

    def destroy(self):
        return None

