# coding=utf-8
# AvPlay 2.3.4 (javrocket.top) (com.av.playground) —— 影视/TVBox (CatVod Python) 爬虫
#
# App 本体是原生 Compose 多源聚合客户端: 目录/元数据走 JavDB 与 avdbapi,
# 播放按番号去 MissAV/Jable/SupJav/AV01/MemoJav/JavMenu/JavGuru 等站解析,
# 部分站靠 WebView 嗅探。本爬虫取本机可直连验证的路线:
#   目录: avdbapi 苹果CMS采集接口 https://avdbapi.com/api.php/provide/vod/
#         ac=list 给分类, ac=detail&t=<分类>&pg=<页>, wd=搜索, ids=详情
#   播放线 MemoJav: 按番号 GET https://memojav.org/hls/get_video_info.php
#         ?id=<番号>&sig=&sts= (签名算法同站内 main.js / App 内 MemoJavSignature)
#         返回 HLS master.m3u8 (fMP4 分片)。MemoJav 覆盖小于目录, 最新
#         条目常无直链, 故详情并行探活确认有流才挂线 (无流挂线会回落
#         embed 嗅探, 真机极慢, 已在兄弟源 avdbapi 实证)
#   播放线 GetAV / 123AV: 按番号取直链兜底最新条目 (720P 在前)
#   播放线 代理: 脚本带浏览器 UA+正确 Referer 回源 playlist 并改写
#         子列表/分片/AES key/init 地址为本地 proxy, 播放器只访问
#         127.0.0.1 (GetAV 对 okhttp UA 全线 403 且带非 getav 域
#         Referer 也 403; 123AV 只有浏览器 UA+embed Referer 能通)
#   播放线 avdb embed: 接口 episodes 里的 link_embed 播放页, 交客户端解析
#         (parse:1; 该页有 Cloudflare, 本机直连 403, 真机网络可能可开)
#   线路顺序: MemoJav (有流时) -> GetAV -> 123AV -> 代理 -> avdb embed
# v4-1222 同步兄弟源 avdbapi 三轮修复: GetAV/123AV 探活回落基础
# 番号 (此前只 MemoJav 回落, 最新条目常只剩 embed 线)、GetAV 直连
# header 补 Referer、新增代理线、详情探活总截止 9 秒+非阻塞关闭
# 线程池、GetAV 404 即停试镜像、可用域名排前、详情备注 [v4-1222]。
# MissAV/Jable/SupJav/JavGG/BestJavPorn 本机被 Cloudflare/连接重置拦截,
# 未纳入; JavDB 本体需登录态, 未纳入。详见 REPORT.md。
import base64
import json
import re
import sys
import time
from urllib.parse import parse_qsl, quote, unquote, urljoin

import requests

sys.path.append('..')
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        def getProxyUrl(self, *a, **k):
            return ''

UA = ('Mozilla/5.0 (Linux; Android 13; RMX2173) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36')
API = 'https://avdbapi.com/api.php/provide/vod/'
MEMO = 'https://memojav.org'
VERSION = 'v7-1223'
# getav.net 本机连接失败, 可用域名排前面减少探活等待
GETAV_HOSTS = ['https://getav.me', 'https://getav.co',
               'https://getav.live', 'https://getav.ws',
               'https://getav.net']  # 1223同步getav.py v7: top已死删, ws新增, net垫底
AV123_HOST = 'https://123av.com'
PAGE_SIZE = 25          # 接口每页固定 100 条, 切成 4 个子页
SUB_PAGES = 4
# 接口 ac=list 实测分类 (type_id -> 英文名); 显示名一律译中文 (id 不变)
# Censored/Uncensored/Uncensored Leaked/Amateur/Chinese AV/Hentai/
# English subtitle/Avdbapi SUB Team
CLASS_NAMES_ZH = {
    '1': '有码', '2': '无码', '3': '无码流出', '4': '素人',
    '5': '国产AV', '6': '动漫', '7': '英文字幕', '8': '字幕组',
}
FALLBACK_CLASSES = [(int(i), n) for i, n in CLASS_NAMES_ZH.items()]


