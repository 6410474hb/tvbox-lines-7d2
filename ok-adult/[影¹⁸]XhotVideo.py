#xhotvideo 蜘蛛 v1.1.0 『20261216』
import base64
import gzip
import html as html_mod
import http.cookiejar
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

TIMEOUT = 8
_BRAND = "巨乳—●○◎-"
_LINE_MAIN = "巨乳—●○◎-"
_LINE_FEED = "巨乳—●○◎-$$$沉浸连刷"
_PAGE_SIZE = 36
# 死链过滤（v1.1.0）：原推文被删的 twimg 源返回 403/404，列表预检后剔除
_FILTER_BUDGET = 25        # 单次列表过滤总时间上限（秒），超时未检完的保留
_FILTER_THREADS = 6  # 并发太高会被站限速打到全断连（实验室12线程0条出结论，6线程22条）
_CACHE_MAX = 2000
_CACHE_TTL = 6 * 3600      # 明确活/死结论缓存时长
_UNKNOWN_TTL = 300         # 未检出结论时 stream 缓存时长

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base.spider import BaseSpider
    except Exception:
        try:
            from spider import Spider as BaseSpider
        except Exception:
            try:
                from spider import BaseSpider
            except Exception:
                class BaseSpider(object):
                    pass

# 明确未成年指向的标签不收
_BLOCK_SLUGS = {"jk", "lolita", "beautiful-girl"}
_BLOCK_NAMES = {"女高中生", "少女系", "美少女"}

_FIXED = [
    ("feed_stream", "🔥 沉浸连刷", ""),
    ("new", "最新收录", "/videos/sort/new"),
    ("day", "今日热门", "/videos/period/day"),
    ("week", "本周热门", "/videos/period/week"),
    ("month", "本月热门", "/videos/period/month"),
    ("total", "总热门", "/videos/period/total"),
    ("views", "播放最多", "/videos"),
    ("favorite", "收藏榜", "/videos/sort/favorite"),
    ("sort_duration", "时长最长", "/videos/sort/duration"),
    ("dur_short", "5分钟内", "/videos/sort/new/duration/short"),
    ("dur_medium", "5-30分钟", "/videos/sort/new/duration/medium"),
    ("dur_long", "30分钟以上", "/videos/sort/new/duration/long"),
]
_FIXED_PATH = {tid: path for tid, _n, path in _FIXED if path}

# 兜底标签表（2026-12-16 官网 /tags 实抓，已删 jk/lolita/beautiful-girl）
_FALLBACK_TAGS = [
    ("anime", "动漫 / 二次元", "1K"), ("kyonyu", "丰胸", "423"),
    ("shaved", "光滑风格", "331"), ("personal-filming", "私人拍摄", "221"),
    ("hamedori", "自摄", "214"), ("sm", "SM 题材", "213"),
    ("small-breasts", "小胸", "209"), ("masturbation", "自我表达", "206"),
    ("fellatio", "口部艺术", "162"), ("female-pervert", "大胆女性", "162"),
    ("outdoor", "户外场景", "159"), ("shirouto", "业余", "153"),
    ("gay", "男同性恋・男娘", "153"), ("big-sister", "姐姐", "149"),
    ("orgy", "群体场景", "146"), ("uncensored", "未修饰", "145"),
    ("cosplay", "角色扮演", "145"), ("married-woman", "已婚女性", "144"),
    ("gal", "时尚女孩", "119"), ("incest", "家庭主题", "117"),
    ("titjob", "胸部表演", "117"), ("voyeur", "隐藏拍摄", "114"),
    ("cum-swallowing", "吞咽主题", "109"), ("massage", "按摩", "101"),
    ("anal", "背面主题", "88"), ("bukkake", "泼洒艺术", "86"),
    ("facial", "面部艺术", "78"), ("creampie", "内部主题", "75"),
    ("female-teacher", "女教师", "69"), ("molestation", "骚扰主题", "67"),
    ("handjob", "手部表演", "65"), ("special-feature", "企划", "59"),
    ("nurse", "护士", "56"), ("deep-throat", "深层表达", "49"),
    ("rape", "冲突主题", "48"), ("swimsuit", "泳装", "46"),
    ("pickup", "邂逅", "39"),
]

