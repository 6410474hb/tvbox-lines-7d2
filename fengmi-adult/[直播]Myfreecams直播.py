# Myfreecams直播 FongMi 爬虫 v1.1.1（Roman，2026-12-01）

import json
import re
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://app.myfreecams.com"
API_BASE = "https://api-edge.myfreecams.com/"
DEFAULT_UA = "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/124 Mobile Safari/537.36"
BRAND = "影视"
LINE_NAME = "正片"
PAGE_SIZE = 60
FEED_LIMIT = 3
FEED_POOL_MAX = 100
POSTER_RATIO = 1.78
TIMEOUT_MS = 8000
ROOMS_TTL_MS = 45000

CLASSES = [
    ("continuous_feed", "📺 连刷模式"),
    ("live", "在线直播"),
    ("all", "全部房间"),
]


def _svg_cover(title, sub, c1, c2):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="340" viewBox="0 0 600 340">',
        '<defs>',
        '<linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">',
        '<stop offset="0%" stop-color="' + c1 + '" />',
        '<stop offset="100%" stop-color="' + c2 + '" />',
        '</linearGradient>',
        '</defs>',
        '<rect width="100%" height="100%" fill="url(#g)" />',
        '<circle cx="300" cy="130" r="46" fill="rgba(255,255,255,0.18)" />',
        '<polygon points="288,110 322,130 288,150" fill="#ffffff" />',
        '<text x="50%" y="225" font-family="-apple-system,',
        'BlinkMacSystemFont,PingFang SC,sans-serif" font-size="28" ',
        'font-weight="bold" fill="#ffffff" text-anchor="middle">' + title + '</text>',
        '<text x="50%" y="265" font-family="-apple-system,',
        'BlinkMacSystemFont,PingFang SC,sans-serif" font-size="16" ',
        'fill="rgba(255,255,255,0.85)" text-anchor="middle">' + sub + '</text>',
        '</svg>',
    ]
    return "data:image/svg+xml;utf8," + quote("".join(parts), safe="")


FEED_CHANNELS = [
    {
        "id": "feed_hot",
        "name": "🔥 人气榜单·高热主播连刷",
        "filterType": "hot",
        "path": "/",
        "fallbackPoster": _svg_cover("人气主播连刷", "MYFREECAMS · 高热切台", "#ff0844", "#ffb199"),
    },
    {
        "id": "feed_all",
        "name": "✨ 全员在线·极速切台连刷",
        "filterType": "all",
        "path": "/models",
        "fallbackPoster": _svg_cover("全员热门连刷", "MYFREECAMS · 精彩全聚合", "#6a11cb", "#2575fc"),
    },
    {
        "id": "feed_interactive",
        "name": "💬 话题畅聊·互动房间连刷",
        "filterType": "topic",
        "path": "/topics",
        "fallbackPoster": _svg_cover("互动房间连刷", "MYFREECAMS · 在线畅聊", "#f857a6", "#ff5858"),
    },
]
FEED_BY_ID = dict((c["id"], c) for c in FEED_CHANNELS)

SERVER_NUM_RE = re.compile(r"(\d+)$")


def _sanitize_ep_name(name):
    return str(name).replace("$", "_").replace("#", "_")


def _to_page(pg):
    try:
        page = int(str(pg))
    except Exception:
        page = 1
    if page < 1:
        page = 1
    return page


def _avatar(rid):
    rid = str(rid or "")
    if not rid.isdigit():
        return ""
    return "https://img.mfcimg.com/photos2/" + rid[0:3] + "/" + rid + "/avatar.90x90.jpg"


def _cover(rid, snap, server):
    if snap:
        return snap
    m = SERVER_NUM_RE.search(str(server or ""))
    if str(rid).isdigit() and m:
        return "https://snap.mfcimg.com/snapimg/" + m.group(1) + "/853x480/mfc_a_" + str(100000000 + int(rid))
    return _avatar(rid)


def _enc_env(env):
    return json.dumps(env, ensure_ascii=False, separators=(",", ":"))


