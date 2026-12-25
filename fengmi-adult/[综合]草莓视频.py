# 草莓视频 FongMi 爬虫 v1.1.0（Kavi，2026-12-23）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import datetime
import gzip
import hashlib
import json
import random
import re
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urlparse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE_URL = ("http"+"s://m.pfphkw.cn")
API_BASE = ('ht'+'tps://mapi.aecjmx.com')
PICTURE_HOST = ('https://'+'mvimg.changheai.com')
ROUTE_IDX = {
    "1": ("https:/"+"/idx.jzxfay.com"),
    "2": ('h'+'ttps://idx.ppzaxy.cn'),
}
ROUTE_TS = {
    "1": ('h'+'ttps://segs.jzxfay.com'),
    "2": ('https:/'+'/segs.ppzaxy.cn'),
}
UA = ("Moz"+"illa/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
API_KEY = ('W$S8PkNE'+'m0zkJKqU')
API_IV = ("ZV8^V"+"g!kpYh!uKKh")
SIGN_SUFFIX = ("Kasd"+"asxadanSQPdhhghjtyjttBh")
IMG_KEY = bytes.fromhex(("88ce35"+"562a6f085b53a00145444c445f"))
IMG_IV = bytes.fromhex(("d005d1"+"4d7ce6312ae54527a659be2c55"))
IDX_KEY = ("dv"+"R9K^MZaFA3XQPz")
MAX_BODY = 20 * 1_024 * 1024
PAGE_SIZE = 20
POSTER_RATIO = 1.23
CHANNELS = [
    (("4251"+"40436151791616"), '丝袜制服'),
    (('4'+'25140436168568832'), '国产剧场'),
    (("848427"+"733929168896"), '剧情连载'),
    (("4251"+"40436206317568"), '国产乱伦'),
    (('42'+'5140436181151744'), '主播网红'),
    (('42514043'+'6231483392'), '偷情约炮'),
    (("4251404"+"36265037824"), '多P换妻'),
    (('4'+'25140436252454912'), '骚话自慰'),
    (('4'+'25140436239872000'), '外围嫖娼'),
    (('4251404'+'36193734656'), '淫语对白'),
    (("505"+"196969939566592"), '情趣综艺'),
    (('42514043'+'6214706176'), '情侣夫妻'),
    (("98286"+"5361247014912"), '黑料泄密'),
    (("4251"+"40435979825152"), '丝袜·制服系列'),
    (("425140"+"435992408064"), '办公室系列'),
    (("425140"+"436004990976"), '校园·教师系列'),
    (("42"+"5140436126625792"), 'AV剧场'),
    (("42514"+"0436017573888"), '医院系列'),
    (("4251"+"40436030156800"), '空姐系列'),
    (('4'+'25140436046934016'), '乱伦系列'),
    (("425140"+"436059516928"), '野外露出'),
    (("4251"+"40436076294144"), '公交痴汉'),
    (('42'+'5140436101459968'), '风俗系列'),
    (('42514043'+'6114042880'), '调教系列'),
    (("4334388"+"24379150336"), '无码系列'),
    (('4'+'25140436290203648'), '欧美-丝袜制服'),
    (('4'+'25140436298592256'), '欧美-性爱剧场'),
    (('4251404'+'36311175168'), '欧美-多P混战'),
    (("425"+"140436323758080"), '欧美-野战车震'),
    (('87126741'+'3703790592'), '恐怖猎奇'),
    (("44335"+"8809620705280"), '动漫剧场'),
    (("4433"+"58901878616064"), '乱伦动漫'),
    (("443358"+"990391013376"), '校园动漫'),
    (("443359"+"116098498560"), '凌辱调教'),
    (("44"+"3359227650207744"), '科幻动漫'),
    (("44335"+"9463860826112"), '人妻动漫'),
    (("9864"+"36073740214272"), '3D国漫'),
    (('4'+'99761699500982272'), '韩国三级片'),
    (("500559"+"136264159232"), '港台三级片'),
]
ACTOR_AREAS = [
    '大陆',
    '欧美',
    '日本',
    '台湾',
]
ACTOR_PAGE_SIZE = 30
ZONES = [
    (("4251"+"40436386672640"), '剧情类'),
    (('42'+'5140436814491648'), '角色类'),
    (('42514043'+'7191979008'), '服装类'),
    (("4251404"+"37472997376"), '玩法类'),
    (('4'+'25140437733044224'), '场景类'),
    (('4'+'25140438039228416'), '体型类'),
    (('4251404'+'38042228614'), '写真类'),
    (("182"+"2878272040603648"), '风格类'),
]
FALLBACK_PIC = SITE_URL + ('/assets/'+'images/mine_head.png')
CHANNEL_GROUPS = [
    (("42514"+"0436139208704"), '国产'),
    (("4251"+"40435908521984"), '日本'),
    (("425140"+"436277620736"), '欧美'),
    (("443358"+"629596983296"), '动漫'),
    (("49"+"9760338168315904"), '三级片'),
]
RANK_KINDS = [
    ('rise', '热播榜'),
    ('week', '本周榜'),
    ('collect', '收藏榜'),
]
_AES_SBOX = (
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5,
    0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0,
    0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc,
    0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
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
for _i in range(256):
    _AES_INV_SBOX[_AES_SBOX[_i]] = _i
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _xtime(a):
    if a & 0x80:
        return ((a << 1) ^ 0x1b) & 0xff
    return (a << 1) & 0xff


def _gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p = p ^ a
        a = _xtime(a)
        b = b >> 1
    return p


_AES_M02 = tuple(_gmul(i, 0x02) for i in range(256))
_AES_M03 = tuple(_gmul(i, 0x03) for i in range(256))
_AES_M09 = tuple(_gmul(i, 0x09) for i in range(256))
_AES_M0B = tuple(_gmul(i, 0x0b) for i in range(256))
_AES_M0D = tuple(_gmul(i, 0x0d) for i in range(256))
_AES_M0E = tuple(_gmul(i, 0x0e) for i in range(256))


def _expand_key(key):
    ek = list(key)
    for i in range(10):
        t = ek[-4:]
        t = t[1:] + t[:1]
        t = [_AES_SBOX[b] for b in t]
        t[0] = t[0] ^ _AES_RCON[i]
        for _j in range(4):
            t = [t[k] ^ ek[-16 + k] for k in range(4)]
            ek = ek + t
    rounds = []
    for i in range(0, 176, 16):
        rounds.append(ek[i:i + 16])
    return rounds


def _encrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, 10):
        s = [_AES_SBOX[b] for b in s]
        s = [s[0], s[5], s[10], s[15],
             s[4], s[9], s[14], s[3],
             s[8], s[13], s[2], s[7],
             s[12], s[1], s[6], s[11]]
        o = [0] * 16
        for c in range(4):
            a0 = s[c * 4]
            a1 = s[c * 4 + 1]
            a2 = s[c * 4 + 2]
            a3 = s[c * 4 + 3]
            o[c * 4] = _AES_M02[a0] ^ _AES_M03[a1] ^ a2 ^ a3
            o[c * 4 + 1] = a0 ^ _AES_M02[a1] ^ _AES_M03[a2] ^ a3
            o[c * 4 + 2] = a0 ^ a1 ^ _AES_M02[a2] ^ _AES_M03[a3]
            o[c * 4 + 3] = _AES_M03[a0] ^ a1 ^ a2 ^ _AES_M02[a3]
        s = [a ^ b for a, b in zip(o, rk[r])]
    s = [_AES_SBOX[b] for b in s]
    s = [s[0], s[5], s[10], s[15],
         s[4], s[9], s[14], s[3],
         s[8], s[13], s[2], s[7],
         s[12], s[1], s[6], s[11]]
    return bytes(a ^ b for a, b in zip(s, rk[10]))


def _decrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[10])]
    for r in range(9, 0, -1):
        s = [s[0], s[13], s[10], s[7],
             s[4], s[1], s[14], s[11],
             s[8], s[5], s[2], s[15],
             s[12], s[9], s[6], s[3]]
        s = [_AES_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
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
    s = [s[0], s[13], s[10], s[7],
         s[4], s[1], s[14], s[11],
         s[8], s[5], s[2], s[15],
         s[12], s[9], s[6], s[3]]
    s = [_AES_INV_SBOX[b] for b in s]
    return bytes(a ^ b for a, b in zip(s, rk[0]))


def _unpad(data):
    if not data:
        raise ValueError(("aes e"+"mpty"))
    pad = data[-1]
    if pad < 1 or pad > 16:
        raise ValueError(("aes "+"padding"))
    if data[-pad:] != bytes([pad]) * pad:
        raise ValueError(('a'+'es padding'))
    return data[:-pad]


def aes_cbc_encrypt(data, key, iv):
    pad = 16 - (len(data) % 16)
    data = data + bytes([pad]) * pad
    rk = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        enc = _encrypt_block(blk, rk)
        out = out + enc
        prev = enc
    return bytes(out)


def aes_cbc_decrypt(data, key, iv):
    if not data or len(data) % 16 != 0:
        raise ValueError(("aes le"+"ngth"))
    rk = _expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(data), 16):
        blk = _decrypt_block(data[i:i + 16], rk)
        out = out + bytes(a ^ b for a, b in zip(blk, prev))
        prev = data[i:i + 16]
    return _unpad(bytes(out))


