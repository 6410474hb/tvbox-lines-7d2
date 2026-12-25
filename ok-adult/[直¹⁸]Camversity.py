# -*- coding: utf-8 -*-
# Camversity 直播源 (CamSoda 白标站)
# API: /api/v1/browse/react?p={页}&gender-hide=m,t
# 分类: tabList 25 个，route 形如 /girls/new
# 播放: 直播流需 token，playerContent 交嗅探 (parse=1)

from base.spider import Spider as BaseSpider
import json
import urllib.parse


class Spider(BaseSpider):
    def init(self, extend=""):
        self.host = "https://camversity.com"
        self.api = self.host + "/api/v1"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Referer": self.host + "/",
        }
        self._tabs = None

    def _api(self, path):
        try:
            r = self.fetch(self.api + path, headers=self.headers)
            if isinstance(r, dict):
                return r
            txt = r.text if hasattr(r, "text") else str(r)
            return json.loads(txt)
        except Exception:
            return {}

    def _tabs_list(self):
        if self._tabs is None:
            d = self._api("/browse/react?p=1&gender-hide=m,t")
            tabs = []
            for t in d.get("tabList", []):
                title = t.get("title", "").strip()
                route = t.get("route", "").strip()
                if title and route:
                    tabs.append({"title": title, "route": route})
            self._tabs = tabs
        return self._tabs

    def _parse_users(self, d):
        items = []
        for u in d.get("userList", []):
            username = u.get("username", "")
            if not username:
                continue
            items.append({
                "vod_id": username,
                "vod_name": u.get("displayName", username),
                "vod_pic": u.get("thumbUrl", ""),
                "vod_remarks": u.get("subjectText", "")[:30] if u.get("subjectText") else u.get("status", ""),
            })
        return items

    def homeContent(self, filter):
        tabs = self._tabs_list()
        classes = [{"type_id": t["route"], "type_name": t["title"]} for t in tabs]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        d = self._api("/browse/react?p=1&gender-hide=m,t")
        return {"list": self._parse_users(d)}

    def categoryContent(self, tid, pg, filter, extend):
        # tid 是 route，如 /girls/new；翻页拼 ?p=
        route = tid if tid.startswith("/") else "/" + tid
        sep = "&" if "?" in route else "?"
        # route 本身是页面路径，转成 API 路径
        # /girls/new -> /browse/react?p={pg}&gender-hide=m,t&tab=new
        # 简化：直接用 browse API 加 tab 参数
        tab = route.strip("/").split("/")[-1]
        path = f"/browse/react?p={pg}&gender-hide=m,t"
        # 尝试带 tab 参数
        d = self._api(path + f"&tab={urllib.parse.quote(tab)}")
        items = self._parse_users(d)
        if not items and pg == "1":
            # tab 参数可能不对，回落到默认列表
            d = self._api(path)
            items = self._parse_users(d)
        total = d.get("totalCount", 0)
        per = d.get("perPageCount", 98) or 98
        pagecount = (total + per - 1) // per if total else 1
        return {
            "list": items,
            "page": int(pg),
            "pagecount": pagecount,
            "limit": per,
            "total": total,
        }

    def detailContent(self, ids):
        username = ids[0]
        return {
            "list": [{
                "vod_id": username,
                "vod_name": username,
                "vod_pic": "",
                "vod_play_from": "直播",
                "vod_play_url": f"{username}${self.host}/{username}",
            }]
        }

    def playerContent(self, flag, id, vipFlags):
        # 直播流带 token，直接拼 HLS 容易 404，交嗅探
        return {"parse": 1, "url": id}

    def searchContent(self, key, quick, pg="1"):
        # 站无公开搜索 API，留空
        return {"list": []}

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return True
