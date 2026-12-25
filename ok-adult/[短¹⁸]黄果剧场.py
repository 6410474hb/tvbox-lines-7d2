"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '黄果剧场',
  lang: 'hipy'
})
"""
import sys
import re
import json
import urllib.parse
import time
try:
    import requests
except Exception:
    requests=None

try:
    from base.spider import Spider as SpiderBase
except ImportError:
    class SpiderBase(object):
        pass


class Spider(SpiderBase):
    def init(self, extend=""):
        self.siteName = "黄果剧场"
        self.siteUrl = "https://huangguo.video"
        self._ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36")

        # 顶部一级分类（对应网页 category=1/2/3/4）
        self.categories = [
            {"type_id": "1", "type_name": "MV/音乐剧"},
            {"type_id": "2", "type_name": "短片"},
            {"type_id": "3", "type_name": "连续剧"},
            {"type_id": "4", "type_name": "片段"},
        ]

        # 情节标签（tags），从页脚拿到的真实 ID
        self.tag_options = [
            {"n": "全部",     "v": ""},
            {"n": "都市",     "v": "1"},
            {"n": "人妻",     "v": "2"},
            {"n": "校园",     "v": "5"},
            {"n": "职场",     "v": "6"},
            {"n": "古风",     "v": "7"},
            {"n": "乱伦",     "v": "8"},
            {"n": "NTR",      "v": "9"},
            {"n": "玄幻",     "v": "40"},
        ]

        self._play_url_cache = {}

    def getName(self):
        return self.siteName

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ==================== HTTP ====================

    # ---- 过盾取页 ----
    # huangguo.video 是 Cloudflare WAF(Attention Required 403): 认 TLS/HTTP2 指纹,
    # Python requests/urllib 的指纹被拦(手机浏览器能开、爬虫列表空白即此因)。
    # OK影视 Chaquopy 可桥接壳子自带 OkHttp(安卓 TLS 栈+HTTP/2), 指纹接近真实浏览器;
    # 优先走 OkHttp, 失败回退 requests Session。cookie 手工保存回放(cf/hg_age)。
    def _headers(self, referer=None):
        return {
            "User-Agent": ("Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                           "AppleWebKit/537.36 (KHTML, like Gecko) "
                           "Chrome/124.0.0.0 Mobile Safari/537.36"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin" if referer else "none",
            "Sec-Fetch-User": "?1",
            "Referer": referer or (self.siteUrl + "/"),
        }

    def _cookie_str(self):
        jar = getattr(self, '_jar', None) or {}
        parts = ["hg_age=1"] + ["%s=%s" % kv for kv in jar.items()]
        return "; ".join(parts)

    def _store_cookies(self, set_cookies):
        jar = getattr(self, '_jar', None)
        if jar is None:
            jar = self._jar = {}
        for sc in set_cookies or []:
            first = str(sc).split(';', 1)[0].strip()
            if '=' in first:
                k, v = first.split('=', 1)
                if k.strip() and k.strip() != 'hg_age':
                    jar[k.strip()] = v.strip()

    def _okhttp_get(self, url, referer=None):
        client = getattr(self, '_ok_client', None)
        if client is None:
            from java import jclass
            OkHttpClient = jclass('okhttp3.OkHttpClient')
            TimeUnit = jclass('java.util.concurrent.TimeUnit')
            client = (OkHttpClient.Builder()
                      .connectTimeout(20, TimeUnit.SECONDS)
                      .readTimeout(40, TimeUnit.SECONDS)
                      .followRedirects(True)
                      .build())
            self._ok_client = client
            self._RequestBuilder = jclass('okhttp3.Request$Builder')
        b = self._RequestBuilder().url(url)
        for k, v in self._headers(referer).items():
            b = b.header(k, v)
        b = b.header("Cookie", self._cookie_str())
        resp = client.newCall(b.build()).execute()
        try:
            code = resp.code()
            try:
                self._store_cookies(list(resp.headers().values("Set-Cookie")))
            except Exception:
                pass
            body = resp.body()
            text = str(body.string()) if body is not None else ""
            return code, text
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def _session(self):
        s = getattr(self, '_sess', None)
        if s is None and requests is not None:
            s = requests.Session()
            self._sess = s
        return s

    def _fetch(self, url, referer=None):
        # 1) OkHttp(壳子环境)
        try:
            code, text = self._okhttp_get(url, referer)
            if code == 200 and text and 'Attention Required' not in text:
                return text
        except Exception:
            pass
        # 2) requests Session 兜底(沙盒/无 Java 桥时)
        try:
            s = self._session()
            if s is not None:
                h = self._headers(referer)
                h["Cookie"] = self._cookie_str()
                r = s.get(url, headers=h, timeout=40)
                self._store_cookies(r.headers.get('Set-Cookie', '').split(', ') if r.headers.get('Set-Cookie') else [])
                if r.status_code == 200 and r.text and 'Attention Required' not in r.text:
                    return r.text
        except Exception:
            pass
        return ""

    def _http_get(self, url, referer=None):
        text = self._fetch(url, referer)
        if text:
            return text
        # 预热: 先访首页拿 cookie 再重试目标页(Referer 链)
        if not url.rstrip('/').endswith('huangguo.video'):
            self._fetch(self.siteUrl + "/")
            text = self._fetch(url, referer or (self.siteUrl + "/"))
            if text:
                return text
        return self._fetch(url, referer)

    # ==================== 列表解析 ====================

    def _parse_list(self, html):
        """同时兼容列表页 video-card 与搜索页 search-content-card"""
        if not html:
            return []

        items = []
        seen = set()

        for art in re.finditer(
            r'<article class="(?:video-card|search-content-card)[^"]*">(.*?)</article>',
            html, re.S
        ):
            block = art.group(1)

            link_m = re.search(r'<a[^>]+href="((?:https?://[^"/]+)?/(?:video|series)/[^"]+)"', block)
            if not link_m:
                continue
            path = re.sub(r'^https?://[^/]+','',link_m.group(1).strip())

            if path.startswith('/video/'):
                vid = 'video:' + path[len('/video/'):].strip('/')
            elif path.startswith('/series/'):
                vid = 'series:' + path[len('/series/'):].strip('/')
            else:
                continue

            if vid in seen:
                continue

            img_m = re.search(r'<img[^>]+(?:data-src|data-original|src)="([^"]+)"', block)
            cover = img_m.group(1).strip() if img_m else ""
            if cover.startswith('/'):
                cover = self.siteUrl + cover

            title = ""
            alt_m = re.search(r'<img[^>]+alt="([^"]*)"', block)
            if alt_m:
                title = alt_m.group(1).strip()
            if not title:
                t_m = re.search(
                    r'<p[^>]*class="[^"]*(?:text-cream|font-display)[^"]*"[^>]*>([^<]+)</p>',
                    block
                )
                if t_m:
                    title = t_m.group(1).strip()

            tag = ""
            tag_m = re.search(
                r'<span class="absolute bottom-2 right-2[^"]*">([^<]+)</span>', block)
            if tag_m:
                tag = tag_m.group(1).strip()

            sub = ""
            sub_m = re.search(
                r'<p class="mt-2[^"]*font-mono-meta[^"]*">(.*?)</p>', block, re.S)
            if sub_m:
                sub = re.sub(r'<[^>]+>', '', sub_m.group(1)).strip()

            parts = []
            if tag:
                parts.append(tag)
            if sub:
                parts.append(sub)

            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": cover,
                "vod_remarks": " · ".join(parts),
            })

        return items

    # ==================== 详情页解析 ====================

    def _extract_title(self, html):
        t_m = re.search(r'<title>(.*?)</title>', html, re.S)
        if t_m:
            title = t_m.group(1).strip()
            title = re.sub(r'\s*[-–|·]\s*黄果剧场.*$', '', title).strip()
            return title
        return ""

    def _extract_cover(self, html):
        m = re.search(r'<meta\s+property="og:image"\s+content="([^"]+)"', html)
        if m:
            return m.group(1).strip()
        m = re.search(r'data-poster="([^"]+)"', html)
        if m:
            pic = m.group(1).strip()
            return pic if pic.startswith('http') else self.siteUrl + pic
        return ""

    def _extract_intro(self, html):
        m = re.search(r'<meta\s+name="description"\s+content="([^"]+)"', html)
        return m.group(1).strip() if m else ""

    def _extract_hls(self, html):
        if not html:
            return ""
        m = re.search(r'data-(?:hls|play-src)="([^"]+)"', html)
        if m:
            url = m.group(1).strip()
            if url.startswith('//'):
                url = 'https:' + url
            elif url.startswith('/'):
                url = self.siteUrl + url
            return url
        return ""

    def _extract_episodes(self, html):
        """系列页选集: 站方实际是 video-card 块(块内 /video/ 链接+data-hls),
        不是 ep-chip 锚点(旧解析因此拿不到集数, 详情无播放源)。
        通用解析: 扫所有 /video/ 链接, 就近抓 data-hls, 集数从文本/标题提取,
        去重后按集数升序(站方页面是降序)。"""
        if not html:
            return []
        eps = []
        seen = set()
        for m in re.finditer(
            r'<a\b[^>]*href="((?:https?://[^"/]+)?/video/([^"/?#]+)[^"]*)"[^>]*>(.*?)</a>',
            html, re.S
        ):
            href, ep_id, inner = m.group(1), m.group(2), m.group(3)
            if ep_id in seen:
                continue
            # data-hls 只在锚点所在卡片块内找, 避免抓到相邻集
            blk_start = html.rfind('<article', 0, m.start())
            blk_end = html.find('</article>', m.end())
            if blk_start >= 0 and blk_end > m.end() and blk_end - blk_start < 4000:
                win = html[blk_start:blk_end]
            else:
                win = html[m.start():m.end()]
            hls = ""
            hm = re.search(r'data-(?:hls|play-src)="([^"]+)"', win)
            if hm:
                hls = hm.group(1).strip()
                if hls.startswith('//'):
                    hls = 'https:' + hls
                elif hls.startswith('/'):
                    hls = self.siteUrl + hls
            text = re.sub(r'<[^>]+>', ' ', inner)
            text = re.sub(r'\s+', ' ', text).strip()
            num = None
            nm = re.search(r'第\s*0*(\d+)\s*[集话期]', text) or re.fullmatch(r'0*(\d+)', text)
            if nm:
                num = int(nm.group(1))
            seen.add(ep_id)
            eps.append({"name": text, "num": num, "ep_id": ep_id,
                        "url": self.siteUrl + '/video/' + ep_id, "hls": hls})
        # 有集数的按集数升序; 无集数保持页面顺序(降序时反转)
        if eps and all(e["num"] for e in eps):
            eps.sort(key=lambda e: e["num"])
        elif len(eps) > 1:
            eps.reverse()
        for i, e in enumerate(eps, 1):
            n = e["num"] or i
            e["name"] = "第%d集" % n
        return eps

    def _extract_series_url(self, html):
        m = re.search(r'data-series-url="([^"]+)"', html)
        if m:
            url = m.group(1).strip()
            return url if url.startswith('http') else self.siteUrl + url
        return ""

    # ==================== m3u8 逐层展开，找真实 mp4 ====================

    def _resolve_mp4_from_m3u8(self, master_url, referer):
        if not master_url:
            return ""

        content = self._http_get(master_url, referer=referer)
        if not content:
            return ""

        m = re.search(r'https?://[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', content)
        if m:
            return m.group(0)

        base = master_url.rsplit('/', 1)[0]
        sub_urls = []
        for line in content.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('http') and '.m3u8' in line:
                sub_urls.append(line)
            elif line.endswith('.m3u8'):
                sub_urls.append(base + '/' + line.lstrip('/'))

        priority = ['720p', '1080p', '480p', '360p']

        def score(u):
            for i, p in enumerate(priority):
                if p in u:
                    return i
            return 99

        sub_urls.sort(key=score)

        for sub in sub_urls:
            sub_content = self._http_get(sub, referer=referer)
            if not sub_content:
                continue
            m = re.search(r'https?://[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', sub_content)
            if m:
                return m.group(0)
            sub_base = sub.rsplit('/', 1)[0]
            for line in sub_content.split('\n'):
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '.mp4' in line:
                    if line.startswith('http'):
                        return line
                    elif line.startswith('/'):
                        return self.siteUrl + line
                    else:
                        return sub_base + '/' + line
        return ""

    # ==================== TVBox 接口 ====================

    def homeContent(self, filter):
        # 三组筛选：尺度、标签、排序
        filters = {
            "1": self._build_filters(),
            "2": self._build_filters(),
            "3": self._build_filters(),
            "4": self._build_filters(),
        }
        return {"class": self.categories, "filters": filters}

    def _build_filters(self):
        return [
            {
                "key": "rating",
                "name": "尺度",
                "value": [
                    {"n": "全部",  "v": ""},
                    {"n": "安全",  "v": "safe"},
                    {"n": "裸露",  "v": "nude"},
                    {"n": "限制级", "v": "explicit"},
                ]
            },
            {
                "key": "tags",
                "name": "标签",
                "value": self.tag_options,
            },
            {
                "key": "sort",
                "name": "排序",
                "value": [
                    {"n": "最新发布", "v": "latest"},
                    {"n": "最热",     "v": "hot"},
                ]
            },
        ]

    def homeVideoContent(self):
        html = self._http_get(f"{self.siteUrl}/videos")
        items = self._parse_list(html)
        return {"list": items[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg or 1)
        extend = extend or {}

        # 组装 URL：category + rating + tags + sort + page
        params = [f"category={tid}"]
        if extend.get("rating"):
            params.append(f"rating={extend['rating']}")
        if extend.get("tags"):
            params.append(f"tags={extend['tags']}")
        if extend.get("sort"):
            params.append(f"sort={extend['sort']}")
        if page > 1:
            params.append(f"page={page}")

        url = f"{self.siteUrl}/videos?" + "&".join(params)

        html = self._http_get(url)
        items = self._parse_list(html)

        # 从 HTML 里尝试拿总页数
        pagecount = page + 1 if items else page
        m = re.search(r'共\s*(\d+)\s*部', html)
        if m:
            total = int(m.group(1))
            page_size = 20
            if total > 0:
                pagecount = (total + page_size - 1) // page_size

        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 999,
        }

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": page, "pagecount": 1}

        url = f"{self.siteUrl}/search?q={urllib.parse.quote(kw)}"
        if page > 1:
            url += f"&page={page}"

        html = self._http_get(url)
        items = self._parse_list(html)

        return {
            "list": items,
            "page": page,
            "pagecount": page + 1 if items else page,
            "limit": 20,
            "total": len(items),
        }

    def detailContent(self, ids):
        raw = str(ids[0] if isinstance(ids, (list, tuple)) else ids).strip()
        if not raw:
            return {"list": []}

        if raw.startswith('video:'):
            kind, real_id = 'video', raw[len('video:'):]
        elif raw.startswith('series:'):
            kind, real_id = 'series', raw[len('series:'):]
        else:
            kind, real_id = 'video', raw

        url = f"{self.siteUrl}/{kind}/{real_id}"
        html = self._http_get(url)
        if not html:
            return {"list": []}

        title = self._extract_title(html) or real_id
        pic = self._extract_cover(html)
        intro = self._extract_intro(html)

        play_urls = []

        if kind == 'series':
            eps = self._extract_episodes(html)
            for ep in eps:
                play_urls.append(f"{ep['name']}${ep.get('hls') or ep['url']}")
            if not play_urls:
                vurl = self._extract_hls(html)
                play_urls.append(f"正片${vurl or url}")
        else:
            series_url = self._extract_series_url(html)
            if series_url:
                shtml = self._http_get(series_url)
                eps = self._extract_episodes(shtml)
                if eps:
                    for ep in eps:
                        play_urls.append(f"{ep['name']}${ep.get('hls') or ep['url']}")
            if not play_urls:
                vurl = self._extract_hls(html)
                if vurl:
                    play_urls.append(f"正片${vurl}")
                else:
                    play_urls.append(f"正片${url}")

        return {
            "list": [{
                "vod_id": raw,
                "vod_name": title,
                "vod_pic": pic,
                "vod_content": intro,
                "vod_remarks": f"共{len(play_urls)}集" if play_urls else "",
                "vod_play_from": "黄果" if play_urls else "",
                "vod_play_url": "#".join(play_urls),
            }]
        }


    def _preview_token(self, referer=None):
        # 公开访客播放凭证: GET /api/preview-token, 取 HLS AES 钥(/api/hls_key/*)
        # 时以 X-Preview-Token 头出示。它只是取钥凭证, 不是 VIP 授权:
        # VIP 集试看范围由服务端清单/授权决定, 此凭证不扩大范围。
        now = time.time()
        tok = getattr(self, '_pv_token', '')
        if tok and getattr(self, '_pv_exp', 0) > now + 30:
            return tok
        try:
            text = self._fetch(self.siteUrl + "/api/preview-token", referer)
            data = json.loads(text) if text else {}
            if data.get('ok') and data.get('token'):
                self._pv_token = str(data['token'])
                exp = data.get('expires_in') or 300
                self._pv_exp = now + max(30, min(int(exp), 1800))
                return self._pv_token
        except Exception:
            pass
        return ""

    def _play_header(self, referer=None):
        h = {
            "User-Agent": self._headers()["User-Agent"],
            "Referer": referer or (self.siteUrl + "/"),
            "Origin": self.siteUrl,
            "Cookie": self._cookie_str(),
        }
        tok = self._preview_token(referer)
        if tok:
            h["X-Preview-Token"] = tok
        return h

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 1, "url": raw}

        if raw in self._play_url_cache:
            cached = self._play_url_cache[raw]
            return {
                "parse": 0,
                "url": cached,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                }
            }

        final_url = ""

        if raw.startswith('http') and '/video/' in raw and not self.isVideoFormat(raw):
            html = self._http_get(raw)
            master = self._extract_hls(html)
            if master:
                self._play_url_cache[raw] = master
                return {
                    "parse": 0,
                    "url": master,
                    "header": self._play_header(raw),
                }

        elif self.isVideoFormat(raw) and '.m3u8' in raw:
            return {
                "parse": 0,
                "url": raw,
                "header": self._play_header(),
            }

        elif self.isVideoFormat(raw) and '.mp4' in raw:
            final_url = raw

        if final_url:
            self._play_url_cache[raw] = final_url
            return {
                "parse": 0,
                "url": final_url,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                }
            }

        return {
            "parse": 1,
            "url": raw,
            "header": {
                "User-Agent": self._ua,
                "Referer": self.siteUrl + "/",
                "Cookie": "hg_age=1",
            }
        }

    def localProxy(self, params):
        return [404, "text/plain; charset=utf-8", "disabled"]

    def liveContent(self):
        return ""

    def action(self, action):
        return {"msg": "ok"}