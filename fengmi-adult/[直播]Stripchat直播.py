# Stripchat直播 FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import base64
import gzip
import json
import math
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOST = "https://stripchat.com"
API_URL = "https://go.mavrtracktor.com/api/models"
WORKER_URL = "https://strip.5568999.cc.cd/mouflon/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 60
TIMEOUT_MS = 8000
FALLBACK_PIC = "https://stripchat.com/apple-touch-icon.png"
FALLBACK_RATIO = 1.0
SEARCH_TAGS = [
    "girls",
    "couples",
    "men",
    "trans",
]
BRAND_NAME = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"

CLASSES = [
    {
        "type_id": "continuous_feed",
        "type_name": "📺 连刷模式",
    },
    {
        "type_id": "girls/chinese",
        "type_name": "🇨🇳中国女孩",
    },
    {
        "type_id": "girls/japanese",
        "type_name": "🇯🇵日本女孩",
    },
    {
        "type_id": "girls/korean",
        "type_name": "🇰🇷韩国女孩",
    },
    {
        "type_id": "girls/vietnamese",
        "type_name": "🇻🇳越南女孩",
    },
    {
        "type_id": "girls/ukrainian",
        "type_name": "🇺🇦乌克兰女孩",
    },
    {
        "type_id": "girls/russian",
        "type_name": "🇷🇺俄罗斯女孩",
    },
    {
        "type_id": "girls/american",
        "type_name": "🇺🇸美国女孩",
    },
    {
        "type_id": "girls/colombian",
        "type_name": "🇨🇴哥伦比亚女孩",
    },
    {
        "type_id": "girls/german",
        "type_name": "🇩🇪德国女孩",
    },
    {
        "type_id": "girls/french",
        "type_name": "🇫🇷法国女孩",
    },
    {
        "type_id": "girls/uk-models",
        "type_name": "🇬🇧英国女孩",
    },
    {
        "type_id": "girls/canadian",
        "type_name": "🇨🇦加拿大女孩",
    },
    {
        "type_id": "girls/mexican",
        "type_name": "🇲🇽墨西哥女孩",
    },
    {
        "type_id": "girls/indian",
        "type_name": "🇮🇳印度女孩",
    },
    {
        "type_id": "girls/venezuelan",
        "type_name": "🇻🇪委内瑞拉女孩",
    },
    {
        "type_id": "girls/romanian",
        "type_name": "🇷🇴罗马尼亚女孩",
    },
    {
        "type_id": "girls/african",
        "type_name": "🌍非洲女孩",
    },
    {
        "type_id": "girls/spanish-speaking",
        "type_name": "🇪🇸西班牙女孩",
    },
    {
        "type_id": "girls/arab",
        "type_name": "🇸🇦阿拉伯女孩",
    },
    {
        "type_id": "girls/kenyan",
        "type_name": "🇰🇪肯尼亚女孩",
    },
    {
        "type_id": "girls/south-african",
        "type_name": "🇿🇦南非女孩",
    },
    {
        "type_id": "girls/brazilian",
        "type_name": "🇧🇷巴西女孩",
    },
    {
        "type_id": "girls/thai",
        "type_name": "🇹🇭泰国女孩",
    },
    {
        "type_id": "girls/italian",
        "type_name": "🇮🇹意大利女孩",
    },
    {
        "type_id": "girls/teens",
        "type_name": "少女18+",
    },
    {
        "type_id": "girls/young",
        "type_name": "鲜嫩青年22+",
    },
    {
        "type_id": "girls/milfs",
        "type_name": "熟女",
    },
    {
        "type_id": "girls/mature",
        "type_name": "成熟",
    },
    {
        "type_id": "girls/grannies",
        "type_name": "老奶奶",
    },
    {
        "type_id": "girls/white",
        "type_name": "白人",
    },
    {
        "type_id": "girls/asian",
        "type_name": "亚洲人",
    },
    {
        "type_id": "girls/latin",
        "type_name": "拉丁人",
    },
    {
        "type_id": "girls/ebony",
        "type_name": "黑珍珠",
    },
    {
        "type_id": "girls/new",
        "type_name": "最新女主播",
    },
    {
        "type_id": "girls",
        "type_name": "全部女主播",
    },
    {
        "type_id": "couples/chinese",
        "type_name": "中国情侣",
    },
    {
        "type_id": "couples/popular",
        "type_name": "热门情侣",
    },
    {
        "type_id": "couples/new",
        "type_name": "最新情侣",
    },
    {
        "type_id": "couples",
        "type_name": "全部情侣",
    },
    {
        "type_id": "men/popular",
        "type_name": "最受欢迎",
    },
    {
        "type_id": "men/gay-couples",
        "type_name": "男同伴侣",
    },
    {
        "type_id": "men/gays",
        "type_name": "男同聊天",
    },
    {
        "type_id": "men/straight",
        "type_name": "直男",
    },
    {
        "type_id": "men",
        "type_name": "全部男主播",
    },
    {
        "type_id": "trans/popular",
        "type_name": "热门跨性别",
    },
    {
        "type_id": "trans/new",
        "type_name": "最新跨性别",
    },
    {
        "type_id": "trans",
        "type_name": "全部跨性别",
    },
]
CLASS_NAME = {}
for _c in CLASSES:
    CLASS_NAME[_c["type_id"]] = _c["type_name"]

