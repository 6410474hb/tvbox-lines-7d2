# 91Porn FongMi 爬虫 v1.1.0（Rocky，2026-12-03）
import gzip
import json
import re
import zlib
from urllib.parse import quote, unquote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
DEFAULT_HOST = "https://91porn.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
SITE_NAME = "91Porn"
BRAND = "影视"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
LINE_NAME = "专属直连"
PAGE_SIZE = 24
PIC_RATIO = 0.56
COOKIE = "language=cn_CN; watch_times=1"
GATE_MARKER = "仅限登录用户"
MISSING_MARKER = "视频不存在"
GATE_MSG = "该视频为3天内新片，需登录后观看"
IMG_CACHE_MAX = 16
IMG_MAX_BYTES = 8 * 1024 * 1024

CLASSES = [
    ("video", "全部视频", "next=watch"),
    ("ori", "91原创", "category=ori&viewtype=basic"),
    ("hot", "当前最热", "category=hot&viewtype=basic"),
    ("top", "本月最热", "category=top&viewtype=basic"),
    ("top_last", "上月最热", "category=top&m=-1&viewtype=basic"),
    ("rf", "最近加精", "category=rf&viewtype=basic"),
    ("long", "10分钟以上", "category=long&viewtype=basic"),
    ("longer", "20分钟以上", "category=longer&viewtype=basic"),
    ("tf", "本月收藏", "category=tf&viewtype=basic"),
    ("mf", "收藏最多", "category=mf&viewtype=basic"),
    ("md", "本月讨论", "category=md&viewtype=basic"),
    ("hd", "高清视频", "category=hd&viewtype=basic"),
]
CLASS_MAP = {}
for _cid, _cname, _cq in CLASSES:
    CLASS_MAP[_cid] = _cq

TITLE_BLACKLIST = ("91porn", "91porn.com", "首页", "登录", "注册", "视频", "watch")

CARD_RE = re.compile(
    r"<(?:article|div)[^>]+class=['\"][^'\"]*(?:vitem well-sm well|well\s+well-sm)[^'\"]*['\"][^>]*>"
    r"([\s\S]*?)"
    r"(?=(?:<(?:article|div)[^>]+class=['\"][^'\"]*(?:vitem well-sm well|well\s+well-sm)[^'\"]*['\"]|$))",
    re.I,
)
VIEWKEY_RE = re.compile(r"viewkey=([a-z0-9]+)", re.I)
THUMB_RE1 = re.compile(r"src=['\"](https?://[^'\"]+thumb[^'\"]+)['\"]", re.I)
THUMB_RE2 = re.compile(r"<img[^>]+src=['\"](https?://[^'\"]+\.(?:jpg|jpeg|png|webp)[^'\"]*)['\"]", re.I)
DUR_RE1 = re.compile(r"duration['\"]?>([^<]+)<", re.I)
DUR_RE2 = re.compile(r"class=['\"][^'\"]*duration[^'\"]*['\"][^>]*>([^<]+)<", re.I)
VNAME_RE = re.compile(r"<div[^>]+class=['\"]vname['\"][^>]*>([^<]+)</div>", re.I)
SPAN_TITLE_RE = re.compile(r"<span[^>]+class=['\"][^'\"]*(?:title|video-title)[^'\"]*['\"][^>]*>([\s\S]*?)</span>", re.I)
TITLE_ATTR_RE = re.compile(r"title=['\"]([^'\"]+)['\"]", re.I)
LINK_TITLE_RE = re.compile(r"<a[^>]+href=['\"][^'\"]*viewkey=[^'\"]*['\"][^>]*title=['\"]([^'\"]+)['\"]", re.I)
VT_DIV_RE = re.compile(r"class=['\"][^'\"]*video-title[^'\"]*['\"][^>]*>([\s\S]*?)</div>", re.I)
A_TITLE_RE = re.compile(r"<a[^>]*title=['\"]([^'\"]+)['\"]", re.I)
A_TEXT_RE = re.compile(r"<a[^>]*>([^<]+)</a>", re.I)
ALT_RE = re.compile(r"alt=['\"]([^'\"]{4,})['\"]", re.I)
TAG_RE = re.compile(r"<[^>]+>")
HEX_TITLE_RE = re.compile(r"^[0-9a-fA-F]{8,40}$")
DETAIL_DUR_RE = re.compile(r"时长:\s*<span[^>]*>([^<]+)</span>", re.I)
STRENCODE_RE = re.compile(r"strencode2\(\"([^\"]+)\"\)")
MP4_RE = re.compile(r"https?://[^\"']+\.mp4[^\"']*")
MEDIA_TAG_RE = re.compile(r"<(?:video|iframe)[^>]+src=['\"]([^'\"]+)['\"]", re.I)
SRC_QUOTE_RE = re.compile(r"src='([^']+)'")

