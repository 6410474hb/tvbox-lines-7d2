# -*- coding: utf-8 -*-
# redgifs - https://www.redgifs.com/ （API: https://api.redgifs.com/v2）
# 短视频站，沉浸连刷格式
# token: GET /v2/auth/temporary 取 JSON.token；token 绑 IP+UA，必须现取现用（每次 API 调用前重取）
# 列表: GET /v2/gifs/search?type=g&order=top&count=N&page=P&tags=词（注意：search_text 参数返回空，必须用 tags）
# 单条: GET /v2/gifs/{id}；播放：urls.hd 即 mp4 直链；封面：urls.poster / urls.thumbnail
# 分类: feed_stream 沉浸连刷 + 热门标签（type_id 形如 search:TikTok）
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
        return "redgifs"

    def init(self, extend=""):
        self.api = "https://api.redgifs.com"
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        self.headers = {
            "User-Agent": self.ua,
            "Accept": "application/json",
        }
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE
        # 热门标签（tags 参数写法，URL 编码用 quote 保证空格变 %20）
        self.hot_tags = ["TikTok", "Amateur", "MILF", "Asian", "Big Ass", "Teen"]

    def _get(self, url, timeout=15):
        import http.client
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                try:
                    with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as resp:
                        t = resp.read().decode("utf-8", errors="ignore")
                except http.client.IncompleteRead as e:
                    t = e.partial.decode("utf-8", errors="ignore")
                if len(t) > 1000:
                    return t
            except Exception:
                time.sleep(0.3)
        # TVBox 自带 fetch 兜底
        try:
            r = self.fetch(url, headers=self.headers)
            t = r.text or ""
            if len(t) > 1000:
                return t
        except Exception:
            pass
        return ""

    def _jget(self, url, headers, timeout=15):
        """取 JSON（token 响应约 900 字符，不能用 _get 的 1000 阈值），失败返回 {}"""
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=timeout, context=self.ctx) as resp:
                    t = resp.read().decode("utf-8", errors="ignore")
                if len(t) > 20:
                    return json.loads(t)
            except Exception:
                time.sleep(0.3)
        # TVBox 自带 fetch 兜底
        try:
            r = self.fetch(url, headers=headers)
            t = r.text or ""
            if len(t) > 20:
                return json.loads(t)
        except Exception:
            pass
        return {}

    def _abs(self, u):
        if not u:
            return ""
        u = u.replace("&amp;", "&")
        if u.startswith("http"):
            return u
        return self.api.rstrip("/") + "/" + u.lstrip("/")

    def _clean(self, s):
        s = re.sub(r"<[^>]+>", "", s or "")
        s = s.replace("&amp;", "&").replace("&nbsp;", " ").replace("&#39;", "'")
        return re.sub(r"\s+", " ", s).strip()

    def _token(self):
        """现取现用：每次 API 调用前重新取 token（token 绑 IP+UA，不缓存）"""
        d = self._jget(self.api + "/v2/auth/temporary", self.headers)
        return d.get("token", "") if isinstance(d, dict) else ""

    def _api(self, path, params=None):
        """调一次 API：先取 token，再带 Authorization 请求；失败返回 {}"""
        url = self.api + path
        if params:
            qs = "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe=""))
                          for k, v in params.items())
            url = url + "?" + qs
        for attempt in range(2):
            tok = self._token()
            if not tok:
                return {}
            h = dict(self.headers)
            h["Authorization"] = "Bearer " + tok
            d = self._jget(url, h)
            if not isinstance(d, dict):
                return {}
            # token 偶发失效（401 WrongSender）时重取一次再试
            err = (d.get("error") or {}).get("code", "")
            if err not in ("WrongSender", "Unauthorized") or attempt == 1:
                return d
            time.sleep(0.3)
        return {}

    def _cards(self, gifs):
        cards = []
        seen = set()
        for g in gifs or []:
            gid = str(g.get("id") or "")
            if not gid or gid in seen:
                continue
            seen.add(gid)
            urls = g.get("urls") or {}
            tags = g.get("tags") or []
            name = " ".join([str(t) for t in tags[:4]]).strip()
            if not name:
                name = str(g.get("userName") or gid)
            cards.append({
                "vod_id": gid,
                "vod_name": self._clean(name)[:60] or gid,
                "vod_pic": self._abs(urls.get("poster") or urls.get("thumbnail") or ""),
                "vod_remarks": str(g.get("views") or ""),
            })
            if len(cards) >= 60:
                break
        return cards

    def _search(self, word, count=40, page=1):
        d = self._api("/v2/gifs/search", {
            "type": "g", "order": "top", "count": count, "page": page, "tags": word,
        })
        return d.get("gifs", []) if isinstance(d, dict) else []

    def homeContent(self, filter):
        classes = [{"type_id": "feed_stream", "type_name": "🔥沉浸连刷"}]
        for t in self.hot_tags:
            classes.append({"type_id": "search:" + t, "type_name": t})
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        items = self._cards(self._search("TikTok", count=40, page=1))
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        if tid == "feed_stream":
            # 沉浸连刷：从几个热门标签捞视频，打乱拼 40 条
            tags = self.hot_tags[:]
            random.shuffle(tags)
            cards = []
            for t in tags[:3]:
                cards += self._cards(self._search(t, count=20, page=1))
                if len(cards) >= 40:
                    break
            random.shuffle(cards)
            items = [{
                "vod_id": "feed@@%s" % c["vod_id"],
                "vod_name": c["vod_name"],
                "vod_pic": c["vod_pic"],
                "vod_remarks": "连刷起播",
            } for c in cards[:40]]
            return {"list": items, "page": 1, "pagecount": 1, "limit": 40, "total": 40}
        if tid.startswith("search:"):
            word = tid.split(":", 1)[1]
            items = self._cards(self._search(word, count=40, page=pg))
            return {"list": items, "page": pg, "pagecount": 99, "limit": len(items), "total": 9999}
        return {"list": []}

    def _hd_of(self, gid):
        """单条取 hd 直链：现取 token → GET /v2/gifs/{id}"""
        d = self._api("/v2/gifs/" + urllib.parse.quote(str(gid), safe=""))
        g = d.get("gif") or {}
        return self._abs((g.get("urls") or {}).get("hd") or "")

    def detailContent(self, ids):
        raw = str(ids[0])
        # ---- 沉浸连刷：150 集选集 ----
        if raw.startswith("feed@@"):
            start_gid = raw.split("@@", 1)[1]
            hd = self._hd_of(start_gid)
            pool, seen = [], {start_gid}
            tags = self.hot_tags[:]
            random.shuffle(tags)
            for t in tags:
                for g in self._search(t, count=40, page=1):
                    gid = str(g.get("id") or "")
                    if gid and gid not in seen:
                        seen.add(gid)
                        pool.append(gid)
                if len(pool) >= 150:
                    break
            random.shuffle(pool)
            first = hd if hd else "feed_fetch@@%s" % start_gid
            episodes = ["$%s" % first]
            for v in pool[:150]:
                episodes.append("$feed_fetch@@%s" % v)
            return {"list": [{
                "vod_id": raw,
                "vod_name": "🔥沉浸连刷",
                "vod_pic": "",
                "vod_play_from": "redgifs",
                "vod_play_url": "#".join(episodes),
            }]}
        # ---- 普通详情 ----
        gid = raw
        d = self._api("/v2/gifs/" + urllib.parse.quote(gid, safe=""))
        g = d.get("gif") or {}
        urls = g.get("urls") or {}
        tags = g.get("tags") or []
        title = " ".join([str(t) for t in tags[:5]]).strip() or str(g.get("userName") or gid)
        pic = self._abs(urls.get("poster") or urls.get("thumbnail") or "")
        hd = self._abs(urls.get("hd") or "")
        target = hd if hd else "feed_fetch@@%s" % gid
        return {"list": [{
            "vod_id": gid,
            "vod_name": self._clean(title)[:60] or gid,
            "vod_pic": pic,
            "vod_play_from": "redgifs",
            "vod_play_url": "正片$%s" % target,
        }]}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id).strip()
        url = ""
        if "@@" in raw:
            # feed_fetch@@{gid} 懒加载：现取 token 再调单条接口
            url = self._hd_of(raw.split("@@", 1)[1])
        elif raw.startswith("http"):
            url = raw
        else:
            url = self._hd_of(raw)
        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {"User-Agent": self.ua, "Referer": "https://www.redgifs.com/"},
        }

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        items = self._cards(self._search(str(key), count=40, page=pg))
        return {"list": items}
