# 爱果短剧18 Python蜘蛛 作者：未知（待认领） 版本：v1.1.0 日期：2026-12-03
import json
import re
import uuid

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


TIMEOUT_MS = 8000
SITE_URL = "https://aigo.me"
API_URL = "https://aigo.me/api/ui"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"
PAGE_SIZE = 20
IMAGE_MAX_BYTES = 20971520
FALLBACK_CLASSES = [
    {
        "type_id": "2fabdc14-040d-4521-a384-01ff6739f263",
        "type_name": "黄果短剧",
    },
    {
        "type_id": "550d33e8-fc22-4d3e-9548-80426fa68718",
        "type_name": "爱果原创",
    },
    {
        "type_id": "6d650047-4b52-4099-8f32-3edac58526ee",
        "type_name": "魔改短剧",
    },
]


def format_remarks(meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(
        r"[\r\n\t]+",
        " ",
        clean_meta
    ).strip()
    if clean_meta:
        return "影视 · %s" % clean_meta
    return "影视"


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE_URL
        self.classes = []
        for item in FALLBACK_CLASSES:
            self.classes.append(
                {
                    "type_id": item["type_id"],
                    "type_name": item["type_name"],
                }
            )

    def init(self, extend=""):
        try:
            data = self._api("/catalog/categories")
            classes = []
            for c in data.get("data") or []:
                cid = c.get("id") or ""
                cname = c.get("name") or ""
                if cid and cname:
                    classes.append(
                        {
                            "type_id": cid,
                            "type_name": cname,
                        }
                    )
            if classes:
                self.classes = classes
        except Exception:
            pass
        return None

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return ".m3u8" in low or ".mp4" in low

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _api(self, path, params=None):
        headers = {
            "User-Agent": UA,
            "Referer": SITE_URL + "/",
        }
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
        }
        if params:
            options["params"] = params
        last_err = None
        for attempt in range(2):
            try:
                return self.net.json(API_URL + path, options)
            except Exception as err:
                last_err = err
                if attempt == 0:
                    continue
                raise

    def _remarks(self, d):
        total = d.get("episodeCount") or 0
        pub = d.get("publishedEpisodeCount") or total
        try:
            total = int(total)
            pub = int(pub)
        except Exception:
            return "影视"
        base = ""
        if total and pub < total:
            base = "更新至%s集" % pub
        elif total:
            base = "全%s集" % total
        if d.get("isVip"):
            if base:
                base = base + " · VIP"
            else:
                base = "VIP"
        return format_remarks(base)

    def _pic(self, cover):
        if not cover:
            return ""
        return self.proxyUrl(
            {
                "type": "img",
                "url": cover,
            }
        )

    def _vod(self, d):
        return {
            "vod_id": d.get("id") or "",
            "vod_name": d.get("title") or "",
            "vod_pic": self._pic(d.get("coverUrl") or ""),
            "vod_remarks": self._remarks(d),
            "style": {
                "type": "rect",
                "ratio": 0.75,
            },
        }

    def _list_result(self, data, pg):
        items = data.get("data") or []
        videos = []
        for d in items:
            if isinstance(d, dict):
                videos.append(self._vod(d))
        try:
            page = int(data.get("page") or pg)
        except Exception:
            page = 1
        try:
            pagecount = int(data.get("totalPages") or 1)
        except Exception:
            pagecount = 1
        try:
            limit = int(data.get("pageSize") or PAGE_SIZE)
        except Exception:
            limit = PAGE_SIZE
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0
        if pagecount < 1:
            pagecount = 1
        if limit < 1:
            limit = PAGE_SIZE
        if not videos:
            pagecount = 1
        return {
            "list": videos,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def homeContent(self, filter):
        result = {
            "class": self.classes,
        }
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        try:
            data = self._api(
                "/catalog/dramas",
                {
                    "page": 1,
                    "pageSize": PAGE_SIZE,
                },
            )
            return {
                "list": self._list_result(data, 1)["list"],
            }
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        try:
            data = self._api(
                "/catalog/dramas",
                {
                    "page": page,
                    "pageSize": PAGE_SIZE,
                    "categoryId": tid,
                },
            )
            return self._list_result(data, page)
        except Exception as err:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "msg": "分类加载失败：%s" % err,
            }

    def _detail(self, video_id):
        did = str(video_id)
        detail = self._api("/catalog/dramas/" + did)
        if isinstance(detail, dict) and isinstance(
            detail.get("data"),
            dict
        ):
            d = detail.get("data")
        else:
            d = detail
        episodes = []
        page = 1
        total_pages = 1
        while page <= total_pages and page <= 20:
            ed = self._api(
                "/catalog/dramas/%s/episodes" % did,
                {
                    "page": page,
                    "pageSize": 100,
                },
            )
            episodes.extend(ed.get("data") or [])
            try:
                total_pages = int(ed.get("totalPages") or 1)
            except Exception:
                total_pages = 1
            page += 1
        parts = []
        for ep in episodes:
            num = ep.get("episodeNumber")
            epid = ep.get("id")
            if num is None or not epid:
                continue
            name = ep.get("title") or ""
            if not name:
                name = "第%s集" % num
            elif str(name).strip() in (str(num), "第%s集" % num):
                name = "第%s集" % num
            name = str(name).replace("$", "").replace("#", "")
            if ep.get("isVip"):
                name = name + " · VIP"
            parts.append("%s$%s|%s|%s" % (name, did, epid, num))
        tags = []
        for t in d.get("tags") or []:
            if isinstance(t, dict) and t.get("name"):
                tags.append(t["name"])
        year = ""
        upd = d.get("lastContentPublishedAt") or d.get("updatedAt") or ""
        if isinstance(upd, str) and len(upd) >= 4:
            year = upd[:4]
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        title = d.get("title") or ""
        intro = d.get("description") or ""
        if intro:
            content = "\n".join(brand_lines) + "\n" + intro
        else:
            fallback_lines = [
                "标题：" + title,
                "分类：" + str(d.get("category") or ""),
                "片源：" + self.siteUrl,
                "编号：" + did,
            ]
            content = "\n".join(brand_lines + fallback_lines)
        cover = d.get("coverUrl") or ""
        type_names = []
        category = d.get("category") or ""
        if category:
            type_names.append(category)
        for tag in tags:
            type_names.append(tag)
        vod = {
            "vod_id": did,
            "vod_name": title,
            "vod_pic": self._pic(cover),
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_year": year,
            "vod_area": "",
            "vod_remarks": self._remarks(d),
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": content,
            "type_name": " / ".join(type_names),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(parts),
            "style": {
                "type": "rect",
                "ratio": 0.75,
            },
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            vods = []
            for video_id in ids:
                item = self._detail(video_id)
                vods.extend(item["list"])
            return {"list": vods}
        except Exception as err:
            return {
                "list": [],
                "msg": "详情加载失败：%s" % err,
            }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        try:
            data = self._api(
                "/catalog/dramas",
                {
                    "page": page,
                    "pageSize": PAGE_SIZE,
                    "q": key,
                },
            )
            return self._list_result(data, page)
        except Exception as err:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "msg": "搜索失败：%s" % err,
            }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        parts = str(id).split("|")
        epid = ""
        if len(parts) > 1:
            epid = parts[1]
        else:
            epid = parts[0]
        header = {
            "User-Agent": UA,
        }
        url = ""
        key = str(uuid.uuid4())
        for attempt in range(2):
            try:
                resp = self.net.req(
                    API_URL + "/episodes/" + epid + "/playback",
                    {
                        "method": "POST",
                        "body": "{}",
                        "headers": {
                            "Content-Type": "application/json",
                            "Idempotency-Key": key,
                            "User-Agent": UA,
                            "Referer": SITE_URL + "/",
                        },
                        "timeout": TIMEOUT_MS,
                    },
                )
            except Exception:
                break
            if resp.get("error"):
                break
            code = resp.get("code") or 0
            if code == 200:
                try:
                    body = json.loads(resp.get("content") or "{}")
                except Exception:
                    body = {}
                url = body.get("playUrl") or ""
                break
            if code == 401:
                try:
                    body = json.loads(resp.get("content") or "{}")
                except Exception:
                    body = {}
                if body.get("code") == "PLAYBACK_GUEST_COOKIE_REQUIRED":
                    if attempt == 0:
                        continue
            break
        if url:
            result = {
                "parse": 0,
                "playUrl": "",
                "url": url,
                "header": header,
            }
            if ".m3u8" not in url.lower():
                result["format"] = "hls"
            return result
        drama = parts[0]
        num = "1"
        if len(parts) > 2:
            num = parts[2]
        web = "%s/play/%s?ep=%s&episodeId=%s" % (
            SITE_URL,
            drama,
            num,
            epid,
        )
        return {
            "parse": 1,
            "playUrl": "",
            "url": web,
            "header": header,
        }

    def _image_mime(self, raw):
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if raw[:4] == b"GIF8":
            return "image/gif"
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def proxy(self, params):
        target = ""
        if isinstance(params, dict):
            target = params.get("url") or ""
        if not target:
            return [
                404,
                "text/plain",
                b"",
            ]
        try:
            resp = self.net.req(
                target,
                {
                    "headers": {
                        "User-Agent": UA,
                        "Referer": SITE_URL + "/",
                    },
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                },
            )
        except Exception:
            return [
                404,
                "text/plain",
                b"",
            ]
        if resp.get("error"):
            return [
                404,
                "text/plain",
                b"",
            ]
        if resp.get("code") != 200:
            return [
                resp.get("code") or 404,
                "text/plain",
                b"",
            ]
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > IMAGE_MAX_BYTES:
            return [
                413,
                "text/plain",
                b"",
            ]
        mime = self._image_mime(raw)
        if not mime:
            return [
                415,
                "text/plain",
                b"",
            ]
        return [
            200,
            mime,
            raw,
        ]

    def liveContent(self, url):
        return {"list": []}

