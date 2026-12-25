# javtiful.py v4 (2026-12-02)
# Javtiful TVBox py source for Moyingshi / Moyu local import (single .py file).
# Site: https://javtiful.com -- JAV video site, no login, no API key.
# v4 changes (v3 base, ROOT CAUSE fix -- the v3 diag cracked it):
#   - The phone's v3 diag showed the last fetch returning a REAL page via
#     DIRECT: /zh/videos?sort=added_week&page=2, HTTP 200, 95,935 bytes,
#     'video-card: yes', Chinese title -- yet the list parsed to 0 cards.
#     The site localizes by IP: from China it serves the /zh/ (Chinese)
#     version, and every v1-v3 regex was built on the English page:
#       * card href is /zh/video/<id>/<slug>, not /video/<id>/<slug>
#         -> _parse_cards found NO id at all (the hard failure);
#       * category total is <small>47413 个视频</small>, not "Videos";
#       * pagination links read 上一页/下一页, not Previous/Next;
#       * detail headings are 女优/分类/标签, not Actresses/Categories/Tags
#         (Video Type stays English, title/JSON-LD/playback are locale-free).
#     v4 makes all four patterns locale-agnostic (optional /xx/ prefix in
#     card hrefs, bilingual totals/nav/headings). English pages still parse
#     identically -- the sandbox re-verifies both locales.
#   - Unrelated: the proxy at 127.0.0.1:10808 is flaky for HTTPS (v2 probe
#     ok 200, v3 probe SSLError) and direct works from the phone, so the
#     probe now falls through to direct when the proxy fails; direct is
#     the working path for this user.
#   - v2 diag on the user's phone showed the network path is FINE: local
#     proxy 127.0.0.1:10808 listens (v1's port list missed it), probe GET
#     200 in 0.8s, /videos 200 in 0.3s via the proxy, no error -- yet the
#     list parses to zero cards. So the phone gets HTTP 200 but the body is
#     not the real grid (challenge/block/different layout/empty body).
#     v3 records a body fingerprint in the diag (byte length, final URL,
#     whether 'video-card' appears, <title>) so the next diag read tells
#     us exactly what the phone received. Parse/play logic untouched.
#   - v1 returned blank on the user's phone/TV although the phone browser opens
#     javtiful.com fine and the sandbox passes 36/36: the list came back empty,
#     i.e. Python on the device could not reach the site (browser != app traffic:
#     the node may not cover Moyingshi, or the v1 probe burned the app timeout).
#     v1 probed 4 local ports with a full HTTPS GET each (timeout 4s) -- if the
#     direct connection hangs (blocked), that alone eats up to 16s before the
#     real request even starts. v2 probes with a raw socket connect first
#     (0.3s, instant when nothing listens) and only HTTP-probes ports that
#     actually listen; _get retries only on fast failure, so a hanging
#     connection fails within ~12s instead of ~46s.
#   - When a list still comes back empty, v2 returns ONE diagnostic card
#     instead of a blank page: open it and the detail page shows which local
#     proxy ports listen, whether the direct request worked, the exact error
#     and how long each step took. That tells us whether the fix is on the
#     node side (add Moyingshi to the VPN/proxy app list) or the py side.
#   - TV note: the TV has no VPN/proxy at all, so it stays blank until the
#     TV's traffic goes through a node (e.g. router-level proxy); no py
#     change can fix that.
# Verified live 2026-12-02 (sandbox, direct connection):
#   Home list  GET /videos                     -> 23 video-cards, ?sort=...&page=N
#   Sorts      /videos?sort=added_week|popular_week|popular_month|most_viewed|most_liked
#              (default /videos = popular_week)
#   Lists      /censored /uncensored /reducing-mosaic (same grid, ?page=N)
#   Category   GET /category/<slug>?page=N     -> 23 cards; 21 categories total
#   Search     GET /search?q=<kw>&page=N       -> same grid (exact code search works)
#   Detail     GET /video/<id>                 -> 302 to /video/<id>/<slug>; title in
#              <h1 id="watch-video-title">, JSON-LD VideoObject (duration PT3H17M4S,
#              uploadDate, thumbnail), views, actresses, categories, tags, type.
#   Play       POST /video/<id>/playback (ticket=... from page config JSON,
#              same-session cookies + Referer) -> {"success":true,"sources":
#              [{"src":"/media/video/<id>/720p?expires=...&signature=...",
#              "type":"video/mp4","size":720}]}. 720p MP4, signed URL valid 1h.
#              The signed URL 302s to Cloudflare R2; Range GET -> 206 video/mp4.
#              No Referer/cookies needed on the signed URL itself (verified bare).
#   Play URLs are time-signed (1h) -- resolve at click time in playerContent,
#   never cached in detail. detailContent only stores the numeric video id.
# Proxy: adult site, likely blocked without VPN in mainland China. Like
#   Beeg/TikTok: use ext.proxy when given, else probe local proxy ports
#   once. Python does not inherit the phone system VPN, so the proxy must
#   be set here.
import html as _html
import json
import re
import time
import urllib.parse
from base.spider import Spider


