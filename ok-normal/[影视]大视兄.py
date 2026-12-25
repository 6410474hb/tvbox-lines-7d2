# -*- coding: utf-8 -*-
"""
大视兄 —— TVBox Python 插件（base.spider.Spider）

从 niuma.jar 的 com.github.catvod.spider.DaShiXiong 还原协议后重写，
纯标准库实现，不依赖 requests / pycryptodome / JAR。

协议要点（全部来自反编译核对）：
  1. 请求：JSON {method, data(+token:"")，csrf:毫秒时间戳} -> AES-128-CBC(PKCS5)
     密钥 = md5("<build-time>^~!@#[-<pk-id>")，16 字节随机 IV 前置，整体 base64url 去填充
  2. 响应：以 { / [ 开头就是明文 JSON；否则是 RSA-1024 密文（CRT 解密 + PKCS#1 v1.5）
  3. 接口只有三件事：search（含分类，text=" " 即无关键词）、video_detail、secret_parse_api_url
  4. 播放：线路自带的 parse_api / extra_parse_api 里挑最多 3 个去还原真实地址

放法同 幕启星河.py：丢进插件 python 目录，站点 api 指向本文件。
可选 init 参数（站点 ext，JSON）：
    {"resolve": false}       播放时不做二次解析，直接把原始地址交给播放器
    {"host": "http://x.x"}   上游换域名/换镜像时覆盖
    {"path": "/ndsx.php/v7/logs"}
    {"cache": 600}           详情缓存秒数
"""

import base64
import hashlib
import http.client
import json
import os
import re
import ssl
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urljoin, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:                                   # 本地调试用的占位基类
    class BaseSpider(object):
        def __init__(self, *args, **kwargs):
            pass


# ---------------------------------------------------------------------------
# 第一部分：AES-128-CBC（与 cryptography 逐字节对齐验证过）
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# 第二部分：协议实现（AES-128-CBC 请求 + RSA-1024 CRT 响应）
# ---------------------------------------------------------------------------

BASE_URL = "http://app2.dsx.ac"
API_PATH = "/ndsx.php/v7/logs"
BUILD_TIME = "1791855838435"
PKG_ID = "com.zyx.cheyong"
APP_VERSION = "2.0.0"
VERSION_NUMBER = "220"
PLATFORM_LABEL = "ios"
PLATFORM_VERSION = "Version 27.2 (Build 24B5110a)"
UA = "Dart/3.13 (dart:io)"

# AES 密钥 = md5("<build-time>^~!@#[-<pk-id>")，直接当作 16 字节 key
AES_KEY = hashlib.md5(("%s^~!@#[-%s" % (BUILD_TIME, PKG_ID)).encode("utf-8")).digest()

# 响应里的 RSA 私钥（CRT 参数，decompile 自 DaShiXiong.rsaDecrypt）
_RSA_P = int("fbc7ab9d75533e39971e41b554990a57149ea3d115298d9d17630138a40f3153"
             "39b7a69c6254dde2ffed520f5ad8c48fd2ef18ffd6c97ea0ca8d7329cf0146d5", 16)
_RSA_Q = int("f36bda059d298c1cf92fae597fcccc5ccb715e3935b485cb4185d20c6c19a324"
             "9ca195f4e604ebf1c26f08f75174e72764499d722ee2e10232f16e3aacd9f0fb", 16)
_RSA_DP = int("7f28e1d0bd6f944eabb6d942c67e208dc85932ad273dfc4aa984141ad228e625"
              "7d51f670a6ecebbf78b81828af1e296fe5fd61a7dc87994f85dd189bb5f3941d", 16)
_RSA_DQ = int("6d86a9a2bd0464b6e4a83f9aa596509db02c6268fb712e8236093069c67a029e"
              "069bee0d333223b7b3f4a1e42612a3af65c079c756b15eecce5f3369d33c7ce1", 16)
_RSA_QI = int("88911352f605c0254a3464d8333520eefdd06e5a985c1f88873714dfbb0764e9f"
              "a6b8e95e5e24369d6af22fb849a8c491d64f26e2fb566437b2de514838ca50b", 16)
_RSA_BLOCK = 128                       # 1024 位模数，一个密文块 128 字节


class DsxError(Exception):
    """接口层错误，消息会直接展示给用户。"""


def _b64u(data):
    return base64.b64encode(data).decode("ascii").replace("+", "-").replace("/", "_").replace("=", "")


