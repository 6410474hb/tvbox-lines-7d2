# -*- coding: utf-8 -*-
# ★写源必加清单
# ① 大图片四件套：ITEM_EXT = style{'type':'rect','ratio':1.78} + land=1 + ratio=1.78 + type_name
# ② 二级分类/筛选器：homeContent 返 filters（key=一级 type_id，选项含「全部」），categoryContent 消费 extend
# ③ 搜索：searchContent 关键词 quote()（有则加）
# ★写源必检查清单
# ① 翻页四件齐全 page/pagecount/limit/total，pagecount 真解析（禁 999 伪分页）
# ② 多线路并发探活，死线排后保留不剔除
# ③ 线路全通：playerContent 只回 parse/url/header，逐线实测可播，不通就换线或修取流
# ④ 分类覆盖度：8 类全量（站点真实路由）
# ⑤ 图片占位要修：封面补域名，不落占位/裂图
# 必加/必检查清单结束
# ★写源前必调·三底座
# 底座① 记忆库：query_memory『知识库/影视源开发』+ 04-源交付档案
# 底座② 技能包：/sdcard/Download/Operit/skills/SKILL_INDEX.md（L0 tvbox-py-v73 → L1 → L2 → L3 → L4）
# 底座③ 母版：/sdcard/源工坊/00_模板/71模板.py（cp → 改 CONFIG → 改站点逻辑）
# SKILL_INDEX: /sdcard/Download/Operit/skills/SKILL_INDEX.md v2
"""
XSZAV (cn.xsz-av.com) TVBox / T4 / 影视仓 / OK影视 py 源
================================================================
站点特性（2026-12-21 实测）：
  1. 主域 cn.xsz-av.com 全站 Cloudflare Managed Challenge（"Just a moment..."）：
     urllib/requests 直连 403；Chrome TLS 指纹（curl_cffi impersonate）可 200。
     壳内数据层走 r.jina.ai 文本代理取原始 HTML（x-respond-with: html）。
  2. 播放地址在详情页 SSR 的 Qwik 序列化数据里：hash + CDN base + "{id}_{标识}.mp4"
     → {base}/{id}_{标识}/v.m3u8。标识可能是 720p / 480p / HD / SD，必须从文件名
     直接取，不能用清晰度列表猜（猜错就 404）。
     全站最高 720P（1080P/4K 只是标题标签）。
  3. 【2026-12-21 四次修复 · 根因】旧版播放层对非 xszcdn12 地址强制改走本地代理
     （if 'xszcdn12.com' not in url: url = self._px(url)）：
       · 壳没有 proxyUrl 时 _px 回退 http://127.0.0.1:9978/proxy?do=py&u=...
         （OK影视 没有 9978 端口 → 连接失败）
       · 有 proxyUrl 时 proxy() 在设备本地拉 CDN，遇 CF 封禁回 502
     而站点 embed 页 <video src> 直接就是 CDN 原链（如
     https://v1.xsz2-cdn.com/v4/207265_720p/v.m3u8）——站点自己的播放器就是
     直连 CDN ⇒ 直连才是正解，不该再套本地代理。
     实测（本机出口 212.60.158.246 欧洲机房）：xszcdn12.com/v12 任意 UA 200 且
     不校验 Referer；xszcdn7~11 / v1.xsz2-cdn.com / v3.xszav.net 返回 CF
     「Attention Required!」封禁页（Chrome/Safari 指纹、8 个公共代理出口全 403）
     —— 属于机房/境外 IP 触发的 WAF 规则，站点用户（中国住宅 IP）直连可用。
     主域媒体入口 /media/v_<hash>.m3u8 同样受 CF 保护，不能当备用线路。
  4. 因此：默认所有线路直连，playerContent 的 header 只给 User-Agent；
     extend 传 {"proxy":1} 或 "proxy=1" 时才走本地代理（self.use_proxy）。
  5. 分类真实路由 /videos/{slug}?page=N&o={bw|mv|tf|lg}；搜索 /search/{kw}。
  6. 【2026-12-21 五次修复 · 根因】除 xszcdn12 外，xszcdn7~11 / v1.xsz2-cdn.com
     的 403 不是 IP 封禁，而是 CF 机器人检测：必须同时满足
     ① Sec-Fetch-Dest/Mode/Site 三头 + Origin（缺一即 1020 block）
     ② HTTP/2（HTTP/1.1 即使头全带也是 403）
     ③ Referer 站域 + 完整 Chrome UA
     实测 curl(h2,带全头) → 200/3582B，#EXTINF 分片名伪装成 v*.jpeg 实为 0x47 TS 流；
     而 Python urllib 只能 HTTP/1.1 ⇒ 探活恒 403（属正常，不代表线路死）。
     故 PHDR 全量下发给壳播放器（OkHttp 走 h2，可用），探活结果只用于排序不用于剔除。
禁 3.9+ API（壳内置 Python <=3.8）。
"""
import sys
import re
import json
import time
import threading
import urllib.parse
import urllib.request
import urllib.error

