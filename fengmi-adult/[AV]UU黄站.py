# UU黄站 FongMi 蜘蛛 v1.1.1（Kavi，2026-12-01）
import gzip
import html
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider(object):
        pass


DEFAULT_HOST = "https://www.uuhz1.buzz"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
PAGE_SIZE = 20
TIMEOUT_MS = 8000
POSTER_RATIO = 1.78
PLAY_FROM = "默认线路"


CATEGORIES = [
    {
        "type_id": "6",
        "type_name": "国产大制作",
    },
    {
        "type_id": "7",
        "type_name": "偷拍自拍",
    },
    {
        "type_id": "8",
        "type_name": "网曝黑料",
    },
    {
        "type_id": "9",
        "type_name": "热门大瓜",
    },
    {
        "type_id": "10",
        "type_name": "探花精选",
    },
    {
        "type_id": "11",
        "type_name": "自拍偷拍",
    },
    {
        "type_id": "12",
        "type_name": "家庭乱伦",
    },
    {
        "type_id": "13",
        "type_name": "日韩精品",
    },
    {
        "type_id": "14",
        "type_name": "日韩无码",
    },
    {
        "type_id": "15",
        "type_name": "中文字幕",
    },
    {
        "type_id": "16",
        "type_name": "强奸乱伦",
    },
    {
        "type_id": "20",
        "type_name": "国产传媒",
    },
    {
        "type_id": "21",
        "type_name": "制服诱惑",
    },
    {
        "type_id": "22",
        "type_name": "女优明星",
    },
    {
        "type_id": "23",
        "type_name": "巨乳尤物",
    },
    {
        "type_id": "24",
        "type_name": "教师学生",
    },
    {
        "type_id": "25",
        "type_name": "欧美精品",
    },
    {
        "type_id": "26",
        "type_name": "国产主播",
    },
    {
        "type_id": "27",
        "type_name": "AI换脸",
    },
    {
        "type_id": "28",
        "type_name": "乱伦毁三观",
    },
    {
        "type_id": "29",
        "type_name": "探花约炮",
    },
    {
        "type_id": "30",
        "type_name": "反差母狗",
    },
    {
        "type_id": "31",
        "type_name": "成人动漫",
    },
    {
        "type_id": "32",
        "type_name": "百合女同",
    },
    {
        "type_id": "42",
        "type_name": "探花嫖妓",
    },
    {
        "type_id": "43",
        "type_name": "国产人妻",
    },
    {
        "type_id": "44",
        "type_name": "AI短剧",
    },
    {
        "type_id": "45",
        "type_name": "国产SM",
    },
    {
        "type_id": "46",
        "type_name": "国产丝袜",
    },
    {
        "type_id": "47",
        "type_name": "国产乱伦",
    },
    {
        "type_id": "48",
        "type_name": "真实偷拍",
    },
    {
        "type_id": "49",
        "type_name": "国产精品",
    },
]


RETRY_CODES = [
    451,
    403,
    429,
]


VIDEO_SUFFIXES = [
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".avi",
    ".ts",
    ".mpd",
]


PROXY_NOT_FOUND = [
    404,
    "text/plain; charset=utf-8",
    "Proxy not configured",
]


def _empty_result():
    return {
        "code": 0,
        "text": "",
        "bytes": b"",
        "err": "",
        "final_url": "",
    }


def _empty_page(page):
    return {
        "list": [],
        "page": page,
        "pagecount": 1,
        "limit": PAGE_SIZE,
        "total": 0,
    }


def _page_result(items, page):
    count = len(items)
    if count == 0:
        return _empty_page(page)
    if count >= PAGE_SIZE:
        return {
            "list": items,
            "page": page,
            "pagecount": page + 1,
            "limit": PAGE_SIZE,
            "total": page * PAGE_SIZE + 100,
        }
    return {
        "list": items,
        "page": page,
        "pagecount": page,
        "limit": PAGE_SIZE,
        "total": (page - 1) * PAGE_SIZE + count,
    }


def _clean_episode_name(name):
    text = str(name or "")
    text = text.replace("$", "")
    text = text.replace("#", "")
    return text.strip()


