# -*- coding: utf-8 -*-
import sys
import re
import json
import gzip
import time
import threading
import traceback
import urllib.request
import urllib.parse
from html import unescape

sys.path.append('..')
from base.spider import Spider

try:
    from java import jclass, dynamic_proxy
except ImportError:
    jclass = None
    dynamic_proxy = None

_WV_PROXY = {}
_CHALLENGE = ("just a moment", "attention required", "checking your browser")


def _ensure_wv_proxy():
    if _WV_PROXY:
        return _WV_PROXY
    Runnable = jclass("java.lang.Runnable")
    ValueCallback = jclass("android.webkit.ValueCallback")

    class _Run(dynamic_proxy(Runnable)):
        def run(self):
            fn = getattr(self, "_fn", None)
            if fn:
                try:
                    fn()
                except Exception:
                    print("[xszav] UI任务异常:\n" + traceback.format_exc())

    class _Cb(dynamic_proxy(ValueCallback)):
        def onReceiveValue(self, v):
            fn = getattr(self, "_fn", None)
            if fn:
                try:
                    fn(v)
                except Exception:
                    print("[xszav] 回调异常:\n" + traceback.format_exc())

    _WV_PROXY["run"] = _Run
    _WV_PROXY["cb"] = _Cb
    return _WV_PROXY


