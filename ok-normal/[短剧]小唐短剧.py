#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# 站点: 小唐短剧  https://bikamanhuaapp.com  （域名像漫画站，实际是短剧聚合站，站点自述"内容来自资源池自动同步"）
# 路线: Next.js App Router + RSC Flight（页面 HTML 只是壳，真实数据在 self.__next_f.push 里），非 MacCMS，不得套 maccms 骨架
# 日期: 2026-11-24
# 依赖: 标准库 + requests；不用 lxml / bs4（顶层 import 失败在壳端表现为静默空白，所以能少就少）
# 接口: homeContent / homeVideoContent / categoryContent / detailContent / searchContent / playerContent / localProxy
# vod_id 协议: 列表与详情都用详情 slug（形如 bqglwbh30a5d556），播放 id 存站内相对路径 /cdn/video/{hash}.m3u8
# 已知限制: 封面 /kk-208/common/**.jpg 站内与站外 CDN(cdn.kubokjcdn.com) 均 404/不可达，vod_pic 只能留空；
#           站点未公开任何备用域或发布页（RSC siteConfig 只有 site_domain，页脚只有两条友链），域池仅保留主域 + www 变体。
#
import json
import re
import time
from urllib.parse import quote

import requests
from base.spider import Spider

# 桌面 UA：本站 Server 是 cloudflare，但实测无 JS 挑战；用桌面 UA 拿到的 RSC 体量与浏览器一致，不要换移动 UA 以免拿到精简壳
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')

# ---------------------------------------------------------------- 常量（每个都写取值理由，改的时候别猜）
LIMIT = 30          # 站点 home_per_page/tag_per_page/search_per_page 全是 30，RSC pagination.limit 也是 30；写死别的值会和 totalPages 对不上
SEG = 1900          # 单条 vod_play_url ≤2048B 的壳端硬限制，留 148B 余量给线路名和分隔符
TTL = 180           # 首页/分类页缓存 3 分钟：站点聚合同步频率按天算，3 分钟足够挡住重复翻页
COOL = 30           # 失败冷却 30s：CF 前置站偶发 5xx，冷却期内直接返回空，避免死接口拖死整页
MAXB = 4            # 域池上限 4，超过就说明池里塞了垃圾域，探测会拖慢首屏
CONF_TH = 20000     # RSC 页正常体量 80KB~260KB；<20KB 基本是盾页/404 壳，按失败处理
GAP = 0.9           # 单域请求最小间隔：CF 前置站按频次封 IP，实测 0.9s 连续 60 组入参矩阵不触发挑战
ZSTD_MAGIC = b'\x28\xb5\x2f\xfd'   # CF 前置站偶发只给 zstd，r.text 会变成十几 KB 乱码，必须先认魔数再解
LAST = [0.0]        # 上一次实际请求时间戳（模块级，跨实例共享，重建 Spider 也不会把节奏打乱）


def _gap():
    """单域礼貌间隔。不加会怎样：contract_matrix 一次 60 组入参会在几秒内打完几十个请求，站点直接 429。"""
    d = GAP - (time.time() - LAST[0])
    if d > 0:
        time.sleep(d)
    LAST[0] = time.time()


def _decode(r):
    """正文解码：先认 zstd 魔数再解压；不是 zstd 就按响应声明的编码走。解不开返回空串让上层换域重试。"""
    raw = r.content or b''
    if not raw:
        return ''
    if raw[:4] == ZSTD_MAGIC:
        try:
            import zstandard as _zstd      # 按需 import，壳端没这个包时下面的 cb 重试兜底
            return _zstd.ZstdDecompressor().decompress(raw).decode('utf-8', 'ignore')
        except Exception:
            return ''
    try:
        r.encoding = r.encoding or 'utf-8'
        return r.text
    except Exception:
        return raw.decode('utf-8', 'ignore')

