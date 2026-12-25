# -*- coding: utf-8 -*-
"""
TVBox Python Spider - 果木 Guomu 1.4.6 (黄果 / huangguoai.com)

APK: https://dl.tuling.pp.ua/apps/Guomu-1.4.6.apk
     包名 com.guomu.huangguo, Flutter 应用, 开源仓库 DearLicy/guomu
     (APK 内字符串即指向该仓库, 源码与 APK 行为一致, 已逐项实测)

接口一览 (2026-11-19 沙箱实测, 全部匿名、无需登录、无需签名):
  源地址 (APK 内置 assets/data/source_manifest.json, 4 个, 2026-11-19
  curl 实测 /api/site/categories/video 全部 200):
      https://huangguoai.com            (默认, 实测主用)
      https://2a52.bmikbxhi.cc
      https://0705.fvlelaqt.cc
      https://xe0av.bmikbxhi.cc
  注意: hg_api.dart _sourceResolvers 里的 huangguoai.ai / hgai16.com
  (+ huangguoai.pages.dev / huang-guo.pages.dev) 不是内容源, 只是
  发布页/发现源 —— APP 的 _normalizeDiscoveredSource 明确把它们
  排除在内容源之外; 2026-11-19 实测它俩的 /api/* 均回 nginx 404
  (根路径是约 80KB 的发布页 HTML, 内含 huangguoai.com 等真源地址),
  故不列入换源列表。
  每站 API 形态相同, 信封 {"status":1,"data":{...}} / {"status":0,"msg":...}:
  GET  /api/site/categories/video              分类 (4 条, 见下)
  GET  /api/videos?page=&size=&sort=new        全部视频 (sort=new 最新)
  GET  /api/videos/category/{route}?page=&size=&sort=   分类分页
         sort: '' 默认 / 'new' 最新 / 'popular' 热门
  GET  /api/videos/tag/{tag}?page=&size=       按标签 (tag 为中文名)
  GET  /api/home/recommends?page=&size=        首页推荐
  GET  /api/ranks/{hot|recommend|potential}    榜单 (各 20 条, 无分页)
  GET  /api/search?q=&page=&size=              搜索 (匿名可用)
  GET  /api/tags                               标签目录
  GET  /api/videos/{id}                        详情 (episodes: ep_num/title/duration)
  POST /api/videos/{id}/episodes/{ep}/playback body {}   播放 (匿名可用)
         -> data.streams.main (m3u8, URL 自带 auth_key)
            data.streams.hevc (部分集有, main 为空时备用)
            data.cdn {authKey:'x-cdn-auth', authValue, app:'150'}
         播放器请求 m3u8/分片/crypt.key 时须带请求头
         x-cdn-auth + x-cdn-app, 否则可能 403。
         m3u8 为 AES-128 加密 HLS (EXT-X-KEY + crypt.key, 均可直接拉取),
         播放器按标准 HLS 处理即可, 无需 spider 解密。

APP 的真实调用方式是 POST {base}/api/edge/request, 信封
  {"method":..., "path":..., "body": base64(json), "content_type":...}
本 spider 优先直调 /api/* (实测直调与 edge 返回完全一致, 包括播放),
直调失败时自动回退 edge 信封, 再失败换下一个源地址。

分类实测 (2026-11-19):
  ai-duanju 短剧 1681 条, ai-manju 漫剧 117 条;
  ai-mogai / ai-huanlian 返回 {"status":0,"msg":"内容已下线"}, 已剔除。

封面图加密 (Dart lib/hg/widgets/hg_cover_crypto_native.dart):
  封面字节并非图片, 而是 AES-128-CBC 密文
    key = b'f5d965df75336270', iv = b'97b60394abc2fbe1', PKCS7 填充
  实测: openssl 解密后为 JPEG 1086x1448, 与 Dart 逻辑一致。
  故 vod_pic 指向 TVBox 本地代理, 由 localProxy() 实时解密后返回,
  否则 TVBox 直接加载会显示乱码/无图。
  AES 优先 pycryptodome / cryptography, 否则用内置纯 Python 实现
  (与 hongguo_downloader.py 同一套 _PureAES, 已验证与 openssl 结果一致)。

实测记录 (2026-11-19 沙箱, curl/urllib 直连):
  分类 4 条; feed 第 1 集《神瞳觉醒 第一季》id=12, 21 集;
  详情 episodes 21 条; 搜索“爱”首条《台北爱情故事》;
  播放 12@1/12@2/2833@1 均拿到 streams.main m3u8 (200, AES-128 HLS,
  首分片 1.68MB 可拉, crypt.key 16 字节可拉)。
  注意: 本机 requests 库经出口代理调该站会超时, spider 改用
  urllib.request (与 fygzcvhwqs1 spider 同款), 沙箱实测 0.36 秒/请求。
 
修复记录 (2026-11-21, 封面不显示):
  1. 封面地址不再硬编码 http://127.0.0.1:9978/proxy?do=cover —— 优先用壳提供的
     getProxyUrl(), 端口/路由由壳决定 (影视仓、海阔、羊壳的监听端口与 TVBox 不同,
     硬编码会让 vod_pic 全成死链); 可用 extend 的 proxy= / proxyPort= / proxyDo= 覆盖。
  2. 封面 URL 改用 base64url 参数 (type=img&u=...), 不经百分号转义; localProxy 同时
     兼容 u(b64) 与 url(百分号转义/明文), 并按 type/do 双键识别动作。
  3. localProxy 返回四元组 [状态码, MIME, body, 响应头] (TVBox/影视仓契约), 错误也返回
     四元组; 入参兼容 dict 或 JSON 字符串 (Chaquopy 会传字符串)。
  4. 解密容错: 残缺尾块裁掉、PKCS7 不成时按零填充兜底、JPEG 截到 EOI、PNG 截到 IEND、
     WEBP 按 RIFF 长度截; 解不出真图片时返回 502 而不是把密文当图片丢给壳端解码。
  5. 补 getName()/getDependence(); 类级属性兜底, localProxy 早于 init() 被调用不再抛异常。
  6. 解密结果按 URL 缓存 (最多 120 条), 来回滚动不重复拉 CDN。
"""

