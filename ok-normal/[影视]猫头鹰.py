# -*- coding: utf-8 -*-
# 猫头鹰 5.0.0 (com.rmt.iziyang.xmr.ys) TVBox/OK影视 py 源
# 后端: qijiappapi (MacCMS 式) —— POST {host}/api.php/qijiappapi.index/<method>
# 引导: 5.0.0 起 OSS txt 改名 xmty.txt (同 bucket); 逐行 GET getApi code==1 定主,
#       txt 全灭时直连内置活 host (5.0.0 现行 43.248.117.94:2233, 旧 :2233 兜底)
# 信封: {code:1, msg, data}; data 为字符串时 AES 解密后才是 JSON
# 加密: AES-128-CBC key=IV='8Sq6BSwBrvwXKY6z' (3.0.0 起沿用, 5.0.0 so oracle +
#       新后端 initV122 150K 密文实解双对拍; 2.0.0 的 zxPtEUDGVllIUhDB 已作废)
# 5.0.0 实测 (2026-11-04, 新部署 43.248.117.94:2233): 旧版的动作名诱饵门已不在 ——
#       vodDetail3 直回真详情、vodParse 三族令牌 (专线co/VIP-NBY/蓝光Ace) 全回真链
#       (旧部署恒回 box 宣传片); 详情保留动作链+诱饵识别, 解析保留宣传片守卫,
#       运营方若再挂门自动回落, 不把假片当真片交付
# 搜索: 动作名随 box_config.search_name (so initBoxConfig 解出), 现行 searchList95271;
#       新部署搜索挂滑块风控 (code=1001, need_slider): 5.0.0 新增会话握手层
#       (getPublicKey → RSA 包会话钥 → handshake 换 session_id, 24h 有效) 后,
#       照 App 原序 getSlider (bean 自带 target_x, 回包按会话钥 AES 解) →
#       verifySlider{slider_id, pos_x=target_x, timestamp=挑战到达时刻} → 重搜;
#       沙箱机房 IP 被风控永久挑战 (verify 回成功但不放行, 协议变量已穷尽),
#       真机与 App 同序列同网络, 以 App 为准
import base64
import json
import os
import random
import string
import time

import requests
from base.spider import Spider as BaseSpider
from Crypto.Cipher import AES, PKCS1_v1_5
from Crypto.PublicKey import RSA
from Crypto.Util.Padding import pad, unpad

BOOT_TXTS = [
    'https://maotouyinghubei.oss-cn-wuhan-lr.aliyuncs.com/xmty.txt',
    'https://maotouyinghubei.oss-cn-wuhan-lr.aliyuncs.com/mtyzx.txt',
    'https://maotouyinghubei.oss-cn-wuhan-lr.aliyuncs.com/maotouyinghb.txt',
]
FALLBACK_HOSTS = ['http://43.248.117.94:2233', 'http://103.217.190.91:2233']
LIVE_TXT = 'http://121.62.61.51:9639/txt/live.txt'
API = '/api.php/qijiappapi.index/'
KEY = b'8Sq6BSwBrvwXKY6z'
VERIFY_SIGN = 'rsO8bsGpW7vdAjHqoqjZXA=='
SEARCH_ACT = 'searchList95271'
PROMO_HOST = '43.248.117.94:40571'
UA = 'okhttp/3.10.0'
SESSION_TTL = 86400


def _is_promo_url(u):
    """vodParse 被诱饵门挡时恒回 box 宣传片 (box_video_url 所在的 /down/ 直链);
    识别后按解析失败处理, 绝不把宣传片当正片交付 (5.0.0 现行不触发, 留守卫)"""
    s = str(u or '')
    return PROMO_HOST in s and '/down/' in s


def _enc(text):
    c = AES.new(KEY, AES.MODE_CBC, KEY)
    return base64.b64encode(c.encrypt(pad(str(text).encode('utf-8'), 16))).decode()


def _dec(text):
    raw = base64.b64decode(str(text).replace('\\', ''))
    c = AES.new(KEY, AES.MODE_CBC, KEY)
    return unpad(c.decrypt(raw), 16).decode('utf-8')


def _flat(v):
    if v is None:
        return ''
    if isinstance(v, list):
        return ','.join(str(x) for x in v)
    if isinstance(v, dict):
        return str(v.get('name') or v.get('type_name') or '')
    return str(v)


