# porn吃瓜网 FongMi 爬虫 v1.0.0（Kavi，2026-12-24）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import json
import re
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 24
IMG_KEY = ("f5d96"+"5df75336270")
IMG_IV = ('97b603'+'94abc2fbe1')
CATEGORIES = [
    (
        "videos",
        "短视频"
    ),
    (
        ("feed/rec"+"ommend"),
        "推荐吃瓜"
    ),
    (
        ("f"+"eed/today"),
        "今日吃瓜"
    ),
    (
        ('v'+'ideos/category/hot'),
        "热门爆料"
    ),
    (
        ('vi'+'deos/category/xsxy'),
        "学生校园"
    ),
    (
        ("vid"+"eos/category/whhl"),
        "网红黑料"
    ),
    (
        ("vi"+"deos/category/snsf"),
        "熟女少妇"
    ),
    (
        ("videos/c"+"ategory/cgbd"),
        "吃瓜榜单"
    ),
    (
        ('vid'+'eos/category/shrd'),
        "社会热点"
    ),
    (
        ("videos/c"+"ategory/ylbg"),
        "娱乐八卦"
    ),
    (
        ('videos/c'+'ategory/wybl'),
        "网友爆料"
    ),
    (
        ('videos/'+'category/entertainment'),
        "热门短片"
    ),
    (
        ('videos/c'+'ategory/cgtq'),
        "出轨偷情"
    ),
    (
        ('vid'+'eos/category/zplc'),
        "自拍流出"
    ),
    (
        ("video"+"s/category/door"),
        "门事件"
    ),
    (
        ('vide'+'os/category/jiudian'),
        "酒店"
    ),
    (
        ('videos/'+'category/chezhen'),
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        "车震"
    ),
    (
        ("video"+"s/category/ai"),
        "AI成人"
    ),
    (
        ('videos'+'/category/aidj'),
        "AI短剧"
    ),
    (
        ("videos/c"+"ategory/AImj"),
        "AI漫剧"
    ),
    (
        ("v"+"ideos/long"),
        "长视频"
    ),
    (
        ('v'+'ideos/category/ntxl'),
        "女同系列"
    ),
    (
        ('vi'+'deos/category/omxl'),
        "欧美系列"
    ),
    (
        ("vid"+"eos/category/jqyy"),
        "剧情演绎"
    ),
    (
        ("vi"+"deos/category/yzcm"),
        "亚洲传媒"
    )
]

_AES_SBOX = (
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5,
    0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0,
    0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc,
    0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a,
    0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0,
    0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b,
    0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85,
    0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5,
    0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17,
    0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88,
    0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c,
    0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9,
    0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6,
    0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e,
    0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94,
    0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68,
    0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16
)
_AES_INV_SBOX = [0] * 256
for _i in range(256):
    _AES_INV_SBOX[_AES_SBOX[_i]] = _i
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (
    0x01,
    0x02,
    0x04,
    0x08,
    0x10,
    0x20,
    0x40,
    0x80,
    0x1b,
    0x36
)


def _aes_xtime(a):
    if a & 0x80:
        return ((a << 1) ^ 0x1b) & 0xff
    return (a << 1) & 0xff


def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p = p ^ a
        a = _aes_xtime(a)
        b = b >> 1
    return p


_AES_M09 = tuple(
    _aes_gmul(i, 0x09)
    for i in range(256)
)
_AES_M0B = tuple(
    _aes_gmul(i, 0x0b)
    for i in range(256)
)
_AES_M0D = tuple(
    _aes_gmul(i, 0x0d)
    for i in range(256)
)
_AES_M0E = tuple(
    _aes_gmul(i, 0x0e)
    for i in range(256)
)


def _aes_expand_key(key):
    ek = list(key)
    for i in range(10):
        t = ek[-4:]
        t = t[1:] + t[:1]
        t = [
            _AES_SBOX[b]
            for b in t
        ]
        t[0] = t[0] ^ _AES_RCON[i]
        for _j in range(4):
            t = [
                t[k] ^ ek[-16 + k]
                for k in range(4)
            ]
            ek = ek + t
    rounds = []
    for i in range(0, 176, 16):
        rounds.append(ek[i:i + 16])
    return rounds


