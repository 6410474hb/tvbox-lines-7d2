# -*- coding: utf-8 -*-
"""四叶草短剧（MiniVideo 2.1.0）TVBox py 源 —— OK影视播放版

由用户提供的 Node.js 服务端爬虫 ______0_od7a.js（四叶草短剧 v2.1.0，T4-v5）
逐接口移植而来，原 JS 文件不动，列表/详情/搜索逻辑保持原样，只按上次
橙子短剧修复的播放模式改播放返回。

协议摘要（与 JS 一致）：
- 动态域名：https://yzysap.oss-cn-hangzhou.aliyuncs.com/xzl.txt，
  当前返回 http://103.109.20.117:7777，取不到时用该地址兜底。
- 握手：GET /api/app/config 带 X-Device-Pub 做 ECDH(P-256) + AES-128-GCM，
  下发 session_key；注意：不带 X-Device-Pub 时服务端虽返回
  session_key_mode=none，但该模式拿到的会话调业务接口会报 403
  “会话密钥失效”，实测必须走 ECDH 握手。
- 请求签名：X-Sign = HMAC-SHA256_hex("ts|nonce|device_id|path|query|bodyhash",
  signKey)，signKey = HMAC-SHA256(session_key, "MiniVideo|sign|v1")；
  握手那次用内置 key = SHA256("7004e37a1e547d63442b95e5afebe030")。
- 响应 data 为 AES-128-GCM(session_key) 的 base64(nonce12+ct+tag16)；
  POST body 为 {encrypted:true, data:<AES-GCM(JSON)>}。
- 线路：GET /api/player/sources（31 条），详情里每集带 player_info；
  parse_type=2 / jp:// 走 jpys 独立解析（mw-movie 双哈希签名）；
  其余走 POST /api/player/parse（32 位 parse ID + url + token）。

OK影视只认标准库 + requests，没有 cryptography，所以 ECDH(P-256) 与
AES-128-GCM 都用纯 Python 实现（已在本机对照 cryptography 库逐项校验，
并对真实服务端跑通：握手、分类、推荐、详情、各线路解析）。

播放返回（照搬上次橙子修复验证过的模式）：
1. 播放地址原样返回，不做任何改编码（签名 token 必须原样送达）。
2. 明确定义 isVideoFormat / manualVideoCheck 返回 False，关掉嗅探，
   让 OK影视一律走直链播放；不做播放前媒体探测。
3. 请求头优先用线路注册表里的 headers / user_agent（JS 原样），
   线路没给 Referer 时补播放地址的源站 Referer。
4. 选集 id 解析放宽：OK影视传来的可能是 "1$<b64>"、"<b64>" 或裸链接，
   统一处理；解析失败不再直接放弃，按 JS 的 429 策略退避换会话重试一次。
5. /player/parse 频控很严（实测几乎每次首调都 429），按 JS v5 策略：
   解析间隔不低于 1.6s，429 时睡 2.5s 后重建会话重试一次。

实测说明（2026-11-07，本机跑通）：
- 握手、分类、推荐、详情、各线路解析全部跑通；playerContent 返回的
  地址与 API 原始解析结果逐字节一致（hmjc / AR4K / ZJ4K / czys / jpys
  五条线路都对过）。
- 用返回的请求头拉流：hmjc、AR4K 的 mp4 直链 206，ZJ4K 的 m3u8 200 且
  首分片 206，均通过。
- jpys 线路注意：它返回的 m3u8 地址里带 whip=<IP> 绑定，只能从解析时
  那个出口 IP 播放。本机测试时 API 服务器看到的是 Cloudflare 边缘 IP，
  与本机真实出口 IP 对不上，CDN 回 403 "the source ip is forbidden"。
  手机上解析和播放是同一个公网 IP，与 APP 内行为一致，应能正常播；
  若 jpys 在手机上也 403，换其他线路即可（九门有 11 条线路）。
- czys 线路的 m3u8 本身能拉到，但它的分片全是 chaoxing 的 .jpg 死链
  （源站数据问题，APP 里同样播不了），不是本文件的问题，换线路即可。
"""
import base64
import hashlib
import hmac
import json
import re
import threading
import time
import uuid

import requests

try:
    from base.spider import Spider as SpiderBase
except Exception:
    class SpiderBase(object):
        pass

try:
    from urllib3 import disable_warnings as _disable_warnings
    _disable_warnings()
except Exception:
    pass

CONF_URL = "https://yzysap.oss-cn-hangzhou.aliyuncs.com/xzl.txt"
BASE_FALLBACK = "http://103.109.20.117:7777"
SALT_SIGN = "7004e37a1e547d63442b95e5afebe030"
APP_UA = "MiniVideo/2.1.0 (Android; Mobile)"
JPYS_KEY_FALLBACK = "cb808529bae6b6be45ecfab29a4889bc"
JPYS_BASE_FALLBACK = "https://m.y2s52n7.com"
PLAY_UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 7 Build/AP1A.240405.002) "
           "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")
JPYS_UA = ("Mozilla/5.0 (Linux; Android 12; M2012K10C) AppleWebKit/537.36 "
           "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")