FEED_CHANNELS = [
    {
        "id": "feed_chinese",
        "name": "🇨🇳 华语佳丽·中国女孩连刷",
        "tag": "girls/chinese",
        "path": "/girls/chinese",
    },
    {
        "id": "feed_asian",
        "name": "🌸 东方风情·亚洲专区连刷",
        "tag": "girls/asian",
        "path": "/girls/asian",
    },
    {
        "id": "feed_girls",
        "name": "🔥 全员热门·女主播连刷",
        "tag": "girls",
        "path": "/girls",
    },
    {
        "id": "feed_couples",
        "name": "👩❤👨 激情互动·情侣连刷",
        "tag": "couples",
        "path": "/couples",
    },
    {
        "id": "feed_trans",
        "name": "🌈 特色风情·跨性别连刷",
        "tag": "trans",
        "path": "/trans",
    },
    {
        "id": "feed_men",
        "name": "🕺 活力型男·男主播连刷",
        "tag": "men",
        "path": "/men",
    },
]


def _b64e(text):
    raw = base64.urlsafe_b64encode(str(text).encode("utf-8")).decode("ascii")
    return raw.rstrip("=")


def _b64d(text):
    try:
        pad = "=" * (-len(str(text)) % 4)
        return base64.urlsafe_b64decode(
            (str(text) + pad).encode("ascii")
        ).decode("utf-8", "ignore")
    except Exception:
        return ""


def _clean_episode_name(name):
    return str(name or "").replace("$", "＄").replace("#", "＃").strip()


def _brand_content(lines):
    block = [
        "影视官方交流群：@channel",
        "当前主站：" + HOST,
        "".join("━" for _ in range(28)),
        "".join("━" for _ in range(7)),
    ]
    block.extend(lines)
    return "\n".join(block)


def _empty_page(page):
    return {
        "list": [],
        "page": page,
        "pagecount": 1,
        "limit": PAGE_SIZE,
        "total": 0,
    }