TITLE_PATTERNS = [
    re.compile(r"<div[^>]+id=['\"]videodetails['\"][^>]*>[\s\S]*?<h4[^>]*>([\s\S]*?)</h4>", re.I),
    re.compile(r"<title>([\s\S]*?)</title>", re.I),
    re.compile(r"<div[^>]+id=['\"]viewvideo-title['\"][^>]*>\s*([^<]{2,300})", re.I),
    re.compile(r"id=['\"]viewvideo-title['\"][^>]*>([\s\S]*?)</div>", re.I),
    re.compile(r"property=['\"]og:title['\"][^>]*content=['\"]([^'\"]+)['\"]", re.I),
    re.compile(r"content=['\"]([^'\"]+)['\"][^>]*property=['\"]og:title['\"]", re.I),
    re.compile(r"<h1[^>]*>([\s\S]*?)</h1>", re.I),
    re.compile(r"class=['\"][^'\"]*login_registerHeader[^'\"]*['\"][^>]*>([\s\S]*?)</h4>", re.I),
    re.compile(r"id=['\"]player_one['\"][^>]*>[\s\S]*?<h4[^>]*>([\s\S]*?)</h4>", re.I),
    re.compile(r"<h4[^>]*>([\s\S]*?)</h4>", re.I),
    re.compile(r"class=['\"][^'\"]*video-title[^'\"]*['\"][^>]*>([\s\S]*?)</div>", re.I),
    re.compile(r"video_?title\s*[=:]\s*['\"]([^'\"]{2,200})['\"]", re.I),
    re.compile(r"<meta[^>]+name=['\"]description['\"][^>]+content=['\"]([^'\"]{2,200})['\"]", re.I),
]

PIC_PATTERNS = [
    re.compile(r"id=['\"]vid['\"][^>]+poster=['\"]([^'\"]+)['\"]", re.I),
    re.compile(r"<video[^>]+poster=['\"]([^'\"]+)['\"]", re.I),
    re.compile(r"property=['\"]og:image['\"][^>]*content=['\"]([^'\"]+)['\"]", re.I),
    re.compile(r"content=['\"]([^'\"]+)['\"][^>]*property=['\"]og:image['\"]", re.I),
    re.compile(r"poster=['\"]([^'\"]+)['\"]", re.I),
    re.compile(r"src=['\"](https?://[^'\"]+thumb[^'\"]+)['\"]", re.I),
]