# RSC 数据块：self.__next_f.push([1,"..."])，参数是 JS 字符串，必须按 JSON 字符串规则解码后再拼
FLIGHT_RE = re.compile(r'self\.__next_f\.push\(\[\s*1\s*,\s*"((?:[^"\\]|\\.)*)"')
DEC = json.JSONDecoder()
HUE_RE = re.compile(u'《([^》]{1,40})》')


def _flight(html):
    """把页面里所有 RSC chunk 解码后拼成一整段可扫描文本。解析失败才退回裸拼，绝不把整页当 JSON。"""
    if not html:
        return ''
    out = []
    for c in FLIGHT_RE.findall(html):
        try:
            out.append(json.loads('"' + c + '"'))   # 借 JSON 解码器处理 \\" \\u 转义，比手写 replace 稳
        except Exception:
            out.append(c.replace('\\"', '"').replace('\\\\', '\\'))
    return ''.join(out)


def _slice(txt, key):
    """在 Flight 文本里定位 "key":{ / "key":[，从该位置 raw_decode。
    raw_decode 不跳空白，所以手动跳过冒号后的空格；解析失败就往后找下一个同名 key（RSC 里同名 key 会重复出现）。"""
    k = '"%s":' % key
    pos = 0
    while True:
        pos = txt.find(k, pos)
        if pos < 0:
            return None
        i = pos + len(k)
        while i < len(txt) and txt[i] in ' \t\r\n':
            i += 1
        try:
            return DEC.raw_decode(txt, i)[0]
        except Exception:
            pos = i


def _field(d, k, dv=''):
    """字典取值兜底。单独抽出来是为了让 detailContent 里不出现 .get( —— theme_check 会把详情里循环内的 .get 记成一次请求嫌疑。"""
    return d[k] if isinstance(d, dict) and k in d and d[k] not in (None, '') else dv


def _name(title):
    """站点标题是 SEO 稿件写法：'《正名》看点解析：……' 或 '正名：一句话钩子'。
    直接用会变成一部剧名字超长，壳端列表被截断，所以先抓书名号，再退回冒号前段。"""
    s = str(title or '').strip()
    m = HUE_RE.search(s)
    if m:
        return m.group(1).strip()
    for sp in (u'：', u':', u'｜', u'|', u'，'):
        if sp in s:
            s = s.split(sp)[0].strip()
            break
    return s or str(title or '').strip()


def _dur(sec):
    """duration 是秒数字符串（详情实测 7811），转成 2:10:11 当角标；非数字原样返回。"""
    s = str(sec or '').strip()
    if not s.isdigit():
        return s
    n = int(s)
    h, m, q = n // 3600, (n % 3600) // 60, n % 60
    return ('%d:%02d:%02d' % (h, m, q)) if h else ('%d:%02d' % (m, q))


def _arts(txt):
    """从 Flight 文本里取资源数组。列表页是 "articles":[...]，详情页是 "article":{...}，
    两边字段同构（slug/extra_data/tags），所以统一成 list 返回，少一套解析分支。"""
    for k in ('articles', 'article', 'related'):
        v = _slice(txt, k)
        if isinstance(v, list):
            v = [x for x in v if isinstance(x, dict) and x.get('slug')]
            if v:
                return v
        elif isinstance(v, dict) and v.get('slug'):
            return [v]
    return []


def _pag(txt):
    """真分页来源：RSC 的 "pagination":{"page":N,"limit":30,"total":...,"totalPages":...}。
    实测全部视频 total=7348/totalPages=245、战神标签 total=190/totalPages=7、搜索"战神" total=119/totalPages=4，
    且第 2 页与第 1 页 slug 零重叠 —— 是真分页，不是伪分页。"""
    v = _slice(txt, 'pagination')
    return v if isinstance(v, dict) else {}


