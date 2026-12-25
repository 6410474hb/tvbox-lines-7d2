# -*- coding: utf-8 -*-
# 玉羞园 —— 蜘蛛源（xv 模板站型）
import re
import json
import time
import gzip
import ssl
import urllib.parse

try:
    import requests as _requests
except Exception:
    _requests = None

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")

NAME = "玉羞园"

# 域名池：www 最稳；n-YYYYMMDD / m 为同一台服务器的别名（实测全部 200 且内容一致）
DOMAINS = [
    "https://www.yxy786.icu",
    "https://n-20261029.yxy786.icu",
    "https://m.yxy786.icu",
    "https://yxy786.icu",
]

# (tid, 名称, 分类路径 slug) —— 实测 38 类全部有数据
CATS = [
    ("12", "肛交", "Anal-12"),
    ("13", "少女", "Teen-13"),
    ("14", "美臀", "Ass-14"),
    ("15", "口交", "Blowjob-15"),
    ("16", "拉丁裔", "Latina-16"),
    ("18", "射顏", "Cumshot-18"),
    ("19", "辣媽", "Milf-19"),
    ("20", "金髮", "Blonde-20"),
    ("22", "塗油", "Oiled-22"),
    ("23", "巨乳", "Big_Tits-23"),
    ("24", "巨臀", "Big_Ass-24"),
    ("25", "褐发", "Brunette-25"),
    ("26", "女同", "Lesbian-26"),
    ("27", "異族", "Interracial-27"),
    ("28", "絲襪", "Stockings-28"),
    ("30", "黑人", "Black_Woman-30"),
    ("31", "紅髮", "Redhead-31"),
    ("32", "亞洲的", "Asian_Woman-32"),
    ("33", "自慰", "Solo_and_Masturbation-33"),
    ("34", "巨屌", "Big_Cock-34"),
    ("38", "成熟", "Mature-38"),
    ("40", "中出", "Creampie-40"),
    ("51", "胖女", "bbw-51"),
    ("56", "喷出", "Squirting-56"),
    ("58", "摄像頭", "Cam_Porn-58"),
    ("62", "雙性戀", "Bi_Sexual-62"),
    ("65", "业余", "Amateur-65"),
    ("69", "羣交", "Gangbang-69"),
    ("81", "家庭乱搞", "Fucked_Up_Family-81"),
    ("83", "性感内衣", "Lingerie-83"),
    ("89", "印度的", "Indian-89"),
    ("159", "阿拉伯", "Arab-159"),
    ("165", "拳交", "Fisting-165"),
    ("167", "裂开", "Gapes-167"),
    ("229", "ASMR", "ASMR-229"),
    ("235", "调教", "Femdom-235"),
    ("237", "出轨背叛/火辣妻子", "Cuckold-237"),
    ("239", "AI（人工智能）", "AI-239"),
]
CAT_MAP = dict((t, s) for t, _n, s in CATS)

# ---- 筛选维度（4 维全部实测「换值结果不重合」，且可任意组合 / 带分页）----
SORTS = [("", "相关度"), ("uploaddate", "最新"), ("rating", "评分"),
         ("length", "时长"), ("views", "播放量")]
DATES = [("", "全部时间"), ("today", "最近3天"), ("week", "本周"),
         ("month", "本月"), ("3month", "近3月"), ("6month", "近半年")]
DURS = [("", "全部时长"), ("1-3min", "1-3分钟"), ("3-10min", "3-10分钟"),
        ("10-20min", "10-20分钟"), ("20min_more", "20分钟以上")]
QUALS = [("", "全部画质"), ("hd", "720P+"), ("1080P", "1080P+")]

FILTER_GROUPS = [
    {"key": "s", "name": "排序", "value": [{"n": n, "v": v} for v, n in SORTS]},
    {"key": "m", "name": "时间", "value": [{"n": n, "v": v} for v, n in DATES]},
    {"key": "d", "name": "时长", "value": [{"n": n, "v": v} for v, n in DURS]},
    {"key": "q", "name": "画质", "value": [{"n": n, "v": v} for v, n in QUALS]},
]
_ALLOWED = {
    "s": set(v for v, _n in SORTS if v),
    "m": set(v for v, _n in DATES if v),
    "d": set(v for v, _n in DURS if v),
    "q": set(v for v, _n in QUALS if v),
}
_FLT_ORDER = ("s", "m", "d", "q")

