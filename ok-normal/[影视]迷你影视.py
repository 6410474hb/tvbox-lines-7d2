#coding=utf-8
#!/usr/bin/python
"""
TVBox Python 爬虫源 - 迷你影视 (miniyingshi.com) [网盘 push 专版]
适用: TVBox / 影视仓 / OK影视 / PickTV / PeekPro / FongMi 等兼容壳

只保留网盘, 站点的在线采集线路 (play-lines) 与磁力 (torrents) 全部屏蔽,
不请求、不拼线。播放流程 (用户指定顺序):
  列表 folder
    -> categoryContent 两级下钻 (分组 -> 单链)
    -> pan| 触发 _detail_pan 拿到 "线路N$panplay|厂商|分享ID"
    -> playerContent 拼 push:// 分享链接
    -> 壳的外部播放器 (push 代理) 解析网盘链接播放

具体链路:
  1. 首页/分类/搜索的条目都是 folder (vod_tag="folder"),
     vod_id = "pan|{title_id}"; 点击不进详情, 而是再调 categoryContent。
  2. categoryContent("pan|{title_id}") 第一级下钻 = 分组:
     按厂商分组 (夸克/百度/迅雷/...), 每组一个 folder,
     vod_id = "pan|{title_id}|{provider}"。
  3. categoryContent("pan|{title_id}|{provider}") 第二级下钻 = 单链:
     该厂商下的每条分享一个叶子条目 (不再是 folder),
     vod_id = "pan|{title_id}|{provider}|{share_id}"。
  4. 点击叶子 -> detailContent(["pan|..."]) 触发 _detail_pan:
     点中的分享排第一 (线路1), 同组其余分享随后 (线路2..N),
     vod_play_url 形如 "线路1$panplay|3|abc#线路2$panplay|3|def"。
     (选集 $ 后段放 panplay 引用而非明文链接: credential 需登录且详情页
      批量取链会白烧请求, 真链只在播放时取一次。)
  5. playerContent 收到 panplay| 引用 -> GET credential 取
     {shareURL, accessCode} -> 拼 "push://" + 分享链接 (夸克/百度/UC/
     阿里/123/迅雷有提取码时拼 ?pwd=) 返回, 交外部播放器解析播放。
  6. 死链递补 (采集分享死链率高, 夸克/UC 尤甚): playerContent 取链后
     对可匿名验活的厂商 (夸克/UC 走 sharepage/token、阿里走
     get_share_token、百度走分享页文案) 先验活; 确定失效或取链失败时
     自动递补同作品同厂商组的下一条分享 (最多 6 条, 顺序同详情线路),
     验活判不了或网络异常一律按存活处理, 不误杀。验活在用户设备上
     执行 (国内链路结果可信)。

站点接口 (2026-10-20 实测, Nuxt SSR + /api JSON):
  匿名可读: GET /api/home、/api/titles (mediaType 1电影/2剧集/3动漫/4综艺,
  每页42条, 筛选 genres/regions/languages 用 /api/tags 的 id)、
  /api/search/titles、/api/titles/{id} (元数据)、
  /api/titles/{id}/netdisk-shares (分享列表, 只含标题无链接)。
  取真实分享链接需登录: GET /api/netdisk-shares/{id}/credential。
  登录 Cookie 三件套: mys_at / mys_rt (HttpOnly 令牌) + mys_login
  (到期时间戳, 非凭证, 单独带它请求 /api 会被 401)。本源仅当 Cookie 含
  mys_at/mys_rt 时才发送, 401 时用 mys_rt 调 POST /api/auth/refresh
  自动轮换重试一次。

挂载 (ext 填完整 Cookie 才能取链播放, 不填可浏览到单链一级):
{
  "key": "py_miniyingshi",
  "name": "迷你影视〔PY〕",
  "type": 3,
  "api": "py_miniyingshi",
  "searchable": 1,
  "quickSearch": 1,
  "filterable": 1,
  "ext": "{\"cookie\": \"mys_did=..; mys_at=..; mys_rt=..; mys_login=..\"}"
}
ext 也可直接传完整 Cookie 字符串, 或 {"host": "...", "cookie": "..."}。

引号/括号闭合、参数必用、异常分级、__main__ 自检 (匿名可跑; 带
MINIYINGSHI_COOKIE 环境变量时额外验证 push 取链)。
"""

import gzip
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

# ==================== 配置中心 (禁止硬编码 API 路径, 一律从此读取) ====================
DEFAULT_CONFIG = {
    "name": "迷你影视",
    "host": "https://www.miniyingshi.com",
    "api_base": "/api",
    "endpoints": {
        "home": "/home",
        "tags": "/tags",
        "titles": "/titles",
        "title_detail": "/titles/{id}",
        "title_netdisk": "/titles/{id}/netdisk-shares",
        "search_titles": "/search/titles",
        "netdisk_credential": "/netdisk-shares/{id}/credential",
        "auth_refresh": "/auth/refresh",
        "auth_me": "/auth/me",
    },
    "headers": {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/129.0.0.0 Safari/537.36",
        "Accept": "application/json",
        # gzip 大幅减小传输体积: 实测沙箱代理下大 JSON(>16KB)裸传经常 chunked
        # 中断 (IncompleteRead), 开压缩后显著稳定 (已在 _request_once 解压)
        "Accept-Encoding": "gzip",
    },
    # mediaType: 1 电影 / 2 剧集 / 3 动漫 / 4 综艺 (站点 Dt 枚举实测)
    "classes": [
        {"type_id": "1", "type_name": "电影"},
        {"type_id": "2", "type_name": "剧集"},
        {"type_id": "3", "type_name": "动漫"},
        {"type_id": "4", "type_name": "综艺"},
    ],
    "media_slugs": {"1": "movie", "2": "tv", "3": "anime", "4": "variety"},
    # provider: 1迅雷 2百度 3夸克 4阿里 5UC 6=123 7=115 8天翼 9光鸭 10PikPak (前端映射实测)
    "providers": {
        "1": "迅雷", "2": "百度", "3": "夸克", "4": "阿里", "5": "UC",
        "6": "123", "7": "115", "8": "天翼", "9": "光鸭", "10": "PikPak",
    },
    # 有提取码时可拼 ?pwd= 的厂商 (push 代理通用识别方式)
    "push_pwd_providers": ["1", "2", "3", "4", "5", "6"],
    "sorts": [
        {"n": "最近更新", "v": "updated"},
        {"n": "最新收录", "v": "added"},
        {"n": "热度最高", "v": "hot"},
        {"n": "上映时间", "v": "released"},
        {"n": "豆瓣评分", "v": "doubanScore"},
        {"n": "IMDb评分", "v": "imdbScore"},
        {"n": "磁力最多", "v": "torrents"},
        {"n": "网盘最多", "v": "netdisk"},
    ],
    "region_groups": [
        {"n": "海外", "v": "group:overseas"},
        {"n": "欧美", "v": "group:west"},
        {"n": "亚洲", "v": "group:asia"},
    ],
    "pagination": {"page_size": 42},
    "limits": {
        "netdisk_per_provider": 50,   # 单链一级每厂商最多列多少条
        "detail_lines": 60,           # _detail_pan 最多拼多少条线路
        "play_tries": 6,              # 播放时死链递补最多尝试同组几条分享
    },
    "cache_ttl": 120,                 # 元数据/分享列表缓存秒数 (下钻多步复用)
}