def _b64u_decode(text):
    """对应 DaShiXiong.b64UrlDecode：去空白、换回标准表、补 padding。"""
    value = re.sub(r"\s+", "", text or "").replace("-", "+").replace("_", "/")
    remain = len(value) % 4
    if remain == 1:
        raise DsxError("响应不是合法 base64")
    if remain:
        value += "=" * (4 - remain)
    try:
        return base64.b64decode(value)
    except Exception:
        raise DsxError("响应不是合法 base64")


def rsa_decrypt(text):
    """RSA-1024 + PKCS#1 v1.5，用 CRT 分块解密（每块 128 字节）。"""
    raw = _b64u_decode(text)
    if not raw or len(raw) % _RSA_BLOCK:
        raise DsxError("响应密文长度异常（%d 字节，非 %d 的整数倍）" % (len(raw), _RSA_BLOCK))
    out = bytearray()
    for offset in range(0, len(raw), _RSA_BLOCK):
        block = raw[offset:offset + _RSA_BLOCK]
        cipher = int.from_bytes(block, "big")
        m1 = pow(cipher, _RSA_DP, _RSA_P)
        m2 = pow(cipher, _RSA_DQ, _RSA_Q)
        h = (_RSA_QI * ((m1 - m2) % _RSA_P)) % _RSA_P
        plain = (m2 + _RSA_Q * h).to_bytes(_RSA_BLOCK, "big")
        if plain[0] != 0 or plain[1] not in (1, 2):
            raise DsxError("RSA 填充校验失败")
        end = plain.find(b"\x00", 2)
        if end < 10:
            raise DsxError("RSA 填充过短")
        out += plain[end + 1:]
    try:
        return out.decode("utf-8")
    except UnicodeDecodeError:
        return out.decode("utf-8", "replace")


