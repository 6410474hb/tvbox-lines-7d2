# coding=utf-8
# @header {
#   "title": "HentaiPark(聚合)",
#   "lang": "py",
#   "note": "对接 hentai-node 服务，ext 填服务器地址，例如 http://1.2.3.4:13001"
# }
"""
HentaiPark 聚合源（蜂蜜影视 / 影视+ / DSPlayer / TVBox py 源）v5.5

ext 填服务地址：http://服务器IP:13001
也可以写 JSON：{"base":"http://1.2.3.4:13001","timeout":20,"nav_mode":"site"}

导航（nav_mode）：
    site（默认）一级先按大类排站源入口（[视频] 站名 / [漫画] 站名…），
                 点进某个站源后，顶部筛选就是该站自己的分类，选分类才出内容。
    group        一级只有 7 个大类，点大类后先选站源、再选该站分类（两个筛选）。
    mixed        旧版：大类混合 + 站源入口，不加前缀。

性能：连接复用 + 分类/详情/搜索/解析缓存；详情懒解析，点哪集才解析哪集。
网页墙：只有检测到 Cloudflare/登录/年龄验证时，才返回网页验证入口，
        点开走客户端 WebView 弹窗交互（parse=1 嗅探 + web 字段），用户自己过验证；
        正常站源列表不放验证占位卡片。验证后若宿主提供 WebView Cookie，
        会自动回传服务端再刷新。
"""

import json
import sys
import gzip
import ssl
import time
import threading
import http.client
from urllib.parse import unquote, urlencode, urlsplit

DEFAULT_BASE = "http://127.0.0.1:13001"
TIMEOUT = 15
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


class _Http(object):
    """连接复用。超时不重试（重试只会把等待翻倍），陈旧连接错误才重试一次。"""

    def __init__(self, timeout=TIMEOUT):
        self.timeout = timeout
        self.pool = {}
        self.lock = threading.Lock()

    def close(self, key=None):
        with self.lock:
            if key is None:
                for c in list(self.pool.values()):
                    try:
                        c.close()
                    except Exception:
                        pass
                self.pool = {}
            else:
                c = self.pool.pop(key, None)
                if c:
                    try:
                        c.close()
                    except Exception:
                        pass

    def _conn(self, scheme, host, port):
        key = (scheme, host, port)
        with self.lock:
            c = self.pool.get(key)
            if c is None:
                if scheme == "https":
                    ctx = ssl._create_unverified_context()
                    c = http.client.HTTPSConnection(host, port, timeout=self.timeout, context=ctx)
                else:
                    c = http.client.HTTPConnection(host, port, timeout=self.timeout)
                self.pool[key] = c
            return key, c

    def get_raw(self, url, timeout=None):
        u = urlsplit(url)
        scheme = u.scheme or "http"
        host = u.hostname or ""
        port = u.port or (443 if scheme == "https" else 80)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        headers = {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip",
            "Connection": "keep-alive",
            "Host": u.netloc,
        }
        stale = (http.client.RemoteDisconnected, ConnectionResetError,
                 BrokenPipeError, http.client.BadStatusLine)
        for attempt in (0, 1):
            key = None
            try:
                key, conn = self._conn(scheme, host, port)
                conn.timeout = timeout or self.timeout
                if conn.sock is not None:
                    conn.sock.settimeout(timeout or self.timeout)
                conn.request("GET", path, headers=headers)
                resp = conn.getresponse()
                data = resp.read()
                if (resp.getheader("Connection") or "").lower() == "close":
                    self.close(key)
                if "gzip" in (resp.getheader("Content-Encoding") or "").lower():
                    try:
                        data = gzip.decompress(data)
                    except Exception:
                        pass
                return data
            except stale:
                self.close(key)
                if attempt == 1:
                    raise
            except Exception:
                self.close(key)
                raise
        return b""


try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object