def _header(headers, name):
    if not isinstance(headers, dict):
        return ""
    wanted = str(name).lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            if isinstance(value, list):
                return str(value[0]) if value else ""
            return str(value or "")
    return ""


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = HOST
        self.siteName = "Stripchat直播"
        self.extend = ""
        self._ua = UA

    def init(self, extend=""):
        self.extend = extend or ""
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        if any(
            bad in low
            for bad in (
                "preview.mp4",
                "sample.mp4",
                "trailer.mp4",
                "native-ad",
            )
        ):
            return False
        return any(
            k in low
            for k in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".ts",
                ".mpd",
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _parse_json_response(self, response):
        if response.get("error"):
            raise RuntimeError(str(response.get("error")))
        code = int(response.get("code", 0))
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %s" % code)
        raw = response.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = bytes(raw)
        enc = _header(response.get("headers"), "Content-Encoding").lower()
        if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
            try:
                raw = gzip.decompress(raw)
            except Exception:
                raw = zlib.decompress(raw, 31)
        elif "deflate" in enc:
            try:
                raw = zlib.decompress(raw)
            except Exception:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        text = raw.decode("utf-8", "ignore")
        data = json.loads(text)
        if isinstance(data, dict):
            return data
        return {}

    def _fetch_json(self, url):
        headers = {
            "User-Agent": self._ua,
            "Referer": HOST + "/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        for attempt in range(2):
            try:
                response = self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
                )
                return self._parse_json_response(response)
            except Exception:
                if attempt == 0:
                    continue
                return {}
        return {}

    def _models_url(self, tag, limit, offset):
        t = urllib.parse.quote(str(tag or "girls"), safe="/")
        return (
            API_URL
            + "?tag="
            + t
            + "&forceClient=1&stripcashR=0&limit="
            + str(limit)
            + "&usePreroll&webp=1&type=popular&timezone=Asia/Shanghai&offset="
            + str(offset)
        )

    def _rooms(self, data):
        models = data.get("models") if isinstance(data, dict) else None
        rooms = []
        seen = set()
        for m in models or []:
            if not isinstance(m, dict):
                continue
            if str(m.get("status") or "") != "public":
                continue
            sid = str(m.get("id") or "").strip()
            if not sid or sid in seen:
                continue
            seen.add(sid)
            pic = str(
                m.get("snapshotUrl")
                or m.get("popularSnapshotUrl")
                or m.get("previewUrlThumbBig")
                or ""
            )
            try:
                viewers = int(m.get("viewersCount") or 0)
            except Exception:
                viewers = 0
            stream = m.get("stream") or {}
            ratio = 1.78
            try:
                sw = int(stream.get("width") or 0)
                sh = int(stream.get("height") or 0)
                if sw > 0 and sh > 0:
                    ratio = round(sw / sh, 2)
            except Exception:
                ratio = 1.78
            rooms.append(
                {
                    "id": sid,
                    "name": str(m.get("username") or sid),
                    "pic": pic,
                    "viewers": viewers,
                    "hd": bool(m.get("broadcastHD")),
                    "ratio": ratio,
                }
            )
        return rooms

    def _room_token(self, room, catname):
        payload = {
            "id": room["id"],
            "name": room["name"],
            "pic": room.get("pic") or "",
            "viewers": room.get("viewers") or 0,
            "cat": catname or "",
            "hd": 1 if room.get("hd") else 0,
            "ratio": room.get("ratio") or 1.78,
        }
        return "room@@" + _b64e(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        )

    def _room_from_token(self, raw):
        if str(raw or "").startswith("room@@"):
            text = _b64d(str(raw)[6:])
            try:
                info = json.loads(text) if text else {}
            except Exception:
                info = {}
            if isinstance(info, dict) and str(info.get("id") or ""):
                try:
                    ratio = float(info.get("ratio") or 1.78)
                except Exception:
                    ratio = 1.78
                return {
                    "id": str(info.get("id")),
                    "name": str(info.get("name") or info.get("id")),
                    "pic": str(info.get("pic") or ""),
                    "viewers": info.get("viewers") or 0,
                    "cat": str(info.get("cat") or ""),
                    "hd": bool(info.get("hd")),
                    "ratio": ratio,
                }
            return {}
        if str(raw or "").isdigit():
            return {
                "id": str(raw),
                "name": str(raw),
                "pic": "",
                "viewers": 0,
                "cat": "",
                "hd": False,
                "ratio": 1.78,
            }
        return {}

    def _vod_item(self, room, catname):
        if room.get("viewers"):
            remarks = BRAND_NAME + " | 👤" + str(room["viewers"]) + "人"
        else:
            remarks = BRAND_NAME + " | 正在直播"
        return {
            "vod_id": self._room_token(room, catname),
            "vod_name": room["name"],
            "vod_pic": room.get("pic") or FALLBACK_PIC,
            "vod_remarks": remarks,
            "style": {
                "type": "rect",
                "ratio": room.get("ratio") or 1.78,
            },
        }

    def _feed_covers(self, channels):
        covers = {}
        missing = []
        for channel in channels:
            key = "sc_cover_" + channel["id"]
            try:
                cached = self.local.get(key)
            except Exception:
                cached = None
            if isinstance(cached, dict) and cached.get("pic"):
                try:
                    ratio = float(cached.get("ratio") or 1.78)
                except Exception:
                    ratio = 1.78
                covers[channel["id"]] = (str(cached["pic"]), ratio)
            elif isinstance(cached, str) and cached:
                covers[channel["id"]] = (cached, 1.78)
            else:
                missing.append(channel)
        if missing:
            headers = {
                "User-Agent": self._ua,
                "Referer": HOST + "/",
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate",
                "Connection": "keep-alive",
            }
            batch_requests = []
            for channel in missing:
                batch_requests.append(
                    {
                        "url": self._models_url(channel["tag"], 10, 0),
                        "options": {
                            "headers": headers,
                            "timeout": TIMEOUT_MS,
                            "buffer": 3,
                        },
                    }
                )
            try:
                responses = self.net.batch(batch_requests)
            except Exception:
                responses = []
            for index, channel in enumerate(missing):
                pic = ""
                ratio = 1.78
                if index < len(responses):
                    try:
                        data = self._parse_json_response(responses[index])
                        for room in self._rooms(data):
                            if room.get("pic"):
                                pic = room["pic"]
                                ratio = room.get("ratio") or 1.78
                                break
                    except Exception:
                        pic = ""
                if pic:
                    try:
                        self.local.set(
                            "sc_cover_" + channel["id"],
                            {
                                "pic": pic,
                                "ratio": ratio,
                            },
                        )
                    except Exception:
                        pass
                    covers[channel["id"]] = (pic, ratio)
                else:
                    covers[channel["id"]] = (FALLBACK_PIC, FALLBACK_RATIO)
        return covers

    def homeContent(self, filter):
        result = {"class": CLASSES}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        data = self._fetch_json(self._models_url("girls", PAGE_SIZE, 0))
        rooms = self._rooms(data)
        items = []
        for r in rooms:
            items.append(self._vod_item(r, CLASS_NAME.get("girls", "")))
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if str(tid or "") == "continuous_feed":
            if page > 1:
                return _empty_page(page)
            covers = self._feed_covers(FEED_CHANNELS)
            items = []
            for ch in FEED_CHANNELS:
                cover, ratio = covers.get(ch["id"], (FALLBACK_PIC, FALLBACK_RATIO))
                items.append(
                    {
                        "vod_id": "feed@@" + ch["id"],
                        "vod_name": ch["name"],
                        "vod_pic": cover,
                        "vod_remarks": BRAND_NAME + " | 自动切台",
                        "style": {
                            "type": "rect",
                            "ratio": ratio,
                        },
                    }
                )
            return {
                "list": items,
                "page": 1,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": len(items),
            }
        data = self._fetch_json(
            self._models_url(tid, PAGE_SIZE, (page - 1) * PAGE_SIZE)
        )
        rooms = self._rooms(data)
        catname = CLASS_NAME.get(str(tid or ""), "")
        total = data.get("total") if isinstance(data, dict) else None
        if not rooms:
            return _empty_page(page)
        if isinstance(total, int) and total > 0:
            pagecount = int(math.ceil(total / float(PAGE_SIZE)))
            total_out = total
        elif len(rooms) >= PAGE_SIZE:
            pagecount = page + 1
            total_out = 0
        else:
            pagecount = page
            total_out = 0
        items = []
        for r in rooms:
            items.append(self._vod_item(r, catname))
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total_out,
        }

    def _detail(self, video_id):
        raw = str(video_id or "")
        if not raw:
            return {
                "list": [],
                "msg": "缺少直播间 ID",
            }
        if raw.startswith("feed@@"):
            feed_id = raw.split("@@", 1)[1] if "@@" in raw else ""
            channel = None
            for ch in FEED_CHANNELS:
                if ch["id"] == feed_id:
                    channel = ch
                    break
            if channel is None:
                return {
                    "list": [],
                    "msg": "缺少直播间 ID",
                }
            seen = set()
            live = []
            for offset in (0, 60):
                data = self._fetch_json(self._models_url(channel["tag"], 60, offset))
                for room in self._rooms(data):
                    if room["id"] not in seen:
                        seen.add(room["id"])
                        live.append(room)
            episodes = []
            for idx, room in enumerate(live, 1):
                episodes.append(
                    "%d. %s$play@@%s@@720p"
                    % (
                        idx,
                        _clean_episode_name(room["name"]),
                        room["id"],
                    )
                )
            pic = live[0]["pic"] if live else ""
            ratio = live[0].get("ratio") if live else FALLBACK_RATIO
            if not pic:
                pic = FALLBACK_PIC
                ratio = FALLBACK_RATIO
            if not episodes:
                episodes = ["暂无在线主播$play@@empty"]
                vod = {
                    "vod_id": raw,
                    "vod_name": channel["name"],
                    "vod_pic": pic,
                    "vod_bg": pic,
                    "vod_background": pic,
                    "vod_banner": pic,
                    "type_name": "📺 连刷模式",
                    "vod_remarks": BRAND_NAME + " | 暂无在线主播",
                    "vod_actor": BRAND_ACTOR,
                    "vod_director": BRAND_DIRECTOR,
                    "vod_content": _brand_content(
                        [
                            "标题：" + channel["name"],
                            "分类：📺 连刷模式",
                            "片源：" + PLAY_FROM,
                            "编号：" + channel["id"],
                            "暂无在线主播",
                        ]
                    ),
                    "vod_play_from": PLAY_FROM,
                    "vod_play_url": "#".join(episodes),
                    "style": {
                        "type": "rect",
                        "ratio": ratio,
                    },
                }
                return {"list": [vod]}
            vod = {
                "vod_id": raw,
                "vod_name": channel["name"],
                "vod_pic": pic,
                "vod_bg": pic,
                "vod_background": pic,
                "vod_banner": pic,
                "type_name": "📺 连刷模式",
                "vod_remarks": BRAND_NAME + " | 共" + str(len(episodes)) + "位在线",
                "vod_actor": BRAND_ACTOR,
                "vod_director": BRAND_DIRECTOR,
                "vod_content": _brand_content(
                    [
                        "标题：" + channel["name"],
                        "分类：📺 连刷模式",
                        "片源：" + PLAY_FROM,
                        "编号：" + channel["id"],
                        "在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！",
                    ]
                ),
                "vod_play_from": PLAY_FROM,
                "vod_play_url": "#".join(episodes),
                "style": {
                    "type": "rect",
                    "ratio": ratio,
                },
            }
            return {"list": [vod]}
        room = self._room_from_token(raw)
        if not room or not room.get("id"):
            return {
                "list": [],
                "msg": "缺少直播间 ID",
            }
        sid = room["id"]
        name = room["name"]
        pic = room.get("pic") or FALLBACK_PIC
        ratio = room.get("ratio") or 1.78
        if not room.get("pic"):
            ratio = FALLBACK_RATIO
        catname = room.get("cat") or ""
        try:
            viewers = int(room.get("viewers") or 0)
        except Exception:
            viewers = 0
        episodes = [
            "720P超清正片 (推荐)$play@@%s@@720p" % sid,
            "1080P原画正片$play@@%s@@source" % sid,
        ]
        vod = {
            "vod_id": raw,
            "vod_name": name,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "type_name": catname,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": BRAND_NAME + " | 直播中",
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": _brand_content(
                [
                    "标题：" + name,
                    "分类：" + catname,
                    "片源：" + PLAY_FROM,
                    "编号：" + sid,
                    "观看人数：" + str(viewers) + "人",
                    "直播状态：正在公开直播中",
                    "如遇卡顿可在右上角切换主站节点。",
                ]
            ),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
            "style": {
                "type": "rect",
                "ratio": ratio,
            },
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as exc:
            return {
                "list": [],
                "msg": str(exc) or "详情读取失败",
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "缺少直播间 ID",
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        kw = str(key or "").strip().lower()
        if page > 1 or not kw:
            return _empty_page(page)
        found = []
        seen = set()
        for tag in SEARCH_TAGS:
            data = self._fetch_json(self._models_url(tag, 200, 0))
            for room in self._rooms(data):
                if kw in room["name"].lower() and room["id"] not in seen:
                    seen.add(room["id"])
                    found.append(self._vod_item(room, CLASS_NAME.get(tag, "")))
        found = found[:60]
        return {
            "list": found,
            "page": 1,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": len(found),
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        pid = str(id or "").strip()
        if pid == "play@@empty":
            return {
                "parse": 0,
                "msg": "暂无在线主播",
            }
        if pid.startswith("play@@"):
            parts = pid.split("@@")
            if len(parts) != 3:
                return {
                    "parse": 0,
                    "msg": "直播间 ID 无效",
                }
            sid = parts[1]
            quality = parts[2]
            if not sid.isdigit():
                return {
                    "parse": 0,
                    "msg": "直播间 ID 无效",
                }
            if quality == "720p":
                url = WORKER_URL + sid + "/720p.m3u8"
            elif quality == "source":
                url = WORKER_URL + sid + "/source.m3u8"
            else:
                return {
                    "parse": 0,
                    "msg": "直播间 ID 无效",
                }
            return {
                "parse": 0,
                "url": url,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": HOST + "/",
                    "Origin": HOST,
                },
            }
        return {
            "parse": 0,
            "msg": "直播间 ID 无效",
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {},
        ]

