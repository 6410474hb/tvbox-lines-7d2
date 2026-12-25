# -*- coding: utf-8 -*-
# pinporn - https://pin.porn/
# 短视频站，沉浸连刷格式（Vue SPA + JSON API，无 WAF）
# 列表: GET /api/videoInfo/?ipp=30&page=N → data[{id,title,link,screen}]
# 封面: screen 字段；播放: link → 302 跳转 cdn.privatehost.com 的签名 mp4（现取现用不缓存）
# 分类: /api/tagsList/?ipp=350 取标签，分类视频 ?tag={id}
# 连刷: feed_stream 分类，点进拼 150 集选集，feed_fetch@@ 懒加载

import re
import ssl
import time
import json
import random
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    from spider import Spider as BaseSpider


class Spider(BaseSpider):
    def getName(self):
        return "pinporn"

    def init(self, extend=""):
        self.host = "https://pin.porn"
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        self.headers = {
            "User-Agent": self.ua,
            "Referer": self.host + "/",
            "Accept": "application/json, text/plain, */*",
        }
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE

    def _get(self, url, timeout=12):
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as resp:
                    t = resp.read().decode("utf-8", errors="ignore")
                    if t:
                        return t
            except Exception:
                time.sleep(0.3)
        try:
            r = self.fetch(url, headers=self.headers)
            t = r.text or ""
            if t:
                return t
        except Exception:
            pass
        return ""

    def _json(self, url):
        try:
            return json.loads(self._get(url))
        except Exception:
            return {}

    def _clean(self, s):
        s = re.sub(r"<[^>]+>", "", s or "")
        s = s.replace("&amp;", "&").replace("&nbsp;", " ").replace("&#39;", "'")
        return re.sub(r"\s+", " ", s).strip()

    def _cards(self, items):
        cards = []
        seen = set()
        for v in items or []:
            if not isinstance(v, dict):
                continue
            vid = str(v.get("id", ""))
            if not vid or vid in seen:
                continue
            seen.add(vid)
            cards.append({
                "vod_id": vid,
                "vod_name": self._clean(str(v.get("title", "")))[:50] or "pinporn video",
                "vod_pic": str(v.get("screen", "") or ""),
                "vod_remarks": "",
                "_link": str(v.get("link", "") or ""),
            })
        return cards

    def _page(self, page, tag=None):
        url = "%s/api/videoInfo/?ipp=30&page=%d" % (self.host, page)
        if tag:
            url += "&tag=" + urllib.parse.quote(str(tag))
        d = self._json(url)
        items = d.get("data") if isinstance(d, dict) else []
        total = 0
        try:
            total = int(d.get("page_total", 0)) * 30
        except Exception:
            pass
        return self._cards(items), total

    def homeContent(self, filter):
        classes = [{"type_id": "feed_stream", "type_name": "🔥沉浸连刷"}]
        seen = {"feed_stream"}
        d = self._json(self.host + "/api/tagsList/?ipp=350")
        tags = []
        if isinstance(d, dict):
            for g in d.get("data", []):
                if isinstance(g, dict):
                    tags.extend(g.get("tags", []))
        # 按视频数取前 30，避免分类折磨
        def _nv(t):
            try:
                return int(t.get("videos", 0))
            except Exception:
                return 0
        tags.sort(key=_nv, reverse=True)
        for t in tags[:30]:
            tid = str(t.get("id", ""))
            name = self._clean(str(t.get("title", "")))
            if not tid or not name or tid in seen:
                continue
            seen.add(tid)
            classes.append({"type_id": "tag:" + tid, "type_name": name})
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        cards, _ = self._page(1)
        return {"list": [{k: c[k] for k in ("vod_id", "vod_name", "vod_pic", "vod_remarks")} for c in cards]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        if tid == "feed_stream":
            pool, seen = [], set()
            pages = list(range(1, 7))
            random.shuffle(pages)
            for p in pages[:4]:
                cards, _ = self._page(p)
                random.shuffle(cards)
                for c in cards:
                    if c["vod_id"] not in seen:
                        seen.add(c["vod_id"])
                        pool.append(c)
                if len(pool) >= 40:
                    break
            if not pool:
                pool, _ = self._page(1)
            items = [{
                "vod_id": "feed@@%s" % c["vod_id"],
                "vod_name": c["vod_name"],
                "vod_pic": c["vod_pic"],
                "vod_remarks": "连刷起播",
            } for c in pool[:40]]
            return {"list": items, "page": 1, "pagecount": 1, "limit": len(items), "total": len(items)}
        tag = tid[4:] if tid.startswith("tag:") else None
        cards, total = self._page(pg, tag)
        items = [{k: c[k] for k in ("vod_id", "vod_name", "vod_pic", "vod_remarks")} for c in cards]
        return {"list": items, "page": pg, "pagecount": 999 if total == 0 else (total + 29) // 30,
                "limit": len(items), "total": total}

    def _resolve(self, vid, tag=None):
        # 找到该视频的 link（翻页找），跟随 302 取签名直链（现取现用）
        for p in range(1, 4):
            cards, _ = self._page(p, tag)
            for c in cards:
                if c["vod_id"] == str(vid) and c["_link"]:
                    return self._follow(c["_link"])
        return ""

    def _follow(self, url):
        # 取 302 跳转后的最终地址（只读 Range 头，不下载正文）
        try:
            req = urllib.request.Request(url, headers=dict(self.headers, **{"Range": "bytes=0-1"}))
            with urllib.request.urlopen(req, timeout=12, context=self.ctx) as resp:
                return resp.url
        except Exception:
            pass
        # 兜底：TVBox 播放器自己跟 302
        return url

    def detailContent(self, ids):
        raw = str(ids[0])
        if raw.startswith("feed@@"):
            start_vid = raw.split("@@", 1)[1]
            pool, seen = [], {start_vid}
            pages = list(range(1, 8))
            random.shuffle(pages)
            for p in pages:
                cards, _ = self._page(p)
                for c in cards:
                    if c["vod_id"] not in seen:
                        seen.add(c["vod_id"])
                        pool.append(c["vod_id"])
                if len(pool) >= 150:
                    break
            random.shuffle(pool)
            episodes = ["$feed_fetch@@%s" % start_vid]
            for v in pool[:150]:
                episodes.append("$feed_fetch@@%s" % v)
            return {"list": [{
                "vod_id": raw,
                "vod_name": "🔥沉浸连刷",
                "vod_pic": "",
                "vod_play_from": "pinporn",
                "vod_play_url": "#".join(episodes),
            }]}
        vid = raw
        return {"list": [{
            "vod_id": vid,
            "vod_name": "pinporn video",
            "vod_pic": "",
            "vod_play_from": "pinporn",
            "vod_play_url": "正片$fetch@@%s" % vid,
        }]}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id).strip()
        url = ""
        if "@@" in raw:
            url = self._resolve(raw.split("@@", 1)[1])
        elif raw.startswith("http"):
            url = self._follow(raw)
        else:
            url = self._resolve(raw)
        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {"User-Agent": self.ua, "Referer": self.host + "/"},
        }

    def searchContent(self, key, quick, pg="1"):
        return {"list": []}
