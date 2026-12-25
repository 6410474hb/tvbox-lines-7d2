# 718吃瓜 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import gzip
import json
import random
import re
import zlib
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 43

DEFAULT_HOST = "https://www.718yule.com"
DEFAULT_CDN = "https://718haibao.peiqi192192.workers.dev/img"

CATEGORIES = [
    ("feed_stream", "🔥 沉浸连刷"),
    ("home_feed", "吃瓜首页"),
    ("daily-gossip", "每日吃瓜"),
    ("top-stories", "热门吃瓜"),
    ("contrast-reveal", "反差婊曝光"),
    ("week-top", "吃瓜TOP榜"),
    ("sexbook", "网黄合集"),
    ("AINSFW", "AI成人短剧"),
    ("internet-celebrities", "抖音网红瓜"),
    ("trending-news", "社会热瓜"),
    ("model-photos", "微密圈"),
    ("fuli", "福利姬"),
    ("celebrity-scandals", "娱乐吃瓜"),
    ("entertainment-news", "娱乐圈爆料"),
]
AD_ID_BLACKLIST = {"14", "22245", "22877", "22747", "20261"}
STRICT_AD_KEYWORDS = [
    "约炮",
    "成人直播",
    "欲女的高潮",
    "欲女",
    "交友",
    "同城",
    "兼职",
    "商务合作",
    "重金求稿",
    "变现",
    "高价收购",
    "吃瓜导航",
]
FEED_POOL_CATS = [
    "daily-gossip",
    "top-stories",
    "contrast-reveal",
    "week-top",
    "trending-news",
    "home_feed",
    "internet-celebrities",
    "sexbook",
]
RAW_TITLE_REJECT = ["HOT", "热搜", "置顶", "广告", "推广"]

ASIDE_RE = re.compile(r"<aside[\s\S]*?</aside>", re.I)
WIDGET_RE = re.compile(r"<div[^>]+class=['\"][^'\"]*(?:widget|sidebar)[^'\"]*['\"][\s\S]*?</div>", re.I)
ARTICLE_RE = re.compile(r"<article[^>]*>([\s\S]*?)</article>", re.I)
POSTCARD_DIV_RE = re.compile(r"<div[^>]+class=['\"][^'\"]*post-card[^'\"]*['\"][^>]*>([\s\S]*?</div>\s*</div>)", re.I)
ARCHIVES_ID_RE = re.compile(r"/archives/(\d+)/?")
TITLE_CLASS_RE = re.compile(r"<h[234][^>]*class=['\"][^'\"]*post-card-title[^'\"]*['\"][^>]*>([\s\S]*?)</h[234]>", re.I)
TITLE_H_RE = re.compile(r"<h[234][^>]*>([\s\S]*?)</h[234]>", re.I)
DATE_META_RE = re.compile(r"itemprop=['\"](?:dateModified|datePublished)['\"][^>]+content=['\"](\d{4}-\d{2}-\d{2})", re.I)
DATE_ANY_RE = re.compile(r"(\d{4}[-/]\d{1,2}[-/]\d{1,2})")
TITLE_SUFFIX_RE = re.compile(r"\s*(?:热搜\s*HOT|HOT|置顶|独家|NEW|吃瓜\s*HOT|爆料\s*HOT|\|\s*吃瓜718)\s*$", re.I)
PIC_PATH_RE = re.compile(r"['\"](/(?:5202|718yule|upload)/[^'\"]+\.(?:webp|jpg|png|jpeg)[^'\"]*)['\"]", re.I)
POST_BODY_RE = re.compile(
    r"<div[^>]+class=['\"][^'\"]*(?:post-content|content)[^'\"]*['\"][^>]*>([\s\S]*?)"
    r"(?:<div[^>]+class=['\"][^'\"]*(?:post-footer|post-tags|comments)[^'\"]*['\"]|</article>)",
    re.I,
)
SUB_LINK_RE = re.compile(r"<a[^>]+href=['\"](?:https?://[^/]+)?/archives/(\d+)/?['\"][^>]*>([\s\S]*?)</a>", re.I)


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def decode_html(text):
    if not text:
        return ""
    out = str(text)
    out = out.replace("&amp;", "&")
    out = out.replace("&lt;", "<")
    out = out.replace("&gt;", ">")
    out = out.replace("&quot;", '"')
    out = out.replace("&#039;", "'")
    out = out.replace("&#39;", "'")
    return out


