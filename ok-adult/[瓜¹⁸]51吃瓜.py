# -*- coding: utf-8 -*-
# TVBox py 插件：51吃瓜（51cg1.com）
# 全站 28 个分类 + 首页最新，标题/分类全中文
# 详情页直接解析出 m3u8，直连播放，不经过任何解析器
# 用法：TVBox -> 配置中心 -> 加一条 type=3 的源 -> api 指向本文件

import sys
import re
import json
import time
import gzip
import random
import socket
import zlib
import html as htmlmod
import urllib.request
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE = "https://51cg1.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
MOBILE_UA = ("Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")

# ---------------- 全站分类（站点导航里一个不落） ----------------
CATS = [
    ("wpcz",   "今日吃瓜·每日更新"),
    ("cbdj",   "AI成人短剧"),
    ("mrds",   "每日大赛"),
    ("whhj",   "网黄合集"),
    ("mrdg",   "吃瓜榜单"),
    ("qghj",   "瓜友点播"),
    ("rdsj",   "热门大瓜"),
    ("bkdg",   "必看大瓜"),
    ("ysyl",   "成人视频"),
    ("lldd",   "伦理道德"),
    ("jpdm",   "精品动漫"),
    ("thjx",   "探花精选"),
    ("xsxy",   "学生校园"),
    ("whhl",   "网红黑料"),
    ("snsn",   "骚男骚女"),
    ("whmx",   "明星爆料"),
    ("hwcg",   "海外吃瓜"),
    ("rrcg",   "人人吃瓜"),
    ("ldcg",   "领导干部"),
    ("jpll",   "软萌甜妹"),
    ("sjb",    "竞技吃瓜"),
    ("qubk",   "吃瓜看戏"),
    ("dcbq",   "擦边撩骚"),
    ("zzs",    "性爱技巧"),
    ("cgxw",   "吃瓜新闻"),
    ("yczq",   "原创博主"),
    ("51djc",  "51原创短剧"),
    ("51hd",   "往期活动"),
]

CARD_RE = re.compile(r'<div class="post-card"\s+id="post-card-(\d+)"[^>]*>')
CFG_RE = re.compile(r"data-config='(\{.*?\})'", re.S)