# 卡片：<div id="video_<eid>" ... class="frame-block thumb-block  ">
_CARD_HEAD = re.compile(r'<div\s+id="video_[^"]*"', re.I)
_CARD_A = re.compile(r'<a\s+href="(/video\.[^"]+)"', re.I)
_CARD_T1 = re.compile(r'<p\s+class="title">\s*<a[^>]*?title="([^"]*)"', re.I | re.S)
_CARD_T2 = re.compile(r'<p\s+class="title">\s*<a[^>]*?>([^<]*)', re.I | re.S)
_CARD_PIC = re.compile(r'data-src="([^"]+)"', re.I)
_CARD_PIC2 = re.compile(r'data-mzl="([^"]+)"', re.I)
_CARD_DUR = re.compile(r'<span\s+class="duration">\s*([^<]*?)\s*</span>', re.I)
_CARD_MARK = re.compile(r'<span\s+class="video-(?:hd|sd)-mark">\s*([^<]*?)\s*</span>', re.I)
_LAST_PAGE = re.compile(r'href="([^"]*)"\s+class="last-page"[^>]*>\s*(\d+)\s*<', re.I)
_PAGE_NUM = re.compile(r'[?&]p=(\d+)|/(\d+)"\s*>', re.I)


def _ssl_ctx():
    try:
        c = ssl.create_default_context()
        c.check_hostname = False
        c.verify_mode = ssl.CERT_NONE
        return c
    except Exception:
        return None


def _opener():
    import urllib.request
    try:
        return urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPSHandler(context=_ssl_ctx()))
    except Exception:
        return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _clean(t):
    if not t:
        return ""
    t = re.sub(r"<[^>]+>", "", t)
    t = (t.replace("&amp;", "&").replace("&quot;", '"').replace("&#039;", "'")
         .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
         .replace("&nbsp;", " "))
    return re.sub(r"\s+", " ", t).strip()


def _u8(u):
    """把 URL 里的非 ASCII 百分号编码，避免 urllib 抛 UnicodeEncodeError"""
    if not u:
        return u
    try:
        u.encode("ascii")
        return u
    except Exception:
        p = urllib.parse.urlsplit(u)
        q = urllib.parse.quote(p.query, safe="=&%")
        return urllib.parse.urlunsplit((p.scheme, p.netloc,
                                        urllib.parse.quote(p.path, safe="/%"),
                                        q, p.fragment))


