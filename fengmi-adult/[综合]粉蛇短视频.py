# 粉蛇短视频18 FongMi 蜘蛛 v1.0.0（Kavi，2026-12-24）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import html
import json
import re

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider(object):
        pass


DEFAULT_HOST = ("http"+"s://pinksnake.cc")
SITE_NAME = "粉蛇短视频"
UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
PAGE_SIZE = 20
TIMEOUT_MS = 0x1f40
POSTER_RATIO = 1.78
PLAY_FROM = "蝴蝶专线"
RELATED_FROM = "同类连播"

CATEGORIES = [
    {
        "type_id": ("recommen"+"d"),
        ("t"+"ype_name"): "推荐",
    },
    {
        "type_id": ('7'+'7aed18c-7c2f-42aa-aaf9-323bf41e6fb2:57'),
        ('ty'+'pe_name'): "AI短剧",
    },
    {
        "type_id": ("1ae"+"66c5e-fdc6-42ff-b7b3-22c485849b46:33"),
        ("ty"+"pe_name"): "主播直播",
    },
    {
        "type_id": ("1ae66c5e"+"-fdc6-42ff-b7b3-22c485849b46:44"),
        ('typ'+'e_name'): "AI剧情",
    },
    {
        "type_id": ("1ae66c5e"+"-fdc6-42ff-b7b3-22c485849b46:39"),
        ('type_nam'+'e'): "传媒剧情",
    },
    {
        "type_id": ('20e0194'+'a-ecf3-4a17-9511-4c2e7495047a:134'),
        ('type_nam'+'e'): "AI短剧·2",
    },
    {
        "type_id": ('20e'+'0194a-ecf3-4a17-9511-4c2e7495047a:133'),
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        ("type_"+"name"): "AI漫剧",
    },
    {
        "type_id": ('1ae6'+'6c5e-fdc6-42ff-b7b3-22c485849b46:17'),
        ('type_na'+'me'): "AV解说",
    },
    {
        "type_id": ("1ae66"+"c5e-fdc6-42ff-b7b3-22c485849b46:25"),
        ('type_n'+'ame'): "韩国主播",
    },
    {
        "type_id": ("3f02f990"+"-cd93-4078-8fac-d7c89c4686aa:31"),
        ("t"+"ype_name"): "网红主播",
    },
    {
        "type_id": ('7'+'7aed18c-7c2f-42aa-aaf9-323bf41e6fb2:20'),
        ('ty'+'pe_name'): "国产自拍",
    },
    {
        "type_id": ("ead"+"582c7-1c47-4739-b0e9-87541cce6bcb:92"),
        ("ty"+"pe_name"): "SM调教",
    },
    {
        "type_id": ("ead582c7"+"-1c47-4739-b0e9-87541cce6bcb:81"),
        ('typ'+'e_name'): "酒店探花",
    },
    {
        "type_id": ("ead582c7"+"-1c47-4739-b0e9-87541cce6bcb:96"),
        ('type_nam'+'e'): "撸管必看",
    },
    {
        "type_id": ('bb787a7'+'a-0cd2-4f2f-8e30-fd3b2693c1cc:12'),
        ('type_nam'+'e'): "小众调教",
    },
    {
        "type_id": ('ead'+'582c7-1c47-4739-b0e9-87541cce6bcb:55'),
        ("type_"+"name"): "国产主播",
    },
    {
        "type_id": ('ead5'+'82c7-1c47-4739-b0e9-87541cce6bcb:82'),
        ('type_na'+'me'): "直播裸聊",
    },
]


def _page_number(pg):
    page = 1
    try:
        page = int(pg)
    except Exception:
        page = 1
    if page < 1:
        page = 1
    return page


def _text(value):
    raw = str(value or "")
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    unescaped = html.unescape(no_tags)
    collapsed = re.sub(r"\s+", " ", unescaped)
    result = collapsed.strip()
    return result


def _episode_name(value):
    text = _text(value)
    text = text.replace("$", " ")
    text = text.replace("#", " ")
    collapsed = re.sub(r"\s+", " ", text)
    result = collapsed.strip()
    return result


def _purify_body(value):
    text = _text(value)
    text = text.replace("导演", "")
    text = text.replace("━", "")
    text = re.sub(r"共\s*\d+\s*集", "", text)
    collapsed = re.sub(r"\s+", " ", text)
    result = collapsed.strip()
    return result


def _empty_page(page):
    return {
        "list": [],
        "page": page,
        ("pagec"+"ount"): 1,
        "limit": PAGE_SIZE,
        "total": 0,
    }


