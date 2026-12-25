# -*- coding: utf-8 -*-
# 追更 (原生版·采集) — TMDB 追更/榜单浏览 + 采集站直连播放
# 2026-11-02 用户改定: 网盘相关全部删除 (玩偶/觅搜/死链检测/源内直解/推送), 只留采集接口
# - 追更区: TMDB discover (api.tmdb.org, 网页同款 key), 8 平台 networks
#   + 4 排序 (追更模式/今日播出/最新上线/综合热度) + 4 类型 (剧集/电影/动漫/综艺)
# - 榜单区: RateFuse https://ratefuse.cn/api/charts/public 动态拉取建分类
# - 搜索: TMDB search/multi
# - 详情: 片名在 MacCMS 采集接口检索 (如意; 量子/非凡/暴风 2026-11-02 用户点名去掉),
#   精确同名优先、同年优先; 线路按「站名-线路」拆分 (如 量子-lzm3u8),
#   选集用接口原样分集 (第N集$m3u8)
# - 小鸡看看 (gugugu 官方 App 接口 xjggg.top): 与采集站并行检索, 线路排最前;
#   签名/密钥照已交付并真机验通的 小鸡看看.py 原样移植 (x-sign = SHA256 指纹流),
#   分集是 qqqq- 加密串, 点播时经 /api.php/app/decode/url/ 解直链
# - 小山影视 (用户 2026-11-02 发来的源): 43.248.128.122:578 自有后端, 账号/设备号
#   照原文件内置 (device_id 与账号绑定, 勿改); 登录+密钥交换建会话, 详情线路带 tk
#   票根, 点播换票后按 parse_api 三形态解直链, 失败自动降级同集其它线路 (照原版)
# - 播放: 采集直链 parse:0 直出; 小鸡看看分集走 decode 接口现解; 小山分集走换票解析
# 请求层自有包装: 显式 timeout + 重试 + TMDB 双域名兜底 (本壳 base.fetch 默认仅 5 秒)
import json
import re
import time
import uuid
import hashlib
import hmac
import base64
from datetime import date
from urllib.parse import quote, urlencode, urljoin, unquote
from concurrent.futures import ThreadPoolExecutor
from http.client import IncompleteRead
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler, getproxies

from base.spider import Spider as BaseSpider

TMDB_KEY = '2894d9a1baf7812b451de03c801b0281'
TMDB_BASES = ['https://api.tmdb.org/3', 'https://api.themoviedb.org/3']
TMDB_IMG = 'https://image.tmdb.org/t/p/w342'
CHARTS_API = 'https://ratefuse.cn/api/charts/public'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'

COLLECT_SITES = [
    ('如意', 'https://cj.rycjapi.com/api.php/provide/vod/'),
]

# ---- 小山影视 (照用户发来的小山源原样内置) ----
XS_BASE = 'http://43.248.128.122:578'
XS_USER = 'sukeke'
XS_PASS = 'sukeke.1'
XS_DID = 'de94cd65-a825-4972-adf9-7dbece13e9f1'
XS_UA = 'Mozilla/5.0 (Linux; Android 12) okhttp/3.12.1'
XS_FILLER = {
    'sign': 's', 'signature': 's', 'app_id': '1', 'app_key': '1',
    'app_version': '1.0', 'version': '1', 'platform': 'android',
    'device': 'android', 'version_code': 1, 'uid': '1',
    'source_id': '1', 'site_id': '1', 'type': '1',
}

# ---- 小鸡看看 (gugugu App 接口, 密钥材料照 小鸡看看.py 原样) ----
XJJ_HOST = 'https://xjggg.top'
XJJ_DROP = ('NBY', 'BB蓝光', '该源移动卡')  # 用户点名去掉的小鸡看看线路
FINGER = '20325CC2D4A95E4088BB202A4F66B4E792060ED84F5E3F0E8B41D2DE0AE3A279'
SK = bytes(hashlib.sha256(b'GG_NATIVE_MATERIAL_V1' + bytes.fromhex('20325cc2d4a95e4088bb202a4f66b4e792060ed84f5e3f0e8b41d2de0ae3a279') + bytes.fromhex('43ee12ffa18b7c0889999fd80ccf64804d390b079073f3d80d9b547548a2f40b') + b'\x00\x00\x00\x00').digest()[i] ^ bytes.fromhex('e40b53b233d3c80d2721cc1efba48e55ac6939c208285d6c06a092fe4020')[i] for i in range(30))
APP_ID = 'com.xmoebr.bdx'
VERSION = '105'

