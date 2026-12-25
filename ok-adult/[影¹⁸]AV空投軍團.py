# coding=utf-8
import sys, json, base64, re, requests
sys.path.append('..')
from base.spider import Spider

BRAND_NAME = "蝴蝶影视"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
TG_GROUP = "https://t.me/tvshare23"
SYNOPSIS_GROUP = "🦋 蝴蝶影视官方交流群：@tvshare23"
DIVIDER_THIN = "────────────────────"
DIVIDER_THICK = "━━━━━━━━━━━━━━"
MARKER = "〔影片简介〕"
LINE_NAME = "🦋 蝴蝶专线"
NODE_LINE = "当前节点：https://ipornbase.com"

SECTIONS = [
    ("asian", "亞洲國產"),
    ("japanese", "日本AV"),
    ("uncensored-leak", "JAV無碼流出"),
    ("fc2", "FC2素人"),
    ("hentai", "裏番"),
    ("western", "歐美"),
    ("korean", "韓國直播"),
    ("ai", "AI短劇"),
]
SORTS = [
    ("new", "最近更新"),
    ("release", "最新發行"),
    ("today-hot", "今日熱門"),
    ("weekly-hot", "本週熱門"),
    ("monthly-hot", "本月熱門"),
    ("yearly-hot", "年度熱門"),
    ("hot", "總觀看數"),
]
SUBTITLE_QS = "field_video_tags_target_id=1&sort_by=created"
MAKER_SECTIONS = ("asian", "japanese")


