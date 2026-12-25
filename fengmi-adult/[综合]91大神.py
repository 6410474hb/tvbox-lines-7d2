# 91大神 FongMi 爬虫 v1.1.0（Rocky，2026-12-04）
import base64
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

DEFAULT_HOST = "https://xn--iv2-91dsvodcom-s17vt13e90o4m0gi5r.xn--91shen-cy3k.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
PAGE_SIZE = 30
SITE_NAME = "91大神"
ACTOR = "TG群: @channel"
DIRECTOR = "影视"
LINE_NAME = "默认线路"
CARD_REMARKS = "影视 | 4K"
TIMEOUT_MS = 8000
WASH_HOST_B64 = "Y2xlYW4uNTU2ODk5OS5jYy5jZA=="
WASH_HOST = base64.b64decode(WASH_HOST_B64).decode("utf-8", "ignore")
MEDIA_SUFFIXES = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".ts",
    ".mpd",
)

CLASSES = [
    ("0", "全部大神"),
    ("1", "仓本c仔"),
    ("2", "夯先生"),
    ("3", "秦先生"),
    ("4", "沙漠110"),
    ("5", "大闸蟹"),
    ("6", "JL屌哥"),
    ("7", "KK哥"),
    ("8", "轻吻也飘然"),
    ("9", "猫先生"),
    ("10", "xh98hx"),
    ("11", "jinx"),
    ("12", "呆哥"),
    ("13", "番薯哥"),
    ("14", "苍先生"),
    ("15", "Mr.s007"),
    ("16", "sweattt"),
    ("17", "吕布"),
    ("18", "啪神ben"),
    ("19", "康先生"),
    ("20", "佛爷"),
    ("21", "王老板"),
    ("22", "校长"),
    ("23", "大黄鸭"),
    ("24", "波哥"),
    ("25", "boss"),
    ("26", "小青蛙"),
    ("27", "混血哥"),
    ("28", "天堂"),
    ("29", "汤先生"),
    ("30", "夜愿哥"),
    ("31", "逍遥龙哥"),
    ("32", "椰子哥"),
    ("33", "内裤哥"),
    ("34", "洋米糕"),
    ("35", "沈先生"),
    ("36", "约约哥"),
    ("37", "德莱文"),
    ("38", "98K"),
    ("39", "王老吉"),
    ("40", "四驱兄弟"),
    ("41", "汝工作室"),
    ("42", "风月海棠"),
]

ITEM_RE = re.compile(r"<li\s+class=['\"]item['\"][^>]*>([\s\S]*?)</li>", re.I)
HREF_RE = re.compile(r"href=['\"]([^'\"]+)['\"]", re.I)
VID_RE = re.compile(r"content-(\d+)\.html", re.I)
TITLE_ATTR_RE = re.compile(r"title=['\"]([^'\"]*)['\"]", re.I)
BG_IMG_RE = re.compile(r"background-image:\s*url\(['\"]?([^'\")]+)['\"]?\)", re.I)
SRC_RE = re.compile(r"src=['\"]([^'\"]+)['\"]", re.I)
H1_RE = re.compile(r"<h1>(.*?)</h1>", re.I)
M3U8_RE = re.compile(r"url:\s*['\"]([^'\"]+\.m3u8[^'\"]*)['\"]", re.I)
PIC_RE = re.compile(r"pic:\s*['\"]([^'\"]+)['\"]", re.I)
OG_IMG_RE = re.compile(r"<meta[^>]*og:image[^>]*content=['\"]([^'\"]+)['\"]", re.I)
IMG_RE = re.compile(r"<img[^>]*src=['\"]([^'\"]+)['\"]", re.I)


