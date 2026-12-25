# 韩国Pandalive直播 FongMi 爬虫 v1.1.1（Roman，2026-12-01）

import json
import re
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://5721004.xyz"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
BRAND = "影视"
LINE_NAME = "正片"
TIMEOUT_MS = 8000
PAGE_SIZE = 30
SEARCH_LIMIT = 50
FEED_LIMIT = 3
FEED_POOL_MAX = 100
LIST_TTL_MS = 120000
THUMB_RATIO = 1.78
UPLOAD_RATIO = 1.0
SVG_RATIO = 1.76

PLAY_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://www.pandalive.co.kr/",
    "Origin": "https://www.pandalive.co.kr",
}
ROOM_GENRES = "PandaLive,韩国女主播,高清秒播"
FEED_GENRES = "📺 连刷直通车,专属,韩国直播"
OFFLINE_MSG = "直播信号已离线或房间不存在"
STREAM_DEAD_MSG = "直播流已失效或主播已下播"
FETCH_FAIL_MSG = "页面请求失败"

CLASSES = [
    {
        "type_id": "continuous_feed",
        "type_name": "📺 连刷模式",
    },
    {
        "type_id": "pandalive",
        "type_name": "🐼 PandaTV",
    },
]

FILTERS = {
    "pandalive": [
        {
            "key": "type",
            "name": "類型",
            "init": "all",
            "value": [
                {
                    "n": "全部",
                    "v": "all",
                },
                {
                    "n": "19+",
                    "v": "adult",
                },
                {
                    "n": "🔐 密碼房",
                    "v": "pw",
                },
                {
                    "n": "💎 粉絲房",
                    "v": "fan",
                },
                {
                    "n": "📼 錄播",
                    "v": "recorded",
                },
            ],
        },
        {
            "key": "sort",
            "name": "排序",
            "init": "default",
            "value": [
                {
                    "n": "觀眾量 ↓",
                    "v": "user-desc",
                },
                {
                    "n": "實時熱度 ↓",
                    "v": "totalScoreCnt-desc",
                },
                {
                    "n": "關注量 ↓",
                    "v": "bookmarkCnt-desc",
                },
                {
                    "n": "默認排序",
                    "v": "default",
                },
            ],
        },
    ],
}

FEED_CHANNELS = [
    {
        "id": "feed_hot",
        "name": "🔥 人气榜单·高热主播连刷",
        "filterType": "hot",
        "svg": (
            "人气主播连刷",
            "PandaLive · 观众热度切台",
            "#ff0844",
            "#ffb199",
        ),
    },
    {
        "id": "feed_adult",
        "name": "限制专属·19+专区连刷",
        "filterType": "adult",
        "svg": (
            "19+激情连刷",
            "PandaLive · 专属限制级切台",
            "#f107a3",
            "#7b2ff7",
        ),
    },
    {
        "id": "feed_all",
        "name": "✨ 全员在线·极速切台连刷",
        "filterType": "all",
        "svg": (
            "全员热门连刷",
            "PandaLive · 精彩全聚合",
            "#6a11cb",
            "#2575fc",
        ),
    },
]
FEED_BY_ID = dict((c["id"], c) for c in FEED_CHANNELS)


def _svg_cover(title, sub, c1, c2):
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="340" viewBox="0 0 600 340">',
        "<defs>",
        '<linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">',
        '<stop offset="0%" stop-color="' + c1 + '" />',
        '<stop offset="100%" stop-color="' + c2 + '" />',
        "</linearGradient>",
        "</defs>",
        '<rect width="100%" height="100%" fill="url(#g)" />',
        '<circle cx="300" cy="130" r="46" fill="rgba(255,255,255,0.18)" />',
        '<polygon points="288,110 322,130 288,150" fill="#ffffff" />',
        '<text x="50%" y="225" font-family="-apple-system,BlinkMacSystemFont,PingFang SC,sans-serif"',
        ' font-size="28" font-weight="bold" fill="#ffffff" text-anchor="middle">' + title + "</text>",
        '<text x="50%" y="265" font-family="-apple-system,BlinkMacSystemFont,PingFang SC,sans-serif"',
        ' font-size="16" fill="rgba(255,255,255,0.85)" text-anchor="middle">' + sub + "</text>",
        "</svg>",
    ]
    return "data:image/svg+xml;utf8," + quote("".join(parts), safe="-_.!~*'()")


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


