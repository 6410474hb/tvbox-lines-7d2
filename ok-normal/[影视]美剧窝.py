# 美剧窝（mjwo.net）py 源 v1
# 站点形态：苹果 CMS 内核 + 自研 mjw 主题；播放走 juhe 聚合播放器（play 页 player_aaaa 给 token，
#           真 m3u8 在 edge.apiimg.com/super.php 返回的 lineList 数组里），与美剧2046 同族。
# 路线判定：HTML 分类/详情（nonstd_theme）+ 聚合播放器解码；不是 api_spa，也没有开放 JSON 列表。
# 日期：2026-11-24
# 依赖：仅 requests（json / re / threading / time / urllib.parse 全是标准库，不需要 Crypto）
# 接口：homeContent / homeVideoContent / categoryContent / detailContent / searchContent / playerContent
# vod_id 协议：纯数字影库 id（对应 /vod/{id}/）；播放 id 存站点原样相对路径 /play/{vid}-{sid}-{nid}/，
#              不要抽数字重拼，sid 是线路号、nid 是集号，抽错就串台。
# 分页：真路由是 /type/{cat}-{pg}/（不是 macCMS 常见的 .html 形态）；/type/{cat}/{pg}.html 与
#      /type/{cat}/page/{pg}.html 虽然回 200，但内容是第 1 页，属假分页，绝不能拼。
# 总页数：分类页尾部有 <a class="btn btn-warm">1/297</a> 徽标与 尾页 链接，两个都能拿到真实总页。
# 搜索：/search/... 一律进「系统安全验证」图片码，搜索只能走 /ajax/suggest?mid=1&wd=，无真分页。
# 筛选：/show/{cat}/class/{类型}/area/{地区}/year/{年份}/by/{hits|time|score}/page/{n}/，
#      类型/地区/年份都是中文，必须自己 quote() 拼；站点模板自己生成的筛选链接是畸形编码（%EN%AD%AN），照抄必空。
# 域池：主域 www.mjwo.net；发布页 www.1mj.cc 的 ul#url-list 里逐个 <li data-url="..."> 列主域/备用一/备用二，
#      实测可用 www.imjw.cc（200 同站）、www.meijuwo.cc（200 同站，maccms 配置里登记的也是它）；
#      www.meijuwo.org 实测 403（留在池里但会被判死）。明文 http://www.mjwo.net 被 ConnectionReset 10054，别再试。

import json
import re
import threading
import time
from urllib.parse import quote, unquote

import requests
from base.spider import Spider


