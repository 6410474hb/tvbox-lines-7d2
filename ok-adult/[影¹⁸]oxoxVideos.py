# -*- coding: utf-8 -*-
# oxoxVideos (https://www.oxoxvideos11.top/video/)
# 站点结构(实测 2026-10-13):
#   分类: /video/category/{分类名}?page=N (中文 URL 编码), 每页 16 条
#   卡片: div.data > a[href=/video/player/{id}] > div.img > img + p.title
#   详情: /video/player/{id}, h1.title(含"正在播放:"前缀),
#         <video id="video" data-src="base64(m3u8)"> atob 解码即直链
#   搜索: /video/search/?keyword={kw}&page=N
import base64
import gzip
import json
import re
import time
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


_UNESCAPE_MAP = {
    "&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"',
    "&#39;": "'", "&apos;": "'", "&nbsp;": " ",
}


def _unescape(s):
    if not s:
        return ""
    for k, v in _UNESCAPE_MAP.items():
        s = s.replace(k, v)
    return s.strip()


def _b64dec(s):
    try:
        s = str(s).strip()
        return base64.b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "ignore").strip()
    except Exception:
        return ""


_CATS = [
    ("AI短剧", "AI短剧"), ("无码", "无码"), ("国产", "国产"),
    ("乱伦", "乱伦"), ("主播", "主播"), ("自慰", "自慰"),
    ("学生", "学生"), ("自拍", "自拍"), ("换脸", "换脸"),
    ("侵犯", "侵犯"), ("探花", "探花"), ("日韩", "日韩"),
    ("反差", "反差"), ("调教", "调教"), ("人妻", "人妻"),
    ("黑料", "黑料"), ("伦理", "伦理"), ("制服", "制服"),
    ("高清", "高清"), ("强行", "强行"), ("户外", "户外"),
    ("中字", "中字"), ("熟女", "熟女"), ("重口", "重口"),
    ("短视频", "短视频"), ("撸管", "撸管"), ("欧美", "欧美"),
]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.site_url = "https://www.oxoxvideos11.top"
        self._cj = CookieJar()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; Redmi K70) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
            "Referer": self.site_url + "/video/",
        }

    def init(self, extend=""):
        if extend:
            try:
                cfg = json.loads(extend)
                if isinstance(cfg, dict) and cfg.get("host"):
                    self.site_url = cfg["host"].rstrip("/")
                    self.headers["Referer"] = self.site_url + "/video/"
            except Exception:
                pass

    def getName(self):
        return "oxoxVideos"

    # ---------- 网络 ----------
    def _fetch(self, url, timeout=12):
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                opener = urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(self._cj))
                resp = opener.open(req, timeout=timeout)
                raw = resp.read()
                if "gzip" in resp.headers.get("Content-Encoding", ""):
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                return raw.decode("utf-8", "ignore")
            except Exception:
                time.sleep(0.5)
        return ""

    # ---------- 列表解析 ----------
    def _abs_pic(self, pic):
        pic = str(pic or "").strip()
        if pic.startswith("//"):
            return "https:" + pic
        if pic.startswith("/"):
            return self.site_url + pic
        if pic.startswith("http"):
            return pic
        return ""

    def _parse_list(self, html):
        out = []
        for part in html.split('<div class="data"')[1:]:
            m = re.search(r'href="/video/player/(\d+)"', part)
            if not m:
                continue
            vid = m.group(1)
            img = re.search(r'<img[^>]+src="([^"]+)"', part)
            title = re.search(r'<p class="title">(.*?)</p>', part, re.S)
            name = _unescape(re.sub(r"<[^>]+>", "", title.group(1))) if title else ""
            pic = self._abs_pic(img.group(1)) if img else ""
            out.append({"vod_id": vid, "vod_name": name,
                        "vod_pic": pic, "vod_remarks": ""})
        return out

    def _pagecount(self, html, pg):
        pages = re.findall(r"[?&]page=(\d+)", html)
        if pages:
            return max(int(x) for x in pages)
        return pg

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        return {"class": [{"type_id": t, "type_name": n} for n, t in _CATS],
                "filters": {}}

    def homeVideoContent(self):
        result = {"list": []}
        html = self._fetch(self.site_url + "/video/")
        for part in html.split('<div class="video_item">')[1:]:
            m = re.search(r'href="/video/player/(\d+)"', part)
            if not m:
                continue
            img = re.search(r'<img[^>]+src="([^"]+)"', part)
            title = re.search(r'<a[^>]+class="title"[^>]*>(.*?)</a>', part, re.S)
            name = _unescape(re.sub(r"<[^>]+>", "", title.group(1))) if title else ""
            name = name.split("title=")[0].strip()
            pic = self._abs_pic(img.group(1)) if img else ""
            result["list"].append({"vod_id": m.group(1), "vod_name": name,
                                   "vod_pic": pic, "vod_remarks": ""})
            if len(result["list"]) >= 30:
                break
        return result

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        url = "%s/video/category/%s?page=%d" % (
            self.site_url, urllib.parse.quote(str(tid)), pg)
        html = self._fetch(url)
        items = self._parse_list(html)
        pc = self._pagecount(html, pg)
        return {"list": items, "page": pg, "pagecount": pc,
                "limit": 16, "total": pc * 16}

    def detailContent(self, ids):
        vid = re.sub(r"\D", "", str(ids[0]).split("$")[0].split("/")[-1])
        result = {"list": []}
        if not vid:
            return result
        url = "%s/video/player/%s" % (self.site_url, vid)
        html = self._fetch(url)
        if not html:
            return result
        title = re.search(r'<h1 class="title">(.*?)</h1>', html, re.S)
        name = _unescape(re.sub(r"<[^>]+>", "", title.group(1))) if title else ""
        name = name.replace("正在播放：", "").replace("正在播放:", "").strip()
        srcs = []
        for m in re.finditer(r'data-src="([^"]+)"', html):
            dec = _b64dec(m.group(1))
            if dec.startswith("http") and dec not in srcs:
                srcs.append(dec)
        if not srcs:
            return result
        if len(srcs) == 1:
            play_url = "播放$" + url
        else:
            play_url = "#".join("第%d集$%s#ep%d" % (i + 1, url, i)
                                for i in range(len(srcs)))
        result["list"].append({
            "vod_id": vid, "vod_name": name, "vod_pic": "",
            "vod_play_from": "oxox",
            "vod_play_url": play_url,
        })
        return result

    def _extract_m3u8(self, player_url, ep=0):
        html = self._fetch(player_url)
        srcs = []
        for m in re.finditer(r'data-src="([^"]+)"', html):
            dec = _b64dec(m.group(1))
            if dec.startswith("http") and dec not in srcs:
                srcs.append(dec)
        if not srcs:
            m = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
            if m:
                srcs.append(_unescape(m.group(1)))
        if not srcs:
            return ""
        return srcs[ep] if ep < len(srcs) else srcs[0]

    def playerContent(self, flag, id, vipFlags):
        # id: 播放页 URL, 可能带 #epN 后缀(多分集)
        raw = str(id)
        ep = 0
        m = re.search(r"#ep(\d+)$", raw)
        if m:
            ep = int(m.group(1))
            raw = raw[:m.start()]
        play_url = raw if raw.startswith("http") else ""
        if play_url and "/video/player/" in play_url:
            play_url = self._extract_m3u8(play_url, ep)
        elif not play_url.startswith("http"):
            parts = str(id).split("$")
            for p in reversed(parts):
                if p.startswith("http"):
                    play_url = p
                    break
        header = {"User-Agent": self.headers["User-Agent"],
                  "Referer": self.site_url + "/video/"}
        if play_url.startswith("http"):
            return {"parse": 0, "playUrl": "", "url": play_url, "header": header}
        return {"parse": 1, "playUrl": "", "url": str(id), "header": {}}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        result = {"list": [], "page": pg, "pagecount": pg,
                  "limit": 16, "total": 0}
        url = "%s/video/search/?keyword=%s&page=%d" % (
            self.site_url, urllib.parse.quote(str(key)), pg)
        html = self._fetch(url)
        items = self._parse_list(html)
        result["list"] = items
        pc = self._pagecount(html, pg)
        result["pagecount"] = pc
        result["total"] = pc * 16
        return result

    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)

    def isVideoFormat(self, url):
        return ".m3u8" in str(url).lower()

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass


