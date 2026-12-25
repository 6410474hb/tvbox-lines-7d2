# -*- coding: utf-8 -*-
"""AI影视聚合源 (懂片/看剧/白嫖/搜剧/探剧 五站同构) OK影视 py 爬虫源。

五站同一套接口协议, 仅签名材料与构建版本不同, 本源已内置全部站点画像:
    懂片AI  https://dongpian.ai    (默认)
    看剧AI  https://kanju.ai
    白嫖AI  https://bpzhe.com
    搜剧AI  https://souju.ai
    探剧AI  https://tanju.ai
切换方式 (init 的 extend 参数任选其一):
    https://kanju.ai                直接给域名
    kanju / 看剧 / 看剧ai             给站点别名
    {"host": "https://bpzhe.com"}    给 json
    留空                             用默认站 dongpian.ai
换域名时自动匹配对应的 HMAC 密钥与 build 版本, 无需改代码。


接口依据 2026-12-18 用户国内网络 HAR 实抓:
  GET  /v1/feed/home?scope=public&mode=preview&sections=3&cards=10
  GET  /v1/browse/catalog?kind=&sort=&playable=true&genre=&area=&year=&page=&offset=&limit=
       搜索: ?q=&intent=catalog_search&search_fields=all&query_mode=fast_v3&page=&limit=
  GET  /v1/catalog/{variant_id}/detail
  GET  /v1/catalog/{variant_id}/episodes?offset=&limit=48
  GET  /v1/playback/resolve/{episode_token}?view=compact   -> line_options[]
  POST /v1/playback/resolve-line?view=compact {"ticket": ...} -> line.url (m3u8/mp4)
游客免登录 (HAR 里 users/me authenticated=false, role=guest, 线路 minimum_user_level=0)。
每个 /v1 请求带 x-ai-movie-* 头, 签名 = HMAC-SHA256(前端公开签名材料,
  "METHOD\\npath?query\\ntimestamp_ms\\nnonce_hex")。已用 HAR 29 条样本逐条验算一致。
注意: 本机 (美国出口) 访问该站被 CloudFront 按国家封锁 403, 本源逻辑用 HAR
响应样本离线验证, 真机 (国内网络) 待确认。
"""
import concurrent.futures
import hashlib
import hmac
import http.client
import http.cookiejar
import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

UA = ("Mozilla/5.0 (Linux; Android 13; Mobile) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Mobile Safari/537.36")

# ---- 站点注册表: 同构姊妹站, 域名不同则前端签名材料与构建版本不同 ----
# key 取自各站 movie-card-runtime-*.js, 属前端公开材料, 非用户凭证。
_SITES = {
    "dongpian": {
        "name": "懂片AI",
        "host": "https://dongpian.ai",
        "key": "8b9a908a05eac640e1ee06f52acaa741bfe4ba9e004eeffdbeb635e532e06666",
        "build": "dongpiandi-v2026.12.18.2-line-preference-fix-d3cc587226e5-web",
    },
    "kanju": {
        "name": "看剧AI",
        "host": "https://kanju.ai",
        "key": "557d0e4ae929f438da6bd84412374e6086b8af09b3fed54bf22601d5bf8c54a0",
        "build": "dianyingtiantang-v2026.12.18.3-static-origins-4beeb0cb518e-web",
    },
    "bpzhe": {
        "name": "白嫖AI",
        "host": "https://bpzhe.com",
        "key": "f39d73aa7a6426203cdee1ef17b31d3b7ea8c23f4c59c62a3a8aa0f39ee5e79d",
        "build": "aimovie-v2026.12.18.3-static-origins-4beeb0cb518e-web",
    },
    "souju": {
        "name": "搜剧AI",
        "host": "https://souju.ai",
        "key": "f39d73aa7a6426203cdee1ef17b31d3b7ea8c23f4c59c62a3a8aa0f39ee5e79d",
        "build": "aimovie-v2026.12.18.3-static-origins-4beeb0cb518e-web",
    },
    "tanju": {
        "name": "探剧AI",
        "host": "https://tanju.ai",
        "key": "f28df0f0f51c62162ab647402715874e2bb51728f0979d92bb810c5206a54672",
        "build": "tanju-v2026.12.18.2-line-preference-fix-d1f4614cb44d-web",
    },
}
DEFAULT_SITE = "dongpian"
DEFAULT_HOST = _SITES[DEFAULT_SITE]["host"]

