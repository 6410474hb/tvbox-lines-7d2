import json
import re
import urllib.parse
import urllib.request

try:
    from base.spider import BaseSpider
except Exception:
    class BaseSpider:
        pass

API = "https://api.lustplus.tv"
HOST = "https://www.lustplus.tv"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CATS = [
    ("all", "最新更新"),
    ("AI短剧", "AI短剧"),
    ("精选实录", "精选实录"),
    ("私密自拍", "私密自拍"),
    ("风情约会", "风情约会"),
    ("青春制服", "青春制服"),
    ("热门爆料", "热门爆料"),
    ("人妻熟女", "人妻熟女"),
    ("情侣私拍", "情侣私拍"),
    ("制服丝袜", "制服丝袜"),
    ("日本精品", "日本精品"),
    ("素人自拍", "素人自拍"),
    ("东南亚AV", "东南亚AV"),
    ("网红精选", "网红精选"),
    ("女同性恋", "女同性恋"),
    ("男同性恋", "男同性恋"),
    ("媚黑母狗", "媚黑母狗"),
]


class Spider(BaseSpider):
    def getName(self):
        return "LustPlus"

    def getDependence(self):
        return []

    def init(self, extend=""):
        self._ext = extend or ""
        return None

    def destroy(self):
        return None

    def _get(self, path, params=None):
        url = API + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        last = None
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": HOST + "/", "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=45) as r:
                    return json.loads(r.read().decode("utf-8", "ignore"))
            except Exception as e:
                last = e
        raise last

    def _card(self, v):
        title = v.get("title") or ""
        i18n = v.get("i18n_titles") or {}
        if isinstance(i18n, str):
            try:
                i18n = json.loads(i18n)
            except Exception:
                i18n = {}
        tw = i18n.get("zh-TW") if isinstance(i18n, dict) else None
        if tw:
            title = tw
        return {
            "vod_id": str(v.get("id") or ""),
            "vod_name": title,
            "vod_pic": v.get("thumbnail") or v.get("thumbnail_small") or "",
            "vod_remarks": v.get("remarks") or v.get("duration") or "",
            "vod_year": str(v.get("created_at") or "")[:4],
        }

    def _list(self, data, pg, limit=24):
        items = [self._card(v) for v in (data.get("list") or []) if v.get("id")]
        total = int(data.get("total") or len(items))
        pagecount = max(1, (total + limit - 1) // limit)
        return {"list": items, "page": int(pg), "pagecount": pagecount, "limit": limit, "total": total}

    def _diag(self, msg):
        return {"list": [{"vod_id": "diag", "vod_name": msg, "vod_pic": "", "vod_remarks": ""}], "page": 1, "pagecount": 1, "limit": 24, "total": 1}

    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name} for tid, name in CATS]
        try:
            d = self._get("/api/videos", {"page": 1, "limit": 24, "lang": "zh-TW"})["data"]
            return {"class": classes, "list": [self._card(v) for v in (d.get("list") or [])]}
        except Exception:
            return {"class": classes, "list": []}

    def homeVideoContent(self):
        try:
            d = self._get("/api/videos", {"page": 1, "limit": 24, "lang": "zh-TW"})["data"]
            return {"list": [self._card(v) for v in (d.get("list") or [])]}
        except Exception as e:
            return self._diag("LustPlus load failed: " + str(e)[:80])

    def categoryContent(self, tid, pg=1, filter=False, extend=None):
        try:
            pg = int(pg or 1)
            if tid in ("all", "", None):
                d = self._get("/api/videos", {"page": pg, "limit": 24, "lang": "zh-TW"})["data"]
            else:
                d = self._get("/api/videos/type", {"category": tid, "page": pg, "limit": 24, "lang": "zh-TW"})["data"]
            return self._list(d, pg)
        except Exception as e:
            return self._diag("LustPlus category failed: " + str(e)[:80])

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ""
        else:
            vid = str(ids or "").split(",")[0]
        try:
            v = self._get("/api/videos/" + urllib.parse.quote(vid), {"lang": "zh-TW"})["data"]
            i18n = v.get("i18n_titles") or {}
            if isinstance(i18n, str):
                try:
                    i18n = json.loads(i18n)
                except Exception:
                    i18n = {}
            title = (i18n.get("zh-TW") if isinstance(i18n, dict) else None) or v.get("title") or ""
            tags = v.get("tags") or []
            if isinstance(tags, str):
                try:
                    tags = json.loads(tags.replace("'", '"'))
                except Exception:
                    tags = [tags]
            play_url = v.get("play_url") or ""
            vod = {
                "vod_id": str(v.get("id") or vid),
                "vod_name": title,
                "vod_pic": v.get("thumbnail") or "",
                "vod_remarks": v.get("remarks") or "",
                "vod_year": str(v.get("created_at") or "")[:4],
                "vod_area": "",
                "vod_actor": "",
                "vod_director": "",
                "vod_content": v.get("content") or "",
                "type_name": v.get("type_name") or "",
                "vod_tag": ",".join(str(t) for t in tags),
                "vod_play_from": "LustPlus",
                "vod_play_url": play_url,
            }
            return {"list": [vod]}
        except Exception as e:
            return {"list": [{"vod_id": vid, "vod_name": "LustPlus detail failed: " + str(e)[:80], "vod_pic": "", "vod_play_from": "LustPlus", "vod_play_url": ""}]}

    def searchContent(self, key, quick=False, pg=1):
        try:
            pg = int(pg or 1)
            d = self._get("/api/videos/actions/search", {"keyword": key, "page": pg, "limit": 24, "lang": "zh-TW"})["data"]
            return self._list(d, pg)
        except Exception as e:
            return self._diag("LustPlus search failed: " + str(e)[:80])

    def playerContent(self, flag, id, vipFlags=None):
        url = str(id or "")
        if "$" in url:
            url = url.split("$", 1)[1]
        return {"parse": 0, "url": url, "header": {"User-Agent": UA, "Referer": HOST + "/"}}

    def localProxy(self, param):
        try:
            u = ""
            if isinstance(param, dict):
                u = param.get("u") or param.get("url") or ""
            if not u:
                return [404, "text/plain", "not found", {}]
            req = urllib.request.Request(u, headers={"User-Agent": UA, "Referer": HOST + "/"})
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read()
                mime = r.headers.get("Content-Type") or "application/octet-stream"
            return [200, mime, body, {}]
        except Exception as e:
            return [502, "text/plain", str(e)[:120], {}]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|mkv|flv|ts)(\?|$)", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action, value=None):
        return {}
