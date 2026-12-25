# 今日看料 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import base64
import gzip
import json
import random
import re
import zlib
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://kanliao19.one"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PAGE_SIZE = 25
PIC_RATIO = 2.03
TIMEOUT_MS = 8000
AD_HASH = "8336b0b0b849e19984729790e6d2a7a0"
NOT_FOUND_MARK = "页面没有找到"
NOT_FOUND_MSG = "未找到该影片"
NET_FAIL_MSG = "网络请求失败，请稍后重试"
AID_BLACKLIST = ("10267", "139553")
PINNED_AID = "43176"
PIC_BAD_MARKS = ("/system/", ".gif", "gxg3rjt15z.com", "jingcaitu8.com")
JUMP_XOR_KEY = "u#X0r6t3!@"

CATEGORIES = [
    ("feed_stream", "🔥 沉浸连刷"),
    ("root_home", "全部最新"),
    ("rdgz", "热点关注"),
    ("dy", "抖音"),
    ("ks", "快手"),
    ("douyu", "斗鱼"),
    ("hy", "虎牙"),
    ("hj", "花椒"),
    ("tt", "推特"),
    ("xb", "X播"),
    ("xsp", "小视频"),
    ("wh", "网红"),
    ("asmr", "ASMR"),
]

FEED_POOL = ["rdgz", "dy", "ks", "xsp", "wh", "asmr", "root_home"]

