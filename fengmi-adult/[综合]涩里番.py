# 涩里番 FongMi 爬虫 v1.0.1（Rocky，2026-12-13）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import hashlib
import hmac
import json
import re
import time
import uuid
from urllib.parse import quote

DEFAULT_API = "https://d1l19jojgmjqs7.cloudfront.net"
DEFAULT_IMG = "https://nysxo.zptaev.cn"
GUEST_SKEY = "wM5wK1jP3lK7pS2t"
REQ_KEY = "jR6dO6fT1yD9zY7u"
RESP_KEY = "vEukA&w15z4VAD3kAY#fkL#rBnU!WDhN"
IMG_KEY = b"2019ysapp7527"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
XUA = "DevType=PC;SysType=h5_pc;Ver=2.1.2;BuildID=1"
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
LINE_NAME = "蝴蝶专线"
PAGE_SIZE = 30

CLASSES = [
    ("cv", "动漫"),
    ("zb", "直播"),
    ("v1", "视频"),
    ("v2", "视频二"),
    ("v3", "长视频"),
    ("playlet", "短剧"),
    ("short", "抖音"),
    ("found", "抖音发现"),
]
HOME_CATEGORY = [
    (568191, "最新"),
    (2, "热门"),
    (1, "少女"),
    (13142, "国产"),
    (123401, "精选"),
    (3, "乱伦"),
    (4, "原创"),
    (13141, "制服"),
    (24243, "传媒"),
    (13145, "日本"),
    (569561, "黑料"),
    (24242, "猎奇"),
    (24244, "欧美"),
    (13143, "P站"),
    (159061, "频道"),
    (24246, "综艺"),
    (5, "福利姬"),
]
CARTOON_CATEGORY = [
    (568971, "推荐🍌"),
    (574341, "最新🍌"),
    (568973, "里番🍌"),
    (568972, "专题🍌"),
    (567331, "排行榜🍌"),
    (568975, "3D🍌"),
    (568976, "原神🍌"),
    (568974, "同人🍌"),
    (568977, "御姐🍌"),
    (568982, "泡面番🍌"),
    (568978, "口爱🍌"),
    (568979, "中字🍌"),
    (568980, "无码🍌"),
    (568981, "巨乳🍌"),
    (601551, "Ai漫剧"),
]
SHORT_CATEGORY = [
    (20541, "推荐"),
    (20545, "网红"),
    (20546, "甜妹"),
    (24081, "自拍"),
    (24082, "丝袜"),
    (24083, "黑料"),
    (24084, "乱伦"),
    (117601, "巨乳"),
]
LIVE_CATEGORY = [
    (10041, "推荐"),
    (10101, "新主播"),
    (10103, "中国🇨🇳"),
    (10102, "欧美🇺🇸"),
    (10104, "VR"),
    (10106, "日本"),
    (10105, "熟女"),
]
SORT_OPTIONS = [
    ("", "默认排序"),
    ("1", "排序 1"),
    ("2", "排序 2"),
    ("3", "排序 3"),
]

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def _fold(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _banned(text):
    if "导演" in text:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return True
    if "已为您解析汇聚" in text:
        return True
    return False


def _purify_intro(intro):
    kept = []
    for line in str(intro or "").split("\n"):
        folded = _fold(line)
        if folded and not _banned(folded):
            kept.append(folded)
    joined = " ".join(kept)
    if joined and not _banned(joined):
        return joined
    return ""


def _structured_body(fields):
    elems = []
    for field in fields:
        folded = _fold(field)
        if folded and not _banned(folded):
            elems.append(folded)
    while elems:
        joined = " · ".join(elems)
        if not _banned(joined):
            return joined
        elems.pop()
    return ""


def _clean_ep_name(name):
    text = _fold(name)
    text = text.replace("$", "").replace("#", "")
    return text


def _fmt_duration(sec):
    try:
        total = int(sec)
    except Exception:
        return ""
    if total <= 0:
        return ""
    hours = total // 3600
    minutes = (total % 3600) // 60
    seconds = total % 60
    if hours > 0:
        return "%d:%02d:%02d" % (hours, minutes, seconds)
    return "%d:%02d" % (minutes, seconds)


def _pay_label(item):
    if not isinstance(item, dict):
        return ""
    pay_type = item.get("payType")
    if pay_type is None:
        pay_type = item.get("comicsPayType")
    if item.get("needUnlock"):
        coins = item.get("costCoins") or item.get("singleCoins")
        if coins:
            return "需解锁 %s金币" % coins
        return "需解锁"
    price = item.get("price") or 0
    try:
        price_num = float(price)
    except Exception:
        price_num = 0
    if pay_type == 2 or (price_num > 0 and pay_type not in (0, 1)):
        if price:
            return "需金币 %s" % price
        return "需金币"
    return ""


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
    0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
)
_AES_INV_SBOX = [0] * 256
for _idx, _val in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_val] = _idx
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40)


