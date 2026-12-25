# -*- coding: utf-8 -*-
"""
咕噜影视 —— TVBox Python 插件（base.spider.Spider）

从 niuma.jar 里的 com.github.catvod.spider.Gulu$GuluCrypto 还原协议后重写：
P-256 ECDH 握手 + AES-256-CBC + AES-256-GCM + protobuf + raw deflate，
全部用纯 Python 标准库实现，不依赖 requests / pycryptodome / JAR。

放法跟 幕启星河.py 一样：丢进插件的 python 目录，站点 api 指向本文件即可。
可选 init 参数（站点 ext 字段，JSON）：
    {"probe": false}   详情不做线路探活，秒开（默认 true，会过滤掉死线路）
    {"vip": true}      额外输出腾讯/爱奇艺/优酷这类需要会员解析的线路
"""

import base64
import binascii
import hashlib
import hmac
import http.client
import json
import os
import re
import ssl
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, urljoin, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:                                   # 本地调试用的占位基类
    class BaseSpider(object):
        def __init__(self, *args, **kwargs):
            pass


# ==========================================================================
# 第一部分：纯 Python 密码学（AES / GCM / P-256）
# ==========================================================================

_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_A = _P - 3
_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_GX = 0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296
_GY = 0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5


def _p256_inv(a):
    return pow(a % _P, -1, _P)


def _p256_add(p1, p2):
    """仿射坐标点加，None 表示无穷远点。"""
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2:
        if (y1 + y2) % _P == 0:
            return None
        lam = (3 * x1 * x1 + _A) * _p256_inv(2 * y1) % _P
    else:
        lam = (y2 - y1) * _p256_inv(x2 - x1) % _P
    x3 = (lam * lam - x1 - x2) % _P
    return x3, (lam * (x1 - x3) - y1) % _P


def _p256_mul(k, point):
    """标量乘法（double-and-add）。"""
    result = None
    addend = point
    while k:
        if k & 1:
            result = _p256_add(result, addend)
        addend = _p256_add(addend, addend)
        k >>= 1
    return result


def _p256_on_curve(x, y):
    return (y * y - (x * x * x + _A * x + _B)) % _P == 0


class _ECKey:
    """最小可用的 P-256 密钥对。"""

    def __init__(self, private_value=None):
        if private_value is None:
            private_value = 0
            while not 0 < private_value < _N:
                private_value = int.from_bytes(os.urandom(32), "big")
        self.d = private_value
        self.pub = _p256_mul(self.d, (_GX, _GY))

    def public_bytes(self):
        return b"\x04" + self.pub[0].to_bytes(32, "big") + self.pub[1].to_bytes(32, "big")

    def exchange(self, peer_bytes):
        """返回 ECDH 共享密钥的 X 坐标（32 字节）。"""
        if len(peer_bytes) != 65 or peer_bytes[0] != 4:
            raise ValueError("bad peer public key")
        x = int.from_bytes(peer_bytes[1:33], "big")
        y = int.from_bytes(peer_bytes[33:65], "big")
        if not (0 <= x < _P and 0 <= y < _P) or not _p256_on_curve(x, y):
            raise ValueError("peer point not on curve")
        shared = _p256_mul(self.d, (x, y))
        if shared is None:
            raise ValueError("invalid shared point")
        return shared[0].to_bytes(32, "big")


def _xtime(a):
    a <<= 1
    return (a ^ 0x11B) if a & 0x100 else a


