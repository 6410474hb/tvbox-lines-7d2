# -*- coding: utf-8 -*-
# Baoyu (com.zdvqvj.app 5.0.13 Mod, marker [v2-1222]) TVBox Python spider.
# Live API: tourist login + signQuery + AES-CBC encrypted data param/body.
# Playable FLV rooms come from the bantang2 live/rooms route (HLS->FLV
# rewrite as in the app); other rooms are Agora-type and return no stream
# unless the detail/proxy response carries an http play_url.
# extend (optional JSON): {"device_id":"...","token":"...","play_ticket":"...",
#   "probe":1}  probe=0 disables dead-stream probing in lists (faster,
#   but dead rooms may then 403 in the player).
import base64
import hashlib
import json
import re
import secrets
import sys
import threading
import time
import urllib.parse
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    import requests
except Exception:
    requests = None
sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def getProxyUrl(self, *a, **k):
            return ''

LIVE_BASES = ['https://103.44.236.131:8001', 'https://kk.zzijzn.com:8001']
CONTROL_BASES = ['https://cbg.saaaafcsdafvsdgredhdfbxcvxzcvsds.xyz',
                 'https://cbg.saxcvcvnmliotergsdfsdv.xyz']
PROXY_BASES = ['https://saaaafcsdafvsdgredhdfbxcvxzcvsds.xyz',
               'https://saxcvcvnmliotergsdfsdv.xyz']
UA = 'Dart/3.5 (dart:io)'
APP_VERSION = '5.0.13'
APP_BUILD = '2203'
_LIVE_KEY = b'433204914B1B8C53EAA43267A3AEE87D'
_LIVE_IV = _LIVE_KEY[:16]
_BANTANG_KEY = b'Dn7kQp2mXw9sL4aR'
_BANTANG_IV = b'u8hE3nBqK1zT6cYf'
_CONTROL_KEY = b'iziEIeBAJ6RmzkTe'
_CONTROL_IV = b'6a014zTmOdc5katI'


# ---- minimal AES (128/192/256) CBC, PKCS7 ----
def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1b if a & 0x80 else 0)) & 0xff
        b >>= 1
    return r


def _sboxes():
    sbox = [0] * 256
    inv = [0] * 256
    for i in range(256):
        x = 0
        if i:
            x = 1
            base, exp = i, 254
            while exp:
                if exp & 1:
                    x = _gf_mul(x, base)
                base = _gf_mul(base, base)
                exp >>= 1
        y = x
        for rot in (1, 2, 3, 4):
            y ^= ((x << rot) | (x >> (8 - rot))) & 0xff
        s = (y ^ 0x63) & 0xff
        sbox[i] = s
        inv[s] = i
    return sbox, inv


_SBOX, _INV_SBOX = _sboxes()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54, 108, 216, 171, 77]


def _te_tables():
    te, td = [], []
    for box, muls in ((_SBOX, (2, 1, 1, 3)), (_INV_SBOX, (14, 9, 13, 11))):
        tabs = [[0] * 256 for _ in range(4)]
        for x in range(256):
            v = box[x]
            w = 0
            for m in muls:
                w = (w << 8) | _gf_mul(v, m)
            for i in range(4):
                tabs[i][x] = ((w >> (8 * i)) | (w << (32 - 8 * i))) & 0xffffffff \
                    if i else w
        (te if box is _SBOX else td).extend(tabs)
    return te, td


_TE, _TD = _te_tables()
try:
    from Crypto.Cipher import AES as _CryptoAES
except Exception:
    _CryptoAES = None
_KEY_CACHE = {}


