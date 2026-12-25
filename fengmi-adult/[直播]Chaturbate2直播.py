# Chaturbate2直播 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import gzip
import json
import re
import zlib
from urllib.parse import quote, unquote, urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE_NAME = "Chaturbate2直播"
BRAND_NAME = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"
DEFAULT_HOST = "https://chaturbate.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
PAGE_SIZE = 60
HOME_CAP = 24
PIC_RATIO = 1.78
THUMB_BASE = "https://thumb.live.mmcdn.com/ri/"
ROOMLIST_PATH = "/api/ts/roomlist/room-list/?enable_recommendations=false&limit=60&offset="
VIDEO_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".avi",
    ".ts",
    ".mpd",
)

CATEGORIES = [
    (
        "女性",
        "female-cams",
    ),
    (
        "男性",
        "male-cams",
    ),
    (
        "情侣",
        "couple-cams",
    ),
    (
        "变性",
        "trans-cams",
    ),
    (
        "新人",
        "new-cams",
    ),
    (
        "游戏",
        "gaming-cams",
    ),
    (
        "熟女",
        "mature-cams",
    ),
    (
        "北美",
        "north-american-cams",
    ),
    (
        "南美",
        "south-american-cams",
    ),
    (
        "亚洲",
        "asian-cams",
    ),
    (
        "欧洲/俄罗斯",
        "euro-russian-cams",
    ),
    (
        "其他地区",
        "other-region-cams",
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

QUALITIES = [
    (
        "1080P (蓝光超清)",
        "4",
    ),
    (
        "720P (高清原画)",
        "3",
    ),
    (
        "480P (流畅画质)",
        "2",
    ),
    (
        "360P (标清画质)",
        "1",
    ),
    (
        "自动 (Auto自适应)",
        "all",
    ),
]


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def sanitize_ep_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


class _NotFound(Exception):
    pass


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteName = SITE_NAME
        self.host = DEFAULT_HOST
        self.options = {}

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self.options = {}
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.host = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = str(url or "").split("?")[0].lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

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

    def _page_form(self, cards, page, total=None):
        if not cards:
            return self._empty_page(page)
        if isinstance(total, int) and total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < page:
                pagecount = page
            return {
                "list": cards,
                "page": page,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": total,
            }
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

    def _fetch(self, url, headers):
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
        full_url = path if path.startswith("http") else (self.host + path)
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "X-Requested-With": "XMLHttpRequest",
        }
        res = self._fetch(full_url, headers)
        if res.get("err"):
            raise RuntimeError("请求失败：" + str(res.get("err")))
        code = res.get("code", 0)
        if code == 404:
            raise _NotFound("未找到该直播间")
        if code < 200 or code >= 300:
            raise RuntimeError("请求失败：HTTP %s" % code)
        try:
            data = json.loads(res.get("text") or "")
        except Exception:
            raise RuntimeError("接口返回异常")
        if not isinstance(data, dict):
            raise RuntimeError("接口返回异常")
        return data

    def _abs_url(self, u):
        s = str(u or "").strip()
        if not s:
            return ""
        if s.startswith("//"):
            return "https:" + s
        if s.startswith("/"):
            return self.host + s
        if not re.match(r"https?://", s, re.I):
            return self.host + "/" + s
        return s

    def _format_poster(self, raw_pic):
        if not raw_pic:
            return ""
        return self._abs_url(str(raw_pic).strip().replace("&amp;", "&"))

    def _rooms(self, path):
        data = self._fetch_json(path)
        rooms = data.get("rooms")
        if not isinstance(rooms, list):
            raise RuntimeError("接口返回异常")
        total = data.get("total_count")
        if not isinstance(total, int):
            total = None
        return rooms, total

    def _rooms_batch(self, paths):
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "X-Requested-With": "XMLHttpRequest",
        }
        batch_requests = []
        for path in paths:
            full_url = path if path.startswith("http") else (self.host + path)
            batch_requests.append(
                {
                    "url": full_url,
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
            for path in paths:
                try:
                    results.append(self._rooms(path))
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
            if code == 404:
                results.append(_NotFound("未找到该直播间"))
                continue
            if code < 200 or code >= 300:
                results.append(RuntimeError("请求失败：HTTP %s" % code))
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

    def _room_card(self, r):
        if not isinstance(r, dict):
            r = {}
        username = str(r.get("username") or "")
        raw_pic = r.get("img") or (THUMB_BASE + username + ".jpg")
        num_users = r.get("num_users")
        if num_users is not None:
            remarks = format_remarks(BRAND_NAME, "%s人在线" % num_users)
        else:
            remarks = format_remarks(BRAND_NAME, "直播中")
        return {
            "vod_id": username,
            "vod_name": username,
            "vod_pic": self._format_poster(raw_pic),
            "vod_remarks": remarks,
            "style": {
                "type": "rect",
                "ratio": PIC_RATIO,
            },
        }

    def homeContent(self, filter):
        classes = [
            {
                "type_id": slug,
                "type_name": name,
            }
            for name, slug in CATEGORIES
        ]
        return {"class": classes}

    def homeVideoContent(self):
        try:
            rooms, _total = self._rooms(ROOMLIST_PATH + "0&require_fingerprint=false" + CAT_PARAMS["female-cams"])
        except (RuntimeError, _NotFound) as e:
            return {
                "list": [],
                "msg": str(e),
            }
        cards = [self._room_card(r) for r in rooms]
        return {"list": cards[:HOME_CAP]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "female-cams")
        extra = CAT_PARAMS.get(tid, CAT_PARAMS["female-cams"])
        offset = (page - 1) * PAGE_SIZE
        try:
            rooms, total = self._rooms(ROOMLIST_PATH + str(offset) + "&require_fingerprint=false" + extra)
        except (RuntimeError, _NotFound) as e:
            return self._empty_page(page, str(e))
        cards = [self._room_card(r) for r in rooms]
        return self._page_form(cards, page, total)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword or page > 1:
            return self._empty_page(page)
        kw = keyword.lower()
        found = []
        seen = set()
        try:
            paths = []
            for off in range(0, 300, PAGE_SIZE):
                paths.append(ROOMLIST_PATH + str(off) + "&require_fingerprint=false")
            results = self._rooms_batch(paths)
            for result in results:
                if isinstance(result, Exception):
                    raise result
                rooms, _total = result
                if not rooms:
                    break
                for r in rooms:
                    if not isinstance(r, dict):
                        continue
                    uname = str(r.get("username") or "")
                    if uname in seen:
                        continue
                    seen.add(uname)
                    tags = r.get("tags")
                    tag_str = " ".join(str(t) for t in tags) if isinstance(tags, list) else ""
                    hay = (uname + " " + tag_str + " " + str(r.get("room_subject") or "")).lower()
                    if kw in hay:
                        found.append(self._room_card(r))
        except (RuntimeError, _NotFound) as e:
            return self._empty_page(page, str(e))
        return {
            "list": found,
            "page": 1,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": len(found),
        }

    def _brand_block(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：%s" % self.host,
            "━" * 28,
            "━" * 7,
        ]

    def _check_room_exists(self, username):
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        res = self._fetch(self.host + "/" + quote(username, safe="") + "/", headers)
        page_err = ""
        if res.get("err"):
            page_err = "请求失败：" + str(res.get("err"))
        code = res.get("code", 0)
        if code == 404 or "Page Not Found" in (res.get("text") or ""):
            raise _NotFound("未找到该直播间")
        if not page_err and (code < 200 or code >= 300):
            page_err = "请求失败：HTTP %s" % code
        for off in range(0, 240, PAGE_SIZE):
            rooms, _total = self._rooms(ROOMLIST_PATH + str(off) + "&require_fingerprint=false")
            if not rooms:
                break
            for r in rooms:
                if isinstance(r, dict) and str(r.get("username") or "") == username:
                    return
        if page_err:
            raise RuntimeError(page_err)
        raise _NotFound("未找到该直播间")

    def _detail(self, video_id):
        username = str(video_id or "").strip()
        if not username:
            return {
                "list": [],
                "msg": "未找到该直播间",
            }
        try:
            self._check_room_exists(username)
        except _NotFound:
            return {
                "list": [],
                "msg": "未找到该直播间",
            }
        poster = self._format_poster(THUMB_BASE + username + ".jpg")
        eps = []
        for qname, q in QUALITIES:
            eps.append("%s$%s___%s" % (sanitize_ep_name(qname), username, q))
        content_lines = self._brand_block()
        content_lines.append("标题：%s" % username)
        content_lines.append("分类：%s" % "")
        content_lines.append("片源：%s" % PLAY_FROM)
        content_lines.append("编号：%s" % username)
        vod = {
            "vod_id": username,
            "vod_name": username,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "%s、%s" % (username, BRAND_ACTOR),
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": format_remarks(BRAND_NAME, "正在直播"),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(eps),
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
        raw_id = str(id or "")
        username = raw_id.split("___")[0].strip()
        if not username:
            return {
                "parse": 0,
                "msg": "缺少播放标识",
            }
        try:
            data = self._fetch_json("/api/chatvideocontext/" + quote(username, safe="") + "/")
        except _NotFound:
            return {
                "parse": 0,
                "msg": "未找到该直播间",
            }
        except RuntimeError as e:
            if "HTTP 403" in str(e):
                return {
                    "parse": 0,
                    "msg": "站方要求年龄验证，当前网络无法获取播放地址",
                }
            return {
                "parse": 0,
                "msg": str(e),
            }
        play_url = str(data.get("hls_source") or "")
        if play_url:
            return self._direct_result(play_url.replace("\\/", "/"))
        return {
            "parse": 0,
            "msg": "未找到播放地址（房间可能离线或为付费房）",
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