if __name__ == "__main__":
    passed, failed = 0, 0

    def check(name, cond):
        global passed, failed
        if cond:
            passed += 1
            print("PASS " + name)
        else:
            failed += 1
            print("FAIL " + name)

    sp = Spider()
    sp.init()
    hc = sp.homeContent({})
    check("homeContent 27 分类", len(hc["class"]) == 27)
    hv = sp.homeVideoContent()
    check("homeVideoContent 非空", len(hv["list"]) > 0)
    c1 = sp.categoryContent("无码", "1", {}, {})
    check("categoryContent 列表非空", len(c1["list"]) > 0)
    check("categoryContent 封面率", sum(1 for v in c1["list"] if v["vod_pic"]) >= len(c1["list"]) * 0.8)
    check("categoryContent 有真实 pagecount", c1["pagecount"] > 1)
    c2 = sp.categoryContent("无码", "2", {}, {})
    ids1 = set(v["vod_id"] for v in c1["list"])
    ids2 = set(v["vod_id"] for v in c2["list"])
    check("翻页零重叠", len(ids1 & ids2) == 0 and len(ids2) > 0)
    vid = c1["list"][0]["vod_id"]
    d = sp.detailContent([vid])
    check("detailContent 非空", len(d["list"]) > 0)
    dd = d["list"][0] if d["list"] else {}
    check("detailContent 标题非空", bool(dd.get("vod_name")))
    check("detailContent 有播放地址", bool(dd.get("vod_play_url")))
    ep_id = dd.get("vod_play_url", "").split("#")[0].split("$", 1)[-1]
    p = sp.playerContent(dd.get("vod_play_from"), ep_id, [])
    check("playerContent parse==0", p.get("parse") == 0)
    check("playerContent header 是 dict", isinstance(p.get("header"), dict))
    check("playerContent url 是 m3u8", ".m3u8" in p.get("url", ""))
    s = sp.searchContent("测试", True, "1")
    check("searchContent 有结果", len(s["list"]) > 0)
    print("----\n%d passed, %d failed" % (passed, failed))