class Spider(BaseSpider):
    def getName(self):
        return 'maotouying'

    # ---------- 基础 ----------
    def init(self, extend=''):
        self.host = ''
        self.token = ''
        self.config = None
        self._eps = {}
        self._search_act = SEARCH_ACT
        self._sid = ''
        self._skey = ''
        self._sts = 0
        self.s = requests.Session()
        self.s.headers.update({'User-Agent': UA})
        ext = {}
        if extend:
            try:
                ext = json.loads(extend) if isinstance(extend, str) else dict(extend)
            except Exception:
                ext = {}
        if ext.get('search_name'):
            self._search_act = str(ext['search_name'])
        self._acct_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                       'maotouying_acct.json')
        self._load_acct()
        try:
            if ext.get('host'):
                self.host = str(ext['host']).rstrip('/')
            else:
                self._bootstrap()
            if self.host:
                self._get_config()
        except Exception:
            pass

    def _host_alive(self, h):
        try:
            j = self.s.get(h + API + 'getApi', timeout=8).json()
            return isinstance(j, dict) and j.get('code') == 1
        except Exception:
            return False

    def _bootstrap(self):
        lines = []
        for txt in BOOT_TXTS:
            try:
                r = self.s.get(txt, timeout=10)
                lines += [x.strip() for x in r.text.splitlines() if x.strip()]
            except Exception:
                continue
        lines += FALLBACK_HOSTS
        seen = set()
        for line in lines:
            h = line.rstrip('/')
            if h in seen:
                continue
            seen.add(h)
            if self._host_alive(h):
                self.host = h
                return

    def _dec_any(self, text):
        """回包 data 解密: 先 App 主钥, 失败再试会话钥 (握手后服务端改用会话钥
        加密部分接口, 与 App 端 IHttpCallBack 的双路解密一致)"""
        try:
            return json.loads(_dec(text))
        except Exception:
            pass
        if self._skey:
            try:
                kb = bytes.fromhex(self._skey)
                raw = base64.b64decode(str(text))
                pt = unpad(AES.new(kb[:16], AES.MODE_CBC, kb[16:]).decrypt(raw), 16)
                return json.loads(pt.decode('utf-8'))
            except Exception:
                pass
        return None

    def _req_env(self, method, params=None, headers=None, timeout=15):
        """带信封的请求 (1 次重试): 返回 (code, data) ; code 为 None 表示没打通"""
        if not self.host:
            self._bootstrap()
            if not self.host:
                return None, None
        url = self.host + API + method
        for _ in range(2):
            try:
                if params is None:
                    r = self.s.get(url, headers=headers, timeout=timeout)
                else:
                    r = self.s.post(url, data=params, headers=headers, timeout=timeout)
                j = r.json()
                if not isinstance(j, dict):
                    return None, None
                data = j.get('data')
                if isinstance(data, str) and len(data) > 4:
                    data = self._dec_any(data)
                return j.get('code'), data
            except Exception:
                continue
        return None, None

    def _auth_headers(self):
        h = {
            'app-user-device-id': '123456',
            'app-version-code': '5.0.0',
            'app-ui-mode': 'light',
            'app-api-verify-time': _enc(int(time.time() * 1000)),
            'app-api-verify-sign': VERIFY_SIGN,
        }
        if self.token:
            h['app-user-token'] = self.token
        return h

    def _req(self, method, params=None, auth=False, timeout=15):
        """一次请求 + 1 次重试; 返回解密后的 data (dict/list) 或 None"""
        code, data = self._req_env(method, params,
                                   self._auth_headers() if auth else None, timeout)
        if code != 1:
            return None
        return data

    def _get_config(self):
        if self.config is None:
            data = self._req('initV122')
            if isinstance(data, dict):
                self.config = data
        return self.config

    # ---------- 会话握手 (5.0.0 新增, 搜索滑块链前置) ----------
    def _session_headers(self):
        h = {'app-version-code': '5.0.0', 'app-platform': 'android'}
        if self._sid:
            h['app-session-id'] = self._sid
        return h

    def _ensure_session(self):
        if self._sid and self._skey and time.time() - self._sts < SESSION_TTL - 600:
            return True
        if not self.host:
            self._bootstrap()
            if not self.host:
                return False
        if not self._dev:
            self._dev = ''.join(random.choice('0123456789abcdef') for _ in range(16))
        try:
            code, data = self._req_env('getPublicKey')
            pem = (data or {}).get('public_key') if code == 1 else None
            if not pem:
                return False
            skey = os.urandom(32).hex()
            pub = RSA.import_key(pem)
            enc_key = base64.b64encode(
                PKCS1_v1_5.new(pub).encrypt(skey.encode('utf-8'))).decode()
            code, data = self._req_env('handshake', {
                'encrypted_key': enc_key, 'device_id': self._dev,
                'timestamp': int(time.time())})
            sid = (data or {}).get('session_id') if code == 1 else None
            if not sid:
                return False
            self._sid, self._skey, self._sts = sid, skey, int(time.time())
            self._save_acct()
            return True
        except Exception:
            return False

    def _slider_pass(self):
        """照 App 滑块dialog原序: getSlider → verifySlider(pos_x=bean.target_x,
        timestamp=bean 到达时刻 App 以拖动开始计) ; 成功与否看回包 code"""
        code, bean = self._req_env('getSlider', {}, self._session_headers())
        if code != 1 or not isinstance(bean, dict):
            return False
        t0 = int(time.time() * 1000)
        sid = bean.get('slider_id')
        tx = bean.get('target_x')
        if not sid or tx is None:
            return False
        code, data = self._req_env('verifySlider', {
            'slider_id': sid, 'pos_x': tx, 'timestamp': t0}, self._session_headers())
        return code == 1

    # ---------- 账号(懒登录, 详情/搜索被拒时触发) ----------
    def _load_acct(self):
        self._user = self._pwd = self._dev = ''
        try:
            with open(self._acct_path, 'r', encoding='utf-8') as f:
                a = json.load(f)
            self._user = a.get('user_name', '')
            self._pwd = a.get('password', '')
            self._dev = a.get('device_id', '')
            self.token = a.get('token', '')
            self._sid = a.get('session_id', '')
            self._skey = a.get('session_key', '')
            self._sts = int(a.get('session_ts') or 0)
        except Exception:
            pass

    def _save_acct(self):
        try:
            with open(self._acct_path, 'w', encoding='utf-8') as f:
                json.dump({'user_name': self._user, 'password': self._pwd,
                           'device_id': self._dev, 'token': self.token,
                           'session_id': self._sid, 'session_key': self._skey,
                           'session_ts': self._sts}, f)
        except Exception:
            pass

    def _ensure_login(self):
        if self.token:
            return True
        if not self._user:
            suf = ''.join(random.choice(string.ascii_lowercase + string.digits)
                          for _ in range(8))
            self._user = 'mty' + suf
            self._pwd = 'Mty' + suf + '9'
            self._dev = ''.join(random.choice('0123456789abcdef') for _ in range(16))
            phone = '13' + ''.join(random.choice(string.digits) for _ in range(9))
            payload = {'device_id': self._dev, 'invite_code': '', 'is_emulator': 0,
                       'password': self._pwd, 'user_name': self._user,
                       'user_phone': phone}
            self._req('appRegisterV133', {'data': _enc(json.dumps(payload))})
        data = self._req('appLogin', {'user_name': self._user, 'password': self._pwd,
                                      'code': '', 'device_id': self._dev,
                                      'invite_code': '', 'is_emulator': '0'})
        token = ''
        if isinstance(data, dict):
            token = data.get('auth_token') or \
                ((data.get('user') or {}).get('auth_token')
                 if isinstance(data.get('user'), dict) else '') or ''
        if token:
            self.token = token
            self._save_acct()
            return True
        return False

    # ---------- 条目 ----------
    def _vod(self, v):
        if not isinstance(v, dict):
            return None
        vid = v.get('vod_id')
        if vid is None:
            return None
        return {
            'vod_id': str(vid),
            'vod_name': _flat(v.get('vod_name')),
            'vod_pic': _flat(v.get('vod_pic')),
            'vod_remarks': _flat(v.get('vod_remarks') or v.get('vod_serial') or '')
,
        }

    def _vods(self, items):
        out = []
        for v in items or []:
            x = self._vod(v)
            if x:
                out.append(x)
        return out

    @staticmethod
    def _is_nag_vod(v):
        """运营方诱饵详情: 假 vod 名 qijiapp / 年份 2026, 播放指向更新宣传片"""
        return isinstance(v, dict) and _flat(v.get('vod_name')) == 'qijiapp' \
            and _flat(v.get('vod_year')) == '2026'

    # ---------- 七方法 ----------
    def homeContent(self, filter):
        try:
            cfg = self._get_config() or {}
            classes, filters = [], {}
            cn = {'class': '类型', 'area': '地区', 'lang': '语言',
                  'year': '年份', 'sort': '排序'}
            zm = {'地区': 'area', '年份': 'year', '语言': 'lang',
                  '类型': 'class', '剧情': 'class', '排序': 'sort'}
            for t in cfg.get('type_list') or []:
                tid = str(t.get('type_id'))
                classes.append({'type_id': tid, 'type_name': _flat(t.get('type_name'))})
                fl = []
                for f in t.get('filter_type_list') or []:
                    name = _flat(f.get('name'))
                    vals = [str(x) for x in (f.get('list') or [])]
                    if not name or not vals:
                        continue
                    if name in cn:
                        key, label = name, cn[name]
                    elif name in zm:
                        key, label = zm[name], name
                    else:
                        key, label = 'class', name
                    fl.append({'key': key, 'name': label,
                               'value': [{'n': '全部', 'v': '全部'}] +
                                        [{'n': x, 'v': x} for x in vals if x != '全部']})
                if fl:
                    filters[tid] = fl
            return {'class': classes, 'filters': filters}
        except Exception:
            return {'class': [], 'filters': {}}

    def homeVideoContent(self):
        try:
            cfg = self._get_config() or {}
            seen, out = set(), []
            pools = [cfg.get('recommend_list') or []]
            for t in cfg.get('type_list') or []:
                pools.append(t.get('recommend_list') or [])
                pools.append(t.get('banner_list') or [])
            for pool in pools:
                for x in self._vods(pool):
                    if x['vod_id'] not in seen:
                        seen.add(x['vod_id'])
                        out.append(x)
            return {'list': out}
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            if pg == 1:
                cfg = self._get_config() or {}
                for t in cfg.get('type_list') or []:
                    if str(t.get('type_id')) == str(tid):
                        lst = self._vods(t.get('recommend_list'))
                        if lst:
                            return {'list': lst, 'page': 1, 'pagecount': 9999,
                                    'limit': len(lst), 'total': 999999}
            ext = extend or {}
            params = {'type_id': str(tid), 'page': pg,
                      'area': ext.get('area') or '全部',
                      'year': ext.get('year') or '全部',
                      'lang': ext.get('lang') or '全部',
                      'class': ext.get('class') or '全部',
                      'sort': ext.get('sort') or '最新'}
            data = self._req('typeFilterVodList', params)
            lst = self._vods((data or {}).get('recommend_list'))
            return {'list': lst, 'page': pg, 'pagecount': 9999,
                    'limit': len(lst), 'total': 999999}
        except Exception:
            return {'list': [], 'page': pg, 'pagecount': 9999, 'limit': 0, 'total': 999999}

    def _search_once(self, params):
        """一发搜索 (带会话头); 返回 (code, 条目表) ; 命中诱饵条目直接滤掉"""
        code, data = self._req_env(self._search_act, params, self._session_headers())
        if code is None and self._search_act != 'searchList':
            code, data = self._req_env('searchList', params, self._session_headers())
            if code is not None:
                self._search_act = 'searchList'
        lst = [x for x in self._vods((data or {}).get('search_list'))
               if x['vod_name'] != '请下载最新版本']
        return code, lst

    def searchContent(self, key, quick, pg='1'):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        try:
            params = {'keywords': key, 'type_id': '0', 'page': str(pg)}
            self._ensure_session()
            code, lst = self._search_once(params)
            if code == 1001:
                # 滑块风控: 照 App 原序过滑块后原样重搜一次
                if self._slider_pass():
                    code, lst = self._search_once(params)
            if not lst and code in (9101, 9102):
                self._sid = self._skey = ''
                self._sts = 0
                if self._ensure_session():
                    code, lst = self._search_once(params)
            if not lst and not self.token and self._ensure_login():
                code, lst = self._search_once(params)
                if code == 1001 and self._slider_pass():
                    code, lst = self._search_once(params)
            return {'list': lst, 'page': pg, 'pagecount': 9999,
                    'limit': len(lst), 'total': 999999}
        except Exception:
            return {'list': [], 'page': pg, 'pagecount': 9999, 'limit': 0, 'total': 999999}

    def _detail_any(self, vid):
        """详情动作链: 5.0.0 新部署 vodDetail3 已直回真数据; 旧部署其被挂诱饵门
        而 vodDetail/vodDetail2 漏网 —— 三者轮试, 首个非诱饵胜出, 两种部署通吃"""
        for act in ('vodDetail3', 'vodDetail', 'vodDetail2'):
            data = self._req(act, {'vod_id': str(vid)}, auth=True)
            if isinstance(data, dict) and data.get('vod') \
                    and not self._is_nag_vod(data.get('vod')):
                return data
        return None

    def detailContent(self, ids):
        try:
            vid = ids[0] if isinstance(ids, (list, tuple)) else ids
            data = self._detail_any(vid)
            if data is None and self._ensure_login():
                data = self._detail_any(vid)
            if data is None:
                return {'list': []}
            v = data.get('vod') or {}
            vod = {
                'vod_id': str(v.get('vod_id', vid)),
                'vod_name': _flat(v.get('vod_name')),
                'vod_pic': _flat(v.get('vod_pic')),
                'vod_year': _flat(v.get('vod_year')),
                'vod_area': _flat(v.get('vod_area')),
                'vod_actor': _flat(v.get('vod_actor')),
                'vod_director': _flat(v.get('vod_director')),
                'vod_remarks': _flat(v.get('vod_remarks')),
                'vod_content': _flat(v.get('vod_content') or v.get('vod_blurb')),
                'vod_play_from': '',
                'vod_play_url': '',
            }
            groups = []
            for pl in data.get('vod_play_list') or []:
                info = pl.get('player_info') or {}
                show = _flat(info.get('show')) or _flat(pl.get('from')) or '线路'
                eps = []
                for u in pl.get('urls') or []:
                    raw = _flat(u.get('url'))
                    if not raw:
                        continue
                    self._eps[(show, raw)] = {
                        'parse_type': str(info.get('parse_type') or ''),
                        'player_parse_type': str(info.get('player_parse_type') or ''),
                        'parse': _flat(info.get('parse')),
                        'token': _flat(u.get('token')),
                        'parse_api_url': _flat(u.get('parse_api_url')),
                        'headers': info.get('headers') or [],
                        'user_agent': _flat(info.get('user_agent')),
                    }
                    eps.append('%s$%s' % (_flat(u.get('name')) or '正片', raw))
                if eps:
                    groups.append((show, eps))
            groups.sort(key=lambda g: 0 if '4K' in g[0].upper() else 1)
            vod['vod_play_from'] = '$$$'.join(g[0] for g in groups)
            vod['vod_play_url'] = '$$$'.join('#'.join(g[1]) for g in groups)
            return {'list': [vod]}
        except Exception:
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        try:
            ctx = self._eps.get((flag, id)) or {}
            raw = id
            headers = {}
            for h in ctx.get('headers') or []:
                if isinstance(h, dict) and h.get('name'):
                    headers[str(h['name'])] = str(h.get('value') or '')
            if ctx.get('user_agent'):
                headers['User-Agent'] = ctx['user_agent']
            # 外部解析 (player_parse_type=2): 直 GET parse_api_url
            if ctx.get('player_parse_type') == '2' and ctx.get('parse_api_url'):
                api = ctx['parse_api_url']
                if raw not in api:
                    api = api + raw
                try:
                    j = self.s.get(api, timeout=20).json()
                    if str(j.get('code')) == '200' and j.get('url') \
                            and not _is_promo_url(j['url']):
                        return {'parse': 0, 'url': j['url'], 'header': headers}
                except Exception:
                    pass
                return {'parse': 1, 'url': api, 'header': headers}
            # 服务端解析 (parse_type=1): 服务端解析慢 (实测 4-15s), 给足超时
            if ctx.get('parse_type') == '1':
                data = self._req('vodParse', {
                    'parse_api': ctx.get('parse') or '',
                    'url': _enc(raw),
                    'token': ctx.get('token') or '',
                }, auth=True, timeout=35)
                js = data.get('json') if isinstance(data, dict) else None
                if js:
                    try:
                        pj = json.loads(js) if isinstance(js, str) else js
                        if int(pj.get('code') or 0) == 200 and pj.get('url') \
                                and not _is_promo_url(pj['url']):
                            return {'parse': 0, 'url': pj['url'], 'header': headers}
                    except Exception:
                        pass
                return {'parse': 1, 'url': raw, 'header': headers}
            return {'parse': 0, 'url': raw, 'header': headers}
        except Exception:
            return {'parse': 0, 'url': id, 'header': {}}

    def liveContent(self, url):
        try:
            r = self.s.get(url or LIVE_TXT, timeout=12)
            return r.text
        except Exception:
            return ''

    def localProxy(self, param):
        return [404, 'text/plain', '']

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.s.close()
        except Exception:
            pass
