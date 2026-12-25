import json
from urllib.parse import urlencode

try:
    import requests
except ImportError:
    requests = None

try:
    from base.spider import Spider
except ImportError:
    Spider = object


class Spider(Spider):
    feed_host = "https://live.douyin.com"
    api_host = "https://www.iesdouyin.com"
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://www.douyin.com/series",
        "Accept": "application/json, text/plain, */*",
    }

    classes = [
        ("1957", "剧情"), ("1956", "喜剧"), ("1958", "古装"), ("1940", "爱情"),
        ("1944", "逆袭"), ("1941", "亲情"), ("1945", "奇幻"), ("1950", "悬疑"),
        ("1951", "惊悚"), ("1955", "动作"), ("1954", "战争"), ("1943", "青春"),
        ("1942", "友情"), ("2091", "恩怨斗争"), ("2092", "反转"),
        ("1952", "民俗文化"), ("1953", "二次元"), ("2089", "竞技"), ("2090", "正能量"),
        ("1959", "其他"),
    ]
    page_size = 16

    def init(self, extend=""):
        pass

    def _api_get(self, url, referer=None):
        h = dict(self.headers)
        if referer:
            h["Referer"] = referer
        try:
            if requests is not None:
                r = requests.get(url, headers=h, timeout=15)
                if r.status_code == 200:
                    return r.json()
            else:
                import urllib.request
                req = urllib.request.Request(url, headers=h)
                with urllib.request.urlopen(req, timeout=15) as r:
                    return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception:
            pass
        return {}

    def _cover(self, s):
        try:
            return (s.get("cover_url") or {}).get("url_list", [""])[0]
        except Exception:
            return ""

    def homeContent(self, filter=None):
        return {
            "class": [{"type_id": tid, "type_name": name} for tid, name in self.classes],
            "filters": {},
        }

    def homeVideoContent(self):
        return self.categoryContent("1957", 1)["list"]

    def categoryContent(self, tid, pg, filter=None, extend=None):
        pg = int(pg or 1)
        offset = (pg - 1) * self.page_size
        qs = urlencode({
            "aid": 6383,
            "offset": offset,
            "count": self.page_size,
            "content_type": tid,
        })
        data = self._api_get(
            "{}/aweme/v1/web/series/card/feed/?{}".format(self.feed_host, qs))
        vods = []
        for card in data.get("card_list") or []:
            s = card.get("series") or {}
            sid = s.get("series_id")
            if not sid:
                continue
            st = s.get("stats") or {}
            total = st.get("total_episode") or ""
            status_desc = (s.get("status") or {}).get("status_desc") or (
                "{}集".format(total) if total else "")
            vods.append({
                "vod_id": str(sid),
                "vod_name": s.get("series_name") or "",
                "vod_pic": self._cover(s),
                "vod_remarks": status_desc,
            })
        return {
            "list": vods,
            "page": pg,
            "pagecount": 999 if data.get("has_more") else pg,
            "limit": self.page_size,
            "total": 999999 if data.get("has_more") else len(vods),
        }

    def _episodes(self, series_id):
        """拉全部分集：返回 [(aweme_id, vid, paid_bool)]，按第1集→第N集顺序"""
        eps, cursor = [], 0
        referer = "{}/share/playlet/detail/{}/".format(self.api_host, series_id)
        while True:
            qs = urlencode({"playlet_id": series_id, "cursor": cursor, "count": 20})
            data = self._api_get(
                "{}/web/api/playlet/item/list/?{}".format(self.api_host, qs),
                referer=referer)
            items = data.get("aweme_list") or []
            for it in items:
                v = it.get("video") or {}
                paid = (it.get("series_paid_info") or {}).get("series_paid_tatus") == 1
                eps.append((str(it.get("aweme_id") or ""), v.get("vid") or "", paid))
            if not data.get("has_more") or not items:
                break
            cursor = data.get("cursor") or (cursor + len(items))
            if len(eps) > 500:
                break
        return eps

    def detailContent(self, ids):
        series_id = str(ids[0])
        referer = "{}/share/playlet/detail/{}/".format(self.api_host, series_id)
        qs = urlencode({"aid": 1128, "playlet_id": series_id})
        data = self._api_get(
            "{}/web/api/playlet/detail/?{}".format(self.api_host, qs),
            referer=referer)
        pi = data.get("playlet_info") or {}
        name = (pi.get("playlet_name") or "").replace("短剧 · ", "")
        cover = ""
        try:
            cover = (pi.get("cover_url") or {}).get("url_list", [""])[0]
        except Exception:
            pass
        total = pi.get("total_episode") or ""
        author = (pi.get("author") or {}).get("nickname") or ""
        charge = "付费剧" if pi.get("is_charge_series") else "免费"
        remarks = "{}集全·{}".format(total, charge) if total else charge

        eps = self._episodes(series_id)
        play_urls = []
        for i, (aweme_id, vid, paid) in enumerate(eps, 1):
            if not vid:
                continue
            tag = "第{}集{}".format(i, "[付费]" if paid else "")
            play_urls.append("{}${}".format(tag, vid))

        return {
            "list": [{
                "vod_id": series_id,
                "vod_name": name,
                "vod_pic": cover,
                "vod_remarks": remarks,
                "vod_actor": author,
                "vod_content": (pi.get("desc") or "").strip(),
                "vod_play_from": "抖音",
                "vod_play_url": "#".join(play_urls),
            }]
        }

    def searchContent(self, key, quick=False, pg="1"):
        # 抖音短剧无公开搜索接口
        return {"list": []}

    def playerContent(self, flag, id, vipFlags=None):
        vid = (id or "").strip()
        url = "https://aweme.snssdk.com/aweme/v1/play/?video_id={}&ratio=720p&line=0".format(vid)
        return {"parse": 0, "url": url, "header": self.headers}
