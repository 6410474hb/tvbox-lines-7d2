# 河马AV FongMi 蜘蛛 v1.1.0（Kavi，2026-12-01）
import base64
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


DEFAULT_HOST = "https://8.hmav8737.cc:8888"
UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1"
PAGE_SIZE = 10
TIMEOUT_MS = 8000
POSTER_RATIO = 1.78
MAX_PROXY_BODY = 20971520


FAILOVER_HOSTS = [
    "https://8.hmav8737.cc:8888",
    "https://8.hmav8738.cc:8888",
    "https://8.hmav8739.cc:8888",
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


CATEGORIES = [
    {
        "type_id": "1",
        "type_name": "大陆",
    },
    {
        "type_id": "2",
        "type_name": "日韩",
    },
    {
        "type_id": "3",
        "type_name": "欧美",
    },
    {
        "type_id": "4",
        "type_name": "动漫",
    },
    {
        "type_id": "5",
        "type_name": "综艺",
    },
    {
        "type_id": "6",
        "type_name": "国产传媒",
    },
    {
        "type_id": "7",
        "type_name": "偷拍自拍",
    },
    {
        "type_id": "35",
        "type_name": "绿帽偷情",
    },
    {
        "type_id": "36",
        "type_name": "JK萝莉",
    },
    {
        "type_id": "37",
        "type_name": "强奸迷奸",
    },
    {
        "type_id": "10",
        "type_name": "日韩无码",
    },
    {
        "type_id": "11",
        "type_name": "中文字幕",
    },
    {
        "type_id": "12",
        "type_name": "日韩杂类",
    },
    {
        "type_id": "19",
        "type_name": "欧美无码",
    },
    {
        "type_id": "20",
        "type_name": "黑白专区",
    },
    {
        "type_id": "23",
        "type_name": "少女动漫",
    },
    {
        "type_id": "30",
        "type_name": "网爆黑料",
    },
    {
        "type_id": "28",
        "type_name": "其他综艺",
    },
]


PROXY_NOT_FOUND = [
    404,
    "text/plain; charset=utf-8",
    "Poster not available",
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


def _hms(total_seconds):
    total = int(total_seconds)
    hours = total // 3600
    minutes = (total % 3600) // 60
    seconds = total % 60
    if hours > 0:
        return "%d:%02d:%02d" % (
            hours,
            minutes,
            seconds,
        )
    return "%02d:%02d" % (
        minutes,
        seconds,
    )


def _clean_episode_name(name):
    text = str(name or "")
    text = text.replace("$", "")
    text = text.replace("#", "")
    return text.strip()


def _brand_content(lines, site_url):
    block = []
    block.append("河马AV官方交流群：@channel")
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

    def _host_list(self):
        hosts = []
        hosts.append(self.siteUrl)
        for host in FAILOVER_HOSTS:
            if host != self.siteUrl:
                hosts.append(host)
        return hosts

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return _empty_result()
        if target_url.startswith("/"):
            return self._fetch_site_path(target_url, referer)
        return self._fetch_url(target_url, referer)

    def _fetch_site_path(self, path, referer=""):
        hosts = self._host_list()
        last = _empty_result()
        for host in hosts:
            res = self._fetch_url(host + path, referer)
            if res["code"] == 200:
                return res
            if res["code"] == 404:
                return res
            if res["code"] == 403:
                return res
            last = res
        return last

    def _fetch_url(self, target_url, referer="", attempts=2):
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        last_err = ""
        for attempt in range(attempts):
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

    def _decode_page(self, text):
        if not text:
            return ""
        m = re.search(r'document\.write\(decodeURIComponent\("([^"]*)"\)\)', text, re.S)
        if not m:
            return text
        try:
            return urllib.parse.unquote(m.group(1))
        except Exception:
            return text

    def _poster_url(self, dat_url):
        if not dat_url:
            return ""
        try:
            proxy_url = self.proxyUrl(
                {
                    "type": "img",
                    "url": dat_url,
                },
            )
        except Exception:
            return ""
        if not proxy_url:
            return ""
        return proxy_url

    def _make_card(self, view_id, title, dat_url, duration_sec):
        pic = self._poster_url(dat_url)
        remarks = "影视"
        if duration_sec:
            remarks = "影视 | " + _hms(duration_sec)
        return {
            "vod_id": view_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remarks,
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
        parts = page_html.split('<div class="vod-item">')
        for part in parts[1:]:
            vm = re.search(r'href="/view/([0-9a-f]{16})"', part)
            if not vm:
                continue
            vid = vm.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            tm = re.search(r'class="vod-title">([^<]+)</a>', part)
            if not tm:
                continue
            title_raw = html.unescape(tm.group(1))
            title = title_raw.strip()
            if not title:
                continue
            dm = re.search(r'secondsToHMS\((\d+)\)', part)
            pm = re.search(r'data-original="([^"]+)"', part)
            duration = 0
            if dm:
                try:
                    duration = int(dm.group(1))
                except Exception:
                    duration = 0
            dat_url = ""
            if pm:
                dat_raw = pm.group(1)
                dat_url = dat_raw.strip()
            cards.append(self._make_card(vid, title, dat_url, duration))
        return cards

    def _parse_detail(self, page, vid):
        det = {
            "title": "",
            "m3u8": "",
            "tags": [],
            "recs": [],
        }
        if not page:
            return det
        hm = re.search(r"<h1[^>]*>([^<]+)</h1>", page)
        if hm:
            title_raw = html.unescape(hm.group(1))
            det["title"] = title_raw.strip()
        um = re.search(r'var url = "(https?://[^"]+\.m3u8[^"]*)"', page)
        if um:
            det["m3u8"] = um.group(1)
        tags = re.findall(r'<a class="tag" href="/tag/[^"]+">([^<]+)</a>', page)
        clean_tags = []
        for tag in tags:
            tag_text = html.unescape(tag)
            clean = tag_text.strip()
            if clean:
                clean_tags.append(clean)
        det["tags"] = clean_tags
        all_recs = self._parse_cards(page)
        recs = []
        for rec in all_recs:
            if rec["vod_id"] == vid:
                continue
            recs.append(rec)
        det["recs"] = recs[:10]
        return det

    def _brand_summary(self, det, vid):
        lines = []
        lines.append("标题：" + det["title"])
        lines.append("分类：")
        lines.append("片源：默认线路")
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

    def _resolve_view(self, vid):
        if not re.fullmatch(r"[0-9a-f]{16}", vid):
            return {
                "parse": 0,
                "msg": "未找到该影片",
            }
        res = self._fetch("/view/" + vid)
        if res["code"] != 200:
            return {
                "parse": 0,
                "msg": "详情加载失败，请稍后重试",
            }
        page = self._decode_page(res["text"])
        um = re.search(r'var url = "(https?://[^"]+\.m3u8[^"]*)"', page)
        if not um:
            return {
                "parse": 0,
                "msg": "暂无可播线路",
            }
        return {
            "parse": 0,
            "url": um.group(1),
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
        page_html = self._decode_page(res["text"])
        cards = self._parse_cards(page_html)
        return {
            "list": cards[:12],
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
        if page == 1:
            path = "/category/" + cat + "/"
        else:
            path = "/category/" + cat + "/" + str(page) + "/"
        res = self._fetch(path)
        if res["code"] != 200:
            return _empty_page(page)
        page_html = self._decode_page(res["text"])
        cards = self._parse_cards(page_html)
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
        if page == 1:
            path = "/search/" + encoded + "/"
        else:
            path = "/search/" + encoded + "/" + str(page) + "/"
        res = self._fetch(path)
        if res["code"] != 200:
            return _empty_page(page)
        page_html = self._decode_page(res["text"])
        cards = self._parse_cards(page_html)
        return _page_result(cards, page)

    def _detail(self, video_id):
        raw_text = str(video_id or "")
        raw = raw_text.strip()
        vid = raw
        if vid.startswith("view@"):
            vid = vid[5:]
        if "/" in vid:
            vid = vid.rstrip("/")
            vid_parts = vid.split("/")
            vid = vid_parts[-1]
        if not vid:
            return {
                "list": [],
                "msg": "缺少影片 ID",
            }
        if not re.fullmatch(r"[0-9a-f]{16}", vid):
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        res = self._fetch("/view/" + vid)
        if res["code"] != 200:
            return {
                "list": [],
                "msg": "详情加载失败，请稍后重试",
            }
        page = self._decode_page(res["text"])
        det = self._parse_detail(page, vid)
        if not det["title"]:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        if not det["m3u8"]:
            return {
                "list": [],
                "msg": "暂无可播线路",
            }
        episodes = []
        episodes.append("正片$view@" + vid)
        for rec in det["recs"]:
            name = _clean_episode_name(rec["vod_name"])
            if not name:
                continue
            episodes.append(name + "$view@" + rec["vod_id"])
        play_url = "#".join(episodes)
        content = self._brand_summary(det, vid)
        vod = {
            "vod_id": vid,
            "vod_name": det["title"],
            "vod_pic": "",
            "vod_bg": "",
            "vod_background": "",
            "vod_banner": "",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": "影视",
            "vod_content": content,
            "vod_play_from": "默认线路",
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
            res = self._detail(video_id)
            if not res.get("list"):
                return {
                    "list": [],
                    "msg": res.get("msg") or "未找到该影片",
                }
            responses.append(res)
        result = dict(responses[0])
        merged = []
        for res in responses:
            merged.extend(res.get("list") or [])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags=None):
        if vipFlags is None:
            vipFlags = []
        pid_raw = str(id or "")
        pid = pid_raw.strip()
        if pid.startswith("view@"):
            vid = pid[5:]
            return self._resolve_view(vid)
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
        raw = ""
        if isinstance(params, dict):
            raw = params.get("url") or ""
        if isinstance(raw, list):
            raw = raw[0] if raw else ""
        target_raw = str(raw)
        target = target_raw.strip()
        if not target:
            return PROXY_NOT_FOUND
        res = self._fetch_url(target, self.siteUrl + "/", 1)
        if res["code"] != 200:
            return PROXY_NOT_FOUND
        body = res["bytes"]
        if not body:
            return PROXY_NOT_FOUND
        if len(body) > MAX_PROXY_BODY:
            return PROXY_NOT_FOUND
        try:
            body_text = body.decode("ascii", errors="ignore")
            text = body_text.strip()
            webp = base64.b64decode(text)
        except Exception:
            return PROXY_NOT_FOUND
        if len(webp) > MAX_PROXY_BODY:
            return PROXY_NOT_FOUND
        if not webp.startswith(b"RIFF"):
            return PROXY_NOT_FOUND
        if b"WEBP" not in webp[:16]:
            return PROXY_NOT_FOUND
        return [
            200,
            "image/webp",
            webp,
        ]

