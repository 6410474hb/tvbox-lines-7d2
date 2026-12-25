# -*- coding: utf-8 -*-
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
# ============================================================
# TVBox Python Spider 通用模板（零第三方依赖版）
# 站点：UU直播破解  https://bgo.uuzbpj9.skin/
# 结构：video-item 列表，data-original 封面，详情 rawUrl 直出 m3u8
# ============================================================
import re
import ssl
import json
import time
import base64
import gzip
import zlib
import http.client
import threading
import http.cookiejar
import urllib.error
import urllib.parse
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from urllib.parse import unquote, quote

# ============================================================
# 【站点配置区】
# ============================================================
SITE_NAME = "UU直播破解"
HOST = ("http"+"s://bgo.uuzbpj9.skin")   # 实测可用；原 cmk.uuzbpj7.hair 会跳转到此
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
REFERER = HOST + "/"

CATEGORIES = [
    ("20", "韩国美眉"),
    ("21", "骑兵有码"),
    ("22", "日韩主播"),
    ("23", "国产偷拍"),
    ("24", "欧美激情"),
    ("25", "步兵无码"),
    ("26", "金发幼齿"),
    ("27", "三级伦理"),
    ("28", "岛国中文"),
    ("29", "岛国无码"),
]

HOME_URL = HOST + "/uuzbpj/"                 # 首页（预热拿 cookie）
CATEGORY_URL = HOST + ('/v'+'odtype/{tid}.html')
CATEGORY_URL_PAGE = HOST + ('/vodtype'+'/{tid}-{page}.html')
DETAIL_URL = HOST + ("/{id}.h"+"tml")
SEARCH_URL = HOST + ('/'+'vodsearch/{kw}-------------.html')  # 常见苹果CMS搜索格式，可能 404

FILTERS = {}

# 未成年关键词过滤（保留原逻辑）
JUVENILE_KEYWORDS = [
    "萝莉", "幼女", "童", "未成年", "teen", "loli", ('s'+'choolgirl'),
    "孩童", "稚子", "玉蕊", "豆蔻", "小学生", "初中生",
]

_SSL_CTX = ssl._create_unverified_context()
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

# ============================================================
# base.spider 兜底
# ============================================================
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        def init(self, extend=""):
            pass
        def getName(self):
            return ""
        def getProxyUrl(self):
            return ('http://'+'127.0.0.1:9978/proxy?do=py')
        def isVideoFormat(self, url):
            return False
        def manualVideoCheck(self):
            return False
        def destroy(self):
            pass
        def localProxy(self, param):
            return [404, ("tex"+"t/plain"), "", None]

# ============================================================
# 纯 Python AES-CBC 解密
# ============================================================
_sbox = bytes([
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
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16])