PLATFORMS = [
    ('gz_domestic', '国内聚合', '2007|1419|1330|1605|1631'),
    ('gz_netflix', 'Netflix', '213'),
    ('gz_hbo', 'HBO Max', '49'),
    ('gz_disney', 'Disney+', '2739'),
    ('gz_appletv', 'Apple TV+', '2552'),
    ('gz_amazon', 'Amazon Prime', '1024'),
    ('gz_hulu', 'Hulu', '453'),
    ('gz_paramount', 'Paramount+', '4330'),
]
NET_OF = {tid: net for tid, _n, net in PLATFORMS}
SORTS = [
    {'n': '📅 追更模式', 'v': 'next_episode'},
    {'n': '📆 今日播出', 'v': 'daily_airing'},
    {'n': '🆕 最新上线', 'v': 'first_air_date.desc'},
    {'n': '⭐ 综合热度', 'v': 'popularity.desc'},
]
TYPES = [
    {'n': '🎥 电视剧集', 'v': 'tv'},
    {'n': '🎬 电影作品', 'v': 'movie'},
    {'n': '🌸 动漫动画', 'v': 'anime'},
    {'n': '🎤 综艺节目', 'v': 'variety'},
]


class Spider(BaseSpider):
    def init(self, extend=''):
        self.opener = build_opener(ProxyHandler(getproxies()))
        self._charts = None
        self._charts_at = 0
        self._xs_jwt = ''
        self._xs_session = ''
        self._xs_sign_key = ''
        self._xs_line_state = []
        self._xs_tkmap = {}
        self._xs_codes = set()
        self._xjj_froms = set()
        self._xjj_device = str(uuid.uuid4())
        self._xjj_headers = {
            'x-device-id': self._xjj_device,
            'x-device-brand': 'Xiaomi',
            'x-device-model': 'Xiaomi 15 Pro',
            'x-update-id': 'embedded',
            'User-Agent': 'okhttp/4.9.0',
        }

    def getName(self):
        return '追更'

    def _req(self, url, data=None, headers=None, timeout=15, tries=2):
        err = None
        for _ in range(tries):
            try:
                hd = {'User-Agent': UA}
                if headers:
                    hd.update(headers)
                body = None
                if data is not None:
                    body = json.dumps(data).encode('utf-8')
                    hd['Content-Type'] = 'application/json'
                req = Request(url, data=body, headers=hd)
                with self.opener.open(req, timeout=timeout) as r:
                    try:
                        raw = r.read()
                    except IncompleteRead as e:
                        # 大响应被中途截断 (觅搜实测): 已读到的部分往往就是完整 JSON, 打捞
                        raw = e.partial or b''
                    return raw.decode('utf-8', 'replace')
            except Exception as e:
                err = e
                time.sleep(0.5)
        raise err

    def _json(self, url, data=None, headers=None, timeout=15, tries=2):
        return json.loads(self._req(url, data=data, headers=headers, timeout=timeout, tries=tries))

    def _tmdb(self, path, params=None):
        p = {'api_key': TMDB_KEY, 'language': 'zh-CN'}
        if params:
            p.update(params)
        qs = urlencode(p)
        err = None
        for base in TMDB_BASES:
            try:
                return self._json(base + path + '?' + qs, timeout=15, tries=1)
            except Exception as e:
                err = e
        raise err

    def _vod(self, media, item):
        name = item.get('name') or item.get('title') or ''
        if not name:
            return None
        d = item.get('first_air_date') or item.get('release_date') or ''
        year = d[:4] if d else ''
        vote = item.get('vote_average') or 0
        rem = []
        if vote:
            rem.append('⭐%.1f' % vote)
        if year:
            rem.append(year)
        pic = item.get('poster_path') or ''
        return {
            'vod_id': 'tmdb:%s:%s' % (media, item.get('id')),
            'vod_name': name,
            'vod_pic': (TMDB_IMG + pic) if pic else '',
            'vod_remarks': ' · '.join(rem),
        }

    def _charts_list(self):
        if self._charts is not None and time.time() - self._charts_at < 600:
            return self._charts
        charts = []
        try:
            data = self._json(CHARTS_API, timeout=15)
            if isinstance(data, list):
                charts = [c for c in data if c.get('visible') is not False and c.get('entries')]
        except Exception:
            charts = []
        self._charts = charts
        self._charts_at = time.time()
        return charts

    def _classes(self):
        cls = [{'type_id': tid, 'type_name': name} for tid, name, _net in PLATFORMS]
        for i, c in enumerate(self._charts_list()):
            cls.append({'type_id': 'chart:%d' % i, 'type_name': c.get('chart_name') or ('榜单%d' % i)})
        return cls

    def _filters(self):
        f = {}
        for tid, _name, _net in PLATFORMS:
            f[tid] = [
                {'key': 's', 'name': '排序', 'value': SORTS},
                {'key': 't', 'name': '类型', 'value': TYPES},
            ]
        return f

    def _discover(self, tid, pg, extend):
        sort = (extend or {}).get('s') or 'next_episode'
        typ = (extend or {}).get('t') or 'tv'
        media = 'movie' if typ == 'movie' else 'tv'
        params = {'page': pg, 'with_networks': NET_OF[tid]}
        if typ == 'anime':
            params['with_genres'] = '16'
        elif typ == 'variety':
            params['with_genres'] = '10764|10767'
        today = date.today().isoformat()
        if sort == 'daily_airing':
            params['sort_by'] = 'popularity.desc'
            if media == 'tv':
                params['air_date.gte'] = today
                params['air_date.lte'] = today
            else:
                params['primary_release_date.gte'] = today
                params['primary_release_date.lte'] = today
        elif sort == 'first_air_date.desc':
            params['sort_by'] = 'primary_release_date.desc' if media == 'movie' else 'first_air_date.desc'
        else:
            params['sort_by'] = 'popularity.desc'
        data = self._tmdb('/discover/' + media, params)
        vods = []
        for item in data.get('results') or []:
            v = self._vod(media, item)
            if v:
                vods.append(v)
        return {'list': vods, 'page': int(data.get('page') or pg),
                'pagecount': int(data.get('total_pages') or pg),
                'limit': len(vods), 'total': int(data.get('total_results') or len(vods))}

    # ---------------- TVBox 接口 ----------------

    def homeContent(self, filter=False):
        result = {'class': self._classes()}
        if filter:
            result['filters'] = self._filters()
        try:
            result['list'] = self._discover('gz_domestic', 1, {}).get('list', [])
        except Exception:
            result['list'] = []
        return result

    def homeVideoContent(self):
        try:
            return self._discover('gz_domestic', 1, {})
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if tid.startswith('chart:'):
            charts = self._charts_list()
            try:
                chart = charts[int(tid.split(':')[1])]
            except Exception:
                return {'list': []}
            entries = chart.get('entries') or []
            size = 30
            total = len(entries)
            pagecount = max(1, (total + size - 1) // size)
            part = entries[(pg - 1) * size: pg * size]
            vods = []
            for e in part:
                media = e.get('media_type') or chart.get('media_type') or 'movie'
                if media not in ('tv', 'movie'):
                    media = 'movie'
                vods.append({
                    'vod_id': 'tmdb:%s:%s' % (media, e.get('tmdb_id')),
                    'vod_name': e.get('title') or '',
                    'vod_pic': e.get('poster') or '',
                    'vod_remarks': '第%s名' % e.get('rank'),
                })
            return {'list': vods, 'page': pg, 'pagecount': pagecount, 'limit': len(vods), 'total': total}
        try:
            return self._discover(tid, pg, extend or {})
        except Exception:
            return {'list': []}

    def searchContent(self, key, quick, pg=1):
        pg = int(pg or 1)
        try:
            data = self._tmdb('/search/multi', {'query': key, 'page': pg})
        except Exception:
            return {'list': []}
        vods = []
        for item in data.get('results') or []:
            media = item.get('media_type')
            if media not in ('tv', 'movie'):
                continue
            v = self._vod(media, item)
            if v:
                vods.append(v)
        return {'list': vods, 'page': pg,
                'pagecount': int(data.get('total_pages') or pg),
                'limit': len(vods), 'total': int(data.get('total_results') or len(vods))}

    # ---------------- 小鸡看看 ----------------
    def _xjj_nonce(self):
        head = hashlib.sha256(self._xjj_device.encode()).hexdigest()[:8].upper()
        seed = hashlib.sha256((self._xjj_device + str(time.time())).encode()).hexdigest()
        tail = ''.join(str(int(seed[i * 2:i * 2 + 2], 16) % 10) for i in range(8))
        return head + tail

    def _xjj_sign(self, ts, nonce):
        payload = ('finger=SF-' + FINGER + '&id=' + APP_ID + '&nonce=' + nonce + '&sk=').encode() + SK + ('&time=' + ts + '&v=' + VERSION).encode()
        return hashlib.sha256(payload).hexdigest().upper()

    def _xjj_api(self, path, params=None, attempts=2):
        url = XJJ_HOST + path
        if params:
            url += '?' + urlencode(params)
        last = {}
        for _ in range(attempts):
            ts = str(int(time.time() * 1000))
            nonce = self._xjj_nonce()
            headers = dict(self._xjj_headers)
            headers.update({'x-aid': APP_ID, 'x-ave': VERSION, 'x-time': ts,
                            'x-nonc': nonce, 'x-sign': self._xjj_sign(ts, nonce)})
            try:
                data = json.loads(self._req(url, headers=headers, timeout=15, tries=1))
            except Exception:
                data = None
            if isinstance(data, dict):
                last = data
                if data.get('code') in (200, 1):
                    return data
        return last

    def _xjj_lines(self, kw, year):
        """按片名搜小鸡看看 -> [(线路名, 分集串)] (分集 id 为 线路代码|加密串)"""
        try:
            resp = self._xjj_api('/api.php/app/search/index', {'wd': kw, 'page': 1})
            pick = self._pick_vod(resp.get('data'), kw, year)
            if not pick:
                return []
            vod_id = pick.get('vod_id')
            pb = (self._xjj_api('/api.php/app/vod/playback_v2', {'vod_id': vod_id}).get('data') or {})
            sources = pb.get('sources') or []
            if not sources:
                detail = (self._xjj_api('/api.php/app/vod/detail_v2', {'vod_id': vod_id}).get('data') or {})
                if detail.get('playback'):
                    sel = detail['playback'].get('selected_source')
                    if sel:
                        sources = [{'from': sel.get('from'), 'display_name': sel.get('from'),
                                    'episodes': sel.get('episodes') or []}]
            out = []
            for s in sources:
                eps = s.get('episodes') or []
                if not eps:
                    continue
                if s.get('from'):
                    self._xjj_froms.add(str(s.get('from')))
                disp = s.get('display_name') or ''
                frm = str(s.get('from') or '')
                if any(t in disp or t.lower() == frm.lower() for t in XJJ_DROP):
                    continue
                line = []
                for ep in eps:
                    title = ep.get('title') or ('第%s集' % ep.get('position', ''))
                    line.append('%s$%s|%s' % (title, s.get('from', ''), ep.get('url', '')))
                out.append(('小鸡看看-%s' % (s.get('display_name') or s.get('from') or ''),
                            '#'.join(line)))
            return out
        except Exception:
            return []


    # ---------------- 小山影视 ----------------
    def _xs_headers(self, extra=None):
        h = {'User-Agent': XS_UA}
        if self._xs_jwt:
            h['Authorization'] = 'Bearer ' + self._xs_jwt
        if self._xs_session:
            h['X-Session-Id'] = self._xs_session
        if extra:
            h.update(extra)
        return h

    def _xs_get(self, path, params=None, headers=None, timeout=15):
        url = path if path.startswith('http') else XS_BASE + path
        if params:
            url += '?' + urlencode(params)
        try:
            return json.loads(self._req(url, headers=self._xs_headers(headers),
                                        timeout=timeout, tries=1))
        except Exception as e:
            return {'code': 0, 'msg': str(e)}

    def _xs_post(self, path, payload, headers=None, timeout=15):
        url = path if path.startswith('http') else XS_BASE + path
        try:
            return json.loads(self._req(url, data=payload,
                                        headers=self._xs_headers(headers),
                                        timeout=timeout, tries=1))
        except Exception as e:
            return {'code': 0, 'msg': str(e)}

    def _xs_get_text(self, url, timeout=20):
        hh = {'User-Agent': XS_UA, 'Referer': 'https://www.google.com/'}
        if self._xs_jwt:
            hh['Authorization'] = 'Bearer ' + self._xs_jwt
        last = ''
        for i in range(2):
            try:
                return 200, self._req(url, headers=hh, timeout=timeout, tries=1)
            except Exception as e:
                last = str(e)
                if i == 0:
                    time.sleep(1.2)
        return 0, last

    def _xs_sign_headers(self, path, body=''):
        if not self._xs_sign_key:
            return {}
        try:
            key = bytes.fromhex(self._xs_sign_key)
        except Exception:
            return {}
        ts = str(int(time.time() * 1000))
        nonce = uuid.uuid4().hex
        msg = (ts + nonce + path + (body or '')).encode('utf-8')
        sg = hmac.new(key, msg, hashlib.sha256).hexdigest()
        return {'X-Timestamp': ts, 'X-Nonce': nonce, 'X-Sign': sg,
                'X-Device-Sign': sg, 'X-Device-Id': XS_DID}

    def _xs_ensure(self):
        if not self._xs_jwt:
            r = self._xs_post('/api/v1/user/login',
                              {'Username': XS_USER, 'Password': XS_PASS,
                               'device_id': XS_DID})
            if r.get('code') == 1 and isinstance(r.get('data'), dict):
                self._xs_jwt = r['data'].get('token') or ''
            if not self._xs_jwt:
                return False
        if not self._xs_session:
            ch = self._xs_get('/api/v1/security/challenge')
            if ch.get('code') != 1 or not isinstance(ch.get('data'), dict):
                return False
            payload = {'challenge': ch['data'].get('challenge'),
                       'challenge_id': ch['data'].get('challenge_id'),
                       'device_id': XS_DID, 'token': self._xs_jwt,
                       'client_token': '', 'timestamp': int(time.time()),
                       'nonce': uuid.uuid4().hex,
                       'username': XS_USER, 'password': XS_PASS}
            payload.update(XS_FILLER)
            r = self._xs_post('/api/v1/security/init', payload)
            if r.get('code') == 1 and isinstance(r.get('data'), dict):
                self._xs_session = r['data'].get('session_id') or ''
                self._xs_sign_key = r['data'].get('sign_key') or ''
            if not self._xs_session:
                return False
        return True

    def _xs_search(self, wd):
        # search 接口限流严, 遇"频繁"退避重试 (原版梯度更长, 这里收紧防拖详情)
        r = {'code': 0}
        for d in (0, 2.5, 5):
            if d:
                time.sleep(d)
            r = self._xs_get('/api/v1/search', params={'wd': wd, 'page': 1})
            if r.get('code') == 1:
                break
            if '频繁' not in str(r.get('msg') or ''):
                break
        if r.get('code') != 1:
            return []
        return (r.get('data') or {}).get('hits') or []

    def _xs_lines(self, kw, year):
        """按片名搜小山 -> [(线路名, 分集串)]; 同时登记线路码/tk 索引供点播降级"""
        try:
            if not self._xs_ensure():
                return []
            pick = self._pick_vod(self._xs_search(kw), kw, year)
            if not pick:
                return []
            path = '/api/v1/video/detail'
            r = self._xs_get(path, params={'id': pick.get('vod_id')},
                             headers=self._xs_sign_headers(path))
            if r.get('code') != 1 or not isinstance(r.get('data'), dict):
                return []
            vi = r['data'].get('vod_info') or {}
            out = []
            self._xs_line_state = []
            self._xs_tkmap = {}
            for idx, line in enumerate(vi.get('vod_url_with_player') or []):
                name = str(line.get('name') or '')
                code = str(line.get('code') or '')
                eps, tks = [], []
                for ep_i, seg in enumerate(str(line.get('url') or '').split('#')):
                    if not seg:
                        continue
                    ep_name, _d, tk = seg.partition('$')
                    if not ep_name:
                        continue
                    eps.append(ep_name + '$' + code + '|' + tk)
                    tks.append(tk)
                    self._xs_tkmap[tk] = {'name': name, 'code': code, 'ep': ep_i}
                if not eps:
                    continue
                self._xs_codes.add(code)
                self._xs_line_state.append({'index': idx, 'name': name,
                                            'code': code, 'tks': tks})
                out.append(('小山-%s' % (name or code), '#'.join(eps)))
            return out
        except Exception:
            return []

    def _xs_decode_ticket(self, ticket):
        try:
            seg = ticket.split('.')[0]
            seg += '=' * (-len(seg) % 4)
            return json.loads(base64.urlsafe_b64decode(seg).decode('utf-8', 'replace'))
        except Exception:
            return None

    @staticmethod
    def _xs_try_json(text):
        try:
            t = (text or '').strip()
            if t.startswith('{') or t.startswith('['):
                return json.loads(t)
        except Exception:
            return None
        return None

    def _xs_resolve(self, tk):
        r = self._xs_post('/api/v1/vod/ticket', {'token': tk},
                          headers=self._xs_sign_headers('/api/v1/vod/ticket'))
        ticket = None
        if r.get('code') == 1 and isinstance(r.get('data'), dict):
            ticket = r['data'].get('ticket')
        if not ticket:
            return None
        pl = self._xs_decode_ticket(ticket)
        if not pl:
            return None
        d = pl.get('data') or {}
        api = str(d.get('parse_api') or '').replace('\u00026', '&')
        du = str(d.get('url') or '')
        if not api or not du:
            return None
        if api.startswith('/'):
            full = XS_BASE + api + quote(du, safe='')
            code, text = self._xs_get_text(full)
            j = self._xs_try_json(text)
            if isinstance(j, dict) and j.get('url'):
                return j['url']
            if code == 200 and (text or '').startswith('http'):
                return text.strip()
            return None
        if '{md5}' in api:
            target = api.replace('{md5}', du)
        elif 'url=' in api:
            target = api + quote(du, safe='')
        else:
            target = api + du
        code, text = self._xs_get_text(target)
        j = self._xs_try_json(text)
        if isinstance(j, dict) and j.get('url'):
            return j['url']
        if code == 200 and (text or '').startswith('http'):
            return text.strip()
        return None

    def _xs_play(self, url):
        """小山分集 id (线路码|tk) -> 直链; 当前线失败自动降级同集其它线"""
        result = {'parse': 0, 'url': '', 'header': {'User-Agent': XS_UA,
                                                    'Referer': 'https://www.google.com/'}}
        if not self._xs_ensure():
            return result
        code, _d, tk = url.partition('|')
        u = self._xs_resolve(tk)
        if not u:
            cur = self._xs_tkmap.get(tk) or {}
            ep = cur.get('ep', 0)
            for ln in self._xs_line_state:
                if ln.get('code') == code:
                    continue
                tks = ln.get('tks') or []
                if ep >= len(tks):
                    continue
                u = self._xs_resolve(tks[ep])
                if u:
                    break
        if u:
            result['url'] = u
        return result

    # ---------------- 采集站详情 ----------------
    def _pick_vod(self, lst, kw, year):
        def norm(s):
            return re.sub(r'\s+', '', str(s or ''))
        k = norm(kw)
        if not k:
            return None
        exact, fuzzy = [], []
        for v in lst or []:
            n = norm(v.get('vod_name'))
            if n == k:
                exact.append(v)
            elif k in n or n in k:
                fuzzy.append(v)
        pool = exact or fuzzy
        if not pool:
            return None
        for v in pool:
            if year and str(v.get('vod_year') or '') == str(year):
                return v
        return pool[0]

    def _collect_pick(self, site, kw, year):
        _label, api = site
        for q in dict.fromkeys([kw, kw.replace(' ', '')]):
            if not q:
                continue
            try:
                data = self._json(api + '?' + urlencode({'ac': 'detail', 'wd': q}),
                                  timeout=12, tries=1)
            except Exception:
                data = None
            pick = self._pick_vod((data or {}).get('list'), q, year)
            if pick:
                return pick
        return None

    def detailContent(self, ids):
        vid = ids[0] if ids else ''
        parts = vid.split(':')
        if len(parts) != 3 or parts[0] != 'tmdb':
            return {'list': []}
        media, tid = parts[1], parts[2]
        try:
            info = self._tmdb('/%s/%s' % (media, tid), {})
        except Exception:
            info = {}
        name = info.get('name') or info.get('title') or ''
        d = info.get('first_air_date') or info.get('release_date') or ''
        year = d[:4] if d else ''
        genres = ' '.join(g.get('name', '') for g in (info.get('genres') or []))
        vote = info.get('vote_average') or 0
        poster = info.get('poster_path') or ''
        froms, lines = [], []
        if name:
            kw = re.sub(r'\s+', ' ', re.sub(r'[(（].*?[)）]', '',
                        re.sub(r'[《》\[\]【】]', '', name))).strip() or name
            picks = {}
            xjj_part = []
            xs_part = []
            try:
                with ThreadPoolExecutor(max_workers=6) as ex:
                    fx = ex.submit(self._xjj_lines, kw, year)
                    fs_ = ex.submit(self._xs_lines, kw, year)
                    futs = {ex.submit(self._collect_pick, site, kw, year): site[0]
                            for site in COLLECT_SITES}
                    for fut, label in [(f, futs[f]) for f in futs]:
                        try:
                            picks[label] = fut.result()
                        except Exception:
                            picks[label] = None
                    try:
                        xjj_part = fx.result() or []
                    except Exception:
                        xjj_part = []
                    try:
                        xs_part = fs_.result() or []
                    except Exception:
                        xs_part = []
            except Exception:
                picks = {site[0]: self._collect_pick(site, kw, year)
                         for site in COLLECT_SITES}
                xjj_part = self._xjj_lines(kw, year)
                xs_part = self._xs_lines(kw, year)
            for label, eps_str in xjj_part:
                froms.append(label)
                lines.append(eps_str)
            for label, eps_str in xs_part:
                froms.append(label)
                lines.append(eps_str)
            for label, _api in COLLECT_SITES:
                v = picks.get(label)
                if not v:
                    continue
                fs = (v.get('vod_play_from') or '').split('$$$')
                us = (v.get('vod_play_url') or '').split('$$$')
                for f, u in zip(fs, us):
                    if not (u and u.strip()):
                        continue
                    # 只收直链线路: 拿第一集地址判, 含媒体扩展名才算;
                    # /share/ 与网页型线路 parse:0 播不了, 不收进来占位
                    fu = u.split('#')[0].partition('$')[2]
                    if not re.search(r'\.(m3u8|mp4|mkv|ts|flv)(\?|$)', fu, re.I):
                        continue
                    eps2 = []
                    for ep in u.split('#'):
                        nm, dd, eu = ep.partition('$')
                        if dd and re.search(r'[^\x00-\x7f]', eu):
                            eu = quote(eu, safe=':/?&=#%+@;,')
                        eps2.append(nm + dd + eu)
                    froms.append('%s-%s' % (label, f))
                    lines.append('#'.join(eps2))
        content = info.get('overview') or ''
        if not lines:
            content = ('（未在采集站搜到资源）' + content) if content else '未在采集站搜到资源，换个片名或稍后再试'
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': (TMDB_IMG + poster) if poster else '',
            'vod_year': year,
            'vod_remarks': ('⭐%.1f' % vote) if vote else '',
            'vod_actor': '',
            'vod_director': '',
            'vod_content': content,
            'type_name': genres,
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join(lines),
        }
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        url = id or ''
        if '|' in url and not url.startswith('http'):
            code_part = url.split('|', 1)[0]
            if code_part in self._xs_codes and code_part not in self._xjj_froms:
                return self._xs_play(url)
            # 小鸡看看分集: <线路代码>|<qqqq 加密串> -> decode 接口现解直链
            result = {'parse': 0, 'url': '', 'header': {'User-Agent': 'okhttp/4.9.0'}}
            from_code, blob = url.split('|', 1)
            for _ in range(3):
                resp = self._xjj_api('/api.php/app/decode/url/',
                                      {'url': blob, 'vodFrom': from_code}, attempts=1)
                u = resp.get('data')
                if resp.get('code') == 1 and isinstance(u, str) and u.startswith('http'):
                    result['url'] = u
                    break
            return result
        # 采集接口直链, parse:0 直出
        return {'parse': 0, 'playUrl': '', 'url': url, 'header': ''}

    def localProxy(self, params):
        return None
