# hqread影视 FongMi 爬虫 v1.0.0（Roman，2026-12-20）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import json
import re
from urllib.parse import quote

from lxml import etree

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


DEFAULT_HOST = ("http"+"s://reader.hqread.cc")
BRAND_NAME = "蝴蝶影视"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 8000
CATEGORY_PAGE_SIZE = 21
SEARCH_PAGE_SIZE = 12
CATEGORIES = [
    {
        "type_id": "1",
        ('type_n'+'ame'): "电影"
    },
    {
        "type_id": "2",
        ("type_nam"+"e"): "电视剧"
    },
    {
        "type_id": "3",
        ("t"+"ype_name"): "综艺"
    },
    {
        "type_id": "4",
        ('t'+'ype_name'): "动漫"
    },
    {
        "type_id": "5",
        ('ty'+'pe_name'): "体育"
    }
]
CID_OPTIONS = [
    {
        "n": "全部",
        "v": ""
    },
    {
        "n": "现代都市",
        "v": "127"
    },
    {
        "n": "古装仙侠",
        "v": "128"
    },
    {
        "n": "脑洞悬疑",
        "v": "129"
    },
    {
        "n": "穿越年代",
        "v": "126"
    },
    {
        "n": "言情总裁",
        "v": "131"
    },
    {
        "n": "重生民国",
        "v": "132"
    },
    {
        "n": "年代穿越",
        "v": "135"
    },
    {
        "n": "家庭篇",
        "v": "136"
    },
    {
        "n": "犯罪片",
        "v": "79"
    },
    {
        "n": "电影解说",
        "v": "119"
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    },
    {
        "n": "家庭片",
        "v": "117"
    },
    {
        "n": "预告片",
        "v": "101"
    },
    {
        "n": "伦理片",
        "v": "81"
    },
    {
        "n": "惊悚片",
        "v": "55"
    },
    {
        "n": "古装片",
        "v": "57"
    },
    {
        "n": "历史片",
        "v": "59"
    },
    {
        "n": "动作片",
        "v": "1"
    },
    {
        "n": "喜剧片",
        "v": "3"
    },
    {
        "n": "爱情片",
        "v": "5"
    },
    {
        "n": "科幻片",
        "v": "7"
    },
    {
        "n": "恐怖片",
        "v": "9"
    },
    {
        "n": "剧情片",
        "v": "11"
    },
    {
        "n": "战争片",
        "v": "13"
    },
    {
        "n": "悬疑片",
        "v": "15"
    },
    {
        "n": "纪录片",
        "v": "17"
    },
    {
        "n": "反转爽剧",
        "v": "130"
    },
    {
        "n": "AI漫剧",
        "v": "118"
    },
    {
        "n": "短片",
        "v": "107"
    },
    {
        "n": "擦边短剧",
        "v": "137"
    },
    {
        "n": "记录片",
        "v": "67"
    },
    {
        "n": "短剧",
        "v": "61"
    },
    {
        "n": "国产剧",
        "v": "19"
    },
    {
        "n": "香港剧",
        "v": "21"
    },
    {
        "n": "台湾剧",
        "v": "23"
    },
    {
        "n": "日本剧",
        "v": "25"
    },
    {
        "n": "韩国剧",
        "v": "27"
    },
    {
        "n": "欧美剧",
        "v": "29"
    },
    {
        "n": "泰国剧",
        "v": "31"
    },
    {
        "n": "海外剧",
        "v": "33"
    },
    {
        "n": "综艺",
        "v": "83"
    },
    {
        "n": "大陆综艺",
        "v": "35"
    },
    {
        "n": "港台综艺",
        "v": "37"
    },
    {
        "n": "日韩综艺",
        "v": "39"
    },
    {
        "n": "欧美综艺",
        "v": "41"
    },
    {
        "n": "日韩动漫",
        "v": "75"
    },
    {
        "n": "里番动漫",
        "v": "77"
    },
    {
        "n": "海外动漫",
        "v": "133"
    },
    {
        "n": "港台动漫",
        "v": "93"
    },
    {
        "n": "中国动漫",
        "v": "124"
    },
    {
        "n": "动漫",
        "v": "121"
    },
    {
        "n": "动画片",
        "v": "63"
    },
    {
        "n": "国产动漫",
        "v": "43"
    },
    {
        "n": "日本动漫",
        "v": "45"
    },
    {
        "n": "欧美动漫",
        "v": "47"
    },
    {
        "n": "动漫电影",
        "v": "49"
    },
    {
        "n": "网球",
        "v": "125"
    },
    {
        "n": "NBA",
        "v": "105"
    },
    {
        "n": "台球",
        "v": "103"
    },
    {
        "n": "篮球",
        "v": "99"
    },
    {
        "n": "足球",
        "v": "97"
    },
    {
        "n": "其他赛事",
        "v": "134"
    },
]
AREA_OPTIONS = [
    {
        "n": "全部",
        "v": ""
    },
    {
        "n": "中国大陆",
        "v": "中国大陆"
    },
    {
        "n": "美国",
        "v": "美国"
    },
    {
        "n": "日本",
        "v": "日本"
    },
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    {
        "n": "韩国",
        "v": "韩国"
    },
    {
        "n": "中国香港",
        "v": "中国香港"
    },
    {
        "n": "英国",
        "v": "英国"
    },
    {
        "n": "泰国",
        "v": "泰国"
    },
    {
        "n": "法国",
        "v": "法国"
    },
    {
        "n": "中国台湾",
        "v": "中国台湾"
    },
    {
        "n": "印度",
        "v": "印度"
    },
    {
        "n": "西班牙",
        "v": "西班牙"
    },
    {
        "n": "加拿大",
        "v": "加拿大"
    },
    {
        "n": "德国",
        "v": "德国"
    },
    {
        "n": "意大利",
        "v": "意大利"
    },
    {
        "n": "澳大利亚",
        "v": "澳大利亚"
    },
    {
        "n": "俄罗斯",
        "v": "俄罗斯"
    },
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


def _ep_name(value):
    text = _clean(value)
    text = text.replace("$", "_")
    text = text.replace("#", "_")
    return text


def _year_options():
    options = [
        {
            "n": "全部",
            "v": ""
        }
    ]
    for year in range(0X7EA, 0X7DF, -1):
        options.append({
            "n": "%s年" % year,
            "v": str(year)
        })
    return options


def _filter_groups():
    return [
        {
            "key": "cid",
            "name": "题材",
            "init": "",
            "value": CID_OPTIONS
        },
        {
            "key": "area",
            "name": "地区",
            "init": "",
            "value": AREA_OPTIONS
        },
        {
            "key": "year",
            "name": "年份",
            "init": "",
            "value": _year_options()
        },
        {
            "key": "finish",
            "name": "状态",
            "init": "",
            "value": [
                {
                    "n": "全部",
                    "v": ""
                },
                {
                    "n": "连载",
                    "v": "1"
                },
                {
                    "n": "完结",
                    "v": "2"
                }
            ]
        },
        {
            "key": "order",
            "name": "排序",
            "init": "",
            "value": [
                {
                    "n": "默认",
                    "v": ""
                },
                {
                    "n": "最热",
                    "v": "hits"
                },
                {
                    "n": "最新",
                    "v": "addtime"
                },
                {
                    "n": "评分",
                    "v": "score"
                }
            ]
        }
    ]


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
        low = str(url or "").lower()
        if ".m3u8" in low:
            return True
        path = low.split("?")[0]
        return path.endswith(
            (".mp4", ".mkv", ".flv", ".ts", ".mpd")
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _headers(self, referer):
        return {
            ("Us"+"er-Agent"): UA,
            "Accept": ("text/htm"+"l,application/xhtml+xml,application/xml;q=0.9"),
            ('Acc'+'ept-Language'): ("zh-CN,zh"+";q=0.9,en;q=0.8"),
            "Referer": referer or (self.siteUrl + "/video")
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
        raise RuntimeError(
            "站方请求失败: %s (%s)" % (url, last_error)
        )

    def _fetch_html(self, path, referer=""):
        url = path if path.startswith("http") else self.siteUrl + path
        resp = self._req(url, referer)
        code = resp.get("code") or 0
        if code == 404:
            error = RuntimeError("站方返回 404: " + url)
            error.status = 404
            raise error
        if code < 200 or code >= 400:
            raise RuntimeError(
                "站方请求失败 HTTP %s: %s" % (code, url)
            )
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        return content

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            page = 1
        return page

    def _card(self, vod_id, title, poster, note):
        return {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": poster,
            ('vod_rema'+'rks'): _remarks(note),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }

    def _parse_cards(self, html_text):
        items = []
        raw_count = 0
        if not html_text:
            return items, raw_count
        root = etree.HTML(html_text)
        if root is None:
            return items, raw_count
        seen = set()
        anchors = root.xpath(
            '//a[contains(concat(" ", '
            'normalize-space(@class), " "), " vcard ")]'
        )
        for anchor in anchors:
            href = str(anchor.get("href") or "")
            match = re.search(r"/video/(\d+)\.html", href)
            if not match:
                continue
            raw_count += 1
            vod_id = match.group(1)
            if vod_id in seen:
                continue
            title = ""
            name_nodes = anchor.xpath(
                './/div[contains(@class, "vcard__name")]'
            )
            if name_nodes:
                title = _clean("".join(name_nodes[0].itertext()))
            if not title:
                continue
            seen.add(vod_id)
            note = ""
            note_nodes = anchor.xpath(
                './/span[contains(@class, "vcard__remarks")]'
            )
            if note_nodes:
                note = _clean("".join(note_nodes[0].itertext()))
            poster = _clean(
                anchor.get("data-src") or ""
            ).replace("&amp;", "&")
            if not poster:
                img_nodes = anchor.xpath(('.//img['+'@data-src]'))
                if img_nodes:
                    poster = _clean(
                        img_nodes[0].get("data-src") or ""
                    ).replace("&amp;", "&")
            if not poster.startswith("http"):
                poster = ""
            items.append(
                self._card(vod_id, title, poster, note)
            )
        return items, raw_count

    def _paged(self, items, raw_count, page, limit):
        if not raw_count:
            return {
                "list": [],
                "page": page,
                ('pagecoun'+'t'): 1,
                "limit": limit,
                "total": 0
            }
        if raw_count >= limit:
            total = page * limit
            pagecount = page + 1
        else:
            total = (page - 1) * limit + len(items)
            pagecount = page
        return {
            "list": items,
            "page": page,
            ('pag'+'ecount'): pagecount,
            "limit": limit,
            "total": total
        }

    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category["type_id"],
                ("type_"+"name"): category[('type'+'_name')]
            })
        result = {"class": classes}
        if filter:
            filters = {}
            for category in CATEGORIES:
                filters[category["type_id"]] = _filter_groups()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        html_text = self._fetch_html("/video")
        items, _raw_count = self._parse_cards(html_text)
        if not items:
            raise RuntimeError("站方首页未解析到影片卡片")
        return {"list": items[:24]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        category_id = str(tid or "").strip()
        found = None
        for category in CATEGORIES:
            if category["type_id"] == category_id:
                found = category
        if found is None:
            raise RuntimeError("未知分类: " + category_id)
        filters = extend if isinstance(extend, dict) else {}
        path = ('/video/'+'category/tid/') + category_id
        for key in ("cid", "area", "year", "finish", "order"):
            value = str(filters.get(key) or "").strip()
            if value:
                path += "/%s/%s" % (key, quote(value, safe=""))
        if page > 1:
            path += "/page/%s" % page
        html_text = self._fetch_html(path)
        items, raw_count = self._parse_cards(html_text)
        return self._paged(
            items,
            raw_count,
            page,
            CATEGORY_PAGE_SIZE
        )

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return {
                "list": [],
                "page": page,
                ("pagec"+"ount"): 1,
                "limit": SEARCH_PAGE_SIZE,
                "total": 0
            }
        if page > 1:
            path = ('/video'+'/search/%s/%s') % (
                quote(keyword, safe=""),
                page
            )
        else:
            path = ("/video/s"+"earch?key=") + quote(keyword, safe="")
        html_text = self._fetch_html(path)
        items, raw_count = self._parse_cards(html_text)
        return self._paged(
            items,
            raw_count,
            page,
            SEARCH_PAGE_SIZE
        )

    def _summary_element(self, value):
        return _clean(value).replace("导演", "导·演").strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|专线直连"
            r"|共\s*\d+\s*(集|部|首|期|个片段)|已解析汇聚",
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

    def _parse_sources(self, root, vod_id):
        line_names = {}
        line_order = []
        line_nodes = root.xpath(
            '//button[contains(@class, "vd-line")][@data-line]'
        )
        for node in line_nodes:
            line_id = str(node.get(("d"+"ata-line")) or "").strip()
            if not line_id:
                continue
            if line_id not in line_names:
                line_order.append(line_id)
            line_names[line_id] = _clean("".join(node.itertext()))
        episodes_by_line = {}
        ep_nodes = root.xpath(
            '//a[contains(@class, "vd-ep")][@data-line]'
        )
        for node in ep_nodes:
            href = str(node.get("href") or "")
            match = re.search(
                r"/video/play/\d+/(\d+)/(\d+)\.html",
                href
            )
            if not match:
                continue
            line_id = match.group(1)
            ep_id = match.group(2)
            if line_id not in episodes_by_line:
                episodes_by_line[line_id] = []
                if line_id not in line_names:
                    line_order.append(line_id)
                    line_names[line_id] = ""
            name = _ep_name("".join(node.itertext()))
            if not name:
                name = "第%s集" % ep_id
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            episodes_by_line[line_id].append({
                "name": name,
                "value": "%s_%s_%s" % (vod_id, line_id, ep_id)
            })
        sources = []
        for line_id in line_order:
            episodes = episodes_by_line.get(line_id) or []
            if not episodes:
                continue
            line_name = line_names.get(line_id) or ""
            if not line_name:
                line_name = "线路" + line_id
            sources.append({
                "name": _ep_name(line_name),
                "episodes": episodes
            })
        return sources

    def _meta_value(self, root, label):
        key_nodes = root.xpath(
            '//span[contains(@class, "vd-meta__k")]'
        )
        for node in key_nodes:
            if _clean("".join(node.itertext())) != label:
                continue
            parent = node.getparent()
            if parent is None:
                continue
            value_nodes = parent.xpath(
                './/span[contains(@class, "vd-meta__v")]'
            )
            if value_nodes:
                return _clean("".join(value_nodes[0].itertext()))
        return ""

    def _people(self, root, label):
        raw = self._meta_value(root, label)
        people = []
        for part in re.split(r"[,，、/]", raw):
            name = _clean(part)
            if name and name != "暂无" and name not in people:
                people.append(name)
        return people

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        if not re.match(r"^\d+$", vod_id):
            raise ValueError(
                "detail 缺少有效 vod_id: " + vod_id
            )
        detail_path = ('/'+'video/%s.html') % vod_id
        try:
            html_text = self._fetch_html(detail_path)
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404:
                raise RuntimeError(
                    "视频不存在（站方返回 404）: " + vod_id
                )
            raise
        root = etree.HTML(html_text)
        if root is None:
            raise RuntimeError(
                "站方详情数据异常（页面为空）: " + vod_id
            )
        title = ""
        title_nodes = root.xpath(
            '//h1[contains(@class, "vd-hero__title")]'
        )
        if title_nodes:
            title = _clean("".join(title_nodes[0].itertext()))
        sources = self._parse_sources(root, vod_id)
        if not title and not sources:
            raise RuntimeError(
                "站方详情数据异常（标题与播放标识皆空）: "
                + vod_id
            )
        if not title:
            raise RuntimeError(
                "站方详情数据异常（标题缺失）: " + vod_id
            )
        poster = ""
        poster_nodes = root.xpath(
            '//div[contains(@class, "vd-hero__cover")]//img[@src]'
        )
        if poster_nodes:
            poster = _clean(
                poster_nodes[0].get("src") or ""
            ).replace("&amp;", "&")
        if not poster.startswith("http"):
            poster = ""
        remark = ""
        year = ""
        area = ""
        remark_nodes = root.xpath(
            '//p[contains(@class, "vd-hero__remarks")]'
        )
        if remark_nodes:
            remark_text = _clean(
                "".join(remark_nodes[0].itertext())
            )
            for part in remark_text.split("·"):
                part = part.strip()
                if not part:
                    continue
                if re.match(r"^\d{4}$", part) and not year:
                    year = part
                elif not remark:
                    remark = part
                elif not area:
                    area = part
        actors = self._people(root, "主演")
        directors = self._people(root, "导演")
        intro = ""
        intro_nodes = root.xpath(
            '//p[contains(@class, "vd-desc")]'
        )
        if intro_nodes:
            intro = _clean("".join(intro_nodes[0].itertext()))
        related_items = []
        related_index = html_text.find("猜你喜欢")
        if related_index != -1:
            related_items, _raw_count = self._parse_cards(
                html_text[related_index:]
            )
        related_episodes = []
        for item in related_items:
            if len(related_episodes) >= 24:
                break
            if item["vod_id"] == vod_id:
                continue
            related_episodes.append({
                "name": _ep_name(item["vod_name"]),
                "value": item["vod_id"]
            })
        max_episodes = 0
        for source in sources:
            if len(source["episodes"]) > max_episodes:
                max_episodes = len(source["episodes"])
        is_single = max_episodes <= 1
        if related_episodes and sources:
            if is_single:
                sources[0]["episodes"][0]["name"] = _ep_name(title)
                for episode in related_episodes:
                    sources[0]["episodes"].append(episode)
            else:
                sources.append({
                    "name": "相关推荐",
                    "episodes": related_episodes
                })
        elif related_episodes and not sources:
            sources.append({
                "name": "相关推荐",
                "episodes": related_episodes
            })
        if not sources:
            sources.append({
                "name": "正片",
                "episodes": [{
                    "name": _ep_name(title),
                    "value": "notice_" + vod_id
                }]
            })
        play_from = []
        play_url = []
        for source in sources:
            play_from.append(source["name"])
            parts = []
            for episode in source["episodes"]:
                parts.append(
                    "%s$%s" % (episode["name"], episode["value"])
                )
            play_url.append("#".join(parts))
        structured = [title]
        if area:
            structured.append(area)
        if remark:
            structured.append(remark)
        vod = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ('vo'+'d_background'): poster,
            ("vod"+"_banner"): poster,
            ("vo"+"d_remarks"): _remarks(remark),
            ("vod_acto"+"r"): " ".join(actors),
            ('vod'+'_director'): " ".join(directors),
            ("vod_cont"+"ent"): self._build_summary(
                intro,
                structured
            ),
            ('vod_play'+'_from'): "$$$".join(play_from),
            ('vod_pla'+'y_url'): "$$$".join(play_url)
        }
        if year:
            vod["vod_year"] = year
        if area:
            vod["vod_area"] = area
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [
                self._detail(video_id) for video_id in ids
            ]
        except Exception as error:
            return {"list": [], "msg": str(error)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _play_page(self, vod_id, line_id, ep_id):
        play_path = ('/video/p'+'lay/%s/%s/%s.html') % (
            vod_id,
            line_id,
            ep_id
        )
        try:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            html_text = self._fetch_html(play_path)
        except RuntimeError as error:
            if getattr(error, "status", 0) == 404:
                raise RuntimeError(
                    "视频不存在（站方返回 404）: " + vod_id
                )
            raise
        match = re.search(r'data-url="([^"]+)"', html_text)
        play_url = ""
        if match:
            play_url = _clean(match.group(1)).replace(
                "&amp;",
                "&"
            )
        if not play_url.startswith("http"):
            raise RuntimeError(
                "站方播放数据异常（播放地址缺失）: " + vod_id
            )
        play_headers = {
            ('Use'+'r-Agent'): UA,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        path_part = play_url.split("?")[0].lower()
        has_media_suffix = path_part.endswith(
            (".m3u8", ".mp4", ".mkv", ".flv", ".ts", ".mpd")
        )
        if has_media_suffix:
            return {
                "parse": 0,
                "url": play_url,
                "header": play_headers
            }
        separator = "&" if "?" in play_url else "?"
        return {
            "parse": 0,
            "url": play_url + separator + ("forma"+"t=.m3u8"),
            "header": play_headers
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if value.startswith("notice_"):
            return {
                "parse": 0,
                "url": "",
                "msg": "站方暂无播放线路，请稍后再试"
            }
        match = re.match(r"^(\d+)_(\d+)_(\d+)$", value)
        if match:
            return self._play_page(
                match.group(1),
                match.group(2),
                match.group(3)
            )
        if re.match(r"^\d+$", value):
            detail = self._detail(value)
            vod = detail["list"][0]
            first_line = vod[('vod_'+'play_url')].split("$$$")[0]
            first_episode = first_line.split("#")[0]
            first_value = first_episode.split("$", 1)[-1]
            first_match = re.match(
                r"^(\d+)_(\d+)_(\d+)$",
                first_value
            )
            if not first_match:
                raise RuntimeError(
                    "站方详情数据异常（无播放线路）: " + value
                )
            return self._play_page(
                first_match.group(1),
                first_match.group(2),
                first_match.group(3)
            )
        raise ValueError(
            "playerContent 缺少有效播放值: " + value
        )

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, ('text/pl'+'ain; charset=utf-8'), ("Proxy"+" not configured")]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
