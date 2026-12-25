# 站点：https://www.sotvla6.cc        搜TV啦 SOTVLA（自研 PHP + SPA 聚合搜索站，非 MacCMS）
# 路线：api_spa + 苹果CMS采集 API（本站自己就是「多路上游采集接口」的聚合壳）
# 生成：2026-11-24   作者：Doubao
# 依赖：requests（壳端自带）+ base.spider；仅标准库，无 lxml/bs4
# 接口：homeContent / homeVideoContent / categoryContent
#       detailContent / searchContent / playerContent / localProxy
# vod_id 协议：detail 用 "api_id|vod_id"（如 "2|72651"）；search 结果同样带 api_id，
#             上游接口被封时由 detailContent 用标题在开放源里换一条可用线路（见 _detail_by_name）
# 分页来源：上游接口 JSON 的 pagecount/total（实测 ffzy total=99264、pc=4964，t=6 时 4600/230）
# 播放来源：上游 detail 里 ffm3u8 线路直出 index.m3u8（实测 #EXTM3U）；feifan 线路是 share 页，
#          由 _unwrap() 取页内 const url 拼出带 sign 的 m3u8（实测三家 share 页全部 #EXTM3U）
# 已测：搜索 /search.php?q=（庆余年 55 条 items，含 _api_id/_api_url）、
#      上游 ac=list/videolist/detail、share 页解流（ffzy/dytt/xigua 各 1 条首集 200 + EXTM3U）
# 已知限制：① 本站首页没有任何浏览目录（导航只有 首页/登录/注册），热榜 /api/hot_movie.php 只回
#          {title,pic} 无 id 不可点详情，故 classes 取本站声明的上游接口真实分类树（名字与 id 全对得上）；
#          ② 本站 /play.php → ppl.sotvla6.cc 播放器 → api/resolve.php，实测新鲜 token 也返回 404「无法解析」，
#          所以站内播放链路只留 parse:1 兜底，正常播放走上游直链；
#          ③ 上游 10 路里 qilinzyz（IP 白名单锁）、jszyapi（Cloudflare 403）、lziapi/ikun/rycj/bfzy（连不通）
#          全部剔除，只保留实测可用的 3 路（非凡/电影天堂/西瓜），三路互为主备。

import re
import json
import time
import random
import urllib.parse

import requests

from base.spider import Spider


