# 吃瓜全家桶 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import re
import json
import gzip
import zlib
import random
import urllib.parse
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 20
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
DEFAULT_IMG_WORKER = "https://chigua-img-proxy.yishengheqiu7679.workers.dev"
WORKER_1024 = "https://1024chigua.yishengheqiu7679.workers.dev"
WORKER_718 = "https://718haibao.peiqi192192.workers.dev/img"
FEED_POOL = ["cgw", "cg1024", "cg51", "cg91", "cg718", "dycg", "ahl"]
SKIP_AIDS = {"139553", "14", "22245", "22877", "22747", "20261"}
STRICT_AD_KEYWORDS = [
    "重金求稿", "变现", "高价收购", "商务合作", "吃瓜导航", "我要投稿",
    "关于我们", "求瓜", "博业体育", "欧洲五大联赛", "澳门威尼斯", "威尼斯人",
    "89b.com", "7777.com", "bw55.co", "官方指定投注", "十年信誉", "1元起返",
    "约炮", "成人直播", "欲女的高潮", "欲女", "交友", "同城",
]

PLATFORMS = {
    "cgw": {
        "name": "🍉 吃瓜网",
        "host": "https://cgw666.com",
        "picCdn": "https://pic.gyezbp.cn",
        "worker": DEFAULT_IMG_WORKER,
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("今日吃瓜", "jrxw1"),
            ("吃瓜排行榜", "mrcg"), ("热搜吃瓜", "rsbl"),
            ("每日大赛", "ztds"), ("网红黑料", "dycg"),
            ("反差校花", "xyzt"), ("海角乱伦", "lljj"),
            ("必看大瓜", "bkrg"), ("激情偷拍", "meiritoupai"),
            ("网黄达人", "guochanwanghuang"), ("佳片有约", "hwcg"),
            ("独家爆料", "djbl"), ("AI剧场", "lpzq"),
            ("探花视频", "tanhuazhuanchang"), ("撸管精品", "lgjp"),
            ("动漫乐园", "chiyuan"), ("猎奇吃瓜", "lqds"),
            ("社会百科", "shehuiqiwen"), ("私密小说", "xiaoshuo"),
            ("体坛热闻", "worldcup"),
        ],
    },
    "cg1024": {
        "name": "🍉 1024吃瓜",
        "host": "https://1024cg.com",
        "picCdn": "https://pic.gyezbp.cn",
        "worker": WORKER_1024,
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("吃瓜日报", "cgkx"),
            ("每日大赛", "mrds"), ("AI短剧", "aidj"),
            ("海角乱伦", "hjll"), ("AV剧场", "crxs"),
            ("校园大瓜", "xsxy"), ("热门事件", "mrdg"),
            ("网红明星", "whmx"), ("反差黑料", "hwcg"),
            ("原创大神", "wyfl"), ("暗网资讯", "lqtj"),
            ("吃瓜精选", "jxdg"), ("成人动漫", "crdm"),
            ("看片精选", "kpjx"),
        ],
    },
    "cg51": {
        "name": "🍉 51吃瓜",
        "host": "https://51cg1.com",
        "picCdn": "https://pic.gyezbp.cn",
        "worker": DEFAULT_IMG_WORKER,
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("今日吃瓜", "wpcz"),
            ("AI成人短剧", "cbdj"), ("每日大赛", "mrds"),
            ("网黄合集", "whhj"), ("吃瓜榜单", "mrdg"),
            ("瓜友点播", "qghj"), ("热门大瓜", "rdsj"),
            ("必看大瓜", "bkdg"), ("成人视频", "ysyl"),
            ("伦理道德", "lldd"), ("国产视频", "gcjq"),
            ("探花精选", "thjx"), ("学生校园", "xsxy"),
            ("网红黑料", "whhl"), ("骚男骚女", "snsn"),
            ("明星爆料", "whmx"), ("海外吃瓜", "hwcg"),
            ("人人吃瓜", "rrcg"), ("领导干部", "ldcg"),
            ("软萌甜妹", "jpll"), ("竞技吃瓜", "sjb"),
            ("吃瓜看戏", "qubk"), ("擦边撩骚", "dcbq"),
            ("性爱技巧", "zzs"), ("吃瓜新闻", "cgxw"),
            ("原创博主", "yczq"), ("51剧场", "51djc"),
        ],
    },
    "cg91": {
        "name": "🍉 91吃瓜",
        "host": "https://www.91cg1.com",
        "picCdn": "https://pic.hdhwqx.cn",
        "worker": DEFAULT_IMG_WORKER,
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("今日吃瓜", "zxcghl"),
            ("AI短剧", "dydj"), ("ST精选", "stjx"),
            ("每日大赛", "mrds"), ("自拍偷拍", "zptp"),
            ("最高点击", "rsdg"), ("深夜撸片", "lpsd"),
            ("海角乱伦", "hjll"), ("91探花", "91th"),
            ("成人动漫", "crdm"), ("91周榜", "zdtop"),
            ("91月榜", "ydtop"), ("必吃大瓜", "bcdg"),
            ("网红黑料", "whhl"), ("明星黑料", "mxhl"),
            ("社会奇闻", "qwys"), ("师生专栏", "xsjlb"),
            ("反差靓女", "fclv"), ("投稿求瓜", "tgqg"),
            ("网黄合集", "gcwh"), ("明星AI", "aikj"),
            ("体育直播", "sports-live"), ("猎奇重口", "lqzk"),
        ],
    },
    "cg718": {
        "name": "🍉 718吃瓜",
        "host": "https://www.718yule.com",
        "picCdn": "",
        "worker": WORKER_718,
        "type": "b2_718",
        "sections": [
            ("全部最新", ""), ("每日吃瓜", "daily-gossip"),
            ("热门吃瓜", "top-stories"), ("反差婊曝光", "contrast-reveal"),
            ("吃瓜TOP榜", "week-top"), ("网黄合集", "sexbook"),
            ("AI成人短剧", "AINSFW"), ("抖音网红瓜", "internet-celebrities"),
            ("社会热瓜", "trending-news"), ("微密圈", "model-photos"),
            ("福利姬", "fuli"), ("娱乐吃瓜", "celebrity-scandals"),
            ("娱乐圈爆料", "entertainment-news"),
        ],
    },
    "dycg": {
        "name": "🍉 抖音吃瓜",
        "host": "https://dychigua.com",
        "picCdn": "https://pic.gyezbp.cn",
        "worker": WORKER_1024,
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("今日推荐", "newUpdate"),
            ("混剪PMV", "rmdg"), ("主题大赛", "hwcg"),
            ("热搜吃瓜", "hjll"), ("网红黑料", "whmx"),
            ("校园学生", "xsxy"), ("每日大赛", "fcmg"),
            ("声控ASMR", "snsn"), ("网黄合集", "tqzj"),
            ("原创投稿", "shsj"), ("福利看片", "flkp"),
            ("cos写真", "qqbk"),
        ],
    },
    "ahl": {
        "name": "🍉 爱黑料",
        "host": "https://aiheiliao1.com",
        "picCdn": "",
        "worker": "",
        "type": "b2",
        "sections": [
            ("全部最新", ""), ("今日吃瓜", "newUpdate"),
            ("热门大瓜", "rmdg"), ("黑料大事件", "hwcg"),
            ("网红明星", "whmx"), ("学生校园", "xsxy"),
            ("反差母狗", "fcmg"), ("偷情抓奸", "tqzj"),
            ("社会事件", "shsj"), ("福利看片", "flkp"),
        ],
    },
    "dj57": {
        "name": "🍉 57吃瓜",
        "host": "https://57duanju.org",
        "cgHost": "https://57cg4.com",
        "picCdn": "",
        "worker": "",
        "type": "dj57",
        "sections": [
            ("全部最新", ""), ("成人AI短剧", "aichengduanju"),
            ("热门精选", "hot"), ("今日吃瓜", "jrcg"),
            ("每日大赛", "mrds"), ("网红黑料", "wanghong"),
            ("网黄合集", "video"), ("出轨劈腿", "cheating"),
            ("直播擦边", "live"), ("社会事件", "society"),
            ("明星八卦", "star"), ("全部短剧", "all"),
        ],
    },
}
PLATFORM_ORDER = ["cgw", "cg1024", "cg51", "cg91", "cg718", "dycg", "ahl", "dj57"]