def clean_title_text(raw):
    if not raw:
        return ""
    text = re.sub(r"<[^>]+>", "", str(raw))
    text = decode_html(text)
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = TITLE_SUFFIX_RE.sub("", text)
    return text.strip()


def clean_stream_url(raw):
    if not raw:
        return ""
    clean = str(raw)
    clean = re.sub(r"\\u0068ttps", "https", clean)
    clean = re.sub(r"\\u0068ttp", "http", clean)
    clean = clean.replace("\\/", "/")
    clean = re.sub(r"\\u0026", "&", clean)
    clean = clean.replace("&quot;", "")
    clean = clean.replace('"', "")
    clean = clean.replace("'", "")
    clean = re.sub(r"[\s\]\}]+$", "", clean).strip()
    if clean.startswith("//"):
        clean = "https:" + clean
    return clean


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "718吃瓜"
        self.siteUrl = DEFAULT_HOST
        self.cdn = DEFAULT_CDN
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.backupLineName = "备用直链"
        self.feedLineName = "沉浸连刷专线"
        self.posterRatio = 1.78
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.classes = [
            {"type_id": cid, "type_name": cname} for cid, cname in CATEGORIES
        ]

    def init(self, extend=""):
        self.siteUrl = DEFAULT_HOST
        self.cdn = DEFAULT_CDN
        self.options = {}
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
        cdn = str(self.options.get("cdn") or "").strip()
        if cdn.startswith("http"):
            self.cdn = cdn.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _fetch_once(self, url, headers):
        try:
            resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
        except Exception:
            return None
        if resp.get("error"):
            return None
        code = resp.get("code", 0)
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
                raw = b""
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    raw = b""
        if 200 <= code < 400 and raw:
            try:
                return raw.decode("utf-8")
            except Exception:
                return raw.decode("utf-8", errors="ignore")
        return ""

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return ""
        url = str(target_url)
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.siteUrl + url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }
        result = self._fetch_once(url, headers)
        if result is None:
            if url.startswith("https://"):
                retry = self._fetch_once("http://" + url[8:], headers)
                return retry if retry else ""
            return ""
        return result

    def _resolve_pic(self, rel_pic):
        if not rel_pic:
            return ""
        clean = str(rel_pic).strip().strip("'\"")
        clean = re.sub(r"^https?://[^/]+/", "", clean).lstrip("/")
        return self.cdn + "/" + clean

    def _extract_card_pic(self, block):
        match = re.search(r"class=['\"][^'\"]*blog-background[^'\"]*['\"][^>]+data-pic=['\"]([^'\"]+)['\"]", block, re.I)
        if not match:
            match = re.search(r"data-pic=['\"]([^'\"]+)['\"]", block, re.I)
        if match:
            cand = match.group(1).strip()
            if "listzw" not in cand and "placeholder" not in cand:
                return cand
        match = re.search(r"<meta[^>]+itemprop=['\"]image['\"][^>]+content=['\"]([^'\"]+)['\"]", block, re.I)
        if match:
            cand = match.group(1).strip()
            if "listzw" not in cand and "placeholder" not in cand:
                return cand
        match = PIC_PATH_RE.search(block)
        if match:
            cand = match.group(1).strip()
            if "listzw" not in cand and "placeholder" not in cand:
                return cand
        return ""

    def _parse_cards(self, html_text, is_feed):
        raw = str(html_text or "")
        clean = ASIDE_RE.sub("", raw)
        clean = WIDGET_RE.sub("", clean)
        items = []
        seen = set()
        blocks = [m.group(1) for m in ARTICLE_RE.finditer(clean)]
        if not blocks:
            blocks = [m.group(1) for m in POSTCARD_DIV_RE.finditer(clean)]
        for block in blocks:
            sponsored = 'rel="sponsored nofollow"' in block
            sponsored = sponsored or 'itemprop="sponsor"' in block
            sponsored = sponsored or "_czc.push" in block
            sponsored = sponsored or "sticky" in block
            sponsored = sponsored or "post-sticky" in block
            if sponsored:
                continue
            id_match = ARCHIVES_ID_RE.search(block)
            if not id_match:
                continue
            aid = id_match.group(1).strip()
            if aid in seen or aid in AD_ID_BLACKLIST:
                continue
            title_match = TITLE_CLASS_RE.search(block) or TITLE_H_RE.search(block)
            raw_title = ""
            if title_match:
                raw_title = title_match.group(1)
                cut = re.search(r"<div|<span|<p", raw_title, re.I)
                if cut:
                    raw_title = raw_title[:cut.start()]
            rejected = False
            for marker in RAW_TITLE_REJECT:
                if marker in raw_title:
                    rejected = True
                    break
            if rejected:
                continue
            name = clean_title_text(raw_title) if raw_title else ""
            if not name:
                plain = re.sub(r"<[^>]+>", " ", block).strip()
                name = clean_title_text(plain[:60]) if plain else ("热点爆料 " + aid)
            has_ad = False
            for keyword in STRICT_AD_KEYWORDS:
                if keyword in name:
                    has_ad = True
                    break
            if has_ad or not name:
                continue
            seen.add(aid)
            post_date = ""
            date_match = DATE_META_RE.search(block)
            if date_match:
                post_date = date_match.group(1).strip()
            else:
                date_match = DATE_ANY_RE.search(block)
                if date_match:
                    post_date = date_match.group(1).strip()
            pic = self._extract_card_pic(block)
            resolved = self._resolve_pic(pic) if pic else ""
            if is_feed:
                remarks = format_remarks(self.brandName, "连刷起播")
                vid = "feed@@" + aid
            else:
                remarks = format_remarks(self.brandName, post_date if post_date else "现场实录")
                vid = aid
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": resolved,
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": self.posterRatio},
            })
        return items

    def _extract_video_urls(self, html_text):
        if not html_text:
            return []
        video_list = []
        for cfg_match in re.finditer(r"data-config=(['\"])([\s\S]*?)\1", html_text, re.I):
            raw_cfg = decode_html(cfg_match.group(2))
            url2_match = re.search(r"['\"]url2['\"]\s*:\s*['\"]([^'\"]+)['\"]", raw_cfg)
            if url2_match and url2_match.group(1):
                video_list.append(url2_match.group(1))
            url_match = re.search(r"['\"]url['\"]\s*:\s*['\"]([^'\"]+)['\"]", raw_cfg)
            if url_match and url_match.group(1) and url_match.group(1) != "null":
                video_list.append(url_match.group(1))
        if not video_list:
            container = re.search(r"id=['\"]article-videos['\"][^>]+data-url=(['\"])([\s\S]*?)\1", html_text, re.I)
            if not container:
                container = re.search(r"data-url=(['\"])([\s\S]*?)\1", html_text, re.I)
            if container:
                raw_val = decode_html(container.group(2)).strip()
                if raw_val.startswith("["):
                    try:
                        parsed = json.loads(raw_val)
                        if isinstance(parsed, list):
                            video_list = [v for v in parsed if isinstance(v, str)]
                    except Exception:
                        video_list = re.findall(r"https?://[^\s\"'<>]+", raw_val)
                elif raw_val:
                    video_list = [raw_val]
        if not video_list:
            for video_match in re.finditer(r"<video[^>]+>", html_text, re.I):
                src_match = re.search(r"(?:data-hls-src|data-src|src)=['\"]([^'\"]+)['\"]", video_match.group(0), re.I)
                if src_match and src_match.group(1):
                    video_list.append(src_match.group(1))
        if not video_list:
            pattern = r"['\"](https?:[/\\]+[^'\"\s]+\.(?:m3u8|mp4)[^'\"\s]*)['\"]"
            for stream_match in re.finditer(pattern, html_text, re.I):
                video_list.append(stream_match.group(1))
        seen = set()
        result = []
        for value in video_list:
            cleaned = clean_stream_url(value)
            if cleaned and cleaned not in seen and "logo" not in cleaned:
                seen.add(cleaned)
                result.append(cleaned)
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
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _max_page(self, html_text, cid=""):
        nums = []
        text = html_text or ""
        nums += [int(x) for x in re.findall(r"/page/(\d+)/", text)]
        nums += [int(x) for x in re.findall(r"[?&]page=(\d+)", text)]
        if cid and cid not in ("feed_stream", "home_feed", "index", "home"):
            nums += [int(x) for x in re.findall(r"/category/%s/(\d+)/" % re.escape(cid), text)]
            nums += [int(x) for x in re.findall(r"/category/%s/page/(\d+)/" % re.escape(cid), text)]
        nums += [int(x) for x in re.findall(r"/search/[^/\"']+/(\d+)/", text)]
        return max(nums) if nums else 0

    def _list_result(self, items, page, max_page):
        if not items:
            return self._empty(page)
        pagecount = max_page if max_page >= page else page + 1
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 0}

    def homeContent(self, filter):
        return {"class": [dict(item) for item in self.classes]}

    def homeVideoContent(self):
        html_text = self._fetch(self.siteUrl + "/")
        if not html_text:
            html_text = self._fetch(self.siteUrl)
        items = self._parse_cards(html_text, False)
        return {"list": items[:12]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "").strip("/")
        is_feed = (cid == "feed_stream")
        if is_feed or cid in ("home_feed", "index", "home", ""):
            if page > 1:
                urls = [
                    self.siteUrl + "/page/" + str(page) + "/",
                    self.siteUrl + "/index.php/page/" + str(page) + "/",
                    self.siteUrl + "/?page=" + str(page),
                ]
            else:
                urls = [self.siteUrl + "/", self.siteUrl]
        else:
            if page > 1:
                urls = [
                    self.siteUrl + "/category/" + cid + "/" + str(page) + "/",
                    self.siteUrl + "/category/" + cid + "/?page=" + str(page),
                ]
            else:
                urls = [
                    self.siteUrl + "/category/" + cid + "/",
                    self.siteUrl + "/category/" + cid,
                ]
        items = []
        max_page = 0
        for url in urls:
            html_text = self._fetch(url)
            if html_text:
                items = self._parse_cards(html_text, is_feed)
                if items:
                    max_page = self._max_page(html_text, cid)
                    break
        if is_feed and items:
            random.shuffle(items)
        return self._list_result(items, page, max_page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page)
        encoded = quote(keyword, safe="")
        if page > 1:
            url = self.siteUrl + "/search/" + encoded + "/" + str(page) + "/"
        else:
            url = self.siteUrl + "/search/" + encoded + "/"
        html_text = self._fetch(url)
        items = self._parse_cards(html_text, False)
        return self._list_result(items, page, self._max_page(html_text))

    def _fold(self, value):
        text = decode_html(str(value or ""))
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _count_copy(self, text):
        if "解析汇聚" in text:
            return True
        return bool(re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text))

    def _purify(self, value):
        text = self._fold(value)
        text = text.replace("已为您解析汇聚", "")
        text = text.replace("导演", "")
        return self._fold(text)

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule,
        ]

    def _summary(self, title, desc, aid, line_label, related_names):
        lines = self._brand_block()
        body = ""
        if desc:
            kept = []
            for raw_line in str(desc).splitlines():
                folded = self._fold(raw_line)
                if not folded:
                    continue
                if "导演" in folded or self._count_copy(folded):
                    continue
                kept.append(folded)
            body = self._fold(" ".join(kept))
            if "导演" in body or self._count_copy(body):
                body = ""
        if not body:
            parts = []
            clean_title = self._purify(title)
            if clean_title:
                parts.append("标题：%s" % clean_title)
            parts.append("分类：718吃瓜")
            parts.append("片源：%s" % self._purify(line_label))
            parts.append("编号：%s" % aid)
            names = []
            for name in related_names[:6]:
                clean_name = self._purify(name)
                if clean_name:
                    names.append(clean_name)
            if names:
                parts.append("相关推荐：%s" % "、".join(names))
            while parts:
                body = " · ".join(parts)
                if "导演" not in body and not self._count_copy(body):
                    break
                parts = parts[:-1]
            else:
                body = ""
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _related(self, html_text, start_aid):
        body_match = POST_BODY_RE.search(html_text or "")
        post_body = body_match.group(1) if body_match else (html_text or "")
        targets = []
        seen = set()
        for sub_match in SUB_LINK_RE.finditer(post_body):
            sub_id = sub_match.group(1)
            if sub_id == start_aid or sub_id in seen or sub_id in AD_ID_BLACKLIST:
                continue
            seen.add(sub_id)
            sub_title = re.sub(r"<[^>]+>", "", sub_match.group(2))
            sub_title = re.sub(r"[\$#\r\n\t]", "", sub_title).strip()
            sub_title = self._fold(sub_title)
            targets.append((sub_id, sub_title))
            if len(targets) >= 6:
                break
        return targets

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        is_feed = False
        if raw_id.startswith("feed@@"):
            is_feed = True
            parts = raw_id.split("@@")
            start_aid = parts[1] if len(parts) > 1 else ""
        else:
            start_aid = raw_id
        start_aid = str(start_aid or "").strip("/")
        if not start_aid.isdigit():
            raise ValueError("未找到该视频")
        html_text = self._fetch(self.siteUrl + "/archives/" + start_aid + "/")
        if not html_text:
            raise RuntimeError("详情请求失败")
        title = "热点爆料 " + start_aid
        title_match = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text, re.I)
        if title_match:
            title = clean_title_text(title_match.group(1))
        desc = ""
        desc_match = re.search(r"<meta[^>]+name=['\"]description['\"][^>]+content=['\"]([^'\"]*)['\"]", html_text, re.I)
        if not desc_match:
            desc_match = re.search(r"<meta[^>]+property=['\"]og:description['\"][^>]+content=['\"]([^'\"]*)['\"]", html_text, re.I)
        if desc_match:
            desc = desc_match.group(1).strip()
        cover = ""
        cover_match = PIC_PATH_RE.search(html_text)
        if cover_match and "listzw" not in cover_match.group(1) and "placeholder" not in cover_match.group(1):
            cover = cover_match.group(1).strip()
        if not cover:
            cover_match = re.search(r"content=['\"]([^'\"]+\.(?:webp|jpg|png|jpeg)[^'\"]*)['\"]", html_text, re.I)
            if cover_match and "listzw" not in cover_match.group(1) and "placeholder" not in cover_match.group(1):
                cover = cover_match.group(1).strip()
        resolved_cover = self._resolve_pic(cover) if cover else ""
        related_targets = self._related(html_text, start_aid)
        related_names = [name for _, name in related_targets]
        if is_feed:
            return {"list": [self._feed_detail(raw_id, start_aid, title, desc, resolved_cover, related_names)]}
        video_urls = self._extract_video_urls(html_text)
        if not video_urls:
            for sub_id, _sub_title in related_targets:
                sub_html = self._fetch(self.siteUrl + "/archives/" + sub_id + "/")
                for url in self._extract_video_urls(sub_html):
                    video_urls.append(url)
        if not video_urls:
            raise ValueError("未找到该视频或暂无播放线路")
        main_eps = []
        backup_eps = []
        for idx, url in enumerate(video_urls):
            if len(video_urls) == 1:
                ep_name = "现场实录"
            else:
                seq = idx + 1
                ep_name = "片段 " + ("0" + str(seq) if seq < 10 else str(seq))
            ep_name = ep_name.replace("$", "_").replace("#", "_")
            main_value = json.dumps({"playUrl": url, "aid": start_aid}, ensure_ascii=False)
            backup_value = json.dumps({"playUrl": url.replace("https://", "http://"), "aid": start_aid}, ensure_ascii=False)
            main_eps.append(ep_name + "$" + main_value)
            backup_eps.append(ep_name + "$" + backup_value)
        line_label = self.lineName + "、" + self.backupLineName
        summary = self._summary(title, desc, start_aid, line_label, related_names)
        if len(video_urls) > 1:
            remarks = format_remarks(self.brandName, "共" + str(len(video_urls)) + "个片段")
        else:
            remarks = format_remarks(self.brandName, "现场实录")
        play_from = self.lineName + "$$$" + self.backupLineName
        play_url = "#".join(main_eps) + "$$$" + "#".join(backup_eps)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": resolved_cover,
            "vod_bg": resolved_cover,
            "vod_background": resolved_cover,
            "vod_banner": resolved_cover,
            "vod_remarks": remarks,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": summary,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _feed_detail(self, raw_id, start_aid, title, desc, cover, related_names):
        episodes = []
        first = ("01 · " + title).replace("$", "_").replace("#", "_")
        first_value = json.dumps({"aid": start_aid, "feed": True}, ensure_ascii=False)
        episodes.append(first + "$" + first_value)
        pool = list(FEED_POOL_CATS)
        random.shuffle(pool)
        sampled = pool[:3]
        targets = []
        seen = {start_aid}
        for sec in sampled:
            random_page = random.randint(1, 3)
            if sec == "home_feed":
                url = self.siteUrl + "/page/" + str(random_page) + "/" if random_page > 1 else self.siteUrl + "/"
            else:
                if random_page > 1:
                    url = self.siteUrl + "/category/" + sec + "/" + str(random_page) + "/"
                else:
                    url = self.siteUrl + "/category/" + sec + "/"
            section_html = self._fetch(url)
            if section_html:
                for card in self._parse_cards(section_html, False):
                    card_aid = card["vod_id"]
                    if card_aid not in seen and card_aid not in AD_ID_BLACKLIST:
                        seen.add(card_aid)
                        targets.append((card_aid, card["vod_name"]))
            if len(targets) >= 70:
                break
        random.shuffle(targets)
        for target_aid, target_title in targets:
            seq = len(episodes) + 1
            seq_str = "0" + str(seq) if seq < 10 else str(seq)
            ep_name = (seq_str + " · " + target_title).replace("$", "_").replace("#", "_")
            ep_value = json.dumps({"aid": target_aid, "feed": True}, ensure_ascii=False)
            episodes.append(ep_name + "$" + ep_value)
        summary = self._summary(title, desc, start_aid, self.feedLineName, related_names)
        return {
            "vod_id": raw_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(self.brandName, "连刷流 " + str(len(episodes)) + " 条"),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": summary,
            "vod_play_from": self.feedLineName,
            "vod_play_url": "#".join(episodes),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as error:
            return {"list": [], "msg": str(error)}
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
            parsed = json.loads(id)
            if isinstance(parsed, dict):
                data = parsed
        except Exception:
            data = {}
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
        }
        play_url = str(data.get("playUrl") or "")
        if data.get("feed") and data.get("aid"):
            aid = str(data["aid"])
            if not aid.isdigit():
                return {"parse": 0, "url": "", "header": headers, "msg": "播放参数无效"}
            page_html = self._fetch(self.siteUrl + "/archives/" + aid + "/")
            urls = self._extract_video_urls(page_html)
            if urls:
                play_url = urls[0]
            if not play_url:
                return {
                    "parse": 1,
                    "playUrl": "",
                    "url": self.siteUrl + "/archives/" + aid + "/",
                    "header": headers,
                }
        if not play_url:
            return {"parse": 0, "url": "", "header": headers, "msg": "播放参数无效"}
        result = {"parse": 0, "url": play_url, "header": headers}
        low = play_url.lower()
        has_suffix = ".m3u8" in low or ".mp4" in low or ".flv" in low or ".mkv" in low
        if play_url.startswith("http") and not has_suffix:
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

