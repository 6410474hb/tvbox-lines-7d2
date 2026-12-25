# coding: utf-8
# 爱美剧 aimeiju4.com 影视仓 / TVBox / OK影视 Python 源
# MacCMS 内核 + 自研 amj-v3 主题：列表用 film-card 卡片，详情页一次性给出全部线路与选集，
# 播放页 script#amj-player-data 给出 encrypt=0 直链 m3u8；encrypt=4 为私有授权令牌，需服务端 /amj-play.php 换取真链。

import sys
import re
import json
import time
import html
import base64
import random
import urllib.parse
import urllib.request
import ssl
import gzip
import io

sys.path.append('..')

# OK影视能否加载的唯一硬条件：必须继承 base.spider.Spider
try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object

try:
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
except Exception:
    requests = None


class Spider(BaseSpider):
    def __init__(self):
        self.home = 'https://aimeiju4.com'
        self.play_api = self.home + '/amj-play.php'
        UA = ('Mozilla/5.0 (Linux; Android 14; AGT-AN00) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36')
        self.header = {
            'User-Agent': UA,
            # 站点经 Cloudflare 会优先下发 zstd，requests/urllib 解不了，只声明 gzip；
            # 且请求头越精简越不容易被 CF 的缓存变体命中。
            'Accept-Encoding': 'gzip',
        }
        # 分类：tid -> 名称
        self.classes = [
            ('1', '电影'),
            ('2', '连续剧'),
            ('126', '短剧'),
            ('4', '动漫'),
            ('3', '综艺'),
        ]
        self.today_tid = 'today'
        self.hosts = ['https://aimeiju4.com', 'https://www.aimeiju4.com', 'https://aimeiju.org']
        self._html_cache = {}     # url -> (ts, text)
        self._filter_cache = {}   # tid -> (ts, filters)
        self._play_cache = {}     # play_url -> (ts, {url,from,encrypt})
        self._detail_cache = {}   # vid -> (ts, detail_dict)
        self.session = None
        if requests:
            self.session = requests.Session()
            self.session.headers.update(self.header)
            self.session.verify = False
        try:
            BaseSpider.__init__(self)
        except Exception:
            pass

    # ---------------------------------------------------------------- 基础
    def init(self, extend=''):
        try:
            BaseSpider.init(self, extend)
        except Exception:
            pass
        return

    def getName(self):
        return '爱美剧'

    def isVideoFormat(self, url):
        if not url:
            return False
        return '.m3u8' in url or '.mp4' in url or url.startswith('http')

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            if self.session:
                self.session.close()
        except Exception:
            pass

    # ---------------------------------------------------------------- 网络
    def _is_zstd(self, raw):
        return raw[:4] == b'\x28\xb5\x2f\xfd'

    def _decode(self, raw):
        try:
            if raw[:2] == b'\x1f\x8b':
                raw = gzip.decompress(raw)
        except Exception:
            pass
        try:
            return raw.decode('utf-8', 'ignore')
        except Exception:
            return ''

    def _req_once(self, url, hdr, data, timeout):
        if self.session:
            try:
                if data is None:
                    r = self.session.get(url, headers=hdr, timeout=timeout, allow_redirects=True)
                else:
                    r = self.session.post(url, data=data, headers=hdr, timeout=timeout,
                                          allow_redirects=True)
                if r.status_code >= 400:
                    return ''
                raw = r.content or b''
                if self._is_zstd(raw):
                    return ''          # 结算为 zstd 时标记失败，触发换编码重试
                return r.text
            except Exception:
                return ''
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ctx),
            urllib.request.HTTPRedirectHandler(),
        )
        try:
            req = urllib.request.Request(url, data=data, headers=hdr)
            resp = opener.open(req, timeout=timeout)
            raw = resp.read()
            if self._is_zstd(raw):
                return ''
            return self._decode(raw)
        except Exception:
            return ''

    def _bust(self, url):
        """Cloudflare 会把 zstd 变体以 HIT 形式缓存下来，requests/urllib 解不了；
        追加随机参数让 CF 走 DYNAMIC 回源，稳定拿到 gzip 明文。"""
        if 'amj-play.php' in url:
            return url
        sep = '&' if '?' in url else '?'
        return url + sep + '_r=%d' % random.randint(100000, 999999)

    def _req(self, url, referer=None, data=None, timeout=15):
        base = dict(self.header)
        if referer:
            base['Referer'] = referer
        else:
            base['Referer'] = self.home + '/'
        if data is not None:
            base['Content-Type'] = 'application/x-www-form-urlencoded; charset=UTF-8'
            base['X-Requested-With'] = 'XMLHttpRequest'
        # 主域偶发只给 zstd / 连接重置，依次换 www 与 org 镜像域重试
        for rnd in range(2):
            for host in self.hosts:
                target = url
                for h in self.hosts:
                    if url.startswith(h):
                        target = host + url[len(h):]
                        break
                hdr = dict(base)
                hdr['Accept-Encoding'] = 'gzip'
                text = self._req_once(self._bust(target), hdr, data, timeout)
                if text:
                    return text
                time.sleep(0.15 + random.random() * 0.15)
        return ''

    def _get(self, url, referer=None, ttl=180):
        now = time.time()
        hit = self._html_cache.get(url)
        if hit and now - hit[0] < ttl:
            return hit[1]
        text = self._req(url, referer=referer)
        if text:
            if len(self._html_cache) > 60:
                self._html_cache.clear()
            self._html_cache[url] = (now, text)
        return text

    def _post_json(self, url, data, referer=None):
        text = self._req(url, referer=referer, data=data)
        if not text:
            return {}
        text = text.strip()
        try:
            obj = json.loads(text)
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    # ---------------------------------------------------------------- 工具
    def _full(self, u):
        if not u:
            return ''
        u = html.unescape(u)
        if u.startswith('mac://'):
            u = 'https://' + u[6:]
        if u.startswith('//'):
            u = 'https:' + u
        if u.startswith('/'):
            u = self.home + u
        return u

    def _pic(self, u):
        u = self._full(u)
        if not u:
            return ''
        # 百度图床代理地址中的 &amp; 已由 html.unescape 还原
        return u

    def _txt(self, s):
        if not s:
            return ''
        s = re.sub(r'<[^>]+>', '', s)
        s = html.unescape(s)
        s = s.replace('\u00a0', ' ').replace('&nbsp;', ' ')
        return re.sub(r'\s+', ' ', s).strip()

    def _q(self, v):
        return urllib.parse.quote(str(v), safe='')

    # ---------------------------------------------------------------- 路径构造
    # /vodshow/{tid}-{area}-{by}-{class}-{lang}----{pg}---{year}.html
    def _list_url(self, tid, pg, extend):
        extend = extend or {}
        area = extend.get('area', '') or ''
        by = extend.get('by', '') or ''
        cls = extend.get('class', '') or ''
        lang = extend.get('lang', '') or ''
        year = extend.get('year', '') or ''
        parts = [str(tid), area, by, cls, lang, '', '', '', str(pg), '', '', year]
        path = '-'.join([self._q(p) if i in (1, 2, 3, 4, 11) and p else p for i, p in enumerate(parts)])
        return '%s/vodshow/%s.html' % (self.home, path)

    def _today_url(self, pg):
        if int(pg) <= 1:
            return self.home + '/label/today.html'
        return '%s/label/today/page/%s.html' % (self.home, pg)

    # ---------------------------------------------------------------- 卡片解析
    def _cards(self, text):
        out = []
        if not text:
            return out
        blocks = re.findall(r'<article class="film-card".*?</article>', text, re.S)
        if not blocks:
            blocks = re.findall(r'<article[^>]*class="[^"]*film-card[^"]*".*?</article>', text, re.S)
        for b in blocks:
            m = re.search(r'href="(/voddetail/(\d+)\.html)"', b)
            if not m:
                continue
            vid = m.group(2)
            pic = ''
            pm = re.search(r'<img[^>]+src="([^"]+)"', b)
            if pm:
                pic = self._pic(pm.group(1))
            name = ''
            nm = re.search(r'<h3[^>]*>\s*<a[^>]*>(.*?)</a>', b, re.S)
            if nm:
                name = self._txt(nm.group(1))
            if not name:
                am = re.search(r'aria-label="查看(.*?)详情"', b)
                if am:
                    name = self._txt(am.group(1))
            remarks = ''
            sm = re.search(r'<span class="film-state">(.*?)</span>', b)
            if sm:
                remarks = self._txt(sm.group(1))
            content = ''
            cm = re.search(r'<p>(.*?)</p>', b, re.S)
            if cm:
                content = self._txt(cm.group(1))
            out.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': pic,
                'vod_remarks': remarks,
                'vod_content': content,
            })
        # 去重保序
        seen = set()
        res = []
        for v in out:
            if v['vod_id'] in seen:
                continue
            seen.add(v['vod_id'])
            res.append(v)
        return res

    # ---------------------------------------------------------------- 首页
    def homeContent(self, filter):
        result = {'class': [], 'filters': {}, 'list': []}
        for tid, name in self.classes:
            result['class'].append({'type_id': tid, 'type_name': name})
        result['class'].append({'type_id': self.today_tid, 'type_name': '今日更新'})

        for tid, _ in self.classes:
            filters = self._filters(tid)
            if filters:
                result['filters'][tid] = filters

        home = self._get(self.home + '/', ttl=600)
        result['list'] = self._cards(home)
        return result

    def _filters(self, tid):
        now = time.time()
        hit = self._filter_cache.get(tid)
        if hit and now - hit[0] < 3600:
            return hit[1]
        text = self._get('%s/vodshow/%s-----------.html' % (self.home, tid), ttl=900)
        if not text:
            return []
        i = text.find('pk-filters')
        if i < 0:
            return []
        j = text.find('</section>', i)
        seg = text[i:j if j > 0 else len(text)]
        rows = seg.split('pk-filter-row')[1:]
        mapping = [
            ('剧情', 'class'), ('类型', 'class'), ('地区', 'area'),
            ('年份', 'year'), ('语言', 'lang'), ('排序', 'by'),
        ]
        filters = []
        for row in rows:
            lm = re.search(r'pk-filter-label">([^<]+)<', row)
            if not lm:
                continue
            label = self._txt(lm.group(1))
            key = None
            for k, v in mapping:
                if label == k:
                    key = v
                    break
            if not key:
                continue
            opts = []
            for href, name in re.findall(r'href="(/vodshow/[^"]+\.html)".*?>(.*?)</a>', row, re.S):
                n = self._txt(name)
                if not n:
                    continue
                path = re.search(r'/vodshow/(.*)\.html', href)
                val = ''
                if path:
                    segs = path.group(1).split('-')
                    # 找到该行变化的那一段（tid 之后为空，只有本项有值）
                    for k, v in enumerate(segs):
                        if k == 0:
                            continue
                        if v:
                            val = urllib.parse.unquote(v)
                            break
                opts.append({'n': n, 'v': val})
            if len(opts) <= 1:
                continue
            filters.append({'key': key, 'name': label, 'value': opts})
        self._filter_cache[tid] = (now, filters)
        return filters

    # ---------------------------------------------------------------- 分类
    def categoryContent(self, tid, pg, filter, extend):
        result = {'list': [], 'page': int(pg), 'pagecount': 1, 'limit': 36, 'total': 0}
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if str(tid) == self.today_tid:
            url = self._today_url(pg)
        else:
            url = self._list_url(tid, pg, extend if isinstance(extend, dict) else {})
        text = self._get(url)
        vlist = self._cards(text)
        result['list'] = vlist
        total = 0
        last = self._last_page(text)
        if last:
            total = last
        elif vlist:
            total = pg
        result['pagecount'] = total if total >= pg else pg
        result['total'] = result['pagecount'] * 36
        return result

    def _page_of(self, u):
        u = (u or '').strip()
        m = re.search(r'/label/today/page/(\d+)\.html', u)
        if m:
            return int(m.group(1))
        m = re.search(r'/vodshow/(.*)\.html', u)
        if m:
            segs = m.group(1).split('-')
            if len(segs) > 8 and segs[8].strip().isdigit():
                return int(segs[8])
        m = re.search(r'/vodsearch/(.*)\.html', u)
        if m:
            segs = m.group(1).split('-')
            for k, v in enumerate(segs):
                if k >= 9 and v.strip().isdigit():
                    return int(v)
        return 0

    def _last_page(self, text):
        if not text:
            return 0
        m = re.search(r'href="([^"]*)"[^>]*class="page-link page-next"[^>]*>尾页', text)
        if not m:
            m = re.search(r'<a[^>]*class="page-link page-next"[^>]*href="([^"]*)"[^>]*>尾页', text)
        if not m:
            return 0
        return self._page_of(m.group(1))

    # ---------------------------------------------------------------- 详情
    def detailContent(self, ids):
        vid = str(ids[0]) if isinstance(ids, list) and ids else str(ids)
        vid = re.sub(r'\D', '', vid) or vid
        cache = self._detail_cache.get(vid)
        if cache and time.time() - cache[0] < 600:
            return {'list': [cache[1]]}
        text = self._get('%s/voddetail/%s.html' % (self.home, vid), ttl=300)
        if not text:
            return {'list': []}
        vo = self._parse_detail(text, vid)
        if not vo:
            return {'list': []}
        self._detail_cache[vid] = (time.time(), vo)
        return {'list': [vo]}

    def _parse_detail(self, text, vid):
        vo = {'vod_id': str(vid), 'vod_name': '', 'vod_pic': '', 'vod_year': '',
              'vod_area': '', 'vod_remarks': '', 'vod_actor': '', 'vod_director': '',
              'vod_content': '', 'vod_play_from': '', 'vod_play_url': ''}
        nm = re.search(r'<div class="pk-detail-heading">\s*<h1>(.*?)</h1>', text, re.S)
        if nm:
            vo['vod_name'] = self._txt(nm.group(1))
        pm = re.search(r'<img class="pk-detail-poster"[^>]+src="([^"]+)"', text)
        if pm:
            vo['vod_pic'] = self._pic(pm.group(1))
        if not vo['vod_pic']:
            pm = re.search(r'<script id="amj-player-data"[^>]*>[^<]*"vod_pic":"(.*?)"', text)
            if pm:
                vo['vod_pic'] = self._pic(pm.group(1).replace('\\/', '/'))
        mm = re.search(r'<div class="pk-meta">(.*?)</div>', text, re.S)
        if mm:
            seg = mm.group(1)
            links = re.findall(r'<a[^>]*>(.*?)</a>', seg, re.S)
            spans = re.findall(r'<span[^>]*>(.*?)</span>', seg, re.S)
            vals = [self._txt(x) for x in links + spans if self._txt(x)]
            if vals:
                vo['vod_year'] = vals[0]
            if len(vals) > 1:
                vo['vod_area'] = vals[1]
            if len(vals) > 2:
                vo['vod_remarks'] = vals[2] if not vo['vod_remarks'] else vo['vod_remarks']
        sm = re.search(r'<div class="pk-synopsis">(.*?)</div>', text, re.S)
        if sm:
            vo['vod_content'] = self._txt(sm.group(1))

        # dl 内 dt/dd 成对，按 dt 文本取值（无固定位置，禁止按下标）
        pairs = re.findall(r'<dt>(.*?)</dt>\s*<dd>(.*?)</dd>', text, re.S)
        for k, v in pairs:
            k = self._txt(k)
            val = self._txt(v)
            if not k or not val:
                continue
            if k in ('导演', '導演'):
                vo['vod_director'] = val
            elif k in ('主演', '演员', '演員'):
                vo['vod_actor'] = val
            elif k in ('状态', '狀態'):
                vo['vod_remarks'] = val
            elif k in ('上映', '首播'):
                if not vo['vod_year']:
                    vo['vod_year'] = val[:4]

        froms, urls = self._parse_playlist(text, vid)
        vo['vod_play_from'] = '$$$'.join(froms)
        vo['vod_play_url'] = '$$$'.join(urls)
        return vo

    def _parse_playlist(self, text, vid):
        froms, urls = [], []
        # 全量线路表：dialog 内的 amj-source-options
        di = text.find('amj-source-dialog')
        seg = text[di:] if di > 0 else text
        end = seg.find('</dialog>')
        if end > 0:
            seg = seg[:end]
        srcs = []
        seen = set()
        for sid, name in re.findall(r'data-source-sid="(\d+)"[^>]*data-source-name="([^"]*)"', seg, re.S):
            if sid in seen:
                continue
            seen.add(sid)
            srcs.append((sid, self._txt(name) or ('线路' + sid)))
        if not srcs:
            for sid, name in re.findall(r'data-source-sid="(\d+)"[^>]*data-source-name="([^"]*)"', text, re.S):
                if sid in seen:
                    continue
                seen.add(sid)
                srcs.append((sid, self._txt(name) or ('线路' + sid)))
        if not srcs:
            return froms, urls

        panels = {}
        for sid, name in srcs:
            marker = 'data-pk-source-panel="%s"' % sid
            pi = text.find(marker)
            if pi < 0:
                continue
            nxt = text.find('data-pk-source-panel="', pi + len(marker))
            block = text[pi:nxt] if nxt > 0 else text[pi:]
            eps = []
            for href, epname in re.findall(
                    r'class="module-play-list-link"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S):
                ep = self._txt(epname) or ('第%d集' % (len(eps) + 1))
                eps.append('%s$%s' % (ep.replace('$', ''), self._full(href)))
            if eps:
                panels[sid] = '$'.join(eps)
        for sid, name in srcs:
            if sid in panels:
                froms.append(name)
                urls.append(panels[sid])
        return froms, urls

    # ---------------------------------------------------------------- 搜索
    def searchContent(self, key, quick, pg='1'):
        return self.searchContentPage(key, False, str(pg))

    def searchContentPage(self, key, quick, pg='1'):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        url = '%s/vodsearch/%s----------%d---.html' % (self.home, self._q(key), pg)
        text = self._get(url, ttl=300)
        vlist = self._cards(text)
        if not vlist:
            # 兜底：经典查询参数形式
            url2 = '%s/vodsearch/-------------.html?wd=%s' % (self.home, self._q(key))
            vlist = self._cards(self._get(url2, ttl=300))
        total = self._last_page(text) or (pg if vlist else 0)
        return {'list': vlist, 'page': pg, 'pagecount': max(total, pg), 'limit': 36, 'total': total * 36}

    # ---------------------------------------------------------------- 播放
    def _play_url(self, page_url, referer=None):
        now = time.time()
        hit = self._play_cache.get(page_url)
        if hit and now - hit[0] < 600:
            return hit[1]
        text = self._get(page_url, referer=referer or self.home + '/', ttl=120)
        if not text:
            return {}
        m = re.search(r'<script id="amj-player-data" type="application/json">(.*?)</script>', text, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(1))
        except Exception:
            return {}
        self._play_cache[page_url] = (now, data)
        return data

    def _decode_token(self, data):
        """把播放 JSON 转成可直接播放的地址。"""
        url = (data.get('url') or '').strip()
        if not url:
            return ''
        enc = data.get('encrypt')
        try:
            enc = int(enc)
        except Exception:
            enc = 0
        if enc == 0:
            return self._full(url)
        if enc == 4:
            # 私有授权令牌，由服务端 /amj-play.php 换取真实地址（触发风控时会返回 captcha_required）
            for _ in range(2):
                res = self._post_json(self.play_api, {'token': url}, referer=self.home + '/')
                real = (res.get('url') or '').strip()
                if real:
                    return self._full(real)
                if res.get('error') == 'captcha_required':
                    return ''
                time.sleep(0.4)
            return ''
        if enc == 1:
            try:
                raw = url.replace('-', '+').replace('_', '/')
                raw += '=' * ((4 - len(raw) % 4) % 4)
                return self._full(base64.b64decode(raw).decode('utf-8', 'ignore'))
            except Exception:
                return ''
        if enc == 2:
            return self._full(urllib.parse.unquote(url))
        # 未知加密：若本身是链接则直接用
        if url.startswith('http') or url.startswith('/'):
            return self._full(url)
        return ''

    def _fallback(self, vid, sid, nid):
        """当前线路拿不到直链时，按同一集的其它线路兜底（优先明文直链）。"""
        urls = None
        cache = self._detail_cache.get(vid)
        if cache and time.time() - cache[0] < 600:
            vo = cache[1]
            if vo.get('vod_play_url'):
                urls = vo['vod_play_url'].split('$$$')
        if not urls:
            text = self._get('%s/voddetail/%s.html' % (self.home, vid), ttl=300)
            if not text:
                return ''
            froms, urls = self._parse_playlist(text, vid)
        if not urls:
            return ''
        cand = []
        for idx, seg in enumerate(urls):
            for item in seg.split('$'):
                m = re.search(r'/vodplay/(\d+)-(\d+)-(\d+)\.html', item)
                if not m:
                    continue
                if m.group(2) == str(sid) and m.group(3) == str(nid):
                    continue
                if m.group(3) == str(nid):
                    cand.append(item)
        random.shuffle(cand)
        for page in cand[:4]:
            data = self._play_url(page)
            if not data:
                continue
            try:
                if int(data.get('encrypt') or 0) != 0:
                    continue
            except Exception:
                continue
            u = self._decode_token(data)
            if u:
                return u
            time.sleep(0.15)
        return ''

    def playerContent(self, flag, id, vipFlags):
        out = {'parse': 0, 'playUrl': '', 'url': '', 'header': ''}
        page_url = self._full(id)
        m = re.search(r'/vodplay/(\d+)-(\d+)-(\d+)\.html', page_url)
        vid = sid = nid = ''
        if m:
            vid, sid, nid = m.group(1), m.group(2), m.group(3)
        data = self._play_url(page_url)
        url = self._decode_token(data) if data else ''
        if not url and vid and sid and nid:
            url = self._fallback(vid, sid, nid)
        if not url:
            return out
        out['url'] = url
        out['playUrl'] = ''
        out['parse'] = 0
        out['header'] = json.dumps({'User-Agent': self.header['User-Agent'], 'Referer': self.home + '/'})
        return out