_SESS = requests.Session()
_SESS.headers.update({"User-Agent": APP_UA})
_LOCK = threading.RLock()
_STATE = {
    "base": None,
    "sess": None,        # {"device_id": str, "session": b64, "expiresAt": int}
    "sess_key": None,    # 16 bytes
    "sign_key": None,    # HMAC key bytes
    "last_rebuild": 0.0,
    "last_parse": 0.0,
    "app_cfg": None,
    "app_cfg_ts": 0.0,
    "lines": None,       # {from_key: {...}}
    "lines_ts": 0.0,
}
_PARSE_CACHE = {}        # md5(pid|url) -> (url, ts)

# =====================================================================
# 纯 Python AES-128（T 表）+ AES-GCM + P-256 ECDH（只用标准库）
# =====================================================================

def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _gf_pow(a, e):
    r = 1
    while e:
        if e & 1:
            r = _gf_mul(r, a)
        a = _gf_mul(a, a)
        e >>= 1
    return r


def _rotl8(x, n):
    return ((x << n) | (x >> (8 - n))) & 0xFF


_SBOX = []
for _i in range(256):
    _inv = 0 if _i == 0 else _gf_pow(_i, 254)
    _s = _inv ^ _rotl8(_inv, 1) ^ _rotl8(_inv, 2) ^ _rotl8(_inv, 3) ^ _rotl8(_inv, 4) ^ 0x63
    _SBOX.append(_s & 0xFF)


def _xtime(a):
    return ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else (a << 1) & 0xFF


_TE0, _TE1, _TE2, _TE3 = [], [], [], []
for _a in range(256):
    _s = _SBOX[_a]
    _x2 = _xtime(_s)
    _x3 = _x2 ^ _s
    _TE0.append((_x2 << 24) | (_s << 16) | (_s << 8) | _x3)
    _TE1.append((_x3 << 24) | (_x2 << 16) | (_s << 8) | _s)
    _TE2.append((_s << 24) | (_x3 << 16) | (_x2 << 8) | _s)
    _TE3.append((_s << 24) | (_s << 16) | (_x3 << 8) | _x2)