def _build_sbox():
    box = [0] * 256
    p = q = 1
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6)) \
            ^ ((q << 3) | (q >> 5)) ^ ((q << 4) | (q >> 4))
        box[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    box[0] = 0x63
    return box


SBOX = _build_sbox()
INV_SBOX = [0] * 256
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i

# 乘法表（MixColumns / InvMixColumns 用）
def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


_M2 = [_gmul(i, 2) for i in range(256)]
_M3 = [_gmul(i, 3) for i in range(256)]
_M9 = [_gmul(i, 9) for i in range(256)]
_M11 = [_gmul(i, 11) for i in range(256)]
_M13 = [_gmul(i, 13) for i in range(256)]
_M14 = [_gmul(i, 14) for i in range(256)]


class AES:
    """AES-128/192/256 分组加密（只实现单分组，模式在外部拼）。"""

    def __init__(self, key):
        if len(key) not in (16, 24, 32):
            raise ValueError("bad key size")
        self.nk = len(key) // 4
        self.nr = self.nk + 6
        self.round_keys = self._expand(key)

    def _expand(self, key):
        nk, nr = self.nk, self.nr
        words = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
        rcon = 1
        for i in range(nk, 4 * (nr + 1)):
            temp = list(words[i - 1])
            if i % nk == 0:
                temp = temp[1:] + temp[:1]
                temp = [SBOX[b] for b in temp]
                temp[0] ^= rcon
                rcon = _xtime(rcon)
            elif nk > 6 and i % nk == 4:
                temp = [SBOX[b] for b in temp]
            words.append([words[i - nk][j] ^ temp[j] for j in range(4)])
        # 展开成每轮 16 字节
        return [bytes(b for w in words[4 * r:4 * r + 4] for b in w) for r in range(nr + 1)]

    def encrypt_block(self, block):
        s = [b ^ k for b, k in zip(block, self.round_keys[0])]
        for rnd in range(1, self.nr):
            s = [SBOX[b] for b in s]
            s = [s[(4 * ((c + r) & 3) + r)] for c in range(4) for r in range(4)]
            t = [0] * 16
            for c in range(4):
                a0, a1, a2, a3 = s[4 * c:4 * c + 4]
                t[4 * c] = _M2[a0] ^ _M3[a1] ^ a2 ^ a3
                t[4 * c + 1] = a0 ^ _M2[a1] ^ _M3[a2] ^ a3
                t[4 * c + 2] = a0 ^ a1 ^ _M2[a2] ^ _M3[a3]
                t[4 * c + 3] = _M3[a0] ^ a1 ^ a2 ^ _M2[a3]
            s = [t[i] ^ k for i, k in enumerate(self.round_keys[rnd])]
        s = [SBOX[b] for b in s]
        s = [s[(4 * ((c + r) & 3) + r)] for c in range(4) for r in range(4)]
        return bytes([s[i] ^ k for i, k in enumerate(self.round_keys[self.nr])])

    def decrypt_block(self, block):
        s = [b ^ k for b, k in zip(block, self.round_keys[self.nr])]
        for rnd in range(self.nr - 1, 0, -1):
            s = [s[(4 * ((c - r) & 3) + r)] for c in range(4) for r in range(4)]
            s = [INV_SBOX[b] for b in s]
            s = [s[i] ^ k for i, k in enumerate(self.round_keys[rnd])]
            t = [0] * 16
            for c in range(4):
                a0, a1, a2, a3 = s[4 * c:4 * c + 4]
                t[4 * c] = _M14[a0] ^ _M11[a1] ^ _M13[a2] ^ _M9[a3]
                t[4 * c + 1] = _M9[a0] ^ _M14[a1] ^ _M11[a2] ^ _M13[a3]
                t[4 * c + 2] = _M13[a0] ^ _M9[a1] ^ _M14[a2] ^ _M11[a3]
                t[4 * c + 3] = _M11[a0] ^ _M13[a1] ^ _M9[a2] ^ _M14[a3]
            s = t
        s = [s[(4 * ((c - r) & 3) + r)] for c in range(4) for r in range(4)]
        s = [INV_SBOX[b] for b in s]
        return bytes([s[i] ^ k for i, k in enumerate(self.round_keys[0])])


def _xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def aes_cbc_encrypt(key, iv, data):
    cipher = AES(key)
    pad = 16 - len(data) % 16
    data = data + bytes([pad]) * pad
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        prev = cipher.encrypt_block(_xor(data[i:i + 16], prev))
        out += prev
    return iv + bytes(out)


def aes_cbc_decrypt(key, iv, data):
    cipher = AES(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data) - len(data) % 16, 16):
        block = data[i:i + 16]
        out += _xor(cipher.decrypt_block(block), prev)
        prev = block
    if out:
        pad = out[-1]
        if 0 < pad <= 16:
            out = out[:-pad]
    return bytes(out)


def _gcm_mult_table(h):
    """为 GHASH 预建查表：table[s][n] = n 乘 H·x^(124-4s)。

    GCM 的块按 MSB-first 解释为多项式，最低位对应最高的 x 次幂，
    所以第 s 个 nibble（从整数低位往高位）对应的基准幂是 124-4s。
    """
    r = 0xE1 << 120

    def xmul(v):
        return (v >> 1) ^ r if v & 1 else v >> 1

    hp = [h]
    for _ in range(127):
        hp.append(xmul(hp[-1]))

    table = []
    for s in range(32):
        row = [0] * 16
        for n in range(1, 16):
            acc = 0
            for k in range(4):
                if n >> k & 1:
                    acc ^= hp[127 - 4 * s - k]
            row[n] = acc
        table.append(row)
    return table


def _ghash(table, aad, ct):
    def blocks(data):
        for i in range(0, len(data), 16):
            yield data[i:i + 16]

    y = 0
    for chunk in list(blocks(aad)) + list(blocks(ct)):
        y ^= int.from_bytes(chunk.ljust(16, b"\0"), "big")
        z = 0
        for j in range(32):
            z ^= table[j][(y >> (4 * j)) & 0xF]
        y = z
    y ^= int.from_bytes((len(aad) * 8).to_bytes(8, "big")
                        + (len(ct) * 8).to_bytes(8, "big"), "big")
    z = 0
    for j in range(32):
        z ^= table[j][(y >> (4 * j)) & 0xF]
    return z.to_bytes(16, "big")


