# coding: utf-8
import re
import json
from urllib.parse import quote
from base.spider import Spider as BaseSpider

UA = ("Mozilla/5.0 (Linux; Android 12; SM-G975F) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")


class Spider(BaseSpider):
    """套路调教视频 wetaolu.pro"""

    CATS = [
        ("juqing", "剧情调教"),
        ("japanese-korean", "日韩无码"),
        ("western", "欧美"),
        ("free", "免费完整"),
        ("zhibo", "直播回放"),
        ("video", "排行榜"),
        ("mistress", "女主天地"),
        ("novel", "SM小说"),
    ]
    CAT_NAME = {
        "juqing": "剧情调教", "japanese-korean": "日韩无码", "western": "欧美",
        "free": "免费完整", "zhibo": "直播回放", "video": "排行榜",
        "n": "小说", "mistress": "女主天地",
    }

    def getName(self):
        return "套路调教视频"

    def getDependence(self):
        return []

    def init(self, extend=""):
        self.host = "https://wetaolu.pro"
        self.cookie = ""
        ext = (extend or "").strip()
        if ext:
            try:
                if ext.startswith("{"):
                    o = json.loads(ext)
                    h = (o.get("host") or "").strip()
                    if h:
                        self.host = h.rstrip("/")
                    self.cookie = (o.get("cookie") or o.get("vip") or "").strip()
                elif ext.startswith("http"):
                    self.host = ext.rstrip("/")
                else:
                    self.cookie = ext
            except Exception:
                self.cookie = ext
        self.ua = UA
        return None

    def _h(self, ref=None):
        h = {"User-Agent": self.ua, "Referer": ref or (self.host + "/")}
        if self.cookie:
            h["Cookie"] = self.cookie
        return h

    def _get(self, url, ref=None, timeout=12):
        try:
            r = self.fetch(url, headers=self._h(ref), timeout=timeout)
            if r is not None and r.text:
                return r.text
        except Exception as e:
            self.log("fetch fail: %s | %s" % (url, e))
        return ""

    def _clean(self, s):
        if not s:
            return ""
        s = re.sub(r"<svg[\s\S]*?</svg>", " ", s)
        s = re.sub(r"<[^>]+>", " ", s)
        s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
        s = s.replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", s).strip()

    def _meta(self, html, marker):
        i = html.find(marker)
        if i < 0:
            return ""
        k = html.rfind("<span", 0, i)
        if k < 0:
            k = i
        j = html.find("</span>", i)
        if j < 0:
            return ""
        seg = html[k:j]
        seg = re.sub(r"<svg[\s\S]*?</svg>", "", seg, flags=re.S)
        seg = re.sub(r"<[^>]+>", " ", seg)
        seg = seg.replace("&nbsp;", " ")
        return re.sub(r"\s+", " ", seg).strip()

    def _cut(self, html, pat):
        ms = list(re.finditer(pat, html))
        res = []
        for i, m in enumerate(ms):
            if i + 1 < len(ms):
                end = ms[i + 1].start()
            else:
                end = min(len(html), m.end() + 4000)
            res.append((m, html[m.end():end]))
        return res

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        classes = [{"type_id": k, "type_name": n} for k, n in self.CATS]
        filters = {}
        if filter:
            vals = [{"n": "最新上架", "v": "new"},
                    {"n": "最多观看", "v": "hot"},
                    {"n": "最多收藏", "v": "favorites"}]
            for k, _ in self.CATS:
                if k in ("mistress", "novel"):
                    continue
                filters[k] = [{"key": "sort", "name": "排序", "value": vals}]
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        html = self._get(self.host + "/")
        return {"list": self._videos(html)}

    # ---------------- 列表解析 ----------------
    def _main_grid(self, html):
        i = html.find('<div class="grid grid-cols-2')
        if i < 0:
            return html
        j = html.find('<div class="grid grid-cols-2', i + 10)
        return html[i:j] if j > i else html[i:]

    def _videos(self, html, main=False):
        out = []
        if not html:
            return out
        if main:
            html = self._main_grid(html)
        seen = set()
        for m, body in self._cut(html, r'<a\s+href="(?:https?:)?//wetaolu\.pro/v/(\d+)"([^>]*)>'):
            vid, attrs = m.group(1), m.group(2)
            if vid in seen:
                continue
            tm = re.search(r'title="([^"]{2,200})"', attrs)
            name = tm.group(1).strip() if tm else ""
            if not name:
                a2 = re.search(r'alt="([^"]{2,200})"', body)
                name = a2.group(1).strip() if a2 else ""
            if not name:
                s2 = re.search(r'<span[^>]*>([^<]{2,150})</span>', body)
                name = self._clean(s2.group(1)) if s2 else ""
            if not name:
                continue
            seen.add(vid)
            pm = re.search(r'(?:data-src|src)="(https?://[^"]+?\.(?:webp|jpg|jpeg|png))"', body)
            pic = pm.group(1) if pm else ("https://tl.skylines.pro/covers/%s.webp" % vid)
            dm = re.search(r'rounded-lg[^"]*"[^>]*>\s*([0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?)\s*<', body)
            dur = dm.group(1) if dm else ""
            vm = re.search(r'</svg>\s*<span>\s*([\d.]+[KMWkmw]?)\s*</span>', body)
            views = vm.group(1) if vm else ""
            remark = ""
            if dur and views:
                remark = "%s | %s" % (views, dur)
            elif dur:
                remark = dur
            out.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remark,
            })
        return out

    def _novels(self, html):
        out = []
        if not html:
            return out
        seen = set()
        for m, body in self._cut(html, r'<a\s+href="(?:https?:)?//wetaolu\.pro/n/(\d+)"([^>]*)>'):
            nid = m.group(1)
            if nid in seen:
                continue
            h3 = re.search(r'<h3[^>]*>([\s\S]{0,150}?)</h3>', body)
            name = self._clean(h3.group(1)) if h3 else ""
            if not name:
                continue
            seen.add(nid)
            intro = re.search(r'<p[^>]*>([\s\S]{0,400}?)</p>', body)
            out.append({
                "vod_id": "n_" + nid,
                "vod_name": name,
                "vod_pic": "",
                "vod_remarks": "小说",
                "vod_content": self._clean(intro.group(1))[:140] if intro else "",
            })
        return out

    def _mistress(self, html):
        out = []
        if not html:
            return out
        seen = set()
        for m, body in self._cut(html, r'<a\s+href="(?:https?:)?//wetaolu\.pro/mistress/(\d+)"([^>]*)>'):
            mid = m.group(1)
            if mid in seen:
                continue
            am = re.search(r'alt="([^"]{2,60})"', body)
            if not am:
                am = re.search(r'title="([^"]{2,60})"', m.group(2))
            name = am.group(1).strip() if am else ""
            if not name:
                nm = re.search(r'<h3[^>]*>([^<]{2,40})</h3>', body) or \
                     re.search(r'<span[^>]*>([^<]{2,40})</span>', body)
                name = self._clean(nm.group(1)) if nm else ("女主 " + mid)
            pm = re.search(r'(?:data-src|src)="(https?://[^"]+)"', body)
            pic = pm.group(1) if pm else ""
            seen.add(mid)
            out.append({
                "vod_id": "mid_" + mid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": "女主",
                "vod_tag": "folder",
                "style": {"type": "rect", "ratio": 1},
            })
        return out

    def _page(self, items, pg, folder=False, fixed=False):
        n = len(items)
        if folder or fixed:
            pc = pg if not fixed else 1
        else:
            pc = pg if n == 0 else pg + 1
        return {"list": items, "page": pg, "pagecount": pc, "limit": max(n, 20), "total": n}

    # ---------------- 分类 ----------------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        tid = (tid or "").strip()

        if tid.startswith("mid_"):
            html = self._get("%s/mistress/%s" % (self.host, tid[4:]))
            return self._page(self._videos(html), pg)

        if tid == "novel":
            html = self._get("%s/n?page=%d" % (self.host, pg))
            return self._page(self._novels(html), pg)

        if tid == "mistress":
            html = self._get("%s/mistress?page=%d" % (self.host, pg))
            return self._page(self._mistress(html), pg, folder=True)

        sort = ""
        try:
            sort = (extend or {}).get("sort") or ""
        except Exception:
            sort = ""
        url = "%s/%s?page=%d" % (self.host, tid, pg)
        if sort:
            url += "&sort=" + sort
        html = self._get(url)
        return self._page(self._videos(html, main=True), pg, fixed=(tid == "free"))

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        vid = (ids or [""])[0]
        if not vid:
            return {"list": []}
        if vid.startswith("n_"):
            return self._novel_detail(vid)

        html = self._get("%s/v/%s" % (self.host, vid), ref=self.host + "/")
        if not html:
            return {"list": []}

        name = ""
        h1 = re.search(r"<h1[^>]*>([\s\S]{0,200}?)</h1>", html)
        if h1:
            name = self._clean(h1.group(1))
        if not name:
            og = re.search(r'property="og:title"\s+content="([^"]{2,200})"', html)
            name = og.group(1) if og else "视频 " + vid

        pic = ""
        ogp = re.search(r'property="og:image"\s+content="([^"]+)"', html)
        if ogp:
            pic = ogp.group(1)
        if not pic:
            pic = "https://tl.skylines.pro/thumbnails/%s.jpg" % vid

        dur = self._meta(html, 'title="视频时长"')
        dur = re.sub(r"[^0-9:]", "", dur)
        views = self._meta(html, 'title="观看次数"')
        views = re.sub(r"[^0-9.KMWkmw]", "", views)
        uptime = self._meta(html, 'title="更新时间"')
        uptime = re.sub(r"[^0-9\-]", "", uptime)

        cat = ""
        mc = re.search(r'title="分类"\s+href="https?://wetaolu\.pro/([a-z\-]+)"', html)
        if mc:
            cat = self.CAT_NAME.get(mc.group(1), mc.group(1))

        mistress = ""
        mm = re.search(r'title="女主"\s+href="https?://wetaolu\.pro/mistress/(\d+)"([^>]*)>([\s\S]{0,200}?)</a>', html)
        if mm:
            nm = self._clean(mm.group(3))
            mistress = nm if nm else ("女主" + mm.group(1))

        sm = re.search(r'const\s+source\s*=\s*"([^"]+)"', html)
        src = ""
        if sm:
            src = sm.group(1).replace("\\/", "/").replace("\\u0026", "&").strip()

        is_preview = ("preview_mp4" in src) or ("/snapshots/" in src)
        play_from = "试看60秒" if is_preview else "完整"
        play_url = "正片$" + src if src else ""

        parts = []
        if dur:
            parts.append("时长 " + dur)
        if views:
            parts.append("播放 " + views)
        if mistress:
            parts.append("女主 " + mistress)
        if cat:
            parts.append("分类 " + cat)
        if uptime:
            parts.append("更新 " + uptime)
        if is_preview:
            parts.append("本站仅提供60秒试看片段，完整版需站方VIP")
        content = " · ".join(parts)

        remark = "试看60秒" if is_preview else "完整"
        if dur:
            remark = "%s %s" % (remark, dur)

        vod = {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "type_name": cat or "调教视频",
            "vod_year": uptime[:4] if uptime else "",
            "vod_area": "",
            "vod_remarks": remark,
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return {"list": [vod]}

    def _novel_detail(self, vid):
        nid = vid[2:] if vid.startswith("n_") else vid
        html = self._get("%s/n/%s" % (self.host, nid), ref=self.host + "/n")
        name = ""
        h1 = re.search(r"<h1[^>]*>([\s\S]{0,200}?)</h1>", html)
        if h1:
            name = self._clean(h1.group(1))
        if not name:
            t = re.search(r"<title>([\s\S]{0,120}?)</title>", html)
            name = self._clean(t.group(1)).split("-")[0] if t else ("小说 " + nid)
        intro = re.search(r'<div[^>]*class="[^"]*novel-body[^"]*"[\s\S]{0,400}?<pre[^>]*>([\s\S]{0,200})', html)
        content = self._clean(intro.group(1))[:120] if intro else "点击阅读全文。"
        vod = {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": "",
            "type_name": "SM小说",
            "vod_remarks": "小说",
            "vod_content": content,
            "vod_play_from": "小说阅读",
            "vod_play_url": "全文$" + vid,
        }
        return {"list": [vod]}

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick, pg="1"):
        try:
            p = int(pg or 1)
        except Exception:
            p = 1
        kw = quote((key or "").strip())
        url = "%s/search?q=%s&page=%d" % (self.host, kw, p)
        html = self._get(url, ref=self.host + "/")
        items = self._videos(html)
        if not items and p > 1:
            return {"list": [], "page": p}
        return {"list": items, "page": p}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        pid = (id or "").strip()
        if pid.startswith("n_"):
            return self._novel_play(pid)
        header = {"User-Agent": self.ua, "Referer": self.host + "/"}
        return {"parse": 0, "playUrl": "", "url": pid, "header": header}

    def _novel_play(self, vid):
        nid = vid[2:] if vid.startswith("n_") else vid
        html = self._get("%s/n/%s" % (self.host, nid), ref=self.host + "/n")
        content = ""
        m = re.search(r'<pre[^>]*class="[^"]*whitespace[^"]*"[^>]*>([\s\S]*?)</pre>', html)
        if not m:
            m = re.search(r'<div[^>]*class="[^"]*novel-body[^"]*"[^>]*>([\s\S]*?)</div>', html)
        if m:
            raw = m.group(1)
            raw = raw.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
            raw = re.sub(r"<[^>]+>", "", raw)
            raw = raw.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
            raw = raw.replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
            content = re.sub(r"\n{3,}", "\n\n", raw).strip()
        if not content:
            content = "正文解析失败，请稍后重试。"
        title = ""
        h1 = re.search(r"<h1[^>]*>([\s\S]{0,200}?)</h1>", html)
        if h1:
            title = self._clean(h1.group(1))
        return {
            "parse": 0,
            "playUrl": "",
            "url": "novel://" + json.dumps({"title": title or "阅读", "content": content},
                                           ensure_ascii=False),
            "header": "",
        }

    # ---------------- 其它 ----------------
    def localProxy(self, param):
        return [404, "text/plain", "", {}]

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return None

    def destroy(self):
        return None
