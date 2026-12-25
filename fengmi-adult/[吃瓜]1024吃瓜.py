# 1024吃瓜 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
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

DEFAULT_HOST = "https://1024cg.com"
DEFAULT_PIC_CDN = "https://pic.gyezbp.cn"
DEFAULT_IMG_WORKER = "https://1024chigua.yishengheqiu7679.workers.dev"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
BRAND_NAME = "1024吃瓜"
LINE_NAME = "默认线路"
PAGE_SIZE = 20
PIC_RATIO = 2.03
TIMEOUT_MS = 8000

CATEGORIES = [
    ("feed_stream", "🔥 沉浸连刷"),
    ("root_home", "全部最新"),
    ("cgkx", "吃瓜日报"),
    ("mrds", "每日大赛"),
    ("aidj", "AI短剧"),
    ("hjll", "海角乱伦"),
    ("crxs", "AV剧场"),
    ("xsxy", "校园大瓜"),
    ("mrdg", "热门事件"),
    ("whmx", "网红明星"),
    ("hwcg", "反差黑料"),
    ("wyfl", "原创大神"),
    ("lqtj", "暗网资讯"),
    ("jxdg", "吃瓜精选"),
    ("crdm", "成人动漫"),
    ("kpjx", "看片精选"),
]
CATEGORY_NAME_MAP = dict(CATEGORIES)

