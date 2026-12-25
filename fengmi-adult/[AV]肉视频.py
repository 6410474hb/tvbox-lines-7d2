# 肉视频 FongMi 爬虫 v1.0.0（Pax，2026-12-05）

import gzip
import html
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://rouvod.xyz"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
ASPECT = 1.78
PAGE_SIZE = 24
TIMEOUT_MS = 8000
RETRY_CODES = [
    451,
    403,
    429,
]
BAR28 = "━" * 28

CATEGORIES = [
    "國產AV",
    "自拍流出",
    "探花",
    "OnlyFans",
    "日本",
    "蜜桃影像傳媒",
    "糖心Vlog",
    "天美傳媒",
    "星空無限傳媒",
    "精東影業",
    "91製片廠",
    "皇家華人",
    "起點傳媒",
    "果凍傳媒",
    "蘿莉社",
    "扣扣傳媒",
    "兔子先生",
    "杏吧傳媒",
    "SA國際傳媒",
    "HongKongDoll",
    "愛神傳媒",
    "PsychopornTW",
    "91茄子",
    "絕對領域傳媒",
    "烏托邦傳媒",
    "紅斯燈影像",
    "草莓視頻",
    "抖陰",
    "Pussy Hunter",
    "麻麻傳媒",
    "辣椒原創",
    "萝莉原创",
    "冠希傳媒",
    "微密圈傳媒",
    "渡邊傳媒",
    "天美影院",
    "肉肉傳媒",
    "西瓜影視",
    "O-STAR",
    "麻豆傳媒",
    "MD",
    "愛豆傳媒",
    "麻豆US",
    "MSD",
    "MCY",
    "貓爪影像",
    "FLIXKO",
    "麻豆導演系列",
    "情趣K歌房",
    "突襲女優家",
    "MDSR",
    "Nana_Taipei",
    "BunnyMiffy",
    "YuZuKitty",
    "applecptv",
    "kitty2002102",
    "monmon_tw",
    "qiobnxingcai",
    "Loliiiiipop99",
    "Carla Grace",
    "91沈先生",
    "探花精選400",
    "小寶尋花",
    "午夜尋花",
    "91貓先生",
    "七天探花",
    "91Fans",
    "鴨哥探花",
    "錘子探花",
    "韋小寶",
    "換妻探花",
    "探花精選",
    "mmmn753",
    "歌廳探花陳先生",
    "小馬尋花",
    "jimmybiiig",
    "91天堂原創",
    "文軒探花",
    "小飛探花",
    "偉哥尋歡",
    "大熊探花",
    "91Dr哥",
    "91約妹達人",
    "秀人網模特",
]

CATEGORY_SET = set(CATEGORIES)

CARD_RE = re.compile(r'<a[^>]*href="/v/([a-zA-Z0-9_\-]+)"[^>]*>([\s\S]*?)</a>')
IMG_RE = re.compile(r'<img[^>]*src="([^"]+)"[^>]*alt="([^"]*)"')
QUALITY_RE = re.compile(r'bg-yellow-500[^>]*>([^<]+)<')
DURATION_RE = re.compile(r'bg-gray-500[^>]*>([^<]+)<')
PLAY_URL_RE = re.compile(r"video:\s*\{\s*url:\s*'([^']+)'")
PLAY_PIC_RE = re.compile(r"pic:\s*'([^']+)'")
HIDDEN_RE = re.compile(r'<div class="hidden">([^<]*)</div>')


def _text(raw):
    if not raw:
        return ""
    text = re.sub(r"<[^>]*>", " ", str(raw))
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _is_clean(text):
    if not text:
        return False
    return "导演" not in text and "導演" not in text


def _parse_duration(raw):
    s = str(raw or "").strip()
    mh = re.match(r"(\d+)小時(\d+)分(\d+)秒", s)
    if mh:
        total = int(mh.group(1)) * 60 + int(mh.group(2))
        ss = mh.group(3)
        if len(ss) == 1:
            ss = "0" + ss
        return "%d:%s" % (total, ss)
    m = re.match(r"(\d+)分(\d+)秒", s)
    if m:
        ss = m.group(2)
        if len(ss) == 1:
            ss = "0" + ss
        return "%s:%s" % (m.group(1), ss)
    m2 = re.match(r"(\d+)秒", s)
    if m2:
        s2 = m2.group(1)
        if len(s2) == 1:
            s2 = "0" + s2
        return "00:" + s2
    m3 = re.match(r"(\d+):(\d+)", s)
    if m3:
        return "%s:%s" % (m3.group(1), m3.group(2))
    return "HD"


def _clean_ep_name(text):
    text = _text(text)
    text = text.replace("$", "＄").replace("#", "＃")
    return text


