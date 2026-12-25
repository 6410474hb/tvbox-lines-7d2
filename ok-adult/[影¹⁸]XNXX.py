# -*- coding: utf-8 -*-
# TG交流群 https://t.me/hshsjk9
# 作者: 海豚佬

import html as _html
import json
import re
import sys
import urllib.request
import urllib.error
import urllib.parse

sys.path.append('..')
sys.path.append('../..')

UA = 'Mozilla/5.0 (Linux; Android 13; SM-S9080) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
HOSTS = ['https://www.xnxx.com']

CATS = [
    ('best', '最佳'), ('hits', '热门'),
    ('tag:asian', '亚洲'), ('tag:amateur', '业余'), ('tag:teen', '少女'), ('tag:milf', '熟女'),
    ('tag:lesbian', '女同'), ('tag:anal', '肛交'), ('tag:blowjob', '口交'), ('tag:japanese', '日本'),
    ('tag:ebony', '黑人'), ('tag:latina', '拉丁'), ('tag:threesome', '三人行'), ('tag:hardcore', '硬核'),
    ('tag:POV', '第一视角'), ('tag:hentai', '动漫'), ('tag:cosplay', '角色扮演'), ('tag:shemale', '人妖'),
    ('tag:mature', '成熟'), ('tag:indian', '印度'), ('tag:public', '公共场合'), ('tag:massage', '按摩'),
    ('tag:bdsm', 'SM'), ('tag:gangbang', '群交'), ('tag:interracial', '跨种族'), ('tag:creampie', '内射'),
    ('tag:squirting', '潮吹'), ('tag:webcam', '摄像头'), ('tag:casting', '试镜'), ('tag:stepmom', '继母'),
    ('tag:nurse', '护士'), ('tag:maid', '女仆'), ('tag:wife', '人妻'), ('tag:cheating', '出轨'),
    ('tag:homemade', '自拍'), ('tag:chinese', '中国'), ('tag:korean', '韩国'), ('tag:russian', '俄罗斯'),
    ('tag:french', '法国'), ('tag:german', '德国'), ('tag:italian', '意大利'), ('tag:spanish', '西班牙'),
    ('tag:arab', '阿拉伯'), ('tag:brazilian', '巴西'), ('tag:voyeur', '偷窥'), ('tag:office', '办公室'),
    ('tag:stepsister', '继妹'), ('tag:stepdaughter', '继女'), ('tag:big-tits', '大胸'),
    ('tag:big-ass', '大屁股'), ('tag:18-year-old', '18岁'), ('tag:teen-sex', '少女做爱'),
    ('tag:teen-blowjob', '少女口交'), ('tag:amateur-blowjob', '业余口交'), ('tag:amateur-sex', '业余做爱'),
    ('tag:lesbian-big-tits', '女同大胸'),
]
CATMAP = dict(CATS)


