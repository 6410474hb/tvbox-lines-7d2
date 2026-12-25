# GetAV TVBox 爬虫 [v9-1223]（OK 规范）
# v9: 真机 v8 诊断卡 me/ws/co/live/net 全 403，JS 版同 headers
# 同镜像真机正常。差异只在传输层：JS 走宿主 http（Java OkHttp），
# py 走 requests/urllib（Python TLS 指纹），站点 CF 在真机网络
# 拦 Python 指纹（本地出口信誉不同，Python 能通、不能复现）。
# 查证：父类 base.spider.Spider.fetch 只是 requests.get 包装
# （签名 fetch(url, headers, cookies, params, timeout, verify,
# stream, allow_redirects) -> requests.Response），换它不换指纹；
# 真正的宿主传输是 FongMi 宿主注入的 self.net.req(url,
# {headers, timeout(ms), buffer}) -> {code, content, headers,
# contentType, error}（Java OkHttp，与 JS 同指纹）。v9 传输顺序：
# self.net（有则优先）-> 父类 fetch -> requests -> urllib，
# 全部防御式探测、返回形状归一化；诊断卡标明每镜像传输与状态。
# 这是真机待验的探测式实现：宿主是否注入 net、net.req 是否真走
# Java 层，只能真机确认。
# v8: 真机 v7 分类仍空、JS 版 [ok-1223] 正常。同 API 同镜像，
# 差异在 py 侧：v7 首镜像失败后走 ThreadPoolExecutor 并发竞速，
# 且 requests 抛异常时直接吞成 status=0、不回落 urllib；竞速
# as_completed 超时还会落入串行重跑一遍，叠加超时被宿主掐掉
# 只剩空列表。v8 与 JS 版对齐：串行 me/ws/co/live/net、单镜像
# 6 秒、去掉竞速；requests 失败回落 urllib 再试一次；全镜像
# 失败时返回带各镜像状态/异常摘要的占位卡，不再空列表。
# v7: 官方发布页 getav.info 现行入口为 getav.net 主站 +
# me/live/co/ws 备用（top 已不在官方清单且本地连接失败，
# ws 为新增备用、API 实测同库）。
# 站点 getav.co/zh（镜像 getav.me/co/live/ws/net 同库），接口为站内
# JSON API：/api/movies 列表、/api/search 搜索、/api/genres 题材、
# /api/movies/{番号小写} 详情（含 videoSources 各档直链与 magnets）。
# 纯 TVBox/OK 规范：base.spider.Spider + requests/urllib +
# getProxyUrl/localProxy，不依赖宿主私有接口，零配置可用。
# 门控（实测）：页面与封面/播放 CDN 对 okhttp UA 返回 403，
# 浏览器 UA 200；播放需 Referer 为 getav 域，带错 Referer 403。
# 故封面带 @User-Agent=Mozilla/5.0 后缀（无空格，实测可过），
# 播放 header 带浏览器 UA + Referer；另设「代理」线经 localProxy
# 回源改写 playlist/key/分片，绕开播放器 header 传递问题。
import gzip
import json
import re
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qsl, quote, unquote, urljoin

try:
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
except Exception:
    requests = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def getProxyUrl(self, *args, **kwargs):
                return ""

VERSION = "v9-1223"
# 官方发布页 getav.info（2026-12-23 实测）：net 主站，
# me/live/co/ws 备用。排序与真机已验证可用的 JS 版
# [ok-1223] 完全一致 me/ws/co/live/net（net 本地被 CF 拦
# 垫底，top 已死删）。
HOSTS = ["https://getav.me", "https://getav.ws", "https://getav.co",
         "https://getav.live", "https://getav.net"]
STATIC = "https://static.worldstatic.com"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
PIC_UA = "Mozilla/5.0"
TIMEOUT = 6
PAGE_SIZE = 30
# 索引实体详情分页：服务端 limit 上限 100（实测传更大仍回 100），
# 作品集按 page 并发拉齐，上限 1000 部（用户真机反馈：100 太少、
# 拉 2000 详情变慢；JUR 895 部仍全量，超大实体只列前 1000 并
# 在备注写明）。200 集拆线，避免单线数千集压垮宿主选集渲染；
# 完整结果进程内缓存。
ENTITY_PAGE_SIZE = 100
ENTITY_MAX = 1000
ENTITY_LINE_SIZE = 200
ENTITY_WORKERS = 12
ENTITY_DEADLINE = 25