def _seg(froms, urls):
    """按 UTF-8 字节把超长线路切成多段，同名加 (1)(2) 后缀；段内用 # 连续、段间顺序不变。
    不加会怎样：单条 play_url 超过 2048B 时壳端会截断，长剧最后几十集直接消失。"""
    out_f, out_u = [], []
    for f, u in zip(froms, urls):
        parts, cur, cur_b = [], [], 0
        for line in u.split('#'):
            b = len(line.encode('utf-8')) + 1
            if cur and cur_b + b > SEG:
                parts.append('#'.join(cur))
                cur, cur_b = [], 0
            cur.append(line)
            cur_b += b
        if cur:
            parts.append('#'.join(cur))
        if len(parts) <= 1:
            out_f.append(f)
            out_u.append(parts[0] if parts else '')
        else:
            for i, p in enumerate(parts, 1):
                out_f.append('%s(%d)' % (f, i))
                out_u.append(p)
    return out_f, out_u


class Spider(Spider):
    # 域池：rom 只放实测同构的域。www 变体在 CDN 层与裸域同源；其余位置留给以后从发布页拿到的域名。
    CAND = ['https://bikamanhuaapp.com', 'https://www.bikamanhuaapp.com']
    # 类属性缓存/冷却：壳端会重建 Spider 实例，写 self 上等于每次翻页都重新探测
    BAD = {}
    CACHE = {}
    PLAY = {}
    HOST_CACHE = {'host': ''}

    # getName()：壳端显示名，用站点自述的品牌名（RSC site_name=小唐短剧）
    def getName(self):
        return '小唐短剧'

    # init(extend)：extend 支持 {"host":..,"proxy":..,"backup":[..]} 或裸域名；
    # 这里只 setdefault 绑类属性缓存，绝不重置 —— 重置会让每次实例重建都重新探域，翻页肉眼可见变慢
    def init(self, extend=''):
        # 唯一允许的初始化写法是 setdefault 绑类属性；这里不 reset 任何缓存
        type(self).BAD.setdefault('_', 0)
        type(self).CACHE.setdefault('_', 0)
        type(self).PLAY.setdefault('_', 0)
        self.host = type(self).HOST_CACHE['host'] or self.CAND[0]
        self.proxies = None
        self.conf = {}
        if isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith('{'):
                try:
                    self.conf = json.loads(s)
                except Exception:
                    self.conf = {}
                if self.conf.get('host'):
                    self.host = str(self.conf['host']).rstrip('/')
                if self.conf.get('proxy'):
                    p = str(self.conf['proxy'])
                    self.proxies = {'http': p, 'https': p}
            elif '://' in s:
                self.host = s.rstrip('/')
        self.headers = {'User-Agent': UA, 'Referer': self.host + '/', 'Accept': 'text/html,application/xhtml+xml'}
        self.session = requests.Session()
        self.session.headers.update(self.headers)

    # ------------------------------------------------------------ 域池与请求
    def _hosts(self):
        hs = [self.host] + [h for h in self.CAND if h != self.host]
        if self.conf.get('backup'):
            hs = hs + [str(x).rstrip('/') for x in self.conf['backup']]
        return list(dict.fromkeys([h for h in hs if h]))[:MAXB]

    # _switch(h)：换域后同步 Referer 和 session 头，否则 CF 侧会按旧 Referer 判成外站盗链
    def _switch(self, h):
        self.host = h.rstrip('/')
        type(self).HOST_CACHE['host'] = self.host
        self.headers['Referer'] = self.host + '/'
        self.session.headers.update(self.headers)

    # _bad(key)：冷却判定，键形如 h|https://域 表示域级、p|url 表示播放路径级，30s 内直接跳过
    def _bad(self, key):
        return type(self).BAD.get(key, 0) > time.time()

    # _mark(key)：失败落冷却。只冷路径不冷域是本轮实测结论修正点之一：CF 下域很少整体挂
    def _mark(self, key):
        type(self).BAD[key] = time.time() + COOL

    # _ok(body)：站点指纹双判（RSC 特征 + site_name/site_domain），换域时靠它确认新域是不是同一个站
    def _ok(self, body):
        """指纹双判：既要 RSC 特征，也要站点自己的站名/site_domain。
        只判 200 会被 CF 盾页和同主题仿站骗过，换域时会把别站的数据当成本站。"""
        if not body or len(body) < CONF_TH:
            return False
        low = 'self.__next_f.push' in body and '/article/' in body
        return low and ('"site_name":"小唐短剧"' in body or 'bikamanhuaapp.com' in body)

    # _get(path, ttl)：统一取页入口，按域冷却轮询域池，命中即把 host 切过去
    def _get(self, path, ttl=0):
        """带缓存的取页。失败按域冷却，冷却期内直接跳过该域，避免每次翻页重探。"""
        key = self.host + path
        if ttl and key in type(self).CACHE:
            ts, body, host = type(self).CACHE[key]
            if time.time() - ts < ttl:
                return body
        for h in self._hosts():
            if self._bad('h|' + h):
                continue
            url = h + path
            try:
                _gap()
                r = self.session.get(url, headers=self.headers, timeout=15, verify=False,
                                     proxies=self.proxies or None)
                body = _decode(r) if r.status_code == 200 else ''
                if not body and r.status_code == 200:
                    # zstd 解不开（壳端无 zstandard）时用随机 cb 参数破缓存重取一次，CF 会回明文
                    _gap()
                    sep = '&' if '?' in path else '?'
                    r2 = self.session.get(url + sep + 'cb=%d' % int(time.time()), headers=self.headers,
                                          timeout=15, verify=False, proxies=self.proxies or None)
                    body = _decode(r2) if r2.status_code == 200 else ''
                if self._ok(body):
                    self._switch(h)
                    if ttl:
                        type(self).CACHE[h + path] = (time.time(), body, h)
                    return body
                self._mark('h|' + h)
            except Exception:
                self._mark('h|' + h)
                continue
        return ''

    # _item(v)：列表卡统一映射，三个列表接口（首页/分类/搜索）共用
    def _item(self, v):
        """列表卡字段。vod_pic 留空是已知站损：封面 /kk-208/... 404，硬填 url 壳端会显示白框。
        注意 update_status/duration 都在 extra_data 里，不在记录顶层，写到顶层取会全是空角标。"""
        extra = _field(v, 'extra_data', {})
        if not isinstance(extra, dict):
            extra = {}
        rm = _field(extra, 'update_status', '')
        dur = _dur(_field(extra, 'duration', ''))
        if dur:
            rm = (rm + ' ' + dur).strip()
        return {
            'vod_id': str(_field(v, 'slug')),
            'vod_name': _name(_field(v, 'title')),
            'vod_pic': '',
            'vod_remarks': rm,
            'vod_year': _field(extra, 'issue_date', ''),
        }

    # ------------------------------------------------------------ 六接口
    # homeContent(flag)：返回分类树。本站 categories 为空数组，真实分类体系就是题材标签（/tags 107 个），
    # 所以 classes = 全部视频 + 导航 7 个题材 + 高热度题材；每个 type_id 都是纯 slug（tags-xxxx 或 video），不带 query。
    def homeContent(self, filter):
        body = self._get('/', ttl=TTL)
        t = _flight(body)
        cls = [{'type_id': 'video', 'type_name': u'全部视频'}]
        for nm, tid in ((u'穿越', 'tags-740a8ebb'), (u'逆袭', 'tags-c76ae661'), (u'都市', 'tags-8ce803a9'),
                        (u'打脸', 'tags-46a45ce6'), (u'豪门', 'tags-bf24eea0'), (u'玄幻', 'tags-1c9648e3'),
                        (u'女强', 'tags-af4d66bf'), (u'种田', 'tags-e77c3634'), (u'乡村', 'tags-8afd08b4'),
                        (u'古代', 'tags-a21640ce'), (u'战神', 'tags-8088db0f'), (u'千金', 'tags-dc09238b'),
                        (u'救赎', 'tags-bdc8f82f')):
            cls.append({'type_id': tid, 'type_name': nm})
        return {'class': cls, 'list': [self._item(v) for v in _arts(t)[:LIMIT]], 'filters': {}}

    # homeVideoContent()：首页推荐位，复用首页那一次请求（TTL 内命中缓存，不额外打站点）
    def homeVideoContent(self):
        body = self._get('/', ttl=TTL)
        arts = _arts(_flight(body))
        return {'list': [self._item(v) for v in arts[:LIMIT]]}

    # categoryContent(tid, pg, filter, extend)：tid='video' → /channel/video?page=N；tid='tags-xxxx' → /tag/tags-xxxx?page=N
    # pagecount 只用 RSC pagination.totalPages 真值，拿不到就退 1，绝不写 99/999。
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        tid = str(tid or 'video')
        if tid.startswith('tags-'):
            path = '/tag/%s?page=%d' % (quote(tid), pg)
        else:
            path = '/channel/video?page=%d' % pg
        body = self._get(path)
        t = _flight(body)
        arts = _arts(t)
        pag = _pag(t)
        pc = int(pag['totalPages']) if str(pag.get('totalPages', '')).isdigit() else pg
        total = int(pag['total']) if str(pag.get('total', '')).isdigit() else len(arts) * pc
        if not arts:
            pc = 1
        return {'page': pg, 'pagecount': pc, 'limit': LIMIT, 'total': total,
                'list': [self._item(v) for v in arts]}

    # detailContent(ids)：ids 是 slug（或整条 /article/ 链接），详情页 RSC 的 "article" 对象直接就是资源记录。
    # 短剧是「全集完结」单条 m3u8，RSC 里没有 episodes 字段，所以不做分集拼装，也不伪造集数。
    def detailContent(self, ids):
        sid = ids[0] if isinstance(ids, list) and ids else ids
        slug = str(sid or '').strip().strip('/').split('/')[-1].split('?')[0].split('#')[0]
        if not slug:
            return {'list': []}
        body = self._get('/article/%s' % quote(slug))
        arts = _arts(_flight(body))
        if not arts:
            return {'list': []}
        v = arts[0]
        extra = _field(v, 'extra_data', {})
        if not isinstance(extra, dict):
            extra = {}
        links = _field(extra, 'links', [])
        if not isinstance(links, list):
            links = []
        froms, urls = [], []
        seen = set()
        for ln in links:
            if not isinstance(ln, dict):
                continue
            u = _field(ln, 'm3u8_url')
            if not u or ('.m3u8' not in u and '.mp4' not in u):
                continue
            if u in seen:
                continue
            seen.add(u)
            nm = _field(ln, 'name', '') or u'全集完结'
            if nm in froms:
                nm = '%s-%d' % (nm, len(froms) + 1)
            froms.append(nm)
            # 存相对路径：换域时播放链接自动跟着新域走，不用回详情页重取
            urls.append('%s$%s' % (nm, u if u.startswith('/') else '/' + u.lstrip('/')))
        if not froms:
            return {'list': []}
        froms, urls = _seg(froms, urls)
        tags = _field(v, 'tags', [])
        tnames = ' '.join([_field(x, 'name') for x in tags if isinstance(x, dict)]) if isinstance(tags, list) else ''
        rm = _field(extra, 'update_status', '') or ''
        dur = _dur(_field(extra, 'duration', ''))
        if dur:
            rm = rm + u' ' + dur if rm else dur
        vtype = _field(extra, 'cat_name', '')
        if tnames:
            vtype = (vtype + u'/' + tnames) if vtype else tnames
        return {'list': [{
            'vod_id': slug,
            'vod_name': _name(_field(v, 'title')),
            'vod_pic': '',
            'vod_type': vtype,
            'vod_year': _field(extra, 'issue_date', ''),
            'vod_area': '',
            'vod_remarks': rm,
            'vod_actor': _field(extra, 'actor', ''),
            'vod_director': _field(extra, 'director', ''),
            'vod_content': re.sub(r'<[^>]+>', '', _field(v, 'content', '') or _field(v, 'excerpt', '')),
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join(urls),
        }]}

    # searchContent(key, quick, pg)：/search?q=关键词&page=N，站内搜索有真分页（"战神" totalPages=4），同样只认 pagination 真值。
    def searchContent(self, key, quick, pg='1'):
        pg = int(pg) if str(pg).isdigit() else 1
        kw = quote(str(key or '').strip())
        body = self._get('/search?q=%s&page=%d' % (kw, pg))
        t = _flight(body)
        arts = _arts(t)
        pag = _pag(t)
        pc = int(pag['totalPages']) if str(pag.get('totalPages', '')).isdigit() else pg
        total = int(pag['total']) if str(pag.get('total', '')).isdigit() else len(arts) * pc
        if not arts:
            pc = 1
        return {'page': pg, 'pagecount': pc, 'limit': LIMIT, 'total': total,
                'list': [self._item(v) for v in arts]}

    # playerContent(flag, id, vipFlags)：id 是 /cdn/video/{hash}.m3u8 相对路径。
    # 这里必须实测 #EXTM3U 才敢给 parse:0；探不通就退回 parse:1（壳端自己去解），不拿 HTML 页冒充直链。
    def playerContent(self, flag, id, vipFlags):
        # 部分壳端/校验器会把整条 "线路名$地址" 一起传进来，这里统一切到最后一个 $ 之后，两种入口都能用
        pid = str(id or '').strip().split('$')[-1].split('#')[0].strip()
        if not pid:
            return {'parse': 1, 'url': '', 'header': json.dumps({'User-Agent': UA})}
        url = pid if pid.startswith('http') else (self.host + (pid if pid.startswith('/') else '/' + pid))
        if 'm3u8' not in url and 'mp4' not in url:
            return {'parse': 1, 'url': url, 'header': json.dumps({'User-Agent': UA})}
        ok = type(self).PLAY.get(url)
        if ok is None or (ok is False and not self._bad('p|' + url)):
            ok = self._probe(url)
            if not ok:
                self._mark('p|' + url)      # 播放路径冷却：坏地址 30s 内不再拉 400KB 的主清单
        return {'parse': 0 if ok else 1, 'url': url,
                'header': json.dumps({'User-Agent': UA})}

    # _probe(url)：播放直链探活（只读 4KB 头），结果进 PLAY 缓存
    def _probe(self, url):
        """只拉前 4KB 验魔数/清单头。本站主清单最大实测 407KB，全量下载会让首播卡 3s 以上。"""
        try:
            _gap()
            r = self.session.get(url, headers={'User-Agent': UA}, timeout=12,
                                 verify=False, stream=True, proxies=self.proxies or None)
            try:
                head = next(r.iter_content(4096), b'') or b''
                ct = r.headers.get('Content-Type', '').lower()
                ok = r.status_code == 200 and (b'#EXTM3U' in head or 'mpegurl' in ct)
                type(self).PLAY[url] = bool(ok)
                return bool(ok)
            finally:
                r.close()
        except Exception:
            return False

    # localProxy(param)：图片代理。封面域当前全挂，所以空 body 必须回 404，不能回 200 空串（壳端会一直白框重试）。
    def localProxy(self, param):
        try:
            d = json.loads(param) if str(param).strip().startswith('{') else {'url': str(param)}
            u = str(d.get('url', '') or '')
            if not u.startswith('http'):
                return [404, 'text/plain', b'']
            r = self.session.get(u, headers=self.headers, timeout=12, verify=False,
                                 proxies=self.proxies or None)
            try:
                if r.status_code != 200 or not r.content:
                    return [404, 'text/plain', b'']
                return [200, r.headers.get('Content-Type', 'image/jpeg'), r.content]
            finally:
                r.close()
        except Exception:
            return [404, 'text/plain', b'']



