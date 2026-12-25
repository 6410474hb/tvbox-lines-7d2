# Chaturbate直播 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import gzip
import json
import re
import zlib
from urllib.parse import quote, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE_NAME = "Chaturbate直播"
BRAND_NAME = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"
DEFAULT_HOST = "https://chaturbate.com"
UA = "Mozilla/5.0 (Linux; Android 10) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"
TIMEOUT_MS = 8000
PAGE_SIZE = 90
PIC_RATIO = 1.33
THUMB_BASE = "https://thumb.live.mmcdn.com/ri/"
PLACEHOLDER_PIC = "https://dummyimage.com/600x340/111111/ffffff.png&text=CHATURBATE"
ROOM_GENRES = [
    "Chaturbate直播",
    "欧美直播",
    "在线互动",
]
VIDEO_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".avi",
    ".ts",
    ".mpd",
)

CLASSES = [
    (
        "continuous_feed",
        "📺 连刷模式",
    ),
    (
        "female-cams",
        "女性",
    ),
    (
        "couple-cams",
        "情侣",
    ),
    (
        "male-cams",
        "男性",
    ),
    (
        "trans-cams",
        "变性",
    ),
    (
        "new-cams",
        "新人",
    ),
    (
        "gaming-cams",
        "游戏",
    ),
    (
        "mature-cams",
        "熟女",
    ),
    (
        "north-american-cams",
        "北美",
    ),
    (
        "south-american-cams",
        "南美",
    ),
    (
        "asian-cams",
        "亚洲",
    ),
    (
        "euro-russian-cams",
        "欧洲/俄罗斯",
    ),
    (
        "other-region-cams",
        "其他地区",
    ),
]

CAT_PARAMS = {
    "female-cams": "&genders=f",
    "male-cams": "&genders=m",
    "couple-cams": "&genders=c",
    "trans-cams": "&genders=t",
    "new-cams": "&new_cams=true",
    "gaming-cams": "&gaming=true",
    "mature-cams": "&from_age=50&to_age=100",
    "north-american-cams": "&regions=NA",
    "south-american-cams": "&regions=SA",
    "asian-cams": "&regions=AS",
    "euro-russian-cams": "&regions=ER",
    "other-region-cams": "&regions=O",
}

FEED_CHANNELS = [
    {
        "id": "feed_female",
        "name": "🔥 热门精选·女主播连刷",
        "extra": "&genders=f",
        "path": "/female-cams/",
        "svg_title": "热门女主播连刷",
        "svg_sub": "CHATURBATE · 极速换台",
        "c1": "#ff0844",
        "c2": "#ffb199",
    },
    {
        "id": "feed_all",
        "name": "✨ 全员在线·极速切台连刷",
        "extra": "",
        "path": "/",
        "svg_title": "全员热门连刷",
        "svg_sub": "CHATURBATE · 精彩全聚合",
        "c1": "#6a11cb",
        "c2": "#2575fc",
    },
    {
        "id": "feed_couple",
        "name": "👩❤👨 激情互动·情侣连刷",
        "extra": "&genders=c",
        "path": "/couple-cams/",
        "svg_title": "情侣双人连刷",
        "svg_sub": "CHATURBATE · 真实激情互动",
        "c1": "#fa709a",
        "c2": "#fee140",
    },
    {
        "id": "feed_asian",
        "name": "🌸 东方佳丽·亚洲专区连刷",
        "extra": "&regions=AS",
        "path": "/asian-cams/",
        "svg_title": "亚洲专区连刷",
        "svg_sub": "CHATURBATE · 东方佳丽精选",
        "c1": "#f857a6",
        "c2": "#ff5858",
    },
    {
        "id": "feed_trans",
        "name": "🌈 特色风情·变性连刷",
        "extra": "&genders=t",
        "path": "/trans-cams/",
        "svg_title": "变性特色连刷",
        "svg_sub": "CHATURBATE · 异域风情精选",
        "c1": "#654ea3",
        "c2": "#eaafc8",
    },
    {
        "id": "feed_male",
        "name": "🕺 活力型男·男主播连刷",
        "extra": "&genders=m",
        "path": "/male-cams/",
        "svg_title": "男主播精选连刷",
        "svg_sub": "CHATURBATE · 阳光型男推荐",
        "c1": "#13547a",
        "c2": "#80d0c7",
    },
]