_inv_sbox = bytes([
    0x52,0x09,0x6a,0xd5,0x30,0x36,0xa5,0x38,0xbf,0x40,0xa3,0x9e,0x81,0xf3,0xd7,0xfb,
    0x7c,0xe3,0x39,0x82,0x9b,0x2f,0xff,0x87,0x34,0x8e,0x43,0x44,0xc4,0xde,0xe9,0xcb,
    0x54,0x7b,0x94,0x32,0xa6,0xc2,0x23,0x3d,0xee,0x4c,0x95,0x0b,0x42,0xfa,0xc3,0x4e,
    0x08,0x2e,0xa1,0x66,0x28,0xd9,0x24,0xb2,0x76,0x5b,0xa2,0x49,0x6d,0x8b,0xd1,0x25,
    0x72,0xf8,0xf6,0x64,0x86,0x68,0x98,0x16,0xd4,0xa4,0x5c,0xcc,0x5d,0x65,0xb6,0x92,
    0x6c,0x70,0x48,0x50,0xfd,0xed,0xb9,0xda,0x5e,0x15,0x46,0x57,0xa7,0x8d,0x9d,0x84,
    0x90,0xd8,0xab,0x00,0x8c,0xbc,0xd3,0x0a,0xf7,0xe4,0x58,0x05,0xb8,0xb3,0x45,0x06,
    0xd0,0x2c,0x1e,0x8f,0xca,0x3f,0x0f,0x02,0xc1,0xaf,0xbd,0x03,0x01,0x13,0x8a,0x6b,
    0x3a,0x91,0x11,0x41,0x4f,0x67,0xdc,0xea,0x97,0xf2,0xcf,0xce,0xf0,0xb4,0xe6,0x73,
    0x96,0xac,0x74,0x22,0xe7,0xad,0x35,0x85,0xe2,0xf9,0x37,0xe8,0x1c,0x75,0xdf,0x6e,
    0x47,0xf1,0x1a,0x71,0x1d,0x29,0xc5,0x89,0x6f,0xb7,0x62,0x0e,0xaa,0x18,0xbe,0x1b,
    0xfc,0x56,0x3e,0x4b,0xc6,0xd2,0x79,0x20,0x9a,0xdb,0xc0,0xfe,0x78,0xcd,0x5a,0xf4,
    0x1f,0xdd,0xa8,0x33,0x88,0x07,0xc7,0x31,0xb1,0x12,0x10,0x59,0x27,0x80,0xec,0x5f,
    0x60,0x51,0x7f,0xa9,0x19,0xb5,0x4a,0x0d,0x2d,0xe5,0x7a,0x9f,0x93,0xc9,0x9c,0xef,
    0xa0,0xe0,0x3b,0x4d,0xae,0x2a,0xf5,0xb0,0xc8,0xeb,0xbb,0x3c,0x83,0x53,0x99,0x61,
    0x17,0x2b,0x04,0x7e,0xba,0x77,0xd6,0x26,0xe1,0x69,0x14,0x63,0x55,0x21,0x0c,0x7d])

_rcon = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36,0x6c,0xd8,0xab,0x4d]

