# 官方聚合 TVBox 爬虫 v4.0.0 免部署版（2026-12-21，OK 规范）
# 基于 Roman v1.0.1 分享版（备线接入）+ relay-worker.js v1.1.0
# 中继逻辑全量移植进 py：官方线 aibox → 789备线 → 云库备线
# 逐线降级，芒果跳过官方线直走备线，详情可手动切线：
# 零配置直接用，不需要部署 Cloudflare Worker，不需要填 ext.relay。
# 纯 TVBox/OK 规范写法：base.spider.Spider 基类 + requests/urllib
# 请求 + getProxyUrl/localProxy 本地代理，不依赖任何宿主私有接口。
# 清单/前缀缓存只存进程内存（OK 规范无持久化接口），宿主重启后
# 靠重新点播/自动重解析恢复。ext 可选：{"ad_filter":0} 关广告剔除。
import base64
import gzip
import hashlib
import hmac
import json
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from html import unescape
from urllib.parse import parse_qsl
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urljoin
from urllib.parse import urlparse

from lxml import etree

try:
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
except Exception:
    requests = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def getProxyUrl(self, *args, **kwargs):
                return ""


VERSION = "v4-1221-tvbox"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/126.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 8000
PAGE_SIZE = 30
CATEGORIES = [
    ["iqiyi_tv", "爱奇艺·电视剧"],
    ["iqiyi_movie", "爱奇艺·电影"],
    ["iqiyi_variety", "爱奇艺·综艺"],
    ["iqiyi_anime", "爱奇艺·动漫"],
    ["iqiyi_docu", "爱奇艺·纪录片"],
    ["iqiyi_short", "爱奇艺·短剧"],
    ["qq_tv", "腾讯·电视剧"],
    ["qq_movie", "腾讯·电影"],
    ["qq_variety", "腾讯·综艺"],
    ["qq_anime", "腾讯·动漫"],
    ["qq_docu", "腾讯·纪录片"],
    ["youku_tv", "优酷·电视剧"],
    ["youku_movie", "优酷·电影"],
    ["youku_variety", "优酷·综艺"],
    ["youku_anime", "优酷·动漫"],
    ["youku_docu", "优酷·纪录片"],
    ["mgtv_variety", "芒果·综艺"],
    ["mgtv_tv", "芒果·电视剧"],
    ["mgtv_movie", "芒果·电影"],
    ["bili_anime", "B站·番剧"],
    ["bili_guochuang", "B站·国创"],
    ["bili_tv", "B站·电视剧"],
    ["bili_movie", "B站·电影"],
    ["bili_docu", "B站·纪录片"],
    ["bili_variety", "B站·综艺"]
]
IQIYI_CHANNELS = {
    "iqiyi_tv": "2",
    "iqiyi_movie": "1",
    "iqiyi_variety": "6",
    "iqiyi_anime": "4",
    "iqiyi_docu": "3",
    "iqiyi_short": "35"
}
MGTV_CHANNELS = {
    "mgtv_variety": "1",
    "mgtv_tv": "2",
    "mgtv_movie": "3"
}
BILI_TYPES = {
    "bili_anime": "1",
    "bili_guochuang": "4",
    "bili_tv": "5",
    "bili_movie": "2",
    "bili_docu": "3",
    "bili_variety": "7"
}
QQ_CHANNELS = {
    "qq_tv": "100113",
    "qq_movie": "100173",
    "qq_variety": "100109",
    "qq_anime": "100119",
    "qq_docu": "100105"
}
YOUKU_SLUGS = {
    "youku_tv": "webtv",
    "youku_movie": "webmovie",
    "youku_variety": "webvariety",
    "youku_anime": "webcomic",
    "youku_docu": "webdocumentary"
}
QQ_OPTIONS = {
    "qq_tv": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新上架", "79"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["爱情", "1"],
            ["都市", "2"],
            ["青春", "3"],
            ["奇幻", "4"],
            ["武侠", "5"],
            ["古装", "6"],
            ["科幻", "7"],
            ["猎奇", "8"],
            ["竞技", "9"],
            ["传奇", "10"],
            ["逆袭", "19"],
            ["军旅", "11"],
            ["家庭", "12"],
            ["喜剧", "13"],
            ["悬疑", "14"],
            ["权谋", "15"],
            ["革命", "16"],
            ["现实", "17"],
            ["刑侦", "18"],
            ["民国", "20"],
            ["IP改编", "21"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["限免", "2"],
            ["会员", "3"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "0"],
            ["中国香港", "14"],
            ["中国台湾", "4"],
            ["美国", "8"],
            ["泰国", "9"],
            ["英国", "1"],
            ["韩国", "5"],
            ["日本", "10"],
            ["其他", "9999"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2"],
            ["2023", "3"],
            ["2022", "4"],
            ["2021", "5"],
            ["2020-2016", "6"],
            ["2015-2011", "7"],
            ["2010-2000", "8"],
            ["更早", "9"],
        ]],
        ["theater", "剧场", [
            ["剧场", "-1"],
            ["X剧场", "1"],
            ["板凳单元", "2"],
            ["萤火单元", "3"],
            ["十分剧场", "4"],
        ]],
        ["award", "获奖", [
            ["奖项", "-1"],
            ["白玉兰奖", "1"],
            ["飞天奖", "2"],
            ["金鹰奖", "3"],
        ]],
    ],
    "qq_movie": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "83"],
            ["高分好评", "81"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["动作", "4"],
            ["喜剧", "3"],
            ["爱情", "5"],
            ["科幻", "12"],
            ["犯罪", "6"],
            ["冒险", "7"],
            ["恐怖", "11"],
            ["动画", "15"],
            ["战争", "8"],
            ["悬疑", "10"],
            ["灾难", "25"],
            ["青春", "26"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "8"],
            ["付费", "4"],
            ["限免", "3300"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "100024"],
            ["中国香港", "100025"],
            ["中国台湾", "100026"],
            ["美国", "100029"],
            ["日本", "100027"],
            ["韩国", "100028"],
            ["泰国", "100031"],
            ["印度", "100030"],
            ["英国", "15"],
            ["法国", "16"],
            ["德国", "17"],
            ["加拿大", "18"],
            ["西班牙", "19"],
            ["意大利", "20"],
            ["澳大利亚", "21"],
            ["其他", "100033"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["即将上线", "999"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "2020"],
            ["2019", "20"],
            ["2018", "2018"],
            ["2017", "1"],
            ["2016", "2"],
            ["2015", "3"],
            ["2014", "4"],
            ["2013-2011", "5"],
            ["2010-2006", "6"],
            ["2005-2000", "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["其他", "10"],
        ]],
        ["producer", "出品方", [
            ["出品", "-1"],
            ["腾讯出品", "1"],
            ["索尼", "2"],
            ["派拉蒙", "3"],
            ["迪士尼", "4"],
            ["环球", "5"],
            ["华谊", "6"],
            ["华纳", "7"],
            ["光线", "8"],
            ["BBC", "10"],
            ["20世纪影业", "11"],
            ["开心麻花", "12"],
        ]],
        ["characteristic", "院线/网络", [
            ["其他", "-1"],
            ["院线电影", "1"],
            ["网络电影", "2"],
            ["独播", "5"],
            ["原声", "8"],
            ["粤语", "9"],
            ["获奖佳片", "6"],
        ]],
    ],
    "qq_variety": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["游戏", "10"],
            ["脱口秀", "2"],
            ["音乐舞台", "11"],
            ["情感", "12"],
            ["生活", "22"],
            ["职场", "20"],
            ["喜剧", "14"],
            ["美食", "19"],
            ["潮流运动", "21"],
            ["竞技", "24"],
            ["影视", "16"],
            ["电竞", "15"],
            ["推理", "25"],
            ["访谈", "3"],
            ["亲子", "17"],
            ["文化", "26"],
            ["互动", "23"],
            ["晚会", "6"],
            ["资讯", "7"],
        ]],
        ["ipay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "6"],
        ]],
        ["exclusive", "自制/独播", [
            ["出品", "-1"],
            ["腾讯自制", "1"],
            ["独播", "2"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["国内", "1"],
            ["海外", "2"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "7"],
            ["2018", "1"],
            ["2017", "2"],
            ["2016", "3"],
            ["2015", "4"],
            ["2014", "5"],
            ["2013", "6"],
            ["2012", "2012"],
            ["2011", "2011"],
            ["2010", "2010"],
            ["更早", "99"],
        ]],
    ],
    "qq_anime": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最近更新", "23"],
            ["高分好评", "85"],
        ]],
        ["iarea", "地区", [
            ["地区", "-1"],
            ["内地", "1"],
            ["日本", "2"],
            ["欧美", "3"],
            ["其他", "4"],
        ]],
        ["ipay", "免费/VIP", [
            ["资费", "-1"],
            ["免费", "867"],
            ["会员", "6"],
            ["限免", "3300"],
        ]],
        ["itype", "类型", [
            ["类型", "-1"],
            ["玄幻", "9"],
            ["科幻", "4"],
            ["奇幻", "21"],
            ["武侠", "13"],
            ["仙侠", "23"],
            ["都市", "24"],
            ["恋爱", "7"],
            ["搞笑", "1"],
            ["冒险", "2"],
            ["悬疑", "17"],
            ["竞技", "20"],
            ["日常", "15"],
            ["真人", "18"],
            ["治愈", "25"],
            ["游戏", "26"],
            ["异能", "27"],
            ["历史", "19"],
            ["古风", "28"],
            ["智斗", "29"],
            ["恐怖", "30"],
            ["美食", "31"],
            ["音乐", "32"],
            ["其他", "12"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "2024"],
            ["2023", "2023"],
            ["2022", "2022"],
            ["2021", "2021"],
            ["2020", "50"],
            ["2019", "11"],
            ["2018", "2018"],
            ["2017", "2017"],
            ["2016", "1"],
            ["2015", "2"],
            ["2014", "3"],
            ["2013", "4"],
            ["2012", "5"],
            ["2011", "6"],
            ["00年代", "7"],
            ["90年代", "8"],
            ["80年代", "9"],
            ["更早", "10"],
        ]],
        ["anime_status", "连载/完结", [
            ["状态", "-1"],
            ["即将上线", "46"],
            ["更新中", "44"],
            ["已完结", "45"],
        ]],
        ["item", "3D/2D", [
            ["画风", "1"],
            ["3D动画", "2"],
            ["2D动画", "3"],
            ["特摄", "4"],
            ["其他", "5"],
        ]],
    ],
    "qq_docu": [
        ["sort", "排序", [
            ["最热", "75"],
            ["最新", "74"],
            ["高分好评", "85"],
        ]],
        ["itrailer", "出品机构", [
            ["出品", "-1"],
            ["腾讯出品", "15"],
            ["央视", "8"],
            ["BBC", "1"],
            ["国家地理", "4"],
            ["探索频道", "3174"],
            ["HBO", "3175"],
            ["NHK", "2"],
            ["ITV", "3530"],
            ["历史频道", "7"],
        ]],
        ["itype", "分类", [
            ["类型", "-1"],
            ["自然", "4"],
            ["美食", "10"],
            ["社会", "3"],
            ["人文", "6"],
            ["历史", "1"],
            ["军事", "2"],
            ["科技", "8"],
            ["财经", "14"],
            ["探险", "15"],
            ["罪案", "7"],
            ["竞技", "12"],
            ["旅游", "11"],
        ]],
        ["iregion", "地区", [
            ["地区", "0"],
            ["国内", "1"],
            ["国外", "2"],
        ]],
        ["pay", "资费", [
            ["资费", "-1"],
            ["免费", "1"],
            ["会员", "2"],
            ["限免", "3"],
        ]],
        ["iyear", "年份", [
            ["年份", "-1"],
            ["2026", "2026"],
            ["2025", "2025"],
            ["2024", "1"],
            ["2023", "2"],
            ["2022", "3"],
            ["2021", "4"],
            ["2020", "5"],
            ["2019-2015", "6"],
            ["2014-2010", "7"],
            ["2009-2005", "8"],
            ["更早", "9"],
        ]],
    ],
}