# 域名 -> (key, build), 供 _apply_host_profile 按 netloc 取画像
_HOST_PROFILES = {}
_SITE_NAMES = {}
for _k, _v in _SITES.items():
    _netloc = _v["host"].split("//", 1)[1].strip("/").lower()
    _HOST_PROFILES[_netloc] = (_v["key"], _v["build"])
    _SITE_NAMES[_netloc] = _v["name"]

# 别名 -> 站点键, 便于 init("看剧") 这样切站
_SITE_ALIASES = {
    "dongpian": "dongpian", "dongpianai": "dongpian",
    "懂片": "dongpian", "懂片ai": "dongpian",
    "kanju": "kanju", "kanjuai": "kanju",
    "看剧": "kanju", "看剧ai": "kanju",
    "bpzhe": "bpzhe", "bpzheai": "bpzhe",
    "白嫖": "bpzhe", "白嫖ai": "bpzhe",
    "souju": "souju", "soujuai": "souju",
    "搜剧": "souju", "搜剧ai": "souju",
    "tanju": "tanju", "tanjuai": "tanju",
    "探剧": "tanju", "探剧ai": "tanju",
}
_HMAC_KEYS = list(dict.fromkeys(v["key"] for v in _SITES.values()))
_HMAC_MATERIAL = _SITES[DEFAULT_SITE]["key"]
_DEFAULT_BUILD = _SITES[DEFAULT_SITE]["build"]
_CLIENT_HEADERS = {
    "x-ai-movie-client-name": "movie-search-frontend",
    "x-ai-movie-client-version": "1.0.0",
    "x-ai-movie-build-version": _DEFAULT_BUILD,
    "x-ai-movie-protocol-version": "2026-07-05.library-v2.playback-v1",
}
CHANNELS = [
    ("series", "电视剧"),
    ("movie", "电影"),
    ("anime", "动漫"),
    ("variety", "综艺"),
    ("short_drama", "短剧"),
]
GENRES = {
    "series": ["剧情", "爱情", "悬疑", "犯罪", "古装", "家庭"],
    "movie": ["剧情", "喜剧", "动作", "爱情", "科幻", "悬疑", "恐怖", "纪录片"],
    "anime": ["动画", "冒险", "奇幻", "动作", "科幻", "喜剧"],
    "variety": ["真人秀", "脱口秀", "音乐", "歌舞", "访谈"],
    "short_drama": ["短剧", "古装仙侠", "宫斗宅斗", "奇幻脑洞", "都市脑洞", "女频恋爱", "逆袭"],
}
AREAS = ["中国大陆", "中国香港", "中国台湾", "日本", "韩国", "美国", "英国", "泰国"]
DETAIL_BUDGET = 10.0
PLAYER_BUDGET = 12.0


def _norm_host(h):
    """把各种写法的地址规范成 https://host，避免 https://https://xxx 之类导致全部请求失败。"""
    raw = str(h or "").strip().rstrip("/")
    for scheme in ("https://", "http://"):
        while raw.lower().startswith(scheme):
            raw = raw[len(scheme):]
    host_part = raw.split("/")[0].strip()
    if not host_part:
        return DEFAULT_HOST
    return "https://" + host_part


def _resolve_host(value):
    """把站点别名(懂片/kanju/bpzhe...)或域名解析成可用地址。"""
    raw = str(value or "").strip()
    if not raw:
        return ""
    key = _SITE_ALIASES.get(raw.lower())
    if key:
        return _SITES[key]["host"]
    return raw