_CARD_RE = re.compile(
    r'<a[^>]*class="video-card"[^>]*href="/video/([A-Za-z0-9_-]+)"[^>]*>(.*?)</a>',
    re.S,
)
_TAG_RE = re.compile(
    r'href="/videos/(?:sort/new/)?tag/([A-Za-z0-9_-]+)"[^>]*>\s*#\s*([^<]+?)\s*<span>([^<]+)</span>',
    re.S,
)


def _remarks(meta=""):
    meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    return "%s | %s" % (_BRAND, meta) if meta else _BRAND


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = "xhotvideo"
        self.siteUrl = "https://xhotvideo.com"
        self._ua = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
        self.options = {}
        self._openers = {}
        self._tags = None  # [(slug, name, count)]
        self._filter_on = True
        self._alive_cache = {}  # code -> (alive True/False/None, stream, ts)
        self._cache_lock = threading.Lock()
        self._filter_sem = threading.Semaphore(_FILTER_THREADS)
        self._ssl_ctx = None

    def getName(self):
        return "xhotvideo"

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host = str(options.get("host") or options.get("web_url") or "").strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
        self.options = options
        # ext {"filter":0} 关闭死链过滤，默认开
        self._filter_on = True
        if isinstance(options, dict) and "filter" in options:
            self._filter_on = options.get("filter") not in (
                0, "0", False, "false", "False", "off", "OFF")
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return bool(re.search(r"\.(m3u8|mp4|flv|mkv|ts|mpd)$", path))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self._openers = {}
        try:
            with self._cache_lock:
                self._alive_cache.clear()
        except Exception:
            pass
        return None

    def _to_int(self, v, default=1):
        try:
            return int(v)
        except Exception:
            return default

    # ---------- 网络层：纯标准库 urllib，催壳可跑 ----------
    def _get_opener(self, verify=True):
        if verify not in self._openers:
            ctx = ssl.create_default_context()
            if not verify:
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            jar = http.cookiejar.CookieJar()
            self._openers[verify] = urllib.request.build_opener(
                urllib.request.ProxyHandler(),
                urllib.request.HTTPCookieProcessor(jar),
                urllib.request.HTTPSHandler(context=ctx),
            )
        return self._openers[verify]

    def _okhttp_raw(self, target_url, headers):
        try:
            from java import jclass

            client_cls = jclass("okhttp3.OkHttpClient")
            request_cls = jclass("okhttp3.Request")
            builder = request_cls.Builder().url(target_url)
            for k, v in headers.items():
                builder = builder.header(k, v)
            client = client_cls()
            resp = client.newCall(builder.build()).execute()
            code = int(resp.code())
            body = resp.body()
            raw = bytes(body.bytes()) if body is not None else b""
            return code, raw, {}, ""
        except Exception:
            return None

    def _http_raw(self, target_url, headers):
        ok = self._okhttp_raw(target_url, headers)
        if ok is not None and ok[0] != -1 and ok[1]:
            return ok
        # 默认证书上下文优先，响应截断自动重试，SSL 出错才降级 unverified
        # 实验室实测本站对 Python TLS 指纹间歇断连(IncompleteRead 0字节)，
        # curl/OkHttp 正常；断连失败很快，多重试几次即可拿到完整页。
        last_err = ""
        for verify, tries in ((True, 16), (False, 1)):
            conn_errs = 0
            for attempt in range(tries):
                try:
                    req = urllib.request.Request(target_url, headers=headers, method="GET")
                    with self._get_opener(verify).open(req, timeout=TIMEOUT) as resp:
                        raw = resp.read()
                        code = resp.getcode()
                        hdrs = dict(resp.headers)
                    clen = hdrs.get("Content-Length") or hdrs.get("content-length")
                    if clen and str(clen).isdigit() and len(raw) < int(clen):
                        last_err = "truncated %d/%s" % (len(raw), clen)
                        continue
                    return code, raw, hdrs, ""
                except urllib.error.HTTPError as e:
                    try:
                        return e.code, e.read(), dict(e.headers), "HTTP %s" % e.code
                    except Exception:
                        return e.code, b"", {}, "HTTP %s" % e.code
                except ssl.SSLError as e:
                    last_err = str(e)
                    break
                except Exception as e:
                    last_err = str(e)
                    conn_errs += 1
                    if "IncompleteRead" in type(e).__name__ or "incomplete" in last_err.lower() \
                            or "RemoteDisconnected" in type(e).__name__ \
                            or "closed connection" in last_err.lower() \
                            or "Connection reset" in last_err:
                        self._openers.pop(verify, None)
                        if verify and attempt < tries - 1:
                            time.sleep(0.3)
                            continue
                    elif verify and conn_errs < 3:
                        time.sleep(0.3)
                        continue
                    break
            if not verify:
                break
            if "ssl" not in last_err.lower() and "certificate" not in last_err.lower():
                break
        return -1, b"", {}, last_err

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        code, raw, headers_out, err = self._http_raw(target_url, headers)
        if code == -1:
            return {"code": -1, "text": "", "bytes": b"", "err": err}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get("Content-Encoding", "") or headers_out.get("content-encoding", "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("latin1", errors="ignore")
        return {"code": code, "text": text, "bytes": raw, "err": err}

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        text = html_mod.unescape(str(text))
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("$", " ").replace("#", " ")
        text = re.sub(r"[\r\n\t]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _abs_url(self, url):
        if not url:
            return ""
        url = html_mod.unescape(str(url)).strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.siteUrl + "/", url)

    @staticmethod
    def _mime_of(data):
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:4] == b"GIF8":
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        params = {"type": "img", "url": url}
        try:
            pu = getattr(self, "proxyUrl", None)
            if callable(pu):
                got = pu(params)
                if isinstance(got, str) and got.startswith("http"):
                    return got
        except Exception:
            pass
        for fname in ("getProxyUrl", "getProxy"):
            try:
                fn = getattr(self, fname, None)
                if not callable(fn):
                    continue
                base = None
                for args in ((True,), ()):
                    try:
                        base = fn(*args)
                        break
                    except Exception:
                        continue
                if isinstance(base, str) and base.startswith("http"):
                    sep = "&" if "?" in base else "?"
                    return base + sep + urllib.parse.urlencode(params)
            except Exception:
                continue
        return "%s@Referer=%s@User-Agent=%s" % (
            url,
            self.siteUrl + "/",
            urllib.parse.quote(self._ua, safe=""),
        )

    # ---------- 解析 ----------
    def _get_tags(self):
        if self._tags is not None:
            return self._tags
        tags = []
        res = self._fetch(self.siteUrl + "/tags")
        if res.get("code") == 200 and res.get("text"):
            seen = set()
            for slug, name, count in _TAG_RE.findall(res["text"]):
                slug = slug.strip()
                name = self._clean(name)
                count = self._clean(count)
                if not slug or slug in seen or slug in _BLOCK_SLUGS or name in _BLOCK_NAMES:
                    continue
                seen.add(slug)
                tags.append((slug, name, count))
        if len(tags) < 5:
            tags = list(_FALLBACK_TAGS)
        self._tags = tags
        return tags

    def _tag_name(self, slug):
        for s, name, _c in self._get_tags():
            if s == slug:
                return name
        for s, name, _c in _FALLBACK_TAGS:
            if s == slug:
                return name
        return slug

    def _parse_cards(self, text):
        cards = []
        seen = set()
        for code, seg in _CARD_RE.findall(text or ""):
            if code in seen:
                continue
            seen.add(code)
            pic_m = re.search(r'<img[^>]*src="([^"]+)"', seg)
            dur_m = re.search(r'class="duration">([^<]+)<', seg)
            play_m = re.search(r'([\d,]+(?:\.\d+)?[KkMm]?)\s*播放', seg)
            cards.append({
                "code": code,
                "pic": self._abs_url(pic_m.group(1)) if pic_m else "",
                "dur": self._clean(dur_m.group(1)) if dur_m else "",
                "plays": self._clean(play_m.group(1)) if play_m else "",
            })
        return cards

    @staticmethod
    def _pagecount(text, pg):
        m = re.search(r'<nav class="pagination">(.*?)</nav>', text or "", re.S)
        if not m:
            return pg
        nums = [int(x) for x in re.findall(r'/page/(\d+)', m.group(1))]
        return max(nums) if nums else pg

    def _list_page(self, path, pg):
        url = self.siteUrl + path + ("/page/%d" % pg if pg > 1 else "")
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return [], pg
        return self._parse_cards(res["text"]), self._pagecount(res["text"], pg)

    @staticmethod
    def _encode_id(card, tag_label="", feed=False):
        payload = {
            "c": card["code"],
            "p": card.get("pic", ""),
            "d": card.get("dur", ""),
            "v": card.get("plays", ""),
            "t": tag_label or "",
        }
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        code = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        return ("feed@@" if feed else "item@@") + code

    @staticmethod
    def _decode_id(vid_raw):
        kind, _, code = str(vid_raw).partition("@@")
        if kind not in ("item", "feed") or not code:
            return None
        try:
            pad = "=" * (-len(code) % 4)
            return json.loads(base64.urlsafe_b64decode(code + pad).decode("utf-8"))
        except Exception:
            return None

    def _card_name(self, card, tag_label=""):
        dur = card.get("dur") or "时长未知"
        plays = card.get("plays") or ""
        if tag_label:
            return "%s · %s" % (tag_label, dur)
        if plays:
            return "%s · %s播放" % (dur, plays)
        return dur

    def _items(self, cards, tag_label="", feed=False):
        items = []
        for c in cards:
            if tag_label:
                meta = ("%s播放" % c["plays"]) if c.get("plays") else ""
            elif feed:
                meta = "连刷起播"
            else:
                meta = ""
            items.append({
                "vod_id": self._encode_id(c, tag_label=tag_label, feed=feed),
                "vod_name": self._card_name(c, tag_label),
                "vod_pic": self._proxy_pic(c.get("pic", "")),
                "vod_remarks": _remarks(meta),
            })
        return items

    def _page(self, items, pg, pagecount=None):
        pg = max(1, self._to_int(pg, 1))
        if pagecount is None:
            pagecount = pg
        return {
            "list": items,
            "page": pg,
            "pagecount": max(pagecount, pg),
            "limit": _PAGE_SIZE,
            "total": len(items),
        }

    # ---------- 死链过滤：并发预检，明确 403/404 才删，其余保留 ----------
    def _ensure_state(self):
        if not hasattr(self, "_alive_cache"):
            self._alive_cache = {}
            self._cache_lock = threading.Lock()
            self._filter_sem = threading.Semaphore(_FILTER_THREADS)
            self._ssl_ctx = None
            self._filter_on = True

    def _cache_get(self, code):
        self._ensure_state()
        with self._cache_lock:
            hit = self._alive_cache.get(code)
        if not hit:
            return None
        alive, stream, ts = hit
        ttl = _UNKNOWN_TTL if alive is None else _CACHE_TTL
        if time.time() - ts > ttl:
            return None
        return hit

    def _cache_put(self, code, alive, stream):
        self._ensure_state()
        with self._cache_lock:
            old = self._alive_cache.get(code)
            if old and old[0] is not None and alive is None:
                # 已有明确结论时不被未知结果覆盖，只补 stream
                if stream and not old[1]:
                    self._alive_cache[code] = (old[0], stream, old[2])
                return
            self._alive_cache[code] = (alive, stream or (old[1] if old else ""),
                                       time.time())
            while len(self._alive_cache) > _CACHE_MAX:
                self._alive_cache.pop(next(iter(self._alive_cache)), None)

    def _light_get(self, url, headers, timeout, read_limit=262144):
        """预检专用轻量请求：壳内 OkHttp 优先，失败回退 urllib。

        本站对 Python TLS 指纹断连（实验室 urllib 取详情近乎全灭、
        curl/OkHttp 正常），预检若只走 urllib，手机上大概率同样
        取不到详情、过滤失效。OkHttp 在子线程调用若壳不支持会抛
        异常，_okhttp_raw 已捕获并返回 None，再回退 urllib，
        最坏等于纯 urllib 版，不会更差。"""
        ok = self._okhttp_raw(url, headers)
        if ok is not None and ok[0] != -1 and (ok[0] != 200 or ok[1]):
            return ok[0], ok[1][:read_limit]
        if self._ssl_ctx is None:
            self._ssl_ctx = ssl.create_default_context()
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=timeout,
                                        context=self._ssl_ctx) as resp:
                return resp.getcode(), resp.read(read_limit)
        except urllib.error.HTTPError as e:
            return e.code, b""

    def _range_alive(self, stream, deadline):
        """对 twimg 源发 Range 请求判活：200/206 活，403/404 死，其余未知。
        只带 UA，绝不带 Referer（带本站 Referer 必 403，v1.0.1 已修）。"""
        for _attempt in range(2):
            remain = deadline - time.time()
            if remain <= 0.5:
                return None
            try:
                status, _raw = self._light_get(stream, {
                    "User-Agent": self._ua,
                    "Range": "bytes=0-511",
                }, timeout=min(4.0, remain), read_limit=1024)
            except Exception:
                continue
            if status in (200, 206):
                return True
            if status in (403, 404):
                return False
            return None
        return None

    def _precheck_one(self, code, deadline, state):
        """返回 True 活 / False 死 / None 未知（保留）。"""
        hit = self._cache_get(code)
        if hit and hit[0] is not None:
            return hit[0]
        stream = hit[1] if hit else ""
        if not stream:
            # 取详情拿 stream。本站对 Python TLS 间歇断连，失败很快，
            # 多试几次；但若整批都取不到（手机上 urllib 不通等），
            # 熔断放弃过滤、全部保留，不拖慢整页。熔断按“整条耗尽”
            # 和时间算，不能按单次失败计数——并发下失败计数涨得比
            # 成功快，会误杀整批（2026-12-16 实验室实测）。
            for _attempt in range(14):
                remain = deadline - time.time()
                if remain <= 0.5:
                    return None
                with state["lock"]:
                    if state["ok"] == 0 and (
                            state["fail_codes"] >= 12
                            or (state["fail"] >= 18
                                and time.time() - state["start"] > 4)):
                        return None
                try:
                    status, raw = self._light_get(
                        self.siteUrl + "/video/" + code, {
                            "User-Agent": self._ua,
                            "Referer": self.siteUrl + "/",
                            "Accept": "text/html,*/*;q=0.8",
                            "Accept-Language": "zh-CN,zh;q=0.9",
                        }, timeout=min(3.0, remain))
                except Exception:
                    with state["lock"]:
                        state["fail"] += 1
                    time.sleep(0.2)
                    continue
                if status != 200:
                    with state["lock"]:
                        state["fail"] += 1
                    time.sleep(0.2)
                    continue
                text = raw.decode("utf-8", errors="ignore")
                m = re.search(r'<source[^>]*src="(https://video\.twimg\.com/[^"]+)"', text)
                if not m:
                    return None
                stream = html_mod.unescape(m.group(1))
                with state["lock"]:
                    state["ok"] += 1
                break
            if not stream:
                with state["lock"]:
                    state["fail_codes"] += 1
                return None
        alive = self._range_alive(stream, deadline)
        self._cache_put(code, alive, stream)
        return alive

    def _filter_cards(self, cards):
        """过滤死链卡片：只删预检明确 403/404 的；超时/网络错误/取不到
        详情一律保留（fail-open），宁可漏删不可整页空白。"""
        self._ensure_state()
        if not self._filter_on or not cards:
            return cards
        results = {}
        pending = []
        for c in cards:
            code = c["code"]
            if code in results or code in pending:
                continue
            hit = self._cache_get(code)
            if hit and hit[0] is not None:
                results[code] = hit[0]
            else:
                pending.append(code)
        if pending:
            start = time.time()
            deadline = start + _FILTER_BUDGET
            # 返回只等预算内；后台线程继续检完补缓存（60秒上限），
            # 下次进同一页直接用缓存、死链删干净。全局信号量限并发，
            # 翻多页也不会把站打爆。
            work_deadline = start + 60
            state = {"ok": 0, "fail": 0, "fail_codes": 0,
                     "start": start, "lock": threading.Lock()}
            sem = self._filter_sem

            def worker(code):
                with sem:
                    try:
                        results[code] = self._precheck_one(code, work_deadline, state)
                    except Exception:
                        results[code] = None

            threads = []
            for code in pending:
                t = threading.Thread(target=worker, args=(code,))
                t.daemon = True
                t.start()
                threads.append(t)
            for t in threads:
                remain = deadline - time.time()
                if remain <= 0:
                    break
                t.join(remain)
        return [c for c in cards if results.get(c["code"]) is not False]

    # ---------- 壳接口 ----------
    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name, _p in _FIXED]
        for slug, name, count in self._get_tags():
            label = "%s (%s)" % (name, count) if count else name
            classes.append({"type_id": "tag:" + slug, "type_name": label})
        result = {"class": classes}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        cards, _pc = self._list_page("/videos/period/day", 1)
        return {"list": self._items(self._filter_cards(cards[:12]))}

    def categoryContent(self, tid, pg, filter, extend):
        pg = max(1, self._to_int(pg, 1))
        tid = str(tid or "new").strip()
        if tid == "feed_stream":
            if pg > 1:
                return self._page([], pg, pagecount=pg)
            cards, _pc = self._list_page("/videos/sort/new", 1)
            return self._page(self._items(self._filter_cards(cards), feed=True),
                              pg, pagecount=1)
        if tid.startswith("tag:"):
            slug = tid[4:].strip()
            if not slug or slug in _BLOCK_SLUGS or not re.match(r"^[A-Za-z0-9_-]+$", slug):
                return self._page([], pg, pagecount=pg)
            label = self._tag_name(slug)
            cards, pc = self._list_page("/videos/sort/new/tag/" + slug, pg)
            return self._page(self._items(self._filter_cards(cards), tag_label=label),
                              pg, pagecount=pc)
        path = _FIXED_PATH.get(tid)
        if not path:
            return self._page([], pg, pagecount=pg)
        cards, pc = self._list_page(path, pg)
        # 过滤后条数变少是预期，pagecount 保持官网原值，不抓下一页补
        return self._page(self._items(self._filter_cards(cards)), pg, pagecount=pc)

    def _fetch_detail(self, code):
        res = self._fetch(self.siteUrl + "/video/" + code)
        if res.get("code") != 200 or not res.get("text"):
            return None
        text = res["text"]
        src_m = re.search(r'<video[^>]*class="player"[^>]*>.*?<source[^>]*src="([^"]+)"', text, re.S)
        if not src_m:
            src_m = re.search(r'<source[^>]*src="(https://video\.twimg\.com/[^"]+)"', text)
        poster_m = re.search(r'<video[^>]*poster="([^"]+)"', text)
        dur_m = re.search(r'时长\s*([\d:]+)', text)
        play_m = re.search(r'播放\s*([\d,]+(?:\.\d+)?[KkMm]?)', text)
        related = [c for c in self._parse_cards(text) if c["code"] != code]
        stream = html_mod.unescape(src_m.group(1)) if src_m else ""
        if stream:
            self._cache_put(code, None, stream)
        return {
            "code": code,
            "stream": stream,
            "pic": self._abs_url(poster_m.group(1)) if poster_m else "",
            "dur": dur_m.group(1) if dur_m else "",
            "plays": play_m.group(1) if play_m else "",
            "related": related,
        }

    @staticmethod
    def _ep_payload(code):
        return "code@@" + code

    def _detail(self, video_id):
        vid_raw = str(video_id or "").strip()
        info = self._decode_id(vid_raw)
        if not info or not info.get("c"):
            # 容忍直接传 code
            if re.match(r"^[A-Za-z0-9_-]{6,}$", vid_raw):
                info = {"c": vid_raw, "p": "", "d": "", "v": "", "t": ""}
            else:
                return {"list": [], "msg": "影片 ID 无效"}
        code = info["c"]
        if vid_raw.startswith("feed@@"):
            return self._feed_detail(info)
        detail = self._fetch_detail(code)
        if not detail or not detail["stream"]:
            return {"list": [], "msg": "详情解析失败，请重试"}
        tag_label = info.get("t") or ""
        card = {"code": code, "pic": detail["pic"] or info.get("p", ""),
                "dur": detail["dur"] or info.get("d", ""),
                "plays": detail["plays"] or info.get("v", "")}
        title = self._card_name(card, tag_label)
        # 正片+相关推荐一起预检：相关推荐死链剔除；正片不删，
        # 但明确已死时如实标注（stream 已入缓存，预检只发 Range）
        kept = self._filter_cards([{"code": code}] + detail["related"])
        kept_codes = [c["code"] for c in kept]
        main_dead = code not in kept_codes
        related = [c for c in kept if c["code"] != code]
        episodes = ["正片$%s" % self._ep_payload(code)]
        rec_names = []
        for idx, rc in enumerate(related, 1):
            rec_names.append(self._card_name(rc))
            episodes.append("相关%02d·%s$%s" % (idx, rc.get("dur") or "时长未知",
                                                self._ep_payload(rc["code"])))
        lines = [
            "官网无标题、无作者、无简介，只有编号 code；标题为时长/播放量短名。",
            "编号：" + code,
        ]
        if main_dead:
            lines.append("⚠️ 源已失效：原推文已被删，官网也播不了；相关推荐已过滤死链。")
        if tag_label:
            lines.append("标签：" + tag_label)
        if card["dur"]:
            lines.append("时长：" + card["dur"])
        if card["plays"]:
            lines.append("播放：" + card["plays"])
        lines.append("片源：xhotvideo")
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        vod = {
            "vod_id": vid_raw,
            "vod_name": title,
            "vod_pic": self._proxy_pic(card["pic"]),
            "vod_bg": card["pic"],
            "type_name": tag_label or "xhotvideo",
            "vod_remarks": _remarks("源已失效" if main_dead
                                    else "相关%d部" % len(related)),
            "vod_actor": _BRAND,
            "vod_director": _BRAND,
            "vod_content": "\n".join(lines),
            "vod_play_from": _LINE_FEED,
            "vod_play_url": "#".join(episodes) + "$$$" + "#".join(episodes),
        }
        return {"list": [vod]}

    def _feed_detail(self, info):
        code = info["c"]
        cards, _pc = self._list_page("/videos/sort/new", 1)
        clicked = {"code": code, "pic": info.get("p", ""),
                   "dur": info.get("d", ""), "plays": info.get("v", "")}
        all_cards = [clicked] + [c for c in cards if c["code"] != code]
        kept = self._filter_cards(all_cards) or [clicked]
        episodes = []
        idx = 0
        for c in kept:
            if c["code"] == code:
                episodes.append("🔥 沉浸首发·%s$%s" % (c.get("dur") or "时长未知",
                                                        self._ep_payload(code)))
            else:
                idx += 1
                episodes.append("连刷 %02d·%s$%s" % (idx, c.get("dur") or "时长未知",
                                                     self._ep_payload(c["code"])))
        pic = info.get("p") or ""
        vod = {
            "vod_id": self._encode_id(
                {"code": code, "pic": pic, "dur": info.get("d", ""),
                 "plays": info.get("v", "")}, feed=True),
            "vod_name": "🔥 沉浸连刷·最新收录",
            "vod_pic": self._proxy_pic(pic),
            "vod_bg": pic,
            "type_name": "连刷精选",
            "vod_remarks": _remarks("连刷%d集" % len(episodes)),
            "vod_actor": _BRAND,
            "vod_director": _BRAND,
            "vod_content": "最新收录第一页拼集连刷，死链已过滤，官网无标题，集名为序号+时长。\n片源：xhotvideo",
            "vod_play_from": _LINE_FEED,
            "vod_play_url": "#".join(episodes) + "$$$" + "#".join(episodes),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        if isinstance(ids, str):
            ids = [ids]
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        return {
            **responses[0],
            "list": [item for response in responses for item in response["list"]],
        }

    def playerContent(self, flag, id, vipFlags):
        raw_id = str(id or "").strip().replace("%24", "$").replace("%23", "#")
        code = ""
        if raw_id.startswith("code@@"):
            code = raw_id[len("code@@"):].strip()
        elif re.match(r"^[A-Za-z0-9_-]{6,}$", raw_id):
            code = raw_id
        if not code or not re.match(r"^[A-Za-z0-9_-]+$", code):
            return {"parse": 1, "url": self.siteUrl + "/",
                    "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}}
        # 优先用预检缓存的 stream，省一次详情请求；明确已死的重新取详情
        hit = self._cache_get(code)
        stream = hit[1] if (hit and hit[1] and hit[0] is not False) else ""
        if not stream:
            detail = self._fetch_detail(code)
            if not detail or not detail["stream"]:
                return {"parse": 1, "url": self.siteUrl + "/video/" + code,
                        "header": {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}}
            stream = detail["stream"]
        # video.twimg.com 带本站 Referer 会 403（2026-12-16 手机实测+实验室复现），只给 UA
        return {"parse": 0, "url": stream,
                "header": {"User-Agent": self._ua}}

    def searchContent(self, key, quick, pg="1"):
        # 官网无搜索框：按标签名映射，搜不到再按 code 精确匹配
        pg = max(1, self._to_int(pg, 1))
        keyword = self._clean(key).lstrip("#").strip()
        if not keyword:
            return self._page([], pg, pagecount=pg)
        if keyword in _BLOCK_NAMES or keyword.lower() in _BLOCK_SLUGS:
            return self._page([], pg, pagecount=pg)
        kw = keyword.lower()
        matched = None
        for slug, name, _c in self._get_tags():
            if kw == name.lower() or kw == slug.lower():
                matched = (slug, name)
                break
        if matched is None:
            for slug, name, _c in self._get_tags():
                if kw in name.lower() or kw in slug.lower():
                    matched = (slug, name)
                    break
        if matched:
            slug, label = matched
            cards, pc = self._list_page("/videos/sort/new/tag/" + slug, pg)
            return self._page(self._items(self._filter_cards(cards), tag_label=label),
                              pg, pagecount=pc)
        if pg == 1 and re.match(r"^[A-Za-z0-9_-]{10,}$", keyword):
            detail = self._fetch_detail(keyword)
            if detail and detail["stream"]:
                card = {"code": keyword, "pic": detail["pic"],
                        "dur": detail["dur"], "plays": detail["plays"]}
                return self._page(self._items(self._filter_cards([card])),
                                  pg, pagecount=1)
        return self._page([], pg, pagecount=pg)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        code, raw, _hdrs, _err = self._http_raw(url, {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": "*/*",
        })
        if code == -1 or not 200 <= code < 300:
            return [502, "text/plain", b"proxy fetch failed"]
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = self._mime_of(raw)
        if mime:
            return [200, mime, raw]
        return [404, "text/plain", b"bad image magic"]

    def localProxy(self, params):
        return self.proxy(params)