import base64
import json
import urllib.request
import urllib.parse
import urllib.error
import struct


# ----------------------------------------------------------------------------
# AES: 优先 pycryptodome / cryptography, 否则内置纯 Python 实现
# (仅 CBC 解密用于封面; _PureAES 与 hongguo_downloader.py 同源)
# ----------------------------------------------------------------------------
_AES_BACKEND = None
try:
    from Crypto.Cipher import AES as _CryptoAES
    _AES_BACKEND = "pycryptodome"
except ImportError:
    try:
        from cryptography.hazmat.primitives.ciphers import (
            Cipher as _Cipher, algorithms as _algorithms, modes as _modes)
        _AES_BACKEND = "cryptography"
    except ImportError:
        _AES_BACKEND = "pure"

_SBOX = (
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
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16)
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = (0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36,0x6c,0xd8,0xab,0x4d)


def _gmul(a, b):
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


_MUL = {m: [_gmul(x, m) for x in range(256)] for m in (2, 3, 9, 11, 13, 14)}


class _PureAES:
    """最小 AES (128/192/256) 块解密, 只供兜底。"""

    def __init__(self, key):
        nk = len(key) // 4
        self.nr = nk + 6
        w = [list(key[i * 4:(i + 1) * 4]) for i in range(nk)]
        for i in range(nk, 4 * (self.nr + 1)):
            t = list(w[-1])
            if i % nk == 0:
                t = [_SBOX[t[1]] ^ _RCON[i // nk - 1], _SBOX[t[2]], _SBOX[t[3]], _SBOX[t[0]]]
            elif nk > 6 and i % nk == 4:
                t = [_SBOX[x] for x in t]
            w.append([w[i - nk][j] ^ t[j] for j in range(4)])
        self._rk = [[w[r * 4 + c][row] for c in range(4) for row in range(4)]
                    for r in range(self.nr + 1)]

    @staticmethod
    def _shift(s, inv=False):
        out = [0] * 16
        for r in range(4):
            for c in range(4):
                src_c = (c + r) % 4 if not inv else (c - r) % 4
                out[r + 4 * c] = s[r + 4 * src_c]
        return out

    @staticmethod
    def _mix(s, inv=False):
        out = [0] * 16
        for c in range(4):
            a = s[4 * c:4 * c + 4]
            if not inv:
                out[4 * c + 0] = _MUL[2][a[0]] ^ _MUL[3][a[1]] ^ a[2] ^ a[3]
                out[4 * c + 1] = a[0] ^ _MUL[2][a[1]] ^ _MUL[3][a[2]] ^ a[3]
                out[4 * c + 2] = a[0] ^ a[1] ^ _MUL[2][a[2]] ^ _MUL[3][a[3]]
                out[4 * c + 3] = _MUL[3][a[0]] ^ a[1] ^ a[2] ^ _MUL[2][a[3]]
            else:
                out[4 * c + 0] = _MUL[14][a[0]] ^ _MUL[11][a[1]] ^ _MUL[13][a[2]] ^ _MUL[9][a[3]]
                out[4 * c + 1] = _MUL[9][a[0]] ^ _MUL[14][a[1]] ^ _MUL[11][a[2]] ^ _MUL[13][a[3]]
                out[4 * c + 2] = _MUL[13][a[0]] ^ _MUL[9][a[1]] ^ _MUL[14][a[2]] ^ _MUL[11][a[3]]
                out[4 * c + 3] = _MUL[11][a[0]] ^ _MUL[13][a[1]] ^ _MUL[9][a[2]] ^ _MUL[14][a[3]]
        return out

    def decrypt_block(self, block):
        s = [block[i] ^ self._rk[self.nr][i] for i in range(16)]
        for rnd in range(self.nr - 1, 0, -1):
            s = self._shift(s, inv=True)
            s = [_INV_SBOX[x] for x in s]
            s = [s[i] ^ self._rk[rnd][i] for i in range(16)]
            s = self._mix(s, inv=True)
        s = self._shift(s, inv=True)
        s = [_INV_SBOX[x] for x in s]
        return bytes(s[i] ^ self._rk[0][i] for i in range(16))


from functools import lru_cache


@lru_cache(maxsize=8)
def _pure_aes(key):
    return _PureAES(key)


def _aes_cbc_decrypt(key, iv, data):
    """AES-CBC NoPadding 解密 (长度须为 16 的倍数)。"""
    if not data:
        return b""
    data = data[:len(data) - (len(data) % 16)]
    if _AES_BACKEND == "pycryptodome":
        return _CryptoAES.new(key, _CryptoAES.MODE_CBC, iv[:16]).decrypt(data)
    if _AES_BACKEND == "cryptography":
        dec = _Cipher(_algorithms.AES(key), _modes.CBC(iv[:16])).decryptor()
        return dec.update(data) + dec.finalize()
    aes = _pure_aes(key)
    out = bytearray()
    prev = iv[:16]
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        dec = aes.decrypt_block(blk)
        out.extend(d ^ p for d, p in zip(dec, prev))
        prev = blk
    return bytes(out)


class Spider:
    # ====== 可配置项 ======
    # APK 内置源清单 (assets/data/source_manifest.json), 按序回退;
    # huangguoai.ai / hgai16.com 不是内容源 (见文件头注释, /api/* 404),
    # 故不列入
    BASES = [
        'https://huangguoai.com',
        'https://2a52.bmikbxhi.cc',
        'https://0705.fvlelaqt.cc',
        'https://xe0av.bmikbxhi.cc',
    ]
    IMG_ORIGIN = 'https://pic.drleao.cn'  # 相对路径封面的图床 (Dart kHgImageOrigin)
    # 封面 AES-128-CBC (Dart hg_cover_crypto_native.dart)
    COVER_KEY = b'f5d965df75336270'
    COVER_IV = b'97b60394abc2fbe1'
    # 下线分类 (2026-11-19 实测 status=0 "内容已下线"), 不进 homeContent
    OFFLINE_ROUTES = {'ai-mogai', 'ai-huanlian'}
    TOKEN = ''  # 可选: 登录后 Bearer token (目前浏览/搜索/播放均匿名可用)
    PROXY_HOST = '127.0.0.1'
    PROXY_PORT = 9978
    PROXY_DO = 'py'        # 回退代理路由键; 壳给 getProxyUrl() 时以壳为准
    PROXY_URL = ''         # extend 里 proxy=http://... 可整条覆盖代理地址
    # =====================

    # 实例属性兜底: 部分壳在 init() 之前就会调 localProxy
    _base = BASES[0]
    _tag_cache = None
    _img_cache = {}

    def getName(self):
        return '果木短剧'

    def getDependence(self):
        return []

    UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
    PAGE_SIZE = 20

    def init(self, extend=''):
        # extend: base=https://xxx (换源) / token=xxx / proxyPort=xxxx
        #         proxy=http://host:port/proxy?do=py (整条覆盖) / proxyDo=py
        self._base = self.BASES[0]
        self._tag_cache = None
        self._img_cache = {}
        if isinstance(extend, dict):
            pairs = ['%s=%s' % (k, v) for k, v in extend.items()]
        else:
            pairs = str(extend or '').replace('\n', ';').split(';')
        for part in pairs:
            part = str(part).strip()
            if part.startswith('base='):
                self._base = part[5:].rstrip('/')
            elif part.startswith('token='):
                self.TOKEN = part[6:]
            elif part.startswith('proxyPort='):
                try:
                    self.PROXY_PORT = int(part[10:])
                except ValueError:
                    pass
            elif part.startswith('proxyDo='):
                self.PROXY_DO = part[8:].strip() or self.PROXY_DO
            elif part.startswith('proxy='):
                self.PROXY_URL = part[6:].strip()
        return {}

    # ---------- 底层 ----------
    def _headers(self, base):
        h = {'User-Agent': self.UA, 'Accept': 'application/json',
             'Referer': base + '/'}
        if self.TOKEN:
            h['Authorization'] = 'Bearer ' + self.TOKEN
        return h

    def _fetch(self, url, data=None, headers=None, timeout=20, attempts=3):
        """一次 HTTP 请求, 返回 (status, bytes); 失败返回 (0, b'')。
        服务端偶发提前断连 (IncompleteRead/RemoteDisconnected),
        默认最多重试 3 次; 断连时残留的 partial 字节若完整也可用。"""
        import time as _time
        import http.client as _http_client
        if not url or not str(url).lower().startswith(('http://', 'https://')):
            return 0, b''
        for attempt in range(max(1, attempts)):
            req = urllib.request.Request(url, data=data,
                                         headers=headers or {},
                                         method='GET' if data is None else 'POST')
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.status, r.read()
            except urllib.error.HTTPError as e:
                try:
                    return e.code, e.read()
                except Exception:
                    return e.code, b''
            except _http_client.IncompleteRead as e:
                partial = getattr(e, 'partial', b'') or b''
                if partial:
                    return 200, partial
                if attempt < attempts - 1:
                    _time.sleep(0.5 * (attempt + 1))
                    continue
                return 0, b''
            except Exception:
                if attempt < attempts - 1:
                    _time.sleep(0.5 * (attempt + 1))
                    continue
                return 0, b''
        return 0, b''

    @staticmethod
    def _envelope(raw):
        """解析 {status:1, data} 信封; 成功返回 data, 否则 None。"""
        try:
            obj = json.loads(raw.decode('utf-8', 'ignore'))
        except Exception:
            return None
        if not isinstance(obj, dict) or obj.get('status') != 1:
            return None
        return obj.get('data')

    def _api(self, method, path, body=None):
        """调一个接口, 返回 data (dict/list) 或 None。
        每站先直调 /api/*, 失败再走 APP 的 /api/edge/request 信封,
        再失败换下一站。"""
        for base in [self._base] + [b for b in self.BASES if b != self._base]:
            # 1) 直调
            url = base + path
            headers = self._headers(base)
            data = None
            if body is not None:
                data = json.dumps(body).encode('utf-8')
                headers['Content-Type'] = 'application/json'
            if method == 'GET':
                status, raw = self._fetch(url, None, headers)
            else:
                status, raw = self._fetch(url, data, headers)
            if status == 200:
                d = self._envelope(raw)
                if d is not None:
                    self._base = base
                    return d
            # 2) edge 信封 (APP 原生方式)
            env = {'method': method.upper(), 'path': path,
                   'body': base64.b64encode(json.dumps(body).encode()).decode()
                           if body is not None else '',
                   'content_type': 'application/json' if body is not None else ''}
            status, raw = self._fetch(
                base + '/api/edge/request',
                json.dumps(env).encode('utf-8'),
                dict(headers, **{'Content-Type': 'application/json'}))
            if status == 200:
                d = self._envelope(raw)
                if d is not None:
                    self._base = base
                    return d
        return None

    def _get(self, path):
        return self._api('GET', path)

    def _post(self, path, body=None):
        return self._api('POST', path, body if body is not None else {})

    # ---------- 封面 ----------
    @staticmethod
    def _looks_like_image(data):
        if not data or len(data) < 4:
            return False
        return (data[:3] == b'\xff\xd8\xff' or data[:8] == b'\x89PNG\r\n\x1a\n'
                or data[:3] == b'GIF' or (data[:4] == b'RIFF' and data[8:12] == b'WEBP'))

    @classmethod
    def _decrypt_cover(cls, data):
        """Dart decryptCover: 已是图片直接返回; 否则 AES-CBC 解密 + 去填充 + 截到图片结尾。
        解不出真图片时返回 b'' —— 由调用方回 502, 不把密文当图片丢给壳端解码。"""
        if not data:
            return b''
        if cls._looks_like_image(data):
            return data
        # 偶发断连/截断下载: 先裁掉不满 16 字节的残尾, 再解
        if len(data) % 16:
            data = data[:len(data) - (len(data) % 16)]
        if not data:
            return b''
        try:
            out = _aes_cbc_decrypt(cls.COVER_KEY, cls.COVER_IV, data)
        except Exception:
            out = b''
        if not out:
            return b''
        pad = out[-1]
        if 1 <= pad <= 16 and out[-pad:] == bytes([pad]) * pad:
            out = out[:-pad]
        else:
            # 部分站点填充不规范: 按零填充兜底
            stripped = out.rstrip(b'\x00')
            if stripped:
                out = stripped
        if out[:2] == b'\xff\xd8':                     # JPEG: 截到 EOI
            end = out.rfind(b'\xff\xd9')
            if end > 2:
                out = out[:end + 2]
        elif out[:8] == b'\x89PNG\r\n\x1a\n':        # PNG: 截到 IEND
            end = out.rfind(b'IEND')
            if end > 0:
                out = out[:end + 8]
        elif out[:4] == b'RIFF' and out[8:12] == b'WEBP':  # WEBP: 按 RIFF 长度截
            if len(out) >= 8:
                size = struct.unpack('<I', out[4:8])[0] + 8
                if 0 < size <= len(out):
                    out = out[:size]
        return out if cls._looks_like_image(out) else b''

    @staticmethod
    def _img_mime(data):
        if data[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image/png'
        if data[:3] == b'GIF':
            return 'image/gif'
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return 'image/webp'
        return 'image/jpeg'

    def _resolve_cover(self, url):
        """相对路径封面 -> 图床绝对地址 (Dart resolveHgMediaUrl)。"""
        url = (url or '').strip()
        if not url:
            return ''
        if url.startswith('//'):
            return 'https:' + url
        low = url.lower()
        if low.startswith('http://') or low.startswith('https://'):
            return url
        if url.startswith('/'):
            return self.IMG_ORIGIN + url
        return self.IMG_ORIGIN + '/' + url.lstrip('/')

    def _proxy_base(self):
        """代理地址: 优先壳给的 getProxyUrl(), 再 PROXY_URL, 最后 127.0.0.1:PROXY_PORT。
        硬编码端口在影视仓/海阔/羊壳上常与壳实际监听端口不一致, 会让 vod_pic 全成死链。"""
        if self.PROXY_URL:
            return self.PROXY_URL
        try:
            u = self.getProxyUrl()
            if u:
                return str(u)
        except Exception:
            pass
        return 'http://%s:%d/proxy?do=%s' % (self.PROXY_HOST, self.PROXY_PORT,
                                            self.PROXY_DO or 'py')

    def _img(self, item):
        """封面图经壳代理解密 (localProxy), 否则壳端拿到的是 AES 密文 -> 无图/乱码。"""
        url = self._resolve_cover(item.get('cover') or item.get('image')
                                  or item.get('pic') or '')
        if not url:
            return ''
        try:
            base = self._proxy_base()
        except Exception:
            return url
        if not base:
            return url
        sep = '&' if '?' in base else '?'
        token = base64.urlsafe_b64encode(url.encode('utf-8')).decode('ascii').rstrip('=')
        return '%s%stype=img&u=%s' % (base, sep, token)

    @staticmethod
    def _param_url(params):
        """从代理回参里取封面地址: 兼容 u(base64url) / url(百分号转义) / 明文。"""
        raw = (params.get('u') or params.get('url') or params.get('img')
               or params.get('src') or '')
        raw = str(raw).strip()
        if not raw:
            return ''
        low = raw.lower()
        if low.startswith('http://') or low.startswith('https://'):
            return raw
        # 1) base64url: _img 的默认编码, 不经百分号转义, 最稳
        try:
            pad = '=' * (-len(raw) % 4)
            dec = base64.urlsafe_b64decode(raw + pad).decode('utf-8', 'ignore').strip()
            if dec.lower().startswith(('http://', 'https://')):
                return dec
        except Exception:
            pass
        # 2) 百分号转义: 壳若不解码 query, url= 会是 %3A%2F%2F 形态
        dec = urllib.parse.unquote(raw).strip()
        if dec.lower().startswith(('http://', 'https://')):
            return dec
        return ''

    @staticmethod
    def _proxy_ret(code, mime, body):
        """TVBox/影视仓 契约: [状态码, MIME, body, 响应头]。"""
        return [code, mime, body, {'Cache-Control': 'max-age=604800',
                                   'Access-Control-Allow-Origin': '*'}]

    def localProxy(self, params):
        """壳端 /proxy 回调: 取加密封面 -> AES-CBC 解密 -> 返回真实图片字节。"""
        if isinstance(params, bytes):
            try:
                params = params.decode('utf-8', 'ignore')
            except Exception:
                params = ''
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                # 退一步: 直接当 query 串解
                try:
                    params = dict(urllib.parse.parse_qsl(params.lstrip('?')))
                except Exception:
                    params = {}
        if not isinstance(params, dict):
            params = {}
        typ = str(params.get('type') or params.get('do') or '').strip().lower()
        url = self._param_url(params)
        if not url:
            return self._proxy_ret(404, 'text/plain', b'no url')
        if typ and typ not in ('img', 'cover', 'pic', 'image', 'py'):
            return self._proxy_ret(404, 'text/plain', b'bad action')
        hit = self._img_cache.get(url)
        if hit:
            return self._proxy_ret(200, hit[0], hit[1])
        referer = (getattr(self, '_base', '') or self.BASES[0]).rstrip('/') + '/'
        status, data = self._fetch(
            url, None,
            {'User-Agent': self.UA, 'Referer': referer,
             'Accept': 'image/avif,image/webp,image/*,*/*;q=0.8'},
            timeout=10, attempts=2)
        if status != 200 or not data:
            return self._proxy_ret(404, 'text/plain', b'fetch failed')
        img = self._decrypt_cover(data)
        if not img:
            return self._proxy_ret(502, 'text/plain', b'decrypt failed')
        mime = self._img_mime(img)
        if len(self._img_cache) > 120:
            self._img_cache.clear()
        self._img_cache[url] = (mime, img)
        return self._proxy_ret(200, mime, img)

    # ---------- 列表 ----------
    def _page_of(self, data, pg):
        """分页信封 {items, pagination{page,pages,size,total}} -> TVBox 格式。"""
        if not isinstance(data, dict):
            return {'list': [], 'page': pg, 'pagecount': 1,
                    'limit': Spider.PAGE_SIZE, 'total': 0}
        items = data.get('items') or []
        pag = data.get('pagination') or {}
        total = int(pag.get('total') or len(items) or 0)
        pages = int(pag.get('pages') or 1)
        return {'list': [self._vod(x) for x in items if isinstance(x, dict)],
                'page': int(pag.get('page') or pg), 'pagecount': max(1, pages),
                'limit': int(pag.get('size') or Spider.PAGE_SIZE), 'total': total}

    def _vod(self, item):
        vid = item.get('id') or item.get('video_id') or ''
        total = item.get('total_episodes') or item.get('episode_count') or 0
        finished = item.get('is_finished')
        if total:
            remarks = ('全 %s 集' % total) if finished else ('更新至 %s 集' % total)
        else:
            remarks = ''
        if not remarks and item.get('score'):
            remarks = '%s分' % item.get('score')
        return {
            'vod_id': str(vid),
            'vod_name': item.get('title') or '',
            'vod_pic': self._img(item),
            'vod_remarks': remarks,
        }

    def _tags(self):
        """标签目录: /api/tags -> 去重标签名 (按 hot_score 降序, 截 30 个)。"""
        if self._tag_cache is not None:
            return self._tag_cache
        self._tag_cache = []
        data = self._get('/api/tags')
        if isinstance(data, dict):
            seen = set()
            tags = []
            for g in data.get('categories') or []:
                for t in (g or {}).get('tags') or []:
                    name = (t or {}).get('name') or ''
                    if name and name not in seen:
                        seen.add(name)
                        tags.append((int((t or {}).get('hot_score') or 0), name))
            tags.sort(reverse=True)
            self._tag_cache = [n for _, n in tags[:30]]
        return self._tag_cache

    # ---------- TVBox 标准接口 ----------
    def homeContent(self, filter):
        classes = [
            {'type_id': 'recommend', 'type_name': '推荐'},
            {'type_id': 'new', 'type_name': '最新'},
            {'type_id': 'hot', 'type_name': '热播榜'},
        ]
        filters = {}
        data = self._get('/api/site/categories/video')
        if isinstance(data, dict):
            for c in data.get('items') or []:
                route = c.get('route') or ''
                if not route or route in self.OFFLINE_ROUTES:
                    continue
                classes.append({'type_id': route,
                                'type_name': c.get('name') or route})
        sort_filter = {'key': 'sort', 'name': '排序', 'value': [
            {'n': '默认', 'v': ''},
            {'n': '最新', 'v': 'new'},
            {'n': '热门', 'v': 'popular'},
        ]}
        for cl in classes:
            if cl['type_id'] in ('recommend', 'new', 'hot'):
                continue
            flt = [sort_filter]
            tags = self._tags()
            if tags:
                flt.append({'key': 'tag', 'name': '标签', 'value':
                            [{'n': '全部', 'v': ''}] +
                            [{'n': t, 'v': t} for t in tags]})
            filters[cl['type_id']] = flt
        return {'class': classes, 'filters': filters}

    def homeVideoContent(self):
        data = self._get('/api/home/recommends?page=1&size=%d' % self.PAGE_SIZE)
        if not isinstance(data, dict):
            return {'list': []}
        return {'list': [self._vod(x) for x in (data.get('items') or [])
                         if isinstance(x, dict)]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        extend = extend or {}
        if tid == 'recommend':
            data = self._get('/api/home/recommends?page=%d&size=%d'
                             % (pg, self.PAGE_SIZE))
            return self._page_of(data, pg)
        if tid == 'new':
            data = self._get('/api/videos?page=%d&size=%d&sort=new'
                             % (pg, self.PAGE_SIZE))
            return self._page_of(data, pg)
        if tid == 'hot':
            # 榜单无分页, 只有第 1 页 (20 条)
            data = self._get('/api/ranks/hot')
            if not isinstance(data, dict):
                return {'list': []}
            items = data.get('items') or []
            vods = []
            for x in items:
                if isinstance(x, dict) and x.get('video_id'):
                    vods.append(self._vod(x))
            return {'list': vods, 'page': 1, 'pagecount': 1,
                    'limit': len(vods), 'total': len(vods)}
        tag = extend.get('tag') or ''
        if tag:
            data = self._get('/api/videos/tag/%s?page=%d&size=%d'
                             % (urllib.parse.quote(tag, safe=''), pg, self.PAGE_SIZE))
            return self._page_of(data, pg)
        sort = extend.get('sort') or ''
        q = ('&sort=%s' % urllib.parse.quote(sort)) if sort else ''
        data = self._get('/api/videos/category/%s?page=%d&size=%d%s'
                         % (urllib.parse.quote(str(tid), safe=''), pg,
                            self.PAGE_SIZE, q))
        return self._page_of(data, pg)

    def detailContent(self, ids):
        vid = ids[0] if ids else ''
        data = self._get('/api/videos/%s' % urllib.parse.quote(str(vid), safe=''))
        if not isinstance(data, dict) or not data.get('id'):
            return {'list': []}
        episodes = data.get('episodes') or []
        if episodes:
            play_url = '#'.join(
                '第%s集$%s@%s' % (ep.get('ep_num') or i + 1, vid, ep.get('ep_num') or i + 1)
                for i, ep in enumerate(episodes) if isinstance(ep, dict))
        else:
            play_url = '正片$%s@1' % vid
        total = data.get('total_episodes') or data.get('episode_count') or len(episodes)
        finished = data.get('is_finished')
        remarks = ''
        if total:
            remarks = ('全 %s 集' % total) if finished else ('更新至 %s 集' % total)
        if data.get('score'):
            remarks += (' | %s分' % data.get('score')) if remarks else ('%s分' % data.get('score'))
        author = data.get('author') or {}
        vod = {
            'vod_id': str(data.get('id') or vid),
            'vod_name': data.get('title') or '',
            'vod_pic': self._img(data),
            'vod_content': (data.get('description') or '').strip(),
            'vod_remarks': remarks,
            'vod_year': str(data.get('created_at') or '')[:4],
            'vod_actor': author.get('name') or '',
            'vod_tag': ','.join(data.get('tags') or []),
            'vod_play_from': '黄果',
            'vod_play_url': play_url,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg='1'):
        pg = int(pg) if str(pg).isdigit() else 1
        data = self._get('/api/search?q=%s&page=%d&size=%d'
                         % (urllib.parse.quote(key, safe=''), pg, self.PAGE_SIZE))
        return self._page_of(data, pg)

    def playerContent(self, flag, id, vipFlags):
        # id 形如 "123@2" (详情页拼的), 裸 id 默认第 1 集
        if '@' in str(id):
            vid, ep = str(id).rsplit('@', 1)
            ep = int(ep) if ep.isdigit() else 1
        else:
            vid, ep = str(id), 1
        data = self._post('/api/videos/%s/episodes/%s/playback'
                          % (urllib.parse.quote(vid, safe=''), ep), {})
        if not isinstance(data, dict):
            return {'url': ''}
        streams = data.get('streams') or {}
        url = (streams.get('main') or streams.get('preview')
               or streams.get('hevc') or data.get('video_url') or '').strip()
        if not url:
            return {'url': ''}
        headers = {'User-Agent': self.UA, 'Referer': self._base + '/'}
        cdn = data.get('cdn') or {}
        if cdn.get('authKey') and cdn.get('authValue'):
            headers[cdn['authKey']] = cdn['authValue']
        if cdn.get('app'):
            headers['x-cdn-app'] = str(cdn['app'])
        # m3u8 为 AES-128 加密 HLS, key/分片随 m3u8 的 auth_key 直接拉取,
        # 播放器按标准 HLS 处理; 请求头须随播放请求一起发给 CDN。
        return {'parse': 0, 'url': url, 'header': headers}

    def isVideoFormat(self, url):
        return url.endswith('.m3u8') or url.endswith('.mp4')

    def manualVideoCheck(self):
        return None


if __name__ == '__main__':
    # 自测: python3 guomu_spider.py
    sp = Spider()
    sp.init()
    cats = sp.homeContent(True)
    print('categories:', [(c['type_id'], c['type_name']) for c in cats.get('class', [])])
    home = sp.homeVideoContent()
    print('home recommends:', len(home.get('list', [])),
          (home['list'][0] if home.get('list') else None))
    lst = sp.categoryContent('ai-duanju', 1, True, {})
    print('ai-duanju p1:', len(lst.get('list', [])), 'pagecount:', lst.get('pagecount'),
          (lst['list'][0] if lst.get('list') else None))
    print('search 爱:', sp.searchContent('爱', False, '1').get('list', [])[:2])
    if lst.get('list'):
        vid = lst['list'][0]['vod_id']
        det = sp.detailContent([vid])
        print('detail:', det['list'][0]['vod_name'] if det.get('list') else None,
              'episodes:', det['list'][0]['vod_play_url'].count('#') + 1 if det.get('list') else 0)
        print('playback 1:', sp.playerContent('黄果', vid + '@1', []))