def _dec_env(raw):
    raw = str(raw or "").strip()
    if raw.startswith("{"):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            pass
    if raw:
        return {"rid": raw}
    return {}


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend:
            text = extend.strip()
            if text.startswith("http"):
                cfg = {"host": text}
            else:
                try:
                    cfg = json.loads(text)
                except Exception:
                    cfg = {}
        custom = ""
        if isinstance(cfg, dict):
            custom = str(cfg.get("host", "") or "").strip()
        if custom and custom.startswith("http"):
            self.siteUrl = custom.rstrip("/")
        return None

    def destroy(self):
        return None

    def _fetch_rooms_text(self):
        headers = {
            "User-Agent": DEFAULT_UA,
            "Accept": "application/json",
            "Referer": "https://app.myfreecams.com/",
        }
        try:
            resp = self.net.req(API_BASE + "online_models", {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception as e:
            raise ValueError(str(e) or "页面请求失败")
        if not isinstance(resp, dict):
            raise ValueError("页面请求失败")
        if resp.get("error"):
            raise ValueError(str(resp.get("error")))
        code = resp.get("code", 0)
        if not isinstance(code, int) or code < 200 or code >= 300:
            raise ValueError("HTTP " + str(code))
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not isinstance(raw, (bytes, bytearray)):
            raise ValueError("页面请求失败")
        return bytes(raw).decode("utf-8", "ignore")

    def _parse_rooms(self, text):
        try:
            obj = json.loads(text)
        except ValueError as e:
            return None, str(e) or "页面请求失败"
        rows = obj.get("result") if isinstance(obj, dict) else None
        if not isinstance(rows, list):
            return None, "页面请求失败"
        out = []
        seen = set()
        for u in rows:
            if not isinstance(u, dict):
                continue
            rid = str(u.get("user_id") or "")
            name = str(u.get("username") or rid)
            if not rid.isdigit() or not name or rid in seen:
                continue
            seen.add(rid)
            try:
                viewers = int(u.get("room_count") or 0)
            except Exception:
                viewers = 0
            out.append({
                "id": rid,
                "name": name,
                "slug": name,
                "pic": _cover(rid, u.get("snap_url") or "", u.get("server_name") or ""),
                "topic": str(u.get("topic") or ""),
                "viewers": viewers,
                "server": str(u.get("server_name") or ""),
            })
        return out, ""

    def _load_rooms(self):
        msg = "页面请求失败"
        for attempt in (1, 2):
            text = self._fetch_rooms_text()
            rooms, msg = self._parse_rooms(text)
            if rooms is not None:
                return rooms
        raise ValueError(msg)

    def _online_rooms(self):
        return self.net.cached("online_models", {
            "ttl": ROOMS_TTL_MS,
            "stale": False,
        }, self._load_rooms)

    def _feed_pool(self, ch, rooms):
        if ch["filterType"] == "hot":
            return sorted(rooms, key=lambda r: -(r["viewers"] or 0))
        if ch["filterType"] == "topic":
            pool = [r for r in rooms if (r["topic"] or "").strip()]
            if len(pool) < 20:
                pool = rooms
            return pool
        return rooms

    def _room_card(self, r):
        topic = r["topic"] or ""
        if topic:
            remark = (topic + " · " + str(r["viewers"]) + "人") if r["viewers"] else topic
        else:
            remark = "在线直播"
        return {
            "vod_id": r["id"],
            "vod_name": r["name"],
            "vod_pic": r["pic"],
            "vod_remarks": BRAND + " | " + remark[0:80],
            "style": {
                "type": "rect",
                "ratio": POSTER_RATIO,
            },
        }

    def _feed_card(self, ch, rooms):
        pool = self._feed_pool(ch, rooms)
        poster = pool[0]["pic"] if pool else ch["fallbackPoster"]
        return {
            "vod_id": ch["id"],
            "vod_name": ch["name"],
            "vod_pic": poster,
            "vod_remarks": BRAND + " | 自动切台",
            "style": {
                "type": "rect",
                "ratio": POSTER_RATIO,
            },
        }

    def _summary(self, body):
        lines = [
            "影视交流群: @channel",
            "当前主站: " + self.siteUrl,
            "━" * 28,
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _page_form(self, page, cards, page_size):
        n = len(cards)
        if n == 0:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": page_size,
                "total": 0,
            }
        if n >= page_size:
            pagecount = page + 1
        else:
            pagecount = page
        total = (page - 1) * page_size + n
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": page_size,
            "total": total,
        }

    def homeContent(self, filter):
        classes = []
        for cid, name in CLASSES:
            classes.append({
                "type_id": cid,
                "type_name": name,
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        try:
            rooms = self._online_rooms()
        except ValueError:
            return {
                "list": [],
            }
        return {
            "list": [self._room_card(r) for r in rooms[0:PAGE_SIZE]],
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = _to_page(pg)
        cid = str(tid or "continuous_feed")
        if cid == "continuous_feed":
            if page > 1:
                return self._page_form(page, [], FEED_LIMIT)
            try:
                rooms = self._online_rooms()
            except ValueError:
                return self._page_form(page, [], FEED_LIMIT)
            cards = [self._feed_card(ch, rooms) for ch in FEED_CHANNELS]
            return self._page_form(page, cards, FEED_LIMIT)
        try:
            rooms = self._online_rooms()
        except ValueError:
            return self._page_form(page, [], PAGE_SIZE)
        start = (page - 1) * PAGE_SIZE
        cards = [self._room_card(r) for r in rooms[start:start + PAGE_SIZE]]
        return self._page_form(page, cards, PAGE_SIZE)

    def searchContent(self, key, quick, pg="1"):
        page = _to_page(pg)
        kw = str(key or "").strip().lower()
        if not kw:
            return self._page_form(page, [], PAGE_SIZE)
        try:
            rooms = self._online_rooms()
        except ValueError:
            return self._page_form(page, [], PAGE_SIZE)
        matched = [r for r in rooms if kw in (r["name"] + " " + r["topic"]).lower()]
        start = (page - 1) * PAGE_SIZE
        cards = [self._room_card(r) for r in matched[start:start + PAGE_SIZE]]
        return self._page_form(page, cards, PAGE_SIZE)

    def _detail_feed(self, raw, key):
        ch = FEED_BY_ID[key]
        rooms = self._online_rooms()
        pool = self._feed_pool(ch, rooms)
        eps = []
        for i, r in enumerate(pool[0:FEED_POOL_MAX]):
            title = str(i + 1) + ". " + r["name"]
            if r["viewers"]:
                title += " (" + str(r["viewers"]) + "人)"
            eps.append({
                "name": _sanitize_ep_name(title),
                "value": _enc_env({
                    "rid": r["id"],
                    "slug": r["slug"],
                    "server": r["server"],
                }),
                "still": r["pic"],
            })
        if not eps:
            eps.append({
                "name": "暂无在线主播",
                "value": _enc_env({
                    "rid": "",
                }),
                "still": "",
            })
        poster = eps[0]["still"] or ch["fallbackPoster"]
        tip = "【连刷功能提示】在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！"
        vod = {
            "vod_id": raw,
            "vod_name": ch["name"],
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_content": self._summary(tip),
            "vod_class": "📺 连刷直通车,专属,MyFreeCams热门",
            "vod_actor": "",
            "vod_director": "",
            "vod_remarks": BRAND + " | 共" + str(len(eps)) + "位在线",
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(ep["name"] + "$" + ep["value"] for ep in eps),
        }
        return vod

    def _detail_room(self, raw, rid):
        rooms = self._online_rooms()
        info = None
        for r in rooms:
            if r["id"] == rid:
                info = r
                break
        actor = info["name"] if info is not None else ""
        if info is None:
            info = {
                "id": rid,
                "name": rid,
                "slug": rid,
                "pic": _avatar(rid),
                "topic": "",
                "viewers": 0,
                "server": "",
            }
        body = "\n".join([
            "主播名: " + info["name"],
            "房间ID: " + rid,
            "房间话题: " + (info["topic"] or "在线直播中"),
            "在线观众: " + ((str(info["viewers"]) + " 人") if info["viewers"] else "多人群聊中"),
        ])
        ep_value = _enc_env({
            "rid": rid,
            "slug": info["slug"],
            "server": info["server"],
        })
        ep_name = _sanitize_ep_name(info["name"])
        vod = {
            "vod_id": raw,
            "vod_name": info["name"],
            "vod_pic": info["pic"],
            "vod_bg": info["pic"],
            "vod_background": info["pic"],
            "vod_banner": info["pic"],
            "vod_content": self._summary(body),
            "vod_class": "MyFreeCams,在线直播,真人互动",
            "vod_actor": actor,
            "vod_director": "",
            "vod_remarks": BRAND + " | 直播中",
            "vod_play_from": LINE_NAME,
            "vod_play_url": ep_name + "$" + ep_value,
        }
        return vod

    def _detail(self, raw):
        raw = str(raw)
        key = raw.strip()
        if not key:
            raise ValueError("未找到该房间")
        if key in FEED_BY_ID:
            return self._detail_feed(raw, key)
        if key.startswith("feed_"):
            raise ValueError("未找到该频道")
        if not key.isdigit():
            raise ValueError("未找到该房间")
        return self._detail_room(raw, key)

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        if isinstance(ids, (list, tuple)):
            id_list = list(ids)
        else:
            id_list = [ids]
        vods = []
        for video_id in id_list:
            try:
                vods.append(self._detail(video_id))
            except ValueError as e:
                msg = str(e) or "页面请求失败"
                return {
                    "list": [],
                    "msg": msg,
                }
        return {
            "list": vods,
        }

    def _play_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        path = str(url or "").split("?")[0].split("#")[0].lower()
        known_suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".ts",
            ".mkv",
            ".webm",
            ".mov",
        )
        if not path.endswith(known_suffixes):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        env = _dec_env(id)
        rid = str(env.get("rid") or "")
        slug = str(env.get("slug") or rid)
        server = str(env.get("server") or "")
        try:
            rooms = self._online_rooms()
        except ValueError as e:
            return {
                "parse": 0,
                "msg": str(e) or "页面请求失败",
            }
        for r in rooms:
            if r["id"] == rid:
                slug = r["slug"]
                server = r["server"]
                break
        m = SERVER_NUM_RE.search(server or "")
        if m and rid.isdigit():
            stream = "mfc_a_" + str(100000000 + int(rid))
            url = ("https://edgevideo.myfreecams.com/llhls/NxServer/" + m.group(1)
                   + "/ngrp:" + stream + ".f4v_cmaf/playlist_sfm4s.m3u8")
            headers = {
                "User-Agent": DEFAULT_UA,
                "Referer": "https://m.myfreecams.com/" + quote(slug, safe=""),
            }
            return self._play_result(url, headers)
        return {
            "parse": 0,
            "msg": "主播已下线或分配服务器未就绪",
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

