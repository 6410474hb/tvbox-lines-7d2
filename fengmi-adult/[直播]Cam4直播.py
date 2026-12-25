# Cam4直播 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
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

SITE_NAME = "Cam4直播"
BRAND_NAME = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"
DEFAULT_HOST = "https://zh.cam4.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
PAGE_SIZE = 60
PIC_RATIO = 1.78
PLACEHOLDER_PIC = "https://dummyimage.com/600x340/111111/ffffff.png&text=CAM4"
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
        "all",
        "全部",
    ),
    (
        "female",
        "女性",
    ),
    (
        "male",
        "男性",
    ),
    (
        "couples",
        "情侣",
    ),
    (
        "shemale",
        "变性",
    ),
]

CLASS_EXTRA = {
    "female": "&gender=female",
    "male": "&gender=male",
    "couples": "&broadcastType=male_female_group",
    "shemale": "&gender=shemale",
}

FEED_CHANNELS = [
    {
        "id": "feed_all",
        "name": "🔥 热门在线·全员连刷",
        "extra": "",
        "path": "/directoryCams",
        "cover": (
            "全员热门连刷",
            "CAM4 · 全天候自动切台",
            "#ff0844",
            "#ffb199",
        ),
    },
    {
        "id": "feed_female",
        "name": "💃 热门精选·女主播连刷",
        "extra": "&gender=female",
        "path": "/female",
        "cover": (
            "女主播连刷",
            "CAM4 · 绝美佳丽推荐",
            "#f107a3",
            "#7b2ff7",
        ),
    },
    {
        "id": "feed_couples",
        "name": "👩❤👨 激情互动·情侣连刷",
        "extra": "&broadcastType=male_female_group",
        "path": "/couples",
        "cover": (
            "情侣双人连刷",
            "CAM4 · 浪漫在线互动",
            "#fa709a",
            "#fee140",
        ),
    },
    {
        "id": "feed_shemale",
        "name": "✨ 特色精选·伪娘变性连刷",
        "extra": "&gender=shemale",
        "path": "/shemale",
        "cover": (
            "特色风情连刷",
            "CAM4 · 伪娘变性专属",
            "#654ea3",
            "#eaafc8",
        ),
    },
    {
        "id": "feed_male",
        "name": "🕺 活力型男·男主播连刷",
        "extra": "&gender=male",
        "path": "/male",
        "cover": (
            "活力男主播连刷",
            "CAM4 · 阳刚型男精选",
            "#13547a",
            "#80d0c7",
        ),
    },
]


def format_remarks(brand, meta):
    clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def make_cover(title, sub, c1, c2):
    return PLACEHOLDER_PIC


