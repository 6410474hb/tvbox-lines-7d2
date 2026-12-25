# 91porn FongMi 蜘蛛 v1.0.0（Kavi，2026-12-01）
import re
import json
import html as html_lib
import urllib.request
import urllib.parse
from urllib.parse import quote
from http.cookiejar import CookieJar
import gzip
import zlib
import ssl

try:
    from base.spider import Spider as SpiderBase
except ImportError:
    class SpiderBase(object):
        def getCache(self, key):
            return None
        def setCache(self, key, value):
            return "fail"
        def delCache(self, key):
            return "fail"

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
        out = ((a << 1) ^ 0x1b) & 0xff
        return out
    out = (a << 1) & 0xff
    return out

def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a = _aes_xtime(a)
        b >>= 1
    return p

_AES_M09 = []
for _n in range(256):
    _AES_M09.append(_aes_gmul(_n, 0x09))
_AES_M09 = tuple(_AES_M09)

_AES_M0B = []
for _n in range(256):
    _AES_M0B.append(_aes_gmul(_n, 0x0b))
_AES_M0B = tuple(_AES_M0B)

_AES_M0D = []
for _n in range(256):
    _AES_M0D.append(_aes_gmul(_n, 0x0d))
_AES_M0D = tuple(_AES_M0D)

_AES_M0E = []
for _n in range(256):
    _AES_M0E.append(_aes_gmul(_n, 0x0e))
_AES_M0E = tuple(_AES_M0E)

def _aes_expand_key(key):
    ek = list(key)
    for i in range(10):
        t = ek[-4:]
        first = t[1]
        second = t[2]
        third = t[3]
        fourth = t[0]
        t = [
            first,
            second,
            third,
            fourth
        ]
        subbed = []
        for b in t:
            subbed.append(_AES_SBOX[b])
        t = subbed
        t0 = t[0] ^ _AES_RCON[i]
        t[0] = t0
        for _j in range(4):
            nxt = []
            for k in range(4):
                base_idx = len(ek) - 16 + k
                nxt.append(t[k] ^ ek[base_idx])
            t = nxt
            ek = ek + t
    rk = []
    for i in range(0, 176, 16):
        rk.append(ek[i:i + 16])
    return rk

def _aes_decrypt_block(blk, rk):
    s = []
    for idx in range(16):
        s.append(blk[idx] ^ rk[10][idx])
    for r in range(9, 0, -1):
        order = [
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
            3
        ]
        shifted = []
        for pos in order:
            shifted.append(s[pos])
        s = shifted
        subbed = []
        for b in s:
            subbed.append(_AES_INV_SBOX[b])
        s = subbed
        xored = []
        for idx in range(16):
            xored.append(s[idx] ^ rk[r][idx])
        s = xored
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
    order = [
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
        3
    ]
    shifted = []
    for pos in order:
        shifted.append(s[pos])
    s = shifted
    subbed = []
    for b in s:
        subbed.append(_AES_INV_SBOX[b])
    s = subbed
    out = []
    for idx in range(16):
        out.append(s[idx] ^ rk[0][idx])
    return bytes(out)

def _pkcs7_unpad(data):
    if not data:
        return data
    pad = data[-1]
    if 1 <= pad <= 16:
        tail = data[len(data) - pad:]
        expect = bytes([pad]) * pad
        if tail == expect:
            cut = data[:len(data) - pad]
            return cut
    return data

def _aes_ecb_decrypt(key, data):
    usable = len(data) - len(data) % 16
    data = data[:usable]
    if len(data) < 16:
        return b""
    rk = _aes_expand_key(key)
    parts = []
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        parts.append(_aes_decrypt_block(blk, rk))
    pt = b"".join(parts)
    unpadded = _pkcs7_unpad(pt)
    return unpadded

class FastAesCbc(object):
    def __init__(self, key, iv):
        self.rk = _aes_expand_key(key)
        self.iv = bytes(iv)

    def decrypt(self, data):
        out = bytearray()
        prev = self.iv
        for i in range(0, len(data) - 15, 16):
            blk = data[i:i + 16]
            dec = _aes_decrypt_block(blk, self.rk)
            for idx in range(16):
                out.append(dec[idx] ^ prev[idx])
            prev = blk
        if not out:
            return b""
        raw = bytes(out)
        unpadded = _pkcs7_unpad(raw)
        return unpadded

def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "")
    clean_meta = clean_meta.strip()
    cleaned = re.sub(r"[\r\n\t]+", " ", clean_meta)
    clean_meta = cleaned.strip()
    if clean_meta:
        joined = "%s | %s" % (brand, clean_meta)
        return joined
    return brand