def _img_mime(raw):
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return "image/gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _unescape_url(s):
    if not s:
        return ""
    return str(s).replace("\\/", "/")


def _abs_url(url):
    url = (url or "").strip()
    if url.startswith("//"):
        return "https:" + url
    return url


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        ext = extend
        if isinstance(ext, str) and ext.strip():
            ext_s = ext.strip()
            if ext_s.startswith("http"):
                self.host = ext_s.rstrip("/")
                return
            try:
                ext = json.loads(ext_s)
            except Exception:
                ext = {}
        if isinstance(ext, dict):
            h = ext.get("host") or ext.get("domain") or ""
            if isinstance(h, str) and h.startswith("http"):
                self.host = h.rstrip("/")

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        u = url.lower().split("?")[0]
        return (u.endswith(".m3u8") or u.endswith(".mp4")
                or u.endswith(".mkv") or u.endswith(".ts")
                or u.endswith(".flv") or u.endswith(".avi")
                or u.endswith(".mov") or u.endswith(".webm"))

    def manualVideoCheck(self):
        return False

    def _pic(self, url):
        url = (url or "").strip()
        if not url:
            return ""
        return self.proxyUrl({"type": "img", "url": url})

    def _fetch(self, target_url, referer="", headers_custom=None, data=None):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": "",
                "final_url": "",
            }
        fetch_url = target_url
        if fetch_url.startswith("//"):
            fetch_url = "https:" + fetch_url
        elif fetch_url.startswith("/"):
            fetch_url = self.host + fetch_url
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": referer if referer else (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if headers_custom:
            headers.update(headers_custom)
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        if data is not None:
            options["method"] = "POST"
            if isinstance(data, bytes):
                options["body"] = list(data)
            elif isinstance(data, dict):
                options["postType"] = "form"
                options["data"] = data
            elif isinstance(data, str):
                options["body"] = data
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(fetch_url, options)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": fetch_url,
                }
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": fetch_url,
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in RETRY_CODES and attempt == 0:
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {
                    "code": code,
                    "text": text,
                    "bytes": b"",
                    "err": "HTTP %s" % code,
                    "final_url": fetch_url,
                }
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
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
                "bytes": raw,
                "err": "",
                "final_url": fetch_url,
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": fetch_url,
        }

    def _parse_cards(self, html_text):
        items = []
        seen = set()
        if not html_text:
            return items
        for m in CARD_RE.finditer(html_text):
            vid = m.group(1)
            block = m.group(2) or ""
            if not vid or vid in seen:
                continue
            im = IMG_RE.search(block)
            if not im or not im.group(1):
                continue
            seen.add(vid)
            cover = _abs_url(im.group(1).strip())
            title = _text(im.group(2) or "")
            if not title:
                title = "肉视频"
            quality = ""
            qm = QUALITY_RE.search(block)
            if qm and qm.group(1):
                quality = qm.group(1).strip()
            dur = _parse_duration("")
            dm = DURATION_RE.search(block)
            if dm and dm.group(1):
                dur = _parse_duration(dm.group(1))
            remarks = "影视"
            if quality:
                remarks += " | " + quality
            if dur and dur != "HD":
                remarks += " | " + dur
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._pic(cover),
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": ASPECT},
            })
        return items

    def _parse_related(self, html_text, self_vid):
        related = []
        seen = set()
        if not html_text:
            return related
        for m in CARD_RE.finditer(html_text):
            vid = m.group(1)
            block = m.group(2) or ""
            if not vid or vid in seen or vid == self_vid:
                continue
            if IMG_RE.search(block):
                continue
            title = _text(block)
            if not title:
                continue
            seen.add(vid)
            related.append((vid, title))
        return related

    def _extract_play(self, html_text):
        if not html_text:
            return None
        m = PLAY_URL_RE.search(html_text)
        if not m or not m.group(1):
            return None
        pm = PLAY_PIC_RE.search(html_text)
        return {
            "url": _unescape_url(m.group(1)),
            "pic": _unescape_url(pm.group(1)) if pm and pm.group(1) else "",
        }

    def _page_no(self, pg):
        try:
            pg = int(pg)
        except (TypeError, ValueError):
            pg = 1
        if pg < 1:
            pg = 1
        return pg

    def homeContent(self, filter=False):
        classes = [{"type_id": tag, "type_name": tag} for tag in CATEGORIES]
        return {"class": classes}

    def homeVideoContent(self):
        res = self._fetch(self.host + "/home")
        if res.get("code") != 200 or not res.get("text"):
            return {"list": []}
        return {"list": self._parse_cards(res.get("text", ""))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = self._page_no(pg)
        slug = str(tid or "").strip()
        if slug not in CATEGORY_SET:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        url = "%s/t/%s?page=%d" % (self.host, urllib.parse.quote(slug, safe=""), pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        items = self._parse_cards(res.get("text", ""))
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if len(items) >= PAGE_SIZE:
            pagecount = pg + 1
        else:
            pagecount = pg
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_no(pg)
        if not key or not str(key).strip():
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        q = urllib.parse.quote(str(key).strip(), safe="")
        url = "%s/search?q=%s&page=%d" % (self.host, q, pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        items = self._parse_cards(res.get("text", ""))
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        if len(items) >= PAGE_SIZE:
            pagecount = pg + 1
        else:
            pagecount = pg
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _parse_detail(self, html_text, vid):
        play = self._extract_play(html_text)
        if not play or not play.get("url"):
            return None
        hidden = []
        for hm in HIDDEN_RE.finditer(html_text):
            hv = _text(hm.group(1))
            if hv:
                hidden.append(hv)
        title = hidden[0] if hidden else ""
        if not title:
            title = "肉视频"
        genres = []
        if len(hidden) > 1:
            for part in hidden[1].split(","):
                gv = _text(part)
                if gv and gv not in genres:
                    genres.append(gv)
        related = self._parse_related(html_text, vid)
        poster = _abs_url(play.get("pic") or "")
        lines = [
            "影视交流群: @channel",
            "当前主站: " + self.host,
            BAR28,
        ]
        fb = []
        if _is_clean(title):
            fb.append("标题：" + title)
        clean_genres = [g for g in genres if _is_clean(g)]
        if clean_genres:
            fb.append("分类：" + "、".join(clean_genres))
        fb.append("片源：默认线路")
        fb.append("编号：" + vid)
        clean_rel = [(rv, rt) for rv, rt in related if _is_clean(rt)]
        if clean_rel:
            fb.append("相关推荐：")
            for i, (_rv, rt) in enumerate(clean_rel[:6]):
                fb.append("%d. %s" % (i + 1, rt))
        content = "\n".join(lines) + "\n" + "\n".join(fb)
        froms = ["默认线路"]
        urls = ["正片$" + self.host + "/v/" + vid]
        if related:
            froms.append("相关推荐")
            eps = []
            for rv, rt in related:
                eps.append("%s$rel:%s" % (_clean_ep_name(rt), rv))
            urls.append("#".join(eps))
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "vod_remarks": "影视",
            "vod_content": content,
            "type_name": genres[0] if genres else "",
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid or "/" in vid or any(c.isspace() for c in vid):
            raise ValueError("影片编号无效")
        url = "%s/v/%s" % (self.host, urllib.parse.quote(vid, safe=""))
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        vod = self._parse_detail(res.get("text", ""), vid)
        if vod is None:
            raise ValueError("详情解析失败")
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "详情加载失败",
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "详情加载失败",
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _resolve_detail(self, target_url):
        res = self._fetch(target_url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        play = self._extract_play(res.get("text", ""))
        if not play or not play.get("url"):
            raise ValueError("无播放源")
        return play["url"]

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        if not id or not isinstance(id, str):
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        value = id.strip()
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            value = "%s/v/%s" % (self.host, urllib.parse.quote(vid, safe=""))
        if not value.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        if ".m3u8" in value.lower():
            return {
                "parse": 0,
                "url": value,
                "header": {
                    "User-Agent": USER_AGENT,
                    "Referer": self.host + "/",
                    "Origin": self.host,
                },
            }
        try:
            play_url = self._resolve_detail(value)
        except ValueError as e:
            return {"parse": 0, "url": "", "msg": str(e)}
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放解析失败"}
        result = {
            "parse": 0,
            "url": play_url,
            "header": {
                "User-Agent": USER_AGENT,
                "Referer": value,
                "Origin": self.host,
            },
        }
        low = play_url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def proxy(self, params):
        target_url = ""
        try:
            target_url = (params or {}).get("url", "")
        except Exception:
            target_url = ""
        target_url = (target_url or "").strip()
        if not target_url.startswith("http"):
            return [404, "text/plain", b"Missing url"]
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Connection": "keep-alive",
        }
        try:
            resp = self.net.req(target_url, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception as e:
            return [404, "text/plain", ("Proxy error: %s" % str(e)).encode("utf-8")]
        if resp.get("error"):
            return [404, "text/plain", b"Proxy error"]
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not 200 <= code < 300:
            return [404, "text/plain", b"Upstream error"]
        if len(raw) > 20 * 1024 * 1024:
            return [413, "text/plain", b"Image too large"]
        mime = _img_mime(raw)
        if not mime:
            return [404, "text/plain", b"Bad image magic"]
        return [200, mime, raw]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        return None