def _page_result(cards, page, has_more):
    if not cards and not has_more:
        return _empty_page(page)
    pagecount = page
    if has_more:
        pagecount = page + 1
    return {
        "list": cards,
        "page": page,
        ('pageco'+'unt'): pagecount,
        "limit": PAGE_SIZE,
        "total": len(cards),
    }


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.options = {}
        self.extend = ""
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host_raw = options.get("host") or options.get("web_url") or ""
            host_text = str(host_raw)
            host = host_text.strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
        self.options = options
        return None

    def isVideoFormat(self, url):
        raw = str(url or "")
        low = raw.lower()
        if ".m3u8" in low:
            return True
        if ".mp4" in low:
            return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _headers(self):
        return {
            ("User-Age"+"nt"): UA,
            "Referer": self.siteUrl + ("/"+"watch.html"),
            "Accept": ('a'+'pplication/json'),
        }

    def _api(self, page, random_flag, category, query, start, shuffle):
        key_parts = [
            "api",
            self.siteUrl,
            str(page),
            str(random_flag),
            str(category or ""),
            str(query or ""),
            str(start or ""),
            str(shuffle or ""),
        ]
        cache_key = ":".join(key_parts)
        site_url = self.siteUrl
        headers = self._headers()

        def load():
            url = site_url + ('/a'+'pi/videos')
            params = {
                "page": str(page),
                "random": str(random_flag),
                "shuffle": str(shuffle or ""),
                "category": str(category or ""),
                "q": str(query or ""),
                "start": str(start or ""),
            }
            options = {
                "params": params,
                "headers": headers,
                "timeout": TIMEOUT_MS,
            }
            response = self.net.req(url, options)
            if response.get("error"):
                raise RuntimeError(str(response["error"]))
            code = response.get("code") or 0
            if code < 200 or code >= 300:
                raise RuntimeError("站方请求失败 HTTP %s" % code)
            content = response.get("content") or ""
            if isinstance(content, bytes):
                content = content.decode("utf-8", "replace")
            data = json.loads(content)
            if not isinstance(data, dict):
                raise RuntimeError("站方响应不是预期 JSON")
            if not isinstance(data.get("items"), list):
                raise RuntimeError("站方响应缺少 items")
            return data

        cache_options = {
            "ttl": 0XEA60,
            "stale": False,
        }
        return self.net.cached(cache_key, cache_options, load)

    def _poster_url(self, poster):
        raw = str(poster or "")
        value = raw.strip()
        if not value:
            return ""
        if value.startswith("//"):
            return "https:" + value
        if value.startswith("/"):
            return self.siteUrl + value
        return value

    def _remarks(self, item):
        episodes = item.get("episodes") or []
        if len(episodes) > 1:
            return "蝴蝶影视 · %d集" % len(episodes)
        category_name = _text(item.get("category"))
        if category_name:
            return "蝴蝶影视 | " + category_name
        return "蝴蝶影视"

    def _cards(self, raw_items):
        cards = []
        seen = {}
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            if str(item.get("source") or "") == "dplayer":
                continue
            vid_raw = str(item.get("id") or "")
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            vid = vid_raw.strip()
            title = _text(item.get("title"))
            if not vid or not title:
                continue
            if vid in seen:
                continue
            seen[vid] = True
            card = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._poster_url(item.get("poster")),
                ("vod"+"_remarks"): self._remarks(item),
                "style": {
                    "type": "rect",
                    "ratio": POSTER_RATIO,
                },
            }
            cards.append(card)
        return cards

    def homeContent(self, filter):
        classes = []
        for entry in CATEGORIES:
            classes.append(dict(entry))
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        data = self._api(1, "1", "", "", "", "")
        cards = self._cards(data.get("items") or [])
        return {
            "list": cards,
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = _page_number(pg)
        tid_raw = str(tid or "")
        category_id = tid_raw.strip()
        if not category_id:
            category_id = ('recommen'+'d')
        if category_id == ("recom"+"mend"):
            shuffle = ""
            if page > 1:
                first = self._api(1, "1", "", "", "", "")
                shuffle_raw = str(first.get("shuffle") or "")
                shuffle = shuffle_raw.strip()
            data = self._api(page, "1", "", "", "", shuffle)
        else:
            data = self._api(page, "0", category_id, "", "", "")
        cards = self._cards(data.get("items") or [])
        has_more = bool(data.get("hasMore"))
        return _page_result(cards, page, has_more)

    def searchContent(self, key, quick, pg="1"):
        page = _page_number(pg)
        key_raw = str(key or "")
        keyword = key_raw.strip()
        if not keyword:
            return _empty_page(page)
        data = self._api(page, "0", "", keyword, "", "")
        cards = self._cards(data.get("items") or [])
        has_more = bool(data.get("hasMore"))
        return _page_result(cards, page, has_more)

    def _brand_content(self, lines):
        block = []
        block.append("🦋 蝴蝶影视交流群: @tvshare23")
        block.append("当前主站: " + self.siteUrl)
        block.append("━" * 28)
        block.extend(lines)
        return "\n".join(block)

    def _related(self, item):
        category_id_raw = str(item.get(("cate"+"goryId")) or "")
        category_id = category_id_raw.strip()
        try:
            data = self._api(1, "1", category_id, "", "", "")
        except Exception:
            return []
        episodes = []
        seen = {}
        self_id_raw = str(item.get("id") or "")
        seen[self_id_raw.strip()] = True
        names = []
        for raw_item in data.get("items") or []:
            if not isinstance(raw_item, dict):
                continue
            if str(raw_item.get("source") or "") == "dplayer":
                continue
            vid_raw = str(raw_item.get("id") or "")
            vid = vid_raw.strip()
            if not vid or vid in seen:
                continue
            src_raw = str(raw_item.get("src") or "")
            src = src_raw.strip()
            if not src.startswith("http"):
                continue
            if ("m3u8.h"+"ahacdnp.com") in src:
                continue
            name = _episode_name(raw_item.get("title"))
            if not name:
                continue
            seen[vid] = True
            episodes.append(name + "$" + src)
            names.append(_text(raw_item.get("title")))
            if len(episodes) >= 12:
                break
        return episodes, names

    def _detail(self, video_id):
        raw_text = str(video_id or "")
        vid = raw_text.strip()
        if not vid:
            return {
                "list": [],
                "msg": "缺少影片 ID",
            }
        if not vid.startswith("library:"):
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        data = self._api(1, "1", "", "", vid, "")
        item = None
        for raw_item in data.get("items") or []:
            if not isinstance(raw_item, dict):
                continue
            item_id_raw = str(raw_item.get("id") or "")
            if item_id_raw.strip() == vid:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                item = raw_item
                break
        if item is None:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        if str(item.get("source") or "") == "dplayer":
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        src_raw = str(item.get("src") or "")
        src = src_raw.strip()
        if ("m3u8.h"+"ahacdnp.com") in src:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        title = _text(item.get("title"))
        if not title:
            raise RuntimeError("站方详情缺少标题")
        category_name = _text(item.get("category"))
        episode_list = item.get("episodes") or []
        main_episodes = []
        if len(episode_list) > 1:
            index = 0
            for episode in episode_list:
                index = index + 1
                if not isinstance(episode, dict):
                    continue
                ep_src_raw = str(episode.get("src") or "")
                ep_src = ep_src_raw.strip()
                if not ep_src.startswith("http"):
                    continue
                if ("m3"+"u8.hahacdnp.com") in ep_src:
                    continue
                ep_name = _episode_name(episode.get("title"))
                if not ep_name:
                    ep_name = "第%d集" % index
                main_episodes.append(ep_name + "$" + ep_src)
        if not main_episodes:
            if not src.startswith("http"):
                return {
                    "list": [],
                    "msg": "未找到该影片",
                }
            main_episodes.append("正片$" + src)
        related_episodes = []
        related_names = []
        related_result = self._related(item)
        if related_result:
            related_episodes = related_result[0]
            related_names = related_result[1]
        description = _purify_body(item.get(("descr"+"iption")))
        lines = []
        if description and description != title:
            lines.append(description)
        else:
            lines.append("标题：" + title)
            if category_name:
                lines.append("分类：" + category_name)
            lines.append("片源：" + SITE_NAME)
            lines.append("编号：" + vid)
            if related_names:
                lines.append("相关推荐：")
                index = 0
                for name in related_names[:6]:
                    index = index + 1
                    lines.append(str(index) + ". " + name)
        poster = self._poster_url(item.get("poster"))
        play_from = PLAY_FROM
        play_url = "#".join(main_episodes)
        if related_episodes:
            play_from = PLAY_FROM + "$$$" + RELATED_FROM
            play_url = play_url + "$$$" + "#".join(related_episodes)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod_"+"background"): poster,
            ('v'+'od_banner'): poster,
            ("vod_ac"+"tor"): self.brandActor,
            ("vod_"+"director"): self.brandDirector,
            ('vo'+'d_remarks'): self._remarks(item),
            ('vod_cont'+'ent'): self._brand_content(lines),
            ("vod_pla"+"y_from"): play_from,
            ('v'+'od_play_url'): play_url,
        }
        if category_name:
            vod[('t'+'ype_name')] = category_name
        return {
            "list": [
                vod,
            ],
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        responses = []
        for video_id in ids:
            response = self._detail(video_id)
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片",
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        result["list"] = merged
        return result

    def _play_headers(self):
        return {
            ('User-Ag'+'ent'): UA,
            "Referer": self.siteUrl + ("/wa"+"tch.html"),
            "Origin": self.siteUrl,
        }

    def playerContent(self, flag, id, vipFlags=None):
        if vipFlags is None:
            vipFlags = []
        pid_raw = str(id or "")
        pid = pid_raw.strip()
        if not pid.startswith("http"):
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        if ('m3u8.hah'+'acdnp.com') in pid:
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        return {
            "parse": 0,
            "url": pid,
            "header": self._play_headers(),
        }

    def action(self, action):
        return {
            "msg": "ok",
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            ("text/"+"plain"),
            b"",
            {},
        ]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