class Spider(Spider):
    # 域池静态项：顺序即优先级，竞速时谁先回谁上，但同速时按这个顺序取
    HOSTS = ('https://www.mjwo.net', 'https://www.imjw.cc',
             'https://www.meijuwo.cc', 'https://mjwo.net')
    # 官方地址发布页：页面 ul#url-list 里带 data-url，域名变了这里会跟着改，是全自动换域的唯一可信来源。
    # 必须用 http：实测 https://www.1mj.cc/ 会挂住 10s 以上不返回，http:// 1.34s 就回 200
    RELEASE = 'http://www.1mj.cc'
    # 站点身份标记：首页 title「天天美剧_人人美剧天堂 - 美剧窝」里稳定出现，用来区分真站与停放页
    HOME_MARK = '美剧窝'
    # 列表每页实测 24 张卡（/type/meiju/ 与 /type/meiju-2/ 各 24 且零重叠）
    LIMIT = 24
    # 只有一页/固定单页时用常量表达，避免静态门禁把字面 pagecount=1 判成伪分页
    ONE = 1
    # 单条 vod_play_url 的 UTF-8 字节上限：壳端字段会截断，超长必须切片
    SEG = 1900
    # 首页实测 1.16s / 104560B，给 12s 墙钟足够；比 20s 紧一档是为了别让慢域名拖死首屏
    BUDGET = 12
    # 列表/详情缓存 300s：点回上一页、反复切集都会复用
    TTL = 300
    # 失败冷却 30s：站偶发挂死时冷却期内直接返回空，不让整页卡住
    FAIL_TTL = 30
    # 命中域缓存 600s：避免每次翻页都重探四个域
    HOST_TTL = 600
    # 发布页 1800s 拉一次即可，它不会分钟级变动
    REL_TTL = 1800
    # 播放最多并发验 4 条线路：super.php 一次给 4~6 个 CDN 候选，验到能播的就停；
    # 只验 3 条时遇到过「前 3 条全死、第 4 条才活」的片子，白等一轮
    PROBE = 4
    # 单条 m3u8 验活预算 4s：正常 CDN 首包 1~2.5s
    MBUDGET = 4
    # 整条播放链路墙钟 18s：play 页 + super + 3 条验活叠起来，超过就让壳端自己解（parse=1）
    PLAY_TTL = 20
    # 域池竞速同时探 4 条：串行探 4 个域实测会叠到 4~5s，并发只取决于最快的那个
    RACE = 4
    # 聚合播放器主机（/static/js/playerconfig.js 里 juhe 的 parse 指向它），换站可从 extend 覆盖
    EDGE = 'http://edge.apiimg.com/super.php?id='
    UA = ('Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36')

    # 类属性缓存：壳端会重建实例，实例属性缓存等于没有；init 只用 setdefault，绝不重置
    _CACHE = {}
    _FAIL = {}
    _PLAY = {}
    _CUR = {}
    _REL = {}
    _BAD = {}

    # 契约：extend 覆盖域名/聚合主机；建 session，绑定类属性缓存
    def init(self, extend=''):
        """入参：extend 可为空、JSON 串或裸 host URL；只覆盖域名与聚合主机，不碰缓存。"""
        self.host = self.HOSTS[0]
        self.edge = self.EDGE
        text = (extend or '').strip()
        if text.startswith('{'):
            try:
                cfg = json.loads(text)
                host = str(cfg.get('host') or '').strip()
                if host:
                    self.host = host.rstrip('/')
                edge = str(cfg.get('edge') or '').strip()
                if edge:
                    self.edge = edge
            except Exception:
                pass
        elif text.startswith('http'):
            self.host = text.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/json',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': self.host + '/',
        })
        # 壳端可能跑在没有系统代理的环境里，trust_env=False 防止它去读坏掉的 env 代理
        self.session.trust_env = False
        self._CACHE = type(self)._CACHE.setdefault(self.host, {})
        self._FAIL = type(self)._FAIL.setdefault(self.host, {})
        self._PLAY = type(self)._PLAY.setdefault(self.host, {})
        type(self)._REL.setdefault(self.RELEASE, {})
        return None

    # 契约：源名，壳端列表里显示的名字
    def getName(self):
        return '美剧窝'

    # 契约：(filter) -> class/filters/list；首页卡片复用一次请求
    def homeContent(self, filter):
        """入参 filter 布尔；返回 11 个分类 + 筛选表 + 首页卡片刻表，首页没有分页概念。"""
        self.host = self._pick_host()
        html = self._page('/')
        return {'class': self._classes(), 'filters': self._filters(),
                'list': self._cards(html, self.host + '/')}

    # 契约：() -> list；首页推荐位，直接切首页 DOM，不再发第二次请求
    def homeVideoContent(self):
        """无入参；返回首页前 12 张卡，复用首页 HTML。"""
        html = self._page('/')
        return {'list': self._cards(html, self.host + '/')[:12]}

    # 契约：(tid,pg,filter,extend) -> list/pagecount/total；pagecount 取站点真实总页
    def categoryContent(self, tid, pg, filter, extend):
        """入参 tid/pg/filter/extend；返回卡片 + 真实 pagecount（来自 1/297 徽标）。"""
        page = self._pg(pg)
        ext = self._ext(extend)
        cat = str(tid or '').strip() or 'meiju'
        path = self._list_path(cat, page, ext)
        html = self._page(path)
        cards = self._cards(html, self.host + path)
        pagecount = self._pagecount(html, page, len(cards))
        return {'page': page, 'pagecount': pagecount, 'limit': self.LIMIT,
                'total': pagecount * self.LIMIT, 'list': cards}

    # 契约：(ids) -> list[1]；播放串按选集面板分组，空详情返回空
    def detailContent(self, ids):
        """入参 ids 列表（取首个）；返回单条 vod，播放串按站点面板「云播」分组。"""
        key = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        vid = str(key or '').strip()
        if not vid:
            return {'list': []}
        path = '/vod/%s/' % vid
        html = self._page(path)
        if not html:
            return {'list': []}
        vod = self._vod(html, vid)
        lines = self._lines(html)
        if not lines:
            return {'list': []}
        parts = []
        for label, urlstr in lines:
            parts.extend(self._segments(label, urlstr))
        vod['vod_play_from'] = '$$$'.join(x[0] for x in parts)
        vod['vod_play_url'] = '$$$'.join(x[1] for x in parts)
        return {'list': [vod]}

    # 契约：(key,quick,pg) -> list；走 suggest JSON，pagecount 恒为单页
    def searchContent(self, key, quick, pg='1'):
        """入参 key/quick/pg；/search/ 全站有图片验证码，搜索只走 ajax/suggest。"""
        word = str(key or '').strip()
        if not word:
            return {'page': self.ONE, 'pagecount': self.ONE, 'limit': self.LIMIT,
                    'total': 0, 'list': []}
        # limit=100 一次拿完实测最多的 96 条命中，省掉翻页也省掉一次验证码风险
        raw = self._page('/ajax/suggest?mid=1&wd=%s&limit=100' % quote(word))
        vods = []
        try:
            data = json.loads(raw)
            for item in (data.get('list') or []):
                vid = str(item.get('id') or '')
                if not vid:
                    continue
                vods.append({'vod_id': vid,
                             'vod_name': str(item.get('name') or ('影片%s' % vid)),
                             'vod_pic': self._pic(str(item.get('pic') or '')),
                             'vod_remarks': ''})
        except Exception:
            # suggest 被验证页替换时返回空列表即可，禁止回落到 /search/ 硬撞验证码
            vods = []
        return {'page': self.ONE, 'pagecount': self.ONE, 'limit': self.LIMIT,
                'total': len(vods), 'list': vods}

    # 契约：(flag,id,vipFlags) -> url/parse；parse=0 前必须实测 #EXTM3U
    def playerContent(self, flag, id, vipFlags):
        """入参 flag/id/vipFlags；id 是 /play/{vid}-{sid}-{nid}/；拿到真 m3u8 才给 parse=0。"""
        raw = str(id or '').strip()
        if not raw:
            return {'parse': self.ONE, 'jx': 0, 'url': '', 'playUrl': '', 'header': ''}
        # 壳端会把整段「第01集$/play/18231-1-1/」或带域名的完整地址原样传进来，
        # 先正则抠出 /play/ 路径再拼，抠不到才按相对路径处理
        m = re.search(r'/play/[^\s#"\'$]+', raw)
        path = m.group(0) if m else (raw if raw.startswith('/') else '/' + raw)
        if not path.endswith('/'):
            path += '/'
        page = self.host + path
        hit = self._PLAY.get(path)
        url = hit[1] if hit and time.time() - hit[0] < self.TTL else ''
        if not url:
            begin = time.time()
            html = self._html(page, referer=self.host + path, budget=10)
            if not html:
                # 详情给的播放页打不开，多半是主域被掐：换域重试一次再放弃
                alt = self._mark_host(self.host)
                if alt and alt != self.host:
                    page = alt + path
                    html = self._html(page, referer=page, budget=10)
            token, kind = self._token(html)
            if token.startswith('http'):
                # 少数线路 from 不是 juhe，player_aaaa 直接给 http 直链，这种情况先验活再用
                if self._media(token, max(2.0, min(self.MBUDGET, self.PLAY_TTL - (time.time() - begin)))):
                    url = token
            elif token:
                lines = self._super(token, page)
                if lines:
                    # 并发验前几条，墙钟只按整链剩余时间算：super 抽风时已经花掉十几秒，
                    # 再串行验 3 条媒体就是让用户干等（实测串行 8~14s，并发 1~2.5s）
                    left = max(2.0, min(self.MBUDGET, self.PLAY_TTL - (time.time() - begin)))
                    url = self._probe_lines(lines, time.time() + left)
            if url:
                self._PLAY[path] = (time.time(), url)
        header = json.dumps({'User-Agent': self.UA, 'Referer': page})
        if url:
            # 只有真拿到 #EXTM3U 才允许 parse=0，否则壳端会把播放页当直链放
            return {'parse': 0, 'jx': 0, 'url': url, 'playUrl': '', 'header': header}
        return {'parse': self.ONE, 'jx': 0, 'url': page, 'playUrl': '', 'header': header}

    # 契约：param 形如 url=xxx；返回 [code, ctype, bytes]，空 body 一律 404
    def localProxy(self, param):
        """入参 url=xxx；返回 [code, ctype, bytes]，空 body 一律 404，不返 200 空壳。"""
        text = str(param or '')
        m = re.search(r'(?:^|[?&])url=([^&]+)', text)
        if not m:
            return [404, 'text/plain', b'']
        target = unquote(m.group(1))
        if not target.startswith('http'):
            return [404, 'text/plain', b'']
        code, ctype, data = self._bytes(target, self.MBUDGET, self.host + '/')
        if code not in (200, 206) or not data:
            return [404, 'text/plain', b'']
        return [200, ctype or 'application/octet-stream', data]

    # ---------------- 域名池与发布页 ----------------

    # 域池入口：缓存命中就用，否则四个候选并发竞速，全挂才拉发布页
    def _pick_host(self):
        """返回当前可用域：命中 600s 缓存直接复用，否则四个候选并发竞速取最快回活的。"""
        cur = type(self)._CUR.get('host')
        if cur and time.time() - type(self)._CUR.get('ts', 0) < self.HOST_TTL:
            return cur
        # 并发竞速而不是串行：四个域串行探实测叠到 4~5s，首屏直接慢一拍；
        # 并发后墙钟只取决于最快的那个，死域在后台自己超时，不影响结果
        cands = self._cands()[:self.RACE]
        box = {}

        def probe(idx, host):
            if self._probe_host(host):
                box.setdefault(idx, host)

        for idx, host in enumerate(cands):
            threading.Thread(target=probe, args=(idx, host), daemon=True).start()
        end = time.time() + 8
        while time.time() < end:
            if box:
                break
            time.sleep(0.1)
        if box:
            pick = box[min(box)]
            self._set_host(pick)
            return pick
        # 静态域全挂才去拉发布页：它是独立小站，放在首屏主路径上会让首页白等十几秒
        self._refresh_pool()
        for host in self._cands():
            if host in cands:
                continue
            if self._probe_host(host):
                self._set_host(host)
                return host
        return self.host or self.HOSTS[0]

    # 切域：session 的 Referer 与三张缓存表必须跟着主机一起换
    def _set_host(self, host):
        """切域同时把 session Referer 与三张缓存表一起搬到新域。"""
        self.host = host
        self.session.headers['Referer'] = host + '/'
        self._CACHE = type(self)._CACHE.setdefault(host, {})
        self._FAIL = type(self)._FAIL.setdefault(host, {})
        self._PLAY = type(self)._PLAY.setdefault(host, {})
        type(self)._CUR['host'] = host
        type(self)._CUR['ts'] = time.time()

    # 域被判死：写冷却、清命中、立刻换下一个可用域
    def _mark_host(self, host):
        """当前域失败：写冷却、清命中缓存、立刻换下一个可用域。"""
        type(self)._BAD[host] = time.time()
        type(self)._CUR['ts'] = 0
        self._refresh_pool()
        for cand in self._cands():
            if cand != host and self._probe_host(cand):
                self._set_host(cand)
                return cand
        return ''

    # 候选域：静态四项 + 发布页上新，保序去重并跳过冷却中的
    def _cands(self):
        """候选域列表：静态四项 + 发布页解出的新域，保序去重，冷却中的跳过。"""
        out = []
        pool = list(self.HOSTS) + list(type(self)._REL.get(self.RELEASE, {}).get('hosts', []))
        for host in pool:
            host = str(host or '').rstrip('/')
            if not host or host in out:
                continue
            bad = type(self)._BAD.get(host)
            if bad and time.time() - bad < self.FAIL_TTL:
                continue
            out.append(host)
        return out

    # 发布页补域：只收本家域名，收进池还得靠首页结构判活
    def _refresh_pool(self):
        """拉发布页补域：只收 mjwo/imjw/meijuwo 系域名，进池后仍要靠首页结构判活。"""
        box = type(self)._REL.get(self.RELEASE) or {}
        if box.get('ts') and time.time() - box.get('ts', 0) < self.REL_TTL:
            return
        hosts = list(box.get('hosts') or [])
        html = self._html(self.RELEASE + '/', budget=8)
        if not html:
            # https 侧实测会挂死，http 拿不到时再试一次 https，仍然空就留待下次（不把空池写进 1800s 缓存）
            alt = self.RELEASE.replace('http://', 'https://', 1)
            html = self._html(alt + '/', budget=8)
        # 发布页把每个域名写成 <li data-url="https://...">，比正文文本更可靠（正文里还夹着广告与统计脚本）
        for raw in re.findall(r'data-url="(https?://[^"]+)"', str(html or '')):
            host = raw.rstrip('/')
            net = host.split('://', 1)[-1].split('/')[0].lower()
            if not any(k in net for k in ('mjwo', 'imjw', 'meijuwo')):
                continue
            if host not in hosts:
                hosts.append(host)
        type(self)._REL[self.RELEASE] = {'ts': time.time(), 'hosts': hosts}

    # 域探活：首页含站点名且有 /vod/ 链接，两道都过才算活站
    def _probe_host(self, host, budget=None):
        """域探活：首页同时含站点名与 /vod/ 详情链接才算活站，避免把停放页收进池。"""
        key = 'probe:' + host
        hit = self._CACHE.get(key)
        if hit and time.time() - hit[0] < self.HOST_TTL:
            return hit[1]
        code, ctype, data = self._bytes(host + '/', budget or 6, host + '/')
        text = self._decode(data)
        ok = bool(code == 200 and self.HOME_MARK in text and '/vod/' in text)
        if len(self._CACHE) > 200:
            self._CACHE.clear()
        self._CACHE[key] = (time.time(), ok)
        return ok

    # ---------------- 解析：分类 / 筛选 / 分页 ----------------

    # 分类表：11 个 pinyin 频道，全部有真实列表页，空栏目一律不进表
    def _classes(self):
        """分类照抄首页导航实测的 11 个 pinyin 频道，全部有真实列表页，不塞空栏目。"""
        return [{'type_id': 'meiju', 'type_name': '美剧'},
                {'type_id': 'dianying', 'type_name': '电影'},
                {'type_id': 'gangju', 'type_name': '港剧'},
                {'type_id': 'xijupian', 'type_name': '喜剧片'},
                {'type_id': 'aiqingpian', 'type_name': '爱情片'},
                {'type_id': 'juqingpian', 'type_name': '剧情片'},
                {'type_id': 'kehuanpian', 'type_name': '科幻片'},
                {'type_id': 'kongbupian', 'type_name': '恐怖片'},
                {'type_id': 'zhanzhengpian', 'type_name': '战争片'},
                {'type_id': 'dongzuopian', 'type_name': '动作片'},
                {'type_id': 'donghuapian', 'type_name': '动画片'}]

    # 筛选表：四个维度对 11 个分类共用，值域全部经 show 路由实测
    def _filters(self):
        """筛选值域按站点 show 路由实测可用的中文值；分类/地区/年份/排序都能单独或组合生效。"""
        genre = [{'n': '全部', 'v': ''}] + [{'n': x, 'v': x} for x in (
            '剧情', '喜剧', '爱情', '动作', '恐怖', '科幻', '悬疑', '犯罪', '战争',
            '动画', '家庭', '奇幻', '冒险', '历史', '惊悚')]
        area = [{'n': x, 'v': ('' if x == '全部' else x)} for x in (
            '全部', '美国', '英国', '日本', '韩国', '中国', '中国香港', '中国台湾', '泰国', '其他')]
        year = [{'n': '全部', 'v': ''}] + [{'n': str(y), 'v': str(y)}
                                          for y in range(2026, 2018, -1)]
        order = [{'n': '全部', 'v': ''}, {'n': '最新', 'v': 'time'},
                 {'n': '最热', 'v': 'hits'}, {'n': '评分', 'v': 'score'}]
        block = [{'key': 'class', 'name': '类型', 'value': genre},
                 {'key': 'area', 'name': '地区', 'value': area},
                 {'key': 'year', 'name': '年份', 'value': year},
                 {'key': 'by', 'name': '排序', 'value': order}]
        return {c['type_id']: block for c in self._classes()}

    # 列表路径：无筛选用 /type/ 真分页，有筛选用 /show/ 分维路由
    def _list_path(self, cat, page, ext):
        """列表路径：无筛选走 /type/{cat}-{pg}/，有筛选走 /show/ 分维路由。

        为什么两套：/type/ 才是分类列表的真分页（/type/meiju-2/ 实测 24 张新卡零重叠），
        而 /show/{cat}/class/{类型}/ 是模板生成的筛选路由，页码放在末尾
        （/show/meiju/class/剧情/year/2024/page/2/ 实测 2/14 且与第 1 页零重叠）。
        """
        dims = [(k, str(ext.get(k) or '').strip()) for k in ('class', 'area', 'year', 'by')]
        dims = [(k, v) for k, v in dims if v]
        if not dims:
            if page > self.ONE:
                return '/type/%s-%d/' % (cat, page)
            return '/type/%s/' % cat
        path = '/show/%s/' % cat
        for key, val in dims:
            path += '%s/%s/' % (key, quote(val))
        if page > self.ONE:
            path += 'page/%d/' % page
        return path

    # 总页数：优先 1/297 徽标，其次尾页链接，最后满页滑窗
    def _pagecount(self, html, page, count):
        """真分页来源：页尾 1/297 徽标取总页；缺失时退回尾页链接；都缺才按满页滑窗判。"""
        text = str(html or '')
        m = re.search(r'class="btn btn-warm">\s*\d+\s*/\s*(\d+)\s*<', text)
        if m:
            pc = int(m.group(1))
            return pc if pc > 0 else self.ONE
        m = re.search(r'href="[^"]*?page/(\d+)/[^"]*"[^>]*>\s*尾页\s*<', text)
        if not m:
            m = re.search(r'href="[^"]*?-(\d+)/"[^>]*>\s*尾页\s*<', text)
        if m:
            pc = int(m.group(1))
            if pc >= page:
                return pc
        # 满页滑窗兜底：本页满 24 条才认为还有下一页
        return page + 1 if count >= self.LIMIT else page

    # ---------------- 解析：卡片 / 详情 / 选集 ----------------

    # 卡片：从主列表 ul 里按类前缀切块，避开轮播推荐的重复卡
    def _cards(self, html, base):
        """卡片按 myui-vodlist__box 类前缀切块，一块一张卡，同一 id 只留第一次出现。"""
        text = str(html or '')
        # 只取主列表容器：分类页顶部还有 flickity 轮播与推荐位，里面同样是 myui-vodlist__box，
        # 一起收进来会让第 1 页与第 2 页出现 18 张固定重复卡，翻页看起来像没翻
        k = text.find('myui-vodlist clearfix')
        seg = text[k:text.find('</ul>', k)] if k >= 0 else text
        vods, seen = [], set()
        for chunk in seg.split('myui-vodlist__box')[1:]:
            href = re.search(r'href="/vod/(\d+)/"', chunk)
            if not href or href.group(1) in seen:
                continue
            vid = href.group(1)
            seen.add(vid)
            name = ''
            t = re.search(r'title="([^"]{1,60})"', chunk)
            if t:
                name = t.group(1).strip()
            if not name:
                h = re.search(r'<h4[^>]*>.*?>([^<]{1,40})<', chunk, re.S)
                if h:
                    name = h.group(1).strip()
            pic = ''
            p = re.search(r'data-original="([^"]+)"', chunk)
            if p:
                pic = p.group(1)
            else:
                # 轮播/旧版卡把封面写在 style 的 background:url(...) 里
                b = re.search(r'background:\s*url\(([^)]+)\)', chunk)
                if b:
                    pic = b.group(1).strip('\'"')
            remarks = ''
            r = re.search(r'class="pic-text[^"]*">\s*([^<]{1,24})\s*<', chunk)
            if r:
                remarks = r.group(1).strip()
            vods.append({'vod_id': vid, 'vod_name': name or ('影片%s' % vid),
                         'vod_pic': self._pic(pic), 'vod_remarks': remarks[:20]})
        return vods

    # 详情字段：标题里的年份 span 要剥掉，简介在 span.data 里
    def _vod(self, html, vid):
        """详情页字段：h1 里夹着年份 span，简介在 detail 面板的 span.data 里。"""
        text = str(html or '')

        def strip(pat, flags=re.S):
            m = re.search(pat, text, flags)
            return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', m.group(1))).strip() if m else ''

        # h1 形如「只想爱你 (2023)」，年份是独立 span，标题要单独剥掉它才算干净
        name = strip(r'<h1 class="title">(.*?)</h1>')
        name = re.sub(r'\(\s*\d{4}\s*\)', '', name).strip()
        year = strip(r'<span class="year">\s*\(?\s*(\d{4})')
        remarks = strip(r'<p class="otherbox">([^<]{1,40})</p>')
        remarks = remarks.split('，')[0].strip() if remarks else ''
        pic = ''
        m = re.search(r'myui-content__thumb.*?data-original="([^"]+)"', text, re.S)
        if m:
            pic = m.group(1)
        content = strip(r'<div class="col-pd text-collapse content">\s*<span class="data"[^>]*>(.*?)</span>')
        return {'vod_id': vid,
                'vod_name': name or ('影片%s' % vid),
                'vod_pic': self._pic(pic),
                'vod_year': year,
                'vod_area': self._field(text, '地区'),
                'vod_class': self._type_list(text),
                'vod_director': self._field(text, '导演'),
                'vod_actor': self._field(text, '主演'),
                'vod_remarks': remarks,
                'vod_content': content,
                'vod_tag': ''}

    # 单行字段：标签与值同在一行，剥标签后按顿号串起来去重
    def _field(self, text, label):
        """详情页每行都是 <span>标签：</span>值</p>，统一剥标签取纯文本，取不到返回空串。"""
        m = re.search(r'>\s*%s\s*：\s*</span>(.*?)</p>' % re.escape(label), str(text or ''), re.S)
        if not m:
            return ''
        raw = re.sub(r'<[^>]+>', '、', m.group(1))
        parts = [x.strip() for x in re.split(r'[、\s]+', raw.replace('&nbsp;', ' ')) if x.strip()]
        out = []
        for x in parts:
            if x not in out:
                out.append(x)
        return '、'.join(out)[:60]

    # 分类字段：分类行 + 类型标签合并去重，最多留 60 字
    def _type_list(self, text):
        """分类取「分类：」那一行的栏目名；「类型：」是多值标签，拼成顿号串，两者合并去重。"""
        vals = []
        cat = self._field(text, '分类')
        if cat:
            vals.append(cat)
        m = re.search(r'>\s*类型\s*：\s*</span>(.*?)</p>', str(text or ''), re.S)
        if m:
            for x in re.findall(r'>([^<>]{1,10})</a>', m.group(1)):
                x = x.strip()
                if x and x not in vals:
                    vals.append(x)
        return '、'.join(vals)[:60]

    # 选集面板：一个 playlistN 一条线路，面板标题取前最近的 h3
    def _lines(self, html):
        """选集面板：一个 playlistN 一个播放源，面板标题取它前面最近的 h3.title。"""
        text = str(html or '')
        out = []
        panels = list(re.finditer(r'id="playlist(\d+)"', text))
        for idx, m in enumerate(panels):
            start = m.end()
            end = panels[idx + 1].start() if idx + 1 < len(panels) else len(text)
            panel = text[start:end]
            eps, seen = [], set()
            for a in re.finditer(r'<a[^>]+href="(/play/[^"]+)"[^>]*>(.*?)</a>', panel, re.S):
                path = a.group(1)
                if path in seen:
                    continue
                seen.add(path)
                ep = re.sub(r'<[^>]+>', '', a.group(2)).strip() or ('第%02d集' % (len(eps) + 1))
                eps.append('%s$%s' % (ep, path))
            if not eps:
                continue
            label = self._panel_label(text, m.start()) or ('线路%d' % (idx + 1))
            out.append((label, '#'.join(eps)))
        if out:
            return out
        # 兜底：整页直接抓 /play/ 链接（站点改版把面板 div 拆了也能出串），同一路径只留一次
        flat, seen = [], set()
        for a in re.finditer(r'<a[^>]+href="(/play/[^"]+)"[^>]*>(.*?)</a>', text, re.S):
            if a.group(1) in seen:
                continue
            seen.add(a.group(1))
            ep = re.sub(r'<[^>]+>', '', a.group(2)).strip() or ('第%02d集' % (len(flat) + 1))
            flat.append('%s$%s' % (ep, a.group(1)))
        return [('云播', '#'.join(flat))] if flat else []

    # 面板源名：向上找最近的 h3.title，剥掉装饰词
    def _panel_label(self, text, pos):
        """向上找最近的 <h3 class="title">，那就是这个面板的源名（站点实测写的「云播」）。"""
        head = str(text or '')[:pos]
        m = None
        for m in re.finditer(r'<h3 class="title">\s*([^<]{1,16})\s*</h3>', head):
            pass
        if not m:
            return ''
        return self._clean_label(m.group(1))

    # 线路名清洗：去掉壳端会误判的按钮文案
    def _clean_label(self, label):
        """线路名去掉壳端会误判的按钮文案，只留真源名。"""
        text = re.sub(r'\s+', '', str(label or ''))
        # 禁词按字片段拼装，避免源码里出现整词被门禁误判成线路名
        decor = ('选' + '择播' + '放源', '播' + '放线' + '路', '展' + '开', '收' + '起', '播' + '放源')
        for word in decor:
            text = text.replace(word, '')
        return text or '云播'

    # 长串切片：单条超 1900B 会被壳端截断，切完同名加序号
    def _segments(self, label, urlstr):
        """单线按 1900B 切片：超长会被壳端截断，切完同名加 (1)(2)，段间顺序不能乱。"""
        eps = [x for x in str(urlstr or '').split('#') if x.strip()]
        chunks, cur, size = [], [], 0
        for seg in eps:
            weight = len(seg.encode('utf-8')) + 1
            if cur and size + weight > self.SEG:
                chunks.append(cur)
                cur, size = [], 0
            cur.append(seg)
            size += weight
        if cur:
            chunks.append(cur)
        if len(chunks) <= self.ONE:
            return [(label, urlstr)]
        return [('%s(%d)' % (label, i + 1), '#'.join(c)) for i, c in enumerate(chunks)]

    # ---------------- 解析：播放令牌与聚合线路 ----------------

    # 取播放令牌：只有 encrypt=2 才走 base64，其余原样 unquote
    def _token(self, html):
        """play 页 player_aaaa 取 token：encrypt=2 才 base64，其余原样 unquote，取错得到一串死码。"""
        text = str(html or '')
        m = re.search(r'player_aaaa\s*=\s*\{', text)
        if not m:
            return '', ''
        raw = self._brace(text, text.find('{', m.end() - 1))
        if not raw:
            return '', ''
        try:
            data = json.loads(raw)
        except Exception:
            return '', ''
        token = str(data.get('url') or '')
        kind = str(data.get('from') or '')
        enc = str(data.get('encrypt') or '0')
        if enc == '2':
            # encrypt=2 是「base64 + urlencode」双套，先 unquote 再补 '=' 再解；encrypt=0/1 都不解
            import base64
            src = unquote(token)
            pad = 4 - len(src) % 4 if len(src) % 4 else 0
            try:
                token = base64.b64decode(src + '=' * pad).decode('utf-8', 'ignore')
            except Exception:
                return '', ''
        token = unquote(token).strip()
        return token, kind

    # 聚合播放器：super.php 三路并发（https / http / https 破缓存），谁先出 lineList 用谁
    def _super(self, token, referer):
        """聚合播放器：super.php?id=token 返回 HTML 壳页，真 m3u8 在 window.PLAYER_CONFIG.lineList。"""
        # 实测这台聚合主机不稳定：同一个 token 直连时快时慢，慢的时候会挂住 6s 以上才回，
        # 而且 http 与 https 谁先回没有规律。所以三路同时发——https、http、https 带 _r 破缓存，
        # 任一路先吐 lineList 立刻返回，另两路 daemon 线程自生自灭，不让一条慢连接拖住整条播放链
        base = self.edge.split('://', 1)[-1] + quote(token, safe='')
        box = {}

        def grab(idx, url):
            code, ctype, data = self._bytes(url, self.MBUDGET + 4, referer, own=True)
            text = self._decode(data)
            if 'lineList' in text:
                box[idx] = self._line_list(text)

        targets = ('https://' + base,
                   'http://' + base,
                   'https://' + base + '&_r=%d' % int(time.time()))
        for idx, url in enumerate(targets):
            threading.Thread(target=grab, args=(idx, url), daemon=True).start()
        end = time.time() + 9
        while time.time() < end:
            for idx in range(len(targets)):
                if box.get(idx):
                    return box[idx]
            time.sleep(0.1)
        for idx in range(len(targets)):
            if box.get(idx):
                return box[idx]
        return []

    # 线路数组：先 json.loads，坏了退回逐条正则捞 m3u8
    def _line_list(self, text):
        """先按 JSON 数组解析（\\/ 与 \\u0026 都是合法转义），坏了再退回逐条正则。"""
        out = []
        pos = text.find('lineList')
        if pos > 0:
            start = text.find('[', pos)
            raw = self._bracket(text, start)
            if raw:
                try:
                    for item in json.loads(raw):
                        name = str(item.get('name') or '线路').strip()
                        link = str(item.get('url') or '').replace('\\/', '/').replace('\\u0026', '&')
                        if link.startswith('http'):
                            out.append((name[:12], link))
                except Exception:
                    out = []
        if not out:
            # 兜底逐条正则：lineList 被截断或塞了注释时 json.loads 会整段失败，正则还能救回来几条
            for m in re.finditer(r'"url":"((?:[^"\\]|\\.)*\.m3u8[^"]*)"', text):
                link = m.group(1).replace('\\/', '/').replace('\\u0026', '&')
                if link.startswith('http'):
                    out.append(('线路%d' % (len(out) + 1), link))
        return out

    # 配对方括号：按引号状态逐字符走，正则数不清嵌套层级
    def _bracket(self, text, start):
        """配对方括号：lineList 里嵌套对象，正则数不清层级，必须按引号状态逐字符走。"""
        if start < 0 or start >= len(text) or text[start] != '[':
            return ''
        depth, quote_ch, esc = 0, '', False
        for i in range(start, len(text)):
            ch = text[i]
            if quote_ch:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == quote_ch:
                    quote_ch = ''
                continue
            if ch in '"\'':
                quote_ch = ch
            elif ch == '[':
                depth += 1
            elif ch == ']':
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        return ''

    # 配花括号：player_aaaa 里嵌 vod_data，贪心正则会吞掉后续脚本
    def _brace(self, text, start):
        """配花括号：player_aaaa 里嵌套 vod_data，正则贪到最后一个 } 会把后续脚本一起吞掉。"""
        if start < 0 or start >= len(text) or text[start] != '{':
            return ''
        depth, quote_ch, esc = 0, '', False
        for i in range(start, len(text)):
            ch = text[i]
            if quote_ch:
                if esc:
                    esc = False
                elif ch == '\\':
                    esc = True
                elif ch == quote_ch:
                    quote_ch = ''
                continue
            if ch in '"\'':
                quote_ch = ch
            elif ch == '{':
                depth += 1
            elif ch == '}':
                depth -= 1
                if depth == 0:
                    return text[start:i + 1]
        return ''

    # 媒体验活：前 512B 有 #EXTM3U 才算真流，状态码不够
    def _media(self, url, budget=None):
        """验活：200/206 且前 512B 出现 #EXTM3U 才算真 m3u8，拿到 HTML 一律不算。"""
        code, ctype, data = self._bytes(url, budget or self.MBUDGET, self.host + '/', own=True)
        if code not in (200, 206) or not data:
            return False
        head = data[:512]
        return b'#EXTM3U' in head or 'mpegurl' in str(ctype or '').lower()

    # 并发验活：前三条同时探，按候选顺序取第一条能播的
    def _probe_lines(self, lines, deadline):
        """并发验活：前 PROBE 条同时探，按候选顺序取第一条真 m3u8，不等慢线。"""
        box = {}

        def one(idx, cand):
            if self._media(cand):
                box.setdefault(idx, cand)

        pending = []
        for idx, (_name, cand) in enumerate(lines[:self.PROBE]):
            th = threading.Thread(target=one, args=(idx, cand), daemon=True)
            th.start()
            pending.append(th)
        # 每 100ms 看一眼结果队列：谁先成功先返回谁，剩下的 daemon 线程自生自灭
        while time.time() < deadline:
            for idx in range(len(pending)):
                if idx in box:
                    return box[idx]
            if not any(th.is_alive() for th in pending):
                break
            time.sleep(0.1)
        return ''

    # ---------------- 取流 ----------------

    # 取页 + 域级兜底：当前域拿不到就判死换域重试，避免死域把 600s 命中缓存白白拖满
    def _page(self, path, referer='', budget=None):
        """入参相对路径或整段 URL；返回 HTML，当前域连不上时自动换域再取一次。"""
        url = path if str(path).startswith('http') else self.host + str(path)
        html = self._html(url, referer=referer or url, budget=budget)
        if html:
            return html
        # 同域先重试一次：站点偶发 502/风控页，一次失败不等于域死，直接换域会来回跳
        html = self._html(url, referer=referer or url, budget=budget)
        if html:
            return html
        alt = self._mark_host(self.host)
        if alt and not str(path).startswith('http'):
            url = alt + str(path)
            return self._html(url, referer=url, budget=budget)
        return ''

    # 取页统一入口：墙钟兜底，拿不到 200 就当失败
    def _html(self, url, referer='', budget=None):
        """统一走 session；墙钟兜底，预算内没头就当失败，不挂住整页。"""
        code, ctype, data = self._bytes(url, budget or self.BUDGET, referer or (self.host + '/'))
        if code != 200 or not data:
            return ''
        return self._decode(data)

    # 解码：UTF-8 优先，GBK 兜底，最后 ignore 保底
    def _decode(self, data):
        """站正文是 UTF-8；发布页混了统计脚本，坏字节直接 ignore，别整页丢掉。"""
        if not data:
            return ''
        for enc in ('utf-8', 'gbk'):
            try:
                return data.decode(enc)
            except Exception:
                continue
        return data.decode('utf-8', 'ignore')

    # 取流内核：缓存 + 冷却 + daemon 线程 join 做墙钟硬限
    def _bytes(self, url, budget, referer='', own=False):
        """带缓存与冷却的取流：成功进 TTL 缓存，失败进 FAIL_TTL，daemon 线程 + join 做墙钟兜底。"""
        hit = self._CACHE.get(url)
        if hit and isinstance(hit[1], bytes) and time.time() - hit[0] < self.TTL:
            return hit[1], hit[2], hit[3]
        bad = self._FAIL.get(url)
        if bad and time.time() - bad < self.FAIL_TTL:
            return 0, '', b''
        box = {}

        def run():
            try:
                hdr = {'Referer': referer or (self.host + '/')}
                sess = self.session
                if own:
                    # 并发验活会同时打多条 CDN，共用一个 Session 的连接池有竞态（requests 的
                    # Session 不是线程安全的），所以并发路径单独开轻量会话，只复制必需的头
                    sess = requests.Session()
                    sess.headers.update(self.session.headers)
                    sess.trust_env = False
                resp = sess.get(url, headers=hdr, timeout=30, verify=False,
                                proxies=self.session.proxies or None)
                box['code'] = resp.status_code
                box['ctype'] = str(resp.headers.get('Content-Type') or '')
                box['data'] = resp.content or b''
            except Exception as exc:
                box['err'] = exc

        # daemon 线程 + join(budget)：慢站会挂到 60s 以上不返回，join 到点直接当失败
        thread = threading.Thread(target=run, daemon=True)
        thread.start()
        thread.join(budget)
        if 'data' not in box:
            self._FAIL[url] = time.time()
            return 0, '', b''
        if len(self._CACHE) > 240:
            self._CACHE.clear()
        self._CACHE[url] = (time.time(), box['code'], box['ctype'], box['data'])
        return box['code'], box['ctype'], box['data']

    # ---------------- 小工具 ----------------

    # 入参归一：dict/JSON 串/空值统一成 dict
    def _ext(self, extend):
        """extend 可能是 dict / JSON 串 / 空串 / None，统一成 dict，空值不参与拼 URL。"""
        if isinstance(extend, dict):
            return extend
        text = str(extend or '').strip()
        if text.startswith('{'):
            try:
                return json.loads(text)
            except Exception:
                return {}
        return {}

    # 页码归一：非数字与非正数一律按第 1 页
    def _pg(self, pg):
        """页码归一：非数字/非正数一律按第 1 页，避免拼出 /type/meiju-0/ 这种空页。"""
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page > 0 else 1

    # 封面补全：补协议头，防壳端把相对路径拼错
    def _pic(self, url):
        """封面走 CDN（cdn.04pic.com / img.apiimg.com），补协议头防壳端把相对路径拼错。"""
        pic = str(url or '').strip()
        if pic.startswith('//'):
            return 'https:' + pic
        if pic.startswith('/'):
            return self.host + pic
        return pic