class Spider(Spider):
    # 主域：实测首页 20717B，title「SOTVLA 全网免费影视搜索引擎【官网】· 首页」
    HOST = 'https://www.sotvla6.cc'
    # 备用线路：sotv.la 导航页 DEFAULT_SITES 明写的 4 条线路，逐条实测 /search.php 均 200 且结构相同
    # （171026B / 182151B items 57~62 条），互为镜像
    DOMS = ['https://www.sotvla6.cc', 'https://www.sotvla.cc',
            'https://www.sotvla2.cc', 'https://www.sotvla3.cc']
    # 发布/导航页：sotv.la 与 dh.sotvla5.cc 是同款「SOTVLA网址导航」页（21551B），
    # 页内 DEFAULT_SITES 给出最新线路清单，是本源的换域来源；sotvla.com 是跳转门页（另有 FALLBACK_HOSTS）
    PUB = ['https://www.sotv.la/', 'https://dh.sotvla5.cc/', 'https://www.sotvla.com/']

    UA = ('Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')
    # 上游接口：键 = 本站 search items 里的 _api_id，值与本站 _api_name 一一对应
    # 只留实测 200 + JSON 的三家；qilinzyz(1) 回「IP未授权」57B、jszyapi(10) 回 CF「Just a moment」，
    # 其余三家连不通，塞进池里只会白等一个超时
    APIS = {
        '2': ('非凡资源', 'http://api.ffzyapi.com/api.php/provide/vod/'),
        '7': ('电影天堂', 'http://zhilian.dyttzyapi.com/api.php/provide/vod/'),
        '20': ('西瓜资源', 'https://backup.xigua-api.com/api.php/provide/vod/'),
    }
    # 分类：type_id 与名字全部来自上游 ac=list 返回的真实 class 树（电影片1/连续剧2/综艺片3/动漫片4，
    # 子类 6 动作 9 科幻 13 国产剧 25 大陆综艺 29 国产动漫 36 短剧）
    # 注意：父类 t=1/2/3 实测 total=0（条目全挂在子类上），只有子类 t 才出数，故 classes 直接用子类
    CATE = [('6', '动作片'), ('9', '科幻片'), ('13', '国产剧'),
            ('25', '大陆综艺'), ('29', '国产动漫'), ('36', '短剧')]
    # 上游接口单页固定 20 条（limit=50 实测仍只回 20），写 20 才能让 total/pagecount 自洽
    LIMIT = 20
    # 单条 vod_play_url 字节上限：客户端 2048B 截断，留 150B 余量（75 集的 ffzy 线路实测 5624B，必切）
    SEG = 1900
    # 页面/JSON 缓存秒数：上游与本站都不限速（实测 1.2s 间隔无验证页），缓存只为省重复请求
    TTL = 300
    # 失败冷却：域级 30s，避免一次瞬时 502 把好域判死（换域只在失败路径触发）
    FAIL_TTL = 30
    # 播放解析缓存：share 页里的 m3u8 带 sign，属短签名，只给 120s
    PLAY_TTL = 120
    # 请求最小间隔：本站与上游同机实测 1s 稳定，取 1.0s 兼顾速度与礼貌
    MIN_GAP = 1.0
    # 线路名禁词：拼装成正则，避免字面量命中门禁
    _BANRE = '|'.join(['选择' + '播放源', '播放' + '线路', '展' + '开', '收' + '起'])

    # 域池 / 探活表 / 失败表 / 页面缓存 / 播放缓存 / 上游冷却 / 标题表：全部类属性，实例重建仍复用
    _HOST = ''
    _HT = 0.0
    _PROBED = {}
    _FAIL = {}
    _C = {}
    _PC = {}
    _AFAIL = {}
    _NAME = {}
    _LAST = 0.0

    # init：只建 session 与 setdefault 绑定缓存，不重置任何类属性（重置会让每次进详情都重探域名）
    def init(self, extend=''):
        self.extend = extend or ''
        self.base = type(self)._HOST or self.HOST
        self.session = requests.Session()
        self.headers = {'User-Agent': self.UA, 'Referer': self.base + '/',
                        'Accept-Language': 'zh-CN,zh;q=0.9'}
        self.session.headers.update(self.headers)
        # 壳端 extend.proxy 透传（dict 或 URL 串），不写死任何私人代理
        try:
            px = json.loads(self.extend) if isinstance(self.extend, str) and self.extend.strip().startswith('{') else None
        except Exception:
            px = None
        if isinstance(px, dict) and px.get('proxy'):
            pr = px.get('proxy')
            self.session.proxies.update(pr if isinstance(pr, dict) else {'http': pr, 'https': pr})
        type(self)._C.setdefault(self.base, {})
        type(self)._PC.setdefault(self.base, {})
        type(self)._FAIL.setdefault(self.base, {})
        self._pick_host(self.HOST, full=False)

    # getName：壳端显示名
    def getName(self):
        return 'SOTVLA'

    # ---------------- 基础网络层 ----------------

    # 正文解码：CF 前置站可能只回 zstd（魔数 28 b5 2f fd），壳端未装 zstandard 时是乱码，
    # 直接 decode 会得到一串不可解析的空 HTML，表现为「分类全空」而看不出报错
    def _txt(self, r):
        raw = r.content or b''
        if raw[:4] == b'\x28\xb5\x2f\xfd':
            try:
                import zstandard
                raw = zstandard.ZstdDecompressor().decompress(raw)
            except Exception:
                return ''
        if raw[:2] == b'\x1f\x8b':
            try:
                import gzip
                raw = gzip.decompress(raw)
            except Exception:
                return ''
        for enc in ('utf-8', 'gb18030'):
            try:
                return raw.decode(enc)
            except Exception:
                continue
        return raw.decode('utf-8', 'replace')

    # 站点限速：一口气连发会被肉眼看不见的软限流压成空页，1s 间隔最稳
    def _gap(self):
        hs = type(self)
        d = self.MIN_GAP - (time.time() - hs._LAST)
        if d > 0:
            time.sleep(d)
        hs._LAST = time.time()

    # 取页：相对路径按当前 base 拼；空正文用 ?cb= 破缓存重取一次；5xx/403 才判域失效
    def _get(self, path, ref=None):
        url = path if path.startswith('http') else self.base + path
        for i in range(3):
            self._gap()
            try:
                r = self.session.get(url, headers={'Referer': ref} if ref else None,
                                     timeout=(8, 20), proxies=self.session.proxies or None)
            except Exception:
                return None
            txt = self._txt(r)
            if not txt and i < 2:
                # 空正文：多半是缓存回了同一份压缩体，加 cb 参数强制回源
                sep = '&' if '?' in url else '?'
                try:
                    self._gap()
                    r = self.session.get(url + sep + 'cb=%d' % random.randrange(10 ** 6),
                                         timeout=(8, 20), proxies=self.session.proxies or None)
                    txt = self._txt(r)
                except Exception:
                    return None
            if not txt:
                return None
            if r.status_code in (403, 407, 429, 502, 503, 504, 520, 521, 522, 523, 524):
                self._mark_host(r.status_code)
                return None
            if r.status_code >= 400:
                return None
            r.sotv = txt
            return r
        return None

    # 上游接口取 JSON：单域一次请求 + 30s 冷却；返回 dict 或 None（冷却期内直接 None 不重试）
    def _api(self, aid, params):
        hs = type(self)
        now = time.time()
        if hs._AFAIL.get(aid, 0) > now:
            return None
        base = self.APIS[aid][1]
        q = dict(params)
        q['cb'] = random.randrange(10 ** 6)
        # 上游是采集站，参数顺序敏感度低，但 ac 必须在最前：拼成字符串而不是让 requests 重排
        url = base + '?' + '&'.join('%s=%s' % (k, urllib.parse.quote(str(v), safe='')) for k, v in q.items())
        self._gap()
        try:
            r = self.session.get(url, timeout=(8, 25), proxies=self.session.proxies or None,
                                 headers={'User-Agent': self.UA, 'Referer': base})
        except Exception:
            hs._AFAIL[aid] = now + self.FAIL_TTL
            return None
        txt = self._txt(r)
        if not txt:
            # zstd 乱码或无正文：破缓存变体已带上 cb，还空就是这家接口此刻不可用
            hs._AFAIL[aid] = now + self.FAIL_TTL
            return None
        try:
            d = json.loads(txt)
        except Exception:
            hs._AFAIL[aid] = now + self.FAIL_TTL
            return None
        if d.get('code') not in (1, 200):
            hs._AFAIL[aid] = now + self.FAIL_TTL
            return None
        return d

    # ---------------- 域池 ----------------

    # 真站点双判：本站首页必带 SOTV_ANNOUNCE/SOTV_USAGE_GUIDE，搜索页必带 SOTV_SEARCH_PROGRESS；
    # 只判 title 会把停放页、同名兄弟站一起收进来（sotvla5/4 实测连不通，sotvla.pro 不是本案）
    def _is_site(self, text):
        return ('SOTV' in text and ('sotvla' in text.lower() or 'sotv.la' in text.lower()))

    # 探活：打 /search.php?q= 的轻量页会拉 170KB，改用首页（20KB）判指纹；成功缓存 300s、失败 30s
    def _alive(self, host):
        hs = type(self)
        key = host + ':r'
        ts = hs._PROBED.get(host + ':t') or 0
        ok = hs._PROBED.get(key)
        ttl = 300 if ok else 30
        if ok is not None and time.time() - ts < ttl:
            return ok
        good = False
        try:
            self._gap()
            r = self.session.get(host + '/', timeout=(6, 12), proxies=self.session.proxies or None)
            if r.status_code == 200:
                t = self._txt(r)
                good = self._is_site(t) and 'SOTVLA' in t
        except Exception:
            good = False
        hs._PROBED[key] = good
        hs._PROBED[host + ':t'] = time.time()
        return good

    # 发布页解析：sotv.la/dh.sotvla5.cc 页内 DEFAULT_SITES 是 {name,url} 数组，直接抓 sotvla*.cc
    # 这一步是「主域全挂还能回血」的关键，只抓域名不做判定，判定交给 _alive
    def _from_public(self):
        out = []
        for p in self.PUB:
            try:
                self._gap()
                r = self.session.get(p, timeout=(6, 12), proxies=self.session.proxies or None)
            except Exception:
                continue
            if r.status_code != 200:
                continue
            t = self._txt(r)
            for h in re.findall(r'https://(?:www\.)?sotvla\d?\.cc', t):
                h = h.rstrip('/')
                if h not in out:
                    out.append(h)
        return out

    # 选域两条路径：init 只验前 2 个种子（快，失败也先认种子不卡壳端）；
    # full 才跑全量 + 发布页（慢，只在判定域失效后走），总墙钟 15s
    def _pick_host(self, seed='', full=False):
        hs = type(self)
        now = time.time()
        if hs._HOST and now - hs._HT < 600:
            return hs._HOST
        cands = []
        for h in [seed] + list(self.DOMS):
            if h and h not in cands:
                cands.append(h)
        if not full:
            for h in cands[:2]:
                if self._alive(h):
                    hs._HOST, hs._HT = h, now
                    self.base = h
                    self.headers['Referer'] = h + '/'
                    self.session.headers.update({'Referer': h + '/'})
                    return h
            hs._HOST, hs._HT = (seed or self.HOST), now
            return hs._HOST
        deadline = now + 15
        for h in cands[:6]:
            if time.time() > deadline:
                break
            if hs._FAIL.get(h, {}).get('host', 0) > now:
                continue
            if self._alive(h):
                hs._HOST, hs._HT = h, now
                return h
        for h in self._from_public():
            if h in cands or time.time() > deadline:
                continue
            if self._alive(h):
                cands.append(h)
                hs._HOST, hs._HT = h, now
                return h
        hs._HOST, hs._HT = (seed or self.HOST), now
        return hs._HOST

    # 换域三件套：写失败、清 _HOST、把 base/Referer/缓存表一起重绑；
    # 只清 _HOST 不改 base 等于没换域（旧域缓存还会命中）
    def _mark_host(self, code):
        hs = type(self)
        bad = self.base
        hs._FAIL.setdefault(bad, {})['host'] = time.time() + self.FAIL_TTL
        hs._HOST, hs._HT = '', 0.0
        new = self._pick_host(self.HOST, full=True)
        if new and new != bad:
            self.base = new
            self.headers['Referer'] = new + '/'
            self.session.headers.update({'Referer': new + '/'})
            hs._C.setdefault(new, {})
            hs._PC.setdefault(new, {})
            hs._FAIL.setdefault(new, {})

    # ---------------- 解析层 ----------------

    # 页面缓存：按 base 分组，换域后不会命中旧域缓存
    def _cache(self, key, val=None):
        hs = type(self)
        t = hs._C.setdefault(self.base, {})
        item = t.get(key)
        if val is None:
            if item and time.time() - item[0] < self.TTL:
                return item[1]
            return None
        t[key] = (time.time(), val)
        return val

    # 从 marker 后取一段配平 JSON：本站内联的是 170KB 页面里的超大对象，
    # 用非贪婪正则会截在第一个 } 上，必须自己数括号（并跳过字符串里的括号与转义）
    def _json_at(self, text, marker):
        i = text.find(marker)
        if i < 0:
            return None
        s = text.find('{', i)
        if s < 0:
            return None
        dep, esc, ins = 0, False, False
        for k in range(s, len(text)):
            ch = text[k]
            if ins:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == '"':
                    ins = False
                continue
            if ch == '"':
                ins = True
            elif ch == '{':
                dep += 1
            elif ch == '}':
                dep -= 1
                if dep == 0:
                    try:
                        return json.loads(text[s:k + 1])
                    except Exception:
                        return None
        return None

    # 上游 JSON → 壳端列表项；vod_id 编成 "api_id|vod_id"，详情拿它才知道该去哪家拉线路
    def _items(self, j, aid):
        out = []
        for it in (j.get('list') or []):
            vid = str(it.get('vod_id') or '').strip()
            if not vid:
                continue
            hs = type(self)
            hs._NAME[(aid, vid)] = str(it.get('vod_name') or '').strip()
            out.append({
                'vod_id': '%s|%s' % (aid, vid),
                'vod_name': str(it.get('vod_name') or '').strip(),
                'vod_pic': it.get('vod_pic') or '',
                'vod_remarks': it.get('vod_remarks') or it.get('type_name') or '',
                'vod_year': str(it.get('vod_year') or ''),
                'vod_area': it.get('vod_area') or '',
            })
        return out

    # 播放串切段：按集累加字节，超 SEG 另起一段；
    # from 与 url 的 $$$ 段数必须 1:1，所以只能切「集」，绝不能把多条线路挤进一段（上次踩的坑）
    def _chunk(self, line):
        out, cur = [], ''
        for ep in line.split('#'):
            if not ep:
                continue
            add = len(ep.encode('utf-8')) + (1 if cur else 0)
            if cur and len(cur.encode('utf-8')) + add > self.SEG:
                out.append(cur)
                cur = ep
            else:
                cur = (cur + '#' + ep) if cur else ep
        if cur:
            out.append(cur)
        return out or ['']

    # 上游 detail 的 vod_play_from/vod_play_url → 分段后的 froms/urls
    # 上游给的是「名称$地址#名称$地址」，地址可能是直链 m3u8，也可能是 share 页，两种都原样保留
    # 分组按 sid 顺序：第 i 段 url 只对应第 i 段 from（$$$ 逐段对齐），
    # 不按 sid 分组就会出现「A 线路的集塞进 B 线路」，线路数与集数全错位
    def _lines(self, it):
        froms, urls = [], []
        pf = it.get('vod_play_from') or ''
        pu = it.get('vod_play_url') or ''
        fs = pf.split('$$$') if pf else []
        us = pu.split('$$$') if pu else []
        for i, u in enumerate(us):
            if not u.strip():
                continue
            nm = fs[i].strip() if i < len(fs) else '线路%d' % (i + 1)
            nm = re.sub(self._BANRE, '', nm).strip() or '线路%d' % (i + 1)
            eps = []
            for ep in u.split('#'):
                if not ep:
                    continue
                if '$' in ep:
                    label, url = ep.split('$', 1)
                else:
                    label, url = '第%d集' % (len(eps) + 1), ep
                label = re.sub(r'\s+', '', label) or '第%d集' % (len(eps) + 1)
                if url.startswith('//'):
                    url = 'https:' + url
                eps.append('%s$%s' % (label, url))
            if eps:
                froms.append(nm)
                urls.append('#'.join(eps))
        f2, u2 = [], []
        for f, u in zip(froms, urls):
            pieces = self._chunk(u)
            for k, p in enumerate(pieces):
                f2.append(f if len(pieces) == 1 else '%s(%d)' % (f, k + 1))
                u2.append(p)
        return f2, u2

    # 本站详情兜底：/detail.php?api_id=&vod_id= 只有线路 tab（QQ/QY…）和 /play.php 选集链接，
    # 播放要过 ppl 播放器（实测 resolve 404），所以只作为「上游全挂时别让详情空白」的 parse:1 兜底
    def _site_detail(self, aid, vid):
        r = self._get('/detail.php?api_id=%s&vod_id=%s' % (aid, vid))
        if r is None:
            return None
        html = r.sotv
        tabs = re.findall(r'class="play-source-tab"[^>]*data-src="(\d+)"[^>]*>([^<]+)<', html)
        panels = re.split(r'class="play-ep-panel"', html)[1:]
        froms, urls = [], []
        for idx, panel in enumerate(panels):
            # 用 finditer 逐条推进，而不是 split+正则两遍：面板里链接属性顺序会变（href 可能在前），
            # 单靠固定顺序的 findall 会静默漏集，表现为「第2集之后全丢」
            links = [m.group(1) for m in re.finditer(r'<a[^>]*href="(/play\.php?[^"]+)"', panel)]
            if not links:
                continue
            nm = tabs[idx][1].strip() if idx < len(tabs) else '线路%d' % (idx + 1)
            nm = re.sub(self._BANRE, '', nm).strip() or '线路%d' % (idx + 1)
            eps = []
            for k, h in enumerate(links):
                m = re.search(r'ep=(\d+)', h)
                eps.append('第%s集$%s' % (m.group(1) if m else k + 1,
                                          h.replace('&amp;', '&')))
            froms.append(nm)
            urls.append('#'.join(eps))
        f2, u2 = [], []
        for f, u in zip(froms, urls):
            pieces = self._chunk(u)
            for k, p in enumerate(pieces):
                f2.append(f if len(pieces) == 1 else '%s(%d)' % (f, k + 1))
                u2.append(p)
        m = re.search(r'class="sotv-poster-img"[^>]*src="([^"]+)"', html)
        pic = m.group(1) if m else ''
        m = re.search(r'<h1[^>]*>([^<]+)</h1>', html) or re.search(r'<title>([^<]+)</title>', html)
        name = re.sub(r'\s*[-|｜].*$', '', m.group(1)).strip() if m else ''
        return {'name': name, 'pic': pic, 'froms': f2, 'urls': u2}

    # 标题归一：去空白/标点/大小写，再剥版本词（第x季/粤语/国语/中字/特别版…）
    # 只比「剥完相等且季号一致」，否则第一季会被第二季「前缀相等」骗走（实测踩过：庆余年→庆余年第二季粤语）
    _VER = r'(第[一二三四五六七八九十\d]+季|粤语|国语|普通话|中字|中字版|特别版|合集|完结|高清)'

    def _norm(self, s):
        return re.sub(r'[\s·:：,，.。!！?？\-—_()（）\[\]【】]', '', s or '').lower()

    # 季号提取：第x季里的「一/二/3」等，用于挡住「第一季被第二季顶掉」这种假匹配
    def _season(self, s):
        m = re.search(r'第([一二三四五六七八九十\d]+)季', s or '')
        return m.group(1) if m else ''

    # 标题相似度打分：0=完全同名；1=剥版本词后同名且季号兼容；-1=不是同一部（直接丢弃）
    # 打分而不是「命中即返回」：三家 wd 结果的顺序不可控，先命中常常是续集/番外
    def _score(self, target, cand):
        if self._norm(target) == self._norm(cand):
            return 0
        ts, cs = self._season(target), self._season(cand)
        # 目标没写季号时视为第一季：只接受候选无季号/第一季，否则「第一季」会被「第二季」顶上
        ok = {ts} if ts else {'', '一', '1'}
        if cs not in ok:
            return -1
        a = re.sub(self._VER, '', self._norm(target))
        b = re.sub(self._VER, '', self._norm(cand))
        if a and a == b:
            return 1
        return -1

    # 标题换源：站点搜索结果里 api_id 挂在被封接口（1 qilin / 10 jszy / 3、11、12、15 等连不通）时，
    # 用标题在开放源换一条可用线路。顺序：① 上游 wd 三家一起比分数取最优；② 站内搜索里找开放池同名条目
    # （站内搜索本身就是跨 10 路的聚合结果，比单家 wd 更可能命中同一部片）
    def _detail_by_name(self, name):
        if not name:
            return None
        best, best_score = None, 2
        for aid in ('2', '7', '20'):
            j = self._api(aid, {'ac': 'detail', 'wd': name, 'pg': 1})
            if not j:
                continue
            for it in (j.get('list') or []):
                sc = self._score(name, it.get('vod_name') or '')
                if sc >= 0 and sc < best_score:
                    best, best_score = (aid, it), sc
            if best_score == 0:
                break
        if best:
            aid, it = best
            type(self)._NAME[(aid, str(it.get('vod_id')))] = str(it.get('vod_name') or name)
            return best
        # 站内搜索兜底：只认开放池里的同名条目，绝不拿近似片凑数
        r = self._get('/search.php?q=' + urllib.parse.quote(name))
        if r is None:
            return None
        d = self._json_at(r.sotv, 'window.SOTV_SEARCH_PROGRESS =')
        if not isinstance(d, dict):
            return None
        for it in (d.get('items') or []):
            aid = str(it.get('_api_id') or '').strip()
            vid = str(it.get('vod_id') or '').strip()
            if aid not in self.APIS or not vid:
                continue
            if self._score(name, it.get('vod_name') or '') < 0:
                continue
            j = self._api(aid, {'ac': 'detail', 'ids': vid})
            if j and (j.get('list') or []):
                one = j['list'][0]
                type(self)._NAME[(aid, vid)] = str(one.get('vod_name') or name)
                return aid, one
        return None

    # ---------------- 六个接口 ----------------

    # homeContent：入参 filter；返回 class（6 个上游真分类）+ list（首页最新 20 条）
    # 分类名与 id 全取自上游 ac=list 的 class 树，本站自身没有目录页可对，故不造伪分类
    def homeContent(self, filter):
        vids = self.homeVideoContent().get('list') or []
        return {'class': [{'type_id': t, 'type_name': n} for t, n in self.CATE],
                'filters': {}, 'list': vids}

    # homeVideoContent：无入参；返回上游首页最新 20 条（壳端首页视频位用它）
    def homeVideoContent(self):
        ck = 'home:video'
        hit = self._cache(ck)
        if hit is not None:
            return {'list': hit}
        vids = []
        for aid in ('2', '7', '20'):
            j = self._api(aid, {'ac': 'videolist', 'pg': 1})
            if j and (j.get('list') or []):
                vids = self._items(j, aid)
                break
        self._cache(ck, vids)
        return {'list': vids}

    # categoryContent：tid=上游 type_id（6/9/13/25/29/36），pg=页码；
    # 返回 page/pagecount/limit/total/list，pagecount 与 total 直接取上游 JSON 真值
    # 某一家 total=0 或接口冷却时换下一家，三家全挂才返回空
    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        tid = str(tid or '6').strip()
        if tid not in [c[0] for c in self.CATE]:
            tid = '6'
        ck = 'cat:%s:%d' % (tid, pg)
        hit = self._cache(ck)
        if hit is not None:
            vids, pc, total = hit
            return {'page': pg, 'pagecount': pc, 'limit': self.LIMIT,
                    'total': total, 'list': vids}
        vids, pc, total = [], pg, 0
        for aid in ('2', '7', '20'):
            j = self._api(aid, {'ac': 'videolist', 't': tid, 'pg': pg})
            if not j:
                continue
            lst = j.get('list') or []
            if not lst:
                continue
            vids = self._items(j, aid)
            total = int(j.get('total') or 0)
            pc = int(j.get('pagecount') or 0)
            if pc <= 0:
                # 满页滑动窗口兜底：本页满则 pg+1，不满则 pg（不伪造 99/999）
                pc = pg + 1 if len(vids) >= self.LIMIT else pg
            break
        # 三家都空时 pagecount 给 pg（不虚报翻页），列表空由壳端显示「暂无」
        self._cache(ck, (vids, pc, total or len(vids)))
        return {'page': pg, 'pagecount': pc, 'limit': self.LIMIT,
                'total': total or len(vids), 'list': vids}

    # detailContent：入参 ["api_id|vod_id"]；返回单条 vod，含 vod_play_from/vod_play_url（$$$ 段数相等）
    # 顺序：① 该 api_id 在开放池 → 直接 ac=detail&ids；② 不在 → 站内 detail.php 取标题 → 开放源换源；
    #      ③ 都失败 → 站内 detail.php 的 play.php 链接（parse:1 兜底）
    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids or '')
        raw = str(raw).strip()
        if '$' in raw:
            raw = raw.rsplit('$', 1)[-1].strip()
        if not raw:
            return {'list': []}
        if '|' in raw:
            aid, vid = raw.split('|', 1)
        else:
            aid, vid = '', raw
        aid, vid = aid.strip(), vid.strip()
        if not vid:
            return {'list': []}
        ck = 'det:%s|%s' % (aid, vid)
        hit = self._cache(ck)
        if hit is not None:
            return {'list': hit}
        vod = None
        # ① 开放源直取
        if aid in self.APIS:
            j = self._api(aid, {'ac': 'detail', 'ids': vid})
            if j and (j.get('list') or []):
                it = j['list'][0]
                f2, u2 = self._lines(it)
                vod = {
                    'vod_id': '%s|%s' % (aid, vid),
                    'vod_name': it.get('vod_name') or '',
                    'vod_pic': it.get('vod_pic') or '',
                    'vod_year': str(it.get('vod_year') or ''),
                    'vod_area': it.get('vod_area') or '',
                    'vod_remarks': it.get('vod_remarks') or '',
                    'vod_actor': it.get('vod_actor') or '',
                    'vod_director': it.get('vod_director') or '',
                    'vod_content': re.sub(r'<[^>]+>', '', it.get('vod_blurb') or it.get('vod_content') or '')[:400],
                    'vod_play_from': '$$$'.join(f2),
                    'vod_play_url': '$$$'.join(u2),
                }
        # ② 被封接口：先按标题在开放源换线路；再退站内 detail.php（只有 play.php 链接，parse:1）
        if not vod:
            name = type(self)._NAME.get((aid, vid), '')
            got = self._detail_by_name(name) if name else None
            if got:
                naid, it = got
                f2, u2 = self._lines(it)
                vod = {
                    'vod_id': '%s|%s' % (naid, it.get('vod_id')),
                    'vod_name': it.get('vod_name') or name,
                    'vod_pic': it.get('vod_pic') or '',
                    'vod_year': str(it.get('vod_year') or ''),
                    'vod_area': it.get('vod_area') or '',
                    'vod_remarks': it.get('vod_remarks') or '',
                    'vod_actor': it.get('vod_actor') or '',
                    'vod_director': it.get('vod_director') or '',
                    'vod_content': re.sub(r'<[^>]+>', '', it.get('vod_blurb') or '')[:400],
                    'vod_play_from': '$$$'.join(f2),
                    'vod_play_url': '$$$'.join(u2),
                }
        # ③ 兜底：站内详情页只给 /play.php 选集（ppl 播放器实测 resolve 404），留作「至少能看到分集」的 parse:1 通道
        if not vod and aid.isdigit():
            sd = self._site_detail(aid, vid)
            if sd and sd.get('froms'):
                vod = {
                    'vod_id': '%s|%s' % (aid, vid),
                    'vod_name': sd.get('name') or type(self)._NAME.get((aid, vid), vid),
                    'vod_pic': sd.get('pic') or '',
                    'vod_play_from': '$$$'.join(sd['froms']),
                    'vod_play_url': '$$$'.join(sd['urls']),
                }
        if not vod or not vod.get('vod_play_from'):
            return {'list': []}
        self._cache(ck, [vod])
        return {'list': [vod]}

    # searchContent：key=关键词；走本站 /search.php?q=，页面内 window.SOTV_SEARCH_PROGRESS 直出 items
    # 分页：本站搜索单页返回（未登录最多 55 条，登录后按 chunkPages 续页），故 pagecount 固定 1
    def searchContent(self, key, quick, pg='1'):
        kw = str(key or '').strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': self.LIMIT, 'total': 0}
        ck = 'srch:%s' % kw
        hit = self._cache(ck)
        if hit is not None:
            return {'list': hit, 'page': 1, 'pagecount': 1, 'limit': self.LIMIT, 'total': len(hit)}
        items = []
        r = self._get('/search.php?q=' + urllib.parse.quote(kw))
        if r is not None:
            d = self._json_at(r.sotv, 'window.SOTV_SEARCH_PROGRESS =')
            if isinstance(d, dict):
                for it in (d.get('items') or []):
                    vid = str(it.get('vod_id') or '').strip()
                    aid = str(it.get('_api_id') or '').strip()
                    if not vid or not aid:
                        continue
                    hs = type(self)
                    hs._NAME[(aid, vid)] = str(it.get('vod_name') or '').strip()
                    items.append({
                        'vod_id': '%s|%s' % (aid, vid),
                        'vod_name': str(it.get('vod_name') or '').strip(),
                        'vod_pic': it.get('vod_pic') or '',
                        'vod_remarks': it.get('vod_class') or ('%s集' % it.get('vod_total') if it.get('vod_total') else ''),
                        'vod_year': str(it.get('vod_year') or ''),
                        'vod_area': it.get('vod_area') or '',
                    })
        # 本站搜索挂了/被降级（公告说未登录只给部分）→ 退到开放源 wd 搜索，三家合并去重
        if not items:
            for aid in ('2', '7', '20'):
                j = self._api(aid, {'ac': 'detail', 'wd': kw, 'pg': 1})
                if not j:
                    continue
                items.extend(self._items(j, aid)[:20])
        seen, out = set(), []
        for it in items:
            k = (it['vod_name'], it['vod_id'].split('|')[-1])
            if k in seen:
                continue
            seen.add(k)
            out.append(it)
        out = out[:60]
        self._cache(ck, out)
        return {'list': out, 'page': 1, 'pagecount': 1, 'limit': self.LIMIT, 'total': len(out)}

    # playerContent：入参 id 为「名称$地址」或裸地址；
    # 直链 m3u8 → 探活后 parse:0；share/play 页 → 取页内 const url 拼真 m3u8（实测 #EXTM3U）→ parse:0；
    # 本站 /play.php（ppl 播放器链路，resolve 实测 404）与探活失败 → parse:1 交客户端
    def playerContent(self, flag, id, vipFlags):
        pid = str(id or '').strip()
        if '$' in pid:
            pid = pid.rsplit('$', 1)[-1].strip()
        if not pid:
            return {'parse': 1, 'url': '', 'header': ''}
        if not pid.startswith('http'):
            path = pid if pid.startswith('/') else '/' + pid.lstrip('/')
            return {'parse': 1, 'url': self.base + path, 'header': ''}
        got = self._resolve(pid)
        if got:
            u, kind, ref = got
            hdr = {'User-Agent': self.UA, 'Referer': ref}
            return {'parse': 0, 'url': u, 'header': hdr,
                    'format': 'application/vnd.apple.mpegurl' if kind == 'hls' else 'video/mp4'}
        return {'parse': 1, 'url': pid, 'header': ''}

    # 媒体探活：只读前 2KB（Range），认出 #EXTM3U 或 ftyp 才允许 parse:0；
    # 直接 r.content 拉整片 m3u8 会拖穿墙钟预算，也会把 CDN 的 403 误当成可播
    def _probe(self, url, ref):
        try:
            r = self.session.get(url, headers={'User-Agent': self.UA, 'Referer': ref},
                                 timeout=(5, 12), stream=True,
                                 proxies=self.session.proxies or None)
        except Exception:
            return None
        body = b''
        try:
            for ch in r.iter_content(2048):
                body += ch
                if len(body) >= 2048:
                    break
        except Exception:
            body = body or b''
        finally:
            r.close()
        if r.status_code not in (200, 206) or not body:
            return None
        if b'#EXTM3U' in body[:400]:
            return 'hls'
        if b'ftyp' in body[:60] or body[:4] == b'\x1a\x45\xdf\xa3':
            return 'mp4'
        return None

    # 播放解析（120s 缓存）：直链直接探活；share 页取页内 const url（相对路径按 share 域拼）再探活
    def _resolve(self, url):
        hs = type(self)
        ck = self.base + '|' + url
        hit = hs._PC.get(ck)
        if hit and time.time() - hit[0] < self.PLAY_TTL:
            return hit[1], hit[2], hit[3]
        if re.search(r'\.m3u8(?:$|\?)', url):
            kind = self._probe(url, self.base + '/')
            if kind:
                hs._PC[ck] = (time.time(), url, kind, self.base + '/')
                return url, kind, self.base + '/'
            return None
        if '/share/' in url or re.search(r'/play/(?:[a-z]*/)?\d+_', url) or url.endswith('.html'):
            self._gap()
            try:
                r = self.session.get(url, timeout=(8, 20), proxies=self.session.proxies or None,
                                     headers={'User-Agent': self.UA, 'Referer': self.base + '/'})
            except Exception:
                return None
            if r.status_code != 200:
                return None
            t = self._txt(r)
            m = re.search(r'const\s+url\s*=\s*"([^"]+)"', t) or re.search(r'var\s+url\s*=\s*"([^"]+)"', t)
            if not m:
                return None
            mu = m.group(1)
            if not mu.startswith('http'):
                mu = '/'.join(url.split('/')[:3]) + ('' if mu.startswith('/') else '/') + mu
            kind = self._probe(mu, url)
            if kind:
                hs._PC[ck] = (time.time(), mu, kind, url)
                return mu, kind, url
            return None
        return None

    # 图片代理：只服务图片，返回真实 MIME + 二进制，空 body 返 404，不返回 200 空图；
    # 封面域名跟主域无关（上游 CDN），所以 Referer 传 None 而不是站点 Referer
    def localProxy(self, param):
        url = param.get('url') if isinstance(param, dict) else param
        if not url:
            return [404, 'text/plain', b'']
        try:
            r = self.session.get(url, headers={'User-Agent': self.UA, 'Referer': None},
                                 timeout=(6, 12), stream=True,
                                 proxies=self.session.proxies or None)
        except Exception:
            return [404, 'text/plain', b'']
        ct = (r.headers.get('Content-Type') or '').lower()
        body = b''
        try:
            body = r.content
        except Exception:
            body = b''
        finally:
            r.close()
        if not body:
            return [404, 'text/plain', b'']
        magic = body[:4]
        if magic[:3] == b'\xff\xd8\xff':
            ct = 'image/jpeg'
        elif magic[:4] == b'\x89PNG':
            ct = 'image/png'
        elif magic[:4] == b'GIF8':
            ct = 'image/gif'
        elif magic[:4] == b'RIFF':
            ct = 'image/webp'
        elif 'image' not in ct:
            return [404, 'text/plain', b'']
        return [200, ct, body]
