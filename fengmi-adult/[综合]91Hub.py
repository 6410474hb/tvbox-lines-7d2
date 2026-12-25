# 91Hub FongMi 爬虫 v1.0.1（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import html as html_lib
import json
import random
import re
import time
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://91hubs.com")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_265 = "🦋 H.265专线"
_IMG_KEY = b"f5d965df75336270"
_IMG_IV = b"97b60394abc2fbe1"
_LIST_KEY = b"2acf7e91e9864673"
_LIST_IV = b"1c29882d3ddfcfd6"
_FEED_MAX_EPISODES = 70
_FEED_PAGE_SIZE = 20

_MOVIE_THEMES = (
    ("jtll", "家庭乱伦", 7),
    ("llsn", "美女少女", 1),
    ("jmtt", "禁漫天堂", 9),
    ("whmx", "网黄明星", 26),
    ("snsf", "熟女少妇", 17),
    ("tpzp", "偷拍自拍", 20),
    ("qjmj", "强奸迷奸", 49),
    ("zwgc", "自慰高潮", 48),
    ("lqzk", "猎奇重口", 13),
    ("hsam", "会所按摩", 43),
    ("nsjn", "男上加男", 15),
    ("hlcg", "黑料吃瓜", 19),
    ("ryts", "人妖TS", 16),
    ("xyss", "校园师生", 47),
    ("tyjr", "童颜巨乳", 35),
    ("gccm", "国产传媒", 2),
    ("gcsj", "国产三级", 27),
    ("rhll", "日韩伦理", 39),
    ("omjq", "欧美激情", 21),
    ("mhyz", "媚黑一族", 42),
    ("thds", "探花大神", 4),
    ("flj", "福利姬", 3),
    ("zfyh", "制服诱惑", 12),
    ("wtns", "无套内射", 41),
    ("aihl", "AI换脸", 33),
    ("smdj", "SM调教", 14),
    ("whzb", "网黄主播", 25),
    ("hwds", "户外搭讪", 22),
    ("czyh", "车震野合", 24),
    ("ntll", "女同拉拉", 44),
    ("lmhq", "绿帽换妻", 50),
    ("crzy", "成人综艺", 23),
    ("bhnx", "白虎嫩穴", 51),
    ("gytq", "勾引偷情", 45),
    ("zjgj", "足交肛交", 46),
    ("drqj", "多人群交", 18),
    ("yysj", "异域三级", 40),
    ("ycjx", "原创精选", 52),
    ("zqbb", "足球宝贝", 53),
    ("aicrdj", "AI成人短剧", 54),
)

_AV_SUBS = (
    ("hotmovie", "热门AV"),
    ("new", "最新上市"),
    ("update", "最近更新"),
)

_CHIGUA_CATS = (
    ("jrcg", "今日吃瓜"),
    ("aiduanju", "AI成人短剧"),
    ("rdsj", "热点事件"),
    ("whhj", "网黄合集"),
    ("xsxy", "学生校园"),
    ("whmx", "网红明星"),
    ("mxhl", "明星黑料"),
    ("cgbd", "吃瓜榜单"),
    ("gyfl", "瓜友福利"),
    ("wyfx", "网友分享"),
    ("hwlq", "海外猎奇"),
    ("lldd", "伦理道德"),
    ("sjbt", "世间百态"),
    ("mrds", "每日大赛"),
    ("wytg", "网友投稿"),
    ("sjbzl", "世界杯专栏"),
)

_CHIGUA_SORTS = (
    ("hot", "热门"),
    ("latest", "最新"),
    ("popular", "推荐"),
)