TITLE_SUFFIX_RE = re.compile(r"\s*(?:热搜\s*HOT|HOT|置顶|独家|NEW|吃瓜\s*HOT|爆料\s*HOT|\|\s*吃瓜718)\s*$", re.I)
BANNER_RE = re.compile(r"loadBannerDirect\(['\"]([^'\"]+)['\"]\s*,\s*['\"][^'\"]*['\"]\s*,\s*document\.querySelector\(['\"]#post-card-(\d+)['\"]\)")
XQBJ_RE = re.compile(r"<div[^>]+class=[\"'][^\"']*xqbj-recommand[^\"']*[\"'][\s\S]*?</div>\s*</div>\s*</div>", re.I)
ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
WIDGET_RE = re.compile(r"<div[^>]+class=[\"'][^\"']*(?:widget|sidebar)[^\"']*[\"'][^>]*>[\s\S]*?</div>", re.I)
ARTICLE_RE = re.compile(r"<article[^>]*>([\s\S]*?)</article>", re.I)
POSTCARD_RE = re.compile(r"<div[^>]+class=[\"'][^\"']*post-card[^\"']*[\"'][^>]*>[\s\S]*?</div>\s*</div>", re.I)
DJ57_RE = re.compile(r"<a[^>]+href=[\"'](?:https?://[^/]+)?/events/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>", re.I)
CARD_ID_RE = re.compile(r"id=[\"']post-card-(\d+)[\"']", re.I)
ARCHIVES_ID_RE = re.compile(r"/archives/(\d+)/", re.I)
TITLE_H_RE = re.compile(r"<h[234][^>]*class=[\"'][^\"']*post-card-title[^\"']*[\"'][^>]*>([\s\S]*?)</h[234]>", re.I)
TITLE_H_ANY_RE = re.compile(r"<h[234][^>]*>([\s\S]*?)</h[234]>", re.I)
DATE_META_RE = re.compile(r"itemprop=[\"'](?:datePublished|dateModified)[\"'][^>]+content=[\"'](\d{4}-\d{2}-\d{2})", re.I)
DATE_ANY_RE = re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})")
SUB_LINK_RE = re.compile(r"<a[^>]+href=[\"'](?:https?://[^/]+)?/(?:archives|events)/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>", re.I)
SUB_LINK_ID_RE = re.compile(r"<a[^>]+href=[\"'](?:https?://[^/]+)?/(?:archives|events)/(\d+)/?[\"']", re.I)
POST_BODY_RE = re.compile(r"<div[^>]+class=[\"'][^\"']*post-content[^\"']*[\"'][^>]*>([\s\S]*?)(?:<div[^>]+class=[\"'][^\"']*(?:post-footer|post-tags|comments)[\"'][^>]*>|</article>)", re.I)


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def strip_tags(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", str(text))).strip()


def clean_title(raw):
    if not raw:
        return ""
    t = strip_tags(raw)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#039;", "'").replace("&#39;", "'")
    t = t.replace("&nbsp;", " ")
    t = TITLE_SUFFIX_RE.sub("", t)
    return t.strip()


def clean_stream_url(raw):
    if not raw:
        return ""
    clean = str(raw)
    clean = re.sub(r"\\u0068ttps", "https", clean, flags=re.I)
    clean = re.sub(r"\\u0068ttp", "http", clean, flags=re.I)
    clean = clean.replace("\\/", "/").replace('\\"', '"')
    clean = re.sub(r"\\u0026", "&", clean, flags=re.I)
    clean = clean.replace("&quot;", "").replace("'", "").replace('"', "")
    clean = re.sub(r"[\s\]\}]+$", "", clean).strip()
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


def entity_decode(text):
    decoded = str(text).replace("&quot;", '"').replace("&amp;", "&")
    decoded = decoded.replace("&#039;", "'").replace("&lt;", "<").replace("&gt;", ">")
    return decoded


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "吃瓜全家桶"
        self.siteUrl = PLATFORMS["cgw"]["host"]
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.backupLineName = "⚡ 备用线路 (HTTP)"
        self.feedLineName = "沉浸连刷专线"
        self.posterRatio = 1.78
        self.pageSize = PAGE_SIZE
        self._ua = UA
        self.options = {}
        self.img_worker = DEFAULT_IMG_WORKER

    def init(self, extend=""):
        self.img_worker = DEFAULT_IMG_WORKER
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
        worker = str(self.options.get("imgWorker") or "").strip()
        if worker.startswith("http"):
            self.img_worker = worker.rstrip("/")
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
        downgrade = False
        for attempt in range(2):
            url = target_url
            if attempt == 1 and downgrade and target_url.startswith("https://"):
                url = "http://" + target_url[8:]
            headers = {
                "User-Agent": self._ua,
                "Referer": referer if referer else (url + "/"),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate"
            }
            try:
                resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception:
                downgrade = True
                if attempt == 0:
                    continue
                return ""
            if resp.get("error"):
                downgrade = True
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
                enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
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

    def _format_poster(self, raw_pic, platform):
        if not raw_pic:
            return ""
        p = str(raw_pic).strip().strip("'\"").replace("&amp;", "&")
        if not p:
            return ""
        if platform["type"] == "b2_718":
            p = re.sub(r"^https?://[^/]+/", "", p).lstrip("/")
            worker = platform.get("worker") or WORKER_718
            return worker + "/" + p
        host = platform["host"]
        pic_cdn = platform.get("picCdn") or "https://pic.gyezbp.cn"
        if p.startswith("//"):
            p = "https:" + p
        elif p.startswith("http://") or p.startswith("https://"):
            pass
        elif p.startswith("/upload") or p.startswith("upload"):
            if not p.startswith("/"):
                p = "/" + p
            p = pic_cdn + p
        elif p.startswith("/image") or p.startswith("image"):
            if not p.startswith("/"):
                p = "/" + p
            p = pic_cdn + p
        elif p.startswith("/hc") or p.startswith("hc"):
            if not p.startswith("/"):
                p = "/" + p
            p = pic_cdn + p
        elif p.startswith("/"):
            p = host + p
        worker_url = platform.get("worker") or self.img_worker
        pid = self._pid(platform)
        if worker_url and pid not in ("ahl", "dj57"):
            return worker_url + "/?url=" + quote(p, safe="")
        if pid == "dj57":
            referer = quote(host + "/", safe="")
            agent = quote(self._ua, safe="")
            return p + "@Referer=" + referer + "&User-Agent=" + agent
        return p

    def _pic_ok(self, value):
        v = str(value or "").strip()
        if not v:
            return False
        if "img-placeholder" in v or "logo" in v or "avatar" in v or ".svg" in v:
            return False
        if "${" in v or "width=" in v:
            return False
        if re.search(r"\s", v):
            return False
        return True

    def _extract_card_pic(self, inner):
        for pattern in (r"loadBannerDirect\s*\(\s*['\"]([^'\"]+)['\"]", r"loadImage\s*\(\s*['\"]([^'\"]+)['\"]"):
            for m in re.finditer(pattern, inner, re.I):
                if self._pic_ok(m.group(1)):
                    return m.group(1).strip()
        for attr in ["data-banner", "data-src", "data-original", "data-bg", "data-pic", "content"]:
            for m in re.finditer(attr + r"=[\"']([^\"']+)[\"']", inner, re.I):
                value = m.group(1).strip()
                if not self._pic_ok(value):
                    continue
                if attr == "content":
                    low = value.lower()
                    image_like = ".jpg" in low or ".jpeg" in low or ".png" in low
                    image_like = image_like or ".webp" in low or ".gif" in low
                    if not image_like:
                        continue
                return value
        for m in re.finditer(r"<img[^>]+src=[\"']([^\"']+)[\"']", inner, re.I):
            if self._pic_ok(m.group(1)):
                return m.group(1).strip()
        return ""

    def _short_name(self, platform):
        return platform["name"].replace("🍉 ", "")

    def _pid(self, platform):
        for key, plat in PLATFORMS.items():
            if plat is platform:
                return key
        return "cgw"

    def _parse_cards(self, html_text, platform, is_feed):
        if not html_text:
            return []
        items = []
        seen = set()
        if platform["type"] == "dj57":
            for m in DJ57_RE.finditer(html_text):
                aid = m.group(1)
                inner = m.group(2)
                if not aid or aid in seen:
                    continue
                seen.add(aid)
                tm = re.search(r"<h[23][^>]*>([\s\S]*?)</h[23]>", inner, re.I)
                name = clean_title(tm.group(1)) if tm else clean_title(inner)
                if not name:
                    name = "短剧热点 " + aid
                im = re.search(r"<img[^>]+src=[\"']([^\"']+)[\"']", inner, re.I)
                pic = im.group(1).strip() if im else ""
                meta = self._short_name(platform) + " | 正片"
                items.append({
                    "vod_id": self._pid(platform) + "@@" + aid,
                    "vod_name": name,
                    "vod_pic": self._format_poster(pic, platform),
                    "vod_remarks": format_remarks(self.brandName, meta),
                    "style": {"type": "rect", "ratio": self.posterRatio},
                })
            return items
        banner_map = {}
        for bm in BANNER_RE.finditer(html_text):
            banner_map[bm.group(2)] = bm.group(1)
        clean = XQBJ_RE.sub("", html_text)
        clean = ASIDE_RE.sub("", clean)
        clean = WIDGET_RE.sub("", clean)
        blocks = [m.group(1) for m in ARTICLE_RE.finditer(clean)]
        if not blocks:
            blocks = [m.group(0) for m in POSTCARD_RE.finditer(clean)]
        for inner in blocks:
            if "post-card-ads" in inner or "ad-card" in inner or "ad-item" in inner:
                continue
            if 'itemprop="sponsor"' in inner or 'rel="sponsored nofollow"' in inner:
                continue
            if "_czc.push" in inner or "sticky" in inner or "post-sticky" in inner:
                continue
            idm = CARD_ID_RE.search(inner) or ARCHIVES_ID_RE.search(inner)
            if not idm:
                continue
            aid = idm.group(1).strip()
            if aid in seen or aid in SKIP_AIDS:
                continue
            tm = TITLE_H_RE.search(inner) or TITLE_H_ANY_RE.search(inner)
            raw_title = ""
            if tm:
                raw_title = tm.group(1)
                cut = re.search(r"<div|<span|<p", raw_title, re.I)
                if cut:
                    raw_title = raw_title[:cut.start()]
            name = clean_title(raw_title)
            if not name or "display-none" in name:
                continue
            has_ad = False
            for kw in STRICT_AD_KEYWORDS:
                if kw in name or kw in inner:
                    has_ad = True
                    break
            if has_ad:
                continue
            seen.add(aid)
            post_date = ""
            dm = DATE_META_RE.search(inner)
            if dm:
                post_date = dm.group(1).strip()
            else:
                dm2 = DATE_ANY_RE.search(inner)
                if dm2:
                    post_date = dm2.group(1).strip()
            pic = self._extract_card_pic(inner)
            if not pic and aid in banner_map:
                pic = banner_map[aid]
            if is_feed:
                meta = "🍉 连刷起播"
                vid = "feed@@" + self._pid(platform) + "@@" + aid
            else:
                meta = self._short_name(platform) + " | " + (post_date if post_date else "现场实录")
                vid = self._pid(platform) + "@@" + aid
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": self._format_poster(pic, platform),
                "vod_remarks": format_remarks(self.brandName, meta),
                "style": {"type": "rect", "ratio": self.posterRatio},
            })
        return items

    def _extract_video_urls(self, html_text):
        if not html_text:
            return []
        seen = set()
        result = []

        def push(val):
            cval = clean_stream_url(val)
            if cval and cval not in seen and "logo" not in cval.lower():
                seen.add(cval)
                result.append(cval)

        m_container = re.search(r"id=[\"']article-videos[\"'][^>]+data-url=([\"'])([\s\S]*?)\1", html_text, re.I)
        if not m_container:
            m_container = re.search(r"data-url=([\"'])([\s\S]*?)\1", html_text, re.I)
        if m_container and m_container.group(2):
            raw_val = entity_decode(m_container.group(2)).strip()
            video_list = []
            if raw_val.startswith("["):
                try:
                    parsed = json.loads(raw_val)
                    if isinstance(parsed, list):
                        video_list = parsed
                except Exception:
                    video_list = re.findall(r"https?://[^\s\"'<>]+", raw_val)
            elif raw_val:
                video_list = [raw_val]
            for v in video_list:
                if isinstance(v, str):
                    push(v)
        if not result:
            for m_cfg in re.finditer(r"data-config=([\"'])([\s\S]*?)\1", html_text, re.I):
                raw_cfg = entity_decode(m_cfg.group(2))
                v_url = ""
                try:
                    parsed = json.loads(raw_cfg)
                    if isinstance(parsed, dict):
                        video = parsed.get("video")
                        if isinstance(video, dict) and video.get("url"):
                            v_url = video["url"]
                        if not v_url and parsed.get("url"):
                            v_url = parsed["url"]
                        if not v_url and parsed.get("url2"):
                            v_url = parsed["url2"]
                except Exception:
                    um = re.search(r"[\"']url2?[\"']\s*:\s*[\"']([^\"']+)[\"']", raw_cfg, re.I)
                    if um:
                        v_url = um.group(1)
                if v_url:
                    push(v_url)
        if not result:
            for m_v in re.finditer(r"<video([^>]+)>", html_text, re.I):
                attr = m_v.group(1)
                hm = re.search(r"(?:data-hls-src|data-src|src)=[\"']([^\"']+)[\"']", attr, re.I)
                if hm:
                    cval = clean_stream_url(hm.group(1))
                    if cval and cval not in seen:
                        seen.add(cval)
                        result.append(cval)
        if not result:
            for m_s in re.finditer(r"[\"'](https?:[\\/]+[^\"'\s]+\.(?:m3u8|mp4)[^\"'\s]*)[\"']", html_text, re.I):
                push(m_s.group(1))
        return result


    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": self.pageSize, "total": 0}

    def _max_page(self, html_text, section=""):
        pages = []
        for m in re.finditer(r"/page/(\d+)/", html_text or ""):
            pages.append(int(m.group(1)))
        if section:
            pattern = r"/" + re.escape(section) + r"/(\d+)/"
            for m in re.finditer(pattern, html_text or ""):
                pages.append(int(m.group(1)))
        return max(pages) if pages else 0

    def _search_max_page(self, html_text):
        pages = []
        for m in re.finditer(r"/search/[^/\"']+/(\d+)/", html_text or ""):
            pages.append(int(m.group(1)))
        return max(pages) if pages else 0

    def _list_result(self, items, page, max_page=0):
        if not items:
            return self._empty(page)
        if max_page > 0:
            pagecount = max_page if max_page >= page else page
        else:
            pagecount = page + 1
        return {"list": items, "page": page, "pagecount": pagecount, "limit": self.pageSize, "total": 0}

    def homeContent(self, filter):
        classes = [{"type_id": "feed_stream", "type_name": "🔥 全网连刷"}]
        filters = {}
        for pid in PLATFORM_ORDER:
            plat = PLATFORMS[pid]
            classes.append({"type_id": pid, "type_name": plat["name"]})
            values = []
            for sec_name, sec_val in plat["sections"]:
                values.append({"n": sec_name, "v": sec_val})
            filters[pid] = [{
                "key": "section",
                "name": "专区板块",
                "init": "",
                "value": values,
            }]
        result = {"class": classes}
        if filter:
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        plat = PLATFORMS["cgw"]
        html_text = self._fetch(plat["host"] + "/", plat["host"])
        items = self._parse_cards(html_text, plat, False)
        return {"list": items[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        section = ""
        if extend and isinstance(extend, dict):
            section = str(extend.get("section") or "").strip()
        if tid == "feed_stream":
            pkey = FEED_POOL[(page - 1) % len(FEED_POOL)]
            plat = PLATFORMS[pkey]
            if page > 1:
                url = plat["host"] + "/page/" + str(page) + "/"
            else:
                url = plat["host"] + "/"
            html_text = self._fetch(url, plat["host"])
            items = self._parse_cards(html_text, plat, True)
            random.shuffle(items)
            return self._list_result(items, page, 0)
        plat = PLATFORMS.get(tid) or PLATFORMS["cgw"]
        if plat["type"] == "dj57":
            if section in ("", "aichengduanju", "hot"):
                phost = plat["host"]
            else:
                phost = plat["cgHost"]
            if section == "":
                if page > 1:
                    url = phost + "/page/" + str(page) + "/"
                else:
                    url = phost + "/"
            else:
                if page > 1:
                    url = phost + "/" + section + "/" + str(page) + "/"
                else:
                    url = phost + "/" + section + "/"
        else:
            if section == "":
                if page > 1:
                    url = plat["host"] + "/page/" + str(page) + "/"
                else:
                    url = plat["host"] + "/"
            else:
                if page > 1:
                    url = plat["host"] + "/category/" + section + "/" + str(page) + "/"
                else:
                    url = plat["host"] + "/category/" + section + "/"
        html_text = self._fetch(url, plat["host"])
        items = self._parse_cards(html_text, plat, False)
        return self._list_result(items, page, self._max_page(html_text, section))

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        page = self._page_num(pg)
        if not keyword:
            return self._empty(page)
        enc = quote(keyword, safe="")
        all_items = []
        seen_titles = set()
        max_page = 0
        for pid in PLATFORM_ORDER:
            plat = PLATFORMS[pid]
            if page > 1:
                url = plat["host"] + "/search/" + enc + "/" + str(page) + "/"
            else:
                url = plat["host"] + "/search/" + enc + "/"
            html_text = self._fetch(url, plat["host"])
            if html_text:
                found = self._search_max_page(html_text)
                if found > max_page:
                    max_page = found
                for item in self._parse_cards(html_text, plat, False):
                    if item["vod_name"] not in seen_titles:
                        seen_titles.add(item["vod_name"])
                        all_items.append(item)
        return self._list_result(all_items, page, max_page)

    def _brand_block(self, host=""):
        rule = ""
        for _ in range(28):
            rule += "━"
        current = host if host else self.siteUrl
        return [
            "影视交流群: @channel",
            "当前主站: %s" % current,
            rule
        ]

    def _banned(self, text):
        if "导演" in text:
            return True
        if "已为您解析汇聚" in text:
            return True
        if "解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个|条|篇)", text):
            return True
        return False

    def _clean_text(self, value):
        text = strip_tags(str(value if value is not None else ""))
        text = entity_decode(text)
        text = text.replace("&#39;", "'").replace("&nbsp;", " ")
        return re.sub(r"\s+", " ", text).strip()

    def _clean_desc(self, value):
        raw = str(value if value is not None else "")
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

    def _summary(self, plat, title, desc, aid, line_text, related):
        lines = self._brand_block(plat["host"])
        body = self._clean_desc(desc)
        if body:
            lines.append(body)
            return "\n".join(lines)
        parts = ["标题：%s" % title]
        parts.append("分类：%s" % self._short_name(plat))
        parts.append("片源：%s" % line_text)
        parts.append("编号：%s" % aid)
        if related:
            names = []
            for name in related[:6]:
                names.append(self._summary_field(name))
            names = [name for name in names if name]
            if names:
                parts.append("相关推荐：%s" % "、".join(names))
        body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _related_names(self, html_text, aid):
        if not html_text:
            return []
        segments = []
        for pattern in (XQBJ_RE, ASIDE_RE, WIDGET_RE):
            for m in pattern.finditer(html_text):
                segments.append(m.group(0))
        for keyword in ("相关推荐", "相关文章", "相关视频", "猜你喜欢", "热门推荐", "推荐阅读"):
            idx = html_text.find(keyword)
            if idx != -1:
                segments.append(html_text[idx:idx + 9000])
        names = []
        seen = set()
        for seg in segments:
            for m in SUB_LINK_RE.finditer(seg):
                sid = m.group(1).strip()
                if sid == aid or sid in seen or sid in SKIP_AIDS:
                    continue
                inner = re.sub(r"<script[\s\S]*?</script>", "", m.group(2), flags=re.I)
                name = clean_title(inner)
                if not name:
                    continue
                seen.add(sid)
                names.append(name)
                if len(names) >= 6:
                    return names
        return names

    def _detail_url(self, plat, aid):
        if plat["type"] == "dj57":
            return plat["host"] + "/events/" + aid + "/"
        return plat["host"] + "/archives/" + aid + "/"

    def _fetch_detail_html(self, plat, aid):
        url = self._detail_url(plat, aid)
        html_text = self._fetch(url, plat["host"])
        if not html_text and plat["type"] == "dj57":
            url = plat["cgHost"] + "/events/" + aid + "/"
            html_text = self._fetch(url, plat["host"])
        return html_text, url

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        if not raw_id:
            raise ValueError("empty video id")
        is_feed = False
        if raw_id.startswith("feed@@"):
            is_feed = True
            segs = raw_id[6:].split("@@")
            pid = segs[0] if segs else "cgw"
            aid = segs[1] if len(segs) > 1 else ""
        else:
            segs = raw_id.split("@@")
            if len(segs) > 1:
                pid = segs[0]
                aid = segs[1]
            else:
                pid = "cgw"
                aid = segs[0]
        aid = aid.strip("/")
        if not aid or not aid.isdigit():
            raise ValueError("未找到该视频")
        plat = PLATFORMS.get(pid) or PLATFORMS["cgw"]
        pid = self._pid(plat)
        html_text, target_url = self._fetch_detail_html(plat, aid)
        if not html_text:
            raise RuntimeError("详情请求失败")
        title = self._short_name(plat) + " " + aid
        tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text, re.I)
        if tm and tm.group(1):
            title = clean_title(tm.group(1))
        desc = ""
        dm = re.search(r"<meta[^>]+name=[\"'](?:description|og:description)[\"'][^>]+content=[\"']([^\"']*)[\"']", html_text, re.I)
        if not dm:
            dm = re.search(r"<meta[^>]+property=[\"']og:description[\"'][^>]+content=[\"']([^\"']*)[\"']", html_text, re.I)
        if dm:
            desc = dm.group(1).strip()
        cover = self._format_poster(self._extract_card_pic(html_text), plat)
        related = self._related_names(html_text, aid)
        if is_feed:
            vod = self._feed_detail(raw_id, plat, pid, aid, title, desc, cover, related)
            return {"list": [vod]}
        video_urls = self._extract_video_urls(html_text)
        if not video_urls:
            pm = POST_BODY_RE.search(html_text)
            post_body = pm.group(1) if pm else html_text
            seen_sub = set()
            sub_ids = []
            for sm in SUB_LINK_RE.finditer(post_body):
                sid = sm.group(1).strip()
                if sid == aid or sid in seen_sub or sid == "139553":
                    continue
                seen_sub.add(sid)
                sub_ids.append(sid)
                if len(sub_ids) >= 6:
                    break
            for sid in sub_ids:
                s_html = self._fetch(plat["host"] + "/archives/" + sid + "/", plat["host"])
                for u in self._extract_video_urls(s_html):
                    video_urls.append(u)
                if len(video_urls) >= 10:
                    break
        if not video_urls:
            raise ValueError("未找到该视频或暂无播放线路")
        main_eps = []
        fb_eps = []
        for idx, v_url in enumerate(video_urls):
            ep_num = idx + 1
            if len(video_urls) == 1:
                ep_name = "现场实录"
            else:
                ep_name = "片段 " + ("0" + str(ep_num) if ep_num < 10 else str(ep_num))
            ep_name = ep_name.replace("$", "_").replace("#", "_")
            main_value = json.dumps({"platformId": pid, "playUrl": v_url}, ensure_ascii=False)
            fb_url = v_url.replace("https://", "http://")
            fb_value = json.dumps({"platformId": pid, "playUrl": fb_url}, ensure_ascii=False)
            main_eps.append(ep_name + "$" + main_value)
            fb_eps.append(ep_name + "$" + fb_value)
        line_text = self.lineName + "、" + self.backupLineName
        summary = self._summary(plat, title, desc, aid, line_text, related)
        if len(video_urls) > 1:
            meta = "共%s个切片" % len(video_urls)
        else:
            meta = "现场实录"
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": summary,
            "vod_play_from": self.lineName + "$$$" + self.backupLineName,
            "vod_play_url": "#".join(main_eps) + "$$$" + "#".join(fb_eps),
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

    def _feed_detail(self, raw_id, plat, pid, aid, title, desc, cover, related):
        episodes = []
        first_name = ("01 · " + title).replace("$", "_").replace("#", "_")
        first_value = json.dumps({"platformId": pid, "aid": aid, "feed": True}, ensure_ascii=False)
        episodes.append(first_name + "$" + first_value)
        pool = list(FEED_POOL)
        random.shuffle(pool)
        sampled = pool[:3]
        targets = []
        seen_aids = {aid}
        for sp_key in sampled:
            sp = PLATFORMS[sp_key]
            r_page = random.randint(1, 3)
            if r_page > 1:
                s_url = sp["host"] + "/page/" + str(r_page) + "/"
            else:
                s_url = sp["host"] + "/"
            s_html = self._fetch(s_url, sp["host"])
            if s_html:
                for card in self._parse_cards(s_html, sp, False):
                    c_aid = card["vod_id"].split("@@")[-1]
                    if c_aid and c_aid not in seen_aids:
                        seen_aids.add(c_aid)
                        targets.append({"platformId": sp_key, "aid": c_aid, "title": card["vod_name"]})
            if len(targets) >= 70:
                break
        random.shuffle(targets)
        for t in targets:
            seq = len(episodes) + 1
            seq_str = "0" + str(seq) if seq < 10 else str(seq)
            p_tag = self._short_name(PLATFORMS[t["platformId"]])
            ep_name = (seq_str + " · [" + p_tag + "] " + t["title"]).replace("$", "_").replace("#", "_")
            ep_value = json.dumps({"platformId": t["platformId"], "aid": t["aid"], "feed": True}, ensure_ascii=False)
            episodes.append(ep_name + "$" + ep_value)
        summary = self._summary(plat, title, desc, aid, self.feedLineName, related)
        meta = "连刷流 %s 条" % len(episodes)
        return {
            "vod_id": raw_id,
            "vod_name": "🔥 全网连刷·" + title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": summary,
            "vod_play_from": self.feedLineName,
            "vod_play_url": "#".join(episodes),
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        data = {}
        text = str(id or "").strip()
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    data = parsed
            except Exception:
                data = {}
        pid = str(data.get("platformId") or "cgw")
        plat = PLATFORMS.get(pid) or PLATFORMS["cgw"]
        headers = {
            "User-Agent": self._ua,
            "Referer": plat["host"] + "/"
        }
        play_url = str(data.get("playUrl") or "").strip()
        if data.get("feed") and data.get("aid"):
            aid = str(data["aid"])
            page_html, page_url = self._fetch_detail_html(plat, aid)
            urls = self._extract_video_urls(page_html)
            if urls:
                play_url = urls[0]
            else:
                for sm in SUB_LINK_ID_RE.finditer(page_html):
                    next_aid = sm.group(1)
                    if next_aid != aid and next_aid != "139553":
                        if plat["type"] == "dj57":
                            sub_url = plat["host"] + "/events/" + next_aid + "/"
                        else:
                            sub_url = plat["host"] + "/archives/" + next_aid + "/"
                        sub_html = self._fetch(sub_url, plat["host"])
                        sub_urls = self._extract_video_urls(sub_html)
                        if sub_urls:
                            play_url = sub_urls[0]
                            break
                if not play_url:
                    return {"parse": 1, "playUrl": "", "url": page_url, "header": headers}
        play_url = clean_stream_url(play_url)
        if not play_url:
            return {"parse": 1, "playUrl": "", "url": plat["host"] + "/", "header": headers}
        low = play_url.lower()
        if ".m3u8" in low or ".mp4" in low:
            return {"parse": 0, "url": play_url, "header": headers}
        if play_url.startswith("http") and ".html" not in low:
            return {"parse": 0, "url": play_url, "header": headers, "format": "hls"}
        return {"parse": 1, "playUrl": "", "url": play_url, "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