def _brand_content(lines, site_url):
    block = []
    block.append("UU黄站官方交流群：@channel")
    block.append("导演：影视")
    block.append("当前主站：" + site_url)
    block.append("━" * 28)
    block.append("━" * 7)
    block.extend(lines)
    return "\n".join(block)


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = UA
        self.options = {}
        self.extend = ""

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
        low_text = str(url or "")
        low = low_text.lower()
        for suffix in VIDEO_SUFFIXES:
            if suffix in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return _empty_result()
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        last_err = ""
        for attempt in range(2):
            try:
                response = self.net.req(target_url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True,
                })
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                result = _empty_result()
                result["err"] = last_err
                result["final_url"] = target_url
                return result
            if not isinstance(response, dict):
                last_err = "net.req 回传格式异常"
                if attempt == 0:
                    continue
                result = _empty_result()
                result["err"] = last_err
                result["final_url"] = target_url
                return result
            err_text = response.get("error") or ""
            if err_text:
                last_err = str(err_text)
                if attempt == 0:
                    continue
                result = _empty_result()
                result["err"] = last_err
                result["final_url"] = target_url
                return result
            code = response.get("code") or 0
            if code in RETRY_CODES and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            raw = response.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", errors="ignore")
            headers_out = response.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                for key in headers_out:
                    key_text = str(key)
                    if key_text.lower() == "content-encoding":
                        value = headers_out[key]
                        if isinstance(value, list):
                            enc = ", ".join(str(v) for v in value)
                        else:
                            enc = str(value)
                        break
            enc = enc.lower()
            if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    raw = zlib.decompress(raw, 31)
            elif "deflate" in enc:
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            err = ""
            if code != 200:
                err = "HTTP %s" % code
            return {
                "code": code,
                "text": text,
                "bytes": raw,
                "err": err,
                "final_url": target_url,
            }
        result = _empty_result()
        result["err"] = last_err
        result["final_url"] = target_url
        return result

    def _abs_poster(self, poster):
        if not poster:
            return poster
        if poster.startswith("//"):
            return "https:" + poster
        if poster.startswith("/"):
            return self.siteUrl + poster
        return poster

    def _make_card(self, vid, title, poster):
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._abs_poster(poster),
            "vod_remarks": "影视",
            "style": {
                "type": "rect",
                "ratio": POSTER_RATIO,
            },
        }

    def _parse_cards(self, page_html):
        cards = []
        if not page_html:
            return cards
        seen = set()
        parts = page_html.split('<div class="item  ">')
        for part in parts[1:]:
            vm = re.search(
                r'/index\.php/vod/detail/id/(\d+)\.html',
                part,
            )
            if not vm:
                continue
            vid = vm.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            tm = re.search(
                r'title="([^"]*)"',
                part,
            )
            if not tm:
                continue
            title_raw = html.unescape(tm.group(1))
            title = title_raw.strip()
            if not title:
                continue
            pm = re.search(
                r'data-original="([^"]+)"',
                part,
            )
            poster = ""
            if pm:
                poster_raw = pm.group(1)
                poster = poster_raw.strip()
            cards.append(self._make_card(vid, title, poster))
        return cards

    def _parse_detail(self, page, vid):
        det = {
            "title": "",
            "poster": "",
            "intro": "",
            "category": "",
            "has_play": False,
            "recs": [],
        }
        if not page:
            return det
        hm = re.search(
            r"<h1[^>]*>([^<]+)</h1>",
            page,
        )
        if hm:
            title_raw = html.unescape(hm.group(1))
            det["title"] = title_raw.strip()
        pm = re.search(
            r'<div class="player">[\s\S]*?<img src="([^"]+)"',
            page,
        )
        if pm:
            poster_raw = pm.group(1)
            poster_clean = poster_raw.strip()
            det["poster"] = self._abs_poster(poster_clean)
        dm = re.search(
            r'說明:\s*<em>([^<]+)</em>',
            page,
        )
        if dm:
            intro_raw = html.unescape(dm.group(1))
            det["intro"] = intro_raw.strip()
        cm = re.search(
            r'分類:\s*<a href="/index\.php/vod/type/id/(\d+)\.html">([^<]+)</a>',
            page,
        )
        if cm:
            cat_raw = html.unescape(cm.group(2))
            det["category"] = cat_raw.strip()
        play_pat = (
            r'/index\.php/vod/play/id/'
            + re.escape(vid)
            + r'/sid/1/nid/1\.html'
        )
        if re.search(play_pat, page):
            det["has_play"] = True
        all_cards = self._parse_cards(page)
        recs = []
        for rec in all_cards:
            if rec["vod_id"] == vid:
                continue
            recs.append(rec)
        det["recs"] = recs
        if not det["poster"]:
            for rec in all_cards:
                if rec["vod_id"] == vid:
                    det["poster"] = rec["vod_pic"]
                    break
        return det

    def _brand_summary(self, det, vid):
        lines = []
        if det["intro"]:
            lines.append(det["intro"])
            return _brand_content(lines, self.siteUrl)
        lines.append("标题：" + det["title"])
        lines.append("分类：" + det["category"])
        lines.append("片源：" + PLAY_FROM)
        lines.append("编号：" + vid)
        lines.append("相关推荐：")
        index = 0
        for rec in det["recs"][:6]:
            index = index + 1
            lines.append(str(index) + ". " + rec["vod_name"])
        return _brand_content(lines, self.siteUrl)

    def _play_headers(self):
        return {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl,
        }

    def _resolve_play(self, vid):
        path = (
            "/index.php/vod/play/id/"
            + vid
            + "/sid/1/nid/1.html"
        )
        res = self._fetch(path)
        if res["code"] != 200:
            return {
                "parse": 0,
                "msg": "详情加载失败，请稍后重试",
            }
        page = res["text"]
        um = re.search(
            r'player_aaaa=\{[\s\S]*?"url":("(?:[^"\\]|\\.)*")',
            page,
        )
        if not um:
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        try:
            stream_url = json.loads(um.group(1))
        except Exception:
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        stream_text = str(stream_url or "")
        stream_url = stream_text.strip()
        if not stream_url:
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        if ".m3u8" not in stream_url.lower():
            return {
                "parse": 0,
                "msg": "未找到播放地址",
            }
        return {
            "parse": 0,
            "url": stream_url,
            "header": self._play_headers(),
        }

    def homeContent(self, filter):
        return {
            "class": list(CATEGORIES),
        }

    def homeVideoContent(self):
        res = self._fetch("/")
        if res["code"] != 200:
            return {
                "list": [],
            }
        cards = self._parse_cards(res["text"])
        return {
            "list": cards[:20],
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        cat_raw = str(tid or "")
        cat = cat_raw.strip()
        if not cat:
            return _empty_page(page)
        path = (
            "/index.php/vod/type/id/"
            + cat
            + "/page/"
            + str(page)
            + ".html"
        )
        res = self._fetch(path)
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_cards(res["text"])
        return _page_result(cards, page)

    def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword_raw = str(key or "")
        keyword = keyword_raw.strip()
        if not keyword:
            return _empty_page(page)
        encoded = urllib.parse.quote(keyword, safe="")
        path = (
            "/index.php/vod/search/page/"
            + str(page)
            + "/wd/"
            + encoded
            + ".html"
        )
        res = self._fetch(path)
        if res["code"] != 200:
            return _empty_page(page)
        cards = self._parse_cards(res["text"])
        return _page_result(cards, page)

    def _detail(self, video_id):
        raw_text = str(video_id or "")
        raw = raw_text.strip()
        vid = raw
        if vid.startswith("vod@"):
            vid = vid[4:]
        if "/" in vid:
            vid = vid.rstrip("/")
            vid_parts = vid.split("/")
            vid = vid_parts[-1]
        if not vid:
            return {
                "list": [],
                "msg": "缺少影片 ID",
            }
        if not vid.isdigit():
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        res = self._fetch("/index.php/vod/detail/id/" + vid + ".html")
        if res["code"] != 200:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        det = self._parse_detail(res["text"], vid)
        if not det["title"]:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        if not det["has_play"]:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        title = det["title"]
        if not title:
            title = vid
        episodes = []
        episodes.append("正片$vod@" + vid)
        for rec in det["recs"]:
            name = _clean_episode_name(rec["vod_name"])
            if not name:
                continue
            episodes.append(name + "$vod@" + rec["vod_id"])
        play_url = "#".join(episodes)
        content = self._brand_summary(det, vid)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": det["poster"],
            "vod_bg": det["poster"],
            "vod_background": det["poster"],
            "vod_banner": det["poster"],
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": "影视",
            "vod_content": content,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": play_url,
        }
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
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags=None):
        if vipFlags is None:
            vipFlags = []
        pid_raw = str(id or "")
        pid = pid_raw.strip()
        if pid.startswith("vod@"):
            vid = pid[4:]
            if not vid.isdigit():
                return {
                    "parse": 0,
                    "msg": "播放地址无效",
                }
            return self._resolve_play(vid)
        if pid.startswith("http") and ".m3u8" in pid.lower():
            return {
                "parse": 0,
                "url": pid,
                "header": self._play_headers(),
            }
        return {
            "parse": 0,
            "msg": "播放地址无效",
        }

    def action(self, action):
        return {
            "msg": "ok",
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return PROXY_NOT_FOUND

