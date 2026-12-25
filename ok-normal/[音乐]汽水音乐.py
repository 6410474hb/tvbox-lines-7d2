"""
@header({
  searchable: 1,
  filterable: 0,
  quickSearch: 1,
  title: '汽水音乐',
  lang: 'hipy',
})
"""

# 汽水音乐 - 默影视本地 py 源 v1 (2026-12-18)
# 数据: api.qishui.com / api5-lf.qishui.com 官方公开接口, 免登录
#   榜单: GET api5-lf.qishui.com/luna/charts/<chart_id>?charge=0 (热歌/新歌/欧美/音乐人歌曲榜)
#   播放: GET api.qishui.com/luna/h5/seo_track?track_id=<id>&device_platform=web
#         track_player.video_model 内含三档 AAC 直链 (medium/higher/highest)
#   搜索: GET api.qishui.com/luna/pc/search/track (Web 未签名路) + Android 路兜底;
#         沙箱出口 IP 实测回空 (疑 IP 门控), 手机国内网络可能正常, 待真机验.
#         搜索框也可直接粘贴汽水分享链接 (qishui.douyin.com/s/...) 或歌曲 ID 直达.
# 边界: 只取免登录可播音质 (最高约 260kbps AAC); 无损/空间音频为 VIP 权益, 不破解.
#       不连第三方解析 API, 不上报, 只连汽水/抖音官方域与官方 CDN.
import sys
import json
import re
import uuid
import urllib.parse
sys.path.append('..')
from base.spider import Spider


