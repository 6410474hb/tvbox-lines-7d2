# 18AV FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import base64
import json
import re
from urllib.parse import quote
from urllib.parse import unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
SITE_URL = "https://mjv011.com"
TIMEOUT_MS = 8000
FALLBACK_PIC = "https://mjv011.com/images/1v.jpg"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
BRAND_PLAY_FROM = "默认线路"
BRAND = "影视"

_sbox = bytes([
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
])

_inv_sbox = bytes([
    0x52, 0x09, 0x6a, 0xd5, 0x30, 0x36, 0xa5, 0x38, 0xbf, 0x40, 0xa3, 0x9e, 0x81, 0xf3, 0xd7, 0xfb,
    0x7c, 0xe3, 0x39, 0x82, 0x9b, 0x2f, 0xff, 0x87, 0x34, 0x8e, 0x43, 0x44, 0xc4, 0xde, 0xe9, 0xcb,
    0x54, 0x7b, 0x94, 0x32, 0xa6, 0xc2, 0x23, 0x3d, 0xee, 0x4c, 0x95, 0x0b, 0x42, 0xfa, 0xc3, 0x4e,
    0x08, 0x2e, 0xa1, 0x66, 0x28, 0xd9, 0x24, 0xb2, 0x76, 0x5b, 0xa2, 0x49, 0x6d, 0x8b, 0xd1, 0x25,
    0x72, 0xf8, 0xf6, 0x64, 0x86, 0x68, 0x98, 0x16, 0xd4, 0xa4, 0x5c, 0xcc, 0x5d, 0x65, 0xb6, 0x92,
    0x6c, 0x70, 0x48, 0x50, 0xfd, 0xed, 0xb9, 0xda, 0x5e, 0x15, 0x46, 0x57, 0xa7, 0x8d, 0x9d, 0x84,
    0x90, 0xd8, 0xab, 0x00, 0x8c, 0xbc, 0xd3, 0x0a, 0xf7, 0xe4, 0x58, 0x05, 0xb8, 0xb3, 0x45, 0x06,
    0xd0, 0x2c, 0x1e, 0x8f, 0xca, 0x3f, 0x0f, 0x02, 0xc1, 0xaf, 0xbd, 0x03, 0x01, 0x13, 0x8a, 0x6b,
    0x3a, 0x91, 0x11, 0x41, 0x4f, 0x67, 0xdc, 0xea, 0x97, 0xf2, 0xcf, 0xce, 0xf0, 0xb4, 0xe6, 0x73,
    0x96, 0xac, 0x74, 0x22, 0xe7, 0xad, 0x35, 0x85, 0xe2, 0xf9, 0x37, 0xe8, 0x1c, 0x75, 0xdf, 0x6e,
    0x47, 0xf1, 0x1a, 0x71, 0x1d, 0x29, 0xc5, 0x89, 0x6f, 0xb7, 0x62, 0x0e, 0xaa, 0x18, 0xbe, 0x1b,
    0xfc, 0x56, 0x3e, 0x4b, 0xc6, 0xd2, 0x79, 0x20, 0x9a, 0xdb, 0xc0, 0xfe, 0x78, 0xcd, 0x5a, 0xf4,
    0x1f, 0xdd, 0xa8, 0x33, 0x88, 0x07, 0xc7, 0x31, 0xb1, 0x12, 0x10, 0x59, 0x27, 0x80, 0xec, 0x5f,
    0x60, 0x51, 0x7f, 0xa9, 0x19, 0xb5, 0x4a, 0x0d, 0x2d, 0xe5, 0x7a, 0x9f, 0x93, 0xc9, 0x9c, 0xef,
    0xa0, 0xe0, 0x3b, 0x4d, 0xae, 0x2a, 0xf5, 0xb0, 0xc8, 0xeb, 0xbb, 0x3c, 0x83, 0x53, 0x99, 0x61,
    0x17, 0x2b, 0x04, 0x7e, 0xba, 0x77, 0xd6, 0x26, 0xe1, 0x69, 0x14, 0x63, 0x55, 0x21, 0x0c, 0x7d,
])

_rcon = [
    0x01,
    0x02,
    0x04,
    0x08,
    0x10,
    0x20,
    0x40,
    0x80,
    0x1b,
    0x36,
]


def _xtime(a):
    if a & 0x80:
        return ((a << 1) ^ 0x1b) & 0xff
    return (a << 1) & 0xff