class Spider(_BaseSpider):
    def init(self, extend=''):
        self.s = requests.Session()
        self.s.headers.update({'User-Agent': UA,
                               'Accept-Language': 'zh-CN,zh;q=0.9'})
        self._classes = None

    # ---------- 工具 ----------
    def _get_json(self, params, timeout=20):
        try:
            r = self.s.get(API, params=params, timeout=timeout)
            if r.status_code != 200:
                print('[AvPlay] api http %s %s' % (r.status_code, params))
                return None
            return r.json()
        except Exception as e:
            print('[AvPlay] api fail %s: %s' % (params, e))
            return None

    @staticmethod
    def _join(v):
        if isinstance(v, list):
            return ' '.join(str(x) for x in v if x)
        return str(v or '')

    def _card(self, it):
        code = str(it.get('movie_code') or '').strip()
        remarks = code or str(it.get('type_name') or '')
        if it.get('time'):
            remarks = (remarks + ' ' + str(it['time'])).strip()
        pic = str(it.get('poster_url') or it.get('thumb_url') or '')
        if not pic and code:
            # 兜底: 按番号拼图床封面 (与 avdbapi 同源, 无门控)
            pic = 'https://upload18.cc/v/%s/poster.jpg' % quote(
                code, safe='-_.()')
        return {
            'vod_id': str(it.get('id') or ''),
            'vod_name': str(it.get('name') or code or it.get('id') or ''),
            'vod_pic': pic,
            'vod_remarks': remarks,
        }

    def _page(self, items, pg, pagecount, total):
        return {'list': items, 'page': pg, 'pagecount': pagecount,
                'limit': PAGE_SIZE, 'total': total}

    def _list_page(self, params, pg):
        """接口每页 100 条, 按子页切分; 返回 TVBox 分页结构。"""
        api_pg = (pg - 1) // SUB_PAGES + 1
        sub = (pg - 1) % SUB_PAGES
        p = dict(params, ac='detail', pg=api_pg)
        data = self._get_json(p)
        if not data or not isinstance(data.get('list'), list):
            return self._page([], pg, 1, 0)
        rows = data['list'][sub * PAGE_SIZE:(sub + 1) * PAGE_SIZE]
        pagecount = int(data.get('pagecount') or 1) * SUB_PAGES
        return self._page([self._card(x) for x in rows], pg,
                          pagecount, int(data.get('total') or 0))

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        classes = self._classes
        if not classes:
            data = self._get_json({'ac': 'list'})
            rows = (data or {}).get('class') or []
            classes = [{'type_id': str(c['type_id']),
                        'type_name': CLASS_NAMES_ZH.get(
                            str(c['type_id']), str(c['type_name']))}
                       for c in rows if c.get('type_id')]
            if not classes:
                classes = [{'type_id': str(i), 'type_name': n}
                           for i, n in FALLBACK_CLASSES]
            self._classes = classes
        return {'class': classes}

    def homeVideoContent(self):
        return {'list': self._list_page({}, 1)['list'][:20]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            return self._list_page({'t': str(tid)}, pg)
        except Exception as e:
            print('[AvPlay] category fail %s: %s' % (tid, e))
            return self._page([], pg, 1, 0)

    def searchContent(self, key, quick, pg='1'):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            return self._list_page({'wd': str(key)}, pg)
        except Exception as e:
            print('[AvPlay] search fail: %s' % e)
            return self._page([], pg, 1, 0)

    def detailContent(self, ids):
        vod_id = str(ids[0]) if ids else ''
        data = self._get_json({'ac': 'detail', 'ids': vod_id})
        rows = (data or {}).get('list') or []
        if not rows:
            print('[AvPlay] detail empty %s' % vod_id)
            return {'list': []}
        it = rows[0]
        code = str(it.get('movie_code') or '').strip().upper()
        embed = ''
        eps = it.get('episodes') or {}
        server_data = eps.get('server_data') or {}
        if isinstance(server_data, dict):
            for v in server_data.values():
                if isinstance(v, dict) and v.get('link_embed'):
                    embed = str(v['link_embed'])
                    break
        lines, urls = [], []
        # 三线并行探活: MemoJav 只在确有直链时挂线 (无流挂线会回落
        # embed 嗅探, 真机极慢); GetAV/123AV 给最新条目直链兜底。
        # 探活各自有界超时, 全失败也不让详情空白 (至少留 embed 线)。
        memo_stream, getav_tiers, slug123 = '', [], ''
        if code:
            pool = None
            try:
                from concurrent.futures import ThreadPoolExecutor
                pool = ThreadPoolExecutor(max_workers=3)
                futs = {'memo': pool.submit(self._memo_stream, code),
                        'getav': pool.submit(self._probe_getav, code),
                        'av123': pool.submit(self._probe_123, code)}
                # 总截止 9 秒: 探活域名在真机网络被墙/极慢时不能
                # 把详情拖到宿主超时。不能用 with 块退出线程池,
                # shutdown(wait=True) 会等探活线程全部跑完 (旧版
                # 域名全挂时详情可挂 25 秒以上)。
                deadline = time.time() + 9
                for kind, fut in futs.items():
                    try:
                        val = fut.result(
                            timeout=max(0.1, deadline - time.time()))
                    except Exception:
                        val = None
                    if kind == 'memo':
                        memo_stream = val or ''
                    elif kind == 'getav':
                        getav_tiers = val or []
                    else:
                        slug123 = val or ''
            except Exception as e:
                print('[AvPlay] detail probe fail %s: %s' % (code, e))
            finally:
                if pool is not None:
                    try:
                        pool.shutdown(wait=False)
                    except Exception:
                        pass
        proxy_eps = []
        if memo_stream:
            lines.append('MemoJav')
            urls.append('播放$memo|%s|%s' % (quote(code, safe=''),
                                             quote(embed, safe='')))
            proxy_eps.append('MemoJav代理$proxy|memo|%s'
                             % quote(code, safe=''))
        if getav_tiers:
            lines.append('GetAV')
            urls.append('#'.join(
                '%s$getav|%s' % (label, quote(url, safe=''))
                for label, url in getav_tiers))
            for label, url in getav_tiers:
                proxy_eps.append('GetAV %s代理$proxy|getav|%s'
                                 % (label, quote(url, safe='')))
        if slug123:
            lines.append('123AV')
            urls.append('播放$av123|%s' % quote(slug123, safe=''))
            proxy_eps.append('123AV代理$proxy|av123|%s'
                             % quote(slug123, safe=''))
        if proxy_eps:
            # 代理线: 脚本回源并改写 playlist/分片/key 地址。
            # 直连线播不了而代理线能播 = 播放器 UA/Referer 没带对;
            # 两条都播不了 = 该 CDN 在真机网络不可达。
            lines.append('代理')
            urls.append('#'.join(proxy_eps))
        if embed:
            lines.append('avdb')
            urls.append('播放$embed|%s' % quote(embed, safe=''))
        if not lines and code:
            # 探活全失败且无 embed 时保留 MemoJav 入口, 播放时再试一次
            lines.append('MemoJav')
            urls.append('播放$memo|%s|%s' % (quote(code, safe=''),
                                             quote(embed, safe='')))
        if not lines:
            print('[AvPlay] detail no play line %s' % vod_id)
            return {'list': []}
        vod = self._card(it)
        # 版本标记: 详情备注带 [v4-1222]、线路里有「代理」线,
        # 即确认真机加载的是新版脚本而非缓存旧版。
        vod['vod_remarks'] = (vod.get('vod_remarks', '')
                              + ' [%s]' % VERSION).strip()
        vod.update({
            'vod_year': str(it.get('year') or ''),
            'vod_area': self._join(it.get('country')),
            'vod_actor': self._join(it.get('actor')),
            'vod_director': self._join(it.get('director')),
            'vod_content': str(it.get('description') or ''),
            'type_name': self._join(it.get('category')) or
                         str(it.get('type_name') or ''),
            'vod_play_from': '$$$'.join(lines),
            'vod_play_url': '$$$'.join(urls),
        })
        return {'list': [vod]}

    # ---------- 播放 ----------
    @staticmethod
    def _memo_sig():
        t = str(int(time.time() * 1000))
        sig = base64.b64encode(t.encode()).decode()
        sig = sig[len(sig) - 12:][:10]
        sts = 1 + sum(ord(c) * i * 1743 for i, c in enumerate(sig))
        return sig, sts

    def _site_get(self, url, referer='', timeout=6):
        """单次请求不重试, 返回 (status, text)。探活用, 失败快速放弃。

        探活在线程池里并行跑, 故用独立 requests.get 而非共享 Session。
        GetAV 域优先宿主 net.req (Java OkHttp): 真机 CF 拦 Python
        TLS 指纹全镜像 403, JS 版宿主 http 正常 (getav.py v9 同因);
        net 不存在/失败回落 requests。
        """
        headers = {'User-Agent': UA,
                   'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                   'Referer': referer or 'https://avdbapi.com/'}
        if 'getav.' in url:
            net = getattr(self, 'net', None)
            req = getattr(net, 'req', None)
            if callable(req):
                try:
                    resp = req(url, {'headers': headers,
                                     'timeout': int(timeout * 1000),
                                     'buffer': 0})
                    if isinstance(resp, dict) and not resp.get('error'):
                        code = int(resp.get('code') or 0)
                        content = resp.get('content') or ''
                        if isinstance(content, bytes):
                            content = content.decode('utf-8', 'replace')
                        if code == 200 and content:
                            return code, str(content)
                        if code == 404:
                            return code, str(content)
                except Exception:
                    pass
        try:
            r = requests.get(url, headers=headers, timeout=timeout,
                             verify=False)
            return r.status_code, r.text
        except Exception:
            return 0, ''

    @staticmethod
    def _code_candidates(code):
        """番号候选: 原番号 + 去后缀基础番号。

        目录里最新条目大量带 -UNCENSORED-LEAK/-SUB 后缀, 播放源
        (MemoJav/GetAV/123AV) 多只认基础番号; 只查原番号会探活
        全失败, 详情只剩 embed 线 (真机嗅探极慢/失败)。
        """
        code = str(code or '').strip().upper()
        if not code:
            return []
        candidates = [code]
        base = code
        for suffix in ('-UNCENSORED-LEAK', '-UNCENSORED', '-LEAK',
                       '-SUB', '-CHINESE', '-CH', '-CN'):
            if base.endswith(suffix):
                base = base[:-len(suffix)]
                if base and base not in candidates:
                    candidates.append(base)
        return candidates

    def _memo_stream(self, code):
        """按番号向 MemoJav 取 HLS 地址并校验播放列表可达, 无流返回空串。"""
        for cand in self._code_candidates(code):
            sig, sts = self._memo_sig()
            status, text = self._site_get(
                '%s/hls/get_video_info.php?id=%s&sig=%s&sts=%s'
                % (MEMO, quote(cand, safe=''), sig, sts),
                referer='%s/embed/%s' % (MEMO, cand), timeout=6)
            if status != 200:
                continue
            text = text.strip()
            if text.startswith('for (;;);'):
                text = text[len('for (;;);'):]
            try:
                data = json.loads(text)
            except Exception:
                continue
            stream = unquote(str(data.get('url') or ''))
            if not data.get('success') or not stream.startswith('http'):
                continue
            # 个别条目接口给地址但播放列表 404, 校验后再返回
            status, head = self._site_get(stream, referer=MEMO + '/',
                                          timeout=5)
            if status == 200 and head.lstrip().startswith('#EXTM3U'):
                return stream
        return ''

    @staticmethod
    def _getav_abs(u):
        u = str(u or '').strip()
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('/'):
            return 'https://static.worldstatic.com' + u
        return u

    def _probe_getav(self, code):
        """GetAV 按番号取直链档位, 返回 [(label, url)] (720P 在前, 码率低更稳)。

        后缀番号回落基础番号再探 (与 MemoJav 一致)。
        """
        for cand in self._code_candidates(code):
            tiers = self._probe_getav_one(cand.lower())
            if tiers:
                return tiers
        return []

    def _probe_getav_one(self, lower):
        if not lower:
            return []
        for host in GETAV_HOSTS:
            status, text = self._site_get(
                host + '/api/movies/' + quote(lower, safe=''),
                referer=host + '/zh', timeout=4)
            if status == 404:
                # 镜像站同库, 404 即该番号不在 GetAV, 不必再试其他域名
                return []
            if status != 200 or not text:
                continue
            try:
                data = (json.loads(text) or {}).get('data') or {}
            except Exception:
                continue
            tiers = {}
            for vs in data.get('videoSources') or []:
                if not isinstance(vs, dict):
                    continue
                m = re.search(r'(\d{3,4})p',
                              str(vs.get('type') or '').lower())
                rank = int(m.group(1)) if m else 0
                url = self._getav_abs(vs.get('url'))
                if rank in (720, 1080) and url and rank not in tiers:
                    tiers[rank] = url
            if data.get('localM3u8Path'):
                tiers.setdefault(1080, self._getav_abs(data['localM3u8Path']))
            if data.get('localM3u8PathUc'):
                tiers.setdefault(720,
                                 self._getav_abs(data['localM3u8PathUc']))
            if tiers:
                return [('%dP' % rank, tiers[rank])
                        for rank in sorted(tiers)]
        return []

    @staticmethod
    def _getav_m3u8_suffix(u):
        u = str(u or '')
        if re.search(r'\.m3u8(?:[?#]|$)', u, re.I):
            return u
        i = len(u)
        for ch in ('?', '#'):
            pos = u.find(ch)
            if pos != -1 and pos < i:
                i = pos
        path, rest = u[:i], u[i:]
        if re.search(r'\.txt$', path, re.I):
            path = re.sub(r'\.txt$', '.m3u8', path, flags=re.I)
        else:
            path = path + '.m3u8'
        return path + rest

    def _probe_123(self, code):
        # 后缀番号回落基础番号再探 (与 MemoJav 一致)
        for cand in self._code_candidates(code):
            slug = self._probe_123_one(cand)
            if slug:
                return slug
        return ''

    def _probe_123_one(self, code):
        lower = str(code or '').strip().lower()
        if not lower:
            return ''
        status, text = self._site_get(
            AV123_HOST + '/cn/search?keyword=' + quote(code, safe=''),
            referer=AV123_HOST + '/', timeout=5)
        if status != 200 or not text:
            return ''
        needle = '/cn/v/' + lower
        at = text.find(needle)
        while at != -1:
            nxt = text[at + len(needle):at + len(needle) + 1]
            if nxt in ('"', "'", '?', '#'):
                return lower
            at = text.find(needle, at + 1)
        return ''

    def _play_123(self, slug):
        """123AV 详情页取播放地址, 返回 (url, referer) 或 ('', '')。"""
        page_url = AV123_HOST + '/cn/v/' + slug
        status, html = self._site_get(page_url,
                                      referer=AV123_HOST + '/cn/',
                                      timeout=8)
        if not html:
            return '', ''
        play_url = ''
        pj = re.search(r"x-data=\"player\(JSON\.parse\('([\s\S]*?)'\)", html)
        if pj:
            try:
                clean = re.sub(r'\\u([0-9a-fA-F]{4})',
                               lambda m: chr(int(m.group(1), 16)),
                               pj.group(1))
                clean = clean.replace('\\/', '/').replace("\\'", "'")
                eps = json.loads(clean)
                if isinstance(eps, list):
                    for ep in eps:
                        if isinstance(ep, dict) and \
                                str(ep.get('url') or '').strip():
                            play_url = str(ep['url']).strip().replace(
                                '\\/', '/')
                            break
            except Exception:
                pass
        if not play_url:
            found = re.findall(
                r"[\"'](https?:\\?/\\?/[^\"']*(?:javplayer|player|embed|\.m3u8)[^\"']*)[\"']",
                html) or []
            for raw in found:
                u = raw.replace('\\/', '/').replace('\\', '')
                if u:
                    play_url = u
                    break
        if not play_url:
            return '', ''
        if re.search(r'\.(m3u8|mp4|flv|mpd)(\?|$)', play_url, re.I):
            return play_url, AV123_HOST + '/cn/'
        status, inner = self._site_get(play_url, referer=page_url,
                                       timeout=8)
        if inner:
            m3 = re.search(r"[\"'](https?://[^\"']+\.m3u8[^\"']*)[\"']",
                           inner, re.I)
            if m3:
                return m3.group(1).replace('\\/', '/'), play_url
        em = re.match(r'^(https?://[^/]+)/e/([a-zA-Z0-9_]+)', play_url, re.I)
        if em:
            q = '?'
            if '?' in play_url:
                q = play_url[play_url.index('?'):] + '&'
            status, text = self._site_get(
                em.group(1) + '/stream' + q + 'id=' + em.group(2),
                referer=play_url, timeout=8)
            try:
                data = json.loads(text) if text else None
            except Exception:
                data = None
            stream = ''
            if isinstance(data, dict) and \
                    isinstance(data.get('media'), dict):
                stream = data['media'].get('stream') or ''
            if stream:
                return str(stream).replace('\\/', '/'), play_url
        return '', ''

    def _play_proxy_url(self, url, referer=''):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ''
        if not base:
            return ''
        sep = '&' if '?' in base else '?'
        if base.endswith(('?', '&')):
            sep = ''
        return (base + sep + 'type=play&url=' + quote(url, safe='')
                + '&ref=' + quote(referer or '', safe=''))

    def playerContent(self, flag, id, vipFlags):
        # 各线 parse:0 带非空 header; 取不到直链时回落对应播放页
        # parse:1 交客户端解析, 不再返回空 url 冒充成功
        try:
            # 代理线: 先按直连线解析出真实地址+header, 再换成本地
            # proxy 地址; 脚本回源时带浏览器 UA+Referer, 播放器只
            # 访问 127.0.0.1, 不受播放器 UA/Referer 传递影响。
            # 宿主不给 proxy 地址时如实回落直连结果。
            if str(id).startswith('proxy|'):
                direct = self.playerContent(flag, str(id)[len('proxy|'):],
                                            vipFlags)
                stream = str(direct.get('url') or '')
                if direct.get('parse') == 0 and \
                        stream.startswith('http'):
                    referer = ''
                    hdr = direct.get('header')
                    if isinstance(hdr, str):
                        try:
                            hdr = json.loads(hdr)
                        except Exception:
                            hdr = None
                    if isinstance(hdr, dict):
                        referer = str(hdr.get('Referer') or '')
                    proxy = self._play_proxy_url(stream, referer)
                    if proxy:
                        return {'parse': 0, 'url': proxy,
                                'header': json.dumps(
                                    {'User-Agent': UA})}
                return direct
            kind, _, rest = str(id).partition('|')
            if kind == 'memo':
                code, _, embed = rest.partition('|')
                code = unquote(code)
                embed = unquote(embed)
                stream = self._memo_stream(code)
                if stream:
                    return {'parse': 0, 'url': stream,
                            'header': json.dumps(
                                {'User-Agent': UA,
                                 'Referer': MEMO + '/'})}
                fallback = embed if embed.startswith('http') else \
                    '%s/embed/%s' % (MEMO, code)
                return {'parse': 1, 'url': fallback,
                        'header': json.dumps(
                            {'User-Agent': UA,
                             'Referer': 'https://avdbapi.com/'})}
            if kind == 'getav':
                stream = self._getav_m3u8_suffix(unquote(rest))
                if stream.startswith('http'):
                    # GetAV CDN 对 okhttp UA 全线 403, 带非 getav 域
                    # Referer 也 403; 浏览器 UA + getav.me Referer 才通
                    return {'parse': 0, 'url': stream,
                            'header': json.dumps(
                                {'User-Agent': UA,
                                 'Referer': 'https://getav.me/'})}
                raise IOError('getav bad url %s' % id)
            if kind == 'av123':
                slug = unquote(rest)
                stream, referer = self._play_123(slug)
                if stream:
                    return {'parse': 0, 'url': stream,
                            'header': json.dumps(
                                {'User-Agent': UA,
                                 'Referer': referer or
                                 AV123_HOST + '/cn/'})}
                return {'parse': 1, 'url': AV123_HOST + '/cn/v/' + slug,
                        'header': json.dumps(
                            {'User-Agent': UA,
                             'Referer': AV123_HOST + '/cn/'})}
            if kind == 'embed':
                return {'parse': 1, 'url': unquote(rest),
                        'header': json.dumps(
                            {'User-Agent': UA,
                             'Referer': 'https://avdbapi.com/'})}
            raise IOError('unknown play id %s' % id)
        except Exception as e:
            print('[AvPlay] player fail %s: %s' % (id, e))
            return {'parse': 1, 'url': '',
                    'header': json.dumps({'User-Agent': UA,
                                          'Referer': MEMO + '/'})}

    # ---------- 代理线回源 ----------
    @staticmethod
    def _proxy_fetch(target, referer='', range_header=''):
        # 只带显式 Referer: GetAV CDN 对非 getav 域 Referer
        # (含自身 origin) 返回 403, 无 Referer 或 getav Referer
        # 才 200; 123AV 则必须带其 embed Referer。
        headers = {'User-Agent': UA}
        if referer:
            headers['Referer'] = referer
        if range_header:
            headers['Range'] = range_header
        resp = requests.get(target, headers=headers, timeout=20,
                            verify=False)
        ctype = resp.headers.get('Content-Type') or \
            'application/octet-stream'
        extra = {}
        for key in ('Content-Range', 'Accept-Ranges'):
            if resp.headers.get(key):
                extra[key] = resp.headers[key]
        return resp.status_code, ctype, resp.content, extra

    def localProxy(self, param=None):
        try:
            p = param
            if isinstance(p, str):
                try:
                    p = json.loads(p)
                except Exception:
                    p = dict(parse_qsl(p))
            if not isinstance(p, dict):
                p = {}

            def _one(value):
                if isinstance(value, list):
                    value = value[0] if value else ''
                return unquote(str(value or '').strip())

            target = _one(p.get('url') or p.get('u'))
            if not target.startswith('http'):
                return [404, 'text/plain', b'bad url', {}]
            referer = _one(p.get('ref'))
            range_header = ''
            hdr = p.get('header')
            if isinstance(hdr, str):
                try:
                    hdr = json.loads(hdr)
                except Exception:
                    hdr = None
            if isinstance(hdr, dict):
                for key in ('Range', 'range'):
                    if hdr.get(key):
                        range_header = str(hdr[key])
                        break
            status, ctype, body, extra = self._proxy_fetch(
                target, referer, range_header)
            if status not in (200, 206):
                return [status, ctype, body, extra]
            is_playlist = (
                p.get('type') == 'play'
                and ('.m3u8' in target.lower()
                     or 'mpegurl' in ctype.lower()
                     or body[:7] == b'#EXTM3U'))
            if is_playlist and body[:7] == b'#EXTM3U':
                # 改写子播放列表/分片/AES key/init 地址为 proxy
                # 地址, 保证后续请求也带浏览器 UA+Referer 回源。
                out = []
                for line in body.decode('utf-8', 'replace').splitlines():
                    s = line.strip()
                    if not s:
                        continue
                    if s.startswith('#'):
                        def _repl(m):
                            abs_url = urljoin(target, m.group(1))
                            proxied = self._play_proxy_url(
                                abs_url, referer)
                            return 'URI="%s"' % (proxied or abs_url)
                        out.append(re.sub(r'URI="([^"]+)"', _repl, line))
                    else:
                        abs_url = urljoin(target, s)
                        out.append(self._play_proxy_url(abs_url, referer)
                                   or abs_url)
                return [200, 'application/vnd.apple.mpegurl',
                        ('\n'.join(out) + '\n').encode('utf-8'), {}]
            return [status, ctype, body, extra]
        except Exception as e:
            print('[AvPlay] localProxy fail: %s' % e)
            return [502, 'text/plain', b'proxy error', {}]

    def isVideoFormat(self, url):
        u = str(url).lower()
        return any(k in u for k in ('.m3u8', '.mp4', '.m4s', '.ts',
                                    'type=play'))

    def manualVideoCheck(self):
        return False