class Spider(Spider):
    host = "https://cn.xsz-av.com"
    UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
    PLAY_H = {"User-Agent": UA, "Origin": host, "Referer": host + "/"}
    CATS = [("japanese", "最新更新"), ("uncensored-leak", "无码流出"),
            ("uncensored", "无码影片"), ("amateur", "素人"), ("chinese", "中国"),
            ("korean", "韩国"), ("western", "欧美"), ("hanime", "动漫"),
            ("actresses", "女优一览"), ("tags", "标签云")]
    SORTS = [("", "最新"), ("bw", "正在观看"), ("mv", "最多观看"),
             ("tf", "最受欢迎"), ("lg", "最长")]

    def init(self, extend=""):
        self._wv = None
        self._wv_lay = None
        self._wv_keep = []
        self._m3u8 = {}

    def getName(self):
        return "XSZAV"

    def homeContent(self, filter):
        cls = [{"type_id": i, "type_name": n} for i, n in self.CATS]
        fl = {i: [{"key": "sort", "name": "排序",
                   "value": [{"n": n, "v": v} for v, n in self.SORTS]}]
              for i, n in self.CATS if i not in ("actresses", "tags")}
        return {"class": cls, "filters": fl, "list": self._vods(self._page(self.host + "/"))}

    def categoryContent(self, tid, pg, filter, extend):
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        sort = extend.get("sort", "") if isinstance(extend, dict) else ""
        p = self._pg(pg)
        if tid == "actresses":
            h = self._page(self.host + "/actresses?page=%d" % p)
            return {"page": p, "pagecount": self._pages(h, p), "limit": 30, "total": 0,
                    "list": self._dirs(h, "actresses")}
        if tid == "tags":
            h = self._page(self.host + "/tags")
            return {"page": 1, "pagecount": 1, "limit": 16, "total": 16,
                    "list": self._dirs(h, "tags")}
        url = self.host + "/videos/" + tid
        if sort:
            url += "?o=" + sort
        url += ("&" if sort else "?") + "page=%d" % p
        h = self._page(url)
        return {"page": p, "pagecount": self._pages(h, p), "limit": 12, "total": 0,
                "list": self._vods(h)}

    def searchContent(self, key, quick, pg):
        p = self._pg(pg)
        kw = urllib.parse.quote(urllib.parse.unquote(key or ""))
        h = self._page(self.host + "/search/" + kw + ("?page=%d" % p if p > 1 else ""))
        return {"page": p, "pagecount": self._pages(h, p), "limit": 12, "total": 0,
                "list": self._vods(h)}

    def detailContent(self, ids):
        vid = (ids[0] if ids else "") or ""
        if vid.isdigit():
            vid = "/video/" + vid
        if vid.startswith("a:") or vid.startswith("t:"):
            return self._dir_detail(vid)
        if not re.fullmatch(r"/video/\d+", vid):
            return {"list": []}
        h = self._page(self.host + vid)
        m3 = self._m3u8_of(h)
        if m3:
            self._m3u8[vid] = m3
        mh = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", h or "")
        nm = self._clean(mh.group(1)) if mh else ""
        iid = vid.rsplit("/", 1)[-1]
        return {"list": [{"vod_id": vid, "vod_name": nm or vid,
                          "vod_pic": "https://img.xszcdn.net/w_330/media/videos/tmb6/%s/default.jpg" % iid,
                          "vod_play_from": "XSZAV", "vod_play_url": "正片$" + vid}]}

    def playerContent(self, flag, id, vipFlags):
        pid = id or ""
        if pid.isdigit():
            pid = "/video/" + pid
        if not re.fullmatch(r"/video/\d+", pid):
            return {"parse": 0, "playUrl": "", "url": "", "header": {}}
        m3 = self._m3u8.get(pid)
        if not m3:
            m3 = self._m3u8_of(self._page(self.host + pid))
        if m3:
            self._m3u8[pid] = m3
        return {"parse": 0, "jx": 0, "playUrl": "", "url": m3 or "",
                "header": dict(self.PLAY_H), "format": "application/x-mpegURL"}

    def destroy(self):
        if jclass is None or self._wv is None:
            return

        def _kill(act):
            try:
                if self._wv_lay is not None and self._wv_lay.getParent() is not None:
                    self._wv_lay.getParent().removeView(self._wv_lay)
                self._wv.destroy()
            except Exception:
                print("[xszav] WebView销毁异常:\n" + traceback.format_exc())
            self._wv = None
            self._wv_lay = None

        self._run_ui(_kill)

    def _dir_detail(self, dvid):
        kind, key = dvid[0], dvid[2:]
        prefix = "/actresses/" if kind == "a" else "/tags/"
        h = self._page(self.host + prefix + key)
        mh = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", h or "")
        nm = self._clean(mh.group(1)) if mh else unescape(urllib.parse.unquote(key))
        eps = ["%s$%s" % (re.sub(r"[$#]", " ", v["vod_name"])[:40], v["vod_id"])
               for v in self._vods(h)]
        if not eps:
            return {"list": []}
        return {"list": [{"vod_id": dvid, "vod_name": nm,
                          "vod_pic": self.host + "/logo.png",
                          "vod_play_from": "她的影片" if kind == "a" else "标签影片",
                          "vod_play_url": "#".join(eps)}]}

    def _vods(self, html):
        out, seen = [], set()
        for blk in re.split(r'<div class="thumbnail"', html or "")[1:]:
            b = blk[:3500]
            m = re.search(r'href="/video/(\d+)"', b)
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            im = re.search(r'<img[^>]+(?:data-src|src)="(https://img\.xszcdn\.net[^"]+)"', b)
            tm = re.search(r"<span[^>]*>\s*([\d:]+)\s*</span>", b)
            am = re.search(r'alt="([^"]*)"', b)
            out.append({"vod_id": "/video/" + vid,
                        "vod_name": unescape((am.group(1) if am else "").strip()) or vid,
                        "vod_pic": im.group(1) if im else
                        "https://img.xszcdn.net/w_330/media/videos/tmb6/%s/default.jpg" % vid,
                        "vod_remarks": tm.group(1) if tm else ""})
        return out

    def _dirs(self, html, kind):
        prefix = "/%s/" % kind
        out, seen = [], set()
        for m in re.finditer(r'href="(%s[^"]+)"' % re.escape(prefix), html or ""):
            path = m.group(1)
            if "?" in path or path in seen:
                continue
            seen.add(path)
            name = unescape(urllib.parse.unquote(path[len(prefix):])).strip()
            if not name:
                continue
            out.append({"vod_id": ("a:" if kind == "actresses" else "t:") + path[len(prefix):],
                        "vod_name": name, "vod_pic": self.host + "/logo.png"})
        return out

    @staticmethod
    def _m3u8_of(html):
        m = re.search(r'<video[^>]+src="(/media/v_[0-9a-f]+\.m3u8)"', html or "")
        return (Spider.host + m.group(1)) if m else ""

    @staticmethod
    def _pages(html, cur):
        ms = re.findall(r"[?&]page=(\d+)", html or "")
        mx = max((int(x) for x in ms), default=0)
        return mx if mx >= cur else cur

    @staticmethod
    def _pg(pg):
        try:
            p = int(pg)
        except Exception:
            p = 1
        return max(p, 1)

    @staticmethod
    def _clean(s):
        s = re.sub(r"<!--[\s\S]*?-->", "", s or "")
        return unescape(re.sub(r"<[^>]+>", "", s)).strip()

    def _page(self, url):
        h = self._wv_page(url)
        if h:
            return h
        self._wv_reset()
        return self._wv_page(url)

    def _wv_page(self, url):
        if jclass is None:
            return self._plain_page(url)
        try:
            Looper = jclass("android.os.Looper")
            if Looper.myLooper() == Looper.getMainLooper():
                print("[xszav] 主线程禁止同步等待WebView, 降级urllib: " + url)
                return self._plain_page(url)
        except Exception:
            return self._plain_page(url)
        box, evt = {}, threading.Event()

        def done(h):
            box["h"] = h
            evt.set()

        if not self._run_ui(lambda act: self._wv_load(act, url, done)):
            return self._plain_page(url)
        evt.wait(60)
        return box.get("h", "")

    def _plain_page(self, url):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": self.UA, "Accept-Language": "zh-CN,zh;q=0.9"})
            resp = urllib.request.urlopen(req, timeout=15)
            raw = resp.read()
            if "gzip" in (resp.headers.get("Content-Encoding") or "").lower():
                raw = gzip.decompress(raw)
            return raw.decode("utf-8", "ignore")
        except Exception as e:
            print("[xszav] urllib直连失败(CF拦截属正常, 壳内走WebView) %s: %s" % (url, e))
            return ""

    def _run_ui(self, fn):
        try:
            p = _ensure_wv_proxy()
            Handler = jclass("android.os.Handler")
            Looper = jclass("android.os.Looper")
            r = p["run"]()
            r._fn = lambda: fn(self._activity())
            Handler(Looper.getMainLooper()).post(r)
            return True
        except Exception:
            print("[xszav] UI投递失败:\n" + traceback.format_exc())
            return False

    @staticmethod
    def _activity():
        try:
            AT = jclass("java.lang.Class").forName("android.app.ActivityThread")
            cur = AT.getMethod("currentActivityThread").invoke(None)
            f = AT.getDeclaredField("mActivities")
            f.setAccessible(True)
            vals = f.get(cur).values().toArray()
            for r in vals:
                rc = r.getClass()
                pf = rc.getDeclaredField("paused")
                pf.setAccessible(True)
                if not pf.getBoolean(r):
                    af = rc.getDeclaredField("activity")
                    af.setAccessible(True)
                    a = af.get(r)
                    if a:
                        return a
        except Exception:
            print("[xszav] 取Activity失败:\n" + traceback.format_exc())
        return None

    def _wv_load(self, act, url, done):
        try:
            if act is None:
                done("")
                return
            wv = self._wv
            if wv is None:
                wv = self._wv_create(act)
            st = {"n": 0, "done": False, "url": url}

            def finish(h):
                if not st["done"]:
                    st["done"] = True
                    done(h)

            def grab():
                if st["done"]:
                    return
                try:
                    p = _ensure_wv_proxy()
                    cb = p["cb"]()
                    cb._fn = lambda v: self._wv_check(v, st, finish, sched)
                    self._keep(cb)
                    wv.evaluateJavascript(
                        "(function(){var h=document.documentElement.outerHTML||'';"
                        "return JSON.stringify({rs:document.readyState,"
                        "t:document.title||'',h:h});})()", cb)
                except Exception:
                    print("[xszav] evaluateJavascript异常:\n" + traceback.format_exc())
                    finish("")

            def sched():
                try:
                    p = _ensure_wv_proxy()
                    Handler = jclass("android.os.Handler")
                    Looper = jclass("android.os.Looper")
                    r = p["run"]()
                    r._fn = grab
                    self._keep(r)
                    Handler(Looper.getMainLooper()).postDelayed(r, 1200)
                except Exception:
                    finish("")

            wv.loadUrl(url)
            sched()
        except Exception:
            print("[xszav] WebView加载异常:\n" + traceback.format_exc())
            done("")

    def _wv_check(self, v, st, finish, sched):
        if st["done"]:
            return
        d = None
        try:
            if v and v != "null":
                d = json.loads(v)
                if isinstance(d, str):
                    d = json.loads(d)
        except Exception:
            d = None
        html = d.get("h", "") if isinstance(d, dict) else ""
        rs = str(d.get("rs", "")) if isinstance(d, dict) else ""
        title = str(d.get("t", "")).lower() if isinstance(d, dict) else ""
        if (rs in ("interactive", "complete") and len(html) >= 400
                and not any(k in title for k in _CHALLENGE)):
            print("[xszav] WebView取到正文 len=%d %s" % (len(html), st["url"]))
            finish(html)
            return
        st["n"] += 1
        if st["n"] >= 45:
            print("[xszav] WebView %d次探测未取到正文: %s" % (st["n"], st["url"]))
            finish("")
            return
        sched()

    def _wv_create(self, act):
        WebView = jclass("android.webkit.WebView")
        WebViewClient = jclass("android.webkit.WebViewClient")
        FrameLayout = jclass("android.widget.FrameLayout")
        CookieManager = jclass("android.webkit.CookieManager")
        wv = WebView(act)
        wv.getSettings().setJavaScriptEnabled(True)
        wv.getSettings().setDomStorageEnabled(True)
        wv.getSettings().setLoadWithOverviewMode(True)
        wv.getSettings().setUseWideViewPort(True)
        CookieManager.getInstance().setAcceptCookie(True)
        wv.setWebViewClient(WebViewClient())
        lay = FrameLayout(act)
        lay.addView(wv, FrameLayout.LayoutParams(1, 1))
        act.getWindow().getDecorView().addView(lay)
        self._wv = wv
        self._wv_lay = lay
        self._keep(wv, lay)
        return wv

    def _wv_reset(self):
        if jclass is None:
            return
        old_wv, old_lay = self._wv, self._wv_lay
        self._wv = None
        self._wv_lay = None

        def _kill(act):
            try:
                if old_lay is not None and old_lay.getParent() is not None:
                    old_lay.getParent().removeView(old_lay)
                old_wv.destroy()
            except Exception:
                pass

        if old_wv is not None:
            self._run_ui(_kill)

    def _keep(self, *objs):
        self._wv_keep.extend([o for o in objs if o is not None])
        if len(self._wv_keep) > 40:
            del self._wv_keep[:20]
