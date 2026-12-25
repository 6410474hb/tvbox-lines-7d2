# 神秘电影18 FongMi 爬虫 v1.0.0（Rocky，2026-12-16）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import json
import re
from urllib.parse import quote

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 16
DEFAULT_HOST = ("https"+"://3qb91v.sm579.vip")
COVER_HOST = ('https:'+'//36.je:36')
MEDIA_HOST = ("https://"+"38.je:38")
UA = ("M"+"ozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
LINE_NAME = "蝴蝶专线"
CATEGORIES = [
    ("home", "精选"),
    ("1", "国产"),
    ("2", "日本"),
    ("3", "韩国"),
    ("4", "欧美"),
    ("5", "三级"),
    ("6", "动漫"),
]

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class _NotFound(Exception):
    pass
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍


def _fold(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _dec(text):
    chars = []
    for char in str(text or ""):
        chars.append(chr(128 ^ ord(char)))
    return "".join(chars)


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST

    def init(self, extend=""):
        self.siteUrl = DEFAULT_HOST
        data = {}
        if isinstance(extend, dict):
            data = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    data = parsed
            elif text.startswith("http"):
                data = {"host": text}
        host = str(data.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = str(url or "").lower().split("?")[0]
        return path.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _headers(self):
        return {
            ('U'+'ser-Agent'): UA,
            "Referer": self.siteUrl + "/",
        }

    def _request(self, url, buffer=0):
        options = {
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
            "buffer": buffer,
        }
        response = self.net.req(url, options)
        if not isinstance(response, dict):
            raise RuntimeError("神秘电影接口异常")
        if response.get("error"):
            raise RuntimeError(str(response.get("error")))
        return response

    def _fetch_text(self, url):
        response = self._request(url)
        code = response.get("code") or 0
        content = response.get("content")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        if not isinstance(content, str):
            content = ""
        return code, content

    def _poster_url(self, video_id):
        try:
            return self.proxyUrl({"type": "img", "id": str(video_id)})
        except Exception:
            return ""
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def _parse_list(self, html):
        cards = []
        pattern = re.compile(
            r'<a class="vodbox" href="/vid/(\d+)\.html">'
            r'[\s\S]*?data-src="([^"]+)"'
            r"[\s\S]*?document\.write\(l\('([^']*)'\)\)"
        )
        for match in pattern.finditer(html):
            video_id = match.group(1)
            title = _fold(_dec(match.group(3)))
            if not title:
                continue
            if re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服", title):
                continue
            cards.append({
                "vod_id": video_id,
                "vod_name": title,
                "vod_pic": self._poster_url(video_id),
                ('vo'+'d_remarks'): "蝴蝶影视",
                "style": {"type": "rect", "ratio": 1.78},
            })
        return cards

    def _pagecount(self, html, page, pattern):
        pagecount = page
        for match in re.finditer(pattern, html):
            try:
                found = int(match.group(1))
            except Exception:
                found = 0
            if found > pagecount:
                pagecount = found
        return pagecount

    def _list_result(self, url, page, page_pattern):
        code, html = self._fetch_text(url)
        if code >= 400:
            raise RuntimeError("神秘电影列表获取失败（HTTP %s）" % code)
        if not html:
            raise RuntimeError("神秘电影列表获取失败（空响应）")
        cards = self._parse_list(html)
        if not cards:
            return {
                "list": [],
                "page": page,
                ("pag"+"ecount"): 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        pagecount = self._pagecount(html, page, page_pattern)
        return {
            "list": cards,
            "page": page,
            ("pa"+"gecount"): pagecount,
            "limit": PAGE_SIZE,
            "total": pagecount * PAGE_SIZE,
        }

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in CATEGORIES:
            classes.append({
                "type_id": type_id,
                ("type_nam"+"e"): type_name,
            })
        return {"class": classes}

    def homeVideoContent(self):
        code, html = self._fetch_text(self.siteUrl + "/")
        if code >= 400 or not html:
            raise RuntimeError("神秘电影首页获取失败（HTTP %s）" % code)
        return {"list": self._parse_list(html)}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        category_id = str(tid or "home").strip()
        if category_id == "home":
            if page > 1:
                return {
                    "list": [],
                    "page": page,
                    ('pag'+'ecount'): 1,
                    "limit": PAGE_SIZE,
                    "total": 0,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                }
            code, html = self._fetch_text(self.siteUrl + "/")
            if code >= 400 or not html:
                raise RuntimeError(
                    "神秘电影首页获取失败（HTTP %s）" % code)
            cards = self._parse_list(html)
            if not cards:
                return {
                    "list": [],
                    "page": page,
                    ("pagecoun"+"t"): 1,
                    "limit": PAGE_SIZE,
                    "total": 0,
                }
            return {
                "list": cards,
                "page": page,
                ('pagecoun'+'t'): 1,
                "limit": PAGE_SIZE,
                "total": len(cards),
            }
        if not re.match(r"^[1-6]$", category_id):
            category_id = "1"
        if page == 1:
            url = self.siteUrl + "/list/" + category_id + ".html"
        else:
            url = (
                self.siteUrl
                + "/list/"
                + category_id
                + "/"
                + str(page)
                + ".html"
            )
        pattern = r'href="/list/' + category_id + r'/(\d+)\.html"'
        return self._list_result(url, page, pattern)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = _fold(key)
        if not keyword:
            return {
                "list": [],
                "page": page,
                ('pagecou'+'nt'): 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if page == 1:
            url = self.siteUrl + "/so/" + quote(keyword, safe="") + ".html"
        else:
            url = (
                self.siteUrl
                + "/so/"
                + quote(keyword, safe="")
                + "/"
                + str(page)
                + ".html"
            )
        pattern = r'href="/so/[^"]+/(\d+)\.html"'
        return self._list_result(url, page, pattern)

    def _brand_content(self, fields):
        rule = ""
        for _index in range(28):
            rule += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            rule,
        ]
        elems = []
        for field in fields:
            folded = _fold(field)
            if not folded:
                continue
            if "导演" in folded:
                continue
            if "已为您解析汇聚" in folded:
                continue
            if "━" in folded:
                continue
            elems.append(folded)
        body = ""
        while elems:
            joined = " · ".join(elems)
            if "导演" in joined:
                elems.pop()
                continue
            if "已为您解析汇聚" in joined:
                elems.pop()
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                continue
            body = joined
            break
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _detail(self, video_id):
        video_id = str(video_id or "").strip()
        if not re.match(r"^\d+$", video_id):
            raise _NotFound("未找到该影片")
        code, html = self._fetch_text(
            self.siteUrl + "/vid/" + video_id + ".html")
        if code == 404:
            raise _NotFound("未找到该影片")
        if code >= 400 or not html:
            raise RuntimeError("神秘电影详情获取失败（HTTP %s）" % code)
        match = re.search(
            r'document\.title=l\("([^"]*)"\+"([^"]*)"\)', html)
        title = ""
        if match:
            raw_title = _dec(match.group(1) + match.group(2))
            title = _fold(re.sub(r"^正在播放[:：]", "", raw_title))
        if not title:
            raise _NotFound("未找到该影片")
        if re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服", title):
            raise _NotFound("未找到该影片")
        direct_pic = COVER_HOST + "/" + video_id + ".jpg"
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": self._poster_url(video_id),
            "vod_bg": direct_pic,
            ('vod_back'+'ground'): direct_pic,
            ('vod'+'_banner'): direct_pic,
            ("vod_a"+"ctor"): BRAND_ACTOR,
            ('vod_'+'director'): BRAND_DIRECTOR,
            ('vod_rem'+'arks'): "蝴蝶影视",
            ("vod_c"+"ontent"): self._brand_content(
                [title, "神秘电影", "编号 " + video_id]),
            ('vod_pl'+'ay_from'): LINE_NAME,
            ("vod_play"+"_url"): "正片$" + video_id,
            "style": {"type": "rect", "ratio": 1.78},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        items = []
        try:
            for video_id in ids:
                response = self._detail(video_id)
                items.extend(response.get("list") or [])
        except Exception as error:
            if len(ids) > 1:
                message = _fold(error) or "详情获取失败"
                return {"list": [], "msg": message}
            if isinstance(error, _NotFound):
                return {"list": []}
            raise
        return {"list": items}

    def playerContent(self, flag, id, vipFlags):
        video_id = str(id or "").strip()
        if not re.match(r"^\d+$", video_id):
            return {"parse": 0, "url": "", "msg": "神秘电影播放参数无效"}
        play_url = MEDIA_HOST + "/" + video_id + ("/"+"index.m3u8")
        code, body = self._fetch_text(play_url)
        if not body.startswith("#EXTM3U"):
            raise RuntimeError(
                "神秘电影播放列表获取失败（HTTP %s）" % code)
        return {
            "parse": 0,
            "url": play_url,
            "header": self._headers(),
        }

    def liveContent(self, url=""):
        return ""

    def action(self, action):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return {"msg": "ok"}

    def proxy(self, params):
        params = params if isinstance(params, dict) else {}
        if str(params.get("type") or "") != "img":
            return [404, ('t'+'ext/plain; charset=utf-8'), ('no'+'t found')]
        video_id = str(params.get("id") or "").strip()
        if not re.match(r"^\d+$", video_id):
            return [404, ("tex"+"t/plain; charset=utf-8"), "bad id"]
        try:
            response = self._request(
                COVER_HOST + "/" + video_id + ".jpg", buffer=3)
        except Exception:
            return [502, ("te"+"xt/plain; charset=utf-8"), ("fetch fa"+"iled")]
        code = response.get("code") or 0
        body = response.get("content")
        if isinstance(body, str):
            body = body.encode("utf-8")
        if not 200 <= code < 300 or not body:
            return [502, ('tex'+'t/plain; charset=utf-8'), ("fetch fa"+"iled")]
        if len(body) > 20 * 0x400 * 1_024:
            return [502, ('text/pl'+'ain; charset=utf-8'), ('too larg'+'e')]
        mime = ""
        if body.startswith(b"\xff\xd8\xff"):
            mime = ('ima'+'ge/jpeg')
        elif body.startswith(b"\x89PNG"):
            mime = ("image"+"/png")
        elif body.startswith(b"RIFF") and body[8:12] == b"WEBP":
            mime = ('imag'+'e/webp')
        if not mime:
            return [502, ('text/pl'+'ain; charset=utf-8'), ("not i"+"mage")]
        return [200, mime, body]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