def aes_ecb_decrypt(data, key):
    if not data or len(data) % 16 != 0:
        raise ValueError(("aes "+"length"))
    rk = _expand_key(key)
    out = bytearray()
    for i in range(0, len(data), 16):
        out = out + _decrypt_block(data[i:i + 16], rk)
    return _unpad(bytes(out))


class NotFoundError(Exception):
    pass



class Spider(BaseSpider):
    def init(self, extend=""):
        self._crypto = None
        self._crypto_state = 0
        return None

    def _clean(self, value):
        if value is None:
            text = ""
        else:
            text = str(value)
        text = text.replace("$", "")
        text = text.replace("#", "")
        text = re.sub(r"\s+", " ", text)
        text = text.strip()
        return text

    def _sj(self):
        chars = ('ab'+'cdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789')
        out = ""
        for _i in range(16):
            out = out + chars[random.randrange(len(chars))]
        return out

    def _sign_serialize(self, value):
        if isinstance(value, list):
            parts = []
            for item in value:
                parts.append(self._sign_serialize(item))
            return "[" + ",".join(parts) + "]"
        if isinstance(value, dict):
            fields = []
            for key in sorted(value.keys()):
                raw = value[key]
                if raw is None:
                    raw = ""
                fields.append('"' + key + '":' + self._sign_serialize(raw))
            return "{" + ",".join(fields) + "}"
        if value is None:
            scalar = ""
        else:
            scalar = str(value)
        scalar = scalar.replace("\\", "\\\\")
        scalar = scalar.replace('"', '\\"')
        return '"' + scalar + '"'

    def _native_cbc_decrypt(self, raw):
        if self._crypto_state == 2:
            return None
        try:
            if self._crypto_state == 0:
                from java import jclass
                self._crypto = jclass(('com.gith'+'ub.catvod.utils.Crypto'))
                self._crypto_state = 1
            encoded = base64.b64encode(raw)
            encoded = encoded.decode("ascii")
            res = self._crypto.aes("AES/CBC", False, encoded, True, API_KEY, API_IV, True)
            if not isinstance(res, str):
                return None
            if res.startswith("String:"):
                return None
            return base64.b64decode(res)
        except Exception:
            self._crypto_state = 2
            return None

    def _api(self, path, params):
        body = {}
        for key in params.keys():
            if params[key] is not None:
                body[key] = params[key]
        body["client"] = "4"
        body["sjStr"] = self._sj()
        sign_text = self._sign_serialize(body) + SIGN_SUFFIX
        body["sign"] = hashlib.md5(sign_text.encode("utf-8")).hexdigest()
        plain = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        cipher = aes_cbc_encrypt(plain.encode("utf-8"), API_KEY.encode("utf-8"), API_IV.encode("utf-8"))
        payload = {}
        payload["ct"] = base64.b64encode(cipher).decode("ascii")
        headers = {}
        headers[("Content"+"-Type")] = ('a'+'pplication/json')
        headers["client"] = "4"
        headers[('U'+'ser-Agent')] = UA
        headers["Origin"] = SITE_URL
        headers["Referer"] = SITE_URL + "/main"
        options = {}
        options["method"] = "POST"
        options["postType"] = "json"
        options["data"] = payload
        options["headers"] = headers
        options["timeout"] = 0x1f40
        resp = self.net.req(API_BASE + path, options)
        if resp.get("error"):
            raise RuntimeError(str(resp["error"]))
        code = resp.get("code")
        if code is None or code < 200 or code >= 300:
            raise RuntimeError("草莓视频接口请求失败 HTTP %s" % code)
        text = resp.get("content") or ""
        text = text.strip()
        if text.startswith("{"):
            message = ""
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    message = str(parsed.get("message") or "")
            except Exception:
                message = ""
            if re.search(r"唯一编码:\d+ null", message):
                raise NotFoundError(message)
            raise RuntimeError("草莓视频接口返回异常 " + message)
        if text.startswith('"'):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            text = text[1:]
        if text.endswith('"'):
            text = text[:-1]
        raw = base64.b64decode(text)
        inner = self._native_cbc_decrypt(raw)
        if inner is None:
            inner = aes_cbc_decrypt(raw, API_KEY.encode("utf-8"), API_IV.encode("utf-8"))
        gz = base64.b64decode(inner)
        doc = gzip.decompress(gz)
        result = json.loads(doc.decode("utf-8"))
        if not isinstance(result, dict) or result.get("code") != 0:
            message = ""
            if isinstance(result, dict):
                message = str(result.get("message") or "")
            if re.search(r"唯一编码:\d+ null", message):
                raise NotFoundError(message)
            raise RuntimeError("草莓视频接口返回错误 " + message)
        return result.get("data")

    def _poster_path(self, cover):
        raw = self._clean(cover)
        if not raw:
            return ""
        parsed = urlparse(raw)
        if parsed.path:
            path = parsed.path
        else:
            path = raw
        if not path.startswith("/"):
            path = "/" + path
        if not path.endswith(".log"):
            path = path + ".log"
        if not re.match(r"^/[A-Za-z0-9/_.\-]+$", path):
            return ""
        if ".." in path:
            return ""
        return path

    def _poster(self, cover):
        path = self._poster_path(cover)
        if not path:
            return ""
        params = {}
        params["type"] = "img"
        params["u"] = path
        return self.proxyUrl(params)

    def _labels(self, record):
        names = []
        items = record.get(("lab"+"leList"))
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    name = self._clean(item.get(("la"+"bleName")))
                    if name and name not in names:
                        names.append(name)
        if not names and record.get(("labelNam"+"es2")):
            try:
                parsed = json.loads(str(record[('lab'+'elNames2')]))
                if isinstance(parsed, list):
                    for item in parsed:
                        name = self._clean(item)
                        if name and name not in names:
                            names.append(name)
            except Exception:
                names = names
        if not names and record.get(("labelNam"+"es")):
            name = self._clean(record[('labelNam'+'es')])
            if name:
                names.append(name)
        return names

    def _card(self, record):
        vid = record.get("id")
        if not vid:
            vid = record.get(('product'+'Id'))
        vid = str(vid or "")
        title = record.get("title")
        if not title:
            title = record.get(('productT'+'itle'))
        title = self._clean(title)
        if not vid or not title:
            return None
        channel_id = str(record.get(('cha'+'nnelId')) or "")
        vtype = str(record.get("type") or "2")
        vod_id = vid + "|" + channel_id + "|" + vtype
        cover = record.get("cover")
        if not cover:
            cover = record.get(("produ"+"ctCover"))
        times = self._clean(record.get("times"))
        if times:
            remarks = "蝴蝶影视 | " + times
        else:
            remarks = "蝴蝶影视"
        card = {}
        card["vod_id"] = vod_id
        card["vod_name"] = title
        card["vod_pic"] = self._poster(cover)
        card[('vod_'+'remarks')] = remarks
        style = {}
        style["type"] = "rect"
        style["ratio"] = POSTER_RATIO
        card["style"] = style
        return card

    def _cards(self, records):
        cards = []
        seen = {}
        if not isinstance(records, list):
            return cards
        for record in records:
            if not isinstance(record, dict):
                continue
            card = self._card(record)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen[card["vod_id"]] = True
            cards.append(card)
        return cards

    def _actor_card(self, record):
        actor_id = str(record.get("actorId") or "")
        name = self._clean(record.get(('actorNa'+'me')))
        if not actor_id or not name:
            return None
        pic = self._poster(record.get("actorUrl"))
        if not pic:
            pic = FALLBACK_PIC
        remarks = "蝴蝶影视"
        content_num = self._clean(record.get(("conte"+"ntNum")))
        if content_num:
            remarks = remarks + " · " + content_num + "部"
        subscribe_num = self._clean(record.get(('subscr'+'ibeNum')))
        if subscribe_num:
            remarks = remarks + " | 关注 " + subscribe_num
        if not content_num and not subscribe_num:
            introduction = self._clean(record.get(("introduc"+"tion")))
            if introduction:
                remarks = remarks + " | " + introduction
        card = {}
        card["vod_id"] = ("f"+"older/actor/") + actor_id
        card["vod_name"] = name
        card["vod_pic"] = pic
        card[('v'+'od_remarks')] = remarks
        card["vod_tag"] = "folder"
        style = {}
        style["type"] = "oval"
        style["ratio"] = 1.0
        card["style"] = style
        return card

    def _actor_cards(self, records):
        cards = []
        seen = {}
        if not isinstance(records, list):
            return cards
        for record in records:
            if not isinstance(record, dict):
                continue
            card = self._actor_card(record)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen[card["vod_id"]] = True
            cards.append(card)
        return cards

    def _label_card(self, record):
        label_id = str(record.get("lableId") or "")
        name = self._clean(record.get(('la'+'bleName')))
        if not label_id or not name:
            return None
        pic = self._poster(record.get("image"))
        if not pic:
            pic = FALLBACK_PIC
        remarks = "蝴蝶影视"
        content_num = self._clean(record.get(("con"+"tentNum")))
        if content_num:
            remarks = remarks + " · " + content_num + "部"
        card = {}
        card["vod_id"] = ("fo"+"lder/label/") + label_id
        card["vod_name"] = name
        card["vod_pic"] = pic
        card[("vod_rema"+"rks")] = remarks
        card["vod_tag"] = "folder"
        style = {}
        style["type"] = "rect"
        style["ratio"] = 1.0
        card["style"] = style
        return card

    def _label_cards(self, records):
        cards = []
        seen = {}
        if not isinstance(records, list):
            return cards
        for record in records:
            if not isinstance(record, dict):
                continue
            card = self._label_card(record)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen[card["vod_id"]] = True
            cards.append(card)
        return cards

    def _module_card(self, record):
        module_id = str(record.get("id") or "")
        name = self._clean(record.get(('mod'+'uleName')))
        if not module_id or not name:
            return None
        pic = ""
        products = record.get(("productl"+"ist"))
        if isinstance(products, list) and products and isinstance(products[0], dict):
            pic = self._poster(products[0].get(('productC'+'over')))
        if not pic:
            pic = FALLBACK_PIC
        remarks = "蝴蝶影视"
        product_total = self._clean(record.get(('product'+'Total')))
        if product_total:
            remarks = remarks + " · " + product_total + "部"
        card = {}
        card["vod_id"] = ('folder/m'+'odule/') + module_id
        card["vod_name"] = name
        card["vod_pic"] = pic
        card[('vod'+'_remarks')] = remarks
        card["vod_tag"] = "folder"
        style = {}
        style["type"] = "rect"
        style["ratio"] = POSTER_RATIO
        card["style"] = style
        return card

    def _module_cards(self, records):
        cards = []
        seen = {}
        if not isinstance(records, list):
            return cards
        for record in records:
            if not isinstance(record, dict):
                continue
            card = self._module_card(record)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen[card["vod_id"]] = True
            cards.append(card)
        return cards

    def _list_result(self, records, page):
        if page > 1:
            return self._empty_page(page)
        cards = self._cards(records)
        result = {}
        result["list"] = cards
        result["page"] = page
        result[("pagec"+"ount")] = 1
        result["limit"] = len(cards) if cards else PAGE_SIZE
        result["total"] = len(cards)
        return result

    def _page_result(self, data, page, limit=PAGE_SIZE, builder=None):
        records = []
        total = 0
        pages = 1
        if isinstance(data, dict):
            if isinstance(data.get("records"), list):
                records = data["records"]
            try:
                total = int(data.get("total") or 0)
            except Exception:
                total = 0
            try:
                pages = int(data.get("pages") or 0)
            except Exception:
                pages = 0
        if builder is None:
            cards = self._cards(records)
        else:
            cards = builder(records)
        if pages < 1:
            if cards and len(records) >= limit:
                pages = page + 1
            else:
                pages = page
        if total <= 0:
            total = len(cards)
        result = {}
        result["list"] = cards
        result["page"] = page
        result[('page'+'count')] = pages
        result["limit"] = limit
        result["total"] = total
        return result

    def _empty_page(self, page):
        result = {}
        result["list"] = []
        result["page"] = page
        result[('pagecou'+'nt')] = 1
        result["limit"] = PAGE_SIZE
        result["total"] = 0
        return result

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _filters(self):
        flag_options = []
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        option = {}
        option["n"] = "全部影片"
        option["v"] = ""
        flag_options.append(option)
        option = {}
        option["n"] = "只看精选"
        option["v"] = "1"
        flag_options.append(option)
        sort_options = []
        option = {}
        option["n"] = "最新上架"
        option["v"] = ""
        sort_options.append(option)
        option = {}
        option["n"] = "最多人看"
        option["v"] = "2"
        sort_options.append(option)
        option = {}
        option["n"] = "收藏最多"
        option["v"] = "4"
        sort_options.append(option)
        groups = []
        group = {}
        group["key"] = "isFlag"
        group["name"] = "范围"
        group["init"] = ""
        group["value"] = flag_options
        groups.append(group)
        group = {}
        group["key"] = ("oprat"+"ionType")
        group["name"] = "排序"
        group["init"] = ""
        group["value"] = sort_options
        groups.append(group)
        return groups

    def _actor_filters(self):
        sort_options = []
        option = {}
        option["n"] = "关注数"
        option["v"] = ""
        sort_options.append(option)
        option = {}
        option["n"] = "作品数"
        option["v"] = "works"
        sort_options.append(option)
        option = {}
        option["n"] = "首字母"
        option["v"] = "letter"
        sort_options.append(option)
        groups = []
        group = {}
        group["key"] = ('actorS'+'ort')
        group["name"] = "排序"
        group["init"] = ""
        group["value"] = sort_options
        groups.append(group)
        return groups

    def _sort_filters(self):
        sort_options = []
        option = {}
        option["n"] = "最新上架"
        option["v"] = ""
        sort_options.append(option)
        option = {}
        option["n"] = "最多人看"
        option["v"] = "2"
        sort_options.append(option)
        option = {}
        option["n"] = "收藏最多"
        option["v"] = "4"
        sort_options.append(option)
        groups = []
        group = {}
        group["key"] = ("opration"+"Type")
        group["name"] = "排序"
        group["init"] = ""
        group["value"] = sort_options
        groups.append(group)
        return groups

    def _yellow_filters(self):
        tab_options = []
        option = {}
        option["n"] = "推荐"
        option["v"] = ""
        tab_options.append(option)
        option = {}
        option["n"] = "最新"
        option["v"] = "1"
        tab_options.append(option)
        option = {}
        option["n"] = "最热"
        option["v"] = "2"
        tab_options.append(option)
        groups = []
        group = {}
        group["key"] = ("y"+"ellowTab")
        group["name"] = "网黄"
        group["init"] = ""
        group["value"] = tab_options
        groups.append(group)
        return groups

    def homeContent(self, filter):
        classes = []
        filters = {}
        for channel_id, channel_name in CHANNELS:
            item = {}
            item["type_id"] = channel_id
            item[('t'+'ype_name')] = channel_name
            classes.append(item)
            if filter:
                filters[channel_id] = self._filters()
        for group_id, group_name in CHANNEL_GROUPS:
            type_id = ('bo'+'utique:') + group_id
            item = {}
            item["type_id"] = type_id
            item[("typ"+"e_name")] = "精选·" + group_name
            classes.append(item)
            if filter:
                filters[type_id] = self._sort_filters()
        extra_classes = []
        extra_classes.append(("media", "传媒"))
        extra_classes.append(("module", "专栏"))
        extra_classes.append(("yellow", "网黄"))
        extra_classes.append(("today", "今日更新"))
        extra_classes.append(("past", "往期更新"))
        for type_id, type_name in extra_classes:
            item = {}
            item["type_id"] = type_id
            item[("ty"+"pe_name")] = type_name
            classes.append(item)
            if filter and type_id == "yellow":
                filters[type_id] = self._yellow_filters()
        for rank_kind, rank_name in RANK_KINDS:
            item = {}
            item["type_id"] = "rank:" + rank_kind
            item[("type_nam"+"e")] = "排行·" + rank_name
            classes.append(item)
        for area_name in ACTOR_AREAS:
            type_id = "actor:" + area_name
            item = {}
            item["type_id"] = type_id
            item[('typ'+'e_name')] = "演员·" + area_name
            classes.append(item)
            if filter:
                filters[type_id] = self._actor_filters()
        for zone_id, zone_name in ZONES:
            item = {}
            item["type_id"] = "zone:" + zone_id
            item[("type_nam"+"e")] = "专区·" + zone_name
            classes.append(item)
        result = {}
        result["class"] = classes
        if filter:
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        params = {}
        params[('channelI'+'d')] = CHANNELS[0][0]
        params["isFlag"] = 0
        params[('opratio'+'nType')] = 1
        params[('pageInde'+'x')] = 1
        params["pageSize"] = PAGE_SIZE
        data = self._api(('/io'+'sApi/iosChannel/getIosProductListByChannelId'), params)
        page = self._page_result(data, 1)
        return {"list": page["list"]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        extend = extend or {}
        type_id = str(tid or "")
        if type_id.startswith(("bouti"+"que:")):
            group_id = type_id[len(('bout'+'ique:')):]
            group_ids = []
            for known_id, known_name in CHANNEL_GROUPS:
                group_ids.append(known_id)
            if group_id not in group_ids:
                return self._empty_page(page)
            opration = 1
            if str(extend.get(('opratio'+'nType')) or "") == "2":
                opration = 2
            if str(extend.get(("oprat"+"ionType")) or "") == "4":
                opration = 4
            params = {}
            params[('channe'+'lGroupId')] = group_id
            params[("opration"+"Type")] = opration
            params[("p"+"ageIndex")] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api(('/'+'iosApi/iosRecommend/mustSeeProductList'), params)
            return self._page_result(data, page)
        if type_id == "media":
            params = {}
            params[('op'+'rationType')] = 1
            params[("pag"+"eIndex")] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api(("/i"+"osApi/iosChannel/getIosMediaProductList"), params)
            return self._page_result(data, page)
        if type_id == "module":
            params = {}
            params[("pageInde"+"x")] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api(('/io'+'sApi/iosChannel/getIosModulePageList'), params)
            return self._page_result(data, page, PAGE_SIZE, self._module_cards)
        if type_id.startswith(("folder/m"+"odule/")):
            module_id = type_id[len(('folder/m'+'odule/')):]
            if not module_id:
                return self._empty_page(page)
            params = {}
            params["moduleId"] = module_id
            params[('opratio'+'nType')] = 1
            params[('channelI'+'d')] = "0"
            params[('pag'+'eIndex')] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api(("/iosA"+"pi/iosChannel/getIosModuleList"), params)
            return self._page_result(data, page)
        if type_id == "yellow":
            tab = str(extend.get(('yell'+'owTab')) or "")
            if tab == "1" or tab == "2":
                params = {}
                params[('orderFl'+'ag')] = int(tab)
                params["pageIndex"] = page
                params["pageSize"] = PAGE_SIZE
                data = self._api("/iosApi/iosActor/getIosGcActorProductPage", params)
                return self._page_result(data, page)
            if page > 1:
                return self._empty_page(page)
            data = self._api("/iosApi/iosActor/getIosDomesticActorList", {})
            cards = self._actor_cards(data)
            result = {}
            result["list"] = cards
            result["page"] = page
            result["pagecount"] = 1
            result["limit"] = len(cards) if cards else PAGE_SIZE
            result["total"] = len(cards)
            return result
        if type_id == "today":
            params = {}
            params["channelId"] = ""
            params["flag"] = "0"
            params["pageIndex"] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api("/iosApi/iosChannel/getIosTodayChannelProductPageList", params)
            return self._page_result(data, page)
        if type_id == "past":
            if page > 1:
                return self._empty_page(page)
            cards = []
            today = datetime.date.today()
            for offset in range(1, 8):
                day = today - datetime.timedelta(days=offset)
                day_text = day.isoformat()
                card = {}
                card["vod_id"] = "folder/date/" + day_text
                card["vod_name"] = day_text + " 更新"
                card["vod_pic"] = FALLBACK_PIC
                card["vod_remarks"] = "蝴蝶影视"
                card["vod_tag"] = "folder"
                style = {}
                style["type"] = "rect"
                style["ratio"] = 1.0
                card["style"] = style
                cards.append(card)
            result = {}
            result["list"] = cards
            result["page"] = page
            result["pagecount"] = 1
            result["limit"] = len(cards)
            result["total"] = len(cards)
            return result
        if type_id.startswith("folder/date/"):
            day_text = type_id[len("folder/date/"):]
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", day_text):
                return self._empty_page(page)
            params = {}
            params["startDate"] = day_text
            params["pageIndex"] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api("/iosApi/iosRank/getIosPutAwayTimeRank", params)
            return self._page_result(data, page)
        if type_id.startswith("rank:"):
            rank_kind = type_id[len("rank:"):]
            if rank_kind == "rise":
                data = self._api("/iosApi/iosRank/iosGetTodaySoarRank", {})
                return self._list_result(data, page)
            if rank_kind == "collect":
                data = self._api("/iosApi/iosRank/iosGetTodayCollectRank", {})
                return self._list_result(data, page)
            if rank_kind == "week":
                week = self._api("/iosApi/iosRecommend/getIosCurWeek", {})
                if not isinstance(week, dict) or not week.get("weekNum"):
                    raise RuntimeError("草莓视频本周榜周次数据缺失")
                data = self._api("/iosApi/iosRecommend/iosQueryWeekProductListByBigChannelId", week)
                return self._list_result(data, page)
            return self._empty_page(page)
        if type_id.startswith("actor:"):
            area_name = type_id[len("actor:"):]
            if area_name not in ACTOR_AREAS:
                return self._empty_page(page)
            params = {}
            params["areaName"] = area_name
            sort = str(extend.get("actorSort") or "")
            if sort == "works":
                params["contentNumSort"] = "0"
            if sort == "letter":
                params["firstLetterSort"] = "0"
            params["pageIndex"] = page
            params["pageSize"] = ACTOR_PAGE_SIZE
            data = self._api("/iosApi/iosActor/iosFilterActorPage", params)
            return self._page_result(data, page, ACTOR_PAGE_SIZE, self._actor_cards)
        if type_id.startswith("folder/actor/"):
            actor_id = type_id[len("folder/actor/"):]
            if not actor_id:
                return self._empty_page(page)
            params = {}
            params["actorId"] = actor_id
            params["oprationType"] = 1
            params["pageIndex"] = page
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            params["pageSize"] = PAGE_SIZE
            data = self._api("/iosApi/iosActor/getIosActorProductList", params)
            return self._page_result(data, page)
        if type_id.startswith("zone:"):
            zone_id = type_id[len("zone:"):]
            zone_ids = []
            for known_id, known_name in ZONES:
                zone_ids.append(known_id)
            if zone_id not in zone_ids:
                return self._empty_page(page)
            params = {}
            params["labelClassifyId"] = zone_id
            params["pageIndex"] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api("/iosApi/iosRecommend/getIosLabelListWithClassifyId", params)
            return self._page_result(data, page, PAGE_SIZE, self._label_cards)
        if type_id.startswith("folder/label/"):
            label_id = type_id[len("folder/label/"):]
            if not label_id:
                return self._empty_page(page)
            params = {}
            params["lableId"] = label_id
            params["isFlag"] = 0
            params["oprationType"] = 1
            params["pageIndex"] = page
            params["pageSize"] = PAGE_SIZE
            data = self._api("/iosApi/iosRecommend/getIosProductListByLabelId", params)
            return self._page_result(data, page)
        is_flag = 0
        if str(extend.get("isFlag") or "") == "1":
            is_flag = 1
        opration = 1
        if str(extend.get("oprationType") or "") == "2":
            opration = 2
        if str(extend.get("oprationType") or "") == "4":
            opration = 4
        params = {}
        params["channelId"] = str(tid)
        params["isFlag"] = is_flag
        params["oprationType"] = opration
        params["pageIndex"] = page
        params["pageSize"] = PAGE_SIZE
        data = self._api("/iosApi/iosChannel/getIosProductListByChannelId", params)
        return self._page_result(data, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty_page(page)
        params = {}
        params["channelGroupId"] = ""
        params["keyWord"] = keyword
        params["orderFlag"] = 1
        params["pageIndex"] = page
        params["pageSize"] = PAGE_SIZE
        data = self._api("/iosApi/iosDetail/iosSearchLongVideoPage", params)
        return self._page_result(data, page)


    def _play_path(self, url):
        raw = str(url or "")
        raw = raw.strip()
        parsed = urlparse(raw)
        if parsed.path and parsed.netloc:
            return parsed.path
        if raw.startswith("/"):
            return raw
        return ""

    def _is_not_found(self, data):
        if not isinstance(data, dict):
            return False
        if data.get("id") or data.get("title"):
            return False
        fields = ["actorList", "lableList", "pictureList", "productList", "screenShotsMap"]
        for field in fields:
            value = data.get(field)
            if not isinstance(value, list) or len(value) != 0:
                return False
        for key in data.keys():
            if key not in fields and key != "visits":
                return False
        if "visits" in data and not isinstance(data["visits"], str):
            return False
        return True

    def _episode(self, record, route, is_main):
        path = self._play_path(record.get("url"))
        if not path:
            return ""
        if is_main:
            name = "正片"
            times = self._clean(record.get("times"))
            if times:
                name = name + " " + times
        else:
            name = self._clean(record.get("title"))
            if not name:
                name = str(record.get("id") or "")
        value = route + "@" + quote(path, safe="/")
        return name + "$" + value

    def _detail_one(self, vod_id):
        parts = str(vod_id).split("|")
        vid = parts[0]
        channel_id = ""
        vtype = "2"
        if len(parts) > 1:
            channel_id = parts[1]
        if len(parts) > 2 and parts[2]:
            vtype = parts[2]
        params = {}
        params["id"] = vid
        params["channelId"] = channel_id
        params["type"] = vtype
        data = self._api("/iosApi/iosDetail/getIosVideoDetail", params)
        if self._is_not_found(data):
            raise NotFoundError("未找到该影片")
        if not isinstance(data, dict) or not data.get("id") or not self._clean(data.get("title")):
            raise RuntimeError("草莓视频详情数据缺失，无法打开该影片")
        if not self._play_path(data.get("url")):
            raise RuntimeError("草莓视频正片播放地址缺失，无法打开该影片")
        resemble = []
        labels = data.get("lableList")
        if isinstance(labels, list) and labels and isinstance(labels[0], dict) and labels[0].get("lableId"):
            try:
                condition = []
                entry = {}
                entry["lableId"] = str(labels[0]["lableId"])
                condition.append(entry)
                rparams = {}
                rparams["id"] = str(data["id"])
                rparams["channelId"] = str(data.get("channelId") or channel_id)
                rparams["type"] = str(data.get("type") or vtype)
                rparams["lableConditionsIds"] = json.dumps(condition, ensure_ascii=False)
                rdata = self._api("/iosApi/iosDetail/getIosResembleList", rparams)
                records = []
                if isinstance(rdata, dict) and isinstance(rdata.get("records"), list):
                    records = rdata["records"]
                seen = {}
                seen[str(data["id"])] = True
                for record in records:
                    if not isinstance(record, dict) or not record.get("id"):
                        continue
                    rid = str(record["id"])
                    if rid in seen:
                        continue
                    if not self._play_path(record.get("url")):
                        continue
                    seen[rid] = True
                    resemble.append(record)
            except NotFoundError:
                resemble = []
            except Exception:
                resemble = []
        lines = []
        for route in ["1", "2"]:
            episodes = []
            main_ep = self._episode(data, route, True)
            episodes.append(main_ep)
            for record in resemble:
                ep = self._episode(record, route, False)
                if ep:
                    episodes.append(ep)
            lines.append("#".join(episodes))
        actors = []
        actor_list = data.get("actorList")
        if isinstance(actor_list, list):
            for item in actor_list:
                if isinstance(item, dict):
                    name = self._clean(item.get("actorName"))
                    if name and name not in actors:
                        actors.append(name)
        if actors:
            actor_text = " ".join(actors) + " 🦋 TG群: @tvshare23"
        else:
            actor_text = "🦋 TG群: @tvshare23"
        genres = self._labels(data)
        channel_name = self._clean(data.get("channelName"))
        title = self._clean(data.get("title"))
        divider = ""
        for _i in range(28):
            divider = divider + "━"
        content_lines = []
        content_lines.append("🦋 蝴蝶影视交流群: @tvshare23")
        content_lines.append("当前主站: " + SITE_URL)
        content_lines.append(divider)
        safe_title = title.replace("导演", "")
        content_lines.append(safe_title)
        if channel_name:
            content_lines.append("分类: " + channel_name.replace("导演", ""))
        if genres:
            content_lines.append("片源: " + " ".join(genres).replace("导演", ""))
        content_lines.append("编号: " + str(data["id"]))
        times = self._clean(data.get("times"))
        if times:
            content_lines.append("时长: " + times)
        create_time = str(data.get("createTime") or "")
        if len(create_time) >= 10:
            content_lines.append("日期: " + create_time[:10])
        if resemble:
            names = []
            for record in resemble[:6]:
                name = self._clean(record.get("title"))
                name = name.replace("导演", "")
                if name:
                    names.append(name)
            if names:
                content_lines.append("相关推荐: " + " / ".join(names))
        poster = self._poster(data.get("cover"))
        vod = {}
        vod["vod_id"] = str(vod_id)
        vod["vod_name"] = title
        vod["vod_pic"] = poster
        vod["vod_bg"] = poster
        vod["vod_background"] = poster
        vod["vod_banner"] = poster
        vod["vod_actor"] = actor_text
        vod["vod_director"] = "🦋 蝴蝶影视"
        vod["type_name"] = channel_name
        vod["vod_class"] = " ".join(genres)
        if times:
            vod["vod_remarks"] = "蝴蝶影视 | " + times
        else:
            vod["vod_remarks"] = "蝴蝶影视"
        if re.match(r"^\d{4}", create_time):
            vod["vod_year"] = create_time[:4]
        vod["vod_content"] = "\n".join(content_lines)
        vod["vod_play_from"] = "蝴蝶专线$$$蝴蝶备用线"
        vod["vod_play_url"] = "$$$".join(lines)
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        try:
            for vod_id in ids:
                vods.append(self._detail_one(vod_id))
        except NotFoundError as error:
            if len(ids) == 1:
                return {"list": []}
            return {"list": [], "msg": str(error)}
        except Exception as error:
            return {"list": [], "msg": str(error)}
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        route = "1"
        path = ""
        if "@" in raw:
            route, path = raw.split("@", 1)
            path = unquote(path)
        if route not in ROUTE_IDX:
            route = "1"
        if not path.startswith("/") or ".." in path:
            result = {}
            result["parse"] = 0
            result["url"] = ""
            result["msg"] = "草莓视频播放地址缺失，无法解析"
            return result
        params = {}
        params["type"] = "m3u8"
        params["r"] = route
        params["p"] = path
        url = self.proxyUrl(params)
        if "?" in url:
            url = url + "&format=.m3u8"
        else:
            url = url + "?format=.m3u8"
        headers = {}
        headers["User-Agent"] = UA
        result = {}
        result["parse"] = 0
        result["url"] = url
        result["header"] = headers
        return result

    def _fetch_bytes(self, url):
        headers = {}
        headers["User-Agent"] = UA
        options = {}
        options["headers"] = headers
        options["buffer"] = 3
        options["timeout"] = 8000
        resp = self.net.req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp["error"]))
        code = resp.get("code")
        if code != 200:
            raise RuntimeError("HTTP %s" % code)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        content = resp.get("content")
        if isinstance(content, str):
            content = content.encode("utf-8")
        if not content:
            raise RuntimeError("empty body")
        if len(content) > MAX_BODY:
            raise RuntimeError("body too large")
        return content

    def _mime(self, data):
        if len(data) >= 3 and data[0] == 0xff and data[1] == 0xd8 and data[2] == 0xff:
            return "image/jpeg"
        if len(data) >= 8 and data[:4] == b"\x89PNG":
            return "image/png"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        if len(data) >= 6 and data[:4] == b"GIF8":
            return "image/gif"
        return ""

    def _proxy_img(self, params):
        path = str(params.get("u") or "")
        if not re.match(r"^/[A-Za-z0-9/_.\-]+\.log$", path) or ".." in path:
            return [400, "text/plain", b"bad path"]
        raw = self._fetch_bytes(PICTURE_HOST + path)
        mime = self._mime(raw)
        if mime:
            return [200, mime, raw]
        plain = aes_cbc_decrypt(raw, IMG_KEY, IMG_IV)
        if len(plain) > MAX_BODY:
            return [502, "text/plain", b"too large"]
        mime = self._mime(plain)
        if not mime:
            return [502, "text/plain", b"bad image"]
        return [200, mime, plain]

    def _rewrite(self, text, play_path, ts_host):
        directory = play_path[:play_path.rfind("/") + 1]
        out = []
        for line in text.split("\n"):
            line = line.rstrip("\r")
            if line.startswith("#"):
                def repl(match):
                    uri = match.group(1)
                    if uri.startswith("http"):
                        return match.group(0)
                    if uri.startswith("/"):
                        return 'URI="' + ts_host + uri + '"'
                    return 'URI="' + ts_host + directory + uri + '"'
                line = re.sub(r'URI="([^"]+)"', repl, line)
                out.append(line)
            elif line == "":
                out.append(line)
            elif line.startswith("http"):
                out.append(line)
            elif line.startswith("/"):
                out.append(ts_host + line)
            else:
                out.append(ts_host + directory + line)
        result = "\n".join(out)
        if not result.endswith("\n"):
            result = result + "\n"
        return result

    def _proxy_m3u8(self, params):
        route = str(params.get("r") or "1")
        if route not in ROUTE_IDX:
            return [400, "text/plain", b"bad route"]
        path = str(params.get("p") or "")
        if not re.match(r"^/[A-Za-z0-9/_.\-]+$", path) or ".." in path:
            return [400, "text/plain", b"bad path"]
        raw = self._fetch_bytes(ROUTE_IDX[route] + path)
        text = raw.decode("utf-8")
        text = text.strip()
        cipher = base64.b64decode(text)
        plain = aes_ecb_decrypt(cipher, IDX_KEY.encode("utf-8"))
        playlist = plain.decode("utf-8")
        if not playlist.startswith("#EXTM3U"):
            return [502, "text/plain", b"bad playlist"]
        rewritten = self._rewrite(playlist, path, ROUTE_TS[route])
        body = rewritten.encode("utf-8")
        if len(body) > MAX_BODY:
            return [502, "text/plain", b"too large"]
        return [200, "application/vnd.apple.mpegurl", body]

    def proxy(self, params):
        params = params or {}
        kind = str(params.get("type") or "")
        try:
            if kind == "img":
                return self._proxy_img(params)
            if kind == "m3u8":
                return self._proxy_m3u8(params)
            return [404, "text/plain", b"not found"]
        except Exception as error:
            message = str(error)
            return [502, "text/plain", message.encode("utf-8")]

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        text = str(url or "")
        text = text.lower()
        if ".m3u8" in text:
            return True
        if "format=.m3u8" in text:
            return True
        return False

    def action(self, action):
        return {}

    def destroy(self):
        return None

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
