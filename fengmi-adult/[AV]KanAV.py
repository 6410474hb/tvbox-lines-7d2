# KanAV FongMi 爬虫 v1.0.0（Roman，2026-12-19）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import json
import re
from urllib.parse import quote
from urllib.parse import unquote

from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


DEFAULT_HOST = ("http"+"s://kanav.ad")
BRAND_NAME = "蝴蝶影视"
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 "
    "Mobile/15E148 Safari/604.1"
)
TIMEOUT_MS = 8000
PAGE_SIZE = 24
CATEGORIES = [
    {
        "type_id": "1",
        ('type_n'+'ame'): "中文字幕"
    },
    {
        "type_id": "2",
        ("type_nam"+"e"): "日韩有码"
    },
    {
        "type_id": "3",
        ("t"+"ype_name"): "日韩无码"
    },
    {
        "type_id": "4",
        ('t'+'ype_name'): "国产AV"
    },
    {
        "type_id": "22",
        ('ty'+'pe_name'): "流出自拍"
    },
    {
        "type_id": "30",
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        ("typ"+"e_name"): "自拍泄密"
    },
    {
        "type_id": "31",
        ("ty"+"pe_name"): "探花约炮"
    },
    {
        "type_id": "32",
        ("type_nam"+"e"): "主播录制"
    },
    {
        "type_id": "20",
        ('typ'+'e_name'): "动漫番剧"
    },
    {
        "type_id": "25",
        ("type_nam"+"e"): "里番"
    },
    {
        "type_id": "26",
        ('type_nam'+'e'): "泡面番"
    },
    {
        "type_id": "27",
        ('type_na'+'me'): ('Motion A'+'nime')
    },
    {
        "type_id": "28",
        ('typ'+'e_name'): "3D动画"
    },
    {
        "type_id": "29",
        ("type_"+"name"): "同人作品"
    }
]


def _clean(value):
    text = str(value or "")
    text = text.replace("━", " ")
    return re.sub(r"\s+", " ", text).strip()