def request_body(method, data):
    """把 JSON 包成 AES-128-CBC 密文：base64url(iv + cipher)。"""
    payload = dict(data or {})
    payload["token"] = ""
    plain = json.dumps({"method": method, "data": payload, "csrf": _now_ms()},
                       separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    iv = os.urandom(16)
    return _b64u(iv + aes_cbc_encrypt(AES_KEY, iv, plain)[16:])


def _now_ms():
    return int(time.time() * 1000)


def _url_encode(text):
    """DaShiXiong.urlEncode：只保留字母数字和 -_.!~*'()，其余 %XX 大写。"""
    out = []
    for byte in text.encode("utf-8"):
        char = chr(byte)
        if char.isalnum() and byte < 128 or char in "-_.!~*'()":
            out.append(char)
        else:
            out.append("%%%02X" % byte)
    return "".join(out)


def _playable(client, url, headers=None, timeout=6):
    """粗略判断地址是否真能播：4xx/5xx 判死，其余放行（避免误杀慢线路）。"""
    if not url:
        return False
    if not url.lower().startswith("http"):
        return False
    try:
        status, ctype, chunk = client.peek(url, timeout=timeout, headers=headers)
    except Exception:
        return True
    if status >= 400:
        return False
    if "video" in ctype:
        return True
    if url.lower().split("?")[0].endswith((".mp4", ".flv", ".mp3")):
        return True
    if chunk.lstrip()[:7] == b"#EXTM3U":
        return True
    if chunk.lstrip().lower().startswith(b"<html") or chunk.lstrip().lower().startswith(b"<!doctype"):
        return False
    return True


def _is_video_url(url):
    if not url:
        return False
    return bool(re.search(r"\.(m3u8|mp4|mkv|mov|flv|avi|ts)([?#].*)?$", url, re.I))


def _extract_play_url(node, depth=0):
    """在解析接口的返回里递归找可播放地址（对应 extractPlayUrl）。"""
    if depth > 8 or node is None:
        return ""
    if isinstance(node, str):
        return node if node.startswith("http") else ""
    if isinstance(node, list):
        for item in node:
            found = _extract_play_url(item, depth + 1)
            if found:
                return found
        return ""
    if isinstance(node, dict):
        if "code" in node:
            try:
                code = int(str(node.get("code", "-1")))
            except (TypeError, ValueError):
                code = -1
            if code not in (1, 200):
                return ""
        url = str(node.get("url") or "")
        if url.startswith("http"):
            return url
        inner = node.get("data")
        if inner is not None and inner is not node:
            return _extract_play_url(inner, depth + 1)
    return ""


class DsxClient(object):
    """一个极薄的 HTTP 客户端，每次请求新建连接（避免连接复用被打成假 404）。"""

    def __init__(self, host=BASE_URL, path=API_PATH, timeout=12):
        self.host = (host or BASE_URL).rstrip("/")
        self.path = path or API_PATH
        self.timeout = timeout

    # ---- 底层 ----
    def _post(self, body, headers=None):
        url = self.host + self.path
        parts = urlsplit(url)
        host = parts.hostname
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path + (("?" + parts.query) if parts.query else "")
        if parts.scheme == "https":
            conn = http.client.HTTPSConnection(host, port, timeout=self.timeout,
                                              context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=self.timeout)
        try:
            conn.request("POST", path, body, headers or self._headers())
            response = conn.getresponse()
            raw = response.read()
            status = response.status
        finally:
            try:
                conn.close()
            except Exception:
                pass
        if status < 200 or status >= 300:
            raise DsxError("HTTP %s" % status)
        return raw.decode("utf-8", "replace").strip()

    @staticmethod
    def _headers():
        return {
            "User-Agent": UA,
            "Content-Type": "text/plain",
            "version": APP_VERSION,
            "version-number": VERSION_NUMBER,
            "pk-id": PKG_ID,
            "build-time": BUILD_TIME,
            "platform": PLATFORM_LABEL,
            "platform-version": PLATFORM_VERSION,
        }

    # ---- 接口 ----
    def api(self, method, data=None):
        text = self._post(request_body(method, data))
        if not text:
            raise DsxError("接口返回空内容")
        if text[0] in "{[":
            try:
                result = json.loads(text)
            except ValueError:
                raise DsxError("接口返回的 JSON 无法解析")
        else:
            try:
                result = json.loads(rsa_decrypt(text))
            except DsxError as error:
                snippet = text[:30].replace("\n", " ")
                raise DsxError("%s（响应开头 %s…）—— 多半是上游加了验证/拦截页，"
                               "换网络或换镜像地址再试" % (error, snippet))
            except ValueError:
                raise DsxError("RSA 解密后的内容不是 JSON")
        if not isinstance(result, dict):
            raise DsxError("接口返回格式异常")
        if int(result.get("code", -1) or -1) != 1:
            message = result.get("msg") or result.get("message") or ("code=%s" % result.get("code"))
            raise DsxError("接口拒绝：%s" % message)
        return result

    def search(self, keyword, page=1, tid=""):
        data = {"text": keyword, "pg": max(1, int(page))}
        if tid:
            data["tid"] = tid
        payload = self.api("search", data).get("data")
        return payload if isinstance(payload, list) else []

    def detail(self, vod_id):
        payload = self.api("video_detail", {
            "id": str(vod_id), "sign_md5": "", "apk_path": "", "apk_length": 0,
        }).get("data")
        if not isinstance(payload, dict):
            return {}
        info = payload.get("vod_info")
        if not isinstance(info, dict):
            return {}
        return parse_detail(info, str(vod_id))

    def secret_parse(self, url, player_code):
        payload = self.api("secret_parse_api_url",
                           {"url": url, "player_code": player_code or ""}).get("data")
        return _extract_play_url(payload)

    def peek(self, url, timeout=6, headers=None, hop=0):
        """只取前 1KB 探活，自动跟 302（m3u8 常被跳一次），不下载整个文件。"""
        parts = urlsplit(url)
        host = parts.hostname
        if not host:
            return 0, "", b""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path + (("?" + parts.query) if parts.query else "/")
        if parts.scheme == "https":
            conn = http.client.HTTPSConnection(host, port, timeout=timeout,
                                              context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        merged = {"User-Agent": UA, "Range": "bytes=0-1023"}
        merged.update(headers or {})
        try:
            conn.request("GET", path, headers=merged)
            response = conn.getresponse()
            status = response.status
            location = response.getheader("Location") or ""
            ctype = (response.getheader("Content-Type") or "").lower()
            chunk = response.read(1024)
        finally:
            try:
                conn.close()
            except Exception:
                pass
        if status in (301, 302, 303, 307, 308) and location and hop < 3:
            nxt = urljoin(url, location)
            if nxt.startswith("http"):
                return self.peek(nxt, timeout=timeout, headers=headers, hop=hop + 1)
        return status, ctype, chunk

    def fetch_text(self, url, timeout=8, headers=None):
        parts = urlsplit(url)
        host = parts.hostname
        if not host:
            raise DsxError("解析地址无效")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        path = parts.path + (("?" + parts.query) if parts.query else "/")
        if parts.scheme == "https":
            conn = http.client.HTTPSConnection(host, port, timeout=timeout,
                                              context=ssl._create_unverified_context())
        else:
            conn = http.client.HTTPConnection(host, port, timeout=timeout)
        try:
            merged = {"User-Agent": UA}
            merged.update(headers or {})
            conn.request("GET", path, headers=merged)
            response = conn.getresponse()
            return response.read().decode("utf-8", "replace")
        finally:
            try:
                conn.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 第三部分：解析与播放地址还原
# ---------------------------------------------------------------------------

CATEGORIES = [("1", "电影"), ("2", "电视剧"), ("3", "综艺"), ("4", "动漫")]
CACHE_TTL = 600


def parse_vod(obj):
    """对应 toVod：只要 id 和名字，备注优先 vod_remarks，其次 vod_year。"""
    if not isinstance(obj, dict):
        return None
    vod_id = str(obj.get("vod_id") or "").strip()
    vod_name = str(obj.get("vod_name") or "").strip()
    if not vod_id or not vod_name:
        return None
    remarks = str(obj.get("vod_remarks") or "").strip() or str(obj.get("vod_year") or "").strip()
    return {
        "vod_id": vod_id,
        "vod_name": vod_name,
        "vod_pic": str(obj.get("vod_pic") or ""),
        "vod_remarks": remarks,
        "vod_year": str(obj.get("vod_year") or ""),
        "vod_area": str(obj.get("vod_area") or ""),
    }


def _parse_headers(text):
    """线路里的 headers 是 "K: V" 多行文本，交给播放器一并带上。"""
    out = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" in line:
            key, _, value = line.partition(":")
            key, value = key.strip(), value.strip()
            if key:
                out[key] = value
    return out


def _clean_name(text):
    return re.sub(r"[$#]", "", str(text or "")).strip()


def parse_detail(info, fallback_id=""):
    """把 vod_info + vod_url_with_player 拆成统一结构。"""
    vod = {
        "vod_id": str(info.get("vod_id") or fallback_id),
        "vod_name": str(info.get("vod_name") or "").strip(),
        "vod_pic": str(info.get("vod_pic") or ""),
        "vod_actor": str(info.get("vod_actor") or ""),
        "vod_director": str(info.get("vod_director") or ""),
        "vod_content": str(info.get("vod_content") or ""),
        "vod_area": str(info.get("vod_area") or ""),
        "vod_year": str(info.get("vod_year") or ""),
        "vod_remarks": str(info.get("vod_remarks") or "").strip() or str(info.get("vod_state") or ""),
        "vod_class": str(info.get("vod_class") or info.get("vod_type") or ""),
        "vod_total": str(info.get("vod_total") or ""),
    }
    plays = []
    used = {}
    sources = info.get("vod_url_with_player")
    if isinstance(sources, list):
        for item in sources:
            if not isinstance(item, dict):
                continue
            code = str(item.get("code") or "").strip() or str(item.get("name") or "").strip() or "线路"
            title = _clean_name(item.get("name")) or code
            raw = str(item.get("url") or item.get("urls") or "").strip()
            if not raw:
                continue
            episodes = []
            for piece in raw.split("#"):
                piece = piece.strip()
                if not piece:
                    continue
                cut = piece.find("$")
                if cut >= 1:
                    label = piece[:cut].strip()
                    target = piece[cut + 1:].strip()
                    if label and target:
                        episodes.append((label, target))
                elif piece.startswith("http"):
                    episodes.append(("播放", piece))
            if not episodes:
                continue
            # 同名线路加 _2/_3 后缀，避免播放时张冠李戴
            if title in used:
                used[title] += 1
                title = "%s_%d" % (title, used[title])
            else:
                used[title] = 1
            meta = dict(item)
            meta["_src_code"] = code
            plays.append({
                "flag": title,
                "code": code,
                "episodes": episodes,
                "parse_api": str(item.get("parse_api") or ""),
                "extra_parse_api": str(item.get("extra_parse_api") or ""),
                "parse_secret": bool(item.get("parse_secret")),
                "headers": _parse_headers(item.get("headers")),
                "raw": meta,
            })
    vod["plays"] = plays
    return vod


def resolve_via_parse(client, play, play_url, limit=3):
    """按线路自带的 parse_api / extra_parse_api 逐个试，最多 3 个。"""
    if not play_url:
        return ""
    if _is_video_url(play_url):
        return play_url
    encoded = _url_encode(play_url)
    targets = []
    for chunk in ("%s\n%s" % (play.get("parse_api", ""), play.get("extra_parse_api", ""))).split("\n"):
        chunk = chunk.strip()
        if not chunk or not chunk.startswith("http") or chunk in targets:
            continue
        targets.append(chunk.replace("{url}", encoded) if "{url}" in chunk else chunk + encoded)
        if len(targets) >= limit:
            break
    for target in targets:
        try:
            text = client.fetch_text(target, headers=play.get("headers")).strip()
        except Exception:
            continue
        if not text:
            continue
        if text.startswith("http"):
            return text
        if text[0] in "{[":
            try:
                found = _extract_play_url(json.loads(text))
            except ValueError:
                found = ""
        else:
            try:
                found = _extract_play_url(json.loads(rsa_decrypt(text)))
            except Exception:
                found = ""
        if found:
            return found
    return ""


# ---------------------------------------------------------------------------
# 第四部分：TVBox 插件接口（与 base.spider.Spider 对齐）
# ---------------------------------------------------------------------------

def _number(value, default=0):
    try:
        return int(str(value).strip())
    except Exception:
        return default


def _label(text):
    return re.sub(r"[$\r\n\t]", " ", str(text or "")).strip() or "线路"


def pack_episode(vod_id, flag, index):
    raw = json.dumps([str(vod_id), str(flag), int(index)], separators=(",", ":"))
    return "dsx:" + base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def unpack_episode(value):
    raw = str(value or "")
    if not raw.startswith("dsx:"):
        raise DsxError("剧集参数无效")
    body = raw[4:]
    try:
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)).decode("utf-8"))
    except Exception:
        raise DsxError("剧集参数损坏")
    if not isinstance(data, list) or len(data) != 3:
        raise DsxError("剧集参数格式错误")
    index = _number(data[2], -1)
    if index < 0:
        raise DsxError("剧集序号错误")
    return str(data[0]), str(data[1]), index