def clean_ep_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self._feed_cover_cache = {}

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self._feed_cover_cache = {}
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "").strip()
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        custom = str(parsed.get("host") or "").strip()
                except Exception:
                    custom = ""
            else:
                custom = text
        if custom.startswith("http"):
            self.host = custom.rstrip("/")
        return None

    def _headers(self, accept=None):
        return {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": accept or "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _fetch(self, url, accept=None):
        headers = self._headers(accept)
        last_err = ""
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
            if code in (451, 403, 429) and attempt == 0:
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

    def _users_url(self, extra, page):
        return (
            self.host
            + "/directoryCams?directoryJson=true&online=true&url=true&page="
            + str(page)
            + (extra or "")
        )

    def _parse_users(self, res):
        if res.get("err"):
            raise RuntimeError("请求失败：" + str(res.get("err")))
        code = res.get("code", 0)
        if code < 200 or code >= 300:
            raise RuntimeError("请求失败：HTTP %s" % code)
        try:
            data = json.loads(res.get("text") or "")
        except Exception:
            raise RuntimeError("接口返回异常")
        if isinstance(data, dict) and isinstance(data.get("users"), list):
            return data["users"]
        raise RuntimeError("接口返回异常")

    def _fetch_users(self, extra, page):
        res = self._fetch(self._users_url(extra, page), "application/json, text/plain, */*")
        return self._parse_users(res)

    def _fetch_users_batch(self, pairs):
        headers = self._headers("application/json, text/plain, */*")
        batch_requests = []
        for extra, page in pairs:
            batch_requests.append(
                {
                    "url": self._users_url(extra, page),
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
            for extra, page in pairs:
                try:
                    results.append(self._fetch_users(extra, page))
                except RuntimeError as e:
                    results.append(e)
            return results
        results = []
        for response in responses:
            if not isinstance(response, dict):
                results.append(RuntimeError("请求失败：net.batch 回传格式异常"))
                continue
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
            res = {
                "code": response.get("code", 0),
                "text": text,
                "err": str(response.get("error") or ""),
            }
            try:
                results.append(self._parse_users(res))
            except RuntimeError as e:
                results.append(e)
        return results

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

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

    def _page_form(self, cards, page):
        if not cards:
            return self._empty_page(page)
        if len(cards) >= PAGE_SIZE:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _user_card(self, u, with_age):
        uname = str(u.get("username") or "")
        title = uname + " (" + str(u.get("countryCode") or "") + ")"
        age = u.get("age")
        if with_age and age is not None:
            title += " - " + str(age) + "岁"
        resolution = u.get("resolution")
        if resolution:
            title += " [HD:" + str(resolution).split(":")[-1] + "]"
        status_msg = u.get("statusMessage")
        if status_msg:
            remarks = format_remarks(BRAND_NAME, status_msg)
        else:
            remarks = format_remarks(BRAND_NAME, "正在直播")
        pic = str(u.get("snapshotImageLink") or "")
        ref = {
            "playUrl": str(u.get("hlsPreviewUrl") or ""),
            "uname": uname,
            "pic": pic,
        }
        return {
            "vod_id": json.dumps(ref, ensure_ascii=False),
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remarks,
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO,
            },
        }

    def _brand_block(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]

    def _summary(self, title, category, code):
        lines = self._brand_block()
        lines.append("标题：" + str(title or ""))
        lines.append("分类：" + str(category or ""))
        lines.append("片源：" + PLAY_FROM)
        lines.append("编号：" + str(code or ""))
        return "\n".join(lines)

    def homeContent(self, filter):
        classes = [
            {
                "type_id": tid,
                "type_name": name,
            }
            for tid, name in CLASSES
        ]
        return {"class": classes}

    def homeVideoContent(self):
        try:
            users = self._fetch_users("", 1)
        except RuntimeError as e:
            return {
                "list": [],
                "msg": str(e),
            }
        cards = [
            self._user_card(u, True)
            for u in users
            if u.get("hlsPreviewUrl")
        ]
        return {"list": cards[:18]}

    def _feed_covers(self):
        missing = []
        for ch in FEED_CHANNELS:
            if not self._feed_cover_cache.get(ch["id"]):
                missing.append(ch)
        if missing:
            results = self._fetch_users_batch([(ch["extra"], 1) for ch in missing])
            for ch, users in zip(missing, results):
                if isinstance(users, RuntimeError):
                    continue
                for u in users:
                    pic = str(u.get("snapshotImageLink") or "")
                    if pic:
                        self._feed_cover_cache[ch["id"]] = pic
                        break
        covers = {}
        for ch in FEED_CHANNELS:
            covers[ch["id"]] = self._feed_cover_cache.get(ch["id"]) or make_cover(*ch["cover"])
        return covers

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        if tid == "continuous_feed":
            if page > 1:
                return self._empty_page(page)
            covers = self._feed_covers()
            items = []
            for ch in FEED_CHANNELS:
                items.append(
                    {
                        "vod_id": ch["id"],
                        "vod_name": ch["name"],
                        "vod_pic": covers[ch["id"]],
                        "vod_remarks": format_remarks(BRAND_NAME, "自动切台"),
                        "style": {
                            "type": "rect",
                            "ratio": PIC_RATIO,
                        },
                    }
                )
            return {
                "list": items,
                "page": page,
                "pagecount": page,
                "limit": PAGE_SIZE,
                "total": len(items),
            }
        extra = CLASS_EXTRA.get(tid, "")
        try:
            users = self._fetch_users(extra, page)
        except RuntimeError as e:
            return self._empty_page(page, str(e))
        cards = [
            self._user_card(u, True)
            for u in users
            if u.get("hlsPreviewUrl")
        ]
        return self._page_form(cards, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._empty_page(page)
        try:
            users = self._fetch_users("&tags=" + quote(keyword, safe=""), page)
        except RuntimeError as e:
            return self._empty_page(page, str(e))
        cards = [
            self._user_card(u, False)
            for u in users
            if u.get("hlsPreviewUrl")
        ]
        return self._page_form(cards, page)

    def _parse_ref(self, raw):
        ref = {}
        text = str(raw or "")
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    ref = parsed
            except Exception:
                ref = {}
        play_url = str(ref.get("playUrl") or "")
        uname = str(ref.get("uname") or "")
        pic = str(ref.get("pic") or "")
        if not ref:
            if "://" in text:
                play_url = text
            elif text:
                uname = text
        if not uname and play_url:
            m = re.search(r"cam4-origin-live/([A-Za-z0-9_]+)-", play_url)
            if m:
                uname = m.group(1)
        return play_url, uname, pic

    def _detail(self, video_id):
        raw = str(video_id or "")
        if raw.startswith("feed_"):
            vod = self._feed_detail(raw)
            if vod is None:
                return {
                    "list": [],
                    "msg": "未找到该频道",
                }
            return {"list": [vod]}
        play_url, uname, pic = self._parse_ref(raw)
        if not uname and not play_url:
            return {
                "list": [],
                "msg": "未找到该直播间",
            }
        if not play_url:
            users = self._fetch_users("&username=" + quote(uname, safe=""), 1)
            found = None
            for u in users:
                if str(u.get("username") or "") == uname and u.get("hlsPreviewUrl"):
                    found = u
                    break
            if found is None:
                return {
                    "list": [],
                    "msg": "未找到该直播间",
                }
            play_url = str(found.get("hlsPreviewUrl") or "")
            if not pic:
                pic = str(found.get("snapshotImageLink") or "")
        poster = pic
        if not poster and uname:
            poster = "https://snapshots.xcdnpro.com/thumbnails/" + uname
        ep_value = json.dumps(
            {
                "playUrl": play_url,
                "uname": uname,
            },
            ensure_ascii=False,
        )
        vod = {
            "vod_id": raw,
            "vod_name": uname or SITE_NAME,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_type": "Cam4直播,美女直播,高清秒播",
            "vod_remarks": format_remarks(BRAND_NAME, "直播中"),
            "vod_content": self._summary(uname, "Cam4直播", uname),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "直连播放$" + ep_value,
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
        for cand in FEED_CHANNELS:
            if cand["id"] == feed_id:
                ch = cand
                break
        if ch is None:
            return None
        results = self._fetch_users_batch(
            [
                (ch["extra"], 1),
                (ch["extra"], 2),
            ]
        )
        users = []
        for part in results:
            if isinstance(part, RuntimeError):
                raise part
            users.extend(part)
        live_users = [u for u in users if u.get("hlsPreviewUrl")]
        episodes = []
        seen = set()
        idx = 1
        for u in live_users:
            uname = str(u.get("username") or "")
            if not uname or uname in seen:
                continue
            seen.add(uname)
            ep_name = str(idx) + ". " + uname
            if u.get("countryCode"):
                ep_name += " (" + str(u.get("countryCode")) + ")"
            if u.get("age"):
                ep_name += " · " + str(u.get("age")) + "岁"
            ep_value = json.dumps(
                {
                    "playUrl": str(u.get("hlsPreviewUrl") or ""),
                    "uname": uname,
                    "pic": str(u.get("snapshotImageLink") or ""),
                },
                ensure_ascii=False,
            )
            episodes.append(clean_ep_name(ep_name) + "$" + ep_value)
            idx += 1
        if not episodes:
            placeholder = json.dumps(
                {
                    "playUrl": "",
                    "uname": "None",
                },
                ensure_ascii=False,
            )
            episodes.append("暂无在线主播$" + placeholder)
        poster = ""
        if live_users:
            poster = str(live_users[0].get("snapshotImageLink") or "")
        if not poster:
            poster = make_cover(*ch["cover"])
        content = self._summary(ch["name"], "连刷模式", ch["id"])
        content += "\n【连刷功能提示】在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！"
        vod = {
            "vod_id": feed_id,
            "vod_name": ch["name"],
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_type": "📺 连刷直通车,专属,Cam4热门",
            "vod_remarks": format_remarks(BRAND_NAME, "共" + str(len(episodes)) + "位在线"),
            "vod_content": content,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def _direct_result(self, play_url):
        result = {
            "parse": 0,
            "url": play_url,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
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
        play_url, uname, _pic = self._parse_ref(raw)
        if uname == "None":
            return {
                "parse": 0,
                "msg": "暂无在线主播，请稍后重试",
            }
        if not play_url:
            lookup = ""
            if uname:
                lookup = uname
            elif raw and "://" not in raw and not raw.startswith("feed_") and not raw.startswith("{"):
                lookup = raw
            if lookup:
                try:
                    users = self._fetch_users("&username=" + quote(lookup, safe=""), 1)
                except RuntimeError as e:
                    return {
                        "parse": 0,
                        "msg": str(e),
                    }
                for u in users:
                    if str(u.get("username") or "") == lookup and u.get("hlsPreviewUrl"):
                        play_url = str(u.get("hlsPreviewUrl"))
                        break
        if play_url:
            return self._direct_result(play_url)
        return {
            "parse": 0,
            "msg": "未找到播放地址（主播可能已下线）",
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

    def destroy(self):
        self._feed_cover_cache = {}

