# Eporner FongMi 爬虫 v1.1.1（Roman，2026-12-01)

import json
import re
from urllib.parse import quote, unquote, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

PAGE_SIZE = 59
SEARCH_PAGE_SIZE = 30
POSTER_RATIO = 1.78
TIMEOUT_MS = 8000
DETAIL_FETCH_ATTEMPTS = 10

ORDER_VALUES = [
    'latest',
    'top-weekly',
    'top-monthly',
    'top-rated',
    'longest',
    'shortest',
    'most-popular',
]

QUALITY_VALUES = [
    '720',
    '1080',
    '2160',
]

DMIN_VALUES = [
    '0',
    '5',
    '10',
    '15',
    '20',
    '30',
    '45',
    '60',
]

DMAX_VALUES = [
    '61',
    '5',
    '10',
    '15',
    '20',
    '30',
    '45',
    '60',
]

CATEGORY_PAIRS = [
    ('latest', '最新'),
    ('4k-porn', '4K超清'),
    ('60fps', '60帧'),
    ('ai', 'AI'),
    ('amateur', '业余自拍'),
    ('anal', '肛交'),
    ('asian', '亚洲'),
    ('asmr', 'ASMR'),
    ('bbw', '丰满大码'),
    ('bdsm', 'BDSM'),
    ('big-ass', '大屁股'),
    ('big-dick', '大屌'),
    ('big-tits', '大胸'),
    ('bisexual', '双性恋'),
    ('blonde', '金发'),
    ('blowjob', '口交'),
    ('bondage', '捆绑'),
    ('brunette', '褐发'),
    ('bukkake', '颜射'),
    ('casting', '试镜'),
    ('compilation', '合集'),
    ('cosplay', '角色扮演'),
    ('creampie', '内射'),
    ('cuckold', '绿帽'),
    ('cumshot', '射精'),
    ('double-penetration', '双插'),
    ('ebony', '黑人'),
    ('fat', '肥胖'),
    ('fetish', '恋物'),
    ('fisting', '拳交'),
    ('footjob', '足交'),
    ('for-women', '女性向'),
    ('gay', '男同'),
    ('gloryhole', '洞交'),
    ('group-sex', '群交'),
    ('handjob', '手交'),
    ('hardcore', '硬核'),
    ('hd-1080p', '1080P高清'),
    ('hd-sex', '高清'),
    ('hentai', '里番'),
    ('homemade', '自拍'),
    ('hotel', '酒店'),
    ('hotwife', '人妻'),
    ('housewives', '家庭主妇'),
    ('hq-porn', '高画质'),
    ('indian', '印度'),
    ('indonesia', '印尼'),
    ('interracial', '跨种族'),
    ('japanese', '日本'),
    ('latina', '拉丁裔'),
    ('lesbians', '女同'),
    ('lingerie', '内衣'),
    ('massage', '按摩'),
    ('masturbation', '自慰'),
    ('mature', '熟女'),
    ('milf', '熟妇'),
    ('nurse', '护士'),
    ('office', '办公室'),
    ('old-man', '老男人'),
    ('orgy', '淫乱派对'),
    ('outdoor', '户外'),
    ('pawg', '丰臀白女'),
    ('petite', '娇小'),
    ('pinay', '菲律宾'),
    ('pornstar', '明星'),
    ('pov-porn', '第一视角'),
    ('pregnant', '孕妇'),
    ('public', '公共场合'),
    ('redhead', '红发'),
    ('shemale', '人妖'),
    ('small-tits', '小胸'),
    ('squirt', '潮吹'),
    ('stepmom', '继母'),
    ('stepsister', '继妹'),
    ('striptease', '脱衣舞'),
    ('students', '学生'),
    ('swingers', '换妻'),
    ('teens', '青春少女 (18+)'),
    ('threesome', '三人行'),
    ('toys', '玩具'),
    ('uncategorized', '未分类'),
    ('uniform', '制服'),
    ('vintage', '复古'),
    ('vr-porn', 'VR'),
    ('webcam', '摄像头'),
]

