# -*- coding: utf-8 -*-
#by@多弗朗明哥
import base64
import gzip
import json
import os
import random
import ssl
import string
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass

try:
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    _HAS_CRYPTO = True
except Exception:
    _HAS_CRYPTO = False

# ==================== 可改配置 ====================
HOSTS = ('https://vip2.813555.xyz/iptv', 'https://vip.4666888.xyz/iptv')
AES_KEY = b'FYTV2024SECRET01'
AES_IV = b'FYTV2024IVVEC123'
UA = 'okhttp/3.12.0'
SIGN = '65d887827c432fc6cb7438d2daa75881c43883b9'
PROXY = ''
TIMEOUT = 15
CACHE_TTL = 600

RANDOM_DEVICE = False
# 读已保存的号，没有就生成新的，到期自动换。
# 自己的 fy_dev 属于账号凭据，放设备上，别写进这个文件。
FIXED_MAC = ''
# 激活码：9~11 位纯数字。留空则只读授权状态
ACT_CODE = ''
LOGO_ON = False
RESOLVE_302 = True
FLV_CACHE_TTL = 300
REFERER = ''
CHECK_ON_PLAY = True
CHECK_RETRIES = 1
CHECK_TIMEOUT = 5
AUTO_ROTATE = True
MAX_ROTATE = 2
STATUS_ON_LOAD = True

LOGO_MIRRORS = (
    'https://cdn.jsdmirror.com/gh/fanmingming/live@main/tv/',
    'https://jsd.onmicrosoft.cn/gh/fanmingming/live@main/tv/',
    'https://gcore.jsdelivr.net/gh/fanmingming/live@main/tv/',
)
LOGO_PROBE = 'CCTV1.png'
_LOGO_BASE = ''
_LOGO_DONE = False
_LOGO_PLACEHOLDER = base64.b64decode(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk'
    '+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')

_DEV_FILE = ''


def _dev_candidates():
    out = []
    base = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else '.'
    for d in ('/sdcard/Download', '/storage/emulated/0/Download', '/sdcard',
              base, '/tmp', '.'):
        try:
            if d and os.path.isdir(d):
                out.append(os.path.join(d, '.fytv_mac'))
        except Exception:
            continue
    return out


def _dev_path():
    global _DEV_FILE
    if _DEV_FILE:
        return _DEV_FILE
    for p in _dev_candidates():
        try:
            with open(p, 'r', encoding='utf-8') as f:
                if _valid_dev(f.read()):
                    _DEV_FILE = p
                    return p
        except Exception:
            continue
    cands = _dev_candidates()
    _DEV_FILE = cands[0] if cands else '.fytv_mac'
    return _DEV_FILE


def _rand_dev():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))


def _valid_dev(v):
    v = (v or '').strip().upper()
    if len(v) != 12:
        return ''
    for c in v:
        if c not in string.ascii_uppercase and c not in string.digits:
            return ''
    return v


def _log(msg):
    print(msg)
    try:
        base = os.path.dirname(_dev_path()) or '.'
        with open(os.path.join(base, '.fytv.log'), 'a', encoding='utf-8') as f:
            f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), msg))
    except Exception:
        pass


def _save_dev(v):
    v = _valid_dev(v)
    if not v:
        return False
    for p in _dev_candidates():
        try:
            with open(p, 'w', encoding='utf-8') as f:
                f.write(v)
            with open(p, 'r', encoding='utf-8') as f:
                if _valid_dev(f.read()) == v:
                    global _DEV_FILE
                    _DEV_FILE = p
                    return True
        except Exception:
            continue
    _log('[fy] 设备号写盘失败，本次用内存号，重启后会重新生成（有换号风险）')
    return False


def _load_dev():
    for p in _dev_candidates():
        try:
            with open(p, 'r', encoding='utf-8') as f:
                v = _valid_dev(f.read())
                if v:
                    return v
        except Exception:
            continue
    if FIXED_MAC:
        v = _valid_dev(FIXED_MAC)
        if v:
            _save_dev(v)
            return v
    if RANDOM_DEVICE:
        return _rand_dev()
    v = _rand_dev()
    _save_dev(v)
    return v


def _probe_logo():
    global _LOGO_BASE, _LOGO_DONE
    if _LOGO_DONE:
        return
    _LOGO_DONE = True
    if not LOGO_ON:
        return
    for base in LOGO_MIRRORS:
        try:
            req = urllib.request.Request(base + LOGO_PROBE, headers={'User-Agent': UA})
            data = urllib.request.urlopen(req, timeout=5).read()
            if data[:4] == b'\x89PNG':
                _LOGO_BASE = base
                return
        except Exception:
            continue


