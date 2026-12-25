#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：Jpys（短剧/影视）
==================================================================
由 csp_Jpys.jar 逆向还原后 1:1 移植，接口与签名完全一致：

    /api/mw-movie/anonymous/home/hotSearch                      首页热播
    /api/mw-movie/anonymous/video/list?type1=&pageNum=&area=&year=
    /api/mw-movie/anonymous/video/detail?id=                    详情
    /api/mw-movie/anonymous/video/searchByWord?keyword=         搜索
    /api/mw-movie/anonymous/v2/video/episode/url?id=&nid=       取播放地址

签名（原 jar: Jpys.sha1(z.a(qs))）
    sign = sha1_hex( md5_hex( qs ) )
    qs   = 参数原文（不含 host、不做 URL 编码）+ "&key=<KEY>&t=<毫秒时间戳>"
请求头：sign / T / Deviceid: Deviceid

配置示例（TVBox 配置文件的 sites 项）：
    {
      "key": "Jpys",
      "name": "短剧",
      "type": 3,
      "api": "py_Jpys.py"
    }
域名已内置在 DOMAINS 里（并发探活，取第一个能通的），ext 可以完全留空；
若日后内置域名全失效，再在 ext 里填可用域名（逗号分隔）即可插到最前面优先使用。
==================================================================
"""

import hashlib
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

# TVBox Python 运行时提供基类；在 PC 上直接跑也没有问题
try:
    from base.spider import Spider as BaseSpider
except Exception:                                   # noqa: BLE001
    BaseSpider = object

# ============================ 常量 ============================

KEY = "cb808529bae6b6be45ecfab29a4889bc"            # 原 jar init() 里硬编码的 key

# 内置域名（按优先级排列，启动时并发探活，取第一个能通的）
# 原 jar 默认域名 www.hkybqufgh.com 放在最后兜底
DOMAINS = (
    "https://y2s52n7.com",
    "https://m.hkybqufgh.com",
    "https://m.sizhengxt.com",
    "https://m.9zhoukj.com",
    "https://m.jiabaide.cn",
    "https://www.hkybqufgh.com",
)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36")

_SSL = ssl._create_unverified_context()              # 原 jar 是 trust-all
_TIMEOUT = 15
_PROBE_TIMEOUT = 5                                   # 单次探活超时
BLOCK_NAMES = set()                                  # 原 jar 里的静态屏蔽表，默认空


# ============================ 工具 ============================

def md5_hex(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def sha1_hex(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def make_sign(qs):
    """sign = sha1(md5(qs))，与原实现一致（小写十六进制）"""
    return sha1_hex(md5_hex(qs))


def _urlopen(url, headers=None, timeout=_TIMEOUT):
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL) as resp:
        return resp.read().decode("utf-8", "replace")


def _norm(value):
    """筛选项归一：None / '全部' → ''"""
    if value is None:
        return ""
    value = str(value).strip()
    return "" if value in ("全部", "all", "*") else value


def _q(value):
    return urllib.parse.quote(str(value), safe="")


# ============================ 分类与筛选 ============================
# 完全按原 jar homeContent() 里那段硬编码 JSON 还原

_AREA_FULL = ["", "中国大陆", "中国香港", "中国台湾", "美国",
              "日本", "韩国", "泰国", "印度", "其他"]
_AREA_ANIME = ["", "中国大陆", "美国", "日本", "其他"]
_YEAR_FULL = [""] + [str(y) for y in range(2026, 2009, -1)] + ["2009~2000", "90年代", "80年代"]
_YEAR_ANIME = _YEAR_FULL + ["更早"]
_YEAR_TV = [""] + [str(y) for y in range(2026, 2019, -1)] + ["更早"]


def _f(name, key, values):
    return {"name": name, "key": key,
            "value": [{"n": v or "全部", "v": v} for v in values]}


FILTERS = {
    "1": [_f("地区", "area", _AREA_FULL), _f("年份", "year", _YEAR_FULL)],     # 电影
    "2": [_f("地区", "area", _AREA_FULL), _f("年份", "year", _YEAR_FULL)],     # 电视剧
    "3": [_f("地区", "area", _AREA_FULL), _f("年份", "year", _YEAR_TV)],       # 综艺
    "4": [_f("地区", "area", _AREA_ANIME), _f("年份", "year", _YEAR_ANIME)],   # 动漫
}

CLASSES = [
    {"type_id": "1", "type_name": "电影"},
    {"type_id": "2", "type_name": "电视剧"},
    {"type_id": "4", "type_name": "动漫"},
    {"type_id": "3", "type_name": "综艺"},
]


# ============================ 主体 ============================

class Spider(BaseSpider):

    # TVBox Python 运行时会读这两个类属性
    config = {"player": {}, "filter": FILTERS}
    header = {"User-Agent": UA}

    def __init__(self):
        self.host = DOMAINS[0]
        self.key = KEY
        self.ua = UA

    def getName(self):
        return "Jpys"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    # ------------------------ 初始化 ------------------------

    def init(self, extend=""):
        print("============Jpys init: {0}============".format(extend))
        hosts = self._candidates(extend)
        host = self._pick(hosts)
        if host:
            self.host = host
        print("[Jpys] 使用域名: {0}".format(self.host))

    @staticmethod
    def _candidates(extend):
        """ext 里的域名优先级最高，其后是内置的 DOMAINS"""
        hosts = []
        if extend and isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    text = ",".join(v for v in json.loads(text).values() if isinstance(v, str))
                except Exception:                   # noqa: BLE001
                    pass
            for item in text.replace("，", ",").replace("\n", ",").split(","):
                item = item.strip().rstrip("/")
                if not item:
                    continue
                if not item.startswith("http"):
                    item = "https://" + item
                hosts.append(item)
        hosts.extend(DOMAINS)

        seen, out = set(), []
        for h in hosts:
            if h not in seen:
                seen.add(h)
                out.append(h)
        return out

    def _pick(self, hosts):
        """并发探活，按 hosts 原有顺序返回第一个可用的域名"""
        if not hosts:
            return None
        try:
            from concurrent.futures import ThreadPoolExecutor
        except Exception:                           # noqa: BLE001
            for h in hosts:
                if self._alive(h):
                    return h
            return None

        pool = ThreadPoolExecutor(max_workers=min(8, len(hosts)))
        try:
            futures = [pool.submit(self._alive, h) for h in hosts]
            for host, fut in zip(hosts, futures):
                try:
                    if fut.result(timeout=_PROBE_TIMEOUT * 2 + 2):
                        return host
                except Exception:                   # noqa: BLE001
                    continue
            return None
        finally:
            try:
                pool.shutdown(wait=False, cancel_futures=True)
            except TypeError:                       # Python < 3.9
                pool.shutdown(wait=False)

    def _alive(self, host):
        """原 jar checkDomainValid()：HEAD 探活，2xx/3xx 即可用"""
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(host, headers={"User-Agent": self.ua}, method=method)
                with urllib.request.urlopen(req, timeout=_PROBE_TIMEOUT, context=_SSL) as resp:
                    if 200 <= resp.status <= 399:
                        return True
            except urllib.error.HTTPError as err:
                if 200 <= err.code <= 399:
                    return True
            except Exception:                       # noqa: BLE001
                pass
        return False

    # ------------------------ 请求 ------------------------

    def _http(self, url, headers):
        """优先用基类的 fetch（TVBox 内部实现带 cookie/代理），失败再退回 urllib"""
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                rsp = fetch(url, headers=headers, timeout=_TIMEOUT)
                text = getattr(rsp, "text", None)
                if text is not None:
                    return text
                return rsp.content.decode("utf-8", "replace")
            except TypeError:                       # 老版本 fetch 没有 timeout
                pass
            except Exception:                       # noqa: BLE001
                pass
        return _urlopen(url, headers)

    def _api(self, url, qs_tpl):
        """qs_tpl 里用 {key}/{t} 占位，替换后即签名原文"""
        stamp = str(int(time.time() * 1000))
        qs = qs_tpl.replace("{key}", self.key).replace("{t}", stamp)
        headers = {
            "User-Agent": self.ua,
            "sign": make_sign(qs),
            "T": stamp,
            "Deviceid": "Deviceid",
            "Accept": "application/json, text/plain, */*",
        }
        return self._http(url, headers)

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter):
        result = {"class": CLASSES}
        if filter:
            result["filters"] = self.config["filter"]
        result["list"] = self._hot_search()
        return result

    def homeVideoContent(self):
        return {"list": self._hot_search()}

    def _hot_search(self):
        videos = []
        try:
            body = self._api(self.host + "/api/mw-movie/anonymous/home/hotSearch",
                             "key={key}&t={t}")
            for item in (json.loads(body).get("data") or []):
                videos.append(self._vod(item, "vodVersion"))
        except Exception as err:                    # noqa: BLE001
            print("[Jpys] hotSearch 失败: {0}".format(err))
        return videos

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter, extend):
        ext = extend or {}
        if isinstance(ext, str):
            try:
                ext = json.loads(ext)
            except Exception:                       # noqa: BLE001
                ext = {}
        area = _norm(ext.get("area"))
        year = _norm(ext.get("year"))
        page = str(pg or "1")
        tid = str(tid)

        url = ("%s/api/mw-movie/anonymous/video/list"
               "?type1=%s&pageNum=%s&area=%s&year=%s"
               % (self.host, _q(tid), _q(page), _q(area), _q(year)))
        # 注意签名原文的顺序固定为 area/pageNum/type1/year，且用未编码的原始值
        qs = "area=%s&pageNum=%s&type1=%s&year=%s&key={key}&t={t}" % (area, page, tid, year)

        videos, total, pagecount, limit = [], 0, 0, 20
        try:
            data = json.loads(self._api(url, qs))
            data = data.get("data") or {}
            for item in (data.get("list") or []):
                vod = self._vod(item, "vodVersion")
                if vod["vod_name"] in BLOCK_NAMES:
                    continue
                videos.append(vod)
            # 接口带 totalCount / totalPage，能拿到就用准确值
            total = int(data.get("totalCount") or 0)
            pagecount = int(data.get("totalPage") or 0)
            limit = int(data.get("pageSize") or 20)
        except Exception as err:                    # noqa: BLE001
            print("[Jpys] list 失败: {0}".format(err))

        if not pagecount:
            pagecount = (total + limit - 1) // limit if total else 9999

        return {
            "list": videos,
            "page": int(page) if page.isdigit() else 1,
            "pagecount": pagecount,
            "limit": limit,
            "total": total or 999999,
        }

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids)
        url = self.host + "/api/mw-movie/anonymous/video/detail?id=" + _q(vid)
        qs = "id=%s&key={key}&t={t}" % vid

        data = json.loads(self._api(url, qs)).get("data") or {}

        # 简介优先 vodBlurb，其次 vodkaContent（与原实现一致）
        content = data.get("vodBlurb")
        if content in (None, ""):
            content = data.get("vodContent") or ""

        episodes = []
        for ep in (data.get("episodeList") or []):
            name = (ep.get("name") or "").strip()
            nid = ep.get("nid")
            if nid in (None, ""):
                continue
            # 原 jar 的 r.b() 是在 vodId 和 nid 中间异或解出一个 '@'：
            # 播放串 = vodId + "@" + nid，playerContent 再拆开
            episodes.append("%s$%s@%s" % (name or "正片", vid, nid))

        vod = {
            "vod_id": vid,
            "vod_name": data.get("vodName") or "",
            "vod_pic": data.get("vodPic") or "",
            "vod_remarks": data.get("vodRemarks") or "",
            "vod_year": str(data.get("vodYear") or ""),
            "vod_area": data.get("vodArea") or "",
            "vod_actor": data.get("vodActor") or "",
            "vod_director": data.get("vodDirector") or "",
            "vod_class": data.get("vodClass") or "",
            "vod_content": content,
        }
        if episodes:
            vod["vod_play_from"] = "在线播放"
            vod["vod_play_url"] = "#".join(episodes)
        return {"list": [vod]}

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "")
        url = ("%s/api/mw-movie/anonymous/video/searchByWord"
               "?keyword=%s&pageNum=1&pageSize=8" % (self.host, _q(keyword)))
        # 签名原文里 keyword 用未编码的原文
        qs = "keyword=%s&pageNum=1&pageSize=8&key={key}&t={t}" % keyword

        videos = []
        try:
            data = json.loads(self._api(url, qs)).get("data") or {}
            for item in ((data.get("result") or {}).get("list") or []):
                if item.get("vodClass") == "伦理":   # 原实现的过滤
                    continue
                videos.append(self._vod(item, "vodRemarks"))
        except Exception as err:                    # noqa: BLE001
            print("[Jpys] search 失败: {0}".format(err))
        return {"list": videos, "page": 1}

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vipFlags):
        pid = str(pid or "")
        if "$" in pid:                               # 兼容直接传 "片名$vodId@nid"
            pid = pid.split("$", 1)[1]
        parts = pid.split("@")
        vid = parts[0]
        nid = parts[1] if len(parts) > 1 else ""

        url = ("%s/api/mw-movie/anonymous/v2/video/episode/url?id=%s&nid=%s"
               % (self.host, _q(vid), _q(nid)))
        qs = "id=%s&nid=%s&key={key}&t={t}" % (vid, nid)

        play_url = ""
        try:
            data = json.loads(self._api(url, qs)).get("data") or {}
            play_url = ((data.get("list") or [{}])[0] or {}).get("url") or ""
        except Exception as err:                     # noqa: BLE001
            print("[Jpys] episode url 失败: {0}".format(err))

        if play_url.startswith("{"):                 # 少数情况下 url 字段本身是 json
            try:
                play_url = json.loads(play_url).get("url", play_url)
            except Exception:                        # noqa: BLE001
                pass

        return {
            "parse": 0,
            "playUrl": "",
            "url": play_url,
            "header": {
                "User-Agent": self.ua,
                "Origin": self.host,
                "Referer": self.host,
            },
        }

    # ------------------------ 内部 ------------------------

    @staticmethod
    def _vod(item, remark_field):
        # 接口返回的 vodId 是数字，统一转成字符串
        vod_id = item.get("vodId")
        return {
            "vod_id": "" if vod_id is None else str(vod_id),
            "vod_name": item.get("vodName") or "",
            "vod_pic": item.get("vodPic") or "",
            "vod_remarks": item.get(remark_field) or item.get("vodVersion") or "",
        }


# ============================ 本地调试 ============================

if __name__ == "__main__":
    import sys

    argv = sys.argv[1:]
    ext = ""
    if "--ext" in argv:                       # python py_Jpys.py home --ext https://x.com
        idx = argv.index("--ext")
        ext = argv[idx + 1] if len(argv) > idx + 1 else ""
        del argv[idx:idx + 2]

    action = argv[0] if argv else "home"
    arg = argv[1] if len(argv) > 1 else ""

    sp = Spider()
    sp.init(ext)
    out = None

    if action == "home":
        out = sp.homeContent(True)
    elif action == "cate":
        out = sp.categoryContent("1", "1", True, {"area": "中国大陆", "year": "2025"})
    elif action == "search":
        out = sp.searchContent(arg or "复仇", False)
    elif action == "detail":
        out = sp.detailContent([arg])
    elif action == "play":
        out = sp.playerContent("", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:3000])