def _gmul(a, b):
    result = 0
    while b:
        if b & 1:
            result ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else (a << 1) & 0xFF
        b >>= 1
    return result


def _build_td():
    tables = []
    columns = (
        (14, 9, 13, 11),
        (11, 14, 9, 13),
        (13, 11, 14, 9),
        (9, 13, 11, 14),
    )
    for shift in range(4):
        table = []
        for value in range(256):
            inv = _AES_INV_SBOX[value]
            coeffs = columns[shift]
            word = 0
            for pos in range(4):
                word |= _gmul(coeffs[pos], inv) << (24 - pos * 8)
            table.append(word)
        tables.append(tuple(table))
    return tables


_AES_TD = _build_td()


def _aes256_expand_key(key):
    words = []
    for i in range(8):
        chunk = key[i * 4:i * 4 + 4]
        words.append(int.from_bytes(chunk, "big"))
    for i in range(8, 60):
        temp = words[i - 1]
        if i % 8 == 0:
            rotated = ((temp << 8) | (temp >> 24)) & 0xFFFFFFFF
            subbed = 0
            for pos in range(4):
                byte = (rotated >> (24 - pos * 8)) & 0xFF
                subbed |= _AES_SBOX[byte] << (24 - pos * 8)
            temp = subbed ^ (_AES_RCON[i // 8 - 1] << 24)
        elif i % 8 == 4:
            subbed = 0
            for pos in range(4):
                byte = (temp >> (24 - pos * 8)) & 0xFF
                subbed |= _AES_SBOX[byte] << (24 - pos * 8)
            temp = subbed
        words.append(words[i - 8] ^ temp)
    return words


def _aes256_decrypt_cbc_pure(key, iv, data):
    words = _aes256_expand_key(key)
    inv_words = []
    for rnd in range(1, 14):
        row = []
        for col in range(4):
            word = words[rnd * 4 + col]
            mixed = 0
            coeffs = [14, 11, 13, 9]
            for pos in range(4):
                acc = 0
                for src in range(4):
                    byte = (word >> (24 - src * 8)) & 0xFF
                    coeff = coeffs[(src - pos) % 4]
                    acc ^= _gmul(coeff, byte)
                mixed |= acc << (24 - pos * 8)
            row.append(mixed)
        inv_words.append(row)
    td0, td1, td2, td3 = _AES_TD
    out = bytearray()
    prev = iv
    for offset in range(0, len(data) - 15, 16):
        block = data[offset:offset + 16]
        state = []
        for col in range(4):
            chunk = block[col * 4:col * 4 + 4]
            state.append(int.from_bytes(chunk, "big") ^ words[56 + col])
        for rnd in range(13, 0, -1):
            nxt = []
            for col in range(4):
                value = td0[(state[col] >> 24) & 0xFF]
                value ^= td1[(state[(col + 3) % 4] >> 16) & 0xFF]
                value ^= td2[(state[(col + 2) % 4] >> 8) & 0xFF]
                value ^= td3[state[(col + 1) % 4] & 0xFF]
                value ^= inv_words[rnd - 1][col]
                nxt.append(value)
            state = nxt
        plain = bytearray()
        for col in range(4):
            word = words[col]
            for pos in range(4):
                src_col = (col + (4 - pos) % 4) % 4
                byte = (state[src_col] >> (24 - pos * 8)) & 0xFF
                key_byte = (word >> (24 - pos * 8)) & 0xFF
                plain.append(_AES_INV_SBOX[byte] ^ key_byte)
        for i in range(16):
            out.append(plain[i] ^ prev[i])
        prev = block
    return bytes(out)


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_API
        self.user_token = ""
        self.token = ""
        self.dev_id = ""
        self._native_aes = None

    def init(self, extend=""):
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                parsed = json.loads(str(extend))
                if isinstance(parsed, dict):
                    options = parsed
            except Exception:
                options = {}
        host = _fold(options.get("host"))
        if host.startswith("http"):
            self.host = host.rstrip("/")
        self.user_token = _fold(options.get("token"))
        if self.user_token:
            self.token = self.user_token
        return None

    def destroy(self):
        self.token = ""
        return None

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        markers = (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd")
        for marker in markers:
            if marker in low:
                return True
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return False

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def _local_get(self, key):
        try:
            value = self.local.get(key, "")
            return str(value or "")
        except Exception:
            return ""

    def _local_set(self, key, value):
        try:
            self.local.set(key, value)
        except Exception:
            pass

    def _hmac_sha1(self, message, key):
        digest = hmac.new(
            key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha1,
        )
        return digest.hexdigest()

    def _aes_decrypt(self, key, iv, data):
        if self._native_aes is not False:
            try:
                from java import jclass
                cipher_cls = jclass("javax.crypto.Cipher")
                key_cls = jclass("javax.crypto.spec.SecretKeySpec")
                iv_cls = jclass("javax.crypto.spec.IvParameterSpec")
                cipher = cipher_cls.getInstance("AES/CBC/NoPadding")
                cipher.init(2, key_cls(key, "AES"), iv_cls(iv))
                plain = bytes(cipher.doFinal(data))
                if len(plain) == len(data) and plain:
                    self._native_aes = True
                    return plain
                raise RuntimeError("native aes bad output")
            except Exception:
                self._native_aes = False
        return _aes256_decrypt_cbc_pure(key, iv, data)

    def _decrypt_envelope(self, data_b64):
        raw = base64.b64decode(str(data_b64))
        if len(raw) < 28:
            raise RuntimeError("涩里番站方数据异常")
        header = raw[:12]
        cipher_text = raw[12:]
        seed = RESP_KEY.encode("utf-8") + header
        part_a = hashlib.sha256(seed).digest()[8:24]
        digest_m = hashlib.sha256(part_a + seed[:22]).digest()
        digest_b = hashlib.sha256(seed[22:] + part_a).digest()
        key = digest_m[0:8] + digest_b[8:24] + digest_m[24:32]
        iv = digest_b[0:4] + digest_m[12:20] + digest_b[28:32]
        plain = self._aes_decrypt(key, iv, cipher_text)
        try:
            return self._envelope_plain(plain)
        except Exception:
            if self._native_aes is not True:
                raise
            self._native_aes = False
            plain = _aes256_decrypt_cbc_pure(key, iv, cipher_text)
            return self._envelope_plain(plain)

    def _envelope_plain(self, plain):
        if not plain:
            raise RuntimeError("涩里番数据解密失败")
        pad = plain[-1]
        if 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad:
            plain = plain[:-pad]
        return json.loads(plain.decode("utf-8"))

    def _guest_login(self):
        if not self.dev_id:
            self.dev_id = self._local_get("slfDevID")
        if not self.dev_id:
            self.dev_id = str(uuid.uuid4())
            self._local_set("slfDevID", self.dev_id)
        aff_code = "{}"
        sign = self._hmac_sha1(
            self.dev_id + "&" + aff_code,
            GUEST_SKEY + self.dev_id,
        )
        body = {
            "devID": self.dev_id,
            "affCode": aff_code,
            "sign": sign,
        }
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Content-Type": "application/json",
        }
        response = self.net.req(self.host + "/api/app/login/guest", {
            "method": "POST",
            "postType": "json",
            "data": body,
            "headers": headers,
            "timeout": 8000,
        })
        payload = self._response_json(response, "涩里番游客登录")
        data = payload.get("data")
        if isinstance(data, str):
            data = self._decrypt_envelope(data)
        token = ""
        if isinstance(data, dict):
            token = str(data.get("token") or "")
        if not token:
            raise RuntimeError("涩里番游客登录失败")
        self.token = token
        return token

    def _ensure_token(self):
        if self.token:
            return self.token
        if self.user_token:
            self.token = self.user_token
            return self.token
        return self._guest_login()

    def _response_json(self, response, what):
        if not isinstance(response, dict):
            raise RuntimeError(what + "失败（无响应）")
        if response.get("error"):
            raise RuntimeError(what + "失败：" + str(response.get("error")))
        code = response.get("code") or 0
        content = response.get("content")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        payload = None
        if isinstance(content, dict):
            payload = content
        elif content:
            try:
                payload = json.loads(str(content))
            except Exception:
                payload = None
        if not isinstance(payload, dict):
            raise RuntimeError(what + "失败（HTTP %s）" % code)
        return payload

    def _api(self, path, data=None, retried=False):
        token = self._ensure_token()
        timestamp = int(time.time())
        nonce = str(uuid.uuid4())
        message = "&".join([token, path, XUA, str(timestamp), nonce])
        sign = self._hmac_sha1(message, REQ_KEY)
        api_key = "timestamp=%d;sign=%s;nonce=%s" % (timestamp, sign, nonce)
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Content-Type": "application/json",
            "Authorization": token,
            "X-User-Agent": XUA,
            "x-api-key": api_key,
        }
        options = {
            "headers": headers,
            "timeout": 8000,
        }
        if data is not None:
            options["method"] = "POST"
            options["postType"] = "json"
            options["data"] = data
        response = self.net.req(self.host + path, options)
        payload = self._response_json(response, "涩里番接口")
        if isinstance(payload.get("data"), str):
            try:
                payload["data"] = self._decrypt_envelope(payload["data"])
            except Exception:
                raise RuntimeError("涩里番数据解密失败")
        code = payload.get("code")
        if code in (1000, 1002) and not retried and not self.user_token:
            self.token = ""
            self._guest_login()
            return self._api(path, data, True)
        return payload

    def _api_ok(self, payload, what):
        if payload.get("code") == 200:
            data = payload.get("data")
            return data if isinstance(data, dict) else {}
        raise RuntimeError(what + "失败（code %s）" % payload.get("code"))

    def _poster(self, cover):
        url = _fold(cover)
        if not url:
            return ""
        if url.startswith("http"):
            absolute = url
        else:
            absolute = DEFAULT_IMG + "/" + url.lstrip("/")
        try:
            return self.proxyUrl({"type": "img", "url": absolute})
        except Exception:
            return absolute

    def _card(self, vod_id, title, cover, remarks, ratio, style_type="rect"):
        card = {
            "vod_id": vod_id,
            "vod_name": _fold(title) or vod_id,
            "vod_pic": self._poster(cover) if cover else "",
            "vod_remarks": remarks or "蝴蝶影视",
            "style": {"type": style_type, "ratio": ratio},
        }
        return card

    def _cover_ratio(self, item, fallback):
        try:
            width = float(item.get("coverWidth") or 0)
            height = float(item.get("coverHeight") or 0)
        except Exception:
            return fallback
        if width > 0 and height > 0:
            return round(width / height, 2)
        return fallback

    def _cv_card(self, item):
        chapter = item.get("newChapter") or item.get("chapterNum") or 0
        remarks = "蝴蝶影视"
        if chapter:
            remarks += " | 更新至%s集" % chapter
        pay = _pay_label(item)
        if pay:
            remarks += " | " + pay
        return self._card(
            "cv_" + str(item.get("videoId")),
            item.get("title"),
            item.get("coverImg"),
            remarks,
            0.75,
        )

    def _m_card(self, item, ratio=1.78):
        duration = _fmt_duration(item.get("playTime"))
        remarks = "蝴蝶影视"
        if duration:
            remarks += " | " + duration
        pay = _pay_label(item)
        if pay:
            remarks += " | " + pay
        return self._card(
            "m_" + str(item.get("id")),
            item.get("title"),
            item.get("coverImg"),
            remarks,
            self._cover_ratio(item, ratio),
        )

    def _pl_card(self, item):
        remarks = "蝴蝶影视"
        pay = _pay_label(item)
        if pay:
            remarks += " | " + pay
        return self._card(
            "pl_" + str(item.get("id")),
            item.get("title"),
            item.get("coverImg"),
            remarks,
            0.75,
        )

    def _topic_card(self, item):
        return self._card(
            "topic_" + str(item.get("id")),
            item.get("name"),
            item.get("cover"),
            "蝴蝶影视 | 专题",
            0.75,
        )

    def _live_card(self, item):
        name = _fold(item.get("username")) or str(item.get("id"))
        stream = str(item.get("stream") or "")
        packed = json.dumps(
            {"name": name, "stream": stream},
            ensure_ascii=False,
        )
        encoded = base64.urlsafe_b64encode(
            packed.encode("utf-8")
        ).decode("ascii").rstrip("=")
        viewers = item.get("viewersCount")
        if viewers:
            remarks = "蝴蝶影视 | %s人" % viewers
        else:
            remarks = "蝴蝶影视 | 直播中"
        card = {
            "vod_id": "live_" + str(item.get("id")) + "@@" + encoded,
            "vod_name": name,
            "vod_pic": "",
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": 0.75},
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        }
        if item.get("snapshot"):
            card["vod_pic"] = str(item.get("snapshot"))
        elif item.get("avatarUrl"):
            card["vod_pic"] = str(item.get("avatarUrl"))
            card["style"] = {"type": "oval", "ratio": 1.0}
        return card

    def _filter_row(self, key, name, options, with_all=True):
        values = []
        if with_all:
            values.append({"n": "全部", "v": ""})
        for value, label in options:
            values.append({"n": label, "v": str(value)})
        return {
            "key": key,
            "name": name,
            "init": "",
            "value": values,
        }

    def homeContent(self, filter):
        result = {
            "class": [
                {"type_id": tid, "type_name": name}
                for tid, name in CLASSES
            ]
        }
        if filter:
            sort_row = self._filter_row(
                "sort", "排序", SORT_OPTIONS, with_all=False
            )
            result["filters"] = {
                "cv": [
                    self._filter_row("cat", "分类", CARTOON_CATEGORY),
                ],
                "zb": [
                    self._filter_row("cat", "分类", LIVE_CATEGORY),
                ],
                "v1": [
                    self._filter_row("cat", "分类", HOME_CATEGORY),
                    sort_row,
                ],
                "v2": [sort_row],
                "v3": [sort_row],
                "playlet": [sort_row],
                "short": [
                    self._filter_row("cat", "分类", SHORT_CATEGORY),
                ],
            }
        return result

    def homeVideoContent(self):
        items = []
        any_ok = False
        last_err = None
        try:
            payload = self._api("/api/app/comicsvideo/home", {})
            data = self._api_ok(payload, "首页加载")
            any_ok = True
            for item in data.get("comicsList") or []:
                if isinstance(item, dict) and item.get("videoId"):
                    items.append(self._cv_card(item))
        except Exception as err:
            last_err = err
        try:
            body = {
                "id": HOME_CATEGORY[0][0],
                "pageSize": PAGE_SIZE,
                "pageNum": 1,
                "sort": 1,
            }
            payload = self._api("/api/app/media/home", body)
            data = self._api_ok(payload, "首页加载")
            any_ok = True
            for item in data.get("mediaList") or []:
                if isinstance(item, dict) and item.get("id"):
                    items.append(self._m_card(item))
        except Exception as err:
            last_err = err
        if not any_ok:
            raise last_err or RuntimeError("首页加载失败")
        return {"list": items}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _page_result(self, items, page):
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        limit = max(PAGE_SIZE, len(items))
        if len(items) >= PAGE_SIZE:
            pagecount = page + 1
            total = max(page * PAGE_SIZE, len(items))
        else:
            pagecount = page
            total = (page - 1) * PAGE_SIZE + len(items)
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        extend = extend if isinstance(extend, dict) else {}
        cat = str(extend.get("cat") or "")
        sort = str(extend.get("sort") or "")
        items = []
        if tid == "cv":
            if cat:
                body = {
                    "id": int(cat),
                    "pageSize": PAGE_SIZE,
                    "pageNum": page,
                    "sort": 1,
                }
                data = self._api_ok(
                    self._api("/api/app/media/home", body), "列表加载"
                )
                media_list = data.get("mediaList") or []
                topic_list = data.get("topicInfos") or []
                for item in media_list:
                    if isinstance(item, dict) and item.get("id"):
                        items.append(self._m_card(item, 0.75))
                if not media_list:
                    for item in topic_list:
                        if isinstance(item, dict) and item.get("id"):
                            items.append(self._topic_card(item))
            elif page == 1:
                body = {"pageSize": 24, "pageNum": 1}
                data = self._api_ok(
                    self._api("/api/app/comicsvideo/home", body), "列表加载"
                )
                for item in data.get("comicsList") or []:
                    if isinstance(item, dict) and item.get("videoId"):
                        items.append(self._cv_card(item))
                return {
                    "list": items,
                    "page": page,
                    "pagecount": 1,
                    "limit": PAGE_SIZE,
                    "total": len(items),
                }
        elif tid == "v1" and cat:
            body = {
                "id": int(cat),
                "pageSize": PAGE_SIZE,
                "pageNum": page,
                "sort": int(sort) if sort else 1,
            }
            data = self._api_ok(
                self._api("/api/app/media/home", body), "列表加载"
            )
            for item in data.get("mediaList") or []:
                if isinstance(item, dict) and item.get("id"):
                    items.append(self._m_card(item))
        elif tid in ("v1", "v2", "v3", "playlet"):
            media_type = 8 if tid == "playlet" else int(tid[1:])
            body = {
                "mediaType": media_type,
                "pageNum": page,
                "pageSize": PAGE_SIZE,
            }
            if sort:
                body["sort"] = int(sort)
            data = self._api_ok(
                self._api("/api/app/media/video/list", body), "列表加载"
            )
            for item in data.get("mediaList") or []:
                if not isinstance(item, dict) or not item.get("id"):
                    continue
                if tid == "playlet":
                    items.append(self._pl_card(item))
                else:
                    items.append(self._m_card(item))
        elif tid in ("short", "found"):
            if page > 100:
                return self._page_result([], page)
            if tid == "short" and cat:
                body = {
                    "id": int(cat),
                    "pageSize": PAGE_SIZE,
                    "pageNum": page,
                    "sort": 1,
                }
                data = self._api_ok(
                    self._api("/api/app/media/home", body), "列表加载"
                )
            else:
                route = "hot" if tid == "short" else "found"
                body = {"pageNum": page, "pageSize": PAGE_SIZE}
                data = self._api_ok(
                    self._api("/api/app/media/short/" + route, body),
                    "列表加载",
                )
            for item in data.get("mediaList") or []:
                if isinstance(item, dict) and item.get("id"):
                    items.append(self._m_card(item, 0.75))
        elif tid == "zb":
            body = {"pageNum": page, "pageSize": PAGE_SIZE}
            if cat:
                body["id"] = int(cat)
            data = self._api_ok(
                self._api("/api/app/live/recommended", body), "直播加载"
            )
            for item in data.get("list") or []:
                if isinstance(item, dict) and item.get("stream"):
                    items.append(self._live_card(item))
        else:
            raise RuntimeError("未知分类：" + str(tid))
        return self._page_result(items, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = _fold(key)
        if not keyword:
            return self._page_result([], page)
        items = []
        seen = set()
        any_ok = False
        last_err = None
        for media_type in (1, 10, 2, 4):
            try:
                body = {
                    "pageSize": PAGE_SIZE,
                    "pageNum": page,
                    "sort": 0,
                    "content": keyword,
                    "mediaType": media_type,
                }
                data = self._api_ok(
                    self._api("/api/app/search/details", body), "搜索"
                )
                any_ok = True
                for item in data.get("mediaList") or []:
                    if not isinstance(item, dict) or not item.get("id"):
                        continue
                    if item.get("id") in seen:
                        continue
                    title = _fold(item.get("title"))
                    hit = keyword.lower() in title.lower()
                    if not hit:
                        for tag in item.get("tagInfoList") or []:
                            if isinstance(tag, dict) and keyword in str(
                                tag.get("name") or ""
                            ):
                                hit = True
                                break
                    if not hit:
                        continue
                    seen.add(item.get("id"))
                    ratio = 0.75 if media_type == 2 else 1.78
                    items.append(self._m_card(item, ratio))
            except Exception as err:
                last_err = err
        if not any_ok:
            raise last_err or RuntimeError("搜索失败")
        return self._page_result(items, page)

    def _brand_content(self, intro, fields):
        separator = "━" * 28
        head = "🦋 蝴蝶影视交流群: @tvshare23\n当前主站: " + self.host
        head += "\n" + separator
        body = _purify_intro(intro)
        if not body:
            body = _structured_body(fields)
        if body:
            return head + "\n" + body
        return head

    def _encode_play(self, value):
        encoded = base64.urlsafe_b64encode(
            str(value).encode("utf-8")
        ).decode("ascii").rstrip("=")
        return "u@@" + encoded

    def _episodes(self, pairs):
        parts = []
        for name, value in pairs:
            clean = _clean_ep_name(name) or "正片"
            parts.append(clean + "$" + value)
        return "#".join(parts)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def _gather_pairs(self, media_list, limit=60):
        pairs = []
        for index, item in enumerate(media_list or []):
            if len(pairs) >= limit:
                break
            if not isinstance(item, dict) or not item.get("videoUrl"):
                continue
            name = _fold(item.get("title")) or "第%d集" % (index + 1)
            pay = _pay_label(item)
            if pay:
                name += "（" + pay + "）"
            pairs.append((name, self._encode_play(item.get("videoUrl"))))
        return pairs

    def _vod(self, vod_id, title, cover, intro, fields, actors, genres,
             remarks, lines, ratio):
        pic = self._poster(cover) if cover else ""
        actor_text = " ".join([a for a in actors if _fold(a)])
        if actor_text:
            actor_text = actor_text + " " + BRAND_ACTOR
        else:
            actor_text = BRAND_ACTOR
        vod = {
            "vod_id": vod_id,
            "vod_name": _fold(title) or vod_id,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_actor": actor_text,
            "vod_director": BRAND_DIRECTOR,
            "vod_class": " ".join(genres),
            "vod_remarks": remarks or "蝴蝶影视",
            "vod_content": self._brand_content(intro, fields),
            "vod_play_from": "$$$".join([name for name, pairs in lines]),
            "vod_play_url": "$$$".join(
                [self._episodes(pairs) for name, pairs in lines]
            ),
            "style": {"type": "rect", "ratio": ratio},
        }
        return vod

    def _tag_names(self, tags):
        names = []
        for tag in tags or []:
            if isinstance(tag, dict) and tag.get("name"):
                name = _fold(tag.get("name"))
                if name and name not in names:
                    names.append(name)
        return names

    def _detail_live(self, video_id):
        parts = video_id.split("@@", 1)
        if len(parts) != 2:
            return None
        try:
            encoded = parts[1]
            encoded += "=" * (-len(encoded) % 4)
            packed = base64.urlsafe_b64decode(encoded.encode("ascii"))
            info = json.loads(packed.decode("utf-8"))
        except Exception:
            return None
        stream = str(info.get("stream") or "")
        name = _fold(info.get("name")) or video_id
        if not stream:
            return None
        lines = [(LINE_NAME, [("直播", self._encode_play(stream))])]
        return self._vod(
            video_id, name, "", "", [name, "直播"], [], ["直播"],
            "蝴蝶影视 | 直播中", lines, 0.75,
        )

    def _detail_topic(self, video_id, num_id):
        body = {
            "id": num_id,
            "pageNum": 1,
            "pageSize": PAGE_SIZE,
            "sort": 1,
        }
        data = self._api_ok(
            self._api("/api/app/media/topic/details", body), "详情加载"
        )
        info = data.get("topicInfo") or {}
        pairs = self._gather_pairs(data.get("mediaList"))
        if not _fold(info.get("name")) or not pairs:
            return None
        lines = [("专题选集", pairs)]
        remarks = "蝴蝶影视 | 共%d集" % len(pairs)
        return self._vod(
            video_id, info.get("name"), info.get("cover"),
            info.get("desc"), [info.get("name"), "专题"], [],
            ["专题"], remarks, lines, 0.75,
        )

    def _detail_cv(self, video_id, num_id):
        payload = self._api(
            "/api/app/comicsvideo/details", {"videoId": num_id}
        )
        if payload.get("code") == 6156:
            return None
        data = self._api_ok(payload, "详情加载")
        info = data.get("comicsData") or {}
        episode = data.get("episode") or {}
        pairs = []
        for index, item in enumerate(episode.get("mediaInfo") or []):
            if not isinstance(item, dict) or not item.get("videoUrl"):
                continue
            name = _fold(item.get("title")) or "第%d集" % (index + 1)
            pay = _pay_label(item)
            if pay:
                name += "（" + pay + "）"
            pairs.append((name, self._encode_play(item.get("videoUrl"))))
        if not _fold(info.get("title")) or not pairs:
            return None
        lines = [(LINE_NAME, pairs)]
        related = []
        related_names = []
        for index, item in enumerate(info.get("lookComics") or []):
            if len(related) >= 30:
                break
            if not isinstance(item, dict) or not item.get("videoId"):
                continue
            name = _fold(item.get("title")) or "推荐%d" % (index + 1)
            related.append((name, "v@@cv_" + str(item.get("videoId"))))
            if len(related_names) < 6 and item.get("title"):
                related_names.append(_fold(item.get("title")))
        if related:
            lines.append(("相关推荐", related))
        fields = [info.get("title"), "动漫"]
        if related_names:
            fields.append("相关推荐：" + "、".join(related_names))
        authors = info.get("author") or []
        if isinstance(authors, str):
            authors = [authors]
        remarks = "蝴蝶影视 | 共%d集" % len(pairs)
        pay = _pay_label(info)
        if pay:
            remarks += " | " + pay
        return self._vod(
            video_id, info.get("title"), info.get("coverImg"),
            info.get("desc"), fields, authors,
            self._tag_names(info.get("tags")), remarks, lines, 0.75,
        )

    def _detail_pl(self, video_id, num_id):
        payload = self._api("/api/app/playlet/play", {"playletId": num_id})
        if payload.get("code") == 5009:
            return None
        data = self._api_ok(payload, "详情加载")
        info = data.get("playlet") or {}
        pairs = []
        for item in data.get("chapters") or []:
            if not isinstance(item, dict) or not item.get("videoUrl"):
                continue
            episode_no = item.get("currentEpisode") or len(pairs) + 1
            name = "第%s集" % episode_no
            pay = _pay_label(item)
            if pay:
                name += "（" + pay + "）"
            pairs.append((name, self._encode_play(item.get("videoUrl"))))
        if not _fold(info.get("title")) or not pairs:
            return None
        genres = info.get("tagNames") or ["短剧"]
        if not isinstance(genres, list):
            genres = ["短剧"]
        remarks = "蝴蝶影视 | 共%d集" % len(pairs)
        if data.get("playable") is False:
            remarks += " | 需解锁"
        lines = [(LINE_NAME, pairs)]
        return self._vod(
            video_id, info.get("title"), info.get("cover"),
            info.get("desc"), [info.get("title"), "短剧"], [],
            genres, remarks, lines, 0.75,
        )

    def _detail_m(self, video_id, num_id):
        payload = self._api("/api/app/media/play", {"id": num_id})
        if payload.get("code") == 6009:
            return None
        data = self._api_ok(payload, "详情加载")
        info = data.get("mediaInfo") or {}
        if not _fold(info.get("title")) or not info.get("videoUrl"):
            return None
        pay = _pay_label(info)
        main_name = "正片"
        if pay:
            main_name += "（" + pay + "）"
        lines = [
            (LINE_NAME, [(main_name, self._encode_play(info.get("videoUrl")))])
        ]
        gather = data.get("gather") or {}
        if isinstance(gather, dict) and gather.get("mediaList"):
            pairs = self._gather_pairs(gather.get("mediaList"))
            if pairs:
                gather_name = "合集"
                if gather.get("name"):
                    gather_name += "·" + _fold(gather.get("name"))
                lines.append((gather_name, pairs))
        recommend = data.get("recommendGather") or {}
        if isinstance(recommend, dict) and recommend.get("mediaList"):
            pairs = self._gather_pairs(recommend.get("mediaList"))
            if pairs:
                lines.append(("相关推荐", pairs))
        publisher = info.get("publisher") or {}
        actors = []
        if isinstance(publisher, dict) and publisher.get("name"):
            actors.append(publisher.get("name"))
        duration = _fmt_duration(info.get("playTime"))
        remarks = "蝴蝶影视"
        if duration:
            remarks += " | " + duration
        if pay:
            remarks += " | " + pay
        if data.get("playable") is False:
            remarks += " | 游客态需解锁"
        return self._vod(
            video_id, info.get("title"), info.get("coverImg"),
            info.get("desc"), [info.get("title"), "视频"], actors,
            self._tag_names(info.get("tagInfoList")), remarks, lines,
            self._cover_ratio(info, 1.78),
        )

    def _detail(self, video_id):
        video_id = str(video_id or "")
        if video_id.startswith("live_"):
            return self._detail_live(video_id)
        match = re.match(r"^(cv_|pl_|m_|topic_)(\d+)$", video_id)
        if not match:
            return None
        prefix = match.group(1)
        num_id = int(match.group(2))
        if prefix == "topic_":
            return self._detail_topic(video_id, num_id)
        if prefix == "cv_":
            return self._detail_cv(video_id, num_id)
        if prefix == "pl_":
            return self._detail_pl(video_id, num_id)
        return self._detail_m(video_id, num_id)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        results = []
        failure = None
        for video_id in ids:
            try:
                vod = self._detail(video_id)
            except Exception as err:
                if len(ids) == 1:
                    raise
                failure = str(err)
                break
            if vod is None:
                if len(ids) == 1:
                    return {"list": []}
                failure = "未找到该影片"
                break
            results.append(vod)
        if failure is not None:
            return {"list": [], "msg": failure}
        return {"list": results}

    def _first_video_url(self, vid):
        match = re.match(r"^(cv_|pl_|m_)(\d+)$", vid)
        if not match:
            return ""
        prefix = match.group(1)
        num_id = int(match.group(2))
        if prefix == "cv_":
            payload = self._api(
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                "/api/app/comicsvideo/details", {"videoId": num_id}
            )
            if payload.get("code") == 6156:
                return ""
            data = self._api_ok(payload, "播放加载")
            episode = data.get("episode") or {}
            for item in episode.get("mediaInfo") or []:
                if isinstance(item, dict) and item.get("videoUrl"):
                    return str(item.get("videoUrl"))
            return ""
        if prefix == "pl_":
            payload = self._api(
                "/api/app/playlet/play", {"playletId": num_id}
            )
            if payload.get("code") == 5009:
                return ""
            data = self._api_ok(payload, "播放加载")
            for item in data.get("chapters") or []:
                if isinstance(item, dict) and item.get("videoUrl"):
                    return str(item.get("videoUrl"))
            return ""
        payload = self._api("/api/app/media/play", {"id": num_id})
        if payload.get("code") == 6009:
            return ""
        data = self._api_ok(payload, "播放加载")
        info = data.get("mediaInfo") or {}
        return str(info.get("videoUrl") or "")

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        url = ""
        if value.startswith("u@@"):
            try:
                encoded = value[3:]
                encoded += "=" * (-len(encoded) % 4)
                url = base64.urlsafe_b64decode(
                    encoded.encode("ascii")
                ).decode("utf-8")
            except Exception:
                url = ""
        elif value.startswith("v@@"):
            url = self._first_video_url(value[3:])
        elif value.startswith("http"):
            url = value
        if not url:
            return {"parse": 0, "url": "", "msg": "播放参数缺失或影片不存在"}
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
        }
        if url.startswith("http"):
            result = {"parse": 0, "url": url, "header": headers}
            if ".m3u8" not in url.lower():
                result["format"] = "hls"
            return result
        token = self._ensure_token()
        api_path = "/api/app/media/m3u8/" + url.lstrip("/")
        timestamp = int(time.time())
        nonce = str(uuid.uuid4())
        message = token + "&" + api_path + "&&" + str(timestamp)
        message += "&" + nonce
        sign = self._hmac_sha1(message, REQ_KEY)
        signed = self.host + api_path
        signed += "?token=" + quote(token, safe="")
        signed += "&timestamp=%d&sign=%s&nonce=%s" % (timestamp, sign, nonce)
        return {"parse": 0, "url": signed, "header": headers}

    def proxy(self, params):
        params = params if isinstance(params, dict) else {}
        url = str(params.get("url") or "")
        if params.get("type") != "img" or not url.startswith("http"):
            return [404, "text/plain; charset=utf-8", b"not found"]
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
        }
        try:
            response = self.net.req(url, {
                "headers": headers,
                "timeout": 8000,
                "buffer": 3,
            })
        except Exception:
            return [502, "text/plain; charset=utf-8", b"fetch failed"]
        if not isinstance(response, dict) or response.get("error"):
            return [502, "text/plain; charset=utf-8", b"fetch failed"]
        code = response.get("code") or 0
        body = response.get("content") or b""
        if isinstance(body, str):
            body = body.encode("latin1", "ignore")
        if not 200 <= code < 300 or len(body) < 8:
            return [502, "text/plain; charset=utf-8", b"fetch failed"]
        if len(body) > 20 * 1024 * 1024:
            return [502, "text/plain; charset=utf-8", b"too large"]
        out = bytearray(body)
        for i in range(min(100, len(out))):
            out[i] ^= IMG_KEY[i % len(IMG_KEY)]
        if out[0] == 0xFF and out[1] == 0xD8:
            mime = "image/jpeg"
        elif out[0] == 0x89 and out[1] == 0x50:
            mime = "image/png"
        elif body[0:4] == b"RIFF" and body[8:12] == b"WEBP":
            return [200, "image/webp", bytes(body)]
        else:
            return [502, "text/plain; charset=utf-8", b"bad image"]
        return [200, mime, bytes(out)]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