def _round_keys(key, decrypt=False):
    hit = _KEY_CACHE.get((key, decrypt))
    if hit:
        return hit
    nk = len(key) // 4
    nr = nk + 6
    w = [int.from_bytes(key[i * 4:(i + 1) * 4], 'big') for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((_SBOX[(t >> 16) & 0xff] << 24) |
                 (_SBOX[(t >> 8) & 0xff] << 16) |
                 (_SBOX[t & 0xff] << 8) | _SBOX[(t >> 24) & 0xff])
            t ^= _RCON[i // nk - 1] << 24
        elif nk > 6 and i % nk == 4:
            t = ((_SBOX[(t >> 24) & 0xff] << 24) |
                 (_SBOX[(t >> 16) & 0xff] << 16) |
                 (_SBOX[(t >> 8) & 0xff] << 8) | _SBOX[t & 0xff])
        w.append(w[i - nk] ^ t)
    if decrypt:
        # Equivalent inverse cipher: middle round keys go through
        # InvMixColumns so the Td tables can be used directly.
        dw = list(w)
        for rnd in range(1, nr):
            for c in range(4):
                a = [(w[rnd * 4 + c] >> sh) & 0xff for sh in (24, 16, 8, 0)]
                dw[rnd * 4 + c] = (
                    ((_gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^
                      _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9)) << 24) |
                    ((_gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^
                      _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13)) << 16) |
                    ((_gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^
                      _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11)) << 8) |
                    (_gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^
                     _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14)))
        w = dw
    _KEY_CACHE[(key, decrypt)] = (w, nr)
    return w, nr


def _aes_cbc(key, iv, data, decrypt=False):
    if _CryptoAES is not None:
        return _CryptoAES.new(key, _CryptoAES.MODE_CBC, iv).decrypt(data) \
            if decrypt else \
            _CryptoAES.new(key, _CryptoAES.MODE_CBC, iv).encrypt(data)
    # T-table AES: the byte-at-a-time version needed ~12s to decrypt the
    # ~400KB bantang room list on device-class CPUs; tables cut that to
    # well under a second with no third-party dependency.
    w, nr = _round_keys(key, decrypt)
    t0, t1, t2, t3 = _TD if decrypt else _TE
    out = bytearray()
    prev = [int.from_bytes(iv[i * 4:(i + 1) * 4], 'big') for i in range(4)]
    for off in range(0, len(data), 16):
        blk = data[off:off + 16]
        x = [int.from_bytes(blk[i * 4:(i + 1) * 4], 'big') for i in range(4)]
        if not decrypt:
            x = [x[i] ^ prev[i] for i in range(4)]
        s = [x[i] ^ w[(nr if decrypt else 0) * 4 + i] for i in range(4)]
        for rnd in range(1, nr):
            rk = (nr - rnd if decrypt else rnd) * 4
            if decrypt:
                s = [t0[(s[i] >> 24) & 0xff] ^ t1[(s[(i - 1) % 4] >> 16) & 0xff] ^
                     t2[(s[(i - 2) % 4] >> 8) & 0xff] ^ t3[s[(i - 3) % 4] & 0xff] ^
                     w[rk + i] for i in range(4)]
            else:
                s = [t0[(s[i] >> 24) & 0xff] ^ t1[(s[(i + 1) % 4] >> 16) & 0xff] ^
                     t2[(s[(i + 2) % 4] >> 8) & 0xff] ^ t3[s[(i + 3) % 4] & 0xff] ^
                     w[rk + i] for i in range(4)]
        box = _INV_SBOX if decrypt else _SBOX
        last = []
        for i in range(4):
            if decrypt:
                b = [box[(s[i] >> 24) & 0xff], box[(s[(i - 1) % 4] >> 16) & 0xff],
                     box[(s[(i - 2) % 4] >> 8) & 0xff], box[s[(i - 3) % 4] & 0xff]]
            else:
                b = [box[(s[i] >> 24) & 0xff], box[(s[(i + 1) % 4] >> 16) & 0xff],
                     box[(s[(i + 2) % 4] >> 8) & 0xff], box[s[(i + 3) % 4] & 0xff]]
            last.append(int.from_bytes(bytes(b), 'big') ^
                        w[(0 if decrypt else nr) * 4 + i])
        if decrypt:
            last = [last[i] ^ prev[i] for i in range(4)]
            prev = x
        else:
            prev = last
        for word in last:
            out += word.to_bytes(4, 'big')
    return bytes(out)


def _aes_cbc_encrypt(key, iv, plain):
    pad = 16 - len(plain) % 16
    return _aes_cbc(key, iv, plain + bytes([pad]) * pad)


def _aes_cbc_decrypt(key, iv, raw):
    out = _aes_cbc(key, iv, raw, decrypt=True)
    if out and 1 <= out[-1] <= 16:
        out = out[:-out[-1]]
    return out