def _poster_ratio(poster):
    text = str(poster or "")
    if "/thumbnails/" in text:
        return THUMB_RATIO
    if "/upload/noimg/" in text:
        return THUMB_RATIO
    if "/upload/user/" in text:
        return UPLOAD_RATIO
    return None


def _to_int(value):
    try:
        return int(value or 0)
    except Exception:
        return 0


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
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    cfg = parsed
            elif text.startswith("http"):
                cfg = {
                    "host": text,
                }
        host = ""
        if isinstance(cfg, dict):
            host = str(cfg.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def destroy(self):
        return None

    def _fetch_text(self, url):
        headers = {
            "User-Agent": UA,
            "Referer": self.siteUrl + "/",
        }
        try:
            resp = self.net.req(url, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception as e:
            raise ValueError(str(e) or FETCH_FAIL_MSG)
        if not isinstance(resp, dict):
            raise ValueError(FETCH_FAIL_MSG)
        if resp.get("error"):
            raise ValueError(str(resp.get("error")))
        code = resp.get("code", 0)
        if not isinstance(code, int) or code < 200 or code >= 300:
            raise ValueError("HTTP " + str(code))
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            return raw
        if isinstance(raw, (bytes, bytearray)):
            return bytes(raw).decode("utf-8", "ignore")
        raise ValueError(FETCH_FAIL_MSG)

    def _parse_m3u(self, text):
        meta = {}
        lines = str(text or "").split("\n")
        for i, line in enumerate(lines):
            if line.startswith("#EXTINF") and i + 1 < len(lines):
                parts = line.split(",")
                if len(parts) >= 2:
                    uid = parts[1].strip()
                    nick_meta = ",".join(parts[2:]).strip() if len(parts) > 2 else ""
                    tags = re.findall(r"\[([^\]]+)\]", nick_meta)
                    nick = re.sub(r"\[[^\]]*\]", "", nick_meta).strip() or uid
                    meta[uid] = {
                        "url": lines[i + 1].strip(),
                        "tags": tags,
                        "nick": nick,
                        "isRecorded": "录" in tags,
                        "isFan": "粉" in tags,
                    }
        return meta

    def _parse_json_list(self, text):
        try:
            obj = json.loads(text or "")
        except Exception:
            return None
        if isinstance(obj, dict) and isinstance(obj.get("list"), list):
            return obj["list"]
        return None

    def _merge(self, meta, raw):
        by_uid = {}
        for it in raw:
            if isinstance(it, dict):
                by_uid[str(it.get("userId"))] = it
        out = []
        for uid, mm in meta.items():
            m = by_uid.get(uid)
            if not m:
                continue
            nick = m.get("userNick") or mm["nick"] or uid
            tags = list(mm["tags"])
            if m.get("isAdult"):
                tags.append("19+")
            status = BRAND + " | 👤 " + str(m.get("user") or 0)
            if tags:
                status += " " + " ".join("[" + t + "]" for t in tags)
            out.append({
                "id": "live_" + uid,
                "uid": uid,
                "nick": nick,
                "title": "📺 " + nick,
                "poster": m.get("thumbUrl") or "",
                "status": status,
                "summary": m.get("title") or (nick + " 的直播"),
                "isAdult": bool(m.get("isAdult")),
                "isPw": bool(m.get("isPw")),
                "type": m.get("type") or "",
                "isRecorded": mm["isRecorded"],
                "isFan": mm["isFan"],
                "userCount": _to_int(m.get("user")),
                "score": _to_int(m.get("totalScoreCnt")),
                "bookmark": _to_int(m.get("bookmarkCnt")),
                "streamUrl": mm["url"],
            })
        return out

    def _load_list_fresh(self):
        for attempt in (1, 2):
            m3u_text = self._fetch_text(self.siteUrl + "/player/list.m3u")
            json_text = self._fetch_text(self.siteUrl + "/player/list.json")
            meta = self._parse_m3u(m3u_text)
            raw = self._parse_json_list(json_text)
            if meta or raw is not None:
                return self._merge(meta, raw or [])
        raise ValueError(FETCH_FAIL_MSG)

    def _load_list(self):
        return self.net.cached("pandalive_list", {
            "ttl": LIST_TTL_MS,
            "stale": False,
        }, self._load_list_fresh)

    def _summary(self, body):
        lines = [
            "影视交流群: @channel",
            "当前主站: " + self.siteUrl,
            "━" * 28,
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _card(self, v):
        card = {
            "vod_id": v["id"],
            "vod_name": v["title"],
            "vod_pic": v["poster"],
            "vod_remarks": v["status"],
        }
        ratio = _poster_ratio(v["poster"])
        if ratio is not None:
            card["style"] = {
                "type": "rect",
                "ratio": ratio,
            }
        return card

    def _feed_pool(self, ch, lst):
        if ch["filterType"] == "hot":
            return sorted(lst, key=lambda v: -v["userCount"])
        if ch["filterType"] == "adult":
            return [v for v in lst if v["isAdult"]]
        return list(lst)

    def _feed_cards(self):
        try:
            lst = self._load_list()
        except ValueError:
            lst = []
        cards = []
        for ch in FEED_CHANNELS:
            pool = self._feed_pool(ch, lst)
            top = pool[0] if pool else (lst[0] if lst else None)
            poster = (top["poster"] if top else "") or _svg_cover(*ch["svg"])
            card = {
                "vod_id": ch["id"],
                "vod_name": ch["name"],
                "vod_pic": poster,
                "vod_remarks": BRAND + " | 自动切台",
            }
            ratio = _poster_ratio(poster)
            if ratio is None and poster.startswith("data:image/svg+xml"):
                ratio = SVG_RATIO
            if ratio is not None:
                card["style"] = {
                    "type": "rect",
                    "ratio": ratio,
                }
            cards.append(card)
        return cards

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
        for c in CLASSES:
            classes.append({
                "type_id": c["type_id"],
                "type_name": c["type_name"],
            })
        result = {
            "class": classes,
        }
        if filter:
            result["filters"] = FILTERS
        return result

    def homeVideoContent(self):
        return {
            "list": self._feed_cards(),
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = _to_page(pg)
        cid = str(tid or "")
        if cid == "continuous_feed":
            if page > 1:
                return self._page_form(page, [], FEED_LIMIT)
            cards = self._feed_cards()
            return self._page_form(page, cards, FEED_LIMIT)
        if cid != "pandalive":
            return self._page_form(page, [], PAGE_SIZE)
        try:
            lst = list(self._load_list())
        except ValueError:
            lst = []
        ext = extend if isinstance(extend, dict) else {}
        ft = str(ext.get("type") or "all")
        if ft == "adult":
            lst = [v for v in lst if v["isAdult"]]
        elif ft == "pw":
            lst = [v for v in lst if v["isPw"]]
        elif ft == "fan":
            lst = [v for v in lst if v["type"] == "fan" or v["isFan"]]
        elif ft == "recorded":
            lst = [v for v in lst if v["isRecorded"]]
        st = str(ext.get("sort") or "default")
        if st == "user-desc":
            lst.sort(key=lambda v: -v["userCount"])
        elif st == "totalScoreCnt-desc":
            lst.sort(key=lambda v: -v["score"])
        elif st == "bookmarkCnt-desc":
            lst.sort(key=lambda v: -v["bookmark"])
        start = (page - 1) * PAGE_SIZE
        cards = [self._card(v) for v in lst[start:start + PAGE_SIZE]]
        return self._page_form(page, cards, PAGE_SIZE)

    def searchContent(self, key, quick, pg="1"):
        page = _to_page(pg)
        kw = str(key or "").strip().lower()
        if not kw:
            return self._page_form(page, [], SEARCH_LIMIT)
        try:
            lst = self._load_list()
        except ValueError:
            lst = []
        matched = [v for v in lst
                   if kw in v["title"].lower() or kw in v["uid"].lower()]
        start = (page - 1) * SEARCH_LIMIT
        cards = [self._card(v) for v in matched[start:start + SEARCH_LIMIT]]
        return self._page_form(page, cards, SEARCH_LIMIT)

    def _envelope(self, v):
        env = {
            "playUrl": v["streamUrl"],
            "vid": v["id"],
            "uid": v["uid"],
        }
        return json.dumps(env, ensure_ascii=False)

    def _detail_feed(self, raw, ch):
        lst = self._load_list()
        pool = self._feed_pool(ch, lst)
        if ch["filterType"] == "adult" and not pool:
            pool = list(lst)
        eps = []
        seen = set()
        for v in pool[:FEED_POOL_MAX]:
            if not v["streamUrl"] or v["streamUrl"] in seen:
                continue
            seen.add(v["streamUrl"])
            name = str(len(eps) + 1) + ". " + (v["nick"] or re.sub(r"^📺\s*", "", v["title"]))
            eps.append({
                "name": _sanitize_ep_name(name),
                "value": self._envelope(v),
                "still": v["poster"],
            })
        if not eps:
            eps.append({
                "name": "暂无在线房间",
                "value": json.dumps({
                    "playUrl": "",
                    "vid": "",
                }, ensure_ascii=False),
                "still": "",
            })
        count = len(eps)
        body = "【连刷功能提示】在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！"
        poster = eps[0]["still"] or _svg_cover(*ch["svg"])
        vod = {
            "vod_id": raw,
            "vod_name": ch["name"],
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_content": self._summary(body),
            "vod_remarks": BRAND + " | 共" + str(count) + "位在线",
            "vod_actor": "",
            "vod_director": "",
            "vod_class": FEED_GENRES,
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(e["name"] + "$" + e["value"] for e in eps),
        }
        return vod

    def _detail_room(self, raw, key):
        lst = self._load_list()
        idx = -1
        for i, x in enumerate(lst):
            if x["id"] == key:
                idx = i
                break
        if idx < 0 or not lst[idx]["streamUrl"]:
            raise ValueError(OFFLINE_MSG)
        v = lst[idx]
        eps = []
        for x in lst[idx:]:
            if not x["streamUrl"]:
                continue
            eps.append({
                "name": _sanitize_ep_name(x["title"]),
                "value": self._envelope(x),
            })
        body = ("主播名: " + v["title"] + "\n房间ID: " + v["uid"] +
                "\n房间简介: " + (v["summary"] or "无特别说明") +
                "\n如遇卡顿可在右上角切换主站节点。")
        vod = {
            "vod_id": raw,
            "vod_name": v["title"],
            "vod_pic": v["poster"],
            "vod_bg": v["poster"],
            "vod_background": v["poster"],
            "vod_banner": v["poster"],
            "vod_content": self._summary(body),
            "vod_remarks": v["status"],
            "vod_actor": v["nick"],
            "vod_director": "",
            "vod_class": ROOM_GENRES,
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(e["name"] + "$" + e["value"] for e in eps),
        }
        return vod

    def _detail(self, raw):
        raw = str(raw)
        key = raw.strip()
        if key in FEED_BY_ID:
            return self._detail_feed(raw, FEED_BY_ID[key])
        if key.startswith("feed_"):
            raise ValueError(OFFLINE_MSG)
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
                msg = str(e) or FETCH_FAIL_MSG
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
            ".mpd",
        )
        if not path.endswith(known_suffixes):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        env = {}
        if raw.startswith("{"):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    env = parsed
            except Exception:
                env = {}
        play_url = str(env.get("playUrl") or "")
        if not play_url:
            vid = str(env.get("vid") or raw)
            try:
                lst = self._load_list()
            except ValueError:
                lst = []
            for x in lst:
                if x["id"] == vid and x["streamUrl"]:
                    play_url = x["streamUrl"]
                    break
        if not play_url:
            return {
                "parse": 0,
                "msg": STREAM_DEAD_MSG,
            }
        return self._play_result(play_url, dict(PLAY_HEADERS))

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