def _aes_decrypt_block(blk, rk):
    s = [
        a ^ b
        for a, b in zip(blk, rk[10])
    ]
    for r in range(9, 0, -1):
        s = [
            s[0],
            s[13],
            s[10],
            s[7],
            s[4],
            s[1],
            s[14],
            s[11],
            s[8],
            s[5],
            s[2],
            s[15],
            s[12],
            s[9],
            s[6],
            s[3]
        ]
        s = [
            _AES_INV_SBOX[b]
            for b in s
        ]
        s = [
            a ^ b
            for a, b in zip(s, rk[r])
        ]
        o = [0] * 16
        for c in range(4):
            a0 = s[c * 4]
            a1 = s[c * 4 + 1]
            a2 = s[c * 4 + 2]
            a3 = s[c * 4 + 3]
            o[c * 4] = _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3]
            o[c * 4 + 1] = _AES_M09[a0] ^ _AES_M0E[a1] ^ _AES_M0B[a2] ^ _AES_M0D[a3]
            o[c * 4 + 2] = _AES_M0D[a0] ^ _AES_M09[a1] ^ _AES_M0E[a2] ^ _AES_M0B[a3]
            o[c * 4 + 3] = _AES_M0B[a0] ^ _AES_M0D[a1] ^ _AES_M09[a2] ^ _AES_M0E[a3]
        s = o
    s = [
        s[0],
        s[13],
        s[10],
        s[7],
        s[4],
        s[1],
        s[14],
        s[11],
        s[8],
        s[5],
        s[2],
        s[15],
        s[12],
        s[9],
        s[6],
        s[3]
    ]
    s = [
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        _AES_INV_SBOX[b]
        for b in s
    ]
    plain = bytes(
        a ^ b
        for a, b in zip(s, rk[0])
    )
    return plain


