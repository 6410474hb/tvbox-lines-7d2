# -*- coding: utf-8 -*-
# Stripchat — TVBox py 源（直播 cam 站）
# 站点结构（实测 2026-10-24）:
#   列表: GET /api/front/models?limit=60&offset={n}&primaryTag={girls|men|couples|trans}
#         标签过滤加 &filterGroupTags=[["<tagId>"]]（URL 编码），真分页零重叠；
#         filteredCount 给过滤后总数（站方上限 1000），limit 上限 90。
#   卡片: username / previewUrlThumbSmall（WebP 真图，魔数已验）/ viewersCount。
#   详情: 免抓——vod_id 打包 username|streamName，detail 直接组装。
#   播放: 主清单 https://edge-hls.doppiocdn.media/hls/{streamName}/master/
#         {streamName}_auto.m3u8 → 取变体（source/480p/240p）→ 变体 URL
#         追加 &pkey=<播放器常量> 才是真直播媒体清单；不带 pkey 时 CDN
#         只回 24 秒广告环（#EXT-X-MOUFLON-ADVERT + ENDLIST），源内探活
#         按「含 #EXTM3U 且无 ADVERT/ENDLIST」判定，假流不下发。
#         pkey 是站方 MMP 播放器（mmp.doppiocdn.com/player/mmp/<版本>/
#         main.js）里写死的常量，版本轮换时源内自动重抓 main.js 刷新。
#         分片为 fMP4（.mp4），免令牌可取。
#   搜索: 站方搜索走独立服务、列表接口无搜索参数（search= 实测被忽略），
#         分类为 2026-10-24 实测内置表，复测时确认是否为最新全集；
#         源内在四分区各前 90 个热门样本里按用户名本地过滤（pagecount=1）。