OG_TITLE_RE = re.compile(r'<meta[^>]+property="og:title"[^>]+content="([^"]+)"', re.I)
OG_IMAGE_RE = re.compile(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', re.I)
DESC_RE = re.compile(r'<meta[^>]+name="description"[^>]+content="([^"]*)"', re.I)
PIC_SEG_RE = re.compile(r"/(?:riw|r|thumb)/")
HLS_SOURCE_RE = re.compile(r'hls_source\\u0022:\s*\\u0022(.*?)\\u0022', re.S)
QUOTED_M3U8_RE = re.compile(r'"(https?://[^"]+\.m3u8[^"]*)"')
NUM_ENTITY_RE = re.compile(r"&#(\d+);")


def make_cover(title, sub, c1, c2):
    return PLACEHOLDER_PIC


def unescape_html(s):
    t = str(s or "")
    t = t.replace("&amp;", "&")
    t = t.replace("&lt;", "<")
    t = t.replace("&gt;", ">")
    t = t.replace("&quot;", '"')
    t = re.sub(r"&#0?39;", "'", t)
    t = t.replace("&nbsp;", " ")
    t = NUM_ENTITY_RE.sub(lambda m: chr(int(m.group(1))), t)
    return t


def strip_tags(s):
    return re.sub(r"<[^>]+>", "", str(s or ""))


def clean_text(s):
    t = unescape_html(strip_tags(str(s or "")))
    t = re.sub(r"[\r\n\t]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def sanitize_ep_name(name):
    t = str(name or "").replace("$", "_").replace("#", "_")
    return re.sub(r"\s+", " ", t).strip()


def format_remarks(meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (BRAND_NAME, clean_meta)
    return BRAND_NAME


class _NotFound(Exception):
    pass


class _AgeGate(Exception):
    pass


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self._feed_covers = {}

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self._feed_covers = {}
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "").strip()
        elif extend:
            text = str(extend).strip()
            if text.startswith("{"):
                try:
                    obj = json.loads(text)
                    if isinstance(obj, dict):
                        custom = str(obj.get("host") or "").strip()
                except Exception:
                    custom = ""
            else:
                custom = text
        if custom.startswith("http"):
            self.host = custom.rstrip("/")
        return None

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def _headers(self, json_accept=False, referer=None):
        return {
            "User-Agent": UA,
            "Referer": referer if referer else (self.host + "/"),
            "Accept": "application/json, text/plain, */*" if json_accept else "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _fetch(self, target, headers):
        if target.startswith("//"):
            target = "https:" + target
        elif target.startswith("/"):
            target = self.host + target
        last_err = ""
        for attempt in range(2):
            try:
                response = self.net.req(
                    target,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
                )
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err,
                }
            if response.get("error"):
                last_err = str(response.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err,
                }
            code = response.get("code", 0)
            if code in (451, 429) and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            raw = response.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = response.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
                if not enc:
                    enc = headers_out.get("content-encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        pass
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {
                "code": code,
                "text": text,
                "err": "",
            }
        return {
            "code": -1,
            "text": "",
            "err": last_err,
        }

    def _fetch_json(self, path):
        headers = self._headers(json_accept=True)
        headers["X-Requested-With"] = "XMLHttpRequest"
        res = self._fetch(self.host + path, headers)
        if res.get("err"):
            raise RuntimeError("请求失败：" + str(res.get("err")))
        code = res.get("code", 0)
        if code == 404:
            raise _NotFound("未找到该直播间")
        if code == 403 and "age-gate-required" in (res.get("text") or ""):
            raise _AgeGate("站方要求年龄验证，当前网络无法获取播放地址")
        if code < 200 or code >= 300:
            raise RuntimeError("请求失败：HTTP %s" % code)
        try:
            data = json.loads(res.get("text") or "")
        except Exception:
            raise RuntimeError("接口返回异常")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回异常")
        return data

    def _fetch_text(self, path):
        res = self._fetch(path, self._headers())
        if res.get("err"):
            raise RuntimeError("请求失败：" + str(res.get("err")))
        code = res.get("code", 0)
        if code == 404:
            raise _NotFound("未找到该直播间")
        if code < 200 or code >= 300:
            raise RuntimeError("请求失败：HTTP %s" % code)
        return res.get("text") or ""

    def _room_list_path(self, limit, offset, extra):
        return (
            "/api/ts/roomlist/room-list/?limit="
            + str(limit)
            + "&offset="
            + str(offset)
            + "&require_fingerprint=false"
            + (extra or "")
        )

    def _rooms(self, limit, offset, extra):
        data = self._fetch_json(self._room_list_path(limit, offset, extra))
        rooms = data.get("rooms")
        if not isinstance(rooms, list):
            raise RuntimeError("接口返回异常")
        total = data.get("total_count")
        if not isinstance(total, int):
            total = None
        return rooms, total

    def _rooms_batch(self, specs):
        headers = self._headers(json_accept=True)
        headers["X-Requested-With"] = "XMLHttpRequest"
        batch_requests = []
        for limit, offset, extra in specs:
            batch_requests.append(
                {
                    "url": self.host + self._room_list_path(limit, offset, extra),
                    "options": {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
                }
            )
        try:
            responses = self.net.batch(batch_requests, 4)
        except Exception:
            results = []
            for limit, offset, extra in specs:
                try:
                    results.append(self._rooms(limit, offset, extra))
                except Exception as e:
                    results.append(e)
            return results
        results = []
        for response in responses:
            if not isinstance(response, dict):
                results.append(RuntimeError("请求失败：net.batch 回传格式异常"))
                continue
            if response.get("error"):
                results.append(RuntimeError("请求失败：" + str(response.get("error"))))
                continue
            code = response.get("code", 0)
            raw = response.get("content", b"")
            if isinstance(raw, str):
                text = raw
            else:
                headers_out = response.get("headers") or {}
                enc = ""
                if isinstance(headers_out, dict):
                    enc = headers_out.get("Content-Encoding", "") or ""
                    if not enc:
                        enc = headers_out.get("content-encoding", "") or ""
                    if isinstance(enc, list):
                        enc = enc[0] if enc else ""
                if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                elif enc == "deflate":
                    try:
                        raw = zlib.decompress(raw)
                    except Exception:
                        try:
                            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                        except Exception:
                            pass
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
            if code == 404:
                results.append(_NotFound("未找到该直播间"))
                continue
            if code == 403 and "age-gate-required" in text:
                results.append(_AgeGate("站方要求年龄验证，当前网络无法获取播放地址"))
                continue
            if code < 200 or code >= 300:
                results.append(RuntimeError("请求失败：HTTP %s" % code))
                continue
            try:
                data = json.loads(text or "")
            except Exception:
                results.append(RuntimeError("接口返回异常"))
                continue
            if not isinstance(data, dict) or not isinstance(data.get("rooms"), list):
                results.append(RuntimeError("接口返回异常"))
                continue
            total = data.get("total_count")
            if not isinstance(total, int):
                total = None
            results.append((data["rooms"], total))
        return results

    def _room_card(self, room):
        if not isinstance(room, dict):
            return None
        name = str(room.get("username") or "")
        if not name:
            return None
        num = room.get("num_users")
        if num is not None:
            num_text = "%s 人在看" % num
        else:
            num_text = "正在直播"
        return {
            "vod_id": name,
            "vod_name": name,
            "vod_pic": THUMB_BASE + name + ".jpg",
            "vod_remarks": format_remarks(num_text),
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO,
            },
        }

    def _rooms_to_cards(self, rooms):
        cards = []
        seen = set()
        for room in rooms or []:
            card = self._room_card(room)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen.add(card["vod_id"])
            cards.append(card)
        return cards

    def _empty_page(self, page, msg=""):
        result = {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": 0,
        }
        if msg:
            result["msg"] = msg
        return result

    def _page_form(self, items, page, total=None):
        if not items:
            return self._empty_page(page)
        if isinstance(total, int) and total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < page:
                pagecount = page
            return {
                "list": items,
                "page": page,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": total,
            }
        if len(items) >= PAGE_SIZE:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def homeContent(self, filter):
        classes = [
            {
                "type_id": cid,
                "type_name": cname,
            }
            for cid, cname in CLASSES
        ]
        return {"class": classes}

    def homeVideoContent(self):
        try:
            rooms, _total = self._rooms(20, 0, "&genders=f")
        except (RuntimeError, _NotFound, _AgeGate) as e:
            return {
                "list": [],
                "msg": str(e),
            }
        return {"list": self._rooms_to_cards(rooms)}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        tid = str(tid or "continuous_feed")
        if tid == "continuous_feed":
            if page > 1:
                return self._empty_page(page)
            return self._page_form(self._feed_cards(), page)
        offset = (page - 1) * PAGE_SIZE
        try:
            rooms, total = self._rooms(PAGE_SIZE, offset, CAT_PARAMS.get(tid, ""))
        except (RuntimeError, _NotFound, _AgeGate) as e:
            return self._empty_page(page, str(e))
        return self._page_form(self._rooms_to_cards(rooms), page, total)

    def _feed_cards(self):
        missing = []
        for ch in FEED_CHANNELS:
            if not self._feed_covers.get(ch["id"]):
                missing.append(ch)
        if missing:
            results = self._rooms_batch([(1, 0, ch["extra"]) for ch in missing])
            for ch, result in zip(missing, results):
                if isinstance(result, Exception):
                    continue
                rooms, _total = result
                if rooms and isinstance(rooms[0], dict) and rooms[0].get("username"):
                    self._feed_covers[ch["id"]] = THUMB_BASE + str(rooms[0].get("username")) + ".jpg"
        cards = []
        for ch in FEED_CHANNELS:
            cover = self._feed_covers.get(ch["id"]) or ""
            cards.append(
                {
                    "vod_id": ch["id"],
                    "vod_name": ch["name"],
                    "vod_pic": cover or make_cover(ch["svg_title"], ch["svg_sub"], ch["c1"], ch["c2"]),
                    "vod_remarks": format_remarks("自动切台"),
                    "style": {
                        "type": "rect",
                        "ratio": PIC_RATIO,
                    },
                }
            )
        return cards

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip().lower()
        if not keyword or page > 1:
            return self._empty_page(page)
        found = []
        offset = 0
        try:
            while offset < 270 and len(found) < 90:
                rooms, _total = self._rooms(PAGE_SIZE, offset, "")
                if not rooms:
                    break
                for room in rooms:
                    if not isinstance(room, dict):
                        continue
                    subj = room.get("subject") or room.get("room_subject") or ""
                    tags = room.get("tags")
                    tag_text = " ".join([str(t) for t in tags]) if isinstance(tags, list) else ""
                    hay = (str(room.get("username") or "") + " " + str(subj) + " " + tag_text).lower()
                    if keyword in hay:
                        found.append(room)
                offset += PAGE_SIZE
        except (RuntimeError, _NotFound, _AgeGate) as e:
            return self._empty_page(page, str(e))
        cards = []
        seen = set()
        for room in found[:90]:
            card = self._room_card(room)
            if card is None:
                continue
            if card["vod_id"] in seen:
                continue
            seen.add(card["vod_id"])
            cards.append(card)
        if not cards:
            return self._empty_page(page)
        return {
            "list": cards,
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": len(cards),
        }

    def _brand_block(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]

    def _detail(self, video_id):
        vid = str(video_id or "")
        if vid.startswith("feed_"):
            vod = self._feed_detail(vid)
            if vod is None:
                return {
                    "list": [],
                    "msg": "未找到该频道",
                }
            return {"list": [vod]}
        vod = self._room_detail(vid)
        if vod is None:
            return {
                "list": [],
                "msg": "未找到该直播间",
            }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e) or "详情加载失败",
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该直播间",
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _feed_detail(self, feed_id):
        ch = None
        for item in FEED_CHANNELS:
            if item["id"] == feed_id:
                ch = item
                break
        if ch is None:
            return None
        rooms = []
        results = self._rooms_batch(
            [
                (60, 0, ch["extra"]),
                (60, 60, ch["extra"]),
            ]
        )
        for result in results:
            if isinstance(result, Exception):
                raise result
            part, _total = result
            rooms.extend(part)
        episodes = []
        seen = set()
        idx = 1
        first_still = ""
        rel_names = []
        for room in rooms:
            if not isinstance(room, dict):
                continue
            uname = str(room.get("username") or "")
            if not uname or uname in seen:
                continue
            seen.add(uname)
            ep_title = str(idx) + ". " + uname
            num = room.get("num_users")
            if num is not None:
                ep_title += " (" + str(num) + "人)"
            value = json.dumps(
                {
                    "username": uname,
                    "pic": THUMB_BASE + uname + ".jpg",
                },
                ensure_ascii=False,
            )
            episodes.append(sanitize_ep_name(ep_title) + "$" + value)
            if not first_still:
                first_still = THUMB_BASE + uname + ".jpg"
            if len(rel_names) < 6:
                rel_names.append(uname)
            idx += 1
        if not episodes:
            episodes.append(
                "暂无在线房间$"
                + json.dumps(
                    {
                        "username": "",
                    },
                    ensure_ascii=False,
                )
            )
        poster = first_still or make_cover(ch["svg_title"], ch["svg_sub"], ch["c1"], ch["c2"])
        content_lines = self._brand_block()
        content_lines.append("标题：" + ch["name"])
        content_lines.append("分类：连刷模式")
        content_lines.append("片源：" + PLAY_FROM)
        content_lines.append("编号：" + feed_id)
        if rel_names:
            content_lines.append("相关推荐：" + "、".join(rel_names))
        content_lines.append("【连刷功能提示】在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！")
        return {
            "vod_id": feed_id,
            "vod_name": ch["name"],
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks("共" + str(len(episodes)) + "位在线"),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
        }

    def _room_online(self, username):
        for offset in (0, 90, 180, 270, 360, 450):
            rooms, _total = self._rooms(90, offset, "")
            if not rooms:
                break
            for room in rooms:
                if isinstance(room, dict) and str(room.get("username") or "") == username:
                    return True
        return False

    def _room_detail(self, vid):
        username = re.sub(r"^/+|/+$", "", str(vid or ""))
        if not username:
            return None
        title = username
        pic = THUMB_BASE + username + ".jpg"
        desc = ""
        html = ""
        page_err = ""
        try:
            html = self._fetch_text("/" + quote(username, safe="") + "/")
        except _NotFound:
            return None
        except RuntimeError as e:
            page_err = str(e)
        if "Page Not Found" in (html or ""):
            return None
        og_title = ""
        og_image = ""
        if html:
            m = OG_TITLE_RE.search(html)
            if m:
                og_title = clean_text(m.group(1))
            m = OG_IMAGE_RE.search(html)
            if m:
                og_image = m.group(1)
        room_specific = (bool(og_title) and username.lower() in og_title.lower()) or (
            bool(og_image) and username.lower() in og_image.lower()
        )
        if not room_specific:
            if not self._room_online(username):
                if page_err:
                    raise RuntimeError(page_err)
                return None
        if html:
            if og_title and "Free Adult" not in og_title and not og_title.startswith("Chaturbate - Free"):
                title = og_title
            m = OG_IMAGE_RE.search(html)
            if m and "logo-og" not in m.group(1):
                pic = PIC_SEG_RE.sub("/ri/", m.group(1), count=1)
            m = DESC_RE.search(html)
            if m:
                d = unescape_html(m.group(1))
                if d and "Watch Live Cams Now" not in d:
                    desc = d
        poster = pic
        if poster.startswith("//"):
            poster = "https:" + poster
        elif poster.startswith("/"):
            poster = self.host + poster
        content_lines = self._brand_block()
        if desc:
            content_lines.append(desc)
        else:
            content_lines.append("标题：" + title)
            content_lines.append("分类：" + "、".join(ROOM_GENRES))
            content_lines.append("片源：" + PLAY_FROM)
            content_lines.append("编号：" + username)
        episode_value = json.dumps(
            {
                "username": username,
            },
            ensure_ascii=False,
        )
        return {
            "vod_id": username,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks("正在直播"),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "进入直播间$" + episode_value,
        }

    def _hls_from_html(self, html):
        m = HLS_SOURCE_RE.search(html or "")
        if not m:
            return ""
        s = m.group(1)
        s = re.sub(r"\\u002d", "-", s, flags=re.I)
        s = re.sub(r"\\u003d", "=", s, flags=re.I)
        s = re.sub(r"\\u0026", "&", s, flags=re.I)
        s = s.replace("\\/", "/")
        return s

    def _get_stream(self, username):
        ctx = self._fetch_json("/api/chatvideocontext/" + quote(username, safe="") + "/")
        if isinstance(ctx, dict) and ctx.get("hls_source"):
            return str(ctx.get("hls_source")).replace("\\/", "/")
        html = self._fetch_text("/" + quote(username, safe="") + "/")
        if html:
            stream = self._hls_from_html(html)
            if stream:
                return stream
            m = QUOTED_M3U8_RE.search(html)
            if m:
                return m.group(1).replace("\\/", "/")
        return ""

    def _direct_result(self, play_url):
        result = {
            "parse": 0,
            "url": play_url,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Origin": self.host,
            },
        }
        path = urlsplit(play_url).path.lower()
        if not path.endswith(VIDEO_EXTS):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "")
        username = ""
        direct = ""
        if raw.startswith("{"):
            try:
                obj = json.loads(raw)
                if isinstance(obj, dict):
                    direct = str(obj.get("directUrl") or "")
                    username = str(obj.get("username") or "")
            except Exception:
                username = ""
        if direct:
            return self._direct_result(direct)
        if not username:
            username = re.sub(r"^/+|/+$", "", raw).split("|")[0]
        if not username:
            return {
                "parse": 0,
                "msg": "暂无在线房间，请稍后重试",
            }
        try:
            stream = self._get_stream(username)
        except _NotFound:
            return {
                "parse": 0,
                "msg": "未找到该直播间",
            }
        except _AgeGate as e:
            return {
                "parse": 0,
                "msg": str(e),
            }
        except RuntimeError as e:
            return {
                "parse": 0,
                "msg": str(e),
            }
        if stream:
            return self._direct_result(stream)
        return {
            "parse": 0,
            "msg": "未找到播放地址（房间可能离线或为付费房）",
        }

    def action(self, action):
        return {"msg": "ok"}

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {},
        ]

    def destroy(self):
        self._feed_covers = {}

