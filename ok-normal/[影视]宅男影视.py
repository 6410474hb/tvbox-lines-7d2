# 站点：https://zndy.top  （「宅男影视 - 极简版」；实测镜像 zngg.top，官方发布页 znys.top）
# 路线：自研极简 PHP 站（不是 MacCMS）：首页 22KB 只有搜索框，全站没有 /index.php/vod/、没有 player_aaaa、没有分类导航，
#       数据只有两个口子 —— 列表 GET /index.php?wd=<词>、详情+播放 GET /play.php?id={vid}&source=official
#       播放走二次协议：详情页内 signingNonce + POST play.php{action:player_sign,nonce,index} → JSON{code:1,url}
# 生成：2026-11-24   作者：Doubao
# 依赖：requests（壳端自带）+ base.spider；json / re / time / random / urllib 均为标准库，无 lxml / bs4
# 接口：homeContent / homeVideoContent / categoryContent / detailContent / searchContent / playerContent / localProxy
# vod_id 协议：纯数字 vid（如 "9995"），也接受 "/play.php?id=9995&source=official" 整串；
#   播放 id 存站内相对路径 "/play.php?id=9995&source=official&index=3"（不带域，换域后不用改库里的历史记录）
# 分页来源：站点搜索固定 20 条且 ?page=2 与第一页完全相同（实测 38792B 同字节）= 没有真分页，
#   因此分类页用「关键词并集 + 本地切片」：N 条按每页 20 切，取不满时按满页滑动窗口 pc=pg+1，绝不写 99。
# 播放形态：POST 拿到的是 https://jx.znys.top/player/?url=<官方平台页(v.qq.com)>，本站自己不吐 m3u8；
#   jx 自己的解析链实测返回「解析失败，请稍后再试」→ 主播放地址取 url 参数里的官方平台页，走 parse:1 交壳端解析。
# 已知限制：① 站点没有分类目录（首页无导航），classes 用「关键词频道」代理，见 CHANNELS 注释；
#   ② 官采条目底层是腾讯/优酷官方页，能否播取决于壳端解析接口，本源只负责拿到官方页地址；
#   ③ 发布页 znys.top 明文给主线路 zngg.top / 备用线路 zndy.top；页脚 znzy.cc 当前 HTTPS 连不上，只作候选。

import json
import random
import re
import time
import urllib.parse

import requests

from base.spider import Spider