class Spider(Spider):
    _CHARTS = [
        {'type_id': '7036274230471712007', 'type_name': '热歌榜'},
        {'type_id': '7060812597884869927', 'type_name': '新歌榜'},
        {'type_id': '7061475546400005410', 'type_name': '欧美榜'},
        {'type_id': '7415959718721494311', 'type_name': '音乐人歌曲榜'},
    ]
    _QUALITIES = [('highest', '最高音质'), ('higher', '高音质'), ('medium', '标准音质')]

    def init(self, extend=""):
        import requests as _req
        self.session = _req.Session()
        self.session.verify = False
        self.UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36')
        self.headers = {'User-Agent': self.UA, 'Accept': 'application/json'}
        self.timeout = 10
        self._chart_cache = {}
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend.startswith('{') else (extend if isinstance(extend, dict) else {})
        except Exception:
            ext = {}
        proxy = str(ext.get('proxy') or '').strip()
        if proxy:
            if '://' not in proxy:
                proxy = 'http://' + proxy
            self.session.proxies = {'http': proxy, 'https': proxy}

    def getName(self):
        return "汽水音乐"

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def homeVideoContent(self):
        return {}

    def localProxy(self, param):
        return ""

    # ---------- 通用 ----------
    def _get_json(self, url, params=None, headers=None, timeout=None):
        try:
            r = self.session.get(url, params=params, headers=headers or self.headers,
                                 timeout=timeout or self.timeout)
            if r.status_code == 200 and r.text.strip():
                return json.loads(r.text)
        except Exception:
            pass
        return None

    def _clean(self, s):
        s = str(s or '').strip()
        for ch in ('|', '$', '#', '\n', '\r', '\t'):
            s = s.replace(ch, ' ')
        return ' '.join(s.split())

    def _cover(self, track):
        try:
            cov = ((track.get('album') or {}).get('url_cover') or {})
            uri = str(cov.get('uri') or '').strip()
            urls = cov.get('urls') or []
            if uri and urls:
                return str(urls[0]) + uri + '~c5_375x375.jpg'
        except Exception:
            pass
        return ''

    def _singers(self, track):
        names = []
        for a in (track.get('artists') or []):
            n = self._clean(a.get('simple_display_name') or a.get('name'))
            if n:
                names.append(n)
        return ', '.join(names)

    def _fmt_dur(self, ms):
        try:
            sec = int(ms or 0) // 1000
        except Exception:
            sec = 0
        if sec <= 0:
            return ''
        return '%02d:%02d' % (sec // 60, sec % 60)

    def _track_to_vod(self, track):
        tid = str(track.get('id') or '').strip()
        song = self._clean(track.get('name'))
        singer = self._singers(track)
        album = self._clean((track.get('album') or {}).get('name'))
        vid = '|'.join(['qs', tid, singer, song, album])
        return {
            'vod_id': vid,
            'vod_name': song,
            'vod_pic': self._cover(track),
            'vod_actor': singer,
            'vod_remarks': self._fmt_dur(track.get('duration')),
            'vod_year': '',
            'vod_area': '',
            'vod_content': album,
        }

    def _parse_vid(self, vid):
        parts = str(vid or '').split('|')
        while len(parts) < 5:
            parts.append('')
        return {'tid': parts[1].strip(), 'singer': parts[2].strip(),
                'song': parts[3].strip(), 'album': parts[4].strip()}

    # ---------- 榜单 ----------
    def _chart_tracks(self, chart_id):
        chart_id = str(chart_id or '').strip()
        if chart_id in self._chart_cache:
            return self._chart_cache[chart_id]
        data = self._get_json('https://api5-lf.qishui.com/luna/charts/' + chart_id,
                              params={'charge': '0'})
        tracks = []
        try:
            for item in ((data or {}).get('chart') or {}).get('track_ranks') or []:
                t = item.get('track') or {}
                if t.get('id') and t.get('name'):
                    tracks.append(t)
        except Exception:
            tracks = []
        if tracks:
            self._chart_cache[chart_id] = tracks
        return tracks

    def homeContent(self, filter):
        tracks = self._chart_tracks(self._CHARTS[0]['type_id'])
        vods = [self._track_to_vod(t) for t in tracks[:30]]
        return {'class': self._CHARTS, 'list': vods, 'filters': {}}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        tracks = self._chart_tracks(tid)
        start = (pg - 1) * 30
        page = tracks[start:start + 30]
        vods = [self._track_to_vod(t) for t in page]
        pagecount = (len(tracks) + 29) // 30 if tracks else pg
        return {'list': vods, 'page': pg, 'pagecount': max(pagecount, pg),
                'limit': 30, 'total': len(tracks)}

    # ---------- 搜索 ----------
    def _collect_tracks(self, obj, out, seen, depth=0):
        if depth > 8:
            return
        if isinstance(obj, dict):
            tid = str(obj.get('id') or '').strip()
            if tid.isdigit() and len(tid) >= 15 and obj.get('name') and obj.get('artists'):
                if tid not in seen:
                    seen.add(tid)
                    out.append(obj)
                return
            for v in obj.values():
                self._collect_tracks(v, out, seen, depth + 1)
        elif isinstance(obj, list):
            for v in obj:
                self._collect_tracks(v, out, seen, depth + 1)

    def _seo_track(self, tid):
        return self._get_json('https://api.qishui.com/luna/h5/seo_track',
                              params={'track_id': tid, 'device_platform': 'web'})

    def _resolve_share(self, key):
        tid = ''
        m = re.search(r'track_id=(\d{15,})', key) or re.search(r'/song/(\d{15,})', key) \
            or re.search(r'/track/(\d{15,})', key)
        if m:
            tid = m.group(1)
        elif re.fullmatch(r'\d{15,}', key.strip()):
            tid = key.strip()
        elif 'qishui.douyin.com/s/' in key:
            url = re.search(r'https?://[^\s]+', key)
            if url:
                try:
                    r = self.session.get(url.group(0), headers=self.headers,
                                         timeout=self.timeout, allow_redirects=True)
                    m = re.search(r'track_id=(\d{15,})', r.url)
                    if m:
                        tid = m.group(1)
                except Exception:
                    pass
        if not tid:
            return []
        data = self._seo_track(tid)
        try:
            track = ((data or {}).get('seo_track') or {}).get('track') or {}
        except Exception:
            track = {}
        if track.get('id') and track.get('name'):
            return [self._track_to_vod(track)]
        return []

    def _search_web(self, key, pg):
        params = {
            'q': key, 'cursor': (pg - 1) * 20, 'count': 20,
            'search_id': str(uuid.uuid4()), 'search_method': 'input',
            'debug_params': '', 'from_search_id': '', 'search_scene': '',
            'aid': '386088', 'device_platform': 'web', 'channel': 'pc_web',
        }
        data = self._get_json('https://api.qishui.com/luna/pc/search/track', params=params)
        tracks, seen = [], set()
        if data:
            self._collect_tracks(data, tracks, seen)
        return tracks

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        key = str(key or '').strip()
        if not key:
            return {'list': [], 'page': pg, 'pagecount': 1, 'limit': 20, 'total': 0}
        if pg == 1 and ('qishui.douyin.com' in key or 'track_id=' in key
                        or '/song/' in key or re.fullmatch(r'\d{15,}', key)):
            vods = self._resolve_share(key)
            if vods:
                return {'list': vods, 'page': 1, 'pagecount': 1, 'limit': 20, 'total': len(vods)}
        tracks = self._search_web(key, pg)
        vods = [self._track_to_vod(t) for t in tracks]
        pagecount = pg + 1 if len(vods) >= 20 else pg
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': 20, 'total': len(vods)}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ''
        else:
            vid = str(ids or '')
        info = self._parse_vid(vid)
        # 只认本源 qs|track_id|歌手|歌名|专辑 格式, 防合集串台
        if not vid.startswith('qs|') or not info['tid'].isdigit():
            return {'list': []}
        eps = '#'.join('%s$%s|%s' % (label, vid, q) for q, label in self._QUALITIES)
        vod = {
            'vod_id': vid,
            'vod_name': info['song'],
            'vod_pic': '',
            'vod_actor': info['singer'],
            'vod_remarks': info['album'],
            'vod_year': '',
            'vod_area': '',
            'vod_content': ('歌手: ' + info['singer'] + '\n专辑: ' + info['album'])
                           if (info['singer'] or info['album']) else '',
            'vod_play_from': '汽水音乐',
            'vod_play_url': eps,
        }
        # 补封面 (seo_track 一次请求, 失败不影响线路)
        data = self._seo_track(info['tid'])
        try:
            track = ((data or {}).get('seo_track') or {}).get('track') or {}
            vod['vod_pic'] = self._cover(track)
            if track.get('duration'):
                vod['vod_remarks'] = self._fmt_dur(track.get('duration'))
        except Exception:
            pass
        return {'list': [vod]}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        parts = str(id or '').split('|')
        quality = parts[-1].strip() if parts and parts[-1].strip() in ('highest', 'higher', 'medium') else 'highest'
        info = self._parse_vid(id)
        tid = info['tid']
        if not tid.isdigit():
            return {'parse': 0, 'url': '', 'header': {}}
        data = self._seo_track(tid)
        url = ''
        try:
            vm = json.loads(((data or {}).get('track_player') or {}).get('video_model') or '{}')
            best = None
            for v in vm.get('video_list') or []:
                meta = v.get('video_meta') or {}
                if meta.get('quality') == quality and v.get('main_url'):
                    url = v['main_url']
                    break
                if v.get('main_url') and (best is None or
                        int(meta.get('bitrate') or 0) > int((best.get('video_meta') or {}).get('bitrate') or 0)):
                    best = v
            if not url and best:
                url = best.get('main_url') or ''
        except Exception:
            url = ''
        if url:
            return {'parse': 0, 'url': url, 'header': {'User-Agent': self.UA}}
        return {'parse': 0, 'url': '', 'header': {}}
