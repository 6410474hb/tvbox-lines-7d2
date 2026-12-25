# coding=utf-8
"""复古片 vintagepornfun.com [v1-1224]
修复原版打不开：原版硬依赖 bs4（宿主无此库 import 即崩）+ base.spider 无兜底；
且站点主题已变，原 .entry-header/.rating-bar 选择器取不到标题。
本版纯标准库解析（requests 可选，缺失走 urllib），封面直连。
播放：piq.re 嵌入页提取 m3u8 直链；d000d 走 parse=1 嗅探。
"""
import html as _html
import json
import re
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        def getName(self):
            return getattr(self, "name", "Spider")
        def init(self, extend=""):
            pass
        def homeContent(self, filter):
            return {}
        def homeVideoContent(self):
            return {}
        def categoryContent(self, tid, pg, filter, extend):
            return {}
        def detailContent(self, ids):
            return {}
        def searchContent(self, key, quick, pg="1"):
            return {}
        def playerContent(self, flag, id, vipFlags):
            return {"parse": 0, "url": "", "header": {}}
        def isVideoFormat(self, url):
            return False
        def manualVideoCheck(self):
            return False
        def getDependence(self):
            return []
        def localProxy(self, params):
            return {}

try:
    import requests
except Exception:
    requests = None

HOST = "https://vintagepornfun.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
MARK = "[v1-1224]"

CLASSES = [
    ("最新更新", "latest"), ("黄金年代", "golden-age-of-porn"),
    ("50年代", "50s-porn"), ("60年代", "60s-porn"),
    ("70年代", "70s-porn"), ("80年代", "80s-porn"), ("90年代", "90s-porn"),
    ("经典影片", "classic-porn-movies"), ("复古影片", "vintage-porn-movies"),
    ("软色情", "vintage-softcore-movies"), ("戏仿", "vintage-parody-porn"),
    ("美国经典", "american-vintage-porn"), ("亚洲经典", "asian-vintage-porn"),
    ("巴西经典", "brazilian-vintage-porn"), ("丹麦经典", "danish-vintage-porn"),
    ("荷兰经典", "dutch-vintage-porn"), ("法国经典", "french-vintage-porn"),
    ("德国经典", "german-vintage-porn"), ("印度经典", "indian-vintage-porn"),
    ("意大利经典", "italian-vintage-porn"), ("日本经典", "japanese-vintage-porn"),
]

SORT_CONF = {"key": "order", "name": "排序", "value": [
    {"n": "默认", "v": ""}, {"n": "最新", "v": "date"},
    {"n": "随机", "v": "rand"}, {"n": "标题", "v": "title"},
    {"n": "热度", "v": "comment_count"}]}

TAG_CONF = {"key": "tag", "name": "标签", "value": [
    {"n": "全部", "v": ""}, {"n": "70年代", "v": "70s-porn"},
    {"n": "80年代", "v": "80s-porn"}, {"n": "90年代", "v": "90s-porn"},
    {"n": "肛交", "v": "anal-sex"}, {"n": "亚洲", "v": "asian"},
    {"n": "大胸", "v": "big-boobs"}, {"n": "金发", "v": "blonde"},
    {"n": "经典", "v": "classic"}, {"n": "喜剧", "v": "comedy"},
    {"n": "绿帽", "v": "cuckold"}, {"n": "黑人", "v": "ebony"},
    {"n": "欧洲", "v": "european"}, {"n": "法国", "v": "french"},
    {"n": "德国", "v": "german"}, {"n": "群交", "v": "group-sex"},
    {"n": "多毛", "v": "hairy-porn"}, {"n": "跨种族", "v": "interracial"},
    {"n": "意大利", "v": "italian"}, {"n": "女同", "v": "lesbian"},
    {"n": "熟女", "v": "milf"}, {"n": "乱交", "v": "orgy"},
    {"n": "户外", "v": "public-sex"}, {"n": "复古", "v": "retro"},
    {"n": "少女", "v": "teen-sex"}, {"n": "3P", "v": "threesome"},
    {"n": "老片", "v": "vintage-porn"}, {"n": "偷窥", "v": "voyeur"}]}