class Spider(Spider):
    # 主域：实测 200/22365B、title=宅男影视 - 极简版，无盾无 cookie 无 zstd
    HOST = 'https://zndy.top'
    # 域池：zndy.top(备用线路) + zngg.top(官方主线路，实测同 22365B 同模板) + 两条 www 变体；顺序按「实测可直连」优先
    DOMS = ['https://zndy.top', 'https://www.zngg.top', 'https://zngg.top', 'https://www.zndy.top']
    # 发布页：znys.top 是站方「官方防失联发布页」（7248B，明文写主/备线路域，不用解密）；
    # 这是全站唯一实测可用的换域来源，页脚 contact 链 znzy.cc 复测 ConnectionError，只当补充候选
    PUBS = ['https://znys.top/', 'https://www.znys.top/']
    # 发布页噪音域：埋点 node60.aizhantj.com、官方页 v.qq.com、图床 qpic.cn 等都不是站点镜像
    JUNK = ('aizhantj', 'qq.com', 'qpic', 'ykimg', 'steamsy', 'baidu', 'bytedance',
            'google', 'github', 'jsdelivr', 't.me', 'weibo')
    # 分类：站点没有真目录，只能用关键词频道代理。每个 tid 是一组「同题材高频词」，
    # 搜索是标题子串匹配（实测「斗罗」能命中"枪神斗罗"），所以「的/之/大/新」这类高频词并集能做到 70+ 条，
    # 满足本地切片出 2 页以上；纯题材词（电影/剧/动漫/综艺）实测各 20 条，够 1 页，作为频道语义标签
    CHANNELS = [
        ('1', '热门', ['的', '之', '大', '新']),
        ('2', '电影', ['电影', '剧场版', '大电影']),
        ('3', '剧集', ['剧', '季', '第']),
        ('4', '动漫', ['动漫', '动画', '漫']),
        ('5', '综艺', ['综艺', '晚会', '秀']),
    ]
    # 首页推荐用的高频词：只要 1 次请求就够 20 条，别为首页把 4 个词全拉一遍（首屏会掉到 5s）
    HOME_KW = '的'
    # 每页条数：站点搜索结果固定 20 卡，LIMIT 取 20 才能让 total/pc 与真实条数对齐
    LIMIT = 20
    # 单条播放串上限：壳端 2048B 截断，留 148B 给线路名与分段后缀；
    # 实测《斗罗大陆Ⅱ绝世唐门》180 集，不分段第 60 集之后会被整段截掉
    SEG = 1900
    # 页面缓存：搜索页/关键词页/详情 300s（够壳端翻页复访）；播放页 60s（signingNonce 失效很快，实测 5 分钟后 POST 回 403）
    TTL = 300
    PTTL = 60
    # 失败冷却：域级 30s，冷却期内直接返回空，别让死域把整页拖成 30s 挂死
    COOL = 30
    # 探针上限：发布页最多验证 3 个候选域，避免换域时把 25min 取证预算一次烧完
    MAXB = 3
    UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
    # 类属性缓存：壳端每次调用都新建实例，写成 self._x 等于每次重探站，详情要 2 个请求时会翻倍
    _POOL = []
    _BAD = {}
    _KW = {}
    _CATE = {}
    _DET = {}
    _SRC = {}
    _PL = {}
    _PUBT = 0

    # 源名：壳端源列表显示用，固定站点名，别带版本号（会被当成两个源）
    def getName(self):
        return '宅男影视'

    # 初始化：本站不需要 extend；只建 session 与 setdefault 绑类缓存，绝不重置（重置=每集重探域）
    def init(self, extend=''):
        self.extend = extend or ''
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        })
        type(self)._POOL = type(self)._POOL or list(self.DOMS)
        for t in ('_BAD', '_KW', '_CATE', '_DET', '_SRC', '_PL'):
            getattr(type(self), t).setdefault('_t', 0)
        # base 记当前命中域：Referer、图片代理、播放页拼接都要跟着它走，写死主域换域后全 403
        self.base = type(self)._POOL[0]

    # ── 基础工具 ────────────────────────────────────────────────

    # 统一解码：站点正文 utf-8；前置层偶尔回 gzip/zstd，不解会拿到 28 B5 2F FD 乱码，表现成「首页 0 条」
    def _txt(self, r):
        try:
            body = r.content or b''
        except Exception:
            return ''
        if body[:4] == b'\x28\xb5\x2f\xfd':
            try:
                import zstandard as zstd
                body = zstd.ZstdDecompressor().decompress(body)
            except Exception:
                try:
                    from compression import zstd as _z
                    body = _z.decompress(body)
                except Exception:
                    return ''
        if body[:2] == b'\x1f\x8b':
            import gzip
            try:
                body = gzip.decompress(body)
            except Exception:
                pass
        for enc in ('utf-8', 'gb18030'):
            try:
                return body.decode(enc)
            except Exception:
                continue
        return ''

    # 请求间隔：极简站没盾，但同域 1s 内连击会被 nginx/WAF 限流（实测并发打 4 个 wd 直接空页），
    # 1.0~1.4s 抖动既能避开限流，也不会把 live_check 的 10min 预算吃光
    def _gap(self):
        time.sleep(random.uniform(1.0, 1.4))

    # 站点头：Referer 用当前域；搜索/详情都不校验 Referer，但带上更接近真实浏览器
    def _bh(self, referer=None):
        return {
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': referer or (self.base + '/'),
        }

    # 真内容判定：首页/搜索/详情都必须命中站点特征之一，200 的空壳页与劫持页不算成功
    # （换域时最容易被停放页糊弄：同样是 200，但既没有 宅男影视 也没有 play.php）
    def _ok(self, text):
        if not text:
            return False
        return ('宅男影视' in text) or ('search-input' in text) \
            or ('play.php?id=' in text) or ('极简版' in text)

    # 域冷却：只给整体不可用写；单页 404/500 属于路径级问题，冷整域会连锁把整站判死（v11.3 冷却粒度）
    def _mark(self, host):
        type(self)._BAD[host] = time.time() + self.COOL

    # 选可用域：优先没进冷却的池成员；全在冷却里就先刷发布页，再不行清冷却从头试
    def _pick_host(self):
        pool = type(self)._POOL or list(self.DOMS)
        now = time.time()
        for h in pool:
            if float(type(self)._BAD.get(h, 0) or 0) < now:
                return h
        self._from_public()
        pool = type(self)._POOL or list(self.DOMS)
        for h in pool:
            if float(type(self)._BAD.get(h, 0) or 0) < now:
                return h
        type(self)._BAD.clear()
        return pool[0]

    # 发布页刷新：znys.top 是明文发布页，正文写「官方主线路 zngg.top / 备用线路 zndy.top」，
    # 正则取域后必须过活体校验（只判 200 会把停放页当镜像）；30 分钟内只刷一次，别每次换域都打发布页
    def _from_public(self):
        if time.time() - float(type(self)._PUBT or 0) < 1800:
            return
        type(self)._PUBT = time.time()
        for p in self.PUBS:
            try:
                r = self.session.get(p, headers=self._bh(p), timeout=(8, 15),
                                     proxies=self.session.proxies or None)
                txt = self._txt(r)
            except Exception:
                continue
            cand = []
            for d in re.findall(r'//(?:www\.)?([a-z0-9\-]{2,24}\.(?:top|com|cc|net|tv|io))', txt):
                if any(j in d for j in self.JUNK) or d in cand:
                    continue
                cand.append(d)
            for d in cand[:self.MAXB]:
                h = 'https://' + (d if d.startswith('www.') else 'www.' + d)
                if h in type(self)._POOL or not self._alive(h):
                    continue
                type(self)._POOL.append(h)
            break

    # 活体校验：拉首页看真特征（宅男影视 / search-input 二者任一），别拿 title 单独判（同名停放页很常见）
    def _alive(self, host):
        try:
            self._gap()
            r = self.session.get(host + '/', headers=self._bh(host + '/'),
                                 timeout=(6, 12), proxies=self.session.proxies or None)
            return self._ok(self._txt(r))
        except Exception:
            return False

    # 统一请求：缓存命中 → 冷却跳过 → 失败换域重试。重试只允许一次，同一域死循环会把 60s 预算烧完
    def _req(self, href, referer=None, ttl=None, cache=None, key=None):
        ttl = self.TTL if ttl is None else ttl
        if cache is not None and key:
            hit = cache.get(key)
            if hit and time.time() < hit[0]:
                return hit[1]
        url = href if href.startswith('http') else (self.base + href)
        text, code = '', 0
        for _ in range(2):
            host = urllib.parse.urlparse(url).scheme + '://' + (urllib.parse.urlparse(url).hostname or '')
            if float(type(self)._BAD.get(host, 0) or 0) > time.time():
                nb = self._pick_host()
                if nb != self.base:
                    url = self._rebind(url, nb)
                    self.base = nb
                continue
            try:
                self._gap()
                r = self.session.get(url, headers=self._bh(referer),
                                     timeout=(8, 22), proxies=self.session.proxies or None)
                text, code = self._txt(r), r.status_code
            except Exception:
                text, code = '', 0
            if self._ok(text):
                break
            # 0 与 403/429/5xx 才是域级问题；404/500 空页只可能是这条路径没了，不冷整域
            if code in (0, 403, 407, 429, 502, 503, 504, 520, 521, 522, 523, 524):
                self._mark(host)
            nb = self._pick_host()
            if nb and nb != self.base:
                url = self._rebind(url, nb)
                self.base = nb
        if cache is not None and key and self._ok(text):
            cache[key] = (time.time() + ttl, text)
        return text

    # 换域重绑：把原 URL 的 path+query 搬到新 host 上；只改 self.base 不改 URL 等于没换
    def _rebind(self, url, host):
        p = urllib.parse.urlparse(url)
        return host + (p.path or '/') + (('?' + p.query) if p.query else '')

    # 站内链接统一改写成相对路径：列表/详情里的 href 可能指向已失效的老域，直接沿用会把换域白做
    def _path(self, href):
        if not href:
            return ''
        p = urllib.parse.urlparse(href)
        path = p.path or '/'
        return path + (('?' + p.query) if p.query else '')

    # 去标签 + 还原实体：标题里常有 &amp;、全角空格与 <span>超清</span> 角标，不清会让壳端显示成一串标签
    def _clean(self, s):
        s = re.sub(r'(?is)<[^>]+>', '', s or '')
        s = s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&#8211;', '-')
        s = re.sub(r'&#\d+;', '', s)
        return re.sub(r'\s+', ' ', s).strip()

    # ── 列表解析 ────────────────────────────────────────────────

    # 卡片解析：搜索页结果是 <a href="play.php?id=NNN&source=official" class="card" title="播放《片名》"> 的重复块，
    # 按 '<a href="play.php?' 切块逐块取 id/名/图/角标，比整串大正则稳（卡片顺序不会整体错位）。
    # 图是腾讯/优酷图床（qpic / ykimg），实测 200 + image/jpeg 2.3MB，可直接给壳端
    def _cards(self, text):
        out, seen = [], set()
        for blk in (text or '').split('<a href="play.php?')[1:]:
            m = re.match(r'id=(\d+)(?:&amp;|&)source=([a-z]+)', blk)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            name = ''
            mn = re.search(r'title="播放《([^》]{1,40})》"', blk)
            if mn:
                name = self._clean(mn.group(1))
            if not name:
                ma = re.search(r'(?is)alt="([^"]{1,40})"', blk)
                name = self._clean(ma.group(1)) if ma else ''
            if not name:
                continue
            pic = ''
            mp = re.search(r'<img[^>]+src="([^"]+)"', blk)
            if mp:
                pic = mp.group(1).replace('&amp;', '&')
            rem = []
            for t in re.findall(r'<span class="tag[^"]*">([^<]{1,10})</span>', blk):
                t = self._clean(t)
                if t and t not in rem:
                    rem.append(t)
            seen.add(vid)
            out.append({'vod_id': vid, 'vod_name': name, 'vod_pic': pic,
                        'vod_remarks': '·'.join(rem[:2])})
        # 第二入口：站点改版把 title="播放《…》" 挪走时（例如换成 <h3>/aria-label 或纯文本），
        # 第一路会整体空手；这里改成按「整段 a 标签」扫 href + 片名，两条路互为兜底，别只留一条
        if len(out) < 3:
            out, seen = [], set()
            for m in re.finditer(r'(?is)<a href="([^"]*play\.php[^"]*)"[^>]*>(.{0,900}?)</a>', text or ''):
                href, inner = m.group(1), m.group(2)
                mid = re.search(r'id=(\d+)', href)
                if not mid or mid.group(1) in seen:
                    continue
                vid = mid.group(1)
                name = ''
                ma = re.search(r'aria-label="播放《([^》]{1,40})》"', inner) \
                    or re.search(r'(?is)<h3[^>]*>(.*?)</h3>', inner) \
                    or re.search(r'(?is)alt="([^"]{1,40})"', inner)
                if ma:
                    name = self._clean(ma.group(1))
                if not name:
                    continue
                mp = re.search(r'<img[^>]+src="([^"]+)"', inner)
                seen.add(vid)
                out.append({'vod_id': vid, 'vod_name': name,
                            'vod_pic': mp.group(1) if mp else '', 'vod_remarks': ''})
        return out

    # 关键词页：/index.php?wd=<词> 一次固定回 20 卡（真端点，别试 /search?wd= 或 /vodsearch）；
    # 结果缓存按「词」存，多个频道共用同词时只打一次站
    def _kw(self, kw):
        kw = (kw or '').strip()
        if not kw:
            return []
        body = self._req('/index.php?wd=' + urllib.parse.quote(kw),
                         cache=type(self)._KW, key='k|' + kw)
        return self._cards(body)

    # 频道并集：按 CHANNELS[tid] 的词列表顺序取，边取边判「够不够这一页 + 是否还有下一页」；
    # 够 pg*LIMIT+1 条就停（说明本页满 → pc=pg+1），词用完则按真实条数算 pc（本地切片，不伪造）
    def _channel(self, tid, pg):
        kws = []
        for t, _n, ks in self.CHANNELS:
            if t == tid:
                kws = ks
                break
        if not kws:
            kws = self.CHANNELS[0][2]
        need = pg * self.LIMIT + 1
        lst, seen, done = [], set(), True
        for kw in kws:
            for it in self._kw(kw):
                if it['vod_id'] in seen:
                    continue
                seen.add(it['vod_id'])
                lst.append(it)
            if len(lst) >= need:
                done = False
                break
        if done:
            pc = max(1, (len(lst) + self.LIMIT - 1) // self.LIMIT)
        else:
            pc = pg + 1
        return lst[(pg - 1) * self.LIMIT: pg * self.LIMIT], pc, len(lst)

    # ── 六接口 ─────────────────────────────────────────────────

    # 首页：返回 5 个关键词频道 + 热门词 '的' 的 20 条。
    # 为什么首页只用一个词：4 个词串行要 5s+，首屏会明显卡；分类页再按需补齐并集（缓存共用，不重复打站）
    def homeContent(self, filter):
        cls = [{'type_id': t, 'type_name': n} for t, n, _k in self.CHANNELS]
        return {'class': cls, 'filters': {}, 'list': self._kw(self.HOME_KW)[:self.LIMIT]}

    # 推荐位：壳端首屏单独调用一次，复用同一关键词缓存，不再打第二次站
    def homeVideoContent(self):
        return {'list': self._kw(self.HOME_KW)[:self.LIMIT]}

    # 分类：站点没有分类目录，tid 对应关键词频道；分页用「关键词并集 + 本地切片」，
    # pc 来自真条数（词取尽时）或满页滑动窗口（本页满则 pg+1），不写 99 也不 max(pc,pg) 造假
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or '').strip() or self.CHANNELS[0][0]
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        pg = max(1, pg)
        lst, pc, n = self._channel(tid, pg)
        return {'page': pg, 'pagecount': pc, 'limit': self.LIMIT,
                'total': max(n, pc * self.LIMIT), 'list': lst}

    # 详情：/play.php?id={vid}&source=official → 名称/封面/年份/分类/简介 + 选集数组。
    # 选集名只有「第N集」，播放 id 只能靠 index（POST play.php 的 index 就是它，顺序不可打乱）
    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        mid = re.search(r'(\d+)', str(raw) or '')
        if not mid:
            return {'list': []}
        vid = mid.group(1)
        body = self._req('/play.php?id=%s&source=official' % vid,
                         ttl=self.PTTL, cache=type(self)._PL, key='pl|' + vid)
        if not body:
            return {'list': []}
        name = ''
        mo = re.search(r'(?is)<h1 class="info-title">(.*?)</h1>', body)
        if mo:
            name = self._clean(mo.group(1))
        if not name:
            mt = re.search(r'(?is)<title>正在播放:\s*(.*?)\s*-', body)
            name = self._clean(mt.group(1)) if mt else ''
        pic = ''
        mp = re.search(r'const watchPic = "([^"]*)"', body)
        if mp:
            pic = mp.group(1)
        else:
            mp = re.search(r'<img[^>]+class="poster"[^>]+src="([^"]+)"', body)
            if mp:
                pic = mp.group(1)
        # 元数据：<p>年份: <span>2023</span></p> / <p>分类: <span>动漫</span></p>，通用取值再映射字段
        meta = {}
        for k, v in re.findall(r'<p>([^<:：]{1,6})[:：]\s*<span>(.*?)</span></p>', body):
            meta[self._clean(k)] = self._clean(v)
        year = re.sub(r'\D', '', meta.get('年份', ''))[:4]
        vtype = meta.get('分类', '')
        area = meta.get('地区', '')
        actor = meta.get('主演', '')
        cont = ''
        mc = re.search(r'(?is)<p id="vod-description"[^>]*>(.*?)</p>', body)
        if mc:
            cont = self._clean(mc.group(1))
        rem = ''
        mtag = re.search(r'<span class="tag tag-red">([^<]{1,10})</span>', body)
        if mtag:
            rem = self._clean(mtag.group(1))
        elif vtype:
            rem = vtype
        # 选集：const episodes = [{"name":"第1集"},…]；只取 name，顺序即 index
        eps = []
        me = re.search(r'const episodes = (\[[^\]]*\]);', body)
        if me:
            try:
                for it in json.loads(me.group(1)):
                    nm = (it or {}).get('name') or ''
                    nm = self._clean(nm) or '第%d集' % (len(eps) + 1)
                    eps.append(nm)
            except Exception:
                eps = []
        if not eps:
            eps = ['正片']
        # 线路分组：站方用 watchSource 标记资源线（实测只有 official；公告「正在使用所选资源搜索中」暗示将来可能多线），
        # 一律按 sid 分组再拼 $$$，别把不同 source 的集数混进同一条线里（混了就是串集）
        msid = re.search(r'const watchSource = "([a-z0-9]{1,12})"', body)
        sid = msid.group(1) if msid else 'official'
        groups = {sid: []}
        for i, nm in enumerate(eps):
            if len(nm) > 18:
                nm = nm[:18]
            groups[sid].append((nm, '/play.php?id=%s&source=%s&index=%d' % (vid, sid, i)))
        # 播放串分段：单条超过 1900B 壳端截断，180 集长剧必须切段，段名沿用线路名加序号，段间顺序不能乱
        froms, urls = [], []
        for sid2, items in groups.items():
            seg, cur = [], 0
            for nm, pth in items:
                need = len(('%s$%s' % (nm, pth)).encode('utf-8')) + 1
                if seg and cur + need > self.SEG:
                    urls.append('#'.join('%s$%s' % (a, b) for a, b in seg))
                    froms.append('宅男影视' if not froms else '宅男影视(%d)' % (len(froms) + 1))
                    seg, cur = [], 0
                seg.append((nm, pth))
                cur += need
            if seg:
                urls.append('#'.join('%s$%s' % (a, b) for a, b in seg))
                froms.append('宅男影视' if not froms else '宅男影视(%d)' % (len(froms) + 1))
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_remarks': rem,
            'vod_year': year,
            'vod_area': area,
            'vod_type': vtype,
            'vod_actor': actor,
            'vod_content': cont,
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join(urls),
        }
        return {'list': [vod]}

    # 搜索：真端点是 /index.php?wd=（首页表单 action 就是 index.php + name=wd），
    # 实测 ?page=2 与第一页同字节 → 只有 1 页，pagecount 固定 1，不伪造翻页
    def searchContent(self, key, quick, pg='1'):
        kw = (key or '').strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': self.LIMIT, 'total': 0}
        lst = self._kw(kw)
        if str(quick) in ('1', 'True', 'true') and len(lst) > 12:
            lst = lst[:12]
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': self.LIMIT, 'total': len(lst)}

    # 播放：入参是「第1集$/play.php?id=9995&source=official&index=0」整串，先剥 $ 与 #，
    # 再 ① GET 播放页拿 signingNonce（同时种下 ZNYS_PLAYER cookie）② POST play.php 换播放地址。
    # 两个坑：① nonce 失效很快（实测 5 分钟后回 403「播放授权已失效」）→ nonce 页只缓存 60s，403 时丢缓存重取一次；
    #        ② POST 回的是 jx.znys.top/player/?url=<官方平台页>，不是 m3u8，所以只能 parse:1；
    #           jx 自己的 analysis.php 实测回「解析失败，请稍后再试」，所以把 url 参数里的官方页当主地址
    def playerContent(self, flag, id, vipFlags):
        pid = str(id or '').split('#')[0].rsplit('$', 1)[-1].strip()
        if not pid:
            return {'parse': 1, 'url': ''}
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(pid).query)
        vid = (qs.get('id') or [''])[0]
        src = (qs.get('source') or ['official'])[0]
        try:
            idx = int((qs.get('index') or ['0'])[0])
        except Exception:
            idx = 0
        if not vid:
            m = re.search(r'id=(\d+)', pid)
            if not m:
                return {'parse': 1, 'url': self.base + pid if pid.startswith('/') else pid}
            vid = m.group(1)
        url = self._sign(vid, src, idx)
        if not url:
            return {'parse': 1, 'url': self.base + '/play.php?id=%s&source=%s&index=%d' % (vid, src, idx)}
        inner = (urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get('url') or [''])[0]
        if inner.startswith('http'):
            return {'parse': 1, 'url': inner,
                    'header': {'User-Agent': self.UA, 'Referer': 'https://v.qq.com/'}}
        return {'parse': 1, 'url': url, 'header': {'User-Agent': self.UA, 'Referer': self.base + '/'}}

    # 播放授权：GET 播放页取 nonce → POST action=player_sign。403 是 nonce 过期（不是域死），
    # 必须丢缓存重取一次再签；不能在这里 _mark 域，否则一次过期会把整站冷 30s（v11.3 冷却粒度）
    def _sign(self, vid, src, idx):
        page = self._nonce_page(vid)
        for _ in range(2):
            nonce = re.search(r'signingNonce\s*=\s*"([0-9a-fA-F]{16,64})"', page or '')
            if not nonce:
                return ''
            host = urllib.parse.urlparse(self.base).scheme + '://' + \
                (urllib.parse.urlparse(self.base).hostname or '')
            if float(type(self)._BAD.get(host, 0) or 0) > time.time():
                self.base = self._pick_host()
                page = self._nonce_page(vid)
                continue
            try:
                self._gap()
                r = self.session.post(self.base + '/play.php',
                                      data={'action': 'player_sign', 'nonce': nonce.group(1),
                                            'index': str(idx)},
                                      headers={'User-Agent': self.UA,
                                                'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
                                                'Accept': 'application/json, text/javascript, */*; q=0.01',
                                                'X-Requested-With': 'XMLHttpRequest',
                                                'Referer': self.base + '/play.php?id=%s&source=%s' % (vid, src),
                                                'Origin': self.base},
                                      timeout=(8, 20), proxies=self.session.proxies or None)
                if r.status_code == 403:
                    type(self)._PL.pop('pl|' + vid, None)
                    page = self._nonce_page(vid)
                    continue
                data = r.json() or {}
                if data.get('code') == 1 and data.get('url'):
                    return str(data.get('url'))
                return ''
            except Exception:
                type(self)._PL.pop('pl|' + vid, None)
                page = self._nonce_page(vid)
                continue
        return ''

    # nonce 页：单独走一次带缓存的 GET；缓存键与详情共用（详情也是同一张播放页，不重复打站）
    def _nonce_page(self, vid):
        return self._req('/play.php?id=%s&source=official' % vid,
                         ttl=self.PTTL, cache=type(self)._PL, key='pl|' + vid)

    # 图片代理：封面实测三种图床（腾讯 vcover-vt-pic.puui.qpic.cn、爱奇艺 pic2.iqiyipic.com、优酷 m.ykimg.com），
    # 坑：带站点 Referer 打爱奇艺图床直接 403 + 349B html，去掉 Referer 才回 200 + image/png（692KB），
    # 所以这里**绝不带 Referer**；空 body 返 404（返回 200 空图壳端显示灰块）
    def localProxy(self, param):
        u = urllib.parse.unquote(str(param or ''))
        if not u.startswith('http'):
            return [404, 'text/plain', b'']
        try:
            r = self.session.get(u, headers={'User-Agent': self.UA,
                                             'Accept': 'image/*,*/*;q=0.8'},
                                 timeout=(6, 15), stream=False,
                                 proxies=self.session.proxies or None)
            body = r.content or b''
            if not body:
                return [404, 'text/plain', b'']
            ctype = (r.headers.get('Content-Type') or 'image/jpeg').split(';')[0]
            return [r.status_code if r.status_code in (200, 206) else 200, ctype, body]
        except Exception:
            return [404, 'text/plain', b'']
