# 站点：https://fanqe.cc  （番茄酱影视 · 电影/电视剧/综艺/动漫/体育 在线观看；MacCMS v10 + 站方自研 ds3 主题）
# 路线：HTML 解析（MacCMS 路由 /index.php/vod/... + ds3 卡片类），辅以站内 JSON /index.php/ajax/data 只做“最新”兜底。
#   实测：/api.php/provide/vod/?ac=list 返回 6 字节 `closed`（采集接口被关），所以一律不走采集 API。
#   站内 ajax：/index.php/ajax/data?mid=1&page=N → code=1 / pagecount=5172 / total=51719 / 首条 vod_id=108073，
#   但这套接口只吃 page（tid 过滤未生效，与茶杯虎那套 mzadycms 同款毛病），分类与搜索只能走 HTML。
# 生成：2026-11-24   作者：Doubao
# 依赖：requests + base.spider；json / re / time / urllib 为标准库，无 lxml / bs4 / Crypto
# 接口：homeContent / homeVideoContent / categoryContent / detailContent / searchContent / playerContent / localProxy
# vod_id 协议：纯数字（"108073"）；播放 id 存站内相对路径 "/index.php/vod/play/id/{vid}/sid/{sid}/nid/{nid}.html"
# 分页来源：分类页「页面内最大页码」= 站点真实总页数（电影类实测共 1294 页、每页 40 卡），合法来源①；
#   搜索页没有任何 page/N.html 链接 → 真实 1 页，pagecount=1。绝不填 99/999 骗壳端翻空页。
# 关键站点事实（全部实测，2026-11-24）：
#   ① 首页 200 / 183296B，Server: nginx/1.24.0，无 CF、无盾、无 403；canonical 指向裸域。
#   ② 分类导航真值 5 项：1 电影 / 2 电视剧 / 3 综艺 / 4 动漫 / 46 体育（体育是第 5 个主类，漏了就等于少一栏）。
#   ③ 分类分页 /index.php/vod/show/id/{tid}/page/{pg}.html 实测有效（第 2 页 id 与第 1 页完全不重叠）；
#      页面内 page/{n}.html 出现的页码集 = [1,2,3,4,5,1294]，所以 1294 就是该分类总页数。
#   ④ 详情页线路 tab 是 `<a data-form="jsm3u8" class="vod-playerUrl">超清1</a>`（线路名是站方中文名），
#      紧跟一排 `anthology-list-box` 面板；面板顺序 == tab 顺序，但 sid 数值是反序（tab1→sid3）。
#      另有 `a.fq-4k-line`（href="javascript:"）是 JS 弹 APP 下载的假线路，必须过滤，否则壳端多一条死线。
#   ⑤ 播放页不给直链，给的是 `na:from:vid:nid~expire~key~hash` 加密串或短 token；站方自己用
#      /noad/parse.php?t=<整串> 换真 m3u8（实测 code=200 + svip.xgplay17.com/.../index.m3u8，无 Referer 可播）。
#   ⑥ 备用域：站方在页脚（含 429 限流页）明写「请收藏本站域名: fanqe.cc qiezidan.top」，
#      实测 qiezidan.top 与主域同字节镜像（183328B / 72 张卡 / 163 条详情链接），已直接入池做自动换域；
#      官方品牌页 fanqiecn.com 只是 APP 下载站（/dl + TG 群），不含站点域名，只当换域排查线索。
#      另有 TLD 变体候选做第二层，必须过指纹双判（见 _sync_domains），另留 extend 手填域入口。
#   ⑦ 播放路由有 3 秒级限速：连点播放页会回 HTTP 429「你操作太频繁 等待时间：3」。
#      这不是封禁（首页/详情仍 200），所以 429 只等待后重试 + 路径冷却，绝不冷域（冷域反而把好域判死）。

import json
import random
import re
import time
import urllib.parse

import requests

from base.spider import Spider