def _clean(s):
    if not s:
        return ""
    s = re.sub(r"<script.*?</script>", "", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmlmod.unescape(s)
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", s).strip()


class Spider(BaseSpider):
    def __init__(self):
        self.cfg = {}
        self.base = SITE
        self._cache = {}

    # ---------------- 基础 ----------------
    def getName(self):
        return "51吃瓜"

    def init(self, extend=""):
        ext = {}
        if extend:
            try:
                ext = json.loads(extend) if isinstance(extend, str) else (extend or {})
            except Exception:
                ext = {"base": str(extend).strip()}
        self.cfg = ext or {}
        b = (self.cfg.get("base") or "").strip()
        if b:
            if not b.startswith("http"):
                b = "https://" + b
            self.base = b.rstrip("/")
        else:
            self.base = SITE
        return None

    def isVideoFormat(self, url):
        return bool(url) and bool(re.search(r"\.(m3u8|mp4)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------------- 网络 ----------------
    def _headers(self, ref=None):
        return {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Referer": ref or (self.base + "/"),
            "Connection": "close",
        }

    def _get(self, url, ref=None, retry=3, timeout=20, binary=False):
        last = None
        for i in range(max(1, retry)):
            try:
                req = urllib.request.Request(url, headers=self._headers(ref))
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    raw = r.read()
                    enc = (r.headers.get("Content-Encoding") or "").lower()
                if enc == "gzip":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                if binary:
                    return raw
                for codec in ("utf-8", "gb18030", "latin-1"):
                    try:
                        txt = raw.decode(codec)
                        break
                    except Exception:
                        txt = None
                if txt is None:
                    txt = raw.decode("utf-8", "ignore")
                if "Just a moment" in txt[:3000] or "安全验证" in txt[:1500]:
                    last = Exception("waf")
                    time.sleep(1.2 + i)
                    continue
                return txt
            except Exception as e:
                last = e
                time.sleep(0.8 + i * 0.6)
        if last:
            raise last
        return ""

    # ---------------- 列表解析 ----------------
    def _cards(self, h):
        pos = [(m.start(), m.group(1)) for m in CARD_RE.finditer(h)]
        out = []
        seen = set()
        for i, (p, aid) in enumerate(pos):
            if aid in seen:
                continue
            seen.add(aid)
            end = pos[i + 1][0] if i + 1 < len(pos) else p + 6000
            seg = h[p:end]
            t = re.search(r'post-card-title[^>]*>(.*?)</h2>', seg, re.S)
            name = _clean(t.group(1)) if t else ""
            pic = ""
            m = re.search(r'x-bg-loader-url="([^"]+)"', seg)
            if m:
                pic = m.group(1)
            if not pic:
                m = re.search(r'<img[^>]+(?:data-src|src)="(https?://[^"]+)"', seg)
                if m:
                    pic = m.group(1)
            if not name:
                m = re.search(r'alt="([^"]{4,})"', seg)
                if m:
                    name = _clean(m.group(1))
            if not name:
                continue
            tags = [_clean(x) for x in re.findall(r'post-card-tag[^>]*>([^<]+)<', seg)]
            out.append({
                "vod_id": aid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": " / ".join(tags[:2]) or "吃瓜",
            })
        return out

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        cls = [{"type_id": "home", "type_name": "🔥 首页最新"}]
        for slug, name in CATS:
            cls.append({"type_id": "c:" + slug, "type_name": name})
        return {"class": cls, "filters": {}, "list": []}

    def homeVideoContent(self):
        try:
            h = self._get(self.base + "/")
            return {"list": self._cards(h)[:30]}
        except Exception:
            return {"list": []}

    # ---------------- 分类 ----------------
    def _list_url(self, tid, pg):
        pg = max(1, int(pg or 1))
        if tid in ("home", "", None):
            return self.base + ("/" if pg <= 1 else "/page/%d/" % pg)
        slug = tid[2:] if tid.startswith("c:") else tid
        if pg <= 1:
            return "%s/category/%s/" % (self.base, slug)
        return "%s/category/%s/%d/" % (self.base, slug, pg)

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        url = self._list_url(tid, pg)
        try:
            h = self._get(url)
        except Exception:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 30, "total": 0}
        lst = self._cards(h)
        if not lst and pg == 1 and tid not in ("home", None, ""):
            # 分类路径挂了就退回站内搜索分类名
            name = dict(CATS).get(tid[2:] if tid.startswith("c:") else tid, "")
            if name:
                try:
                    h2 = self._get("%s/search/%s/" % (self.base, urllib.parse.quote(name.split("·")[0])))
                    lst = self._cards(h2)
                except Exception:
                    lst = []
        pagecount = pg + 1 if lst else pg
        return {"list": lst, "page": pg, "pagecount": pagecount,
                "limit": len(lst) or 30, "total": len(lst) or 0}

    # ---------------- 详情 ----------------
    def _episodes(self, h, aid):
        eps = []
        for cfg in CFG_RE.findall(h):
            try:
                d = json.loads(cfg)
            except Exception:
                continue
            u = ((d.get("video") or {}).get("url") or "").strip()
            if not u or u.startswith("data:"):
                continue
            if not re.search(r"\.m3u8|\.mp4", u, re.I):
                continue
            if u in [e[1] for e in eps]:
                continue
            eps.append((u, ((d.get("video") or {}).get("type") or "")))
        out = []
        for i, (u, _t) in enumerate(eps):
            nm = "正片" if len(eps) == 1 else "第%d段" % (i + 1)
            out.append("%s$51cg:%s:%d" % (nm, aid, i))
        return out

    def detailContent(self, ids):
        aid = str(ids[0]).strip()
        if aid.startswith("51cg:"):
            aid = aid.split(":")[1]
        url = "%s/archives/%s/" % (self.base, aid)
        try:
            h = self._get(url)
        except Exception:
            return {"list": []}

        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
        if m:
            title = _clean(m.group(1))
        if not title:
            m = re.search(r'post-card-title[^>]*>(.*?)</h2>', h, re.S)
            title = _clean(m.group(1)) if m else ""
        if not title:
            m = re.search(r"<title>(.*?)</title>", h, re.S)
            title = _clean(m.group(1)).split(" - ")[0] if m else ("51吃瓜 " + aid)

        pic = ""
        m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', h)
        if m:
            pic = m.group(1)
        if not pic:
            m = re.search(r'x-bg-loader-url="([^"]+)"', h)
            if m:
                pic = m.group(1)

        # 正文简介：掐掉顶部推广按钮区
        desc = ""
        i = h.find('<div class="post-content"')
        if i > 0:
            seg = h[i:i + 30000]
            seg = re.sub(r'<div class="txt-apps".*?</div>', "", seg, flags=re.S)
            txt = _clean(seg)
            txt = re.sub(r"(🔗|👉|📩|🌍|🔒|🎬|👥).{0,80}", " ", txt)
            desc = re.sub(r"\s{2,}", " ", txt)[:600].strip()

        eps = self._episodes(h, aid)
        if not eps:
            eps = ["打开原网页$%s/archives/%s/" % (self.base, aid)]

        tags = [_clean(x) for x in re.findall(r'post-card-tag[^>]*>([^<]+)<', h)]
        vod = {
            "vod_id": aid,
            "vod_name": title,
            "vod_pic": pic,
            "type_name": " / ".join(dict.fromkeys(tags))[:60] if tags else "51吃瓜",
            "vod_year": "",
            "vod_area": "国产",
            "vod_remarks": "直连",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": desc or title,
            "vod_play_from": "51吃瓜",
            "vod_play_url": "#".join(eps),
        }
        return {"list": [vod]}

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        if not id:
            return {"parse": 1, "playUrl": "", "url": self.base + "/", "header": ""}
        if id.startswith("http"):
            return {"parse": 0, "playUrl": "", "url": id,
                    "header": json.dumps({"User-Agent": UA, "Referer": self.base + "/"})}
        if id.startswith("51cg:"):
            parts = id.split(":")
            aid = parts[1]
            idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            key = "ep:" + aid
            now = time.time()
            cached = self._cache.get(key)
            if not cached or now - cached[0] > 180:
                try:
                    h = self._get("%s/archives/%s/" % (self.base, aid))
                    self._cache[key] = (now, self._episodes(h, aid))
                except Exception:
                    self._cache[key] = (now, [])
                cached = self._cache[key]
            eps = cached[1]
            if eps:
                target = eps[idx] if idx < len(eps) else eps[0]
                url = target.split("$")[-1]
                if url.startswith("51cg:"):
                    a2 = url.split(":")[1]
                    h = self._get("%s/archives/%s/" % (self.base, a2))
                    urls = self._raw_urls(h)
                    if urls:
                        return {"parse": 0, "playUrl": "", "url": urls[min(idx, len(urls) - 1)],
                                "header": json.dumps({"User-Agent": UA, "Referer": self.base + "/"})}
                else:
                    return {"parse": 0, "playUrl": "", "url": url,
                            "header": json.dumps({"User-Agent": UA, "Referer": self.base + "/"})}
            return {"parse": 1, "playUrl": "", "url": "%s/archives/%s/" % (self.base, aid),
                    "header": json.dumps({"User-Agent": UA, "Referer": self.base + "/"})}
        return {"parse": 1, "playUrl": "", "url": "%s/archives/%s/" % (self.base, id),
                "header": json.dumps({"User-Agent": UA, "Referer": self.base + "/"})}

    def _raw_urls(self, h):
        urls = []
        for cfg in CFG_RE.findall(h):
            try:
                d = json.loads(cfg)
            except Exception:
                continue
            u = ((d.get("video") or {}).get("url") or "").strip()
            if u and re.search(r"\.m3u8|\.mp4", u, re.I) and u not in urls:
                urls.append(u)
        return urls

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"list": []}
        pg = int(pg or 1)
        url = "%s/search/%s/" % (self.base, urllib.parse.quote(key))
        if pg > 1:
            url = "%s/search/%s/%d/" % (self.base, urllib.parse.quote(key), pg)
        try:
            lst = self._cards(self._get(url))
        except Exception:
            lst = []
        if not lst and pg == 1:
            # 站内搜索被挡：扫首页 + 几个大分类，本地匹配标题
            found, seen = [], set()
            for slug in ("wpcz", "whhl", "rdsj", "mrds", "thjx", "xsxy", "whhj"):
                try:
                    for v in self._cards(self._get("%s/category/%s/" % (self.base, slug))):
                        if v["vod_id"] in seen:
                            continue
                        if key.lower() in v["vod_name"].lower():
                            seen.add(v["vod_id"])
                            found.append(v)
                except Exception:
                    continue
                if len(found) >= 40:
                    break
            lst = found
        return {"list": lst}


if __name__ == "__main__":
    s = Spider()
    s.init("")
    hc = s.homeContent(True)
    print("分类数：", len(hc["class"]))
    for c in hc["class"][:6]:
        print("  ", c["type_id"], c["type_name"])
    cc = s.categoryContent("c:wpcz", 1, False, {})
    print("\n今日吃瓜 第1页：", len(cc["list"]), "条")
    for v in cc["list"][:3]:
        print("  ", v["vod_id"], v["vod_name"][:30], v["vod_pic"][:60])
    if cc["list"]:
        vid = cc["list"][0]["vod_id"]
        d = s.detailContent([vid])
        if d["list"]:
            v = d["list"][0]
            print("\n详情：", v["vod_name"][:40])
            print("  分P：", v["vod_play_url"][:200])
            pid = v["vod_play_url"].split("#")[0].split("$")[-1]
            p = s.playerContent("51吃瓜", pid, [])
            print("  播放：", p["parse"], str(p["url"])[:110])
    sr = s.searchContent("网黄", True, "1")
    print("\n搜索「网黄」：", len(sr["list"]), "条")
    for v in sr["list"][:3]:
        print("  ", v["vod_name"][:40])