class FastAesCbc(object):
    def __init__(self, key, iv):
        self.rk = _aes_expand_key(key)
        self.iv = bytes(iv)

    def decrypt(self, data):
        out = bytearray()
        prev = self.iv
        for i in range(0, len(data) - 15, 16):
            blk = _aes_decrypt_block(data[i:i + 16], self.rk)
            chunk = bytes(
                a ^ b
                for a, b in zip(blk, prev)
            )
            out = out + chunk
            prev = data[i:i + 16]
        if not out:
            return b""
        pad = out[-1]
        if 1 <= pad <= 16:
            tail = bytes(out[-pad:])
            if tail == bytes([pad]) * pad:
                del out[-pad:]
        return bytes(out)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = "porn吃瓜网"
        self.siteUrl = ("https://"+"porncgw.com")
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._ua = ('Moz'+'illa/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        self.options = {}
        self._crypto_state = 0
        self._crypto_obj = None

    def init(self, extend=""):
        self.options = {}
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text:
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    self.options = parsed
        host = self.options.get("host")
        if host:
            host_text = str(host).strip()
            if host_text.startswith("http"):
                self.siteUrl = host_text.rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        if ".m3u8" in low:
            return True
        if ".mp4" in low:
            return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {
            "msg": "ok"
        }

    def _headers(self):
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": ('applicat'+'ion/json, text/plain, */*'),
            ('Accept-'+'Language'): ('zh-CN,zh'+';q=0.9,en;q=0.8')
        }
        return headers

    def _api(self, path, method="GET"):
        url = self.siteUrl + path
        options = {
            "method": method,
            "headers": self._headers(),
            "timeout": TIMEOUT_MS
        }
        resp = self.net.req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            raise RuntimeError(('HTT'+'P %s: %s') % (code, url))
        text = resp.get("content", "")
        if isinstance(text, bytes):
            text = text.decode("utf-8")
        data = json.loads(text)
        return data

    def _clean_text(self, value):
        text = str(value or "")
        text = re.sub(r"<[^>]+>", " ", text)
        text = text.replace("&nbsp;", " ")
        text = text.replace("&lt;", "<")
        text = text.replace("&gt;", ">")
        text = text.replace("&quot;", "\"")
        text = text.replace("&#39;", "'")
        text = text.replace("&amp;", "&")
        text = re.sub(r"\s+", " ", text)
        text = text.strip()
        return text

    def _clean_name(self, value):
        text = self._clean_text(value)
        text = text.replace("$", " ")
        text = text.replace("#", " ")
        text = text.strip()
        return text

    def _is_poster_url(self, url):
        pattern = r"^https://([^/@:?#%]+)/[^?#]*\.(jpg|jpeg|png|gif|webp)(\?[^#]*)?$"
        match = re.match(pattern, url, re.I)
        if not match:
            return False
        host = match.group(1).lower()
        if host == ("local"+"host"):
            return False
        if host.endswith(('.loc'+'alhost')):
            return False
        labels = host.split(".")
        if len(labels) < 2:
            return False
        numeric = True
        for label in labels:
            if not re.match(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", label):
                return False
            if not re.match(r"^(0x[0-9a-f]+|\d+)$", label):
                numeric = False
        if numeric:
            return False
        return True

    def _wrap_pic(self, raw_pic):
        url = str(raw_pic or "").strip()
        if not url:
            return ""
        if url.startswith("//"):
            url = "https:" + url
        if url.startswith("/"):
            url = self.siteUrl + url
        if not self._is_poster_url(url):
            return url
        params = {
            "type": "img",
            "url": url
        }
        wrapped = self.proxyUrl(params)
        return wrapped

    def _fmt_duration(self, raw):
        try:
            sec = int(raw)
        except Exception:
            return ""
        if sec <= 0:
            return ""
        hours = sec // 0xe10
        minutes = (sec % 0XE10) // 60
        seconds = sec % 60
        if hours > 0:
            return ("%d:%0"+"2d:%02d") % (hours, minutes, seconds)
        return ('%02d:%'+'02d') % (minutes, seconds)

    def _item_meta(self, item):
        try:
            ep_count = int(item.get(("episode_"+"count")) or 0)
        except Exception:
            ep_count = 0
        if ep_count > 1:
            badge = self._clean_text(item.get(("e"+"pisode_badge")) or "")
            if badge:
                return badge
            return "共%d集" % ep_count
        return self._fmt_duration(item.get("duration"))

    def _format_remarks(self, meta):
        clean_meta = str(meta or "").strip()
        clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta)
        clean_meta = clean_meta.strip()
        if clean_meta:
            return "蝴蝶影视 | " + clean_meta
        return "蝴蝶影视"

    def _map_item(self, item):
        vid = str(item.get("id") or "")
        card = {
            "vod_id": vid,
            "vod_name": self._clean_text(item.get("title") or ""),
            "vod_pic": self._wrap_pic(item.get("cover") or ""),
            ('v'+'od_remarks'): self._format_remarks(self._item_meta(item)),
            "style": {
                "type": "rect",
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                "ratio": 1.78
            }
        }
        return card

    def _list_from_source(self, source, page):
        if "?" in source:
            sep = "&"
        else:
            sep = "?"
        path = "/api/" + source + sep + "page=" + str(page) + "&size=" + str(PAGE_SIZE)
        resp = self._api(path, "GET")
        if not resp or resp.get("status") != 1 or not resp.get("data"):
            msg = ""
            if resp:
                msg = str(resp.get("msg") or "")
            if not msg:
                msg = "站方列表请求失败"
            raise RuntimeError(msg)
        data = resp.get("data")
        items = data.get("items") or []
        result_list = []
        seen = {}
        for item in items:
            vid = str(item.get("id") or "")
            if not vid:
                continue
            if vid in seen:
                continue
            seen[vid] = True
            result_list.append(self._map_item(item))
        pagination = data.get(('pa'+'gination')) or {}
        try:
            pagecount = int(pagination.get("pages") or page)
        except Exception:
            pagecount = page
        if pagecount < 1:
            pagecount = 1
        total_value = pagination.get("total")
        try:
            total = int(total_value)
        except Exception:
            total = len(result_list)
        if total < 0:
            total = len(result_list)
        result = {
            "list": result_list,
            "page": int(page),
            ("pag"+"ecount"): int(pagecount),
            "limit": int(PAGE_SIZE),
            "total": int(total)
        }
        return result

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in CATEGORIES:
            entry = {
                "type_id": type_id,
                ("ty"+"pe_name"): type_name
            }
            classes.append(entry)
        result = {
            "class": classes
        }
        return result

    def homeVideoContent(self):
        result = self._list_from_source(("feed/rec"+"ommend"), 1)
        return result

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        source = str(tid or "videos").strip()
        if not source:
            source = "videos"
        result = self._list_from_source(source, page)
        return result

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            result = {
                "list": [],
                "page": int(page),
                ('pag'+'ecount'): 1,
                "limit": int(PAGE_SIZE),
                "total": 0
            }
            return result
        quoted = urllib.parse.quote(keyword)
        source = ("search?q"+"=") + quoted + ('&type=vi'+'deo')
        result = self._list_from_source(source, page)
        return result

    def _fetch_detail(self, vid):
        path = ('/api/vi'+'deos/') + urllib.parse.quote(str(vid))
        resp = self._api(path, "GET")
        if not resp or resp.get("status") != 1 or not resp.get("data"):
            return None
        return resp.get("data")

    def _related(self, data, self_id):
        source = ('feed/rec'+'ommend')
        breadcrumb = data.get(('bre'+'adcrumb')) or []
        if breadcrumb:
            last = breadcrumb[-1]
            last_url = str(last.get("url") or "")
            trimmed = last_url.strip("/")
            segments = trimmed.split("/")
            slug = ""
            if segments:
                slug = segments[-1]
            if slug:
                source = ("video"+"s/category/") + slug
        path = "/api/" + source + ('?pag'+'e=1&size=13')
        try:
            resp = self._api(path, "GET")
        except Exception:
            return []
        if not resp or resp.get("status") != 1 or not resp.get("data"):
            return []
        items = resp.get("data").get("items") or []
        parts = []
        names = []
        seen = {}
        seen[str(self_id)] = True
        for item in items:
            vid = str(item.get("id") or "")
            if not vid:
                continue
            if vid in seen:
                continue
            seen[vid] = True
            title = self._clean_name(item.get("title") or "")
            if not title:
                title = vid
            parts.append(title + "$" + vid)
            names.append(self._clean_text(item.get("title") or ""))
            if len(parts) >= 12:
                break
        related = {
            "parts": parts,
            "names": names
        }
        return related

    def _brand_content(self, data, title, type_name, vid, related_names):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            "━" * 28
        ]
        description = self._clean_text(data.get(('descrip'+'tion')) or "")
        if description:
            lines.append(description)
            return "\n".join(lines)
        lines.append("标题：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + self.siteName)
        lines.append("编号：" + str(vid))
        shown = 0
        for name in related_names:
            if not name:
                continue
            lines.append(name)
            shown = shown + 1
            if shown >= 6:
                break
        return "\n".join(lines)

    def _detail_one(self, video_id):
        raw_id = str(video_id or "").strip()
        if not re.match(r"^\d+$", raw_id):
            return None
        data = self._fetch_detail(raw_id)
        if not data:
            return None
        title = self._clean_text(data.get("title") or "")
        breadcrumb = data.get(("bread"+"crumb")) or []
        type_names = []
        for crumb in breadcrumb:
            crumb_name = self._clean_text(crumb.get("name") or "")
            if crumb_name:
                type_names.append(crumb_name)
        type_name = " / ".join(type_names)
        author = ""
        author_data = data.get("author") or {}
        if isinstance(author_data, dict):
            author = self._clean_text(author_data.get("name") or "")
        actor = self.brandActor
        if author:
            actor = author + " / " + self.brandActor
        created = str(data.get(('create'+'d_at')) or "")
        year_match = re.match(r"^(\d{4})", created)
        vod_year = ""
        if year_match:
            vod_year = year_match.group(1)
        try:
            thumb_w = int(data.get(("thumb_wi"+"dth")) or 0)
        except Exception:
            thumb_w = 0
        try:
            thumb_h = int(data.get(("t"+"humb_height")) or 0)
        except Exception:
            thumb_h = 0
        ratio = 1.78
        if thumb_w > 0 and thumb_h > 0:
            ratio = round(thumb_w / thumb_h, 2)
        pic = self._wrap_pic(data.get("cover") or "")
        related = self._related(data, raw_id)
        related_parts = []
        related_names = []
        if isinstance(related, dict):
            related_parts = related.get("parts") or []
            related_names = related.get("names") or []
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        try:
            ep_count = int(data.get(('e'+'pisode_count')) or 0)
        except Exception:
            ep_count = 0
        main_parts = []
        if ep_count > 1:
            ep_path = ('/a'+'pi/videos/') + urllib.parse.quote(raw_id) + ("/ep"+"isodes")
            ep_resp = self._api(ep_path, "GET")
            ep_items = []
            if ep_resp and ep_resp.get("status") == 1 and ep_resp.get("data"):
                ep_items = ep_resp.get("data").get("items") or []
            for index in range(len(ep_items)):
                ep_item = ep_items[index]
                try:
                    ep_num = int(ep_item.get("ep") or (index + 1))
                except Exception:
                    ep_num = index + 1
                ep_title = self._clean_name(ep_item.get("title") or "")
                ep_name = "第%d集" % ep_num
                if ep_title and ep_title != self._clean_name(title):
                    ep_name = ep_name + " · " + ep_title
                main_parts.append(ep_name + "$" + raw_id + "@@ep" + str(ep_num))
        if not main_parts:
            main_name = self._clean_name(title)
            if not main_name:
                main_name = raw_id
            main_parts.append(main_name + "$" + raw_id)
        play_from = "蝴蝶专线"
        play_url = "#".join(main_parts)
        if related_parts:
            play_from = play_from + "$$$同类连播"
            play_url = play_url + "$$$" + "#".join(related_parts)
        content = self._brand_content(data, title, type_name, raw_id, related_names)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            ("vo"+"d_background"): pic,
            ("vod_bann"+"er"): pic,
            ('vod'+'_remarks'): self._format_remarks(self._item_meta(data)),
            ("type_nam"+"e"): type_name,
            "vod_year": vod_year,
            "vod_area": "",
            ('vod_acto'+'r'): actor,
            ('vod_dir'+'ector'): self.brandDirector,
            ('vod_cont'+'ent'): content,
            ('vod'+'_play_from'): play_from,
            ("vod_p"+"lay_url"): play_url,
            "style": {
                "type": "rect",
                "ratio": ratio
            }
        }
        return vod

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        result_list = []
        for video_id in ids:
            vod = self._detail_one(video_id)
            if vod is None:
                result = {
                    "list": [],
                    "msg": "未找到该内容"
                }
                return result
            result_list.append(vod)
        result = {
            "list": result_list
        }
        return result

    def playerContent(self, flag, id, vipFlags):
        raw_id = str(id or "").strip()
        parts = raw_id.split("@@")
        vid = parts[0] if parts else ""
        mode = ""
        if len(parts) > 1:
            mode = parts[1]
        if not re.match(r"^\d+$", vid):
            result = {
                "parse": 0,
                "url": "",
                "msg": "未知播放标识"
            }
            return result
        path = ('/api'+'/videos/') + urllib.parse.quote(vid) + ('/playba'+'ck')
        ep_match = re.match(r"^ep(\d+)$", mode)
        if ep_match:
            path = ("/api/"+"videos/") + urllib.parse.quote(vid) + ('/episo'+'des/') + ep_match.group(1) + ("/playbac"+"k")
        try:
            resp = self._api(path, "POST")
        except Exception as exc:
            result = {
                "parse": 0,
                "url": "",
                "msg": str(exc)
            }
            return result
        if not resp or resp.get("status") != 1 or not resp.get("data"):
            msg = ""
            if resp:
                msg = str(resp.get("msg") or "")
            if not msg:
                msg = "未找到播放地址"
            result = {
                "parse": 0,
                "url": "",
                "msg": msg
            }
            return result
        streams = resp.get("data").get("streams") or {}
        play_url = str(streams.get("main") or "")
        if not play_url.startswith("http"):
            result = {
                "parse": 0,
                "url": "",
                "msg": "未找到播放地址"
            }
            return result
        path_part = play_url.split("?")[0]
        if ".m3u8" not in path_part.lower():
            if "?" in play_url:
                joiner = "&"
            else:
                joiner = "?"
            play_url = play_url + joiner + ("f"+"ormat=.m3u8")
        header = {
            ('U'+'ser-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        result = {
            "parse": 0,
            "url": play_url,
            "header": header
        }
        return result

    def _detect_mime(self, raw):
        if raw.startswith(b"\xff\xd8\xff"):
            return ('im'+'age/jpeg')
        if raw.startswith(b"\x89PNG"):
            return ("ima"+"ge/png")
        if raw.startswith(b"GIF8"):
            return ("im"+"age/gif")
        if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return ("image/we"+"bp")
        return ""

    def _decrypt_image(self, raw):
        if self._crypto_state == 0:
            try:
                from java import jclass
                self._crypto_obj = jclass(('com'+'.github.catvod.utils.Crypto'))
                self._crypto_state = 1
            except Exception:
                self._crypto_obj = None
                self._crypto_state = 2
        if self._crypto_state == 1 and self._crypto_obj is not None:
            try:
                encoded = base64.b64encode(raw)
                encoded_text = encoded.decode("ascii")
                res = self._crypto_obj.aes(
                    "AES/CBC",
                    False,
                    encoded_text,
                    True,
                    IMG_KEY,
                    IMG_IV,
                    True
                )
                if isinstance(res, str) and res and not res.startswith("String:"):
                    plain = base64.b64decode(res)
                    if self._detect_mime(plain):
                        return plain
            except Exception:
                self._crypto_state = 2
                self._crypto_obj = None
        cipher = FastAesCbc(
            IMG_KEY.encode("ascii"),
            IMG_IV.encode("ascii")
        )
        plain = cipher.decrypt(raw)
        return plain

    def proxy(self, params):
        if not isinstance(params, dict):
            return [
                404,
                ("text/pla"+"in"),
                b"not found"
            ]
        url = str(params.get("url") or "")
        if not url or not self._is_poster_url(url):
            return [
                404,
                ('text/pla'+'in'),
                b"not found"
            ]
        raw = b""
        status = 0
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        current = url
        for hop in range(4):
            headers = {
                ('User-Ag'+'ent'): self._ua,
                "Referer": self.siteUrl + "/"
            }
            options = {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
                "redirect": 0
            }
            try:
                resp = self.net.req(current, options)
            except Exception:
                return [
                    502,
                    ('text/pla'+'in'),
                    b"image fetch failed"
                ]
            if resp.get("error"):
                return [
                    502,
                    ('tex'+'t/plain'),
                    b"image fetch failed"
                ]
            status = resp.get("code", 0)
            if 300 <= status < 400:
                resp_headers = resp.get("headers") or {}
                location = ""
                if isinstance(resp_headers, dict):
                    location = resp_headers.get("location") or ""
                    if not location:
                        location = resp_headers.get("Location") or ""
                if isinstance(location, list):
                    location = location[0] if location else ""
                location = str(location or "")
                if not location or not self._is_poster_url(location):
                    return [
                        502,
                        ("text/"+"plain"),
                        b"image fetch failed"
                    ]
                current = location
                continue
            raw = resp.get("content", b"")
            break
        if not 200 <= status < 300:
            return [
                status or 502,
                ('text'+'/plain'),
                b"image fetch failed"
            ]
        if isinstance(raw, str):
            raw = raw.encode("latin1", errors="ignore")
        if not raw or len(raw) > 20 * 0x400 * 0X400:
            return [
                502,
                ("text/"+"plain"),
                b"image fetch failed"
            ]
        mime = self._detect_mime(raw)
        if mime:
            return [
                200,
                mime,
                raw
            ]
        plain = self._decrypt_image(raw)
        mime = self._detect_mime(plain)
        if not plain or not mime:
            return [
                502,
                ('text/p'+'lain'),
                b"image decrypt failed"
            ]
        return [
            200,
            mime,
            plain
        ]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