def _b64url_decode(text):
    text = text.replace('-', '+').replace('_', '/')
    text += '=' * (-len(text) % 4)
    return base64.b64decode(text)


class Spider(BaseSpider):
    def __init__(self):
        self.cfg = {}
        self.device_id = secrets.token_hex(16)
        self.token = ''
        self.play_ticket = ''
        self.session = requests.Session() if requests else None
        if self.session is not None:
            try:
                adapter = requests.adapters.HTTPAdapter(
                    pool_connections=8, pool_maxsize=32, max_retries=0)
                self.session.mount('http://', adapter)
                self.session.mount('https://', adapter)
            except Exception:
                pass
        self._bantang_cache = None
        self._bantang_at = 0
        self._bantang_lock = threading.Lock()
        self._probe_cache = {}
        self._probe_lock = threading.Lock()
        self._probe_enabled = True
        self._live_base = ''
        self._cats_cache = None
        self._cats_at = 0

    def init(self, extend=''):
        try:
            if isinstance(extend, dict):
                self.cfg = extend
            elif extend:
                self.cfg = json.loads(extend)
        except Exception:
            self.cfg = {}
        self.device_id = self.cfg.get('device_id') or self._local_get('by_dev') or self.device_id
        self.token = self.cfg.get('token') or self._local_get('by_tok') or ''
        self.play_ticket = self.cfg.get('play_ticket') or ''
        self._live_base = self._local_get('by_base') or ''
        if 'probe' in self.cfg:
            self._probe_enabled = str(self.cfg.get('probe')) not in ('0', 'false', 'False')
        try:
            cats = json.loads(self._local_get('by_cats') or 'null')
            if isinstance(cats, list) and len(cats) > 2:
                self._cats_cache = cats
                self._cats_at = time.time() - 300
        except Exception:
            pass
        self._prefetch_bantang()
        return None

    # FongMi shells expose a persistent key/value store as self.local;
    # reusing device/token/working base across cold starts skips the
    # tourist login and dead-base retries on every entry.
    def _local_get(self, key):
        try:
            v = self.local.get(key, None)
            return v if isinstance(v, str) else ''
        except Exception:
            return ''

    def _local_set(self, key, val):
        try:
            self.local.set(key, str(val))
        except Exception:
            pass

    def _prefetch_bantang(self):
        # homeContent is followed by homeVideoContent; fetch the room
        # list in the background so the second call hits the cache.
        if self._bantang_cache is not None and time.time() - self._bantang_at < 300:
            return
        try:
            threading.Thread(target=self._bantang_rooms, daemon=True).start()
        except Exception:
            pass

    def getName(self):
        return 'baoyu'

    # ---- live API ----
    def _headers(self, extra=None):
        h = {'User-Agent': 'Dart/3.3 (dart:io)',
             'device-id': self.device_id, 'device_id': self.device_id}
        if self.token:
            h['token'] = 'bearer ' + self.token
            h['Authorization'] = 'bearer ' + self.token
        if extra:
            h.update(extra)
        return h

    def _tourist_login(self, rotate=False):
        if rotate:
            self.device_id = secrets.token_hex(16)
            self.token = ''
        for base in self._live_bases():
            try:
                r = self.session.post(
                    base + '/api/tourist_login',
                    data={'source': 'android', 'pid': '0',
                          'device': self.device_id},
                    headers=self._headers(
                        {'Content-Type': 'application/x-www-form-urlencoded'}),
                    timeout=(3, 6), verify=False)
                data = (r.json() or {}).get('data') or {}
                if data.get('access_token'):
                    self.token = data['access_token']
                    self._live_base = base
                    self._local_set('by_dev', self.device_id)
                    self._local_set('by_tok', self.token)
                    self._local_set('by_base', base)
                    return True
            except Exception:
                continue
        return False

    def _ensure_token(self):
        return bool(self.token) or self._tourist_login()

    @staticmethod
    def _sign_query():
        ts = str(int(time.time()))
        return {
            'version': '1.2.11',
            'auth': hashlib.md5((ts + 'kk_baoyu').encode()).hexdigest(),
            'once': hashlib.md5(
                (ts + 'once' + str(uuid.uuid4())).encode()).hexdigest(),
            'auth_timestamp_s': ts,
            'os': 'android',
        }

    @staticmethod
    def _request_encode(params):
        plain = json.dumps(params, separators=(',', ':')).encode()
        return base64.b64encode(
            _aes_cbc_encrypt(_LIVE_KEY, _LIVE_IV, plain)).decode()

    @staticmethod
    def _response_decode(text):
        raw = base64.b64decode(text.strip())
        return json.loads(_aes_cbc_decrypt(_LIVE_KEY, _LIVE_IV, raw))

    def _live_bases(self):
        bases = list(LIVE_BASES)
        if self._live_base in bases:
            bases.remove(self._live_base)
            bases.insert(0, self._live_base)
        return bases

    def _live(self, path, params, method='GET'):
        self._ensure_token()
        last = {}
        for base in self._live_bases():
            try:
                if method == 'POST':
                    q = self._sign_query()
                    body = json.dumps({'data': self._request_encode(params)})
                    r = self.session.post(
                        base + path, params=q, data=body,
                        headers=self._headers({
                            'User-Agent': UA, 'Content-Type': 'application/json'}),
                        timeout=(3, 8), verify=False)
                else:
                    q = self._sign_query()
                    q['data'] = self._request_encode(params)
                    r = self.session.get(
                        base + path, params=q,
                        headers=self._headers({
                            'User-Agent': UA}),
                        timeout=(3, 8), verify=False)
                last = self._response_decode(r.text)
                if isinstance(last, dict) and last.get('code') in (200, 1003):
                    if base != self._live_base:
                        self._live_base = base
                        self._local_set('by_base', base)
                    return last
            except Exception as e:
                last = {'code': -1, 'msg': str(e)}
        return last

    @staticmethod
    def _list_of(resp):
        data = (resp or {}).get('data') or {}
        if isinstance(data, dict):
            lst = data.get('list') or data.get('rooms') or []
            return lst if isinstance(lst, list) else []
        return data if isinstance(data, list) else []

    # ---- bantang2 rooms (http FLV) ----
    def _bantang_rooms(self, force=False):
        if (not force and self._bantang_cache is not None
                and time.time() - self._bantang_at < 300):
            return self._bantang_cache
        with self._bantang_lock:
            if (not force and self._bantang_cache is not None
                    and time.time() - self._bantang_at < 300):
                return self._bantang_cache
            return self._fetch_bantang_rooms()

    def _fetch_bantang_rooms(self):
        rooms = []
        for base in CONTROL_BASES:
            try:
                r = self.session.get(
                    base + '/api.php',
                    params={'r': 'live/rooms', 'limit': '2000',
                            'platform_id': '273'},
                    headers={'X-App-Version': APP_VERSION,
                             'X-App-Build': APP_BUILD, 'X-App-Id': 'dongni'},
                    timeout=(3, 10), verify=False)
                j = r.json()
                if isinstance(j, dict) and j.get('enc') and j.get('payload'):
                    raw = _b64url_decode(j['payload'])
                    j = json.loads(
                        _aes_cbc_decrypt(_BANTANG_KEY, _BANTANG_IV, raw))
                rooms = self._list_of(j)
                if rooms:
                    break
            except Exception:
                continue
        self._bantang_cache = rooms
        self._bantang_at = time.time()
        return rooms

    @staticmethod
    def _http_play(room):
        for key in ('flv_url', 'stream_url', 'url', 'cdn_hls_url'):
            url = str(room.get(key) or '')
            if url.startswith('http'):
                m = re.match(
                    r'^https?://([^/?#]+)/hls/(\d+)\.m3u8(\?[^#]*)?$', url)
                if m:
                    host, sid, query = m.groups()
                    query = (query or '').lstrip('?')
                    url = 'http://%s/live/flv?app=live&stream=%s' % (host, sid)
                    if query:
                        url += '&' + query
                return url
        return ''

    def _probe_stream(self, url):
        """True if the FLV stream answers 200 with FLV magic right now.

        Some listed rooms carry a dead stream token: the CDN answers 403
        for that stream on any edge host and with any UA, while other
        rooms on the same host answer 200. Probing keeps those rooms
        out of the list instead of letting the player hit the 403.
        """
        if not url:
            return False
        # Cache by stream id: host/token change on every list fetch,
        # so keying by full URL made the probe cache useless.
        m = re.search(r'[?&]stream=(\d+)', url)
        cache_key = m.group(1) if m else url
        now = time.time()
        with self._probe_lock:
            hit = self._probe_cache.get(cache_key)
        if hit and now - hit[0] < 300:
            return hit[1]
        ok = False
        try:
            r = self.session.get(url, headers={'User-Agent': UA},
                                 timeout=(3, 4), verify=False, stream=True)
            if r.status_code == 200:
                head = next(r.iter_content(64), b'')
                ok = head[:3] == b'FLV'
            r.close()
        except Exception:
            ok = False
        with self._probe_lock:
            self._probe_cache[cache_key] = (now, ok)
        return ok

    def _filter_playable(self, rooms):
        if not rooms or not self._probe_enabled:
            return rooms
        urls = [self._http_play(it) for it in rooms]
        oks = [None] * len(rooms)
        try:
            pool = ThreadPoolExecutor(max_workers=16)
            futs = {pool.submit(self._probe_stream, u): i
                    for i, u in enumerate(urls)}
            try:
                for fut in as_completed(futs, timeout=2.5):
                    oks[futs[fut]] = bool(fut.result())
            except Exception:
                pass  # deadline: unfinished probes stay unknown
            # Do not wait for stragglers: they finish in the background
            # and populate the probe cache for the next call.
            pool.shutdown(wait=False)
        except Exception:
            return rooms
        if not any(oks) and all(o is not None for o in oks):
            # Every probe finished and failed: that points at the local
            # network, not at every room; keep the original list.
            return rooms
        # Drop only rooms proven dead; unknown (slow) rooms stay, so a
        # slow CDN cannot hold the whole list hostage.
        return [it for it, ok in zip(rooms, oks) if ok is not False]

    # ---- control play ticket / proxy fallback ----
    def _ensure_play_ticket(self):
        if self.play_ticket:
            return self.play_ticket
        for base in CONTROL_BASES:
            try:
                r = self.session.get(
                    base + '/api.php', params={'r': 'app_version'},
                    headers={'X-App-Version': APP_VERSION,
                             'X-App-Build': APP_BUILD, 'X-App-Id': 'zdvqvj'},
                    timeout=(3, 8), verify=False)
                j = r.json()
                if isinstance(j, dict) and j.get('enc') and j.get('payload'):
                    raw = _b64url_decode(j['payload'])
                    j = json.loads(
                        _aes_cbc_decrypt(_CONTROL_KEY, _CONTROL_IV, raw))
                data = (j or {}).get('data') or {}
                if data.get('play_ticket'):
                    self.play_ticket = data['play_ticket']
                    break
            except Exception:
                continue
        return self.play_ticket

    def _proxy_play(self, plat_id, room_id):
        self._ensure_play_ticket()
        headers = {'X-App-Id': 'zdvqvj', 'X-App-Version': APP_VERSION,
                   'X-App-Build': APP_BUILD}
        if self.play_ticket:
            headers['X-Play-Ticket'] = self.play_ticket
        for base in PROXY_BASES:
            try:
                r = self.session.get(
                    base + '/routes/baoyu_live_proxy.php',
                    params={'action': 'play', 'room_id': room_id,
                            'plat_id': plat_id, 'force': '1'},
                    headers=headers, timeout=(3, 8), verify=False)
                data = (r.json() or {}).get('data') or {}
                url = str(data.get('play_url') or '')
                if url.startswith('http') and 'not-use.com' not in url:
                    return url
            except Exception:
                continue
        return ''

    # ---- TVBox interface ----
    @staticmethod
    def _vod_live(it):
        room_id = str(it.get('id') or it.get('room_id') or '')
        plat_id = str(it.get('plat_id') or '')
        return {
            'vod_id': 'live|%s|%s' % (plat_id, room_id),
            'vod_name': str(it.get('title') or it.get('name') or room_id),
            'vod_pic': str(it.get('cover') or ''),
            'vod_remarks': str(it.get('plat_name') or ''),
        }

    @staticmethod
    def _vod_bantang(it):
        room_id = str(it.get('list_id') or it.get('id') or '')
        return {
            'vod_id': 'bantang|%s' % room_id,
            'vod_name': str(it.get('name') or it.get('title') or room_id),
            'vod_pic': str(it.get('cover') or it.get('img') or
                           it.get('image') or ''),
            'vod_remarks': 'FLV',
        }

    def _fetch_cats(self):
        cats = [{'type_id': 'bantang', 'type_name': '半糖二'},
                {'type_id': 'hot', 'type_name': '热门直播'}]
        resp = self._live('/api/live/plat/list',
                          {'page': 1, 'page_size': 50}, 'POST')
        for it in self._list_of(resp):
            pid = str(it.get('id') or it.get('plat_id') or '')
            if pid:
                cats.append({'type_id': 'plat|' + pid,
                             'type_name': str(it.get('name') or
                                              it.get('plat_name') or pid)})
        if len(cats) > 2:
            self._cats_cache = cats
            self._cats_at = time.time()
            self._local_set('by_cats', json.dumps(cats, ensure_ascii=False))
        return cats

    def homeContent(self, filter):
        self._prefetch_bantang()
        if self._cats_cache:
            if time.time() - self._cats_at >= 600:
                try:
                    threading.Thread(target=self._fetch_cats,
                                     daemon=True).start()
                except Exception:
                    pass
            return {'class': self._cats_cache, 'filters': {}}
        return {'class': self._fetch_cats(), 'filters': {}}

    def homeVideoContent(self):
        rooms = self._filter_playable(self._bantang_rooms()[:40])
        return {'list': [self._vod_bantang(it) for it in rooms]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if tid == 'bantang':
            rooms = self._bantang_rooms()
            page_size = 40
            chunk = self._filter_playable(
                rooms[(pg - 1) * page_size:pg * page_size])
            return {'list': [self._vod_bantang(it) for it in chunk],
                    'page': pg,
                    'pagecount': max(1, (len(rooms) + page_size - 1) // page_size),
                    'limit': page_size, 'total': len(rooms)}
        if tid == 'hot':
            resp = self._live('/api/live/room/list/hot',
                              {'page': pg, 'page_size': 20}, 'POST')
        else:
            pid = str(tid).split('|')[-1]
            resp = self._live('/api/live/room/list',
                              {'id': int(pid) if pid.isdigit() else pid,
                               'room_type': 0, 'page': pg, 'page_size': 40})
        lst = [self._vod_live(it) for it in self._list_of(resp)]
        return {'list': lst, 'page': pg,
                'pagecount': pg + (1 if lst else 0),
                'limit': len(lst), 'total': len(lst)}

    def _find_bantang(self, room_id, force=False):
        for it in self._bantang_rooms(force=force):
            if str(it.get('list_id') or it.get('id') or '') == str(room_id):
                return it
        return None

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        parts = str(vid).split('|')
        if parts[0] == 'bantang':
            it = self._find_bantang(parts[1]) or {}
            vod = self._vod_bantang(it) if it else {
                'vod_id': vid, 'vod_name': parts[1], 'vod_pic': '',
                'vod_remarks': ''}
        else:
            plat_id, room_id = parts[1], parts[2]
            resp = self._live('/api/live/room/detail',
                              {'id': int(room_id) if room_id.isdigit() else room_id,
                               'plat_id': int(plat_id) if plat_id.isdigit() else plat_id})
            if resp.get('code') == 1003:
                # quota: rotate tourist account once, as the app does
                self._tourist_login(rotate=True)
                resp = self._live('/api/live/room/detail',
                                  {'id': int(room_id) if room_id.isdigit() else room_id,
                                   'plat_id': int(plat_id) if plat_id.isdigit() else plat_id})
            data = resp.get('data') or {}
            vod = {
                'vod_id': vid,
                'vod_name': str(data.get('name') or room_id),
                'vod_pic': str(data.get('cover') or ''),
                'vod_remarks': str(resp.get('msg') or ''),
            }
        vod['vod_id'] = vid
        vod['vod_remarks'] = ((vod.get('vod_remarks') or '') + ' [v2-1222]').strip()
        vod['vod_play_from'] = '直连$$$代理'
        vod['vod_play_url'] = '播放$%s$$$播放$%s' % (vid, vid)
        return {'list': [vod]}

    def searchContent(self, key, quick, pg='1'):
        key = str(key or '').lower()
        out = []
        for it in self._bantang_rooms():
            name = str(it.get('name') or it.get('title') or '')
            if key and key in name.lower():
                out.append(self._vod_bantang(it))
        if not out:
            resp = self._live('/api/live/room/list/hot',
                              {'page': 1, 'page_size': 20}, 'POST')
            for it in self._list_of(resp):
                name = str(it.get('title') or it.get('name') or '')
                if key and key in name.lower():
                    out.append(self._vod_live(it))
        return {'list': out[:40]}

    def _play_proxy_url(self, url):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ''
        if not base:
            return ''
        return base + '&type=play&url=' + urllib.parse.quote(url, safe='')

    def playerContent(self, flag, id, vipFlags):
        parts = str(id).split('|')
        url = ''
        if parts[0] == 'bantang':
            # Cached list first (stream tokens live ~24h); only refetch
            # when the cached stream probes dead. Force-refetching the
            # whole room list at play time was the slowest step.
            it = self._find_bantang(parts[1])
            if it:
                url = self._http_play(it)
            if not url or not self._probe_stream(url):
                it = self._find_bantang(parts[1], force=True)
                fresh = self._http_play(it) if it else ''
                if fresh:
                    url = fresh
        else:
            plat_id, room_id = parts[1], parts[2]
            resp = self._live('/api/live/room/detail',
                              {'id': int(room_id) if room_id.isdigit() else room_id,
                               'plat_id': int(plat_id) if plat_id.isdigit() else plat_id})
            if resp.get('code') == 1003:
                self._tourist_login(rotate=True)
                resp = self._live('/api/live/room/detail',
                                  {'id': int(room_id) if room_id.isdigit() else room_id,
                                   'plat_id': int(plat_id) if plat_id.isdigit() else plat_id})
            data = resp.get('data') or {}
            url = str(data.get('play_url') or '')
            if not url.startswith('http') or 'not-use.com' in url:
                url = self._proxy_play(plat_id, room_id)
        # Honest empty url when only an Agora room is available.
        if url and flag and '代理' in str(flag):
            proxy = self._play_proxy_url(url)
            if proxy:
                url = proxy
        return {'parse': 0, 'url': url,
                'header': json.dumps({'User-Agent': UA})}

    def localProxy(self, param):
        p = param or {}
        if isinstance(p, str):
            try:
                p = json.loads(p)
            except Exception:
                p = dict(urllib.parse.parse_qsl(p))
        if p.get('type') != 'play':
            return [404, 'text/plain', b'not implemented', {}]
        url = urllib.parse.unquote(str(p.get('url') or ''))
        if not url.startswith('http'):
            return [404, 'text/plain', b'', {}]
        try:
            r = self.session.get(url, headers={'User-Agent': UA},
                                 timeout=(5, 20), verify=False, stream=True)
            if r.status_code != 200:
                r.close()
                return [r.status_code, 'text/plain', b'', {}]
            ctype = r.headers.get('Content-Type') or 'video/x-flv'
            if '.m3u8' in url or 'mpegurl' in ctype:
                text = r.content.decode('utf-8', 'ignore')
                r.close()
                out = []
                for line in text.splitlines():
                    s = line.strip()
                    if s.startswith('#'):
                        line = re.sub(
                            r'URI="([^"]+)"',
                            lambda m: 'URI="%s"' % self._play_proxy_url(
                                urllib.parse.urljoin(url, m.group(1))),
                            line)
                        out.append(line)
                    elif s:
                        out.append(self._play_proxy_url(
                            urllib.parse.urljoin(url, s)))
                return [200, 'application/vnd.apple.mpegurl',
                        ('\n'.join(out) + '\n').encode(), {}]
            # Live FLV is an endless chunked stream and localProxy can
            # only return bytes, so forward one bounded chunk fetched
            # by the spider itself (same stack/IP that got the token).
            buf = bytearray()
            deadline = time.time() + 25
            for chunk in r.iter_content(65536):
                buf.extend(chunk)
                if len(buf) >= 16 * 1024 * 1024 or time.time() > deadline:
                    break
            r.close()
            if not buf:
                return [502, 'text/plain', b'', {}]
            return [200, ctype, bytes(buf), {}]
        except Exception:
            return [502, 'text/plain', b'', {}]

    def isVideoFormat(self, url):
        url = str(url or '')
        return '.m3u8' in url or '.flv' in url or '/live/flv' in url

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None