# 分类: tid -> (名称, 固定查询参数)。按原站导航（2026-12-21 截图）：
# 最新/片库（有码/无码/AI去码/字幕/4K）+ 热门/新片上市；
# 字幕默认精校（subtitleType=refined），筛选可切全部/机翻；
# AI去码 = source=uc（有 AI 去码版的片，9342 条，旧版误名无码流出）。
CATEGORIES = [
    ("latest", "最新", {"sortBy": "newest"}),
    ("popular", "热门", {"sortBy": "popular"}),
    ("new-releases", "新片上市", {"sortBy": "releaseDate"}),
    ("censored", "有码", {"category": "censored"}),
    ("uncensored", "无码", {"category": "uncensored"}),
    ("ai-uc", "AI去码", {"source": "uc"}),
    ("subtitle", "字幕", {"category": "subtitle",
                           "subtitleType": "refined"}),
    ("4k", "4K", {"category": "4k"}),
    ("genres", "题材", {}),
]
# 探索索引分类: tid -> (名称, API 端点, 列表键)
# 列表为实体卡片，点开详情是该实体作品集（集=作品，点击取最高画质档）。
ENTITY_CATEGORIES = [
    ("stars", "演员", "stars", "stars"),
    ("studios", "片商", "studios", "studios"),
    ("publishers", "发行商", "publishers", "publishers"),
    ("series", "系列", "series", "series"),
    ("codes", "番号", "codes", "codes"),
    ("directors", "导演", "directors", "directors"),
]
GENRE_GROUPS = [("body", "身材外貌"), ("role", "角色身份"),
                ("story", "剧情设定"), ("action", "玩法动作"),
                ("style", "风格类型"), ("format", "形式规格"),
                ("other", "其他")]
SUBTITLE_TYPES = [("refined", "精校字幕"), ("", "全部字幕"),
                  ("machine", "机翻字幕")]
SORTS = [("releaseDate", "发布日"), ("popular", "热门"),
         ("views", "播放量"), ("likes", "点赞"),
         ("rating", "评分"), ("newest", "最新入库"),
         ("duration", "时长")]
# 选集画质序（用户 2026-12-21 指定）：4K、1080P、720P、480P、240P
TIER_ORDER = [2160, 1080, 720, 480, 240]
VERSION_NAMES = {"raw": "正片", "uc-u": "无码", "uc-ltx": "无码LTX",
                 "uc-uc": "无码UC", "cn": "中字"}


def _clean(text):
    return re.sub(r"[$#\r\n]+", " ", str(text or "")).strip()


