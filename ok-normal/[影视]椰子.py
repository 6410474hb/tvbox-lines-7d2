# -*- coding: utf-8 -*-
# 椰子 1.0.3 (com.asjdhjhd.mgd.p4) - TVBox/DsPlayer/OK影视源
# 协议: gRPC (HTTP/2 + protobuf), 纯标准库 + pycryptodome, 无 grpcio
# 鉴权: x-app-auth = AES-256-ECB(pkg=..&ver=1.0.3&ts=ms, key=AKgCM4C6ECGA4sk0GzerSvqh2oF9p_fp)
# 会话: DeviceEnroll(Ed25519 设备钥, proof=juzi-enroll-v1) -> SessionHandshake(X25519 会话钥,
#   proof=juzi-session-v1, 含 epoch+nonce) -> f3=服务端会话公钥 -> shared=X25519(会话私钥, f3)
#   -> sign_key=HKDF-SHA256(shared, salt=None, info="juzi-session-v1", 32)
# x-sign: hex(HMAC-SHA256(sign_key, "{deviceId}\n{epoch}\n/api.v1.ParseService/ParsePlayUrl\n{tsMs}\n{nonce}\n{from}\n{rawUrl}\n{vodId}\n{episode}"))
#   头: x-device-id / x-device-epoch / x-sign-ts / x-sign-nonce / x-sign, 无 x-sign-vapp
# 登录: UserService.Login (账号密码 + device_id), JWT 30天, 登录不依赖 enroll/handshake
# 内容: yezi1=Home/Video/Detail/Parse, yezi2=Search (yezi.txt 可更新域名)
# 域名: yezi1.xn--vhq504a1oxpsijky.com (福安隆茶业.com), yezi2 同理
# 线路排序: 4K > 蓝光 > 1080/超清 > 其他, 解析/备用沉底
# x-sign 已破并 live 验证 (2026-11-30): 全新会话 enroll->handshake->ParsePlayUrl 一次过,
#   SH4K 出真链 https://api.wki8.com/SH4K/....m3u8?token=...&time=...&SH4K.m3u8
import base64
import gzip
import hashlib
import hmac as _hmac
import json
import math
import os
import random
import socket
import ssl
import struct
import time
import urllib.request
from urllib.parse import urlparse

try:
    from base.spider import BaseSpider
except Exception:
    class BaseSpider(object):
        pass

try:
    from Crypto.Cipher import AES
    from Crypto.Util.Padding import pad as _pkcs7_pad
    _HAS_AES = True
except Exception:
    _HAS_AES = False

