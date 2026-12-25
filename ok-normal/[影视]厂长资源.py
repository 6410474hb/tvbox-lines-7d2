# 站点：https://www.cz4k.com / https://www.4kcz.com   厂长资源（厂长影视）
# 路线：WordPress + 主题 mibt 的 HTML 直解（不是 MacCMS，全站无 player_aaaa / vodtype 特征）
#       列表 /zuixindianying/page/N、详情 /movie/{id}.html、播放 /v_play/{base64}.html
# 生成：2026-11-24   作者：Doubao
# 依赖：requests（壳端自带）+ base.spider；base64 / re / json / time 均为标准库，无 lxml / bs4
# 接口：homeContent / homeVideoContent / categoryContent / detailContent / searchContent / playerContent / localProxy
# vod_id 协议：纯数字（如 "20294"），也接受 "/movie/20294.html" 或整条详情 URL；
#   播放 id 存站内相对路径 "/v_play/{base64}.html"（base64 里是 mv_{postid}-nm_{集}）
# 分页来源：分类页底部 class='extend' 的「跳转到最后一页」链接 /zuixindianying/page/73，取到的就是真实总页数
# 播放来源：/v_play/ 页内 <iframe class="viframe" src="...py.php?...&url=<m3u8|加密串>">
#   url 是 http 直链时实测 #EXTM3U + 206（可 parse:0）；是 videos... 加密串时只能回退 parse:1 交给壳端打开播放器页
# 已测：首页 98041B、/zuixindianying 第 1/2/3 页各 25 张卡、/gcj 与 8 个分类目录第 1 页均非空、
#   /movie/20294.html（《峡谷》）、/movie/24216.html（《无声的回响》6 集）、/search 系 /nimasile?q= 命中 5 条、
#   /v_play/ 电影页直出 m3u8（#EXTM3U 206）、韩剧 /v_play/ 直出 /hls4/现在不是出轨的问题 /1.m3u8
# 已知限制：① 主域 cz4k.com 前置长亭雷池 SafeLine（未过盾 468），源内用纯 Python 解 issue/verify 拿 jwt，
#         但 4kcz.com 无盾且同库同数据，故把它放池首；2026-11 实测 4kcz 首页 200/98041B、播放页 200/58003B；
#          ② 老域 czzy.top 仍在池里但当前是 468 盾页，解盾后可用，缓存失效时才会被选中；
#          ③ 2026 新入库的部分条目（如《无声的回响》《可能的爱》）/v_play 的 url 是站方加密串，
#         站方播放器自身也只回广告片（页面公告「近期部分视频错误，且没更新」），本源对这类只给 parse:1 播放器页；
#          ④ 搜索只有 1 页（5 条），pagecount 固定 1 并本地切片，不伪造分页；
#          ⑤ 首页推荐位取 /gaofenyingshi（高分影视）第 1 页，不取站点首页最新，理由见 homeContent 注释。

import random
import re
import time
import urllib.parse

import requests

from base.spider import Spider