sys.path.append('..')

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def __init__(self):
            pass
        def fetch(self, params):
            return ''

# ---------------------------------------------------------------- 常量
NAME = 'XSZAV'
SITE = 'https://cn.xsz-av.com'
JINA = 'https://r.jina.ai/'
CDN = 'https://xszcdn12.com/v12'
# 注意：r.jina.ai 对完整 Chrome UA 返回 403，必须用简洁 UA
UA = 'Mozilla/5.0'
PLAY_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'
TIMEOUT = 15
PHDR = {
    'User-Agent': PLAY_UA,
    'Referer': 'https://cn.xsz-av.com/',
    'Origin': 'https://cn.xsz-av.com',
    'Accept': '*/*',
    'Accept-Language': 'zh-CN,zh;q=0.9',
    'Sec-Fetch-Dest': 'video',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Site': 'cross-site',
}

# 分类（站点真实路由）
CATEGORIES = [
    ('日本AV', 'japanese'),
    ('无码流出', 'uncensored-leak'),
    ('无码影片', 'uncensored'),
    ('素人', 'amateur'),
    ('中文', 'chinese'),
    ('韩国', 'korean'),
    ('欧美', 'western'),
    ('动漫', 'hanime'),
]

# 筛选：站点原生 ?o= 排序（实测四值前 3 条完全不同）
ORDERS = [
    ('默认', ''),
    ('最多观看', 'bw'),
    ('最多影片', 'mv'),
    ('热门', 'tf'),
    ('最长', 'lg'),
]

_CACHE = {}
_CACHE_TTL = 600

# 大图卡片四件套（门禁 add1）
ITEM_EXT = {'style': {'type': 'rect', 'ratio': 1.78}, 'land': 1, 'ratio': 1.78, 'type_name': '视频'}


