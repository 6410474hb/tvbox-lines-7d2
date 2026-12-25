# -*- coding: utf-8 -*-
"""
新4K影视（启纪云）TVBox / 羊壳 py 爬虫源 —— 修复版 v5
============================================================
数据源：启纪云 苹果CMS10 JSON 接口
    http://cmsyun2.qijiyun.vip/api.php/provide/vod/

接口（2026-11-01 沙箱实测通过）：
    ac=list                        -> class(分类) + list(首页最新)
    ac=videolist&t={tid}&pg={n}    -> 分类列表（分页）
    ac=videolist&wd={kw}&pg={n}    -> 关键词搜索
    ac=detail&ids={id}             -> 详情（含 vod_play_from / vod_play_url 直链）
播放：vod_play_url 为 mp4 / mkv 直链，实测 HTTP 206 + Range 正常，
      parse=0 直交壳播放，无需第三方解析器。

v2 修复点（原版数据逻辑经实测无误，坏在壳装配与容错）：
1. 【装配】base.spider 导入改为按本文件位置多级路径重试 + 全异常捕获。
   原版只 sys.path.append('..') 且只捕 ImportError：壳的工作目录不是
   base 的上级时导入即失败，Spider 退化为 object 子类，壳装配不上、
   首页空白，而命令行自检却全过（与爱看资源网 v1 同一故障）。
   基类实在找不到时降级桩补全方法面（getDependence/action 等），
   并打印 WARN，不再静默退化。
2. 【装配】__init__ 安全调用 super().__init__()；补齐 getName /
   getDependence / isVideoFormat / manualVideoCheck / action。
3. 【域名】4 个 HOSTS 实测仅 cmsyun2 存活，其余 3 个连接即断。
   原版每次失败按 8s 超时顺序轮询且失败清掉粘性域名，盒子网络下
   一次抖动就能拖到壳超时。v2：粘性域名优先（全超时）、备用域名
   短超时探测、死域名冷却 120s 不再重试、失败不清粘性域名。
4. 【网络】urllib 兜底分支补 gzip 解压（原版发 Accept-Encoding: gzip
   却不解压，无 requests 的壳上 JSON 必然解析失败）。
5. init() 兼容 extend 为 str / dict / list 三种传入形态。

6. 【v3 首页分类】原版/v2 的分类只来自 ac=list 一次调用：该调用在盒子
   上一旦失败（冷启动首调/瞬时超时）或回包无 class 字段，homeContent
   即返回 class=[]，壳上只剩内置「推荐」页（推荐内容走 ac=videolist
   的 homeVideoContent，不受影响）——已模拟复现。v3 改为分类兜底链：
   ac=list 的 class -> 同回包 list 条目的 type 字段反推 -> videolist
   首页条目反推 -> 静态兜底分类；且分类带实例缓存、homeContent 的
   推荐列表与分类解耦，一路失败不再连坐其余路。

7. 【v4 搜索】接口 wd 搜索沙箱实测可搜全目录 165 部（非仅首页），
   但 wd 为空/被吞时接口会回最新列表，看起来就像「只能搜到推荐」。
   v4 搜索加三重保险：接口结果先做片名校验（全不命中即判为未过滤
   的最新列表、弃用）-> ac=detail&wd 兜底 -> 全目录分页拉取后本地
   按片名/英文名匹配（规范化去空格标点、剥「第X季/部」后缀再匹配）。
   目录仅 165 部，本地兜底成本可控，且结果按壳分页切分返回。

8. 【v5 OK影视对齐】按本站已验可用的 OK影视参考源骨架对齐：分类
   字典去掉 filter 键（只留 type_id/type_name）；新增 _ensure_state
   懒初始化——个别壳桥构造实例时不走 __init__ 时，各方法首次调用
   自行补齐状态，不再因缺属性整体抛错；homeContent 内分类与列表
   分别 try 隔离，一路抛错另一路照常返回。

其余解析、详情拼播、播放清洗逻辑与原版逐一对齐，未改行为。
"""

import gzip
import json
import os
import re
import sys
import time
import threading

from urllib.parse import urlencode, quote, unquote

try:
    import requests
    from requests.adapters import HTTPAdapter
except Exception:
    requests = None
    HTTPAdapter = None