def _clean_name(s):
    return str(s or "").replace("$", " ").replace("#", " ").replace("|", " ").strip()


# 线路/ticket 缓存有效期(s): 单次 resolve 实测 0.5s+, 缓存后重复进详情或切集不再重复拉
LINE_TTL = 300.0
# 解析出的直链有效期(s): 直链带签名, 用短 TTL 防止播到过期地址
PLAY_TTL = 90.0
# 系统代理环境变量存在时不启用连接复用(需要 urllib 的代理链路)
_PROXY_ENV = any(os.environ.get(k) for k in (
    "https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY",
    "all_proxy", "ALL_PROXY"))


class _KeepAlive(object):
    # 按线程复用 HTTP 连接。原来每个请求都要重做一次 TLS 握手(0.15~0.25s),
    # 详情 3 个请求、播放 2 个请求串行下来就是一段白等时间。

    def __init__(self):
        self._local = threading.local()

    def _drop(self):
        conn = getattr(self._local, "conn", None)
        self._local.conn = None
        self._local.key = None
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

    def close(self):
        self._drop()

    def request(self, url, method, headers, body, timeout):
        parts = urllib.parse.urlsplit(url)
        scheme = (parts.scheme or "https").lower()
        host = parts.hostname or ""
        port = parts.port or (443 if scheme == "https" else 80)
        key = (scheme, host, port)
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        if not host:
            raise ValueError("bad url: %s" % url)
        last = None
        for attempt in (0, 1):
            conn = getattr(self._local, "conn", None)
            reused = conn is not None and getattr(self._local, "key", None) == key
            if not reused:
                self._drop()
                factory = (http.client.HTTPSConnection if scheme == "https"
                           else http.client.HTTPConnection)
                conn = factory(host, port, timeout=timeout)
                self._local.conn = conn
                self._local.key = key
            else:
                conn.timeout = timeout
                sock = getattr(conn, "sock", None)
                if sock is not None:
                    try:
                        sock.settimeout(timeout)
                    except Exception:
                        pass
            try:
                conn.request(method, path, body=body, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
                status = resp.status
                resp_headers = resp.getheaders()
                if getattr(resp, "will_close", False):
                    self._drop()
                return status, resp_headers, data
            except Exception as err:
                last = err
                self._drop()
                if not reused:
                    break
        raise last if last is not None else IOError("keepalive failed")


class Spider(BaseSpider):
    def __init__(self):
        self.host = DEFAULT_HOST
        self._cj = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cj))
        self._session_ready = False
        self._session_tried = False
        self._lines_cache = {}
        self._line_cache = {}      # episode_token -> (ts, line_options)
        self._play_cache = {}      # token|play_from -> (ts, 直链)
        self._cache_lock = threading.Lock()
        self._conn = _KeepAlive()
        self._keepalive = not _PROXY_ENV
        self._http_fail = 0
        self._probing = False
        self._cookies = {}
        self._raw = b""
        self._key = _HMAC_MATERIAL
        self._build = _DEFAULT_BUILD
        self._status = 0

    def getName(self):
        netloc = urllib.parse.urlparse(self.host).netloc.lower().split(":")[0]
        if netloc.startswith("www."):
            netloc = netloc[4:]
        for domain, site_name in _SITE_NAMES.items():
            if netloc == domain or netloc.endswith("." + domain):
                return site_name
        return "AI影视聚合"

    def siteList(self):
        """返回内置站点清单, 便于外部展示或切换。"""
        return [{"site": k, "name": v["name"], "host": v["host"]}
                for k, v in _SITES.items()]

    def init(self, extend=""):
        try:
            cfg = {}
            if isinstance(extend, dict):
                cfg = extend
            elif extend:
                s = str(extend).strip()
                if s.startswith("{"):
                    try:
                        d = json.loads(s)
                        cfg = d if isinstance(d, dict) else {}
                    except Exception:
                        cfg = {}
                elif s:
                    cfg = {"host": s}
            t = cfg.get("host") or cfg.get("api") or cfg.get("site")
            if t:
                new_host = _norm_host(_resolve_host(t))
                if new_host != self.host:
                    # 换站后 token/线路/直链都不通用, 必须清缓存
                    self._clear_caches()
                self.host = new_host
            self._apply_host_profile()
        except Exception:
            pass
        return

    def _apply_host_profile(self):
        netloc = urllib.parse.urlparse(self.host).netloc.lower().split(":")[0]
        candidates = [netloc]
        if netloc.startswith("www."):
            candidates.append(netloc[4:])
        profile = None
        for name in candidates:
            if name in _HOST_PROFILES:
                profile = _HOST_PROFILES[name]
                break
        if profile is None:
            for domain, prof in _HOST_PROFILES.items():
                if netloc == domain or netloc.endswith("." + domain):
                    profile = prof
                    break
        if profile:
            self._key = profile[0]
            self._build = profile[1]

    def isVideoFormat(self, url):
        return bool(url and (".m3u8" in url or ".mp4" in url or ".mkv" in url))

    def manualVideoCheck(self):
        return False

    # ---------- 网络 ----------
    def _signed_headers(self, method, path_qs):
        ts = str(int(time.time() * 1000))
        nonce = os.urandom(16).hex()
        msg = "%s\n%s\n%s\n%s" % (method, path_qs, ts, nonce)
        sig = hmac.new(self._key.encode(), msg.encode(),
                       hashlib.sha256).hexdigest()
        headers = dict(_CLIENT_HEADERS)
        headers["x-ai-movie-build-version"] = self._build
        headers.update({
            "User-Agent": UA,
            "Accept": "application/json",
            "x-ai-movie-site-host": urllib.parse.urlparse(self.host).netloc,
            "x-ai-movie-timestamp": ts,
            "x-ai-movie-nonce": nonce,
            "x-ai-movie-signature": sig,
        })
        return headers

    def _switch_key(self):
        """签名被拒时换一份同构站的签名材料重试一次。"""
        for key in _HMAC_KEYS:
            if key != self._key:
                self._key = key
                return True
        return False

    def _request(self, method, path, params=None, payload=None, timeout=8,
                 allow_switch=True):
        """返回解析后的 JSON dict, 失败返回 None。

        服务端偶发 429/5xx 限流会短暂退避重试; 401 换一份同构站签名材料重试一次,
        仍失败则回滚原密钥, 避免把正确的画像换掉导致后续请求全空。
        """
        orig_key = self._key
        qs = urllib.parse.urlencode(params) if params else ""
        path_qs = path + ("?" + qs if qs else "")
        url = self.host + path_qs
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
        body = None
        switched = False
        session_retry = False
        transient_left = 2
        while True:
            headers = self._signed_headers(method, path_qs)
            if data is not None:
                headers["Content-Type"] = "application/json"
                headers["Origin"] = self.host
            if self._cookies:
                headers["Cookie"] = "; ".join(
                    "%s=%s" % (k, v) for k, v in self._cookies.items())
            status = self._open(url, method, headers, data, timeout)
            body = self._raw
            if 200 <= status < 300 and body:
                break
            if status in (429, 500, 502, 503, 504) and transient_left > 0:
                transient_left -= 1
                time.sleep(0.4)
                continue
            if (status == 401 and not session_retry and not self._probing
                    and not self._session_ready):
                # 首次业务请求 401: 可能是游客会话未建立, 补一次探测
                session_retry = True
                self._session_tried = False
                self._ensure_session(timeout=timeout)
                continue
            if (status == 401 and allow_switch and not switched
                    and self._switch_key()):
                switched = True
                continue
            if status == 0 and transient_left > 0:
                transient_left -= 1
                time.sleep(0.3)
                continue
            self._key = orig_key
            return None
        if body is None:
            return None
        try:
            return json.loads(body.decode("utf-8", "replace"))
        except Exception:
            return None

    def _open(self, url, method, headers, data, timeout):
        # 发一次请求, 返回状态码, 响应体放 self._raw; 连接优先复用
        self._raw = b""
        if self._keepalive:
            try:
                status, resp_headers, raw = self._conn.request(
                    url, method, headers, data, timeout)
                self._http_fail = 0
                self._raw = raw
                self._status = status
                self._collect_cookies(resp_headers)
                return status
            except Exception:
                self._http_fail += 1
                if self._http_fail >= 3:
                    # 连续失败: 关掉复用, 回到 urllib(代理/证书等环境适配)
                    self._keepalive = False
                    self._conn.close()
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                self._status = getattr(resp, "status", 200) or 200
                self._raw = resp.read()
                self._collect_cookies(list(resp.headers.items()))
                return self._status
        except urllib.error.HTTPError as e:
            self._status = e.code
            try:
                self._raw = e.read()
            except Exception:
                self._raw = b""
            return e.code
        except Exception:
            self._status = 0
            self._raw = b""
            return 0

    def _collect_cookies(self, resp_headers):
        for key, val in resp_headers or []:
            if str(key).lower() != "set-cookie":
                continue
            pair = str(val).split(";")[0].strip()
            if "=" in pair:
                name, value = pair.split("=", 1)
                if name.strip():
                    self._cookies[name.strip()] = value.strip()

    def _ensure_session(self, timeout=6):
        # 游客接口实测不依赖会话 cookie(users/me 恒 401), 改为默认不预探测,
        # 只在业务请求真的 401 时补一次, 省掉首屏/播放链路里的一次往返。
        if self._session_ready or self._session_tried:
            return
        self._session_tried = True
        self._probing = True
        try:
            if self._request("GET", "/v1/users/me", timeout=timeout,
                             allow_switch=False) is not None:
                self._session_ready = True
        finally:
            self._probing = False

    def _get(self, path, params=None, timeout=8):
        self._ensure_session()
        return self._request("GET", path, params=params, timeout=timeout)

    # ---------- 数据转换 ----------
    def _vod_item(self, card):
        if not isinstance(card, dict) or not card.get("id"):
            return None
        return {
            "vod_id": str(card["id"]),
            "vod_name": card.get("title") or "",
            "vod_pic": card.get("poster_url") or "",
            "vod_remarks": card.get("remarks") or "",
            "vod_year": str(card.get("year") or ""),
            "vod_area": card.get("area") or "",
            "type_name": "/".join((card.get("genres") or [])[:3]),
        }

    def _browse(self, params, page, limit=20):
        p = dict(params)
        p["page"] = str(page)
        p["limit"] = str(limit)
        if "offset" not in p:
            p["offset"] = str((page - 1) * limit)
        data = self._get("/v1/browse/catalog", p)
        if not isinstance(data, dict):
            return [], page, 0
        videos = []
        for card in data.get("cards") or []:
            item = self._vod_item(card)
            if item:
                videos.append(item)
        pagination = data.get("pagination") or {}
        total = pagination.get("total") or len(videos)
        if pagination.get("has_more"):
            pagecount = page + 1
            try:
                pagecount = max(pagecount,
                                int((int(total) + limit - 1) / limit))
            except Exception:
                pass
        else:
            pagecount = page
        return videos, pagecount, total

    # ---------- OK影视接口 ----------
    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in CHANNELS]
        years = [str(y) for y in range(2026, 2011, -1)]
        filters = {}
        for tid, _name in CHANNELS:
            if tid == "trending":
                continue
            rows = [
                {"key": "sort", "name": "排序", "value": [
                    {"n": "最热", "v": "heat_desc"},
                    {"n": "最近更新", "v": "updated_desc"}]},
                {"key": "genre", "name": "类型", "value":
                    [{"n": "全部", "v": ""}] +
                    [{"n": g, "v": g} for g in GENRES.get(tid, [])]},
            ]
            if tid != "short_drama":
                rows.append({"key": "area", "name": "地区", "value":
                             [{"n": "全部", "v": ""}] +
                             [{"n": a, "v": a} for a in AREAS]})
                rows.append({"key": "year", "name": "年份", "value":
                             [{"n": "全部", "v": ""}] +
                             [{"n": y, "v": y} for y in years]})
            filters[tid] = rows
        return {"class": classes, "filters": filters,
                "list": self.homeVideoContent()}

    def homeVideoContent(self):
        videos = []
        seen = set()
        data = self._get("/v1/feed/home", {
            "scope": "public", "mode": "preview",
            "sections": "3", "cards": "10"})
        if isinstance(data, dict):
            for section in data.get("sections") or []:
                for card in section.get("cards") or []:
                    item = self._vod_item(card)
                    if item and item["vod_id"] not in seen:
                        seen.add(item["vod_id"])
                        videos.append(item)
        if len(videos) < 8:
            more, _pc, _t = self._browse(
                {"sort": "trending", "window": "day"}, 1)
            for item in more:
                if item["vod_id"] not in seen:
                    seen.add(item["vod_id"])
                    videos.append(item)
        return videos[:30]

    def categoryContent(self, tid, pg, filter=False, extend=None):
        extend = extend or {}
        page = int(pg) if str(pg).isdigit() else 1
        if tid == "trending":
            params = {"sort": "trending", "window": "day"}
        else:
            params = {"kind": tid, "sort": "heat_desc", "playable": "true"}
            for key in ("sort", "genre", "area", "year"):
                val = extend.get(key)
                if val:
                    params[key] = str(val)
        videos, pagecount, total = self._browse(params, page)
        return {"list": videos, "page": page, "pagecount": pagecount,
                "limit": 20, "total": total}

    def searchContent(self, key, quick=False, pg="1"):
        page = int(pg) if str(pg).isdigit() else 1
        videos, pagecount, total = self._browse({
            "q": key, "intent": "catalog_search",
            "search_fields": "all", "query_mode": "fast_v3"}, page)
        if not videos and page == 1:
            # 兜底: suggest 的 target 直接给 variant_id
            data = self._get("/v1/suggest",
                             {"q": key, "limit": "8", "mode": "home"})
            if isinstance(data, dict):
                for sug in data.get("suggestions") or []:
                    target = sug.get("target") or {}
                    vid = target.get("variant_id")
                    if vid:
                        videos.append({
                            "vod_id": str(vid),
                            "vod_name": target.get("title") or sug.get("label") or "",
                            "vod_pic": "", "vod_remarks": sug.get("subtitle") or "",
                        })
            total = len(videos)
            pagecount = 1
        return {"list": videos, "page": page, "pagecount": pagecount,
                "limit": 20, "total": total}

    def _episodes(self, variant_id, deadline):
        episodes = []
        offset = 0
        for _ in range(20):
            timeout = max(2.0, min(6.0, deadline - time.time()))
            if timeout <= 0:
                break
            data = self._get("/v1/catalog/%s/episodes" % variant_id,
                             {"offset": str(offset), "limit": "48"},
                             timeout=timeout)
            if not isinstance(data, dict):
                break
            batch = data.get("episodes") or []
            for ep in batch:
                if ep.get("token"):
                    episodes.append(ep)
            pagination = data.get("episode_pagination") or {}
            if not pagination.get("has_more") or not batch:
                break
            offset += len(batch)
        return episodes

    def _clear_caches(self):
        with self._cache_lock:
            self._lines_cache.clear()
            self._line_cache.clear()
            self._play_cache.clear()
        try:
            self._conn.close()
        except Exception:
            pass

    def _cache_get(self, store, key, ttl):
        with self._cache_lock:
            item = store.get(key)
        if not item:
            return None
        if time.time() - item[0] > ttl:
            with self._cache_lock:
                store.pop(key, None)
            return None
        return item[1]

    def _cache_put(self, store, key, value):
        with self._cache_lock:
            if len(store) > 256:
                store.clear()
            store[key] = (time.time(), value)

    def _line_options(self, episode_token, timeout=6):
        line_key = "%s|%s" % (self.host, episode_token)
        cached = self._cache_get(self._line_cache, line_key, LINE_TTL)
        if cached:
            return cached
        data = self._request("GET", "/v1/playback/resolve/%s" % episode_token,
                             params={"view": "compact"}, timeout=timeout)
        if not isinstance(data, dict):
            return []
        lines = [l for l in (data.get("line_options") or [])
                 if isinstance(l, dict) and l.get("label")]
        # 4K 线路排最前, 同档内按服务端 preference_weight 降序
        def _sort_key(l):
            text = ("%s %s" % (l.get("label") or "",
                               l.get("play_from") or "")).upper()
            is_4k = "4K" in text or "2160" in text
            return (0 if is_4k else 1, -(l.get("preference_weight") or 0))
        lines.sort(key=_sort_key)
        if lines:
            self._cache_put(self._line_cache, line_key, lines)
        return lines

    def detailContent(self, ids):
        variant_id = str(ids[0]) if ids else ""
        result = {"list": []}
        if not variant_id:
            return result
        deadline = time.time() + DETAIL_BUDGET
        # detail 与 episodes 互不依赖(variant_id 由入参给出), 并发取, 省一段串行等待
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=2)
        try:
            f_detail = pool.submit(
                self._get, "/v1/catalog/%s/detail" % variant_id, timeout=6)
            f_eps = pool.submit(self._episodes, variant_id, deadline)
            try:
                detail = f_detail.result()
            except Exception:
                detail = None
            try:
                episodes = f_eps.result()
            except Exception:
                episodes = []
        finally:
            pool.shutdown(wait=False)
        if not isinstance(detail, dict) or not detail.get("title"):
            return result
        ep_entries = []
        for ep in episodes:
            name = _clean_name(ep.get("display_name") or ep.get("title")
                               or ("第%s集" % ep.get("number", "")))
            ep_entries.append((name, str(ep["token"])))
        # 线路表: 用第 1 集的 line_options 建表, 其余集按 play_from 对齐,
        # playerContent 再按集 resolve 找同 play_from 的线路取票解析。
        lines = self._lines_cache.get(variant_id)
        if lines is None and ep_entries:
            lines = self._line_options(
                ep_entries[0][1],
                timeout=max(2.0, min(6.0, deadline - time.time())))
            if lines:
                self._lines_cache[variant_id] = lines
        play_froms = []
        play_urls = []
        if lines:
            seen = set()
            for line in lines:
                pf = str(line.get("play_from") or "")
                label = _clean_name(line.get("label"))
                if (label, pf) in seen:
                    continue
                seen.add((label, pf))
                play_froms.append("%s(%s)" % (label, pf) if pf else label)
                play_urls.append("#".join(
                    "%s$%s|%s" % (name, token, pf)
                    for name, token in ep_entries))
        if not play_froms:
            play_froms = ["自动(auto)"]
            play_urls = ["#".join("%s$%s|" % (name, token)
                                  for name, token in ep_entries)]
        vod = {
            "vod_id": variant_id,
            "vod_name": detail.get("title") or "",
            "vod_pic": detail.get("poster_url") or "",
            "vod_remarks": detail.get("remarks") or "",
            "vod_year": str(detail.get("year") or ""),
            "vod_area": detail.get("area") or "",
            "vod_lang": detail.get("language") or "",
            "type_name": "/".join(detail.get("genres") or []),
            "vod_actor": ",".join(detail.get("actors") or []),
            "vod_director": ",".join(detail.get("directors") or []),
            "vod_content": detail.get("description") or "",
            "vod_play_from": "$$$".join(play_froms),
            "vod_play_url": "$$$".join(play_urls),
        }
        result["list"] = [vod]
        # 后台预热第 1 集直链: 点播放时直接命中缓存, 免掉一次 resolve+resolve-line
        if ep_entries:
            pf0 = str(lines[0].get("play_from") or "") if lines else ""
            self._prefetch(ep_entries[0][1], pf0)
        return result

    def _prefetch(self, token, play_from):
        def run():
            try:
                self._resolve_play(token, play_from,
                                   time.time() + PLAYER_BUDGET)
            except Exception:
                pass
        try:
            th = threading.Thread(target=run, name="prefetch")
            th.daemon = True
            th.start()
        except Exception:
            pass

    def playerContent(self, flag, id, vipFlags=None):
        deadline = time.time() + PLAYER_BUDGET
        raw = str(id or "")
        token, _sep, want_pf = raw.partition("|")
        cache_key = "%s|%s|%s" % (self.host, token, want_pf)
        hit = self._cache_get(self._play_cache, cache_key, PLAY_TTL)
        if hit:
            return self._play_result(hit)
        url = self._resolve_play(token, want_pf, deadline, cache_key)
        if url:
            return self._play_result(url)
        return {"parse": 1, "url": self.host + "/", "header": {}}

    def _resolve_play(self, token, want_pf, deadline, cache_key=None):
        # 剧集 token -> 播放直链; 命中缓存 0 次往返, 线路已缓存时只需 1 次
        if cache_key is None:
            cache_key = "%s|%s|%s" % (self.host, token, want_pf)
        hit = self._cache_get(self._play_cache, cache_key, PLAY_TTL)
        if hit:
            return hit
        lines = self._line_options(
            token, timeout=max(2.0, min(6.0, deadline - time.time())))
        if not lines:
            return ""
        ordered = []
        if want_pf:
            ordered += [l for l in lines
                        if str(l.get("play_from") or "") == want_pf]
        ordered += [l for l in lines if l not in ordered]
        tickets = []
        for line in ordered:
            url = str(line.get("url") or "")
            if url.startswith("http"):
                self._cache_put(self._play_cache, cache_key, url)
                return url
            if url.startswith("resolve://"):
                ticket = url[len("resolve://"):]
                if ticket:
                    tickets.append(ticket)
            if len(tickets) >= 4:
                break
        real = self._first_playable(tickets, deadline)
        if real:
            self._cache_put(self._play_cache, cache_key, real)
            return real
        return ""

    def _resolve_ticket(self, ticket, deadline):
        if deadline - time.time() <= 1.0:
            return ""
        timeout = max(2.0, min(6.0, deadline - time.time()))
        data = self._request(
            "POST", "/v1/playback/resolve-line",
            params={"view": "compact"}, payload={"ticket": ticket},
            timeout=timeout)
        if isinstance(data, dict):
            real = str((data.get("line") or {}).get("url") or "")
            if real.startswith("http"):
                return real
        return ""

    def _first_playable(self, tickets, deadline):
        # 首选线路单独先试(走已热连接), 失败后其余线路并发抢跑, 不再一条条等超时
        if not tickets:
            return ""
        real = self._resolve_ticket(tickets[0], deadline)
        if real:
            return real
        rest = tickets[1:]
        if not rest or time.time() > deadline:
            return ""
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(rest))
        try:
            futures = [pool.submit(self._resolve_ticket, t, deadline)
                       for t in rest]
            left = max(0.5, deadline - time.time())
            for fut in concurrent.futures.as_completed(futures, timeout=left):
                try:
                    url = fut.result()
                except Exception:
                    url = ""
                if url:
                    return url
        except Exception:
            return ""
        finally:
            pool.shutdown(wait=False)
        return ""

    def _play_result(self, url):
        return {"parse": 0, "url": url,
                "header": {"User-Agent": UA, "Referer": self.host + "/"}}
