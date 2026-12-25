# SM涩漫 FongMi 爬虫 v1.0.0（Rocky，2026-12-15）
import base64
import json
import re
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 8000
DEFAULT_HOST = "https://smmm.bahfn.cn/jbapi"
IMG_KEY = b"2019ysapp7527"
PAGE_SIZE = 24
SEARCH_PAGE_SIZE = 20

CATEGORIES = [
    ("58", "推荐"),
    ("59", "最新"),
    ("60", "同人"),
    ("61", "AI"),
    ("62", "韩漫"),
    ("63", "主题"),
    ("64", "国漫"),
    ("65", "本子"),
    ("66", "全彩"),
    ("67", "中文"),
    ("68", "C107"),
    ("69", "CM"),
    ("70", "3D"),
    ("71", "CG"),
    ("72", "PIXIV"),
    ("73", "COS"),
    ("74", "无修正"),
    ("75", "连载中"),
    ("76", "非H"),
    ("77", "女性向"),
    ("78", "單本"),
    ("79", "短篇"),
    ("80", "yoai"),
]
ONETAB_IDS = ("58", "63", "65", "69")
BLOCK_WORDS = (
    "未成年",
    "幼女",
    "萝莉",
    "蘿莉",
    "loli",
    "正太",
    "小学生",
    "小學生",
    "初中生",
    "儿童",
    "兒童",
    "child",
    "幼齿",
    "幼齒",
    "shota",
    "lolicon",
)


