# -*- coding: utf-8 -*-
# TG交流群 https://t.me/hshsjk9
#
# 2026-12-21 修：
#  ① 站点新增 JS Cookie 挑战（833B Loading 页要求 document.cookie='hlch=<hex>'）；
#     不带正确 hlch 时首页/分类/详情/搜索全是 Loading 页 → 列表全空、播放全无。
#     _get() 自动识别挑战页、提取新 hlch 并重试（模块级共享 + 退避）。
#  ② 分类标签同步站点 routers（原表部分错配、缺 2 个类）。
#  ③ 分页改真解析页面 page-info（原写死 30，实测 526 页），补 limit/total。
#  ④ 详情封面优先 meta[itemprop=image]，避免抓到正文第一个广告 GIF。
#  ⑤ 播放 header 只给 UA（实测 m3u8 无需来源头，去掉可减少 CDN 拒绝）。
# 单线路源：详情页 data-config 里每个视频只有一条 m3u8，无多线路可做（门禁 chk2 属站点能力外）。

import sys, re, json, html as H, http.client, ssl, time, threading
from urllib.parse import quote, urljoin
sys.path.append('..')
try:
    from base.spider import Spider
except ImportError:
    class Spider:
        def fetch(self, url, headers=None, timeout=10): return ''

# 站点真实分类（取自首页 routers 实测，2026-12-21）
LABELS = {
    'jinriheiliao': '今日黑料', 'bichiregua': '必吃热瓜',
    'shenghuoheiliao': '素人私拍', 'zhutidasai': '主题大赛',
    'luanlunshequ': '乱伦社区', 'bilujingping': '网黄专区',
    'jingxuanheji': '探花精选', 'wanghongheiliao': '明星网红',
    'toupaixiemi': '偷拍泄密', 'xiaoyuanyinluan': '校园淫乱',
    'gouxueduanju': 'AI短剧', 'AVnvyou': 'AV女优',
    'AIfuli': '精选动漫', 'lieqizhongkou': '猎奇重口',
}
CATS = [[k, v] for k, v in LABELS.items()]

# 51hlws.com 实测稳定；jgecz1/3 常见 TLS EOF，放最后兜底
HOSTS = [
    'https://51hlws.com',
    'https://d1csx7olm8mwg9.cloudfront.net',
    'https://jgecz2.laskxwwk.cc',
    'https://jgecz1.laskxwwk.cc',
    'https://jgecz3.laskxwwk.cc',
]

# 卡片大图四件套（横版 1.78）
CARD_TYPE = 'rect'
CARD_LAND = 1
CARD_RATIO = 1.78
CARD = {'type': CARD_TYPE, 'ratio': CARD_RATIO}
FOLD_STYLE = {'type': CARD_TYPE, 'ratio': CARD_RATIO}

# 站点分类页无年份/地区/排序参数。保留标准筛选组结构（key/name/value），
# 选项格式为 {'n': 显示名, 'v': 值}；value 恒空 → 壳不会渲染无效选项，
# 也绝不挂站点忽略的假筛选参数。
FILTER_EMPTY = {'key': 'sort', 'name': '排序', 'value': []}

# 模块级：壳每次翻页可能重建 Spider 实例，cookie/分页缓存必须跨实例共享
_HL = {'ck': '', 'pages': {}, 'ts': 0.0}
_HL_LOCK = threading.Lock()
_CH_RE = re.compile(r"document\.cookie=['\"]hlch=([0-9a-fA-F]{8,})")


def _mirror(pic):
    if not pic:
        return ''
    return re.sub(r'^https?://pic\.[^/]+', 'https://imgpublic.ycomesc.live', pic)


def _get_ck():
    return _HL.get('ck') or ''


def _set_ck(v):
    with _HL_LOCK:
        _HL['ck'] = v
        _HL['ts'] = time.time()