class Spider(_BaseSpider):
    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = HOST
        self.headers = {"User-Agent": UA, "Referer": HOST + "/"}
        self._session = requests.Session() if requests else None
        if self._session:
            self._session.headers.update(self.headers)

    def getName(self):
        return "复古片"

    def init(self, extend=""):
        try:
            if extend and isinstance(extend, str) and extend.strip().startswith("{"):
                cfg = json.loads(extend)
                if cfg.get("host"):
                    self.host = str(cfg["host"]).rstrip("/")
        except Exception:
            pass

    def isVideoFormat(self, url):
        return bool(url) and bool(re.search(r"\.(mp4|flv|m3u8)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    def getDependence(self):
        return []

    def localProxy(self, params):
        return {}

    # ---- 网络 ----
    def _fetch(self, url, referer=None, timeout=15):
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        if self._session:
            try:
                r = self._session.get(url, headers=headers, timeout=timeout)
                if r.status_code == 200:
                    r.encoding = "utf-8"
                    return r.text
            except Exception:
                pass
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    # ---- 解析 ----
    @staticmethod
    def _clean(s):
        return _html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()

    def _parse_list(self, page_html):
        videos, seen = [], set()
        for block in re.findall(r"<article\b.*?</article>", page_html, re.S):
            m = re.search(r'<a\s+href="([^"]+)"[^>]*title="([^"]*)"', block)
            if not m:
                m2 = re.search(r'<a\s+href="([^"]+)"', block)
                if not m2:
                    continue
                url, title = m2.group(1), ""
            else:
                url, title = m.group(1), m.group(2)
            if url in seen or "/category/" in url or "/tag/" in url:
                continue
            seen.add(url)
            pic = ""
            mp = re.search(r'data-main-thumb="([^"]+)"', block)
            if mp:
                pic = mp.group(1)
            else:
                mi = re.search(r'<img[^>]+(?:data-src|src)="([^"]+)"', block)
                if mi:
                    pic = mi.group(1)
            if pic and not pic.startswith("http"):
                pic = urllib.parse.urljoin(self.host, pic)
            year = ""
            my = re.search(r"\((\d{4})\)", title)
            if my:
                year = my.group(1)
            videos.append({
                "vod_id": url,
                "vod_name": self._clean(title) or url.rstrip("/").rsplit("/", 1)[-1],
                "vod_pic": pic,
                "vod_remarks": year,
            })
        return videos

    def _list_result(self, url, page):
        videos = self._parse_list(self._fetch(url))
        return {"list": videos, "page": page,
                "pagecount": page + 1 if videos else page,
                "limit": len(videos) or 20, "total": 999 if videos else 0}

    # ---- 宿主接口 ----
    def homeContent(self, filter):
        classes = [{"type_name": n, "type_id": i} for n, i in CLASSES]
        filters = {i: [SORT_CONF, TAG_CONF] for _, i in CLASSES}
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        return {"list": self._parse_list(self._fetch(self.host + "/"))[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        extend = extend or {}
        if tid == "latest":
            url = self.host + "/" if pg == "1" else "%s/page/%s/" % (self.host, pg)
        else:
            base = "%s/category/%s" % (self.host, tid)
            url = base + "/" if pg == "1" else "%s/page/%s/" % (base, pg)
        qs = []
        if extend.get("order"):
            qs.append("orderby=" + urllib.parse.quote(str(extend["order"])))
        if extend.get("tag"):
            qs.append("tag=" + urllib.parse.quote(str(extend["tag"])))
        if qs:
            url += ("&" if "?" in url else "?") + "&".join(qs)
        return self._list_result(url, int(pg) if pg.isdigit() else 1)

    def detailContent(self, ids):
        url = ids[0] if ids else ""
        page = self._fetch(url)
        if not page:
            return {"list": []}

        def og(prop):
            m = re.search(r'<meta property="og:%s" content="([^"]*)"' % prop, page)
            return self._clean(m.group(1)) if m else ""

        piq = dood = ""
        for src in re.findall(r'src=["\'](https?://[^"\']+?/e/[A-Za-z0-9]+)["\']', page):
            if "piq.re" in src and not piq:
                piq = src
            elif any(x in src for x in ("d000d", "doood", "dood", "myvidplay")) and not dood:
                dood = src
        lines, urls = [], []
        if piq:
            lines.append("文艺复兴")
            urls.append("HD$" + piq)
        if dood:
            lines.append("d000d")
            urls.append("HD$" + dood)
        if not lines:
            lines, urls = ["文艺复兴"], ["无资源$#"]
        return {"list": [{
            "vod_id": url,
            "vod_name": og("title"),
            "vod_pic": og("image"),
            "type_name": "复古片",
            "vod_year": "", "vod_area": "",
            "vod_remarks": MARK,
            "vod_actor": "", "vod_director": "",
            "vod_content": og("description"),
            "vod_play_from": "$$$".join(lines),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        pg = str(pg or "1")
        url = "%s/page/%s/?s=%s" % (self.host, pg, urllib.parse.quote(str(key)))
        return self._list_result(url, int(pg) if pg.isdigit() else 1)

    def playerContent(self, flag, id, vipFlags):
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        if id and "piq.re" in id:
            page = self._fetch(id, referer=self.host + "/")
            m = re.search(r'https?://[^"\'\s]+\.m3u8[^"\'\s]*', page)
            if m:
                return {"parse": 0, "url": m.group(0),
                        "header": {"User-Agent": UA, "Referer": id}}
        # d000d 等嵌入站有 CF，交宿主 WebView 嗅探
        return {"parse": 1, "url": id, "header": header}
