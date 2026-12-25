# 蛋蛋魔法影视 FongMi 爬虫 v1.0.0（Pax，2026-12-07）
import base64
import gzip
import html
import re
import struct
import time
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

try:
    from lxml import etree
except Exception:
    etree = None

DEFAULT_HOST = "https://www.ddmf.net"
USER_AGENT = "Mozilla/5.0 (Linux; Android 11; Android TV) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/90.0.4430.210 Safari/537.36"
ASPECT = "0.75"
PAGE_SIZE = 20
SEARCH_PAGE_SIZE = 16
TIMEOUT_MS = 8000
RETRY_CODES = [500, 502, 503, 504]
BAR28 = "━" * 28
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
SEO_BLOCK = "艾旦影视,海外影院,海外影视,海外YY,海外抢先电影,海外手机影院,海外影院APP,海外中文影视,海外影视网,海外华人影院,海外影院tv,蛋蛋电影网,海外福利影院,haiwaiyingyuan"

TYPE_NAMES = {
    "1": "电影",
    "2": "电视剧",
    "3": "综艺",
    "4": "动漫",
    "5": "福利视频",
    "6": "动作片",
    "7": "喜剧片",
    "8": "爱情片",
    "9": "科幻片",
    "10": "恐怖片",
    "11": "犯罪片",
    "12": "战争片",
    "13": "国产剧",
    "14": "港台剧",
    "15": "日韩剧",
    "16": "欧美剧",
    "17": "三级伦理",
    "18": "网红主播",
    "20": "动画电影",
    "21": "剧情片",
    "22": "纪录片",
    "23": "日韩综艺",
    "24": "港台综艺",
    "25": "欧美综艺",
    "26": "国产动漫",
    "27": "日韩动漫",
    "28": "欧美动漫",
    "29": "海外动漫",
    "30": "海外剧",
    "31": "大陆综艺",
    "37": "海外抖音",
    "60": "直播",
    "61": "央视",
    "62": "卫视",
    "63": "短剧",
    "64": "影视解说",
    "65": "港台三级",
    "66": "韩国伦理",
    "67": "西方伦理",
    "68": "日本伦理",
    "69": "预告片",
    "70": "网络电影",
    "71": "其他综艺",
}

TYPE_PARENT = {
    "6": "1",
    "7": "1",
    "8": "1",
    "9": "1",
    "10": "1",
    "11": "1",
    "12": "1",
    "20": "1",
    "21": "1",
    "22": "1",
    "64": "1",
    "69": "1",
    "70": "1",
    "13": "2",
    "14": "2",
    "15": "2",
    "16": "2",
    "30": "2",
    "63": "2",
    "23": "3",
    "24": "3",
    "25": "3",
    "31": "3",
    "71": "3",
    "26": "4",
    "27": "4",
    "28": "4",
    "29": "4",
    "17": "5",
    "18": "5",
    "37": "5",
    "65": "5",
    "66": "5",
    "67": "5",
    "68": "5",
    "61": "60",
    "62": "60",
}

CATEGORIES = [
    ("1", "电影"),
    ("2", "电视剧"),
    ("3", "综艺"),
    ("4", "动漫"),
    ("5", "福利视频"),
    ("37", "海外抖音"),
    ("60", "直播"),
]

AREA_OPTIONS = {
    "1": [
        "大陆",
        "香港",
        "台湾",
        "美国",
        "法国",
        "英国",
        "日本",
        "韩国",
        "德国",
        "泰国",
        "印度",
        "意大利",
        "西班牙",
        "加拿大",
        "其他",
    ],
    "2": [
        "内地",
        "韩国",
        "香港",
        "台湾",
        "日本",
        "美国",
        "泰国",
        "英国",
        "新加坡",
        "其他",
    ],
    "3": [
        "中国大陆",
        "内地",
        "港台",
        "日韩",
        "欧美",
    ],
    "4": [
        "国产",
        "日本",
        "欧美",
        "其他",
    ],
}