def format_remarks(brand="蝴蝶影视", meta=""):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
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
        self._crypto = None

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._crypto = None
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
        self.options = options
        return None

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return ".m3u8" in u or u.endswith(".mp4")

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
        t = t.replace("@@@", " ")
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
        resp = self.net.req(url, options)
        return resp

    def _fetch(self, url, referer=None, method="GET", body=None, buffer=0, follow=True):
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Accept": "*/*",
            ("C"+"onnection"): ('k'+'eep-alive'),
            ('Ac'+'cept-Encoding'): ("gzi"+"p, deflate")
        }
        if referer:
            headers["Referer"] = referer
        options = {
            "method": method,
            "headers": headers,
            "timeout": _TIMEOUT_MS,
            "redirect": 0,
            "buffer": 3
        }
        if body is not None:
            options["body"] = body
            headers[("Co"+"ntent-Type")] = ("applicat"+"ion/x-www-form-urlencoded")
        resp = self._fetch_once(url, options)
        code = resp.get("code", 0)
        if resp.get("error") or code in (403, 429, 451):
            resp = self._fetch_once(url, options)
            code = resp.get("code", 0)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        hops = 0
        while follow and code in (301, 302, 303, 307, 308) and hops < 3:
            resp_headers = resp.get("headers") or {}
            location = resp_headers.get("location") or resp_headers.get("Location") or ""
            if isinstance(location, list):
                location = location[0] if location else ""
            if not location:
                break
            url = urllib.parse.urljoin(url, str(location))
            if code == 303:
                options = dict(options)
                options["method"] = "GET"
                options.pop("body", None)
            resp = self._fetch_once(url, options)
            if resp.get("error"):
                raise RuntimeError(str(resp.get("error")))
            code = resp.get("code", 0)
            hops += 1
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        if buffer == 3:
            return code, raw, url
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
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            url,
            referer=referer or (self.siteUrl + "/"),
            follow=follow
        )
        if isinstance(content, bytes):
            text = content.decode("utf-8", "replace")
        else:
            text = content if isinstance(content, str) else ""
        return code, text, final_url

    def _native_decrypt(self, raw, key, iv):
        if self._crypto is None:
            try:
                from java import jclass
                self._crypto = jclass(('com'+'.github.catvod.utils.Crypto'))
            except Exception:
                self._crypto = False
        if not self._crypto:
            raise RuntimeError(("native c"+"rypto unavailable"))
        data_b64 = base64.b64encode(raw).decode("ascii")
        res = self._crypto.aes(
            "AES/CBC",
            False,
            data_b64,
            True,
            key.decode("ascii"),
            iv.decode("ascii"),
            True
        )
        if not isinstance(res, str):
            raise ValueError(('native c'+'rypto bad return'))
        if res.startswith("String:"):
            raise ValueError(res[:120])
        return base64.b64decode(res)

    def _decrypt_pkcs7(self, raw, key, iv):
        try:
            return self._native_decrypt(raw, key, iv)
        except Exception:
            return FastAesCbc(key, iv).decrypt(raw)

    def _native_encrypt(self, raw, key, iv):
        if self._crypto is None:
            try:
                from java import jclass
                self._crypto = jclass(('com.git'+'hub.catvod.utils.Crypto'))
            except Exception:
                self._crypto = False
        if not self._crypto:
            raise RuntimeError(('native c'+'rypto unavailable'))
        data_b64 = base64.b64encode(raw).decode("ascii")
        res = self._crypto.aes(
            "AES/CBC",
            True,
            data_b64,
            True,
            key.decode("ascii"),
            iv.decode("ascii"),
            True
        )
        if not isinstance(res, str):
            raise ValueError(('nat'+'ive crypto bad return'))
        if res.startswith("String:"):
            raise ValueError(res[:120])
        return base64.b64decode(res)

    def _decrypt_image(self, raw):
        aligned = len(raw) - (len(raw) % 16)
        if aligned <= 0:
            return b""
        ct = raw[:aligned]
        tail = raw[aligned:]
        try:
            last = ct[-16:]
            x_block = bytes([0x10 ^ last[i] ^ _IMG_IV[i] for i in range(16)])
            appendix = self._native_encrypt(x_block, _IMG_KEY, _IMG_IV)[:16]
            if len(appendix) != 16:
                raise ValueError(("nativ"+"e crypto bad appendix"))
            dec = self._native_decrypt(ct + appendix, _IMG_KEY, _IMG_IV)
            if len(dec) != aligned:
                raise ValueError(('nati'+'ve crypto length mismatch'))
            plain = dec + tail
            if not self._mime_of(plain):
                raise ValueError(('native '+'crypto bad magic'))
            return plain
        except Exception:
            return FastAesCbc(_IMG_KEY, _IMG_IV).decrypt_nopad(raw)

    def _mime_of(self, raw):
        if not raw or len(raw) < 12:
            return ""
        if raw[0] == 0xFF and raw[1] == 0xD8 and raw[2] == 0xFF:
            return ("image"+"/jpeg")
        if raw[0] == 0x89 and raw[1] == 0x50 and raw[2] == 0x4E and raw[3] == 0x47:
            return ('image/'+'png')
        if raw[0:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return ("image/we"+"bp")
        if raw[0:4] == b"GIF8":
            return ("i"+"mage/gif")
        if raw[0:2] == b"BM":
            return ('i'+'mage/bmp')
        return ""

    def _poster_host_ok(self, url):
        host_m = re.match(r"^https?://([^/?#]+)", url or "", re.I)
        host = host_m.group(1).lower() if host_m else ""
        if host == ('im'+'krq.com') or host.endswith((".im"+"krq.com")):
            return True
        return host in (("91"+"hubs.com"), ("91hubw.c"+"om"))

    def _poster_ref(self, raw_url):
        u = self._absolute(raw_url)
        if not u:
            return ""
        if not self._poster_host_ok(u):
            return u
        try:
            return self.proxyUrl({"type": "img", "url": u})
        except Exception:
            return u

    def _page(self, cards, pg, full_size, raw_count=None):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {"list": [], "page": pg, ('pag'+'ecount'): 1, "limit": full_size, "total": 0}
        judged = raw_count if raw_count is not None else len(cards)
        pagecount = pg + 1 if judged >= full_size else pg
        return {
            "list": cards,
            "page": pg,
            ("pagecoun"+"t"): pagecount,
            "limit": full_size,
            "total": len(cards)
        }

    def _parse_video_cards(self, html_text, kind):
        cards = []
        seen = {}
        raw_count = 0
        pattern = re.compile(
            r'<a class="flex aspect-w-16[^>]*href="(?:https?://[^"]+)?/(video|av)/(\d+)/">([\s\S]*?)</a>',
            re.I
        )
        for m in pattern.finditer(html_text or ""):
            raw_count += 1
            link_kind = "av" if m.group(1) == "av" else "video"
            vid = m.group(2)
            block = m.group(3)
            key = link_kind + ":" + vid
            if key in seen:
                continue
            alt_m = re.search(r'alt="([^"]*)"', block)
            title = self._clean(alt_m.group(1)) if alt_m else ""
            if not title:
                continue
            img_m = re.search(r'<img[^>]+data-src="([^"]+)"', block)
            poster = img_m.group(1) if img_m else ""
            if poster and "/x.jpg" in poster:
                poster = ""
            dur_m = re.search(r'text-white">([^<]+)<', block)
            duration = self._clean(dur_m.group(1)) if dur_m else ""
            seen[key] = True
            cards.append({
                "vod_id": ("a" if link_kind == "av" else "v") + vid,
                "vod_name": title,
                "vod_pic": self._poster_ref(poster) if poster else "",
                ('vod_rema'+'rks'): format_remarks(_BRAND, duration),
                "style": {"type": "rect", "ratio": 1.78}
            })
        return cards, raw_count

    def _parse_chigua_cards(self, html_text):
        cards = []
        seen = {}
        raw_count = 0
        pattern = re.compile(
            r'<a[^>]+href="[^"]*/archives/(\d+)/"[^>]*class="checkNum"[^>]*>([\s\S]*?)</a>',
            re.I
        )
        for m in pattern.finditer(html_text or ""):
            raw_count += 1
            vid = m.group(1)
            block = m.group(2)
            if vid in seen:
                continue
            title_m = re.search(r'post-item-title[^>]*>([\s\S]*?)</', block)
            title = self._clean(title_m.group(1)) if title_m else ""
            if not title:
                alt_m = re.search(r'alt="([^"]*)"', block)
                title = self._clean(alt_m.group(1)) if alt_m else ""
            if not title:
                continue
            img_m = re.search(r'post-item-poster[^>]*data-src="([^"]+)"', block)
            if not img_m:
                img_m = re.search(r'<img[^>]+data-src="([^"]+)"', block)
            poster = img_m.group(1) if img_m else ""
            if poster and "/x.jpg" in poster:
                poster = ""
            desc = ""
            for span in re.findall(r'post-item-desc[^>]*>([\s\S]*?)</span>', block):
                cleaned = self._clean(span)
                if cleaned:
                    desc = cleaned
            seen[vid] = True
            cards.append({
                "vod_id": "g" + vid,
                "vod_name": title,
                "vod_pic": self._poster_ref(poster) if poster else "",
                ('vod_rem'+'arks'): format_remarks(_BRAND, desc[:24]),
                "style": {"type": "rect", "ratio": 2.03}
            })
        return cards, raw_count

    def _list_page(self, url, pg, kind, full_size):
        code, text, final_url = self._fetch_html(url, follow=False)
        if code in (301, 302, 303, 307, 308):
            if pg > 1:
                return self._page([], pg, full_size)
            code, text, final_url = self._fetch_html(url, follow=True)
        if code in (404, 410):
            if pg > 1:
                return self._page([], pg, full_size)
            raise RuntimeError("列表页不存在: HTTP %s" % code)
        if code < 200 or code >= 300:
            raise RuntimeError("列表页请求失败: HTTP %s" % code)
        if kind == "chigua":
            cards, raw_count = self._parse_chigua_cards(text)
        else:
            cards, raw_count = self._parse_video_cards(text, kind)
        if not cards:
            raise RuntimeError("列表页解析为空")
        return self._page(cards, pg, full_size, raw_count)

    def _videolist(self, page):
        url = self.siteUrl + ('/api.php'+'/api/video/videolist')
        code, content, final_url = self._fetch(
            url,
            referer=self.siteUrl + ('/sh'+'ort-videos/'),
            method="POST",
            body="page=%d" % page
        )
        if code < 200 or code >= 300:
            raise RuntimeError("短视频接口请求失败: HTTP %s" % code)
        try:
            payload = json.loads(content)
        except Exception:
            raise RuntimeError("短视频接口返回非 JSON")
        if not isinstance(payload, dict) or payload.get("errcode") != 0:
            raise RuntimeError("短视频接口返回错误")
        data_b64 = payload.get("data") or ""
        if not data_b64:
            raise RuntimeError("短视频接口无数据")
        plain = self._decrypt_pkcs7(base64.b64decode(data_b64), _LIST_KEY, _LIST_IV)
        try:
            decoded = json.loads(plain.decode("utf-8"))
        except Exception:
            raise RuntimeError("短视频接口解密失败")
        if not isinstance(decoded, dict) or decoded.get("status") != 1:
            raise RuntimeError("短视频接口状态异常")
        rows = []
        data = decoded.get("data")
        if isinstance(data, dict):
            rows = data.get("list") or []
        if not isinstance(rows, list):
            raise RuntimeError("短视频列表解析为空")
        if not rows and page <= 1:
            raise RuntimeError("短视频列表解析为空")
        return rows

    def _format_duration(self, value):
        text = str(value or "").strip()
        if not text:
            return ""
        if ":" in text:
            return text
        seconds = self._to_int(text, 0)
        if seconds <= 0:
            return ""
        return "%d:%02d" % (seconds // 60, seconds % 60)

    def _short_cards(self, rows):
        cards = []
        ts = int(time.time() * 1_000)
        for row in rows:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            if not isinstance(row, dict):
                continue
            vid = str(row.get("id") or "").strip()
            title = self._clean(row.get(('v'+'ideo_title')) or "")
            if not vid or not title:
                continue
            poster = str(row.get(("first_"+"img")) or row.get("play_img") or "").strip()
            duration = self._format_duration(row.get("duration"))
            cards.append({
                "vod_id": ("feed"+"@@m_%s@@%d") % (vid, ts),
                "vod_name": title,
                "vod_pic": self._poster_ref(poster) if poster else "",
                ('vo'+'d_remarks'): format_remarks(_BRAND, duration),
                "style": {"type": "rect", "ratio": 0.78}
            })
        return cards

    def _packer_encode(self, num, radix):
        digits = ('01234567'+'89abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ')
        if num == 0:
            return "0"
        out = ""
        n = num
        while n > 0:
            out = digits[n % radix] + out
            n = n // radix
        return out

    def _unescape_packed(self, text):
        t = str(text or "")
        t = t.replace("\\'", "'")
        t = t.replace("\\\\", "\\")
        return t

    def _unpack_packer(self, html_text):
        m = re.search(
            r"eval\(function\(p,a,c,k,e,[a-z]\)\{[\s\S]*?\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)",
            html_text or ""
        )
        if not m:
            return ""
        packed = self._unescape_packed(m.group(1))
        radix = self._to_int(m.group(2), 0)
        count = self._to_int(m.group(3), 0)
        words = self._unescape_packed(m.group(4)).split("|")
        if radix < 2 or radix > 62 or not count:
            return ""
        table = {}
        for c in range(count - 1, -1, -1):
            key = self._packer_encode(c, radix)
            table[key] = words[c] if c < len(words) and words[c] else key
        out = re.sub(
            r"\b[0-9a-zA-Z]+\b",
            lambda t: table.get(t.group(0), t.group(0)),
            packed
        )
        return out

    def _player_fields(self, unpacked):
        fields = {"url": "", "url265": ""}
        if not unpacked:
            return fields
        m = re.search(r"'url':\"([^\"]*)\"", unpacked)
        if m:
            fields["url"] = m.group(1).replace("\\/", "/")
        m = re.search(r"'url_265':\"([^\"]*)\"", unpacked)
        if m:
            fields["url265"] = m.group(1).replace("\\/", "/")
        return fields

    def _archives_stream(self, page_url, html_text):
        unpacked = self._unpack_packer(html_text)
        fields = self._player_fields(unpacked)
        if fields["url"]:
            return fields["url"]
        m = re.search(r"/melons/player/([0-9a-f]+)/", unpacked)
        if not m:
            return ""
        hex_id = m.group(1)
        bucket = int(time.time()) // 2_100
        last_error = ""
        for b in (bucket, bucket - 1):
            js_url = ("%"+"s/melons/player/%s/%d.js") % (self.siteUrl, hex_id, b)
            code, content, final_url = self._fetch(js_url, referer=page_url)
            if code in (404, 410):
                last_error = "播放器脚本不存在"
                continue
            if code < 200 or code >= 300:
                raise RuntimeError("播放器脚本请求失败: HTTP %s" % code)
            sub_unpacked = self._unpack_packer(content if isinstance(content, str) else "")
            if not sub_unpacked:
                raise RuntimeError("播放器脚本解析失败")
            data_m = re.search(r'data-url="([^"]+)"', sub_unpacked)
            if data_m and "m3u8" in data_m.group(1):
                return data_m.group(1).replace("\\/", "/")
            sub_fields = self._player_fields(sub_unpacked)
            if sub_fields["url"]:
                return sub_fields["url"]
            raise RuntimeError("播放器脚本未给出播放地址")
        raise RuntimeError(last_error or "播放器脚本请求失败")

    def _detail_title(self, html_text):
        m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text or "")
        if m:
            return self._clean(m.group(1))
        m = re.search(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', html_text or "")
        if not m:
            m = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:title"', html_text or "")
        return self._clean(m.group(1)) if m else ""

    def _og_image(self, html_text):
        m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', html_text or "")
        if not m:
            m = re.search(r'<meta[^>]+content="([^"]+)"[^>]+property="og:image"', html_text or "")
        return m.group(1).strip() if m else ""

    def _dx_synopsis(self, html_text):
        m = re.search(r'<p[^>]*class="[^"]*dx-text[^"]*"[^>]*>([\s\S]*?)</p>', html_text or "")
        if not m:
            return ""
        text = self._clean(m.group(1))
        idx = text.find("91Hub提供")
        if idx > 0:
            text = text[:idx].strip()
        return text

    def _genre_name(self, html_text):
        m = re.search(r'data-video_type_id="(\d+)"', html_text or "")
        if not m:
            return ""
        type_id = self._to_int(m.group(1), 0)
        for slug, name, tid in _MOVIE_THEMES:
            if tid == type_id:
                return name
        return ""

    def _parse_related(self, html_text, self_kind, self_vid):
        items = []
        idx = (html_text or "").find("相关推荐")
        if idx < 0:
            return items
        tail = html_text[idx:]
        seen = {}
        seen[self_kind + ":" + self_vid] = True
        pattern = re.compile(
            r'<a[^>]+href="[^"]*/(video|av)/(\d+)/"[^>]*>([\s\S]*?)</a>',
            re.I
        )
        for m in pattern.finditer(tail):
            link_kind = "av" if m.group(1) == "av" else "video"
            vid = m.group(2)
            key = link_kind + ":" + vid
            if key in seen:
                continue
            alt_m = re.search(r'alt="([^"]*)"', m.group(3))
            title = self._clean(alt_m.group(1)) if alt_m else ""
            if not title:
                continue
            seen[key] = True
            items.append({"vid": vid, "title": title, "kind": link_kind})
            if len(items) >= 30:
                break
        return items

    def _brand_content(self, title, type_name, vid, rec_names, synopsis):
        divider = "".join("━" for _ in range(28))
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            divider
        ]
        if synopsis:
            lines.append(synopsis.replace("━", ""))
        else:
            lines.append("标题：" + title.replace("━", ""))
            if type_name:
                lines.append("分类：" + type_name)
            lines.append("片源：91Hub")
            lines.append("编号：" + str(vid))
            if rec_names:
                joined = "、".join(rec_names[:6])
                lines.append("相关推荐：" + joined.replace("━", ""))
        content = "\n".join(lines)
        content = content.replace("导演", "执导")
        if "导演" in content:
            raise RuntimeError("简介净化失败")
        return content

    def _episode(self, name, kind, vid):
        clean_name = self._clean_ep_name(name)
        return clean_name + "$" + kind + "/" + vid + "@@@" + clean_name

    def _vod_base(self, vod_id, title, poster, remarks, content, style_ratio, type_name=""):
        pic = self._poster_ref(poster) if poster else ""
        return {
            "vod_id": vod_id,
            "vod_name": title,
            ('t'+'ype_name'): type_name,
            "vod_pic": pic,
            "vod_bg": poster,
            ('vo'+'d_background'): poster,
            ("vod"+"_banner"): poster,
            ("vo"+"d_remarks"): remarks,
            ("vod_acto"+"r"): self.brandActor,
            ('vod'+'_director'): self.brandDirector,
            ("vod_cont"+"ent"): content,
            "style": {"type": "rect", "ratio": style_ratio}
        }

    def _video_detail(self, kind, vid):
        page_url = ('%s/%s/%s'+'/') % (self.siteUrl, kind, vid)
        code, text, final_url = self._fetch_html(page_url)
        if code in (404, 410):
            return {"list": [], "msg": "该内容不存在或已下线"}
        if code < 200 or code >= 300:
            raise RuntimeError("详情页请求失败: HTTP %s" % code)
        title = self._detail_title(text)
        if not title:
            raise RuntimeError("详情页解析失败")
        poster = self._absolute(self._og_image(text))
        genre = self._genre_name(text) if kind == "video" else ""
        type_name = genre if genre else ("岛国AV" if kind == "av" else "国产视频")
        related = self._parse_related(text, kind, vid)
        rec_names = []
        for item in related:
            rec_names.append(item["title"])
        content = self._brand_content(title, type_name, vid, rec_names, self._dx_synopsis(text))
        unpacked = self._unpack_packer(text)
        fields = self._player_fields(unpacked)
        episodes = []
        if fields["url"]:
            episodes.append(self._episode("正片", kind, vid))
        for item in related:
            episodes.append(self._episode(item["title"], item["kind"], item["vid"]))
        if not episodes:
            episodes.append(self._episode("正片", kind, vid))
        play_from = _LINE_MAIN
        play_url = "#".join(episodes)
        if fields["url265"]:
            play_from = _LINE_MAIN + "$$$" + _LINE_265
            play_url = play_url + "$$$" + self._episode("正片", kind + "265", vid)
        remarks = format_remarks(_BRAND, type_name)
        if not fields["url"] and not fields["url265"]:
            remarks = format_remarks(_BRAND, "暂无播放源")
        vod = self._vod_base(
            ("a" if kind == "av" else "v") + vid,
            title,
            poster,
            remarks,
            content,
            1.78,
            type_name
        )
        vod[('vod_pla'+'y_from')] = play_from
        vod[('vod_play'+'_url')] = play_url
        return {"list": [vod]}

    def _archives_detail(self, vid):
        page_url = ('%s/'+'archives/%s/') % (self.siteUrl, vid)
        code, text, final_url = self._fetch_html(page_url, referer=self.siteUrl + ("/cate"+"gory/"))
        if code in (404, 410):
            return {"list": [], "msg": "该内容不存在或已下线"}
        if code < 200 or code >= 300:
            raise RuntimeError("详情页请求失败: HTTP %s" % code)
        title = self._detail_title(text)
        if not title:
            raise RuntimeError("详情页解析失败")
        poster = self._absolute(self._og_image(text))
        content = self._brand_content(title, "吃瓜爆料", vid, [], self._dx_synopsis(text))
        unpacked = self._unpack_packer(text)
        has_player = bool(self._player_fields(unpacked)["url"]) or bool(
            re.search(r"/melons/player/[0-9a-f]+/", unpacked)
        )
        episodes = []
        if has_player:
            episodes.append(self._episode("正片", "archives", vid))
        else:
            scope = text
            article_m = re.search(r'<article class="ql-editor[^>]*>([\s\S]*?)</article>', text, re.I)
            if article_m:
                scope = article_m.group(1)
            seen = {}
            link_pattern = re.compile(
                r'<a[^>]+href="[^"]*/archives/(\d+)/"[^>]*>([\s\S]*?)</a>',
                re.I
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            )
            for m in link_pattern.finditer(scope):
                sub_id = m.group(1)
                if sub_id == vid or sub_id in seen:
                    continue
                seen[sub_id] = True
                sub_title = self._clean(m.group(2))
                if not sub_title:
                    sub_title = "瓜圈正片 " + sub_id
                episodes.append(self._episode(sub_title, "archives", sub_id))
                if len(episodes) >= 25:
                    break
        text_only = not episodes
        if text_only:
            episodes.append(self._episode("正片", "archives", vid))
        vod = self._vod_base(
            "g" + vid,
            title,
            poster,
            format_remarks(_BRAND, "图文爆料" if text_only else "吃瓜爆料"),
            content,
            2.03,
            "吃瓜爆料"
        )
        vod[('vod_'+'play_from')] = _LINE_MAIN
        vod[('vod_pla'+'y_url')] = "#".join(episodes)
        return {"list": [vod]}

    def _feed_detail(self, vid, raw_id):
        start_page = 1 + random.randint(0, 1)
        candidates = [start_page, start_page + 1, 1]
        pages = []
        for p in candidates:
            if p not in pages:
                pages.append(p)
        pool = []
        seen = {}
        first_row = None
        for p in pages:
            try:
                rows = self._videolist(p)
            except Exception:
                if not pool:
                    raise
                continue
            for row in rows:
                if not isinstance(row, dict):
                    continue
                row_id = str(row.get("id") or "").strip()
                if not row_id or row_id in seen:
                    continue
                seen[row_id] = True
                pool.append(row)
                if row_id == vid:
                    first_row = row
        if not pool:
            raise RuntimeError("短视频列表解析为空")
        if first_row is None:
            page_url = ("%s/vi"+"deo/%s/") % (self.siteUrl, vid)
            code, text, final_url = self._fetch_html(page_url)
            if code in (404, 410):
                return {"list": [], "msg": "该内容不存在或已下线"}
            if code < 200 or code >= 300:
                raise RuntimeError("详情页请求失败: HTTP %s" % code)
            title = self._detail_title(text)
            if not title:
                raise RuntimeError("详情页解析失败")
            poster = self._absolute(self._og_image(text))
            first_row = {"id": vid, ('video_'+'title'): title, ("first_im"+"g"): poster}
        title = self._clean(first_row.get(("v"+"ideo_title")) or "")
        poster = self._absolute(str(first_row.get(('f'+'irst_img')) or first_row.get("play_img") or ""))
        others = []
        for row in pool:
            if str(row.get("id") or "") != vid:
                others.append(row)
        random.shuffle(others)
        episodes = []
        episodes.append(self._episode("01 · " + title, "video", vid))
        for row in others:
            if len(episodes) >= _FEED_MAX_EPISODES:
                break
            row_id = str(row.get("id") or "").strip()
            row_title = self._clean(row.get(('vi'+'deo_title')) or "")
            if not row_id or not row_title:
                continue
            ep_name = "%02d · %s" % (len(episodes) + 1, row_title)
            episodes.append(self._episode(ep_name, "video", row_id))
        content = self._brand_content(title, "短视频连刷", vid, [], "")
        vod = self._vod_base(
            raw_id,
            title,
            poster,
            format_remarks(_BRAND, "短视频连刷"),
            content,
            0.78,
            "短视频连刷"
        )
        vod[("vod"+"_play_from")] = _LINE_MAIN
        vod[("vo"+"d_play_url")] = "#".join(episodes)
        return {"list": [vod]}

    def _detail(self, video_id):
        raw = str(video_id or "").strip()
        feed_m = re.match(r"^feed@@m_(\d+)@@\d+$", raw)
        if feed_m:
            return self._feed_detail(feed_m.group(1), raw)
        m = re.match(r"^v(\d+)$", raw)
        if m:
            return self._video_detail("video", m.group(1))
        m = re.match(r"^a(\d+)$", raw)
        if m:
            return self._video_detail("av", m.group(1))
        m = re.match(r"^g(\d+)$", raw)
        if m:
            return self._archives_detail(m.group(1))
        return {"list": [], "msg": "无效的详情 ID"}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        merged = []
        for response in responses:
            merged.extend(response["list"])
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        if "@@@" in raw_id:
            raw_id = raw_id.split("@@@", 1)[0]
        m = re.match(r"^(video|video265|av|av265|archives)/(\d+)$", raw_id)
        if not m:
            return {"parse": 0, "msg": "无效的播放 ID"}
        kind = m.group(1)
        vid = m.group(2)
        stream = ""
        page_url = ""
        try:
            stream, page_url = self._resolve_stream(kind, vid)
        except RuntimeError as err:
            return {"parse": 0, "msg": str(err)}
        if isinstance(stream, dict):
            return stream
        headers = {
            ("User-Age"+"nt"): self._ua,
            "Referer": page_url,
            "Origin": self.siteUrl
        }
        return {"parse": 0, "url": stream, "header": headers}

    def _resolve_stream(self, kind, vid):
        if kind == "archives":
            page_url = ('%s/'+'archives/%s/') % (self.siteUrl, vid)
            code, text, final_url = self._fetch_html(page_url, referer=self.siteUrl + ("/categor"+"y/"))
            if code in (404, 410):
                return {"parse": 0, "msg": "该内容不存在或已下线"}, page_url
            if code < 200 or code >= 300:
                raise RuntimeError("详情页请求失败: HTTP %s" % code)
            stream = self._archives_stream(page_url, text)
            if not stream:
                return {"parse": 0, "msg": "该文章暂无可用播放源"}, page_url
        else:
            base_kind = "av" if kind.startswith("av") else "video"
            page_url = ('%s/%s/%s'+'/') % (self.siteUrl, base_kind, vid)
            code, text, final_url = self._fetch_html(page_url)
            if code in (404, 410):
                return {"parse": 0, "msg": "该内容不存在或已下线"}, page_url
            if code < 200 or code >= 300:
                raise RuntimeError("详情页请求失败: HTTP %s" % code)
            unpacked = self._unpack_packer(text)
            if not unpacked:
                return {"parse": 0, "msg": "播放解析失败: 未找到播放器脚本"}, page_url
            fields = self._player_fields(unpacked)
            if kind.endswith("265"):
                stream = fields["url265"]
                if not stream:
                    return {"parse": 0, "msg": "该影片暂无 H.265 播放源"}, page_url
            else:
                stream = fields["url"]
                if not stream:
                    return {"parse": 0, "msg": "该影片暂无可用播放源"}, page_url
        play_url = self._absolute(stream)
        path_part = play_url.split("?", 1)[0].lower()
        if not (path_part.endswith(".m3u8") or path_part.endswith(".mp4")):
            suffix = ('format='+'.mp4') if path_part.endswith(".mp4") else ('format=.'+'m3u8')
            if "?" in play_url:
                play_url = play_url + "&" + suffix
            else:
                play_url = play_url + "?" + suffix
        return play_url, page_url

    def homeContent(self, filter):
        classes = [
            {"type_id": "feed", ('typ'+'e_name'): "🔥 短视频连刷"},
            {"type_id": "movie", ("type_"+"name"): "国产视频"},
            {"type_id": "av", ('type'+'_name'): "岛国AV"},
            {"type_id": "chigua", ('type_na'+'me'): "吃瓜爆料"}
        ]
        result = {"class": classes}
        if filter:
            movie_values = [{"n": "推荐给您", "v": "tjgn"}]
            for slug, name, tid in _MOVIE_THEMES:
                movie_values.append({"n": name, "v": slug})
            av_values = []
            for sub, name in _AV_SUBS:
                av_values.append({"n": name, "v": sub})
            chigua_values = []
            for sort, name in _CHIGUA_SORTS:
                chigua_values.append({"n": name + "全部", "v": sort})
            for slug, name in _CHIGUA_CATS:
                chigua_values.append({"n": name, "v": slug})
            result["filters"] = {
                "movie": [
                    {
                        "key": "slug",
                        "name": "选择题材",
                        "value": movie_values,
                        "init": "tjgn"
                    }
                ],
                "av": [
                    {
                        "key": "sub",
                        "name": "选择专区",
                        "value": av_values,
                        "init": "hotmovie"
                    }
                ],
                "chigua": [
                    {
                        "key": "slug",
                        "name": "选择分类",
                        "value": chigua_values,
                        "init": "hot"
                    }
                ]
            }
        return result

    def homeVideoContent(self):
        code, text, final_url = self._fetch_html(self.siteUrl + "/")
        if code < 200 or code >= 300:
            raise RuntimeError("首页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_video_cards(text, "video")
        if not cards:
            raise RuntimeError("首页解析失败: 未取得视频卡片")
        return {"list": cards[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not isinstance(extend, dict):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            extend = {}
        tid = str(tid or "")
        if tid == "feed":
            rows = self._videolist(pg)
            cards = self._short_cards(rows)
            if not cards:
                if pg > 1:
                    return self._page([], pg, _FEED_PAGE_SIZE)
                raise RuntimeError("短视频列表解析为空")
            random.shuffle(cards)
            return self._page(cards, pg, _FEED_PAGE_SIZE)
        if tid == "movie":
            slug = str(extend.get("slug") or "tjgn")
            known = [item[0] for item in _MOVIE_THEMES] + ["tjgn"]
            if slug not in known:
                slug = "tjgn"
            url = ("%s/mo"+"vie/%s/") % (self.siteUrl, slug)
            if pg > 1:
                url = url + "page/%d/" % pg
            return self._list_page(url, pg, "video", 23)
        if tid == "av":
            sub = str(extend.get("sub") or "hotmovie")
            if sub not in [item[0] for item in _AV_SUBS]:
                sub = "hotmovie"
            url = ('%s/av/'+'%s/') % (self.siteUrl, sub)
            if pg > 1:
                url = url + "page/%d/" % pg
            return self._list_page(url, pg, "av", 23)
        if tid == "chigua":
            slug = str(extend.get("slug") or "hot")
            known = [item[0] for item in _CHIGUA_CATS] + [item[0] for item in _CHIGUA_SORTS]
            if slug not in known:
                slug = "hot"
            if slug in ("hot", "latest", "popular"):
                url = ("%s/categ"+"ory/%s/") % (self.siteUrl, slug)
            else:
                url = ("%"+"s/category/%s/latest/") % (self.siteUrl, slug)
            if pg > 1:
                url = url + "page/%d/" % pg
            return self._list_page(url, pg, "chigua", 14)
        url = ('%'+'s/movie/%s/') % (self.siteUrl, tid)
        if pg > 1:
            url = url + "page/%d/" % pg
        return self._list_page(url, pg, "video", 23)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip(), safe="")
        if not kw:
            return self._page([], pg, 24)
        url = ('%s'+'/search/%s/') % (self.siteUrl, kw)
        if pg > 1:
            url = url + "page/%d/" % pg
        code, text, final_url = self._fetch_html(url, follow=False)
        if code in (301, 302, 303, 307, 308):
            if pg > 1:
                return self._page([], pg, 24)
            code, text, final_url = self._fetch_html(url, follow=True)
        if code in (404, 410):
            result = self._page([], pg, 24)
            result["msg"] = "未找到相关内容"
            return result
        if code < 200 or code >= 300:
            raise RuntimeError("搜索页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_video_cards(text, "video")
        if not cards:
            raise RuntimeError("搜索页解析为空")
        return self._page(cards, pg, 24, raw_count)

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, ("tex"+"t/plain"), b"bad url"]
        if not self._poster_host_ok(url):
            return [400, ("te"+"xt/plain"), b"bad host"]
        try:
            code, content, final_url = self._fetch(
                url,
                referer=self.siteUrl + "/",
                buffer=3
            )
        except Exception:
            return [502, ("text/pla"+"in"), b"proxy fetch failed"]
        if code < 200 or code >= 300:
            return [502, ('tex'+'t/plain'), b"proxy upstream error"]
        raw = content if isinstance(content, bytes) else b""
        if isinstance(content, str):
            raw = content.encode("utf-8")
        if len(raw) > 20 * 1_024 * 1_024:
            return [502, ('text/pla'+'in'), b"body over 20MiB"]
        mime = self._mime_of(raw)
        if mime:
            return [200, mime, raw]
        dec = self._decrypt_image(raw)
        mime = self._mime_of(dec)
        if not mime:
            return [404, ('text/pl'+'ain'), b"bad image magic"]
        return [200, mime, dec]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