class Spider:
    def __init__(self):
        self.host = HOSTS[0]
        self.header = {'User-Agent': UA, 'Referer': self.host + '/'}
        self._months = None
        try:
            import requests
            self.s = requests.Session()
            self.s.headers.update(self.header)
        except Exception:
            self.s = None
        self.session = self.s
        self.sess = self.s

    def init(self, extend=''):
        ext = {}
        try:
            ext = json.loads(extend) if extend else {}
        except Exception:
            ext = {}
        if isinstance(ext, dict) and ext.get('host'):
            self.host = str(ext['host']).rstrip('/')
            self._sync()
            return
        for h in HOSTS:
            try:
                html = self._get(h + '/', ref=h + '/')
                if html and 'xnxx' in html.lower():
                    self.host = h
                    break
            except Exception:
                continue
        self._sync()

    def _sync(self):
        self.header = {'User-Agent': UA, 'Referer': self.host + '/'}
        if self.s is not None:
            try:
                self.s.headers.update(self.header)
            except Exception:
                pass

    def getName(self):
        return 'XNXX'

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(url) and ('.m3u8' in url or '.mp4' in url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def action(self, action):
        return ''

    def _get(self, url, ref=None):
        headers = dict(self.header)
        if ref:
            headers['Referer'] = ref
        for _ in range(2):
            if self.s is not None:
                try:
                    r = self.s.get(url, headers=headers, timeout=20)
                    if r.status_code == 200:
                        if not r.encoding or r.encoding.lower() in ('iso-8859-1', 'ascii'):
                            r.encoding = 'utf-8'
                        return r.text
                except Exception:
                    pass
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=20) as resp:
                    return resp.read().decode('utf-8', 'ignore')
            except Exception:
                pass
        return ''

    def _u(self, u):
        if not u:
            return ''
        u = u.strip()
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('/'):
            return self.host + u
        return u

    def _clean(self, t):
        return _html.unescape(t or '').replace('\n', ' ').strip()

    def _cards(self, html):
        out = []
        seen = set()
        if not html:
            return out
        for blk in re.split(r'class="thumb-block', html)[1:]:
            m = re.search(r'href="(/video-[0-9a-z]+/[^"]+)"', blk)
            if not m:
                continue
            path = m.group(1).lstrip('/')
            if path in seen:
                continue
            tm = re.search(r'title="([^"]+)"', blk)
            if not tm:
                tm = re.search(r'alt="([^"]+)"', blk)
            title = self._clean(tm.group(1)) if tm else ''
            pm = re.search(r'data-src="(https://[^"]*?xnxx-cdn\.com[^"]*?xn_\d+_t\.jpg)"', blk)
            if not pm:
                pm = re.search(r'data-src="(https://[^"]*?xnxx-cdn\.com[^"]+)"', blk)
            pic = pm.group(1) if pm else ''
            dm = re.search(r'(\d+(?:\.\d+)?\s*(?:min|sec|hr))', blk)
            seen.add(path)
            out.append({'vod_id': path, 'vod_name': title, 'vod_pic': pic, 'vod_remarks': dm.group(1).replace(' ', '') if dm else ''})
        return out

    def _months_list(self):
        if self._months is None:
            html = self._get(self.host + '/best')
            self._months = sorted(set(re.findall(r'/best/(\d{4}-\d{2})', html or '')), reverse=True) if html else []
        return self._months

    def _cat_url(self, tid, pg):
        if tid == 'best':
            if pg <= 1:
                return self.host + '/best'
            months = self._months_list()
            idx = pg - 1
            if idx < len(months):
                return '%s/best/%s' % (self.host, months[idx])
            return self.host + '/best'
        if tid == 'hits':
            return self.host + ('/hits' if pg <= 1 else '/hits/%d/' % pg)
        kind, _, val = tid.partition(':')
        if pg <= 1:
            return '%s/search/%s' % (self.host, val)
        return '%s/search/%s/%d/' % (self.host, val, pg)

    def homeContent(self, filter=False):
        classes = [{'type_id': tid, 'type_name': name} for tid, name in CATS]
        return {'class': classes, 'filters': {}, 'list': self.homeVideoContent()['list']}

    def homeVideoContent(self):
        return {'list': self.categoryContent('best', 1, False, {})['list']}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = int(pg) if str(pg).isdigit() else 1
        videos = self._cards(self._get(self._cat_url(tid, pg)))
        pagecount = pg + 1 if len(videos) >= 24 else pg
        return {'page': pg, 'pagecount': pagecount, 'limit': 36, 'total': pagecount * 36, 'list': videos}

    def searchContent(self, key, quick=False, pg=1):
        pg = int(pg) if str(pg).isdigit() else 1
        kw = urllib.parse.quote_plus(str(key).strip())
        url = self.host + '/search/' + kw if pg <= 1 else '%s/search/%s/%d/' % (self.host, kw, pg)
        videos = self._cards(self._get(url))
        pagecount = pg + 1 if len(videos) >= 24 else pg
        return {'page': pg, 'pagecount': pagecount, 'limit': 36, 'total': pagecount * 36, 'list': videos}

    def detailContent(self, ids):
        vid = ids[0] if ids else ''
        html = ''
        for _ in range(3):
            html = self._get('%s/%s' % (self.host, vid))
            if re.search(r"setVideoHLS\('[^']+'\)|setVideoUrlHigh\('[^']+'\)|setVideoUrlLow\('[^']+'\)", html or ''):
                break
        vod = {'vod_id': vid, 'vod_name': '', 'vod_pic': '', 'type_name': '', 'vod_year': '', 'vod_area': '', 'vod_remarks': '', 'vod_actor': '', 'vod_director': '', 'vod_content': '', 'vod_play_from': '', 'vod_play_url': ''}
        if not html:
            return {'list': [vod]}
        m = re.search(r"setVideoTitle\('([^']+)'\)", html)
        if m:
            vod['vod_name'] = self._clean(m.group(1))
        if not vod['vod_name']:
            m = re.search(r'<title>([^<]*)</title>', html)
            if m:
                vod['vod_name'] = self._clean(m.group(1)).split(' - ')[0]
        m = re.search(r"setThumbUrl169\('([^']+)'\)", html)
        if not m:
            m = re.search(r"setThumbUrl\('([^']+)'\)", html)
        if m:
            vod['vod_pic'] = m.group(1)
        m = re.search(r'"categories":"([^"]*)"', html)
        if m:
            vod['type_name'] = m.group(1).split(',')[0].strip()
        m = re.search(r'duration" content="(\d+)"', html)
        if m:
            sec = int(m.group(1))
            vod['vod_remarks'] = '%d:%02d:%02d' % (sec // 3600, (sec % 3600) // 60, sec % 60)
        m = re.search(r'<meta name="description" content="([^"]*)"', html)
        if m:
            vod['vod_content'] = self._clean(m.group(1))
        if re.search(r"setVideoHLS\('[^']+'\)|setVideoUrlHigh\('[^']+'\)|setVideoUrlLow\('[^']+'\)", html):
            vod['vod_play_from'] = 'XNXX'
            vod['vod_play_url'] = '播放$' + vid
        return {'list': [vod]}

    def playerContent(self, flag, ids, vipFlags=None):
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        result = {'parse': 0, 'playUrl': '', 'url': '', 'header': {'User-Agent': UA, 'Referer': self.host + '/'}}
        if not vid:
            return result
        html = ''
        for _ in range(3):
            html = self._get('%s/%s' % (self.host, vid))
            if re.search(r"setVideoHLS\('[^']+'\)|setVideoUrlHigh\('[^']+'\)|setVideoUrlLow\('[^']+'\)", html or ''):
                break
        url = ''
        for pat in [r"setVideoHLS\('([^']+)'\)", r"setVideoUrlHigh\('([^']+)'\)", r"setVideoUrlLow\('([^']+)'\)"]:
            m = re.search(pat, html or '')
            if m:
                url = m.group(1)
                break
        if url:
            result['url'] = url
        return result

    def localProxy(self, param):
        return [404, 'text/plain', b'']
