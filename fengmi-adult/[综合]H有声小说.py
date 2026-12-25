# H有声小说 FongMi 爬虫 v1.0.0（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import html as html_lib
import json
import re
import time
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://89.hysxs.help")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_PAGE_SIZE = 20
_AES_KEY = b"Hz64QG3atyY7lx0e"
_AES_IV = b"mxuGOKmLNl2fHOl3"

_TYPES = (
    ("1", "音声剧场"),
    ("2", "同人有声")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


_AES_SBOX = (
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
)
_AES_INV_SBOX = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_v] = _i
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36)


def _aes_xtime(a):
    return (((a << 1) ^ 0x1b) & 0xff) if (a & 0x80) else ((a << 1) & 0xff)


def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a = _aes_xtime(a)
        b >>= 1
    return p


_AES_M09 = tuple(_aes_gmul(i, 0x09) for i in range(256))
_AES_M0B = tuple(_aes_gmul(i, 0x0b) for i in range(256))
_AES_M0D = tuple(_aes_gmul(i, 0x0d) for i in range(256))
_AES_M0E = tuple(_aes_gmul(i, 0x0e) for i in range(256))


def _aes_expand_key(key):
    ek = list(key)
    for i in range(10):
        t = ek[-4:]
        t = t[1:] + t[:1]
        t = [_AES_SBOX[b] for b in t]
        t[0] ^= _AES_RCON[i]
        for _j in range(4):
            t = [t[k] ^ ek[-16+k] for k in range(4)]
            ek += t
    return [ek[i:i+16] for i in range(0, 176, 16)]


def _aes_decrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[10])]
    for r in range(9, 0, -1):
        s = [s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3]]
        s = [_AES_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c*4], s[c*4+1], s[c*4+2], s[c*4+3]
            o[c*4]   = _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3]
            o[c*4+1] = _AES_M09[a0] ^ _AES_M0E[a1] ^ _AES_M0B[a2] ^ _AES_M0D[a3]
            o[c*4+2] = _AES_M0D[a0] ^ _AES_M09[a1] ^ _AES_M0E[a2] ^ _AES_M0B[a3]
            o[c*4+3] = _AES_M0B[a0] ^ _AES_M0D[a1] ^ _AES_M09[a2] ^ _AES_M0E[a3]
        s = o
    s = [s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3]]
    s = [_AES_INV_SBOX[b] for b in s]
    return bytes(a ^ b for a, b in zip(s, rk[0]))