try:
    from urllib.request import Request as _UrlRequest, urlopen as _urlopen
    from urllib.error import URLError as _URLError
except Exception:
    _UrlRequest = None
    _urlopen = None
    _URLError = Exception

try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

try:
    from concurrent.futures import ThreadPoolExecutor, as_completed
except Exception:
    ThreadPoolExecutor = None
    as_completed = None


# ============================================================
# 壳基类装配（v2 加固：文件相对多级路径 + 全异常捕获 + 全方法面降级桩）
# ============================================================
def _load_base_spider():
    here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else ""
    candidates = []
    if here:
        candidates += [here, os.path.dirname(here), os.path.dirname(os.path.dirname(here))]
    candidates += [os.getcwd(), "..", "."]
    seen = set()
    for p in candidates:
        if not p:
            continue
        ap = os.path.abspath(p)
        if ap not in seen:
            seen.add(ap)
            if ap not in sys.path:
                sys.path.append(ap)
    last_err = None
    for mod_name in ("base.spider", "base.Spider"):
        try:
            mod = __import__(mod_name, fromlist=["Spider"])
            cls = getattr(mod, "Spider", None)
            if cls is not None:
                return cls
        except Exception as e:  # 不止 ImportError：壳内导入异常形态不一
            last_err = e
    print("[xin4k] WARN: base.spider not found, using stub base: %r" % (last_err,))
    return None


class _StubSpider(object):
    """壳基类缺失时的降级桩：补全壳可能探测的全部方法面。"""

    def __init__(self, *a, **kw):
        pass

    def getName(self):
        return "xin4k"

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return ""

    def localProxy(self, param):
        return [200, "video/MP2T", b"", ""]


_BaseSpider = _load_base_spider()
_Base = _BaseSpider if _BaseSpider is not None else _StubSpider
_USING_STUB = _BaseSpider is None


# ============================================================
# 常量
# ============================================================
HOSTS = [
    "http://cmsyun2.qijiyun.vip",
    "http://cmsyun1.qijiyun.vip",
    "http://cmsyun3.qijiyun.vip",
    "http://cmsyun.qijiyun.vip",
]

API_PATH = "/api.php/provide/vod/"

UA = (
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
)

TIMEOUT_API = 8        # 粘性域名正常超时
TIMEOUT_PROBE = 4      # 备用域名探测超时
DEAD_COOLDOWN = 120    # 死域名冷却（秒）

TTL_HOME = 600
TTL_CAT = 300
TTL_DETAIL_OK = 600
TTL_DETAIL_EMPTY = 60
TTL_SEARCH = 300

FILTER_AD_CAT = True
AD_KEYS = ("q群", "qq群", "获取更多", "体验更全", "正式版本", "加群")

SITE_NAME = "新4K影视"

TTL_CLASS = 1800  # 分类缓存（秒）：拿到一次就不再受后续抖动影响

# ac=list 与 videolist 都拿不到分类时的静态兜底（2026-11-01 接口实测值，仅应急）
FALLBACK_CLASSES = [
    {"type_id": "1", "type_name": "体验新4k-❤️国漫—试玩"},
    {"type_id": "20", "type_name": "体验新4k-❤️电影—试玩"},
    {"type_id": "21", "type_name": "体验新4k-❤️剧集❤️—试玩"},
]


