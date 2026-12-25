# 绿果短剧18 Python蜘蛛 作者：未知（待认领） 版本：v1.1.0 日期：2026-12-03
import json
import re
import time
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


TIMEOUT_MS = 8000
SITE_URL = "https://www.lvguodj.com"
API_URL = "https://www.lvguodj.com/api/v1"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_1_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Mobile/15E148 Safari/604.1"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"
PAGE_SIZE = 40
CATALOG_TTL = 600
IMAGE_MAX_BYTES = 20971520
CLASSES = [
    {
        "type_id": "all",
        "type_name": "全部",
    },
    {
        "type_id": "魔创",
        "type_name": "魔创",
    },
    {
        "type_id": "魔改",
        "type_name": "魔改",
    },
    {
        "type_id": "午夜",
        "type_name": "午夜",
    },
    {
        "type_id": "漫剧",
        "type_name": "漫剧",
    },
]
SORT_OPTIONS = [
    ("", "默认"),
    ("new", "最新上架"),
    ("hot", "最高热度"),
    ("fav", "最高收藏"),
]
WITHIN_OPTIONS = [
    ("", "不限"),
    ("7", "7天内上新"),
    ("14", "14天内上新"),
    ("30", "30天内上新"),
    ("90", "90天内上新"),
]
THEME_TAGS = [
    "脑洞",
    "自拍偷拍",
    "成人短剧",
    "AI换脸",
    "霸总",
    "国产主播",
    "成人漫剧",
    "AI短片",
    "仙侠",
    "探花大全",
    "AI影视",
    "喜剧",
    "直播裸聊",
    "玄幻",
    "家庭乱伦",
    "虐恋",
    "激情野战",
    "青春",
    "偷情系列",
    "修仙",
    "颜射内射",
    "剧情",
    "熟女诱惑",
    "权谋",
    "角色扮演",
    "未世",
    "强奸乱伦",
    "科幻",
    "巨乳尤物",
    "犯罪",
    "口交肛交",
    "悬疑",
    "自慰高潮",
    "冒险",
    "SM重味",
    "种田",
    "母狗系列",
    "奇幻",
    "SM调教",
    "恐怖",
    "群P互换",
    "国产传媒",
    "灵异",
    "日本女优",
    "战神",
    "韩国精选",
    "修真",
    "欧美劲爆",
    "伦理影片",
    "吃瓜娱乐",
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
        self._token_value = ""
        self._token_until = 0.0
        self._catalog_at = 0.0
        self._catalog_items = []

    def init(self, extend=""):
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return ".m3u8" in low or ".mp4" in low

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _api(self, path, params=None, method="GET", token=False):
        url = API_URL + path
        headers = {
            "User-Agent": UA,
            "Accept": "application/json",
        }
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
        }
        if params:
            options["params"] = params
        if method == "POST":
            options["method"] = "POST"
            options["body"] = "{}"
            headers["Content-Type"] = "application/json"
        if token:
            headers["X-Age-Token"] = self._age_token()
        last_err = ""
        resp = None
        for attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception as err:
                last_err = str(err)
                if attempt == 0:
                    continue
                raise
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
            break
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code") or 0
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        try:
            body = json.loads(content)
        except Exception:
            body = {}
        return code, body

    def _age_token(self, force=False):
        now = time.time()
        if not force:
            if self._token_value:
                if now < self._token_until:
                    return self._token_value
        status, body = self._api("/age/confirm", method="POST")
        data = body.get("data") or {}
        value = str(data.get("token") or "")
        if not value:
            raise RuntimeError("年龄确认失败")
        try:
            seconds = int(data.get("expires_in") or 2592000)
        except Exception:
            seconds = 2592000
        self._token_value = value
        self._token_until = now + max(600, seconds - 300)
        return value

    def _pic(self, cover):
        if not cover:
            return ""
        return self.proxyUrl(
            {
                "type": "img",
                "url": cover,
            }
        )

    def _card(self, item):
        total = item.get("episode_count") or item.get("total_episodes") or 0
        remarks = ""
        if total:
            remarks = "全%s集" % total
        return {
            "vod_id": str(item.get("id")),
            "vod_name": str(item.get("title") or ""),
            "vod_pic": self._pic(str(item.get("cover_url") or "")),
            "vod_remarks": format_remarks(remarks),
            "style": {
                "type": "rect",
                "ratio": 0.75,
            },
        }

    def _filters_for(self):
        sort_values = []
        for value, name in SORT_OPTIONS:
            sort_values.append(
                {
                    "n": name,
                    "v": value,
                }
            )
        within_values = []
        for value, name in WITHIN_OPTIONS:
            within_values.append(
                {
                    "n": name,
                    "v": value,
                }
            )
        tag_values = [
            {
                "n": "全部",
                "v": "",
            },
        ]
        for tag in THEME_TAGS:
            tag_values.append(
                {
                    "n": tag,
                    "v": tag,
                }
            )
        groups = [
            {
                "key": "sort",
                "name": "排序",
                "value": sort_values,
            },
            {
                "key": "within",
                "name": "上新",
                "value": within_values,
            },
            {
                "key": "tag",
                "name": "主题",
                "value": tag_values,
            },
        ]
        return groups

    def homeContent(self, filter):
        classes = []
        for item in CLASSES:
            classes.append(
                {
                    "type_id": item["type_id"],
                    "type_name": item["type_name"],
                }
            )
        result = {
            "class": classes,
        }
        if filter:
            filters = {}
            for item in CLASSES:
                filters[item["type_id"]] = self._filters_for()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        try:
            status, body = self._api(
                "/dramas",
                {
                    "page": 1,
                    "limit": PAGE_SIZE,
                    "sort": "hot",
                },
            )
            items = []
            for x in body.get("data") or []:
                items.append(self._card(x))
            return {"list": items[:36]}
        except Exception as err:
            return {
                "list": [],
                "msg": "首页加载失败：%s" % err,
            }

    def _list_params(self, tid, page, filt):
        params = {
            "page": page,
            "limit": PAGE_SIZE,
        }
        if tid and tid != "all":
            params["category"] = tid
        sort_values = set()
        for value, name in SORT_OPTIONS:
            sort_values.add(value)
        within_values = set()
        for value, name in WITHIN_OPTIONS:
            within_values.add(value)
        tag_values = set()
        for tag in THEME_TAGS:
            tag_values.add(tag)
        allowed = {
            "sort": sort_values,
            "within": within_values,
            "tag": tag_values,
        }
        for key, values in (filt or {}).items():
            value = str(values or "")
            if value and key in allowed and value in allowed[key]:
                params[key] = value
        return params

    def categoryContent(self, tid, pg, filter, extend):
        slug = str(tid or "all")
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        ext = {}
        if isinstance(extend, dict):
            ext = extend
        try:
            status, body = self._api(
                "/dramas",
                self._list_params(slug, page, ext),
            )
            items = []
            for x in body.get("data") or []:
                items.append(self._card(x))
            try:
                total = int(body.get("total") or 0)
            except Exception:
                total = 0
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < 1:
                pagecount = 1
            if not items:
                pagecount = 1
            limit = PAGE_SIZE
            if items:
                limit = len(items)
            return {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": limit,
                "total": total,
            }
        except Exception as err:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "msg": "分类加载失败：%s" % err,
            }

    def _catalog(self):
        now = time.time()
        if self._catalog_items:
            if now - self._catalog_at < CATALOG_TTL:
                return self._catalog_items
        items = []
        page = 1
        while page <= 30:
            status, body = self._api(
                "/dramas",
                {
                    "page": page,
                    "limit": 100,
                },
            )
            data = body.get("data") or []
            items.extend(data)
            try:
                total = int(body.get("total") or 0)
            except Exception:
                total = 0
            if len(items) >= total or not data:
                break
            page += 1
        if items:
            self._catalog_at = now
            self._catalog_items = items
        return items

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip().lower()
        if not keyword:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        try:
            catalog = self._catalog()
        except Exception as err:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "msg": "搜索失败：%s" % err,
            }
        matched = []
        for x in catalog:
            if keyword in str(x.get("title") or "").lower():
                matched.append(x)
        total = len(matched)
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        if pagecount < 1:
            pagecount = 1
        start = (page - 1) * PAGE_SIZE
        items = []
        for x in matched[start:start + PAGE_SIZE]:
            items.append(self._card(x))
        if not items:
            pagecount = 1
        limit = PAGE_SIZE
        if items:
            limit = len(items)
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def _detail(self, video_id):
        cid = str(video_id or "").strip()
        if not cid:
            raise RuntimeError("内容标识无效")
        status, body = self._api("/dramas/" + quote(cid, safe=""))
        data = body.get("data") or {}
        if not data:
            raise RuntimeError("详情不存在")
        episodes = data.get("episodes") or []
        episodes = [e for e in episodes if e.get("id")]
        episodes.sort(key=lambda e: e.get("episode_number") or 0)
        parts = []
        for e in episodes:
            num = e.get("episode_number") or 0
            name = str(e.get("title") or ("第%s集" % num))
            name = name.replace("$", "").replace("#", "")
            parts.append("%s$%s@@%s" % (name, cid, e.get("id")))
        title = str(data.get("title") or "")
        intro = str(data.get("description") or "")
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        if intro:
            content = "\n".join(brand_lines) + "\n" + intro
        else:
            fallback_lines = [
                "标题：" + title,
                "分类：" + str(data.get("category") or ""),
                "片源：" + self.siteUrl,
                "编号：" + cid,
            ]
            content = "\n".join(brand_lines + fallback_lines)
        cover = str(data.get("cover_url") or "")
        remarks = ""
        if parts:
            remarks = "全%s集" % len(parts)
        vod = {
            "vod_id": cid,
            "vod_name": title,
            "vod_pic": self._pic(cover),
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(remarks),
            "type_name": str(data.get("category") or ""),
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": content,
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

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        pid = str(id or "").strip()
        match = re.match(r"^(\d+)@@(\d+)$", pid)
        if not match:
            return {
                "parse": 0,
                "url": "",
                "msg": "播放标识无效",
            }
        path = "/dramas/%s/episodes/%s/play-url" % (
            match.group(1),
            match.group(2),
        )
        try:
            status, body = self._api(path, token=True)
            if (body.get("error") or "") == "age_required":
                self._age_token(force=True)
                status, body = self._api(path, token=True)
        except Exception as err:
            return {
                "parse": 0,
                "url": "",
                "msg": "播放地址获取失败：%s" % err,
            }
        url = str((body.get("data") or {}).get("url") or "")
        if url.startswith("http"):
            result = {
                "parse": 0,
                "url": url,
                "header": {
                    "User-Agent": UA,
                },
            }
            if ".m3u8" not in url.lower():
                result["format"] = "hls"
            return result
        err = str(body.get("error") or "")
        notes = {
            "vip_required": "该集需开通会员后观看",
            "ad_required": "该集需在网页看广告解锁",
            "episode locked": "该集需解锁后观看",
            "age_required": "年龄确认失败，请重试",
        }
        msg = notes.get(err)
        if not msg:
            msg = "播放地址获取失败：%s" % (err or status)
        return {
            "parse": 0,
            "url": "",
            "msg": msg,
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