class FastAesCbc(object):
    def __init__(self, key, iv):
        self.rk = _aes_expand_key(key)
        self.iv = bytes(iv)

    def decrypt(self, data):
        out = bytearray()
        prev = self.iv
        for i in range(0, len(data) - 15, 16):
            blk = _aes_decrypt_block(data[i:i+16], self.rk)
            out += bytes(a ^ b for a, b in zip(blk, prev))
            prev = data[i:i+16]
        if not out:
            return b""
        pad = out[-1]
        if 1 <= pad <= 16 and bytes(out[-pad:]) == bytes([pad]) * pad:
            del out[-pad:]
        return bytes(out)

    def decrypt_nopad(self, data):
        out = bytearray()
        prev = self.iv
        aligned = len(data) - (len(data) % 16)
        for i in range(0, aligned, 16):
            blk = _aes_decrypt_block(data[i:i+16], self.rk)
            out += bytes(a ^ b for a, b in zip(blk, prev))
            prev = data[i:i+16]
        out += data[aligned:]
        return bytes(out)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._aes = FastAesCbc(_AES_KEY, _AES_IV)

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._aes = FastAesCbc(_AES_KEY, _AES_IV)
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
            if host:
                host = host.rstrip("/")
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
        if isinstance(extend, str):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(".mp3") or path.endswith(".m4a") or path.endswith(".m3u8")

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<script[\s\S]*?</script>", " ", t, flags=re.I)
        t = re.sub(r"<style[\s\S]*?</style>", " ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _absolute(self, url):
        u = str(url or "").strip()
        if not u:
            return ""
        if u.startswith("http://") or u.startswith("https://"):
            return u
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.siteUrl + u
        return self.siteUrl + "/" + u

    def _fetch_once(self, url, options):
        return self.net.req(url, options)

    def _fetch(self, url, referer=None, follow=True):
        deadline = time.monotonic() + 11.0
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Accept": "*/*",
            ("C"+"onnection"): ('k'+'eep-alive'),
            ('Ac'+'cept-Encoding'): ("gzi"+"p, deflate"),
            "Origin": self.siteUrl
        }
        if referer:
            headers["Referer"] = referer
        options = {
            "method": "GET",
            "headers": headers,
            "timeout": _TIMEOUT_MS,
            "redirect": 0,
            "buffer": 3
        }
        resp = self._fetch_once(url, options)
        code = resp.get("code", 0)
        if (resp.get("error") or code in (403, 429, 451)) and time.monotonic() < deadline:
            resp = self._fetch_once(url, options)
            code = resp.get("code", 0)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        hops = 0
        while follow and code in (301, 302, 303, 307, 308) and hops < 3 and time.monotonic() < deadline:
            resp_headers = resp.get("headers") or {}
            location = resp_headers.get("location") or resp_headers.get("Location") or ""
            if isinstance(location, list):
                location = location[0] if location else ""
            if not location:
                break
            url = urllib.parse.urljoin(url, str(location))
            resp = self._fetch_once(url, options)
            if resp.get("error"):
                raise RuntimeError(str(resp.get("error")))
            code = resp.get("code", 0)
            hops += 1
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        return code, raw.decode("utf-8", "replace"), url

    def _maybe_gunzip(self, raw):
        if len(raw) >= 2 and raw[0] == 0x1F and raw[1] == 0x8B:
            try:
                import gzip as gzip_lib
                return gzip_lib.decompress(raw)
            except Exception:
                return raw
        return raw

    def _fetch_html(self, url, referer=None, follow=True):
        code, content, final_url = self._fetch(
            url,
            referer=referer or (self.siteUrl + ("/t"+"ing/index.php")),
            follow=follow
        )
        if isinstance(content, bytes):
            text = content.decode("utf-8", "replace")
        else:
            text = content if isinstance(content, str) else ""
        return code, text, final_url

    def _page(self, cards, pg, full_size, raw_count=None, total_pages=None):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {"list": [], "page": pg, ("pagecoun"+"t"): 1, "limit": full_size, "total": 0}
        if total_pages and total_pages >= 1:
            pagecount = total_pages
        else:
            judged = raw_count if raw_count is not None else len(cards)
            pagecount = pg + 1 if judged >= full_size else pg
        return {
            "list": cards,
            "page": pg,
            ('pag'+'ecount'): pagecount,
            "limit": full_size,
            "total": len(cards)
        }

    def _total_pages(self, html_text):
        text = html_text or ""
        start = text.find(("fenyeyem"+"a"))
        seg = text[start:] if start >= 0 else text
        best = 0
        for m in re.finditer(r"/page/(\d+)\.html", seg):
            n = self._to_int(m.group(1), 0)
            if n > best:
                best = n
        return best
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def _parse_cards(self, html_text):
        cards = []
        seen = {}
        raw_count = 0
        segments = str(html_text or "").split(('row no-g'+'utters'))
        for seg in segments[1:]:
            id_m = re.search(r"/book/detail/id/(\d+)\.html", seg)
            if not id_m:
                continue
            raw_count += 1
            book_id = id_m.group(1)
            if book_id in seen:
                continue
            title_m = re.search(r'<span class="text-primary[^>]*>([\s\S]*?)</span>', seg)
            title = self._clean(title_m.group(1)) if title_m else ""
            if not title:
                continue
            seen[book_id] = True
            author_m = re.search(r'<small class="text-jade[^>]*>\s*([^<]*?)\s*</small>', seg)
            author = self._clean(author_m.group(1)) if author_m else ""
            dur_m = re.search(r"text-muted font-smaller d-none d-md-block\">\s*([0-9:]+)", seg)
            duration = dur_m.group(1).strip() if dur_m else ""
            meta = author
            if duration:
                meta = (meta + " · " + duration) if meta else duration
            cards.append({
                "vod_id": book_id,
                "vod_name": title,
                "vod_pic": self._absolute(('/style/'+'bofang.png')),
                ('vod_rema'+'rks'): format_remarks(_BRAND, meta if meta else "有声小说"),
                "style": {"type": "rect", "ratio": 1.0}
            })
        return cards, raw_count

    def _list_page(self, url, pg):
        code, text, final_url = self._fetch_html(url)
        if code < 200 or code >= 300:
            raise RuntimeError("列表页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_cards(text)
        if not cards:
            if pg > 1:
                return self._page([], pg, _PAGE_SIZE)
            raise RuntimeError("列表页解析为空")
        return self._page(cards, pg, _PAGE_SIZE, raw_count, self._total_pages(text))

    def _brand_content(self, title, vid, rec_names):
        divider = "".join("━" for _ in range(28))
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            divider
        ]
        lines.append("标题：" + title.replace("━", ""))
        lines.append("分类：有声小说")
        lines.append("片源：H有声小说")
        lines.append("编号：" + str(vid))
        if rec_names:
            joined = "、".join(rec_names[:6])
            lines.append("相关推荐：" + joined.replace("━", ""))
        content = "\n".join(lines)
        content = content.replace("导演", "执导")
        if "导演" in content:
            raise RuntimeError("简介净化失败")
        return content

    def _parse_tracks(self, html_text):
        tracks = []
        pattern = re.compile(r'\{\s*title:\s*"([^"]+)",\s*url:\s*"([^"]+)"')
        for m in pattern.finditer(html_text or ""):
            tracks.append({
                "title": self._clean(m.group(1)),
                "cipher": m.group(2)
            })
        return tracks

    def _parse_related(self, html_text, self_id):
        related = []
        start = (html_text or "").find(('car'+'d shadow-sm mb-2'))
        seg = html_text[start:] if start >= 0 else (html_text or "")
        seen = {str(self_id): True}
        pattern = re.compile(
            r'<a href="/ting/index\.php/book/detail/id/(\d+)\.html"[^>]*>([\s\S]*?)</a>'
        )
        for m in pattern.finditer(seg):
            book_id = m.group(1)
            if book_id in seen:
                continue
            title = self._clean(m.group(2))
            if not title:
                continue
            seen[book_id] = True
            related.append({
                "vid": book_id,
                "title": title
            })
            if len(related) >= 12:
                break
        return related

    def _detail(self, raw_id):
        m = re.search(r"\d+", str(raw_id or ""))
        if not m:
            return {"list": [], "msg": "无效的内容 ID"}
        book_id = m.group(0)
        page_url = ("%s/ti"+"ng/index.php/book/detail/id/%s.html") % (self.siteUrl, book_id)
        code, text, final_url = self._fetch_html(page_url)
        if code in (404, 410):
            return {"list": [], "msg": "该内容不存在或已下线"}
        if code < 200 or code >= 300:
            raise RuntimeError("详情页请求失败: HTTP %s" % code)
        title_m = re.search(r'class="main-title">([^<]+)<', text)
        title = self._clean(title_m.group(1)) if title_m else ""
        tracks = self._parse_tracks(text)
        if not title or not tracks:
            return {"list": [], "msg": "该内容不存在或已下线"}
        related = self._parse_related(text, book_id)
        rec_names = []
        for item in related:
            rec_names.append(item["title"])
        content = self._brand_content(title, book_id, rec_names)
        episodes = []
        for idx, track in enumerate(tracks):
            name = self._clean_ep_name(track["title"]) or ("第%d集" % (idx + 1))
            episodes.append(name + "$" + track["cipher"])
        related_eps = []
        for item in related:
            name = self._clean_ep_name(item["title"]) or item["vid"]
            related_eps.append(name + "$book:" + item["vid"])
        play_from = _LINE_MAIN
        play_url = "#".join(episodes)
        if related_eps:
            play_from = _LINE_MAIN + "$$$相关推荐"
            play_url = play_url + "$$$" + "#".join(related_eps)
        poster = self._absolute(('/sty'+'le/bofang.png'))
        vod = {
            "vod_id": book_id,
            "vod_name": title,
            ('type_na'+'me'): "有声小说",
            "vod_pic": poster,
            "vod_bg": poster,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            ("vod_b"+"ackground"): poster,
            ('vod_ba'+'nner'): poster,
            ("vod_rema"+"rks"): format_remarks(_BRAND, "共%d集" % len(tracks)),
            ("v"+"od_actor"): self.brandActor,
            ('v'+'od_director'): self.brandDirector,
            ('vo'+'d_content'): content,
            ("vod"+"_play_from"): play_from,
            ("vo"+"d_play_url"): play_url,
            "style": {"type": "rect", "ratio": 1.0}
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        msgs = []
        for video_id in ids:
            response = self._detail(video_id)
            if response.get("list"):
                merged.extend(response["list"])
            elif response.get("msg"):
                msgs.append(str(response["msg"]))
        if not merged:
            return {"list": [], "msg": msgs[0] if msgs else "详情解析失败"}
        result = {"list": merged}
        if msgs:
            result["msg"] = "；".join(msgs)
        return result

    def _native_decrypt(self, raw):
        crypto = getattr(self, "_crypto", None)
        if crypto is None:
            try:
                from java import jclass
                crypto = jclass(("com.gith"+"ub.catvod.utils.Crypto"))
            except Exception:
                crypto = False
            self._crypto = crypto
        if not crypto:
            raise RuntimeError(('nat'+'ive crypto unavailable'))
        data_b64 = base64.b64encode(raw).decode("ascii")
        res = crypto.aes(
            "AES/CBC",
            False,
            data_b64,
            True,
            _AES_KEY.decode("ascii"),
            _AES_IV.decode("ascii"),
            True
        )
        if not isinstance(res, str) or res.startswith("String:"):
            raise ValueError(("native c"+"rypto bad return"))
        return base64.b64decode(res)

    def _decrypt_audio(self, cipher):
        try:
            raw = base64.b64decode(str(cipher or ""))
        except Exception:
            return ""
        if not raw or len(raw) % 16 != 0:
            return ""
        try:
            plain = self._native_decrypt(raw)
        except Exception:
            plain = self._aes.decrypt(raw)
        try:
            url = plain.decode("utf-8")
        except Exception:
            return ""
        if url.startswith("http://") or url.startswith("https://"):
            return url
        return ""

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        cipher = raw_id
        if raw_id.startswith("book:"):
            book_id = raw_id[len("book:"):]
            page_url = ('%s/ting/'+'index.php/book/detail/id/%s.html') % (self.siteUrl, book_id)
            try:
                code, text, final_url = self._fetch_html(page_url)
            except Exception as err:
                return {"parse": 0, "msg": "相关推荐取链失败: " + str(err)}
            if code < 200 or code >= 300:
                return {"parse": 0, "msg": "相关推荐取链失败: HTTP %s" % code}
            tracks = self._parse_tracks(text)
            if not tracks:
                return {"parse": 0, "msg": "相关推荐无可播集数"}
            cipher = tracks[0]["cipher"]
        url = self._decrypt_audio(cipher)
        if not url:
            return {"parse": 0, "msg": "音频地址解密失败，站方可能已改版"}
        headers = {
            ('User-Ag'+'ent'): self._ua,
            "Referer": self.siteUrl + ('/ting/in'+'dex.php'),
            "Origin": self.siteUrl
        }
        return {"parse": 0, "url": url, "header": headers}

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({"type_id": type_id, ('typ'+'e_name'): type_name})
        return {"class": classes}

    def homeVideoContent(self):
        url = self.siteUrl + ("/ting"+"/index.php")
        code, text, final_url = self._fetch_html(url)
        if code < 200 or code >= 300:
            raise RuntimeError("首页请求失败: HTTP %s" % code)
        cards = []
        seen = {}
        pattern = re.compile(
            r'<a class="[^"]*tcb[^"]*" href="/ting/index\.php/book/detail/id/(\d+)\.html">([^<]+)</a>'
        )
        for m in pattern.finditer(text):
            book_id = m.group(1)
            if book_id in seen:
                continue
            title = self._clean(m.group(2))
            if not title:
                continue
            seen[book_id] = True
            cards.append({
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                "vod_id": book_id,
                "vod_name": title,
                "vod_pic": self._absolute(('/sty'+'le/bofang.png')),
                ('vod_rem'+'arks'): format_remarks(_BRAND, "有声小说"),
                "style": {"type": "rect", "ratio": 1.0}
            })
        if not cards:
            raise RuntimeError("首页解析失败: 未取得卡片")
        return {"list": cards[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        type_id = str(tid or "1")
        known = [item[0] for item in _TYPES]
        if type_id not in known:
            raise RuntimeError("未知分类: " + type_id)
        url = ("%s/ti"+"ng/index.php/book/type/id/%s/page/%d.html") % (
            self.siteUrl,
            type_id,
            pg
        )
        return self._list_page(url, pg)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        kw_raw = str(key or "").strip()
        if not kw_raw:
            return self._page([], pg, _PAGE_SIZE)
        kw = urllib.parse.quote(kw_raw, safe="")
        url = ('%s/tin'+'g/index.php/book/search/wd/%s/page/%d.html') % (
            self.siteUrl,
            kw,
            pg
        )
        code, text, final_url = self._fetch_html(url)
        if code < 200 or code >= 300:
            raise RuntimeError("搜索页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_cards(text)
        if not cards:
            shell = ("时长" in text) and ("操作" in text)
            if (raw_count == 0 and shell and kw_raw in text) or pg > 1:
                result = self._page([], pg, _PAGE_SIZE)
                result["msg"] = "未找到相关内容"
                return result
            raise RuntimeError("搜索页解析为空")
        return self._page(cards, pg, _PAGE_SIZE, raw_count, self._total_pages(text))

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