class _ApiError(Exception):
    def __init__(self, code, msg):
        Exception.__init__(self, msg)
        self.code = code
        self.msg = msg


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.host = DEFAULT_HOST
        self.token = ""
        self._ua = (
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) "
            "Version/17.0 Mobile/15E148 Safari/604.1"
        )
        self._token_from_ext = False

    def init(self, extend=""):
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    options = parsed
            except Exception:
                options = {}
        host = str(options.get("host") or "").strip().rstrip("/")
        if host:
            self.host = host
        token = str(options.get("token") or "").strip()
        if token:
            self.token = token
            self._token_from_ext = True
        return None

    def destroy(self):
        return None

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def _headers(self, with_token=True):
        headers = {
            "User-Agent": self._ua,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if with_token and self.token:
            headers["token"] = self.token
        return headers

    def _decode_data(self, payload):
        data = payload.get("data")
        if payload.get("enc") and isinstance(data, str) and data:
            step = base64.b64decode(data).decode("utf-8")
            plain = base64.b64decode(step[::-1]).decode("utf-8")
            return json.loads(plain)
        return data

    def _request_json(self, path, with_token=True, post_body=None):
        url = self.host + path
        headers = self._headers(with_token)
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
        }
        if post_body is not None:
            headers["Content-Type"] = "application/json"
            options["method"] = "POST"
            options["postType"] = "json"
            options["data"] = post_body
        resp = self.net.req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if code == 400:
            raise _ApiError(400, "没有该漫画数据~")
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %s" % code)
        content = resp.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        payload = json.loads(content)
        if not isinstance(payload, dict):
            raise RuntimeError("bad response")
        return payload

    def _ensure_token(self):
        if self.token:
            return
        try:
            cached = self.local.get("smseman_token", "")
        except Exception:
            cached = ""
        if cached:
            self.token = str(cached)
            return
        payload = self._request_json(
            "/user/autoUser/null/null/null", with_token=False)
        if payload.get("code") != 200:
            raise _ApiError(payload.get("code"), str(payload.get("msg") or "auth failed"))
        data = self._decode_data(payload)
        token = ""
        if isinstance(data, dict):
            token = str(data.get("token") or "")
        if not token:
            raise RuntimeError("auth token missing")
        self.token = token
        try:
            self.local.set("smseman_token", token)
        except Exception:
            pass

    def _api(self, path, post_body=None, _retried=False):
        self._ensure_token()
        payload = self._request_json(path, post_body=post_body)
        code = payload.get("code")
        if code != 200:
            msg = str(payload.get("msg") or "api failed")
            token_dead = (
                "token" in msg or "Token" in msg
                or "登录" in msg or "登陆" in msg
            )
            if (not _retried and not self._token_from_ext
                    and code != 201 and token_dead):
                self.token = ""
                try:
                    self.local.delete("smseman_token")
                except Exception:
                    pass
                self._ensure_token()
                return self._api(path, post_body=post_body, _retried=True)
            raise _ApiError(code, msg)
        return self._decode_data(payload)

    def _marks(self, item):
        raw = item.get("marks") or ""
        marks = []
        if isinstance(raw, list):
            marks = [str(x) for x in raw]
        elif isinstance(raw, str) and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    marks = [str(x) for x in parsed]
            except Exception:
                marks = [raw]
        return [m.strip() for m in marks if m and m.strip()]

    def _blocked(self, item):
        text = str(item.get("title") or "").lower()
        marks = [m.lower() for m in self._marks(item)]
        for word in BLOCK_WORDS:
            if word in text:
                return True
            for mark in marks:
                if word in mark:
                    return True
        return False

    def _clean_marks(self, item):
        result = []
        for mark in self._marks(item):
            low = mark.lower()
            bad = False
            for word in BLOCK_WORDS:
                if word in low:
                    bad = True
                    break
            if not bad and mark not in result:
                result.append(mark)
        return result

    def _pic_url(self, url, imgtype="3"):
        if not url:
            return ""
        try:
            return self.proxyUrl({
                "type": "img",
                "url": str(url),
                "t": str(imgtype),
            })
        except Exception:
            return str(url)

    def _card(self, item):
        chapters = item.get("zhangjieNum")
        meta = ""
        try:
            count = int(chapters)
            if count > 0:
                meta = "%d话" % count
        except Exception:
            meta = ""
        remarks = "蝴蝶影视"
        if meta:
            remarks = "蝴蝶影视 | " + meta
        return {
            "vod_id": str(item.get("id")),
            "vod_name": str(item.get("title") or ""),
            "vod_pic": self._pic_url(
                item.get("imgurl"), item.get("imgurltype", 3)),
            "vod_remarks": remarks,
            "style": {"type": "rect", "ratio": 0.75},
        }

    def _flatten(self, groups):
        cards = []
        seen = set()
        if not isinstance(groups, list):
            return cards
        for group in groups:
            if not isinstance(group, dict):
                continue
            items = group.get("list") or []
            for item in items:
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("id") or "")
                if not item_id or item_id in seen:
                    continue
                if self._blocked(item):
                    continue
                seen.add(item_id)
                cards.append(item)
        return cards

    def _int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            return default

    def _sort_items(self, items, sort_key):
        result = list(items)
        if sort_key == "chapters":
            result.sort(
                key=lambda x: self._int(x.get("zhangjieNum")),
                reverse=True,
            )
        elif sort_key == "views":
            result.sort(
                key=lambda x: self._int(x.get("looknum")),
                reverse=True,
            )
        elif sort_key == "new":
            result.sort(
                key=lambda x: str(x.get("creatTime") or ""),
                reverse=True,
            )
        return result

    def _page_result(self, items, page):
        total = len(items)
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        if pagecount < 1:
            pagecount = 1
        start = (page - 1) * PAGE_SIZE
        chunk = items[start:start + PAGE_SIZE]
        return {
            "list": [self._card(item) for item in chunk],
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _search_result(self, keyword, page, sort_key="default"):
        body = {
            "name": base64.b64encode(
                keyword.encode("utf-8")).decode("ascii"),
        }
        path = "/manhua/searchv2/%d/%d/hjm.ojbk" % (
            page, SEARCH_PAGE_SIZE)
        try:
            data = self._api(path, post_body=body)
        except _ApiError as error:
            if error.code == 201:
                return {
                    "list": [],
                    "page": page,
                    "pagecount": 1,
                    "limit": SEARCH_PAGE_SIZE,
                    "total": 0,
                }
            raise
        if not isinstance(data, dict):
            raise RuntimeError("search response bad")
        records = data.get("records") or []
        items = []
        seen = set()
        for item in records:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id") or "")
            if not item_id or item_id in seen:
                continue
            if self._blocked(item):
                continue
            seen.add(item_id)
            items.append(item)
        items = self._sort_items(items, sort_key)
        total = self._int(data.get("total"), len(items))
        pagecount = self._int(data.get("pages"), 1)
        if pagecount < 1:
            pagecount = 1
        return {
            "list": [self._card(item) for item in items],
            "page": page,
            "pagecount": pagecount,
            "limit": SEARCH_PAGE_SIZE,
            "total": total,
        }

    def homeContent(self, filter):
        classes = []
        for tid, name in CATEGORIES:
            classes.append({"type_id": tid, "type_name": name})
        result = {"class": classes}
        if filter:
            sort_group = {
                "key": "sort",
                "name": "排序",
                "init": "default",
                "value": [
                    {"n": "默认", "v": "default"},
                    {"n": "最新", "v": "new"},
                    {"n": "话数", "v": "chapters"},
                    {"n": "观看", "v": "views"},
                ],
            }
            filters = {}
            for tid, name in CATEGORIES:
                filters[tid] = [sort_group]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        data = self._api("/manhua/fengleidata/58/hjm.ojbk")
        items = self._flatten(data)
        return {"list": [self._card(item) for item in items[:PAGE_SIZE]]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        tid = str(tid or "58")
        sort_key = "default"
        if isinstance(extend, dict) and extend.get("sort"):
            sort_key = str(extend.get("sort"))
        if tid in ONETAB_IDS:
            data = self._api("/manhua/fengleidata/%s/hjm.ojbk" % tid)
            items = self._flatten(data)
            items = self._sort_items(items, sort_key)
            return self._page_result(items, page)
        name = ""
        for cat_id, cat_name in CATEGORIES:
            if cat_id == tid:
                name = cat_name
                break
        if not name:
            raise RuntimeError("分类不存在: %s" % tid)
        keyword = "单行本" if tid == "78" else name
        return self._search_result(keyword, page, sort_key)

    def _summary(self, item, related_names):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.host,
            "━" * 28,
        ]
        intro = str(item.get("miaoshu") or "")
        intro = re.sub(r"\s+", " ", intro).strip()
        for word in BLOCK_WORDS:
            intro = intro.replace(word, "")
        if intro.startswith("叙述：") or intro.startswith("叙述:"):
            intro = intro[3:].strip()
        if "导演" in intro or "已为您解析汇聚" in intro:
            intro = ""
        if intro:
            lines.append(intro[:300])
        else:
            parts = []
            title = str(item.get("title") or "").strip()
            if title:
                parts.append(title)
            marks = self._clean_marks(item)
            if marks:
                parts.append("、".join(marks[:4]))
            parts.append("来源: SM涩漫")
            parts.append("编号: %s" % item.get("id"))
            if related_names:
                parts.append("相关推荐：" + "、".join(related_names[:6]))
            lines.append(" · ".join(parts))
        return "\n".join(lines)

    def _detail_one(self, video_id):
        path = "/manhua/datav2/1/%s/hjm.ojbk" % urllib.parse.quote(
            str(video_id), safe="")
        data = self._api(path)
        if not isinstance(data, dict):
            raise _ApiError(201, "detail empty")
        item = data.get("manhua") or {}
        if not isinstance(item, dict) or not item.get("id"):
            raise _ApiError(401, "没有该漫画数据~")
        if self._blocked(item):
            raise _ApiError(401, "没有该漫画数据~")
        chapters = data.get("zhangjie") or []
        chapters = [c for c in chapters if isinstance(c, dict)]
        chapters.sort(key=lambda x: int(x.get("sort") or 0))
        episodes = []
        for chapter in chapters:
            name = str(chapter.get("name") or "章节")
            name = name.replace("$", " ").replace("#", " ").strip()
            episodes.append("%s$%s" % (name, chapter.get("id")))
        related = data.get("randmh") or []
        related_eps = []
        related_names = []
        for rel in related:
            if not isinstance(rel, dict) or self._blocked(rel):
                continue
            rel_name = str(rel.get("title") or "").strip()
            if not rel_name:
                continue
            related_names.append(rel_name)
            clean = rel_name.replace("$", " ").replace("#", " ")
            related_eps.append("%s$rel:%s" % (clean, rel.get("id")))
            if len(related_eps) >= 12:
                break
        play_from = "蝴蝶专线"
        play_url = "#".join(episodes)
        if related_eps:
            play_from = "蝴蝶专线$$$相关推荐"
            play_url = play_url + "$$$" + "#".join(related_eps)
        marks = self._clean_marks(item)
        pic = self._pic_url(item.get("imgurl"), item.get("imgurltype", 3))
        year = str(item.get("creatTime") or "")[:4]
        vod = {
            "vod_id": str(item.get("id")),
            "vod_name": str(item.get("title") or ""),
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": "蝴蝶影视 | %d话" % len(chapters),
            "vod_actor": "🦋 TG群: @tvshare23",
            "vod_director": "🦋 蝴蝶影视",
            "vod_content": self._summary(item, related_names),
            "vod_play_from": play_from,
            "vod_play_url": play_url,
            "type_name": "、".join(marks[:4]),
            "vod_year": year,
            "style": {"type": "rect", "ratio": 0.75},
        }
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        results = []
        for video_id in ids:
            try:
                results.append(self._detail_one(video_id))
            except _ApiError as error:
                if len(ids) == 1 and error.code in (401, 201, 400):
                    return {"list": []}
                return {"list": [], "msg": error.msg}
        return {"list": results}

    def _chapter_pics(self, chapter_id):
        path = "/manhua/data/zjv2/%s/hjm.ojbk" % urllib.parse.quote(
            str(chapter_id), safe="")
        data = self._api(path)
        if not isinstance(data, dict):
            raise _ApiError(201, "chapter empty")
        raw = str(data.get("imgurl") or "")
        urls = [u.strip() for u in raw.split(",") if u.strip()]
        imgtype = data.get("imgtype", 3)
        pics = [self._pic_url(u, imgtype) for u in urls]
        return pics

    def playerContent(self, flag, id, vipFlags):
        play_id = str(id or "").strip()
        if not play_id:
            return {"parse": 0, "url": "", "msg": "章节为空"}
        try:
            if play_id.startswith("rel:"):
                vod = self._detail_one(play_id[4:])
                first = vod["vod_play_url"].split("$$$")[0]
                first_ep = first.split("#")[0]
                chapter_id = first_ep.rsplit("$", 1)[-1]
                pics = self._chapter_pics(chapter_id)
            else:
                pics = self._chapter_pics(play_id)
        except _ApiError as error:
            return {"parse": 0, "url": "", "msg": error.msg}
        if not pics:
            return {"parse": 0, "url": "", "msg": "本章暂无图片"}
        return {
            "parse": 0,
            "url": pics[0],
            "pics": pics,
            "header": {"User-Agent": self._ua},
        }

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = re.sub(r"\s+", " ", str(key or "")).strip()
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": SEARCH_PAGE_SIZE,
                "total": 0,
            }
        return self._search_result(keyword, page)

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def _decrypt_image(self, raw):
        if len(raw) < 4:
            return raw
        if raw[:3] == b"\xff\xd8\xff":
            return raw
        if raw[:4] == b"\x89PNG":
            return raw
        if raw[:4] == b"RIFF":
            return raw
        if raw[:4] == b"GIF8":
            return raw
        out = bytearray(raw)
        limit = min(100, len(out))
        for i in range(limit):
            out[i] = raw[i] ^ IMG_KEY[i % len(IMG_KEY)]
        return bytes(out)

    def _image_mime(self, raw):
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:4] == b"\x89PNG":
            return "image/png"
        if raw[:4] == b"RIFF":
            return "image/webp"
        if raw[:4] == b"GIF8":
            return "image/gif"
        return ""

    def proxy(self, params):
        if not isinstance(params, dict):
            return [404, "text/plain", b"not found"]
        url = str(params.get("url") or "")
        if not url.startswith("http"):
            return [404, "text/plain", b"not found"]
        resp = self.net.req(url, {
            "headers": {
                "User-Agent": self._ua,
                "Referer": self.host + "/",
            },
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        })
        if resp.get("error"):
            return [502, "text/plain", b"upstream error"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, "text/plain", b"upstream http error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("latin1", errors="ignore")
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"image too large"]
        data = self._decrypt_image(raw)
        mime = self._image_mime(data)
        if not mime:
            return [502, "text/plain", b"bad image"]
        return [200, mime, data]