import re
import ssl
import time
import json
import gzip
import urllib.request
import urllib.parse
import http.client
from http.cookiejar import CookieJar

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):

    # (type_id, 名称)：g:=分区（primaryTag），t:=标签（filterGroupTags，
    # primaryTag 固定 girls——标签目录以女生区为准，站方同此组织）
    CATS = [
        ('g:girls', '女生'), ('g:men', '男生'), ('g:couples', '情侣'),
        ('g:trans', '跨性别'),
        ('t:tagLanguageChinese', '中文主播'), ('t:autoTagNew', '新主播'),
        ('t:ethnicityAsian', '亚洲'), ('t:ethnicityLatino', '拉丁'),
        ('t:ethnicityEbony', '黑人'), ('t:ethnicityWhite', '白人'),
        ('t:ethnicityIndian', '印度'), ('t:ethnicityMiddleEastern', '中东'),
        ('t:ageMilf', '熟女'), ('t:ageMature', '成熟'),
        ('t:ageYoung', '年轻'), ('t:ageTeen', '青年'),
        ('t:bodyTypePetite', '娇小'), ('t:bodyTypeAthletic', '运动型'),
        ('t:bodyTypeCurvy', '丰满'), ('t:bodyTypeBBW', '大码'),
        ('t:hairColorBlonde', '金发'), ('t:specificsBigTits', '巨乳'),
        ('t:specificsBigAss', '巨臀'), ('t:specificSmallTits', '小胸'),
        ('t:subcultureBdsm', 'BDSM'), ('t:groupShow', '群秀'),
        ('t:autoTagVr', 'VR直播'), ('t:doPublicPlace', '户外'),
        ('t:mobile', '手机播'),
    ]

    PAGE_SIZE = 60
    # MMP 播放器 v2.14.0 的 pkey 常量（失效时源内按版本号自动刷新）
    _PKEY = 'B0p93vi8Uj6AYyZb'

    def __init__(self):
        self.site_url = 'https://zh.stripchat.com'
        self.api = 'https://zh.stripchat.com/api/front/models'
        self.headers = {
            'User-Agent': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                           'AppleWebKit/537.36 (KHTML, like Gecko) '
                           'Chrome/131.0.0.0 Safari/537.36'),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
        }
        self.cookie_jar = CookieJar()
        self.opener = self._build_opener()
        # 节流：接口限流保护，非全局无意义延时；命中限流时另走递增重试。
        self._throttle = 0.4
        self._last_req = 0.0

    def _build_opener(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx),
            urllib.request.HTTPCookieProcessor(self.cookie_jar))

    def init(self, extend=''):
        try:
            cfg = json.loads(extend) if isinstance(extend, str) and extend else extend
            if isinstance(cfg, dict) and cfg.get('pkey'):
                self._PKEY = str(cfg['pkey'])
        except Exception:
            pass
        return True

    def getName(self):
        return 'Stripchat'

    # ---------- 网络层 ----------
    def _fetch(self, url, referer=None, timeout=14):
        headers = dict(self.headers)
        if referer:
            headers['Referer'] = referer
        gap = time.time() - self._last_req
        if gap < self._throttle:
            time.sleep(self._throttle - gap)
        self._last_req = time.time()
        for i in range(3):
            try:
                req = urllib.request.Request(url, headers=headers)
                with self.opener.open(req, timeout=timeout) as resp:
                    raw = resp.read()
                    if (resp.headers.get('Content-Encoding') or '') == 'gzip':
                        try:
                            raw = gzip.decompress(raw)
                        except Exception:
                            pass
                    if not raw:
                        raise IOError('empty')
                    return raw.decode('utf-8', errors='ignore')
            except http.client.IncompleteRead:
                # 代理链路偶发截断：半截响应不能当成功（JSON 会断尾），重试
                time.sleep(0.5 * (i + 1))
            except Exception:
                time.sleep(0.5 * (i + 1))
        return ''

    def _fetch_json(self, url, referer=None):
        # 解析失败（多为截断）就重取，绝不把半截 JSON 当空结果
        for _ in range(3):
            text = self._fetch(url, referer=referer or (self.site_url + '/'))
            if not text:
                continue
            try:
                data = json.loads(text)
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
        return {}

    # ---------- 列表 ----------
    def _api_url(self, tid, page):
        offset = (page - 1) * self.PAGE_SIZE
        if tid.startswith('t:'):
            fgt = urllib.parse.quote('[["%s"]]' % tid[2:])
            return ('%s?limit=%d&offset=%d&primaryTag=girls&filterGroupTags=%s'
                    % (self.api, self.PAGE_SIZE, offset, fgt))
        primary = tid[2:] if tid.startswith('g:') else 'girls'
        return ('%s?limit=%d&offset=%d&primaryTag=%s'
                % (self.api, self.PAGE_SIZE, offset, primary))

    def _to_card(self, m):
        name = str(m.get('username') or '')
        if not name:
            return None
        remarks = []
        if m.get('isHd'):
            remarks.append('HD')
        vc = m.get('viewersCount')
        if isinstance(vc, int):
            remarks.append('%d人在看' % vc)
        if str(m.get('status') or '') not in ('', 'public'):
            remarks.append(str(m.get('status')))
        return {
            'vod_id': '%s|%s' % (name, m.get('streamName') or m.get('id') or ''),
            'vod_name': name,
            'vod_pic': str(m.get('previewUrlThumbSmall') or m.get('avatarUrl') or ''),
            'vod_remarks': ' '.join(remarks),
        }

    def _list_page(self, tid, page):
        data = self._fetch_json(self._api_url(tid, page))
        cards = []
        for m in data.get('models') or []:
            if not isinstance(m, dict) or not m.get('isLive', True):
                continue
            card = self._to_card(m)
            if card:
                cards.append(card)
        total = data.get('filteredCount') or 0
        pagecount = 1
        if total:
            pagecount = max(1, -(-int(total) // self.PAGE_SIZE))
        # 2026-10-27 更新：连同接口总数一起返回，categoryContent 不再
        # 用当页条数冒充总数。
        return cards, pagecount, int(total)

    # ---------- 六接口 ----------
    def homeContent(self, filter=True):
        return {
            'class': [{'type_id': tid, 'type_name': name}
                      for tid, name in self.CATS],
            'filters': {},
            'list': [],
        }

    def homeVideoContent(self):
        cards, _, _ = self._list_page('g:girls', 1)
        return {'list': cards}

    def categoryContent(self, tid, pg, filter=True, extend=None):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or 'g:girls')
        cards, pagecount, total = self._list_page(tid, page)
        return {
            'list': cards,
            'page': page,
            'pagecount': max(pagecount, page),
            'limit': len(cards),
            'total': total,
        }

    def detailContent(self, ids):
        raw = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids or '')
        name, _, sid = raw.partition('|')
        if not name:
            return {'list': []}
        vod = {
            'vod_id': raw,
            'vod_name': name,
            'vod_pic': '',
            'vod_content': 'Stripchat 直播间：%s（在线直播，点播即看）' % name,
            'vod_play_from': 'Stripchat',
            'vod_play_url': '直播$%s' % raw,
        }
        if sid.isdigit():
            data = self._fetch_json(
                'https://zh.stripchat.com/api/front/models/%s' % sid,
                referer='%s/%s' % (self.site_url, name))
            if data.get('username'):
                vod['vod_pic'] = str(data.get('previewUrlThumbSmall')
                                     or data.get('avatarUrl') or '')
        return {'list': [vod]}

    # ---------- 播放（Mouflon pkey） ----------
    def _probe_live(self, url, referer):
        text = self._fetch(url, referer=referer, timeout=10)
        if not text.lstrip().startswith('#EXTM3U'):
            return False
        # 广告环特征：带 MOUFLON-ADVERT 且以 ENDLIST 收尾的 24 秒循环
        if 'MOUFLON-ADVERT' in text or '#EXT-X-ENDLIST' in text:
            return False
        return True

    def _refresh_pkey(self):
        home = self._fetch(self.site_url + '/', timeout=14)
        vm = re.search(r'"mmpVersion":"(v[\d.]+)"', home or '')
        if not vm:
            return ''
        js = self._fetch('https://mmp.doppiocdn.com/player/mmp/%s/main.js'
                         % vm.group(1), timeout=20)
        km = re.search(r'set\("pkey","([^"]+)"\)', js or '')
        return km.group(1) if km else ''

    def playerContent(self, flag, id, vipFlags=None):
        raw = str(id or '')
        name, _, sid = raw.partition('|')
        header = {'User-Agent': self.headers['User-Agent'],
                  'Referer': '%s/%s' % (self.site_url, name)}
        room = '%s/%s' % (self.site_url, name)
        if not sid:
            return {'parse': 1, 'jx': 0, 'url': room, 'header': header}
        master = ('https://edge-hls.doppiocdn.media/hls/%s/master/%s_auto.m3u8'
                  % (sid, sid))
        text = self._fetch(master, referer=room)
        variants = []
        lines = (text or '').splitlines()
        for i, ln in enumerate(lines):
            if ln.startswith('#EXT-X-STREAM-INF'):
                nm = re.search(r'NAME="([^"]+)"', ln)
                for j in range(i + 1, len(lines)):
                    if lines[j].startswith('http'):
                        variants.append((nm.group(1) if nm else '', lines[j]))
                        break
        order = {'source': 0, '480p': 1, '240p': 2}
        variants.sort(key=lambda x: order.get(x[0], 9))
        candidates = [u for _, u in variants] or [
            'https://edge-hls.doppiocdn.media/hls/%s/master/%s_240p.m3u8'
            % (sid, sid)]
        for attempt in range(2):
            for u in candidates:
                sep = '&' if '?' in u else '?'
                live_url = '%s%spkey=%s' % (u, sep, self._PKEY)
                if self._probe_live(live_url, room):
                    return {'parse': 0, 'jx': 0, 'url': live_url,
                            'header': header}
            if attempt == 0:
                fresh = self._refresh_pkey()
                if fresh and fresh != self._PKEY:
                    self._PKEY = fresh
                    text = self._fetch(master, referer=room)
                    continue
                break
        # 流没拿到（主播下播 / 令牌轮换未跟上）：退房间页让壳解析
        return {'parse': 1, 'jx': 0, 'url': room, 'header': header}

    def searchContent(self, key, quick=None, pg='1'):  # 四分区各前 90 条热门样本本地过滤，只回第一页，非全站搜索
        result = {'list': [], 'page': 1, 'pagecount': 1, 'limit': 0, 'total': 0}
        kw = str(key or '').strip().lower()
        if not kw:
            return result
        seen = set()
        for primary in ('girls', 'men', 'couples', 'trans'):
            url = ('%s?limit=90&offset=0&primaryTag=%s' % (self.api, primary))
            data = self._fetch_json(url)
            for m in data.get('models') or []:
                if not isinstance(m, dict):
                    continue
                uname = str(m.get('username') or '')
                if kw in uname.lower() and uname not in seen:
                    seen.add(uname)
                    card = self._to_card(m)
                    if card:
                        result['list'].append(card)
        result['limit'] = result['total'] = len(result['list'])
        return result

    # ---------- 其它 ----------
    def localProxy(self, params):
        try:
            if isinstance(params, dict) and params.get('type') == 'pic':
                url = params.get('url', '')
                if url:
                    req = urllib.request.Request(
                        url, headers={'User-Agent': self.headers['User-Agent'],
                                      'Referer': self.site_url + '/'})
                    with self.opener.open(req, timeout=12) as resp:
                        raw = resp.read()
                    if raw[:4] == b'RIFF':
                        return [200, 'image/webp', raw]
                    if raw[:2] == b'\xff\xd8':
                        return [200, 'image/jpeg', raw]
                    if raw[:4] == b'\x89PNG':
                        return [200, 'image/png', raw]
                    return [200, 'image/jpeg', raw]
        except Exception:
            pass
        return [404, 'text/plain', b'']

    def isVideoFormat(self, url):
        return bool(re.search(r'\.(m3u8|mp4|m4v|ts)(\?|$)', str(url or ''), re.I))

    def manualVideoCheck(self):
        return False