class Spider(object):
    def __init__(self):
        self.site = DOMAINS[0]
        self.name = NAME
        self.header = {
            "User-Agent": _UA,
            "Referer": self.site + "/",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip",
        }
        self.s = self.session = self.sess = _requests.Session() if _requests else None
        if self.s is not None:
            try:
                self.s.trust_env = False
            except Exception:
                pass
        self._op = _opener()
        self._extend = {}
        self._probed = False
        self._home = None
        self._cache = {}
        self.use_proxy = False

    # ------------------------------------------------------------------ 基础
    def init(self, extend=""):
        try:
            self._extend = json.loads(extend) if isinstance(extend, str) and extend.strip().startswith("{") else (extend if isinstance(extend, dict) else {})
        except Exception:
            self._extend = {}
        try:
            self.use_proxy = str(self._extend.get("m3u8") or "").lower() == "proxy"
        except Exception:
            self.use_proxy = False
        return self

    def getDependence(self):
        return []

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def action(self, action):
        return {}

    def isVideoFormat(self, url):
        if not url:
            return False
        u = str(url).lower()
        return u.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".avi")) or "m3u8" in u

    def _bytes(self, url, referer=None, timeout=8):
        if not url:
            return b""
        url = _u8(url)
        h = dict(self.header)
        if referer:
            h["Referer"] = referer
        if self.s is not None:
            try:
                r = self.s.get(url, headers=h, timeout=timeout, allow_redirects=True)
                if r.status_code < 400 and r.content:
                    return r.content
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=h)
            with self._op.open(req, timeout=timeout) as resp:
                b = resp.read()
                ce = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in ce:
                    try:
                        b = gzip.decompress(b)
                    except Exception:
                        pass
                return b or b""
        except Exception:
            return b""

    def _get(self, url, referer=None, retry=1, timeout=8):
        for i in range(retry + 1):
            b = self._bytes(url, referer=referer, timeout=timeout)
            if b:
                t = b.decode("utf-8", "ignore")
                if t:
                    return t
            if i < retry:
                time.sleep(0.4 * (i + 1))
        return ""

    def _u(self, u):
        if not u:
            return u
        u = str(u).strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        base = self.site.rstrip("/")
        if u.startswith("/"):
            return base + u
        return base + "/" + u.lstrip("/")

    # -------------------------------------------------------------- 域名自愈
    def _probe(self, force=False):
        if self._probed and not force:
            return True
        for d in DOMAINS:
            h = self._get(d + "/", retry=0, timeout=5)
            if h and 'id="video_' in h:
                self.site = d
                self.header["Referer"] = d + "/"
                self._home = h
                self._probed = True
                return True
        # 末位兜底：n-<今天> / n-<明天> 别名（实测任意日期前缀都指向同一服务器）
        try:
            import datetime
            now = datetime.datetime.now()
            for k in (0, 1, -1):
                dd = (now + datetime.timedelta(days=k)).strftime("%Y%m%d")
                d = "https://n-%s.yxy786.icu" % dd
                h = self._get(d + "/", retry=0, timeout=4)
                if h and 'id="video_' in h:
                    self.site = d
                    self.header["Referer"] = d + "/"
                    self._home = h
                    self._probed = True
                    return True
        except Exception:
            pass
        return False

    # ------------------------------------------------------------------ 列表
    def _items(self, h):
        out = []
        seen = set()
        if not h:
            return out
        pos = [m.start() for m in _CARD_HEAD.finditer(h)]
        for i, st in enumerate(pos):
            ed = pos[i + 1] if i + 1 < len(pos) else st + 3500
            seg = h[st:ed]
            m = _CARD_A.search(seg)
            if not m:
                continue
            href = m.group(1)
            if href in seen:
                continue
            seen.add(href)
            t = _CARD_T1.search(seg) or _CARD_T2.search(seg)
            title = _clean(t.group(1)) if t else ""
            title = re.sub(r"\s*\d+\s*min\s*$", "", title).strip()
            if not title:
                title = href.rsplit("/", 1)[-1].replace("_", " ")
            p = _CARD_PIC.search(seg) or _CARD_PIC2.search(seg)
            pic = p.group(1) if p else ""
            if pic and ("blank.gif" in pic or "lightbox" in pic):
                p2 = _CARD_PIC2.search(seg)
                pic = p2.group(1) if p2 else ""
            d = _CARD_DUR.search(seg)
            dur = _clean(d.group(1)) if d else ""
            q = _CARD_MARK.search(seg)
            mark = _clean(q.group(1)) if q else ""
            out.append({
                "vod_id": href,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": mark or dur,
            })
        return out

    def _page_count(self, h, pg, per=27):
        if not h:
            return max(pg, 1)
        m = _LAST_PAGE.search(h)
        if m:
            try:
                return max(1, int(m.group(2)))
            except Exception:
                pass
        nums = []
        for mm in re.finditer(r'[?&]p=(\d+)', h):
            try:
                nums.append(int(mm.group(1)) + 1)
            except Exception:
                pass
        if nums:
            return max(max(nums), pg)
        return pg

    def _flt(self, extend):
        out = {}
        if isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = None
        if isinstance(extend, dict):
            for k in _FLT_ORDER:
                v = str(extend.get(k) or "").strip()
                if v and v in _ALLOWED[k]:
                    out[k] = v
        return out

    def _cat_url(self, tid, pg=1, fl=None):
        slug = CAT_MAP.get(str(tid))
        if not slug:
            slug = str(tid)
            if not re.search(r"-\d+$", slug):
                return ""
        parts = []
        fl = fl or {}
        for k in _FLT_ORDER:
            v = fl.get(k)
            if v:
                parts.append("%s:%s" % (k, v))
        path = "/c/"
        if parts:
            path += "/".join(parts) + "/"
        path += slug
        try:
            p = max(1, int(pg or 1))
        except Exception:
            p = 1
        if p > 1:
            path += "/%d" % (p - 1)
        return self._u(path)

    def _cache_get(self, key):
        it = self._cache.get(key)
        if not it:
            return None
        if time.time() - it[0] > 180:
            self._cache.pop(key, None)
            return None
        return it[1]

    def _cache_put(self, key, val):
        if len(self._cache) > 120:
            self._cache.clear()
        self._cache[key] = (time.time(), val)

    # ------------------------------------------------------------------ 入口
    def homeContent(self, filter=None):
        self._probe()
        cats = [{"type_id": t, "type_name": n} for t, n, _s in CATS]
        filters = {}
        for c in cats:
            filters[c["type_id"]] = FILTER_GROUPS
        lst = []
        cached = self._cache_get("home")
        if cached is not None:
            lst = cached
        else:
            try:
                h = self._home or self._get(self.site + "/")
                if h:
                    self._home = h
                    lst = self._items(h)
                    if lst:
                        self._cache_put("home", lst)
            except Exception:
                lst = []
        return {"class": cats, "filters": filters, "list": lst}

    def categoryContent(self, tid, pg=1, filter=None, extend=None):
        self._probe()
        try:
            p = max(1, int(pg or 1))
        except Exception:
            p = 1
        fl = self._flt(extend)
        key = "%s|%s|%s" % (str(tid or ""), p, json.dumps(fl, sort_keys=True))
        cached = self._cache_get(key)
        if cached:
            return cached
        url = self._cat_url(tid, p, fl)
        if not url:
            return {"list": [], "page": p, "pagecount": p, "limit": 27, "total": 0}
        h = self._get(url, referer=self.site + "/")
        lst = self._items(h)
        pc = self._page_count(h, p)
        res = {"list": lst, "page": p, "pagecount": pc,
               "limit": len(lst) or 27, "total": pc * 27}
        self._cache_put(key, res)
        return res

    def searchContent(self, key, quick=False, pg="1"):
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 27, "total": 0}
        if " " in kw:
            kw = kw.split()[0]
        try:
            p = max(1, int(pg or 1))
        except Exception:
            p = 1
        self._probe()
        ck = "s|%s|%d" % (kw, p)
        cached = self._cache_get(ck)
        if cached:
            return cached
        url = "%s/?k=%s" % (self.site, urllib.parse.quote(kw))
        if p > 1:
            url += "&p=%d" % (p - 1)
        h = self._get(url, referer=self.site + "/")
        lst = self._items(h)
        pc = self._page_count(h, p)
        if pc <= p and not lst:
            pc = p
        res = {"list": lst, "page": p, "pagecount": pc,
               "limit": len(lst) or 27, "total": pc * 27}
        self._cache_put(ck, res)
        return res

    # ------------------------------------------------------------------ 详情
    def _ld(self, h):
        info = {}
        for m in re.finditer(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>',
                             h, re.S | re.I):
            raw = m.group(1).strip()
            try:
                o = json.loads(raw)
            except Exception:
                continue
            if isinstance(o, list):
                for it in o:
                    if isinstance(it, dict) and it.get("name"):
                        o = it
                        break
            if isinstance(o, dict) and o.get("name"):
                info = o
                break
        return info

    def _play_url(self, h):
        out = {}
        if not h:
            return out
        m = re.search(r"setVideoHLS\s*\(\s*['\"]([^'\"]+)['\"]", h)
        if m:
            out["hls"] = m.group(1).replace("\\/", "/")
        m = re.search(r"setVideoUrlHigh\s*\(\s*['\"]([^'\"]+)['\"]", h)
        if not m:
            m = re.search(r"setVideoUrlLow\s*\(\s*['\"]([^'\"]+)['\"]", h)
        if m:
            out["mp4"] = m.group(1).replace("\\/", "/")
        if "mp4" not in out:
            m = re.search(r'"contentUrl"\s*:\s*"([^"]+)"', h)
            if m:
                out["mp4"] = m.group(1).replace("\\/", "/")
        return out

    def _dur_min(self, s):
        if not s:
            return ""
        m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", str(s))
        if not m:
            return ""
        try:
            sec = int(m.group(1) or 0) * 3600 + int(m.group(2) or 0) * 60 + int(m.group(3) or 0)
        except Exception:
            return ""
        if sec <= 0:
            return ""
        return "%d分钟" % max(1, int(round(sec / 60.0)))

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        vid = str(vid or "").strip()
        if "$" in vid:
            vid = vid.split("$")[-1].strip()
        if not vid:
            return {"list": []}
        self._probe()
        url = self._u(vid)
        h = self._get(url, referer=self.site + "/")
        if not h:
            return {"list": []}
        info = self._ld(h)
        title = _clean(info.get("name") or "")
        if not title:
            m = re.search(r'property="og:title"\s+content="([^"]*)"', h)
            title = _clean(m.group(1)) if m else ""
        if not title:
            m = re.search(r"<title[^>]*>(.*?)</title>", h, re.S)
            title = _clean(m.group(1)).replace("- 玉羞园", "").strip() if m else ""
        desc = _clean(info.get("description") or "")
        if not desc:
            m = re.search(r'property="og:description"\s+content="([^"]*)"', h)
            desc = _clean(m.group(1)) if m else ""
        pic = ""
        thu = info.get("thumbnailUrl")
        if isinstance(thu, (list, tuple)) and thu:
            pic = str(thu[0])
        elif isinstance(thu, str):
            pic = thu
        if not pic:
            m = re.search(r'property="og:image"\s+content="([^"]*)"', h)
            pic = m.group(1) if m else ""
        year = ""
        up = str(info.get("uploadDate") or "")
        if up[:4].isdigit():
            year = up[:4]
        dur = self._dur_min(info.get("duration"))
        views = ""
        try:
            vs = info.get("interactionStatistic") or {}
            if isinstance(vs, list) and vs:
                vs = vs[0]
            if isinstance(vs, dict) and vs.get("userInteractionCount"):
                views = str(vs.get("userInteractionCount"))
        except Exception:
            views = ""

        p = self._play_url(h)
        froms, urls = [], []
        if p.get("hls"):
            froms.append("HLS")
            urls.append("正片$%s" % p["hls"])
        if p.get("mp4"):
            froms.append("MP4")
            urls.append("正片$%s" % p["mp4"])

        vod = {
            "vod_id": vid,
            "vod_name": title or vid,
            "vod_pic": pic,
            "type_name": "",
            "vod_year": year,
            "vod_area": "",
            "vod_remarks": dur or (views + " 次观看" if views else ""),
            "vod_actor": "",
            "vod_director": "",
            "vod_content": desc or title,
        }
        if froms:
            vod["vod_play_from"] = "$$$".join(froms)
            vod["vod_play_url"] = "$$$".join(urls)
        else:
            vod["vod_play_from"] = ""
            vod["vod_play_url"] = ""
        return {"list": [vod]}

    # ------------------------------------------------------------------ 播放
    def _hdr(self):
        return {"User-Agent": _UA}

    def playerContent(self, flag, ids, vipFlags=None):
        url = str(ids or "").strip()
        if "$" in url:
            url = url.split("$")[-1].strip()
        if not url:
            return {"parse": 1, "playUrl": "", "url": "", "header": self._hdr()}
        # 壳若把「站点详情页路径」传进来 → 现抓现解（签名链接约 3 小时过期，重解析最稳）
        if (not url.startswith("http")) or ("/video." in url and "cdn" not in url):
            h = self._get(self._u(url), referer=self.site + "/")
            p = self._play_url(h)
            fresh = p.get("hls") or p.get("mp4")
            if fresh:
                url = fresh
        if url.startswith("http"):
            if self.use_proxy and ".m3u8" in url:
                return {
                    "parse": 0,
                    "playUrl": "",
                    "url": "proxy://do=m3u8&url=%s" % urllib.parse.quote(url, safe=""),
                    "header": self._hdr(),
                    "format": "application/vnd.apple.mpegurl",
                }
            return {
                "parse": 0,
                "playUrl": "",
                "url": url,
                "header": self._hdr(),
                "format": "application/vnd.apple.mpegurl" if ".m3u8" in url else "video/mp4",
            }
        return {"parse": 1, "playUrl": "", "url": str(ids or ""), "header": self._hdr()}

    # -------------------------------------------------------------- 本地代理
    def _rewrite_m3u8(self, base, txt):
        out = []
        for ln in txt.splitlines():
            s = ln.strip()
            if not s:
                out.append(ln)
                continue
            if s.startswith("#"):
                def _rep(m):
                    v = m.group(2)
                    if v.startswith("http") or v.startswith("data:"):
                        return m.group(1) + v + m.group(3)
                    return m.group(1) + urllib.parse.urljoin(base, v) + m.group(3)
                out.append(re.sub(r'(URI=")([^"]+)(")', _rep, ln))
                continue
            if s.startswith("http") or s.startswith("data:"):
                out.append(ln)
            else:
                out.append(urllib.parse.urljoin(base, s))
        return "\n".join(out)

    def localProxy(self, param):
        try:
            p = param if isinstance(param, dict) else {}
            if not p:
                q = str(param or "")
                if q.startswith("?"):
                    q = q[1:]
                p = dict((k, v[0]) for k, v in urllib.parse.parse_qs(q).items())
            u = p.get("url") or p.get("u") or ""
            if not u:
                return [403, "text/plain", b"", None]
            do = str(p.get("do") or p.get("type") or "")
            blob = self._bytes(u, referer=self.site + "/")
            if not blob:
                return [403, "text/plain", b"", None]
            head = blob[:512]
            if do == "m3u8" or blob[:8].startswith(b"#EXTM3U") or b"#EXT-X-" in head:
                txt = self._rewrite_m3u8(u, blob.decode("utf-8", "ignore"))
                return [200, "application/vnd.apple.mpegurl", txt.encode("utf-8"), None]
            if blob[:2] == b"\xff\xd8":
                return [200, "image/jpeg", blob, None]
            if blob[:8] == b"\x89PNG\r\n\x1a\n":
                return [200, "image/png", blob, None]
            return [200, "application/octet-stream", blob, None]
        except Exception:
            return [403, "text/plain", b"", None]