def format_remarks(meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (BRAND, clean_meta)
    return BRAND


def _entity_char(m, base):
    try:
        return chr(int(m.group(1), base))
    except Exception:
        return m.group(0)


def clean_text(s):
    if not s:
        return ""
    t = str(s)
    for _ in range(3):
        prev = t
        t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        t = t.replace("&quot;", '"').replace("&apos;", "'")
        t = re.sub(r"&nbsp;", " ", t, flags=re.I)
        t = re.sub(r"&#x([0-9a-fA-F]+);", lambda m: _entity_char(m, 16), t)
        t = re.sub(r"&#(\d+);", lambda m: _entity_char(m, 10), t)
        if t == prev:
            break
    try:
        if re.search(r"%[0-9A-Fa-f]{2}", t):
            u = unquote(t)
            if u != t and re.search(r"[一-龥]", u) and not re.search(r"[一-龥]", t):
                t = u
    except Exception:
        pass
    t = re.sub(r"[\r\n\t]", " ", t)
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", t)
    t = re.sub(r"\s{2,}", " ", t)
    t = re.sub(r"^(91\s*porn(\.com)?)\s*[-|_]\s*", "", t, flags=re.I)
    t = re.sub(r"\s*[-|_]\s*(91\s*porn(\.com)?|91p\d+)\s*$", "", t, flags=re.I)
    t = re.sub(r"\s+\d{1,3}:\d{2}(:\d{2})?\s*$", "", t)
    return t.strip()


def valid_title(t, vid):
    if not t:
        return False
    s = str(t).strip()
    if len(s) < 2:
        return False
    if vid and s.lower() == str(vid).lower():
        return False
    if HEX_TITLE_RE.match(s) and re.search(r"[a-fA-F]", s):
        return False
    if not any(ch.isalpha() for ch in s):
        return False
    if s.lower() in TITLE_BLACKLIST:
        return False
    return True


def safe_label(value):
    text = str(value or "").replace("$", "＄").replace("#", "＃")
    return re.sub(r"\s+", " ", text).strip()


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = SITE_NAME
        self.siteUrl = DEFAULT_HOST
        self.host = DEFAULT_HOST
        self.brandName = BRAND
        self.brandActor = BRAND_ACTOR
        self.brandDirector = BRAND_DIRECTOR
        self.lineName = LINE_NAME
        self.pageSize = PAGE_SIZE
        self.options = {}
        self._titles = {}
        self._user_cookie = ""
        self._img_cache = {}

    def init(self, extend=""):
        host = ""
        cookie = ""
        if isinstance(extend, dict):
            host = str(extend.get("host") or "").strip()
            cookie = str(extend.get("cookie") or "").strip()
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        host = str(data.get("host") or "").strip()
                        cookie = str(data.get("cookie") or "").strip()
                except Exception:
                    host = ""
            else:
                host = text
        if host.startswith("http"):
            self.host = host.rstrip("/")
        else:
            self.host = DEFAULT_HOST
        self.siteUrl = self.host
        self._user_cookie = cookie
        self._titles = {}
        self._img_cache = {}
        return None

    def _is_gated(self, html_text):
        return bool(html_text) and GATE_MARKER in html_text

    def _is_missing(self, html_text):
        return bool(html_text) and MISSING_MARKER in html_text

    def _is_challenge(self, html_text):
        if not html_text:
            return False
        return "Just a moment" in html_text or "challenges.cloudflare.com" in html_text

    def _decode(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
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
        return raw.decode("utf-8", "ignore")

    def _fetch(self, path_or_url, is_detail):
        if path_or_url.startswith("http"):
            url = path_or_url
        elif path_or_url.startswith("//"):
            url = "https:" + path_or_url
        else:
            url = self.host + path_or_url
        cookie_header = self._user_cookie or COOKIE
        full_headers = {
            "User-Agent": UA,
            "Referer": self.host + "/index.php",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh-Hans;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Cookie": cookie_header,
        }
        if not is_detail:
            full_headers["X-Requested-With"] = "XMLHttpRequest"
        header_sets = [
            full_headers,
            {"User-Agent": UA, "Referer": self.host + "/", "Cookie": cookie_header},
        ]
        last_err = None
        last_code = 0
        for headers in header_sets:
            try:
                resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception as e:
                last_err = e
                continue
            if resp.get("error"):
                last_err = RuntimeError(str(resp.get("error")))
                continue
            code = int(resp.get("code") or 0)
            last_code = code
            text = self._decode(resp)
            if code < 400 and text:
                return text
            if code >= 400:
                last_err = RuntimeError("请求失败（HTTP %s）" % code)
            elif not text:
                last_err = RuntimeError("请求失败（空响应）")
        if last_err is not None:
            raise last_err
        raise RuntimeError("请求失败（HTTP %s）" % last_code)

    def _format_poster(self, raw_url):
        if not raw_url:
            return ""
        raw = str(raw_url).strip().replace("&amp;", "&")
        full = raw
        if full.startswith("//"):
            full = "https:" + full
        elif full.startswith("/"):
            full = self.host + full
        elif not full.startswith("http"):
            full = "https://" + full
        return self.proxyUrl({"img": full})

    def _remember_title(self, vid, title):
        if vid and title:
            self._titles[vid] = title

    def _known_title(self, vid):
        t = self._titles.get(vid) or ""
        if t and valid_title(t, vid):
            return t
        return ""

    def _card_title(self, chunk, vid):
        cands = []
        m = VNAME_RE.search(chunk)
        if m:
            cands.append(m.group(1))
        m = SPAN_TITLE_RE.search(chunk)
        if m:
            inner_txt = TAG_RE.sub("", m.group(1)).strip()
            if inner_txt:
                cands.append(inner_txt)
            tm = TITLE_ATTR_RE.search(m.group(1))
            if tm:
                cands.append(tm.group(1))
        m = LINK_TITLE_RE.search(chunk)
        if m:
            cands.append(m.group(1))
        m = VT_DIV_RE.search(chunk)
        if m:
            ta = A_TITLE_RE.search(m.group(1))
            tt = A_TEXT_RE.search(m.group(1))
            if ta:
                cands.append(ta.group(1))
            if tt:
                cands.append(tt.group(1))
        tl_re = re.compile(
            r"<a[^>]+href=['\"][^'\"]*viewkey=" + re.escape(vid) + r"[^'\"]*['\"][^>]*>([^<]{4,100})</a>",
            re.I,
        )
        m = tl_re.search(chunk)
        if m:
            cands.append(m.group(1))
        m = ALT_RE.search(chunk)
        if m:
            cands.append(m.group(1))
        for cand in cands:
            cleaned = clean_text(cand)
            if valid_title(cleaned, vid):
                return cleaned
        return ""

    def _parse_list(self, html_text):
        items = []
        if not html_text:
            return items
        seen = set()
        for m in CARD_RE.finditer(html_text):
            chunk = m.group(1)
            vk = VIEWKEY_RE.search(chunk)
            if not vk:
                continue
            vid = vk.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            tm = THUMB_RE1.search(chunk) or THUMB_RE2.search(chunk)
            raw_thumb = tm.group(1) if tm else ""
            dm = DUR_RE1.search(chunk) or DUR_RE2.search(chunk)
            duration = clean_text(dm.group(1)) if dm else ""
            status = format_remarks(duration) if duration else format_remarks("正片")
            title = self._card_title(chunk, vid)
            if not title:
                title = self._known_title(vid)
            if not title:
                title = "视频 " + vid[-6:]
            self._remember_title(vid, title)
            items.append({
                "vod_id": vid + "@@" + quote(title, safe=""),
                "vod_name": title,
                "vod_pic": self._format_poster(raw_thumb),
                "vod_remarks": status,
                "style": {"type": "rect", "ratio": PIC_RATIO},
            })
        return items

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page, msg=""):
        result = {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if msg:
            result["msg"] = msg
        return result

    def _page_form(self, items, page):
        if items:
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        return self._empty(page)

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": cname} for cid, cname, _q in CLASSES]
        return {"class": classes}

    def homeVideoContent(self):
        try:
            html_text = self._fetch("/v.php?next=watch&page=1", False)
        except Exception:
            return {"list": []}
        items = self._parse_list(html_text)
        if len(items) > PAGE_SIZE:
            items = items[:PAGE_SIZE]
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        if tid not in CLASS_MAP:
            return self._empty(page)
        try:
            html_text = self._fetch("/v.php?" + CLASS_MAP[tid] + "&page=" + str(page), False)
        except Exception:
            return self._empty(page, "分类请求失败，请稍后重试")
        items = self._parse_list(html_text)
        return self._page_form(items, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        kw = str(key or "").strip()
        if not kw:
            return self._empty(page)
        try:
            html_text = self._fetch(
                "/search_result.php?search_id=" + quote(kw, safe="") + "&page=" + str(page), False
            )
        except Exception:
            return self._empty(page, "搜索请求失败，请稍后重试")
        items = self._parse_list(html_text)
        return self._page_form(items, page)

    def _extract_mp4(self, html_text):
        if not html_text:
            return ""
        m = STRENCODE_RE.search(html_text)
        if m:
            try:
                dec = unquote(m.group(1))
                sm = SRC_QUOTE_RE.search(dec)
                if sm:
                    return sm.group(1)
            except Exception:
                pass
        m2 = MP4_RE.search(html_text)
        if m2:
            return m2.group(0)
        m3 = MEDIA_TAG_RE.search(html_text)
        if m3:
            return m3.group(1)
        return ""

    def _pick_title(self, html_text, vid):
        for pat in TITLE_PATTERNS:
            m = pat.search(html_text)
            if not m:
                continue
            t = clean_text(TAG_RE.sub(" ", m.group(1)))
            if valid_title(t, vid):
                return t
        return ""

    def _detail_pic(self, html_text):
        for pat in PIC_PATTERNS:
            m = pat.search(html_text)
            if m:
                return m.group(1).strip()
        return ""

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule,
        ]

    def _banned(self, text):
        if "导演" in text:
            return True
        if "解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text):
            return True
        return False

    def _fold(self, value):
        text = re.sub(r"<[^>]*>", "", str(value if value is not None else ""))
        return re.sub(r"\s+", " ", text).strip()

    def _clean_desc(self, value):
        raw = str(value if value is not None else "")
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = self._fold(line)
            if text and not self._banned(text):
                kept.append(text)
        text = self._fold(" ".join(kept))
        if self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        text = self._fold(value)
        text = text.replace("导演", "导·演")
        return self._fold(text)

    def _structured_body(self, parts):
        clean_parts = []
        for part in parts:
            text = self._summary_field(part)
            if text and not self._banned(text):
                clean_parts.append(text)
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            clean_parts = clean_parts[:-1]
        return ""

    def _summary_body(self, desc_raw, parts):
        desc = self._clean_desc(desc_raw)
        if desc:
            return desc
        return self._structured_body(parts)

    def _detail(self, raw_id):
        raw_id = str(raw_id or "")
        parts = raw_id.split("@@")
        vid = parts[0].strip()
        carried_title = ""
        if len(parts) > 1:
            carried_title = unquote(parts[1])
        if not vid:
            raise ValueError("条目 id 缺失")
        html_text = self._fetch("/view_video.php?viewkey=" + quote(vid, safe=""), True)
        if self._is_challenge(html_text):
            raise RuntimeError("站点返回验证页，请稍后重试")
        if self._is_missing(html_text):
            raise ValueError("未找到该影片")
        title = self._pick_title(html_text, vid)
        if not title:
            if carried_title and valid_title(carried_title, vid):
                title = carried_title
            else:
                title = self._known_title(vid)
        if not title:
            raise RuntimeError("详情解析失败，请稍后重试")
        self._remember_title(vid, title)
        dm = DETAIL_DUR_RE.search(html_text)
        duration = clean_text(dm.group(1)) if dm else ""
        status = format_remarks(duration) if duration else format_remarks("超清正片")
        related = []
        for item in self._parse_list(html_text):
            rid = item["vod_id"].split("@@")[0]
            if rid == vid:
                continue
            related.append(item)
            if len(related) >= 6:
                break
        real_names = []
        for item in related:
            name = item["vod_name"]
            if name and not re.match(r"^视频 [a-z0-9]{6}$", name, re.I):
                real_names.append(name)
            if len(real_names) >= 6:
                break
        gated = self._is_gated(html_text)
        poster = self._format_poster(self._detail_pic(html_text))
        episodes = []
        if gated:
            episodes.append("正片$" + json.dumps({"vid": vid}, ensure_ascii=False))
        else:
            url = self._extract_mp4(html_text)
            if url:
                episodes.append("正片$" + json.dumps({"directUrl": url, "vid": vid}, ensure_ascii=False))
            else:
                episodes.append("正片$" + json.dumps({"vid": vid}, ensure_ascii=False))
        for item in related:
            rid = item["vod_id"].split("@@")[0]
            rname = safe_label(item["vod_name"]) or "相关视频"
            episodes.append(rname + "$" + json.dumps({"vid": rid}, ensure_ascii=False))
        parts = ["标题：" + title, "片源：" + LINE_NAME, "编号：" + vid]
        if gated:
            parts.append("提示：" + GATE_MSG)
        if real_names:
            parts.append("相关推荐：" + "、".join(real_names[:6]))
        lines = self._brand_block()
        body = self._summary_body("", parts)
        if body:
            lines.append(body)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_remarks": status,
            "vod_content": "\n".join(lines),
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(episodes),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        target = ""
        vid = ""
        text = str(id or "")
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                target = str(data.get("directUrl") or "")
                vid = str(data.get("vid") or "")
        except Exception:
            target = ""
        if not target and vid:
            try:
                html_text = self._fetch("/view_video.php?viewkey=" + quote(vid, safe=""), True)
            except Exception:
                return {"parse": 0, "msg": "播放请求失败，请稍后重试"}
            if self._is_challenge(html_text):
                return {"parse": 0, "msg": "站点返回验证页，请稍后重试"}
            if self._is_gated(html_text):
                return {"parse": 0, "msg": GATE_MSG}
            if self._is_missing(html_text):
                return {"parse": 0, "msg": "未找到该影片"}
            target = self._extract_mp4(html_text)
        headers = {"User-Agent": UA, "Referer": self.host + "/"}
        if target:
            path = urlsplit(target).path.lower()
            if path.endswith((".mp4", ".m3u8", ".flv", ".ts")):
                return {"parse": 0, "url": target, "header": headers}
            if target.startswith("http"):
                return {"parse": 1, "url": target, "header": headers}
            return {"parse": 0, "url": target, "header": headers, "format": "hls"}
        web_url = self.host + "/view_video.php?viewkey=" + quote(vid, safe="")
        return {"parse": 1, "url": web_url, "header": headers}

    def _proxy_img(self, url):
        if url in self._img_cache:
            return self._img_cache[url]
        data = b""
        mime = ""
        for _ in range(2):
            try:
                resp = self.net.req(url, {
                    "headers": {"User-Agent": UA, "Referer": self.host + "/"},
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                })
            except Exception:
                continue
            if resp.get("error"):
                continue
            if int(resp.get("code") or 0) >= 400:
                continue
            raw = resp.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            if raw.startswith(b"\x1f\x8b"):
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            if raw:
                data = raw[:IMG_MAX_BYTES]
                resp_headers = resp.get("headers") or {}
                if isinstance(resp_headers, dict):
                    mime = resp_headers.get("Content-Type") or resp_headers.get("content-type") or ""
                break
        if data and not mime:
            if data[:3] == b"\xff\xd8\xff":
                mime = "image/jpeg"
            elif data[:8] == b"\x89PNG\r\n\x1a\n":
                mime = "image/png"
            elif data[:6] in (b"GIF87a", b"GIF89a"):
                mime = "image/gif"
            elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                mime = "image/webp"
            else:
                mime = "image/jpeg"
        if len(self._img_cache) >= IMG_CACHE_MAX:
            self._img_cache.clear()
        self._img_cache[url] = (data, mime)
        return (data, mime)

    def proxy(self, params):
        img = ""
        if isinstance(params, dict):
            v = params.get("img") or ""
            img = v[0] if isinstance(v, list) else v
        if not img:
            return [404, "text/plain; charset=utf-8", b"", {}]
        data, mime = self._proxy_img(unquote(str(img)))
        if not data:
            return [404, "text/plain; charset=utf-8", b"", {}]
        return [200, mime, data, {}]

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def destroy(self):
        self.options = {}
        self._titles = {}
        self._img_cache = {}
        return None

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

