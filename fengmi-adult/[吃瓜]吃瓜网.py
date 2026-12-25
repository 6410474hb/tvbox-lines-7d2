# 吃瓜网 FongMi 爬虫 v1.1.2（Rocky 原作，Roman 代修海报+蜂蜜 format，2026-12-19）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import re
import json
import gzip
import zlib
import random
import urllib.parse
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
DEFAULT_PIC_CDN = ("https"+"://pic.utukdp.cn")
DEFAULT_WORKER = ('https:'+'//chigua-img-proxy.yishengheqiu7679.workers.dev')

AD_KEYWORDS = [
    "重金求稿",
    "变现",
    "高价收购",
    "商务合作",
    "吃瓜导航",
    "我要投稿",
    "关于我们",
    "求瓜"
]
FEED_POOL_CATS = [
    "jrxw1",
    "mrcg",
    "rsbl",
    "ztds",
    "dycg",
    "bkrg",
    ("meiritou"+"pai"),
    ("r"+"oot_home"),
    "djbl"
]

BANNER_RE = re.compile(
    r"loadBannerDirect\(['\"]([^'\"]+)['\"]\s*,\s*['\"][^'\"]*['\"]\s*,\s*"
    r"document\.querySelector\(['\"]#post-card-(\d+)['\"]\)",
    re.I
)
XQBJ_RE = re.compile(
    r"<div[^>]+class=[\"'][^\"']*xqbj-recommand[^\"']*[\"'][\s\S]*?</div>\s*</div>\s*</div>",
    re.I
)
ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
WIDGET_RE = re.compile(
    r"<div[^>]+class=[\"'][^\"']*(?:widget|sidebar)[^\"']*[\"'][^>]*>[\s\S]*?</div>",
    re.I
)
POSTCARD_RE = re.compile(
    r"<div[^>]+class=[\"'][^\"']*post-card[^\"']*[\"'][^>]*>[\s\S]*?</div>\s*</div>",
    re.I
)
ANCHOR_CARD_RE = re.compile(
    r"<a[^>]+href=[\"'](?:https?://[^/]+)?/archives/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>",
    re.I
)
CARD_ID_RE = re.compile(r"id=[\"']post-card-(\d+)[\"']", re.I)
ARCHIVES_ID_RE = re.compile(r"/archives/(\d+)/", re.I)
TITLE_H_RE = re.compile(r"<h[234][^>]*>([\s\S]*?)</h[234]>", re.I)
DATE_META_RE = re.compile(
    r"itemprop=[\"']datePublished[\"'][^>]+content=[\"'](\d{4}-\d{2}-\d{2})",
    re.I
)
DATE_CN_RE = re.compile(r"(\d{4}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日)")
DATE_ANY_RE = re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})")
TITLE_SUFFIX_RE = re.compile(
    r"\s*(?:热搜\s*HOT|HOT|置顶|独家|NEW|吃瓜\s*HOT|爆料\s*HOT)\s*$",
    re.I
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
)
POST_BODY_RE = re.compile(
    r"<div[^>]+class=[\"'][^\"']*post-content[^\"']*[\"'][^>]*>([\s\S]*?)"
    r"(?:<div[^>]+class=[\"'][^\"']*(?:post-footer|post-tags|comments)[\"'][^>]*>|</article>)",
    re.I
)
SUB_LINK_RE = re.compile(
    r"<a[^>]+href=[\"'](?:https?://[^/]+)?/archives/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>",
    re.I
)
SUB_LINK_ID_RE = re.compile(
    r"<a[^>]+href=[\"'](?:https?://[^/]+)?/archives/(\d+)/?[\"']",
    re.I
)
H1_RE = re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I)
META_DESC_RE = re.compile(
    r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"']([^\"']*)[\"']",
    re.I
)
OG_IMAGE_RE = re.compile(
    r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']*)[\"']",
    re.I
)
BG_LOADER_RE = re.compile(r"[xz]-bg-loader-url=[\"']([^\"']+)[\"']", re.I)
META_IMAGE_RE = re.compile(
    r"<meta[^>]+itemprop=[\"']image[\"'][^>]+content=[\"']([^\"']*)[\"']",
    re.I
)
BANNER_ONE_RE = re.compile(r"loadBannerDirect\(['\"]([^'\"]+)['\"]", re.I)
IMAGE_ONE_RE = re.compile(r"loadImage\(['\"]([^'\"]+)['\"]", re.I)
POST_META_RE = re.compile(r"<ul[^>]+class=[\"'][^\"']*post-meta[^\"']*[\"'][^>]*>([\s\S]*?)</ul>", re.I)
CAT_LINK_RE = re.compile(r"/category/([a-z0-9_]+)/[\"'][^>]*>([^<]+)</a>", re.I)
RELATED_RE = re.compile(
    r"<a[^>]+href=[\"'](?:https?://[^/]+)?/archives/(\d+)/?[\"'][^>]*"
    r"class=[\"'][^\"']*xqbj-recommand-list-item[^\"']*[\"'][^>]*>[\s\S]*?"
    r"<h3[^>]*class=[\"'][^\"']*xqbj-recommand-item-title[^\"']*[\"'][^>]*>([\s\S]*?)</h3>",
    re.I
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def strip_tags(text):
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", str(text)).strip()


def clean_entities(raw):
    if not raw:
        return ""
    text = str(raw)
    text = text.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    text = text.replace("&quot;", '"').replace("&#39;", "'")
    return text


def clean_title(raw):
    if not raw:
        return ""
    text = clean_entities(strip_tags(raw))
    text = TITLE_SUFFIX_RE.sub("", text)
    return text.strip()


def clean_stream_url(raw):
    if not raw:
        return ""
    clean = str(raw)
    clean = re.sub(r"\\u0068ttps", "https", clean)
    clean = re.sub(r"\\u0068ttp", "http", clean)
    clean = clean.replace("\\/", "/").strip()
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


def is_ad(text):
    if not text:
        return False
    text = str(text)
    for keyword in AD_KEYWORDS:
        if keyword in text:
            return True
    return False


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "吃瓜网"
        self.siteUrl = ('h'+'ttps://cgw666.com')
        self.picCdn = DEFAULT_PIC_CDN
        self.imgWorker = DEFAULT_WORKER
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.lineName = "🦋 蝴蝶专线"
        self.feedLineName = "🦋 沉浸连刷专线"
        self.posterRatio = 1.78
        self.pageSize = PAGE_SIZE
        self._ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        )
        self.options = {}
        self.classes = [
            {"type_id": ('fe'+'ed_stream'), ("typ"+"e_name"): "🔥 沉浸连刷"},
            {"type_id": ("ro"+"ot_home"), ("type_nam"+"e"): "全部最新"},
            {"type_id": "jrxw1", ('typ'+'e_name'): "今日吃瓜"},
            {"type_id": "mrcg", ("type_nam"+"e"): "吃瓜排行榜"},
            {"type_id": "rsbl", ('type_nam'+'e'): "热搜吃瓜"},
            {"type_id": "ztds", ('type_na'+'me'): "每日大赛"},
            {"type_id": "dycg", ('type_nam'+'e'): "网红黑料"},
            {"type_id": "xyzt", ('typ'+'e_name'): "反差校花"},
            {"type_id": "lljj", ("type_"+"name"): "海角乱伦"},
            {"type_id": "bkrg", ('type'+'_name'): "必看大瓜"},
            {"type_id": ('meirito'+'upai'), ("type_"+"name"): "激情偷拍"},
            {"type_id": ('guocha'+'nwanghuang'), ("type_nam"+"e"): "网黄达人"},
            {"type_id": "hwcg", ("t"+"ype_name"): "佳片有约"},
            {"type_id": "djbl", ('t'+'ype_name'): "独家爆料"},
            {"type_id": "lpzq", ('ty'+'pe_name'): "AI剧场"},
            {"type_id": ("tan"+"huazhuanchang"), ("ty"+"pe_name"): "探花视频"},
            {"type_id": "lgjp", ("type_nam"+"e"): "撸管精品"},
            {"type_id": "chiyuan", ('typ'+'e_name'): "动漫乐园"},
            {"type_id": "lqds", ("type_nam"+"e"): "猎奇吃瓜"},
            {"type_id": ('shehuiqi'+'wen'), ('type_na'+'me'): "社会百科"},
            {"type_id": "xiaoshuo", ('type_nam'+'e'): "私密小说"},
            {"type_id": "worldcup", ('typ'+'e_name'): "体坛热闻"}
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
        worker = str(self.options.get(("imgWo"+"rker")) or self.options.get(('img_'+'worker')) or "").strip()
        if worker.startswith("http"):
            self.imgWorker = worker.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return ""
        headers = {
            ('User-Ag'+'ent'): self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": ("text/"+"html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
            ('Accept'+'-Language'): ("zh-CN,zh"+";q=0.9,en;q=0.8"),
            ("A"+"ccept-Encoding"): ('g'+'zip, deflate')
        }
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        for attempt in range(2):
            try:
                resp = self.net.req(target_url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception:
                if attempt == 0:
                    continue
                return ""
            if resp.get("error"):
                if attempt == 0:
                    continue
                return ""
            if not 200 <= resp.get("code", 0) < 300:
                if attempt == 0:
                    continue
                return ""
            raw = resp.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            resp_headers = resp.get("headers") or {}
            enc = ""
            if isinstance(resp_headers, dict):
                enc = resp_headers.get(('Co'+'ntent-Encoding')) or resp_headers.get(("con"+"tent-encoding")) or ""
            decode_failed = False
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    decode_failed = True
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        decode_failed = True
            if decode_failed:
                if attempt == 0:
                    continue
                return ""
            try:
                return raw.decode("utf-8")
            except Exception:
                return raw.decode("utf-8", errors="ignore")
        return ""

    def _fetch_path(self, path, referer=""):
        if path.startswith("//"):
            url = "https:" + path
        elif path.startswith("/"):
            url = self.siteUrl + path
        else:
            url = path
        return self._fetch(url, referer)

    def _normalize_pic(self, raw_pic):
        if not raw_pic:
            return ""
        pic = clean_entities(raw_pic).strip().strip("'\"")
        if not pic:
            return ""
        if ".svg" in pic or pic.startswith(("da"+"ta:image")):
            return ""
        if ("social-d"+"efault") in pic:
            return ""
        if pic.startswith("//"):
            pic = "https:" + pic
        if pic.startswith("http://") or pic.startswith("https://"):
            split = urlsplit(pic)
            host = (split.hostname or "").lower()
            site_host = (urlsplit(self.siteUrl).hostname or "").lower()
            if host in (site_host, ('pic'+'.gyezbp.cn')) and re.match(r"/upload(_01)?/", split.path or ""):
                return self.picCdn + split.path
            return pic
        if pic.startswith("/upload") or pic.startswith("upload"):
            if not pic.startswith("/"):
                pic = "/" + pic
            return self.picCdn + pic
        if pic.startswith("/"):
            return self.siteUrl + pic
        return pic

    def _wrap_pic(self, raw_pic):
        clean = self._normalize_pic(raw_pic)
        if not clean:
            return ""
        if self.imgWorker:
            return self.imgWorker + "/?url=" + quote(clean, safe="")
        return (
            clean
            + ("@Referer"+"=") + quote(self.siteUrl + "/", safe="")
            + ('&User-Ag'+'ent=') + quote(self._ua, safe="")
        )

    def _bg_pic(self, raw_pic):
        clean = self._normalize_pic(raw_pic)
        if not clean:
            return ""
        if self.imgWorker:
            return self.imgWorker + "/?url=" + quote(clean, safe="")
        return clean

    def _parse_cards(self, html_text, is_feed):
        html = str(html_text or "")
        items = []
        seen = set()
        banner_map = {}
        for bm in BANNER_RE.finditer(html):
            b_url = bm.group(1).strip()
            b_aid = bm.group(2).strip()
            if b_url and b_aid:
                banner_map[b_aid] = b_url
        clean = XQBJ_RE.sub("", html)
        clean = ASIDE_RE.sub("", clean)
        clean = WIDGET_RE.sub("", clean)
        blocks = [m.group(0) for m in POSTCARD_RE.finditer(clean)]
        if not blocks:
            blocks = [m.group(0) for m in ANCHOR_CARD_RE.finditer(clean)]
        for inner in blocks:
            if ('xqbj-re'+'command') in inner or ('swiper-s'+'lide') in inner:
                continue
            idm = CARD_ID_RE.search(inner) or ARCHIVES_ID_RE.search(inner)
            if not idm:
                continue
            aid = idm.group(1).strip()
            if aid in seen or aid == "139553":
                continue
            tm = TITLE_H_RE.search(inner)
            if tm and tm.group(1):
                title = clean_title(tm.group(1))
            else:
                raw_txt = strip_tags(inner)
                title = clean_title(raw_txt[:50]) if raw_txt else ("瓜圈热点 " + aid)
            if is_ad(title):
                continue
            seen.add(aid)
            post_date = ""
            dm = DATE_META_RE.search(inner)
            if dm and dm.group(1):
                post_date = dm.group(1).strip()
            else:
                cm = DATE_CN_RE.search(inner)
                if cm and cm.group(1):
                    post_date = re.sub(r"\s+", "", cm.group(1)).strip()
                else:
                    dm2 = DATE_ANY_RE.search(inner)
                    if dm2 and dm2.group(1):
                        post_date = dm2.group(1).strip()
            pic = ""
            mbg = BG_LOADER_RE.search(inner)
            if mbg and mbg.group(1) and ('soc'+'ial-default') not in mbg.group(1):
                pic = mbg.group(1).strip()
            if not pic:
                mmi = META_IMAGE_RE.search(inner)
                if mmi and mmi.group(1) and ("socia"+"l-default") not in mmi.group(1):
                    pic = mmi.group(1).strip()
            if not pic:
                pic = banner_map.get(aid) or ""
            if not pic:
                m1 = BANNER_ONE_RE.search(inner)
                if m1 and m1.group(1):
                    pic = m1.group(1).strip()
            if not pic:
                m2 = IMAGE_ONE_RE.search(inner)
                if m2 and m2.group(1):
                    pic = m2.group(1).strip()
            if not pic:
                m3 = re.search(r"data-src=[\"']([^\"']+)[\"']", inner, re.I)
                if m3 and m3.group(1) and "logo" not in m3.group(1):
                    pic = m3.group(1).strip()
            if not pic:
                m4 = re.search(r"(?:data-banner|data-bg|data-original)=[\"']([^\"']+)[\"']", inner, re.I)
                if m4 and m4.group(1):
                    pic = m4.group(1).strip()
            if not pic:
                m5 = re.search(r"url\([\"']?([^\"')]+)[\"']?\)", inner, re.I)
                if m5 and m5.group(1):
                    pic = m5.group(1).strip()
            if not pic:
                for m6 in re.finditer(r"src=[\"']([^\"']+)[\"']", inner, re.I):
                    cand = m6.group(1).strip() if m6.group(1) else ""
                    if cand and ".svg" not in cand and "logo" not in cand and "avatar" not in cand:
                        pic = cand
                        break
            if is_feed:
                remarks = format_remarks(self.brandName, "连刷起播")
                vid = "feed@@" + aid
            else:
                remarks = format_remarks(self.brandName, post_date if post_date else "现场实录")
                vid = aid
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._wrap_pic(pic),
                ('vod_'+'remarks'): remarks,
                "style": {"type": "rect", "ratio": self.posterRatio}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            })
        return items

    def _extract_episodes(self, html_text, prefix):
        html = str(html_text or "")
        episodes = []
        seen = set()

        def push(url):
            seq = len(episodes) + 1
            seq_text = "0" + str(seq) if seq < 10 else str(seq)
            episodes.append((prefix + " " + seq_text, url))

        for m_cfg in re.finditer(r"data-config=([\"'])([\s\S]*?)\1", html, re.I):
            raw_cfg = clean_entities(m_cfg.group(2))
            v_url = ""
            try:
                cfg = json.loads(raw_cfg)
                if isinstance(cfg, dict):
                    video = cfg.get("video")
                    if isinstance(video, dict) and video.get("url"):
                        v_url = video["url"]
            except Exception:
                um = re.search(r"[\"']url[\"']\s*:\s*[\"']([^\"']+)[\"']", raw_cfg, re.I)
                if um and um.group(1):
                    v_url = um.group(1)
            v_url = clean_stream_url(v_url)
            if v_url and v_url not in seen and "logo" not in v_url:
                seen.add(v_url)
                push(v_url)
        if not episodes:
            for m_v in re.finditer(r"<video[^>]+>", html, re.I):
                tag = m_v.group(0)
                sm = re.search(r"(?:data-hls-src|data-src|src)=[\"']([^\"']+)[\"']", tag, re.I)
                if sm and sm.group(1):
                    s_url = clean_stream_url(sm.group(1))
                    if s_url and s_url not in seen:
                        seen.add(s_url)
                        push(s_url)
        if not episodes:
            stream_re = r"[\"'](https?:[\\/]+[^\"'\s]+\.(?:m3u8|mp4)[^\"'\s]*)[\"']"
            for m_s in re.finditer(stream_re, html, re.I):
                c_url = clean_stream_url(m_s.group(1))
                if c_url and c_url not in seen and "logo" not in c_url:
                    seen.add(c_url)
                    push(c_url)
        return episodes

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page):
        return {"list": [], "page": page, ('pagecou'+'nt'): 1, "limit": self.pageSize, "total": 0}

    def _max_page(self, html_text, pattern):
        pages = []
        for found in re.findall(pattern, str(html_text or "")):
            try:
                pages.append(int(found))
            except Exception:
                continue
        return max(pages) if pages else 0

    def _list_result(self, items, page, max_page):
        if not items:
            return self._empty(page)
        pagecount = max_page if max_page >= page else page
        return {"list": items, "page": page, ("pagec"+"ount"): pagecount, "limit": self.pageSize, "total": 0}

    def homeContent(self, filter):
        return {"class": [dict(item) for item in self.classes]}

    def homeVideoContent(self):
        html_text = self._fetch_path("/", "")
        items = self._parse_cards(html_text, False)
        return {"list": items[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or "")
        page = self._page_num(pg)
        is_feed = (tid == ('feed_s'+'tream'))
        if is_feed or tid == ("root_hom"+"e"):
            path = "/page/" + str(page) + "/" if page > 1 else "/"
            pattern = r"/page/(\d+)/"
        else:
            path = ("/"+"category/") + tid + "/" + str(page) + "/" if page > 1 else ('/'+'category/') + tid + "/"
            pattern = r"/category/%s/(\d+)/" % re.escape(tid)
        html_text = self._fetch_path(path, "")
        items = self._parse_cards(html_text, is_feed)
        if is_feed and items:
            random.shuffle(items)
        return self._list_result(items, page, self._max_page(html_text, pattern))

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        page = self._page_num(pg)
        if not keyword or is_ad(keyword):
            return self._empty(page)
        enc = quote(keyword, safe="")
        path = "/search/" + enc + "/" + str(page) + "/" if page > 1 else "/search/" + enc + "/"
        html_text = self._fetch_path(path, "")
        items = self._parse_cards(html_text, False)
        return self._list_result(items, page, self._max_page(html_text, r"/search/[^\"'/]+/(\d+)/"))

    def _clean_text(self, value):
        text = clean_entities(strip_tags(value))
        text = text.replace("━", " ")
        return re.sub(r"\s+", " ", text).strip()

    def _banned(self, text):
        if "导演" in text:
            return True
        if "已为您解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(?:集|首|部|个|条|期|话|片段)", text):
            return True
        return False

    def _clean_desc(self, value):
        raw = str(value or "")
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = self._clean_text(line)
            if text and not self._banned(text):
                kept.append(text)
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if text in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介"):
            return ""
        if self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        text = self._clean_text(value)
        text = text.replace("导演", "导·演")
        return re.sub(r"\s+", " ", text).strip()

    def _structured_body(self, parts):
        clean_parts = []
        for part in parts:
            text = self._summary_field(part)
            if text and not self._banned(text):
                clean_parts.append(text)
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            clean_parts = clean_parts[:-1]
        return ""

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _build_summary(self, desc, title, cat_name, line_name, aid, related_names):
        lines = self._brand_block()
        body = self._clean_desc(desc)
        if not body:
            parts = []
            if title:
                parts.append("标题：%s" % title)
            if cat_name:
                parts.append("分类：%s" % cat_name)
            if line_name:
                parts.append("片源：%s" % line_name)
            if aid:
                parts.append("编号：%s" % aid)
            clean_related = []
            for name in related_names or []:
                clean_name = self._summary_field(name)
                if clean_name and not self._banned(clean_name):
                    clean_related.append(clean_name)
            if clean_related:
                parts.append("相关推荐：%s" % "、".join(clean_related[:6]))
            body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _post_category(self, html_text):
        pm = POST_META_RE.search(str(html_text or ""))
        if not pm:
            return ""
        for cm in CAT_LINK_RE.finditer(pm.group(1)):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            name = clean_title(cm.group(2))
            if name:
                return name
        return ""

    def _related_names(self, html_text, self_aid):
        names = []
        seen = set()
        for rm in RELATED_RE.finditer(str(html_text or "")):
            raid = rm.group(1).strip()
            if not raid or raid == self_aid or raid == "139553" or raid in seen:
                continue
            seen.add(raid)
            name = clean_title(rm.group(2))
            if name and not is_ad(name):
                names.append(name)
            if len(names) >= 6:
                break
        return names

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        if not raw_id.strip():
            raise ValueError(('em'+'pty video id'))
        is_feed = False
        if raw_id.startswith("feed@@"):
            is_feed = True
            parts = raw_id.split("@@")
            start_aid = parts[1] if len(parts) > 1 else ""
        else:
            start_aid = raw_id
        start_aid = str(start_aid or "").strip("/")
        if not start_aid:
            raise ValueError("未找到该视频")
        target_path = ("/ar"+"chives/") + start_aid + "/"
        html_text = self._fetch_path(target_path, self.siteUrl + "/")
        if not html_text:
            raise RuntimeError("详情页加载失败，请稍后重试")
        title = ""
        tm = H1_RE.search(html_text)
        if tm and tm.group(1):
            title = clean_title(tm.group(1))
        if not title or title == "页面没有找到":
            raise ValueError("未找到该视频")
        desc = ""
        dm = META_DESC_RE.search(html_text)
        if dm and dm.group(1):
            desc = dm.group(1).strip()
        cover = ""
        cm0 = BG_LOADER_RE.search(html_text)
        if cm0 and cm0.group(1) and ("so"+"cial-default") not in cm0.group(1):
            cover = cm0.group(1).strip()
        if not cover:
            cmm = META_IMAGE_RE.search(html_text)
            if cmm and cmm.group(1) and ("social-d"+"efault") not in cmm.group(1):
                cover = cmm.group(1).strip()
        if not cover:
            cm = BANNER_ONE_RE.search(html_text)
            if cm and cm.group(1):
                cover = cm.group(1).strip()
        if not cover:
            cm2 = IMAGE_ONE_RE.search(html_text)
            if cm2 and cm2.group(1):
                cover = cm2.group(1).strip()
        if not cover:
            cm3 = OG_IMAGE_RE.search(html_text)
            if cm3 and cm3.group(1) and ('soc'+'ial-default') not in cm3.group(1):
                cover = cm3.group(1).strip()
        pic = self._wrap_pic(cover) if cover else ""
        bg = self._bg_pic(cover) if cover else ""
        real_cat = self._post_category(html_text)
        cat_name = real_cat if real_cat else "热搜爆料"
        related = self._related_names(html_text, start_aid)
        if is_feed:
            feed_vod = self._feed_detail(raw_id, start_aid, title, desc, pic, bg, cat_name, related)
            return {"list": [feed_vod]}
        episodes = self._extract_episodes(html_text, "片段")
        if not episodes:
            pm = POST_BODY_RE.search(html_text)
            post_body = pm.group(1) if pm and pm.group(1) else html_text
            sub_tasks = []
            seen_sub = set()
            for sm in SUB_LINK_RE.finditer(post_body):
                sub_id = sm.group(1).strip() if sm.group(1) else ""
                sub_inner = sm.group(2) if sm.group(2) else ""
                if not sub_id or sub_id == start_aid or sub_id in seen_sub or sub_id == "139553":
                    continue
                seen_sub.add(sub_id)
                sub_title_raw = re.sub(r"[\$#\r\n\t]+", " ", strip_tags(sub_inner)).strip()
                count = len(seen_sub)
                label = sub_title_raw[:18] if sub_title_raw else ("TOP " + ("0" + str(count) if count < 10 else str(count)))
                sub_tasks.append((sub_id, label))
                if len(sub_tasks) >= 8:
                    break
            for sub_id, label in sub_tasks:
                sub_html = self._fetch_path(("/archive"+"s/") + sub_id + "/", self.siteUrl + target_path)
                if sub_html:
                    for ep in self._extract_episodes(sub_html, label):
                        episodes.append(ep)
        if not episodes:
            web_value = json.dumps({"playUrl": self.siteUrl + target_path, "web": True}, ensure_ascii=False)
            ep_values = ["现场图文/网页播放$" + web_value]
            ep_count = 1
        else:
            ep_values = []
            for name, url in episodes:
                clean_name = name.replace("$", "_").replace("#", "_")
                ep_values.append(clean_name + "$" + json.dumps({"playUrl": url}, ensure_ascii=False))
            ep_count = len(episodes)
        summary = self._build_summary(desc, title, cat_name, self.lineName, start_aid, related)
        if ep_count > 1:
            remarks = format_remarks(self.brandName, "共%s个片段" % ep_count)
        else:
            remarks = format_remarks(self.brandName, "正片实录")
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": bg,
            ('vod_back'+'ground'): bg,
            ('vod_ban'+'ner'): bg,
            ('vod_rema'+'rks'): remarks,
            ('vod'+'_actor'): self.brandActor,
            ("vod_d"+"irector"): self.brandDirector,
            ('vod_'+'content'): summary,
            ('vod_pla'+'y_from'): self.lineName,
            ("vod_p"+"lay_url"): "#".join(ep_values)
        }
        if real_cat:
            vod[('type_n'+'ame')] = real_cat
        return {"list": [vod]}

    def _feed_detail(self, raw_id, start_aid, title, desc, pic, bg, cat_name, related):
        episodes = []
        first = ("01 · " + title).replace("$", "_").replace("#", "_")
        episodes.append(first + "$" + json.dumps({"aid": start_aid, "feed": True}, ensure_ascii=False))
        pool = list(FEED_POOL_CATS)
        random.shuffle(pool)
        sampled = pool[:3]
        targets = []
        seen = {start_aid}
        for sec in sampled:
            r_page = random.randint(1, 3)
            if sec == ("root_hom"+"e"):
                path = "/page/" + str(r_page) + "/" if r_page > 1 else "/"
            else:
                path = ("/"+"category/") + sec + "/" + str(r_page) + "/" if r_page > 1 else ('/'+'category/') + sec + "/"
            s_html = self._fetch_path(path, self.siteUrl + "/")
            if s_html:
                for card in self._parse_cards(s_html, False):
                    card_aid = card["vod_id"]
                    if card_aid not in seen and card_aid != "139553":
                        seen.add(card_aid)
                        targets.append((card_aid, card["vod_name"]))
            if len(targets) >= 70:
                break
        random.shuffle(targets)
        for t_aid, t_title in targets:
            seq = len(episodes) + 1
            seq_str = "0" + str(seq) if seq < 10 else str(seq)
            ep_name = (seq_str + " · " + t_title).replace("$", "_").replace("#", "_")
            episodes.append(ep_name + "$" + json.dumps({"aid": t_aid, "feed": True}, ensure_ascii=False))
        summary = self._build_summary(desc, title, cat_name, self.feedLineName, start_aid, related)
        return {
            "vod_id": raw_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": pic,
            "vod_bg": bg,
            ('vo'+'d_background'): bg,
            ("vod"+"_banner"): bg,
            ("vo"+"d_remarks"): format_remarks(self.brandName, "连刷流 %s 条" % len(episodes)),
            ("vod_acto"+"r"): self.brandActor,
            ('vod'+'_director'): self.brandDirector,
            ("vod_cont"+"ent"): summary,
            ('vod_play'+'_from'): self.feedLineName,
            ('vod_pla'+'y_url'): "#".join(episodes)
        }

    def detailContent(self, ids):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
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

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        data = {}
        try:
            parsed = json.loads(str(id or ""))
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = {}
        headers = {
            ('User-Age'+'nt'): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        play_url = str(data.get("playUrl") or "").strip()
        if data.get("feed") and data.get("aid"):
            aid = str(data["aid"])
            page_html = self._fetch_path(('/ar'+'chives/') + aid + "/", self.siteUrl + "/")
            if page_html:
                eps = self._extract_episodes(page_html, "正片")
                if eps:
                    play_url = eps[0][1]
                else:
                    for sm in SUB_LINK_ID_RE.finditer(page_html):
                        next_aid = sm.group(1)
                        if next_aid != aid and next_aid != "139553":
                            sub_html = self._fetch_path(("/arch"+"ives/") + next_aid + "/", self.siteUrl + "/")
                            if sub_html:
                                sub_eps = self._extract_episodes(sub_html, "正片")
                                if sub_eps:
                                    play_url = sub_eps[0][1]
                                    break
            if not play_url:
                archives_url = self.siteUrl + ('/arc'+'hives/') + aid + "/"
                return {"parse": 1, "playUrl": "", "url": archives_url, "header": headers}
        if data.get("web"):
            fallback = play_url if play_url.startswith("http") else self.siteUrl + "/"
            return {"parse": 1, "playUrl": "", "url": fallback, "header": headers}
        if not play_url.startswith("http"):
            return {"parse": 1, "playUrl": "", "url": self.siteUrl + "/", "header": headers}
        low = play_url.lower()
        if ".m3u8" in low or ".mp4" in low:
            return {"parse": 0, "url": play_url, "header": headers}
        if ".html" in low:
            return {"parse": 1, "playUrl": "", "url": play_url, "header": headers}
        sep = "&" if "?" in play_url else "?"
        return {"parse": 0, "url": play_url + sep + ('format='+'.m3u8'), "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ("text/"+"plain; charset=utf-8"), ('Proxy '+'not configured')]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