# ---------------------------------------------------------------------------
# 内置解析中继（原 relay-worker.js 全部逻辑移植，免部署）
#
# 上游 SoPlayer (aibox.eu.org)：入口页 meta x-r2 给出轮换的 API 前缀，
# 请求带 Accept: application/vnd.soplayer.v1;key=<临时 P-256 公钥> 与
# 固定 Origin/Referer，响应为 ECDH P-256 + HKDF-SHA256(info=
# "SoPlayer response v1") + AES-256-GCM 加密的 gzip JSON。
# HLS 签名清单约 20 秒过期：解析后立刻抓清单、剔异域广告切片、
# 绝对化地址，改写后清单存进程内存（6 小时），播放器经
# 本地 proxy 重拉清单，不再碰过期签名地址。芒果等上游代理域
# (tyghyj.com) 切片同样经本地 proxy 回源并先探活，探活不过明确报错。
#
# 加密优先用真机环境可能有的 cryptography / PyCryptodome，
# 没有则纯 Python 实现（P-256 ECDH、AES-GCM、HKDF）兜底，
# 不引入任何需要 pip 安装的依赖。
# ---------------------------------------------------------------------------

ENTRY_ORIGIN = "https://aibox.eu.org"
RELAY_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)
PREFIX_TTL = 10 * 60
PLAYLIST_TTL = 6 * 60 * 60
BACKUP_PLAYLIST_TTL = 60 * 60
RESULT_TTL = 30 * 60
WSYZY_RESULT_TTL = 6 * 60 * 60
UPSTREAM_TIMEOUT_MS = 45000
PLAYLIST_TIMEOUT_MS = 20000
BACKUP_TIMEOUT_MS = 20000
DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
LINE_LABELS = {
    "aibox": "官方线",
    "789": "789备线",
    "wsyzy": "云库备线",
}

_prefix_cache = {"prefix": "", "at": 0}
_playlist_cache = {}
_result_cache = {}
_force_pure_crypto = False


def _b64url_encode(raw):
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _b64_decode_text(value):
    text = str(value or "").strip().replace("-", "+").replace("_", "/")
    while len(text) % 4:
        text += "="
    return base64.b64decode(text).decode("utf-8", "ignore")


# ---- 纯 Python P-256 ECDH -------------------------------------------------

_P256_P = (1 << 256) - (1 << 224) + (1 << 192) + (1 << 96) - 1
_P256_A = _P256_P - 3
_P256_B = int(
    "5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b", 16)
_P256_G = (
    int("6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296", 16),
    int("4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5", 16),
)
_P256_N = int(
    "ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551", 16)


def _p256_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _P256_P == 0:
        return None
    if p1 == p2:
        slope = (3 * x1 * x1 + _P256_A) * pow(2 * y1, _P256_P - 2, _P256_P)
    else:
        slope = (y2 - y1) * pow((x2 - x1) % _P256_P, _P256_P - 2, _P256_P)
    slope %= _P256_P
    x3 = (slope * slope - x1 - x2) % _P256_P
    y3 = (slope * (x1 - x3) - y1) % _P256_P
    return (x3, y3)


def _p256_mul(scalar, point):
    result = None
    addend = point
    k = scalar
    while k:
        if k & 1:
            result = _p256_add(result, addend)
        addend = _p256_add(addend, addend)
        k >>= 1
    return result


def _p256_parse_pub(raw):
    if len(raw) != 65 or raw[0] != 4:
        raise ValueError("bad P-256 public key")
    x = int.from_bytes(raw[1:33], "big")
    y = int.from_bytes(raw[33:65], "big")
    if (y * y - (x * x * x + _P256_A * x + _P256_B)) % _P256_P != 0:
        raise ValueError("P-256 point not on curve")
    return (x, y)


def _p256_pub_bytes(point):
    return b"\x04" + point[0].to_bytes(32, "big") + point[1].to_bytes(32, "big")


# ---- 纯 Python AES（仅加密块，GCM 的 CTR/GHASH 都只需要正向）------------

def _gf_mul(a, b):
    result = 0
    for _ in range(8):
        if b & 1:
            result ^= a
        high = a & 0x80
        a = (a << 1) & 0xFF
        if high:
            a ^= 0x1B
        b >>= 1
    return result


def _build_sbox():
    sbox = []
    for value in range(256):
        inv = 0
        if value:
            # GF(2^8) 求逆：a^254
            result = 1
            base = value
            exp = 254
            while exp:
                if exp & 1:
                    result = _gf_mul(result, base)
                base = _gf_mul(base, base)
                exp >>= 1
            inv = result
        s = inv
        for shift in (1, 2, 3, 4):
            s ^= ((inv << shift) | (inv >> (8 - shift))) & 0xFF
        sbox.append((s ^ 0x63) & 0xFF)
    return sbox


_AES_SBOX = _build_sbox()
_AES_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40,
             0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]


class _PureAES(object):
    def __init__(self, key):
        if len(key) not in (16, 24, 32):
            raise ValueError("bad AES key length")
        nk = len(key) // 4
        self.rounds = nk + 6
        words = [list(key[i * 4:(i + 1) * 4]) for i in range(nk)]
        for i in range(nk, 4 * (self.rounds + 1)):
            temp = list(words[i - 1])
            if i % nk == 0:
                temp = temp[1:] + temp[:1]
                temp = [_AES_SBOX[b] for b in temp]
                temp[0] ^= _AES_RCON[i // nk - 1]
            elif nk > 6 and i % nk == 4:
                temp = [_AES_SBOX[b] for b in temp]
            words.append([words[i - nk][j] ^ temp[j] for j in range(4)])
        self.round_keys = []
        for r in range(self.rounds + 1):
            round_key = []
            for word in words[r * 4:(r + 1) * 4]:
                round_key.extend(word)
            self.round_keys.append(round_key)

    def encrypt_block(self, block):
        state = [block[i] ^ self.round_keys[0][i] for i in range(16)]
        for rnd in range(1, self.rounds + 1):
            state = [_AES_SBOX[b] for b in state]
            # ShiftRows：state 按列主序，行 r 左移 r
            shifted = [0] * 16
            for row in range(4):
                for col in range(4):
                    shifted[col * 4 + row] = state[((col + row) % 4) * 4 + row]
            state = shifted
            if rnd < self.rounds:
                mixed = [0] * 16
                for col in range(4):
                    c = state[col * 4:(col + 1) * 4]
                    mixed[col * 4 + 0] = (_gf_mul(c[0], 2) ^ _gf_mul(c[1], 3)
                                          ^ c[2] ^ c[3])
                    mixed[col * 4 + 1] = (c[0] ^ _gf_mul(c[1], 2)
                                          ^ _gf_mul(c[2], 3) ^ c[3])
                    mixed[col * 4 + 2] = (c[0] ^ c[1] ^ _gf_mul(c[2], 2)
                                          ^ _gf_mul(c[3], 3))
                    mixed[col * 4 + 3] = (_gf_mul(c[0], 3) ^ c[1] ^ c[2]
                                          ^ _gf_mul(c[3], 2))
                state = mixed
            state = [state[i] ^ self.round_keys[rnd][i] for i in range(16)]
        return bytes(state)

    def decrypt_block(self, block):
        inv_sbox = [0] * 256
        for i, value in enumerate(_AES_SBOX):
            inv_sbox[value] = i
        state = [block[i] ^ self.round_keys[self.rounds][i]
                 for i in range(16)]
        for rnd in range(self.rounds - 1, -1, -1):
            # InvShiftRows：行 r 右移 r
            shifted = [0] * 16
            for row in range(4):
                for col in range(4):
                    shifted[col * 4 + row] = \
                        state[((col - row) % 4) * 4 + row]
            state = [inv_sbox[b] for b in shifted]
            state = [state[i] ^ self.round_keys[rnd][i]
                     for i in range(16)]
            if rnd > 0:
                mixed = [0] * 16
                for col in range(4):
                    c = state[col * 4:(col + 1) * 4]
                    mixed[col * 4 + 0] = (
                        _gf_mul(c[0], 14) ^ _gf_mul(c[1], 11)
                        ^ _gf_mul(c[2], 13) ^ _gf_mul(c[3], 9))
                    mixed[col * 4 + 1] = (
                        _gf_mul(c[0], 9) ^ _gf_mul(c[1], 14)
                        ^ _gf_mul(c[2], 11) ^ _gf_mul(c[3], 13))
                    mixed[col * 4 + 2] = (
                        _gf_mul(c[0], 13) ^ _gf_mul(c[1], 9)
                        ^ _gf_mul(c[2], 14) ^ _gf_mul(c[3], 11))
                    mixed[col * 4 + 3] = (
                        _gf_mul(c[0], 11) ^ _gf_mul(c[1], 13)
                        ^ _gf_mul(c[2], 9) ^ _gf_mul(c[3], 14))
                state = mixed
        return bytes(state)


def _aes_cbc_decrypt(key, iv, cipher):
    """AES-CBC 解密（789 直链），库优先、纯 Python 兜底，去 PKCS7。"""
    plain = None
    if not _force_pure_crypto:
        try:
            from cryptography.hazmat.primitives.ciphers import (
                Cipher, algorithms, modes)
            decryptor = Cipher(
                algorithms.AES(key), modes.CBC(iv)).decryptor()
            plain = decryptor.update(cipher) + decryptor.finalize()
        except ImportError:
            plain = None
        try:
            if plain is None:
                try:
                    from Cryptodome.Cipher import AES
                except Exception:
                    from Crypto.Cipher import AES
                plain = AES.new(key, AES.MODE_CBC, iv=iv).decrypt(cipher)
        except ImportError:
            plain = None
    if plain is None:
        aes = _PureAES(key)
        out = bytearray()
        previous = iv
        for off in range(0, len(cipher), 16):
            block = cipher[off:off + 16]
            decrypted = aes.decrypt_block(block)
            out.extend(decrypted[i] ^ previous[i] for i in range(16))
            previous = block
        plain = bytes(out)
    if plain:
        pad = plain[-1]
        if 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad:
            plain = plain[:-pad]
    return plain


def _ghash_mul(x, y):
    # GF(2^128)，GCM 约定多项式 x^128+x^7+x^2+x+1（反射表示）
    z = 0
    v = y
    for i in range(128):
        if (x >> (127 - i)) & 1:
            z ^= v
        if v & 1:
            v = (v >> 1) ^ (0xE1 << 120)
        else:
            v >>= 1
    return z


def _pure_aes_gcm_decrypt(key, iv, aad, cipher_and_tag):
    if len(iv) != 12 or len(cipher_and_tag) < 16:
        raise ValueError("bad GCM input")
    cipher = cipher_and_tag[:-16]
    tag = cipher_and_tag[-16:]
    aes = _PureAES(key)
    h = int.from_bytes(aes.encrypt_block(b"\x00" * 16), "big")

    def ghash(data_list):
        acc = 0
        for data in data_list:
            for off in range(0, len(data), 16):
                chunk = data[off:off + 16]
                block = chunk + b"\x00" * (16 - len(chunk))
                acc = _ghash_mul(acc ^ int.from_bytes(block, "big"), h)
        return acc

    lengths = (len(aad) * 8).to_bytes(8, "big") + \
        (len(cipher) * 8).to_bytes(8, "big")
    s = ghash([aad, cipher, lengths])
    j0 = iv + b"\x00\x00\x00\x01"
    expected = (s ^ int.from_bytes(aes.encrypt_block(j0), "big")) \
        .to_bytes(16, "big")
    if not hmac.compare_digest(expected, tag):
        raise ValueError("AES-GCM tag mismatch")
    plain = bytearray()
    counter = 1
    for off in range(0, len(cipher), 16):
        counter += 1
        keystream = aes.encrypt_block(iv + counter.to_bytes(4, "big"))
        chunk = cipher[off:off + 16]
        plain.extend(chunk[i] ^ keystream[i] for i in range(len(chunk)))
    return bytes(plain)


def _hkdf_sha256(ikm, salt, info, length):
    if not salt:
        salt = b"\x00" * 32
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b""
    block = b""
    counter = 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]),
                         hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


# ---- 密钥对 / 共享密钥 / 解密：库优先，纯 Python 兜底 ----------------------
# keypair 形态: (kind, private, public_bytes)
#   kind = "cryptography" | "cryptodome" | "pure"