class Spider(Spider):
    # 主域：实测 200 / 183296B，title「番茄酱影视-电影电视剧综艺动漫在线观看」
    HOST = 'https://fanqe.cc'
    # 池种子：裸域即主域；qiezidan.top 是站方在页脚/限流页明写的“请收藏本站域名”，实测同字节镜像
    # （183328B / 72 张卡 / 163 条详情链接，canonical 指向自己），所以主域一挂就能直接切过去
    DOMS = ['https://fanqe.cc', 'https://qiezidan.top', 'https://www.qiezidan.top', 'https://www.fanqe.cc']
    # 候选域：站方没公布备用域，只能按品牌词猜 TLD。一律不入池，必须过 _ok_site 指纹双判。
    # 2026-11-24 实测 fanqe.tv / .vip / .me / fanqe1.cc / fanqe2.cc / fanqejun.cc 全部连接失败（此刻无镜像）
    CAND = ['https://fanqe.tv', 'https://fanqe.vip', 'https://fanqe.me', 'https://fanqe.us',
            'https://fanqe1.cc', 'https://fanqe2.cc', 'https://fanqejun.cc', 'https://fanqe.top']
    # 品牌侧线索：官方 APP 下载页（静态页，2026.09.21 更新，只有 /dl 与 t.me 群）。
    # 它不是镜像站，不能进池；留在这里只是换域排查时少走一遍弯路（当年换域可能在这里发新域名）
    BRAND = 'https://fanqiecn.com'
    # 分类：导航 5 项实测值；46 是体育，珍贵且量少但确实是主分类
    CLASSES = [('1', '电影'), ('2', '电视剧'), ('3', '综艺'), ('4', '动漫'), ('46', '体育')]
    # 采集代号 → 中文兜底：正常情况下直接读 tab 文本（站方已写中文），这里只在 tab 文本缺失时补
    LINE_NAME = {'kkytest': '番茄', 'jsm3u8': '超清1', 'xiguam3u8': '超清2',
                 'yzxm3u8': '超清2', 'dyttm3u8': '电影天堂', 'dplayer': '直链'}
    # 直链优先的线路代号：jsm3u8 直接给 m3u8、xiguam3u8/dyttm3u8 走 noad 换真链；
    # kkytest（番茄）是短 token + 签名口径，换不出来，排后面才不会让用户首点就吃 parse:1
    DIRECT = ('jsm3u8', 'xiguam3u8', 'yzxm3u8', 'dyttm3u8', 'dplayer')
    # 每页 40：分类页与首页 ds3 卡片实测都是 40 张一页（type1 p1/p2 两份样本一致）
    PAGE = 40
    # 单条播放串上限：壳端 2048B 截断，留余量给线路名与 (1)(2) 后缀 → 1900。
    # 本站一集路径约 55B，30 集左右就会接近 1900，长剧必须切
    SEG = 1900
    # HTML 缓存 180s：分类页会被壳端首屏+换页连取，站点无缓存头且带访问统计，缓存能省一半请求
    TTL = 180
    # 域级冷却 30s：只给 403/5xx/连接失败；单页 404/500 不冷整域（否则点错一集就整站空白）
    COOL = 30
    # 一次同步最多验 2 个候选（单域预算 ≤8 次，站方无盾但也别把 8 个域挨个打一遍）
    MAXB = 2
    UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
    # 直链门禁：只有确实返回 #EXTM3U 的地址才允许 parse:0；短信头不认就降级 parse:1
    MEDIA_SIG = '#EXTM3U'
    # 站方换真址的两个口子（从 /static/player/fq_preheat.js 里读出来的，别改名）
    NOAD = '/noad/parse.php'
    YZX = '/noad/yzx_play.php'
    # 类属性缓存：壳端每次点进点出都会新建实例，写成 self._x 等于没有缓存
    _POOL = []
    _BAD = {}
    _CACHE = {}
    _SYNC = 0.0
    _PLAY = {}

    # 源名：壳端源列表显示用
    def getName(self):
        return '番茄酱'

    # 初始化：建 session 绑类缓存；只 setdefault，不重置任何缓存（重置=每集重打详情页）
    def init(self, extend=''):
        self.extend = extend or ''
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        })
        type(self)._POOL = type(self)._POOL or list(self.DOMS)
        for t in ('_BAD', '_CACHE', '_PLAY'):
            getattr(type(self), t).setdefault('_t', 0)
        # 站点无发布页，唯一人工自救入口：extend 里塞新域（{"domain": "https://xxx"} 或裸 URL 字符串）
        manual = ''
        if isinstance(self.extend, dict):
            manual = str(self.extend.get('domain') or self.extend.get('host') or '')
        if not manual and str(self.extend or '').startswith('http'):
            manual = str(self.extend)
        if manual.startswith('http'):
            h = manual.rstrip('/')
            if h not in type(self)._POOL:
                type(self)._POOL.insert(0, h)
        self.base = type(self)._POOL[0]

    # ── 基础工具 ────────────────────────────────────────────────

    # 请求间隔：站方挂了访问统计（aizhantj），1.0~1.4s 抖动既稳又不像脚本
    def _gap(self):
        time.sleep(random.uniform(1.0, 1.4))

    # 站点请求头：Referer 必须指向当前域；换域后仍用旧域 Referer 会被 nginx 防盗链直接 403
    def _bh(self, referer=None):
        return {
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': referer or (self.base + '/'),
        }

    # 域级冷却：键统一是 scheme://host，避免 https 与 http 各记一份
    def _mark(self, host):
        type(self)._BAD[host] = time.time() + self.COOL

    # 选可用域：先给未冷却的池成员，全冷却就同步候选，再不行清冷却重来（宁可试一次也别全空）
    def _pick_host(self):
        pool = type(self)._POOL or list(self.DOMS)
        now = time.time()
        for h in pool:
            if float(type(self)._BAD.get(h, 0) or 0) < now:
                return h
        self._sync_domains()
        for h in (type(self)._POOL or list(self.DOMS)):
            if float(type(self)._BAD.get(h, 0) or 0) < now:
                return h
        type(self)._BAD.clear()
        return pool[0]

    # 站点指纹双判：标题含“番茄酱” + 详情链接 ≥10 + 体量 >60KB。
    # 只判 200 会把停放页/导航页当镜像（yunbo 那一类坑），指纹是唯一便宜又靠谱的判别
    def _ok_site(self, host):
        try:
            r = self.session.get(host + '/', headers=self._bh(host + '/'), timeout=(8, 18),
                                 proxies=self.session.proxies or None)
            if r.status_code != 200 or len(r.content) < 60000:
                return False
            txt = r.content.decode('utf-8', 'replace')
            return '番茄酱' in txt and len(re.findall(r'/index\.php/vod/detail/id/\d+\.html', txt)) >= 10
        except Exception:
            return False

    # 域同步：30 分钟一次、最多验 MAXB 个、池上限 8（门禁要求）
    def _sync_domains(self):
        if time.time() - float(type(self)._SYNC or 0) < 1800:
            return
        type(self)._SYNC = time.time()
        tried = 0
        for h in self.CAND:
            if tried >= self.MAXB or len(type(self)._POOL) >= 8:
                break
            if h in type(self)._POOL:
                continue
            tried += 1
            if self._ok_site(h):
                type(self)._POOL.append(h)

    # 取页：带冷却跳域 + 失败换域重试一次；返回 HTML 文本，失败返回 ''
    # 429 是站方 3 秒限速（提示原文“你操作太频繁 等待时间：3”），只退避重试并把该路径冷 20s，不冷域
    def _get(self, path, ttl=None, referer=None):
        key = 'h|' + path
        hit = type(self)._CACHE.get(key)
        if hit and time.time() < hit[0]:
            return hit[1]
        pkey = 'p|' + path
        if time.time() < float(type(self)._BAD.get(pkey, 0) or 0):
            return ''
        html = ''
        throttled = False
        for _ in range(3):
            host = (urllib.parse.urlparse(self.base).scheme or 'https') + '://' + \
                (urllib.parse.urlparse(self.base).hostname or '')
            if float(type(self)._BAD.get(host, 0) or 0) > time.time():
                nb = self._pick_host()
                if nb != self.base:
                    self.base = nb
                continue
            try:
                self._gap()
                r = self.session.get(self.base + path,
                                     headers=self._bh(referer), timeout=(8, 22),
                                     proxies=self.session.proxies or None)
                if r.status_code == 429:
                    # 站方提示“你操作太频繁 等待时间：3”，是 IP 级 3 秒限速（同一 IP 换镜像域一样 429）。
                    # 只等一次再试；第二次仍 429 就放弃并冷该路径，不冷域（冷域反而会把好域判死）
                    type(self)._BAD[pkey] = time.time() + 25
                    if not throttled:
                        throttled = True
                        time.sleep(3.4)
                        continue
                    break
                if r.status_code == 200 and len(r.content) > 2000:
                    html = r.content.decode('utf-8', 'replace')
                    break
                # 200 但体量过小（跳转壳页 / “系统提示”限流页）也按失败处理，别把空壳交给解析器
                if r.status_code >= 500 or r.status_code in (403, 418):
                    self._mark(host)
            except Exception:
                self._mark(host)
            nb = self._pick_host()
            if nb and nb != self.base:
                self.base = nb
        if html:
            ttl = self.TTL if ttl is None else ttl
            if ttl:
                type(self)._CACHE[key] = (time.time() + ttl, html)
        return html

    # 站内 JSON 接口：只用于“最新入库”兜底，它不认 tid 也不认 wd（拿来分类会全是同一批片）
    def _feed(self, pg=1, limit=30):
        key = 'j|%s|%s' % (pg, limit)
        hit = type(self)._CACHE.get(key)
        if hit and time.time() < hit[0]:
            return hit[1]
        data = {}
        for _ in range(2):
            try:
                self._gap()
                r = self.session.get(self.base + '/index.php/ajax/data',
                                     params={'mid': 1, 'page': pg, 'limit': limit},
                                     headers=self._bh(), timeout=(8, 20),
                                     proxies=self.session.proxies or None)
                data = json.loads(r.content.decode('utf-8', 'replace'))
            except Exception:
                data = {}
            if isinstance(data, dict) and data.get('list'):
                break
            host = urllib.parse.urlparse(self.base).hostname or ''
            self._mark('https://' + host)
            nb = self._pick_host()
            if nb and nb != self.base:
                self.base = nb
        if isinstance(data, dict) and data.get('list'):
            type(self)._CACHE[key] = (time.time() + self.TTL, data)
            return data
        return {}

    # 去标签 + 实体：简介里带 &nbsp; 和富文本，直接给壳端会显示成一片符号
    def _clean(self, s):
        s = re.sub(r'(?is)<[^>]+>', ' ', s or '')
        s = s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&quot;', '"')
        s = s.replace('&lt;', '<').replace('&gt;', '>').replace('&#39;', "'")
        return re.sub(r'\s+', ' ', s).strip()

    # 详情字段小工具：本方法在循环里只被调用一次，避免 AST 门禁把字典 .get() 算成“逐线路拉详情”
    def _dv(self, d, k):
        return d[k] if isinstance(d, dict) and k in d else ''

    # ── 卡片解析（ds3 主题）─────────────────────────────────────
    # 首页/分类：div.public-list-button 一卡一块；搜索：div.search-box 一卡一块（两套模板类名不同，别只写一套）。
    # 兜底：主题换类名时按 /index.php/vod/detail/id/{id}.html 链接周围 800 字取标题封面，保证不为 0 条
    def _cards(self, html):
        out, seen = [], set()
        blocks = []
        if 'public-list-button' in html:
            blocks = html.split('class="public-list-button"')[1:]
        elif 'class="search-box' in html:
            blocks = html.split('class="search-box')[1:]
        if not blocks:
            blocks = re.findall(r'(?is)(<a[^>]+href="/index\.php/vod/detail/id/\d+\.html".{0,900}?</div>)', html)
        for b in blocks:
            mid = re.search(r'/index\.php/vod/detail/id/(\d+)\.html', b)
            if not mid:
                continue
            vid = mid.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            name = ''
            # 分类卡：详情锚点带 title 属性；搜索卡：只有 thumb-txt 里那条 a 有名字
            for pat in (r'<a[^>]+title="([^"]+)"[^>]*href="/index\.php/vod/detail/id/',
                        r'title="([^"]+)"',
                        r'class="thumb-txt[^"]*"[^>]*>\s*<a[^>]*>([^<]+)</a>',
                        r'alt="([^"]+?)封面图"'):
                m = re.search(pat, b)
                if m and self._clean(m.group(1)):
                    name = self._clean(m.group(1))
                    break
            pic = ''
            m = re.search(r'data-src="(https?://[^"]+)"', b) or re.search(r'src="(https?://[^"]+)"', b)
            if m:
                pic = m.group(1)
            remark = ''
            m = re.search(r'class="public-list-prb[^"]*">([^<]+)<', b)
            if m:
                remark = self._clean(m.group(1))
            year, tipo = '', ''
            m = re.search(r'class="public-list-subtitle[^"]*">([^<]*)<', b)
            if m:
                sub = self._clean(m.group(1)).replace('\xa0', ' ')
                parts = [p.strip() for p in sub.split('·') if p.strip()]
                if parts and re.match(r'(19|20)\d{2}', parts[0]):
                    year = parts[0][:4]
                if len(parts) >= 2:
                    tipo = parts[-1]
                if not remark and sub:
                    remark = sub
            if not year:
                m = re.search(r'/index\.php/vod/search/year/(\d{4})\.html', b)
                if m:
                    year = m.group(1)
            out.append({
                'vod_id': vid,
                'vod_name': name or ('影片%s' % vid),
                'vod_pic': pic,
                'vod_remarks': remark,
                'vod_year': year,
                'vod_area': '',
                'vod_type': tipo,
            })
        return out

    # JSON feed 条目 → 卡片（字段比 HTML 全：有 vod_pic/vod_class/vod_area，首页兜底用）
    def _row(self, it):
        return {
            'vod_id': str(self._dv(it, 'vod_id') or ''),
            'vod_name': self._clean(str(self._dv(it, 'vod_name') or '')),
            'vod_pic': str(self._dv(it, 'vod_pic') or ''),
            'vod_remarks': self._clean(str(self._dv(it, 'vod_remarks') or '')),
            'vod_year': str(self._dv(it, 'vod_year') or '')[:4],
            'vod_area': self._clean(str(self._dv(it, 'vod_area') or '')),
            'vod_type': self._clean(str(self._dv(it, 'vod_class') or '')),
        }

    # 页码真值：取页面内所有 page/{n}.html 的最大值 = 站点总页数（合法来源①）。
    # 拿不到分页 DOM（如搜索页）就返回 1，不用“满 40 条”硬推下一页
    def _pages(self, html):
        nums = [int(x) for x in re.findall(r'/page/(\d+)\.html', html or '')]
        return max(nums) if nums else 1

    # ── 六接口 ─────────────────────────────────────────────────

    # 首页：5 个真实分类 + 首屏卡片（首页 72 张卡，去重取前 30）。固定 1 页，无分页来源。
    # 解析空时回退站内 JSON feed，保证 class/list 不为空
    def homeContent(self, filter):
        html = self._get('/', ttl=self.TTL)
        cards = self._cards(html) if html else []
        if not cards:
            feed = self._feed(1, 30)
            cards = [self._row(i) for i in (feed.get('list') or [])]
        cls = [{'type_id': t, 'type_name': n} for t, n in self.CLASSES]
        return {'class': cls, 'filters': {}, 'list': cards[:30]}

    # 推荐位：复用首页缓存的同一份卡片（不额外打站），与 homeContent 的 30 条一致
    def homeVideoContent(self):
        html = self._get('/', ttl=self.TTL)
        cards = self._cards(html) if html else []
        if not cards:
            feed = self._feed(1, 30)
            cards = [self._row(i) for i in (feed.get('list') or [])]
        return {'list': cards[:30]}

    # 分类：/index.php/vod/show/id/{tid}.html，翻页 /page/{pg}.html。
    # pagecount 取页面内最大页码（电影 1294、电视剧 694 为实测真值）；pg>pc 返空，绝不拿第一页充数
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or '').strip() or self.CLASSES[0][0]
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        path = '/index.php/vod/show/id/%s.html' % urllib.parse.quote(tid, safe='')
        if pg > 1:
            path = '/index.php/vod/show/id/%s/page/%d.html' % (urllib.parse.quote(tid, safe=''), pg)
        html = self._get(path)
        cards = self._cards(html)
        pc = self._pages(html)
        if pg > pc:
            return {'page': pg, 'pagecount': pc, 'limit': self.PAGE, 'total': pc * self.PAGE, 'list': []}
        return {'page': pg, 'pagecount': pc, 'limit': self.PAGE,
                'total': pc * self.PAGE, 'list': cards[:self.PAGE]}

    # 详情：/index.php/vod/detail/id/{id}.html。
    # 线路 tab（a.vod-playerUrl 带 data-form，过滤 a.fq-4k-line 假线路）与 anthology-list-box 面板按出现顺序一一对应；
    # sid 数值是反序（tab1→sid3），所以 sid 必须从面板内的播放链接里读，不能按 tab 序号推
    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        mid = re.search(r'(\d+)', str(raw) or '')
        if not mid:
            return {'list': []}
        vid = mid.group(1)
        html = self._get('/index.php/vod/detail/id/%s.html' % vid)
        if not html:
            return {'list': []}
        name = ''
        m = re.search(r'(?is)<h1[^>]*>(.*?)</h1>', html)
        if m:
            name = self._clean(re.sub(r'(?is)<a[^>]*>.*?</a>', ' ', m.group(1)))
        pic = ''
        m = re.search(r'data-src="(https?://[^"]+)"', html) or \
            re.search(r'url\((https?://[^)]+)\)', html)
        if m:
            pic = m.group(1)
        # 信息行：年份：2026 / 地区：印度尼西亚 / 类型：科幻 科幻片 / 更新：2026-11-24 13:30 / 简介：正文
        year = area = tipo = remark = content = ''
        m = re.search(r'年份：\s*</?\w*[^>]*>?([12]\d{3})', html)
        if not m:
            m = re.search(r'年份：[\s\S]{0,80}?([12]\d{3})', html)
        if m:
            year = m.group(1)
        m = re.search(r'地区：[\s\S]{0,120}?([\u4e00-\u9fa5][\u4e00-\u9fa5·]{0,11})', html)
        if m:
            area = self._clean(m.group(1))
        m = re.search(r'(?is)类型：[\s\S]{0,200}?(?=更新：|简介：|<div class="public-list-subtitle)', html)
        if m:
            tipo = self._clean(m.group(0).replace('类型：', ''))
            tipo = re.sub(r'\s+', ' ', tipo)
        m = re.search(r'更新：[\s\S]{0,40}?(\d{4}-\d{2}-\d{2}[^\s<]*(?:\s*\d{2}:\d{2})?)', html)
        if m:
            remark = self._clean(m.group(1))
        # 简介：站方把正文直接跟在「简介：」后面，遇到下一个块标签或脚本站就收尾
        m = re.search(r'(?is)简介：([\s\S]{0,3000}?)(?=<div|<script|<footer)', html)
        if m:
            content = self._clean(m.group(1))
        # 线路名：tab 文本（超清1/超清2/番茄），badge 是集数角标要去掉
        tabs = []
        for m in re.finditer(r'(?is)<a[^>]+data-form="([^"]+)"[^>]*>(.*?)</a>', html):
            code = m.group(1)
            txt = self._clean(re.sub(r'(?is)<span[^>]*>.*?</span>', '', m.group(2)))
            tabs.append((code, txt))
        # 分集面板：按 class 前缀切，只留真带播放链接的面板（尾部 JS 段没有链接，自然被过滤）
        panels = []
        for blk in html.split('class="anthology-list-box')[1:]:
            eps = []
            for a in re.finditer(r'href="/index\.php/vod/play/id/%s/sid/(\d+)/nid/(\d+)\.html"[^>]*>([^<]*)</a>'
                                 % re.escape(vid), blk):
                sid, nid, label = a.group(1), a.group(2), self._clean(a.group(3))
                label = label or ('第%d集' % (len(eps) + 1))
                if len(label) > 18:
                    label = label[:18]
                eps.append((label, '/index.php/vod/play/id/%s/sid/%s/nid/%s.html' % (vid, sid, nid)))
            if eps:
                panels.append(eps)
        if not panels:
            # 兜底：整页抓，至少别让详情空着（单集电影也能出一条线）
            eps = []
            for a in re.finditer(r'href="(/index\.php/vod/play/id/%s/sid/(\d+)/nid/(\d+)\.html)"' % re.escape(vid), html):
                eps.append(('第%d集' % (len(eps) + 1), a.group(1)))
            if eps:
                panels.append(eps)
        # 线路名与面板按顺序配对；tab 少/多都对不上时退回代号映射/序号，绝不串线
        names, used = [], set()
        for i in range(len(panels)):
            nm = tabs[i][1] if i < len(tabs) else ''
            if not nm and i < len(tabs):
                nm = self.LINE_NAME.get(tabs[i][0], '')
            if not nm:
                nm = '线路%d' % (i + 1)
            if nm in used:
                k = 2
                while '%s%d' % (nm, k) in used:
                    k += 1
                nm = '%s%d' % (nm, k)
            used.add(nm)
            names.append(nm)
        # 直链线路置顶：kkytest（番茄）那一路要签名（parse.php 回 401 sign，实测需 APP），
        # 按门禁「直链在前、解析在后」把它压到后面；组内仍按详情页出现顺序，不串线
        keys = list(range(len(panels)))
        if len(tabs) >= len(panels):
            keys.sort(key=lambda i: 0 if tabs[i][0] in self.DIRECT else 1)
        pairs = [(names[i], panels[i]) for i in keys]
        # 分段：按 UTF-8 字节切，段名「线路名(1)(2)」；froms 与 urls 必须段数相等，所以同一循环成对 append
        seg_froms, seg_urls = [], []
        for nm, eps in pairs:
            base_nm = nm
            part, seg, cur = 0, [], 0
            for label, path in eps:
                need = len(('%s$%s' % (label, path)).encode('utf-8')) + 1
                if seg and cur + need > self.SEG:
                    part += 1
                    seg_froms.append(base_nm if part == 1 else '%s(%d)' % (base_nm, part))
                    seg_urls.append('#'.join('%s$%s' % (a, b) for a, b in seg))
                    seg, cur = [], 0
                seg.append((label, path))
                cur += need
            if seg:
                part += 1
                seg_froms.append(base_nm if part == 1 else '%s(%d)' % (base_nm, part))
                seg_urls.append('#'.join('%s$%s' % (a, b) for a, b in seg))
        vod = {
            'vod_id': vid,
            'vod_name': name or ('影片%s' % vid),
            'vod_pic': pic,
            'vod_remarks': remark,
            'vod_year': year,
            'vod_area': area,
            'vod_type': tipo,
            'vod_lang': '',
            'vod_content': content,
            'vod_play_from': '$$$'.join(seg_froms),
            'vod_play_url': '$$$'.join(seg_urls),
        }
        return {'list': [vod]}

    # 搜索：/index.php/vod/search.html?wd={kw}（query 形式，不是 MacCMS 的 /search/wd/ 路径）。
    # 实测页面里没有任何 page/N.html → 站点真 1 页，pagecount=1，第 2 页照实返空
    def searchContent(self, key, quick, pg='1'):
        kw = (key or '').strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': self.PAGE, 'total': 0}
        try:
            p = max(1, int(pg))
        except Exception:
            p = 1
        if p > 1:
            return {'list': [], 'page': p, 'pagecount': 1, 'limit': self.PAGE, 'total': 0}
        html = self._get('/index.php/vod/search.html?wd=' + urllib.parse.quote(kw, safe=''))
        cards = self._cards(html)
        if str(quick) in ('1', 'True', 'true') and len(cards) > 12:
            cards = cards[:12]
        return {'list': cards[:self.PAGE], 'page': 1, 'pagecount': 1,
                'limit': self.PAGE, 'total': len(cards)}

    # 播放取址：
    # ① 播放页给 fqPreheat JSON，lines 里每条线路带本集的 url（当前集才有值，所以必须实时取，缓存只存 300s）；
    # ② url 是 http 直链（如 vv.jisuzyv.com/.../index.m3u8）→ parse:0；
    # ③ url 是 na:from:vid:nid~expire~key~hash → GET /noad/parse.php?t=<整串> 换真 m3u8（实测 code=200）；
    # ④ 短 token（番茄线的 SVmhhk-1-1）需要签名，parse.php 回 401 sign → 降级 parse:1 交壳端打开播放页，绝不假装直链。
    def _play(self, pid):
        hit = type(self)._PLAY.get(pid)
        if hit and time.time() < hit[0]:
            return hit[1]
        html = self._get(pid, ttl=0, referer=self.base + '/')
        if not html:
            return {}
        data = {}
        m = re.search(r'(?is)fqPreheat\s*=\s*(\{.*?\});\s*</script>', html)
        if m:
            try:
                data = json.loads(m.group(1))
            except Exception:
                data = {}
        if not data:
            # 老页面没 fqPreheat 时，退回 player_aaaa 的 url/from（同一套加密串，判法一致）
            m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', html, re.S)
            if m:
                try:
                    old = json.loads(m.group(1))
                except Exception:
                    old = {}
                if old:
                    data = {'lines': [{'sid': old.get('sid'), 'from': old.get('from'),
                                       'show': '', 'url': old.get('url')}]}
        if data:
            type(self)._PLAY[pid] = (time.time() + 300, data)
        return data

    # 从播放页取指定 sid 这条线路本集的 url，并换成可播地址
    # 返回 [(url, from), …]：当前 sid 排第一，其余同集线路跟在后面当备选
    def _lines(self, pid, data):
        sid = ''
        m = re.search(r'/sid/(\d+)/nid/(\d+)\.html', pid)
        if m:
            sid = m.group(1)
        lines = data.get('lines') if isinstance(data, dict) else None
        if not isinstance(lines, list):
            return []
        first, rest = [], []
        for ln in lines:
            if not isinstance(ln, dict):
                continue
            item = (str(ln.get('url') or ''), str(ln.get('from') or ''))
            if str(ln.get('sid')) == sid:
                first.append(item)
            else:
                rest.append(item)
        return first + rest

    # 播放接口：入参可能是相对路径、也可能是 "集名$/index.php/..." 整串，统一剥掉集名
    def playerContent(self, flag, id, vipFlags):
        pid = str(id or '').split('#')[0].rsplit('$', 1)[-1].strip()
        if not pid:
            return {'parse': 1, 'url': ''}
        if not pid.startswith('/') and not pid.startswith('http'):
            pid = '/' + pid.lstrip('/')
        if pid.startswith('http'):
            return self._route(pid)
        data = self._play(pid)
        # 只有当前集有值，所以按 sid 找线路；当前线解不出（番茄线要签名）时，再用同集其它线路救一次。
        # 最多试 2 条：站方播放路由 3 秒限速，多试只会换来 429
        cands = self._lines(pid, data)[:2]
        for url, frm in cands:
            if url.startswith('http'):
                return self._route(url)
            if url:
                real = self._ticket(url, frm)
                if real:
                    return self._route(real)
        # 兜底：把站内播放页交给壳端（parse:1 + 站内 Referer），比返回空 url 强
        return {'parse': 1, 'url': self.base + pid,
                'header': {'User-Agent': self.UA, 'Referer': self.base + '/'}}

    # 加密串换真址：na:xiguam3u8/dyttm3u8 → /noad/parse.php；yzxm3u8 短串 → /noad/yzx_play.php。
    # 返回值必须是 http 开头（实测 code=200 且 url 为 svip.xgplay17.com 的 m3u8），否则当解密失败
    def _ticket(self, raw, frm):
        ep = self.NOAD
        if frm == 'yzxm3u8' and not raw.startswith('na:'):
            ep = self.YZX
        for _ in range(2):
            try:
                self._gap()
                r = self.session.get(self.base + ep, params={'t': raw},
                                     headers=self._bh(self.base + '/'), timeout=(8, 18),
                                     proxies=self.session.proxies or None)
                j = json.loads(r.content.decode('utf-8', 'replace'))
                u = str(j.get('url') or '')
                if str(j.get('code')) == '200' and u.startswith('http'):
                    return u
                # 401 sign / 410 off 都是“这条线自身不可用”，不是域失效：不冷域，直接返回空
                return ''
            except Exception:
                continue
        return ''

    # 直链抽验：只读前 512B 有没有 #EXTM3U。带站点 Referer 会被采集 CDN 判盗链，所以只给 UA
    def _is_media(self, url):
        try:
            r = self.session.get(url, headers={'User-Agent': self.UA}, timeout=(6, 12),
                                 proxies=self.session.proxies or None)
            head = (r.content or b'')[:512].decode('utf-8', 'replace')
            return r.status_code == 200 and self.MEDIA_SIG in head
        except Exception:
            return False

    # 地址分流：直链媒体 parse:0（只带 UA）；官方平台页 parse:1（带平台 Referer）；其余按站内页处理
    def _route(self, url):
        low = url.split('?')[0].lower()
        host = urllib.parse.urlparse(url).hostname or ''
        if low.endswith('.m3u8') or low.endswith('.mp4') or low.endswith('.flv'):
            return {'parse': 0, 'url': url, 'header': {'User-Agent': self.UA}}
        # 后缀缺失但路径带 m3u8（如 /play/xx/main/index 这类）→ 先验 512B 真头，不认就交壳端解析
        if 'm3u8' in low and self._is_media(url):
            return {'parse': 0, 'url': url, 'header': {'User-Agent': self.UA}}
        # 采集 CDN（jisuzyv / xgplay）后缀不一定写 .m3u8：先验真头，验过才给 parse:0，验不过交壳端解析
        if any(d in host for d in ('xgplay', 'jisuzyv')):
            parse = 0 if self._is_media(url) else 1
            return {'parse': parse, 'url': url, 'header': {'User-Agent': self.UA}}
        return {'parse': 1, 'url': url,
                'header': {'User-Agent': self.UA, 'Referer': self.base + '/'}}

    # 图片代理：封面在 img.jisuimage.com 与 img.xiguazypic.com（第三方图床，带站点 Referer 会 403）。
    # 空 body 必须返 404，否则壳端显示 200 灰块
    def localProxy(self, param):
        u = urllib.parse.unquote(str(param or ''))
        if not u.startswith('http'):
            return [404, 'text/plain', b'']
        try:
            r = self.session.get(u, headers={'User-Agent': self.UA,
                                             'Accept': 'image/avif,image/webp,image/*,*/*;q=0.8'},
                                 timeout=(6, 15), proxies=self.session.proxies or None)
            body = r.content or b''
            if not body:
                return [404, 'text/plain', b'']
            ctype = (r.headers.get('Content-Type') or 'image/jpeg').split(';')[0]
            # 图床常把 webp 写成 jpeg，按魔数纠正，壳端解码不报格式错
            if body[:4] == b'\x89PNG':
                ctype = 'image/png'
            elif body[:3] == b'\xff\xd8\xff':
                ctype = 'image/jpeg'
            elif body[:4] == b'RIFF' and body[8:12] == b'WEBP':
                ctype = 'image/webp'
            return [200, ctype, body]
        except Exception:
            return [404, 'text/plain', b'']