def _gf_mul(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff
        b >>= 1
    return r

_mul = {c: bytes(_gf_mul(c, i) for i in range(256)) for c in (9, 11, 13, 14)}
_key_schedules = {}

def _key_schedule(key):
    k = bytes(key)
    if k in _key_schedules:
        return _key_schedules[k]
    nk = len(k) // 4
    nr = nk + 6
    w = [[k[4*i], k[4*i+1], k[4*i+2], k[4*i+3]] for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        temp = w[i-1][:]
        if i % nk == 0:
            temp = [_sbox[b] for b in (temp[1:] + temp[:1])]
            temp[0] ^= _rcon[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_sbox[b] for b in temp]
        w.append([w[i-nk][j] ^ temp[j] for j in range(4)])
    _key_schedules[k] = (nr, w)
    return nr, w

def _dec_block(block, nr, w):
    s = [block[i] ^ w[nr*4 + i//4][i % 4] for i in range(16)]
    for rnd in range(nr - 1, 0, -1):
        t = [_inv_sbox[s[(i % 4) + 4 * ((i//4 - i % 4) % 4)]] for i in range(16)]
        t = [t[i] ^ w[rnd*4 + i//4][i % 4] for i in range(16)]
        s = [0] * 16
        for c in range(4):
            a = t[c*4:(c+1)*4]
            s[c*4+0] = _mul[14][a[0]] ^ _mul[11][a[1]] ^ _mul[13][a[2]] ^ _mul[9][a[3]]
            s[c*4+1] = _mul[9][a[0]] ^ _mul[14][a[1]] ^ _mul[11][a[2]] ^ _mul[13][a[3]]
            s[c*4+2] = _mul[13][a[0]] ^ _mul[9][a[1]] ^ _mul[14][a[2]] ^ _mul[11][a[3]]
            s[c*4+3] = _mul[11][a[0]] ^ _mul[13][a[1]] ^ _mul[9][a[2]] ^ _mul[14][a[3]]
    t = [_inv_sbox[s[(i % 4) + 4 * ((i//4 - i % 4) % 4)]] for i in range(16)]
    return bytes(t[i] ^ w[i//4][i % 4] for i in range(16))

def aes_cbc_decrypt(data, key, iv):
    if not data or len(data) % 16:
        return data
    nr, w = _key_schedule(key)
    out = bytearray(len(data))
    prev = iv
    for i in range(len(data) // 16):
        block = data[i*16:(i+1)*16]
        dec = _dec_block(block, nr, w)
        for j in range(16):
            out[i*16+j] = dec[j] ^ prev[j]
        prev = block
    pad = out[-1]
    if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
        return bytes(out[:-pad])
    return bytes(out)

# ============================================================
# 本地图片代理
# ============================================================
_proxy_port = 0
_proxy_started = False
_proxy_lock = threading.Lock()
_proxy_headers = {('User-Age'+'nt'): UA, "Referer": REFERER}
_proxy_opener = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=_SSL_CTX))
_pic_cache = {}
_pic_cache_lock = threading.Lock()
_PIC_CACHE_MAX = 200

def _fetch_image(url, timeout=20):
    with _pic_cache_lock:
        hit = _pic_cache.get(url)
    if hit:
        return hit
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers=_proxy_headers)
            with _proxy_opener.open(req, timeout=timeout) as r:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                ct = r.headers.get(("Conte"+"nt-Type"), ("imag"+"e/jpeg"))
                try:
                    data = r.read()
                except http.client.IncompleteRead as e:
                    data = e.partial or b""
            if data:
                with _pic_cache_lock:
                    if len(_pic_cache) >= _PIC_CACHE_MAX:
                        _pic_cache.clear()
                    _pic_cache[url] = (ct, data)
            return ct, data
        except Exception:
            continue
    return None, b""

class _ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True

class _ProxyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            real_url = unquote(self.path[1:])
            if not real_url or not real_url.startswith("http"):
                self.send_response(404); self.end_headers(); return
            ct, data = _fetch_image(real_url)
            if not data:
                self.send_response(404); self.end_headers(); return
            self.send_response(200)
            self.send_header(("Conten"+"t-Type"), ct or ("image/"+"jpeg"))
            self.send_header(("Co"+"ntent-Length"), len(data))
            self.send_header(("Acces"+"s-Control-Allow-Origin"), "*")
            self.end_headers()
            self.wfile.write(data)
        except BrokenPipeError:
            pass
        except Exception:
            try:
                self.send_response(404); self.end_headers()
            except Exception:
                pass
    def log_message(self, format, *args):
        pass

def _start_proxy():
    global _proxy_port, _proxy_started
    if _proxy_started:
        return
    with _proxy_lock:
        if _proxy_started:
            return
        server = _ThreadedHTTPServer((("127."+"0.0.1"), 0), _ProxyHandler)
        _proxy_port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        _proxy_started = True

# ============================================================
# vod_id / 过滤
# ============================================================
def make_vod_id(ctype, vid):
    return "%s#%s" % (ctype, vid)

def parse_vod_id(vod_id):
    parts = str(vod_id).split("#", 1)
    if len(parts) == 2:
        return parts[0], parts[1]
    return "", parts[0]

def _is_juvenile(text):
    if not text:
        return False
    t = text.lower()
    return any(kw.lower() in t for kw in JUVENILE_KEYWORDS)

# ============================================================
# Spider 主类
# ============================================================
class Spider(_BaseSpider):
    host = HOST
    headers = {
        ('U'+'ser-Agent'): UA,
        "Accept": ("text/h"+"tml,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
        ("Acce"+"pt-Language"): ('zh'+'-CN,zh;q=0.9'),
        "Referer": REFERER,
    }

    def __init__(self):
        self._cookie_jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cookie_jar),
            urllib.request.HTTPSHandler(context=_SSL_CTX))
        self._page_cache = {}
        self._detail_cache = {}
        self._cache_lock = threading.Lock()
        self._prewarm_started = False
        self._pic_inflight = set()

    def getName(self):
        return SITE_NAME

    def getDependence(self):
        return ""

    def getCache(self, key):
        return None

    def setCache(self, key, value):
        return "fail"

    def delCache(self, key):
        return "fail"

    def isVideoFormat(self, url):
        if not url:
            return False
        return ".m3u8" in url or ".mp4" in url or ".ts" in url

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return [404, ('text/pla'+'in'), "", None]

    def init(self, extend=""):
        # 支持 extend 换域名：{"siteUrl":"https://xxx"}
        if isinstance(extend, str) and extend.strip():
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        if isinstance(extend, dict) and extend.get("siteUrl"):
            global HOST, REFERER, HOME_URL, CATEGORY_URL, CATEGORY_URL_PAGE, DETAIL_URL, SEARCH_URL
            HOST = extend["siteUrl"].rstrip("/")
            REFERER = HOST + "/"
            HOME_URL = HOST + "/uuzbpj/"
            CATEGORY_URL = HOST + ("/vodtyp"+"e/{tid}.html")
            CATEGORY_URL_PAGE = HOST + ('/'+'vodtype/{tid}-{page}.html')
            DETAIL_URL = HOST + ('/'+'{id}.html')
            SEARCH_URL = HOST + ('/vodsea'+'rch/{kw}-------------.html')
            self.host = HOST
            self.headers["Referer"] = REFERER
        _start_proxy()
        self._start_prewarm()

    def _start_prewarm(self):
        if self._prewarm_started:
            return
        self._prewarm_started = True
        threading.Thread(target=self._prewarm, daemon=True).start()

    def _prewarm(self):
        try:
            # 先访问首页拿 cookie，降低 429
            self._fetch(HOME_URL, cached=False)
            self._fetch(CATEGORY_URL.format(tid="20"))
        except Exception:
            pass

    def _proxy_url(self, url):
        if not url:
            return ""
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if url.startswith(("htt"+"p://127.0.0.1")):
            return url
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("/"):
            url = self.host + url
        return ('http://1'+'27.0.0.1:%d/%s') % (_proxy_port, quote(url, safe=""))

    def _raw_get(self, url, timeout=20, data=None, extra_headers=None):
        headers = dict(self.headers)
        headers[("Accep"+"t-Encoding")] = "gzip"
        if extra_headers:
            headers.update(extra_headers)
        body = None
        if isinstance(data, dict):
            body = urllib.parse.urlencode(data).encode("utf-8")
            headers.setdefault(("Cont"+"ent-Type"),
                               ("applic"+"ation/x-www-form-urlencoded"))
        elif data is not None:
            body = data
        best = ""
        for _ in range(3):
            try:
                req = urllib.request.Request(url, data=body, headers=headers)
                with self._opener.open(req, timeout=timeout) as r:
                    status = r.status
                    encoding = r.headers.get(("Conten"+"t-Encoding"), "")
                    complete = True
                    try:
                        raw = r.read()
                    except http.client.IncompleteRead as e:
                        complete = False
                        raw = e.partial or b""
                if encoding == "gzip" and raw:
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompressobj(31).decompress(raw)
                        except Exception:
                            raw = b""
                text = raw.decode("utf-8", "ignore")
                if len(text) > len(best):
                    best = text
                if status == 200 and best:
                    if complete or "</html>" in best[-0X7D0:]:
                        return status, best
                elif status != 200:
                    return status, ""
            except urllib.error.HTTPError as e:
                return e.code, ""
            except Exception:
                continue
        return (200, best) if best else (0, "")

    def _fetch(self, url, cached=True, ttl=120):
        if cached:
            with self._cache_lock:
                ent = self._page_cache.get(url)
            if ent and time.time() - ent[0] < ttl:
                return ent[1]
        status, text = self._raw_get(url)
        if status != 200:
            return ""
        # 429 / 空页 / 导航页不算有效内容
        if not text or len(text) < 0xbb8:
            return ""
        if ("Atten"+"tion Required") in text or "cf-error" in text:
            return ""
        if cached and text:
            with self._cache_lock:
                if len(self._page_cache) >= 200:
                    self._page_cache.clear()
                self._page_cache[url] = (time.time(), text)
        return text

    def _fetch_json(self, url, data=None, extra_headers=None):
        status, text = self._raw_get(url, data=data,
                                     extra_headers=extra_headers)
        if status != 200 or not text:
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    def _prefetch_pics(self, urls):
        todo = []
        with _pic_cache_lock:
            for u in urls[:24]:
                if u and u not in _pic_cache and u not in self._pic_inflight:
                    self._pic_inflight.add(u)
                    todo.append(u)
        if not todo:
            return

        def work():
            from concurrent.futures import ThreadPoolExecutor
            try:
                with ThreadPoolExecutor(max_workers=6) as ex:
                    list(ex.map(_fetch_image, todo))
            except Exception:
                pass
            finally:
                with _pic_cache_lock:
                    for u in todo:
                        self._pic_inflight.discard(u)

        threading.Thread(target=work, daemon=True).start()

    # ============================================================
    # 解析区
    # ============================================================
    def _parse_list(self, text, tid=""):
        items = []
        raw_pics = []
        if not text:
            return items

        blocks = re.findall(
            r'<div[^>]*class="video-item [^"]*"[^>]*>(.*?)'
            r'(?=<div[^>]*class="video-item |$)',
            text, re.S)
        seen = set()
        for body in blocks:
            idm = re.search(r'(?:href|data-href)="/(\d+)\.html"', body)
            if not idm:
                continue
            vid = idm.group(1)
            if vid in seen:
                continue
            seen.add(vid)

            title = ""
            tm = re.search(
                r'class="[^"]*video-item-title[^"]*"[^>]*>(.*?)</(?:div|a|p|h4)>',
                body, re.S)
            if tm:
                title = re.sub(r"<[^>]+>", "", tm.group(1)).strip()
            if not title:
                am = re.search(r'<a[^>]*title="([^"]+)"', body)
                if am:
                    title = am.group(1).strip()
            if not title or len(title) < 2:
                continue
            if _is_juvenile(title):
                continue

            pic = ""
            pm = re.search(
                r'data-original="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', body)
            if not pm:
                pm = re.search(
                    r'(?:data-src|src)="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"',
                    body)
            if pm:
                pic = pm.group(1)

            raw_pics.append(pic)
            items.append({
                "vod_id": make_vod_id(tid, vid) if tid else vid,
                "vod_name": title,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                "vod_pic": self._proxy_url(pic),
                ("vod_"+"remarks"): "",
            })

        self._prefetch_pics(raw_pics)
        return items

    def _build_cat_url(self, tid, page, extend=None):
        page = int(page) if page else 1
        if page <= 1:
            return CATEGORY_URL.format(tid=tid)
        return CATEGORY_URL_PAGE.format(tid=tid, page=page)

    # ---------- 首页 ----------
    def homeContent(self, filter):
        try:
            return self._homeContent_inner(filter)
        except Exception:
            return {"class": [], "filters": {}, "list": []}

    def _homeContent_inner(self, filter):
        classes = [{"type_id": tid, ('t'+'ype_name'): name}
                   for tid, name in CATEGORIES]
        # 推荐：偷拍自拍第一页前若干条
        text = self._fetch(CATEGORY_URL.format(tid="20"))
        if not text:
            text = self._fetch(HOME_URL)
        items = self._parse_list(text, "20")
        return {
            "class": classes,
            "filters": FILTERS,
            "list": items[:12],
        }

    def homeVideoContent(self):
        try:
            text = self._fetch(CATEGORY_URL.format(tid="20"))
            if not text:
                text = self._fetch(HOME_URL)
            return {"list": self._parse_list(text, "20")[:12]}
        except Exception:
            return {"list": []}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            return self._categoryContent_inner(tid, pg, filter, extend)
        except Exception:
            return {"list": [], "page": int(pg) if pg else 1,
                    ("pageco"+"unt"): 1, "limit": 0, "total": 0}

    def _categoryContent_inner(self, tid, pg, filter, extend):
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        page = int(pg) if pg else 1
        url = self._build_cat_url(tid, page, extend or {})
        text = self._fetch(url)
        items = self._parse_list(text, tid)

        pagecount = page
        if text:
            pages = re.findall(r"/vodtype/\d+-(\d+)\.html", text)
            if pages:
                try:
                    pagecount = max(int(p) for p in pages)
                except Exception:
                    pagecount = page + (1 if len(items) >= 30 else 0)
            elif len(items) >= 30:
                pagecount = page + 1

        return {
            "list": items,
            "page": page,
            ("page"+"count"): max(pagecount, page),
            "limit": len(items),
            "total": page * max(len(items), 1),
        }

    # ---------- 详情 ----------
    def detailContent(self, ids):
        try:
            return self._detailContent_inner(ids)
        except Exception:
            return {"list": []}

    def _detailContent_inner(self, ids):
        vod_id = str(ids[0] if isinstance(ids, list) else ids)
        with self._cache_lock:
            ent = self._detail_cache.get(vod_id)
        if ent and time.time() - ent[0] < 300:
            return ent[1]

        ctype, vid = parse_vod_id(vod_id)
        if not vid:
            vid = vod_id

        text = self._fetch(DETAIL_URL.format(id=vid), cached=False)
        if not text:
            return {"list": []}

        # 标题
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S | re.I)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        if not title:
            m = re.search(r"<title>([^<]+)</title>", text, re.I)
            if m:
                title = m.group(1).strip()
                title = re.sub(r"[-_–—]\s*[^\-_–—]*[-_–—]\s*UU直播破解.*$", "", title)
                title = re.sub(r"[-_–—]\s*UU直播破解.*$", "", title).strip()
        if _is_juvenile(title):
            return {"list": []}

        # 封面
        cover = ""
        m = re.search(
            r'(?:property="og:image"[^>]*content|content="[^"]*"[^>]*property="og:image")="?([^">]+)',
            text, re.I)
        if not m:
            m = re.search(
                r'(?:data-src|src)="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"',
                text, re.I)
        if m:
            cover = m.group(1)

        # m3u8：优先 const rawUrl
        play_url = ""
        m = re.search(
            r'(?:const|let|var)\s+rawUrl\s*=\s*[\'"]([^\'"]+)[\'"]',
            text, re.I)
        if m:
            play_url = m.group(1).strip()
        if not play_url:
            ms = re.findall(
                r'https?://[^\s"\'\\<>]+\.m3u8[^\s"\'\\<>]*', text)
            if ms:
                play_url = ms[0]

        if not play_url:
            return {"list": []}

        play_from = SITE_NAME
        play_url_str = "第1集$%s" % play_url
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

        vod = {
            "vod_id": vod_id,
            "vod_name": title or ("视频%s" % vid),
            "vod_pic": self._proxy_url(cover),
            ('vo'+'d_content'): title,
            ('vod_rema'+'rks'): SITE_NAME,
            ("vod_pla"+"y_from"): play_from,
            ('v'+'od_play_url'): play_url_str,
        }
        result = {"list": [vod]}
        with self._cache_lock:
            if len(self._detail_cache) >= 100:
                self._detail_cache.clear()
            self._detail_cache[vod_id] = (time.time(), result)
        return result

    # ---------- 搜索（站点搜索路径不稳定，先返回空；有可用搜索 URL 再补） ----------
    def searchContent(self, key, quick, pg="1"):
        try:
            return self._searchContent_inner(key, quick, pg)
        except Exception:
            return {"list": [], "page": int(pg) if pg else 1,
                    ('p'+'agecount'): 1, "limit": 0, "total": 0}

    def _searchContent_inner(self, key, quick, pg="1"):
        page = int(pg) if pg else 1
        # 常见苹果 CMS 搜索格式，实测可能 404，失败则空列表
        url = SEARCH_URL.format(kw=quote(str(key)))
        text = self._fetch(url)
        items = self._parse_list(text) if text else []
        return {
            "list": items,
            "page": page,
            ('pagecou'+'nt'): 1 if items else 0,
            "limit": len(items),
            "total": len(items),
        }

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=None):
        try:
            return self._playerContent_inner(flag, id, vipFlags)
        except Exception:
            return {"parse": 0, "url": "", "header": {}, "position": "0"}

    def _playerContent_inner(self, flag, id, vipFlags=None):
        # 详情已把 m3u8 放进 vod_play_url，这里 id 就是直链
        url = id
        if not url.startswith("http"):
            url = HOST + "/" + url.lstrip("/")
        return {
            "parse": 0,
            "url": url,
            "header": {
                ("Use"+"r-Agent"): UA,
                "Referer": REFERER,
            },
        }

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