def _gf_mul(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


_mul_e = bytes(_gf_mul(0x0e, i) for i in range(256))
_mul_b = bytes(_gf_mul(0x0b, i) for i in range(256))
_mul_d = bytes(_gf_mul(0x0d, i) for i in range(256))
_mul_9 = bytes(_gf_mul(0x09, i) for i in range(256))

_key_schedules = {}


def _key_schedule(key):
    k = bytes(key)
    if k in _key_schedules:
        return _key_schedules[k]
    w = []
    for i in range(4):
        w.append(
            [
                key[4 * i],
                key[4 * i + 1],
                key[4 * i + 2],
                key[4 * i + 3],
            ]
        )
    for i in range(4, 44):
        temp = w[i - 1][:]
        if i % 4 == 0:
            temp = temp[1:] + temp[:1]
            temp = [_sbox[b] for b in temp]
            temp[0] ^= _rcon[i // 4 - 1]
        w.append([w[i - 4][j] ^ temp[j] for j in range(4)])
    _key_schedules[k] = w
    return w


def _dec_block(block, w):
    s = list(block)
    for c in range(4):
        rk = w[40 + c]
        for j in range(4):
            s[4 * c + j] ^= rk[j]
    box = _inv_sbox
    shift = [
        0,
        13,
        10,
        7,
        4,
        1,
        14,
        11,
        8,
        5,
        2,
        15,
        12,
        9,
        6,
        3,
    ]
    for rnd in range(9, 0, -1):
        t = [box[s[shift[i]]] for i in range(16)]
        for c in range(4):
            rk = w[rnd * 4 + c]
            for j in range(4):
                t[4 * c + j] ^= rk[j]
        out = [0] * 16
        for c in range(4):
            a = t[4 * c]
            b = t[4 * c + 1]
            d = t[4 * c + 2]
            e = t[4 * c + 3]
            out[4 * c] = _mul_e[a] ^ _mul_b[b] ^ _mul_d[d] ^ _mul_9[e]
            out[4 * c + 1] = _mul_9[a] ^ _mul_e[b] ^ _mul_b[d] ^ _mul_d[e]
            out[4 * c + 2] = _mul_d[a] ^ _mul_9[b] ^ _mul_e[d] ^ _mul_b[e]
            out[4 * c + 3] = _mul_b[a] ^ _mul_d[b] ^ _mul_9[d] ^ _mul_e[e]
        s = out
    t = [box[s[shift[i]]] for i in range(16)]
    for c in range(4):
        rk = w[c]
        for j in range(4):
            t[4 * c + j] ^= rk[j]
    return bytes(t)


def _aes_cbc_decrypt(data, key, iv):
    if not data or len(data) % 16:
        return data
    n = len(data) // 16
    w = _key_schedule(key)
    out = bytearray(len(data))
    prev = iv
    for i in range(n):
        block = data[i * 16:(i + 1) * 16]
        dec = _dec_block(block, w)
        for j in range(16):
            out[i * 16 + j] = dec[j] ^ prev[j]
        prev = block
    pad = out[-1]
    if 1 <= pad <= 16:
        return bytes(out[:-pad])
    return bytes(out)


def _is_novel(tid_or_vid):
    if not tid_or_vid:
        return False
    return tid_or_vid.startswith("novel")


def _is_image(tid_or_vid):
    if not tid_or_vid:
        return False
    return any(
        tid_or_vid.startswith(p)
        for p in [
            "18H",
            "doujin",
            "cg",
            "cwp",
        ]
    )


_TYPE_NAMES = {
    "chinese": "中文字幕",
    "censored": "有码",
    "uncensored": "无码",
    "reducing-mosaic": "无码破解",
    "amateurjav": "素人",
    "animation": "H动画",
    "dt": "国产自拍",
    "18H": "18H漫画",
    "cg": "写真图集",
    "cwp": "国产写真",
    "novel": "小说",
}

_RATIOS = {
    "chinese": 1.49,
    "censored": 1.49,
    "uncensored": 1.78,
    "reducing-mosaic": 1.78,
    "amateurjav": 1.78,
    "animation": 0.72,
    "dt": 1.33,
    "18H": 2.34,
    "doujin": 2.34,
    "cg": 1.37,
    "cwp": 1.5,
    "novel": 2.5,
}


def _ratio_for(ctype):
    return _RATIOS.get(ctype, 1.49)


def _sanitize_synopsis(text):
    lines = []
    for line in str(text or "").splitlines():
        value = line.strip()
        if not value:
            continue
        if "导演" in value:
            continue
        if "已为您解析汇聚" in value:
            continue
        if re.fullmatch(r"(?:共\s*)?\d+\s*(?:集|P|张图片|话)", value):
            continue
        lines.append(value)
    return "\n".join(lines)


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE_URL
        self.host = SITE_URL
        self.headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": SITE_URL + "/",
        }

    def isVideoFormat(self, url):
        if not url:
            return False
        return ".m3u8" in url or ".mp4" in url or ".ts" in url

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def init(self, extend=""):
        self._fetch(self.host + "/zh/chinese_IamOverEighteenYearsOld/19/index.html")
        return None

    def _raw_get(self, url):
        try:
            response = self.net.req(
                url,
                {
                    "headers": self.headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True,
                },
            )
        except Exception:
            return ""
        if response.get("error"):
            return ""
        if int(response.get("code", 0)) != 200:
            return ""
        raw = response.get("content", b"")
        if isinstance(raw, bytes):
            return raw.decode("utf-8", "ignore")
        return str(raw or "")

    def _fetch(self, url):
        age_done = False
        best = ""
        for _ in range(2):
            text = self._raw_get(url)
            if not text:
                continue
            if len(text) > len(best):
                best = text
            if len(text) < 3000 and (
                "同意(enter)" in text or "IamOverEighteenYearsOld" in text
            ):
                if age_done:
                    break
                age_done = True
                self._raw_get(
                    self.host + "/zh/chinese_IamOverEighteenYearsOld/19/index.html"
                )
                continue
            if len(text) > 3000:
                return text
        return best

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7)),
        ]
        return "\n".join(lines)

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _ld_description(self, text):
        m = re.search(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', text)
        if not m:
            return ""
        try:
            value = json.loads('"' + m.group(1) + '"')
        except Exception:
            value = m.group(1)
        return _sanitize_synopsis(value)

    def _related(self, text, self_vid):
        index = text.find("隨機主題")
        if index < 0:
            return []
        tail = text[index:]
        items = self._parse_posts(tail, "chinese_category")
        related = []
        seen = set()
        for item in items:
            vid = item.get("vod_id") or ""
            if not vid or vid == self_vid or vid in seen:
                continue
            seen.add(vid)
            title = str(item.get("vod_name") or "").replace("$", "＄").replace("#", "＃")
            related.append(
                {
                    "vid": vid,
                    "title": title,
                }
            )
        return related

    def _related_episodes(self, related):
        episodes = []
        for item in related:
            episodes.append(
                "%s$%s@@@%s"
                % (
                    item["title"],
                    quote(item["vid"], safe=""),
                    item["title"],
                )
            )
        return episodes

    def _content(self, synopsis, title, ctype, num, related):
        if synopsis:
            return self._brand_block() + "\n" + synopsis
        lines = [
            "标题：" + title,
            "分类：" + _TYPE_NAMES.get(ctype, ctype),
            "片源：mjv011.com",
            "编号：" + num,
        ]
        for item in related[:6]:
            lines.append("相关推荐：" + item["title"])
        return self._brand_block() + "\n" + "\n".join(lines)

    def _parse_text_posts(self, text):
        items = []
        for m in re.finditer(
            r"<div class='post'>\s*<div class='con'>\s*<h3[^>]*><a[^>]*href=\"([^\"]+)\"[^>]*>([^<]+)</a></h3>",
            text,
        ):
            href, title = m.groups()
            mm = re.search(r"/([^/]+)_content/(\d+)/([^/]+)\.html", href)
            if not mm:
                continue
            ctype, vid, slug = mm.group(1), mm.group(2), mm.group(3)
            items.append(
                {
                    "vod_id": "%s#%s#%s" % (ctype, vid, slug),
                    "vod_name": title.strip(),
                    "vod_pic": FALLBACK_PIC,
                    "vod_remarks": BRAND,
                    "style": {
                        "type": "rect",
                        "ratio": 2.5,
                    },
                }
            )
        return items

    def _parse_posts(self, text, tid=""):
        if _is_novel(tid):
            return self._parse_text_posts(text)
        items = []
        if not text:
            return items
        parts = text.split("<div class='post")
        for part in parts[1:]:
            m = re.search(r'href="([^"]+_content/\d+/[^"/]+\.html)"', part)
            if not m:
                continue
            href = m.group(1)
            mm = re.search(r"/([^/]+)_content/(\d+)/([^/]+)\.html", href)
            if not mm:
                continue
            ctype, vid, slug = mm.group(1), mm.group(2), mm.group(3)
            mt = re.search(r"<h3[^>]*>\s*<a[^>]*>([^<]+)</a>", part)
            if not mt:
                continue
            title = mt.group(1).strip()
            if not title:
                continue
            pic = ""
            mp = re.search(r"<img[^>]*src='([^']+)'", part)
            if not mp:
                mp = re.search(r'<img[^>]*src="([^"]+)"', part)
            if mp:
                pic = mp.group(1)
            date = ""
            md = re.search(r"<div class='meta'>([^<]*)</div>", part)
            if md:
                date = md.group(1).strip()
            if date:
                remarks = BRAND + " | " + date
            else:
                remarks = BRAND
            items.append(
                {
                    "vod_id": "%s#%s#%s" % (ctype, vid, slug),
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks,
                    "style": {
                        "type": "rect",
                        "ratio": _ratio_for(ctype),
                    },
                }
            )
        return items

    def _build_cat_url(self, tid, page, extend=None):
        if extend and extend.get("sub"):
            sub = quote(unquote(extend["sub"]), safe="/()")
            return "%s/zh/%s/%s.html" % (self.host, sub, page)
        if tid.startswith("search_"):
            kw = quote(tid[7:], safe="")
            return "%s/zh/chinese_search/all/%s/%s.html" % (self.host, kw, page)
        if tid.endswith("_random"):
            tid = tid + "/all"
        elif "/" not in tid:
            tid = tid + "_random/all"
        if page == 1:
            return "%s/zh/%s/index.html" % (self.host, tid)
        return "%s/zh/%s/index_%s.html" % (self.host, tid, page)

    def homeContent(self, filter):
        classes = [
            {
                "type_id": "chinese_random/all",
                "type_name": "中文字幕",
            },
            {
                "type_id": "censored_random/all",
                "type_name": "有码",
            },
            {
                "type_id": "uncensored_random/all",
                "type_name": "无码",
            },
            {
                "type_id": "reducing-mosaic_random/all",
                "type_name": "无码破解",
            },
            {
                "type_id": "amateurjav_random/all",
                "type_name": "素人",
            },
            {
                "type_id": "animation_random/all",
                "type_name": "H动画",
            },
            {
                "type_id": "dt_random/all",
                "type_name": "国产自拍",
            },
            {
                "type_id": "18H_random/all",
                "type_name": "18H漫画",
            },
            {
                "type_id": "cg_random/all",
                "type_name": "写真图集",
            },
            {
                "type_id": "cwp_random/all",
                "type_name": "国产写真",
            },
            {
                "type_id": "novel_random/all",
                "type_name": "小说",
            },
        ]
        result = {
            "class": classes,
            "type": "影视",
        }
        if filter:
            result["filters"] = self._build_filters()
        return result

    def _opt(self, name, value):
        return {
            "n": name,
            "v": value,
        }

    def _group(self, name, options):
        return [
            {
                "key": "sub",
                "name": name,
                "init": "",
                "value": options,
            }
        ]

    def _build_filters(self):
        filters = {}
        chinese_opts = [
            self._opt("全部", ""),
            self._opt("随机", "chinese_randomall/all"),
            self._opt("类别清单", "chinese_categorylist/list"),
        ]
        filters["chinese_random/all"] = self._group("中文字幕", chinese_opts)
        uncensored_opts = [
            self._opt("全部", ""),
            self._opt("一本道(1pondo)", "uncensored_makersr/32/一本道(1pondo)"),
            self._opt("カリビアンコム(Caribbeancom)", "uncensored_makersr/30/カリビアンコム(Caribbeancom)"),
            self._opt("カリビアンコムPPV", "uncensored_makersr/40/カリビアンコムPPV(Caribbeancompr)"),
            self._opt("天然むすめ(10musume)", "uncensored_makersr/31/天然むすめ(10musume)"),
            self._opt("HEYZO", "uncensored_makersr/17/HEYZO"),
            self._opt("東京熱(Tokyo Hot)", "uncensored_makersr/29/東京熱(Tokyo Hot)"),
            self._opt("ガチん娘！(Gachinco)", "uncensored_makersr/35/ガチん娘！(Gachinco)"),
            self._opt("パコパコママ(pacopacomama)", "uncensored_makersr/36/パコパコママ(pacopacomama)"),
            self._opt("エッチな4610", "uncensored_makersr/34/エッチな4610"),
            self._opt("人妻斬り0930", "uncensored_makersr/38/人妻斬り0930"),
            self._opt("エッチな0930", "uncensored_makersr/39/エッチな0930"),
            self._opt("トリプルエックス(XXX-AV)", "uncensored_makersr/126/トリプルエックス (XXX-AV)"),
        ]
        filters["uncensored_random/all"] = self._group("厂商", uncensored_opts)
        animation_opts = [
            self._opt("全部", ""),
            self._opt("H有码动画", "CensoredAnimation_random/all"),
            self._opt("H无码动画", "UncensoredAnimation_random/all"),
            self._opt("H_3D动画", "tdAnimation_random/all"),
        ]
        filters["animation_random/all"] = self._group("动漫", animation_opts)
        comic_opts = [
            self._opt("全部", ""),
            self._opt("短篇同人", "doujin_random/all"),
        ]
        filters["18H_random/all"] = self._group("漫画", comic_opts)
        cg_opts = [
            self._opt("全部", ""),
            self._opt("Bejean On Line", "cg_search/all/Bejean On Line"),
            self._opt("Bomb.tv", "cg_search/all/Bomb.tv"),
            self._opt("DGC", "cg_search/all/DGC"),
            self._opt("Graphis Gals", "cg_search/all/Graphis Gals"),
            self._opt("Graphis Hatsunugi", "cg_search/all/Graphis Hatsunugi"),
            self._opt("image.tv", "cg_search/all/image.tv"),
            self._opt("Sabra.net", "cg_search/all/Sabra.net"),
            self._opt("S-Cute", "cg_search/all/S-Cute"),
            self._opt("X-City", "cg_search/all/X-City"),
            self._opt("YS Web", "cg_search/all/YS Web"),
        ]
        filters["cg_random/all"] = self._group("系列", cg_opts)
        cwp_opts = [
            self._opt("全部", ""),
            self._opt("3AGirl AAA女郎", "cwp_search/all/3AGirl AAA女郎"),
            self._opt("ROSI寫真", "cwp_search/all/ROSI寫真"),
            self._opt("RU1MM 如壹寫真", "cwp_search/all/RU1MM 如壹寫真"),
            self._opt("DISI第四印象", "cwp_search/all/DISI第四印象"),
        ]
        filters["cwp_random/all"] = self._group("系列", cwp_opts)
        novel_opts = [
            self._opt("全部", ""),
            self._opt("學生校園", "novel_search/all/學生校園"),
            self._opt("職場激情", "novel_search/all/職場激情"),
            self._opt("經驗故事", "novel_search/all/經驗故事"),
            self._opt("暴力虐待", "novel_search/all/暴力虐待"),
            self._opt("不倫戀情", "novel_search/all/不倫戀情"),
            self._opt("群體換伴", "novel_search/all/群體換伴"),
            self._opt("人妻熟女", "novel_search/all/人妻熟女"),
            self._opt("科學幻想", "novel_search/all/科學幻想"),
            self._opt("其他故事", "novel_search/all/其他故事"),
            self._opt("玄幻仙俠", "novel_search/all/玄幻仙俠"),
            self._opt("動漫修改", "novel_search/all/動漫修改"),
            self._opt("長篇連載", "novel_search/all/長篇連載"),
        ]
        filters["novel_random/all"] = self._group("主题", novel_opts)
        return filters

    def homeVideoContent(self):
        text = self._fetch(
            self.host + "/zh/chinese_IamOverEighteenYearsOld/19/index.html"
        )
        items = self._parse_posts(text, "content_news/all")
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        try:
            return self._categoryContent_inner(tid, page, filter, extend)
        except Exception:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }

    def _categoryContent_inner(self, tid, pg, filter, extend):
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        if not extend:
            extend = {}
        page = self._page_num(pg)
        if extend.get("sub") == "chinese_categorylist/list":
            return self._category_folder(page)
        if "@" in str(tid):
            return self._folder_detail(tid, page)
        url = self._build_cat_url(tid, page, extend)
        parse_tid = tid
        if parse_tid.endswith("_random"):
            parse_tid = parse_tid + "/all"
        elif "/" not in parse_tid:
            parse_tid = parse_tid + "_random/all"
        if extend and extend.get("sub"):
            sub = extend["sub"]
            if _is_novel(sub):
                parse_tid = "novel_random/all"
            elif _is_image(sub):
                if "_" in sub:
                    parse_tid = sub.split("_")[0] + "_random/all"
                else:
                    parse_tid = "cg_random/all"
        text = self._fetch(url)
        items = self._parse_posts(text, parse_tid)
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        return {
            "list": items,
            "page": page,
            "pagecount": page + 1,
            "limit": len(items),
            "total": 0,
        }

    def _category_folder(self, pg):
        html = self._fetch(self.host + "/zh/chinese_categorylist/list/index.html")
        lst = []
        for m in re.finditer(
            r"<a[^>]+href=[\"']([^\"']*chinese_category/(\d+)/([^\"'/]+)/[^\"']*)[\"'][^>]*>([^<]+)</a>",
            html,
            re.I,
        ):
            category_url = m.group(1).strip()
            category_name = m.group(4).strip()
            if category_url.startswith(self.host):
                category_url = category_url[len(self.host):]
            lst.append(
                {
                    "vod_id": category_url + "@",
                    "vod_name": category_name,
                    "vod_pic": self.host.rstrip("/") + "/images/1v.jpg",
                    "vod_tag": "folder",
                    "vod_remarks": BRAND + " | 分类",
                    "style": {
                        "type": "rect",
                        "ratio": 2.5,
                    },
                }
            )
        limit = len(lst) if lst else 20
        return {
            "list": lst,
            "page": 1,
            "pagecount": 1,
            "limit": limit,
            "total": len(lst),
        }

    def _folder_detail(self, tid, pg):
        tid = str(tid).replace("@", "")
        url = self.host.rstrip("/") + tid
        if re.search(r"/\d+\.html$", url):
            url = re.sub(r"/\d+\.html$", "/" + str(pg) + ".html", url)
        else:
            base = url.rstrip("/")
            if pg <= 1:
                url = base + "/index.html"
            else:
                url = base + "/index_%s.html" % pg
        url = quote(url, safe="/:")
        html = self._fetch(url)
        lst = self._parse_posts(html, "chinese_category")
        if not lst:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }
        return {
            "list": lst,
            "page": pg,
            "pagecount": pg + 1,
            "limit": len(lst),
            "total": 0,
        }

    def _detail(self, video_id):
        vid = str(video_id or "")
        parts = vid.split("#", 2)
        if len(parts) != 3 or not parts[0] or not parts[1] or not parts[2]:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        ctype, num, slug = parts[0], parts[1], parts[2]
        if _is_novel(ctype):
            return self._novel_detail(vid, ctype, num, slug)
        if _is_image(ctype):
            return self._image_detail(vid, ctype, num, slug)
        return self._video_detail(vid, ctype, num, slug)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as exc:
            return {
                "list": [],
                "msg": str(exc) or "详情读取失败",
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片",
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def _video_detail(self, vid, ctype, num, slug):
        url = "%s/zh/%s_content/%s/%s.html" % (self.host, ctype, num, slug)
        text = self._fetch(url)
        if not text:
            return {
                "list": [],
                "msg": "详情读取失败",
            }
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if not title:
            m = re.search(r"<title>([^<]+)</title>", text)
            if m:
                title = m.group(1).strip()
        cover = ""
        m = re.search(r'"thumbnailUrl"\s*:\s*"([^"]+)"', text)
        if m:
            cover = m.group(1)
        if not cover:
            m = re.search(
                r"<meta[^>]*property=\"og:image\"[^>]*content=\"([^\"]+)\"",
                text,
            )
            if m:
                cover = m.group(1)
        if not cover:
            m = re.search(
                r"<div class='post'>.*?<img[^>]*src='([^']+)'",
                text,
                re.S,
            )
            if m:
                cover = m.group(1)
        if not cover:
            cover = FALLBACK_PIC
        m = re.search(r"hadeedg252=(\d+)", text)
        if not m:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        hadeedg252 = int(m.group(1))
        m = re.search(r"hcdeedg252=(\d+)", text)
        if not m:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        hcdeedg252 = int(m.group(1))
        m = re.search(r"var argdeqweqweqwe = '([^']+)'", text)
        if not m:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        aes_key = m.group(1)
        m = re.search(r"var hdddedg252 = '([^']+)'", text)
        if not m:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        aes_iv = m.group(1)
        mm = re.search(r"mvarr\['10_1'\]=(\[.*?\]);", text, re.S)
        if not mm:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        mvarr_str = mm.group(1)
        items = re.findall(
            r"\['([^']*)','([^']*)','([^']*)','([^']*)','([^']*)','([^']*)'\]",
            mvarr_str,
        )
        if not items:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        urls = []
        for iframe_id, enc, html, prefix, empty, label in items:
            if not enc or not prefix:
                continue
            pid = self._decrypt_id(enc, hadeedg252, hcdeedg252, aes_key, aes_iv)
            if not pid:
                continue
            for res, label_name in [
                ("1080", "1080P"),
                ("720", "720P"),
                ("480", "480P"),
            ]:
                urls.append(
                    "%s$%s|%s|%s|%s" % (label_name, num, slug, pid, res)
                )
        if not urls:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        related = self._related(text, vid)
        urls.extend(self._related_episodes(related))
        type_name = _TYPE_NAMES.get(ctype, ctype)
        content = self._content(
            self._ld_description(text),
            title,
            ctype,
            num,
            related,
        )
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "type_name": type_name,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": content,
            "vod_remarks": BRAND + " | 高清",
            "vod_play_from": BRAND_PLAY_FROM,
            "vod_play_url": "#".join(urls),
            "style": {
                "type": "rect",
                "ratio": _ratio_for(ctype),
            },
        }
        return {"list": [vod]}

    def _novel_detail(self, vid, ctype, num, slug):
        url = "%s/zh/%s_content/%s/%s.html" % (self.host, ctype, num, slug)
        text = self._fetch(url)
        if not text:
            return {
                "list": [],
                "msg": "详情读取失败",
            }
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        content = ""
        m = re.search(
            r"id=['\"]novel_content_txtsize['\"][^>]*>(.*?)</div>",
            text,
            re.S,
        )
        if m:
            raw = m.group(1)
            content = re.sub(r"<[^>]+>", "", raw)
            content = re.sub(r"&nbsp;", " ", content)
            content = re.sub(r"\s+", " ", content).strip()
        if not content:
            m = re.search(
                r"<span class='content_18h_wpcg'>([\s\S]*?)</span>\s*<div class='contents'",
                text,
            )
            if m:
                raw = m.group(1)
                content = re.sub(r"<[^>]+>", "", raw)
                content = re.sub(r"&nbsp;", " ", content)
                content = re.sub(r"\s+", " ", content).strip()
        if len(content) > 3000:
            content = content[:3000] + "..."
        safe_title = title.replace("$", "＄").replace("#", "＃")
        safe_content = content.replace("$", "＄").replace("#", "＃")
        novel_json = json.dumps(
            {
                "title": safe_title,
                "content": safe_content,
            },
            ensure_ascii=False,
        )
        play_url = "阅读$novel://%s" % novel_json
        related = self._related(text, vid)
        episodes = [play_url]
        episodes.extend(self._related_episodes(related))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": FALLBACK_PIC,
            "vod_bg": FALLBACK_PIC,
            "vod_background": FALLBACK_PIC,
            "vod_banner": FALLBACK_PIC,
            "type_name": _TYPE_NAMES.get(ctype, ctype),
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": self._content("", title, ctype, num, related),
            "vod_remarks": BRAND,
            "vod_play_from": BRAND_PLAY_FROM,
            "vod_play_url": "#".join(episodes),
            "vod_tag": "text",
            "vod_player": "书",
            "style": {
                "type": "rect",
                "ratio": 2.5,
            },
        }
        return {"list": [vod]}

    def _image_detail(self, vid, ctype, num, slug):
        url = "%s/zh/%s_content/%s/%s.html" % (self.host, ctype, num, slug)
        text = self._fetch(url)
        if not text:
            return {
                "list": [],
                "msg": "详情读取失败",
            }
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        cover = ""
        m = re.search(r'"thumbnailUrl"\s*:\s*"([^"]+)"', text)
        if m:
            cover = m.group(1)
        all_imgs = re.findall(
            r"src=['\"]([^'\"]*eemmhh0[12]\.com/[^'\"]+\.(?:jpg|png|webp))['\"]",
            text,
            re.I,
        )
        big_imgs = []
        seen = set()
        for img in all_imgs:
            if img in seen:
                continue
            seen.add(img)
            big_imgs.append(img)
        if not big_imgs:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        if not cover:
            cover = big_imgs[0]
        pics = "&&".join(big_imgs)
        play_url = "查看$pics://%s" % pics
        related = self._related(text, vid)
        episodes = [play_url]
        episodes.extend(self._related_episodes(related))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "type_name": _TYPE_NAMES.get(ctype, ctype),
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": self._content(
                self._ld_description(text),
                title,
                ctype,
                num,
                related,
            ),
            "vod_remarks": BRAND + " | %dP" % len(big_imgs),
            "vod_play_from": BRAND_PLAY_FROM,
            "vod_play_url": "#".join(episodes),
            "vod_tag": "image",
            "vod_player": "画",
            "style": {
                "type": "rect",
                "ratio": _ratio_for(ctype),
            },
        }
        return {"list": [vod]}

    def _decrypt_id(self, enc, xor_key, base, aes_key, aes_iv):
        try:
            sep = chr(base + 97)
            parts = enc.split(sep)
            s1 = "".join(chr(int(p, base) ^ xor_key) for p in parts if p)
            data = base64.b64decode(s1)
            plain = _aes_cbc_decrypt(data, aes_key.encode(), aes_iv.encode())
            return plain.decode("utf-8")
        except Exception:
            return ""

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        try:
            return self._categoryContent_inner("search_" + key, page, False, {})
        except Exception:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
            }

    def playerContent(self, flag, id, vipFlags=None):
        try:
            return self._playerContent_inner(flag, id, vipFlags, 0)
        except Exception:
            return {
                "parse": 0,
                "msg": "播放解析失败",
                "header": {},
                "position": "0",
            }

    def _playerContent_inner(self, flag, id, vipFlags, depth):
        pid = str(id or "")
        if "@@@" in pid:
            if depth >= 2:
                return {
                    "parse": 0,
                    "msg": "播放解析失败",
                    "header": {},
                    "position": "0",
                }
            related_vid = unquote(pid.split("@@@", 1)[0])
            response = self._detail(related_vid)
            if not response.get("list"):
                return {
                    "parse": 0,
                    "msg": response.get("msg") or "未找到该影片",
                    "header": {},
                    "position": "0",
                }
            play_url = response["list"][0].get("vod_play_url") or ""
            first = play_url.split("#", 1)[0]
            if "$" not in first:
                return {
                    "parse": 0,
                    "msg": "播放解析失败",
                    "header": {},
                    "position": "0",
                }
            next_id = first.split("$", 1)[1]
            return self._playerContent_inner(flag, next_id, vipFlags, depth + 1)
        if pid.startswith("novel://"):
            return {
                "parse": 0,
                "url": pid,
                "header": {},
                "vod_player": "书",
            }
        if pid.startswith("pics://"):
            return {
                "parse": 0,
                "playUrl": "",
                "url": pid,
                "header": self.headers,
            }
        parts = pid.split("|", 3)
        if len(parts) != 4:
            return {
                "parse": 0,
                "msg": "无效的播放标识",
                "header": {},
                "position": "0",
            }
        num, slug, play_id, res = parts[0], parts[1], parts[2], parts[3]
        url = "%s/js/player/play.php?numresolution=%s&lo=on&id=%s" % (
            self.host,
            res,
            play_id,
        )
        text = self._fetch(url)
        m3u8 = ""
        if text:
            mm = re.search(r"videoSources\s*=\s*(\[.*?\]);", text, re.S)
            if mm:
                arr = mm.group(1)
                sources = re.findall(
                    r"src:\s*'([^']+)'[^}]*?size:\s*(\d+)",
                    arr,
                    re.S,
                )
                if sources:
                    target = int(res) if str(res).isdigit() else 0
                    for u, s in sources:
                        if int(s) == target:
                            m3u8 = u
                            break
                    if not m3u8:
                        m3u8 = sources[0][0]
            if not m3u8:
                mm = re.search(r"https?://[^\s\"<>']+?\.m3u8", text)
                if mm:
                    m3u8 = mm.group(0)
        if not m3u8:
            return {
                "parse": 0,
                "msg": "播放解析失败：未找到播放地址",
                "header": {},
                "position": "0",
            }
        result = {
            "parse": 0,
            "url": m3u8,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
            },
            "position": "0",
        }
        if ".m3u8" not in m3u8.lower() and ".mp4" not in m3u8.lower():
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {},
        ]