# ============================================================
# Spider 主类
# ============================================================
class Spider(_Base):
    siteUrl = HOSTS[0]
    headers = {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Accept-Encoding": "gzip, deflate",
    }

    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        # 注意：这里不做任何联网操作，壳启动时才能秒开
        self._host = ""                 # 当前可用域名（首次请求时探测）
        self._dead = {}                 # host -> 死透时间戳（冷却期内跳过）
        self._lock = threading.Lock()
        self._session = None

        self._home_cache = []
        self._home_time = 0
        self._classes_cache = []
        self._classes_time = 0
        self._cat_cache = {}
        self._detail_cache = {}
        self._search_cache = {}
        self._ad_type_ids = set()

        self._extend = ""
        self.extend = ""

    def _ensure_state(self):
        """懒初始化：个别壳桥构造实例时不走 __init__，方法首次调用时补齐。
        已初始化则只做廉价的 hasattr 检查。"""
        if hasattr(self, "_lock") and hasattr(self, "_cat_cache"):
            return
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        if not hasattr(self, "_lock"):
            self._lock = threading.Lock()
        if not hasattr(self, "_host"):
            self._host = ""
        if not hasattr(self, "_dead"):
            self._dead = {}
        if not hasattr(self, "_session"):
            self._session = None
        if not hasattr(self, "_home_cache"):
            self._home_cache = []
            self._home_time = 0
        if not hasattr(self, "_classes_cache"):
            self._classes_cache = []
            self._classes_time = 0
        if not hasattr(self, "_cat_cache"):
            self._cat_cache = {}
        if not hasattr(self, "_detail_cache"):
            self._detail_cache = {}
        if not hasattr(self, "_search_cache"):
            self._search_cache = {}
        if not hasattr(self, "_ad_type_ids"):
            self._ad_type_ids = set()
        if not hasattr(self, "_extend"):
            self._extend = ""
        if not hasattr(self, "extend"):
            self.extend = ""

    # ============================================================
    # 生命周期 / 壳探测方法
    # ============================================================
    def init(self, extend=""):
        self._ensure_state()
        if extend is None:
            extend = ""
        if isinstance(extend, (dict, list)):
            try:
                extend = json.dumps(extend, ensure_ascii=False)
            except Exception:
                extend = str(extend)
        self.extend = extend or ""
        self._extend = self.extend

    def getName(self):
        return SITE_NAME

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".mkv", ".ts", ".flv", ".avi", ".mov", ".m4v"))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return ""

    def destroy(self):
        try:
            if self._session is not None:
                self._session.close()
        except Exception:
            pass
        self._session = None

    def close(self):
        self.destroy()

    def localProxy(self, param):
        return [200, "video/MP2T", b"", ""]

    # ============================================================
    # 网络层（requests 优先，urllib 兜底；零重依赖）
    # ============================================================
    def _get_session(self):
        if requests is None:
            return None
        if self._session is None:
            with self._lock:
                if self._session is None:
                    s = requests.Session()
                    s.headers.update(self.headers)
                    s.verify = False
                    if HTTPAdapter is not None:
                        adapter = HTTPAdapter(
                            pool_connections=10, pool_maxsize=20,
                            max_retries=0, pool_block=False,
                        )
                        s.mount("http://", adapter)
                        s.mount("https://", adapter)
                    self._session = s
        return self._session

    def _http_text(self, url, timeout=TIMEOUT_API):
        """返回响应文本，失败返回空串"""
        if requests is not None:
            sess = self._get_session()
            if sess is not None:
                for attempt in range(2):
                    try:
                        r = sess.get(url, timeout=timeout)
                        if r.status_code == 429:
                            time.sleep(1.5)
                            continue
                        if r.status_code >= 400:
                            return ""
                        r.encoding = "utf-8"
                        return r.text
                    except Exception:
                        if attempt == 0:
                            time.sleep(0.2)
                return ""

        if _UrlRequest is None:
            return ""
        for attempt in range(2):
            try:
                req = _UrlRequest(url, headers=self.headers)
                with _urlopen(req, timeout=timeout) as resp:
                    raw = resp.read()
                    enc = ""
                    try:
                        enc = (resp.headers.get("Content-Encoding") or "").lower()
                    except Exception:
                        enc = ""
                # v2：原版不解压 gzip，无 requests 的壳上必然解析失败
                if "gzip" in enc or raw[:2] == b"\x1f\x8b":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                return raw.decode("utf-8", "ignore")
            except Exception:
                if attempt == 0:
                    time.sleep(0.2)
        return ""

    def _json_get(self, host, params, timeout=TIMEOUT_API):
        url = "%s%s?%s" % (host, API_PATH, urlencode(params))
        text = self._http_text(url, timeout=timeout)
        if not text:
            return None
        text = text.strip()
        i = text.find("{")
        if i < 0:
            return None
        try:
            data = json.loads(text[i:])
        except Exception:
            return None
        if not isinstance(data, dict):
            return None
        # 苹果CMS 成功标志：code = 1
        if data.get("code") not in (1, "1"):
            return None
        return data

    def _host_order(self):
        """粘性域名优先，其余按原序且跳过冷却中的死域名"""
        now = time.time()
        order = []
        with self._lock:
            sticky = self._host
            dead = dict(self._dead)
        if sticky:
            order.append(sticky)
        for h in HOSTS:
            if h in order:
                continue
            if now - dead.get(h, 0) < DEAD_COOLDOWN:
                continue
            order.append(h)
        if not order:  # 全在冷却：至少重试粘性/主域名
            order = [sticky or HOSTS[0]]
        return order

    def _api(self, params, timeout=TIMEOUT_API):
        """调用接口：粘性域名（全超时）-> 备用域名（短超时探测）"""
        order = self._host_order()
        for idx, host in enumerate(order):
            t = timeout if idx == 0 else min(timeout, TIMEOUT_PROBE)
            data = self._json_get(host, params, timeout=t)
            if data is not None:
                with self._lock:
                    self._host = host
                    self.siteUrl = host
                    self._dead.pop(host, None)
                return data
            with self._lock:
                # 粘性域名失败不拉黑不清粘性，只记备用的死
                if host != self._host:
                    self._dead[host] = time.time()
        # 全部失败：保留粘性域名，下次仍先试它（原版清空会反复探死域名）
        return None

    # ============================================================
    # 缓存工具
    # ============================================================
    @staticmethod
    def _cache_get(cache, key):
        item = cache.get(key)
        if not item:
            return None
        ts, ttl, value = item
        if time.time() - ts > ttl:
            return None
        return value

    @staticmethod
    def _cache_set(cache, key, value, ttl):
        if len(cache) > 400:
            cache.clear()
        cache[key] = (time.time(), ttl, value)

    # ============================================================
    # 通用工具
    # ============================================================
    @staticmethod
    def _clean(text):
        if text is None:
            return ""
        return str(text).replace("　", " ").strip()

    @staticmethod
    def _clean_url(u):
        """播放地址容错清洗"""
        u = (u or "").strip()
        if not u:
            return ""
        u = u.replace("\\/", "/")
        if "%25" in u:
            try:
                u = unquote(u)
            except Exception:
                pass
        if " " in u:
            u = u.replace(" ", "%20")
        return u

    @staticmethod
    def _pick_remarks(v):
        return Spider._clean(v.get("vod_remarks") or "")

    def _card(self, v):
        """苹果CMS 列表项 -> 壳卡片"""
        return {
            "vod_id": str(v.get("vod_id") or ""),
            "vod_name": self._clean(v.get("vod_name")),
            "vod_pic": self._clean(v.get("vod_pic")),
            "vod_remarks": self._pick_remarks(v),
        }

    def _filter_items(self, items):
        """过滤引流/广告分类的条目"""
        if not FILTER_AD_CAT or not items:
            return items
        return [it for it in items
                if str(it.get("type_id") or "") not in self._ad_type_ids]

    # ============================================================
    # 分类
    # ============================================================
    def _parse_classes(self, data):
        classes, ad_ids = [], set()
        for c in (data.get("class") or []):
            if not isinstance(c, dict):
                continue
            tid = str(c.get("type_id") or "")
            name = self._clean(c.get("type_name"))
            if not tid:
                continue
            if FILTER_AD_CAT and any(k in name for k in AD_KEYS):
                ad_ids.add(tid)
                continue
            classes.append({
                "type_id": tid,
                "type_name": name,
            })
        with self._lock:
            self._ad_type_ids = ad_ids
        return classes

    # ============================================================
    # 首页
    # ============================================================
    def homeContent(self, filter=False):
        # v3：分类与推荐列表解耦——分类走兜底链，列表走 videolist，
        # 任何一路失败都不再连坐另一路（原版 ac=list 一失败全空，
        # 壳上只剩内置「推荐」页、其它分类全部消失）。
        # v5：两路再分别 try 隔离，一路抛错另一路照常返回。
        self._ensure_state()
        try:
            classes = self._get_classes()
        except Exception:
            classes = [dict(c) for c in FALLBACK_CLASSES]
        try:
            vod_list = self._home_list()
        except Exception:
            vod_list = []
        return {
            "class": classes,
            "filters": {},
            "list": vod_list,
        }

    def _get_classes(self):
        """分类兜底链：缓存 -> ac=list 的 class 字段 -> 同回包条目反推
        -> videolist 首页条目反推 -> 静态兜底，全程不返回空。"""
        now = time.time()
        with self._lock:
            if self._classes_cache and now - self._classes_time < TTL_CLASS:
                return list(self._classes_cache)
        classes = []
        data = self._api({"ac": "list"})
        if data:
            classes = self._parse_classes(data)
            if not classes:
                classes = self._derive_classes(data.get("list") or [])
        if not classes:
            data2 = self._api({"ac": "videolist", "pg": "1"})
            if data2:
                classes = self._derive_classes(data2.get("list") or [])
        if not classes:
            classes = [dict(c) for c in FALLBACK_CLASSES]
        with self._lock:
            self._classes_cache = classes
            self._classes_time = time.time()
        return list(classes)

    def _derive_classes(self, items):
        """从列表条目的 type_id/type_name 反推分类（条目自带分类字段）。"""
        seen, out, ad_ids = set(), [], set()
        for v in items or []:
            if not isinstance(v, dict):
                continue
            tid = str(v.get("type_id") or "")
            name = self._clean(v.get("type_name"))
            if not tid or not name or tid in seen:
                continue
            seen.add(tid)
            if FILTER_AD_CAT and any(k in name for k in AD_KEYS):
                ad_ids.add(tid)
                continue
            out.append({"type_id": tid, "type_name": name})
        if ad_ids:
            with self._lock:
                self._ad_type_ids |= ad_ids
        return out

    def homeVideoContent(self):
        self._ensure_state()
        return {"list": self._home_list()}

    def _home_list(self, pages=2):
        """首页最新：并发拉取前 N 页合并去重（接口每页 20 条）"""
        now = time.time()
        with self._lock:
            if self._home_cache and now - self._home_time < TTL_HOME:
                return self._home_cache[:60]

        def _fetch(p):
            return self._api({"ac": "videolist", "pg": str(p)})

        merged, seen = [], set()
        results = []
        if ThreadPoolExecutor is not None and pages > 1:
            try:
                with ThreadPoolExecutor(max_workers=pages) as ex:
                    futs = [ex.submit(_fetch, p) for p in range(1, pages + 1)]
                    for f in as_completed(futs, timeout=TIMEOUT_API * 2 + 4):
                        try:
                            results.append(f.result(timeout=TIMEOUT_API))
                        except Exception:
                            continue
            except Exception:
                results = []
            if not results:
                results = [_fetch(1)]
        else:
            results = [_fetch(1)]

        for data in results:
            if not data:
                continue
            for v in self._filter_items(data.get("list") or []):
                vid = str(v.get("vod_id") or "")
                if not vid or vid in seen:
                    continue
                seen.add(vid)
                merged.append(self._card(v))
                if len(merged) >= 60:
                    break

        if merged:
            with self._lock:
                self._home_cache = merged
                self._home_time = time.time()
        return merged[:60]

    # ============================================================
    # 分类列表
    # ============================================================
    def categoryContent(self, tid, pg, filter=False, extend=None):
        self._ensure_state()
        page = 1
        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1

        sub_tid = ""
        if extend:
            ext = extend
            if isinstance(ext, str):
                try:
                    ext = json.loads(extend)
                except Exception:
                    ext = {}
            if isinstance(ext, dict):
                sub_tid = str(ext.get("class") or "").strip()
        tid = sub_tid or str(tid or "1").strip()

        ckey = "%s|%d" % (tid, page)
        cached = self._cache_get(self._cat_cache, ckey)
        if cached is not None:
            return cached

        data = self._api({"ac": "videolist", "t": tid, "pg": str(page)})
        if not data:
            return {"list": [], "page": page, "pagecount": page, "limit": 20, "total": 0}

        vod_list = [self._card(v) for v in self._filter_items(data.get("list") or [])]
        try:
            pagecount = int(data.get("pagecount") or 1)
        except Exception:
            pagecount = 1
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0

        result = {
            "list": vod_list,
            "page": page,
            "pagecount": max(1, pagecount),
            "limit": 20,
            "total": total or len(vod_list),
        }
        self._cache_set(self._cat_cache, ckey, result, TTL_CAT)
        return result

    # ============================================================
    # 详情
    # ============================================================
    def detailContent(self, ids):
        self._ensure_state()
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ""
        else:
            vid = str(ids or "")
        vid = vid.split(",")[0].strip()
        if not vid:
            return {"list": []}

        cached = self._cache_get(self._detail_cache, vid)
        if cached is not None:
            return cached

        data = self._api({"ac": "detail", "ids": vid})
        vod = None
        if data:
            lst = data.get("list") or []
            if lst:
                vod = lst[0]

        if not isinstance(vod, dict):
            empty = {"list": []}
            self._cache_set(self._detail_cache, vid, empty, TTL_DETAIL_EMPTY)
            return empty

        play_from, play_url = self._build_play(vod)

        detail = {
            "vod_id": vid,
            "vod_name": self._clean(vod.get("vod_name")) or ("视频" + vid),
            "vod_pic": self._clean(vod.get("vod_pic")),
            "type_name": self._clean(vod.get("type_name")),
            "vod_year": self._clean(vod.get("vod_year")),
            "vod_area": self._clean(vod.get("vod_area")),
            "vod_lang": self._clean(vod.get("vod_lang")),
            "vod_actor": self._clean(vod.get("vod_actor")),
            "vod_director": self._clean(vod.get("vod_director")),
            "vod_remarks": self._clean(vod.get("vod_remarks")),
            "vod_content": self._clean(vod.get("vod_content")).replace("<p>", "").replace("</p>", ""),
            "vod_play_from": play_from or "默认",
            "vod_play_url": play_url,
        }
        result = {"list": [detail]}
        self._cache_set(self._detail_cache, vid, result, TTL_DETAIL_OK)
        return result

    def _build_play(self, vod):
        """播放源/集数清洗：多源 $$$ 分隔，集数 # 分隔，格式 名称$地址"""
        froms = [self._clean(x) for x in str(vod.get("vod_play_from") or "").split("$$$")]
        urls = str(vod.get("vod_play_url") or "").split("$$$")

        out_from, out_url = [], []
        for idx, seg in enumerate(urls):
            seg = (seg or "").strip()
            if not seg:
                continue
            eps = []
            for item in seg.split("#"):
                item = item.strip()
                if not item:
                    continue
                if "$" in item:
                    name, url = item.split("$", 1)
                else:
                    name, url = "播放", item
                url = self._clean_url(url)
                if not url:
                    continue
                eps.append("%s$%s" % (self._clean(name) or "播放", url))
            if not eps:
                continue
            src_name = froms[idx] if idx < len(froms) and froms[idx] else ("线路%d" % (idx + 1))
            out_from.append(src_name)
            out_url.append("#".join(eps))

        return "$$$".join(out_from), "$$$".join(out_url)

    # ============================================================
    # 播放
    # ============================================================
    def playerContent(self, flag, id, vipFlags=None):
        self._ensure_state()
        url = self._clean_url(id)
        if not url:
            return {"parse": 0, "playUrl": "", "url": ""}

        low = url.lower()
        header = {
            "User-Agent": UA,
            "Referer": (self._host or HOSTS[0]) + "/",
        }

        if any(k in low for k in (".m3u8", ".mp4", ".mkv", ".ts", ".flv", ".avi", ".mov", ".m4v")):
            is_m3u8 = ".m3u8" in low
            return {
                "parse": 0,
                "playUrl": "",
                "url": url,
                "header": header,
                "format": "application/x-mpegURL" if is_m3u8 else "",
                "contentType": "application/x-mpegURL" if is_m3u8 else "",
            }

        return {
            "parse": 1,
            "playUrl": "",
            "url": url,
            "header": header,
        }

    # ============================================================
    # 搜索
    # ============================================================
    @staticmethod
    def _norm_title(s):
        """片名匹配规范化：去空格/标点、转小写"""
        s = (s or "").lower()
        for ch in " \t\r\n：:，,。.·-—_（）()【】[]":
            s = s.replace(ch, "")
        return s

    @staticmethod
    def _core_title(kw):
        """剥掉「第一季/第2部/…」等后缀，得到核心片名"""
        return re.sub(r"第[0-9一二三四五六七八九十]+[季部]$", "", (kw or "").strip())

    def _name_hit(self, v, kw_norm, kw_core_norm):
        name_n = self._norm_title(v.get("vod_name"))
        en_n = self._norm_title(v.get("vod_en"))
        if kw_norm and (kw_norm in name_n or (en_n and kw_norm in en_n)):
            return True
        if kw_core_norm and kw_core_norm != kw_norm and kw_core_norm in name_n:
            return True
        return False

    def _catalog_search(self, kw, page):
        """全目录本地匹配兜底：分页拉完 videolist（无 wd）后按片名过滤。
        目录总量小（实测 165 部 / 9 页），上限 12 页防失控。"""
        kw_norm = self._norm_title(kw)
        kw_core_norm = self._norm_title(self._core_title(kw))
        hits = []
        for pg in range(1, 13):
            data = self._api({"ac": "videolist", "pg": str(pg)})
            if not data:
                break
            for v in self._filter_items(data.get("list") or []):
                if self._name_hit(v, kw_norm, kw_core_norm):
                    hits.append(self._card(v))
            try:
                pc = int(data.get("pagecount") or 1)
            except Exception:
                pc = 1
            if pg >= pc:
                break
        per = 20
        total = len(hits)
        pagecount = max(1, (total + per - 1) // per)
        start = (page - 1) * per
        return {
            "list": hits[start:start + per],
            "page": page,
            "pagecount": pagecount,
            "limit": per,
            "total": total,
        }

    def searchContent(self, keyword, quick=False, pg=1):
        self._ensure_state()
        kw = (keyword or "").strip()
        if not kw:
            return {"list": [], "msg": "请输入搜索关键词"}

        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1

        ckey = "%s|%d" % (kw, page)
        cached = self._cache_get(self._search_cache, ckey)
        if cached is not None:
            return cached

        kw_norm = self._norm_title(kw)
        kw_core_norm = self._norm_title(self._core_title(kw))

        # 路 1：接口 wd 搜索（videolist），结果须过片名校验：
        # 若一页结果片名全不命中关键词，说明 wd 被吞、接口回的是
        # 最新列表（wd 为空时实测如此），弃用并转兜底。
        vod_list = None
        data = self._api({"ac": "videolist", "wd": kw, "pg": str(page)})
        if data:
            raw = data.get("list") or []
            if raw and any(self._name_hit(v, kw_norm, kw_core_norm) for v in raw if isinstance(v, dict)):
                vod_list = [self._card(v) for v in self._filter_items(raw)]

        # 路 2：detail 接口 wd 兜底
        if vod_list is None and page == 1:
            data = self._api({"ac": "detail", "wd": kw, "pg": "1"})
            if data:
                raw = data.get("list") or []
                if raw and any(self._name_hit(v, kw_norm, kw_core_norm) for v in raw if isinstance(v, dict)):
                    vod_list = [self._card(v) for v in self._filter_items(raw)]

        # 路 3：全目录本地匹配（接口搜索不可用时的最终兜底）
        if vod_list is None:
            result = self._catalog_search(kw, page)
            if not result["list"]:
                result["msg"] = "未找到相关内容，请尝试其他关键词"
            self._cache_set(self._search_cache, ckey, result, TTL_SEARCH)
            return result

        result = {"list": vod_list}
        if not vod_list:
            result["msg"] = "未找到相关内容，请尝试其他关键词"
        self._cache_set(self._search_cache, ckey, result, TTL_SEARCH)
        return result


# ============================================================
# 本地自测（直接 python 运行本文件时可用；壳加载时不执行）
# ============================================================
if __name__ == "__main__":
    s = Spider()
    s.init("")
    action = sys.argv[1] if len(sys.argv) > 1 else "selftest"

    if action == "selftest":
        ok = fail = 0

        def check(name, cond):
            global ok, fail
            if cond:
                ok += 1
                print("PASS %s" % name)
            else:
                fail += 1
                print("FAIL %s" % name)

        check("stub-methods", hasattr(s, "getDependence") and hasattr(s, "action"))
        check("getName", s.getName() == SITE_NAME)
        s.init({"a": 1})
        check("init-dict-extend", isinstance(s.extend, str))
        s.init("")

        home = s.homeContent()
        check("home-class", len(home.get("class") or []) >= 1)
        check("home-list", len(home.get("list") or []) >= 1)
        hv = s.homeVideoContent()
        check("homeVideo-list", len(hv.get("list") or []) >= 1)

        tid = home["class"][0]["type_id"] if home.get("class") else "20"
        cat = s.categoryContent(tid, "1", False, {})
        check("category-list", len(cat.get("list") or []) >= 1)
        cat2 = s.categoryContent(tid, "2", False, {})
        check("category-p2", isinstance(cat2.get("list"), list))

        vid = (cat.get("list") or home.get("list") or [{}])[0].get("vod_id", "")
        det = s.detailContent([vid])
        dl = det.get("list") or []
        check("detail-one", len(dl) == 1)
        check("detail-play", bool(dl and dl[0].get("vod_play_url")))

        play_url = ""
        if dl:
            first = (dl[0].get("vod_play_url") or "").split("#")[0]
            if "$" in first:
                play_url = first.split("$", 1)[1]
        pc = s.playerContent("", play_url, [])
        check("player-parse0", pc.get("parse") == 0 and pc.get("url") == play_url)

        kw = dl[0].get("vod_name") if dl else ""
        sea = s.searchContent(kw)
        check("search-hit", len(sea.get("list") or []) >= 1)

        # v3: ac=list 失败时分类兜底（复现盒子「只有推荐」场景）
        s2 = Spider()
        s2.init("")
        _real_api = s2._api

        def _flaky(params, timeout=8):
            if params.get("ac") == "list":
                return None
            return _real_api(params, timeout)

        s2._api = _flaky
        home2 = s2.homeContent()
        check("classes-when-list-fails", len(home2.get("class") or []) >= 1)
        check("home-list-when-list-fails", len(home2.get("list") or []) >= 1)

        # v3: ac=list 回包无 class 字段时从条目反推
        s3 = Spider()
        s3.init("")
        _real_api3 = s3._api

        def _nocls(params, timeout=8):
            d = _real_api3(params, timeout)
            if params.get("ac") == "list" and d:
                d = dict(d)
                d.pop("class", None)
            return d

        s3._api = _nocls
        home3 = s3.homeContent()
        check("classes-derived-no-class-field", len(home3.get("class") or []) >= 1)

        # v4: search reaches beyond home list (deep catalog title)
        sea2 = s.searchContent("夜王")
        deep_hit = any(x.get("vod_id") == "1565" for x in (sea2.get("list") or []))
        home_ids = set(x.get("vod_id") for x in (home.get("list") or []))
        check("search-deep-beyond-home", deep_hit and "1565" not in home_ids)

        # v4: wd swallowed by API (returns latest list) -> local catalog fallback
        s4 = Spider()
        s4.init("")
        _real_api4 = s4._api

        def _wd_swallowed(params, timeout=8):
            p2 = dict(params)
            p2.pop("wd", None)
            return _real_api4(p2, timeout)

        s4._api = _wd_swallowed
        sea4 = s4.searchContent("夜王")
        check("search-wd-swallowed-fallback",
              any(x.get("vod_id") == "1565" for x in (sea4.get("list") or [])))

        print("SELFTEST %d/%d" % (ok, ok + fail))
    elif action == "home":
        print(json.dumps(s.homeContent(), ensure_ascii=False)[:1200])
    elif action == "category":
        tid = sys.argv[2] if len(sys.argv) > 2 else "20"
        pg = sys.argv[3] if len(sys.argv) > 3 else "1"
        print(json.dumps(s.categoryContent(tid, pg, False, {}), ensure_ascii=False)[:1200])
    elif action == "detail":
        vid = sys.argv[2] if len(sys.argv) > 2 else "1616"
        print(json.dumps(s.detailContent(vid), ensure_ascii=False)[:1500])
    elif action == "play":
        print(json.dumps(s.playerContent("", sys.argv[2] if len(sys.argv) > 2 else "", []),
                         ensure_ascii=False)[:800])
    elif action == "search":
        kw = sys.argv[2] if len(sys.argv) > 2 else "功夫女足"
        print(json.dumps(s.searchContent(kw), ensure_ascii=False)[:1200])
