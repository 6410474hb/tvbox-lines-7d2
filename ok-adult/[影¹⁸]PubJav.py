# -*- coding: utf-8 -*-
import sys, os, json, re, time, base64, urllib.request, urllib.parse

CONFIG = {}
LOG_BUF = []
LOG_MAX = 300

HOST = 'https://pubjav.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

CATS = [
    ('__home',        '最新更新'),
    ('__censored',    '有码 Censored'),
    ('__uncensored',  '无码 Uncensored'),
    ('__amateur',     '素人 Amateur'),
    ('__reducing',    '破解 Reducing Mosaic'),
    ('__leaked',      '流出 Uncensored Leaked'),
]

# TVBox filters 的 value 元素必须是 {"n": 显示名, "v": 值}
SORTS = [
    {'n': '最近更新', 'v': 'desc'},
    {'n': '发行日期', 'v': 'release'},
    {'n': '观看最多', 'v': 'viewed'},
    {'n': '点赞最多', 'v': 'liked'},
]

YEARS = [{'n': str(y), 'v': str(y)} for y in range(2026, 2015, -1)]

# 细分类型（走 /genre/{slug}）；此处为 (值, 显示名) 元组，使用时转换
GENRES = [
    ('anal', 'Anal'), ('av-idol', 'AV Idol'), ('beautiful-girl', 'Beautiful Girl'),
    ('big-asses', 'Big Asses'), ('big-tits', 'Big Tits'), ('blowjob', 'Blowjob'),
    ('bondage', 'Bondage'), ('bukkake', 'Bukkake'), ('cheating-wife', 'Cheating Wife'),
    ('cosplay', 'Cosplay'), ('creampie', 'Creampie'), ('cumshot', 'Cumshot'),
    ('reducing-mosaic', 'Reducing Mosaic'), ('uncensored-leaked', 'Uncensored Leaked'),
]


def _default_config():
    return {
        'site': HOST,
        'ua': UA,
    }


try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object