def _logo_url(name):
    if not _LOGO_BASE or not name:
        return ''
    simp = name.translate(str.maketrans('體育愛爾達頻道視劇', '体育爱尔达频道视剧'))
    for c in ([name] if simp == name else [name, simp]):
        try:
            u = _LOGO_BASE + urllib.parse.quote(c) + '.png'
            data = urllib.request.urlopen(
                urllib.request.Request(u, headers={'User-Agent': UA}), timeout=4).read()
            if data[:4] == b'\x89PNG':
                return u
        except Exception:
            continue
    return ''


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Spider(_BaseSpider):
    def __init__(self, extend=''):
        self._ctx = None
        self._host = HOSTS[0]
        self._mac = ''
        self._dev = ''
        self._cache = None
        self._cache_t = 0.0
        self._opener = None
        self._opener_nr = None
        self._ready = False
        self._extend = extend or ''
        self._code = None      
        self._msg = ''         
        self._user = {}
        self._config = {}
        self._activated = False
        self._flv = {}
        self._rotated = 0
        self._days_text = ''
        self._account = ''

    # ---------- 初始化 ----------
    def _setup(self):
        if self._ready:
            return
        self._ready = True
        try:
            self._ctx = ssl.create_default_context()
            self._ctx.check_hostname = False
            self._ctx.verify_mode = ssl.CERT_NONE
        except Exception:
            self._ctx = None
        mac = ''
        for kv in str(self._extend or '').split('&'):
            k, _, v = kv.partition('=')
            if k.strip().lower() in ('mac', 'device_id') and len(v.strip()) == 12:
                mac = v.strip().upper()
        if not mac and not FIXED_MAC and not RANDOM_DEVICE:
            mac = _load_dev()
        self._mac = mac or _load_dev()
        self._dev = self._mac
        self._opener = self._mk_opener()
        if ACT_CODE:
            self._activate(ACT_CODE)
        _probe_logo()

    def _mk_opener(self):
        handlers = []
        if PROXY:
            handlers.append(urllib.request.ProxyHandler({'http': PROXY, 'https': PROXY}))
        if self._ctx is not None:
            try:
                handlers.append(urllib.request.HTTPSHandler(context=self._ctx))
            except Exception:
                pass
        try:
            self._opener_nr = urllib.request.build_opener(*handlers, _NoRedirect())
        except Exception:
            self._opener_nr = None
        try:
            return urllib.request.build_opener(*handlers)
        except Exception:
            return urllib.request.build_opener()

    # ---------- 解密 ----------
    def _dec(self, raw):
        j = json.loads(raw)
        d = base64.b64decode(j.get('data') or '')
        if _HAS_CRYPTO:
            c = Cipher(algorithms.AES(AES_KEY), modes.CBC(AES_IV)).decryptor()
            pt = c.update(d) + c.finalize()
        else:
            pt = self._pure_aes_cbc(d)
        if pt and 0 < pt[-1] <= 16:
            pt = pt[:-pt[-1]]
        if pt[:2] == b'\x1f\x8b':
            pt = gzip.decompress(pt)
        return json.loads(pt)

    # ---------- 纯 Python AES-128-CBC ----------
    _SBOX = None
    _INV = None

    @classmethod
    def _tables(cls):
        if cls._SBOX is not None:
            return cls._SBOX, cls._INV
        p = q = 1
        sbox = [0] * 256
        while True:
            p = (p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)) & 0xFF
            q = (q ^ ((q << 1) & 0xFF)) & 0xFF
            q = (q ^ ((q << 2) & 0xFF)) & 0xFF
            q = (q ^ ((q << 4) & 0xFF)) & 0xFF
            if q & 0x80:
                q ^= 0x09
            x = (q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6))
                 ^ ((q << 3) | (q >> 5)) ^ ((q << 4) | (q >> 4))) & 0xFF
            sbox[p] = (x ^ 0x63) & 0xFF
            if p == 1:
                break
        sbox[0] = 0x63
        inv = [0] * 256
        for i, v in enumerate(sbox):
            inv[v] = i
        cls._SBOX = sbox
        cls._INV = inv
        return sbox, inv

    @staticmethod
    def _xt(a):
        a <<= 1
        if a & 0x100:
            a ^= 0x11B
        return a & 0xFF

    @classmethod
    def _gmul(cls, a, b):
        r = 0
        while b:
            if b & 1:
                r ^= a
            a = cls._xt(a)
            b >>= 1
        return r & 0xFF

    @classmethod
    def _expand_key(cls, key):
        sbox, _ = cls._tables()
        w = [list(key[0:4]), list(key[4:8]), list(key[8:12]), list(key[12:16])]
        rc = 1
        for i in range(4, 44):
            t = list(w[i - 1])
            if i % 4 == 0:
                t = t[1:] + t[:1]
                t = [sbox[b] for b in t]
                t[0] ^= rc
                rc = (cls._xt(rc) if rc & 0x80 else (rc << 1)) & 0xFF
            w.append([w[i - 4][j] ^ t[j] for j in range(4)])
        out = []
        for i in range(44):
            out.extend(w[i])
        return out

    @classmethod
    def _dec_block(cls, blk, rk):
        sbox, inv = cls._tables()
        s = [blk[i] ^ rk[160 + i] for i in range(16)]
        for rnd in range(9, -1, -1):
            s = [s[0], s[13], s[10], s[7],
                 s[4], s[1], s[14], s[11],
                 s[8], s[5], s[2], s[15],
                 s[12], s[9], s[6], s[3]]
            s = [inv[b] for b in s]
            s = [s[i] ^ rk[rnd * 16 + i] for i in range(16)]
            if rnd:
                out = []
                for c in range(4):
                    a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
                    out.extend([
                        cls._gmul(a0, 14) ^ cls._gmul(a1, 11) ^ cls._gmul(a2, 13) ^ cls._gmul(a3, 9),
                        cls._gmul(a0, 9) ^ cls._gmul(a1, 14) ^ cls._gmul(a2, 11) ^ cls._gmul(a3, 13),
                        cls._gmul(a0, 13) ^ cls._gmul(a1, 9) ^ cls._gmul(a2, 14) ^ cls._gmul(a3, 11),
                        cls._gmul(a0, 11) ^ cls._gmul(a1, 13) ^ cls._gmul(a2, 9) ^ cls._gmul(a3, 14),
                    ])
                s = out
        return s

    def _pure_aes_cbc(self, data):
        rk = self._expand_key(AES_KEY)
        prev = AES_IV
        out = bytearray()
        for i in range(0, len(data) - len(data) % 16, 16):
            blk = list(data[i:i + 16])
            dec = self._dec_block(blk, rk)
            out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
            prev = blk
        return bytes(out)

    # ---------- 请求 ----------
    def _get(self, act, extra=None):
        self._setup()
        p = {
            'mac': self._mac,
            'device_id': self._dev,
            'model': 'Android',
            'version': '1.3.33',
            'area': 'CN',
            'package': 'com.fytv.tv',
            'gz': '1',
            'act': act,
            'sign': SIGN,
        }
        if extra:
            p.update(extra)
        url = self._host + '/api/app.php?' + urllib.parse.urlencode(p)
        req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': '*/*'},
                                     method='GET')
        j = self._dec(self._opener.open(req, timeout=TIMEOUT).read())
        if isinstance(j, dict):
            self._code = j.get('code')
            self._msg = j.get('msg') or ''
            if j.get('user'):
                self._user = j.get('user') or {}
            if j.get('config'):
                self._config = j.get('config') or {}
        return j

    def _activate(self, code):
        code = str(code or '').strip()
        if not (9 <= len(code) <= 11 and code.isdigit()):
            _log('[fy] 激活码格式应为 9~11 位纯数字: %s' % code)
            return False
        for key in ('code', 'activation_code', 'card', 'key', 'auth_code', 'cdkey'):
            try:
                j = self._get('activate', {key: code})
            except Exception as e:
                _log('[fy] activate/%s 失败: %s' % (key, e))
                continue
            msg = str(j.get('msg') or '')
            if j.get('code') == 0:
                self._activated = True
                _log('[fy] 激活成功（参数名 %s）: %s' % (key, msg))
                return True
            _log('[fy] activate/%s -> %s %s' % (key, j.get('code'), msg))
            if '格式' not in msg:
                return False
        return False

    def _fetch_channels(self):
        last = None
        for host in HOSTS:
            self._host = host
            for attempt in (1, 2):
                try:
                    j = self._get('channels')
                    if j.get('code') == 0 and j.get('types'):
                        return j
                    last = j
                    if j.get('code') in (2, 3, 4):
                        return j
                except Exception as e:
                    last = e
                if attempt == 1:
                    try:
                        self._get('connectivity')
                    except Exception:
                        pass
                    time.sleep(0.3)
        return last

    def _load_status(self):
        keep_code, keep_msg = self._code, self._msg
        try:
            j = self._get('connectivity')
            if isinstance(j, dict) and j.get('code') == 0:
                u = j.get('user') or {}
                if u:
                    self._user = u
                    self._days_text = u.get('days_text') or ''
                    self._account = u.get('account') or ''
                    _log('[fy] %s / %s / %s' % (self._mac, self._days_text, self._account))
                if j.get('config'):
                    self._config = j['config']
        except Exception:
            pass
        finally:
            self._code, self._msg = keep_code, keep_msg

    def _rotate(self):
        self._rotated += 1
        old = self._mac
        self._mac = _rand_dev()
        self._dev = self._mac
        _save_dev(self._mac)
        self._cache = None
        self._cache_t = 0.0
        self._code = None
        self._msg = ''
        _log('[fy] 换机 %s -> %s（第 %d 次）' % (old, self._mac, self._rotated))

    def _channels(self):
        self._setup()
        now = time.time()
        if self._cache and now - self._cache_t < CACHE_TTL:
            return self._cache
        last = None
        for _ in range(3):
            last = self._fetch_channels()
            if isinstance(last, dict) and last.get('code') == 0 and last.get('types'):
                self._cache = last
                self._cache_t = time.time()
                if STATUS_ON_LOAD:
                    self._load_status()
                return last
            code = last.get('code') if isinstance(last, dict) else None
            if code == 2:
                try:
                    self._get('connectivity')
                except Exception:
                    pass
                time.sleep(0.4)
                continue
            if code == 3 and AUTO_ROTATE and self._rotated < MAX_ROTATE:
                self._rotate()
                continue
            break
        _log('[fy] 取频道失败: %s' % last)
        if isinstance(last, dict):
            return last
        return {'types': [], 'code': -1, 'msg': str(last)}

    # ---------- 展示 ----------
    def _all_channels(self):
        j = self._channels()
        out = []
        for t in (j.get('types') or []):
            chs = t.get('channels') or []
            if chs:
                out.append((str(t.get('id') or '0'), t.get('name') or '风云', chs))
        return out

    def _err_tip(self):
        if self._code in (2, 3, 4) or self._code == -1:
            return self._msg or '账号已到期，请及时联系代理商续费！'
        return ''

    def _card(self, ch):
        title = ch.get('title') or ''
        url = ch.get('url') or ''
        lines = ch.get('lines') or []
        if not url and lines:
            url = lines[0].get('url') or ''
        return {
            'vod_id': (title + '@@' + url) if url else title,
            'vod_name': title,
            'vod_pic': _logo_url(title),
            'vod_remarks': ((self._days_text or '风云秒播') if url else '无地址'),
            'style': {'type': 'rect', 'ratio': 1.78},
        }

    def _cards(self, tid):
        groups = self._all_channels()
        if not groups:
            tip = self._err_tip()
            if tip:
                return [{'vod_id': '##tip##', 'vod_name': '⚠️ ' + tip,
                         'vod_pic': '', 'vod_remarks': '授权异常',
                         'style': {'type': 'rect', 'ratio': 1.78}}]
            return []
        if tid and tid != 'all':
            for gid, gname, chs in groups:
                if gid == tid:
                    return [self._card(c) for c in chs]
        out = []
        for gid, gname, chs in groups:
            out.extend(self._card(c) for c in chs)
        return out

    def init(self, extend=''):
        if extend:
            self._extend = extend
            self._ready = False
        return None

    def getName(self):
        return '风云秒播'

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def getDependence(self):
        return []

    def homeContent(self, filter):
        self._setup()
        classes = [{'type_id': 'all', 'type_name': '全部频道'}]
        for gid, gname, chs in self._all_channels():
            classes.append({'type_id': gid, 'type_name': gname})
        if len(classes) == 1:
            classes.append({'type_id': 'all', 'type_name': '⚠️ ' + (self._err_tip() or '无数据')})
        return {'class': classes, 'filters': {}, 'list': self._cards('all')}

    def homeVideoContent(self):
        self._setup()
        return {'list': self._cards('all')}

    def categoryContent(self, tid, pg, filter, extend):
        self._setup()
        cards = self._cards(tid or 'all')
        return {'page': 1, 'pagecount': 1,
                'limit': len(cards), 'total': len(cards), 'list': cards}

    def detailContent(self, ids):
        self._setup()
        raw = ids[0] if isinstance(ids, (list, tuple)) else ids
        raw = str(raw or '').strip()
        if '@@' in raw:
            name, url = raw.split('@@', 1)
        else:
            url = raw
            name = ''
            for gid, gname, chs in self._all_channels():
                for c in chs:
                    if (c.get('url') or '') == url:
                        name = c.get('title') or ''
                        break
                if name:
                    break
        row = {
            'vod_id': url,
            'vod_name': name or '风云频道',
            'vod_pic': '',
            'vod_content': '风云秒播 · 授权设备可见',
            'vod_remarks': '直播中',
            'vod_play_from': '风云直播',
            'vod_play_url': ('正片$' + url) if url else '',
        }
        return {'list': [row]}

    def searchContent(self, key, quick, pg='1'):
        self._setup()
        kw = str(key or '').lower()
        out = []
        for gid, gname, chs in self._all_channels():
            for c in chs:
                if kw and kw in (c.get('title') or '').lower():
                    out.append(self._card(c))
        return {'list': out, 'page': 1}

    def _verify(self, u):
        last = ''
        for i in range(CHECK_RETRIES + 1):
            try:
                r = self._opener.open(urllib.request.Request(u, headers={
                    'User-Agent': UA}), timeout=CHECK_TIMEOUT)
                d = r.read(1024)
                ct = (r.headers.get('Content-Type') or '').lower()
                try:
                    r.close()
                except Exception:
                    pass
                if d[:3] == b'FLV' or d[:1] == b'G' or 'video' in ct:
                    return True, 'ok' if i == 0 else 'ok-retry%d' % i
                if d:
                    return True, 'data'
                return False, 'empty'
            except urllib.error.HTTPError as e:
                last = 'HTTP%d' % e.code
                try:
                    e.close()
                except Exception:
                    pass
                if e.code in (400, 401, 403):
                    return False, last
            except Exception as e:
                last = type(e).__name__
                return False, last
            time.sleep(0.3)
        return False, last

    def _resolve(self, u):
        if not RESOLVE_302 or not u:
            return u
        now = time.time()
        hit = self._flv.get(u)
        if hit and now - hit[1] < FLV_CACHE_TTL:
            return hit[0]
        try:
            req = urllib.request.Request(u, headers={
                'User-Agent': UA,
            })
            _op = self._opener_nr or self._opener
            r = _op.open(req, timeout=TIMEOUT)
            final = r.geturl() or u
            ctype = r.headers.get('Content-Type') or ''
            try:
                r.close()
            except Exception:
                pass
        except urllib.error.HTTPError as e:
            loc = e.headers.get('Location') or ''
            final = loc or u
            ctype = e.headers.get('Content-Type') or ''
            try:
                e.close()
            except Exception:
                pass
        except Exception as e:
            _log('[fy] 解析302失败: %s %s' % (type(e).__name__, e))
            return u
        if final and final != u:
            self._flv[u] = (final, time.time())
            _log('[fy] %s -> %s' % (u.split('?')[-1], final.split('/')[-1]))
        if CHECK_ON_PLAY and final:
            ok, why = self._verify(final)
            if ok:
                if why != 'ok':
                    _log('[fy] 流预检 %s（%s）' % (final.split('/')[-1], why))
            else:
                _log('[fy] 流不可用 %s（%s），交给播放器再试' % (final.split('/')[-1], why))
        return final or u

    def playerContent(self, flag, id, vipFlags):
        self._setup()
        u = str(id or '').strip()
        if u.startswith('正片$'):
            u = u.split('$', 1)[1]
        if '@@' in u:
            u = u.split('@@', 1)[1]
        if not u:
            return {'parse': 0, 'playUrl': '', 'url': '',
                    'header': {'User-Agent': UA}}
        raw = u
        u = self._resolve(raw)
        if '.m3u8' in u:
            fmt = 'application/vnd.apple.mpegurl'
        elif '.flv' in u:
            fmt = 'video/x-flv'
        else:
            fmt = ''
        return {
            'parse': 0,
            'playUrl': '',
            'jx': 0,
            'url': u,
            'format': fmt,
            'flag': 'flv' if fmt.startswith('video/') else '',
            'header': {
                'User-Agent': UA,
            },
        }

    def liveContent(self, url):
        self._setup()
        urls = []
        for gid, gname, chs in self._all_channels():
            chans = []
            for c in chs:
                lu = [l.get('url') for l in (c.get('lines') or []) if l.get('url')]
                if not lu and c.get('url'):
                    lu = [c['url']]
                if lu:
                    chans.append({'name': c.get('title') or '', 'urls': lu})
            if chans:
                urls.append({'group': gname, 'channels': chans})
        j = self._channels()
        epg = j.get('epg_url') or (self._config or {}).get('epg_url') or ''
        return {'urls': urls, 'epg': epg}

    def localProxy(self, param):
        self._setup()
        t = (param or {}).get('type') or ''
        if t == 'logo':
            return [200, 'image/png', _LOGO_PLACEHOLDER,
                    {'Cache-Control': 'public, max-age=86400'}]
        return None

    def destroy(self):
        self._cache = None
        self._cache_t = 0.0
