# -*- coding: utf-8 -*-
# 47O福利社（原 74P）写真图集源 —— TVBox / FongMi Python 源
#
# 本次修复要点：
#   1. 站点已迁移：www.74p.net → www.47o.net，改为 init 时按域名池探测，跟随 301 取真实主域
#   2. 一级列表结构是 article.media-card（旧脚本用 <li> + site-main / index_ajax_list，全部匹配不到 → 列表恒为空）
#   3. 分类路径改为 /meitu/category/<slug>（旧的 /xiurenwang 会 301），另留旧 type_id 兼容映射
#   4. 图集按 43 张/页分页（相邻页有 1 张重叠），改为读分页导航抓全部页 + 并发 + 去重合并
#   5. 图片只在 section.meitu-gallery 内提取（旧正则无容器限定，会混进封面/logo/相关推荐图）
#   6. 漫画/小说分区返回「内容解锁」页（需登录），不再作为分类暴露，避免点了永远是空
#   7. 对外方法统一 try/except 兜底，图页用线程本地 Session、短超时、不重试，避免壳端卡死/闪退

import re
import html as htmllib
import threading
from urllib.parse import quote, urlparse
from concurrent.futures import ThreadPoolExecutor

import requests
from requests.adapters import HTTPAdapter

try:
    from urllib3.util.retry import Retry
except Exception:  # 老版本 requests 内置 urllib3
    try:
        from requests.packages.urllib3.util.retry import Retry
    except Exception:
        Retry = None

from base.spider import Spider

try:
    requests.packages.urllib3.disable_warnings()
except Exception:
    pass