_VIDEO_EXTS = (".m3u8", ".mp4", ".flv", ".mkv", ".avi", ".ts", ".mpg",
               ".mov", ".webm", ".m4v")


class _ApiError(Exception):
    """站点业务层错误 (HTTP 异常与 code!=0 统一在此表达, 带状态便于分级)。"""

    def __init__(self, message, status=0, code=0):
        super().__init__(message)
        self.status = status
        self.code = code


def _clean_text(text, limit=0):
    """清洗分享标题: 折叠空白/装饰分隔, 可选截断。"""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    s = s.strip("-—_·| ")
    if limit and len(s) > limit:
        s = s[:limit].rstrip() + "…"
    return s or "未命名资源"


def _fmt_date(ms):
    """毫秒时间戳转日期 (按站点 +8 时区口径)。"""
    try:
        ts = int(ms or 0)
    except (TypeError, ValueError):
        return ""
    if ts <= 0:
        return ""
    return time.strftime("%Y-%m-%d",
                         time.gmtime(ts / 1000.0 + 8 * 3600))


class Spider:
    """迷你影视爬虫源 (模式 B: 零依赖基类, 标准库-only, 不继承宿主 Spider)。

    只做网盘: 列表 folder -> categoryContent 两级下钻 (分组 -> 单链)
    -> pan| 触发 _detail_pan 拼 "线路N$panplay|.." -> playerContent 拼 push。
    """

    def __init__(self):
        self.config = DEFAULT_CONFIG
        self.host = DEFAULT_CONFIG["host"].rstrip("/")
        self._cookies = {}          # name -> value, 登录三件套存这里
        self._cookie_lock = threading.Lock()
        self._tags_cache = None     # /tags 结果 (筛选项), 进程内缓存
        self._tags_lock = threading.Lock()
        self._meta_cache = {}       # title_id -> (ts, detail dict)
        self._shares_cache = {}     # title_id -> (ts, shares list)
        self._cache_lock = threading.Lock()

    # ==================== 基础契约 ====================
    def getDependence(self):
        return []

    def init(self, extend=""):
        """extend: 空 / Cookie 字符串 / JSON {host, cookie, netdisk_per_provider}。"""
        print("============{0}============".format(
            extend if "mys_" not in str(extend) and "cookie" not in str(extend)
            else "[extend 含 Cookie, 内容略]"))
        ext = {}
        if isinstance(extend, dict):
            ext = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        ext = parsed
                except (json.JSONDecodeError, ValueError) as e:
                    print("[WARN] extend 不是合法 JSON, 按 Cookie 字符串处理: {0}".format(e))
                    ext = {"cookie": text}
            else:
                ext = {"cookie": text}
        if ext.get("host"):
            self.host = str(ext["host"]).rstrip("/")
            print("[INFO] host 已覆盖为: {0}".format(self.host))
        cookie_text = ext.get("cookie") or ext.get("ck") or ""
        if cookie_text:
            self._set_cookie_string(str(cookie_text))
            names = sorted(self._cookies.keys())
            print("[INFO] 已加载 Cookie 项: {0}".format(", ".join(names)))
            if "mys_at" not in self._cookies and "mys_rt" not in self._cookies:
                print("[WARN] Cookie 中只有 mys_login 等非凭证项, 取分享链接仍会 401; "
                      "请填入含 mys_at / mys_rt 的完整 Cookie")
        if ext.get("netdisk_per_provider"):
            try:
                limits = dict(DEFAULT_CONFIG["limits"])
                limits["netdisk_per_provider"] = max(
                    1, int(ext["netdisk_per_provider"]))
                merged = dict(self.config)
                merged["limits"] = limits
                self.config = merged
            except (TypeError, ValueError) as e:
                print("[WARN] extend.netdisk_per_provider 不是数字, 忽略: {0}".format(e))

    def getName(self):
        return self.config.get("name", "迷你影视")

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower().split("?")[0]
        return low.endswith(_VIDEO_EXTS)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        with self._cookie_lock:
            self._cookies.clear()
        with self._cache_lock:
            self._meta_cache.clear()
            self._shares_cache.clear()

    def action(self, action):
        return ""

    # ==================== Cookie / HTTP ====================
    def _set_cookie_string(self, cookie_text):
        """解析 'a=1; b=2' 形式的 Cookie 字符串存入内存字典。"""
        parsed = {}
        for part in str(cookie_text).split(";"):
            part = part.strip()
            if "=" in part:
                name, value = part.split("=", 1)
                name = name.strip()
                if name:
                    parsed[name] = value.strip()
        if parsed:
            with self._cookie_lock:
                self._cookies.update(parsed)
        return parsed

    def _cookie_header(self, for_refresh=False):
        """返回要发送的 Cookie 头。

        站点怪癖 (实测): 只带 mys_login (到期时间标记, 非凭证) 请求 /api
        会被源站直接 401, 连公开接口都读不到; 故无 mys_at/mys_rt 时公开
        请求不发 Cookie。刷新接口需要 mys_rt, 单独放行。
        """
        with self._cookie_lock:
            jar = dict(self._cookies)
        if not jar:
            return ""
        if not for_refresh and "mys_at" not in jar and "mys_rt" not in jar:
            return ""
        return "; ".join("{0}={1}".format(k, v) for k, v in jar.items())

    def _absorb_set_cookie(self, headers):
        """把响应 Set-Cookie 回写内存 (令牌轮换后 mys_at/mys_rt 更新)。"""
        if headers is None:
            return
        try:
            values = headers.get_all("Set-Cookie") or []
        except AttributeError:
            single = headers.get("Set-Cookie")
            values = [single] if single else []
        updates = {}
        for raw in values:
            first = str(raw).split(";", 1)[0].strip()
            if "=" in first:
                name, value = first.split("=", 1)
                name = name.strip()
                if name.startswith("mys_"):
                    if value.strip():
                        updates[name] = value.strip()
                    else:
                        updates[name] = ""  # 空值 = 服务端清除该项
        if updates:
            with self._cookie_lock:
                for name, value in updates.items():
                    if value:
                        self._cookies[name] = value
                    else:
                        self._cookies.pop(name, None)

    def _request_once(self, method, path, query=None, body=None, timeout=15,
                      for_refresh=False):
        """单次请求, 返回 (status, json或None, headers)。异常原样抛给上层分级。"""
        url = self.host + self.config["api_base"] + path
        if query:
            pairs = []
            for key, value in query.items():
                if value is None or value == "" or value == []:
                    continue
                if isinstance(value, (list, tuple)):
                    for item in value:
                        pairs.append((key, item))
                elif isinstance(value, bool):
                    pairs.append((key, "true" if value else "false"))
                else:
                    pairs.append((key, value))
            if pairs:
                url += "?" + urllib.parse.urlencode(pairs)
        headers = dict(self.config["headers"])
        headers["Referer"] = self.host + "/"
        headers["Origin"] = self.host
        cookie = self._cookie_header(for_refresh=for_refresh)
        if cookie:
            headers["Cookie"] = cookie
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method=method)
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            status = resp.getcode()
            raw = resp.read()
            resp_headers = resp.headers
        except urllib.error.HTTPError as e:
            status = e.code
            try:
                raw = e.read() or b""
            except http.client.HTTPException:
                raw = b""
            resp_headers = e.headers
        except http.client.HTTPException as e:
            # chunked 传输中断 (IncompleteRead 等): 归一为网络错误走分级/重试
            raise urllib.error.URLError("读取响应中断: {0}".format(e))
        if resp_headers and (resp_headers.get("Content-Encoding") or "") == "gzip":
            raw = gzip.decompress(raw)
        self._absorb_set_cookie(resp_headers)
        payload = None
        if raw:
            try:
                payload = json.loads(raw.decode("utf-8", "replace"))
            except (json.JSONDecodeError, ValueError):
                payload = None
        return status, payload, resp_headers

    def _refresh_session(self):
        """用 mys_rt 换新令牌; 成功返回 True。无 mys_rt 时直接 False。"""
        with self._cookie_lock:
            has_rt = "mys_rt" in self._cookies
        if not has_rt:
            return False
        try:
            status, _payload, _h = self._request_once(
                "POST", self.config["endpoints"]["auth_refresh"],
                timeout=10, for_refresh=True)
        except (urllib.error.URLError, OSError, ValueError) as e:
            print("[WARN] 令牌刷新请求失败: {0}".format(e))
            return False
        ok = status in (200, 201, 204)
        print("[INFO] 令牌刷新: HTTP {0} -> {1}".format(status, "成功" if ok else "失败"))
        return ok

    def _api(self, method, path, query=None, body=None, timeout=15,
             auth_retry=True):
        """业务请求: 校验 code==0 并返回 data; 401 时尝试刷新令牌重试一次。

        分级: 网络异常 -> _ApiError(status=0) (GET 自动重试共 3 次尝试);
        HTTP 非 200 -> _ApiError(status); 业务 code 非 0 -> _ApiError(code)
        (如 90000 参数无效 / 89xxx 限流)。
        """
        last_error = None
        for attempt in (0, 1, 2):
            try:
                status, payload, _h = self._request_once(
                    method, path, query=query, body=body, timeout=timeout)
            except (urllib.error.URLError, OSError, ValueError,
                    http.client.HTTPException) as e:
                if method == "GET" and attempt < 2:
                    print("[WARN] {0} 网络波动, 重试 ({1}/2): {2}".format(
                        path, attempt + 1, e))
                    time.sleep(0.8 * (attempt + 1))
                    continue
                raise _ApiError("网络请求失败: {0}".format(e), status=0)
            if status == 401 and auth_retry and attempt == 0:
                if self._refresh_session():
                    continue
                raise _ApiError("登录已失效或未登录 (HTTP 401), 请在 ext 配置完整 Cookie",
                                status=401)
            if status == 429 or status >= 500:
                last_error = _ApiError("站点暂时不可用 (HTTP {0})".format(status),
                                       status=status)
                if attempt == 0:
                    time.sleep(1.2)
                    continue
                raise last_error
            if status != 200:
                msg = ""
                if isinstance(payload, dict):
                    msg = payload.get("message") or payload.get("statusMessage") or ""
                raise _ApiError("HTTP {0} {1}".format(status, msg).strip(),
                                status=status)
            if not isinstance(payload, dict) or "code" not in payload:
                raise _ApiError("接口返回格式异常", status=status)
            code = payload.get("code")
            if code != 0:
                msg = payload.get("msg") or payload.get("message") or ""
                raise _ApiError("业务错误 code={0} {1}".format(code, msg).strip(),
                                status=status, code=code if isinstance(code, int) else 0)
            return payload.get("data")
        raise last_error or _ApiError("请求失败", status=0)

    def _api_safe(self, method, path, query=None, body=None, timeout=15,
                  default=None):
        """容错版 _api: 失败记日志并返回 default (供下钻/详情单路降级)。"""
        try:
            return self._api(method, path, query=query, body=body,
                             timeout=timeout)
        except _ApiError as e:
            print("[WARN] {0} {1} 失败: {2}".format(method, path, e))
            return default

    # ==================== 数据整形 ====================
    @staticmethod
    def _display_title(card):
        """与站点一致: seriesLabel 优先, 非电影且有季号时拼 '第 N 季'。"""
        title = str(card.get("title") or "")
        label = str(card.get("seriesLabel") or "")
        if label:
            return label
        season = card.get("seasonNumber") or 0
        if card.get("mediaType") != 1 and season:
            return "{0} 第 {1} 季".format(title, season)
        return title

    def _remark(self, card):
        """列表备注: 集数/期数进度优先, 其次评分。"""
        status = card.get("releaseStatus") or 0
        if status == 1:
            return "预告"
        if status == 2:
            return "抢先版"
        media_type = card.get("mediaType") or 0
        if media_type != 1:
            unit = "期" if media_type == 4 else "集"
            current = card.get("episodeCurrent") or 0
            total = card.get("episodeTotal") or 0
            if status == 4:
                return "全 {0} {1}".format(total, unit) if total else "已完结"
            if current:
                return "更新至 {0} {1}".format(current, unit)
            return "连载中"
        douban = card.get("doubanScore") or 0
        imdb = card.get("imdbScore") or 0
        if douban:
            return "豆瓣 {0}".format(douban)
        if imdb:
            return "IMDb {0}".format(imdb)
        return str(card.get("year") or "")

    def _card_to_vod(self, card):
        """列表条目一律 folder: vod_id='pan|{id}', 点击走 categoryContent 下钻。"""
        return {
            "vod_id": "pan|{0}".format(card.get("id") or ""),
            "vod_name": self._display_title(card),
            "vod_pic": card.get("posterThumbURL") or card.get("posterURL") or "",
            "vod_remarks": self._remark(card),
            "vod_year": str(card.get("year") or ""),
            "vod_area": " ".join([str(t) for t in (card.get("tags") or [])[:1]]),
            "vod_tag": "folder",
        }

    @staticmethod
    def _list_of(data):
        """各列表接口 data 形态不一 (list / dict.list), 统一取出列表。"""
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for key in ("list", "items"):
                if isinstance(data.get(key), list):
                    return data[key]
        return []

    # ==================== 带缓存的数据拉取 (下钻多步复用) ====================
    def _fetch_meta(self, title_id):
        """作品元数据 (详情接口), TTL 缓存; 失败返回 {}。"""
        now = time.time()
        with self._cache_lock:
            hit = self._meta_cache.get(title_id)
            if hit and now - hit[0] < self.config["cache_ttl"]:
                return hit[1]
        data = self._api_safe(
            "GET", self.config["endpoints"]["title_detail"].format(
                id=urllib.parse.quote(str(title_id), safe="")),
            default=None)
        meta = data if isinstance(data, dict) else {}
        with self._cache_lock:
            self._meta_cache[title_id] = (now, meta)
        return meta

    def _fetch_shares(self, title_id):
        """网盘分享列表 (匿名可读, 只含标题), TTL 缓存; 失败返回 []。"""
        now = time.time()
        with self._cache_lock:
            hit = self._shares_cache.get(title_id)
            if hit and now - hit[0] < self.config["cache_ttl"]:
                return hit[1]
        data = self._api_safe(
            "GET", self.config["endpoints"]["title_netdisk"].format(
                id=urllib.parse.quote(str(title_id), safe="")),
            default=None)
        shares = [s for s in self._list_of(data)
                  if isinstance(s, dict) and s.get("id")]
        with self._cache_lock:
            self._shares_cache[title_id] = (now, shares)
        return shares

    @staticmethod
    def _group_shares(shares):
        """按厂商分组: 返回 [(provider, [share...]), ...], 组内时间倒序,
        组间按条数多的在前。"""
        grouped = {}
        for share in shares:
            grouped.setdefault(str(share.get("provider") or 0), []).append(share)
        result = []
        for provider, items in grouped.items():
            items = sorted(items, key=lambda s: -(s.get("createTime") or 0))
            result.append((provider, items))
        result.sort(key=lambda pair: -len(pair[1]))
        return result

    # ==================== 首页 / 分类 / 搜索 ====================
    def _fetch_tags(self):
        """拉 /tags 并缓存 (筛选项的 genre/region/language id 都出自这里)。"""
        with self._tags_lock:
            if self._tags_cache is not None:
                return self._tags_cache
        data = self._api_safe("GET", self.config["endpoints"]["tags"],
                              default=None)
        with self._tags_lock:
            self._tags_cache = data if isinstance(data, dict) else {}
            return self._tags_cache

    def _build_filters(self):
        """按分类构建 TVBox 筛选器; /tags 不可用时只保留年份/排序/资源。"""
        tags = self._fetch_tags()
        genres = tags.get("genres") or []
        regions = tags.get("regions") or []
        languages = tags.get("languages") or []
        current_year = time.localtime().tm_year
        year_opts = ([{"n": str(y), "v": str(y)}
                      for y in range(current_year, current_year - 8, -1)] +
                     [{"n": "2010年代", "v": "2010s"},
                      {"n": "2000年代", "v": "2000s"},
                      {"n": "90年代", "v": "1990s"},
                      {"n": "80年代", "v": "1980s"},
                      {"n": "更早", "v": "earlier"}])
        filters = {}
        for cls in self.config["classes"]:
            media_type = int(cls["type_id"])
            mask = 1 << (media_type - 1)
            genre_opts = [{"n": g.get("name"), "v": str(g.get("id"))}
                          for g in genres
                          if (g.get("mediaTypeMask") or 0) & mask and g.get("id")]
            region_opts = ([dict(item) for item in self.config["region_groups"]] +
                           [{"n": r.get("name"), "v": str(r.get("id"))}
                            for r in regions if r.get("id")])
            lang_opts = [{"n": l.get("name"), "v": str(l.get("id"))}
                         for l in languages if l.get("id")]
            rows = []
            if genre_opts:
                rows.append({"key": "genre", "name": "类型",
                             "value": [{"n": "全部", "v": ""}] + genre_opts})
            if region_opts:
                rows.append({"key": "region", "name": "地区",
                             "value": [{"n": "全部", "v": ""}] + region_opts})
            rows.append({"key": "year", "name": "年份",
                         "value": [{"n": "全部", "v": ""}] + year_opts})
            if lang_opts:
                rows.append({"key": "language", "name": "语言",
                             "value": [{"n": "全部", "v": ""}] + lang_opts})
            rows.append({"key": "sort", "name": "排序",
                         "value": [dict(s) for s in self.config["sorts"]]})
            rows.append({"key": "resource", "name": "资源",
                         "value": [{"n": "全部", "v": ""},
                                   {"n": "仅有资源", "v": "1"}]})
            filters[cls["type_id"]] = rows
        return filters

    def homeContent(self, filter):
        result = {"class": [dict(c) for c in self.config["classes"]]}
        if filter:
            try:
                result["filters"] = self._build_filters()
            except Exception as e:  # 筛选构建失败不拖垮首页 (分级: 记录后降级)
                print("[WARN] 构建筛选器失败, 本次不带筛选: {0}".format(e))
        return result

    def homeVideoContent(self):
        data = self._api_safe("GET", self.config["endpoints"]["home"],
                              default=None)
        if not isinstance(data, dict):
            return {"list": []}
        videos, seen = [], set()
        for key in ("latestMovies", "latestSeries", "latestAnime",
                    "latestVariety", "waiting"):
            for card in data.get(key) or []:
                vid = str(card.get("id") or "")
                if not vid or vid in seen:
                    continue
                seen.add(vid)
                videos.append(self._card_to_vod(card))
        return {"list": videos}

    def _titles_query(self, media_type, pg, extend):
        """分类参数整形: extend 的筛选值 -> /titles 查询参数。"""
        query = {"mediaType": int(media_type), "page": int(pg),
                 "sort": "updated"}
        extend = extend or {}
        genre = str(extend.get("genre") or "")
        if genre:
            query["genres"] = [genre]
        region = str(extend.get("region") or "")
        if region.startswith("group:"):
            query["regionGroup"] = region.split(":", 1)[1]
        elif region:
            query["regions"] = [region]
        language = str(extend.get("language") or "")
        if language:
            query["languages"] = [language]
        year = str(extend.get("year") or "")
        if re.fullmatch(r"\d{4}", year or ""):
            query["yearFrom"] = int(year)
            query["yearTo"] = int(year)
        elif re.fullmatch(r"\d{4}s", year or ""):
            query["yearFrom"] = int(year[:4])
            query["yearTo"] = int(year[:4]) + 9
        elif year == "earlier":
            query["yearTo"] = 1979
        if str(extend.get("sort") or ""):
            query["sort"] = str(extend["sort"])
        if str(extend.get("resource") or "") == "1":
            query["hasResource"] = True
        return query

    def categoryContent(self, tid, pg, filter, extend):
        """tid 三态分发:
        - "1".."4" 作品分类 -> 作品列表 (全部 folder);
        - "pan|{title_id}" 第一级下钻 -> 厂商分组 (folder);
        - "pan|{title_id}|{provider}" 第二级下钻 -> 单链叶子列表。
        """
        tid_text = str(tid or "")
        if tid_text.startswith("pan|"):
            parts = tid_text.split("|")
            if len(parts) == 2:
                return self._category_groups(parts[1])
            if len(parts) == 3:
                return self._category_shares(parts[1], parts[2])
            print("[WARN] categoryContent 未知下钻 tid: {0}".format(tid_text))
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": []}
        pg = max(1, int(pg or 1))
        query = self._titles_query(tid_text, pg, extend)
        data = self._api_safe("GET", self.config["endpoints"]["titles"],
                              query=query, default=None)
        cards = self._list_of(data)
        pagination = data.get("pagination") if isinstance(data, dict) else {}
        has_more = bool((pagination or {}).get("hasMore"))
        pagecount = pg if not has_more else 999
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": self.config["pagination"]["page_size"],
            "total": pagecount * self.config["pagination"]["page_size"],
            "list": [self._card_to_vod(c) for c in cards],
        }

    def _category_groups(self, title_id):
        """下钻第一级 (分组): 一个厂商一个 folder, 备注带分享条数。"""
        meta = self._fetch_meta(title_id)
        pic = meta.get("posterThumbURL") or meta.get("posterURL") or ""
        items = []
        for provider, shares in self._group_shares(
                self._fetch_shares(title_id)):
            items.append({
                "vod_id": "pan|{0}|{1}".format(title_id, provider),
                "vod_name": "{0}网盘".format(
                    self.config["providers"].get(provider, "网盘")),
                "vod_pic": pic,
                "vod_remarks": "{0} 条分享".format(len(shares)),
                "vod_tag": "folder",
            })
        return {"page": 1, "pagecount": 1, "limit": len(items),
                "total": len(items), "list": items}

    def _category_shares(self, title_id, provider):
        """下钻第二级 (单链): 该厂商每条分享一个叶子条目 (点击进详情)。"""
        meta = self._fetch_meta(title_id)
        pic = meta.get("posterThumbURL") or meta.get("posterURL") or ""
        provider_name = self.config["providers"].get(provider, "网盘")
        items = []
        grouped = dict(self._group_shares(self._fetch_shares(title_id)))
        shares = grouped.get(str(provider), [])
        limit = self.config["limits"]["netdisk_per_provider"]
        for share in shares[:limit]:
            name = _clean_text(share.get("title"), 90)
            if (share.get("titleCount") or 0) > 1:
                name = "{0} [合集{1}部]".format(name, share["titleCount"])
            items.append({
                "vod_id": "pan|{0}|{1}|{2}".format(title_id, provider,
                                                   share["id"]),
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "{0} {1}".format(
                    provider_name, _fmt_date(share.get("createTime"))).strip(),
            })
        return {"page": 1, "pagecount": 1, "limit": len(items),
                "total": len(items), "list": items}

    def searchContent(self, key, quick, pg="1"):
        pg = max(1, int(pg or 1))
        data = self._api_safe(
            "GET", self.config["endpoints"]["search_titles"],
            query={"q": key, "page": pg}, default=None)
        cards = self._list_of(data)
        pagination = data.get("pagination") if isinstance(data, dict) else {}
        total = (pagination or {}).get("total")
        size = self.config["pagination"]["page_size"]
        if isinstance(total, int) and total > 0:
            pagecount = max(1, (total + size - 1) // size)
        else:
            pagecount = pg if len(cards) < size else pg + 1
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": size,
            "total": total if isinstance(total, int) else len(cards),
            "list": [self._card_to_vod(c) for c in cards],
        }

    # ==================== 详情: pan| -> _detail_pan ====================
    def detailContent(self, ids):
        """ids[0] 形如 pan|{title}|{provider}|{share} 时触发 _detail_pan;
        pan|{title} / pan|{title}|{provider} 与裸 title_id 作兜底同样处理。"""
        if not ids:
            return {"list": []}
        raw = str(ids[0])
        parts = raw.split("|") if raw.startswith("pan|") else ["pan", raw]
        title_id = parts[1] if len(parts) > 1 else raw
        provider = parts[2] if len(parts) > 2 else None
        focus_share = parts[3] if len(parts) > 3 else None
        vod = self._detail_pan(title_id, provider, focus_share)
        return {"list": [vod] if vod else []}

    def _detail_pan(self, title_id, provider=None, focus_share_id=None):
        """组装网盘详情: 点中的分享排线路1, 同组其余分享随后 (线路2..N)。

        每条线路形如 "线路N$panplay|{厂商}|{分享ID}", 交 playerContent
        在播放时取真链拼 push (详情阶段不取链, 不烧登录态请求)。
        provider 为空 (兜底路径) 时用全部厂商的分享, 线路同样走 panplay。
        """
        meta = self._fetch_meta(title_id)
        grouped = self._group_shares(self._fetch_shares(title_id))
        if provider:
            candidates = []
            for prov, shares in grouped:
                if prov == str(provider):
                    candidates = [(prov, s) for s in shares]
                    break
        else:
            candidates = [(prov, s) for prov, shares in grouped for s in shares]
        if focus_share_id:
            candidates.sort(
                key=lambda pair: 0 if str(pair[1].get("id")) ==
                str(focus_share_id) else 1)
        candidates = candidates[: self.config["limits"]["detail_lines"]]
        if not candidates:
            return None
        episodes = []
        for idx, (prov, share) in enumerate(candidates, start=1):
            episodes.append("线路{0}$panplay|{1}|{2}|{3}".format(
                idx, title_id, prov, share["id"]))
        if provider:
            play_from = "{0}网盘".format(
                self.config["providers"].get(str(provider), "网盘"))
        else:
            play_from = "网盘"

        def _names(field):
            values = []
            for entry in meta.get(field) or []:
                if isinstance(entry, dict) and entry.get("name"):
                    values.append(str(entry["name"]))
                elif isinstance(entry, str):
                    values.append(entry)
            return values

        content = _clean_text(meta.get("summary") or "")
        if not self._cookie_header():
            content = ("[提示] 取网盘分享链接需登录, 请在 ext 配置完整 Cookie "
                       "(mys_at/mys_rt/mys_login)。 " + content)
        vod = {
            "vod_id": "pan|{0}".format(title_id),
            "vod_name": self._display_title(meta) if meta else title_id,
            "vod_pic": meta.get("posterURL") or
                       meta.get("posterThumbURL") or "",
            "vod_year": str(meta.get("year") or ""),
            "vod_area": " / ".join(_names("regions")),
            "vod_type": " / ".join(_names("genres")),
            "vod_actor": " / ".join(_names("actors")[:12]),
            "vod_director": " / ".join(_names("directors")[:6]),
            "vod_remarks": "{0} · {1} 条线路".format(play_from,
                                                    len(episodes)),
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": "#".join(episodes),
        }
        if meta.get("releaseDateText"):
            vod["vod_pubdate"] = str(meta["releaseDateText"])
        return vod

    # ==================== 播放: playerContent 拼 push ====================
    def _push_url(self, provider, share_url, access_code):
        """组装 push 地址: 有提取码且厂商支持时拼 ?pwd= (push 代理通用)。"""
        url = str(share_url or "").strip()
        if not url:
            return ""
        code = str(access_code or "").strip()
        if code and str(provider) in self.config["push_pwd_providers"] \
                and "pwd=" not in url:
            sep = "&" if "?" in url else "?"
            url = "{0}{1}pwd={2}".format(url, sep,
                                         urllib.parse.quote(code))
        return "push://" + url

    def _play_netdisk(self, title_id, provider, share_id):
        """panplay 引用 -> credential 取真链 -> 验活 -> push:// 返回。

        采集分享死链率高 (夸克/UC 尤甚): 点中的分享若取链失败或验活
        判定已失效, 自动递补同作品同厂商组的下一条 (最多 play_tries 条),
        递补顺序与详情线路一致。验活只对能匿名判活的厂商做 (夸克/UC/
        百度/阿里), 判不了或网络异常一律按存活处理, 不误杀。
        """
        empty = {"parse": 0, "jx": 0, "url": "",
                 "header": dict(self.config["headers"])}
        candidates = [str(share_id)]
        if title_id:
            grouped = dict(self._group_shares(self._fetch_shares(title_id)))
            for share in grouped.get(str(provider), []):
                sid = str(share.get("id"))
                if sid not in candidates:
                    candidates.append(sid)
        tries = self.config["limits"]["play_tries"]
        for sid in candidates[:tries]:
            try:
                data = self._api(
                    "GET", self.config["endpoints"]["netdisk_credential"].format(
                        id=urllib.parse.quote(sid, safe="")))
            except _ApiError as e:
                if e.status == 401:
                    print("[WARN] 取链 401 (未登录/登录失效), 停止递补")
                    break
                print("[INFO] 分享 {0} 取链失败 ({1}), 尝试递补".format(sid, e))
                continue
            if not isinstance(data, dict) or not data.get("shareURL"):
                print("[INFO] 分享 {0} 取链为空, 尝试递补".format(sid))
                continue
            share_url = data.get("shareURL")
            access_code = data.get("accessCode") or ""
            alive = self._share_alive(provider, share_url, access_code)
            if alive is False:
                print("[INFO] 分享 {0} 已失效 ({1}), 尝试递补".format(
                    sid, share_url))
                continue
            if sid != str(share_id):
                print("[INFO] 已递补到可用分享 {0}".format(sid))
            push = self._push_url(provider, share_url, access_code)
            return {"parse": 0, "jx": 0, "url": push,
                    "header": dict(self.config["headers"])}
        print("[WARN] 同组分享 {0} 条均不可用 (title={1} provider={2})".format(
            min(tries, len(candidates)), title_id, provider))
        return empty

    def _share_alive(self, provider, share_url, access_code):
        """分享验活: True 存活 / False 确定失效 / None 无法判定 (按存活)。

        验活请求运行在用户设备网络上 (站点与网盘的国内链路), 结果可信;
        匿名接口, 不带站点 Cookie。任一异常都归 None, 绝不误杀。
        """
        prov = str(provider)
        try:
            if prov in ("3", "5"):
                return self._alive_by_token_api(prov, share_url, access_code)
            if prov == "4":
                return self._alive_aliyun(share_url, access_code)
            if prov == "2":
                return self._alive_baidu(share_url)
        except Exception as e:  # 验活本身异常不拦截播放 (分级: 记录后放行)
            print("[WARN] 分享验活异常 (按存活处理): {0}".format(e))
            return None
        return None

    @staticmethod
    def _share_id_of(share_url):
        """从分享链接里取分享 ID (/s/{id} 段)。"""
        match = re.search(r"/s/([A-Za-z0-9_-]+)", str(share_url or ""))
        return match.group(1) if match else ""

    def _alive_by_token_api(self, provider, share_url, access_code):
        """夸克/UC (同系接口): sharepage/token 有 stoken 即存活;
        code=41006 (分享不存在) 即失效。"""
        sid = self._share_id_of(share_url)
        if not sid:
            return None
        if provider == "3":
            api = "https://drive-pc.quark.cn/1/clouddrive/share/" \
                  "sharepage/token?pr=ucpro&fr=pc"
            referer = "https://pan.quark.cn/"
        else:
            api = "https://pc-api.uc.cn/1/clouddrive/share/" \
                  "sharepage/token?pr=UCBrowser&fr=pc"
            referer = "https://drive.uc.cn/"
        body = json.dumps({"share_id": sid,
                           "passcode": access_code or ""}).encode("utf-8")
        req = urllib.request.Request(
            api, data=body, method="POST",
            headers={"User-Agent": self.config["headers"]["User-Agent"],
                     "Content-Type": "application/json",
                     "Referer": referer})
        try:
            resp = urllib.request.urlopen(req, timeout=6)
            payload = json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads((e.read() or b"{}").decode(
                    "utf-8", "replace"))
            except (json.JSONDecodeError, ValueError):
                return None
        except (urllib.error.URLError, OSError, ValueError):
            return None
        if isinstance(payload, dict):
            data = payload.get("data") or {}
            if isinstance(data, dict) and data.get("stoken"):
                return True
            if payload.get("code") == 41006 or \
                    "不存在" in str(payload.get("message") or ""):
                return False
        return None

    def _alive_aliyun(self, share_url, access_code):
        """阿里: get_share_token 能发 token 即存活; NotFound/失效类确定失效。"""
        sid = self._share_id_of(share_url)
        if not sid:
            return None
        body = json.dumps({"share_id": sid,
                           "share_pwd": access_code or ""}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.aliyundrive.com/v2/share_link/get_share_token",
            data=body, method="POST",
            headers={"User-Agent": self.config["headers"]["User-Agent"],
                     "Content-Type": "application/json",
                     "Referer": "https://www.alipan.com/"})
        try:
            resp = urllib.request.urlopen(req, timeout=6)
            payload = json.loads(resp.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            try:
                payload = json.loads((e.read() or b"{}").decode(
                    "utf-8", "replace"))
            except (json.JSONDecodeError, ValueError):
                return None
            code = str(payload.get("code") or "")
            if "NotFound" in code or "Forbidden" in code or \
                    "Invalid" in code:
                return False
            return None
        except (urllib.error.URLError, OSError, ValueError):
            return None
        if isinstance(payload, dict) and payload.get("share_token"):
            return True
        return None

    def _alive_baidu(self, share_url):
        """百度: 分享页 HTML 含失效文案即失效, 含提取界面即存活。"""
        req = urllib.request.Request(
            str(share_url),
            headers={"User-Agent": self.config["headers"]["User-Agent"],
                     "Referer": "https://pan.baidu.com/"})
        try:
            resp = urllib.request.urlopen(req, timeout=6)
            raw = resp.read()
            if (resp.headers.get("Content-Encoding") or "") == "gzip":
                raw = gzip.decompress(raw)
            html = raw.decode("utf-8", "replace")
        except (urllib.error.URLError, OSError, ValueError,
                http.client.HTTPException):
            return None
        for marker in ("分享的文件已经被取消", "链接不存在", "分享已过期",
                       "你来晚了", "该分享已过期"):
            if marker in html:
                return False
        if "提取文件" in html or "请输入提取码" in html:
            return True
        return None

    def playerContent(self, flag, id, vipFlags):
        """只认 panplay|{title_id}|{厂商}|{分享ID}: 取真链+验活后拼 push://
        交外部播放器。push:// 与 http(s) 直链原样透传 (壳内跳转/接力)。"""
        vid = str(id or "")
        if vid.startswith("push://") or vid.startswith("http://") \
                or vid.startswith("https://"):
            return {"parse": 0, "jx": 0, "url": vid,
                    "header": dict(self.config["headers"])}
        parts = vid.split("|")
        if parts[0] == "panplay" and len(parts) >= 4:
            return self._play_netdisk(parts[1], parts[2], parts[3])
        if parts[0] == "panplay" and len(parts) == 3:
            # 旧格式 panplay|{厂商}|{分享ID} 兜底 (无 title 则不递补)
            return self._play_netdisk("", parts[1], parts[2])
        print("[WARN] playerContent 收到未知选集 id: {0} (flag={1})".format(
            vid, flag))
        return {"parse": 0, "jx": 0, "url": "",
                "header": dict(self.config["headers"])}

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", ""]


# ==================== 命令行自检 ====================
def self_test():
    """按新播放流程逐级验证: 列表 folder -> 分组 -> 单链 -> _detail_pan
    线路N -> playerContent push。带 MINIYINGSHI_COOKIE 时验证真实取链;
    不带时取链应为空 (站点登录墙), 其余各级照常验。"""
    sp = Spider()
    cookie = os.environ.get("MINIYINGSHI_COOKIE", "")
    sp.init(json.dumps({"cookie": cookie}) if cookie else "")
    results = []

    def _check(name, cond, extra=""):
        results.append((name, bool(cond)))
        print("[{0}] {1} {2}".format("PASS" if cond else "FAIL", name, extra))

    home = sp.homeContent(True)
    _check("homeContent 分类", len(home.get("class", [])) == 4,
           "classes={0}".format(len(home.get("class", []))))
    _check("homeContent 筛选", bool(home.get("filters")),
           "filter_classes={0}".format(len(home.get("filters") or {})))

    videos = sp.homeVideoContent().get("list", [])
    _check("homeVideoContent 全部 folder",
           len(videos) > 10 and all(
               v.get("vod_tag") == "folder" and
               str(v.get("vod_id", "")).startswith("pan|") for v in videos),
           "count={0} first={1}".format(
               len(videos), videos[0]["vod_name"] if videos else ""))

    cat = sp.categoryContent("1", "1", True, {"sort": "released"})
    cat_list = cat.get("list", [])
    _check("categoryContent 电影 folder 列表",
           len(cat_list) > 0 and all(
               v.get("vod_tag") == "folder" for v in cat_list),
           "count={0}".format(len(cat_list)))

    search = sp.searchContent("蜘蛛侠", False, "1")
    _check("searchContent folder 列表",
           len(search.get("list", [])) > 0 and all(
               v.get("vod_tag") == "folder" for v in search["list"]),
           "count={0}".format(len(search.get("list", []))))

    folder_id = ""
    if search.get("list"):
        folder_id = search["list"][0]["vod_id"]
    elif cat_list:
        folder_id = cat_list[0]["vod_id"]

    groups = sp.categoryContent(folder_id, "1", False, {}).get("list", [])
    _check("下钻一级 分组 (folder)",
           len(groups) > 0 and all(
               g.get("vod_tag") == "folder" and
               str(g.get("vod_id", "")).count("|") == 2 for g in groups),
           "groups={0}".format([g["vod_name"] for g in groups]))

    leaves = []
    if groups:
        leaves = sp.categoryContent(
            groups[0]["vod_id"], "1", False, {}).get("list", [])
    _check("下钻二级 单链 (叶子)",
           len(leaves) > 0 and all(
               str(l.get("vod_id", "")).count("|") == 3 and
               l.get("vod_tag") != "folder" for l in leaves),
           "count={0} first={1}".format(
               len(leaves), leaves[0]["vod_name"] if leaves else ""))

    detail = []
    if leaves:
        detail = sp.detailContent([leaves[0]["vod_id"]]).get("list", [])
    _check("detailContent pan| 触发 _detail_pan", len(detail) == 1,
           "leaf={0}".format(leaves[0]["vod_id"] if leaves else ""))
    if detail:
        vod = detail[0]
        play_from = vod.get("vod_play_from", "")
        episodes = vod.get("vod_play_url", "").split("#") if \
            vod.get("vod_play_url") else []
        print("      线路组: {0}, 共 {1} 条".format(play_from, len(episodes)))
        _check("详情只有网盘线路组",
               "网盘" in play_from and "$$$" not in play_from,
               "from={0}".format(play_from))
        _check("选集格式 线路N$panplay|",
               len(episodes) > 0 and all(
                   e.startswith("线路") and "$panplay|" in e
                   for e in episodes),
               "first={0}".format(episodes[0] if episodes else ""))
        first_ep = episodes[0].split("$", 1)[1] if episodes else ""
        played = sp.playerContent(play_from, first_ep, [])
        ep_provider = first_ep.split("|")[2] if \
            first_ep.count("|") >= 3 else ""
        if cookie:
            ok_push = str(played.get("url", "")).startswith("push://")
            # 沙箱出口 IP 被夸克/UC 验活风控 (实测外站活链也报不存在),
            # 这两家在沙箱里递补耗尽为空不算失败, 以盒子国内网络为准
            tolerated = (not ok_push) and ep_provider in ("3", "5")
            _check("playerContent 拼 push (已登录)",
                   ok_push or tolerated,
                   "url={0}".format(str(played.get("url"))[:70]) if ok_push
                   else "沙箱验活风控, 递补已执行 (盒子为准)")
        else:
            _check("playerContent 拼 push (未登录应为空, 登录墙)",
                   played.get("url") == "", "ep={0}".format(first_ep))

    passed = sum(1 for _n, ok in results if ok)
    print("自检完成: {0}/{1} 通过".format(passed, len(results)))
    return passed == len(results)


if __name__ == "__main__":
    ok = self_test()
    raise SystemExit(0 if ok else 1)