_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _aes128_expand_key(key):
    """key: 16 bytes -> 44 个 32 位轮密钥字。"""
    w = [int.from_bytes(key[i * 4:(i + 1) * 4], "big") for i in range(4)]
    for i in range(4, 44):
        t = w[i - 1]
        if i % 4 == 0:
            t = ((_SBOX[(t >> 16) & 0xFF] << 24) | (_SBOX[(t >> 8) & 0xFF] << 16)
                 | (_SBOX[t & 0xFF] << 8) | _SBOX[(t >> 24) & 0xFF])
            t ^= _RCON[i // 4 - 1] << 24
        w.append(w[i - 4] ^ t)
    return w


def _aes128_encrypt_block(rk, block):
    """rk: 轮密钥字；block: 16 bytes -> 16 bytes。"""
    s0 = int.from_bytes(block[0:4], "big") ^ rk[0]
    s1 = int.from_bytes(block[4:8], "big") ^ rk[1]
    s2 = int.from_bytes(block[8:12], "big") ^ rk[2]
    s3 = int.from_bytes(block[12:16], "big") ^ rk[3]
    for rnd in range(1, 10):
        k = rnd * 4
        t0 = _TE0[(s0 >> 24) & 0xFF] ^ _TE1[(s1 >> 16) & 0xFF] ^ _TE2[(s2 >> 8) & 0xFF] ^ _TE3[s3 & 0xFF] ^ rk[k]
        t1 = _TE0[(s1 >> 24) & 0xFF] ^ _TE1[(s2 >> 16) & 0xFF] ^ _TE2[(s3 >> 8) & 0xFF] ^ _TE3[s0 & 0xFF] ^ rk[k + 1]
        t2 = _TE0[(s2 >> 24) & 0xFF] ^ _TE1[(s3 >> 16) & 0xFF] ^ _TE2[(s0 >> 8) & 0xFF] ^ _TE3[s1 & 0xFF] ^ rk[k + 2]
        t3 = _TE0[(s3 >> 24) & 0xFF] ^ _TE1[(s0 >> 16) & 0xFF] ^ _TE2[(s1 >> 8) & 0xFF] ^ _TE3[s2 & 0xFF] ^ rk[k + 3]
        s0, s1, s2, s3 = t0, t1, t2, t3
    o0 = ((_SBOX[(s0 >> 24) & 0xFF] << 24) | (_SBOX[(s1 >> 16) & 0xFF] << 16)
          | (_SBOX[(s2 >> 8) & 0xFF] << 8) | _SBOX[s3 & 0xFF]) ^ rk[40]
    o1 = ((_SBOX[(s1 >> 24) & 0xFF] << 24) | (_SBOX[(s2 >> 16) & 0xFF] << 16)
          | (_SBOX[(s3 >> 8) & 0xFF] << 8) | _SBOX[s0 & 0xFF]) ^ rk[41]
    o2 = ((_SBOX[(s2 >> 24) & 0xFF] << 24) | (_SBOX[(s3 >> 16) & 0xFF] << 16)
          | (_SBOX[(s0 >> 8) & 0xFF] << 8) | _SBOX[s1 & 0xFF]) ^ rk[42]
    o3 = ((_SBOX[(s3 >> 24) & 0xFF] << 24) | (_SBOX[(s0 >> 16) & 0xFF] << 16)
          | (_SBOX[(s1 >> 8) & 0xFF] << 8) | _SBOX[s2 & 0xFF]) ^ rk[43]
    return (o0.to_bytes(4, "big") + o1.to_bytes(4, "big")
            + o2.to_bytes(4, "big") + o3.to_bytes(4, "big"))


def _gf128_mul(x, y):
    z = 0
    v = y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= v
        if v & 1:
            v = (v >> 1) ^ 0xE1000000000000000000000000000000
        else:
            v >>= 1
    return z


def _ghash(h_int, data):
    y = 0
    n = (len(data) + 15) // 16
    for i in range(n):
        blk = data[i * 16:(i + 1) * 16]
        blk = blk + b"\x00" * (16 - len(blk))
        y = _gf128_mul(y ^ int.from_bytes(blk, "big"), h_int)
    return y


def _gcm_crypt(key, nonce12, data):
    """GCM 的 CTR 部分（加解密相同）；返回与 data 等长的 bytes。
    注意：首个计数器是 inc32(J0) = nonce || 0x00000002，不是 J0 本身
    （J0 只用于算 tag）。"""
    rk = _aes128_expand_key(key)
    out = bytearray()
    ctr = bytearray(nonce12 + b"\x00\x00\x00\x02")
    for off in range(0, len(data), 16):
        chunk = data[off:off + 16]
        ks = _aes128_encrypt_block(rk, bytes(ctr))
        out += bytes(a ^ b for a, b in zip(chunk, ks))
        c = int.from_bytes(ctr[12:16], "big") + 1
        ctr[12:16] = (c & 0xFFFFFFFF).to_bytes(4, "big")
    return bytes(out)


def _aesgcm_enc(key, data):
    """返回 base64(nonce12 + ct + tag16)，与 JS aesgcmEnc 一致。"""
    import os
    nonce = os.urandom(12)
    rk = _aes128_expand_key(key)
    h_int = int.from_bytes(_aes128_encrypt_block(rk, b"\x00" * 16), "big")
    ct = _gcm_crypt(key, nonce, data)
    j0 = nonce + b"\x00\x00\x00\x01"
    s = _ghash(h_int, ct)
    len_blk = (0).to_bytes(8, "big") + (len(ct) * 8).to_bytes(8, "big")
    s = _gf128_mul(s ^ int.from_bytes(len_blk, "big"), h_int)
    tag = bytes(a ^ b for a, b in zip(
        _aes128_encrypt_block(rk, j0), s.to_bytes(16, "big")))
    return base64.b64encode(nonce + ct + tag).decode("ascii")


def _aesgcm_dec(key, blob):
    """blob: base64 或原始 bytes；返回明文 bytes，tag 校验失败抛错。"""
    if isinstance(blob, str):
        blob = base64.b64decode(blob)
    if len(blob) < 28:  # nonce12 + tag16，空明文时 ct 为 0 字节（JS 原版写 29 会拒空明文）
        raise ValueError("aesgcm dec fail")
    nonce, ct, tag = blob[:12], blob[12:-16], blob[-16:]
    rk = _aes128_expand_key(key)
    h_int = int.from_bytes(_aes128_encrypt_block(rk, b"\x00" * 16), "big")
    j0 = nonce + b"\x00\x00\x00\x01"
    s = _ghash(h_int, ct)
    len_blk = (0).to_bytes(8, "big") + (len(ct) * 8).to_bytes(8, "big")
    s = _gf128_mul(s ^ int.from_bytes(len_blk, "big"), h_int)
    expect = bytes(a ^ b for a, b in zip(
        _aes128_encrypt_block(rk, j0), s.to_bytes(16, "big")))
    if not hmac.compare_digest(expect, tag):
        raise ValueError("aesgcm tag mismatch")
    return _gcm_crypt(key, nonce, ct)


# ---- P-256 (secp256r1) ----
_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_P256_A = _P256_P - 3
_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551


def _ec_add(P, Q):
    if P is None:
        return Q
    if Q is None:
        return P
    x1, y1 = P
    x2, y2 = Q
    if x1 == x2 and (y1 + y2) % _P256_P == 0:
        return None
    if P == Q:
        lam = (3 * x1 * x1 + _P256_A) * pow(2 * y1, -1, _P256_P) % _P256_P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, _P256_P) % _P256_P
    x3 = (lam * lam - x1 - x2) % _P256_P
    y3 = (lam * (x1 - x3) - y1) % _P256_P
    return (x3, y3)


def _ec_mul(k, P):
    R = None
    while k:
        if k & 1:
            R = _ec_add(R, P)
        P = _ec_add(P, P)
        k >>= 1
    return R


def _ecdh_keypair():
    """返回 (私钥 32 bytes, 未压缩公钥 65 bytes)。"""
    import os
    while True:
        d = int.from_bytes(os.urandom(32), "big") % (_P256_N - 1) + 1
        Q = _ec_mul(d, _P256_G)
        if Q is not None:
            return (d.to_bytes(32, "big"),
                    b"\x04" + Q[0].to_bytes(32, "big") + Q[1].to_bytes(32, "big"))