def _gcm_ctr(cipher, counter, data):
    out = bytearray()
    prefix = counter[:12]
    for i in range(0, len(data), 16):
        block = cipher.encrypt_block(prefix + (i // 16 + 2).to_bytes(4, "big"))
        out += _xor(data[i:i + 16], block[:len(data[i:i + 16])])
    return bytes(out)


def aes_gcm_encrypt(key, iv, plaintext, aad=b""):
    cipher = AES(key)
    h = int.from_bytes(cipher.encrypt_block(b"\0" * 16), "big")
    table = _gcm_mult_table(h)
    ct = _gcm_ctr(cipher, iv, plaintext)
    tag = _xor(_ghash(table, aad, ct), cipher.encrypt_block(iv + b"\x00\x00\x00\x01"))
    return ct + tag


def aes_gcm_decrypt(key, iv, blob, aad=b""):
    if len(blob) < 16:
        raise ValueError("ciphertext too short")
    ct, tag = blob[:-16], blob[-16:]
    cipher = AES(key)
    h = int.from_bytes(cipher.encrypt_block(b"\0" * 16), "big")
    table = _gcm_mult_table(h)
    expect = _xor(_ghash(table, aad, ct), cipher.encrypt_block(iv + b"\x00\x00\x00\x01"))
    if not hmac.compare_digest(expect, tag):
        raise ValueError("gcm tag mismatch")
    return _gcm_ctr(cipher, iv, ct)


# ==========================================================================
# 第二部分：HTTP（直接用 http.client，天然不复用连接）
# ==========================================================================
_SSL_CTX = ssl.create_default_context()
_SSL_CTX.check_hostname = False
_SSL_CTX.verify_mode = ssl.CERT_NONE


def http_request(url, method="GET", data=None, headers=None, timeout=12,
                 max_bytes=None, allow_redirect=True):
    """返回 (status, headers(dict), body)。max_bytes 用于只读开头一小段。"""
    for _hop in range(4):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https"):
            raise ValueError("unsupported scheme")
        host = parts.hostname
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        if parts.scheme == "https":
            conn = http.client.HTTPSConnection(host, port, timeout=timeout, context=_SSL_CTX)
        else:
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        hdrs = {"Connection": "close", "Accept": "*/*", "Accept-Encoding": "identity"}
        hdrs.update(headers or {})
        try:
            conn.request(method, path, body=data, headers=hdrs)
            resp = conn.getresponse()
            body = resp.read() if max_bytes is None else resp.read(max_bytes)
            info = {k.lower(): v for k, v in resp.getheaders()}
            status = resp.status
        finally:
            try:
                conn.close()
            except Exception:
                pass
        if allow_redirect and status in (301, 302, 303, 307, 308) and info.get("location"):
            url = urljoin(url, info["location"])
            method, data = "GET", None
            continue
        return status, info, body
    raise RuntimeError("too many redirects")


# ==========================================================================
# 第三部分：protobuf（只有 varint / length-delimited）
# ==========================================================================
def pb_var(field, value):
    return _varint(field << 3) + _varint(int(value))


def pb_bytes(field, data):
    if data is None:
        data = b""
    if isinstance(data, str):
        data = data.encode("utf-8")
    return _varint((field << 3) | 2) + _varint(len(data)) + data


def pb_str(field, text):
    return pb_bytes(field, (text or "").encode("utf-8"))


def _varint(n):
    if n < 0:
        n += 1 << 64
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def pb_decode(buf):
    out = []
    if not buf:
        return out
    i, n = 0, len(buf)
    while i < n:
        key = shift = 0
        while True:
            if i >= n:
                return out
            b = buf[i]
            i += 1
            key |= (b & 0x7F) << shift
            if not b & 0x80:
                break
            shift += 7
            if shift >= 70:
                return out
        num, wire = key >> 3, key & 7
        if wire == 0:
            val = shift = 0
            while True:
                if i >= n:
                    return out
                b = buf[i]
                i += 1
                val |= (b & 0x7F) << shift
                if not b & 0x80:
                    break
                shift += 7
            out.append((num, 0, val))
        elif wire == 2:
            ln = shift = 0
            while True:
                if i >= n:
                    return out
                b = buf[i]
                i += 1
                ln |= (b & 0x7F) << shift
                if not b & 0x80:
                    break
                shift += 7
            if i + ln > n:
                return out
            out.append((num, 2, buf[i:i + ln]))
            i += ln
        elif wire == 5:
            i += 4
        elif wire == 1:
            i += 8
        else:
            return out
    return out


def pb_first(fields, num, wire=None):
    for f, w, v in fields:
        if f == num and (wire is None or w == wire):
            return v
    return None


def pb_all(fields, num, wire=None):
    return [v for f, w, v in fields if f == num and (wire is None or w == wire)]


def _text(v):
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "ignore")
    return "" if v is None else str(v)


# ==========================================================================
# 第四部分：咕噜协议客户端
# ==========================================================================
BASE_URL = "http://103.45.132.22:19987/app/bn/v2"
UA = "Dalvik/2.1.0 (Linux; U; Android 11; Pixel 4)"
APP_VER = "2.1.2"
PKG = "com.jymqfh.xee"
APP_NAME = "咕噜咕噜"

API_BOOT = 1
API_SEARCH = 61
API_DETAIL = 62
API_LIST = 66

TYPE_ID = {
    "movie": 8, "tv": 9, "variety": 10, "anime": 11, "short": 12, "doc": 6,
    "cn": 34, "hk": 41, "tw": 42, "us": 35, "kr": 36, "jp": 38,
    "th": 39, "uk": 37, "ru": 45,
}

CATEGORIES = [
    ("movie", "电影"), ("tv", "电视剧"), ("variety", "综艺"), ("anime", "动漫"),
    ("short", "短剧"), ("doc", "纪录片"), ("cn", "大陆剧"), ("hk", "港剧"),
    ("tw", "台剧"), ("us", "美剧"), ("kr", "韩剧"), ("jp", "日剧"),
]

SOURCE_NAME = {
    "dyttm3u8": "电影天堂", "bfzym3u8": "暴风资源", "lzm3u8": "量子资源",
    "ffm3u8": "非凡资源", "newxfyun": "咕噜4K", "xfyun": "咕噜4K二线",
    "CO4K": "咖啡4K", "jplink": "金牌极速", "rose": "玫瑰4K", "NBY": "蚂蚁资源",
    "qsvip": "旋风VIP", "qingshan": "青山资源", "KZNB": "橘汁资源", "NB4K": "蚂蚁4K",
    "JD4K": "鲸澜4K", "covip": "咖啡VIP", "pylg": "咪咕资源", "iyf4k": "奇异4K",
    "qq": "腾讯视频", "qiyi": "爱奇艺", "youku": "优酷",
}

# 4K 线路优先展示（名字里带 4K 的一律算，这里兜底那些名字被改过的）
FOUR_K_KEYS = {"newxfyun", "xfyun", "CO4K", "rose", "NB4K", "JD4K", "iyf4k"}


def play_rank(play):
    """线路排序权重：4K 在前，其次直链可播，最后才是需要二次解析的。"""
    name = (play.get("name") or "").upper()
    is4k = play.get("key") in FOUR_K_KEYS or "4K" in name
    direct = play["episodes"][0][1].startswith("http")
    return (0 if is4k else 1, 0 if direct else 1)


RESOLVE_PREFIX = {
    "xfy-": ["新咕噜4K", "咕噜4K总接口"],
    "CO4K_": ["咖啡4K", "咖啡"],
    "rose_": ["咖啡4K", "咖啡"],
    "NBY-": ["蚂蚁"],
    "qsvip-": ["熊出没"],
    "qingshan-": ["熊出没"],
    "JP-": ["旋风金牌", "咕噜金牌"],
    "KZNB-": ["橘汁口子", "橘汁自建"],
    "NB4K-": ["橘汁自建"],
    "JD-": ["鲸澜解析"],
    "covip_": ["咖啡VIP", "咖啡"],
    "pylg": ["咕噜4K总接口"],
    "iyf4k-": [],
}

GENERIC_API = ["新咕噜4K", "鲸澜解析", "橘汁口子", "橘汁自建", "蚂蚁",
               "熊出没", "旋风金牌", "咕噜金牌"]

BUILTIN_API = {
    "咖啡4K": "https://co4k.1ljx.com:32010/api/?key=6db7285d-c228-4cee-918e-67a01ef7c3f8&url=",
    "蚂蚁": "https://api.nbyjson.top:7788/api/?key=8LJohkjTZHC2F9ct48&url=",
    "熊出没": "https://jf.hxx2023.cc/api?key=Uw5rZokFSAywqcLN&url=",
    "旋风金牌": "http://111.170.58.215:4470/api.php?id=",
    "咕噜金牌": "http://111.170.58.215:4470/api.php?id=",
    "新咕噜4K": "http://172.247.189.48:7788/dsxt/api.php?user=xt&key=969632c8da19b3ef8c56e5b51011d5e0&j=19227eae77225a30&url=",
    "咕噜4K": "http://172.247.189.48:7788/dsxt/api.php?user=xt&key=e1234a9df0358c6d78f20721a1b7b055&j=b8582063bca37121&url=",
    "橘汁口子": "http://jzjxnb.hzhcbkj.cn/KZNBJX.php?url=",
    "橘汁自建": "http://jzjxbk.hzhcbkj.cn/KZNBJX.php?url=",
}


class GuluClient:
    def __init__(self, timeout=15):
        self.timeout = timeout
        self.device_id = os.urandom(8).hex()
        self.session_id = ""
        self.secret = None
        self.config = {}
        self._key = None

    # ---- 底层 ----
    def _post(self, data, headers):
        h = {
            "Content-Type": "application/x-protobuf",
            "User-Agent": UA,
            "X-Player-Page-Protection": "1",
        }
        h.update(headers)
        status, _, body = http_request(BASE_URL, "POST", data, h, self.timeout)
        if status >= 400:
            raise RuntimeError("http %d" % status)
        return body

    @staticmethod
    def _align32(b):
        if len(b) == 32:
            return b
        if len(b) < 32:
            return b"\x00" * (32 - len(b)) + b
        return b[-32:]

    # ---- 握手 ----
    def handshake(self):
        self._key = _ECKey()
        pub = self._key.public_bytes()

        inner = pb_var(1, 1) + pb_var(2, 1) + pb_var(3, 1)
        payload = pb_bytes(1, pub) + pb_str(2, "1.0.0") + pb_bytes(3, inner)

        key_hex = os.urandom(16).hex()          # 32 个 hex 字符 = 32 字节密钥
        key = key_hex.encode()
        iv = os.urandom(16)
        body = base64.b64encode(aes_cbc_encrypt(key, iv, zlib.compress(payload, 5)))

        try:
            resp = self._post(body, {"X-Handshake-Key": key_hex})
            raw = base64.b64decode(resp.strip())
            if len(raw) < 32:
                return False
            data = zlib.decompress(aes_cbc_decrypt(key, raw[:16], raw[16:]))
        except (binascii.Error, zlib.error, ValueError, RuntimeError, OSError):
            return False

        fields = pb_decode(data)
        sid = _text(pb_first(fields, 1, 2))
        server_pub = pb_first(fields, 2, 2)
        if not sid or not server_pub or len(server_pub) < 65:
            return False
        try:
            shared = self._align32(self._key.exchange(bytes(server_pub[:65])))
        except ValueError:
            return False

        k1 = hmac.new(sid.encode(), shared, hashlib.sha256).digest()
        k2 = hmac.new(k1, b"v2-session\x01", hashlib.sha256).digest()
        self.session_id = sid
        self.secret = k2[:32]
        return True

    # ---- 业务 ----
    def call_api(self, api_id, param, inner=b""):
        if self.secret is None and not self.handshake():
            return b""

        ts = int(time.time() * 1000)
        payload = (pb_var(1, ts) + pb_var(2, api_id) + pb_var(3, param)
                   + pb_str(4, self.device_id) + pb_bytes(5, b"")
                   + pb_bytes(6, inner) + pb_var(7, ts))

        co = zlib.compressobj(6, zlib.DEFLATED, -15)      # raw deflate
        raw = co.compress(payload) + co.flush()

        iv = os.urandom(12)
        body = pb_var(1, ts) + pb_bytes(2, iv + aes_gcm_encrypt(self.secret, iv, raw))
        try:
            resp = self._post(body, {"X-Session-Id": self.session_id})
        except (RuntimeError, OSError):
            return b""

        blob = pb_first(pb_decode(resp), 2, 2)
        if not blob or len(blob) < 28:
            return b""
        try:
            plain = zlib.decompressobj(-15).decompress(
                aes_gcm_decrypt(self.secret, bytes(blob[:12]), bytes(blob[12:])))
        except (ValueError, zlib.error):
            return b""
        return pb_first(pb_decode(plain), 4, 2) or b""

    def boot(self):
        app = (pb_str(1, APP_NAME) + pb_str(2, APP_VER) + pb_str(3, PKG)
               + pb_str(4, self.device_id) + pb_str(5, "212"))
        dev = (pb_str(1, self.device_id) + pb_var(2, 0) + pb_str(3, "11")
               + pb_str(4, "Pixel 4") + pb_str(5, "google/redfin/redfin:11/RQ3A.211001.001")
               + pb_str(6, "google") + pb_str(7, "redfin") + pb_var(8, 0)
               + pb_str(9, "unknown") + pb_str(10, "unknown") + pb_var(11, 0)
               + pb_var(12, 30))
        payload = (pb_str(1, "v1") + pb_str(2, "Android 11") + pb_str(3, "gulu")
                   + pb_bytes(4, app) + pb_bytes(5, dev))
        data = self.call_api(API_BOOT, 0, payload)
        if not data:
            return False
        for item in pb_all(pb_decode(data), 7, 2):
            sub = pb_decode(item)
            name = _text(pb_first(sub, 2, 2))
            url = _text(pb_first(sub, 3, 2))
            if name and url:
                self.config[name] = url
        return True

    def ensure(self):
        if self.secret and self.session_id:
            return True
        return self.handshake() and self.boot()

    # ---- 封装 ----
    def vod_list(self, type_id, page, year="", sort=""):
        body = pb_var(1, int(type_id)) + pb_var(2, int(page))
        if year:
            body += pb_str(3, year)
        if sort:
            body += pb_bytes(5, pb_var(1, 1) + pb_var(2, 0) + pb_str(3, sort))
        return parse_list(self.call_api(3, API_LIST, body))

    def vod_search(self, wd, page=1, sort="vod_hits_week"):
        body = (pb_str(1, wd) + pb_var(2, int(page))
                + pb_bytes(5, pb_var(1, 1) + pb_var(2, 0) + pb_str(3, sort)))
        for _ in range(3):
            data = self.call_api(3, API_SEARCH, body)
            if data and len(data) > 200:
                return parse_list(data)
            time.sleep(1)
        return []

    def vod_detail(self, vod_id):
        body = pb_var(1, int(vod_id)) + pb_str(4, "APP_PLATFORM_ANDROID_TV") + pb_var(5, 0)
        return parse_detail(self.call_api(3, API_DETAIL, body))


# ==========================================================================
# 第五部分：数据解析
# ==========================================================================
def parse_vod_item(blob):
    f = pb_decode(blob)
    vid = pb_first(f, 1, 0)
    name = _text(pb_first(f, 3, 2))
    if vid is None or not name:
        return {}
    remark = _text(pb_first(f, 11, 2)) or _text(pb_first(f, 9, 2))
    return {
        "vod_id": str(vid),
        "vod_name": name,
        "vod_pic": _text(pb_first(f, 6, 2)),
        "vod_remarks": remark,
        "vod_year": str(pb_first(f, 2, 0) or ""),
    }


def parse_list(data):
    out, seen = [], set()
    if not data:
        return out
    for num, wire, val in pb_decode(data):
        if wire != 2 or len(val) < 30:
            continue
        item = parse_vod_item(val)
        if not item:
            continue
        name = item["vod_name"]
        if len(name) > 80 or name.startswith("{"):
            continue
        if item["vod_id"] in seen:
            continue
        seen.add(item["vod_id"])
        out.append(item)
    return out


def parse_detail(data):
    if not data:
        return {}
    f = pb_decode(data)
    vid = pb_first(f, 1, 0)
    if vid is None:
        return {}
    vod = {
        "vod_id": str(vid),
        "vod_name": _text(pb_first(f, 5, 2)),
        "vod_pic": _text(pb_first(f, 13, 2)) or _text(pb_first(f, 14, 2)),
        "vod_year": _text(pb_first(f, 30, 2)),
        "vod_area": _text(pb_first(f, 28, 2)),
        "vod_remarks": _text(pb_first(f, 22, 2)),
        "vod_actor": "、".join(_text(x) for x in pb_all(f, 17, 2)[:12]),
        "vod_director": "、".join(_text(x) for x in pb_all(f, 18, 2)),
        "vod_content": _text(pb_first(f, 21, 2)),
        "vod_class": "/".join(_text(x) for x in pb_all(f, 12, 2)[:4]),
        "vod_total": _text(pb_first(f, 25, 2)),
    }
    plays = []
    for blob in pb_all(f, 75, 2):
        sf = pb_decode(blob)
        key = _text(pb_first(sf, 1, 2))
        eps = []
        for item in pb_all(sf, 2, 2):
            ef = pb_decode(item)
            url = _text(pb_first(ef, 3, 2))
            if not url:
                continue
            label = _text(pb_first(ef, 4, 2))
            if not label:
                label = "第%s集" % ((pb_first(ef, 1, 0) or 0) + 1)
            eps.append((label, url))
        if eps:
            plays.append({"key": key, "name": SOURCE_NAME.get(key, key), "episodes": eps})
    vod["plays"] = plays
    return vod


_REPEAT = {}          # 接口名 -> 上次返回的地址（识别「对任何 ID 都返回同一地址」的假解析）


def resolve_play_url(client, src, play_id, timeout=8):
    """把 xfy-/NBY-/CO4K_ 这类内部 ID 换成真正可播放的地址。"""
    if not play_id:
        return ""
    if play_id.startswith("http"):
        return play_id

    apis = dict(BUILTIN_API)
    apis.update(client.config or {})

    prefix = next((p for p in RESOLVE_PREFIX if play_id.startswith(p)), "")
    names = list(RESOLVE_PREFIX.get(prefix, []))
    names += [n for n in GENERIC_API if n not in names]

    quoted = quote(play_id, safe="")
    for name in names:
        tpl = apis.get(name)
        if not tpl:
            continue
        try:
            status, _, raw = http_request(tpl + quoted, timeout=timeout,
                                          headers={"User-Agent": UA})
            if status >= 400:
                continue
            text = raw.decode("utf-8", "ignore").strip()
        except Exception:
            continue
        if not text:
            continue
        url = ""
        if text[0] in "{[":
            try:
                j = json.loads(text)
            except Exception:
                continue
            url = j.get("url") or j.get("main_url") or j.get("data") or ""
            if isinstance(url, dict):
                url = url.get("url", "")
            url = str(url).replace("\\/", "/").strip()
        elif text.startswith("http"):
            url = text.split()[0]
        if not (url.startswith("http") and len(url) > 12):
            continue
        if _REPEAT.get(name) == url:
            continue
        _REPEAT[name] = url
        return url
    return ""


def check_playable(url, timeout=6):
    """粗校验：4xx/5xx 或没有 #EXTM3U 就判死；网络异常不判死。"""
    if not url:
        return False
    try:
        status, headers, chunk = http_request(url, timeout=timeout,
                                              headers={"User-Agent": UA}, max_bytes=1024)
    except Exception:
        return True
    if status >= 400:
        return False
    ctype = (headers.get("content-type") or "").lower()
    if "video" in ctype:
        return True
    if url.lower().split("?")[0].endswith((".mp4", ".flv")):
        return True
    return b"#EXTM3U" in (chunk or b"")


# ==========================================================================
# 第七部分：插件服务层（会话 + 缓存）
# ==========================================================================
CACHE_HOME = 120
CACHE_CAT = 60
CACHE_DETAIL = 300
PLAY_TTL = 1800
FAIL_TTL = 300
PAGE_FULL = 15

VIP_SOURCES = {"youku", "qq", "qiyi", "qq2", "mgtv", "bilibili", "iqiyi",
               "sohu", "letv", "pptv", "tudou"}


class _Service:
    """进程内单例：一个握手会话 + 若干 TTL 缓存，供所有请求共享。"""

    def __init__(self):
        self.lock = threading.RLock()
        self.client = None
        self.cache = {}
        self.plays = {}

    # ---- 会话 ----
    def get(self):
        with self.lock:
            if self.client is None:
                client = GuluClient()
                if not client.handshake():
                    raise RuntimeError("咕噜服务器握手失败")
                try:
                    client.boot()
                except Exception:
                    pass
                self.client = client
            return self.client

    def reset(self):
        with self.lock:
            self.client = None

    def call(self, fn):
        """业务调用，结果为空则重建会话再试一次。"""
        last = None
        for _ in range(2):
            try:
                last = fn(self.get())
            except Exception:
                last = None
            if last:
                return last
            self.reset()
        return last

    def cached(self, key, ttl, fn):
        now = time.time()
        hit = self.cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
        value = self.call(fn)
        if value:
            self.cache[key] = (now + ttl, value)
        return value

    # ---- 数据 ----
    def list(self, type_id, page):
        return self.cached("list:%s:%s" % (type_id, page), CACHE_CAT,
                           lambda c: c.vod_list(type_id, page))

    def search(self, wd, page):
        return self.call(lambda c: c.vod_search(wd, page))

    def detail(self, vod_id):
        return self.cached("detail:" + str(vod_id), CACHE_DETAIL,
                           lambda c: c.vod_detail(vod_id))

    def play_url(self, src, play_id):
        key = (src, play_id)
        hit = self.plays.get(key)
        if hit and time.time() - hit[0] < (PLAY_TTL if hit[1] else FAIL_TTL):
            return hit[1]
        try:
            url = resolve_play_url(self.get(), src, play_id, timeout=8)
        except Exception:
            url = ""
        self.plays[key] = (time.time(), url)
        return url

    def alive(self, src, play_id):
        url = self.play_url(src, play_id)
        if not url:
            return False
        key = "alive:" + url
        hit = self.plays.get(key)
        if hit and time.time() - hit[0] < FAIL_TTL:
            return hit[1]
        ok = check_playable(url)
        self.plays[key] = (time.time(), ok)
        return ok

    def clear(self):
        with self.lock:
            self.cache.clear()
            self.plays.clear()


_SVC = _Service()


# ==========================================================================
# 第八部分：TVBox 插件入口（base.spider.Spider）
# ==========================================================================
def _number(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _label(value):
    """线路名/集名里不能出现 $ 和 #，换成全角。"""
    return (value or "").replace("$", "＄").replace("#", "＃")


def pack_episode(vod_id, source, index):
    raw = json.dumps([str(vod_id), str(source), int(index)], separators=(",", ":"))
    return "gulu:" + base64.urlsafe_b64encode(raw.encode("utf-8")).decode().rstrip("=")


def unpack_episode(value):
    if not isinstance(value, str) or not value.startswith("gulu:") or len(value) > 512:
        raise ValueError("剧集参数无效")
    raw = value[5:]
    try:
        data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8"))
    except Exception:
        raise ValueError("剧集参数损坏")
    if not isinstance(data, list) or len(data) != 3:
        raise ValueError("剧集参数格式错误")
    vod_id = str(data[0])
    source = str(data[1])
    index = _number(data[2], -1)
    if not vod_id.isdigit() or not source or index < 0:
        raise ValueError("剧集序号错误")
    return vod_id, source, index


class Spider(BaseSpider):
    """咕噜影视 —— 从 niuma.jar 的 Gulu 还原协议后重写的 TVBox Python 插件。"""

    def __init__(self, query_params=None, t4_api=False):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.query_params = query_params if isinstance(query_params, dict) else {}
        self.t4_api = bool(t4_api)
        self.extend = ""
        self.options = {}
        self.probe = True
        self.include_vip = False
        self.last_error = ""
        self.lock = threading.RLock()
        self.resolved_urls = set()

    # ---- 元信息 ----
    def getName(self):
        return "咕噜影视"

    def getDependence(self):
        return []

    def action(self, action):
        if action == "version":
            return "咕噜影视 1.0 / py-plugin / protocol-v2"
        return self.last_error if action == "status" else ""

    # ---- 初始化 ----
    def setExtendInfo(self, extend):
        self.extend = extend if isinstance(extend, str) else ""

    def init(self, extend=""):
        raw = extend if isinstance(extend, (str, dict)) else ""
        if (not raw) and isinstance(self.extend, str) and self.extend.strip():
            raw = self.extend
        options = {}
        if isinstance(raw, dict):
            options = dict(raw)
        elif isinstance(raw, str) and raw.strip():
            try:
                value = json.loads(raw)
                if isinstance(value, dict):
                    options = value
            except Exception:
                options = {}
        self.options = options
        self.probe = options.get("probe", True) is not False
        self.include_vip = bool(options.get("vip"))
        # 懒连接：真正用到时才握手，避免启动时阻塞
        return None

    # ---- 工具 ----
    def _fail(self, error):
        message = str(error or "").strip()
        self.last_error = message or "请求失败，请稍后重试"
        return self.last_error

    @staticmethod
    def _classes():
        return [{"type_id": str(TYPE_ID[key]), "type_name": name} for key, name in CATEGORIES]

    @staticmethod
    def _item(vod):
        return {
            "vod_id": vod.get("vod_id", ""),
            "vod_name": vod.get("vod_name", ""),
            "vod_pic": vod.get("vod_pic", ""),
            "vod_remarks": vod.get("vod_remarks", ""),
            "vod_year": vod.get("vod_year", ""),
            "vod_area": vod.get("vod_area", ""),
        }

    # ---- 首页 ----
    def homeContent(self, filter=False):
        result = {"class": self._classes(), "filters": {}, "list": []}
        try:
            rows = _SVC.cached("home", CACHE_HOME, lambda c: c.vod_list(8, 1))
            result["list"] = [self._item(v) for v in rows]
        except Exception as error:
            result["msg"] = self._fail(error)
        return result

    def homeVideoContent(self):
        try:
            rows = _SVC.cached("home", CACHE_HOME, lambda c: c.vod_list(8, 1))
            return {"list": [self._item(v) for v in rows]}
        except Exception as error:
            return {"list": [], "msg": self._fail(error)}

    # ---- 分类 ----
    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = max(1, _number(pg, 1))
        try:
            rows = _SVC.list(_number(tid, 8) or 8, page)
            items = [self._item(v) for v in rows]
        except Exception as error:
            return {"list": [], "page": page, "pagecount": page, "limit": 20,
                    "total": 0, "msg": self._fail(error)}
        pagecount = page + 1 if len(items) >= PAGE_FULL else page
        return {"list": items, "page": page, "pagecount": pagecount,
                "limit": 20, "total": pagecount * 20}

    # ---- 详情 ----
    def detailContent(self, ids):
        if isinstance(ids, (str, int)):
            ids = [ids]
        result = []
        try:
            for value in list(ids or [])[:5]:
                vod_id = _number(value)
                if vod_id <= 0:
                    continue
                vod = _SVC.detail(str(vod_id))
                if not vod:
                    continue
                row = self._detail_row(vod)
                if row:
                    result.append(row)
            return {"list": result}
        except Exception as error:
            return {"list": result, "msg": self._fail(error)}

    def _detail_row(self, vod):
        plays = [p for p in vod.get("plays", [])
                 if self.include_vip or p["key"] not in VIP_SOURCES]
        # 4K 线路排最前，同档里直链点开即播的优先
        plays.sort(key=play_rank)

        if self.probe and plays:
            todo = [p for p in plays if not p["episodes"][0][1].startswith("http")]
            alive = {}
            if todo:
                with ThreadPoolExecutor(max_workers=min(8, len(todo))) as pool:
                    jobs = {pool.submit(_SVC.alive, p["key"], p["episodes"][0][1]): p["key"]
                            for p in todo}
                    for job in as_completed(jobs):
                        try:
                            alive[jobs[job]] = bool(job.result())
                        except Exception:
                            alive[jobs[job]] = True
            plays = [p for p in plays
                     if p["episodes"][0][1].startswith("http") or alive.get(p["key"])]

        flags, urls, used = [], [], set()
        for play in plays:
            title = _label(play["name"] or play["key"])
            if title in used:
                title = _label("%s-%s" % (play["name"] or play["key"], play["key"]))
                if title in used:
                    continue
            used.add(title)
            episodes = []
            for index, (name, _url) in enumerate(play["episodes"]):
                episodes.append("%s$%s" % (_label(name), pack_episode(vod["vod_id"], play["key"], index)))
            if episodes:
                flags.append(title)
                urls.append("#".join(episodes))
        if not flags:
            return None

        row = self._item(vod)
        row.update({
            "type_name": vod.get("vod_class", ""),
            "vod_actor": vod.get("vod_actor", ""),
            "vod_director": vod.get("vod_director", ""),
            "vod_content": vod.get("vod_content", ""),
            "vod_play_from": "$$$".join(flags),
            "vod_play_url": "$$$".join(urls),
        })
        return row

    # ---- 搜索 ----
    def searchContent(self, key, quick=False, pg="1"):
        page = max(1, _number(pg, 1))
        keyword = (key or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 20, "total": 0}
        try:
            rows = _SVC.search(keyword, page)
            items = [self._item(v) for v in rows]
        except Exception as error:
            return {"list": [], "page": page, "pagecount": page, "limit": 20,
                    "total": 0, "msg": self._fail(error)}
        pagecount = page + 1 if len(items) >= PAGE_FULL else page
        return {"list": items, "page": page, "pagecount": pagecount,
                "limit": 20, "total": pagecount * 20}

    def searchContentPage(self, key, quick=False, pg="1"):
        return self.searchContent(key, quick, pg)

    # ---- 播放 ----
    def playerContent(self, flag, id, vipFlags=None):
        try:
            vod_id, source, index = unpack_episode(id)
            vod = _SVC.detail(vod_id)
            if not vod:
                raise RuntimeError("详情获取失败")
            play = next((p for p in vod.get("plays", []) if p["key"] == source), None)
            if not play or index >= len(play["episodes"]):
                raise RuntimeError("剧集不存在")
            url = play["episodes"][index][1]
            if not url.startswith("http"):
                url = _SVC.play_url(source, url)
            if not url.startswith("http"):
                raise RuntimeError("线路解析失败，请换一条线路")
            with self.lock:
                if len(self.resolved_urls) >= 256:
                    self.resolved_urls.clear()
                self.resolved_urls.add(url)
            return {"parse": 0, "playUrl": "", "url": url,
                    "header": {"User-Agent": UA}}
        except Exception as error:
            return {"parse": 0, "playUrl": "", "url": "", "header": {},
                    "msg": self._fail(error)}

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        with self.lock:
            if url in self.resolved_urls:
                return True
        return bool(re.search(r"\.(m3u8|mp4|mpd|flv|mkv|ts)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [404, "text/plain", {}, ""]

    def destroy(self):
        with self.lock:
            self.resolved_urls.clear()
        _SVC.clear()
        _SVC.reset()
