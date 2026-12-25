# coding=utf-8
# 91PornSM (91pornsm.com) — SM/女王调教专站
# 列表页服务端渲染(video-card); 播放: POST /api/videos/<id>/playback {} -> data.streams.main (AES-128 HLS, 签名约1h)
# 分页: /tag/<slug>/<n>/ 、/video/<type>/<n>/ 、/search/videos/<kw>/<n>/
import re
import sys
import json
import requests
from urllib.parse import quote

sys.path.append('..')
from base.spider import Spider

UA = 'Mozilla/5.0 (Linux; Android 12; RMX2173) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'


class Spider(Spider):
    def getName(self):
        return '91PornSM'

    def init(self, extend=''):
        self.hosts = ['https://91pornsm.com']
        self.host = ''
        self.headers = {'User-Agent': UA}
        for h in self.hosts:
            try:
                r = requests.get(h + '/', headers=self.headers, timeout=10, verify=False)
                if r.status_code == 200 and 'video-card' in r.text:
                    self.host = h
                    break
            except Exception:
                pass
        if not self.host:
            self.host = self.hosts[0]
        # type_id 编码: tag:<slug> / type:<slug> / search:<kw>
        self.classes = [
            ('黄金专区', 'tag:huangjin'),
            ('圣水', 'search:圣水'),
            ('厕奴', 'search:厕奴'),
            ('黄金圣水', 'search:黄金圣水'),
            ('国产SM', 'type:guochan-sm'),
            ('套路直播', 'type:taolu-zhibo'),
            ('玩物直播', 'type:wanwu-zhibo'),
            ('调教AV', 'type:tiaojiao-av'),
            ('日韩SM', 'type:rihan-sm'),
            ('欧美SM', 'type:oumei-sm'),
            ('视频合集', 'type:collection'),
            ('女王', 'tag:nvwang'),
            ('丝袜', 'tag:siwa-2'),
            ('寸止', 'tag:cunzhi'),
            ('榨精', 'tag:zhajing'),
            ('足交', 'tag:zujiao'),
            ('调教', 'tag:tiaojiao'),
        ]

    # ---------- 工具 ----------
    def _get(self, url, timeout=15):
        r = requests.get(url, headers=self.headers, timeout=timeout, verify=False)
        r.encoding = 'utf-8'
        return r.text

    def _proxy_img(self, url):
        return self.getProxyUrl() + '&type=img&url=' + quote(url, safe='')

    def _parse_cards(self, html):
        vods = []
        seen = set()
        for m in re.finditer(
                r'class="video-card"[^>]*href="/video/(\d+)/"(.*?)</a>', html, re.S):
            vid, block = m.group(1), m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            tm = re.search(r'alt="([^"]+)"', block)
            title = tm.group(1).replace(' 封面', '').strip() if tm else ('视频 ' + vid)
            pm = re.search(r'data-src="(https?://[^"]+)"', block) or \
                re.search(r'src="(https?://[^"]+\.(?:jpe?g|png|webp)[^"]*)"', block)
            pic = self._proxy_img(pm.group(1)) if pm else ''
            dm = re.search(r'(\d{1,2}:\d{2}(?::\d{2})?)', block)
            vods.append({
                'vod_id': vid,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': dm.group(1) if dm else '',
            })
        return vods

    def _list_url(self, tid, page):
        kind, _, val = tid.partition(':')
        if kind == 'tag':
            base = f'{self.host}/tag/{val}/'
        elif kind == 'type':
            base = f'{self.host}/video/{val}/'
        elif kind == 'search':
            base = f'{self.host}/search/videos/{quote(val)}/'
        else:
            base = f'{self.host}/video/{val}/'
        if page and int(page) > 1:
            base += f'{int(page)}/'
        return base

    # ---------- 接口 ----------
    def homeContent(self, filter):
        classes = [{'type_name': n, 'type_id': t} for n, t in self.classes]
        vods = []
        try:
            vods = self._parse_cards(self._get(self.host + '/'))
        except Exception:
            pass
        return {'class': classes, 'list': vods}

    def homeVideoContent(self):
        try:
            return {'list': self._parse_cards(self._get(self.host + '/'))}
        except Exception:
            return {'list': []}

    def categoryContent(self, cid, page, filter, ext):
        try:
            html = self._get(self._list_url(cid, page))
            return {'list': self._parse_cards(html), 'page': int(page),
                    'pagecount': int(page) + 1, 'limit': 24, 'total': 999999}
        except Exception:
            return {'list': []}

    def detailContent(self, ids):
        vid = str(ids[0])
        title, pic = '视频 ' + vid, ''
        try:
            html = self._get(f'{self.host}/video/{vid}/')
            tm = re.search(r'<h1[^>]*>([^<]{2,80})</h1>', html) or \
                re.search(r'<title>([^<]{2,80})[|｜]', html)
            if tm:
                title = tm.group(1).strip()
            pm = re.search(r'"contentUrl"\s*:\s*"(https?://[^"]+\.(?:jpe?g|png|webp)[^"]*)"', html) or \
                re.search(r'property="og:image" content="([^"]+)"', html)
            if pm:
                pic = self._proxy_img(pm.group(1).replace('\\/', '/'))
        except Exception:
            pass
        vod = {
            'vod_id': vid,
            'vod_name': title,
            'vod_pic': pic,
            'vod_remarks': '91PornSM',
            'vod_play_from': '主线路',
            'vod_play_url': '播放$' + vid,
        }
        return {'list': [vod]}

    def playerContent(self, flag, pid, vipFlags):
        vid = str(pid).split('$')[-1]
        url = ''
        for _ in range(3):
            try:
                r = requests.post(f'{self.host}/api/videos/{vid}/playback',
                                  json={}, headers=self.headers, timeout=20, verify=False)
                data = r.json()
                payload = data.get('data') or data
                url = (payload.get('streams') or {}).get('main') or ''
                if url:
                    break
            except Exception:
                pass
        return {'parse': 0, 'url': url,
                'header': {'User-Agent': UA, 'Referer': self.host + '/'}}

    def searchContent(self, key, quick, pg='1'):
        try:
            html = self._get(self._list_url('search:' + key, pg or '1'))
            return {'list': self._parse_cards(html), 'page': int(pg or 1)}
        except Exception:
            return {'list': []}

    def localProxy(self, param):
        try:
            if param.get('type') == 'img':
                url = param['url']
                r = requests.get(url, headers={'User-Agent': UA,
                                               'Referer': self.host + '/'},
                                 timeout=20, verify=False)
                ctype = r.headers.get('Content-Type', 'image/jpeg')
                if 'image' not in ctype:
                    ctype = 'image/jpeg'
                return [200, ctype, r.content]
        except Exception:
            pass
        return [404, 'text/plain', '']