class Spider(Spider):
    HOST = "https://ipornbase.com"
    SEARCH_PAGES = 30
    SEARCH_WORKERS = 8
    MAX_RESULTS = 360
    TIMEOUT = 15

    def getName(self):
        return "AV空投軍團"

    def init(self, extend=""):
        try:
            cfg = json.loads(base64.b64decode(extend).decode()) if extend else {}
        except Exception:
            cfg = {}
        self.host = (cfg.get("host") or self.HOST).rstrip("/")
        self.ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36")
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": self.ua, "Referer": self.host + "/"})
        self._makers_cache = {}

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return True

    def _get(self, path):
        r = self.s.get(self.host + path, timeout=self.TIMEOUT, verify=False)
        r.encoding = "utf-8"
        return r.text

    def _pic(self, u):
        if not u:
            return ""
        u = re.sub(r'/sites/default/files/styles/[^/]+/public/', '/sites/default/files/', u)
        u = re.sub(r'\.webp(\?|$)', r'\1', u)
        u = re.sub(r'\?itok=[^&]*', '', u)
        if u.startswith("/"):
            u = self.host + u
        return u

    def _cards(self, html):
        pics = {}
        for m in re.finditer(
                r'href="([^"]*/video/[^"]+)"[^>]*>\s*(?:<picture>.*?)?<img[^>]+src="([^"]+)"',
                html, re.S):
            pics[m.group(1).rsplit("/", 1)[-1]] = self._pic(m.group(2))
        out, seen = [], set()
        for m in re.finditer(
                r'<div class="videotitle[^"]*"><a href="([^"]*/video/[^"]+)"[^>]*>([^<]+)</a>',
                html):
            vid = m.group(1).rsplit("/", 1)[-1]
            name = m.group(2).strip()
            if not name or vid in seen:
                continue
            seen.add(vid)
            out.append({"vod_id": vid, "vod_name": name,
                        "vod_pic": pics.get(vid, ""), "vod_remarks": ""})
        return out

    def _makers(self, sec):
        if sec in self._makers_cache:
            return self._makers_cache[sec]
        out, seen = [], set()
        for i in range(3):
            try:
                html = self._get(f"/maker/{sec}?page={i}")
            except Exception:
                break
            rows = re.findall(r'href="(/film/name/[^"]+)"[^>]*>([^<]+)</a>', html)
            fresh = 0
            for path, name in rows:
                if path in seen:
                    continue
                seen.add(path)
                fresh += 1
                label = name.split("/")[0].strip()[:24]
                if label:
                    out.append({"n": label, "v": path})
            if fresh == 0:
                break
        self._makers_cache[sec] = out
        return out

    def _filters(self, with_makers):
        filters = {}
        for sec, _name in SECTIONS:
            rows = [
                {"key": "sort", "name": "排序",
                 "value": [{"n": n, "v": v} for v, n in SORTS]},
                {"key": "sub", "name": "字幕",
                 "value": [{"n": "全部", "v": ""}, {"n": "中文字幕", "v": "1"}]},
            ]
            if with_makers and sec in MAKER_SECTIONS:
                makers = self._makers(sec)
                if makers:
                    rows.append({"key": "maker", "name": "發行商",
                                 "value": [{"n": "全部", "v": ""}] + makers})
            filters[sec] = rows
        return filters

    def homeContent(self, filter=False):
        cats = [{"type_id": sec, "type_name": name} for sec, name in SECTIONS]
        cats.append({"type_id": "chinese-subtitles", "type_name": "中文字幕"})
        cats.append({"type_id": "special", "type_name": "精選片單"})
        try:
            filters = self._filters(bool(filter))
        except Exception:
            filters = {}
        try:
            home_list = self._cards(self._get("/asian/new"))
        except Exception:
            home_list = []
        return {"class": cats, "filters": filters, "list": home_list}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        try:
            page = max(int(pg), 1)
        except Exception:
            page = 1
        ext = extend or {}
        if isinstance(ext, str):
            try:
                ext = json.loads(ext)
            except Exception:
                ext = {}
        idx = page - 1
        maker = str(ext.get("maker") or "")
        sub = str(ext.get("sub") or "")
        sort = str(ext.get("sort") or "new")
        if sort not in dict(SORTS):
            sort = "new"
        if maker.startswith("/film/name/"):
            path = f"{maker}?page={idx}"
        elif tid in dict(SECTIONS) and sub == "1":
            path = f"/{tid}/new?{SUBTITLE_QS}&page={idx}"
        elif tid in dict(SECTIONS):
            path = f"/{tid}/{sort}?page={idx}"
        else:
            path = f"/{tid}?page={idx}"
        try:
            cards = self._cards(self._get(path))
        except Exception:
            cards = []
        return {"list": cards, "page": page,
                "pagecount": 9999, "limit": 12, "total": 999999}

    @staticmethod
    def _page_url(base, idx):
        if idx <= 0:
            return base
        return base + ("&" if "?" in base else "?") + f"page={idx}"

    def _try(self, base, idx):
        try:
            return self._cards(self._get(self._page_url(base, idx)))
        except Exception:
            return []

    def _crawl(self, base, start):
        out, seen = [], set()

        def take(cards):
            for c in cards:
                if c["vod_id"] not in seen and len(out) < self.MAX_RESULTS:
                    seen.add(c["vod_id"])
                    out.append(c)

        pages = list(range(start, start + self.SEARCH_PAGES))
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=self.SEARCH_WORKERS) as ex:
                for cards in ex.map(lambda i: self._try(base, i), pages):
                    if len(out) >= self.MAX_RESULTS:
                        break
                    if not cards:
                        break
                    take(cards)
        except Exception:
            for i in pages:
                if len(out) >= self.MAX_RESULTS:
                    break
                cards = self._try(base, i)
                if not cards:
                    break
                take(cards)
        return out

    def _local(self, key):
        out, seen = [], set()
        for path in ("asian/new", "uncensored-leak/new", "japanese/new"):
            for i in range(2):
                try:
                    cards = self._cards(self._get(f"/{path}?page={i}"))
                except Exception:
                    cards = []
                for c in cards:
                    if key in c["vod_name"] and c["vod_id"] not in seen:
                        seen.add(c["vod_id"])
                        out.append(c)
        return out

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        block = max(int(pg) - 1, 0)
        if not key:
            return {"list": [], "page": int(pg), "pagecount": 9999}
        q = requests.utils.quote(key)
        qs = requests.utils.quote(key, safe="")
        start = block * self.SEARCH_PAGES
        for base in (f"/search?fulltext={q}",
                     f"/search?fulltext={q}*",
                     f"/tags/{qs}"):
            if not self._try(base, start):
                continue
            return {"list": self._crawl(base, start),
                    "page": int(pg), "pagecount": 9999}
        return {"list": self._local(key) if block == 0 else [],
                "page": int(pg), "pagecount": 9999}

    def _srcs(self, html):
        eps = []
        m = re.search(r'window\.m3u8List\s*=\s*(\[.*?\])', html, re.S)
        if m:
            try:
                eps = [x for x in json.loads(m.group(1)) if x]
            except Exception:
                eps = re.findall(r'"(https?://[^"]+)"', m.group(1))
        if not eps:
            eps = re.findall(r'"contentUrl"\s*:\s*"(https?://[^"]+)"', html)
        return list(dict.fromkeys(eps))

    def detailContent(self, ids):
        vid = ids[0]
        html = self._get(f"/video/{vid}")
        title = (re.search(r'<h1 class="vdtitle">([^<]+)', html) or [None, vid])[1].strip()
        pic = self._pic((re.search(r'property="og:image" content="([^"]+)"', html) or [None, ""])[1])
        desc = (re.search(r'name="description" content="([^"]*)"', html) or [None, ""])[1]
        ym = re.search(r'發行日期.{0,120}?(\d{4})[-/年]', html, re.S)
        tags = []
        tm = re.search(r'標籤</div>\s*<div class="field__items">(.*?)</div>', html, re.S)
        if tm:
            tags = [t.strip().lstrip("#") for t in re.findall(r'>([^<>]{1,30})</a>', tm.group(1)) if t.strip()]
        eps = self._srcs(html)
        if eps:
            play_from = LINE_NAME
            play_url = "#".join(f"線路{i+1}${u}" for i, u in enumerate(eps))
            remark = f"{len(eps)}線" if len(eps) > 1 else ""
        else:
            play_from, play_url, remark = "失效", "", "來源失效"
        info = [NODE_LINE, TG_GROUP]
        if tags:
            info.append("標籤：" + "、".join(tags[:12]))
        content = DIVIDER_THIN.join(info)
        content += "\n\n" + DIVIDER_THICK + "\n" + MARKER + "\n" + (desc or title)
        return {"list": [{
            "vod_id": vid, "vod_name": title, "vod_pic": pic,
            "vod_remarks": remark, "vod_year": ym.group(1) if ym else "",
            "vod_actor": BRAND_ACTOR, "vod_director": BRAND_DIRECTOR,
            "vod_content": content, "vod_play_from": play_from, "vod_play_url": play_url,
        }]}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "url": id}