def _ecdh_shared(priv32, pub65):
    """返回 32 bytes 共享密钥（对端公钥 x 坐标）。"""
    d = int.from_bytes(priv32, "big")
    x = int.from_bytes(pub65[1:33], "big")
    y = int.from_bytes(pub65[33:65], "big")
    S = _ec_mul(d, (x, y))
    return S[0].to_bytes(32, "big")

# =====================================================================
# 小工具
# =====================================================================
_SPKI_HEAD = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d030107034200")
_BUILTIN_SIGN_KEY = hashlib.sha256(SALT_SIGN.encode("utf-8")).digest()


def _hmac_sha256_hex(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).hexdigest()


def _hmac_sha256_buf(key, msg):
    if isinstance(msg, str):
        msg = msg.encode("utf-8")
    return hmac.new(key, msg, hashlib.sha256).digest()


def _md5_hex(s):
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _sha1_hex(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def _ub64encode(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _ub64decode(s):
    s = str(s).strip().replace("-", "+").replace("_", "/")
    s += "=" * ((4 - len(s) % 4) % 4)
    return base64.b64decode(s)


def _is_media(url):
    u = str(url or "").lower()
    return u.startswith("http") and (
        ".m3u8" in u or ".mp4" in u or ".mkv" in u or ".flv" in u
        or ".ts" in u or "play_multi_video" in u or "/asset/" in u)


def _parse_headers(raw):
    # 与 JS parseHeaders 一致，另外兼容已经是 dict 的情况（JS 那种写法会丢 dict）
    if isinstance(raw, dict):
        return {str(k): str(v) for k, v in raw.items()}
    out = {}
    for line in str(raw or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "=" in line:
            k, v = line.split("=", 1)
        elif ":" in line:
            k, v = line.split(":", 1)
        else:
            continue
        out[k.strip()] = v.strip()
    return out


def _origin(url):
    m = re.match(r"^(https?://[^/]+)", str(url or ""))
    return m.group(1) + "/" if m else ""


# =====================================================================
# 动态域名 / ECDH 会话 / 签名请求
# =====================================================================
def _get_base():
    if _STATE.get("base"):
        return _STATE["base"]
    try:
        r = _SESS.get(CONF_URL, timeout=8, verify=False)
        t = r.text.strip()
        _STATE["base"] = t.rstrip("/") if t.startswith("http") else BASE_FALLBACK
    except Exception:
        _STATE["base"] = BASE_FALLBACK
    return _STATE["base"]


def _new_identity():
    import os
    priv, pub = _ecdh_keypair()
    device_id = hashlib.sha256(os.urandom(32)).hexdigest()
    x_pub = base64.b64encode(_SPKI_HEAD + pub).decode("ascii")
    return device_id, priv, x_pub


def _bootstrap(fresh=False):
    base = _get_base()
    sess = _STATE.get("sess")
    if fresh or not sess or not sess.get("session"):
        device_id, priv, x_pub = _new_identity()
        ts = str(int(time.time()))
        nonce = uuid.uuid4().hex
        path = "/api/app/config"
        sd = "|".join([ts, nonce, device_id, path, "", ""])
        headers = {
            "X-TS": ts, "X-Nonce": nonce, "X-Device-Id": device_id,
            "X-Client-Type": "android_app", "User-Agent": APP_UA,
            "X-Sign": _hmac_sha256_hex(_BUILTIN_SIGN_KEY, sd),
            "X-Device-Pub": x_pub,
        }
        try:
            r = _SESS.get(base + path, headers=headers, timeout=15, verify=False)
            j = r.json()
        except Exception as e:
            print("[四叶草] 握手失败: %s" % str(e)[:80])
            return False
        data = j.get("data") or {}
        if j.get("code") == 200 and data.get("session_key_mode") == "ecdh" \
                and data.get("ecdh_pub") and data.get("session_key"):
            try:
                srv_der = base64.b64decode(data["ecdh_pub"])
                srv_raw = srv_der[-65:]
                secret = _ecdh_shared(priv, srv_raw)
                wrap = hashlib.sha256(secret + b"MiniVideo|ecdh|v1").digest()[:16]
                session_b64 = _aesgcm_dec(wrap, data["session_key"]).decode("utf-8").strip()
                session_key = base64.b64decode(session_b64)
                if len(session_key) != 16:
                    raise ValueError("bad session len")
                sess = {"device_id": device_id, "session": session_b64,
                        "expiresAt": int(time.time()) + 6 * 86400}
            except Exception as e:
                print("[四叶草] ECDH 解包失败: %s" % str(e)[:80])
                return False
        elif j.get("code") == 200 and data.get("session_key_mode") == "none" \
                and not data.get("ecdh_pub"):
            # 实测：明文模式拿到的会话调业务接口会报 403“会话密钥失效”，
            # 必须走 ECDH 握手，这里直接按失败处理，不浪费一次业务请求。
            print("[四叶草] 服务端只给了明文模式，无法建立可用会话")
            return False
        else:
            print("[四叶草] 握手返回异常: %s" % str(data.get("session_key_mode"))[:40])
            if not fresh:
                return _bootstrap(fresh=True)
            return False
    try:
        _STATE["sess_key"] = base64.b64decode(sess["session"])
        _STATE["sign_key"] = _hmac_sha256_buf(_STATE["sess_key"], b"MiniVideo|sign|v1")
        _STATE["sess"] = sess
        return True
    except Exception:
        return False


def _ensure():
    if _STATE.get("sign_key") and _STATE.get("sess_key"):
        return True
    sess = _STATE.get("sess")
    if sess and sess.get("session"):
        try:
            _STATE["sess_key"] = base64.b64decode(sess["session"])
            _STATE["sign_key"] = _hmac_sha256_buf(_STATE["sess_key"], b"MiniVideo|sign|v1")
            return True
        except Exception:
            pass
    return _bootstrap()


def _rebuild(tries=4, min_gap=2.0):
    with _LOCK:
        _STATE["sess"] = None
        _STATE["sign_key"] = None
        _STATE["sess_key"] = None
    gap = time.time() - _STATE.get("last_rebuild", 0)
    if gap < min_gap:
        time.sleep(min_gap - gap)
    for i in range(tries):
        if _bootstrap(fresh=True):
            _STATE["last_rebuild"] = time.time()
            return True
        time.sleep(1 + i * 1.5)
    return False


def _build_headers(path, query, body_hash):
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex
    device_id = _STATE["sess"]["device_id"]
    sd = "|".join([ts, nonce, device_id, path, query, body_hash])
    return {
        "X-TS": ts, "X-Nonce": nonce, "X-Device-Id": device_id,
        "X-Client-Type": "android_app", "User-Agent": APP_UA,
        "X-Sign": _hmac_sha256_hex(_STATE["sign_key"], sd),
    }


def _dec_data(data):
    if isinstance(data, str) and _STATE.get("sess_key"):
        try:
            return json.loads(_aesgcm_dec(_STATE["sess_key"], data).decode("utf-8"))
        except Exception:
            pass
    return data


def _api(method, path, params=None, body=None, _retry=True):
    if not _ensure():
        raise RuntimeError("session bootstrap failed")
    from urllib.parse import urlencode
    base = _get_base()
    query = ""
    sign_path = "/api" + path
    url = base + sign_path
    if params:
        query = urlencode(params)
        url += "?" + query
    try:
        if body is not None:
            raw_json = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
            bh = hashlib.sha256(raw_json).hexdigest()
            data = json.dumps({"encrypted": True,
                               "data": _aesgcm_enc(_STATE["sess_key"], raw_json)},
                              separators=(",", ":"), ensure_ascii=False)
            headers = _build_headers(sign_path, query, bh)
            headers["X-Body-Hash"] = bh
            headers["X-Encrypt"] = "1"
            headers["Content-Type"] = "application/json; charset=utf-8"
            r = _SESS.post(url, data=data.encode("utf-8"), headers=headers,
                           timeout=20, verify=False)
        else:
            headers = _build_headers(sign_path, query, "")
            r = _SESS.get(url, headers=headers, timeout=20, verify=False)
    except requests.exceptions.RequestException as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status == 429 and _retry and sign_path.endswith("/player/parse"):
            time.sleep(2.5)
            if _rebuild():
                return _api(method, path, params, body, False)
        raise
    try:
        j = r.json()
    except Exception:
        raise RuntimeError("bad json %s" % path)
    if isinstance(j, dict) and j.get("code") is not None and j.get("code") != 200:
        msg = str(j.get("message") or j.get("msg") or "")
        if j.get("code") == 403 and _retry and (
                "会话密钥" in msg or "签名" in msg or "sign" in msg.lower()):
            with _LOCK:
                _STATE["sess"] = None
                _STATE["sign_key"] = None
                _STATE["sess_key"] = None
            if _bootstrap(fresh=True):
                return _api(method, path, params, body, False)
        if j.get("code") == 429 and _retry and sign_path.endswith("/player/parse"):
            time.sleep(2.5)
            if _rebuild():
                return _api(method, path, params, body, False)
        raise RuntimeError("api %s %s %s" % (j.get("code"), msg, path))
    result = _dec_data(j.get("data") if isinstance(j, dict) and "data" in j else j)
    if isinstance(result, dict) and sorted(result.keys()) == ["code", "data", "message"]:
        if result.get("code") is not None and result.get("code") != 200:
            raise RuntimeError("api inner %s %s %s" % (
                result.get("code"), result.get("message") or "", path))
        result = _dec_data(result.get("data"))
    return result


def _g(path, params=None):
    return _api("GET", path, params)


def _app_config():
    if _STATE.get("app_cfg") and time.time() - _STATE.get("app_cfg_ts", 0) < 30 * 60:
        return _STATE["app_cfg"]
    try:
        d = _g("/app/config")
        if d and isinstance(d, dict):
            _STATE["app_cfg"] = d
            _STATE["app_cfg_ts"] = time.time()
            return d
    except Exception as e:
        print("[四叶草] appConfig 失败: %s" % str(e)[:80])
    return _STATE.get("app_cfg") or {}


def _get_lines():
    if _STATE.get("lines") and time.time() - _STATE.get("lines_ts", 0) < 30 * 60:
        return _STATE["lines"]
    try:
        d = _g("/player/sources")
        arr = []
        if isinstance(d, list):
            arr = d
        elif isinstance(d, dict) and isinstance(d.get("data"), list):
            arr = d["data"]
        if arr:
            m = {}
            for x in arr:
                key = str(x.get("from_key") or x.get("source_code") or "")
                if not key:
                    continue
                try:
                    pt = int(x.get("parse_type") or 1)
                except Exception:
                    pt = 1
                m[key] = {
                    "id": x.get("id"),
                    "from_key": key,
                    "display_name": x.get("display_name") or x.get("player_name") or key,
                    "parse": str(x.get("parse") or ""),
                    "parse_type": pt,
                    "parse_url": str(x.get("parse_url") or ""),
                    "backup_parse_urls": x.get("backup_parse_urls") or "",
                    "headers": _parse_headers(x.get("headers")),
                    "user_agent": str(x.get("user_agent") or ""),
                    "link_features": x.get("link_features"),
                    "player_engine": x.get("player_engine") or "exo",
                    "sort_order": int(x.get("sort_order") or 0),
                    "timeout": int(x.get("timeout") or 0),
                    "access_level": x.get("access_level") or "free",
                }
            _STATE["lines"] = m
            _STATE["lines_ts"] = time.time()
            return m
    except Exception as e:
        print("[四叶草] getLines 失败: %s" % str(e)[:80])
    return _STATE.get("lines") or {}


def _line_of(src):
    return (_STATE.get("lines") or {}).get(str(src))


def _vod(v):
    return {
        "vod_id": str(v.get("vod_id") or ""),
        "vod_name": str(v.get("vod_name") or ""),
        "vod_pic": str(v.get("vod_pic") or ""),
        "vod_remarks": str(v.get("vod_remarks") or ""),
        "vod_year": str(v.get("vod_year") or ""),
        "vod_area": str(v.get("vod_area") or ""),
        "vod_actor": str(v.get("vod_actor") or ""),
        "vod_content": str(v.get("vod_content") or "").strip(),
    }


# =====================================================================
# 播放解析
# =====================================================================
def _split_pid(papi, url, explicit):
    if explicit and re.fullmatch(r"[0-9a-fA-F]{32}", explicit or ""):
        return explicit, url
    papi = (papi or "").strip()
    if not papi:
        return "", ""
    url = (url or "").strip()
    if url and papi.endswith(url) and len(papi) > len(url):
        head = papi[:-len(url)].strip()
        if re.fullmatch(r"[0-9a-fA-F]{32}", head):
            return head, url
    m = re.match(r"^([0-9a-fA-F]{32})(.*)$", papi, re.S)
    if m:
        return m.group(1), (m.group(2).strip() or url)
    return "", papi


def _find_url(o):
    found = []

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and x.startswith("http"):
            found.append(x)

    walk(o)
    for u in found:
        if ".m3u8" in u or ".mp4" in u:
            return u
    return found[0] if found else ""


def _jpys_sign(params, key, t):
    d = "&".join("%s=%s" % (k, params[k]) for k in sorted(params))
    s = (d + "&" if d else "") + "key=" + key + "&t=" + str(t)
    return _sha1_hex(_md5_hex(s))


def _parse_jpys(url):
    m = re.match(r"^jp://(\d+)/(\d+)", str(url or ""))
    if not m:
        return {"url": "", "all": []}
    cfg = _app_config()
    key = cfg.get("jpys_key") or JPYS_KEY_FALLBACK
    base = str(cfg.get("jpys_base") or JPYS_BASE_FALLBACK).rstrip("/")
    try:
        from urllib.parse import urlparse, urlunparse
        u = urlparse(base)
        if not (u.hostname or "").startswith("m."):
            u = u._replace(netloc="m." + u.netloc)
            base = urlunparse(u)
    except Exception:
        pass
    params = {"clientType": 3, "id": m.group(1), "nid": m.group(2)}
    t = int(time.time() * 1000)
    headers = {
        "sign": _jpys_sign(params, key, t),
        "t": str(t),
        "deviceId": str(uuid.uuid4()),
        "authorization": "",
        "client-type": "3",
        "Content-Type": "application/json",
        "Referer": base + "/",
        "User-Agent": JPYS_UA,
    }
    cands = [base + "/api/mw-movie/anonymous/v2/video/episode/url",
             base + "/mw-movie/anonymous/v2/video/episode/url"]
    for api_url in cands:
        try:
            r = _SESS.get(api_url, params=params, headers=headers, timeout=15, verify=False)
            j = r.json()
            lst = ((j.get("data") or {}).get("list")) or []
            playable = [x for x in lst if x and str(x.get("url") or "").startswith("http")]

            def _free(x):
                return 1 if (x.get("needLogin") is False or x.get("flag") is True) else 0

            playable.sort(key=lambda x: (_free(x), int(x.get("resolution") or 0)),
                          reverse=True)
            if playable:
                return {
                    "url": playable[0]["url"],
                    "all": [{"name": x.get("resolutionName") or ("%sp" % x.get("resolution")),
                             "resolution": x.get("resolution"), "url": x.get("url"),
                             "needLogin": bool(x.get("needLogin"))} for x in playable],
                }
            if j.get("code") and j.get("code") != 200:
                print("[四叶草] jpys api: %s %s" % (j.get("code"), j.get("msg")))
        except Exception as e:
            print("[四叶草] jpys 请求失败: %s" % str(e)[:80])
    return {"url": "", "all": []}


def _parse_by_pid(pid, url, token, src):
    ck = "syc_play_" + hashlib.md5(("%s|%s" % (pid, url)).encode("utf-8")).hexdigest()
    hit = _PARSE_CACHE.get(ck)
    if hit and hit[0] and hit[1] > time.time() - 180:
        return hit[0]
    gap = time.time() - _STATE.get("last_parse", 0)
    if gap < 1.6:
        time.sleep(1.6 - gap)
    body = {"parse_api": pid, "url": url}
    if token:
        body["token"] = token
    try:
        d = _api("POST", "/player/parse", None, body)
    except Exception as e:
        print("[四叶草] player parse 失败: %s" % str(e)[:80])
        return ""
    _STATE["last_parse"] = time.time()
    real = ""
    if d and isinstance(d, dict):
        real = str(d.get("url") or d.get("proxy_url") or "").strip()
        if not real.startswith("http"):
            real = _find_url(d)
    if real and real.startswith("http"):
        _PARSE_CACHE[ck] = (real, time.time())
        return real
    return ""


def _parse_by_url(jiexi, url):
    try:
        from urllib.parse import quote
        base = jiexi
        if url and jiexi.endswith(url):
            base = jiexi[:-len(url)]
        sep = "&" if "?" in base else "?"
        tail = "" if (base.endswith("=") or base.endswith("&") or base.endswith("?")) \
            else sep + "url="
        jurl = base + tail + quote(url, safe="-_.!~*'()")
        r = _SESS.get(jurl, headers={"User-Agent": APP_UA, "Referer": base},
                      timeout=20, verify=False)
        try:
            return _find_url(r.json())
        except Exception:
            m = re.search(r"https?://[^\s\"'<>\\]+?\.(?:m3u8|mp4)[^\s\"'<>\\]*", r.text)
            return m.group(0) if m else ""
    except Exception as e:
        print("[四叶草] 第三方解析失败: %s" % str(e)[:80])
        return ""


def _play(url, extra_headers=None, ua=None, referer=None):
    h = dict(extra_headers or {})
    h.setdefault("User-Agent", ua or APP_UA)
    if "Referer" not in h and "referer" not in h:
        h["Referer"] = referer or _origin(url)
    return {"parse": 0, "playUrl": "", "url": url, "header": h}


def _play_episode(flag, pid):
    blob = None
    s = str(pid or "").strip()
    # OK影视传来的选集 id 可能是 "1$<b64>"、"<b64>" 或裸链接，先剥掉“集数$”前缀
    cand = s
    if "$" in s:
        cand = s.split("$", 1)[1].strip() or s
    try:
        blob = json.loads(_ub64decode(cand).decode("utf-8"))
        if not isinstance(blob, dict):
            blob = None
    except Exception:
        blob = None
    if blob is None:
        blob = {"u": s, "p": "", "t": "", "s": flag}
    url = str(blob.get("u") or "").strip()
    if url.startswith("$原版$"):
        url = url[4:].strip()
    papi = str(blob.get("p") or "").strip()
    token = str(blob.get("t") or "").strip()
    purl2 = str(blob.get("pu") or "").strip()
    src = blob.get("s") or flag
    try:
        parse_type = int(blob.get("pt") or 1)
    except Exception:
        parse_type = 1
    headers = blob.get("ph") if isinstance(blob.get("ph"), dict) else {}
    ua = str(blob.get("ua") or "")

    # 1) 真·直链
    if url.startswith("http") and _is_media(url):
        return _play(url, headers, ua)
    # 2) parse_type=2 / jp:// —— jpys 独立解析
    if parse_type == 2 or url.startswith("jp://") or blob.get("pi") == "jp://":
        jr = _parse_jpys(url)
        if jr.get("url"):
            h = dict(headers)
            h.setdefault("Referer", "https://y2s52n7.com/")
            return _play(jr["url"], h, ua)
    # 3) APP 自有解析 /api/player/parse
    pid_val, target = _split_pid(papi, url, blob.get("pi"))
    target2 = purl2 or target or url
    if pid_val:
        real = _parse_by_pid(pid_val, target2, token, src)
        if real:
            return _play(real, headers, ua)
    # 4) parse 值本身是完整 URL 的第三方解析
    if papi.startswith("http"):
        real = _parse_by_url(papi, url or target2)
        if real:
            return _play(real, headers, ua)
    # 5) 兜底：交给壳子解析（网页型 URL）
    h = dict(headers)
    h.setdefault("User-Agent", ua or APP_UA)
    return {"parse": 1, "playUrl": "", "url": url, "header": h}


# =====================================================================
# TVBox 壳接口
# =====================================================================
class Spider(SpiderBase):
    name = "四叶草短剧"

    def getName(self):
        return "四叶草短剧"

    # 按上次橙子修复验证过的写法：明确关掉嗅探/手动检查，让 OK影视
    # 一律走直链播放，不要对返回的播放地址再做嗅探解析
    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        self.extend = extend or ""
        try:
            _ensure()
        except Exception:
            pass

    # ---------------- 数据 ----------------
    def _recommend_vods(self):
        try:
            rec = _g("/videos/recommend") or {}
            videos = []
            for grp in (rec.get("groups") or []):
                videos.extend(grp.get("videos") or [])
            return [_vod(v) for v in videos]
        except Exception as e:
            print("[四叶草] homeVideo 失败: %s" % str(e)[:80])
            return []

    # ---------------- 壳接口 ----------------
    def homeContent(self, filter):
        try:
            _get_lines()
        except Exception:
            pass
        try:
            _app_config()
        except Exception:
            pass
        try:
            cats = _g("/videos/categories") or []
            classes = [{"type_id": str(c.get("type_id")), "type_name": c.get("type_name")}
                       for c in cats if c.get("type_id") is not None]
        except Exception as e:
            print("[四叶草] homeContent 失败: %s" % str(e)[:80])
            classes = [{"type_id": "27", "type_name": "短剧"}]
        if not classes:
            classes = [{"type_id": "27", "type_name": "短剧"}]
        vods = self._recommend_vods()
        return {"class": classes, "filters": {}, "list": vods,
                "page": 1, "pagecount": 1, "limit": 20, "total": len(vods)}

    def homeVideoContent(self):
        vods = self._recommend_vods()
        return {"list": vods, "page": 1, "pagecount": 1}

    def categoryContent(self, tid, pg, filter, extend):
        page = 1
        try:
            page = int(pg) or 1
        except Exception:
            page = 1
        try:
            d = _g("/videos/list", {"type_id": int(tid), "page": page, "page_size": 20}) or {}
            lst = d.get("list") or []
            total = int(d.get("total") or 0)
            tp = int(d.get("total_pages") or (total and (total + 19) // 20 or 0))
            return {"list": [_vod(v) for v in lst], "page": page,
                    "pagecount": tp, "limit": 20, "total": total}
        except Exception as e:
            print("[四叶草] categoryContent 失败: %s" % str(e)[:80])
            return {"list": [], "page": page, "pagecount": 0, "limit": 0, "total": 0}

    def detailContent(self, ids):
        try:
            _get_lines()
        except Exception:
            pass
        try:
            _app_config()
        except Exception:
            pass
        ids_arr = ids if isinstance(ids, list) else [ids]
        result = {"list": []}
        for vid in ids_arr:
            try:
                from urllib.parse import quote
                d = _g("/videos/detail/%s" % quote(str(vid), safe="-_.!~*'()")) or {}
            except Exception as e:
                print("[四叶草] detailContent 失败: %s" % str(e)[:80])
                continue
            v = {
                "vod_id": str(d.get("vod_id") or vid),
                "vod_name": str(d.get("vod_name") or ""),
                "vod_pic": str(d.get("vod_pic") or ""),
                "vod_year": str(d.get("vod_year") or ""),
                "vod_area": str(d.get("vod_area") or ""),
                "vod_remarks": str(d.get("vod_remarks") or ""),
                "vod_actor": str(d.get("vod_actor") or ""),
                "vod_director": str(d.get("vod_director") or ""),
                "vod_content": str(d.get("vod_content") or "").strip(),
                "vod_play_from": "",
                "vod_play_url": "",
            }
            froms, urls = [], []
            for ps in (d.get("play_sources") or []):
                src = str(ps.get("source") or "默认")
                pi = ps.get("player_info") or {}
                reg = _line_of(src) or {}
                eps = []
                for ep in (ps.get("episodes") or []):
                    name = str(ep.get("name") or "").strip()
                    if not name:
                        continue
                    papi = str(ep.get("parse_api_url") or "")
                    if re.match(r"^(jp://){2,}", papi):
                        papi = re.sub(r"^(jp://)+", "jp://", papi)
                    blob = {
                        "s": src,
                        "u": str(ep.get("url") or ""),
                        "p": papi,
                        "t": str(ep.get("token") or ""),
                        "pu": str(ep.get("parse_url") or ""),
                        "pt": str(pi.get("parse_type") or ep.get("parse_type")
                                or reg.get("parse_type") or ""),
                        "pi": str(pi.get("parse") or reg.get("parse") or ""),
                        "ph": _parse_headers(pi.get("headers") if pi.get("headers") is not None
                                            else (reg.get("headers") or {})),
                        "ua": str(pi.get("user_agent") or reg.get("user_agent") or ""),
                        "lf": pi.get("link_features") if pi.get("link_features") is not None
                        else reg.get("link_features"),
                    }
                    eps.append("%s$%s" % (name, _ub64encode(json.dumps(
                        blob, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))))
                if eps:
                    froms.append(src)
                    urls.append("#".join(eps))
            if froms:
                v["vod_play_from"] = "$$$".join(froms)
                v["vod_play_url"] = "$$$".join(urls)
            result["list"].append(v)
        return result

    def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg) or 1
        except Exception:
            page = 1
        try:
            d = _g("/videos/search", {"keyword": key, "page": page, "page_size": 20}) or {}
            if isinstance(d, list):
                lst = d
            else:
                lst = d.get("list") or []
            return {"list": [_vod(v) for v in lst]}
        except Exception as e:
            print("[四叶草] searchContent 失败: %s" % str(e)[:80])
            return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        try:
            return _play_episode(flag or "", id)
        except Exception as e:
            print("[四叶草] playerContent 失败: %s" % str(e)[:80])
            return {"parse": 1, "playUrl": "", "url": str(id or ""),
                    "header": {"User-Agent": APP_UA}}