NAMED_ENTITIES = {
    'eacute': 'é',
    'egrave': 'è',
    'ecirc': 'ê',
    'euml': 'ë',
    'agrave': 'à',
    'aacute': 'á',
    'acirc': 'â',
    'atilde': 'ã',
    'auml': 'ä',
    'ccedil': 'ç',
    'ntilde': 'ñ',
    'oacute': 'ó',
    'ograve': 'ò',
    'ocirc': 'ô',
    'otilde': 'õ',
    'ouml': 'ö',
    'uacute': 'ú',
    'ugrave': 'ù',
    'ucirc': 'û',
    'uuml': 'ü',
    'iacute': 'í',
    'icirc': 'î',
    'igrave': 'ì',
    'iuml': 'ï',
    'yacute': 'ý',
    'yuml': 'ÿ',
    'szlig': 'ß',
    'hellip': '…',
    'rsquo': '’',
    'lsquo': '‘',
    'rdquo': '”',
    'ldquo': '“',
    'mdash': '—',
    'ndash': '–',
    'nbsp': ' ',
    'copy': '©',
    'reg': '®',
    'trade': '™',
    'times': '×',
    'divide': '÷',
    'plusmn': '±',
    'deg': '°',
    'micro': 'µ',
    'laquo': '«',
    'raquo': '»',
    'iexcl': '¡',
    'iquest': '¿',
    'cent': '¢',
    'pound': '£',
    'yen': '¥',
    'bull': '•',
    'dagger': '†',
    'Dagger': '‡',
    'permil': '‰',
    'oelig': 'œ',
    'OElig': 'Œ',
    'scaron': 'š',
    'Scaron': 'Š',
    'fnof': 'ƒ',
    'circ': 'ˆ',
    'tilde': '˜',
    'sup2': '²',
    'sup3': '³',
    'frac12': '½',
    'frac14': '¼',
    'frac34': '¾',
}


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "Eporner"
        self.siteUrl = "https://www.eporner.com"
        self.brandName = "影视"
        self.lineName = "正片"
        self.posterRatio = POSTER_RATIO
        self._ua = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/126.0.0.0 Safari/537.36"
        )
        self.options = {}
        self.categories = list(CATEGORY_PAIRS)
        self.catIds = {}
        for cid, _cname in self.categories:
            self.catIds[cid] = True

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {
                    "host": text,
                }
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith(
            (
                ".m3u8",
                ".mpd",
                ".mp4",
                ".mkv",
                ".flv",
                ".mp3",
                ".m4a",
                ".aac",
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return -1, ""
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
        }
        try:
            resp = self.net.req(target_url, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return -1, ""
        if resp.get("error"):
            return -1, ""
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        try:
            text = raw.decode("utf-8", "ignore") if raw else ""
        except Exception:
            text = ""
        return resp.get("code", -1), text

    def _decode_entities(self, value):
        text = str(value or "")

        def hex_repl(m):
            try:
                return chr(int(m.group(1), 16))
            except Exception:
                return m.group(0)

        def dec_repl(m):
            try:
                return chr(int(m.group(1), 10))
            except Exception:
                return m.group(0)

        def named_repl(m):
            name = m.group(1)
            if name == "amp":
                return m.group(0)
            return NAMED_ENTITIES.get(name, m.group(0))

        text = re.sub(r"&#x([0-9a-fA-F]+);", hex_repl, text)
        text = re.sub(r"&#(\d+);", dec_repl, text)
        text = re.sub(r"&([a-zA-Z]+);", named_repl, text)
        text = text.replace("&amp;", "&")
        text = text.replace("&quot;", '"')
        text = text.replace("&lt;", "<")
        text = text.replace("&gt;", ">")
        return text

    def _json_unquote(self, raw):
        try:
            out = json.loads('"' + raw + '"')
            return out if isinstance(out, str) else raw
        except Exception:
            return raw

    def _abs_url(self, raw):
        u = self._decode_entities(str(raw or "").strip())
        if not u:
            return ""
        if u.startswith("//"):
            u = "https:" + u
        if u.startswith("/"):
            u = self.siteUrl + u
        if not u.startswith("http"):
            u = "https://" + u
        return u

    def _abs_poster(self, raw):
        u = self._decode_entities(str(raw or "").strip())
        if not u:
            return ""
        if u.startswith("http://"):
            u = "https://" + u[7:]
        return self._abs_url(u)

    def _slice_vidresults(self, text):
        t = str(text or "")
        start = t.find('id="vidresults"')
        if start == -1:
            return t
        end = len(t)
        h = t.find("Recent Homemade", start)
        if h != -1:
            end = h
        else:
            n = t.find("numlist2", start)
            if n != -1:
                end = n
        return t[start:end]

    def _parse_list_raw(self, html):
        text = self._slice_vidresults(html)
        items = []
        seen = {}
        opens = []
        for m in re.finditer(r'<div class="mb(?:\s|")[^>]*>', text):
            opens.append((m.start(), m.end()))
        for i in range(len(opens)):
            o_end = opens[i][1]
            if i + 1 < len(opens):
                chunk_end = opens[i + 1][0]
            else:
                chunk_end = min(len(text), o_end + 6000)
            chunk = text[o_end:chunk_end]
            lm = re.search(r'<a href="(/(?:video-|hd-porn/)[^"]+)"', chunk)
            if not lm:
                continue
            link = lm.group(1)
            hm = re.match(r'^/(?:video-|hd-porn/)([A-Za-z0-9]+)/', link)
            if not hm:
                continue
            vhash = hm.group(1)
            if vhash in seen:
                continue
            poster = ""
            dm = re.search(r'data-src="([^"]+)"', chunk)
            if dm and dm.group(1):
                poster = dm.group(1)
            else:
                sm = re.search(r'<img[^>]*src="([^"]+)"', chunk)
                if sm and sm.group(1):
                    poster = sm.group(1)
            poster = self._abs_poster(poster)
            if not poster:
                continue
            title = ""
            am = re.search(r'alt="([^"]*)"', chunk)
            if am and am.group(1):
                title = self._decode_entities(am.group(1)).strip()
            if not title:
                tm = re.search(r'<p class="mbtit"><a[^>]*>([^<]+)</a>', chunk)
                if tm and tm.group(1):
                    title = self._decode_entities(tm.group(1)).strip()
            if not title:
                continue
            badge = ""
            bm = re.search(r'class="mvhdico"[^>]*>\s*<span>([^<]+)</span>', chunk)
            if bm and bm.group(1):
                badge = bm.group(1).strip()
            dur = ""
            dum = re.search(r'<span class="mbtim"[^>]*>([^<]+)</span>', chunk)
            if dum and dum.group(1):
                dur = dum.group(1).strip()
            parts = []
            if badge:
                parts.append(badge)
            if dur:
                parts.append(dur)
            seen[vhash] = True
            items.append({
                "hash": vhash,
                "url": self.siteUrl + link,
                "title": title,
                "poster": poster,
                "remarks": format_remarks(self.brandName, " | ".join(parts)),
            })
        return items

    def _card(self, raw):
        return {
            "vod_id": raw["hash"] + "@@" + quote(raw["url"], safe=""),
            "vod_name": raw["title"],
            "vod_pic": raw["poster"],
            "vod_remarks": raw["remarks"],
            "style": {
                "type": "rect",
                "ratio": self.posterRatio,
            },
        }

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page, size=PAGE_SIZE):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": size,
            "total": 0,
        }

    def _page_form(self, items, page, size):
        n = len(items)
        if n == 0:
            return self._empty(page, size)
        if n >= size:
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": size,
                "total": page * size,
            }
        return {
            "list": items,
            "page": page,
            "pagecount": page,
            "limit": size,
            "total": (page - 1) * size + n,
        }

    def _category_options(self):
        out = [
            {
                "n": "不指定",
                "v": "",
            },
        ]
        for cid, cname in self.categories[1:]:
            out.append({
                "n": cname,
                "v": cid,
            })
        return out

    def _filter_rows(self):
        return [
            {
                "key": "quality",
                "name": "画质",
                "init": "",
                "value": [
                    {
                        "n": "全部",
                        "v": "",
                    },
                    {
                        "n": "720p+",
                        "v": "720",
                    },
                    {
                        "n": "1080p+",
                        "v": "1080",
                    },
                    {
                        "n": "4K",
                        "v": "2160",
                    },
                ],
            },
            {
                "key": "duration_min",
                "name": "最短时长",
                "init": "0",
                "value": [
                    {
                        "n": "不限",
                        "v": "0",
                    },
                    {
                        "n": "5分钟",
                        "v": "5",
                    },
                    {
                        "n": "10分钟",
                        "v": "10",
                    },
                    {
                        "n": "15分钟",
                        "v": "15",
                    },
                    {
                        "n": "20分钟",
                        "v": "20",
                    },
                    {
                        "n": "30分钟",
                        "v": "30",
                    },
                    {
                        "n": "45分钟",
                        "v": "45",
                    },
                    {
                        "n": "60分钟",
                        "v": "60",
                    },
                ],
            },
            {
                "key": "duration_max",
                "name": "最长时长",
                "init": "61",
                "value": [
                    {
                        "n": "不限",
                        "v": "61",
                    },
                    {
                        "n": "5分钟",
                        "v": "5",
                    },
                    {
                        "n": "10分钟",
                        "v": "10",
                    },
                    {
                        "n": "15分钟",
                        "v": "15",
                    },
                    {
                        "n": "20分钟",
                        "v": "20",
                    },
                    {
                        "n": "30分钟",
                        "v": "30",
                    },
                    {
                        "n": "45分钟",
                        "v": "45",
                    },
                    {
                        "n": "60分钟",
                        "v": "60",
                    },
                ],
            },
            {
                "key": "order",
                "name": "排序",
                "init": "latest",
                "value": [
                    {
                        "n": "最新",
                        "v": "latest",
                    },
                    {
                        "n": "本周热门",
                        "v": "top-weekly",
                    },
                    {
                        "n": "本月热门",
                        "v": "top-monthly",
                    },
                    {
                        "n": "评分最高",
                        "v": "top-rated",
                    },
                    {
                        "n": "最长",
                        "v": "longest",
                    },
                    {
                        "n": "最短",
                        "v": "shortest",
                    },
                    {
                        "n": "最受欢迎",
                        "v": "most-popular",
                    },
                ],
            },
            {
                "key": "include",
                "name": "包含分类",
                "init": "",
                "value": self._category_options(),
            },
            {
                "key": "exclude",
                "name": "排除分类",
                "init": "",
                "value": self._category_options(),
            },
        ]

    def _filter_params(self, filters, category_id):
        f = filters if isinstance(filters, dict) else {}
        quality = str(f.get("quality") or "").strip()
        if quality not in QUALITY_VALUES:
            quality = ""
        dmin = str(f.get("duration_min") or "").strip()
        if dmin not in DMIN_VALUES:
            dmin = "0"
        dmax = str(f.get("duration_max") or "").strip()
        if dmax not in DMAX_VALUES:
            dmax = "61"
        inc = str(f.get("include") or "").strip()
        if inc and inc not in self.catIds:
            inc = ""
        exc = str(f.get("exclude") or "").strip()
        if exc and exc not in self.catIds:
            exc = ""
        has = quality != "" or dmin != "0" or dmax != "61" or inc != "" or exc != ""
        if inc != "":
            eff_slug = inc
        elif category_id != "latest" and category_id in self.catIds:
            eff_slug = category_id
        else:
            eff_slug = ""
        path = "/cat/all/"
        if eff_slug != "" and exc != eff_slug:
            path = "/cat/" + eff_slug + "/"
        q = []
        if quality != "":
            q.append("quality=" + quote(quality, safe=""))
        if dmin != "0":
            q.append("duration_min=" + str(int(dmin) * 60))
        if dmax != "61":
            q.append("duration_max=" + str(int(dmax) * 60))
        if exc != "":
            q.append("exclude=" + quote(exc, safe=""))
        return {
            "has": has,
            "path": path,
            "query": "&".join(q),
        }

    def homeContent(self, filter):
        classes = []
        for cid, cname in self.categories:
            classes.append({
                "type_id": cid,
                "type_name": cname,
            })
        result = {
            "class": classes,
        }
        if filter:
            filters = {}
            for cid, _cname in self.categories:
                filters[cid] = self._filter_rows()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        code, html = self._fetch(self.siteUrl + "/", self.siteUrl + "/")
        if code != 200:
            return {
                "list": [],
            }
        cards = []
        for r in self._parse_list_raw(html):
            cards.append(self._card(r))
        return {
            "list": cards,
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        category_id = str(tid or "latest")
        ext = extend if isinstance(extend, dict) else {}
        fp = self._filter_params(ext, category_id)
        if fp["has"]:
            base = self.siteUrl + fp["path"]
            url = base if page == 1 else base + str(page) + "/"
            if fp["query"]:
                url += "?" + fp["query"]
        elif category_id == "latest":
            if page == 1:
                url = self.siteUrl + "/cat/all/"
            else:
                url = self.siteUrl + "/cat/all/" + str(page) + "/"
        elif category_id in self.catIds:
            if page == 1:
                url = self.siteUrl + "/cat/" + category_id + "/"
            else:
                url = self.siteUrl + "/cat/" + category_id + "/" + str(page) + "/"
        else:
            return self._empty(page)
        code, html = self._fetch(url, self.siteUrl + "/")
        if code != 200:
            return self._empty(page)
        cards = []
        for r in self._parse_list_raw(html):
            cards.append(self._card(r))
        return self._page_form(cards, page, PAGE_SIZE)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty(page, SEARCH_PAGE_SIZE)
        url = (
            self.siteUrl
            + "/api/v2/video/search/?query="
            + quote(keyword, safe="-_.!~*'()")
            + "&per_page=30&page="
            + str(page)
            + "&thumbsize=big&order=latest&gay=0&lq=0&format=json"
        )
        code, text = self._fetch(url, self.siteUrl + "/")
        if code != 200:
            return self._empty(page, SEARCH_PAGE_SIZE)
        try:
            data = json.loads(text)
        except Exception:
            return self._empty(page, SEARCH_PAGE_SIZE)
        videos = data.get("videos") if isinstance(data, dict) else None
        if not isinstance(videos, list):
            videos = []
        cards = []
        for v in videos:
            if not isinstance(v, dict) or not v.get("id") or not v.get("title"):
                continue
            poster = ""
            dt = v.get("default_thumb")
            if isinstance(dt, dict) and dt.get("src"):
                poster = dt["src"]
            elif isinstance(v.get("thumbs"), list):
                thumbs = v["thumbs"]
                for t in thumbs:
                    if isinstance(t, dict) and t.get("size") == "big" and t.get("src"):
                        poster = t["src"]
                        break
                if not poster and thumbs and isinstance(thumbs[0], dict) and thumbs[0].get("src"):
                    poster = thumbs[0]["src"]
            poster = self._abs_poster(poster)
            if not poster:
                continue
            dur = str(v["length_min"]) if v.get("length_min") else ""
            vurl = self._abs_url(str(v["url"])) if v.get("url") else ""
            cards.append({
                "vod_id": str(v["id"]) + "@@" + quote(vurl, safe=""),
                "vod_name": self._decode_entities(str(v["title"])).strip(),
                "vod_pic": poster,
                "vod_remarks": format_remarks(self.brandName, dur),
                "style": {
                    "type": "rect",
                    "ratio": self.posterRatio,
                },
            })
        return self._page_form(cards, page, SEARCH_PAGE_SIZE)

    def _extract_ld(self, html):
        out = {
            "name": "",
            "duration": "",
            "contentUrl": "",
            "thumbnailUrl": "",
            "uploadDate": "",
            "description": "",
            "width": "",
            "height": "",
        }
        m = re.search(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', str(html or ""), re.S)
        if not m:
            return out
        block = m.group(1)
        nm = re.search(r'"name":\s*"((?:[^"\\]|\\.)*)"', block)
        if nm:
            out["name"] = self._json_unquote(nm.group(1))
        dm = re.search(r'"duration":\s*"([^"]+)"', block)
        if dm:
            out["duration"] = dm.group(1)
        cu = re.search(r'"contentUrl":\s*"([^"]+)"', block)
        if cu:
            out["contentUrl"] = cu.group(1)
        th = re.search(r'"thumbnailUrl":\s*\[\s*"([^"]+)"', block)
        if th:
            out["thumbnailUrl"] = self._json_unquote(th.group(1))
        else:
            th2 = re.search(r'"thumbnailUrl":\s*"([^"]+)"', block)
            if th2:
                out["thumbnailUrl"] = self._json_unquote(th2.group(1))
        um = re.search(r'"uploadDate":\s*"([^"]+)"', block)
        if um:
            out["uploadDate"] = um.group(1)
        ds = re.search(r'"description":\s*"((?:[^"\\]|\\.)*)"', block)
        if ds:
            out["description"] = self._json_unquote(ds.group(1))
        wm = re.search(r'"width":\s*"([^"]+)"', block)
        if wm:
            out["width"] = wm.group(1)
        hm = re.search(r'"height":\s*"([^"]+)"', block)
        if hm:
            out["height"] = hm.group(1)
        return out

    def _extract_actors(self, html):
        out = []
        text = str(html or "")
        md = re.search(r'<meta name="description" content="([^"]*)"', text)
        if md:
            desc = self._decode_entities(md.group(1))
            sm = re.search(r'Starring: ([^.]*)\.', desc)
            if sm:
                for part in sm.group(1).split(", "):
                    nm = part.strip()
                    if nm and nm not in out:
                        out.append(nm)
        for m in re.finditer(r'<a ([^>]*)href="/pornstar/([^"]*)"[^>]*>(.*?)</a>', text, re.S):
            if "featured_performer" in m.group(0):
                continue
            nm2 = ""
            tm = re.search(r'title="([^"]*)"', m.group(0))
            if tm and tm.group(1):
                nm2 = re.sub(r'\s*\([^)]*\)\s*$', "", tm.group(1)).strip()
            if not nm2:
                inner = re.sub(r"<[^>]+>", " ", m.group(3))
                nm2 = re.sub(r"\s+", " ", self._decode_entities(inner)).strip()
            if nm2 and nm2 not in out:
                out.append(nm2)
        return out

    def _extract_genres(self, html):
        out = []
        pattern = r'<li class="vit-category"[^>]*>\s*<a[^>]*>([^<]+)</a>'
        for m in re.finditer(pattern, str(html or "")):
            g = self._decode_entities(m.group(1)).strip()
            if g and g not in out:
                out.append(g)
        return out

    def _extract_uploader(self, html):
        pattern = r'<li class="vit-uploader"[^>]*>\s*<a[^>]*>([^<]+)</a>'
        m = re.search(pattern, str(html or ""))
        if m:
            return self._decode_entities(m.group(1)).strip()
        return ""

    def _is_keywords_desc(self, desc):
        d = str(desc or "")
        if ". " in d:
            return False
        return len(d.split(", ")) >= 4

    def _parse_int_prefix(self, value):
        m = re.match(r'\s*([+-]?\d+)', str(value or ""))
        if not m:
            return None
        try:
            return int(m.group(1))
        except Exception:
            return None

    def _quality_from_height(self, height, meta_desc):
        h = self._parse_int_prefix(height)
        if h is not None and h > 0:
            if h >= 2160:
                return "4K (2160p)"
            if h >= 1440:
                return "2K (1440p)"
            if h >= 1080:
                return "1080p"
            if h >= 720:
                return "720p"
            if h >= 480:
                return "480p"
            return "360p"
        m = re.search(r'available in: ([0-9]+p)', str(meta_desc or ""))
        if m:
            if m.group(1) == "2160p":
                return "4K (2160p)"
            if m.group(1) == "1440p":
                return "2K (1440p)"
            return m.group(1)
        return ""

    def _parse_iso_duration(self, s):
        m = re.search(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?', str(s or ""))
        if not m:
            return 0
        h = int(m.group(1)) if m.group(1) else 0
        mi = int(m.group(2)) if m.group(2) else 0
        sec = float(m.group(3)) if m.group(3) else 0.0
        return int(h * 3600 + mi * 60 + sec + 0.5)

    def _fmt_duration(self, total):
        total = max(0, int((total or 0) + 0.5))
        h = total // 3600
        mi = (total % 3600) // 60
        s = total % 60
        mm = str(h * 60 + mi) if h > 0 else str(mi)
        ss = "0" + str(s) if s < 10 else str(s)
        return mm + ":" + ss

    def _brand_block(self):
        return "\n".join([
            "影视交流群: @channel",
            "当前主站: " + self.siteUrl,
            "━" * 28,
        ])

    def _sanitize_ep_name(self, name):
        text = str(name or "").replace("$", "_").replace("#", "_")
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def _has_detail_evidence(self, html):
        text = str(html or "")
        if "application/ld+json" in text:
            return True
        if "EP.video.player.hash" in text:
            return True
        im = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', text, re.I)
        if not im:
            im = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', text, re.I)
        if im and im.group(1).strip():
            return True
        return False

    def _is_age_gate(self, html):
        text = str(html or "")
        if 'class="agegate-page"' in text:
            return True
        if "<title>Age verification" in text:
            return True
        return False

    def _fetch_detail_page(self, detail_url):
        soft_retry_used = False
        attempt = 0
        code = -1
        html = ""
        while attempt < DETAIL_FETCH_ATTEMPTS:
            attempt += 1
            code, html = self._fetch(detail_url, self.siteUrl + "/")
            if code == 200 and html and self._has_detail_evidence(html):
                return code, html
            if code == 200 and html and self._is_age_gate(html):
                continue
            if code == 200 and html and not soft_retry_used:
                soft_retry_used = True
                continue
            break
        return code, html

    def _detail(self, raw):
        item_id = raw
        card_url = ""
        if "@@" in raw:
            item_id, enc = raw.split("@@", 1)
            card_url = unquote(enc)
        host = self.siteUrl
        detail_url = ""
        if card_url:
            detail_url = card_url
            if detail_url.startswith("/"):
                detail_url = host + detail_url
        if not detail_url and item_id:
            api_url = (
                host
                + "/api/v2/video/id/?id="
                + quote(item_id, safe="")
                + "&thumbsize=big"
            )
            code, text = self._fetch(api_url, host + "/")
            if code == 200 and text:
                try:
                    obj = json.loads(text)
                except Exception:
                    obj = None
                if isinstance(obj, dict) and obj.get("url"):
                    detail_url = self._abs_url(str(obj["url"]))
        if not detail_url and item_id:
            detail_url = host + "/video-" + item_id + "/"
        if not detail_url:
            raise ValueError("未找到该影片")
        code, html = self._fetch_detail_page(detail_url)
        if code != 200 or not html or not self._has_detail_evidence(html):
            raise ValueError("未找到该影片")
        ld = self._extract_ld(html)
        title = ld["name"] or ""
        if not title:
            om = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]*)"', html, re.I)
            if not om:
                om = re.search(r'<meta[^>]+content="([^"]*)"[^>]+property="og:title"', html, re.I)
            if om:
                title = self._decode_entities(om.group(1))
        if not title:
            title = item_id
        poster = ""
        if ld["thumbnailUrl"]:
            poster = self._abs_poster(ld["thumbnailUrl"])
        if not poster:
            im = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html, re.I)
            if not im:
                im = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', html, re.I)
            if im:
                poster = self._abs_poster(im.group(1))
        actors = self._extract_actors(html)
        genres = self._extract_genres(html)
        uploader = self._extract_uploader(html)
        year = ld["uploadDate"][:4] if len(ld["uploadDate"]) >= 4 else ""
        dur_sec = self._parse_iso_duration(ld["duration"])
        dur_text = self._fmt_duration(dur_sec) if dur_sec > 0 else ""
        badge = self._quality_from_height(ld["height"], "")
        md = re.search(r'<meta name="description" content="([^"]*)"', html)
        meta_desc = self._decode_entities(md.group(1)) if md else ""
        if not badge:
            badge = self._quality_from_height("", meta_desc)
        related = []
        rel_start = html.find('<div id="relateddiv"')
        if rel_start != -1:
            rel_end = html.find('id="morerelated"', rel_start)
            if rel_end != -1:
                rel_html = html[rel_start:rel_end]
            else:
                rel_html = html[rel_start:min(len(html), rel_start + 80000)]
            related = self._parse_list_raw(rel_html)
        if ld["description"] and not self._is_keywords_desc(ld["description"]):
            body = self._decode_entities(ld["description"]).strip()
        else:
            rel_names = []
            for r in related[:6]:
                rel_names.append(r["title"])
            body = "\n".join([
                "标题：" + title,
                "分类：" + (" / ".join(genres) if genres else "无"),
                "上传者：" + (uploader or "未知"),
                "时长：" + (dur_text or "未知"),
                "片源：" + self.lineName,
                "编号：" + item_id,
                "相关推荐：" + (" / ".join(rel_names) if rel_names else "无"),
            ])
        item_hash = item_id
        if not item_hash:
            em = re.search(r'/(?:video-|hd-porn/)([A-Za-z0-9]+)/', detail_url)
            if em:
                item_hash = em.group(1)
        if not item_hash:
            item_hash = item_id
        eps = []
        main_env = json.dumps(
            {
                "hash": item_hash,
                "url": detail_url,
            },
            ensure_ascii=False,
        )
        main_name = self._sanitize_ep_name(title)
        if not main_name:
            main_name = self._sanitize_ep_name(item_id)
        eps.append(main_name + "$" + main_env)
        for rj in range(len(related)):
            r = related[rj]
            nm = self._sanitize_ep_name(r["title"])
            if not nm:
                nm = "第" + str(rj + 2) + "集"
            env = json.dumps(
                {
                    "hash": r["hash"],
                    "url": r["url"],
                },
                ensure_ascii=False,
            )
            eps.append(nm + "$" + env)
        parts = []
        if badge:
            parts.append(badge)
        if dur_text:
            parts.append(dur_text)
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "、".join(actors),
            "vod_director": "",
            "vod_remarks": format_remarks(self.brandName, " | ".join(parts)),
            "vod_content": self._brand_block() + "\n" + body,
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(eps),
        }
        if year:
            vod["vod_year"] = year
        if genres:
            vod["vod_class"] = ",".join(genres)
        if not ld["contentUrl"]:
            vod["vod_content"] = self._brand_block() + "\n" + body + "\n" + "未找到可播放片源"
            notice_env = json.dumps(
                {
                    "notice": "未找到可播放片源",
                },
                ensure_ascii=False,
            )
            vod["vod_play_url"] = self._sanitize_ep_name("暂无播放源") + "$" + notice_env
            return vod
        return vod

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        if isinstance(ids, (list, tuple)):
            id_list = list(ids)
        else:
            id_list = [ids]
        vods = []
        for video_id in id_list:
            try:
                vods.append(self._detail(str(video_id)))
            except ValueError as e:
                msg = str(e) or "未找到该影片"
                return {
                    "list": [],
                    "msg": msg,
                }
            except Exception:
                raise
        return {
            "list": vods,
        }

    def _base36(self, num):
        digits = "0123456789abcdefghijklmnopqrstuvwxyz"
        if num == 0:
            return "0"
        out = ""
        n = num
        while n > 0:
            out = digits[n % 36] + out
            n //= 36
        return out

    def _transform_hash(self, raw):
        h = str(raw or "").lower()
        if not re.fullmatch(r"[0-9a-f]{32}", h):
            return ""
        out = ""
        for i in range(0, 32, 8):
            out += self._base36(int(h[i:i + 8], 16))
        return out

    def _pick_tier(self, mp4):
        if not isinstance(mp4, dict) or not mp4:
            return ""
        def_key = ""
        seven_key = ""
        best_key = ""
        best_num = -1
        for k in mp4:
            e = mp4[k]
            if not isinstance(e, dict) or not e.get("src"):
                continue
            if e.get("default") is True:
                def_key = k
            lab = str(e.get("labelShort") or k)
            num = self._parse_int_prefix(lab)
            if lab == "720p":
                seven_key = k
            if num is not None and num > best_num:
                best_num = num
                best_key = k
        if def_key:
            return mp4[def_key]["src"]
        if seven_key:
            return mp4[seven_key]["src"]
        if best_key:
            return mp4[best_key]["src"]
        return ""

    def _play_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        path = urlsplit(str(url or "")).path.lower()
        if not path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        ref = {}
        if raw.startswith("{"):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    ref = parsed
            except Exception:
                ref = {}
        if ref.get("notice"):
            return {
                "parse": 0,
                "msg": str(ref["notice"]),
            }
        detail_url = ""
        if ref.get("url"):
            detail_url = str(ref["url"])
            if detail_url.startswith("/"):
                detail_url = self.siteUrl + detail_url
        if not detail_url:
            return {
                "parse": 0,
                "msg": "缺少播放标识",
            }
        code, html = self._fetch_detail_page(detail_url)
        if code != 200 or not html:
            if code > 0:
                msg = "请求失败：HTTP " + str(code)
            else:
                msg = "请求失败"
            return {
                "parse": 0,
                "msg": msg,
            }
        ld = self._extract_ld(html)
        signed = ""
        hm = re.search(r"EP\.video\.player\.hash\s*=\s*['\"]([0-9a-fA-F]{32})['\"]", html)
        item_hash = str(ref.get("hash") or "")
        if not item_hash:
            em = re.search(r'/(?:video-|hd-porn/)([A-Za-z0-9]+)/', detail_url)
            if em:
                item_hash = em.group(1)
        if hm and item_hash:
            th = self._transform_hash(hm.group(1))
            if th:
                hostname = re.sub(r"^https?://", "", self.siteUrl).rstrip("/")
                w = self._parse_int_prefix(ld["width"]) or 1920
                h = self._parse_int_prefix(ld["height"]) or 1080
                if w <= 0:
                    w = 1920
                if h <= 0:
                    h = 1080
                xhr_url = (
                    self.siteUrl
                    + "/xhr/video/"
                    + item_hash
                    + "?hash="
                    + th
                    + "&domain="
                    + quote(hostname, safe="")
                    + "&pixelRatio=1&playerWidth="
                    + str(w)
                    + "&playerHeight="
                    + str(h)
                    + "&fallback=false&embed=false&supportedFormats=mp4"
                )
                xcode, xtext = self._fetch(xhr_url, detail_url)
                if xcode == 200 and xtext:
                    try:
                        xj = json.loads(xtext)
                    except Exception:
                        xj = None
                    if isinstance(xj, dict) and xj.get("available") and isinstance(xj.get("sources"), dict):
                        mp4 = xj["sources"].get("mp4")
                        if isinstance(mp4, dict):
                            signed = self._pick_tier(mp4)
        headers = {
            "User-Agent": self._ua,
            "Referer": detail_url,
        }
        if signed:
            return self._play_result(signed, headers)
        if ld["contentUrl"]:
            return self._play_result(self._decode_entities(ld["contentUrl"]), headers)
        return {
            "parse": 0,
            "msg": "未能提取到播放地址",
        }

    def action(self, action):
        return {
            "msg": "ok",
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