class Spider(SpiderBase):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://91porna.com"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        self.cj = CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.cj),
            urllib.request.HTTPSHandler(context=self.ctx)
        )
        self._cover_key = b"525202f9149e061d"
        self._post_key = b"f5d965df75336270"
        self._post_iv = b"97b60394abc2fbe1"
        self._pic_cache = {}
        self.categoryRoutes = {
            "now_month_hot": "/comic/index/video?category=now_month_hot",
            "original": "/comic/index/video?category=original",
            "shunv": "/comic/index/search?keyword=%E7%86%9F%E5%A5%B3",
            "luoli": "/comic/index/search?keyword=%E8%90%9D%E8%8E%89",
            "dongman": "/comic/index/search?keyword=%E5%8A%A8%E6%BC%AB",
            "heiren": "/comic/index/search?keyword=%E9%BB%91%E4%BA%BA",
            "juru": "/comic/index/search?keyword=%E5%B7%A8%E4%B9%B3",
            "huanqi": "/comic/index/search?keyword=%E6%8D%A2%E5%A6%BB",
            "neishe": "/comic/index/search?keyword=%E5%86%85%E5%B0%84",
            "anmo": "/comic/index/search?keyword=%E6%8C%89%E6%91%A9",
            "tanhua": "/comic/index/search?keyword=%E6%8E%A2%E8%8A%B1",
            "luanlun": "/comic/index/search?keyword=%E5%AE%B6%E5%BA%AD%E4%B9%B1%E4%BC%A6",
            "sanji": "/comic/index/search?keyword=%E4%B8%89%E7%BA%A7%E7%89%87",
            "diaojiao": "/comic/index/search?keyword=%E8%B0%83%E6%95%99",
            "cr_duanju": "/ai/chengren-duanju",
            "cr_manju": "/ai/chengren-manju",
            "ai_mogai": "/ai/ai-mogai",
            "ai_91duanju": "/ai",
            "ms_amateur": "/melonshort/amateur",
            "ms_hunjian": "/melonshort/hunjian",
            "ms_fancha": "/melonshort/fancha",
            "ms_wanghong": "/melonshort/wanghong",
            "ms_mingxing": "/melonshort/mingxing",
            "ms_zipai": "/melonshort/zipai",
            "theme_1": "/comic/av/relvideo?model=1&type=theme&order=week",
            "theme_12": "/comic/av/relvideo?model=12&type=theme&order=week",
            "theme_5": "/comic/av/relvideo?model=5&type=theme&order=week",
            "theme_6": "/comic/av/relvideo?model=6&type=theme&order=week",
            "tag_107": "/comic/av/relvideo?model=107&type=tag&order=week",
            "theme_7": "/comic/av/relvideo?model=7&type=theme&order=week"
        }

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                parsed = json.loads(extend)
                self.options = parsed
            except Exception:
                self.options = {}
        host = self.options.get("host", "")
        host_text = str(host)
        host_clean = host_text.strip()
        host_final = host_clean.rstrip("/")
        if host_final:
            self.siteUrl = host_final
        return True

    def getName(self):
        return "91PornA·影视"

    def isVideoFormat(self, url):
        if not url:
            return False
        low = url.lower()
        bad_list = [
            "preview.mp4",
            "sample.mp4",
            "trailer.mp4",
            "poster_loading",
            "loading.svg"
        ]
        for bad in bad_list:
            if bad in low:
                return False
        good_list = [
            ".m3u8",
            ".mp4",
            ".flv",
            ".ts",
            "index.png"
        ]
        for good in good_list:
            if good in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _clean_text(self, text):
        raw = text or ""
        spaced = re.sub(r"<br[^>]*>", " ", raw, flags=re.I)
        no_tags = re.sub(r"<[^>]+>", "", spaced)
        unescaped = html_lib.unescape(no_tags)
        collapsed = re.sub(r"[\r\n\t\s]+", " ", unescaped)
        clean = collapsed.strip()
        return clean

    def _mime(self, data):
        if not data:
            return ""
        if len(data) < 12:
            return ""
        if data[:2] == b"\xff\xd8":
            return "image/jpeg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if data[:4] == b"RIFF":
            if data[8:12] == b"WEBP":
                return "image/webp"
        return ""

    def _decrypt_cover(self, raw, url=""):
        if not raw:
            return b""
        direct = self._mime(raw)
        if direct:
            return raw
        url_text = str(url or "")
        lower_url = url_text.lower()
        path_part = lower_url.split("?")[0]
        is_bnc = path_part.endswith(".bnc")
        if is_bnc:
            modes = [
                "ecb",
                "cbc"
            ]
        else:
            modes = [
                "cbc",
                "ecb"
            ]
        for mode in modes:
            try:
                if mode == "ecb":
                    pt = _aes_ecb_decrypt(self._cover_key, raw)
                else:
                    engine = FastAesCbc(self._post_key, self._post_iv)
                    pt = engine.decrypt(raw)
                found = self._mime(pt)
                if found:
                    return pt
            except Exception:
                continue
        return b""

    def _fetch_bytes(self, url, timeout=8):
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/"
        }
        try:
            req = urllib.request.Request(url, headers=headers)
            resp = self.opener.open(req, timeout=timeout)
            data = resp.read()
            return data
        except Exception:
            return b""

    def _proxy_pic_url(self, pic):
        if not pic:
            return pic
        if pic.startswith("http://127.0.0.1"):
            return pic
        base = ""
        try:
            got = self.getProxyUrl()
            base = got or ""
        except Exception:
            base = ""
        if not base:
            return pic
        if "?" in base:
            sep = "&"
        else:
            sep = "?"
        encoded = quote(pic, safe="")
        joined = "%s%surl=%s" % (base, sep, encoded)
        return joined

    def _fetch(self, target_url, data=None, referer="", headers_custom=None):
        if not target_url:
            empty = {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": "",
                "final_url": ""
            }
            return empty
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        if headers_custom:
            headers.update(headers_custom)
        req_data = None
        if data is not None:
            if isinstance(data, dict):
                encoded = urllib.parse.urlencode(data)
                req_data = encoded.encode("utf-8")
                headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
                headers["X-Requested-With"] = "XMLHttpRequest"
            elif isinstance(data, bytes):
                req_data = data
            elif isinstance(data, str):
                req_data = data.encode("utf-8")
        last_err = ""
        for attempt in range(2):
            try:
                req = urllib.request.Request(target_url, data=req_data, headers=headers)
                resp = self.opener.open(req, timeout=5)
                code = resp.getcode()
                final_url = resp.geturl()
                raw = resp.read()
                resp_headers = getattr(resp, "headers", {})
                enc = resp_headers.get("Content-Encoding", "")
                if raw.startswith(b"\x1f\x8b"):
                    raw = gzip.decompress(raw)
                elif enc == "gzip":
                    raw = gzip.decompress(raw)
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                ok_res = {
                    "code": code,
                    "text": text,
                    "bytes": raw,
                    "err": "",
                    "final_url": final_url
                }
                return ok_res
            except urllib.error.HTTPError as e:
                last_err = "HTTP %s" % e.code
                if e.code in (451, 403, 429):
                    if attempt == 0:
                        continue
                err_raw = ""
                try:
                    body = e.read()
                    err_raw = body.decode("utf-8", errors="ignore")
                except Exception:
                    pass
                err_res = {
                    "code": e.code,
                    "text": err_raw,
                    "bytes": b"",
                    "err": str(e),
                    "final_url": target_url
                }
                return err_res
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                fail_res = {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": str(e),
                    "final_url": target_url
                }
                return fail_res
        fail_res = {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": target_url
        }
        return fail_res

    def _post_json(self, target_url, payload, referer=""):
        body_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        body = body_text.encode("utf-8")
        custom = {
            "Content-Type": "application/json"
        }
        res = self._fetch(target_url, data=body, referer=referer, headers_custom=custom)
        return res

    def _href_to_vod_id(self, href):
        href_text = str(href or "")
        href_text = href_text.strip()
        m = re.search(r"/comic/index/detail\?video_key=([0-9]+)", href_text)
        if m:
            key = m.group(1)
            vid = "vod/comic/%s" % key
            return vid
        m = re.search(r"/comic/index/avdetail\?video_key=([A-Za-z0-9]+)", href_text)
        if m:
            key = m.group(1)
            vid = "vod/av/%s" % key
            return vid
        m = re.search(r"/ai/([0-9]+-[A-Za-z0-9\-]+)(/episode-[0-9]+)?", href_text)
        if m:
            slug = m.group(1)
            ep = m.group(2) or ""
            vid = "vod/ai/%s%s" % (slug, ep)
            return vid
        m = re.search(r"/melonshort/video/([0-9]+)", href_text)
        if m:
            key = m.group(1)
            vid = "vod/ms/%s" % key
            return vid
        return href_text

    def _vod_id_to_url(self, vod_id):
        vid = str(vod_id or "")
        vid = vid.strip()
        if vid.startswith("http"):
            return vid
        m = re.search(r"^vod/comic/([0-9]+)$", vid)
        if m:
            key = m.group(1)
            url = "%s/comic/index/detail?video_key=%s" % (self.siteUrl, key)
            return url
        m = re.search(r"^vod/av/([A-Za-z0-9]+)$", vid)
        if m:
            key = m.group(1)
            url = "%s/comic/index/avdetail?video_key=%s" % (self.siteUrl, key)
            return url
        m = re.search(r"^vod/ai/([0-9]+-[A-Za-z0-9\-]+)(/episode-[0-9]+)?$", vid)
        if m:
            slug = m.group(1)
            ep = m.group(2) or ""
            url = "%s/ai/%s%s" % (self.siteUrl, slug, ep)
            return url
        m = re.search(r"^vod/ms/([0-9]+)$", vid)
        if m:
            key = m.group(1)
            url = "%s/melonshort/video/%s" % (self.siteUrl, key)
            return url
        joined = urllib.parse.urljoin(self.siteUrl, vid)
        return joined

    def _detail_kind(self, vod_id):
        vid = str(vod_id or "")
        vid = vid.strip()
        if vid.startswith("vod/comic/"):
            return "comic"
        if vid.startswith("vod/av/"):
            return "av"
        if vid.startswith("vod/ai/"):
            return "ai"
        if vid.startswith("vod/ms/"):
            return "ms"
        if "/comic/index/avdetail" in vid:
            return "av"
        if "/comic/index/detail" in vid:
            return "comic"
        if "/melonshort/video/" in vid:
            return "ms"
        if "/ai/" in vid:
            return "ai"
        return ""

    def _extract_pic_clean(self, block):
        attrs = [
            "data-src",
            "data-original",
            "data-thumb",
            "data-url"
        ]
        for attr in attrs:
            pattern = r'%s=["\']([^"\']+)["\']' % attr
            m = re.search(pattern, block, re.I)
            if m:
                cand = m.group(1)
                cand = cand.strip()
                if cand:
                    if cand.startswith("data:image"):
                        continue
                    if "loading" in cand.lower():
                        continue
                    return cand
        m = re.search(r'src=["\']([^"\']+)["\']', block, re.I)
        if m:
            cand = m.group(1)
            cand = cand.strip()
            if cand:
                if cand.startswith("data:image"):
                    return ""
                if "loading" in cand.lower():
                    return ""
                return cand
        return ""

    def _card_title(self, block):
        m = re.search(r'title=["\']([^"\']+)["\']', block, re.I)
        if m:
            raw = m.group(1)
            title = self._clean_text(raw)
            if title:
                return title
        m = re.search(r'alt=["\']([^"\']+)["\']', block, re.I)
        if m:
            raw = m.group(1)
            title = self._clean_text(raw)
            if title:
                return title
        m = re.search(r'<h3[^>]*>([\s\S]*?)</h3>', block, re.I)
        if m:
            raw = m.group(1)
            title = self._clean_text(raw)
            if title:
                return title
        return ""

    def _card_href(self, block):
        m = re.search(r'<a\s+[^>]*href=["\']([^"\']+)["\']', block, re.I)
        if not m:
            return ""
        href = m.group(1)
        href = href.strip()
        return href

    def _full_url(self, href):
        href_text = str(href or "")
        href_text = href_text.strip()
        if href_text.startswith("http"):
            return href_text
        if href_text:
            joined = urllib.parse.urljoin(self.siteUrl, href_text)
            return joined
        return ""

    def _full_pic(self, pic):
        pic_text = str(pic or "")
        pic_text = pic_text.strip()
        if pic_text.startswith("http"):
            return pic_text
        if pic_text:
            joined = urllib.parse.urljoin(self.siteUrl, pic_text)
            return joined
        return ""

    def _parse_video_items(self, html_text):
        vod_list = []
        parts = html_text.split('class="video-item"')
        for block in parts[1:]:
            href = self._card_href(block)
            if not href:
                continue
            if "javascript" in href:
                continue
            if href == "#":
                continue
            if "login" in href:
                continue
            if "register" in href:
                continue
            title = self._card_title(block)
            pic = self._extract_pic_clean(block)
            duration = ""
            dm = re.search(r">(\d{1,2}:\d{2}(?::\d{2})?)<", block)
            if dm:
                duration = dm.group(1)
                duration = duration.strip()
            remarks = format_remarks("影视", duration)
            full_href = self._full_url(href)
            full_pic = self._full_pic(pic)
            vod_id = self._href_to_vod_id(full_href)
            proxy_pic = self._proxy_pic_url(full_pic)
            style = {
                "type": "rect",
                "ratio": 1.78
            }
            card = {
                "vod_id": vod_id,
                "vod_name": title or "正片视频",
                "vod_pic": proxy_pic,
                "vod_remarks": remarks,
                "style": style
            }
            vod_list.append(card)
        return vod_list

    def _parse_drama_cards(self, html_text):
        vod_list = []
        pattern = r'(<a[^>]*class=["\'][^"\']*drama-card[^"\']*["\'][^>]*>[\s\S]*?</a>)'
        cards = re.findall(pattern, html_text, re.I)
        for block in cards:
            href = self._card_href(block)
            if not href:
                continue
            title = self._card_title(block)
            pic = self._extract_pic_clean(block)
            eps_str = ""
            em = re.search(r'class=["\'][^"\']*drama-card__eps[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            if em:
                raw = em.group(1)
                eps_str = self._clean_text(raw)
            remarks = format_remarks("影视", eps_str)
            full_href = self._full_url(href)
            full_pic = self._full_pic(pic)
            vod_id = self._href_to_vod_id(full_href)
            proxy_pic = self._proxy_pic_url(full_pic)
            style = {
                "type": "rect",
                "ratio": 0.56
            }
            card = {
                "vod_id": vod_id,
                "vod_name": title or "成人短剧",
                "vod_pic": proxy_pic,
                "vod_remarks": remarks,
                "style": style
            }
            vod_list.append(card)
        return vod_list

    def _parse_video_cards(self, html_text):
        vod_list = []
        pattern = r'(<article[^>]*class=["\'][^"\']*video-card[^"\']*["\'][^>]*>[\s\S]*?</article>)'
        cards = re.findall(pattern, html_text, re.I)
        if not cards:
            pattern = r'(<(?:div|article|li)[^>]*class=["\'][^"\']*video-card[^"\']*["\'][^>]*>[\s\S]*?</(?:div|article|li)>)'
            cards = re.findall(pattern, html_text, re.I)
        if not cards:
            parts = html_text.split('class="video-card')
            cards = parts[1:]
        for block in cards:
            href = self._card_href(block)
            if not href:
                continue
            title = self._card_title(block)
            pic = self._extract_pic_clean(block)
            dur_str = ""
            dm = re.search(r'class=["\'][^"\']*badge-duration[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            if dm:
                raw = dm.group(1)
                dur_str = self._clean_text(raw)
            remarks = format_remarks("影视", dur_str)
            full_href = self._full_url(href)
            full_pic = self._full_pic(pic)
            vod_id = self._href_to_vod_id(full_href)
            proxy_pic = self._proxy_pic_url(full_pic)
            style = {
                "type": "rect",
                "ratio": 0.56
            }
            card = {
                "vod_id": vod_id,
                "vod_name": title or "微视频",
                "vod_pic": proxy_pic,
                "vod_remarks": remarks,
                "style": style
            }
            vod_list.append(card)
        return vod_list

    def _parse_cards(self, html_text):
        if "video-item" in html_text:
            cards = self._parse_video_items(html_text)
            return cards
        if "drama-card" in html_text:
            cards = self._parse_drama_cards(html_text)
            return cards
        if "video-card" in html_text:
            cards = self._parse_video_cards(html_text)
            return cards
        return []

    def _strip_chrome(self, html_text):
        pattern = r'<(?:header|nav|footer|aside)[^>]*>[\s\S]*?</(?:header|nav|footer|aside)>'
        clean = re.sub(pattern, "", html_text, flags=re.I)
        return clean

    def _page_result(self, page, vod_list):
        count = len(vod_list)
        if count >= 15:
            pagecount = page + 1
        else:
            pagecount = page
        result = {
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": count,
            "list": vod_list
        }
        return result

    def homeContent(self, filter):
        classes = []
        names = [
            ("热门排行榜", "now_month_hot"),
            ("国产原创", "original"),
            ("熟女做爱", "shunv"),
            ("可爱萝莉", "luoli"),
            ("成人动漫", "dongman"),
            ("大屌黑人", "heiren"),
            ("童颜巨乳", "juru"),
            ("少妇换妻", "huanqi"),
            ("内射中出", "neishe"),
            ("会所按摩", "anmo"),
            ("91探花", "tanhua"),
            ("家庭乱伦", "luanlun"),
            ("三级片", "sanji"),
            ("调教", "diaojiao"),
            ("成人短剧", "cr_duanju"),
            ("成人漫剧", "cr_manju"),
            ("AI魔改", "ai_mogai"),
            ("91成人短剧", "ai_91duanju"),
            ("素人自拍", "ms_amateur"),
            ("高燃混剪", "ms_hunjian"),
            ("反差系列", "ms_fancha"),
            ("网红达人", "ms_wanghong"),
            ("明星大瓜", "ms_mingxing"),
            ("原创自拍", "ms_zipai"),
            ("多P群交", "theme_1"),
            ("无码解放", "theme_12"),
            ("中文字幕", "theme_5"),
            ("制服诱惑", "theme_6"),
            ("黑人专区", "tag_107"),
            ("SM调教", "theme_7")
        ]
        for pair in names:
            entry = {
                "type_name": pair[0],
                "type_id": pair[1]
            }
            classes.append(entry)
        result = {
            "class": classes
        }
        if filter:
            category_options = []
            category_pairs = [
                ("全部/默认", ""),
                ("正在播放", "play"),
                ("当前最热", "now_hot"),
                ("最近更新", "new_update"),
                ("91原创", "original"),
                ("本月最热", "now_month_hot"),
                ("10分钟以上", "ten_minutes"),
                ("20分钟以上", "twenty_minutes"),
                ("本月收藏", "now_month_collect"),
                ("高清", "hd"),
                ("每月最热", "month_hot"),
                ("本月讨论", "now_month_comment"),
                ("收藏最多", "max_collect")
            ]
            for pair in category_pairs:
                opt = {
                    "n": pair[0],
                    "v": pair[1]
                }
                category_options.append(opt)
            video_filter = {
                "key": "category",
                "name": "榜单子分类",
                "value": category_options
            }
            model_options = []
            model_pairs = [
                ("全部", ""),
                ("多P群交", "1"),
                ("无码解放", "12"),
                ("中文字幕", "5"),
                ("制服诱惑", "6"),
                ("黑人专区", "107"),
                ("SM调教", "7")
            ]
            for pair in model_pairs:
                opt = {
                    "n": pair[0],
                    "v": pair[1]
                }
                model_options.append(opt)
            model_filter = {
                "key": "model",
                "name": "题材标签",
                "value": model_options
            }
            video_filters = [
                video_filter,
                model_filter
            ]
            filters_dict = {}
            filters_dict["now_month_hot"] = video_filters
            filters_dict["original"] = video_filters
            av_filters = [
                model_filter
            ]
            av_ids = [
                "theme_1",
                "theme_12",
                "theme_5",
                "theme_6",
                "tag_107",
                "theme_7"
            ]
            for av_id in av_ids:
                filters_dict[av_id] = av_filters
            result["filters"] = filters_dict
        return result

    def homeVideoContent(self):
        target_url = "%s/comic/index/video?category=now_month_hot" % self.siteUrl
        res = self._fetch(target_url)
        html_text = res.get("text", "")
        if not html_text:
            empty = {
                "list": []
            }
            return empty
        clean_html = self._strip_chrome(html_text)
        vod_list = self._parse_cards(clean_html)
        result = {
            "list": vod_list
        }
        return result

    def categoryContent(self, tid, pg, filter, extend):
        page_text = str(pg or 1)
        page = int(page_text)
        tid_text = str(tid)
        raw_tid = tid_text.strip()
        base_path = self.categoryRoutes.get(raw_tid)
        if not base_path:
            base_path = "/comic/index/video?category=" + raw_tid
        if base_path.startswith("/ai"):
            if page > 1:
                stripped = base_path.rstrip("/")
                target_url = "%s/page/%d" % (stripped, page)
            else:
                target_url = base_path
        else:
            if "?" in base_path:
                sep = "&"
            else:
                sep = "?"
            target_url = "%s%spage=%d" % (base_path, sep, page)
        if extend:
            if isinstance(extend, dict):
                c_val = extend.get("category", "")
                if c_val:
                    quoted = quote(c_val)
                    if "category=" in target_url:
                        target_url = re.sub(r"category=[^&]*", "category=%s" % quoted, target_url)
                    elif base_path.startswith("/comic/index/video"):
                        if "?" in target_url:
                            sep = "&"
                        else:
                            sep = "?"
                        target_url = "%s%scategory=%s" % (target_url, sep, quoted)
                m_val = extend.get("model", "")
                if m_val:
                    quoted = quote(m_val)
                    if "model=" in target_url:
                        target_url = re.sub(r"model=[^&]*", "model=%s" % quoted, target_url)
                    else:
                        target_url = "%s&model=%s" % (target_url, quoted)
        res = self._fetch(target_url)
        html_text = res.get("text", "")
        if not html_text:
            result = self._page_result(page, [])
            return result
        clean_html = self._strip_chrome(html_text)
        vod_list = self._parse_cards(clean_html)
        result = self._page_result(page, vod_list)
        return result

    def searchContent(self, key, quick, pg="1"):
        page_text = str(pg or 1)
        page = int(page_text)
        key_text = str(key or "")
        keyword = key_text.strip()
        if not keyword:
            result = {
                "page": 1,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "list": []
            }
            return result
        encoded = urllib.parse.quote_plus(keyword)
        search_path = "/comic/index/search?keyword=%s" % encoded
        if page > 1:
            search_path = "%s&page=%d" % (search_path, page)
        res = self._fetch(search_path)
        html_text = res.get("text", "")
        if not html_text:
            result = self._page_result(page, [])
            return result
        clean_html = self._strip_chrome(html_text)
        vod_list = self._parse_video_items(clean_html)
        result = self._page_result(page, vod_list)
        return result

    def _page_title(self, html_text, kind):
        if kind in ("comic", "av"):
            m = re.search(r'data-video_title=["\']([^"\']+)["\']', html_text)
            if m:
                raw = m.group(1)
                title = self._clean_text(raw)
                if title:
                    return title
        m = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.I | re.S)
        if not m:
            return "正片详情"
        raw = m.group(1)
        title = self._clean_text(raw)
        if kind == "ai":
            stripped = re.sub(r"\s*-\s*AI成人短剧在线观看.*$", "", title)
            title = stripped
        if kind == "ms":
            stripped = re.sub(r"\s*-\s*91短视频.*$", "", title)
            title = stripped
        stripped = re.sub(r"\s*-\s*91视频.*$", "", title)
        title = stripped
        stripped = re.sub(r"\s*-\s*91porn.*$", "", title)
        title = stripped
        if not title:
            return "正片详情"
        return title

    def _page_desc(self, html_text):
        m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)', html_text, re.I)
        if m:
            raw = m.group(1)
            desc = self._clean_text(raw)
            if desc:
                return desc
        m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html_text)
        if m:
            try:
                block = m.group(1)
                data = json.loads(block)
                graph = data.get("@graph")
                if graph:
                    first = graph[0]
                    desc = first.get("description", "")
                    desc = str(desc)
                    desc = self._clean_text(desc)
                    if desc:
                        return desc
            except Exception:
                pass
        return ""

    def _page_genres(self, html_text, kind):
        genres = []
        if kind in ("comic", "av"):
            m = re.search(r'data-video_tag_name=["\']([^"\']+)["\']', html_text)
            if m:
                raw = m.group(1)
                parts = raw.split(",")
                for part in parts:
                    name = part.strip()
                    if name:
                        genres.append(name)
                return genres
        if kind == "ms":
            m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html_text)
            if m:
                try:
                    block = m.group(1)
                    data = json.loads(block)
                    graph = data.get("@graph")
                    if graph:
                        first = graph[0]
                        kw = first.get("keywords", "")
                        kw = str(kw)
                        kw = kw.replace("，", ",")
                        parts = kw.split(",")
                        for part in parts:
                            name = part.strip()
                            if name:
                                genres.append(name)
                        return genres
                except Exception:
                    pass
        return genres

    def _poster_from_detail(self, html_text):
        og = ""
        m = re.search(r'og:image["\'] content=["\']([^"\']+)', html_text)
        if m:
            og = m.group(1)
        if not og:
            m = re.search(r'<script type="application/ld\+json">([\s\S]*?)</script>', html_text)
            if m:
                try:
                    block = m.group(1)
                    data = json.loads(block)
                    graph = data.get("@graph")
                    if graph:
                        first = graph[0]
                        thumb = first.get("thumbnailUrl", "")
                        og = str(thumb)
                except Exception:
                    pass
        if not og:
            return ""
        m = re.match(r"https?://[^/]+(/[^?]+)", og)
        if not m:
            return ""
        path = m.group(1)
        pic_url = "https://pic.qnlycc.cn" + path
        proxy_pic = self._proxy_pic_url(pic_url)
        return proxy_pic

    def _brand_content(self, title, genres, vod_id, related_names, desc):
        line1 = "91porn官方交流群：@channel"
        line2 = "导演：影视"
        line3 = "当前主站：%s" % self.siteUrl
        bar28 = "━" * 28
        bar7 = "━" * 7
        head_lines = [
            line1,
            line2,
            line3,
            bar28,
            bar7
        ]
        head = "\n".join(head_lines)
        body = ""
        desc_text = str(desc or "")
        desc_text = desc_text.strip()
        if desc_text:
            if len(desc_text) > 500:
                desc_text = desc_text[:500]
            body = desc_text
        else:
            lines = []
            title_line = "标题：%s" % title
            lines.append(title_line)
            if genres:
                joined_genres = "、".join(genres)
                genre_line = "分类：%s" % joined_genres
            else:
                genre_line = "分类：视频"
            lines.append(genre_line)
            source_line = "片源：默认线路"
            lines.append(source_line)
            vid_text = str(vod_id or "")
            vid_text = vid_text.strip()
            if vid_text.startswith("vod/"):
                parts = vid_text.split("/")
                code = parts[-1]
            else:
                code = vid_text
            code_line = "编号：%s" % code
            lines.append(code_line)
            if related_names:
                top = related_names[:6]
                joined = "、".join(top)
                related_line = "相关推荐：%s" % joined
                lines.append(related_line)
            body = "\n".join(lines)
        content = head + "\n" + body
        return content

    def _ai_episode_links(self, html_text):
        links = []
        seen = set()
        pattern = r'<a[^>]+href=["\']([^"\']*/episode-[0-9]+)["\'][^>]*>([\s\S]*?)</a>'
        found = re.findall(pattern, html_text, re.I)
        for href, anchor in found:
            text = self._clean_text(anchor)
            if not text:
                continue
            if not text.isdigit():
                continue
            if href in seen:
                continue
            seen.add(href)
            num = int(text)
            links.append((num, href))
        links.sort()
        return links

    def _ai_related_dramas(self, html_text):
        cards = self._parse_drama_cards(html_text)
        return cards

    def detailContent(self, ids):
        raw_id = ids[0] if isinstance(ids, (list, tuple)) else str(ids)
        raw_id = str(raw_id)
        raw_id = raw_id.strip()
        kind = self._detail_kind(raw_id)
        target_url = self._vod_id_to_url(raw_id)
        if kind == "ai":
            if "/episode-" in target_url:
                stripped = re.sub(r"/episode-[0-9]+.*$", "", target_url)
                target_url = stripped
                raw_id = self._href_to_vod_id(target_url)
        res = self._fetch(target_url)
        code = res.get("code", 0)
        html_text = res.get("text", "")
        if code != 200:
            not_found = {
                "list": [],
                "msg": "未找到该影片"
            }
            return not_found
        if not html_text:
            not_found = {
                "list": [],
                "msg": "未找到该影片"
            }
            return not_found
        title = self._page_title(html_text, kind)
        genres = self._page_genres(html_text, kind)
        desc = self._page_desc(html_text)
        proxy_pic = self._poster_from_detail(html_text)
        episodes = []
        related_names = []
        play_from = "默认线路"
        if kind == "ai":
            links = self._ai_episode_links(html_text)
            for num, href in links:
                full_href = self._full_url(href)
                ep_id = self._href_to_vod_id(full_href)
                name = "第%d集" % num
                item = "%s$%s" % (name, ep_id)
                episodes.append(item)
            if not episodes:
                item = "超清正片$%s" % raw_id
                episodes.append(item)
            related_cards = self._ai_related_dramas(html_text)
            related_eps = []
            for card in related_cards[:10]:
                name = card.get("vod_name", "")
                vid = card.get("vod_id", "")
                if not name:
                    continue
                if not vid:
                    continue
                item = "%s$%s" % (name, vid)
                related_eps.append(item)
                related_names.append(name)
            if related_eps:
                play_from = "默认线路$$$相关推荐"
                first_line = "#".join(episodes)
                second_line = "#".join(related_eps)
                play_url = "%s$$$%s" % (first_line, second_line)
            else:
                play_url = "#".join(episodes)
            count = len(links)
            if count > 0:
                remark_meta = "更新至%d集" % count
            else:
                remark_meta = "正片"
            remarks = format_remarks("影视", remark_meta)
        elif kind == "ms":
            item = "超清正片$%s" % raw_id
            episodes.append(item)
            play_url = "#".join(episodes)
            remarks = format_remarks("影视", "正片")
        else:
            item = "超清正片$%s" % raw_id
            episodes.append(item)
            related_cards = self._parse_video_items(html_text)
            seen_ids = set()
            seen_ids.add(raw_id)
            for card in related_cards:
                vid = card.get("vod_id", "")
                name = card.get("vod_name", "")
                if not vid:
                    continue
                if not name:
                    continue
                if vid in seen_ids:
                    continue
                seen_ids.add(vid)
                item = "%s$%s" % (name, vid)
                episodes.append(item)
                related_names.append(name)
                if len(episodes) >= 11:
                    break
            play_url = "#".join(episodes)
            remarks = format_remarks("影视", "正片")
        content = self._brand_content(title, genres, raw_id, related_names, desc)
        if genres:
            vod_class = "、".join(genres)
        else:
            vod_class = ""
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": proxy_pic,
            "vod_bg": proxy_pic,
            "vod_background": proxy_pic,
            "vod_banner": proxy_pic,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_class": vod_class,
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": play_url
        }
        result = {
            "list": [vod]
        }
        return result

    def _playback_api(self, numeric_id, detail_url):
        api_url = "%s/api/videos/%s/playback" % (self.siteUrl, numeric_id)
        res = self._post_json(api_url, {}, referer=detail_url)
        code = res.get("code", 0)
        text = res.get("text", "")
        if code != 200:
            return {}
        if not text:
            return {}
        try:
            data = json.loads(text)
        except Exception:
            return {}
        status = data.get("status", 0)
        if status != 1:
            return {}
        inner = data.get("data", {})
        streams = inner.get("streams", {})
        main = streams.get("main", "")
        cdn = inner.get("cdn", {})
        if not main:
            return {}
        result = {
            "url": main,
            "cdn": cdn
        }
        return result

    def _ai_episode_play(self, episode_url):
        res = self._fetch(episode_url)
        code = res.get("code", 0)
        html_text = res.get("text", "")
        if code != 200:
            return ""
        if not html_text:
            return ""
        m = re.search(r'"play":"(https://[^"]+\.m3u8[^"]*)"', html_text)
        if not m:
            return ""
        play = m.group(1)
        return play

    def _ai_drama_play(self, drama_url):
        res = self._fetch(drama_url)
        code = res.get("code", 0)
        html_text = res.get("text", "")
        if code != 200:
            return ""
        if not html_text:
            return ""
        links = self._ai_episode_links(html_text)
        if not links:
            return ""
        first = links[0]
        href = first[1]
        episode_url = self._full_url(href)
        play = self._ai_episode_play(episode_url)
        return play

    def _ms_play(self, detail_url):
        res = self._fetch(detail_url)
        code = res.get("code", 0)
        html_text = res.get("text", "")
        if code != 200:
            return ""
        if not html_text:
            return ""
        m = re.search(r"(https://[^\s\"'<>]+\.m3u8\?auth_key=[^\s\"'<>]+)", html_text)
        if not m:
            return ""
        play = m.group(1)
        play = play.replace("&amp;", "&")
        return play

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        raw = raw.strip()
        if raw.startswith("http"):
            raw = self._href_to_vod_id(raw)
        kind = self._detail_kind(raw)
        detail_url = self._vod_id_to_url(raw)
        headers = {
            "User-Agent": self._ua,
            "Referer": detail_url
        }
        if kind == "comic":
            m = re.search(r"^vod/comic/([0-9]+)$", raw)
            if not m:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            numeric_id = m.group(1)
            found = self._playback_api(numeric_id, detail_url)
            if not found:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            play = found.get("url", "")
            cdn = found.get("cdn", {})
            auth_key = cdn.get("authKey", "")
            auth_value = cdn.get("authValue", "")
            app = cdn.get("app", "")
            if auth_key:
                if auth_value:
                    headers[auth_key] = auth_value
            if app:
                headers["x-cdn-app"] = app
            ok = {
                "parse": 0,
                "url": play,
                "header": headers
            }
            return ok
        if kind == "av":
            res = self._fetch(detail_url)
            code = res.get("code", 0)
            html_text = res.get("text", "")
            if code != 200:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            if not html_text:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            numeric_id = ""
            m = re.search(r"videoId\s*=\s*['\"]([0-9]+)['\"]", html_text)
            if m:
                numeric_id = m.group(1)
            if not numeric_id:
                m = re.search(r'data-video_id=["\']([0-9]+)["\']', html_text)
                if m:
                    numeric_id = m.group(1)
            if not numeric_id:
                m = re.search(r'data-video=["\']([0-9]+)["\']', html_text)
                if m:
                    numeric_id = m.group(1)
            if not numeric_id:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            found = self._playback_api(numeric_id, detail_url)
            if not found:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            play = found.get("url", "")
            cdn = found.get("cdn", {})
            auth_key = cdn.get("authKey", "")
            auth_value = cdn.get("authValue", "")
            app = cdn.get("app", "")
            if auth_key:
                if auth_value:
                    headers[auth_key] = auth_value
            if app:
                headers["x-cdn-app"] = app
            ok = {
                "parse": 0,
                "url": play,
                "header": headers
            }
            return ok
        if kind == "ai":
            if "/episode-" in raw:
                play = self._ai_episode_play(detail_url)
                if not play:
                    fail = {
                        "parse": 0,
                        "msg": "未找到播放地址"
                    }
                    return fail
                ok = {
                    "parse": 0,
                    "url": play,
                    "header": headers
                }
                return ok
            play = self._ai_drama_play(detail_url)
            if not play:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            ok = {
                "parse": 0,
                "url": play,
                "header": headers
            }
            return ok
        if kind == "ms":
            play = self._ms_play(detail_url)
            if not play:
                fail = {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
                return fail
            ok = {
                "parse": 0,
                "url": play,
                "header": headers
            }
            return ok
        fail = {
            "parse": 0,
            "msg": "未找到播放地址"
        }
        return fail

    def action(self, action):
        result = {
            "msg": "ok"
        }
        return result

    def liveContent(self):
        return ""

    def localProxy(self, params):
        try:
            if not isinstance(params, dict):
                return [404, "text/plain", b"Not Found"]
            url = params.get("url") or params.get("pic") or ""
            url = str(url)
            url = url.strip()
            if not url:
                return [404, "text/plain", b"Not Found"]
            if url.startswith("http://127.0.0.1"):
                return [404, "text/plain", b"Not Found"]
            if url in self._pic_cache:
                cached = self._pic_cache[url]
                return cached
            raw = self._fetch_bytes(url, timeout=8)
            if not raw:
                return [404, "text/plain", b"Not Found"]
            if len(raw) > 20 * 1024 * 1024:
                return [404, "text/plain", b"Not Found"]
            img = self._decrypt_cover(raw, url)
            if img:
                mime = self._mime(img) or "image/jpeg"
                res = [200, mime, img]
                if len(self._pic_cache) < 80:
                    self._pic_cache[url] = res
                return res
            return [404, "text/plain", b"Not Found"]
        except Exception:
            return [404, "text/plain", b"Not Found"]