def clean_ep_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.host = DEFAULT_HOST

    def init(self, extend=""):
        host = ""
        try:
            data = extend
            if isinstance(data, str):
                text = data.strip()
                if text.startswith("{"):
                    data = json.loads(text)
                elif text.startswith("http"):
                    host = text
                    data = None
                else:
                    data = None
            if isinstance(data, dict):
                host = str(data.get("host") or "").strip()
        except Exception:
            host = ""
        if host and host.startswith("http"):
            self.host = host.rstrip("/")

    def _page_headers(self):
        return {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }

    def _decompress(self, raw, headers):
        enc = ""
        if isinstance(headers, dict):
            for key in headers:
                if str(key).lower() == "content-encoding":
                    enc = str(headers[key] or "")
                    break
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                return gzip.decompress(raw)
            except Exception:
                return raw
        if enc == "deflate":
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    return raw
        return raw

    def _fetch_result(self, path_or_url):
        url = path_or_url if str(path_or_url).startswith("http") else self.host + str(path_or_url)
        text, code, err = self._req_once(url)
        if err:
            text, code, err = self._req_once(url)
        return text, code, err

    def _req_once(self, url):
        try:
            resp = self.net.req(url, {
                "headers": self._page_headers(),
                "timeout": TIMEOUT_MS,
                "callTimeout": 20000,
                "buffer": 3,
            })
        except Exception as exc:
            return "", 0, str(exc)
        if resp.get("error"):
            return "", 0, str(resp.get("error"))
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        raw = self._decompress(raw, resp.get("headers") or {})
        try:
            text = raw.decode("utf-8")
        except Exception:
            text = raw.decode("latin1", errors="ignore")
        return text, code, ""

    def _fetch(self, path_or_url):
        text, code, err = self._fetch_result(path_or_url)
        if err or code >= 400:
            return ""
        return text

    def _abs_url(self, u):
        u = str(u or "").strip()
        if u and not u.startswith("http"):
            if u.startswith("//"):
                u = "https:" + u
            elif u.startswith("/"):
                u = self.host + u
        return u

    def _parse_list(self, html):
        out = []
        seen = set()
        for m in ITEM_RE.finditer(str(html or "")):
            block = m.group(1)
            href_m = HREF_RE.search(block)
            if not href_m:
                continue
            vid_m = VID_RE.search(href_m.group(1))
            if not vid_m:
                continue
            vid = vid_m.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            title_m = TITLE_ATTR_RE.search(block)
            title = title_m.group(1).strip() if title_m else ""
            img_m = BG_IMG_RE.search(block) or SRC_RE.search(block)
            poster = self._abs_url(img_m.group(1)) if img_m else ""
            out.append({
                "vod_id": vid,
                "vod_name": title or vid,
                "vod_pic": poster,
                "vod_remarks": CARD_REMARKS,
            })
        return out

    def _page_form(self, items, page):
        if items:
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        return {
            "list": [],
            "page": page,
            "pagecount": page,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def homeContent(self, filter):
        classes = []
        for cid, name in CLASSES:
            classes.append({
                "type_id": cid,
                "type_name": name,
            })
        return {"class": classes}

    def homeVideoContent(self):
        html = self._fetch("/?fulione")
        items = self._parse_list(html)[:PAGE_SIZE]
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        tid = str(tid or "0")
        if tid == "0":
            if page > 1:
                return self._page_form([], page)
            html = self._fetch("/?fulione")
        else:
            if page == 1:
                path = "/index-%s.html" % tid
            else:
                path = "/index-%s-%s.html" % (tid, page)
            html = self._fetch(path)
        return self._page_form(self._parse_list(html), page)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        kw = str(key or "").strip()
        if not kw or page > 1:
            return self._page_form([], page)
        seen = set()
        out = []
        for path in ("/?fulione", "/?s=" + quote(kw, safe="")):
            for card in self._parse_list(self._fetch(path)):
                vid = card["vod_id"]
                if vid in seen:
                    continue
                seen.add(vid)
                if kw in card["vod_name"]:
                    out.append(card)
        return self._page_form(out, page)

    def _brand_block(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            "━" * 28,
            "━" * 7,
        ]

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for raw_id in ids:
            vod, err = self._detail(str(raw_id or "").strip())
            if err:
                return {
                    "list": [],
                    "msg": err,
                }
            vods.append(vod)
        return {"list": vods}

    def _detail(self, vid):
        if not vid:
            return None, "未找到该影片"
        html, code, err = self._fetch_result("/content-" + vid + ".html")
        if not err and code == 404:
            html, code, err = self._fetch_result("/content-" + vid + ".html")
        if err:
            return None, "网络请求失败，请稍后重试"
        if code == 404:
            return None, "未找到该影片"
        if code >= 400:
            return None, "详情请求失败（HTTP " + str(code) + "）"
        if not html:
            return None, "详情请求失败，请稍后重试"
        title_m = H1_RE.search(html)
        title = title_m.group(1).strip() if title_m else ""
        title = title or vid
        m3_m = M3U8_RE.search(html)
        m3u8 = m3_m.group(1) if m3_m else ""
        pic = ""
        pic_m = PIC_RE.search(html) or OG_IMG_RE.search(html) or IMG_RE.search(html)
        if pic_m:
            pic = self._abs_url(pic_m.group(1))
        if m3u8:
            ep_value = json.dumps({"directUrl": m3u8}, ensure_ascii=False)
        else:
            ep_value = json.dumps({"pageUrl": self.host + "/content-" + vid + ".html"}, ensure_ascii=False)
        play_from_parts = [LINE_NAME]
        play_url_parts = ["正片$" + ep_value]
        rel_cards = [c for c in self._parse_list(html) if c["vod_id"] != vid]
        if rel_cards:
            rel_eps = []
            for card in rel_cards:
                rel_eps.append(clean_ep_name(card["vod_name"]) + "$rel:" + card["vod_id"])
            play_from_parts.append("相关推荐")
            play_url_parts.append("#".join(rel_eps))
        lines = self._brand_block()
        lines.append("标题：" + title)
        lines.append("分类：")
        lines.append("片源：" + LINE_NAME)
        lines.append("编号：" + vid)
        if rel_cards:
            rel_titles = [c["vod_name"] for c in rel_cards[:6]]
            lines.append("相关推荐：" + "、".join(rel_titles))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_actor": ACTOR,
            "vod_director": DIRECTOR,
            "vod_remarks": CARD_REMARKS,
            "vod_content": "\n".join(lines),
            "vod_play_from": "$$$".join(play_from_parts),
            "vod_play_url": "$$$".join(play_url_parts),
        }
        return vod, ""

    def _resolve_headers(self):
        return {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive",
        }

    def _clean_wrap(self, u):
        ref = ""
        try:
            parts = urlsplit(u)
            if parts.scheme and parts.netloc:
                ref = "%s://%s/" % (parts.scheme, parts.netloc)
        except Exception:
            ref = ""
        wrapped = "https://" + WASH_HOST + "/clean?u=" + quote(str(u), safe="")
        if ref:
            wrapped += "&r=" + quote(ref, safe="")
        return wrapped

    def _direct_result(self, raw_url):
        return {
            "parse": 0,
            "url": self._clean_wrap(raw_url),
            "header": self._resolve_headers(),
        }

    def _honest_failure(self, msg):
        return {
            "parse": 0,
            "url": "",
            "msg": msg,
        }

    def _resolve_page(self, page_url):
        html, code, err = self._fetch_result(page_url)
        if err:
            return self._honest_failure("网络请求失败，请稍后重试")
        if code == 404:
            return self._honest_failure("未找到该影片")
        m3_m = M3U8_RE.search(html) if html else None
        if m3_m and m3_m.group(1):
            return self._direct_result(m3_m.group(1))
        return self._honest_failure("未解析到播放直链")

    def playerContent(self, flag, id, vipFlags):
        pid = str(id or "")
        if pid.startswith("rel:"):
            rid = pid[4:]
            return self._resolve_page(self.host + "/content-" + rid + ".html")
        direct = ""
        page_url = ""
        try:
            data = json.loads(pid)
            if isinstance(data, dict):
                direct = str(data.get("directUrl") or "")
                page_url = str(data.get("pageUrl") or "")
        except Exception:
            direct = ""
            page_url = ""
        if direct:
            return self._direct_result(direct)
        if page_url:
            return self._resolve_page(page_url)
        if pid.startswith("http"):
            low = pid.lower()
            if any(suf in low for suf in MEDIA_SUFFIXES):
                return self._direct_result(pid)
            return self._honest_failure("未解析到播放直链")
        return self._honest_failure("缺少播放标识")