class Spider(_BaseSpider):
    def __init__(self):
        self.base = DEFAULT_BASE
        self.timeout = TIMEOUT
        self.max_tabs = 0
        self.all_sites = False
        self.nav_mode = "site"
        self.web_card = False
        self.play_mode = "proxy"  # 默认不在每站首位放验证卡片，只在真遇到验证墙时出现
        self.site_homepages = {}
        self._cookie_synced_at = {}
        self.http = _Http(TIMEOUT)
        self.cache = {}
        self.cache_ttl = 300

    def init(self, extend=""):
        self.base = self._parse_base(extend)
        self.http.timeout = self.timeout
        return None

    def _parse_base(self, extend):
        raw = ""
        if isinstance(extend, dict):
            raw = str(extend.get("base") or extend.get("api") or extend.get("url") or "")
            if extend.get("timeout"):
                try:
                    self.timeout = max(5, int(extend.get("timeout")))
                except Exception:
                    pass
            if extend.get("max_tabs"):
                try:
                    self.max_tabs = max(0, int(extend.get("max_tabs")))
                except Exception:
                    pass
            if extend.get("all_sites") in (True, 1, "1", "true"):
                self.all_sites = True
            mode = str(extend.get("nav_mode") or "").strip().lower()
            if mode in ("site", "group", "mixed"):
                self.nav_mode = mode
            if extend.get("web_card") in (True, 1, "1", "true"):
                self.web_card = True
            if str(extend.get("play_mode") or "").lower() == "direct":
                self.play_mode = "direct"
        elif isinstance(extend, str):
            raw = extend.strip()
        if not raw:
            return DEFAULT_BASE
        if raw.startswith("{"):
            try:
                return self._parse_base(json.loads(raw))
            except Exception:
                return DEFAULT_BASE
        if "://" in raw:
            scheme = "https" if raw.lower().startswith("https://") else "http"
            rest = raw.split("://", 1)[1].split("/", 1)[0]
            return self._fix_local(scheme + "://" + rest) if rest else DEFAULT_BASE
        return "http://" + raw.rstrip("/")

    @staticmethod
    def _fix_local(u):
        # 本地代理/封面地址无端口时补 13001，连 80 端口必然 Source error
        u = str(u or "")
        for host in ("127.0.0.1", "localhost"):
            for scheme in ("http", "https"):
                prefix = "%s://%s/" % (scheme, host)
                if u.startswith(prefix):
                    return "%s://%s:13001/%s" % (scheme, host, u[len(prefix):])
                if u == "%s://%s" % (scheme, host):
                    return u + ":13001"
        return u

    def _url(self, path, **params):
        q = urlencode({k: v for k, v in params.items() if v not in ("", None)})
        return "%s%s%s" % (self.base.rstrip("/"), path, ("?" + q) if q else "")

    def _get_json(self, url, timeout=None):
        try:
            raw = self.http.get_raw(url, timeout or self.timeout)
        except Exception:
            return {}
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8", "ignore"))
        except Exception:
            txt = raw.decode("utf-8", "ignore")
            try:
                return json.loads(txt[:txt.rfind("}") + 1])
            except Exception:
                return {}

    def _cms(self, _timeout=None, **params):
        return self._get_json(self._url("/api.php/provide/vod/", **params), timeout=_timeout)

    def _memo(self, key, fn, ttl=None):
        ttl = ttl or self.cache_ttl
        now = time.time()
        hit = self.cache.get(key)
        if hit and now - hit[0] < ttl:
            return hit[1]
        val = fn()
        empty = not val or (isinstance(val, dict) and not val.get("list") and not val.get("class"))
        # 验证墙/失败结果只缓存 10 秒，用户过完验证返回刷新立即重试，不被旧结果钉死
        bad = False
        if isinstance(val, dict):
            for item in val.get("list") or []:
                if (str(item.get("vod_id", "")).startswith("web:") or "web_verify" in str(item.get("vod_id", ""))) or \
                        any(w in str(item.get("vod_remarks", "")) for w in ("验证", "登录", "失败")):
                    bad = True
        if len(self.cache) > 200:
            self.cache.clear()
        self.cache[key] = (now - ttl + 10 if (empty or bad) else now, val)
        return val

    # ── 首页分类 ─────────────────────────────────────
    def homeContent(self, filter=False):
        def build():
            kw = {"ac": "list", "full": "1"}
            if self.all_sites:
                kw["all"] = "1"
            d = self._cms(**kw)
            classes = d.get("class") or []
            filters = d.get("filters") or {}
            for c in classes:
                tid0 = str(c.get("type_id", ""))
                if tid0.startswith("s:") and c.get("homepage"):
                    self.site_homepages[tid0[2:]] = str(c.get("homepage"))
            if self.nav_mode == "group":
                return self._home_group(classes, filters)
            out = []
            for c in classes:
                tid = str(c.get("type_id", ""))
                name = str(c.get("type_name", ""))
                if self.nav_mode == "site" and tid.startswith("s:") and c.get("group_label"):
                    name = "[%s] %s" % (c.get("group_label"), name)
                out.append({"type_id": tid, "type_name": name})
            if self.max_tabs and len(out) > self.max_tabs:
                out = out[:self.max_tabs]
            keep = set(c["type_id"] for c in out)
            return {"class": out, "filters": {k: v for k, v in filters.items() if k in keep}}

        try:
            res = self._memo("home:" + self.nav_mode, build, 120)
        except Exception:
            return {"class": [], "filters": {}}
        return res if res.get("class") else {"class": [], "filters": {}}

    def _home_group(self, classes, filters):
        """group 模式：一级大类 → 筛选里先选站源、再选该站分类。"""
        groups = [c for c in classes if str(c.get("type_id", "")).startswith("g:")]
        sites = [c for c in classes if str(c.get("type_id", "")).startswith("s:")]
        out, out_filters = [], {}
        for g in groups:
            gid = str(g.get("type_id", ""))
            gkey = gid[2:]
            out.append({"type_id": gid, "type_name": str(g.get("type_name", ""))})
            site_values = [{"n": "全部（混合）", "v": ""}]
            cat_values = [{"n": "全部分类", "v": ""}]
            for s in sites:
                if str(s.get("group") or "") != gkey:
                    continue
                sid = str(s.get("type_id", ""))
                skey, sname = sid[2:], str(s.get("type_name", sid[2:]))
                site_values.append({"n": sname, "v": skey})
                for f in filters.get(sid) or []:
                    for item in f.get("value") or []:
                        v = str(item.get("v") or "")
                        if v:
                            cat_values.append({
                                "n": "%s · %s" % (sname, item.get("n") or v),
                                "v": "%s@@%s" % (skey, v),
                            })
            out_filters[gid] = [
                {"key": "site", "name": "站源", "value": site_values},
                {"key": "cat", "name": "站内分类", "value": cat_values},
            ]
        return {"class": out, "filters": out_filters}

    # 不提供 homeVideoContent，DsPlayer 首页不显示「推荐」标签，直接从七个板块开始

    # ── 分类列表 ─────────────────────────────────────
    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = int(pg or 1)
        ext = {}
        if isinstance(extend, dict):
            ext = {k: v for k, v in extend.items() if v not in ("", None, [])}
        elif isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        cat = str(ext.get("cat") or "")
        if "@@" in cat:
            site_key, real_cat = cat.split("@@", 1)
            tid, ext = "s:" + site_key, {"cat": real_cat}
        elif str(tid).startswith("g:") and ext.get("site") and cat:
            tid, ext = "s:" + str(ext.get("site")), {"cat": cat}

        if str(tid).startswith("s:"):
            self._sync_cookie(str(tid)[2:])
        cache_key = "cat:%s:%d:%s" % (tid, pg, json.dumps(ext, sort_keys=True, ensure_ascii=False))

        def build():
            params = {"ac": "list", "t": tid, "pg": pg}
            if ext:
                params["extend"] = json.dumps(ext, ensure_ascii=False)
            d = self._cms(**params)
            items = d.get("list") or []
            try:
                pagecount = max(pg, int(d.get("pagecount") or pg))
            except Exception:
                pagecount = pg
            result = {
                "list": self._norm_list(items),
                "page": pg,
                "pagecount": pagecount,
                "limit": int(d.get("limit") or 20),
                "total": int(d.get("total") or len(items)),
            }
            # 站源第一页顶部放网页验证卡片：点开弹窗完成 Cloudflare/登录/年龄验证。
            # 支持 action 的客户端直接开 WebView；不支持的点进去是网页验证详情。
            if self.web_card and pg == 1 and str(tid).startswith("s:"):
                site_key = str(tid)[2:]
                web_url = self.site_homepages.get(site_key) or self._url("/web", k=site_key)
                if not any(str(x.get("vod_id", "")).startswith("web:") for x in result["list"]):
                    result["list"] = [{
                        "vod_id": "web:%s:" % site_key,
                        "vod_name": "🌐 网页验证/登录",
                        "vod_pic": "",
                        "vod_remarks": "Cloudflare/登录/年龄墙点这里",
                        "type_name": "", "vod_year": "", "vod_area": "", "vod_actor": "",
                        "action": json.dumps({"type": "web", "url": web_url, "site": site_key}, ensure_ascii=False),
                    }] + result["list"]
            # 验证墙自动弹窗：服务端带 web 字段就透传；没有就从验证条目合成。
            # 支持的客户端收到 categoryContent 返回里的 web 会直接弹交互界面，
            # 用户不用自己找入口点。正常列表不带 web，不会乱弹。
            web = d.get("web") if isinstance(d.get("web"), dict) else None
            if not web:
                for item in result["list"]:
                    if ("web_verify" in str(item.get("vod_id", "")) or str(item.get("vod_id", "")).startswith("web:")) and item.get("action"):
                        try:
                            act = json.loads(item["action"])
                            if act.get("url"):
                                web = {"url": act["url"], "mode": "view"}
                        except Exception:
                            pass
                        break
            if web and web.get("url"):
                result["web"] = {"url": web["url"], "mode": "view"}
                result["action"] = {"actionId": "web_verify", "type": "web",
                                    "title": "需要完成网页验证", "url": web["url"]}
                result["msg"] = "需要完成网页验证"
            if d.get("filters"):
                result["filters"] = d.get("filters")
            if d.get("class"):
                result["class"] = d.get("class")
            return result

        return self._memo(cache_key, build, 120)

    # ── 详情（懒解析） ───────────────────────────────
    def detailContent(self, ids):
        idv = str(ids[0]) if isinstance(ids, (list, tuple)) and ids else str(ids or "")
        if not idv:
            return {"list": []}
        # 验证弹窗条目被当详情打开时，直接返回网页验证详情+自动弹窗字段
        if "web_verify" in idv:
            try:
                act = json.loads(idv)
                url = str(act.get("url") or "")
            except Exception:
                url = ""
            if url:
                return {"list": [{
                    "vod_id": idv, "vod_name": "网页验证/登录", "vod_pic": "",
                    "type_name": "", "vod_year": "", "vod_area": "",
                    "vod_remarks": "需要网页验证", "vod_actor": "", "vod_director": "",
                    "vod_content": "在弹窗里完成验证/登录后返回刷新。",
                    "vod_play_from": "网页验证",
                    "vod_play_url": "打开网页$" + url,
                    "vod_play_id": url,
                }], "web": {"url": url, "mode": "view"},
                    "action": {"actionId": "web_verify", "type": "web",
                               "title": "需要完成网页验证", "url": url},
                    "msg": "需要完成网页验证"}

        def build():
            d = self._cms(_timeout=20, ac="detail", ids=idv, lazy="1")
            lst = d.get("list") or []
            if not lst:
                # 永不返回空详情，避免客户端点开直接失败；至少给原因提示
                return {"list": [{
                    "vod_id": idv, "vod_name": idv, "vod_pic": "",
                    "type_name": "", "vod_year": "", "vod_area": "",
                    "vod_remarks": "详情加载失败", "vod_actor": "", "vod_director": "",
                    "vod_content": "详情加载失败，可能是站源暂时不可用、需要验证或服务地址不通。请稍后重试，或检查 hentai-node 服务。",
                    "vod_play_from": "提示",
                    "vod_play_url": "提示$data:text/html;charset=utf-8,%3Cmeta%20charset%3D%22utf-8%22%3E%3Cbody%20style%3D%22background%3A%23111%3Bcolor%3A%23ddd%3Bfont%3A16px%20sans-serif%3Bpadding%3A20px%22%3E%E8%AF%A6%E6%83%85%E5%8A%A0%E8%BD%BD%E5%A4%B1%E8%B4%A5%EF%BC%8C%E8%AF%B7%E7%A8%8D%E5%90%8E%E9%87%8D%E8%AF%95%E3%80%82%3C%2Fbody%3E",
                }]}
            v = lst[0]
            result = {"list": [{
                "vod_id": v.get("vod_id", idv),
                "vod_name": str(v.get("vod_name", ""))[:200],
                "vod_pic": self._fix_local(v.get("vod_pic", "")),
                "type_name": v.get("type_name", ""),
                "vod_year": v.get("vod_year", ""),
                "vod_area": v.get("vod_area", ""),
                "vod_remarks": v.get("vod_remarks", ""),
                "vod_actor": v.get("vod_actor", ""),
                "vod_director": v.get("vod_director", ""),
                "vod_content": v.get("vod_content", ""),
                "vod_play_from": v.get("vod_play_from", "线路1"),
                # 超长播放串会撑爆 DsPlayer 的 Binder 传输导致闪退，截断到安全长度
                "vod_play_url": str(v.get("vod_play_url", ""))[:50000].replace("http://127.0.0.1/play", "http://127.0.0.1:13001/play").replace("http://localhost/play", "http://localhost:13001/play").replace("http://127.0.0.1/img", "http://127.0.0.1:13001/img"),
                **({"vod_play_id": v.get("vod_play_id")} if v.get("vod_play_id") else {}),
            }]}
            # 详情遇到验证墙同样自动弹 Web，不等用户点线路
            web = d.get("web") if isinstance(d.get("web"), dict) else None
            if not web and "网页验证" in str(v.get("vod_play_from", "")):
                m = str(v.get("vod_play_url", "")).split("$", 1)
                if len(m) > 1 and m[1].startswith(("http://", "https://")):
                    web = {"url": m[1].split("#")[0], "mode": "view"}
            if web and web.get("url"):
                result["web"] = {"url": web["url"], "mode": "view"}
                result["action"] = {"actionId": "web_verify", "type": "web",
                                    "title": "需要完成网页验证", "url": web["url"]}
                result["msg"] = "需要完成网页验证"
            return result

        return self._memo("detail:" + idv, build, 120)

    def searchContent(self, key, quick=False, pg="1"):
        pg = int(pg or 1)

        def build():
            d = self._cms(wd=key, pg=pg)
            items = d.get("list") or []
            return {
                "list": self._norm_list(items),
                "page": pg,
                "pagecount": max(pg, int(d.get("pagecount") or pg)),
                "total": int(d.get("total") or len(items)),
            }

        return self._memo("search:%s:%d" % (key, pg), build, 120)

    # ── 播放 ─────────────────────────────────────────
    def playerContent(self, flag, pid, vipFlags=None):
        url = str(pid or "")
        if not url:
            return {"parse": 0, "url": "", "header": {}}
        if url.startswith("resolve://"):
            return self._resolve_player(url)
        if url.startswith("web://"):
            return self._web_player(url[len("web://"):])
        if url.startswith("novel://"):
            # 小说阅读器契约（同 legado_t3）：parse=0 + novel://{title,content}
            return {"parse": 0, "url": url, "header": {}}
        if url.startswith("data:text/html") and any(
                k in str(flag or "") for k in ("正文", "阅读", "小说")):
            # 详情直出的正文 HTML 转 novel://，与 T4 播放接口一致，走内置阅读器
            return {"parse": 0, "url": self._data_html_to_novel(url), "header": {}}
        if url.startswith(("pics://", "data:", "magnet:")):
            return {"parse": 0, "url": url, "header": {"User-Agent": UA}}
        if url.startswith(("http://", "https://")):
            # 网页线路或非媒体网页地址：交给客户端 WebView 弹窗交互 + 嗅探，
            # 不要当视频直链播（那只会黑屏）。媒体直链和本服务 /play 代理直放。
            if "网页" in str(flag or "") or not self._is_media_url(url):
                return self._web_player(url)
            return {"parse": 0, "url": self._fix_local(url), "header": {"User-Agent": UA}}
        return {"parse": 0, "url": "", "header": {}}

    def _data_html_to_novel(self, url):
        import html as _html
        import re as _re
        raw = url.split(",", 1)[1] if "," in url else ""
        try:
            doc = unquote(raw)
        except Exception:
            doc = raw
        m = _re.search(r"<h2[^>]*>([^<]*)</h2>", doc, _re.I)
        title = _html.unescape(m.group(1)).strip() if m else ""
        body = _re.sub(r"<style[\s\S]*?</style>", "", doc, flags=_re.I)
        body = _re.sub(r"</p>", "\n\n", body, flags=_re.I)
        body = _re.sub(r"<br\s*/?>", "\n", body, flags=_re.I)
        body = _re.sub(r"<[^>]+>", "", body)
        content = _html.unescape(body).strip()[:60000]
        return "novel://" + json.dumps(
            {"title": title, "content": content}, ensure_ascii=False)

    def _is_media_url(self, url):
        u = url.lower()
        if "/play?u=" in u or "/img?" in u:
            return True
        path = u.split("?", 1)[0]
        return path.endswith((".m3u8", ".mp4", ".m4v", ".mov", ".webm", ".mkv",
                              ".ts", ".m4s", ".mp3", ".m4a", ".aac", ".flac", ".ogg"))

    def _web_player(self, url):
        # DSPlayer/影视+/蜂蜜：parse=1 表示壳子网页嗅探；web 字段表示弹窗开网页交互。
        # 两者一起给，哪个客户端认哪个就走哪个，用户可完成验证/登录并在网页里播。
        return {
            "parse": 1,
            "jx": 0,
            "url": url,
            "web": {"url": url, "mode": "view"},
            "header": {"User-Agent": UA},
        }

    def action(self, action):
        # 列表里的网页验证卡片走这里：返回 web 字段让客户端弹窗开原站网页。
        url = ""
        site_key = ""
        try:
            if isinstance(action, dict):
                url = str(action.get("url") or "")
                site_key = str(action.get("site") or "")
            elif isinstance(action, str) and action.strip().startswith("{"):
                data = json.loads(action)
                url = str(data.get("url") or "")
                site_key = str(data.get("site") or "")
            elif isinstance(action, str) and action.startswith("web:"):
                url = action[4:]
        except Exception:
            url = ""
        if not url and isinstance(action, str) and action.startswith("web:"):
            parts = action.split(":", 2)
            if len(parts) == 3:
                site_key = parts[1]
                try:
                    import base64 as _b64
                    url = _b64.urlsafe_b64decode(parts[2] + "=" * (-len(parts[2]) % 4)).decode("utf-8", "ignore")
                except Exception:
                    url = ""
        if not url and site_key:
            url = self.site_homepages.get(site_key) or self._url("/web", k=site_key)
        if url:
            # DsPlayer action 结果分发认播放结构：parse=1 让壳子开 WebView 嗅探/交互，
            # web 字段给支持弹窗的客户端。两者一起给。
            return {"parse": 1, "jx": 0, "url": url,
                    "web": {"url": url, "mode": "view"},
                    "header": {"User-Agent": UA},
                    "msg": "在弹窗里完成验证/登录后返回刷新"}
        return {"msg": "暂无可打开的网页"}

    # 部分客户端用 actionContent 命名
    def actionContent(self, action):
        return self.action(action)

    def _sync_cookie(self, site_key):
        # 若宿主注入了 WebView Cookie 读取能力（self.net.getCookie 等），
        # 把用户刚在弹窗里完成验证/登录的 Cookie 回传服务端，后续列表直接过墙。
        # 没有该能力的客户端直接跳过，网页里播放/嗅探仍然可用。
        now = time.time()
        if now - self._cookie_synced_at.get(site_key, 0) < 60:
            return
        self._cookie_synced_at[site_key] = now
        homepage = self.site_homepages.get(site_key)
        if not homepage:
            return
        cookie = ""
        try:
            net = getattr(self, "net", None)
            if net is not None and hasattr(net, "getCookie"):
                cookie = str(net.getCookie(homepage) or "")
            elif hasattr(self, "getCookie"):
                cookie = str(self.getCookie(homepage) or "")
        except Exception:
            cookie = ""
        if not cookie:
            return
        try:
            body = json.dumps({"site": site_key, "url": homepage, "cookie": cookie}).encode("utf-8")
            u = urlsplit(self._url("/cookie"))
            conn_cls = __import__("http.client").HTTPSConnection if u.scheme == "https" else __import__("http.client").HTTPConnection
            conn = conn_cls(u.hostname, u.port or (443 if u.scheme == "https" else 80), timeout=5)
            conn.request("POST", u.path or "/cookie", body=body,
                         headers={"Content-Type": "application/json", "User-Agent": UA})
            conn.getresponse().read()
            conn.close()
            self.cache = {k: v for k, v in self.cache.items() if not k.startswith("cat:s:" + site_key)}
        except Exception:
            pass

    def _resolve_player(self, token):
        parts = token[len("resolve://"):].split("/")
        if len(parts) < 3:
            return {"parse": 0, "url": "", "header": {}}
        site_key = unquote(parts[0])
        work_id = unquote(parts[1])
        ep_id = unquote("/".join(parts[2:]))

        def build():
            return self._get_json(
                self._url("/resolve", k=site_key, id=work_id, ep=ep_id),
                timeout=min(max(self.timeout, 10), 12),
            )

        d = self._memo("resolve:" + token, build, 120)
        if not d or not d.get("ok"):
            return {"parse": 0, "url": "", "header": {}}
        header = {"User-Agent": UA}
        for k, v in (d.get("header") or {}).items():
            if str(k).lower() not in ("host", "content-length"):
                header[k] = v
        if d.get("kind") == "web" and d.get("url"):
            return self._web_player(d.get("url"))
        if d.get("kind") in ("novel", "comic", "magnet") and d.get("url"):
            # novel:// 阅读器 / pics:// 图集 / magnet: 直通，不走直连代理判断
            return {"parse": 0, "url": d.get("url"), "header": {}}
        # 直连还是代理由服务端自动判断（签名/校验头/m3u8/直连探测），不用用户配置。
        # 两条路都带齐 Referer 和校验头；判断缺失时默认代理，宁稳勿挂。
        if d.get("preferProxy", True) and d.get("proxyUrl"):
            return {"parse": 0, "url": self._fix_local(d.get("proxyUrl")), "header": header}
        return {"parse": 0, "url": self._fix_local(d.get("url") or d.get("proxyUrl") or ""), "header": header}

    def _norm_list(self, items):
        out = []
        for v in (items or [])[:60]:  # 单页上限，防 Binder 超限闪退
            if isinstance(v, dict):
                out.append({
                    "vod_id": v.get("vod_id", ""),
                    "vod_name": str(v.get("vod_name", ""))[:200],
                    "vod_pic": self._fix_local(v.get("vod_pic", "")),
                    "vod_remarks": v.get("vod_remarks", ""),
                    "type_name": v.get("type_name", ""),
                    "vod_year": v.get("vod_year", ""),
                    "vod_area": v.get("vod_area", ""),
                    "vod_actor": v.get("vod_actor", ""),
                    **({"action": v.get("action")} if v.get("action") else {}),
                    **({"vod_tag": v.get("vod_tag")} if v.get("vod_tag") else {}),
                })
        return out


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_BASE
    sp = Spider()
    sp.init(base)
    t0 = time.time()
    home = sp.homeContent(False)
    tabs = [c for c in home["class"] if c["type_id"].startswith("s:")]
    print("首页：%d 个入口（站源 %d / 大类 %d），用时 %.2fs" % (
        len(home["class"]), len(tabs), len(home["class"]) - len(tabs), time.time() - t0))
    print("  例：" + ", ".join(c["type_name"] for c in home["class"][:8]))
    fl = home.get("filters") or {}
    for tid in ("s:asmrhoney", "s:nhentai", "s:av123"):
        if fl.get(tid):
            print("  %s 站内分类数：%d" % (tid, len(fl[tid][0]["value"])))
    for tid in ("s:asmrhoney", "s:nhentai", "s:av123", "g:video"):
        t1 = time.time()
        cat = sp.categoryContent(tid, 1, False, {})
        print("列表 %-14s %2d 条 用时 %.2fs" % (tid, len(cat["list"]), time.time() - t1))
        if tid == "s:asmrhoney" and cat["list"]:
            t_det = time.time()
            det = sp.detailContent([cat["list"][0]["vod_id"]])
            print("  详情用时 %.2fs（懒解析）" % (time.time() - t_det))
            if det["list"]:
                v = det["list"][0]
                eps = v["vod_play_url"].split("#")
                t_play = time.time()
                pu = sp.playerContent(v["vod_play_from"], eps[0].split("$", 1)[-1])
                print("  播放解析 %.2fs -> %s" % (time.time() - t_play, pu["url"][:100]))