AD_KEYWORDS = [
    "视频无法播放",
    "修改DNS",
    "DNS设置",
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
    "優先投放區",
    "优先投放",
    "首单包赔",
    "娱乐城",
    "返水",
    "注册送",
    "开元",
    "真人视讯",
    "PG电子",
    "彩金",
    "威尼斯",
]
TITLE_JUNK = ("loadBannerDirect", "post-card", "script")
PIC_ATTRS = (
    "z-bg-loader-url",
    "x-bg-loader-url",
    "data-banner",
    "data-src",
    "data-original",
    "data-bg",
    "data-thumb",
    "data-cover",
    "src",
)

ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
FOOTER_RE = re.compile(r"<footer[\s\S]*?</footer>", re.I)
HEADER_RE = re.compile(r"<header[\s\S]*?</header>", re.I)
NAV_RE = re.compile(r"<nav[\s\S]*?</nav>", re.I)
BANNER_MAP_RE = re.compile(r"loadBannerDirect\(['\"]([^'\"]+)['\"]\s*,\s*['\"][^'\"]*['\"]\s*,\s*document\.querySelector\(['\"]#post-card-(\d+)['\"]\)")
CARD_START_RE = re.compile(r'<div[^>]+id=["\']post-card-(\d+)["\']', re.I)
H2_CARD_TITLE_RE = re.compile(r'<h2[^>]*class=["\'][^"\']*post-card-title[^"\']*["\'][^>]*>([\s\S]*?)</h2>', re.I)
H_HEADLINE_RE = re.compile(r'<h[1-6][^>]*itemprop=["\']headline["\'][^>]*>([\s\S]*?)</h[1-6]>', re.I)
H2_ANY_RE = re.compile(r"<h2[^>]*>([\s\S]*?)</h2>", re.I)
DIV_STRIP_RE = re.compile(r"<div[\s\S]*?</div>", re.I)
DATE_ITEMPROP_RE = re.compile(r'itemprop=["\']datePublished["\'][^>]+content=["\'](\d{4}-\d{2}-\d{2})', re.I)
DATE_MIX_RE = re.compile(r"(\d{4}[-/年]\d{1,2}[-/月]\d{1,2})")
DATE_DASH_RE = re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})")
BANNER_FN_RE = re.compile(r"loadBannerDirect\s*\(\s*['\"]([^'\"]+)['\"]")
QUOTED_IMG_RE = re.compile(r'["\'](https?://[^"\']+\.(?:jpe?g|png|webp)[^"\']*)["\']', re.I)
BG_URL_RE = re.compile(r'background(?:-image)?\s*:\s*url\(["\']?([^"\')]+)["\']?\)', re.I)
FALLBACK_ANCHOR_RE = re.compile(r'<a[^>]+href=["\'](?:https?://[^/]+)?/archives/(\d+)(?:\.html|/?)[^"\']*["\'][^>]*>([\s\S]*?)</a>', re.I)
TITLE_ATTR_RE = re.compile(r'title=["\']([^"\']+)["\']', re.I)
ARTICLE_VIDEOS_RE = re.compile(r'id=["\']article-videos["\'][^>]+data-url=(["\'])([\s\S]*?)\1', re.I)
DATA_URL_RE = re.compile(r'data-url=(["\'])([\s\S]*?)\1', re.I)
URL_SCAN_RE = re.compile(r"https?://[^\s\"'<>]+", re.I)
DATACONFIG_RE = re.compile(r"data-config=([\"'])([\s\S]*?)\1")
CFG_URL_RE = re.compile(r'["\']url["\']\s*:\s*["\']([^"\']+)["\']', re.I)
VIDEO_TAG_RE = re.compile(r"<video[^>]+>", re.I)
VIDEO_SRC_RE = re.compile(r'(?:data-hls-src|data-src|src)=["\']([^"\']+)["\']', re.I)
QUOTED_STREAM_RE = re.compile(r'["\'](https?:[\\/]+[^"\']+\.(?:m3u8|mp4)[^"\']*)["\']', re.I)
FINGERPRINT_RE = re.compile(r"(?:\.cn|\.cc|\.com|\.net|\.org|\.vip)(?::\d+)?(/[^?#]+)", re.I)
H1_POST_TITLE_RE = re.compile(r'<h1[^>]*class=["\'][^"\']*post-title[^"\']*["\'][^>]*>([\s\S]*?)</h1>', re.I)
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
OG_TITLE_RE = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']*)["\']', re.I)
TITLE_TAG_RE = re.compile(r"<title>([\s\S]*?)(?:-|\||_)", re.I)
DESC_RE = re.compile(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', re.I)
OG_IMAGE_RE = re.compile(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']*)["\']', re.I)
TAG_RE = re.compile(r"<[^>]+>")
WS_RE = re.compile(r"\s+")
CRLF_TAB_RE = re.compile(r"[\r\n\t]+")
LEAD_JUNK_RE = re.compile(r"^[^<]*?>")
LEAD_CLASS_RE = re.compile(r'^class=["\'][^"\']*["\']\s*>?', re.I)
TRAILING_JUNK_RE = re.compile(r"[\s\]\}]+$")
PAGE_NAV_RE = re.compile(r'class=["\']page-navigator["\']([\s\S]{0,3000})', re.I)
PAGE_LINK_NUM_RE = re.compile(r'/(\d+)/?["\']')
JUMP_BASE_RE = re.compile(r"atob\('([^']+)'\)")
JUMP_SIG_RE = re.compile(r"&e=(\d+)&n=([0-9a-fA-F]+)&sig=([0-9a-fA-F]+)")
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


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.host = DEFAULT_HOST

    def init(self, extend=""):
        host = ""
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
                except Exception:
                    pass
        elif isinstance(ext, dict):
            host = str(ext.get("host") or "")
        if host.startswith("http"):
            self.host = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _headers(self, referer):
        return {
            "User-Agent": UA,
            "Referer": referer if referer else (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }

    def _decompress(self, raw, headers):
        enc = ""
        if isinstance(headers, dict):
            for key in headers:
                if str(key).lower() == "content-encoding":
                    value = headers[key]
                    if isinstance(value, list):
                        value = value[0] if value else ""
                    enc = str(value or "")
                    break
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                return gzip.decompress(raw)
            except Exception:
                return raw
        if enc == "deflate":
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    return raw
        return raw

    def _fetch_result(self, url, referer=None):
        target = url
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.host + target
        text, code, err = self._req_once(target, referer)
        if err and target.startswith("https://"):
            text, code, err = self._req_once("http://" + target[8:], referer)
        return text, code, err

    def _req_once(self, url, referer=None):
        try:
            resp = self.net.req(url, {
                "headers": self._headers(referer),
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception as exc:
            return "", 0, str(exc)
        if resp.get("error"):
            return "", 0, str(resp.get("error"))
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = self._decompress(raw, resp.get("headers") or {})
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("latin1", errors="ignore")
        return text, code, ""

    def _fetch(self, url, referer=None):
        text, code, err = self._fetch_result(url, referer)
        if err:
            return ""
        if 200 <= code < 400 and text:
            return text
        return ""

    def _jump_target(self, html, aid):
        base_m = JUMP_BASE_RE.search(html or "")
        sig_m = JUMP_SIG_RE.search(html or "")
        if not base_m or not sig_m:
            return ""
        try:
            base = base64.b64decode(base_m.group(1)).decode("utf-8")
        except Exception:
            return ""
        if not base.startswith("http"):
            return ""
        host_name = self.host.split("://")[-1].split("/")[0]
        xored = "".join(chr(ord(c) ^ ord(JUMP_XOR_KEY[i % len(JUMP_XOR_KEY)])) for i, c in enumerate(host_name))
        hostname_param = base64.b64encode(xored.encode("latin1")).decode("ascii")
        path_param = "/archives/" + aid + "/"
        target = base + "?hostname=" + quote(hostname_param, safe="")
        target += "&888=" + quote(path_param, safe="")
        target += "&e=" + sig_m.group(1)
        target += "&n=" + sig_m.group(2)
        target += "&sig=" + sig_m.group(3)
        return target

    def _fetch_detail_html(self, aid):
        html, code, err = self._fetch_result(self.host + "/archives/" + aid + "/")
        if err:
            return "", NET_FAIL_MSG
        if code == 404 or NOT_FOUND_MARK in html:
            return "", NOT_FOUND_MSG
        if html and "atob(" in html and "location.replace" in html:
            target = self._jump_target(html, aid)
            if not target:
                return "", NET_FAIL_MSG
            html2, code2, err2 = self._fetch_result(target, self.host + "/archives/" + aid + "/")
            if err2 or not html2:
                return "", NET_FAIL_MSG
            if code2 == 404 or NOT_FOUND_MARK in html2:
                return "", NOT_FOUND_MSG
            return html2, ""
        if not html:
            return "", NET_FAIL_MSG
        return html, ""

    def _format_img_url(self, raw_pic):
        if not raw_pic:
            return ""
        p = str(raw_pic).strip()
        if p[:1] in ("'", '"'):
            p = p[1:]
        if p[-1:] in ("'", '"'):
            p = p[:-1]
        if p.startswith("//"):
            p = "https:" + p
        elif p.startswith("http://") or p.startswith("https://"):
            pass
        elif p.startswith("/"):
            p = self.host + p
        else:
            p = self.host + "/" + p
        try:
            return self.proxyUrl({
                "type": "img",
                "url": p,
            })
        except Exception:
            return p

    def _extract_card_pic(self, block, banner_map, aid):
        if aid and banner_map and banner_map.get(aid):
            return banner_map[aid]
        m = BANNER_FN_RE.search(block)
        if m and m.group(1) and "home-cover-placeholder" not in m.group(1):
            return m.group(1).strip()
        for attr in PIC_ATTRS:
            m_attr = re.search(attr + r'=["\']([^"\']+)["\']', block, re.I)
            if m_attr:
                cand = m_attr.group(1).strip()
                low = cand.lower()
                if cand and "home-cover-placeholder" not in low and "logo" not in low and "placeholder" not in low and ".svg" not in low and not low.startswith("data:"):
                    return cand
        for m_img in QUOTED_IMG_RE.finditer(block):
            cand = m_img.group(1).strip()
            low = cand.lower()
            if "logo" not in low and "avatar" not in low and "icon" not in low and "placeholder" not in low:
                return cand
        m_bg = BG_URL_RE.search(block)
        if m_bg:
            cand_bg = m_bg.group(1).strip()
            low_bg = cand_bg.lower()
            if "logo" not in low_bg and "placeholder" not in low_bg and ".svg" not in low_bg:
                return cand_bg
        return ""

    def _parse_cards(self, html_text, is_feed, page=1):
        items = []
        seen = set()
        clean = ASIDE_RE.sub("", str(html_text or ""))
        clean = FOOTER_RE.sub("", clean)
        clean = HEADER_RE.sub("", clean)
        clean = NAV_RE.sub("", clean)
        banner_map = {}
        for m in BANNER_MAP_RE.finditer(clean):
            if "home-cover-placeholder" not in m.group(1):
                banner_map[m.group(2)] = m.group(1)
        for m in CARD_START_RE.finditer(clean):
            aid = m.group(1).strip()
            if aid in seen or aid in AID_BLACKLIST:
                continue
            if page > 1 and aid == PINNED_AID:
                continue
            block = clean[m.start():m.start() + 3500]
            title = ""
            m_title = H2_CARD_TITLE_RE.search(block) or H_HEADLINE_RE.search(block) or H2_ANY_RE.search(block)
            if m_title:
                inner = DIV_STRIP_RE.sub("", m_title.group(1))
                title = clean_title(inner)
            if not title or len(title) < 4:
                continue
            if any(word in title for word in AD_KEYWORDS):
                continue
            if any(junk in title for junk in TITLE_JUNK):
                continue
            pic = self._extract_card_pic(block, banner_map, aid)
            if not pic:
                continue
            low_pic = pic.lower()
            if any(mark in low_pic for mark in PIC_BAD_MARKS):
                continue
            post_date = ""
            m_dt = DATE_ITEMPROP_RE.search(block)
            if m_dt:
                post_date = m_dt.group(1).strip()
            else:
                m_mix = DATE_MIX_RE.search(block)
                if m_mix:
                    post_date = m_mix.group(1).replace("年", "-").replace("月", "-")
                    if post_date.endswith("日"):
                        post_date = post_date[:-1]
                    post_date = post_date.strip()
                else:
                    m_dash = DATE_DASH_RE.search(block)
                    if m_dash:
                        post_date = m_dash.group(1).strip()
            seen.add(aid)
            if is_feed:
                remarks = "影视 | 连刷起播"
                vod_id = "feed@@" + aid + "@@" + quote(title, safe="")
            else:
                remarks = "影视 | " + (post_date if post_date else "现场实录")
                vod_id = aid + "@@" + quote(title, safe="")
            items.append({
                "aid": aid,
                "title": title,
                "vod": {
                    "vod_id": vod_id,
                    "vod_name": title,
                    "vod_pic": self._format_img_url(pic),
                    "vod_remarks": remarks,
                    "style": {
                        "type": "rect",
                        "ratio": PIC_RATIO,
                    },
                },
            })
        if not items:
            for m in FALLBACK_ANCHOR_RE.finditer(clean):
                f_aid = m.group(1).strip()
                if f_aid in seen or f_aid in AID_BLACKLIST:
                    continue
                if page > 1 and f_aid == PINNED_AID:
                    continue
                anchor_html = m.group(0)
                f_title = clean_title(m.group(2))
                if not f_title or len(f_title) < 4 or "点击查看完整爆料" in f_title:
                    m_tm = TITLE_ATTR_RE.search(anchor_html)
                    if m_tm:
                        f_title = clean_title(m_tm.group(1))
                if not f_title or len(f_title) < 4:
                    continue
                f_pic = self._extract_card_pic(anchor_html, banner_map, f_aid)
                seen.add(f_aid)
                items.append({
                    "aid": f_aid,
                    "title": f_title,
                    "vod": {
                        "vod_id": f_aid + "@@" + quote(f_title, safe=""),
                        "vod_name": f_title,
                        "vod_pic": self._format_img_url(f_pic),
                        "vod_remarks": "影视 | 现场实录",
                        "style": {
                            "type": "rect",
                            "ratio": PIC_RATIO,
                        },
                    },
                })
        return items

    def _extract_streams(self, html_content):
        html_content = html_content or ""
        raw_candidates = []
        for m in DATACONFIG_RE.finditer(html_content):
            raw_cfg = m.group(2).replace("&quot;", '"')
            try:
                cfg = json.loads(raw_cfg)
                if isinstance(cfg, dict):
                    video = cfg.get("video")
                    if isinstance(video, dict) and video.get("url"):
                        raw_candidates.append(video.get("url"))
            except Exception:
                m_url = CFG_URL_RE.search(raw_cfg)
                if m_url:
                    raw_candidates.append(m_url.group(1))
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
        for m in VIDEO_TAG_RE.finditer(html_content):
            m_src = VIDEO_SRC_RE.search(m.group(0))
            if m_src:
                raw_candidates.append(m_src.group(1))
        for m in QUOTED_STREAM_RE.finditer(html_content):
            raw_candidates.append(m.group(1))
        pool = []
        seen_fp = set()
        for cand in raw_candidates:
            c = clean_stream_url(cand)
            if not c or "logo" in c.lower() or len(c) > 300:
                continue
            if AD_HASH in c:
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
            if t and len(t) >= 2 and NOT_FOUND_MARK not in t:
                return t
        return default_name

    def _pagecount_from_nav(self, html, page):
        nav = PAGE_NAV_RE.search(html or "")
        if nav:
            nums = [int(x) for x in PAGE_LINK_NUM_RE.findall(nav.group(1))]
            if nums:
                return max(nums)
        return page + 1

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATEGORIES:
            classes.append({
                "type_id": cid,
                "type_name": cname,
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        html = self._fetch(self.host + "/")
        items = self._parse_cards(html, False)[:18]
        return {
            "list": [it["vod"] for it in items],
        }

    def _page_form(self, items, page, pagecount=None):
        if pagecount is None:
            pagecount = (page + 1) if items else page
        if pagecount < 1:
            pagecount = 1
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 0,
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
        cid = str(tid or "").strip("/")
        if not cid:
            cid = "feed_stream"
        is_feed = cid == "feed_stream"
        if is_feed or cid == "root_home":
            url = (self.host + "/page/" + str(page) + "/") if page > 1 else (self.host + "/")
        else:
            url = (self.host + "/category/" + cid + "/" + str(page) + "/") if page > 1 else (self.host + "/category/" + cid + "/")
        html = self._fetch(url)
        items = self._parse_cards(html, is_feed, page)
        if is_feed and items:
            random.shuffle(items)
        pagecount = self._pagecount_from_nav(html, page) if items else page
        return self._page_form([it["vod"] for it in items], page, pagecount)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_form([], page)
        enc = quote(keyword, safe="")
        url = (self.host + "/search/" + enc + "/" + str(page) + "/") if page > 1 else (self.host + "/search/" + enc + "/")
        html = self._fetch(url)
        items = self._parse_cards(html, False, page)
        pagecount = self._pagecount_from_nav(html, page) if items else page
        return self._page_form([it["vod"] for it in items], page, pagecount)

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]
        return "\n".join(lines)

    def _summary(self, desc, title, source_name, aid, rel_titles=None):
        block = self._brand_block()
        if desc:
            return (block + "\n" + desc).replace("导演", "")
        fallback = [
            "标题：" + title,
            "分类：",
            "片源：" + source_name,
            "编号：" + aid,
        ]
        if rel_titles:
            fallback.append("相关推荐：" + "、".join(rel_titles[:6]))
        return (block + "\n" + "\n".join(fallback)).replace("导演", "")

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        vods = []
        for raw_id in ids:
            vod, err = self._detail(str(raw_id))
            if err:
                return {
                    "list": [],
                    "msg": err,
                }
            vods.append(vod)
        return {
            "list": vods,
        }

    def _detail(self, raw):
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
            return None, NOT_FOUND_MSG

        html, err = self._fetch_detail_html(aid)
        if err:
            return None, err

        title = ref_title
        if not title:
            title = self._extract_page_title(html, "热点爆料 " + aid)

        desc = ""
        m_desc = DESC_RE.search(html)
        if m_desc:
            desc = m_desc.group(1).strip()

        cover = ""
        banner_aid_re = re.compile(r"loadBannerDirect\(['\"]([^'\"]+)['\"]\s*,\s*['\"][^'\"]*['\"]\s*,\s*document\.querySelector\(['\"]#post-card-" + re.escape(aid) + r"['\"]\)")
        m_banner = banner_aid_re.search(html)
        if m_banner and "home-cover-placeholder" not in m_banner.group(1):
            cover = m_banner.group(1).strip()
        if not cover:
            m_dir = BANNER_FN_RE.search(html)
            if m_dir and "home-cover-placeholder" not in m_dir.group(1):
                cover = m_dir.group(1).strip()
        if not cover:
            m_pic = OG_IMAGE_RE.search(html)
            if m_pic and "placeholder" not in m_pic.group(1):
                cover = m_pic.group(1).strip()
        if not cover:
            cover = self._extract_card_pic(html, {}, aid)
        poster = self._format_img_url(cover) if cover else ""

        if is_feed:
            return self._feed_detail(aid, title, desc, poster, raw), ""
        return self._normal_detail(aid, title, desc, poster, html, raw), ""

    def _feed_detail(self, aid, title, desc, poster, raw_id):
        episode_strs = []
        first_name = ("01 · " + title).replace("$", "_").replace("#", "_")
        episode_strs.append(first_name + "$" + json.dumps({
            "aid": aid,
            "feedFetch": 1,
        }, ensure_ascii=False))

        pool = FEED_POOL[:]
        random.shuffle(pool)
        targets = []
        seen = {aid}
        for sec in pool[:3]:
            r_page = random.randint(1, 3)
            if sec == "root_home":
                url = (self.host + "/page/" + str(r_page) + "/") if r_page > 1 else (self.host + "/")
            else:
                url = (self.host + "/category/" + sec + "/" + str(r_page) + "/") if r_page > 1 else (self.host + "/category/" + sec + "/")
            sample_html = self._fetch(url)
            if sample_html:
                for card in self._parse_cards(sample_html, False, r_page):
                    card_aid = card["aid"]
                    if card_aid not in seen and card_aid not in AID_BLACKLIST and card_aid != PINNED_AID:
                        seen.add(card_aid)
                        targets.append({
                            "aid": card_aid,
                            "title": card["title"],
                        })
            if len(targets) >= 70:
                break

        random.shuffle(targets)
        for t in targets:
            seq = len(episode_strs) + 1
            seq_str = ("0" + str(seq)) if seq < 10 else str(seq)
            name = (seq_str + " · " + t["title"]).replace("$", "_").replace("#", "_")
            episode_strs.append(name + "$" + json.dumps({
                "aid": t["aid"],
                "feedFetch": 1,
            }, ensure_ascii=False))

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
            "vod_content": self._summary(desc, title, "默认线路", aid),
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episode_strs),
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO,
            },
        }
        return vod

    def _normal_detail(self, aid, title, desc, poster, html, raw_id):
        episodes = []
        streams = self._extract_streams(html)
        for i, u in enumerate(streams):
            num = i + 1
            name = "正片 " + (("0" + str(num)) if num <= 9 else str(num))
            name = name.replace("$", "_").replace("#", "_")
            episodes.append(name + "$" + json.dumps({
                "mediaUrl": u,
                "aid": aid,
            }, ensure_ascii=False))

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
            "vod_content": self._summary(desc, title, "默认线路", aid),
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episodes) if episodes else ("正片$" + json.dumps({
                "aid": aid,
                "feedFetch": 1,
            }, ensure_ascii=False)),
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO,
            },
        }
        return vod

    def playerContent(self, flag, pid, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Origin": self.host,
        }
        data = None
        try:
            parsed = json.loads(pid)
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = None

        if data is not None and data.get("feedFetch"):
            aid = str(data.get("aid") or "")
            page_html, err = self._fetch_detail_html(aid)
            if err:
                return {
                    "parse": 0,
                    "msg": err,
                }
            streams = self._extract_streams(page_html)
            if streams:
                return self._direct_result(streams[0], headers)
            return {
                "parse": 0,
                "msg": "未取到播放地址，请稍后重试",
            }

        if data is not None and data.get("mediaUrl"):
            return self._direct_result(str(data["mediaUrl"]), headers)

        if isinstance(pid, str) and pid.startswith("http"):
            return self._direct_result(pid, headers)

        return {
            "parse": 0,
            "msg": "无效的播放标识",
        }

    def _direct_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        low = url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def proxy(self, params):
        params = params or {}
        remote = params.get("url") or ""
        if not remote:
            return [404, "text/plain", b""]
        try:
            resp = self.net.req(remote, {
                "headers": self._headers(self.host + "/"),
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return [502, "text/plain", b""]
        if resp.get("error"):
            return [502, "text/plain", b""]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = self._decompress(raw, resp.get("headers") or {})
        if resp.get("code") != 200 or not raw:
            return [502, "text/plain", b""]
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b""]
        mime = "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            mime = "image/png"
        elif raw[:4] == b"RIFF":
            mime = "image/webp"
        elif raw[:4] == b"GIF8":
            mime = "image/gif"
        if raw[:3] != b"\xff\xd8\xff" and raw[:8] != b"\x89PNG\r\n\x1a\n" and raw[:4] != b"RIFF" and raw[:4] != b"GIF8":
            return [502, "text/plain", b""]
        return [200, mime, raw]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {
            "msg": "ok",
        }