LANG_OPTIONS = {
    "1": [
        "国语",
        "英语",
        "粤语",
        "闽南语",
        "韩语",
        "日语",
        "法语",
        "德语",
        "其它",
    ],
    "2": [
        "国语",
        "英语",
        "粤语",
        "闽南语",
        "韩语",
        "日语",
        "其它",
    ],
    "3": [
        "汉语普通话",
        "国语",
        "英语",
        "粤语",
        "闽南语",
        "韩语",
        "日语",
        "其它",
    ],
    "4": [
        "国语",
        "英语",
        "粤语",
        "闽南语",
        "韩语",
        "日语",
        "其它",
    ],
}

GENRE_OPTIONS = {
    "1": [
        ("6", "动作片"),
        ("7", "喜剧片"),
        ("8", "爱情片"),
        ("9", "科幻片"),
        ("10", "恐怖片"),
        ("11", "犯罪片"),
        ("12", "战争片"),
        ("20", "动画电影"),
        ("21", "剧情片"),
        ("22", "纪录片"),
        ("64", "影视解说"),
        ("69", "预告片"),
        ("70", "网络电影"),
    ],
    "2": [
        ("13", "国产剧"),
        ("14", "港台剧"),
        ("15", "日韩剧"),
        ("16", "欧美剧"),
        ("30", "海外剧"),
        ("63", "短剧"),
    ],
    "3": [
        ("23", "日韩综艺"),
        ("24", "港台综艺"),
        ("25", "欧美综艺"),
        ("31", "大陆综艺"),
        ("71", "其他综艺"),
    ],
    "4": [
        ("26", "国产动漫"),
        ("27", "日韩动漫"),
        ("28", "欧美动漫"),
        ("29", "海外动漫"),
    ],
    "5": [
        ("17", "三级伦理"),
        ("18", "网红主播"),
        ("37", "海外抖音"),
        ("65", "港台三级"),
        ("66", "韩国伦理"),
        ("67", "西方伦理"),
        ("68", "日本伦理"),
    ],
    "37": [
        ("17", "三级伦理"),
        ("18", "网红主播"),
        ("37", "海外抖音"),
        ("65", "港台三级"),
        ("66", "韩国伦理"),
        ("67", "西方伦理"),
        ("68", "日本伦理"),
    ],
    "60": [
        ("61", "央视"),
        ("62", "卫视"),
    ],
}

YEAR_VALUES = [str(y) for y in range(2026, 2007, -1)]

ORDER_OPTIONS = [
    ("time", "时间排序"),
    ("hits", "人气排序"),
    ("score", "评分排序"),
]

FILTER_DIMS = {
    "1": ["area", "genre", "year", "lang", "order"],
    "2": ["area", "genre", "year", "lang", "order"],
    "3": ["area", "genre", "year", "lang", "order"],
    "4": ["area", "genre", "year", "lang", "order"],
    "5": ["genre", "order"],
    "37": ["genre", "order"],
    "60": ["genre", "order"],
}

CARD_RE = re.compile(r'<a href="/voddetail/(\d+)\.html" title="([^"]*)" class="module-poster-item[^>]*>([\s\S]*?)</a>')
SEARCH_CARD_RE = re.compile(r'<a href="/voddetail/(\d+)\.html" class="module-card-item-poster">([\s\S]*?)</a>')
IMG_RE = re.compile(r'data-original="([^"]+)"')
POSTER_IMG_RE = re.compile(r'<img[^>]*class="lazy lazyload"[^>]*data-original="([^"]+)"')
NOTE_RE = re.compile(r'<div class="module-item-note">([^<]*)</div>')
ALT_RE = re.compile(r'alt="([^"]*)"')
H1_RE = re.compile(r'<h1>([^<]*)</h1>')
TITLE_RE = re.compile(r'<title>([^<]*)</title>')
TAB_RE = re.compile(r'data-dropdown-value="([^"]+)"[^>]*><span>([^<]+)</span><small>(\d+)</small>')
TAG_BLOCK_RE = re.compile(r'<div class="module-info-tag">([\s\S]*?)</div>\s*<div class="module-mobile-play">')
TID_RE = re.compile(r'/vodshow/(\d+)-')
YEAR_RE = re.compile(r'/vodshow/\d+-{11}(\d{4})\.html')
AREA_RE = re.compile(r'/vodshow/\d+-([^\/-]+)-{10}\.html')
CAST_RE = re.compile(r'<span class="module-info-item-title">主演：</span>\s*<div class="module-info-item-content">([\s\S]*?)</div>')
SYNOPSIS_RE = re.compile(r'<div class="module-info-introduction-content[^>]*>([\s\S]*?)</div>')
REMARK_RE = re.compile(r'<span class="module-info-item-title">备注：</span>\s*<div class="module-info-item-content">([^<]*)</div>')
PLAY_URL_RE = re.compile(r'player_aaaa=\{[^}]*"url":"((?:\\.|[^"\\])*)"')


