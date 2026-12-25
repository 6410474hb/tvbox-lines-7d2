# -*- coding: utf-8 -*-
# TVBox Python 影视源：汪汪队AV v1.0
# ============================================================
# 站点：https://9952.wwd1314.icu/（汪汪队AV）
# 分类：/video_list/{id}/{pg}/index.html（31个，id 2-32）
# 卡片：<li class="article"><a href="/video_detail/{vid}/{catid}/index.html">
#       <img src="封面" alt="标题">
# 详情：/video_detail/{vid}/{catid}/index.html（catid 必需，错了会302）
# 播放：/video_conter/{vid}/{catid}/index.html
#       -> iframe /Static/Home/VideoJS/index.php?Play={m3u8}&Cover={封面}
# 搜索：/?m=search*{kw}，翻页 /?m=search*{kw}*{pg}
# vod_id 编码：{vid}@{catid}
import sys
import ssl
import time
import json
import re
import urllib.request
import urllib.parse
from http.cookiejar import CookieJar

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    def __init__(self):
        self.site_url = "https://9952.wwd1314.icu"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        self.cookie_jar = CookieJar()
        self.opener = self._build_opener()
        self.cats = [
            ("2", "主播秀色"), ("3", "日本有码"), ("4", "日本无码"),
            ("5", "中文字幕"), ("6", "童颜巨乳"), ("7", "性感人妻"),
            ("8", "强奸乱伦"), ("9", "欧美情色"), ("10", "三级伦理"),
            ("11", "卡通动漫"), ("12", "丝袜OL"), ("13", "自拍偷拍"),
            ("14", "日本片商"), ("15", "剧情介绍"), ("16", "网曝系列"),
            ("17", "同性恋"), ("18", "探花嫖娼"), ("19", "国产人妻"),
            ("20", "国产SM"), ("21", "国产丝袜"), ("22", "麻豆传媒"),
            ("23", "国产乱伦"), ("24", "明星换脸"), ("25", "主奴调教"),
            ("26", "凌辱快感"), ("27", "多人群交"), ("28", "角色剧情"),
            ("29", "港台辣妹"), ("30", "重口性癖"), ("31", "变性伪娘"),
            ("32", "VR视角"),
        ]
        self._throttle = 0.5
        self._last_req = 0.0

    def _build_opener(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        https_handler = urllib.request.HTTPSHandler(context=ctx)
        cookie_handler = urllib.request.HTTPCookieProcessor(self.cookie_jar)
        return urllib.request.build_opener(https_handler, cookie_handler)

    def _fetch(self, url, retry=2, referer=None):
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        gap = time.time() - self._last_req
        if gap < self._throttle:
            time.sleep(self._throttle - gap)
        self._last_req = time.time()
        import http.client
        for i in range(retry + 1):
            try:
                req = urllib.request.Request(url, headers=headers)
                with self.opener.open(req, timeout=15) as resp:
                    raw = resp.read()
                    try:
                        html = raw.decode("utf-8", errors="ignore")
                    except Exception:
                        html = ""
                    return {"success": True, "html": html,
                            "code": resp.getcode(), "url": resp.geturl()}
            except http.client.IncompleteRead as e:
                if e.partial:
                    try:
                        h = e.partial.decode("utf-8", errors="ignore")
                    except Exception:
                        h = ""
                    return {"success": True, "html": h, "code": 200, "url": url}
            except Exception as e:
                if i == retry:
                    return {"success": False, "html": "", "code": 0,
                            "url": url, "error": str(e)}
                time.sleep(1)
        return {"success": False, "html": "", "code": 0, "url": url}

    def _fetch_html(self, url, must_contain=None, referer=None):
        html_data = ""
        for _ in range(3):
            res = self._fetch(url, referer=referer)
            html_data = res.get("html", "")
            if res.get("success") and (not must_contain
                                       or must_contain in html_data):
                return html_data
        return html_data

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        import html as html_mod
        text = html_mod.unescape(text)
        return re.sub(r"<[^>]+>", "", text).strip()

    def _abs_url(self, url):
        if not url:
            return ""
        url = url.strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.site_url, url)

    # ============ 封面提取（懒加载优先） ============
    def _extract_cover(self, inner):
        if not inner:
            return ""
        for im in re.finditer(r"<img[^>]+>", inner, re.I):
            tag = im.group(0)
            # 跳过播放图标等站内小图
            if "/Template/" in tag:
                continue
            for attr in ("data-src", "data-original", "data-lazy-src",
                         "data-echo", "data-url", "srcset", "src"):
                am = re.search(r"%s\s*=\s*[\"']([^\"']+)[\"']" % attr,
                               tag, re.I)
                if not am:
                    continue
                cand = am.group(1).strip().split()[0]
                if not cand or cand.startswith("data:"):
                    continue
                low = cand.lower()
                if any(k in low for k in ("loading.gif", "placeholder",
                                          "blank.", "pixel.", "spinner",
                                          "/template/")):
                    continue
                return self._abs_url(cand)
        return ""

    # ============ 列表解析 ============
    def _parse_vod_list(self, html_data):
        cards, seen = [], set()
        if not html_data:
            return cards
        # 卡片：<li ...><a href="/video_detail/{vid}/{catid}/index.html">...<img>
        for m in re.finditer(
                r'<li[^>]*>\s*<a[^>]*href="/video_detail/(\d+)/(\d+)/index\.html"[^>]*>(.*?)</a>',
                html_data, re.S | re.I):
            vid, catid, inner = m.group(1), m.group(2), m.group(3)
            if vid in seen:
                continue
            seen.add(vid)
            # 标题：img alt 优先
            title = ""
            tm = re.search(r'alt="([^"]{2,120})"', inner)
            if tm:
                title = tm.group(1).strip()
            if not title:
                hm = re.search(r"<h2[^>]*>(.*?)</h2>", inner, re.S | re.I)
                if hm:
                    title = self._clean(hm.group(1))
            title = self._clean(title)
            if not title:
                continue
            pic = self._extract_cover(inner)
            # 观看数
            remarks = ""
            rm = re.search(
                r'class="statusIco[^"]*"[^>]*>([^<]{1,30})<', inner)
            if rm:
                remarks = rm.group(1).strip()
            cards.append({
                "vod_id": "%s@%s" % (vid, catid),
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        # 兜底：裸扫详情链接
        if not cards:
            for m in re.finditer(
                    r'href="/video_detail/(\d+)/(\d+)/index\.html"',
                    html_data):
                vid, catid = m.group(1), m.group(2)
                if vid in seen:
                    continue
                seen.add(vid)
                seg = html_data[max(0, m.start() - 500):m.start() + 1500]
                title = ""
                tm = re.search(r'alt="([^"]{2,120})"', seg)
                if tm:
                    title = self._clean(tm.group(1))
                pic = self._extract_cover(seg)
                cards.append({
                    "vod_id": "%s@%s" % (vid, catid),
                    "vod_name": title or vid,
                    "vod_pic": pic,
                    "vod_remarks": "",
                })
        return cards

    def _split_vid(self, raw_id):
        raw_id = str(raw_id).strip()
        if "@" in raw_id:
            vid, catid = raw_id.split("@", 1)
            return vid.strip(), catid.strip()
        m = re.search(r"(\d+)", raw_id)
        return (m.group(1), "") if m else ("", "")

    # ============ 播放地址提取（四层兜底） ============
    def _extract_play_url(self, html_data, referer=""):
        if not html_data:
            return ""
        # 1. iframe VideoJS 的 Play 参数
        m = re.search(r"[?&]Play=(https?[^&\"']+\.m3u8[^&\"']*)", html_data)
        if m:
            u = urllib.parse.unquote(m.group(1))
            if "sample" not in u.lower() and "test" not in u.lower():
                return u
        # 2. iframe src 整体
        m = re.search(r'<iframe[^>]*src="([^"]+)"', html_data, re.I)
        if m:
            src = m.group(1)
            pm = re.search(r"Play=(https?[^&\"']+)", src)
            if pm:
                u = urllib.parse.unquote(pm.group(1))
                if self.isVideoFormat(u):
                    return u
        # 3. 直扫 m3u8
        for m in re.finditer(
                r'["\'](https?://[^"\']+\.m3u8[^"\']*)["\']', html_data):
            u = m.group(1)
            low = u.lower()
            if "sample" in low or "test" in low:
                continue
            return u
        # 4. 裸 m3u8
        m = re.search(r"(https?://[^\s\"']+\.m3u8[^\s\"']*)", html_data)
        if m:
            return m.group(1)
        return ""

    # ============ 标准接口 ============
    def init(self, extend=""):
        pass

    def getName(self):
        return "汪汪队AV"

    def homeContent(self, filter):
        return {"class": [{"type_id": tid, "type_name": name}
                          for tid, name in self.cats],
                "filters": {}}

    def homeVideoContent(self):
        url = "%s/video_list/23/1/index.html" % self.site_url
        html_data = self._fetch_html(url, must_contain="video_detail")
        return {"list": self._parse_vod_list(html_data)[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        url = "%s/video_list/%s/%d/index.html" % (self.site_url, tid, pg)
        html_data = self._fetch_html(url, must_contain="video_detail")
        cards = self._parse_vod_list(html_data)
        return {"list": cards, "page": pg,
                "pagecount": pg + 1 if len(cards) >= 10 else pg,
                "limit": len(cards), "total": 0}

    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, list) and ids else str(ids)
        vid, catid = self._split_vid(raw)
        vod = {"vod_id": raw, "vod_name": vid, "vod_pic": "",
               "vod_remarks": "", "vod_content": "",
               "vod_play_from": "在线播放", "vod_play_url": ""}
        if not vid:
            return {"list": [vod]}
        # 取详情页拿标题/封面/播放页链接
        if catid:
            durl = "%s/video_detail/%s/%s/index.html" % (
                self.site_url, vid, catid)
        else:
            durl = "%s/video_detail/%s/1/index.html" % (self.site_url, vid)
        html_data = self._fetch_html(durl, must_contain="video_conter",
                                     referer=self.site_url + "/")
        # 标题
        tm = re.search(r"<title>([^<]*)</title>", html_data)
        if tm:
            t = self._clean(tm.group(1))
            # 去掉 "汪汪队AV-分类-" 前缀
            t = re.sub(r"^汪汪队AV-", "", t)
            t = re.sub(r"^[^-]+-", "", t)
            if t:
                vod["vod_name"] = t
        # 封面：og:image 或卡片 img
        pm = re.search(
            r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"',
            html_data, re.I)
        if pm:
            vod["vod_pic"] = self._abs_url(pm.group(1))
        if not vod["vod_pic"]:
            im = re.search(
                r'<img[^>]*src="((?:https?:)?//[^"]+upload/vod[^"]+)"',
                html_data, re.I)
            if im:
                vod["vod_pic"] = self._abs_url(im.group(1))
        # 播放页链接
        play_page = ""
        pm2 = re.search(r'href="([^"]*video_conter[^"]*)"', html_data)
        if pm2:
            play_page = self._abs_url(pm2.group(1))
        # 预抓直链
        m3u8 = ""
        if play_page:
            ph = self._fetch_html(play_page, must_contain=".m3u8",
                                  referer=durl)
            m3u8 = self._extract_play_url(ph, referer=play_page)
        if m3u8:
            vod["vod_play_url"] = "正片$%s" % m3u8
            # 把直链也作为 pic 兜底里的 cover 参数
        elif play_page:
            vod["vod_play_url"] = "正片$%s" % play_page
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        raw_id = str(id).strip()
        header = {"User-Agent": self.headers["User-Agent"],
                  "Referer": self.site_url + "/"}
        if raw_id.startswith("http") and self.isVideoFormat(raw_id):
            return {"parse": 0, "url": raw_id, "header": header}
        try:
            vid, catid = self._split_vid(raw_id)
            if vid and catid:
                purl = "%s/video_conter/%s/%s/index.html" % (
                    self.site_url, vid, catid)
                durl = "%s/video_detail/%s/%s/index.html" % (
                    self.site_url, vid, catid)
                ph = self._fetch_html(purl, must_contain=".m3u8",
                                      referer=durl)
                m3u8 = self._extract_play_url(ph, referer=purl)
                if m3u8 and self.isVideoFormat(m3u8):
                    return {"parse": 0, "url": m3u8, "header": header}
        except Exception:
            pass
        return {"parse": 1, "url": raw_id, "header": header}

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        kw = urllib.parse.quote(str(key).strip())
        if pg <= 1:
            url = "%s/?m=search*%s" % (self.site_url, kw)
        else:
            url = "%s/?m=search*%s*%d" % (self.site_url, kw, pg)
        html_data = self._fetch_html(url, must_contain="video_detail")
        cards = self._parse_vod_list(html_data)
        return {"list": cards, "page": pg,
                "pagecount": pg + 1 if len(cards) >= 10 else pg,
                "limit": len(cards), "total": 0}

    def action(self, action):
        return None

    def liveContent(self):
        return {}

    def localProxy(self, params):
        return [200, "text/plain;charset=utf-8", ""]

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass


if __name__ == "__main__":
    sp = Spider()
    ok = True

    def check(name, cond, extra=""):
        global ok
        print(("PASS " if cond else "FAIL ") + name +
              (" | " + str(extra) if extra else ""))
        if not cond:
            ok = False

    import ast as _ast
    _ast.parse(open(__file__, encoding="utf-8").read())
    check("syntax", True)

    hc = sp.homeContent(True)
    check("homeContent", len(hc["class"]) == 31, "%d分类" % len(hc["class"]))

    # 抽查3个分类
    for tid, tname in [("23", "国产乱伦"), ("3", "日本有码"), ("32", "VR视角")]:
        r = sp.categoryContent(tid, "1", None, None)
        cards = r["list"]
        cov = sum(1 for c in cards if c.get("vod_pic", "").startswith("http"))
        tit = sum(1 for c in cards if c.get("vod_name"))
        check("category_%s" % tid, len(cards) > 0,
              "%s %d条 封面%d/%d 标题%d/%d" % (
                  tname, len(cards), cov, len(cards), tit, len(cards)))
        # 翻页零重叠
        r2 = sp.categoryContent(tid, "2", None, None)
        ids1 = set(c["vod_id"] for c in cards)
        ids2 = set(c["vod_id"] for c in r2["list"])
        check("page_no_overlap_%s" % tid,
              len(r2["list"]) > 0 and not (ids1 & ids2),
              "p2=%d条" % len(r2["list"]))

    # 搜索
    sr = sp.searchContent("学生", True, "1")
    check("search", len(sr["list"]) > 0, "%d条" % len(sr["list"]))

    # 首页
    hv = sp.homeVideoContent()
    check("home", len(hv["list"]) > 0, "%d条" % len(hv["list"]))

    # 详情 + 播放
    if sr["list"]:
        vid = sr["list"][0]["vod_id"]
        d = sp.detailContent([vid])
        v = d["list"][0]
        has_m3u8 = "m3u8" in v["vod_play_url"]
        check("detail", bool(v["vod_name"]) and has_m3u8,
              "%s... m3u8=%s 封面=%s" % (
                  v["vod_name"][:15], has_m3u8,
                  "有" if v["vod_pic"].startswith("http") else "无"))
        if has_m3u8:
            url = v["vod_play_url"].split("$", 1)[1]
            pc = sp.playerContent("", url, "")
            check("player", pc.get("parse") == 0 and
                  sp.isVideoFormat(pc.get("url", "")),
                  "parse=%s" % pc.get("parse"))
            # m3u8 可达性
            try:
                req = urllib.request.Request(
                    pc["url"], headers={
                        "User-Agent": sp.headers["User-Agent"],
                        "Referer": sp.site_url + "/"})
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                with urllib.request.urlopen(req, context=ctx,
                                            timeout=10) as resp:
                    body = resp.read(200).decode("utf-8", errors="ignore")
                    check("m3u8_http",
                          resp.getcode() == 200 and "#EXTM3U" in body,
                          "HTTP %d" % resp.getcode())
            except Exception as e:
                check("m3u8_http", False, str(e)[:60])

    print("ALL PASS" if ok else "SOME FAILED")