FEED_POOL = [
    "cgkx",
    "mrds",
    "aidj",
    "hjll",
    "crxs",
    "xsxy",
    "mrdg",
    "whmx",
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
MEDIA_SUFFIXES = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".ts",
    ".mpd",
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
CATEGORY_LINK_RE = re.compile(r"/category/([a-z0-9]+)/", re.I)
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
    clean = clean.strip()
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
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

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def _headers(self):
        return {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _decompress(self, raw, headers):
        enc = ""
        if isinstance(headers, dict):
            for key in headers:
                if str(key).lower() == "content-encoding":
                    enc = str(headers[key] or "")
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

    def _req_once(self, url):
        try:
            resp = self.net.req(url, {
                "headers": self._headers(),
                "timeout": TIMEOUT_MS,
                "callTimeout": 20000,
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

    def _fetch_result(self, url):
        target = url
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.host + target
        text, code, err = self._req_once(target)
        if err and target.startswith("https://"):
            text, code, err = self._req_once("http://" + target[8:])
        if err:
            text, code, err = self._req_once(target)
        return text, code, err

    def _fetch(self, url):
        text, code, err = self._fetch_result(url)
        if err:
            return ""
        if 200 <= code < 400 and text:
            return text
        return ""

    def _format_poster(self, raw_pic):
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
        if self.img_worker:
            return self.img_worker + "/?url=" + quote(p, safe="")
        return p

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
                        "ratio": PIC_RATIO,
                    },
                },
            })
        return items

    def _extract_video_urls(self, html_content):
        html_content = html_content or ""
        seen = set()
        result = []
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
            episodes.append(name + "$" + json.dumps({"playUrl": u, "aid": aid}, ensure_ascii=False))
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
        html = self._fetch(self.host + "/")
        items = self._parse_card_list(html, False)[:12]
        return {"list": [it["vod"] for it in items]}

    def _page_form(self, items, page):
        return {
            "list": items,
            "page": page,
            "pagecount": (page + 1) if items else page,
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
        if is_feed or cid in ("root_home", "index", "home"):
            url = (self.host + "/page/" + str(page) + "/") if page > 1 else (self.host + "/")
        else:
            url = (self.host + "/category/" + cid + "/" + str(page) + "/") if page > 1 else (self.host + "/category/" + cid + "/")
        html = self._fetch(url)
        items = self._parse_card_list(html, is_feed)
        if is_feed and items:
            random.shuffle(items)
        return self._page_form([it["vod"] for it in items], page)

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() else 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_form([], page)
        enc = quote(keyword, safe="")
        url = (self.host + "/search/" + enc + "/" + str(page) + "/") if page > 1 else (self.host + "/search/" + enc + "/")
        html = self._fetch(url)
        items = self._parse_card_list(html, False)
        return self._page_form([it["vod"] for it in items], page)

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]
        return "\n".join(lines)

    def _detail_categories(self, html):
        names = []
        idx = (html or "").find("BreadcrumbList")
        if idx < 0:
            return names
        seg = html[idx:idx + 2000]
        seen = set()
        for m in CATEGORY_LINK_RE.finditer(seg):
            cid = m.group(1)
            if cid in seen:
                continue
            seen.add(cid)
            if cid in CATEGORY_NAME_MAP:
                names.append(CATEGORY_NAME_MAP[cid])
        return names

    def _summary(self, desc, title, aid, cat_names, related_titles):
        block = self._brand_block()
        if desc:
            return block + "\n" + desc.replace("导演", "")
        fallback = [
            "标题：" + title,
            "分类：" + "、".join(cat_names),
            "片源：" + LINE_NAME,
            "编号：" + aid,
        ]
        if related_titles:
            fallback.append("相关推荐：" + "、".join(related_titles[:6]))
        return block + "\n" + "\n".join(fallback)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for raw_id in ids:
            vod, err = self._detail(str(raw_id))
            if err:
                return {
                    "list": [],
                    "msg": err,
                }
            vods.append(vod)
        return {"list": vods}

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
        if not aid:
            return None, "未找到该影片"
        target_url = self.host + "/archives/" + aid + "/"
        html, code, err = self._fetch_result(target_url)
        if not err and code == 404:
            html, code, err = self._fetch_result(target_url)
        if err:
            return None, "网络请求失败，请稍后重试"
        if code == 404:
            return None, "未找到该影片"
        if not 200 <= code < 400:
            return None, "详情请求失败（HTTP " + str(code) + "）"
        title = ref_title if ref_title else ("热点爆料 " + aid)
        m_h1 = H1_RE.search(html)
        if m_h1:
            title = clean_title(m_h1.group(1))
        desc = ""
        m_desc = DESC_RE.search(html)
        if m_desc:
            desc = m_desc.group(1).strip()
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
        poster = self._format_poster(cover) if cover else ""
        cat_names = self._detail_categories(html)
        if is_feed:
            vod = self._feed_detail(raw, aid, title, desc, poster, cat_names)
        else:
            vod = self._normal_detail(raw, aid, title, desc, poster, html, cat_names)
        return vod, ""

    def _feed_detail(self, raw, aid, title, desc, poster, cat_names):
        episodes = []
        first_name = ("01 · " + title).replace("$", "_").replace("#", "_")
        episodes.append(first_name + "$" + json.dumps({"aid": aid, "feedFetch": 1}, ensure_ascii=False))
        pool = FEED_POOL[:]
        random.shuffle(pool)
        urls = []
        for sec in pool[:3]:
            r_page = random.randint(1, 3)
            if sec == "root_home":
                urls.append((self.host + "/page/" + str(r_page) + "/") if r_page > 1 else (self.host + "/"))
            else:
                urls.append((self.host + "/category/" + sec + "/" + str(r_page) + "/") if r_page > 1 else (self.host + "/category/" + sec + "/"))
        pages = self.net.map(urls, lambda u, i: self._fetch(u), 4)
        targets = []
        seen = {aid}
        for sample_html in pages:
            if sample_html:
                for card in self._parse_card_list(sample_html, False):
                    card_aid = card["aid"]
                    if card_aid not in seen and card_aid != "139553":
                        seen.add(card_aid)
                        targets.append({
                            "aid": card_aid,
                            "title": card["title"],
                        })
            if len(targets) >= 70:
                break
        random.shuffle(targets)
        for t in targets:
            seq = len(episodes) + 1
            seq_str = ("0" + str(seq)) if seq < 10 else str(seq)
            name = (seq_str + " · " + t["title"]).replace("$", "_").replace("#", "_")
            episodes.append(name + "$" + json.dumps({"aid": t["aid"], "feedFetch": 1}, ensure_ascii=False))
        related_titles = [t["title"] for t in targets]
        vod = {
            "vod_id": raw,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": "影视 | 连刷流 " + str(len(episodes)) + " 条",
            "vod_content": self._summary(desc, title, aid, cat_names, related_titles),
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def _normal_detail(self, raw, aid, title, desc, poster, html, cat_names):
        episodes = self._episodes_from_html(html, "片段", aid)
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
            sub_tasks.append({
                "id": sub_id,
                "label": label,
            })
            if len(sub_tasks) >= 6:
                break
        related_titles = [t["label"] for t in sub_tasks]
        if not episodes:
            sub_pages = self.net.map(sub_tasks, lambda t, i: self._fetch(self.host + "/archives/" + t["id"] + "/"), 4)
            for task, sub_html in zip(sub_tasks, sub_pages):
                if sub_html:
                    episodes.extend(self._episodes_from_html(sub_html, task["label"], task["id"]))
                if len(episodes) >= 10:
                    break
        if not episodes:
            fallback_name = "正片"
            episodes.append(fallback_name + "$" + json.dumps({"aid": aid, "feedFetch": 1}, ensure_ascii=False))
        remarks = ("影视 | 共" + str(len(episodes)) + "个片段") if len(episodes) > 1 else "影视 | 正片实录"
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": remarks,
            "vod_content": self._summary(desc, title, aid, cat_names, related_titles),
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def _direct_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        low = url.lower()
        if not any(suf in low for suf in MEDIA_SUFFIXES):
            result["format"] = "hls"
        return result

    def _honest_failure(self, msg):
        return {
            "parse": 0,
            "url": "",
            "msg": msg,
        }

    def playerContent(self, flag, pid, vipFlags):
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
        if data is not None and data.get("playUrl"):
            return self._direct_result(str(data["playUrl"]), headers)
        if data is not None and data.get("feedFetch"):
            aid = str(data.get("aid") or "")
            if not aid:
                return self._honest_failure("缺少播放标识")
            page_html, code, err = self._fetch_result(self.host + "/archives/" + aid + "/")
            if err:
                return self._honest_failure("网络请求失败，请稍后重试")
            if code == 404:
                return self._honest_failure("未找到该影片")
            urls = self._extract_video_urls(page_html)
            if urls:
                return self._direct_result(urls[0], headers)
            for m_sub in SUBLINK_SIMPLE_RE.finditer(page_html):
                next_aid = m_sub.group(1)
                if next_aid != aid and next_aid != "139553":
                    sub_html = self._fetch(self.host + "/archives/" + next_aid + "/")
                    sub_urls = self._extract_video_urls(sub_html)
                    if sub_urls:
                        return self._direct_result(sub_urls[0], headers)
            return self._honest_failure("未解析到播放直链")
        if isinstance(pid, str) and pid.startswith("http"):
            return self._direct_result(pid, headers)
        return self._honest_failure("缺少播放标识")