def _text(raw):
    if not raw:
        return ""
    t = re.sub(r"<!--[\s\S]*?-->", " ", str(raw))
    t = re.sub(r"<[^>]*>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def _is_clean(s):
    if not s:
        return False
    if "导演" in s or "導演" in s:
        return False
    return True


def _clean_ep_name(name):
    return str(name or "").replace("$", "").replace("#", "").replace("@@@", "").strip()


def _img_mime(data):
    if not data:
        return ""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _unescape_url(raw):
    if not raw:
        return ""
    out = raw.replace("\\/", "/")
    try:
        return bytes(out, "utf-8").decode("unicode_escape")
    except Exception:
        return out


def _abs_url(url):
    if not url:
        return ""
    url = url.strip()
    if not url:
        return ""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return DEFAULT_HOST + url
    return DEFAULT_HOST + "/" + url


def _format_remarks(note):
    text = _text(note)
    if not text:
        return "影视"
    return "影视 | " + text


def _opt_list(names):
    opts = [{"n": "全部", "v": ""}]
    for name in names:
        opts.append({"n": name, "v": name})
    return opts


def _opt_pairs(pairs):
    opts = [{"n": "全部", "v": ""}]
    for pair in pairs:
        opts.append({"n": pair[1], "v": pair[0]})
    return opts


def _filter_rows(tid):
    rows = []
    dims = FILTER_DIMS.get(tid, [])
    if "area" in dims:
        rows.append({
            "key": "area",
            "name": "地区",
            "init": "",
            "value": _opt_list(AREA_OPTIONS.get(tid, [])),
        })
    if "genre" in dims:
        rows.append({
            "key": "genre",
            "name": "类型",
            "init": "",
            "value": _opt_pairs(GENRE_OPTIONS.get(tid, [])),
        })
    if "year" in dims:
        rows.append({
            "key": "year",
            "name": "年份",
            "init": "",
            "value": _opt_list(YEAR_VALUES),
        })
    if "lang" in dims:
        rows.append({
            "key": "lang",
            "name": "语言",
            "init": "",
            "value": _opt_list(LANG_OPTIONS.get(tid, [])),
        })
    rows.append({
        "key": "order",
        "name": "排序",
        "init": "",
        "value": _opt_pairs(ORDER_OPTIONS),
    })
    return rows


def _strip_seo(synopsis):
    if not synopsis:
        return ""
    out = str(synopsis)
    while SEO_BLOCK in out:
        idx = out.find(SEO_BLOCK)
        out = out[:idx] + out[idx + len(SEO_BLOCK):]
    return out


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self.headers = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
        }
        self._seen = {}

    def init(self, ext):
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        for ext in (".mp4", ".m3u8", ".flv", ".webm", ".mkv", ".avi", ".mov", ".ts"):
            if ext in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def _abs(self, url):
        return _abs_url(url)

    def _pic(self, url):
        url = _abs_url(url)
        if not url:
            return ""
        return self.proxyUrl({
            "type": "img",
            "url": url,
        })

    def _fetch(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        options = {
            "headers": {
                "User-Agent": USER_AGENT,
                "Referer": ref,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "keep-alive",
            },
            "timeout": timeout,
            "buffer": 3,
        }
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self.net.req(url, options)
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            code = int(resp.get("code", 0) or 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            if code == 200:
                headers_out = resp.get("headers") or {}
                enc = ""
                if isinstance(headers_out, dict):
                    enc = headers_out.get("Content-Encoding", "") or ""
                    if isinstance(enc, list):
                        enc = enc[0] if enc else ""
                if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                return raw.decode("utf-8", "ignore")
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _fetch_bytes(self, url, referer="", retries=2, timeout=TIMEOUT_MS):
        ref = referer or (self.host + "/")
        options = {
            "headers": {
                "User-Agent": USER_AGENT,
                "Referer": ref,
                "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
                "Connection": "keep-alive",
            },
            "timeout": timeout,
            "buffer": 3,
        }
        last_err = ""
        for attempt in range(retries + 1):
            try:
                resp = self.net.req(url, options)
            except Exception as e:
                last_err = str(e)
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt < retries:
                    continue
                raise ValueError("fetch failed: %s" % last_err[:80])
            code = int(resp.get("code", 0) or 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            if code == 200:
                return raw
            if code in RETRY_CODES and attempt < retries:
                continue
            raise ValueError("HTTP %d" % code)
        raise ValueError("fetch failed: %s" % last_err[:80])

    def _to_page(self, pg):
        try:
            value = int(pg)
        except Exception:
            return 1
        if value < 1:
            return 1
        return value

    def _page_meta(self, pg, items, page_size):
        if len(items) >= page_size:
            pagecount = pg + 1
        else:
            pagecount = pg
        if pg >= pagecount:
            total = (pagecount - 1) * page_size + len(items)
        else:
            total = 0
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": page_size,
            "total": total,
        }

    def _show_url(self, tid, area="", order="", lang="", year="", page=1):
        segs = []
        segs.append(str(tid))
        segs.append(urllib.parse.quote(area, safe=""))
        segs.append(urllib.parse.quote(order, safe=""))
        segs.append("")
        segs.append(urllib.parse.quote(lang, safe=""))
        segs.append("")
        segs.append("")
        segs.append("")
        if page <= 1:
            segs.append("")
        else:
            segs.append(str(page))
        segs.append("")
        segs.append("")
        segs.append(urllib.parse.quote(year, safe=""))
        return self.host + "/vodshow/" + "-".join(segs) + ".html"

    def _search_url(self, keyword, page=1):
        segs = []
        segs.append(urllib.parse.quote(keyword, safe=""))
        for _i in range(9):
            segs.append("")
        if page <= 1:
            segs.append("")
        else:
            segs.append(str(page))
        segs.append("")
        segs.append("")
        segs.append("")
        return self.host + "/vodsearch/" + "-".join(segs) + ".html"

    def _parse_cards(self, html_text, type_name=""):
        items = []
        for m in CARD_RE.finditer(html_text):
            vid = m.group(1)
            name = _text(m.group(2))
            block = m.group(3)
            poster = ""
            img_m = IMG_RE.search(block)
            if img_m:
                poster = self._pic(img_m.group(1))
            note = ""
            note_m = NOTE_RE.search(block)
            if note_m:
                note = note_m.group(1)
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": poster,
                "type_name": type_name,
                "vod_remarks": _format_remarks(note),
                "style": {"type": "rect", "ratio": float(ASPECT)},
            })
        return items

    def _parse_search_cards(self, html_text):
        items = []
        for m in SEARCH_CARD_RE.finditer(html_text):
            vid = m.group(1)
            block = m.group(2)
            name = ""
            alt_m = ALT_RE.search(block)
            if alt_m:
                name = _text(alt_m.group(1))
            poster = ""
            img_m = IMG_RE.search(block)
            if img_m:
                poster = self._pic(img_m.group(1))
            note = ""
            note_m = NOTE_RE.search(block)
            if note_m:
                note = note_m.group(1)
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": poster,
                "type_name": "",
                "vod_remarks": _format_remarks(note),
                "style": {"type": "rect", "ratio": float(ASPECT)},
            })
        return items

    def _parse_sources(self, html_text, vid):
        tabs = []
        for tm in TAB_RE.finditer(html_text):
            try:
                count = int(tm.group(3))
            except Exception:
                count = 0
            name = _text(tm.group(2)) or _text(tm.group(1))
            tabs.append({"name": name, "count": count})
        ep_re = re.compile(r'<a[^>]*href="/vodplay/' + re.escape(vid) + r'-(\d+)-(\d+)\.html"[^>]*><span>([^<]*)</span>')
        by_sid = {}
        sid_order = []
        for em in ep_re.finditer(html_text):
            sid = em.group(1)
            nid = em.group(2)
            ep_name = _text(em.group(3))
            if not ep_name:
                ep_name = "第" + nid + "集"
            if sid not in by_sid:
                by_sid[sid] = []
                sid_order.append(sid)
            by_sid[sid].append((nid, ep_name))
        sources = []
        tab_idx = 0
        for sid in sid_order:
            episodes = by_sid.get(sid, [])
            if not episodes:
                continue
            name = ""
            while tab_idx < len(tabs):
                tab = tabs[tab_idx]
                tab_idx += 1
                if tab["count"] > 0:
                    name = tab["name"]
                    break
            if not name:
                name = "线路" + sid
            sources.append({
                "sid": sid,
                "name": name,
                "eps": episodes,
            })
        return sources

    def _parse_related(self, html_text, vid):
        items = []
        idx = html_text.find("相关推荐")
        if idx < 0:
            return items
        end_idx = html_text.find("fixedGroup", idx)
        if end_idx >= 0:
            slice_text = html_text[idx:end_idx]
        else:
            slice_text = html_text[idx:]
        seen = set()
        for m in CARD_RE.finditer(slice_text):
            rid = m.group(1)
            if rid == vid or rid in seen:
                continue
            seen.add(rid)
            title = _text(m.group(2))
            poster = ""
            img_m = IMG_RE.search(m.group(3))
            if img_m:
                poster = self._pic(img_m.group(1))
            items.append({"vid": rid, "title": title, "pic": poster})
        return items

    def _build_summary(self, title, type_name, line_name, vid, related, synopsis):
        lines = []
        lines.append("影视交流群: @channel")
        lines.append("当前主站: " + self.host)
        lines.append(BAR28)
        body = ""
        if synopsis:
            body = _text(_strip_seo(synopsis))
        if body and _is_clean(body):
            lines.append(body)
            return "\n".join(lines)
        if _is_clean(title):
            lines.append("标题：" + title)
        if type_name and _is_clean(type_name):
            lines.append("分类：" + type_name)
        if line_name and _is_clean(line_name):
            lines.append("片源：" + line_name)
        lines.append("编号：" + vid)
        if related:
            names = []
            for r in related[:6]:
                if _is_clean(r["title"]):
                    names.append(r["title"])
            if names:
                lines.append("相关推荐：" + "、".join(names))
        return "\n".join(lines)

    def _parse_detail(self, html_text, vid):
        if "module-info-heading" not in html_text:
            title_m = TITLE_RE.search(html_text)
            title_text = _text(title_m.group(1)) if title_m else ""
            if "错误提示" in title_text:
                raise ValueError("未找到该影片")
            raise ValueError("详情数据异常")
        title = ""
        h1_m = H1_RE.search(html_text)
        if h1_m:
            title = _text(h1_m.group(1))
        if not title:
            title_m = TITLE_RE.search(html_text)
            if title_m:
                raw_title = _text(title_m.group(1))
                cut = raw_title.find("详情介绍")
                if cut > 0:
                    title = raw_title[:cut]
                else:
                    title = raw_title
                title = title.replace("《", "").replace("》", "").strip()
        if not title:
            title = vid
        poster = ""
        poster_m = POSTER_IMG_RE.search(html_text)
        if poster_m:
            poster = self._pic(poster_m.group(1))
        if not poster:
            img_m = IMG_RE.search(html_text)
            if img_m:
                poster = self._pic(img_m.group(1))
        type_id = ""
        tag_m = TAG_BLOCK_RE.search(html_text)
        if tag_m:
            tid_m = TID_RE.search(tag_m.group(1))
            if tid_m:
                type_id = tid_m.group(1)
        if not type_id:
            tid_m = TID_RE.search(html_text)
            if tid_m:
                type_id = tid_m.group(1)
        type_name = TYPE_NAMES.get(type_id, "")
        year = ""
        year_m = YEAR_RE.search(html_text)
        if year_m:
            year = year_m.group(1)
        area = ""
        area_m = AREA_RE.search(html_text)
        if area_m:
            area = urllib.parse.unquote(area_m.group(1))
        actors = []
        cast_m = CAST_RE.search(html_text)
        if cast_m:
            cast_str = _text(cast_m.group(1))
            for part in cast_str.split("/"):
                name = _text(part)
                if not name:
                    continue
                for sub in name.split(","):
                    sub_name = _text(sub)
                    if sub_name and sub_name not in actors:
                        actors.append(sub_name)
        actors.append(BRAND_ACTOR)
        vod_actor = "，".join(actors)
        synopsis = ""
        syn_m = SYNOPSIS_RE.search(html_text)
        if syn_m:
            synopsis = _text(syn_m.group(1))
        remark = ""
        remark_m = REMARK_RE.search(html_text)
        if remark_m:
            remark = _text(remark_m.group(1))
        related = self._parse_related(html_text, vid)
        sources = self._parse_sources(html_text, vid)
        if not sources:
            raise ValueError("详情页无播放源")
        main_source = sources[0]
        main_name = main_source["name"]
        from_names = []
        url_parts = []
        for src_idx, src in enumerate(sources):
            from_names.append(src["name"])
            eps_strs = []
            for (nid, ep_name) in src["eps"]:
                if src_idx == 0 and len(src["eps"]) == 1:
                    ep_name = title
                play_url = self.host + "/vodplay/" + vid + "-" + src["sid"] + "-" + nid + ".html"
                eps_strs.append(_clean_ep_name(ep_name) + "$" + play_url)
            url_parts.append("#".join(eps_strs))
        if related and main_source:
            if len(main_source["eps"]) == 1:
                rel_strs = []
                for r in related:
                    rel_play = self.host + "/vodplay/" + r["vid"] + "-1-1.html"
                    rel_title = _clean_ep_name(r["title"])
                    rel_strs.append(rel_title + "$" + rel_play + "@@@" + rel_title)
                url_parts[0] = url_parts[0] + "#" + "#".join(rel_strs)
            else:
                from_names.append("相关推荐")
                rel_strs = []
                for r in related:
                    rel_strs.append(_clean_ep_name(r["title"]) + "$rel:" + r["vid"])
                url_parts.append("#".join(rel_strs))
        vod_content = self._build_summary(title, type_name, main_name, vid, related, synopsis)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "type_id": type_id,
            "type_name": type_name,
            "vod_year": year,
            "vod_area": area,
            "vod_remarks": _format_remarks(remark),
            "vod_actor": vod_actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": vod_content,
            "vod_play_from": "$$$".join(from_names),
            "vod_play_url": "$$$".join(url_parts),
        }
        return vod

    def _detail(self, vid):
        url = self.host + "/voddetail/" + str(vid) + ".html"
        html_text = self._fetch(url, referer=self.host + "/")
        return self._parse_detail(html_text, str(vid))

    def homeContent(self, filter):
        classes = []
        for (tid, name) in CATEGORIES:
            classes.append({"type_id": tid, "type_name": name})
        if not filter:
            return {"class": classes}
        filters = {}
        for (tid, name) in CATEGORIES:
            filters[tid] = _filter_rows(tid)
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        return self.categoryContent("1", "1", False, {})

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid)
        page = self._to_page(pg)
        if tid not in FILTER_DIMS:
            meta = self._page_meta(page, [], PAGE_SIZE)
            return {
                "list": [],
                "page": meta["page"],
                "pagecount": meta["pagecount"],
                "limit": meta["limit"],
                "total": meta["total"],
            }
        if tid == "60" and page > 1:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        ext = extend or {}
        area = str(ext.get("area") or "")
        genre = str(ext.get("genre") or "")
        order = str(ext.get("order") or "")
        lang = str(ext.get("lang") or "")
        year = str(ext.get("year") or "")
        eff_id = genre or tid
        url = self._show_url(eff_id, area=area, order=order, lang=lang, year=year, page=page)
        html_text = self._fetch(url, referer=self.host + "/")
        type_name = TYPE_NAMES.get(tid, "")
        cards = self._parse_cards(html_text, type_name)
        key = (tid, area, genre, year, lang, order)
        seen = self._seen.get(key)
        if seen is None:
            seen = set()
            self._seen[key] = seen
        if page == 1:
            seen.clear()
            for c in cards:
                seen.add(c["vod_id"])
            fresh = cards
        else:
            fresh = []
            for c in cards:
                if c["vod_id"] in seen:
                    continue
                seen.add(c["vod_id"])
                fresh.append(c)
        meta = self._page_meta(page, fresh, PAGE_SIZE)
        return {
            "list": fresh,
            "page": meta["page"],
            "pagecount": meta["pagecount"],
            "limit": meta["limit"],
            "total": meta["total"],
        }

    def searchContent(self, key, quick, pg):
        keyword = str(key or "").strip()
        if not keyword:
            meta = self._page_meta(1, [], SEARCH_PAGE_SIZE)
            return {
                "list": [],
                "page": meta["page"],
                "pagecount": meta["pagecount"],
                "limit": meta["limit"],
                "total": meta["total"],
            }
        page = self._to_page(pg)
        url = self._search_url(keyword, page=page)
        html_text = self._fetch(url, referer=self.host + "/")
        cards = self._parse_search_cards(html_text)
        meta = self._page_meta(page, cards, SEARCH_PAGE_SIZE)
        return {
            "list": cards,
            "page": meta["page"],
            "pagecount": meta["pagecount"],
            "limit": meta["limit"],
            "total": meta["total"],
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        items = []
        for vid in ids:
            try:
                vod = self._detail(str(vid))
            except Exception as e:
                return {"list": [], "msg": str(e)[:200]}
            items.append(vod)
        return {"list": items}

    def _extract_play_url(self, play_url, referer):
        html_text = self._fetch(play_url, referer=referer)
        m = PLAY_URL_RE.search(html_text)
        if not m:
            raise ValueError("未获取到有效播放地址")
        video_url = _unescape_url(m.group(1))
        if not video_url:
            raise ValueError("未获取到有效播放地址")
        video_url = _abs_url(video_url)
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": play_url,
        }
        if ".m3u8" in video_url:
            return {"parse": 0, "url": video_url, "header": headers}
        return {"parse": 1, "url": video_url, "header": headers}

    def _resolve_first_episode(self, vid):
        vod = self._detail(vid)
        play_url = vod.get("vod_play_url", "")
        if not play_url:
            raise ValueError("未找到可播放线路")
        first_line = play_url.split("$$$")[0]
        first_ep = first_line.split("#")[0]
        if "$" not in first_ep:
            raise ValueError("未找到可播放线路")
        return first_ep.split("$", 1)[1]

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        if not value:
            return {"parse": 1, "url": "", "msg": "缺少播放地址"}
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {"parse": 1, "url": "", "msg": "缺少影片编号"}
            play_url = self._resolve_first_episode(vid)
            return self._extract_play_url(play_url, self.host + "/voddetail/" + vid + ".html")
        if "@@@" in value:
            play_url = value.split("@@@")[0].strip()
            if not play_url:
                return {"parse": 1, "url": "", "msg": "缺少播放地址"}
            if not play_url.startswith("http"):
                return {"parse": 1, "url": "", "msg": "播放地址无效"}
            try:
                return self._extract_play_url(play_url, self.host + "/")
            except Exception:
                vid_m = re.search(r"/vodplay/(\d+)-", play_url)
                if vid_m:
                    first = self._resolve_first_episode(vid_m.group(1))
                    return self._extract_play_url(first, self.host + "/")
                raise
        if value.startswith("http"):
            if ".m3u8" in value or ".mp4" in value:
                headers = {
                    "User-Agent": USER_AGENT,
                    "Referer": self.host + "/",
                }
                return {"parse": 0, "url": value, "header": headers}
            return self._extract_play_url(value, self.host + "/")
        if not value.isdigit():
            return {"parse": 1, "url": "", "msg": "播放地址无效"}
        play_url = self._resolve_first_episode(value)
        return self._extract_play_url(play_url, self.host + "/voddetail/" + value + ".html")

    def proxy(self, params):
        if not isinstance(params, dict):
            return [404, "text/plain", b""]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b""]
        try:
            raw = self._fetch_bytes(url, referer=self.host + "/")
        except Exception:
            return [404, "text/plain", b""]
        if len(raw) > 20971520:
            return [413, "text/plain", b""]
        mime = _img_mime(raw[:16])
        if not mime:
            return [404, "text/plain", b""]
        return [200, mime, raw]

    def liveContent(self, url):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        self._seen = {}
        return None

