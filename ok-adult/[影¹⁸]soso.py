# -*- coding: utf-8 -*-
# SOSO色站 https://www.sshpk59.buzz/
# 苹果CMS: 分类/列表/详情/播放/搜索, 播放地址明文 m3u8 藏在播放页 player_aaaa JSON 里
# 实测 2026-10-11: 32 分类, 列表每页 20 条, 详情->播放页直取 m3u8
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

import re
import urllib.parse
import urllib.request


def _unescape(s):
    return (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
             .replace("&quot;", '"').replace("&#39;", "'").replace("&nbsp;", " "))


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__() if hasattr(super(Spider, self), "__init__") else None
        self.site_url = "https://www.sshpk59.buzz"
        self.headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 13; Redmi K70) AppleWebKit/537.36"}

    def init(self, extend=""):
        try:
            if extend:
                cfg = __import__("json").loads(extend)
                if cfg.get("host"):
                    self.site_url = cfg["host"].rstrip("/")
        except Exception:
            pass

    def homeContent(self, filter):
        cats = [
            ("黑料不打烊", "13"), ("国产大制作", "14"), ("主播网红", "15"),
            ("偷拍自拍", "16"), ("乱伦毁三观", "21"), ("嫖妓全过程", "22"),
            ("国产传媒", "23"), ("淫乱学生妹", "24"), ("高清无码", "33"),
            ("中文字幕", "34"), ("熟女人妻", "35"), ("强奸乱伦", "36"),
            ("制服丝袜", "37"), ("口交颜射", "38"), ("巨乳尤物", "39"),
            ("日韩精品", "40"), ("撸管必看", "50"), ("国产主播", "51"),
            ("淫妻绿帽", "52"), ("自拍偷拍", "53"), ("反差吃瓜", "54"),
            ("伦理影片", "55"), ("卡通动漫", "56"), ("AI换脸", "57"),
            ("国产人妻", "69"), ("探花嫖娼", "70"), ("国产丝袜", "71"),
            ("国产乱伦", "72"), ("国产SM", "73"), ("网曝门事件", "74"),
            ("直播裸聊", "75"), ("野战车震", "76"),
        ]
        return {"class": [{"type_id": c[1], "type_name": c[0]} for c in cats]}

    def _fetch(self, url):
        try:
            req = urllib.request.Request(url, headers=self.headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read()
            for enc in ("utf-8", "gbk", "gb2312"):
                try:
                    return raw.decode(enc)
                except Exception:
                    continue
            return raw.decode("utf-8", "ignore")
        except Exception:
            return ""

    def _parse_list(self, html):
        vods = []
        seen = set()
        # 按卡片 div 切分, 每卡一张图一条链接, 不串位
        cards = re.split(r'<div class="item[^"]*">', html)
        for card in cards[1:]:
            lm = re.search(r'href="/index\.php/vod/detail/id/(\d+)\.html"[^>]*title="([^"]+)"', card)
            if not lm:
                lm = re.search(r'href="/index\.php/vod/detail/id/(\d+)\.html"', card)
                title = ""
            else:
                title = _unescape(lm.group(2).strip())
            if not lm:
                continue
            vid = lm.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            pic = ""
            pm = re.search(r'data-original="([^"]+)"', card)
            if not pm:
                pm = re.search(r'<img[^>]+src="(?!data:image/)([^"]+)"', card)
            if pm:
                pic = pm.group(1)
                if pic.startswith("/"):
                    pic = self.site_url + pic
            vods.append({"vod_id": vid, "vod_name": title or ("视频" + vid),
                         "vod_pic": pic, "vod_remarks": ""})
        return vods

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        if pg == 1:
            url = "%s/index.php/vod/type/id/%s.html" % (self.site_url, tid)
        else:
            url = "%s/index.php/vod/type/id/%s/page/%d.html" % (self.site_url, tid, pg)
        html = self._fetch(url)
        vods = self._parse_list(html)
        # 从分页取真实总页数
        pagecount = pg
        pages = re.findall(r'/index\.php/vod/type/id/%s/page/(\d+)\.html' % tid, html)
        if pages:
            pagecount = max(int(p) for p in pages)
        elif len(vods) >= 20:
            pagecount = pg + 1
        return {"list": vods, "page": pg, "pagecount": pagecount,
                "limit": 20, "total": 0}

    def detailContent(self, ids):
        vid = ids[0]
        html = self._fetch("%s/index.php/vod/detail/id/%s.html" % (self.site_url, vid))
        title = ""
        m = re.search(r'<h1[^>]*>([^<]+)</h1>', html)
        if m:
            title = _unescape(m.group(1).strip())
        pic = ""
        m = re.search(r'<img[^>]+src="([^"]+)"[^>]*alt=', html)
        if m:
            pic = m.group(1)
            if pic.startswith("/"):
                pic = self.site_url + pic
        # 播放页拿真实 m3u8
        play_url = self._get_play_url(vid)
        vod = {"vod_id": vid, "vod_name": title or ("视频" + vid), "vod_pic": pic,
               "vod_play_from": "SOSO", "vod_play_url": (title or "正片") + "$" + play_url if play_url else ""}
        return {"list": [vod]}

    def _get_play_url(self, vid):
        html = self._fetch("%s/index.php/vod/play/id/%s/sid/1/nid/1.html" % (self.site_url, vid))
        m = re.search(r'player_aaaa\s*=\s*(\{.*?\})</script>', html, re.S)
        if m:
            try:
                data = __import__("json").loads(m.group(1))
                url = data.get("url", "").replace("\\/", "/")
                if url.startswith("http"):
                    return url
            except Exception:
                pass
        m = re.search(r'"url"\s*:\s*"((?:https?:)?\\/\\/[^"]+?\.m3u8[^"]*)"', html)
        if m:
            return m.group(1).replace("\\/", "/")
        return ""

    def playerContent(self, flag, id, vipFlags):
        parts = id.split("$")
        play_url = parts[-1] if len(parts) > 1 else id
        if not play_url.startswith("http"):
            # 只有 vid 时重新取
            play_url = self._get_play_url(parts[0])
        if not play_url.startswith("http"):
            return {"parse": 1, "playUrl": "", "url": id, "header": {}}
        return {"parse": 0, "playUrl": "", "url": play_url, "header": self.headers}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        kw = urllib.parse.quote(key)
        if pg == 1:
            url = "%s/index.php/vod/search/wd/%s.html" % (self.site_url, kw)
        else:
            url = "%s/index.php/vod/search/page/%d/wd/%s.html" % (self.site_url, pg, kw)
        html = self._fetch(url)
        vods = self._parse_list(html)
        pagecount = pg
        pages = re.findall(r'/index\.php/vod/search/page/(\d+)/wd/', html)
        if pages:
            pagecount = max(int(p) for p in pages)
        elif len(vods) >= 20:
            pagecount = pg + 1
        return {"list": vods, "page": pg, "pagecount": pagecount}

    def homeVideoContent(self):
        return {"list": []}

    def isVideoFormat(self, url):
        return url.startswith("http")

    def manualVideoCheck(self):
        return True

    def localProxy(self, param):
        return [200, "text/plain", b""]


if __name__ == "__main__":
    ok = True
    def check(name, cond):
        global ok
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            ok = False
    sp = Spider()
    check("home_static", len(sp.homeContent(None)["class"]) == 32)
    cat = sp.categoryContent("13", 1, None, None)
    check("category", len(cat["list"]) > 0)
    vid = cat["list"][0]["vod_id"]
    det = sp.detailContent([vid])
    purl = det["list"][0]["vod_play_url"]
    check("detail_m3u8", ".m3u8" in purl)
    pc = sp.playerContent("SOSO", purl, None)
    check("player", pc["url"].startswith("http") and ".m3u8" in pc["url"])
    se = sp.searchContent("国产", False, "1")
    check("search", len(se["list"]) > 0)
    print("ALL PASS" if ok else "SOME FAIL")