class Spider(BaseSpider):
    def __init__(self):
        self.name = 'Pubjav'

    def getName(self):
        return self.name

    def init(self, extend=''):
        global CONFIG
        CONFIG = _default_config()
        if extend:
            try:
                ext = json.loads(extend) if isinstance(extend, str) else extend
                if isinstance(ext, dict):
                    CONFIG.update(ext)
            except Exception:
                pass
        self.host = CONFIG.get('site', HOST).rstrip('/')
        return None

    def isVideoFormat(self, url):
        return bool(url and ('.m3u8' in url or '.mp4' in url))

    def destroy(self):
        return None

    def _log(self, msg):
        LOG_BUF.append('[%s] %s' % (time.strftime('%H:%M:%S'), msg))
        if len(LOG_BUF) > LOG_MAX:
            del LOG_BUF[:-LOG_MAX]

    # ---------- 基础 HTTP ----------
    def _headers(self, referer=None):
        return {
            'User-Agent': CONFIG.get('ua', UA),
            'Referer': referer or (self.host + '/'),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }

    def _get(self, url, referer=None, timeout=20):
        if url.startswith('/'):
            url = self.host + url
        req = urllib.request.Request(url, headers=self._headers(referer))
        return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', errors='replace')

    def _post(self, url, params, referer=None, timeout=20):
        if url.startswith('/'):
            url = self.host + url
        h = self._headers(referer)
        h['X-Requested-With'] = 'XMLHttpRequest'
        h['Origin'] = self.host
        h['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
        data = urllib.parse.urlencode(params).encode()
        req = urllib.request.Request(url, data=data, headers=h)
        return urllib.request.urlopen(req, timeout=timeout).read().decode('utf-8', errors='replace')

    @staticmethod
    def _xor_decrypt(enc, key):
        try:
            dec = base64.b64decode(enc)
        except Exception:
            return ''
        if not key:
            return ''
        return ''.join(chr(dec[i] ^ ord(key[i % len(key)])) for i in range(len(dec)))

    # ---------- 解析 ----------
    def _parse_list(self, html):
        items = []
        for blk in re.findall(r'<div class="ml-item">(.*?)(?=<div class="ml-item">|<div class="clearfix">)', html, re.S):
            m = re.search(r'<a href="([^"]+)"[^>]*?title="([^"]*)"', blk)
            if not m:
                continue
            href = m.group(1)
            title = m.group(2)
            h2 = re.search(r'<h2>([^<]*)</h2>', blk)
            if h2:
                title = h2.group(1).strip()
            code = re.search(r'<span class="mli-code">([^<]*)</span>', blk)
            pic = re.search(r'data-original="([^"]+)"', blk)
            rt = re.search(r'<span class="mli-runtimes">([^<]*)</span>', blk)
            items.append({
                'vod_id': href,
                'vod_name': title,
                'vod_pic': pic.group(1) if pic else '',
                'vod_remarks': (code.group(1) if code else '') + ((' · %s min' % rt.group(1)) if rt and rt.group(1) else ''),
            })
        return items

    def _parse_detail(self, url):
        html = self._get(url)
        vod = {'vod_id': url}
        m = re.search(r'<h1><a[^>]*>([^<]+)</a>\s*([^<]*)</h1>', html)
        if m:
            vod['vod_name'] = ('[%s] %s' % (m.group(1).strip(), m.group(2).strip())).strip()
        else:
            t = re.search(r'<title>([^<]+)</title>', html)
            vod['vod_name'] = t.group(1).strip() if t else ''

        # 元数据行
        meta = {}
        for label in ['Code', 'Content ID', 'Released Date', 'Runtime', 'Version', 'Studio', 'Director', 'Label']:
            mm = re.search(r'<p>%s:\s*(?:<span[^>]*>)?(.*?)(?:</span>)?</p>' % re.escape(label), html, re.S)
            if mm:
                v = re.sub(r'<[^>]+>', '', mm.group(1)).strip()
                if v:
                    meta[label] = v
        if 'Code' in meta:
            vod['vod_remarks'] = meta['Code']
        if 'Released Date' in meta:
            vod['vod_year'] = (re.search(r'(\d{4})', meta['Released Date']) or [None, ''])[1] if re.search(r'(\d{4})', meta['Released Date']) else ''
            vod['vod_pubdate'] = meta['Released Date']
        if 'Runtime' in meta:
            vod['vod_duration'] = meta['Runtime'].replace('minute(s)', 'min').strip()
        if 'Studio' in meta:
            vod['vod_producer'] = meta['Studio']
        if 'Director' in meta:
            vod['vod_director'] = meta['Director']
        if 'Label' in meta:
            vod['vod_label'] = meta['Label']

        # 演员
        actors = re.findall(r'<p>Actor\(s\):\s*(.*?)</p>', html, re.S)
        if actors:
            names = re.findall(r'<strong>([^<]+)</strong>', actors[0])
            if names:
                vod['vod_actor'] = ', '.join(names)
        # 分类
        genres = re.findall(r'<p>Genre\(s\):\s*(.*?)</p>', html, re.S)
        if genres:
            gs = re.findall(r'<strong>([^<]+)</strong>', genres[0])
            if gs:
                vod['vod_tag'] = ','.join(gs)
        # 简介/封面
        og = re.search(r'<meta property="og:image" content="([^"]+)"', html)
        if og:
            vod['vod_pic'] = og.group(1)
        elif 'thumb' in meta:
            vod['vod_pic'] = meta['thumb']
        if not vod.get('vod_pic'):
            img = re.search(r'<img class="cover" src="([^"]+)"', html)
            if img:
                vod['vod_pic'] = img.group(1)
        desc = re.search(r'<meta name="description" content="([^"]*)"', html)
        if desc:
            vod['vod_content'] = desc.group(1).strip()

        # filmId / pt / pk
        fm = re.search(r'filmId\s*=\s*(\d+)\s*;', html)
        pt = re.search(r'window\.__pt\s*=\s*"([^"]+)"', html)
        pk = re.search(r'window\.__pk\s*=\s*"([^"]+)"', html)
        if fm:
            vod['_filmId'] = fm.group(1)
        if pt:
            vod['_pt'] = pt.group(1)
        if pk:
            vod['_pk'] = pk.group(1)
        return vod

    # ---------- 播放 ----------
    def _resolve_m3u8(self, vod_url):
        """详情页 -> /ajax/player(链式 pt/pk) -> XOR -> iframe -> urlPlay
        返回 (url, referer)；失败返回 (None, None)
        """
        html = self._get(vod_url)
        fm = re.search(r'filmId\s*=\s*(\d+)\s*;', html)
        pt = re.search(r'window\.__pt\s*=\s*"([^"]+)"', html)
        pk = re.search(r'window\.__pk\s*=\s*"([^"]+)"', html)
        if not (fm and pt and pk):
            self._log('详情页缺少 filmId/pt/pk')
            return None, None
        # 线路按钮数量（决定要探测几轮）
        n_srv = len(re.findall(r'class="switch-source', html))
        cur_pt, cur_pk = pt.group(1), pk.group(1)
        sample = None
        for ep in range(0, max(n_srv, 1) + 1):
            try:
                raw = self._post('/ajax/player',
                                 {'episode': ep, 'filmId': fm.group(1), 'pt': cur_pt},
                                 referer=self.host + vod_url)
                item = json.loads(raw)
                if item.get('error') or not item.get('player_enc'):
                    break
                # 用「当前」pk 解密本轮密文
                dec = self._xor_decrypt(item['player_enc'], cur_pk)
                # 链式推进：下一轮用服务器回传的新 token
                cur_pt = item.get('next_pt') or cur_pt
                cur_pk = item.get('next_pk') or cur_pk
                if not dec:
                    continue
                # 情形 1：直接给 m3u8 / mp4
                dm = re.search(r'(https?://[^\s"\'<>]+\.(?:m3u8|mp4)[^\s"\'<>]*)', dec)
                if dm:
                    u = dm.group(1)
                    if '_sample' not in u and 'sample' not in u.split('/')[-1]:
                        return u, self.host + '/'
                    sample = sample or (u, self.host + '/')
                    continue
                # 情形 2：给 iframe，需再取一层
                ifr = re.search(r'src="([^"]+)"', dec)
                if not ifr or not ifr.group(1).startswith('http'):
                    continue
                iu = ifr.group(1)
                ref = 'https://' + urllib.parse.urlparse(iu).netloc + '/'
                inner = self._get(iu, referer=self.host + '/')
                mp = re.search(r"var urlPlay\s*=\s*'([^']+)'", inner) or \
                     re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', inner)
                if mp:
                    return mp.group(1), ref
            except Exception as e:
                self._log('线路 %s 失败: %s' % (ep, str(e)[:60]))
                continue
        return sample if sample else (None, None)

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        classes = [{'type_id': tid, 'type_name': name} for tid, name in CATS]
        filters = {}
        filters['__home'] = [
            {'key': 'sort', 'name': '排序', 'value': SORTS},
            {'key': 'year', 'name': '年份', 'value': [{'n': '全部', 'v': ''}] + YEARS},
            {'key': 'quality', 'name': '画质', 'value': [{'n': '全部', 'v': ''}, {'n': 'HD', 'v': 'hd'}, {'n': 'SD', 'v': 'sd'}]},
        ]
        for tid, _ in CATS:
            if tid == '__home':
                continue
            filters[tid] = [{'key': 'genre', 'name': '类型', 'value': [{'n': n, 'v': v} for v, n in GENRES]}]
        return {'class': classes, 'filters': filters}

    def _cat_url(self, tid, pg, extend=None):
        pg = int(pg or 1)
        suffix = ('/pg-%d' % pg) if pg > 1 else ''
        ext = extend or {}

        # 细分类型走 /genre/{slug}（filter 选择）
        g = (ext.get('genre') or '').strip()
        if g:
            return self.host + '/genre/' + g + suffix

        # 主分类
        if tid == '__home':
            q = []
            for k in ('sort', 'year', 'quality'):
                v = (ext.get(k) or '').strip()
                if v:
                    q.append('%s=%s' % (k, urllib.parse.quote(v)))
            if not q:
                # 无筛选：分页走路径形式 /movies/pg-N
                return self.host + '/movies' + suffix
            if pg > 1:
                q.append('pg=%d' % pg)
            return self.host + '/movies?' + '&'.join(q)
        if tid == '__censored':
            return self.host + '/movies?genre=censored' + (('&pg=%d' % pg) if pg > 1 else '')
        if tid == '__uncensored':
            return self.host + '/movies?genre=uncensored' + (('&pg=%d' % pg) if pg > 1 else '')
        if tid == '__amateur':
            return self.host + '/movies?genre=amateur' + (('&pg=%d' % pg) if pg > 1 else '')
        if tid == '__reducing':
            return self.host + '/genre/reducing-mosaic' + suffix
        if tid == '__leaked':
            return self.host + '/genre/uncensored-leaked' + suffix
        return self.host + '/movies' + suffix

    def categoryContent(self, tid, pg, filter, extend):
        url = self._cat_url(tid, pg, extend)
        try:
            html = self._get(url)
        except Exception as e:
            self._log('分类页失败 %s: %s' % (url, str(e)[:80]))
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 24, 'total': 0}
        items = self._parse_list(html)
        # 页数：兼容 /pg-N 与 &pg=N 两种形式，取 Last 或最大值
        pcs = re.findall(r'pg-(\d+)', html) + re.findall(r'pg=(\d+)', html)
        pagecount = max([int(x) for x in pcs]) if pcs else 1
        return {'list': items, 'page': int(pg or 1), 'pagecount': pagecount, 'limit': 24, 'total': pagecount * 24}

    def searchContent(self, key, quick, pg='1'):
        url = self.host + '/search/' + urllib.parse.quote(key)
        if int(pg or 1) > 1:
            url += '/pg-%d' % int(pg)
        try:
            html = self._get(url)
        except Exception as e:
            self._log('搜索失败: %s' % str(e)[:80])
            return {'list': []}
        return {'list': self._parse_list(html)}

    def detailContent(self, ids):
        vod_url = ids[0] if isinstance(ids, list) else ids
        if not vod_url.startswith('/'):
            vod_url = '/play/' + vod_url
        try:
            vod = self._parse_detail(vod_url)
        except Exception as e:
            self._log('详情失败: %s' % str(e)[:80])
            return {'list': []}
        vod['vod_play_from'] = 'Pubjav'
        vod['vod_play_url'] = '正片$' + vod_url
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        vod_url = id
        if not vod_url.startswith('/'):
            vod_url = '/play/' + vod_url
        m3u8, ref = self._resolve_m3u8(vod_url)
        if not m3u8:
            return {'parse': 1, 'playUrl': '', 'url': self.host + vod_url,
                    'header': json.dumps({'User-Agent': CONFIG.get('ua', UA), 'Referer': self.host + '/'})}
        return {
            'parse': 0,
            'playUrl': '',
            'url': m3u8,
            'header': json.dumps({'User-Agent': CONFIG.get('ua', UA), 'Referer': ref or 'https://turboplays.click/'}),
        }

    def localProxy(self, param):
        return None