class Spider(Spider):

    # 站点换域名时只需改这里；按顺序探测，第一个能打开的生效
    SEEDS = [
        "https://www.47o.net",
        "https://www.74p.net",
        "https://www.xaavv.com",
        "https://www.xaavv.my",
    ]

    UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

    # 写真分区（漫画/小说分区需登录解锁，不对外暴露）
    CATS = [
        ("最新更新", "meitu"),
        ("秀人网", "meitu/category/xiurenwang"),
        ("Cosplay", "meitu/category/cosplay"),
        ("语画界", "meitu/category/yuhuajie"),
        ("花漾", "meitu/category/huayang"),
        ("星颜社", "meitu/category/xingyanshe"),
        ("嗲囡囡", "meitu/category/feilin"),
        ("爱蜜社", "meitu/category/aimishe"),
        ("波萝社", "meitu/category/boluoshe"),
        ("尤物馆", "meitu/category/youwuguan"),
        ("优星馆", "meitu/category/uxing"),
        ("影私荟", "meitu/category/wings"),
        ("星乐园", "meitu/category/xingleyuan"),
        ("蜜桃社", "meitu/category/miitao"),
        ("顽味生活", "meitu/category/taste"),
        ("魅妍社", "meitu/category/meiyanshe"),
        ("美媛馆", "meitu/category/meiyuanguan"),
        ("糖果画报", "meitu/category/candyhuabao"),
        ("花の颜", "meitu/category/huayan"),
        ("模范学院", "meitu/category/mofanxueyuan"),
        ("艺图语", "meitu/category/yituyu"),
        ("爱美足", "meitu/category/mzsock"),
    ]

    # 旧配置里可能残留的 type_id（不带 /meitu/category/ 前缀）
    LEGACY_TIDS = {
        "xiurenwang", "cosplay", "yuhuajie", "huayang", "xingyanshe", "feilin",
        "aimishe", "boluoshe", "youwuguan", "uxing", "wings", "xingleyuan",
        "miitao", "taste", "meiyanshe", "meiyuanguan", "candyhuabao", "huayan",
        "mofanxueyuan", "yituyu", "mzsock",
    }

    def getName(self):
        return "47O福利社(写真)"

    # ==========================
    #  初始化
    # ==========================
    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass

        self.base_url = self.SEEDS[0]
        self.timeout = 12
        self.img_timeout = 8
        self.max_pages = 60        # 图集最多抓 60 页（约 2500 张），防异常站拖死
        self.max_workers = 5       # 图页并发数：过高在低配盒子上易被系统杀进程
        self._local = threading.local()

        self.headers = {
            'User-Agent': self.UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Connection': 'keep-alive',
        }

        self.session = requests.Session()
        self.session.headers.update(self.headers)
        retries = Retry(total=2, backoff_factor=0.6, status_forcelist=[500, 502, 503, 504]) if Retry else 0
        adapter = HTTPAdapter(pool_connections=10, pool_maxsize=10, max_retries=retries)
        self.session.mount('https://', adapter)
        self.session.mount('http://', adapter)

        self._resolve_base()
        self.headers['Referer'] = self.base_url + '/'

    def destroy(self):
        try:
            if hasattr(self, 'session'):
                self.session.close()
        except Exception:
            pass

    # ==========================
    #  域名探测 / 基础工具
    # ==========================
    def _resolve_base(self):
        """按域名池探测，跟随 301 取真实主域；全失败则用第一个种子域名。"""
        for seed in self.SEEDS:
            try:
                r = requests.get(seed, headers=self.headers, timeout=6,
                                 verify=False, allow_redirects=True)
                if r.status_code != 200:
                    continue
                txt = r.text or ''
                if 'media-card' in txt or '47O福利社' in txt or 'page-gallery' in txt:
                    u = urlparse(r.url)
                    if u.netloc:
                        self.base_url = '%s://%s' % (u.scheme or 'https', u.netloc)
                        return
            except Exception:
                continue
        self.base_url = self.SEEDS[0].rstrip('/')

    def _hosts(self):
        hosts = set()
        for s in list(self.SEEDS) + [self.base_url]:
            net = urlparse(s).netloc.lower()
            if not net:
                continue
            hosts.add(net)
            hosts.add(net[4:] if net.startswith('www.') else 'www.' + net)
        return hosts

    def _abs(self, url):
        """相对/旧域名链接统一转成当前主域下的绝对地址；CDN 等外部地址原样返回。"""
        if not url:
            return ''
        url = htmllib.unescape(str(url).strip())
        if url.startswith('//'):
            url = 'https:' + url
        elif url.startswith('/'):
            return self.base_url + url
        elif not url.startswith(('http://', 'https://')):
            return self.base_url + '/' + url.lstrip('./')
        u = urlparse(url)
        if u.netloc.lower() in self._hosts():
            return self.base_url + (u.path or '/') + (('?' + u.query) if u.query else '')
        return url

    @staticmethod
    def _clean(s):
        if not s:
            return ''
        s = re.sub(r'<[^>]+>', ' ', s)
        s = htmllib.unescape(s)
        return re.sub(r'\s+', ' ', s).strip()

    def fetch(self, url, timeout=None):
        """列表/详情页请求：主 session，带重试。"""
        try:
            r = self.session.get(url, headers=self.headers,
                                 timeout=timeout or self.timeout,
                                 verify=False, allow_redirects=True)
            if r.status_code == 200:
                r.encoding = 'utf-8'
                return r
        except Exception:
            pass
        return None

    def _img_session(self):
        """图页/并发用的线程本地 Session，不复用主 session（线程安全，且快速失败）。"""
        s = getattr(self._local, 'session', None)
        if s is None:
            s = requests.Session()
            s.headers.update(self.headers)
            adapter = HTTPAdapter(pool_connections=6, pool_maxsize=6, max_retries=0)
            s.mount('https://', adapter)
            s.mount('http://', adapter)
            self._local.session = s
        return s

    def _get_text(self, url, timeout=None):
        """抓单页 HTML：失败返回 None；只对瞬时异常重试一次，4xx/5xx 直接放弃。"""
        timeout = timeout or self.img_timeout
        for attempt in (0, 1):
            try:
                r = self._img_session().get(url, headers=self.headers, timeout=timeout,
                                            verify=False, allow_redirects=True)
                if r.status_code == 200:
                    r.encoding = 'utf-8'
                    return r.text
                return None
            except Exception:
                if attempt == 0:
                    continue
        return None

    # ==========================
    #  列表解析
    # ==========================
    def _parse_cards(self, html):
        """解析 article.media-card 卡片；跳过「相关推荐」compact-card 和外站镜像卡片。"""
        out = []
        if not html:
            return out
        hosts = self._hosts()

        for m in re.finditer(r'<article class="([^"]*media-card[^"]*)"[^>]*>(.*?)</article>',
                            html, re.S):
            cls, block = m.group(1), m.group(2)
            if 'compact-card' in cls:
                continue

            a = re.search(r'<a[^>]+href=["\']([^"\']+)["\']', block)
            if not a:
                continue
            href = self._abs(a.group(1))
            if not href.startswith('http'):
                continue
            if urlparse(href).netloc.lower() not in hosts:
                continue

            pic = ''
            for tag in re.findall(r'<img[^>]*>', block):
                for attr in ('data-original', 'data-src', 'src'):
                    mm = re.search(attr + r'=["\']([^"\']+)["\']', tag, re.I)
                    if mm and mm.group(1).strip().startswith(('http', '//', '/')):
                        pic = self._abs(mm.group(1))
                        break
                if pic:
                    break

            title = ''
            tm = re.search(r'<a[^>]*class=["\'][^"\']*media-title[^"\']*["\'][^>]*>(.*?)</a>',
                           block, re.S)
            if tm:
                title = self._clean(tm.group(1))
            if not title:
                am = re.search(r'alt=["\']([^"\']*)["\']', block)
                title = self._clean(am.group(1)) if am else ''
            if not title or len(title) > 120:
                continue

            badge = re.search(r'media-badge[^>]*>([^<]*)<', block)
            remarks = self._clean(badge.group(1)) if badge else ''
            if not remarks:
                km = re.search(r'media-kicker[^>]*>([^<]*)<', block)
                remarks = self._clean(km.group(1)) if km else '写真'
            if not pic:
                pic = self.base_url + '/static/nvshen/img/logo_47o.png'

            out.append({
                'vod_id': href,
                'vod_name': title,
                'vod_pic': pic,
                'vod_remarks': remarks,
            })
        return out

    @staticmethod
    def _last_page(html):
        """从分页导航（页码链接里的 /page/N）取最大页码；没有导航则认为只有一页。"""
        m = re.search(r'<nav class="pagination">(.*?)</nav>', html or '', re.S)
        if m:
            nums = [int(x) for x in re.findall(r'/page/(\d+)', m.group(1))]
            if nums:
                return max(nums)
        m = re.search(r'第\((\d+)/(\d+)\)页', html or '')
        if m:
            return int(m.group(2))
        return 1

    def _parse_list(self, url, pg):
        empty = {'list': [], 'page': pg, 'pagecount': pg, 'limit': 20, 'total': 0}
        resp = self.fetch(url)
        if not resp:
            return empty
        html = resp.text
        cards = self._parse_cards(html)
        if not cards:
            return empty
        pagecount = self._last_page(html)
        if pagecount < pg:
            pagecount = pg
        return {
            'list': cards,
            'page': pg,
            'pagecount': pagecount,
            'limit': len(cards),
            'total': pagecount * max(len(cards), 1),
        }

    def _fix_tid(self, tid):
        tid = (tid or 'meitu').strip().strip('/')
        if not tid:
            tid = 'meitu'
        if tid in self.LEGACY_TIDS:
            return 'meitu/category/' + tid
        return tid

    # ==========================
    #  对外接口
    # ==========================
    def homeContent(self, filter):
        return {'class': [{'type_name': n, 'type_id': t} for n, t in self.CATS]}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
            if pg < 1:
                pg = 1
            tid = self._fix_tid(tid)
            url = '%s/%s' % (self.base_url, tid)
            if pg > 1:
                url += '/page/%d' % pg
            return self._parse_list(url, pg)
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

    def searchContent(self, key, quick, pg=1):
        try:
            pg = int(pg or 1)
            if pg < 1:
                pg = 1
            kw = quote((key or '').strip())
            if not kw:
                return {'list': [], 'page': pg, 'pagecount': pg, 'limit': 20, 'total': 0}
            url = '%s/search/%s' % (self.base_url, kw)
            if pg > 1:
                url += '/page/%d' % pg
            res = self._parse_list(url, pg)
            if not res['list']:
                # 站点分页导航走 /search/meitu/<kw>/page/N，兜底再试一次
                alt = '%s/search/meitu/%s' % (self.base_url, kw)
                if pg > 1:
                    alt += '/page/%d' % pg
                alt_res = self._parse_list(alt, pg)
                if alt_res['list']:
                    return alt_res
            return res
        except Exception:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

    def detailContent(self, ids):
        try:
            if isinstance(ids, (list, tuple)):
                url = ids[0] if ids else ''
            else:
                url = str(ids)
            url = self._abs(url)
            if not url:
                return {'list': []}

            resp = self.fetch(url)
            if not resp:
                return {'list': []}
            html = resp.text

            name = ''
            h1 = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S)
            if h1:
                name = self._clean(h1.group(1))
            if not name:
                hm = re.search(r'data-history-title=["\']([^"\']*)["\']', html)
                name = self._clean(hm.group(1)) if hm else ''
            if not name:
                # 页面没有标题（条目已删除/地址失效），不要伪造详情
                return {'list': []}

            cover = ''
            cm = re.search(r'data-history-cover=["\']([^"\']+)["\']', html)
            if cm:
                cover = self._abs(cm.group(1))
            if not cover:
                og = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html)
                if og:
                    cover = self._abs(og.group(1))
            if not cover:
                imgs = self._extract_images(html)
                cover = imgs[0] if imgs else ''

            cat = ''
            em = re.search(r'<div class="eyebrow">([^<]*)</div>', html)
            if em:
                cat = self._clean(em.group(1))

            total = 0
            cnt = re.search(r'fa-picture-o["\']?>\s*</i>\s*(\d+)\s*张', html)
            if not cnt:
                cnt = re.search(r'(\d+)\s*张', html)
            if cnt:
                total = int(cnt.group(1))

            date = ''
            dm = re.search(r'fa-clock-o["\']?>\s*</i>\s*([0-9/\-\.]+)', html)
            if dm:
                date = dm.group(1)

            tags = []
            tb = re.search(r'content-tag-links[^>]*>(.*?)</div>', html, re.S)
            if tb:
                tags = [self._clean(x) for x in re.findall(r'>([^<>]+)<', tb.group(1))]
                tags = [t for t in tags if t and t not in ('#', '')]

            parts = []
            if cat:
                parts.append('分类：' + cat)
            if total:
                parts.append('图集：%d 张' % total)
            if date:
                parts.append('发布：' + date)
            if tags:
                parts.append('标签：' + '、'.join(tags[:8]))
            content = '｜'.join(parts)

            remarks = '%d张' % total if total else '写真'
            play_name = '全集（%d张）' % total if total else '在线观看'
            vod = {
                'vod_id': url,
                'vod_name': name,
                'vod_pic': cover,
                'type_name': cat or '写真',
                'vod_remarks': remarks,
                'vod_content': content,
                'vod_play_from': '47O写真',
                'vod_play_url': '%s$%s' % (play_name, url),
            }
            return {'list': [vod]}
        except Exception:
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        try:
            url = self._abs(id)
            images = self._scrape_images(url) if url else []
            if not images:
                return {'parse': 0, 'playUrl': '', 'url': '', 'header': ''}
            return {
                'parse': 0,
                'playUrl': '',
                'url': 'pics://' + '&&'.join(images),
                'header': '',
            }
        except Exception:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': ''}

    # ==========================
    #  图集抓取
    # ==========================
    def _extract_images(self, html):
        """只在 section.meitu-gallery 内取图，避免混入 logo、封面、相关推荐。"""
        if not html:
            return []
        seg = ''
        m = re.search(r'<section class="meitu-gallery"[^>]*>(.*?)</section>', html, re.S)
        if m:
            seg = m.group(1)
        elif 'meitu-img' in html:
            seg = html
        out = []
        for tag in re.findall(r'<img[^>]*>', seg):
            src = ''
            for attr in ('data-original', 'data-src', 'src'):
                mm = re.search(attr + r'=["\']([^"\']+)["\']', tag, re.I)
                if mm:
                    src = mm.group(1)
                    break
            src = htmllib.unescape((src or '').strip())
            # 页面里有 JS 拼接的模板 '+src+'，非真实地址，直接丢弃
            if not src.startswith(('http://', 'https://', '//', '/')):
                continue
            low = src.lower()
            if any(x in low for x in ('.gif', '.svg', 'logo', 'avatar', 'icon', 'blank', 'placeholder')):
                continue
            src = self._abs(src)
            if src not in out:
                out.append(src)
        return out

    def _total_count(self, html):
        m = re.search(r'fa-picture-o["\']?>\s*</i>\s*(\d+)\s*张', html or '')
        if m:
            return int(m.group(1))
        return 0

    def _scrape_images(self, url):
        """抓第一页 → 读分页导航 → 并发抓其余页 → 按页码顺序合并去重。"""
        images = []
        seen = set()

        def add(srcs):
            for s in srcs:
                if s not in seen:
                    seen.add(s)
                    images.append(s)

        first = self._get_text(url)
        if not first:
            return images
        add(self._extract_images(first))

        last = self._last_page(first)
        if last <= 1:
            # 分页导航缺失时，按「总张数 / 每页 43 张」估算
            total = self._total_count(first)
            if total > 43:
                last = (total + 42) // 43
        if last > self.max_pages:
            last = self.max_pages
        if last <= 1:
            return images

        base = url.rstrip('/')
        page_urls = ['%s/page/%d' % (base, n) for n in range(2, last + 1)]
        workers = self.max_workers
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for start in range(0, len(page_urls), workers):
                batch = page_urls[start:start + workers]
                futs = [pool.submit(self._get_text, u) for u in batch]
                got = 0
                for f in futs:
                    try:
                        html = f.result(timeout=self.img_timeout + 8)
                    except Exception:
                        html = None
                    if html:
                        add(self._extract_images(html))
                        got += 1
                if got == 0:
                    break
        return images