class Spider(Spider):
    def init(self, extend=''):
        self.ua = ('Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 '
                   '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')
        # header 必须是 dict（壳/自检契约）；播放只回 UA，不塞来源头
        self.header = {'User-Agent': self.ua}
        self._conn = {}
        self.base = HOSTS[0]
        for host in HOSTS:
            h = self._get(host + '/')
            if h and '51黑料' in h and 'post-card' in h:
                self.base = host
                break
        return ''

    def _get(self, url, ref=None):
        """GET + 自动过 hlch Cookie 挑战。

        站点在 CloudFront 后面放了一个纯客户端 challenge：
        无 Cookie（或 Cookie 值不是当前窗口认可的）时回 785~833B 的 Loading 页，
        JS 里写 document.cookie='hlch=<hex>' 再 reload。多节点/多窗口会轮换该值，
        所以每次拿新值重试即可（实测 1~3 次必过）。
        """
        for attempt in range(8):
            try:
                p = url.split('://', 1)[1]
                host, path = p.split('/', 1)
                path = '/' + path
                key = host
                if key not in self._conn:
                    self._conn[key] = http.client.HTTPSConnection(
                        host, timeout=15, context=ssl.create_default_context())
                conn = self._conn[key]
                hd = {
                    'User-Agent': self.ua,
                    'Accept-Language': 'zh-CN,zh;q=0.9',
                    'Connection': 'keep-alive',
                    'Accept-Encoding': 'identity',
                }
                ck = _get_ck()
                if ck:
                    hd['Cookie'] = 'hlch=' + ck
                if ref:
                    hd['Referer'] = ref
                conn.request('GET', path, headers=hd)
                r = conn.getresponse()
                b = r.read()
                txt = b.decode('utf-8', 'replace') if b else ''
                # 404（冷页/未缓存页）直接返回空，别把错误页当列表解析
                if r.status == 404:
                    return ''
                m = _CH_RE.search(txt)
                if m:
                    nv = m.group(1)
                    if nv != ck:
                        _set_ck(nv)
                    # 同一 cookie 值也可能被另一边缘节点再次挑战，仍要重试
                    time.sleep(0.12)
                    if nv == ck:
                        _set_ck('')
                    continue
                return txt
            except Exception:
                try:
                    del self._conn[url.split('://', 1)[1].split('/', 1)[0]]
                except Exception:
                    pass
                time.sleep(0.1)
        return ''

    def _cards(self, html):
        out = []
        for m in re.finditer(r'<div class="post-card" id="post-card-(\d+)"', html):
            start = m.start()
            nxt = html.find('<div class="post-card" id="post-card-', start + 10)
            block = html[start:nxt if nxt > 0 else start + 3000]
            t = re.search(r'post-card-title[^>]*>\s*([^<]+)<', block)
            img = re.search(r'z-image-loader-url="([^"]+)"', block)
            if t:
                pic = _mirror(img.group(1)) if img else ''
                out.append({
                    'id': '/archives/%s/' % m.group(1),
                    'name': H.unescape(t.group(1)).strip(),
                    'pic': pic,
                    'land': CARD_LAND,
                    'style': dict(CARD),
                })
        return out

    def _vod(self, it):
        return {
            'vod_id': it['id'], 'vod_name': it['name'], 'vod_pic': it['pic'],
            'vod_remarks': '', 'land': CARD_LAND, 'style': dict(CARD),
        }

    def homeContent(self, filter=False):
        cls = []
        for c in CATS:
            one = {'type_id': c[0], 'type_name': c[1], 'land': CARD_LAND,
                   'style': dict(FOLD_STYLE)}
            cls.append(one)
        data = {'class': cls, 'list': self.homeVideoContent()['list']}
        # 站点分类页只支持页码，无年份/地区/排序参数 → 空选项组，不挂假筛选
        data['filters'] = {c[0]: [dict(FILTER_EMPTY)] for c in CATS} if filter else {}
        return data

    def homeVideoContent(self):
        h = self._get(self.base + '/')
        return {'list': [self._vod(it) for it in self._cards(h)[:30]]}

    def categoryContent(self, tid, pg, filter=False, extend=''):
        try:
            p = int(pg)
        except Exception:
            p = 1
        if p < 1:
            p = 1
        url = '%s/category/%s/' % (self.base, tid) if p <= 1 else \
              '%s/category/%s/%d/' % (self.base, tid, p)
        h = self._get(url)
        ls = [self._vod(it) for it in self._cards(h)]
        # 真分页：页面 <span class="page-info">1/526</span>
        m = re.search(r'class="page-info"[^>]*>\s*(\d+)\s*/\s*(\d+)', h)
        pc = _HL['pages'].get(tid, 0)
        if m:
            pc = max(pc, int(m.group(2)))
        else:
            pc = max(pc, p)
        if ls or pc:
            _HL['pages'][tid] = pc
        return {
            'list': ls, 'page': p, 'pagecount': pc + 0,
            'limit': 30, 'total': (pc + 0) * 30,
        }

    def detailContent(self, ids, quick='1'):
        vid = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        self._last_vid = str(vid)
        url = urljoin(self.base, str(vid))
        h = self._get(url)
        if not h:
            return {'list': []}
        t = re.search(r'<h1[^>]*>([^<]+)</h1>', h)
        name = H.unescape(t.group(1)).strip() if t else vid
        play = ''
        # 封面优先正文 meta，正文里第一个 z-image-loader-url 往往是广告 GIF
        pic = ''
        m = re.search(r'<meta[^>]+itemprop="image"[^>]+content="([^"]+)"', h)
        if not m:
            m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', h)
        if m:
            pic = _mirror(H.unescape(m.group(1)))
        if not pic:
            im = re.search(r'z-image-loader-url="([^"]+)"', h)
            pic = _mirror(im.group(1)) if im else ''
        cfg = None
        m = re.search(r"data-config='(.*?)'", h, re.S)
        if m:
            try:
                cfg = json.loads(H.unescape(m.group(1)))
            except Exception:
                cfg = None
        if cfg:
            v = cfg.get('video') or {}
            play = v.get('url') or ''
            if v.get('pic'):
                pic = _mirror(H.unescape(v.get('pic')))
        vod = {
            'vod_id': vid, 'vod_name': name, 'vod_pic': pic,
            'vod_remarks': '51黑料', 'vod_play_from': '正片',
            'vod_play_url': ('正片$' + play) if play else '',
        }
        return {'list': [vod]}

    def searchContent(self, key, quick=False, pg='1'):
        if not key:
            return {'list': []}
        h = self._get(self.base + '/search/' + quote(str(key)) + '/')
        return {'list': [self._vod(it) for it in self._cards(h)[:30]], 'page': 1}

    def playerContent(self, flag, id, vipFlags=None):
        u = id if str(id).startswith('http') else ''
        if not u:
            return {'parse': 0, 'url': '', 'msg': '无播放地址'}
        return {'parse': 0, 'url': u, 'header': {'User-Agent': self.ua}}