# ---------------- 常量 ----------------
PKG = 'com.asjdhjhd.mgd.p4'
VER = '1.0.3'
APP_KEY = b'AKgCM4C6ECGA4sk0GzerSvqh2oF9p_fp'  # x-app-auth AES-256-ECB key
DEF_ACCOUNT = 'xy8888'
DEF_PASSWORD = 'abc123'
DEF_HOST1 = 'yezi1.xn--vhq504a1oxpsijky.com'
DEF_HOST2 = 'yezi2.xn--vhq504a1oxpsijky.com'
CONFIG_URL = 'https://1848463092.cdn.123clouddisk.com/1848463092/cct/yezi.txt'
UA = 'grpc-dart/5.2.0 (dart/3.11.5)'
# ---------------- 纯 Python 密码学 (Ed25519 + X25519 + HKDF, 无第三方依赖) ----------------
_Q = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _Q - 2, _Q) % _Q
_I = pow(2, (_Q - 1) // 4, _Q)

def _ed_H(m):
    return hashlib.sha512(m).digest()

def _ed_inv(x):
    return pow(x, _Q - 2, _Q)

def _ed_xrecover(y):
    xx = (y * y - 1) * _ed_inv(_D * y * y + 1) % _Q
    x = pow(xx, (_Q + 3) // 8, _Q)
    if (x * x - xx) % _Q != 0:
        x = (x * _I) % _Q
    if x % 2 != 0:
        x = _Q - x
    return x

_By = 4 * _ed_inv(5) % _Q
_B = [_ed_xrecover(_By) % _Q, _By % _Q]

def _edwards(P, Q):
    x1, y1 = P
    x2, y2 = Q
    x3 = (x1 * y2 + x2 * y1) * _ed_inv(1 + _D * x1 * x2 * y1 * y2) % _Q
    y3 = (y1 * y2 + x1 * x2) * _ed_inv(1 - _D * x1 * x2 * y1 * y2) % _Q
    return [x3, y3]

def _ed_scalarmult(P, e):
    Q = [0, 1]
    while e:
        if e & 1:
            Q = _edwards(Q, P)
        P = _edwards(P, P)
        e >>= 1
    return Q

def _ed_encodepoint(P):
    x, y = P
    return ((y & ((1 << 255) - 1)) | ((x & 1) << 255)).to_bytes(32, 'little')

def _ed_bit(h, i):
    return (h[i // 8] >> (i % 8)) & 1

def _ed25519_pubkey(sk32):
    h = _ed_H(sk32)
    a = 2 ** 254 + sum(2 ** i * _ed_bit(h, i) for i in range(3, 254))
    return _ed_encodepoint(_ed_scalarmult(_B, a))

def _ed25519_sign(msg, sk32, pk32):
    h = _ed_H(sk32)
    a = 2 ** 254 + sum(2 ** i * _ed_bit(h, i) for i in range(3, 254))
    r = int.from_bytes(_ed_H(h[32:] + msg), 'little')
    R = _ed_scalarmult(_B, r)
    S = (r + int.from_bytes(_ed_H(_ed_encodepoint(R) + pk32 + msg), 'little') * a) % _L
    return _ed_encodepoint(R) + S.to_bytes(32, 'little')

_P255 = 2 ** 255 - 19
_A24 = 121665

def _x25519(k32, u32):
    k = bytearray(k32)
    k[0] &= 248
    k[31] &= 127
    k[31] |= 64
    k = int.from_bytes(k, 'little')
    x1 = int.from_bytes(u32, 'little') & ((1 << 255) - 1)
    x2, z2, x3, z3, swap = 1, 0, x1, 1, 0
    for t in range(254, -1, -1):
        k_t = (k >> t) & 1
        swap ^= k_t
        if swap:
            x2, x3 = x3, x2
            z2, z3 = z3, z2
        swap = k_t
        A = (x2 + z2) % _P255
        AA = A * A % _P255
        B = (x2 - z2) % _P255
        BB = B * B % _P255
        E = (AA - BB) % _P255
        C = (x3 + z3) % _P255
        D = (x3 - z3) % _P255
        DA = D * A % _P255
        CB = C * B % _P255
        x3 = (DA + CB) ** 2 % _P255
        z3 = x1 * (DA - CB) ** 2 % _P255
        x2 = AA * BB % _P255
        z2 = E * (AA + _A24 * E) % _P255
    if swap:
        x2, x3 = x3, x2
        z2, z3 = z3, z2
    return (x2 * pow(z2, _P255 - 2, _P255) % _P255).to_bytes(32, 'little')

def _hkdf_sha256(ikm, salt, info, length):
    if salt is None:
        salt = bytes(32)
    prk = _hmac.new(salt, ikm, hashlib.sha256).digest()
    out = b''
    t = b''
    i = 1
    while len(out) < length:
        t = _hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]

# ---------------- protobuf 最小编解码 ----------------
def _varint(n):
    out = bytearray()
    while True:
        b = n & 0x7f
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)

def _vf(fn, n):
    return bytes([(fn << 3) | 0]) + _varint(n)

def _sf(fn, s):
    b = s.encode('utf-8') if isinstance(s, str) else s
    return bytes([(fn << 3) | 2]) + _varint(len(b)) + b

def _read_varint(buf, i):
    v = 0
    sh = 0
    while i < len(buf):
        b = buf[i]
        i += 1
        v |= (b & 0x7f) << sh
        sh += 7
        if not (b & 0x80):
            break
    return v, i

def _parse(buf):
    """返回 {field: [(wiretype, value)]}; value 为 int / bytes / 负数varint."""
    out = {}
    i = 0
    n = len(buf)
    while i < n:
        try:
            tag, i = _read_varint(buf, i)
        except Exception:
            break
        if tag == 0:
            break
        fn, wt = tag >> 3, tag & 7
        if fn == 0:
            break
        try:
            if wt == 0:
                v, i = _read_varint(buf, i)
                # zigzag 负数还原
                if v >= (1 << 63):
                    v -= (1 << 64)
                out.setdefault(fn, []).append((0, v))
            elif wt == 2:
                ln, i = _read_varint(buf, i)
                v = buf[i:i + ln]
                i += ln
                out.setdefault(fn, []).append((2, bytes(v)))
            elif wt == 5:
                v = buf[i:i + 4]
                i += 4
                out.setdefault(fn, []).append((5, bytes(v)))
            elif wt == 1:
                v = buf[i:i + 8]
                i += 8
                out.setdefault(fn, []).append((1, bytes(v)))
            else:
                break
        except Exception:
            break
    return out

def _s(fields, fn, default=''):
    """取字符串字段."""
    try:
        for wt, v in fields.get(fn, []):
            if wt == 2:
                return v.decode('utf-8', 'replace')
    except Exception:
        pass
    return default

def _v(fields, fn, default=0):
    try:
        for wt, v in fields.get(fn, []):
            if wt == 0:
                return v
    except Exception:
        pass
    return default

def _msgs(fields, fn):
    """取嵌套消息列表 (单条也归一化为列表)."""
    res = []
    try:
        for wt, v in fields.get(fn, []):
            if wt == 2:
                res.append(_parse(v))
    except Exception:
        pass
    return res

def _b64url_decode(s):
    s = s.strip()
    s += '=' * (-len(s) % 4)
    return base64.urlsafe_b64decode(s.encode())

# ---------------- 最小 HTTP/2 gRPC 客户端 (纯标准库) ----------------
def _hpack_int(n, prefix_bits):
    mx = (1 << prefix_bits) - 1
    if n < mx:
        return bytes([n])
    out = bytearray([mx])
    n -= mx
    while n >= 128:
        out.append((n % 128) + 128)
        n //= 128
    out.append(n)
    return bytes(out)

def _hpack_lit(name, value):
    nb = name.encode()
    vb = value.encode() if isinstance(value, str) else value
    return b'\x00' + _hpack_int(len(nb), 7) + nb + _hpack_int(len(vb), 7) + vb

def _frame(ftype, flags, sid, payload):
    return struct.pack('>I', len(payload))[1:] + bytes([ftype, flags]) + struct.pack('>I', sid & 0x7fffffff) + payload

class _H2Grpc(object):
    def __init__(self, host, port=443, timeout=15):
        self.host = host
        self.timeout = timeout
        self.buf = b''
        self.sid = 1
        self.sock = None
        self._connect()

    def _raw_connect(self):
        px = os.environ.get('YEZI_PROXY') or ''
        if px:
            pu = urlparse(px)
            s = socket.create_connection((pu.hostname, pu.port or 3128), timeout=self.timeout)
            auth = ''
            if pu.username:
                auth = 'Proxy-Authorization: Basic ' + base64.b64encode(
                    ('%s:%s' % (pu.username, pu.password or '')).encode()).decode() + '\r\n'
            s.sendall(('CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n%s\r\n' % (
                self.host, 443, self.host, 443, auth)).encode())
            resp = b''
            while b'\r\n\r\n' not in resp:
                ch = s.recv(4096)
                if not ch:
                    raise IOError('proxy closed')
                resp += ch
            if b' 200 ' not in resp.split(b'\r\n', 1)[0]:
                raise IOError('proxy CONNECT failed')
            return s
        return socket.create_connection((self.host, 443), timeout=self.timeout)

    def _connect(self):
        ctx = ssl.create_default_context()
        ctx.set_alpn_protocols(['h2'])
        raw = self._raw_connect()
        self.sock = ctx.wrap_socket(raw, server_hostname=self.host)
        if self.sock.selected_alpn_protocol() != 'h2':
            raise IOError('server did not negotiate h2')
        self.buf = b''
        self.sid = 1
        self.sock.sendall(b'PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n')
        self.sock.sendall(_frame(0x4, 0, 0, b''))
        self._read_until_settings()

    def _recv_exact(self, n):
        while len(self.buf) < n:
            ch = self.sock.recv(65536)
            if not ch:
                raise IOError('closed')
            self.buf += ch
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _read_frame(self):
        hdr = self._recv_exact(9)
        ln = int.from_bytes(hdr[0:3], 'big')
        ftype = hdr[3]
        flags = hdr[4]
        sid = int.from_bytes(hdr[5:9], 'big') & 0x7fffffff
        payload = self._recv_exact(ln) if ln else b''
        return ftype, flags, sid, payload

    def _read_until_settings(self):
        while True:
            ftype, flags, sid, payload = self._read_frame()
            if ftype == 0x4 and sid == 0 and not (flags & 0x1):
                self.sock.sendall(_frame(0x4, 0x1, 0, b''))
                return
            if ftype == 0x6:
                self.sock.sendall(_frame(0x6, 0x1, 0, payload))

    def call(self, path, body, headers):
        sid = self.sid
        self.sid += 2
        hp = b''.join([_hpack_lit(':method', 'POST'), _hpack_lit(':scheme', 'https'),
                       _hpack_lit(':path', path), _hpack_lit(':authority', self.host)] +
                      [_hpack_lit(k, v) for k, v in headers])
        self.sock.sendall(_frame(0x1, 0x4, sid, hp))
        msg = b'\x00' + struct.pack('>I', len(body)) + body
        self.sock.sendall(_frame(0x0, 0x1, sid, msg))
        data = b''
        while True:
            ftype, flags, fsid, payload = self._read_frame()
            if ftype == 0x4 and fsid == 0 and not (flags & 0x1):
                self.sock.sendall(_frame(0x4, 0x1, 0, b''))
            elif ftype == 0x6:
                self.sock.sendall(_frame(0x6, 0x1, 0, payload))
            elif ftype == 0x0 and fsid == sid:
                data += payload
                if payload:
                    self.sock.sendall(_frame(0x8, 0, 0, struct.pack('>I', len(payload))))
                    self.sock.sendall(_frame(0x8, 0, sid, struct.pack('>I', len(payload))))
                if flags & 0x1:
                    break
            elif ftype == 0x1 and fsid == sid:
                if flags & 0x1:
                    break
            elif ftype == 0x7:
                raise IOError('GOAWAY')
        if not data:
            return None
        comp = data[0]
        ln = int.from_bytes(data[1:5], 'big')
        payload = data[5:5 + ln]
        if comp == 1:
            try:
                payload = gzip.decompress(payload)
            except Exception:
                return None
        return payload

    def close(self):
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass
        self.sock = None


# ---------------- API 客户端 ----------------
def _app_auth():
    if not _HAS_AES:
        return ''
    ts = int(time.time() * 1000)
    pt = ('pkg=%s&ver=%s&ts=%d' % (PKG, VER, ts)).encode()
    ct = AES.new(APP_KEY, AES.MODE_ECB).encrypt(_pkcs7_pad(pt, 16))
    return base64.b64encode(ct).decode()

def _fetch_domains():
    """拉 yezi.txt 取最新域名, 失败回默认."""
    host1, host2 = DEF_HOST1, DEF_HOST2
    try:
        req = urllib.request.Request(CONFIG_URL, headers={'User-Agent': 'okhttp/4.9.0'})
        with urllib.request.urlopen(req, timeout=8) as r:
            txt = r.read().decode('utf-8', 'replace')
        cfg = {}
        for line in txt.splitlines():
            if ':' in line:
                k, v = line.split(':', 1)
                cfg[k.strip()] = v.strip()
        for key, attr in (('domain', 'host1'), ('search_domain', 'host2')):
            u = cfg.get(key, '')
            if u:
                h = urlparse(u).hostname or u
                try:
                    h = h.encode('idna').decode()
                except Exception:
                    pass
                if attr == 'host1':
                    host1 = h
                else:
                    host2 = h
    except Exception:
        pass
    return host1, host2

def _line_rank(name, disp):
    """线路排序: 4K(0) > 蓝光(1) > 1080/超清(2) > 其他(3) > 解析/备用(4)."""
    t = ((name or '') + ' ' + (disp or '')).lower()
    if '解析' in t or '备用' in t or 'parse' in t:
        return 4
    if '4k' in t:
        return 0
    if '蓝光' in t:
        return 1
    if '1080' in t or '超清' in t or '高清' in t:
        return 2
    return 3

def _vod_card(it):
    """视频条目 -> TVBox 卡片. it 为已解析字段 dict."""
    try:
        vid = _v(it, 1, 0)
        name = _s(it, 2)
        pic = _s(it, 3)
        remarks = _s(it, 4)
        year = _s(it, 8) or _s(it, 6)
        if not vid or not name:
            return None
        return {'vod_id': str(vid), 'vod_name': name, 'vod_pic': pic,
                'vod_remarks': remarks, 'vod_year': year}
    except Exception:
        return None

def _collect_items(msg):
    """从任意响应里收集视频条目 (f1=int vod_id, f2=bytes title)."""
    out = []
    seen = set()
    def walk(o):
        if isinstance(o, dict):
            vid = _v(o, 1, 0)
            nm = _s(o, 2)
            if vid and nm:
                if vid not in seen:
                    seen.add(vid)
                    c = _vod_card(o)
                    if c:
                        out.append(c)
                return
            for v in o.values():
                if isinstance(v, list):
                    for x in v:
                        if isinstance(x, tuple) and len(x) == 2 and x[0] == 2:
                            try:
                                walk(_parse(x[1]))
                            except Exception:
                                pass
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(msg)
    return out

class _YeziApi(object):
    def __init__(self, account, password):
        self.account = account
        self.password = password
        self.device_id = '%064x' % random.getrandbits(256)
        self._dev_seed = os.urandom(32)
        self._dev_pub = _ed25519_pubkey(self._dev_seed)
        self._dev_pub_hex = self._dev_pub.hex()
        self._sess_priv = os.urandom(32)
        self._sess_pub = _x25519(self._sess_priv, b'\x09' + bytes(31))
        self._sess_pub_hex = self._sess_pub.hex()
        self._sign_key = None
        self._sess_exp = 0
        self.jwt = None
        self.jwt_exp = 0
        self.host1, self.host2 = _fetch_domains()
        self._ch = {}

    def _channel(self, host):
        ch = self._ch.get(host)
        if ch is None or ch.sock is None:
            try:
                ch = _H2Grpc(host)
                self._ch[host] = ch
            except Exception:
                return None
        return ch

    def _headers(self):
        h = [('content-type', 'application/grpc'), ('user-agent', UA),
             ('te', 'trailers'), ('x-app-auth', _app_auth()),
             ('x-pkg', PKG), ('x-ver', VER)]
        if self.jwt:
            h.append(('authorization', 'Bearer ' + self.jwt))
        return h

    def _call(self, host, path, body, retry_auth=True):
        ch = self._channel(host)
        if ch is None:
            return None
        try:
            r = ch.call(path, body, self._headers())
        except Exception:
            try:
                ch.close()
            except Exception:
                pass
            self._ch.pop(host, None)
            ch = self._channel(host)
            if ch is None:
                return None
            try:
                r = ch.call(path, body, self._headers())
            except Exception:
                return None
        if r is None and retry_auth and self.jwt:
            # 可能是 JWT 过期, 重新登录一次再试
            if self.login():
                try:
                    r = ch.call(path, body, self._headers())
                except Exception:
                    r = None
        return r

    def login(self):
        """独立登录: 不依赖 enroll/handshake, 直接拿 30 天 JWT."""
        try:
            dev = _sf(1, self.device_id) + _sf(2, 'android') + _sf(3, 'OnePlus') \
                + _sf(4, 'PKG110') + _sf(5, 'Android 15') + _sf(6, VER)
            body = _sf(1, self.account) + _sf(2, self.password) + _sf(4, dev)
            ch = self._channel(self.host1)
            if ch is None:
                return False
            try:
                r = ch.call('/api.v1.UserService/Login', body, self._headers())
            except Exception:
                try:
                    ch.close()
                except Exception:
                    pass
                self._ch.pop(self.host1, None)
                ch = self._channel(self.host1)
                if ch is None:
                    return False
                r = ch.call('/api.v1.UserService/Login', body, self._headers())
            if not r:
                return False
            f = _parse(r)
            if _s(f, 2) != '登录成功':
                return False
            for m in _msgs(f, 3):
                tok = _s(m, 1)
                if tok.startswith('eyJ'):
                    self.jwt = tok
                    try:
                        pl = json.loads(_b64url_decode(tok.split('.')[1]).decode())
                        self.jwt_exp = int(pl.get('exp', 0))
                    except Exception:
                        self.jwt_exp = int(time.time()) + 30 * 86400
                    return True
            return False
        except Exception:
            return False

    def ensure_login(self):
        if self.jwt and self.jwt_exp > time.time() + 60:
            return True
        return self.login()

    def ensure_session(self):
        """enroll -> handshake, 派生 sign_key. 会话 1800s, 过期重建."""
        if self._sign_key and self._sess_exp > time.time() + 60:
            return True
        try:
            # DeviceEnroll: proof=Ed25519( juzi-enroll-v1\n{dev}\n{devPubHex}\n{ts} ), nonce/proof 均 base64 串
            ts = int(time.time() * 1000)
            nonce = base64.b64encode(os.urandom(12)).decode()
            proof = _ed25519_sign(
                ('juzi-enroll-v1\n%s\n%s\n%d' % (self.device_id, self._dev_pub_hex, ts)).encode(),
                self._dev_seed, self._dev_pub)
            body = _sf(1, self.device_id) + _sf(2, self._dev_pub_hex) + _sf(3, 'android/android_id') \
                + _sf(4, VER) + _vf(5, ts) + _sf(6, nonce) + _sf(7, base64.b64encode(proof).decode())
            r = self._call(self.host1, '/api.v1.AppConfigService/DeviceEnroll', body, retry_auth=False)
            if not r or _s(_parse(r), 2) != 'success':
                return False
            # SessionHandshake: proof=Ed25519( juzi-session-v1\n{dev}\n{epoch}\n{sessPubHex}\n{nonce}\n{ts} )
            ts = int(time.time() * 1000)
            nonce = base64.b64encode(os.urandom(12)).decode()
            proof = _ed25519_sign(
                ('juzi-session-v1\n%s\n1\n%s\n%s\n%d' % (self.device_id, self._sess_pub_hex, nonce, ts)).encode(),
                self._dev_seed, self._dev_pub)
            body = _sf(1, self.device_id) + _vf(2, 1) + _sf(3, self._sess_pub_hex) \
                + _sf(4, nonce) + _vf(5, ts) + _sf(6, base64.b64encode(proof).decode())
            r = self._call(self.host1, '/api.v1.AppConfigService/SessionHandshake', body, retry_auth=False)
            if not r:
                return False
            f = _parse(r)
            srv_pub_hex = _s(f, 3)
            if not srv_pub_hex or len(srv_pub_hex) != 64:
                return False
            shared = _x25519(self._sess_priv, bytes.fromhex(srv_pub_hex))
            self._sign_key = _hkdf_sha256(shared, None, b'juzi-session-v1', 32)
            self._sess_exp = time.time() + 1800
            return True
        except Exception:
            self._sign_key = None
            return False

    # ---- 内容接口 ----
    def home_tabs(self):
        if not self.ensure_login():
            return None
        r = self._call(self.host1, '/api.v1.HomeService/GetHomeTabs', b'')
        return _parse(r) if r else None

    def video_list(self, page, type_id, limit=20):
        if not self.ensure_login():
            return [], 0
        body = _vf(1, page) + _vf(2, limit) + _vf(3, type_id)
        r = self._call(self.host1, '/api.v1.VideoService/GetVideoList', body)
        if not r:
            return [], 0
        f = _parse(r)
        total = 0
        items = []
        for m in _msgs(f, 3):
            total = _v(m, 2, total)
            items = _collect_items(m)
        if not items:
            items = _collect_items(f)
        return items, total

    def search(self, key, page=1, limit=20):
        if not self.ensure_login():
            return [], 0
        body = _sf(1, key) + _vf(2, page) + _vf(3, limit)
        r = self._call(self.host2, '/api.v1.SearchService/SearchVod', body)
        if not r:
            return [], 0
        f = _parse(r)
        total = 0
        items = _collect_items(f)
        for m in _msgs(f, 3):
            total = _v(m, 2, total)
        return items, total

    def video_detail(self, vod_id):
        if not self.ensure_login():
            return None
        r = self._call(self.host1, '/api.v1.VideoService/GetVideoDetail', _vf(1, int(vod_id)))
        if not r:
            return None
        f = _parse(r)
        for m in _msgs(f, 3):
            return m
        return f if f else None

    def parse_play_url(self, line, parse_id, vod_id, ep):
        """调 ParsePlayUrl, 成功回真链, 失败回 None. 需先建会话 (x-sign)."""
        try:
            if not self.ensure_login():
                return None
            if not self.ensure_session():
                return None
            body = _sf(1, line) + _sf(2, parse_id) + _vf(3, int(vod_id)) + _vf(4, int(ep))
            ts = int(time.time() * 1000)
            nonce = base64.b64encode(os.urandom(12)).decode()
            sign = self._x_sign(line, parse_id, vod_id, ep, ts, nonce)
            if not sign:
                return None
            h = self._headers() + [('x-device-id', self.device_id),
                                   ('x-device-epoch', '1'),
                                   ('x-sign-ts', str(ts)),
                                   ('x-sign-nonce', nonce),
                                   ('x-sign', sign)]
            ch = self._channel(self.host1)
            if ch is None:
                return None
            try:
                r = ch.call('/api.v1.ParseService/ParsePlayUrl', body, h)
            except Exception:
                self._sign_key = None
                if not self.ensure_session():
                    return None
                sign = self._x_sign(line, parse_id, vod_id, ep, ts, nonce)
                if not sign:
                    return None
                h = self._headers() + [('x-device-id', self.device_id),
                                       ('x-device-epoch', '1'),
                                       ('x-sign-ts', str(ts)),
                                       ('x-sign-nonce', nonce),
                                       ('x-sign', sign)]
                try:
                    r = ch.call('/api.v1.ParseService/ParsePlayUrl', body, h)
                except Exception:
                    return None
            if not r:
                return None
            f = _parse(r)
            for m in _msgs(f, 3):
                url = _s(m, 1)
                if url:
                    return url
            return None
        except Exception:
            return None

    def _x_sign(self, line, parse_id, vod_id, ep, ts, nonce):
        """规范串: {deviceId}\n{epoch}\n/api.v1.ParseService/ParsePlayUrl\n{ts}\n{nonce}\n{from}\n{rawUrl}\n{vodId}\n{episode}"""
        if not self._sign_key:
            return None
        msg = '%s\n1\n/api.v1.ParseService/ParsePlayUrl\n%d\n%s\n%s\n%s\n%s\n%s' % (
            self.device_id, ts, nonce, line, parse_id, vod_id, ep)
        return _hmac.new(self._sign_key, msg.encode(), hashlib.sha256).hexdigest()

# ---------------- Spider ----------------
class Spider(BaseSpider):
    def init(self, extend=''):
        self.account = DEF_ACCOUNT
        self.password = DEF_PASSWORD
        try:
            if extend:
                ex = json.loads(extend) if isinstance(extend, str) else extend
                if isinstance(ex, dict):
                    if ex.get('username'):
                        self.account = ex['username']
                    if ex.get('password'):
                        self.password = ex['password']
        except Exception:
            pass
        self.api = _YeziApi(self.account, self.password)
        self._tabs = None

    def getName(self):
        return '椰子'

    def _tabs_cached(self):
        if self._tabs is None:
            try:
                self._tabs = self.api.home_tabs()
            except Exception:
                self._tabs = None
        return self._tabs

    def homeContent(self, filter):
        result = {'class': [], 'filters': {}}
        try:
            tabs = self._tabs_cached()
            if not tabs:
                return result
            for t in _msgs(tabs, 3):
                if _s(t, 3) == 'category':
                    tid = _v(t, 7, 0)
                    nm = _s(t, 2)
                    if tid and nm:
                        result['class'].append({'type_id': str(tid), 'type_name': nm})
        except Exception:
            pass
        return result

    def homeVideoContent(self):
        result = {'list': []}
        try:
            tabs = self._tabs_cached()
            if not tabs:
                return result
            seen = set()
            for t in _msgs(tabs, 3):
                if _s(t, 3) != 'normal':
                    continue
                for mod in _msgs(t, 6):
                    for it in _msgs(mod, 4):
                        c = _vod_card(it)
                        if c and c['vod_id'] not in seen:
                            seen.add(c['vod_id'])
                            result['list'].append(c)
        except Exception:
            pass
        return result

    def categoryContent(self, tid, pg, filter, extend):
        result = {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}
        try:
            pg = int(pg) if str(pg).isdigit() else 1
            if pg < 1:
                pg = 1
            items, total = self.api.video_list(pg, int(tid), 20)
            result['list'] = items
            result['page'] = pg
            result['total'] = total
            result['pagecount'] = max(1, int(math.ceil(total / 20.0))) if total else (pg + 1 if len(items) >= 20 else pg)
        except Exception:
            pass
        return result

    def searchContent(self, key, quick, pg=1, category=''):
        result = {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}
        try:
            pg = int(pg) if str(pg).isdigit() else 1
            if pg < 1:
                pg = 1
            items, total = self.api.search(key, pg, 20)
            result['list'] = items
            result['page'] = pg
            result['total'] = total
            if total:
                result['pagecount'] = max(1, int(math.ceil(total / 20.0)))
            else:
                result['pagecount'] = pg + 1 if len(items) >= 20 else pg
        except Exception:
            pass
        return result

    def detailContent(self, ids):
        result = {'list': []}
        try:
            vod_id = ids[0] if isinstance(ids, (list, tuple)) else ids
            det = self.api.video_detail(vod_id)
            if not det:
                return result
            vod = {'vod_id': str(_v(det, 1, vod_id)),
                   'vod_name': _s(det, 2),
                   'vod_pic': _s(det, 3),
                   'vod_remarks': _s(det, 4),
                   'vod_year': _s(det, 8),
                   'vod_area': '',
                   'vod_director': _s(det, 12),
                   'vod_actor': _s(det, 13),
                   'vod_content': _s(det, 14),
                   'vod_class': _s(det, 11),
                   'type_name': _s(det, 18),
                   'vod_play_from': '',
                   'vod_play_url': ''}
            lines = []
            for ln in _msgs(det, 19):
                lname = _s(ln, 1)
                disp = _s(ln, 2)
                eps = []
                for ep in _msgs(ln, 3):
                    num = _v(ep, 1, 0)
                    title = _s(ep, 2) or ('第%d集' % num)
                    pid = _s(ep, 3)
                    if not pid:
                        continue
                    eid = '%s|%s|%d|%s' % (lname, vod['vod_id'], num, pid)
                    eps.append('%s$%s' % (title, eid))
                if lname and eps:
                    lines.append((_line_rank(lname, disp), lname, disp, eps))
            if not lines:
                # 回退: 解析 f16 经典播单串
                playstr = _s(det, 16)
                names = _s(det, 15)
                if playstr:
                    nlist = names.split('$$$') if names else []
                    segs = playstr.split('$$$')
                    for i, seg in enumerate(segs):
                        nm = nlist[i] if i < len(nlist) else ('线路%d' % (i + 1))
                        eps = []
                        for part in seg.split('#'):
                            if '$' in part:
                                t, u = part.split('$', 1)
                                if u:
                                    eps.append('%s$%s|%s|%s|%s' % (t, nm, vod['vod_id'], '', u))
                        if eps:
                            lines.append((_line_rank(nm, nm), nm, nm, eps))
            lines.sort(key=lambda x: x[0])
            if lines:
                vod['vod_play_from'] = '$$$'.join([x[2] or x[1] for x in lines])
                vod['vod_play_url'] = '$$$'.join(['#'.join(x[3]) for x in lines])
            result['list'] = [vod]
        except Exception:
            pass
        return result

    def playerContent(self, flag, id, vipFlags):
        result = {'parse': '0', 'url': '', 'header': {}}
        try:
            parts = str(id).split('|', 3)
            if len(parts) != 4:
                return result
            line, vod_id, ep, parse_id = parts
            url = self.api.parse_play_url(line, parse_id, vod_id, ep)
            if url:
                result['url'] = url
                result['header'] = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://yezi1.xn--vhq504a1oxpsijky.com/'}
        except Exception:
            pass
        return result

    def isVideoFormat(self, url):
        try:
            u = (url or '').lower()
            if '127.0.0.1' in u or 'localhost' in u or '/proxy' in u or 'do=py' in u:
                return True
            for ext in ('.m3u8', '.mp4', '.mkv', '.flv', '.ts', '.m4s'):
                if ext in u:
                    return True
        except Exception:
            pass
        return False

    def destroy(self):
        try:
            for ch in list(getattr(self, 'api', None)._ch.values()) if getattr(self, 'api', None) else []:
                try:
                    ch.close()
                except Exception:
                    pass
        except Exception:
            pass