def _gen_keypair():
    if not _force_pure_crypto:
        try:
            from cryptography.hazmat.primitives.asymmetric import ec
            from cryptography.hazmat.primitives import serialization
            private = ec.generate_private_key(ec.SECP256R1())
            public = private.public_key().public_bytes(
                serialization.Encoding.X962,
                serialization.PublicFormat.UncompressedPoint)
            return ("cryptography", private, public)
        except Exception:
            pass
        try:
            try:
                from Cryptodome.PublicKey import ECC
            except Exception:
                from Crypto.PublicKey import ECC
            private = ECC.generate(curve="P-256")
            point = private.public_key().pointQ
            public = _p256_pub_bytes((int(point.x), int(point.y)))
            return ("cryptodome", private, public)
        except Exception:
            pass
    while True:
        scalar = int.from_bytes(os.urandom(32), "big")
        if 1 <= scalar < _P256_N:
            break
    return ("pure", scalar, _p256_pub_bytes(_p256_mul(scalar, _P256_G)))


def _derive_shared(keypair, server_public):
    kind, private, _public = keypair
    if kind == "cryptography":
        from cryptography.hazmat.primitives.asymmetric import ec
        peer = ec.EllipticCurvePublicKey.from_encoded_point(
            ec.SECP256R1(), server_public)
        return private.exchange(ec.ECDH(), peer)
    if kind == "cryptodome":
        try:
            from Cryptodome.PublicKey import ECC
        except Exception:
            from Crypto.PublicKey import ECC
        x, y = _p256_parse_pub(server_public)
        peer = ECC.construct(curve="P-256", point_x=x, point_y=y)
        shared_point = peer.pointQ * int(private.d)
        return int(shared_point.x).to_bytes(32, "big")
    shared_point = _p256_mul(private, _p256_parse_pub(server_public))
    if shared_point is None:
        raise ValueError("ECDH shared point is infinity")
    return shared_point[0].to_bytes(32, "big")


def _aes_gcm_decrypt(key, iv, aad, cipher_and_tag):
    if not _force_pure_crypto:
        try:
            from cryptography.hazmat.primitives.ciphers.aead import AESGCM
            return AESGCM(key).decrypt(iv, cipher_and_tag, aad)
        except ImportError:
            pass
        except Exception:
            raise
        try:
            try:
                from Cryptodome.Cipher import AES
            except Exception:
                from Crypto.Cipher import AES
            cipher_obj = AES.new(key, AES.MODE_GCM, nonce=iv)
            cipher_obj.update(aad)
            return cipher_obj.decrypt_and_verify(
                cipher_and_tag[:-16], cipher_and_tag[-16:])
        except ImportError:
            pass
    return _pure_aes_gcm_decrypt(key, iv, aad, cipher_and_tag)


def _registrable_domain(host):
    parts = str(host or "").split(".")
    if len(parts) <= 2:
        return str(host or "")
    return ".".join(parts[-2:])


def _is_proxy_host(host):
    host = str(host or "")
    return host == "tyghyj.com" or host.endswith(".tyghyj.com")


class _UpstreamError(RuntimeError):
    def __init__(self, message, status=0, payload=None):
        RuntimeError.__init__(self, message)
        self.status = status
        self.payload = payload


def _clean(value):
    text = str(value or "")
    text = re.sub(r"<[^>]*>", " ", text)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _clean_name(value):
    text = _clean(value).replace("$", " ").replace("#", " ")
    return re.sub(r"\s+", " ", text).strip()


def _https_url(url):
    text = str(url or "").strip()
    if text.startswith("//"):
        text = "https:" + text
    if text.startswith("http://"):
        text = "https://" + text[7:]
    return text


def _make_id(platform, page_url, title, poster):
    parts = [
        platform,
        quote(str(page_url or ""), safe=""),
        quote(str(title or ""), safe=""),
        quote(str(poster or ""), safe="")
    ]
    return "@@".join(parts)


def _parse_id(video_id):
    parts = str(video_id or "").split("@@")
    if len(parts) < 2:
        return None
    try:
        url = unquote(parts[1] or "")
        title = unquote(parts[2]) if len(parts) > 2 else ""
        poster = unquote(parts[3]) if len(parts) > 3 else ""
    except Exception:
        return None
    if not url.startswith("http"):
        return None
    return {
        "platform": parts[0],
        "url": url,
        "title": title,
        "poster": poster
    }


def _platform_name(platform):
    names = {
        "iqiyi": "爱奇艺",
        "mgtv": "芒果TV",
        "bili": "B站",
        "youku": "优酷",
        "migu": "咪咕",
        "qq": "腾讯视频"
    }
    return names.get(platform) or "官方站"


def _play_lines(platform):
    lines = [
        ("aibox", "官方线"),
        ("789", "789备线"),
        ("wsyzy", "云库备线"),
    ]
    if platform == "mgtv":
        return lines[1:]
    return lines


def _via_for_flag(flag, platform):
    for via, name in _play_lines(platform):
        if flag == name or flag == via:
            return via
    return "auto"


def _episode_value(ep_url, title, ep_index, ep_name):
    return "@@".join([
        quote(ep_url, safe=""),
        quote(title or "", safe=""),
        str(ep_index or 1),
        quote(ep_name or "", safe=""),
    ])


def _detect_platform(page_url):
    host = urlparse(str(page_url or "")).hostname or ""
    if host == "v.qq.com" or host.endswith(".qq.com"):
        return "qq"
    if host.endswith("iqiyi.com"):
        return "iqiyi"
    if host.endswith("youku.com"):
        return "youku"
    if host.endswith("mgtv.com"):
        return "mgtv"
    if host.endswith("bilibili.com"):
        return "bilibili"
    return None


def _line_error(code, message, status=0):
    return _UpstreamError(
        message, status or 502,
        {"error": {"code": code, "message": message}})


def _normalize_title(value):
    text = re.sub(r"<[^>]*>", " ", str(value or ""))
    text = re.sub(r"[\s　·・:：\-—_]", "", text)
    return text.strip().lower()


def _title_candidates(title):
    raw = str(title or "").strip()
    out = []

    def push(value):
        normalized = _normalize_title(value)
        if normalized and normalized not in out:
            out.append(normalized)

    chinese = ["", "一", "二", "三", "四", "五",
               "六", "七", "八", "九", "十"]
    season = None
    match = re.search(r"第([一二三四五六七八九十\d]+)季", raw)
    if match:
        if match.group(1).isdigit():
            season = int(match.group(1))
        elif match.group(1) in chinese:
            season = chinese.index(match.group(1))
        if not season or season < 1:
            season = None
    base = re.sub(r"第[一二三四五六七八九十\d]+季.*$", "", raw)
    base = re.sub(r"\s*season\s*\d+.*$", "", base, flags=re.I).strip()
    push(raw)
    if season is not None and base:
        if season < len(chinese) and chinese[season]:
            push(base + "第" + chinese[season] + "季")
        push(base + "第%s季" % season)
        if season == 1:
            push(base)
    elif base:
        push(base)
        push(base + "第一季")
        push(base + "第1季")
    push(re.sub(r"[（(].*?[）)]\s*$", "", raw))
    return out


def _parse_episode_number(ep_name, ep_index):
    name = str(ep_name or "")
    match = (re.search(r"第\s*(\d+)\s*[集期话回]", name)
             or re.match(r"^\s*(\d+)\s*$", name)
             or re.search(r"(\d+)\s*[集期]\s*[上下中]?", name))
    if match:
        return int(match.group(1))
    try:
        index = int(ep_index)
    except Exception:
        return None
    return index if index > 0 else None


def _parse_wsyzy_episodes(play_url):
    best = []
    for line in str(play_url or "").split("$$$"):
        episodes = []
        for part in line.split("#"):
            if "$" not in part:
                continue
            name, uri = part.split("$", 1)
            name = name.strip()
            uri = uri.strip()
            if name and re.match(r"https?://", uri):
                episodes.append({"name": name, "url": uri})
        if len(episodes) > len(best):
            best = episodes
    return best