def _remarks(meta):
    text = _clean(meta)
    if text:
        return "%s | %s" % (BRAND_NAME, text)
    return BRAND_NAME


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                self.options = parsed if isinstance(parsed, dict) else {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = str(url or "").split("?")[0].lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _headers(self, referer):
        return {
            ('User'+'-Agent'): UA,
            "Accept": ('text/ht'+'ml,application/xhtml+xml,application/xml;q=0.9'),
            ("Accep"+"t-Language"): ('zh-CN,'+'zh;q=0.9,en;q=0.8'),
            "Referer": referer or (self.siteUrl + "/")
        }

    def _req(self, url, referer=""):
        options = {
            "headers": self._headers(referer),
            "timeout": TIMEOUT_MS
        }
        last_error = None
        for attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception as error:
                last_error = error
                continue
            if resp.get("error"):
                last_error = RuntimeError(str(resp.get("error")))
                continue
            return resp
        raise RuntimeError("站方请求失败: %s (%s)" % (url, last_error))

    def _fetch_html(self, path, referer=""):
        url = path if path.startswith("http") else self.siteUrl + path
        resp = self._req(url, referer)
        code = resp.get("code") or 0
        if code == 404:
            error = RuntimeError("站方返回 404: " + url)
            error.status = 404
            raise error
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if code < 200 or code >= 400:
            raise RuntimeError("站方请求失败 HTTP %s: %s" % (code, url))
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        return content

    def _play_path(self, vod_id):
        return ("/index.p"+"hp/vod/play/id/%s/sid/1/nid/1.html") % vod_id

    def _parse_cards(self, html_text):
        items = []
        raw_count = 0
        if not html_text:
            return items, raw_count
        root = etree.HTML(html_text)
        if root is None:
            return items, raw_count
        seen = set()
        cards = root.xpath('//div[contains(@class, "video-item")]')
        for card in cards:
            anchors = card.xpath(
                './/a[contains(@href, "/vod/play/id/")]'
            )
            imgs = card.xpath('.//img[contains(@class, "lazy")]')
            if not anchors or not imgs:
                continue
            href = str(anchors[0].get("href") or "")
            match = re.search(r"/vod/play/id/(\d+)/", href)
            if not match:
                continue
            raw_count += 1
            vod_id = match.group(1)
            if vod_id in seen:
                continue
            img = imgs[0]
            title = _clean(img.get("alt") or "")
            if not title:
                title_nodes = card.xpath(
                    './/div[contains(@class, "entry-title")]//a'
                )
                if title_nodes:
                    title = _clean(title_nodes[0].get("title") or "")
                    if not title:
                        title = _clean("".join(title_nodes[0].itertext()))
            if not title:
                continue
            seen.add(vod_id)
            poster = _clean(
                img.get(("d"+"ata-original")) or img.get("src") or ""
            ).replace("&amp;", "&")
            if not poster.startswith("http"):
                poster = ""
            left = ""
            left_nodes = card.xpath(
                './/span[contains(@class, "model-view-left")]'
            )
            if left_nodes:
                left = _clean("".join(left_nodes[0].itertext()))
            duration = ""
            view_nodes = card.xpath(
                './/span[@class="model-view"]'
            )
            if view_nodes:
                duration = _clean("".join(view_nodes[0].itertext()))
            meta_parts = []
            if left and "Views" not in left:
                meta_parts.append(left)
            if duration:
                meta_parts.append(duration)
            item = {
                "vod_id": vod_id,
                "vod_name": title,
                "vod_pic": poster,
                ('v'+'od_remarks'): _remarks(" | ".join(meta_parts)),
                "style": {
                    "type": "rect",
                    "ratio": 1.78
                }
            }
            items.append(item)
        return items, raw_count

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _list_result(self, items, page, raw_count):
        if not raw_count:
            return {
                "list": [],
                "page": page,
                ('pa'+'gecount'): 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        if raw_count >= PAGE_SIZE:
            total = page * PAGE_SIZE
            pagecount = page + 1
        else:
            total = (page - 1) * PAGE_SIZE + raw_count
            pagecount = page
        return {
            "list": items,
            "page": page,
            ("pag"+"ecount"): pagecount,
            "limit": PAGE_SIZE,
            "total": total
        }

    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category["type_id"],
                ("ty"+"pe_name"): category[("type_nam"+"e")]
            })
        return {"class": classes}

    def homeVideoContent(self):
        html_text = self._fetch_html("/")
        items, _raw_count = self._parse_cards(html_text)
        if not items:
            raise RuntimeError("站方首页未解析到影片卡片")
        return {"list": items[:24]}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        category_id = str(tid or "").strip()
        known = False
        for category in CATEGORIES:
            if category["type_id"] == category_id:
                known = True
        if not known:
            raise RuntimeError("未知分类: " + category_id)
        if page > 1:
            path = ('/in'+'dex.php/vod/type/id/%s/page/%s.html') % (
                category_id,
                page
            )
        else:
            path = ("/index.p"+"hp/vod/type/id/%s.html") % category_id
        try:
            html_text = self._fetch_html(path)
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404 and page > 1:
                return self._list_result([], page, 0)
            raise
        items, raw_count = self._parse_cards(html_text)
        return self._list_result(items, page, raw_count)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._list_result([], page, 0)
        if page > 1:
            path = ('/index.p'+'hp/vod/search/page/%s/wd/%s.html') % (
                page,
                quote(keyword, safe="")
            )
        else:
            path = ('/index.'+'php/vod/search.html?wd=') + quote(
                keyword,
                safe=""
            )
        try:
            html_text = self._fetch_html(path)
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404 and page > 1:
                return self._list_result([], page, 0)
            raise
        items, raw_count = self._parse_cards(html_text)
        return self._list_result(items, page, raw_count)

    def _summary_element(self, value):
        return _clean(value).replace("导演", "导·演").strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|专线直连|共\s*\d+\s*(集|部|首|期|个片段)|已解析汇聚",
            body
        ):
            return True
        if re.match(r"^导演[:：]", body):
            return True
        if "━" in body:
            return True
        return False

    def _build_summary(self, real_intro, structured):
        body = ""
        cleaned = self._summary_element(real_intro)
        if len(cleaned) > 300:
            cleaned = cleaned[:300]
        if cleaned and not self._summary_banned(cleaned):
            body = cleaned
        else:
            elements = []
            for part in structured:
                element = self._summary_element(part)
                if element:
                    elements.append(element)
            while elements:
                joined = " · ".join(elements)
                if not self._summary_banned(joined):
                    body = joined
                    break
                elements.pop()
        separator = ""
        for _ in range(28):
            separator += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            separator
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _player_data(self, html_text):
        match = re.search(
            r"player_aaaa=(\{.*?\})</script>",
            html_text,
            re.S
        )
        if not match:
            return None
        try:
            return json.loads(match.group(1))
        except Exception:
            return None

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        if not re.match(r"^\d+$", vod_id):
            raise ValueError("detail 缺少有效 vod_id: " + vod_id)
        try:
            html_text = self._fetch_html(self._play_path(vod_id))
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404:
                raise RuntimeError(
                    "视频不存在（站方返回 404）: " + vod_id
                )
            raise
        player = self._player_data(html_text)
        if not player:
            raise RuntimeError("站方详情数据异常（播放数据缺失）: " + vod_id)
        vod_data = player.get("vod_data") or {}
        title = _clean(vod_data.get("vod_name") or "")
        if not title:
            raise RuntimeError("站方详情数据异常（片名缺失）: " + vod_id)
        actors = []
        for part in re.split(r"[,，、]", str(vod_data.get(('vod_acto'+'r')) or "")):
            actor = _clean(part)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            if actor and actor not in actors:
                actors.append(actor)
        director = _clean(vod_data.get(('vod'+'_director')) or "")
        poster = ""
        real_intro = ""
        genres = []
        year = ""
        root = etree.HTML(html_text)
        if root is not None:
            poster_nodes = root.xpath(
                '//img[contains(@class, "countext-img")]/@src'
            )
            if poster_nodes:
                poster = _clean(poster_nodes[0]).replace("&amp;", "&")
                if not poster.startswith("http"):
                    poster = ""
            intro_nodes = root.xpath(
                '//div[contains(@class, "video-title")]//h1'
            )
            if intro_nodes:
                real_intro = _clean("".join(intro_nodes[0].itertext()))
            category_nodes = root.xpath(
                '//div[contains(@class, "video-countext-categories")]'
            )
            if category_nodes:
                category_text = _clean(
                    "".join(category_nodes[0].itertext())
                )
                year_match = re.search(
                    r"上映日期[:：]\s*(\d{4})",
                    category_text
                )
                if year_match:
                    year = year_match.group(1)
                links = category_nodes[0].xpath(
                    './/a[contains(@href, "/vod/type/id/")]'
                )
                for link in links:
                    genre = _clean("".join(link.itertext()))
                    if genre and genre not in genres:
                        genres.append(genre)
        if not genres:
            for part in re.split(
                r"[,，、\s]+",
                str(vod_data.get(("vod_c"+"lass")) or "")
            ):
                genre = _clean(part)
                if genre and genre not in genres:
                    genres.append(genre)
        related_items = []
        related_index = html_text.find("猜你喜欢")
        if related_index != -1:
            related_items, _raw_count = self._parse_cards(
                html_text[related_index:]
            )
        episodes = []
        main_name = title.replace("$", "_").replace("#", "_")
        episodes.append(main_name + "$" + vod_id)
        related_count = 0
        for item in related_items:
            if related_count >= 24:
                break
            if item["vod_id"] == vod_id:
                continue
            ep_name = item["vod_name"].replace("$", "_").replace("#", "_")
            episodes.append(ep_name + "$" + item["vod_id"])
            related_count += 1
        structured = [title]
        structured.extend(genres)
        structured.extend(actors)
        for item in related_items[:6]:
            structured.append(item["vod_name"])
        vod = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ('vod_'+'background'): poster,
            ('vod_ban'+'ner'): poster,
            ("vod_r"+"emarks"): _remarks(genres[0] if genres else ""),
            ('vod_ac'+'tor'): " ".join(actors),
            ("vod_dire"+"ctor"): director,
            ("v"+"od_content"): self._build_summary(real_intro, structured),
            ('v'+'od_play_from'): "正片",
            ('vo'+'d_play_url'): "#".join(episodes)
        }
        if genres:
            vod[("typ"+"e_name")] = genres[0]
        if year:
            vod["vod_year"] = year
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as error:
            return {"list": [], "msg": str(error)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        vod_id = str(id or "").strip()
        if not re.match(r"^\d+$", vod_id):
            raise ValueError("playerContent 缺少有效播放值: " + vod_id)
        play_path = self._play_path(vod_id)
        try:
            html_text = self._fetch_html(play_path)
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404:
                raise RuntimeError(
                    "视频不存在（站方返回 404）: " + vod_id
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                )
            raise
        player = self._player_data(html_text)
        if not player or not player.get("url"):
            raise RuntimeError("站方播放数据异常（播放地址缺失）: " + vod_id)
        play_url = str(player.get("url") or "")
        encrypt = player.get("encrypt")
        if encrypt == 2:
            try:
                decoded = base64.b64decode(play_url)
                play_url = unquote(decoded.decode("utf-8"))
            except Exception:
                raise RuntimeError(
                    "站方播放地址解析失败: " + vod_id
                )
        elif encrypt == 1:
            play_url = unquote(play_url)
        if not play_url.startswith("http"):
            raise RuntimeError("站方播放地址解析失败: " + vod_id)
        play_headers = {
            ("Us"+"er-Agent"): UA,
            "Referer": self.siteUrl + play_path,
            "Origin": self.siteUrl
        }
        path_part = play_url.split("?")[0].lower()
        if path_part.endswith((".m3u8", ".mp4")):
            return {
                "parse": 0,
                "url": play_url,
                "header": play_headers
            }
        separator = "&" if "?" in play_url else "?"
        return {
            "parse": 0,
            "url": play_url + separator + ("format=."+"m3u8"),
            "header": play_headers
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ('tex'+'t/plain; charset=utf-8'), ("Proxy no"+"t configured")]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