class Spider(BaseSpider):
    """大视兄 —— 从 niuma.jar 的 DaShiXiong 还原协议后重写的 TVBox Python 插件。"""

    def __init__(self, query_params=None, t4_api=False):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.query_params = query_params if isinstance(query_params, dict) else {}
        self.t4_api = bool(t4_api)
        self.extend = ""
        self.options = {}
        self.host = BASE_URL
        self.path = API_PATH
        self.resolve = True
        self.probe = True
        self.probe_budget = 5.0
        self.cache_ttl = CACHE_TTL
        self.last_error = ""
        self.lock = threading.RLock()
        self._client = None
        self._details = {}
        self._urls = {}
        self._unknown = {}
        self._resolved = set()

    # ---- 元信息 ----
    def getName(self):
        return "大视兄"

    def getDependence(self):
        return []

    def action(self, action):
        if action == "version":
            return "大视兄 1.0 / py-plugin / v7"
        if action == "status":
            return self.last_error
        return ""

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
        host = str(options.get("host") or BASE_URL).strip()
        self.host = host.rstrip("/") or BASE_URL
        self.path = str(options.get("path") or API_PATH).strip() or API_PATH
        self.resolve = options.get("resolve", True) is not False
        self.probe = options.get("probe", True) is not False
        self.probe_budget = max(0.5, float(options.get("budget", 5) or 5))
        self.cache_ttl = max(0, _number(options.get("cache"), CACHE_TTL))
        with self.lock:
            self._client = None
            self._details.clear()
            self._urls.clear()
            self._unknown.clear()
        return None

    # ---- 工具 ----
    def _fail(self, error):
        message = str(error or "").strip()
        self.last_error = message or "请求失败，请稍后重试"
        return self.last_error

    def client(self):
        with self.lock:
            if self._client is None:
                self._client = DsxClient(self.host, self.path)
            return self._client

    def _detail(self, vod_id):
        key = str(vod_id)
        with self.lock:
            hit = self._details.get(key)
            if hit and time.time() - hit[0] < self.cache_ttl:
                return hit[1]
        vod = self.client().detail(key)
        if vod:
            with self.lock:
                if len(self._details) >= 200:
                    self._details.clear()
                self._details[key] = (time.time(), vod)
        return vod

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

    @staticmethod
    def _classes():
        return [{"type_id": tid, "type_name": name} for tid, name in CATEGORIES]

    # ---- 首页 ----
    def homeContent(self, filter=False):
        result = {"class": self._classes(), "filters": {}, "list": []}
        try:
            rows = self.client().search(" ", 1, CATEGORIES[0][0])
            result["list"] = [item for item in (parse_vod(v) for v in rows) if item]
        except Exception as error:
            result["msg"] = self._fail(error)
        return result

    def homeVideoContent(self):
        try:
            rows = self.client().search(" ", 1, CATEGORIES[0][0])
            return {"list": [item for item in (parse_vod(v) for v in rows) if item]}
        except Exception as error:
            return {"list": [], "msg": self._fail(error)}

    # ---- 分类 ----
    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = max(1, _number(pg, 1))
        try:
            rows = self.client().search(" ", page, str(tid or "").strip())
            items = [item for item in (parse_vod(v) for v in rows) if item]
        except Exception as error:
            return {"list": [], "page": page, "pagecount": page, "limit": 20,
                    "total": 0, "msg": self._fail(error)}
        pagecount = page + 1 if len(items) >= 20 else page
        return {"list": items, "page": page, "pagecount": pagecount,
                "limit": 20, "total": pagecount * 20}

    # ---- 详情 ----
    def detailContent(self, ids):
        if isinstance(ids, (str, int)):
            ids = [ids]
        rows = []
        try:
            for raw in list(ids or [])[:20]:
                vod_id = str(raw or "").strip()
                if not vod_id:
                    continue
                vod = self._detail(vod_id)
                if not vod:
                    continue
                row = self._detail_row(vod)
                if row:
                    rows.append(row)
        except Exception as error:
            return {"list": rows, "msg": self._fail(error)}
        return {"list": rows}

    def _store_url(self, vod_id, flag, index, url):
        with self.lock:
            if len(self._urls) >= 500:
                self._urls.clear()
            self._urls[(str(vod_id), str(flag), int(index))] = (time.time(), url)

    def _cache_entry(self, vod_id, flag, index):
        """(是否已判定过, 地址)。地址为空表示判定为死线路。"""
        with self.lock:
            hit = self._urls.get((str(vod_id), str(flag), int(index)))
        if hit and time.time() - hit[0] < self.cache_ttl:
            return True, hit[1]
        return False, ""

    def _cached_url(self, vod_id, flag, index):
        return self._cache_entry(vod_id, flag, index)[1]

    def _probe_lines(self, vod_id, plays):
        """并行解析每条线路首集并探活：只隐藏「确认打不开」的线路。

        有总时长预算；超时没跑完的线路记为未知（保留，且两分钟内不再重试）。
        """
        client = self.client()
        timeout = min(5, max(2, self.probe_budget))

        def check(play):
            key = (str(vod_id), play["flag"], 0)
            known, cached = self._cache_entry(vod_id, play["flag"], 0)
            if known:
                return play, ("alive" if cached else "dead"), cached
            with self.lock:
                recent = self._unknown.get(key)
            if recent and time.time() - recent < 120:
                return play, "unknown", ""
            try:
                url = resolve_via_parse(client, play, play["episodes"][0][1])
                if url and not _playable(client, url, play.get("headers"), timeout):
                    url = ""
            except Exception:
                return play, "unknown", ""
            self._store_url(vod_id, play["flag"], 0, url or "")
            return play, ("alive" if url else "dead"), url

        verdict = {}
        pool = ThreadPoolExecutor(max_workers=min(8, len(plays)))
        try:
            jobs = {pool.submit(check, play): play for play in plays}
            deadline = time.time() + self.probe_budget
            for job in as_completed(jobs, timeout=max(1.0, self.probe_budget)):
                try:
                    play, state, _url = job.result()
                except Exception:
                    continue
                verdict[play["flag"]] = state
                if time.time() >= deadline:
                    break
        except Exception:
            pass
        finally:
            pool.shutdown(wait=False)

        with self.lock:
            for play in plays:
                if play["flag"] not in verdict:
                    self._unknown[(str(vod_id), play["flag"], 0)] = time.time()
        alive = [play for play in plays if verdict.get(play["flag"]) != "dead"]
        return alive or plays

    def _detail_row(self, vod):
        plays = vod.get("plays") or []
        if not plays:
            return None
        # 4K 线路置顶，其次是直链可播的
        plays = sorted(plays, key=self._play_rank)
        if self.probe:
            plays = self._probe_lines(vod["vod_id"], plays)
        flags, urls = [], []
        for play in plays:
            episodes = play.get("episodes") or []
            if not episodes:
                continue
            flags.append(_label(play["flag"]))
            urls.append("#".join("%s$%s" % (_label(label), pack_episode(vod["vod_id"], play["flag"], index))
                                 for index, (label, _url) in enumerate(episodes)))
        if not flags:
            return None
        row = self._item(vod)
        row.update({
            "type_name": vod.get("vod_class", ""),
            "vod_actor": vod.get("vod_actor", ""),
            "vod_director": vod.get("vod_director", ""),
            "vod_content": vod.get("vod_content", ""),
            "vod_total": vod.get("vod_total", ""),
            "vod_year": vod.get("vod_year", ""),
            "vod_play_from": "$$$".join(flags),
            "vod_play_url": "$$$".join(urls),
        })
        return row

    @staticmethod
    def _play_rank(play):
        name = str(play.get("flag") or "").upper()
        is4k = "4K" in name or "蓝光" in name
        direct = bool(play.get("episodes")) and str(play["episodes"][0][1]).startswith("http")
        return (0 if is4k else 1, 0 if direct else 1)

    # ---- 搜索 ----
    def searchContent(self, key, quick=False, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def searchContentPage(self, key, quick=False, pg="1"):
        page = max(1, _number(pg, 1))
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 20, "total": 0}
        try:
            rows = self.client().search(keyword, page)
            items = [item for item in (parse_vod(v) for v in rows) if item]
        except Exception as error:
            return {"list": [], "page": page, "pagecount": page, "limit": 20,
                    "total": 0, "msg": self._fail(error)}
        pagecount = page + 1 if len(items) >= 20 else page
        return {"list": items, "page": page, "pagecount": pagecount,
                "limit": 20, "total": pagecount * 20}

    # ---- 播放 ----
    def playerContent(self, flag, id, vipFlags=None):
        try:
            episode_id = str(id or "")
            vod_id = flag_name = ""
            index = 0
            play = None
            if episode_id.startswith("dsx:"):
                vod_id, flag_name, index = unpack_episode(episode_id)
                play = self._find_play(vod_id, flag_name)
                if play is None:
                    raise DsxError("线路不存在，请换一条")
                episodes = play.get("episodes") or []
                if index >= len(episodes):
                    raise DsxError("剧集不存在")
                url = self._cached_url(vod_id, flag_name, index) or str(episodes[index][1])
                resolved = self._cached_url(vod_id, flag_name, index)
            else:
                url = episode_id
                resolved = ""

            if not url:
                raise DsxError("剧集地址为空")

            # 原始地址还需要还原时，才去打解析接口
            if not resolved and play is not None and self.resolve and not _is_video_url(url):
                if play.get("parse_secret"):
                    try:
                        resolved = self.client().secret_parse(url, play.get("code"))
                    except Exception:
                        resolved = ""
                if not resolved:
                    resolved = resolve_via_parse(self.client(), play, url)
                if resolved and vod_id:
                    self._store_url(vod_id, flag_name, index, resolved)

            target = resolved or url
            with self.lock:
                if len(self._resolved) >= 512:
                    self._resolved.clear()
                self._resolved.add(target)
            header = {"User-Agent": UA}
            if play is not None:
                header.update(play.get("headers") or {})
            return {"parse": 0 if (resolved or _is_video_url(target)) else 1,
                    "playUrl": "", "url": target, "header": header}
        except Exception as error:
            return {"parse": 0, "playUrl": "", "url": "", "header": {},
                    "msg": self._fail(error)}

    def _find_play(self, vod_id, flag_name):
        vod = self._detail(vod_id)
        if not vod:
            return None
        return next((p for p in vod.get("plays") or [] if p["flag"] == flag_name), None)

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        with self.lock:
            if url in self._resolved:
                return True
        return _is_video_url(url)

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [404, "text/plain", {}, ""]

    def destroy(self):
        with self.lock:
            self._resolved.clear()
            self._details.clear()
            self._client = None