def _card(platform, page_url, title, poster, remarks):
    return {
        "vod_id": _make_id(platform, page_url, title, poster),
        "vod_name": _clean(title),
        "vod_pic": _https_url(poster),
        "vod_remarks": _clean(remarks),
        "style": {
            "type": "rect",
            "ratio": 0.75
        }
    }


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = ENTRY_ORIGIN
        self.options = {}
        self.youku_cache = {}

    def init(self, extend=""):
        # 零配置：ext 不填即可。旧版 ext.relay 不再需要（填了也忽略，
        # 解析全部在蜘蛛内完成）；可选 {"ad_filter":0} 关广告剔除。
        self.options = {}
        self.siteUrl = ENTRY_ORIGIN
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text and not text.startswith("http"):
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                self.options = parsed if isinstance(parsed, dict) else {}
        return None

    def isVideoFormat(self, url):
        text = str(url or "")
        if "type=pl" in text or "type=seg" in text:
            return True
        path = text.split("?")[0].lower()
        return path.endswith(
            (".m3u8", ".mp4", ".mpd", ".mkv", ".flv", ".ts")
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.youku_cache = {}
        return None

    def _headers(self, accept):
        return {
            "User-Agent": UA,
            "Accept": accept,
            "Accept-Language": "zh-CN,zh;q=0.9"
        }

    def _request(self, url, accept, method="GET", body=None, extra=None):
        headers = self._headers(accept)
        if extra:
            headers.update(extra)
        try:
            code, resp_headers, raw = self._raw_request(
                url, method=method, headers=headers,
                body=body if method == "POST" else None,
                timeout_ms=TIMEOUT_MS)
        except Exception as error:
            raise RuntimeError(str(error))
        return {
            "code": code,
            "headers": resp_headers,
            "content": raw.decode("utf-8", "ignore"),
            "error": "",
        }

    def _content_text(self, resp):
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            return content.decode("utf-8", "ignore")
        return str(content)

    def _fetch_json(self, url, method="GET", body=None, extra=None):
        resp = self._request(
            url,
            "application/json,text/plain,*/*",
            method,
            body,
            extra
        )
        return self._json_from_resp(resp, url)

    def _json_from_resp(self, resp, url):
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code") or 0
        text = self._content_text(resp)
        try:
            data = json.loads(text)
        except Exception:
            data = None
        if code < 200 or code >= 300:
            message = ""
            if isinstance(data, dict):
                error = data.get("error")
                if isinstance(error, dict) and error.get("message"):
                    message = str(error.get("message"))
            raise _UpstreamError(
                message or ("请求失败 HTTP %s" % code),
                code,
                data
            )
        if not isinstance(data, dict):
            raise RuntimeError("响应不是 JSON: " + url)
        return data

    def _fetch_text(self, url):
        resp = self._request(
            url,
            "text/html,application/xhtml+xml,*/*"
        )
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise _UpstreamError("请求失败 HTTP %s" % code, code)
        return self._content_text(resp)

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_result(self, items, page, raw_count, has_next, exact=0):
        if exact and exact > 0:
            pagecount = -(-exact // PAGE_SIZE)
            if pagecount < 1:
                pagecount = 1
            return {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": exact
            }
        if not items and not raw_count:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        if has_next or (has_next is None and raw_count >= PAGE_SIZE):
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": PAGE_SIZE,
                "total": page * PAGE_SIZE
            }
        total = (page - 1) * PAGE_SIZE + len(items)
        return {
            "list": items,
            "page": page,
            "pagecount": page if total else 1,
            "limit": PAGE_SIZE,
            "total": total
        }

    def _iqiyi_category(self, channel_id, page):
        url = (
            "https://pcw-api.iqiyi.com/search/recommend/list"
            "?channel_id=%s&data_type=1&mode=24&page_id=%s&ret_num=30"
            % (channel_id, page)
        )
        data = self._fetch_json(url)
        if data.get("code") != "A00000":
            raise RuntimeError(
                "爱奇艺目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            play_url = _https_url(row.get("playUrl") or "")
            title = _clean(row.get("name") or row.get("title") or "")
            if not play_url or not title:
                continue
            remarks = "爱奇艺"
            if row.get("latestOrder") and row.get("videoCount"):
                remarks += " · 更新至%s/%s集" % (
                    row.get("latestOrder"),
                    row.get("videoCount")
                )
            elif row.get("focus"):
                remarks += " · " + _clean(row.get("focus"))
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                row.get("imageUrl") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        return self._page_result(items, page, len(rows), has_next)

    def _mgtv_category(self, channel_id, page):
        url = (
            "https://pianku.api.mgtv.com/rider/list/pcweb/v3"
            "?allowedRC=1&platform=pcweb&channelId=%s&pn=%s"
            "&pc=30&hudong=1&_support=10000000"
            % (channel_id, page)
        )
        data = self._fetch_json(url)
        try:
            code = int(data.get("code") or 0)
        except Exception:
            code = 0
        if code != 200:
            raise RuntimeError(
                "芒果目录接口异常: %s"
                % (data.get("code") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("hitDocs") or []
        items = []
        for row in rows:
            row = row or {}
            if not row.get("clipId") or not row.get("playPartId"):
                continue
            play_url = "https://www.mgtv.com/b/%s/%s.html" % (
                row.get("clipId"),
                row.get("playPartId")
            )
            title = _clean(row.get("title") or "")
            if not title:
                continue
            remarks = "芒果TV"
            if row.get("updateInfo"):
                remarks += " · " + _clean(row.get("updateInfo"))
            items.append(_card(
                "mgtv",
                play_url,
                title,
                row.get("img") or row.get("imgUrlH") or "",
                remarks
            ))
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get("hasMore"))
        )

    def _bili_category(self, season_type, page):
        url = (
            "https://api.bilibili.com/pgc/season/index/result"
            "?season_type=%s&page=%s&pagesize=30&order=3"
            "&sort=0&st=1&type=1"
            % (season_type, page)
        )
        data = self._fetch_json(url)
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站目录接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        rows = payload.get("list") or []
        items = []
        for row in rows:
            row = row or {}
            link = _https_url(row.get("link") or "").split("?")[0]
            title = _clean(row.get("title") or "")
            if not link or not title:
                continue
            remarks = "B站"
            if row.get("index_show"):
                remarks += " · " + _clean(row.get("index_show"))
            items.append(_card(
                "bili",
                link,
                title,
                row.get("cover") or "",
                remarks
            ))
        has_next = False
        try:
            has_next = int(payload.get("has_next") or 0) == 1
        except Exception:
            has_next = False
        try:
            total = int(payload.get("total") or 0)
        except Exception:
            total = 0
        return self._page_result(
            items,
            page,
            len(rows),
            has_next,
            total
        )

    def _qq_category(self, channel_id, page, extend):
        pairs = []
        seen_sort = False
        if isinstance(extend, dict):
            for key in extend:
                raw = extend.get(key)
                value = str("" if raw is None else raw).strip()
                if not value:
                    continue
                if not re.match(r"^[A-Za-z0-9_]+$", str(key)):
                    continue
                if not re.match(r"^-?[A-Za-z0-9_]+$", value):
                    continue
                if key == "sort":
                    seen_sort = True
                pairs.append("%s=%s" % (key, value))
        if not seen_sort:
            pairs.insert(0, "sort=75")
        body = {
            "page_params": {
                "channel_id": channel_id,
                "filter_params": "&".join(pairs),
                "page_type": "operation",
                "page_id": "channel_list"
            },
            "page_context": {
                "_ds_cli_6970df954e7a9803_poster_offset": str(
                    (page - 1) * PAGE_SIZE
                ),
                "_ds_cli_6970df954e7a9803_poster_size": str(PAGE_SIZE)
            }
        }
        url = (
            "https://pbaccess.video.qq.com/"
            "trpc.multi_vector_layout.mvl_controller."
            "MVLPageHTTPService/getMVLPage?&vversion_platform=2"
        )
        extra = {
            "Referer": "https://v.qq.com/",
            "Origin": "https://v.qq.com"
        }
        data = self._fetch_json(url, "POST", body, extra)
        try:
            ret = int(data.get("ret"))
        except Exception:
            ret = -1
        if ret != 0 or not data.get("data"):
            raise RuntimeError(
                "腾讯目录接口异常: %s"
                % (data.get("msg") or "无业务码")
            )
        payload = data.get("data") or {}
        modules = payload.get("modules") or {}
        normal = modules.get("normal") or {}
        cards = normal.get("cards") or []
        rows = []
        for entry in cards:
            children = (entry or {}).get("children_list") or {}
            poster_card = children.get("poster_card") or {}
            for row in poster_card.get("cards") or []:
                rows.append(row)
        items = []
        for row in rows:
            row = row or {}
            params = row.get("params") or {}
            cid = _clean(params.get("cid") or row.get("id") or "")
            title = _clean(params.get("title") or "")
            if not cid or not title:
                continue
            play_url = "https://v.qq.com/x/cover/%s.html" % cid
            first_vid = _clean(params.get("first_vid_in_set") or "")
            if first_vid:
                play_url = (
                    "https://v.qq.com/x/cover/%s/%s.html"
                    % (cid, first_vid)
                )
            remarks = "腾讯视频"
            note = _clean(
                params.get("timelong") or params.get("third_title") or ""
            )
            if note:
                remarks += " · " + note
            items.append(_card(
                "qq",
                play_url,
                title,
                params.get("new_pic_vt")
                or params.get("new_pic_hz")
                or "",
                remarks
            ))
        if not items and page == 1:
            raise RuntimeError("腾讯目录接口未返回卡片")
        return self._page_result(
            items,
            page,
            len(rows),
            bool(payload.get("has_next_page"))
        )

    def _collect_youku_cards(self, node, out):
        if isinstance(node, list):
            for child in node:
                self._collect_youku_cards(child, out)
            return
        if not isinstance(node, dict):
            return
        preview = node.get("previewInfo")
        if isinstance(preview, dict):
            if preview.get("videoId") and node.get("title"):
                out.append(node)
        for key in node:
            self._collect_youku_cards(node.get(key), out)

    def _youku_initial_data(self, html_text):
        root = etree.HTML(html_text) if html_text else None
        script_text = ""
        if root is not None:
            for script in root.xpath("//script"):
                text = "".join(script.itertext())
                if "window.__INITIAL_DATA__" in text:
                    script_text = text
                    break
        if not script_text:
            raise RuntimeError("优酷目录页结构异常")
        marker = script_text.find("window.__INITIAL_DATA__")
        start = script_text.find("=", marker) + 1
        if start <= 0:
            raise RuntimeError("优酷目录页结构异常")
        text = script_text[start:].strip()
        if text.endswith(";"):
            text = text[:-1]
        try:
            return json.loads(text.replace("undefined", "null"))
        except Exception:
            raise RuntimeError("优酷目录页解析失败")

    def _youku_category(self, slug, page):
        cached = self.youku_cache.get(slug)
        items = None
        if cached and time.time() - cached.get("at", 0) < 600:
            items = cached.get("list")
        else:
            html_text = self._fetch_text(
                "https://www.youku.com/ku/" + slug
            )
            data = self._youku_initial_data(html_text)
            rows = []
            self._collect_youku_cards(data, rows)
            items = []
            seen = {}
            for row in rows:
                action_value = str(row.get("action_value") or "")
                mark = row.get("mark") or {}
                mark_text = _clean(mark.get("text") or "")
                if not action_value or action_value in seen:
                    continue
                if mark_text == "广告" or mark_text == "预告":
                    continue
                if row.get("action_type") == "JUMP_TO_SHOW":
                    play_url = (
                        "https://www.youku.com/show_page/id_z%s.html"
                        % action_value
                    )
                elif row.get("action_type") == "JUMP_TO_VIDEO":
                    play_url = (
                        "https://v.youku.com/v_show/id_%s.html"
                        % action_value
                    )
                else:
                    continue
                seen[action_value] = True
                title = _clean(row.get("title") or "")
                if not title:
                    continue
                remarks = "优酷"
                note = _clean(row.get("lbTexts") or mark_text or "")
                if note:
                    remarks += " · " + note
                items.append(_card(
                    "youku",
                    play_url,
                    title,
                    row.get("img") or row.get("hImg") or "",
                    remarks
                ))
            if not items:
                raise RuntimeError("优酷目录页未返回卡片")
            self.youku_cache[slug] = {
                "at": time.time(),
                "list": items
            }
        pagecount = -(-len(items) // PAGE_SIZE)
        if pagecount < 1:
            pagecount = 1
        if page <= pagecount:
            page_items = items[
                (page - 1) * PAGE_SIZE:page * PAGE_SIZE
            ]
        else:
            page_items = []
        return {
            "list": page_items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": len(items)
        }

    def _youku_search(self, data):
        if data.get("message") != "success":
            raise RuntimeError(
                "优酷搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        components = data.get("pageComponentList") or []
        items = []
        for component in components:
            common = (component or {}).get("commonData")
            if not isinstance(common, dict):
                continue
            button = common.get("leftButtonDTO") or {}
            action = button.get("action") or {}
            play_url = _https_url(action.get("value") or "")
            title_dto = common.get("titleDTO") or {}
            title = _clean(title_dto.get("displayName") or "")
            if not play_url or not title:
                continue
            poster_dto = common.get("posterDTO") or {}
            poster = poster_dto.get("vThumbUrl") or ""
            remarks = _clean(common.get("sourceName") or "优酷")
            notice = _clean(
                common.get("stripeBottom")
                or common.get("updateNotice")
                or ""
            )
            if notice:
                remarks += " · " + notice
            platform = "official"
            if "youku.com" in play_url:
                platform = "youku"
            elif "miguvideo.com" in play_url:
                platform = "migu"
            elif "v.qq.com" in play_url:
                platform = "qq"
            elif "mgtv.com" in play_url:
                platform = "mgtv"
            elif "iqiyi.com" in play_url:
                platform = "iqiyi"
            elif "bilibili.com" in play_url:
                platform = "bili"
            items.append(_card(
                platform,
                play_url,
                title,
                poster,
                remarks
            ))
        return items

    def _iqiyi_search(self, data, keyword):
        payload = data.get("data") or {}
        try:
            code = int(payload.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError("爱奇艺搜索接口异常")
        docs = payload.get("docinfos") or []
        items = []
        for doc in docs:
            info = (doc or {}).get("albumDocInfo")
            if not isinstance(info, dict):
                continue
            if info.get("siteId") != "iqiyi":
                continue
            videos = info.get("videoinfos") or []
            play_url = ""
            if videos:
                play_url = _https_url(
                    (videos[0] or {}).get("itemLink") or ""
                )
            title = _clean(info.get("albumTitle") or "")
            if not play_url or not title:
                continue
            if keyword not in title:
                continue
            remarks = "爱奇艺"
            if info.get("itemTotalNumber"):
                remarks += " · %s集" % info.get("itemTotalNumber")
            items.append(_card(
                "iqiyi",
                play_url,
                title,
                info.get("albumVImage")
                or info.get("albumHImage")
                or "",
                remarks
            ))
        return items

    def _bili_search(self, data, keyword):
        try:
            code = int(data.get("code"))
        except Exception:
            code = -1
        if code != 0:
            raise RuntimeError(
                "B站搜索接口异常: %s"
                % (data.get("message") or "无业务码")
            )
        payload = data.get("data") or {}
        groups = payload.get("result") or []
        items = []
        for group in groups:
            group = group or {}
            rows = group.get("data") or []
            result_type = group.get("result_type")
            for row in rows:
                row = row or {}
                if result_type in ("media_bangumi", "media_ft"):
                    season_id = row.get("season_id") or row.get("media_id")
                    title = _clean(row.get("title") or "")
                    if not season_id or not title:
                        continue
                    link = (
                        "https://www.bilibili.com/bangumi/play/ss%s"
                        % season_id
                    )
                    remarks = "B站"
                    eps = row.get("eps") or []
                    if eps:
                        remarks += " · %s集" % len(eps)
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("cover") or "",
                        remarks
                    ))
                elif result_type == "video":
                    bvid = row.get("bvid") or ""
                    title = _clean(row.get("title") or "")
                    if not bvid or not title:
                        continue
                    if keyword not in title:
                        continue
                    link = "https://www.bilibili.com/video/" + str(bvid)
                    remarks = "B站 · " + _clean(row.get("author") or "")
                    items.append(_card(
                        "bili",
                        link,
                        title,
                        row.get("pic") or "",
                        remarks
                    ))
        return items

    def _summary_element(self, value):
        text = _clean(value).replace("━", " ")
        text = text.replace("导演", "导·演")
        text = re.sub(r"已为您解析汇聚|已解析汇聚", " ", text)
        text = re.sub(
            r"共\s*\d+\s*(集|部|首|期|个片段)",
            " ",
            text
        )
        return re.sub(r"\s+", " ", text).strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|已解析汇聚|共\s*\d+\s*(集|部|首|期|个片段)",
            body
        ):
            return True
        if re.match(r"^导演[:：]", body):
            return True
        if "━" in body:
            return True
        if "\r" in body or "\n" in body:
            return True
        return False

    def _build_summary(self, title, platform):
        elements = []
        note = "备线可播" if platform == "mgtv" else "多线备援"
        parts = [title, _platform_name(platform), "官方聚合", note]
        for part in parts:
            element = self._summary_element(part)
            if element:
                elements.append(element)
        body = ""
        while elements:
            joined = " · ".join(elements)
            if not self._summary_banned(joined):
                body = joined
                break
            elements.pop()
        separator = ""
        for _index in range(28):
            separator += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "内置解析: 免部署 [" + VERSION + "]",
            separator
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category[0],
                "type_name": category[1]
            })
        result = {"class": classes}
        if filter:
            filters = {}
            for tid in QQ_OPTIONS:
                items = []
                for group in QQ_OPTIONS[tid]:
                    values = []
                    for option in group[2]:
                        values.append({
                            "n": option[0],
                            "v": option[1]
                        })
                    items.append({
                        "key": group[0],
                        "name": group[1],
                        "value": values,
                        "init": values[0]["v"] if values else ""
                    })
                filters[tid] = items
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        result = self._iqiyi_category("2", 1)
        return {"list": result.get("list") or []}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "")
        if tid in IQIYI_CHANNELS:
            return self._iqiyi_category(IQIYI_CHANNELS[tid], page)
        if tid in MGTV_CHANNELS:
            return self._mgtv_category(MGTV_CHANNELS[tid], page)
        if tid in BILI_TYPES:
            return self._bili_category(BILI_TYPES[tid], page)
        if tid in QQ_CHANNELS:
            return self._qq_category(QQ_CHANNELS[tid], page, extend)
        if tid in YOUKU_SLUGS:
            return self._youku_category(YOUKU_SLUGS[tid], page)
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0,
            "msg": "未找到该分类"
        }

    def _youku_show_first_video(self, page_url):
        html_text = self._fetch_text(page_url)
        root = etree.HTML(html_text) if html_text else None
        found = ""
        if root is not None:
            for element in root.iter():
                texts = []
                for attr_value in element.attrib.values():
                    texts.append(str(attr_value))
                if element.text:
                    texts.append(str(element.text))
                if element.tail:
                    texts.append(str(element.tail))
                for text in texts:
                    match = re.search(
                        r"v_show/id_([A-Za-z0-9=_-]+)\.html",
                        text
                    )
                    if match:
                        found = match.group(1)
                        break
                if found:
                    break
        if not found:
            raise RuntimeError("优酷正片页解析失败")
        return "https://v.youku.com/v_show/id_%s.html" % found

    def _detail(self, video_id):
        parsed = _parse_id(video_id)
        if not parsed:
            raise ValueError("未找到该内容: " + str(video_id or ""))
        title = parsed.get("title") or _platform_name(
            parsed.get("platform")
        )
        poster = parsed.get("poster") or ""
        page_url = parsed.get("url") or ""
        if "youku.com/show_page/" in page_url:
            page_url = self._youku_show_first_video(page_url)
        episodes = []
        relay_error = None
        try:
            data = self._episodes(page_url)
            if data.get("title"):
                title = _clean(data.get("title")) or title
            if data.get("poster_url"):
                poster = _https_url(data.get("poster_url"))
            rows = data.get("episodes") or []
            for index in range(len(rows)):
                row = rows[index] or {}
                ep_url = _https_url(row.get("url") or "")
                if not ep_url:
                    continue
                ep_name = _clean_name(
                    row.get("label")
                    or row.get("title")
                    or ("第%s集" % (index + 1))
                )
                if not ep_name:
                    ep_name = "第%s集" % (index + 1)
                episodes.append(
                    ep_name + "$" + _episode_value(
                        ep_url, title, len(episodes) + 1, ep_name)
                )
        except Exception as error:
            relay_error = error
        if not episodes:
            code = ""
            payload = getattr(relay_error, "payload", None)
            if isinstance(payload, dict):
                error_data = payload.get("error")
                if isinstance(error_data, dict):
                    code = str(error_data.get("code") or "")
            if code == "upstream_error" or (
                relay_error is None
                and parsed.get("platform") == "youku"
            ):
                probe = None
                try:
                    probe = self._resolve(
                        page_url, "auto", title, 1, _clean_name(title))
                except Exception:
                    probe = None
                if not probe or not probe.get("ok") or not probe.get("url"):
                    if relay_error is not None:
                        raise relay_error
                    raise RuntimeError("选集接口未返回剧集")
            elif relay_error is None or code != "invalid":
                if relay_error is not None:
                    raise relay_error
                raise RuntimeError("选集接口未返回剧集")
            episodes.append(
                _clean_name(title) + "$" + _episode_value(
                    page_url, title, 1, _clean_name(title))
            )
        poster = _https_url(poster)
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": _platform_name(parsed.get("platform")),
            "vod_year": "",
            "vod_area": "",
            "vod_director": "",
            "vod_actor": "",
            "vod_remarks": _platform_name(parsed.get("platform")),
            "vod_content": self._build_summary(
                title,
                parsed.get("platform")
            ),
            "vod_play_from": "$$$".join(
                name for _via, name
                in _play_lines(parsed.get("platform"))),
            "vod_play_url": "$$$".join(
                "#".join(episodes)
                for _via, _name
                in _play_lines(parsed.get("platform"))),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as error:
            return {"list": [], "msg": str(error)}
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        result = dict(responses[0])
        result["list"] = merged
        return result

    def searchContent(self, key, quick, pg="1"):
        keyword = _clean(key)
        page = self._page_num(pg)
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        urls = [
            "https://search.youku.com/api/search?keyword=%s&pg=%s"
            % (quote(keyword, safe=""), page),
            "https://search.video.iqiyi.com/o?if=html5&key=%s"
            "&pageNum=%s&pageSize=20"
            % (quote(keyword, safe=""), page),
            "https://api.bilibili.com/x/web-interface/search/all/v2"
            "?keyword=%s&page=%s"
            % (quote(keyword, safe=""), page)
        ]
        parsers = [
            lambda data: self._youku_search(data),
            lambda data: self._iqiyi_search(data, keyword),
            lambda data: self._bili_search(data, keyword)
        ]
        # OK 规范无批量请求接口：线程池并行三家，单家失败隔离，
        # 总等待约等于单家超时，不串行累加。
        from concurrent.futures import ThreadPoolExecutor
        fetched = [None] * len(urls)
        fetch_errors = [None] * len(urls)

        def _one_search(index):
            try:
                fetched[index] = self._fetch_json(urls[index])
            except Exception as error:
                fetch_errors[index] = error

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(_one_search, range(len(urls))))
        merged = []
        seen = {}
        failures = 0
        last_error = None
        for index in range(len(urls)):
            try:
                if fetch_errors[index] is not None:
                    raise fetch_errors[index]
                rows = parsers[index](fetched[index])
            except Exception as error:
                failures += 1
                last_error = error
                continue
            for row in rows:
                vod_id = row.get("vod_id")
                if vod_id in seen:
                    continue
                seen[vod_id] = True
                merged.append(row)
        if not merged and failures and last_error is not None:
            raise last_error
        limit = len(merged) if merged else 20
        if merged and len(merged) >= 15:
            result = {
                "list": merged,
                "page": page,
                "pagecount": page + 1,
                "limit": limit,
                "total": page * limit
            }
        elif merged:
            result = {
                "list": merged,
                "page": page,
                "pagecount": page,
                "limit": limit,
                "total": (page - 1) * limit + len(merged)
            }
        else:
            result = {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "msg": "未找到相关内容"
            }
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        parts = str(id or "").split("@@")
        try:
            page_url = unquote(parts[0] if parts else "")
            title = unquote(parts[1]) if len(parts) > 1 else ""
            ep_index = parts[2] if len(parts) > 2 else ""
            ep_name = unquote(parts[3]) if len(parts) > 3 else ""
        except Exception:
            page_url = str(id or "")
            title = ""
            ep_index = ""
            ep_name = ""
        if not page_url.startswith("http"):
            raise RuntimeError("播放地址无效")
        platform = "mgtv" if "mgtv.com" in page_url else ""
        via = _via_for_flag(str(flag or ""), platform)
        data = self._resolve(page_url, via, title, ep_index, ep_name)
        if not data.get("ok") or not data.get("url"):
            raise RuntimeError("解析失败，该片源当前不可播")
        play_url = str(data.get("url") or "")
        # 本地 proxy 清单地址不带扩展名时补 format 标记，
        # 帮只认扩展名的播放器识别 HLS（proxy 参数解析不受影响）。
        if "type=pl" in play_url and ".m3u8" not in play_url:
            separator = "&" if "?" in play_url else "?"
            play_url = play_url + separator + "format=.m3u8"
        else:
            path = play_url.split("?")[0].lower()
            if not path.endswith((".m3u8", ".mp4")):
                separator = "&" if "?" in play_url else "?"
                if data.get("kind") == "mp4":
                    play_url = play_url + separator + "format=.mp4"
                else:
                    play_url = play_url + separator + "format=.m3u8"
        header = data.get("play_headers") or {"User-Agent": RELAY_UA}
        return {
            "parse": 0,
            "url": play_url,
            "header": header,
            "flag": data.get("line_label") or str(flag or ""),
        }

    # ---- 内置中继：原始请求（requests 优先，urllib 兜底） ----

    def _raw_request(self, url, method="GET", headers=None, body=None,
                     timeout_ms=UPSTREAM_TIMEOUT_MS):
        """返回 (code, headers小写dict, body bytes)。body 为 dict 时按
        JSON 发送。纯 TVBox/OK 规范写法：requests 发请求，环境没有
        requests 或连接层报错时回落 urllib 标准库。"""
        headers = dict(headers or {})
        data = None
        if method == "POST":
            if isinstance(body, (bytes, str)):
                data = body.encode("utf-8") if isinstance(body, str) \
                    else body
            else:
                data = json.dumps(body or {}).encode("utf-8")
                headers.setdefault("Content-Type", "application/json")
        timeout = max(1, timeout_ms / 1000.0)

        def _maybe_gunzip(resp_headers, raw):
            encoding = resp_headers.get("content-encoding") or ""
            if "gzip" in encoding and raw[:2] == b"\x1f\x8b":
                try:
                    return gzip.decompress(raw)
                except Exception:
                    return raw
            return raw

        if requests is not None:
            try:
                resp = requests.request(
                    method, url, headers=headers, data=data,
                    timeout=timeout, verify=False)
                resp_headers = {}
                for key, value in resp.headers.items():
                    resp_headers[str(key).lower()] = str(value)
                return (resp.status_code, resp_headers,
                        _maybe_gunzip(resp_headers, resp.content))
            except requests.exceptions.Timeout:
                raise
            except Exception:
                pass  # 连接层问题回落 urllib 再试一次
        context = ssl._create_unverified_context()
        # urllib 默认不声明压缩，大响应明文易被中间链路截断；
        # 声明 gzip 后体积小得多，解压由 _maybe_gunzip 处理。
        urllib_headers = dict(headers)
        urllib_headers.setdefault("Accept-Encoding", "gzip")
        last_error = None
        for _attempt in range(2):
            request = urllib.request.Request(
                url, data=data, headers=urllib_headers, method=method)
            try:
                with urllib.request.urlopen(
                        request, timeout=timeout,
                        context=context) as resp:
                    raw = resp.read()
                    resp_headers = {}
                    for key, value in resp.headers.items():
                        resp_headers[str(key).lower()] = str(value)
                    return (resp.status, resp_headers,
                            _maybe_gunzip(resp_headers, raw))
            except urllib.error.HTTPError as error:
                raw = error.read() or b""
                resp_headers = {}
                if error.headers:
                    for key, value in error.headers.items():
                        resp_headers[str(key).lower()] = str(value)
                return error.code, resp_headers, _maybe_gunzip(
                    resp_headers, raw)
            except Exception as error:
                # IncompleteRead/远端断连等连接层抖动重试一次；
                # 超时不重试，避免等待翻倍。
                if isinstance(error, TimeoutError) or \
                        "timed out" in str(error).lower():
                    raise
                last_error = error
        raise last_error

    # ---- 内置中继：入口前缀 ----

    def _fetch_prefix(self):
        entry_url = ENTRY_ORIGIN + "/?url=" + quote(
            "https://v.qq.com/", safe="")
        code, _headers, body = self._raw_request(
            entry_url,
            headers={"User-Agent": RELAY_UA},
            timeout_ms=UPSTREAM_TIMEOUT_MS)
        if code < 200 or code >= 300:
            raise RuntimeError("entry page http %s" % code)
        html_text = body.decode("utf-8", "ignore")
        encoded = None
        for pattern in (
                r'<meta[^>]*name=["\']x-r2["\'][^>]*content=["\']([^"\']+)["\']',
                r'<meta[^>]*content=["\']([^"\']+)["\'][^>]*name=["\']x-r2["\']'):
            match = re.search(pattern, html_text, re.I)
            if match:
                encoded = match.group(1)
                break
        if not encoded:
            raise RuntimeError("x-r2 meta not found on entry page")
        prefix = _b64_decode_text(encoded).rstrip("/")
        if not prefix.startswith("https://"):
            raise RuntimeError("x-r2 prefix is not https: " + prefix)
        _prefix_cache["prefix"] = prefix
        _prefix_cache["at"] = time.time()
        return prefix

    def _get_prefix(self, force_refresh=False):
        # 前缀只存进程内存（10 分钟），宿主重启后首播重新拉取。
        if (not force_refresh and _prefix_cache["prefix"]
                and time.time() - _prefix_cache["at"] < PREFIX_TTL):
            return _prefix_cache["prefix"]
        return self._fetch_prefix()

    # ---- 内置中继：加密握手调用 ----

    def _call_soplayer_once(self, prefix, path, method="GET", body=None,
                            extra_headers=None):
        keypair = _gen_keypair()
        headers = {
            "Accept": "application/vnd.soplayer.v1;key="
                      + _b64url_encode(keypair[2]),
            "Origin": ENTRY_ORIGIN,
            "Referer": ENTRY_ORIGIN + "/",
            "User-Agent": RELAY_UA,
        }
        if extra_headers:
            headers.update(extra_headers)
        code, resp_headers, raw = self._raw_request(
            prefix + path, method=method, headers=headers, body=body,
            timeout_ms=UPSTREAM_TIMEOUT_MS)
        content_type = resp_headers.get("content-type") or ""
        if content_type and "soplayer" not in content_type:
            snippet = raw[:300].decode("utf-8", "ignore")
            raise _UpstreamError(
                "upstream non-soplayer response http %s: %s"
                % (code, snippet), code)
        if len(raw) < 79:
            raise RuntimeError(
                "upstream encrypted body too short: %s" % len(raw))
        shared = _derive_shared(keypair, raw[1:66])
        aes_key = _hkdf_sha256(shared, b"", b"SoPlayer response v1", 32)
        plain = _aes_gcm_decrypt(aes_key, raw[66:78], raw[0:78], raw[78:])
        if plain[:2] == b"\x1f\x8b":
            plain = gzip.decompress(plain)
        text = plain.decode("utf-8", "ignore")
        try:
            data = json.loads(text)
        except Exception:
            raise RuntimeError(
                "upstream plaintext is not json: " + text[:200])
        return code, data

    def _call_soplayer(self, path, method="GET", body=None,
                       extra_headers=None):
        global _force_pure_crypto
        prefix = self._get_prefix(False)
        try:
            code, data = self._call_soplayer_once(
                prefix, path, method, body, extra_headers)
        except Exception as error:
            # 库路径在真机上若形态不合，降级纯 Python 重试一次；
            # 其余错误按中继原逻辑刷新前缀（轮换）重试一次。
            if not _force_pure_crypto and isinstance(
                    error, (ImportError, AttributeError, TypeError,
                            ValueError)):
                _force_pure_crypto = True
                return self._call_soplayer_once(
                    prefix, path, method, body, extra_headers)
            fresh = self._get_prefix(True)
            if fresh == prefix:
                raise
            return self._call_soplayer_once(
                fresh, path, method, body, extra_headers)
        if code in (403, 404, 406):
            fresh = self._get_prefix(True)
            if fresh != prefix:
                return self._call_soplayer_once(
                    fresh, path, method, body, extra_headers)
        return code, data

    # ---- 内置中继：清单抓取与改写 ----

    def _fetch_playlist_text(self, url, extra_headers=None):
        headers = {"User-Agent": RELAY_UA}
        if extra_headers:
            headers.update(extra_headers)
        code, _headers, body = self._raw_request(
            url, headers=headers,
            timeout_ms=PLAYLIST_TIMEOUT_MS)
        if code < 200 or code >= 300:
            raise _UpstreamError("playlist fetch http %s" % code, code)
        if body[:2] == b"\x1f\x8b":
            body = gzip.decompress(body)
        return body.decode("utf-8", "ignore")

    def _fetch_media_playlist(self, url, extra_headers=None):
        current_url = url
        for _depth in range(3):
            text = self._fetch_playlist_text(current_url, extra_headers)
            if "#EXT-X-STREAM-INF" not in text:
                return text, current_url
            lines = text.splitlines()
            best = None
            for index in range(len(lines)):
                line = lines[index].strip()
                if not line.startswith("#EXT-X-STREAM-INF"):
                    continue
                match = re.search(r"BANDWIDTH=(\d+)", line)
                bandwidth = int(match.group(1)) if match else 0
                uri = None
                for nxt in range(index + 1, len(lines)):
                    candidate = lines[nxt].strip()
                    if candidate and not candidate.startswith("#"):
                        uri = candidate
                        break
                if uri and (best is None or bandwidth > best[0]):
                    best = (bandwidth, urljoin(current_url, uri))
            if not best:
                raise RuntimeError("master playlist has no variant")
            current_url = best[1]
        raise RuntimeError("playlist nesting too deep")

    def _proxy_url(self, params):
        # OK 规范：getProxyUrl() 给出本地代理基址，参数拼在后面，
        # 宿主回调 localProxy(param) 时按参数分发。
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return ""
        base = str(base)
        sep = "&" if "?" in base else "?"
        if base.endswith(("?", "&")):
            sep = ""
        query = "&".join(
            "%s=%s" % (quote(str(k), safe=""), quote(str(v), safe=""))
            for k, v in params.items())
        return base + sep + query

    def _rewrite_playlist(self, text, base_url):
        ad_filter = str(self.options.get("ad_filter", "1")) not in (
            "0", "false", "False")
        entries = []
        pending_tags = []
        pending_duration = 0.0
        header_lines = []
        seen_segment = False
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if line.startswith("#EXTINF:"):
                    duration_text = line[len("#EXTINF:"):].split(",")[0]
                    try:
                        pending_duration = float(duration_text)
                    except Exception:
                        pending_duration = 0.0
                    pending_tags.append(line)
                elif line.startswith((
                        "#EXT-X-DISCONTINUITY", "#EXT-X-KEY",
                        "#EXT-X-MAP", "#EXT-X-BYTERANGE",
                        "#EXT-X-PROGRAM-DATE-TIME")):
                    pending_tags.append(line)
                elif not seen_segment:
                    header_lines.append(line)
                else:
                    pending_tags.append(line)
                continue
            seen_segment = True
            absolute = urljoin(base_url, line)
            entries.append({
                "tags": pending_tags,
                "duration": pending_duration,
                "uri": absolute,
                "host": urlparse(absolute).hostname or "",
            })
            pending_tags = []
            pending_duration = 0.0
        tail_tags = pending_tags

        domain_stats = {}
        total_duration = 0.0
        for entry in entries:
            domain = _registrable_domain(entry["host"])
            entry["domain"] = domain
            total_duration += entry["duration"]
            stat = domain_stats.setdefault(
                domain, {"duration": 0.0, "count": 0})
            stat["duration"] += entry["duration"]
            stat["count"] += 1
        main_domain = None
        main_duration = -1.0
        for domain, stat in domain_stats.items():
            if stat["duration"] > main_duration:
                main_duration = stat["duration"]
                main_domain = domain
        ad_domains = set()
        if ad_filter:
            for domain, stat in domain_stats.items():
                if domain == main_domain:
                    continue
                share = (stat["duration"] / total_duration
                         if total_duration > 0 else 0)
                if stat["duration"] <= 180 and share <= 0.2:
                    ad_domains.add(domain)
        kept = []
        ad_removed = 0
        ad_seconds = 0.0
        for entry in entries:
            if entry["domain"] in ad_domains:
                ad_removed += 1
                ad_seconds += entry["duration"]
                continue
            kept.append(entry)

        def absolutize_tag(tag):
            return re.sub(
                r'URI="([^"]+)"',
                lambda m: m.group(0)
                if m.group(1).startswith("data:")
                else 'URI="%s"' % urljoin(base_url, m.group(1)),
                tag)

        out = [absolutize_tag(header) for header in header_lines]
        discontinuity_removed = 0
        proxied = 0
        first_proxied = None
        emitted = 0
        last_discontinuity = False
        for entry in kept:
            for tag in entry["tags"]:
                if tag.startswith("#EXT-X-DISCONTINUITY"):
                    if emitted == 0 or last_discontinuity:
                        discontinuity_removed += 1
                        continue
                    out.append(tag)
                    last_discontinuity = True
                else:
                    out.append(absolutize_tag(tag))
                    last_discontinuity = False
            if _is_proxy_host(entry["host"]):
                seg_url = self._proxy_url(
                    {"type": "seg", "u": entry["uri"]})
                out.append(seg_url or entry["uri"])
                proxied += 1
                if first_proxied is None:
                    first_proxied = entry["uri"]
            else:
                out.append(entry["uri"])
            emitted += 1
            last_discontinuity = False
        for tag in tail_tags:
            if tag.startswith("#EXT-X-DISCONTINUITY"):
                discontinuity_removed += 1
                continue
            out.append(absolutize_tag(tag))
        if not any(line.startswith("#EXT-X-ENDLIST") for line in out):
            out.append("#EXT-X-ENDLIST")
        stats = {
            "segments_total": len(entries),
            "segments_kept": len(kept),
            "ad_segments_removed": ad_removed,
            "ad_seconds_removed": round(ad_seconds * 10) / 10.0,
            "discontinuity_removed": discontinuity_removed,
            "main_domain": main_domain,
            "ad_domains": sorted(ad_domains),
            "hosts": sorted(set(e["host"] for e in entries)),
            "duration_seconds": int(round(total_duration)),
            "proxied_segments": proxied,
            "playlist_host": urlparse(base_url).hostname or "",
            "kept_uris": [entry["uri"] for entry in kept],
            "map_uri": next(
                (urljoin(base_url, m.group(1))
                 for header in header_lines
                 if header.startswith("#EXT-X-MAP")
                 for m in [re.search(r'URI="([^"]+)"', header)]
                 if m and not m.group(1).startswith("data:")),
                None),
        }
        return "\n".join(out) + "\n", first_proxied, stats

    # ---- 内置中继：清单缓存（进程内存，6 小时） ----

    def _store_playlist(self, token, text, page_url, line_id,
                        ttl=None, meta=None):
        # OK 规范无持久化接口：清单与重解析元数据只存进程内存。
        # 宿主重启后旧 token 失效，需重新点播；进程存活期间清单
        # 过期靠元数据自动重解析，长播重拉不断流。
        expires_at = time.time() + (ttl or PLAYLIST_TTL)
        entry = {
            "text": text, "expires_at": expires_at,
            "page_url": page_url, "line_id": line_id,
        }
        if meta:
            entry.update(meta)
        _playlist_cache[token] = entry
        # 内存只留最近若干份，防长播多集把内存撑满
        while len(_playlist_cache) > 20:
            oldest = min(_playlist_cache,
                         key=lambda k: _playlist_cache[k]["expires_at"])
            del _playlist_cache[oldest]
        return expires_at

    def _load_playlist(self, token):
        cached = _playlist_cache.get(token)
        if cached and cached["expires_at"] > time.time():
            return cached["text"]
        # 过期条目先不删：元数据留给 _playlist_meta 自动重解析，
        # 新清单存入时按上限淘汰。
        return None

    def _playlist_meta(self, token):
        cached = _playlist_cache.get(token)
        if cached and cached.get("page_url"):
            return cached
        return {}

    # ---- 内置中继：resolve / episodes（原 Worker 两个接口） ----

    def _resolve_aibox(self, page_url, line_id=0, meta=None):
        started = time.time()
        data = None
        line = None
        media = None
        last_error = None
        for _attempt in range(2):
            try:
                code, data = self._call_soplayer(
                    "/public/resolve", method="POST",
                    extra_headers={"Content-Type": "application/json"},
                    body={
                        "page_url": page_url,
                        "generation": 1,
                        "line_id": line_id,
                        "reason": "initial",
                    })
            except Exception as error:
                raise _UpstreamError(
                    str(error), getattr(error, "status", 0),
                    {"error": {"code": "upstream_error",
                               "message": str(error)}})
            if not isinstance(data, dict):
                data = {}
            line = data.get("line") or {}
            if code != 200 or data.get("error") or not line.get("url"):
                upstream_error = data.get("error") or {}
                raise _UpstreamError(
                    str(upstream_error.get("message")
                        or "upstream resolve failed"),
                    code,
                    {"error": {
                        "code": upstream_error.get("code")
                                or "resolve_failed",
                        "message": upstream_error.get("message")
                                   or "upstream resolve failed"},
                     "platform": data.get("platform")})
            if line.get("url_kind") != "hls":
                break
            # 签名清单约 20 秒后失效：resolve 后立刻抓取，
            # 抓取失败整轮重 resolve 拿新签名再抓。
            try:
                media = self._fetch_media_playlist(line["url"])
                break
            except Exception as error:
                last_error = error
                media = None
        if line.get("url_kind") == "hls" and not media:
            raise _UpstreamError(
                str(last_error or "fetch failed"),
                getattr(last_error, "status", 0),
                {"error": {"code": "playlist_fetch_failed",
                           "message": str(last_error or "fetch failed")},
                 "platform": data.get("platform")})
        result = {
            "ok": True,
            "via": "aibox",
            "line_label": LINE_LABELS["aibox"],
            "play_headers": {"User-Agent": RELAY_UA},
            "platform": data.get("platform"),
            "kind": line.get("url_kind"),
            "line": {"id": line.get("id"), "label": line.get("label")},
            "line_options": data.get("line_options") or [],
            "ad_free": data.get("ad_free"),
            "skip_marks": data.get("skip_marks"),
            "episode_ref": data.get("episode_ref"),
            "upstream_expires_at": line.get("expires_at"),
            "took_ms": int((time.time() - started) * 1000),
        }
        if line.get("url_kind") == "mp4":
            result["url"] = line["url"]
            result["expires_at"] = line.get("expires_at")
            return result
        if line.get("url_kind") != "hls":
            raise _UpstreamError(
                "unknown url_kind: %s" % line.get("url_kind"), 502,
                {"error": {"code": "unknown_url_kind",
                           "message": "unknown url_kind: %s"
                                      % line.get("url_kind")},
                 "platform": data.get("platform")})
        media_text, media_url = media
        rewritten, first_proxied, stats = self._rewrite_playlist(
            media_text, media_url)
        if stats["segments_kept"] == 0:
            raise _UpstreamError(
                "playlist has no segments", 502,
                {"error": {"code": "playlist_empty",
                           "message": "playlist has no segments"},
                 "platform": data.get("platform")})
        if first_proxied:
            # 上游代理域切片探活（如芒果整段 402）：首段不通
            # 明确报错并降级备线，不把死清单交给播放器。
            probe_status = self._probe_uri(first_proxied)
            if probe_status not in (200, 206):
                raise _UpstreamError(
                    "该平台切片当前不可用（上游代理 http %s），"
                    "芒果等平台可能暂时不可播" % probe_status,
                    probe_status or 502,
                    {"error": {
                        "code": "segment_unavailable",
                        "message": "该平台切片当前不可用"
                                   "（上游代理 http %s）" % probe_status},
                     "platform": data.get("platform"),
                     "stats": stats})
        token = _b64url_encode(os.urandom(18))
        expires_at = self._store_playlist(
            token, rewritten, page_url, line_id, meta=meta)
        proxy_url = self._proxy_url({"type": "pl", "token": token})
        if proxy_url:
            result["url"] = proxy_url
        else:
            # 宿主不给 proxy 地址时退回签名清单直链（约 20 秒
            # 过期，起播可能成功、重拉会断），如实标记。
            result["url"] = line["url"]
            result["proxy_unavailable"] = True
        result["playlist_token"] = token
        result["expires_at"] = expires_at
        result["stats"] = stats
        result["took_ms"] = int((time.time() - started) * 1000)
        return result


    # ---- 备线探活 ----

    def _probe_uri_once(self, uri, extra_headers=None):
        headers = {"User-Agent": DESKTOP_UA, "Range": "bytes=0-1023"}
        if extra_headers:
            headers.update(extra_headers)
        try:
            code, _h, _b = self._raw_request(
                uri, headers=headers, timeout_ms=10000)
            return code
        except Exception:
            return None

    def _probe_uri(self, uri, extra_headers=None):
        # 5xx/网络瞬时故障重试一次；404 等确定性失败不重试。
        first = self._probe_uri_once(uri, extra_headers)
        if first in (200, 206):
            return first
        if first is not None and first < 500:
            return first
        time.sleep(0.8)
        return self._probe_uri_once(uri, extra_headers)

    def _probe_segments(self, stats, extra_headers=None):
        # 首段 + 中段（+ fMP4 init MAP）Range 须 200/206，
        # 拦备线切片 404 形态，不通判该线失败降级。
        uris = []
        if stats.get("map_uri"):
            uris.append(stats["map_uri"])
        kept = stats.get("kept_uris") or []
        if kept:
            uris.append(kept[0])
            mid = kept[len(kept) // 2]
            if mid != kept[0]:
                uris.append(mid)
        if not uris:
            return 0
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=len(uris)) as pool:
            statuses = list(pool.map(
                lambda uri: self._probe_uri(uri, extra_headers), uris))
        for uri, status in zip(uris, statuses):
            if status not in (200, 206):
                raise _line_error(
                    "segment_unavailable",
                    "segment probe http %s host %s"
                    % (status, urlparse(uri).hostname or ""),
                    status)
        return len(uris)

    def _store_rewritten(self, rewritten, page_url, ttl, meta):
        token = _b64url_encode(os.urandom(18))
        expires_at = self._store_playlist(
            token, rewritten, page_url, 0, ttl=ttl, meta=meta)
        proxy_url = self._proxy_url({"type": "pl", "token": token})
        return token, expires_at, proxy_url

    # ---- 备线 789 ----

    def _fetch_backup_text(self, url, headers, method="GET", body=None):
        code, _h, raw = self._raw_request(
            url, method=method, headers=headers, body=body,
            timeout_ms=BACKUP_TIMEOUT_MS)
        if code < 200 or code >= 300:
            raise _line_error(
                "backup_http_%s" % code,
                "789 fetch http %s %s"
                % (code, urlparse(url).hostname or ""), code)
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw.decode("utf-8", "ignore")

    def _resolve_789(self, page_url, meta=None):
        shell_url = "https://jiexi.789jiexi.com/?url=" + page_url
        inner_url = "https://api-api.789jiexi.net/jiexi.php?url=" + page_url
        inner_html = None
        try:
            inner_html = self._fetch_backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
            if '"key"' not in inner_html:
                inner_html = None
        except Exception:
            inner_html = None
        if not inner_html:
            shell_html = self._fetch_backup_text(shell_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": page_url,
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
            iframe = re.search(
                r"<iframe[^>]+src=[\"']([^\"']+)[\"']",
                shell_html, re.I)
            if not iframe:
                raise _line_error(
                    "backup_shell_changed", "789 shell iframe not found")
            inner_url = urljoin(
                shell_url, iframe.group(1).replace("&amp;", "&"))
            inner_html = self._fetch_backup_text(inner_url, {
                "User-Agent": DESKTOP_UA,
                "Referer": shell_url,
                "Accept-Language": "zh-CN,zh;q=0.9",
            })
        config = {}
        for field in ("url", "time", "key"):
            match = re.search(
                r'"%s"\s*:\s*"([^"]*)"' % field, inner_html)
            if match:
                config[field] = match.group(1).replace("\\/", "/")
        if not (config.get("url") and config.get("time")
                and config.get("key")):
            raise _line_error(
                "backup_shell_changed", "789 inner config incomplete")
        inner_origin = "%s://%s" % (
            urlparse(inner_url).scheme, urlparse(inner_url).hostname)
        from urllib.parse import urlencode
        api_text = self._fetch_backup_text(
            urljoin(inner_url, "api.php"),
            {
                "User-Agent": DESKTOP_UA,
                "Content-Type":
                    "application/x-www-form-urlencoded; charset=UTF-8",
                "Origin": inner_origin,
                "Referer": inner_url,
                "X-Requested-With": "XMLHttpRequest",
            },
            method="POST",
            body=urlencode({
                "url": config["url"],
                "time": config["time"],
                "key": config["key"],
            }))
        try:
            api = json.loads(api_text)
        except Exception:
            raise _line_error(
                "backup_bad_json", "789 api response is not json")
        if str(api.get("code")) != "200" or not api.get("url"):
            raise _line_error(
                "backup_resolve_failed",
                "789 api code %s %s"
                % (api.get("code"), api.get("msg") or ""))
        try:
            cipher = base64.b64decode(
                re.sub(r"\s+", "", str(api["url"])))
            plain = _aes_cbc_decrypt(
                b"ARTPLAYERliUlanG", b"ArtplayerliUlanG", cipher)
            direct_url = plain.decode("utf-8", "ignore") \
                .replace("http://", "https://")
        except Exception as error:
            raise _line_error(
                "backup_decrypt_failed",
                "789 url decrypt failed: %s" % error)
        if not re.match(r"https?://", direct_url):
            raise _line_error(
                "backup_bad_url", "789 decrypted url is not http")
        result = {
            "ok": True,
            "via": "789",
            "line_label": LINE_LABELS["789"],
            "platform": _detect_platform(page_url),
            "upstream_title": api.get("title"),
            "upstream_type": api.get("type"),
        }
        if ".m3u8" not in direct_url:
            result["kind"] = "mp4"
            result["url"] = direct_url
            result["expires_at"] = None
            result["play_headers"] = {
                "User-Agent": DESKTOP_UA,
                "Referer": inner_origin + "/",
            }
            return result
        result["kind"] = "hls"
        playlist_headers = {
            "User-Agent": DESKTOP_UA,
            "Referer": inner_origin + "/",
        }
        try:
            media_text, media_url = self._fetch_media_playlist(
                direct_url, playlist_headers)
        except Exception as error:
            raise _line_error(
                "playlist_fetch_failed", "789 %s" % error,
                getattr(error, "status", 0))
        rewritten, _first, stats = self._rewrite_playlist(
            media_text, media_url)
        if stats["segments_kept"] == 0:
            raise _line_error(
                "playlist_empty", "789 playlist has no segments")
        result["probed_segments"] = self._probe_segments(
            stats, playlist_headers)
        token, expires_at, proxy_url = self._store_rewritten(
            rewritten, page_url, BACKUP_PLAYLIST_TTL, meta)
        result["url"] = proxy_url or direct_url
        if not proxy_url:
            result["proxy_unavailable"] = True
        result["playlist_token"] = token
        result["expires_at"] = expires_at
        result["stats"] = stats
        result["play_headers"] = playlist_headers
        return result

    # ---- 兜底线 wsyzy 资源库 ----

    def _fetch_backup_json(self, url):
        text = self._fetch_backup_text(url, {
            "User-Agent": DESKTOP_UA,
            "Accept": "application/json,text/plain,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        })
        try:
            return json.loads(text)
        except Exception:
            raise _line_error(
                "backup_bad_json",
                "wsyzy response is not json: %s"
                % (urlparse(url).hostname or ""))

    def _resolve_wsyzy(self, page_url, title, ep_index, ep_name):
        clean_title = str(title or "").strip()
        if not clean_title:
            raise _line_error(
                "missing_title", "wsyzy line needs title parameter")
        candidates = _title_candidates(clean_title)
        search_title = re.sub(
            r"第[一二三四五六七八九十\d]+季.*$", "", clean_title).strip()
        suggest = self._fetch_backup_json(
            "https://wsyzy.cc/index.php/ajax/suggest?mid=1&limit=100&wd="
            + quote(search_title or clean_title, safe=""))
        rows = suggest.get("list") if isinstance(suggest, dict) else []
        rows = rows if isinstance(rows, list) else []
        exact = [row for row in rows
                 if _normalize_title((row or {}).get("name"))
                 in candidates]
        if not exact:
            raise _line_error(
                "title_not_found",
                "wsyzy no exact title match for %s (suggest total %s)"
                % (clean_title,
                   (suggest or {}).get("total") or len(rows)))
        ids = ",".join(str(row.get("id")) for row in exact[:20])
        detail = self._fetch_backup_json(
            "https://api.wsyzy.net/api.php/provide/vod/?ac=detail&ids="
            + ids)
        items = detail.get("list") if isinstance(detail, dict) else []
        items = items if isinstance(items, list) else []
        if not items:
            raise _line_error(
                "title_not_found",
                "wsyzy detail empty for " + clean_title)
        wanted = _parse_episode_number(ep_name, ep_index)
        part_mark = ""
        trimmed = str(ep_name or "").strip()
        if re.search(r"[上下中]\s*$", trimmed):
            part_mark = trimmed[-1]
        scored = []
        for item in items:
            episodes = _parse_wsyzy_episodes(item.get("vod_play_url"))
            episode = None
            if len(episodes) == 1:
                episode = episodes[0]
            elif wanted is not None:
                numbered = [
                    ep for ep in episodes
                    if _parse_episode_number(ep["name"], None) == wanted]
                if part_mark:
                    episode = next(
                        (ep for ep in numbered
                         if part_mark in ep["name"]), None)
                elif numbered:
                    episode = numbered[0]
            rank = candidates.index(_normalize_title(
                item.get("vod_name"))) \
                if _normalize_title(item.get("vod_name")) in candidates \
                else len(candidates)
            scored.append({
                "item": item, "episodes": episodes,
                "episode": episode, "rank": rank,
            })
        scored.sort(key=lambda s: (
            0 if s["episode"] else 1,
            s["rank"],
            tuple(-ord(c) for c in str(s["item"].get("vod_time") or "")),
            -len(s["episodes"]),
        ))
        chosen = scored[0]
        if not chosen["episode"]:
            raise _line_error(
                "episode_missing",
                "wsyzy matched %s (%s episodes) but episode %s missing"
                % (chosen["item"].get("vod_name") or clean_title,
                   len(chosen["episodes"]), ep_name or ep_index or "?"))
        # master 直链现取：切片 sign 约 1.6h，不缓存 media 清单；
        # 抓 master+variant+首/中段探活，确认链活着再交播放器。
        try:
            media_text, media_url = self._fetch_media_playlist(
                chosen["episode"]["url"])
        except Exception as error:
            raise _line_error(
                "playlist_fetch_failed", "wsyzy %s" % error,
                getattr(error, "status", 0))
        rewritten, _first, stats = self._rewrite_playlist(
            media_text, media_url)
        if stats["segments_kept"] == 0:
            raise _line_error(
                "playlist_empty", "wsyzy playlist has no segments")
        probed = self._probe_segments(stats)
        item = chosen["item"]
        return {
            "ok": True,
            "via": "wsyzy",
            "line_label": LINE_LABELS["wsyzy"],
            "platform": _detect_platform(page_url),
            "kind": "hls",
            "url": chosen["episode"]["url"],
            "expires_at": None,
            "probed_segments": probed,
            "stats": stats,
            "play_headers": {"User-Agent": DESKTOP_UA},
            "matched": {
                "id": item.get("vod_id"),
                "name": item.get("vod_name"),
                "year": item.get("vod_year"),
                "type": item.get("type_name"),
                "remarks": item.get("vod_remarks"),
                "episode_name": chosen["episode"]["name"],
                "episode_total": len(chosen["episodes"]),
            },
        }

    # ---- 三线降级链（worker handleResolve）----

    def _resolve(self, page_url, via="auto", title="", ep_index="",
                 ep_name="", line_id=0, nocache=False):
        via_param = str(via or "auto").lower()
        platform = _detect_platform(page_url)
        order = ["aibox", "789", "wsyzy"]
        start_at = order.index(via_param) if via_param in order else 0
        attempts = []
        if platform == "mgtv" and start_at == 0:
            attempts.append({
                "line": "aibox", "status": "skipped",
                "code": "mango_backup_only",
                "message": "芒果主线切片代理禁用，直走备线", "ms": 0,
            })
            start_at = 1
        chain = order[start_at:]
        cache_key = None
        if not nocache:
            cache_key = hashlib.sha256("\n".join([
                page_url, via_param, str(title or ""),
                str(ep_index or ""), str(ep_name or ""),
                str(line_id), str(self.options.get("ad_filter", "1")),
            ]).encode("utf-8")).hexdigest()
            cached = _result_cache.get(cache_key)
            if cached and cached["expires_at"] > time.time():
                if cached.get("result") is not None:
                    result = dict(cached["result"])
                    result["cached"] = True
                    result["took_ms"] = 0
                    return result
                raise _UpstreamError(
                    cached["message"], 502,
                    {"error": {"code": "all_lines_failed",
                               "message": cached["message"],
                               "attempts": cached.get("attempts") or []}})
        started = time.time()
        last_error = None
        for line_via in chain:
            line_started = time.time()
            meta = {
                "via": line_via, "title": title,
                "ep_index": ep_index, "ep_name": ep_name,
            }
            try:
                if line_via == "aibox":
                    result = self._resolve_aibox(
                        page_url, line_id, meta=meta)
                elif line_via == "789":
                    result = self._resolve_789(page_url, meta=meta)
                else:
                    result = self._resolve_wsyzy(
                        page_url, title, ep_index, ep_name)
            except Exception as error:
                last_error = error
                payload = getattr(error, "payload", None) or {}
                code = ((payload.get("error") or {}).get("code")
                        if isinstance(payload, dict) else None)
                attempts.append({
                    "line": line_via, "status": "failed",
                    "code": code or "line_failed",
                    "message": str(error),
                    "upstream_status":
                        getattr(error, "status", None) or None,
                    "ms": int((time.time() - line_started) * 1000),
                })
                continue
            attempts.append({
                "line": line_via, "status": "ok",
                "ms": int((time.time() - line_started) * 1000),
            })
            result["attempts"] = attempts
            result["took_ms"] = int((time.time() - started) * 1000)
            if cache_key:
                ttl = (WSYZY_RESULT_TTL if line_via == "wsyzy"
                       else RESULT_TTL)
                _result_cache[cache_key] = {
                    "expires_at": time.time() + ttl,
                    "result": dict(result),
                }
                while len(_result_cache) > 40:
                    oldest = min(
                        _result_cache,
                        key=lambda k: _result_cache[k]["expires_at"])
                    del _result_cache[oldest]
            return result
        summary = "；".join(
            "%s: %s" % (LINE_LABELS[a["line"]], a["message"])
            for a in attempts if a["status"] == "failed")
        message = "全部线路解析失败（%s）" % summary
        if cache_key:
            _result_cache[cache_key] = {
                "expires_at": time.time() + 60,
                "result": None,
                "message": message,
                "attempts": attempts,
            }
        raise _UpstreamError(
            message, 502,
            {"error": {
                "code": "all_lines_failed",
                "message": message,
                "platform": platform,
                "attempts": attempts,
                "last_code": (
                    ((getattr(last_error, "payload", None) or {})
                     .get("error") or {}).get("code")
                    if last_error is not None else None),
            }})

    def _episodes(self, page_url):
        try:
            code, data = self._call_soplayer(
                "/public/episodes?url=" + quote(page_url, safe=""),
                method="GET")
        except Exception as error:
            raise _UpstreamError(
                str(error), getattr(error, "status", 0),
                {"error": {"code": "upstream_error",
                           "message": str(error)}})
        if code != 200 or (isinstance(data, dict) and data.get("error")):
            upstream_error = (data.get("error") or {}) \
                if isinstance(data, dict) else {}
            raise _UpstreamError(
                str(upstream_error.get("message")
                    or "upstream episodes failed"),
                code,
                {"error": {
                    "code": upstream_error.get("code")
                            or "episodes_failed",
                    "message": upstream_error.get("message")
                               or "upstream episodes failed"}})
        if isinstance(data, list):
            return {"ok": True, "episodes": data}
        result = dict(data or {})
        result["ok"] = True
        return result

    # ---- 本地 proxy：清单重拉 + 代理域切片回源 ----

    def _proxy_impl(self, params):
        params = params if isinstance(params, dict) else {}

        def _one(value):
            if isinstance(value, list):
                value = value[0] if value else ""
            return unquote(str(value or "").strip())

        ptype = _one(params.get("type"))
        if ptype == "pl":
            token = _one(params.get("token"))
            text = self._load_playlist(token) if token else None
            if text is None and token:
                # 缓存过期/被清：凭元数据重新解析一份再下发，
                # 长播重拉不断流。
                meta = self._playlist_meta(token)
                page_url = meta.get("page_url") or ""
                if page_url:
                    try:
                        resolved = self._resolve(
                            page_url, meta.get("via") or "auto",
                            meta.get("title") or "",
                            meta.get("ep_index") or "",
                            meta.get("ep_name") or "",
                            meta.get("line_id") or 0,
                            nocache=True)
                        text = self._load_playlist(
                            resolved.get("playlist_token") or "")
                    except Exception:
                        text = None
            if text is None:
                return [404, "text/plain; charset=utf-8",
                        "playlist expired", {}]
            return [200, "application/vnd.apple.mpegurl",
                    text.encode("utf-8"),
                    {"Cache-Control": "public, max-age=60"}]
        if ptype == "seg":
            target = _one(params.get("u") or params.get("url"))
            parsed = urlparse(target)
            if parsed.scheme != "https" or not _is_proxy_host(
                    parsed.hostname or ""):
                return [403, "text/plain; charset=utf-8",
                        "host not allowed", {}]
            headers = {"User-Agent": RELAY_UA}
            header_param = params.get("header")
            if isinstance(header_param, str):
                try:
                    header_param = json.loads(header_param)
                except Exception:
                    header_param = None
            if isinstance(header_param, dict):
                for key in ("Range", "range"):
                    if header_param.get(key):
                        headers["Range"] = str(header_param[key])
                        break
            try:
                code, resp_headers, body = self._raw_request(
                    target, headers=headers, timeout_ms=60000)
            except Exception as error:
                return [502, "text/plain; charset=utf-8",
                        str(error), {}]
            if code not in (200, 206):
                return [502, "text/plain; charset=utf-8",
                        "upstream segment http %s" % code, {}]
            extra = {}
            for name in ("content-length", "content-range",
                         "accept-ranges"):
                if resp_headers.get(name):
                    extra[name] = resp_headers[name]
            return [code,
                    resp_headers.get("content-type") or "video/mp2t",
                    body, extra]
        return [404, "text/plain; charset=utf-8", "not found", {}]

    def localProxy(self, param=None):
        params = param
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                params = dict(parse_qsl(params))
        return self._proxy_impl(params if isinstance(params, dict)
                                else {})

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