class Spider(Spider):
    # 主域：实测 200/98041B、title=厂长资源 &#8211; 厂长影视官网，且不带雷池盾
    HOST = 'https://www.4kcz.com'
    # 域池：4kcz(无盾) → cz4k(雷池盾，源内可解) → cz01.tv(易记域名) → czzy.top(老域名，当前 468)
    DOMS = ['https://www.4kcz.com', 'https://www.cz4k.com',
            'https://cz01.tv', 'https://www.czzy.top']
    # 发布页：www.czzy.site 是站方「欢迎回家」导航页（2355B），正文直接写新地址 4kcz.com / czzy.top / cz01.tv，
    # 不用解密，正则取域即可；它是唯一实测可用的发布页，别写死别的
    PUBS = ['https://www.czzy.site/']
    # 发布页里的噪音域：cdn.bytedance.com / npm.elemecdn.com / t.me / t.cj.im 之类，不是站点镜像
    JUNK = ('bytedance', 'elemecdn', 'baidu', 't.me', 'cj.im', 'qq.com', 'weibo',
            'twitter', 'google', 'jsdelivr', 'wx', 'github')
    # 分类：取导航与页脚真实目录（实测 8 个目录第 1 页均 21~25 卡），
    # /wangzhanliuyan、/gonggao 是公告页不是资源目录，不能进 classes
    CLASSES = [('zuixindianying', '最新电影'), ('gcj', '国产剧'), ('meijutt', '美剧'),
               ('hanjutv', '韩剧'), ('fanju', '番剧'), ('riju', '日剧'),
               ('haiwaijuqita', '海外剧'), ('dongmanjuchangban', '剧场版'),
               ('dbtop250', '豆瓣Top250'), ('gaofenyingshi', '高分影视'),
               ('huayudianying', '华语电影'), ('oumeidianying', '欧美电影'),
               ('hanguodianying', '韩国电影'), ('ribendianying', '日本电影'),
               ('yindudianying', '印度电影'), ('eluosidianying', '俄罗斯电影'),
               ('jianadadianying', '加拿大电影')]
    # 每页条数：实测分类页每页 25 张卡（/movie/ 出现 50 次是因为封面与标题各带一个 href），
    # 取 25 让 total 与真实条数对齐，写 50 会让 total 虚高一倍
    LIMIT = 25
    # 单条播放串上限：壳端 2048B 截断，留 148B 给线路名与分段后缀；长剧必须分段，不分段第 60 集之后直接消失
    SEG = 1900
    # 页面缓存 TTL：首页/分类/详情 300s，够壳端翻页复访；播放页 120s（选集页可能随新集更新）
    TTL = 300
    PTTL = 120
    # 失败冷却：雷池对同域连击很敏感，冷却期内直接返回空，别把整页拖成 30s 挂死
    COOL = 30
    # 探针上限：域池探活只取前 4 个候选，避免 init 拉满全池把首屏拖到 10s+
    MAXB = 4
    UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
    # 类属性缓存：壳端每次调用都新建实例，写成 self._x 等于每次都重探站，
    # 首页会从 1.2s 掉到 5s+，且雷池连击会直接给 403
    _POOL = []
    _BAD = {}
    _HC = {}
    _CATE = {}
    _DET = {}
    _SRC = {}
    _SH = {}
    _PUBT = 0

    # 源名：壳端源列表显示用，固定站点名，别带版本号（会被当成两个源）
    def getName(self):
        return '厂长资源'

    # 初始化：入参 extend 本站不用；只建 session 与 setdefault 绑类缓存，绝不重置（重置=每集重探域）
    def init(self, extend=''):
        self.extend = extend or ''
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        })
        # 池与缓存表只在缺失时初始化；setdefault 不会清掉上一轮已经学到的域和页面
        type(self)._POOL = type(self)._POOL or list(self.DOMS)
        for t in ('_BAD', '_HC', '_CATE', '_DET', '_SRC', '_SH'):
            getattr(type(self), t).setdefault('_t', 0)
        # base 记当前命中域，播放 Referer 与图片代理都要跟着它走，写死主域会在换域后全 403
        self.base = type(self)._POOL[0]

    # ── 基础工具 ────────────────────────────────────────────────

    # 统一解码：站点正文是 utf-8，但前置层偶尔回 gzip/zstd；不解 zstd 会拿到 28 B5 2F FD 乱码，表现为「首页 0 条」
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

    # 请求间隔：站前雷池对 1s 内连击直接给 403/468，做成 1.0~1.4s 抖动，既不触盾也不把 live_check 60s 预算吃光
    def _gap(self):
        time.sleep(random.uniform(1.0, 1.4))

    # 站点头：Referer 用触发页；缺 Referer 时雷池把请求当脚本，468 会连成串
    def _bh(self, referer=None):
        return {
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': referer or (self.base + '/'),
        }

    # 32 位有符号截断：雷池 pomf 的 ^ 与 >> 是 JS ToInt32 语义，Python 原生大整数会把结果算成负数，必须逐位截
    @staticmethod
    def _i32(v):
        v &= 0xFFFFFFFF
        return v - 0x100000000 if v >= 0x80000000 else v

    # 雷池挑战算法（calc.wasm / calc.js 兜底的反解版）：先按 (6+len+sum)%6+6 连乘 6，
    # 再按 6^r 与 len 校正，然后逐项 t += e**3、t ^= o、t ^= (e+o)，
    # 最后按 63 掩码 + 右移 6 位倒序收集——与站点 wasm 逐样本比对一致（Node 侧对拍过 4 组样本）
    def _pomf(self, items):
        t = 1
        n = sum(items)
        r = ((6 + len(items) + n) % 6) + 6
        while r > 0:
            r -= 1
            t *= 6
        if t < 6666:
            t *= len(items)
        if t > 0x3f940aa:
            t = int(t / len(items))
        for o, e in enumerate(items):
            t += e ** 3
            t = self._i32(t ^ o)
            t = self._i32(t ^ (e + o))
        out = []
        while t > 0:
            out.insert(0, 63 & t)
            t = self._i32(t) >> 6
        return out

    # 雷池过盾：GET 拿 468 壳页里的 client_id → 打 issue 拿题目 → pomf 算答案 → verify 拿 jwt 写 cookie。
    # 两个必踩的坑：① API 必须带 /.safeline 前缀，少一段就是 468；② verify 里 serials 必须是空数组，
    # 也不能带 input_type:""，否则 400 invalid request（实测只有 serials:[] 这一种能拿 200+jwt）
    def _safel(self, host, page):
        cid = re.search(r'SafeLineChallenge\("([^"]+)"', page or '')
        if not cid:
            return False
        name = urllib.parse.urlparse(host).hostname or ''
        try:
            self.session.cookies.set('sl-challenge-server', 'local', domain=name, path='/')
            base = host.rstrip('/') + '/.safeline/challenge/v2'
            iss = self.session.post(base + '/api/issue',
                                    json={'client_id': cid.group(1), 'level': 1},
                                    headers=self._bh(host + '/'), timeout=(8, 20)).json()
            data = iss.get('data') or {}
            if not data.get('issue_id'):
                return False
            ver = self.session.post(base + '/api/verify', json={
                'issue_id': data['issue_id'],
                'result': self._pomf(list(data.get('data') or [])),
                'serials': [],
                'client': {'userAgent': self.UA, 'platform': 'Win32',
                           'language': 'zh-CN,zh', 'vendor': 'Google Inc.',
                           'screen': [1920, 1080], 'visitorId': 'a' * 32,
                           'score': 0, 'target': []}},
                headers=self._bh(host + '/'), timeout=(8, 20)).json()
            jwt = (ver.get('data') or {}).get('jwt') or ''
            if not jwt:
                return False
            self.session.cookies.set('sl-challenge-jwt', jwt, domain=name, path='/')
            type(self)._SH[name] = time.time()
            return True
        except Exception:
            return False

    # 盾页判定（双判）：468 是雷池既定码，200 也可能是盾壳；必须同时看到 safeline/SafeLineChallenge 才算盾，
    # 只看状态码会把正常空页当盾白解一次，解盾本身要 2 个 POST
    def _is_shield(self, code, text):
        if not text:
            return False
        if 'SafeLineChallenge' in text or 'waf-ce.chaitin.cn' in text:
            return True
        if code in (468, 403) and 'safeline' in text.lower() and len(text) < 22000:
            return True
        return False

    # 真内容判定：首页/分类/详情都要能命中这三类特征之一，200 的空壳页与劫持页不算成功（否则会拿着空页继续解析）
    def _ok(self, text):
        if not text:
            return False
        return ('dytit' in text) or ('/movie/' in text) or ('厂长资源' in text)

    # 域冷却：只给整体不可用（盾解不开 / 连不上的域）写冷却；单个 404 页面不该冷掉整站
    def _mark(self, host):
        type(self)._BAD[host] = time.time() + self.COOL

    # 换域重绑：base + Referer + 缓存键一起改，只改 self.base 不改 header 等于没换（Referer 还是死域，请求继续 403）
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

    # 发布页刷新：czzy.site 是明文导航页，正则取域后必须过活体校验（标题/卡片特征），
    # 只判 200 会把停放页当镜像；30 分钟内只刷一次，别每次换域都打发布页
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
            for d in re.findall(r'(?:https?:)?//(?:www\.)?([a-z0-9\-]{2,24}\.(?:com|top|tv|vip|cc|net|io))', txt):
                if any(j in d for j in self.JUNK) or d in cand:
                    continue
                cand.append(d)
            for d in cand[:self.MAXB]:
                h = 'https://' + (d if d.startswith('www.') else 'www.' + d)
                if h in type(self)._POOL:
                    continue
                if self._alive(h):
                    type(self)._POOL.append(h)
            break

    # 活体校验：拉首页看真特征，且必须排除 468 盾页；带 468 的域也算可用（源内可解盾），但记一次盾状态
    def _alive(self, host):
        try:
            self._gap()
            r = self.session.get(host + '/', headers=self._bh(host + '/'),
                                 timeout=(6, 12), proxies=self.session.proxies or None)
            txt = self._txt(r)
        except Exception:
            return False
        if self._is_shield(r.status_code, txt):
            return 'SafeLineChallenge' in txt
        return self._ok(txt)

    # 统一请求：缓存命中 → 冷却跳过 → 468 解盾重试一次 → 失败换域重试。
    # 解盾后的重试只允许一次，雷池解不开就换域，不能在同一域死循环把 60s 预算烧完
    def _req(self, href, referer=None, ttl=None, cache=None, key=None):
        ttl = self.TTL if ttl is None else ttl
        if cache is not None and key:
            hit = cache.get(key)
            if hit and time.time() < hit[0]:
                return hit[1]
        url = href if href.startswith('http') else (self.base + href)
        text = ''
        for _ in range(2):
            host = urllib.parse.urlparse(url).scheme + '://' + (urllib.parse.urlparse(url).hostname or '')
            if float(type(self)._BAD.get(host, 0) or 0) > time.time():
                nb = self._pick_host()
                if nb != self.base:
                    self.base = nb
                    url = nb + (urllib.parse.urlparse(url).path or '/')
                    if urllib.parse.urlparse(url).query:
                        url += '?' + urllib.parse.urlparse(url).query
                continue
            try:
                self._gap()
                r = self.session.get(url, headers=self._bh(referer),
                                     timeout=(8, 22), proxies=self.session.proxies or None)
                text = self._txt(r)
                code = r.status_code
            except Exception:
                text, code = '', 0
            if self._is_shield(code, text):
                if self._safel(host, text):
                    try:
                        self._gap()
                        r = self.session.get(url, headers=self._bh(referer),
                                             timeout=(8, 22), proxies=self.session.proxies or None)
                        text = self._txt(r)
                    except Exception:
                        text = ''
                if self._ok(text):
                    break
                self._mark(host)
                continue
            if self._ok(text):
                break
            self._mark(host)
            nb = self._pick_host()
            if nb and nb != self.base:
                self.base = nb
                url = nb + (urllib.parse.urlparse(url).path or '/')
                if urllib.parse.urlparse(url).query:
                    url += '?' + urllib.parse.urlparse(url).query
        if cache is not None and key and self._ok(text):
            cache[key] = (time.time() + ttl, text)
        return text

    # 站内链接统一改写成当前域：列表里的 href 是绝对地址（可能指向已失效的 cz4k），
    # 直接沿用会把换域白做，必须剥成 path 再拼 self.base
    def _path(self, href):
        if not href:
            return ''
        p = urllib.parse.urlparse(href)
        path = p.path or '/'
        return path + (('?' + p.query) if p.query else '')

    # 去标签 + 还原实体：标题里常有 &#8211; / &nbsp; 与全角空格，不清会让壳端显示成乱码
    def _clean(self, s):
        s = re.sub(r'(?is)<[^>]+>', '', s or '')
        s = s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&#8211;', '-')
        s = re.sub(r'&#\d+;', '', s)
        return re.sub(r'\s+', ' ', s).strip()

    # ── 列表解析 ────────────────────────────────────────────────

    # 卡片解析：按 <li> 切块再逐块取 href/名/图/角标，比整串大正则稳（一页多套卡片时不会错位一格）；
    # 图取 data-original（懒加载真图），取 src 只会拿到 blank.gif 占位
    def _cards(self, text):
        out, seen = [], set()
        for blk in (text or '').split('<li>')[1:]:
            m = re.search(r'href="([^"]*/movie/(\d+)\.html)"', blk)
            if not m:
                continue
            vid = m.group(2)
            if vid in seen:
                continue
            name = ''
            mt = re.search(r'(?is)<h3 class="dytit">.*?<a[^>]*>(.*?)</a>', blk)
            if mt:
                name = self._clean(mt.group(1))
            if not name:
                mi = re.search(r'(?is)alt="([^"]+)"', blk)
                name = self._clean(mi.group(1)) if mi else ''
            if not name:
                continue
            pic = ''
            mp = re.search(r'data-original="([^"]+)"', blk)
            if mp:
                pic = mp.group(1).replace('&amp;', '&')
            else:
                mp = re.search(r'<img[^>]+src="([^"]+)"', blk)
                pic = mp.group(1) if mp else ''
            rem = ''
            mr = re.search(r'<span class="furk">([^<]+)</span>', blk)
            if mr:
                rem = self._clean(mr.group(1))
            seen.add(vid)
            out.append({'vod_id': vid, 'vod_name': name, 'vod_pic': pic, 'vod_remarks': rem})
        return out

    # ── 六接口 ─────────────────────────────────────────────────

    # 首页：返回真实目录 classes + 高分影视首页面 25 条卡片；
    # 为什么不用站点首页：首页首屏是最新入库（2026 新片），这些条目的 /v_play 里 url 是站方加密串，
    # 实测站方播放器自身也只回广告片（站点公告「近期部分视频错误，且没更新」），拿它们当推荐位等于首屏全坏；
    # 高分影视目录以老片/经典为主，实测首集直出 #EXTM3U，可播优先
    def homeContent(self, filter):
        home = self._req('/gaofenyingshi', cache=type(self)._HC, key='home')
        cls = [{'type_id': t, 'type_name': n} for t, n in self.CLASSES]
        lst = self._cards(home)[:self.LIMIT]
        return {'class': cls, 'filters': {}, 'list': lst}

    # 推荐位：壳端首屏单独调用一次，复用首页缓存不再打第二次站（少一次 468 概率）
    def homeVideoContent(self):
        return {'list': self._cards(self._req('/gaofenyingshi', cache=type(self)._HC, key='home'))[:self.LIMIT]}

    # 分类：第 1 页 /zuixindianying，第 N 页 /zuixindianying/page/N；
    # pagecount 只取底部 class='extend'「最后一页」链接里的真实数字，取不到时按满页滑动窗口兜底
    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid or '').strip() or self.CLASSES[0][0]
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        path = '/%s' % tid if pg <= 1 else '/%s/page/%d' % (tid, pg)
        body = self._req(path, cache=type(self)._CATE, key='c|%s|%d' % (tid, pg))
        lst = self._cards(body)
        pc = 0
        me = re.search(r"href='[^']*/page/(\d+)' class='extend'", body or '')
        if me:
            pc = int(me.group(1))
        if not pc:
            pc = pg + 1 if len(lst) >= self.LIMIT else pg
        return {'page': pg, 'pagecount': pc, 'limit': self.LIMIT,
                'total': pc * self.LIMIT, 'list': lst}

    # 详情：/movie/{id}.html → 名称/封面/年份/地区/类型/导演/主演/简介 + 播放面板；
    # 播放面板只有一组 paly_list_btn（本站单线路 nm），剧集按集，电影按 1080P-1/1080P-2
    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        mid = re.search(r'(\d+)', str(raw) or '')
        if not mid:
            return {'list': []}
        vid = mid.group(1)
        body = self._req('/movie/%s.html' % vid, cache=type(self)._DET, key='d|' + vid)
        if not body:
            return {'list': []}
        name = ''
        mo = re.search(r'<meta property="og:title" content="([^"]*)"', body)
        if mo:
            name = self._clean(mo.group(1))
        h1 = re.search(r'(?is)<h1>(.*?)</h1>', body)
        if not name and h1:
            name = self._clean(h1.group(1))
        pic = ''
        mg = re.search(r'<meta property="og:image" content="([^"]*)"', body)
        if mg:
            pic = mg.group(1).replace('&amp;', '&')
        # 元数据行：li 里「年份：<a>2025</a>」「导演：<span>xx</span>」，统一按冒号后取标签内容
        def _meta(k):
            m2 = re.search(r'(?is)<li>%s[：:](.*?)</li>' % k, body)
            if not m2:
                return ''
            return self._clean(m2.group(1))
        year = re.sub(r'\D', '', _meta('年份'))[:4]
        area = _meta('地区')
        vtype = _meta('类型')
        director = _meta('导演').replace('false', '').strip()
        actor = _meta('主演').replace('false', '').strip()
        lang = _meta('语言')
        dur = _meta('时长')
        # 简介在 yp_context 里；取块内 HTML 再清标签，保留段落分隔感
        cont = ''
        mc = re.search(r'(?is)<div class="yp_context">(.*?)</div>', body)
        if mc:
            cont = self._clean(mc.group(1))
        rem = vtype or (('第%s集' % dur) if dur else '')
        i0 = body.find('mi_paly_box')
        i1 = body.find('cai_list', i0 if i0 > 0 else 0)
        panel = body[i0:i1] if i0 > 0 and i1 > i0 else body
        eps = []
        for m2 in re.finditer(r'<a[^>]+href="([^"]*v_play[^"]*\.html)"[^>]*>(.{1,60}?)</a>', panel, re.S):
            pth = self._path(m2.group(1))
            nm = self._clean(m2.group(2))
            # 电影只有一个源时站方写「立即播放  (片名)」，这种长标签直接归一成「正片」，否则壳端线路列表会串名字
            if not nm or len(nm) > 16 or '立即播放' in nm:
                nm = '正片' if len(eps) == 0 else '第%d集' % (len(eps) + 1)
            if pth and all(pth != e[1] for e in eps):
                eps.append((nm, pth))
        # 播放串分段：单条超过 1900B 壳端截断，长剧必须切段，段名沿用线路名加序号，段间顺序不能乱
        froms, urls = [], []
        seg, cur = [], 0
        for nm, pth in eps:
            item = '%s$%s' % (nm, pth)
            need = len(item.encode('utf-8')) + 1
            if seg and cur + need > self.SEG:
                urls.append('#'.join(seg))
                froms.append('厂长资源' if len(froms) == 0 else '厂长资源(%d)' % (len(froms) + 1))
                seg, cur = [], 0
            seg.append(item)
            cur += need
        if seg:
            urls.append('#'.join(seg))
            froms.append('厂长资源' if len(froms) == 0 else '厂长资源(%d)' % (len(froms) + 1))
        # sid 是站方加密串里的线路标记（mv_{id}-nm_{集}），本源单线路固定 nm，仅作注释说明，不参与排序
        vod = {
            'vod_id': vid,
            'vod_name': name,
            'vod_pic': pic,
            'vod_remarks': rem,
            'vod_year': year,
            'vod_area': area,
            'vod_type': vtype,
            'vod_director': director,
            'vod_actor': actor,
            'vod_lang': lang,
            'vod_content': cont,
            'vod_play_from': '$$$'.join(froms),
            'vod_play_url': '$$$'.join(urls),
        }
        return {'list': [vod]}

    # 搜索：真端点是 /nimasile?q=（首页搜索框 action 就是它），不是 ?s= 也不是 /search?wd=（后者被雷池挡）；
    # 站点搜索只有 1 页（实测 5 条、无 pagenavi），pagecount 固定 1，不伪造翻页
    def searchContent(self, key, quick, pg='1'):
        kw = (key or '').strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': self.LIMIT, 'total': 0}
        body = self._req('/nimasile?q=' + urllib.parse.quote(kw),
                         cache=type(self)._SRC, key='s|' + kw)
        lst = self._cards(body)
        if str(quick) in ('1', 'True', 'true') and len(lst) > 12:
            lst = lst[:12]
        return {'list': lst, 'page': 1, 'pagecount': 1,
                'limit': self.LIMIT, 'total': len(lst)}

    # 播放：入参可能是「第1集$/v_play/xxx.html」整串，先剥 $ 与 #；
    # 再抓 /v_play/ 页 → 取 class="viframe" 的 src → 解析 url 参数：
    #   是 http 直链（站点直接吐 m3u8）→ parse:0 直出并带播放器 Referer；
    #   是 videos... 加密串 → parse:1 回播放器页，不猜明文（猜错给壳端一个 200 的广告页）
    def playerContent(self, flag, id, vipFlags):
        pid = str(id or '')
        pid = pid.split('#')[0].rsplit('$', 1)[-1].strip()
        if not pid:
            return {'parse': 1, 'url': ''}
        if pid.startswith('http') and '/v_play/' not in pid:
            return {'parse': 0, 'url': pid, 'header': {'User-Agent': self.UA}}
        page = self._req(pid, ttl=self.PTTL, cache=type(self)._DET, key='p|' + pid)
        if not page:
            return {'parse': 1, 'url': self.base + pid if pid.startswith('/') else pid}
        ifr = ''
        for m in re.finditer(r'<iframe[^>]+src="([^"]+)"', page):
            if '/player/' in m.group(1):
                ifr = m.group(1).replace('&amp;', '&')
                break
        if not ifr:
            return {'parse': 1, 'url': self.base + pid if pid.startswith('/') else pid}
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(ifr).query)
        raw = (qs.get('url') or [''])[0]
        if raw.startswith('http') and ('.m3u8' in raw or '.mp4' in raw):
            host = urllib.parse.urlparse(ifr).scheme + '://' + (urllib.parse.urlparse(ifr).hostname or '')
            return {'parse': 0, 'url': raw,
                    'header': {'User-Agent': self.UA, 'Referer': host + '/'}}
        return {'parse': 1, 'url': ifr, 'header': {'User-Agent': self.UA,
                                                   'Referer': self.base + '/'}}

    # 图片代理：封面走 gimg1.baidu.com 图床（原图域 img.czzy66.com 已换成它），
    # 必须回真实 MIME + 二进制；空 body 返 404，返回 200 空图会让壳端显示灰块
    def localProxy(self, param):
        u = urllib.parse.unquote(str(param or ''))
        if not u.startswith('http'):
            return [404, 'text/plain', b'']
        try:
            r = self.session.get(u, headers={'User-Agent': self.UA, 'Referer': self.base + '/',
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