class Spider(BaseSpider):
    def __init__(self):
        # 先走父类构造：FongMi/VodPlus 宿主在父类 __init__ 里
        # 注入 self.net/self.local 等宿主对象，不调会拿不到 net
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = HOSTS[0]
        self._genres = None
        self._entity_cache = {}
        self._api_errors = []

    def getName(self):
        return "GetAV"

    def init(self, extend=""):
        return None

    # ---------- 网络层 ----------
    def _headers(self, host=None):
        return {"User-Agent": UA,
                "Referer": (host or self.host) + "/zh",
                "Accept": "application/json,text/plain,*/*"}

    @staticmethod
    def _norm_body(content):
        """宿主传输返回体归一化为 bytes：str/bytes/bytearray/
        int 列表（buffer=1）都认，其余转 str。"""
        if content is None:
            return b""
        if isinstance(content, bytes):
            return content
        if isinstance(content, bytearray):
            return bytes(content)
        if isinstance(content, (list, tuple)):
            try:
                return bytes(int(x) & 0xFF for x in content)
            except Exception:
                pass
        return str(content).encode("utf-8", "replace")

    def _net_raw(self, url, headers, budget):
        """宿主 net.req（FongMi/VodPlus 注入，Java OkHttp，
        与 JS 版同指纹）。返回 (status, body, ctype)，
        net 不存在返回 None，异常向上抛由调用方记录。"""
        net = getattr(self, "net", None)
        req = getattr(net, "req", None)
        if not callable(req):
            return None
        resp = req(url, {"headers": headers,
                         "timeout": int(max(1.0, budget) * 1000),
                         "buffer": 0})
        if isinstance(resp, dict):
            if resp.get("error"):
                raise RuntimeError(str(resp.get("error"))[:60])
            return (int(resp.get("code") or resp.get("status") or 0),
                    self._norm_body(resp.get("content")),
                    str(resp.get("contentType") or ""))
        # 非 dict 形状防御：对象属性 / 裸 str/bytes
        status = int(getattr(resp, "status_code", 0)
                     or getattr(resp, "status", 0)
                     or getattr(resp, "code", 0) or 0)
        body = getattr(resp, "content", None)
        if body is None:
            body = getattr(resp, "text", resp)
        return status, self._norm_body(body), ""

    def _fetch_raw(self, url, headers, budget):
        """父类 fetch：已查证标准 base.spider 里只是 requests.get
        包装（不换指纹），但个别宿主可能覆写为 Java 传输，
        故排在 net 之后、裸 requests 之前试。父类无 fetch
        返回 None。"""
        fetch = getattr(BaseSpider, "fetch", None)
        if not callable(fetch):
            return None
        r = fetch(self, url, headers=headers, timeout=budget,
                  verify=False)
        if isinstance(r, dict):
            if r.get("error"):
                raise RuntimeError(str(r.get("error"))[:60])
            return (int(r.get("code") or r.get("status") or 0),
                    self._norm_body(r.get("content")),
                    str(r.get("contentType") or ""))
        status = int(getattr(r, "status_code", 0)
                     or getattr(r, "status", 0)
                     or getattr(r, "code", 0) or 0)
        body = getattr(r, "content", None)
        if body is None:
            body = getattr(r, "text", r)
        ctype = ""
        try:
            ctype = r.headers.get("Content-Type", "")
        except Exception:
            pass
        return status, self._norm_body(body), ctype

    def _raw_diag(self, url, headers=None, timeout=TIMEOUT):
        """GET 原始字节，返回 (status, body, ctype, err)。
        传输顺序 net（宿主 Java，与 JS 同指纹）-> 父类 fetch
        -> requests -> urllib；非 200/异常继续下一传输，
        单镜像总预算封顶。err 记录每传输结果
        （如 net:403/fetch:403/requests:403/urllib:403 或
        net:0(RuntimeError)），供失败占位卡显形。"""
        headers = headers or self._headers()
        attempts = []
        deadline = time.time() + timeout
        transports = ["net", "fetch"]
        if requests is not None:
            transports.append("requests")
        transports.append("urllib")
        last = (0, b"", "")
        for idx, name in enumerate(transports):
            budget = deadline - time.time()
            if budget < 0.8:
                break
            # 首个可用传输别吃光预算，给回落留时间
            if idx == 0 and len(transports) > 1:
                budget = min(budget, max(2.0, timeout * 0.65))
            try:
                if name == "net":
                    got = self._net_raw(url, headers, budget)
                    if got is None:
                        continue
                    status, body, ctype = got
                elif name == "fetch":
                    got = self._fetch_raw(url, headers, budget)
                    if got is None:
                        continue
                    status, body, ctype = got
                elif name == "requests":
                    r = requests.get(url, headers=headers,
                                     timeout=budget, verify=False)
                    status, body = r.status_code, r.content
                    ctype = r.headers.get("Content-Type", "")
                else:
                    # urllib 必须带 gzip 头: 不带时服务端回
                    # identity 分块流, 实测 IncompleteRead 截断
                    uheaders = dict(headers)
                    uheaders.setdefault("Accept-Encoding", "gzip")
                    req = urllib.request.Request(url,
                                                 headers=uheaders)
                    ctx = ssl._create_unverified_context()
                    with urllib.request.urlopen(
                            req, timeout=budget, context=ctx) as resp:
                        body = resp.read()
                        if resp.headers.get(
                                "Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                        status = resp.status
                        ctype = resp.headers.get("Content-Type", "")
            except urllib.error.HTTPError as e:
                try:
                    status, body = e.code, e.read()
                    ctype = (e.headers.get("Content-Type", "")
                             if e.headers else "")
                except Exception:
                    status, body, ctype = e.code, b"", ""
            except Exception as e:
                attempts.append("%s:0(%s)"
                                % (name, type(e).__name__))
                continue
            attempts.append("%s:%s" % (name, status))
            last = (status, body, ctype)
            if status == 200 and body:
                return status, body, ctype, "/".join(attempts)
            if status == 404:
                # 站点已应答且资源不存在，换传输不会变
                return status, body, ctype, "/".join(attempts)
        return last[0], last[1], last[2], "/".join(attempts)

    def _raw(self, url, headers=None, timeout=TIMEOUT):
        status, body, ctype, _ = self._raw_diag(url, headers, timeout)
        return status, body, ctype

    def _api_host(self, host, path):
        """指定域名 GET JSON API，成功返回 (data, 200)，
        失败返回 (None, status) 并把状态/异常记入
        self._api_errors 供占位卡显形。"""
        status, body, _, err = self._raw_diag(host + path,
                                              self._headers(host))
        tag = host.split("//")[-1].replace("getav.", "")
        if status != 200 or not body:
            self._api_errors.append(
                "%s:%s" % (tag, err) if err
                else "%s:%s" % (tag, status))
            return None, status
        try:
            data = json.loads(body.decode("utf-8", "replace"))
        except Exception as e:
            self._api_errors.append(
                "%s:200(%s)" % (tag, type(e).__name__))
            return None, status
        if isinstance(data, dict) and data.get("success"):
            return data.get("data"), 200
        self._api_errors.append("%s:200(success=false)" % tag)
        return None, status

    def _api(self, path):
        """GET JSON API：与真机已验证的 JS 版一致，串行镜像
        me/ws/co/live/net（记住的可用镜像优先），单镜像 6 秒。
        v7 的线程竞速在真机分类仍空且错误被吞，v8 去掉。"""
        self._api_errors = []
        hosts = [self.host] + [h for h in HOSTS if h != self.host]
        for host in hosts:
            data, status = self._api_host(host, path)
            if data is not None:
                self.host = host
                return data
            if status == 404:
                return None
        return None

    def _diag_card(self):
        """全镜像失败占位卡：标题带各镜像状态/异常摘要，
        截图即可定位，不再空列表。点击走 detail 安全返回。"""
        summary = " ".join(self._api_errors) or "no-response"
        return {"vod_id": "__diag__",
                "vod_name": "GetAV 请求失败 [%s] %s"
                            % (VERSION, summary),
                "vod_pic": "",
                "vod_remarks": "截图此卡反馈"}

    def _list_or_diag(self, data, pg):
        result = self._list_result(data, pg)
        if data is None and not result["list"]:
            result["list"] = [self._diag_card()]
            result["total"] = 1
        return result

    @staticmethod
    def _qs(params):
        return "&".join("%s=%s" % (k, quote(str(v), safe=""))
                        for k, v in params.items()
                        if v not in ("", None))

    # ---------- 列表 ----------
    def _pic(self, movie):
        img = movie.get("localImg") or movie.get("img") \
            or movie.get("posterUrl") or ""
        img = str(img).strip()
        if not img:
            return ""
        if img.startswith("//"):
            img = "https:" + img
        elif img.startswith("/"):
            img = STATIC + img
        return img + "@User-Agent=" + PIC_UA

    def _card(self, movie):
        title = _clean(movie.get("title"))
        code = str(movie.get("id") or "")
        if code and not title.upper().startswith(code.upper()):
            title = code + " " + title
        remarks = []
        date = str(movie.get("date") or "")[:10]
        if date:
            remarks.append(date)
        dur = str(movie.get("durationFormatted") or "")
        if dur:
            remarks.append(dur.split(".")[0])
        if movie.get("views"):
            remarks.append("▶%s" % movie["views"])
        return {"vod_id": code, "vod_name": title[:120],
                "vod_pic": self._pic(movie),
                "vod_remarks": " ".join(remarks)}

    def _list_result(self, data, pg):
        if not isinstance(data, dict):
            return {"list": [], "page": pg, "pagecount": pg,
                    "limit": PAGE_SIZE, "total": 0}
        movies = data.get("movies") or []
        return {"list": [self._card(m) for m in movies if m.get("id")],
                "page": int(data.get("page") or pg),
                "pagecount": int(data.get("totalPages") or pg),
                "limit": int(data.get("limit") or PAGE_SIZE),
                "total": int(data.get("total") or len(movies))}

    def _all_genres(self):
        """全量题材（API 实测 429-433 个），进程内缓存。"""
        if self._genres is None:
            self._genres = []
            data = self._api("/api/genres?limit=500")
            if isinstance(data, dict):
                for g in data.get("genres") or []:
                    name = g.get("originalName") or g.get("name")
                    if g.get("id") and name:
                        self._genres.append({
                            "id": str(g["id"]), "name": str(name),
                            "group": str(g.get("group") or "other"),
                            "count": int(g.get("movieCount") or 0)})
                self._genres.sort(key=lambda x: -x["count"])
        return self._genres

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name, _ in CATEGORIES]
        classes += [{"type_id": tid, "type_name": name}
                    for tid, name, _, _ in ENTITY_CATEGORIES]
        result = {"class": classes}
        if filter:
            filters = {}
            sort_filter = {"key": "sort", "name": "排序",
                           "value": [{"n": n, "v": v}
                                     for v, n in SORTS]}
            year_filter = {"key": "year", "name": "年份",
                           "value": [{"n": "全部", "v": ""}] +
                                    [{"n": str(y), "v": str(y)}
                                     for y in range(2027, 2014, -1)]}
            genres = self._all_genres()
            # 主分类题材筛选取热门前 48（参考版同口径）
            genre_filter = None
            if genres:
                genre_filter = {
                    "key": "genre", "name": "题材",
                    "value": [{"n": "全部", "v": ""}] +
                             [{"n": g["name"], "v": g["id"]}
                              for g in genres[:48]]}
            subtitle_filter = {
                "key": "subtitleType", "name": "字幕档",
                "value": [{"n": n, "v": v}
                          for v, n in SUBTITLE_TYPES]}
            for tid, _, _ in CATEGORIES:
                if tid == "genres":
                    # 题材分类：全量按组拆成 7 个筛选，每组选一，
                    # 多组组合经 genres=id1,id2 多选（API 实测交集）
                    items = [sort_filter]
                    for group, gname in GENRE_GROUPS:
                        values = [g for g in genres
                                  if g["group"] == group]
                        if values:
                            items.append({
                                "key": "genre_" + group,
                                "name": gname,
                                "value": [{"n": "全部", "v": ""}] +
                                         [{"n": g["name"],
                                           "v": g["id"]}
                                          for g in values]})
                    items.append(year_filter)
                    filters[tid] = items
                    continue
                items = [sort_filter, year_filter]
                if genre_filter:
                    items.insert(1, genre_filter)
                if tid == "subtitle":
                    items.insert(0, subtitle_filter)
                filters[tid] = items
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        data = self._api("/api/movies?" + self._qs(
            {"page": 1, "limit": PAGE_SIZE, "sortBy": "newest"}))
        return {"list": self._list_result(data, 1)["list"]}

    def _entity_card(self, ep, item):
        name = _clean(item.get("originalName") or item.get("name")
                      or item.get("id"))
        pic = ""
        avatar = item.get("localAvatar") or item.get("avatar") or ""
        if avatar:
            pic = self._pic({"localImg": avatar})
        else:
            for movie in item.get("recentMovies") or []:
                if isinstance(movie, dict) and movie.get("localImg"):
                    pic = self._pic(movie)
                    break
        remarks = ""
        if item.get("movieCount"):
            remarks = "%s 部" % item["movieCount"]
        return {"vod_id": "ent:%s:%s" % (ep, item.get("id")),
                "vod_name": name[:120], "vod_pic": pic,
                "vod_remarks": remarks}

    def _entity_list(self, tid, pg):
        for cat_id, _, ep, key in ENTITY_CATEGORIES:
            if cat_id != tid:
                continue
            data = self._api("/api/%s?" % ep + self._qs(
                {"page": pg, "limit": PAGE_SIZE}))
            if not isinstance(data, dict):
                break
            items = data.get(key) or []
            pag = data.get("pagination") or {}
            total = int(pag.get("total") or data.get("total")
                        or len(items))
            pagecount = int(pag.get("totalPages")
                            or data.get("totalPages") or pg)
            return {"list": [self._entity_card(ep, it)
                             for it in items if it.get("id")],
                    "page": pg, "pagecount": pagecount,
                    "limit": PAGE_SIZE, "total": total}
        return {"list": [], "page": pg, "pagecount": pg,
                "limit": PAGE_SIZE, "total": 0}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = max(int(pg), 1)
        except Exception:
            pg = 1
        if tid in [c[0] for c in ENTITY_CATEGORIES]:
            return self._entity_list(tid, pg)
        params = {"page": pg, "limit": PAGE_SIZE}
        for cat_id, _, fixed in CATEGORIES:
            if cat_id == tid:
                params.update(fixed)
                break
        ext = extend if isinstance(extend, dict) else {}
        if ext.get("sort"):
            params["sortBy"] = ext["sort"]
        if ext.get("genre"):
            params["genre"] = ext["genre"]
        # 题材分类多组组合：genres=id1,id2（API 实测）
        picked = [str(ext["genre_" + group])
                  for group, _ in GENRE_GROUPS
                  if ext.get("genre_" + group)]
        if picked:
            params.pop("genre", None)
            params["genres"] = ",".join(picked)
        if ext.get("year"):
            params["year"] = ext["year"]
        if "subtitleType" in ext:
            if ext["subtitleType"]:
                params["subtitleType"] = ext["subtitleType"]
            else:
                params.pop("subtitleType", None)
        data = self._api("/api/movies?" + self._qs(params))
        return self._list_or_diag(data, pg)

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = max(int(pg), 1)
        except Exception:
            pg = 1
        data = self._api("/api/search?" + self._qs(
            {"q": key, "page": pg, "limit": PAGE_SIZE}))
        return self._list_or_diag(data, pg)

    # ---------- 详情与播放 ----------
    @staticmethod
    def _abs(u):
        u = str(u or "").strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return STATIC + u
        return u

    @staticmethod
    def _m3u8_suffix(u):
        u = str(u or "")
        if re.search(r"\.m3u8(?:[?#]|$)", u, re.I):
            return u
        i = len(u)
        for ch in ("?", "#"):
            pos = u.find(ch)
            if pos != -1 and pos < i:
                i = pos
        path, rest = u[:i], u[i:]
        if re.search(r"\.txt$", path, re.I):
            path = re.sub(r"\.txt$", ".m3u8", path, flags=re.I)
        else:
            path = path + ".m3u8"
        return path + rest

    def _proxy_url(self, target):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return ""
        sep = "&" if "?" in base else "?"
        return base + sep + "type=play&url=" + quote(target, safe="")

    def _entity_page(self, ep, entity_id, page, host=None):
        path = "/api/%s/%s?" % (ep, quote(entity_id, safe="")) + \
            self._qs({"page": page, "limit": ENTITY_PAGE_SIZE})
        if host:
            return self._api_host(host, path)[0]
        return self._api(path)

    def _entity_detail(self, ep, entity_id):
        """索引实体详情：作品集形态，集=作品，点击经
        playerContent 现取该片最高画质档直链。

        服务端单页上限 100 部，按 pagination.totalPages 并发拉页，
        上限 ENTITY_MAX=1000 部（JUR 895 部=9 页全量；MOODYZ
        6220 部只拉前 10 页，备注写明共 N 部已列前 1000）；
        >200 部按 200 集拆线（作品1-200/201-400…），单线数千集
        宿主选集渲染风险大。某页拉取失败时降级展示已拉到的，
        不整页报错，备注写明已列数；完整结果进程内缓存，
        二次打开免拉页。
        """
        cache_key = (ep, entity_id)
        cached = self._entity_cache.get(cache_key)
        if cached:
            return {"list": [dict(cached)]}
        data = self._entity_page(ep, entity_id, 1)
        if not isinstance(data, dict):
            return {"list": []}
        pag = data.get("pagination") or {}
        try:
            total = int(data.get("movieCount") or pag.get("total") or 0)
        except Exception:
            total = 0
        try:
            total_pages = int(pag.get("totalPages") or 1)
        except Exception:
            total_pages = 1
        # 上限 1000 部 = 最多拉 10 页；总数未知时同样封顶 10 页
        max_pages = max(1, ENTITY_MAX // ENTITY_PAGE_SIZE)
        want_pages = min(total_pages, max_pages)
        pages = {1: data}
        if want_pages > 1:
            host = self.host
            deadline = time.time() + ENTITY_DEADLINE
            rest = list(range(2, want_pages + 1))
            try:
                from concurrent.futures import ThreadPoolExecutor, \
                    as_completed
                pool = ThreadPoolExecutor(
                    max_workers=min(ENTITY_WORKERS, len(rest)))
                try:
                    futures = {pool.submit(self._entity_page, ep,
                                           entity_id, pg, host): pg
                               for pg in rest}
                    for fut in as_completed(
                            futures,
                            timeout=max(deadline - time.time(), 0.1)):
                        pg = futures[fut]
                        try:
                            page_data = fut.result()
                        except Exception:
                            page_data = None
                        if isinstance(page_data, dict):
                            pages[pg] = page_data
                except Exception:
                    pass
                finally:
                    try:
                        pool.shutdown(wait=False, cancel_futures=True)
                    except TypeError:
                        pool.shutdown(wait=False)
            except Exception:
                pass
            # 并发未拿到的页逐个重试一次（走镜像兜底），
            # 仍失败就降级，不拖死详情
            for pg in rest:
                if pg in pages or time.time() > deadline:
                    continue
                page_data = self._entity_page(ep, entity_id, pg)
                if isinstance(page_data, dict):
                    pages[pg] = page_data
        movies, seen = [], set()
        for pg in sorted(pages):
            for movie in pages[pg].get("movies") or []:
                if not isinstance(movie, dict) or not movie.get("id"):
                    continue
                mid = str(movie["id"])
                if mid in seen:
                    continue
                seen.add(mid)
                movies.append(movie)
        movies = movies[:ENTITY_MAX]
        name = _clean(data.get("originalName") or data.get("name")
                      or entity_id)
        episodes = ["%s$entmovie|%s" % (
            _clean(movie.get("id")),
            quote(str(movie["id"]), safe="")) for movie in movies]
        play_from, play_url = [], []
        if len(episodes) <= ENTITY_LINE_SIZE:
            play_from, play_url = ["作品"], ["#".join(episodes)]
        else:
            for i in range(0, len(episodes), ENTITY_LINE_SIZE):
                chunk = episodes[i:i + ENTITY_LINE_SIZE]
                play_from.append("作品%d-%d" % (i + 1, i + len(chunk)))
                play_url.append("#".join(chunk))
        pic = ""
        if data.get("localAvatar") or data.get("avatar"):
            pic = self._pic({"localImg": data.get("localAvatar")
                             or data.get("avatar")})
        elif movies:
            pic = self._pic(movies[0])
        if not total:
            total = len(movies)
        remarks = "[%s] 共 %d 部" % (VERSION, total)
        if total > ENTITY_MAX and len(movies) >= ENTITY_MAX:
            remarks += "（已列前 %d 部，上限%d，更多用搜索）" \
                % (len(movies), ENTITY_MAX)
        elif len(movies) < min(total, ENTITY_MAX):
            remarks += "（已列 %d 部，部分分页拉取失败，重开重试）" \
                % len(movies)
        vod = {"vod_id": "ent:%s:%s" % (ep, entity_id),
               "vod_name": name[:120], "vod_pic": pic,
               "vod_remarks": remarks,
               "vod_content": _clean(data.get("description")),
               "vod_play_from": "$$$".join(play_from),
               "vod_play_url": "$$$".join(play_url)}
        if len(pages) >= want_pages \
                and len(movies) >= min(total, ENTITY_MAX):
            if len(self._entity_cache) > 20:
                self._entity_cache.clear()
            self._entity_cache[cache_key] = vod
        return {"list": [dict(vod)]}

    def detailContent(self, ids):
        code = str(ids[0] if isinstance(ids, (list, tuple)) else ids)
        if code == "__diag__":
            summary = " ".join(self._api_errors) or "no-response"
            return {"list": [{
                "vod_id": "__diag__",
                "vod_name": "GetAV 请求失败 [%s]" % VERSION,
                "vod_pic": "", "vod_remarks": summary,
                "vod_content": "各镜像状态/异常: " + summary
                               + "。截图此页反馈。",
                "vod_play_from": "诊断",
                "vod_play_url": "无播放$diag|none"}]}
        if code.startswith("ent:"):
            parts = code.split(":", 2)
            if len(parts) == 3:
                return self._entity_detail(parts[1], parts[2])
            return {"list": []}
        data = self._api("/api/movies/" + quote(code.lower(), safe=""))
        if not isinstance(data, dict):
            return {"list": []}
        # 按版本分组各档直链: raw 正片 / uc-* 无码 / cn 中字
        groups = {}
        for vs in data.get("videoSources") or []:
            if not isinstance(vs, dict):
                continue
            typ = str(vs.get("type") or "").lower()
            m = re.match(r"(.+?)_(240|480|720|1080)p$", typ)
            if m:
                version, tier = m.group(1), int(m.group(2))
            elif typ.endswith("_4k"):
                version, tier = typ[:-3], 2160
            else:
                continue
            url = self._abs(vs.get("url"))
            if url:
                groups.setdefault(version, {}).setdefault(tier, url)
        # 兜底: localM3u8Path 系列字段（列表项有，详情偶有）
        for field, version, tier in (
                ("localM3u8Path", "raw", 1080),
                ("localM3u8PathUc", "uc-u", 720),
                ("localM3u8PathCn", "cn", 720),
                ("localM3u8Path4k", "raw", 2160)):
            if data.get(field):
                groups.setdefault(version, {}).setdefault(
                    tier, self._abs(data[field]))

        def tier_label(tier):
            return "4K" if tier == 2160 else "%dP" % tier

        def sorted_tiers(tiers):
            return sorted(tiers, key=lambda t: TIER_ORDER.index(t)
                          if t in TIER_ORDER else 99)

        # 线路序（用户 2026-12-21 改定）：无码、正片、预览、
        # 代理、磁力；缺哪条跳过、相对序不变。无码变体多条
        # 保持其内部序（按版本名）整体排最前；中字等其它版本
        # 紧随正片之后、预览之前。
        uc_versions = sorted(v for v in groups
                             if v.startswith("uc-"))
        rest_versions = sorted(
            (v for v in groups if v not in uc_versions),
            key=lambda v: (v != "raw", v))
        versions = uc_versions + rest_versions

        def version_line(version):
            tiers = groups[version]
            episodes = ["%s$play|%s" % (tier_label(t),
                                        quote(tiers[t], safe=""))
                        for t in sorted_tiers(tiers)]
            return episodes

        play_from, play_url = [], []
        # 无码（变体整体在前），随后正片及中字等其它版本
        for version in versions:
            episodes = version_line(version)
            if episodes:
                play_from.append(VERSION_NAMES.get(version, version))
                play_url.append("#".join(episodes))
        # 预览
        preview = data.get("previewVideoUrl") \
            or data.get("previewVideoUrlUc")
        if preview:
            play_from.append("预览")
            play_url.append("预览$play|%s" % quote(
                self._abs(preview), safe=""))
        # 代理线: 每版本最高可用档经 localProxy 回源，
        # 集序同线路序（无码在前、正片在后）
        proxy_eps = []
        for version in versions:
            tiers = groups[version]
            tier = sorted_tiers(tiers)[0]
            proxy_eps.append("%s%s$proxy|%s" % (
                VERSION_NAMES.get(version, version), tier_label(tier),
                quote(tiers[tier], safe="")))
        if proxy_eps:
            play_from.append("代理")
            play_url.append("#".join(proxy_eps))
        # 磁力
        magnets = [m for m in (data.get("magnets") or [])
                   if isinstance(m, dict) and m.get("link")]
        if magnets:
            episodes = []
            for m in magnets[:20]:
                label = _clean(m.get("size") or "磁力")
                if m.get("hasSubtitle"):
                    label += "·字幕"
                episodes.append("%s$magnet|%s" % (
                    label, quote(str(m["link"]), safe="")))
            play_from.append("磁力")
            play_url.append("#".join(episodes))

        stars = [str(s.get("shareName") or s.get("name") or "")
                 for s in (data.get("stars") or [])
                 if isinstance(s, dict)]
        genres = [str(g.get("name") or "")
                  for g in (data.get("genres") or [])
                  if isinstance(g, dict)]
        director = (data.get("director") or {}).get("name") or ""
        publisher = (data.get("publisher") or {}).get("name") or ""
        date = str(data.get("date") or "")[:10]
        remarks = "[%s]" % VERSION
        if data.get("rating"):
            remarks += " ★%s" % data["rating"]
        dur = str(data.get("durationFormatted") or "")
        if dur:
            remarks += " " + dur.split(".")[0]
        if data.get("views"):
            remarks += " ▶%s" % data["views"]
        if data.get("likes"):
            remarks += " ♥%s" % data["likes"]
        vod = {
            "vod_id": str(data.get("id") or code),
            "vod_name": _clean(data.get("title"))[:120],
            "vod_pic": self._pic(data),
            "vod_remarks": remarks,
            "vod_year": date[:4],
            "vod_area": publisher,
            "vod_actor": ",".join([s for s in stars if s]),
            "vod_director": director,
            "vod_content": _clean(data.get("plot")
                                  or data.get("description")),
            "type_name": ",".join([g for g in genres if g]),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        header = {"User-Agent": UA, "Referer": self.host + "/"}
        if raw.startswith("diag|"):
            return {"parse": 0, "url": "", "header": header,
                    "msg": "GetAV 请求失败，截图诊断卡反馈"}
        if raw.startswith("entmovie|"):
            # 索引作品集点击：现取详情，按画质序取最高可用档
            # （4K>1080>720>480>240；同档无码优先于正片，
            # 与详情线路序一致）
            code = unquote(raw[9:])
            data = self._api("/api/movies/"
                             + quote(code.lower(), safe=""))
            best = ""
            if isinstance(data, dict):
                tiers = {}
                for vs in data.get("videoSources") or []:
                    if not isinstance(vs, dict) or not vs.get("url"):
                        continue
                    typ = str(vs.get("type") or "").lower()
                    m = re.match(r"(.+?)_(240|480|720|1080)p$", typ)
                    if m:
                        version, tier = m.group(1), int(m.group(2))
                    elif typ.endswith("_4k"):
                        version, tier = typ[:-3], 2160
                    else:
                        continue
                    if version.startswith("uc-"):
                        vrank = 0
                    elif version == "raw":
                        vrank = 1
                    elif version == "cn":
                        vrank = 2
                    else:
                        vrank = 3
                    rank = (TIER_ORDER.index(tier)
                            if tier in TIER_ORDER else 99,
                            vrank, version)
                    tiers.setdefault(rank, self._abs(vs["url"]))
                if tiers:
                    best = tiers[sorted(tiers)[0]]
                elif data.get("previewVideoUrl"):
                    best = self._abs(data["previewVideoUrl"])
            if best and not re.search(r"\.mp4(?:[?#]|$)", best, re.I):
                best = self._m3u8_suffix(best)
            return {"parse": 0, "url": best, "header": header}
        if raw.startswith("magnet|"):
            return {"parse": 0, "url": unquote(raw[7:]),
                    "header": header}
        if raw.startswith("proxy|"):
            target = self._m3u8_suffix(unquote(raw[6:]))
            proxied = self._proxy_url(target)
            if proxied:
                return {"parse": 0, "url": proxied, "header": header}
            return {"parse": 0, "url": target, "header": header}
        if raw.startswith("play|"):
            raw = raw[5:]
        url = unquote(raw)
        if url and not re.search(r"\.mp4(?:[?#]|$)", url, re.I):
            url = self._m3u8_suffix(url)
        return {"parse": 0, "url": url, "header": header}

    # ---------- 本地代理 ----------
    def localProxy(self, param=None):
        try:
            p = param
            if isinstance(p, str):
                try:
                    p = json.loads(p)
                except Exception:
                    p = dict(parse_qsl(p))
            if not isinstance(p, dict):
                p = {}

            def one(value):
                if isinstance(value, list):
                    value = value[0] if value else ""
                return unquote(str(value or "").strip())

            target = one(p.get("url") or p.get("u"))
            if not target.startswith("http"):
                return [404, "text/plain", b"bad url", {}]
            range_header = ""
            hdr = p.get("header")
            if isinstance(hdr, str):
                try:
                    hdr = json.loads(hdr)
                except Exception:
                    hdr = None
            if isinstance(hdr, dict):
                for key in ("Range", "range"):
                    if hdr.get(key):
                        range_header = str(hdr[key])
                        break
            headers = {"User-Agent": UA,
                       "Referer": self.host + "/"}
            if range_header:
                headers["Range"] = range_header
            status, body, ctype = self._raw(target, headers)
            if status not in (200, 206):
                return [status or 502, ctype or "text/plain",
                        body or b"proxy error", {}]
            if body[:7] == b"#EXTM3U":
                out = []
                for line in body.decode("utf-8", "replace").splitlines():
                    s = line.strip()
                    if not s:
                        continue
                    if s.startswith("#"):
                        def repl(m):
                            abs_url = urljoin(target, m.group(1))
                            return 'URI="%s"' % (
                                self._proxy_url(abs_url) or abs_url)
                        out.append(re.sub(r'URI="([^"]+)"', repl, line))
                    else:
                        abs_url = urljoin(target, s)
                        out.append(self._proxy_url(abs_url) or abs_url)
                return [200, "application/vnd.apple.mpegurl",
                        ("\n".join(out) + "\n").encode("utf-8"), {}]
            extra = {}
            if status == 206:
                extra["Accept-Ranges"] = "bytes"
            return [status, ctype or "application/octet-stream",
                    body, extra]
        except Exception:
            return [502, "text/plain", b"proxy error", {}]

    def isVideoFormat(self, url):
        url = (url or "").lower()
        return any(k in url for k in (".m3u8", ".mp4", ".m4s", ".ts",
                                      "type=play"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return None

    def action(self, action):
        return None