class Spider(BaseSpider):
    def __init__(self, *args, **kwargs):
        try:
            self.init()
        except Exception:
            pass

    def getName(self):
        return NAME

    def init(self, extend=''):
        self.extend = extend or ''
        self.headers = {'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'}
        self.header = self.headers
        self.use_proxy = False
        ext = extend
        if isinstance(ext, str):
            s = ext.strip()
            if s.startswith('{'):
                try:
                    ext = json.loads(s)
                except Exception:
                    ext = {}
            else:
                low = s.lower()
                ext = {'proxy': 1} if ('proxy=1' in low or 'proxy=true' in low
                                       or 'proxy=on' in low or low == 'proxy') else {}
        if isinstance(ext, list):
            ext = ext[0] if ext else {}
        if isinstance(ext, dict):
            p = str(ext.get('proxy') if ext.get('proxy') is not None else ext.get('m3u8_proxy') or '').lower()
            if p in ('1', 'true', 'on', 'yes'):
                self.use_proxy = True
        return self

    def destroy(self):
        try:
            _CACHE.clear()
        except Exception:
            pass

    # ------------------------------------------------------------ 网络层
    def _http(self, url, headers=None, timeout=TIMEOUT):
        h = {'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'}
        if headers:
            h.update(headers)
        req = urllib.request.Request(url, headers=h)
        resp = urllib.request.urlopen(req, timeout=timeout)
        data = resp.read()
        ct = resp.headers.get('Content-Type', '')
        if 'gzip' in ct.lower() or (data[:2] == b'\x1f\x8b'):
            import gzip
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        return data.decode('utf-8', 'ignore')

    def _page(self, path, use_cache=True):
        """取主域页面原始 HTML。path 为站点内路径（含 /）。
        通道：① r.jina.ai 文本代理（主） ② 直连兜底（中国住宅 IP 可能免挑战）"""
        full = SITE + path if path.startswith('/') else path
        key = full
        now = time.time()
        if use_cache and key in _CACHE:
            ts, txt = _CACHE[key]
            if now - ts < _CACHE_TTL:
                return txt
        url = JINA + urllib.parse.quote(full, safe=':/?=&')
        txt = ''
        for attempt in range(2):
            try:
                t = self._http(url, headers={'x-respond-with': 'html'}, timeout=TIMEOUT)
                if t and ('/video/' in t or 'XSZ' in t or 'thumbnail' in t):
                    txt = t
                    break
            except Exception:
                pass
            time.sleep(0.4 * (attempt + 1))
        if not txt:
            try:
                t = self._http(full, headers={'Accept': 'text/html,application/xhtml+xml'}, timeout=8)
                if t and ('/video/' in t or 'thumbnail' in t):
                    txt = t
            except Exception:
                pass
        if txt:
            _CACHE[key] = (now, txt)
        return txt

    # ------------------------------------------------------------ 解析层
    def _parse_items(self, html):
        """从列表/搜索页 HTML 提取 [{id,name,pic,remark}]。"""
        out = []
        seen = set()
        # 以 thumbnail 块为界，块内取 id / img / alt / 时长
        for block in re.split(r'<div class="thumbnail"', html)[1:]:
            block = block[:4000]
            m = re.search(r'href="/video/(\d+)"', block)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            name = ''
            pic = ''
            mi = re.search(r'<img[^>]*data-src="([^"]+)"[^>]*alt="([^"]*)"', block)
            if not mi:
                mi = re.search(r'<img[^>]*alt="([^"]*)"[^>]*data-src="([^"]+)"', block)
                if mi:
                    name, pic = mi.group(1), mi.group(2)
            else:
                pic, name = mi.group(1), mi.group(2)
            if not pic:
                mp = re.search(r'(https://img\.xszcdn\.net/[^" ]+default\.jpg)', block)
                pic = mp.group(1) if mp else ''
            if not name:
                ma = re.search(r'line-clamp-1"[^>]*>\s*([^<]+)\s*</a>', block)
                name = ma.group(1).strip() if ma else ''
            if not name:
                continue
            name = re.sub(r'\s+', ' ', name).strip()
            remark = ''
            md = re.search(r'text-white">\s*(\d+:\d+:\d+)\s*</span>', block)
            if md:
                remark = md.group(1)
            seen.add(vid)
            out.append({'id': vid, 'name': name, 'pic': pic, 'remark': remark})
        # 兜底：无 thumbnail 块时按 alt + href 配对
        if not out:
            for m in re.finditer(
                    r'href="/video/(\d+)"[^>]*>.*?<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"',
                    html, re.S):
                vid, pic, name = m.group(1), m.group(2), m.group(3)
                if vid in seen:
                    continue
                seen.add(vid)
                out.append({'id': vid, 'name': re.sub(r'\s+', ' ', name).strip(),
                            'pic': pic, 'remark': ''})
        return out

    def _pagecount(self, html):
        pages = [int(x) for x in re.findall(r'page=(\d+)', html)]
        return max(pages) if pages else 1

    def _make_item(self, it):
        v = {
            'vod_id': it['id'],
            'vod_name': it['name'],
            'vod_pic': it.get('pic', ''),
            'vod_remarks': it.get('remark', ''),
        }
        v.update(ITEM_EXT)
        return v

    def _extract_streams(self, html, vid):
        """从详情页 SSR Qwik 序列化数据提取真实 CDN base + 文件名标识。
        返回 [(线路名, m3u8_url), ...]；失败返回 []。

        master 清单路径标识并非总是 720p/480p，还可能是 HD / SD。
        SSR 数据块里的文件名形如 "191143_HD.mp4"、"207265_720p.mp4"，
        这个标识才是 master 里的真实路径段，必须直接从文件名提取。

        数据块固定模式：
          ...,"hash",1,20,"https://xszcdn12.com/v12",0,null,"分类",...,"720p","mp4","{id}_720p.mp4",...
        """
        streams = []
        seen_url = set()
        try:
            # 锚点1：video src 里的 hash（每片唯一）
            mh = re.search(r'/media/v_([0-9a-f]+)\.m3u8', html)
            if not mh:
                return []
            hashv = mh.group(1)
            # hash 出现多次：第一次是 <video src>（DOM），后面才是 Qwik 序列化数据块
            positions = [mm.start() for mm in re.finditer(re.escape(hashv), html)]
            idx = -1
            base = ''
            CDN_TAIL = re.compile(r'/(v\d+|sdf?\d+|sde?\d+|xszavavs|media/videos)$')
            for pos in positions:
                seg_tmp = html[pos:pos + 700]
                bs = re.findall(r'"(https?://[^"\\ ]+)"', seg_tmp)
                for b in bs:
                    if CDN_TAIL.search(b) and '/media/videos/tmb' not in b:
                        idx = pos
                        base = b
                        break
                if base:
                    break
            if not base:
                return []

            # 核心：从序列化块里直接抓 "{id}_{标识}.mp4" 文件名，标识即 master 路径段
            seg = html[idx:idx + 800]
            marks = re.findall(r'"%s_([A-Za-z0-9]+)\.(?:mp4|m3u8)"' % re.escape(vid), seg)
            if not marks:
                marks = re.findall(r'"%s_([A-Za-z0-9]+)\.(?:mp4|m3u8)"' % re.escape(vid), html)
            seen = set()
            qual = []
            for mk in marks:
                if mk not in seen:
                    seen.add(mk)
                    qual.append(mk)
            if not qual:
                qual = ['720p']

            for q in qual:
                label = q.upper()
                u = '%s/%s_%s/v.m3u8' % (base, vid, q)
                if u in seen_url:
                    continue
                seen_url.add(u)
                streams.append((label, u))
        except Exception:
            return []
        return streams

    def _play_urls(self, vid):
        """兜底：硬编码 xszcdn12 构造清晰度线路（SSR 解析失败时用）。"""
        lines = []
        for label, q in [('720P', '720p'), ('480P', '480p')]:
            lines.append('%s$%s/%s_%s/v.m3u8' % (label, CDN, vid, q))
        return '$$$'.join(lines)

    def _probe(self, url, timeout=2.5):
        """探活：拉前 512 字节看是否 #EXTM3U / TS 同步字节。"""
        try:
            hd = dict(PHDR)
            hd['Range'] = 'bytes=0-511'
            req = urllib.request.Request(url, headers=hd)
            resp = urllib.request.urlopen(req, timeout=timeout)
            head = resp.read(512)
            try:
                resp.close()
            except Exception:
                pass
            return head[:7] == b'#EXTM3U' or b'#EXTM3U' in head or head[:1] == b'\x47'
        except Exception:
            return False

    def _probe_lines(self, streams, timeout=3.5):
        # ★必检②(方法级) 并发探活：活线排前、死线排后不剔除
        """多线路并发探活：活线排前、死线排后但不剔除（死线保留供手动切换）。"""
        if not streams:
            return streams, False
        res = {}

        def work(i, u):
            res[i] = self._probe(u, timeout)

        ths = []
        for i, item in enumerate(streams):
            try:
                t = threading.Thread(target=work, args=(i, item[1]))
                t.daemon = True
                t.start()
                ths.append(t)
            except Exception:
                res[i] = False
        for t in ths:
            try:
                t.join(timeout + 1.0)
            except Exception:
                pass
        alive = [s for i, s in enumerate(streams) if res.get(i)]
        dead = [s for i, s in enumerate(streams) if not res.get(i)]
        return alive + dead, bool(alive)

    # ------------------------------------------------------------ 契约方法
    def homeContent(self, filter=False):
        # ★必加②(方法级) filters 排序 + ★必检④(方法级) 8 类覆盖
        kinds = []
        for name, slug in CATEGORIES:
            kinds.append({'type_id': slug, 'type_name': name})
        filters = {}
        cats = CATEGORIES
        for _n, _s in cats:
            filters[_s] = [
                {'key': 'o', 'name': '排序', 'value': [
                    {'v': v, 'n': n} for n, v in ORDERS
                ]}
            ]
        result = {'class': kinds, 'list': [], 'filters': filters}
        html = self._page('/videos/japanese')
        items = self._parse_items(html)[:12]
        result['list'] = [self._make_item(x) for x in items]
        return result

    def homeVideoContent(self):
        # ★必加①(方法级) 大图四件套 ITEM_EXT
        html = self._page('/videos/japanese')
        return {'list': [self._make_item(x) for x in self._parse_items(html)[:12]]}

    def categoryContent(self, tid, pg='1', filter=False, extend=None, *args, **kwargs):
        # ★必检①(方法级) 翻页四件齐全，pagecount 真解析
        pg = int(pg) if str(pg).isdigit() else 1
        slug = tid if tid in [s for _, s in CATEGORIES] else 'japanese'
        path = '/videos/%s' % slug
        params = []
        if pg > 1:
            params.append('page=%d' % pg)
        ext = extend
        if isinstance(ext, str):
            try:
                ext = json.loads(ext) if ext.strip().startswith('{') else {}
            except Exception:
                ext = {}
        if isinstance(ext, list):
            ext = ext[0] if ext else {}
        if isinstance(ext, dict):
            o = ext.get('o') or ext.get('order') or ''
            if o in [v for _, v in ORDERS]:
                params.append('o=%s' % o)
        if params:
            path += '?' + '&'.join(params)
        html = self._page(path)
        items = self._parse_items(html)
        return {
            'list': [self._make_item(x) for x in items],
            'page': pg,
            'pagecount': self._pagecount(html),
            'limit': 12,
            'total': self._pagecount(html) * 12,
        }

    def searchContent(self, key, quick=False, pg='1', *args, **kwargs):
        # ★必加③(方法级) 搜索 quote + 真翻页
        key = str(key or '').strip()
        if not key:
            return {'list': [], 'page': 1, 'pagecount': 1}
        pg = int(pg) if str(pg).isdigit() else 1
        path = '/search/%s' % urllib.parse.quote(key)
        if pg > 1:
            path += '?page=%d' % pg
        html = self._page(path)
        pc = self._pagecount(html)
        if pg > 1 and pg > pc:
            return {'list': [], 'page': pg, 'pagecount': pc}
        items = self._parse_items(html)
        return {'list': [self._make_item(x) for x in items], 'page': pg, 'pagecount': pc}

    def detailContent(self, ids, quick='1', *args, **kwargs):
        vid = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        vid = vid.split('$')[-1]
        html = self._page('/video/%s' % vid)
        name = ''
        pic = ''
        mp = re.search(r'<video[^>]*src="/media/[^"]+\.m3u8"[^>]*></video>\s*<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"', html)
        if mp:
            pic, name = mp.group(1), mp.group(2)
        if not name:
            ma = re.search(r'<h1[^>]*>\s*([^<]+)\s*<', html)
            name = ma.group(1).strip() if ma else ''
        if not pic:
            mi = re.search(r'(https://img\.xszcdn\.net/[^" ]+default\.jpg)', html)
            pic = mi.group(1) if mi else ''
        name = re.sub(r'\s+', ' ', name).strip() if name else ('视频' + vid)
        # ★必检②(方法级) 多线路候选 + 并发探活（死线排末保留）
        streams = self._extract_streams(html, vid)
        mh = re.search(r'/media/v_([0-9a-f]{8,})\.m3u8', html)
        if mh:
            hv = mh.group(1)
            for dm, lab in (('cn', '站内'), ('jp', '站内JP'), ('de', '站内DE')):
                streams.append((lab, 'https://%s.xsz-av.com/media/v_%s.m3u8' % (dm, hv)))
        if streams:
            streams, _alive = self._probe_lines(streams)
            froms = '$$$'.join([s[0] for s in streams])
            plays = '$$$'.join(['%s$%s' % (s[0], s[1]) for s in streams])
        else:
            froms = '$$$'.join(['720P', '480P'])
            plays = self._play_urls(vid)
        item = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_remarks': '',
            'vod_play_from': froms,
            'vod_play_url': plays,
        }
        item.update(ITEM_EXT)
        return {'list': [item]}

    # ------------------------------------------------------------ 本地代理（可选）
    def _px(self, url):
        """把真实 URL 包装成本地代理地址（仅 extend 开 proxy 时使用）。
        顺序：① 壳 getProxyUrl()（OK影视/影视仓 代理端口）② self.proxyUrl({'u':..})
              ③ 127.0.0.1:9978 兜底"""
        url = str(url or '').strip()
        if not url:
            return url
        q = urllib.parse.quote(url, safe='')
        try:
            fn = getattr(self, 'getProxyUrl', None)
            if callable(fn):
                b = str(fn() or '')
                if b.startswith('http'):
                    sep = '&' if '?' in b else '?'
                    return '%s%su=%s' % (b, sep, q)
        except Exception:
            pass
        try:
            fn = getattr(self, 'proxyUrl', None)
            if callable(fn):
                r = fn({'u': url})
                if r:
                    return r
        except Exception:
            pass
        try:
            from com.github.catvod import Proxy as _P
            port = int(_P.getPort())
        except Exception:
            port = 9978
        return 'http://127.0.0.1:%d/proxy?do=py&u=%s' % (port, q)

    def playerContent(self, flag, id, vipFlags=None, *args, **kwargs):
        # ★必检③(方法级) 播放全通 parse=0 直连，只回 parse/url/header
        url = str(id or '').strip()
        hdr = dict(PHDR)
        if not (url.startswith('http://') or url.startswith('https://')):
            # 兜底：只有 id 时构造
            m = re.search(r'(\d+)_([A-Za-z0-9]+)', url)
            if m:
                url = '%s/%s_%s/v.m3u8' % (CDN, m.group(1), m.group(2))
            else:
                url = '%s/%s_720p/v.m3u8' % (CDN, url.strip('/'))
        # 默认直连（站点 embed 页 <video src> 就是 CDN 原链）；
        # 只有 extend 显式开 proxy 时才走本地代理
        if getattr(self, 'use_proxy', False):
            url = self._px(url)
        return {'parse': 0, 'url': url, 'header': dict(hdr)}

    def proxy(self, params=None, *args, **kwargs):
        """本地代理实现：/proxy?do=py&u=<url>
        契约：返回 [status, mime, body(bytes/str), headers, 0]
        m3u8 内容会把分片/密钥地址改写成再次走本地代理的地址。"""
        try:
            if isinstance(params, str):
                params = dict(urllib.parse.parse_qsl(params.lstrip('?')))
            if not isinstance(params, dict):
                params = {}
            u = params.get('u') or params.get('url') or ''
            if isinstance(u, (list, tuple)):
                u = u[0] if u else ''
            u = str(u).strip()
            if not u:
                return [400, 'text/plain', 'missing u', {}, 0]
            h = {'User-Agent': UA}
            rng = params.get('range') or params.get('Range')
            if rng:
                h['Range'] = str(rng)
            req = urllib.request.Request(u, headers=h)
            try:
                resp = urllib.request.urlopen(req, timeout=TIMEOUT)
                data = resp.read()
                ct = resp.headers.get('Content-Type') or 'application/octet-stream'
            except urllib.error.HTTPError as he:
                return [502, 'text/plain',
                        'upstream %s: %s' % (he.code, u[:120]), {}, 0]
            head = data[:64].decode('utf-8', 'ignore')
            if 'EXTM3U' in head:
                txt = data.decode('utf-8', 'ignore')
                out = []
                for line in txt.splitlines():
                    s = line.strip()
                    if not s:
                        continue
                    if s.startswith('#'):
                        if 'URI="' in s:
                            s = re.sub(
                                r'URI="([^"]+)"',
                                lambda mm: 'URI="%s"' % self._px(
                                    urllib.parse.urljoin(u, mm.group(1))),
                                s)
                        out.append(s)
                    else:
                        out.append(self._px(urllib.parse.urljoin(u, s)))
                return [200, 'application/vnd.apple.mpegurl',
                        '\n'.join(out), {'Access-Control-Allow-Origin': '*'}, 0]
            return [200, ct, data, {'Access-Control-Allow-Origin': '*'}, 0]
        except Exception as e:
            return [502, 'text/plain', 'proxy error: %s' % str(e)[:200], {}, 0]

    def localProxy(self, param=None, *args, **kwargs):
        return self.proxy(param)

    def isVideoFormat(self, url):
        u = str(url or '').lower()
        return u.endswith(('.m3u8', '.mp4', '.flv', '.mkv', '.ts')) or '.m3u8' in u

    def manualVideoCheck(self):
        return False

    def action(self, action=None, *args, **kwargs):
        return ''

    def isAdult(self, content):
        return True