class Spider(Spider):
    BASE = "https://javtiful.com"
    PAGE = 23  # site shows 23 cards per list page
    TIMEOUT = 12
    # local proxy ports to probe (socket connect first; only listening ports
    # get an HTTP probe). Wider than v1: common Clash/v2ray/Shadowrocket/
    # Surge/Skyvora-style local ports, so the diag can see what is actually
    # listening on the device.
    PROXY_PORTS = (18890, 7890, 7891, 1080, 10808, 10809, 8080, 8888, 2080,
                   9090, 6152, 6153, 20171, 20172, 8118, 8123)

    SORTS = [
        ("sort:added_week", "最新"),
        ("sort:popular_week", "本周热门"),
        ("sort:popular_month", "本月热门"),
        ("sort:most_viewed", "最多观看"),
        ("sort:most_liked", "最多喜欢"),
    ]
    LISTS = [
        ("list:censored", "有码"),
        ("list:uncensored", "无码"),
        ("list:reducing-mosaic", "减码"),
    ]
    # 21 categories from /categories (verified 2026-12-02), ordered by video count.
    CATS = [
        ("cat:big-tits", "巨乳"),
        ("cat:beautiful-girl", "美少女"),
        ("cat:married-woman", "人妻"),
        ("cat:amateur", "素人"),
        ("cat:mature-woman", "熟女"),
        ("cat:school-girls", "校园女生"),
        ("cat:drama", "剧情"),
        ("cat:affair", "出轨"),
        ("cat:office-lady", "白领"),
        ("cat:female-student", "女学生"),
        ("cat:cosplay", "角色扮演"),
        ("cat:female-teacher", "女教师"),
        ("cat:chinese-av", "国产"),
        ("cat:bbw", "丰满"),
        ("cat:nurse", "护士"),
        ("cat:milf", "辣妈"),
        ("cat:female-boss", "女上司"),
        ("cat:sister-in-law", "嫂子"),
        ("cat:female-investigator", "女侦探"),
        ("cat:hypnosis", "催眠"),
        ("cat:housekeeper", "家政妇"),
    ]

    def init(self, extend=""):
        import json as _json, requests as _req
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        self.session = _req.Session()
        self.session.verify = False
        import threading as _th
        self._proxy_lock = _th.Lock()
        self._proxy_checked = False
        self._diag = {'ext_proxy': '', 'listening': [], 'probe': {},
                      'proxy_used': '', 'last_get': '', 'last_err': ''}
        self._items = {}
        try:
            ext = _json.loads(extend) if isinstance(extend, str) and extend.startswith('{') else (extend if isinstance(extend, dict) else {})
        except Exception:
            ext = {}
        proxy = str(ext.get('proxy') or '').strip()
        if proxy:
            if '://' not in proxy:
                proxy = 'http://' + proxy
            self.session.proxies = {'http': proxy, 'https': proxy}
            self._diag['ext_proxy'] = proxy
            self._proxy_checked = True

    def getName(self):
        return "Javtiful"

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    # ---- proxy (v2: socket probe first, only HTTP-probe listening ports) ----
    def _listening_ports(self):
        import socket as _sock
        live = []
        for port in self.PROXY_PORTS:
            try:
                s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
                s.settimeout(0.3)
                ok = s.connect_ex(('127.0.0.1', port)) == 0
                s.close()
                if ok:
                    live.append(port)
            except Exception:
                continue
        return live

    def _ensure_proxy(self):
        _lk = getattr(self, '_proxy_lock', None)
        if _lk is not None:
            _lk.acquire()
        try:
            if self._proxy_checked:
                return
            self._proxy_checked = True
            if self._diag.get('ext_proxy'):
                self._diag['proxy_used'] = 'ext:' + self._diag['ext_proxy']
                return
            live = self._listening_ports()
            self._diag['listening'] = live
            for port in live:
                p = 'http://127.0.0.1:%d' % port
                t0 = time.time()
                try:
                    self.session.proxies = {'http': p, 'https': p}
                    r = self.session.get(self.BASE, timeout=3, verify=False)
                    if r.status_code == 200:
                        self._diag['probe'][port] = 'ok 200 %.1fs' % (time.time() - t0)
                        self._diag['proxy_used'] = p
                        return
                    self._diag['probe'][port] = 'HTTP %s %.1fs' % (r.status_code, time.time() - t0)
                except Exception as e:
                    self._diag['probe'][port] = '%s %.1fs' % (type(e).__name__, time.time() - t0)
                    continue
            self.session.proxies = {}
            self._diag['proxy_used'] = 'direct'
        finally:
            if _lk is not None:
                try:
                    _lk.release()
                except Exception:
                    pass

    # ---- http ----
    def _get(self, url, timeout=None):
        self._ensure_proxy()
        to = timeout or self.TIMEOUT
        for _ in range(2):
            t0 = time.time()
            try:
                r = self.session.get(url, headers=self.headers, timeout=to)
                el = time.time() - t0
                self._diag['last_get'] = '%s HTTP %s %.1fs via %s' % (
                    url.replace(self.BASE, ''), r.status_code, el,
                    self._diag.get('proxy_used') or '?')
                if r.status_code == 200:
                    self._diag['last_err'] = ''
                    # v3: fingerprint the body so the diag can tell a
                    # challenge/block/different-layout page from the real grid
                    try:
                        body = r.text or ''
                        tm = re.search(r'<title>(.*?)</title>', body, re.S)
                        title = _html.unescape(tm.group(1)).strip()[:80] if tm else '(无标题)'
                        self._diag['last_body'] = '长 %d 字节，最终地址 %s，含 video-card：%s，标题：%s' % (
                            len(body), r.url.replace(self.BASE, '') or '/',
 
                            '是' if 'video-card' in body else '否', title)
                    except Exception:
                        self._diag['last_body'] = '(无法读取返回体)'
                    return r.text
                if r.status_code in (403, 404):
                    self._diag['last_err'] = 'HTTP %s' % r.status_code
                    return ''
                self._diag['last_err'] = 'HTTP %s' % r.status_code
                # fast failure (not a timeout): one retry is cheap
                if el < 3:
                    continue
                return ''
            except Exception as e:
                el = time.time() - t0
                self._diag['last_get'] = '%s %s %.1fs via %s' % (
                    url.replace(self.BASE, ''), type(e).__name__, el,
                    self._diag.get('proxy_used') or '?')
                self._diag['last_err'] = '%s: %s' % (type(e).__name__, str(e)[:120])
                # retry only a fast failure; a hanging connection (blocked)
                # would just burn the app timeout a second time
                if el < 3:
                    continue
                return ''
        return ''

    def _diag_text(self):
        d = self._diag
        lines = ['Javtiful v2 诊断（列表为空时显示）',
                 'ext.proxy：' + (d.get('ext_proxy') or '未填'),
                 '本机监听端口：' + (', '.join(str(p) for p in d.get('listening') or []) or '无'),
                 '逐个端口探测：' + (', '.join('%s=%s' % kv for kv in (d.get('probe') or {}).items()) or '无监听端口可探'),
                 '实际走的通道：' + (d.get('proxy_used') or '?'),
                 '最后一次请求：' + (d.get('last_get') or '无'),
                 '最后一次错误：' + (d.get('last_err') or '无'),
                 '返回体指纹：' + (d.get('last_body') or '无'),
                 '',
                 '怎么看：若返回体指纹里没有 video-card，看标题——是人机验证页、',
                 '被拦提示页，还是空体；把“返回体指纹”那行发给我，就知道下一步。',
                 '若本机监听端口是“无”，先把默影视加进 Skyvora 代理名单，',
                 '或在源 ext 里填本机代理，如 {"proxy": "http://127.0.0.1:7890"}。']
        return '\n'.join(lines)

    def _diag_card(self):
        return [{
            "vod_id": "diag",
            "vod_name": "诊断：没连上站（点开看原因）",
            "vod_pic": "",
            "vod_remarks": (self._diag.get('last_err') or '无数据')[:40],
            "vod_year": "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": self._diag_text(),
            "vod_play_from": "Javtiful",
            "vod_play_url": "",
        }]

    @staticmethod
    def _clean(s):
        if not s:
            return ''
        s = re.sub(r'<[^>]+>', ' ', str(s))
        s = _html.unescape(s)
        return re.sub(r'\s+', ' ', s).strip()

    @staticmethod
    def _abs(u):
        u = (u or '').strip()
        if not u:
            return ''
        if u.startswith('//'):
            return 'https:' + u
        if u.startswith('/'):
            return Spider.BASE + u
        return u

    @staticmethod
    def _dur_iso_to_hms(iso):
        # PT3H17M4S -> 03:17:04 ; PT45M10S -> 00:45:10
        m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', iso or '')
        if not m:
            return ''
        h = int(m.group(1) or 0)
        mi = int(m.group(2) or 0)
        s = int(m.group(3) or 0)
        return '%02d:%02d:%02d' % (h, mi, s)

    # ---- cards ----
    def _parse_cards(self, html):
        vods = []
        if not html:
            return vods
        for chunk in html.split('<article class="video-card"')[1:]:
            block = chunk.split('</article>', 1)[0]
            m = re.search(r'href="/(?:[a-z]{2}/)?video/(\d+)/([^"]*)"', block)
            if not m:
                continue
            vid, slug = m.group(1), m.group(2)
            title = ''
            mt = re.search(r'video-card__title" title="([^"]+)"', block)
            if mt:
                title = self._clean(mt.group(1))
            if not title:
                mt = re.search(r'video-card__title"[^>]*>([^<]+)</a>', block)
                if mt:
                    title = self._clean(mt.group(1))
            if not title:
                continue
            pic = ''
            mp = re.search(r'data-front-lazy-src="([^"]+)"', block)
            if mp:
                pic = self._abs(mp.group(1))
            if not pic:
                ms = re.search(r'<img[^>]*src="([^"]+)"', block)
                if ms and 'placeholder' not in ms.group(1):
                    pic = self._abs(ms.group(1))
            qual, dur = '', ''
            md = re.search(r'video-card__details"><strong>([^<]*)</strong>([^<]*)</span>', block)
            if md:
                qual = self._clean(md.group(1))
                dur = self._clean(md.group(2))
            meta = ''
            mm = re.search(r'video-card__meta">(.*?)</div>', block, re.S)
            if mm:
                meta = self._clean(mm.group(1))
            remark = (qual + ' ' + dur).strip()
            self._items[vid] = {'title': title, 'pic': pic, 'remark': remark,
                                'meta': meta, 'slug': slug}
            vods.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remark,
                "vod_year": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": meta,
                "vod_play_from": "Javtiful",
                "vod_play_url": "720p$" + vid,
            })
        return vods

    @staticmethod
    def _pagecount(html, pg=1):
        # Category pages carry an exact total: <small>47413 Videos</small>.
        # Otherwise the <nav class="pagination"> only shows a window around the
        # current page: with an ellipsis the last numbered link IS the true
        # last page; without one there is only a Next link, so report pg+1 --
        # each page load then extends the chain by one until the real end
        # (a page with no Next link). Never invent a large pagecount.
        if html:
            m = re.search(r'<small>([\d,]+)\s*(?:Videos|个视频)</small>', html)
            if m:
                try:
                    total = int(m.group(1).replace(',', ''))
                    return max(1, -(-total // Spider.PAGE))
                except Exception:
                    pass
        nav = re.search(r'<nav class="pagination".*?</nav>', html or '', re.S)
        if not nav:
            return 1
        nav_html = nav.group(0)
        pages = [int(x) for x in re.findall(r'page=(\d+)', nav_html)]
        if 'pagination__ellipsis' in nav_html:
            return max(pages) if pages else 1
        # locale-free "is there a next page": a link to page pg+1 in the nav
        # (Next/下一页 wording varies by locale; the page number does not)
        has_next = (('page=%d' % (int(pg or 1) + 1)) in nav_html or
                    bool(re.search(r'href="[^"]*page=\d+[^"]*"[^>]*>Next</a>', nav_html)))
        if has_next:
            return int(pg or 1) + 1
        return max(pages) if pages else 1

    def _list_url(self, tid, pg):
        tid = (tid or '').strip()
        pg = int(pg or 1)
        page_q = ('&page=%d' % pg) if pg > 1 else ''
        page_qm = ('?page=%d' % pg) if pg > 1 else ''
        if tid.startswith('sort:'):
            sort = tid[5:].strip() or 'popular_week'
            return self.BASE + '/videos?sort=' + sort + page_q
        if tid.startswith('list:'):
            name = tid[5:].strip() or 'censored'
            return self.BASE + '/' + name + page_qm
        if tid.startswith('cat:'):
            slug = tid[4:].strip()
            if slug:
                return self.BASE + '/category/' + slug + page_qm
        return self.BASE + '/videos?sort=popular_week' + page_q

    # ---- TVBox contract ----
    def homeContent(self, filter):
        result = {'class': []}
        for tid, name in self.SORTS + self.LISTS + self.CATS:
            result['class'].append({"type_id": tid, "type_name": name})
        try:
            html = self._get(self.BASE + '/videos')
            result['list'] = self._parse_cards(html)
        except Exception:
            result['list'] = []
        if not result['list']:
            result['list'] = self._diag_card()
        return result

    def homeVideoContent(self):
        try:
            vods = self._parse_cards(self._get(self.BASE + '/videos'))
            return {'list': vods if vods else self._diag_card()}
        except Exception:
            return {'list': self._diag_card()}

    def categoryContent(self, tid, pg, filter, extend):
        url = self._list_url(tid, pg)
        try:
            html = self._get(url)
        except Exception:
            html = ''
        vods = self._parse_cards(html)
        pc = self._pagecount(html, pg) if html else 1
        if not vods and int(pg or 1) == 1:
            vods = self._diag_card()
        return {'list': vods, 'page': int(pg or 1),
                'pagecount': pc, 'limit': self.PAGE,
                'total': pc * self.PAGE}

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ''
        else:
            vid = str(ids or '')
        # collection wraps ids as "file@@id"; take the part after @@
        if '@@' in vid:
            vid = vid.split('@@', 1)[1]
        vid = vid.strip()
        if vid == 'diag':
            return {'list': self._diag_card()}
        if not vid.isdigit():
            return {'list': []}
        html = ''
        try:
            html = self._get(self.BASE + '/video/' + vid)
        except Exception:
            html = ''
        if not html:
            # fresh instance without a fetched page: fall back to the cached card
            it = self._items.get(vid)
            if not it:
                return {'list': []}
            return {'list': [{
                "vod_id": vid, "vod_name": it['title'], "vod_pic": it['pic'],
                "vod_remarks": it['remark'], "vod_year": "",
                "vod_actor": "", "vod_director": "",
                "vod_content": it.get('meta', ''),
                "vod_play_from": "Javtiful", "vod_play_url": "720p$" + vid,
            }]}
        title = ''
        m = re.search(r'<h1 id="watch-video-title">([^<]+)</h1>', html)
        if m:
            title = self._clean(m.group(1))
        if not title:
            m = re.search(r'<title>([^<]+?)\s*\|\s*Javtiful</title>', html)
            if m:
                title = self._clean(m.group(1))
        if not title:
            it = self._items.get(vid)
            title = it['title'] if it else ''
        if not title:
            return {'list': []}
        ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)
        ld_text = ld.group(1) if ld else ''
        dur = ''
        m = re.search(r'"duration":"(PT[^"]+)"', ld_text)
        if m:
            dur = self._dur_iso_to_hms(m.group(1))
        year, added = '', ''
        m = re.search(r'"uploadDate":"(\d{4})-(\d{2})-(\d{2})', ld_text)
        if m:
            year = m.group(1)
            added = '%s-%s-%s' % (m.group(1), m.group(2), m.group(3))
        pic = ''
        m = re.search(r'"thumbnailUrl":\["([^"]+)"\]', ld_text)
        if m:
            pic = self._abs(m.group(1))
        if not pic:
            m = re.search(r'<video id="front-player"[^>]*poster="([^"]+)"', html)
            if m:
                pic = self._abs(m.group(1))
        if not pic:
            it = self._items.get(vid)
            pic = it['pic'] if it else ''
        views = ''
        m = re.search(r'<div class="watch-stats">\s*<span>([^<]+)</span>', html)
        if m:
            views = self._clean(m.group(1))
        actress = ''
        im = re.search(r'<strong>(?:Actresses|女优)</strong>', html)
        i = im.start() if im else -1
        if i >= 0:
            seg = html[i:i + 2000]
            jm = re.search(r'<strong>(?:Categories|分类)</strong>', seg)
            if jm:
                seg = seg[:jm.start()]
            names = [self._clean(x) for x in
                     re.findall(r'<a[^>]*>([^<]+)</a>', seg)]
            # actor card nests the name in a <span> after the <img>
            # (<a class="watch-actor-card"><img ...><span>Name</span></a>),
            # so the <a>-text regex above only catches whitespace
            names += [self._clean(x) for x in
                      re.findall(r'<span>([^<]+)</span>', seg)]
            names = [n for n in names if n and n.lower() != 'correction']
            if names:
                actress = ' / '.join(names)
        if not actress:
            m = re.search(r'<meta name="description" content="[^"]* with (.+?) for free at Javtiful"', html)
            if m:
                actress = self._clean(m.group(1))
        if not actress:
            # Chinese meta: 在 Javtiful 免费观看 <name> 出演的 ...
            m = re.search(r'<meta name="description" content="[^"]*免费观看 (.+?) 出演', html)
            if m:
                actress = self._clean(m.group(1))
        cats = []
        im = re.search(r'<strong>(?:Categories|分类)</strong>', html)
        i = im.start() if im else -1
        if i >= 0:
            seg = html[i:i + 1200]
            jm = re.search(r'<strong>(?:Tags|标签)</strong>', seg)
            if jm:
                seg = seg[:jm.start()]
            cats = [self._clean(x) for x in
                    re.findall(r'<a[^>]*>([^<]+)</a>', seg)]
            cats = [c for c in cats if c]
        tags = []
        im = re.search(r'<strong>(?:Tags|标签)</strong>', html)
        i = im.start() if im else -1
        if i >= 0:
            seg = html[i:i + 2000]
            j = seg.find('watch-detail-footer')
            if j >= 0:
                seg = seg[:j]
            tags = [self._clean(x) for x in
                    re.findall(r'<a[^>]*>([^<]+)</a>', seg)]
            tags = [t for t in tags if t]
        vtype = ''
        m = re.search(r'Video Type</strong>\s*<a[^>]*>([^<]+)</a>', html)
        if m:
            vtype = self._clean(m.group(1))
        desc = ''
        m = re.search(r'<meta name="description" content="([^"]*)"', html)
        if m:
            desc = self._clean(m.group(1))
        remark = (dur + (' · ' + vtype if vtype else '')).strip()
        parts = []
        if desc:
            parts.append(desc)
        if actress:
            parts.append('演员：' + actress)
        if cats:
            parts.append('分类：' + ' / '.join(cats))
        if tags:
            parts.append('标签：' + ' / '.join(tags))
        tail = ' '.join(x for x in [views, added] if x)
        if tail:
            parts.append(tail)
        return {'list': [{
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remark,
            "vod_year": year,
            "vod_actor": actress,
            "vod_director": "",
            "vod_content": '\n'.join(parts),
            "vod_play_from": "Javtiful",
            "vod_play_url": "720p$" + vid,
        }]}

    def searchContent(self, key, quick, pg="1"):
        kw = str(key or '').strip()
        if not kw:
            return {'list': []}
        # a pasted Javtiful video link opens that exact video
        m = re.search(r'javtiful\.com/video/(\d+)', kw)
        if m:
            try:
                return self.detailContent([m.group(1)])
            except Exception:
                return {'list': []}
        pg = int(pg or 1)
        url = self.BASE + '/search?q=' + urllib.parse.quote_plus(kw)
        if pg > 1:
            url += '&page=%d' % pg
        try:
            html = self._get(url)
        except Exception:
            html = ''
        vods = self._parse_cards(html)
        pc = self._pagecount(html, pg) if html else 1
        return {'list': vods, 'page': pg,
                'pagecount': pc, 'limit': self.PAGE, 'total': pc * self.PAGE}

    def playerContent(self, flag, id, vipFlags):
        vid = str(id or '').strip()
        if '@@' in vid:
            vid = vid.split('@@', 1)[1]
        vid = vid.strip()
        empty = {"parse": 0, "playUrl": "", "url": "", "header": {}}
        if not vid:
            return empty
        if vid.startswith('http'):
            return {"parse": 0, "playUrl": "", "url": vid, "header": {}}
        if not vid.isdigit():
            return empty
        try:
            url = self._resolve_play(vid)
        except Exception:
            url = ''
        if not url:
            return empty
        # no headers needed: the signed URL works bare (verified 2026-12-02).
        return {"parse": 0, "playUrl": "", "url": url, "header": {}}

    def _resolve_play(self, vid):
        # 1) GET the video page in-session (sets cookies) and take the ticket.
        detail_url = self.BASE + '/video/' + vid
        html = self._get(detail_url)
        if not html:
            return ''
        m = re.search(r'"playback":\{"endpoint":"([^"]*)","ticket":"([^"]*)"', html)
        if not m:
            return ''
        endpoint = self._abs(m.group(1))
        ticket = m.group(2)
        # 2) POST the ticket; the site answers 409 + renewTicket when stale.
        post_headers = dict(self.headers)
        post_headers.update({
            'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
            'Accept': 'application/json',
            'X-Requested-With': 'XMLHttpRequest',
            'Referer': detail_url,
        })
        data = 'ticket=' + urllib.parse.quote(ticket)
        for attempt in range(2):
            try:
                r = self.session.post(endpoint, headers=post_headers,
                                      data=data, timeout=20)
            except Exception:
                if attempt == 0:
                    time.sleep(0.5)
                    continue
                return ''
            try:
                d = r.json()
            except Exception:
                return ''
            if r.status_code == 409 and d.get('renewTicket'):
                ticket = str(d['renewTicket'])
                data = 'ticket=' + urllib.parse.quote(ticket)
                continue
            if r.status_code < 200 or r.status_code >= 300:
                return ''
            if not d.get('success'):
                return ''
            sources = d.get('sources') or []
            if not sources:
                return ''
            src = str(sources[0].get('src') or '')
            if not src:
                return ''
            return self._abs(src)
        return ''
