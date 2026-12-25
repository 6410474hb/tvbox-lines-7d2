# 2048核基地 FongMi 爬虫 v1.1.2（Roman，2026-12-04）

import json
import re
import time
from urllib.parse import quote, unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

DEFAULT_HOST = "https://s7t8u9v0.luanlunba15.cc"
DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
PUBLISH_PAGES = [
    "https://www.luanlunba.cc",
    "https://s7t8u9v0.luanlunba13.cc",
    "https://s7t8u9v0.luanlunba14.cc",
]
LINE_NAME = "正片"
TIMEOUT_MS = 8000
PROBE_TIMEOUT_MS = 4000
HOST_CACHE_TTL = 21600
HOST_FAIL_TTL = 300
DISCOVERY_BUDGET_S = 6.0
PROBE_CANDIDATE_MAX = 5
DETAIL_FAIL_TEXT = "未找到该影片"
VALIDATOR_FAIL_TEXT = "站点验证未通过，请稍后重试"
NETWORK_FAIL_TEXT = "站点连接失败，请稍后重试"
VALIDATOR_COOKIE_RE = re.compile(
    r"document\.cookie\s*=\s*\"([A-Za-z0-9_\-]*validator[A-Za-z0-9_\-]*)=([^;\"]+)([^\"]*)\"",
    re.I,
)
VALIDATOR_MAX_AGE_RE = re.compile(r"max-age=(\d+)", re.I)
VALIDATOR_VARIANT_RE = re.compile(r"document\.cookie\s*=")
VALIDATOR_DEFAULT_TTL = 600
MEDIA_SUFFIXES = [
    ".m3u8",
    ".mp4",
    ".flv",
    ".ts",
    ".mkv",
    ".webm",
    ".mov",
    ".mpd",
    ".mp3",
    ".m4a",
    ".aac",
    ".ogg",
    ".flac",
    ".wav",
]

CATEGORIES_DATA = [
    ("1", "国产传媒"),
    ("2", "国产剧情"),
    ("58", "网曝黑料"),
    ("3", "特色仓库"),
    ("69", "精品资源"),
    ("78", "热播片库"),
    ("6", "麻豆视频"),
    ("7", "91制片厂"),
    ("8", "天美传媒"),
    ("9", "蜜桃传媒"),
    ("10", "皇家华人"),
    ("11", "星空传媒"),
    ("12", "精东影业"),
    ("20", "乐播传媒"),
    ("57", "兔子先生"),
    ("21", "杏吧原创"),
    ("22", "糖心Vlog"),
    ("24", "玩偶姐姐"),
    ("25", "mini传媒"),
    ("26", "大象传媒"),
    ("30", "成人头条"),
    ("31", "乌鸦传媒"),
    ("60", "国产精品"),
    ("61", "华语AV"),
    ("62", "黑料吃瓜"),
    ("63", "学生合集"),
    ("64", "乱伦精品"),
    ("65", "探花约炮"),
    ("66", "日本无码"),
    ("67", "主播网红"),
    ("37", "国产自拍"),
    ("32", "强奸乱伦"),
    ("33", "女优明星"),
    ("34", "欧美激情"),
    ("28", "重口激情"),
    ("29", "三级伦理"),
    ("35", "剧情动漫"),
    ("15", "SM调教"),
    ("70", "女同性恋"),
    ("71", "日韩无码"),
    ("72", "网曝吃瓜"),
    ("73", "约炮自拍"),
    ("74", "偷拍偷窥"),
    ("75", "日韩主播"),
    ("76", "中文字幕"),
    ("77", "主播诱惑"),
    ("79", "传媒剧情"),
    ("80", "抖阴短片"),
    ("81", "AV解说"),
    ("82", "换脸明星"),
    ("83", "VR视角"),
]

DL_CARD_RE = re.compile(
    r"<dl>[\s\S]*?<dt[^>]*>[\s\S]*?<a[^>]+href=[\"']/voddetail/(\d+)\.html[\"'][^>]*>"
    r"[\s\S]*?<img[^>]+data-original=[\"']([^\"']*)[\"'][^>]*>[\s\S]*?</a>[\s\S]*?</dt>"
    r"[\s\S]*?<dd>[\s\S]*?<a[^>]+href=[\"']/voddetail/\d+\.html[\"'][^>]*>([\s\S]*?)</a>"
    r"[\s\S]*?</dd>[\s\S]*?</dl>",
    re.I,
)
BUTTON_RE = re.compile(
    r"<div[^>]+class=[\"']item[\"'][^>]*>[\s\S]*?<a[^>]+href=[\"'](/vodplay/[0-9_\-]+\.html)[\"'][^>]*>([\s\S]*?)</a>",
    re.I,
)
ALT_BUTTON_RE = re.compile(
    r"href=[\"'](/vodplay/[0-9_\-]+\.html)[\"'][^>]*>([\s\S]*?)</a>",
    re.I,
)


def _encode_uri_component(s):
    return quote(str(s), safe="!*'()")


def _strip_html(s):
    if not s:
        return ""
    out = re.sub(r"<[^>]+>", "", str(s))

    def _dec(m):
        try:
            return chr(int(m.group(1), 10) % 65536)
        except Exception:
            return m.group(0)

    def _hex(m):
        try:
            return chr(int(m.group(1), 16) % 65536)
        except Exception:
            return m.group(0)

    out = re.sub(r"&#([0-9]{1,7});", _dec, out)
    out = re.sub(r"&#x([0-9a-fA-F]{1,6});", _hex, out)
    out = re.sub(r"&nbsp;", " ", out, flags=re.I)
    out = re.sub(r"&amp;", "&", out, flags=re.I)
    out = re.sub(r"&lt;", "<", out, flags=re.I)
    out = re.sub(r"&gt;", ">", out, flags=re.I)
    out = re.sub(r"&quot;", '"', out, flags=re.I)
    out = re.sub(r"&#39;", "'", out, flags=re.I)
    return re.sub(r"\s+", " ", out).strip()


def _format_poster(raw, host):
    pic = str(raw or "").strip()
    if not pic:
        return ""
    if not pic.startswith("http"):
        if pic.startswith("//"):
            pic = "https:" + pic
        else:
            pic = host + (pic if pic.startswith("/") else "/" + pic)
    pic = pic.replace("&amp;", "&")
    return pic + "@Referer=" + _encode_uri_component(host + "/") + "&User-Agent=" + _encode_uri_component(DEFAULT_UA)


def _clean_ep_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


def _director_sanitize(s):
    return str(s or "").replace("导演", "导·演")


def _page_num(pg):
    try:
        page = int(pg)
    except (TypeError, ValueError):
        page = 1
    if page < 1:
        page = 1
    return page


def _has_media_suffix(url):
    path = str(url or "").split("?", 1)[0].split("#", 1)[0].lower()
    for suffix in MEDIA_SUFFIXES:
        if path.endswith(suffix):
            return True
    return False


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self._custom_host = ""
        self._active_host = ""
        self._active_host_ts = 0.0
        self._host_fail_ts = 0.0
        self._val_cookies = {}

    def init(self, extend=""):
        raw = ""
        if isinstance(extend, dict):
            raw = str(extend.get("host") or "")
        elif isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("{"):
                try:
                    parsed = json.loads(s)
                except ValueError:
                    parsed = None
                if isinstance(parsed, dict):
                    raw = str(parsed.get("host") or "")
            elif s.startswith("http"):
                raw = s
        custom = raw.strip()
        if custom and custom.startswith("http"):
            self._custom_host = custom.rstrip("/")
            self.siteUrl = self._custom_host
        return None

    def _headers(self, host):
        return {
            "User-Agent": DEFAULT_UA,
            "Referer": host + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }

    def _val_cookie_get(self, host):
        now = time.time()
        entry = self._val_cookies.get(host)
        if entry and entry[1] > now:
            return entry[0]
        local = getattr(self, "local", None)
        if local is not None:
            try:
                saved = local.get("2048:valcookie:" + host, None)
            except Exception:
                saved = None
            if isinstance(saved, dict):
                cookie_str = str(saved.get("cookie") or "")
                try:
                    expire = float(saved.get("expire") or 0)
                except (TypeError, ValueError):
                    expire = 0.0
                if cookie_str and expire > now:
                    self._val_cookies[host] = (cookie_str, expire)
                    return cookie_str
        return ""

    def _val_cookie_set(self, host, cookie_str, ttl):
        expire = time.time() + ttl
        self._val_cookies[host] = (cookie_str, expire)
        local = getattr(self, "local", None)
        if local is not None:
            try:
                local.set("2048:valcookie:" + host, {
                    "cookie": cookie_str,
                    "expire": expire,
                })
            except Exception:
                pass

    def _cookie_replaced(self, existing, cookie_str):
        name = cookie_str.split("=", 1)[0].strip()
        kept = []
        for part in str(existing or "").split(";"):
            piece = part.strip()
            if not piece:
                continue
            if piece.split("=", 1)[0].strip() == name:
                continue
            kept.append(piece)
        kept.append(cookie_str)
        return "; ".join(kept)

    def _validator_variant(self, text):
        if not text or "window.location.reload" not in text:
            return False
        return VALIDATOR_VARIANT_RE.search(text) is not None

    def _validator_challenge(self, text):
        if not text or "window.location.reload" not in text:
            return None
        m = VALIDATOR_COOKIE_RE.search(text)
        if not m:
            return None
        ttl = VALIDATOR_DEFAULT_TTL
        mm = VALIDATOR_MAX_AGE_RE.search(m.group(3) or "")
        if mm:
            try:
                ttl = int(mm.group(1))
            except (TypeError, ValueError):
                ttl = VALIDATOR_DEFAULT_TTL
            if ttl <= 0 or ttl > 86400:
                ttl = VALIDATOR_DEFAULT_TTL
        return {
            "cookie": m.group(1) + "=" + m.group(2),
            "ttl": ttl,
        }

    def _fetch_once(self, url, headers, timeout_ms, deadline=None):
        options = {
            "headers": headers,
            "timeout": timeout_ms,
            "buffer": 3,
        }
        try:
            resp = self.net.req(url, options)
        except Exception:
            resp = {"error": "request failed"}
        if resp.get("error"):
            if url.startswith("https://"):
                fallback_options = options
                if deadline is not None:
                    remaining_ms = int((deadline - time.time()) * 1000)
                    if remaining_ms <= 0:
                        return {
                            "code": -1,
                            "text": "",
                            "validator": False,
                        }
                    fallback_options = {
                        "headers": headers,
                        "timeout": min(timeout_ms, remaining_ms),
                        "buffer": 3,
                    }
                fallback_url = "http://" + url[len("https://"):]
                try:
                    resp2 = self.net.req(fallback_url, fallback_options)
                except Exception:
                    resp2 = {"error": "request failed"}
                if not resp2.get("error"):
                    resp = resp2
                else:
                    return {
                        "code": -1,
                        "text": "",
                        "validator": False,
                    }
            else:
                return {
                    "code": -1,
                    "text": "",
                    "validator": False,
                }
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            text = raw
        elif isinstance(raw, (bytes, bytearray)):
            text = bytes(raw).decode("utf-8", "ignore")
        else:
            text = ""
        return {
            "code": code,
            "text": text,
            "validator": False,
        }

    def _fetch(self, url, host, timeout_ms=TIMEOUT_MS, extra_headers=None, deadline=None):
        headers = self._headers(host)
        if extra_headers:
            headers.update(extra_headers)
        stored = self._val_cookie_get(host)
        if stored:
            existing = headers.get("Cookie") or ""
            if stored.split("=", 1)[0] not in existing:
                headers["Cookie"] = (existing + "; " + stored) if existing else stored
        res = self._fetch_once(url, headers, timeout_ms, deadline)
        challenge = self._validator_challenge(res["text"])
        if challenge is None:
            if self._validator_variant(res["text"]):
                res["validator"] = True
            return res
        self._val_cookie_set(host, challenge["cookie"], challenge["ttl"])
        retry_timeout = timeout_ms
        if deadline is not None:
            remaining_ms = int((deadline - time.time()) * 1000)
            if remaining_ms <= 0:
                res["validator"] = True
                return res
            retry_timeout = min(timeout_ms, remaining_ms)
        retry_headers = dict(headers)
        existing = retry_headers.get("Cookie") or ""
        retry_headers["Cookie"] = self._cookie_replaced(existing, challenge["cookie"])
        res2 = self._fetch_once(url, retry_headers, retry_timeout, deadline)
        if self._validator_challenge(res2["text"]) is not None:
            res2["validator"] = True
        elif self._validator_variant(res2["text"]):
            res2["validator"] = True
        return res2

    def _probe_timeout(self, deadline):
        remaining_ms = int((deadline - time.time()) * 1000)
        if remaining_ms <= 0:
            return 0
        return min(PROBE_TIMEOUT_MS, remaining_ms)

    def _resolve_host(self):
        base = self._custom_host if self._custom_host else DEFAULT_HOST
        if base != DEFAULT_HOST:
            self.siteUrl = base
            return base
        now = time.time()
        if self._active_host and (now - self._active_host_ts) < HOST_CACHE_TTL:
            self.siteUrl = self._active_host
            return self._active_host
        if self._host_fail_ts and (now - self._host_fail_ts) < HOST_FAIL_TTL:
            self.siteUrl = base
            return base
        deadline = now + DISCOVERY_BUDGET_S
        for pub in PUBLISH_PAGES:
            timeout_ms = self._probe_timeout(deadline)
            if timeout_ms <= 0:
                break
            try:
                r1 = self._fetch(pub + "/", pub, timeout_ms, deadline=deadline)
                html1 = r1["text"]
                cookie_str = ""
                mc = re.search(r"document\.cookie\s*=\s*\"([^\"]+)\"", html1)
                if mc and mc.group(1):
                    cookie_str = mc.group(1)
                timeout_ms = self._probe_timeout(deadline)
                if timeout_ms <= 0:
                    break
                ajax_headers = {
                    "X-Requested-With": "XMLHttpRequest",
                }
                if cookie_str:
                    ajax_headers["Cookie"] = cookie_str
                r2 = self._fetch(pub + "/xuexi/data.php", pub, timeout_ms, ajax_headers, deadline)
                text2 = r2["text"]
                candidate_urls = []
                try:
                    d2 = json.loads(text2)
                    if isinstance(d2, dict) and isinstance(d2.get("urls"), list):
                        candidate_urls = d2["urls"]
                except Exception:
                    m_urls = re.findall(r"https?://[a-z0-9]+\.luanlunba\d*\.\w+", text2, re.I)
                    if m_urls:
                        candidate_urls = m_urls
                probed = 0
                for cand in candidate_urls:
                    if probed >= PROBE_CANDIDATE_MAX:
                        break
                    timeout_ms = self._probe_timeout(deadline)
                    if timeout_ms <= 0:
                        break
                    u = str(cand).rstrip("/")
                    if not u.startswith("http"):
                        continue
                    probed += 1
                    try:
                        probe = self._fetch(u + "/", u, timeout_ms, deadline=deadline)
                        p_html = probe["text"]
                        if 200 <= probe["code"] < 300 and (("vodtype" in p_html) or ("voddetail" in p_html)):
                            self._active_host = u
                            self._active_host_ts = time.time()
                            self.siteUrl = u
                            return u
                    except Exception:
                        continue
            except Exception:
                continue
        self._host_fail_ts = time.time()
        self.siteUrl = base
        return base

    def _parse_cards(self, html, host):
        items = []
        if not html:
            return items
        seen = set()
        for m in DL_CARD_RE.finditer(str(html)):
            vid = (m.group(1) or "").strip()
            raw_img = (m.group(2) or "").strip()
            raw_title = (m.group(3) or "").strip()
            if not vid or vid in seen:
                continue
            seen.add(vid)
            title = _strip_html(raw_title)
            if not title:
                title = "片目 " + vid
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": _format_poster(raw_img, host),
                "vod_remarks": "影视 | 超清",
            })
        return items

    def _extract_m3u8_list(self, html):
        urls = []
        if not html:
            return urls
        pm = re.search(r"var\s+player_aaaa\s*=\s*({[\s\S]*?});", str(html))
        if pm and pm.group(1):
            try:
                p_data = json.loads(pm.group(1))
                if isinstance(p_data, dict) and p_data.get("url"):
                    raw_dec = unquote(str(p_data["url"]))
                    if raw_dec.startswith("http"):
                        urls.append(raw_dec)
            except Exception:
                pass
        for dm in re.finditer(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*", str(html), re.I):
            if dm and dm.group(0):
                urls.append(dm.group(0))
        for sm in re.finditer(r"<script[^>]*>([\s\S]*?)</script>", str(html), re.I):
            scr_body = sm.group(1) or ""
            for jm in re.finditer(r"[\"']url[\"']\s*:\s*[\"']([^\"']+\.m3u8[^\"']*)[\"']", scr_body, re.I):
                if jm and jm.group(1):
                    urls.append(jm.group(1))
        clean = []
        seen = set()
        for u in urls:
            if u and u.startswith("http") and u not in seen:
                seen.add(u)
                clean.append(u)
        return clean

    def _brand_block(self, host):
        sep = ""
        for _i in range(28):
            sep += "━"
        lines = [
            "影视交流群: @channel",
            "当前主站: " + host,
            sep,
        ]
        return "\n".join(lines)

    def _page_form(self, page, cards):
        n = len(cards)
        if n == 0:
            return {
                "page": page,
                "pagecount": 1,
                "limit": 1,
                "total": 0,
                "list": [],
            }
        return {
            "page": page,
            "pagecount": page + 1,
            "limit": n,
            "total": page * n,
            "list": cards,
        }

    def homeContent(self, filter):
        classes = []
        for cid, cname in CATEGORIES_DATA:
            classes.append({
                "type_id": cid,
                "type_name": cname,
            })
        return {"class": classes}

    def homeVideoContent(self):
        host = self._resolve_host()
        res = self._fetch(host + "/", host)
        items = self._parse_cards(res["text"], host)
        if len(items) == 0:
            fallback = self._fetch(host + "/vodtype/1.html", host)
            items = self._parse_cards(fallback["text"], host)
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        host = self._resolve_host()
        category_id = str(tid or "").strip() or "1"
        page = _page_num(pg)
        if page > 1:
            target_url = host + "/vodtype/" + category_id + "-" + str(page) + ".html"
        else:
            target_url = host + "/vodtype/" + category_id + ".html"
        res = self._fetch(target_url, host)
        return self._page_form(page, self._parse_cards(res["text"], host))

    def searchContent(self, key, quick, pg="1"):
        host = self._resolve_host()
        keyword = str(key or "").strip()
        page = _page_num(pg)
        target_url = host + "/vodsearch/-------------.html?wd=" + _encode_uri_component(keyword) + "&page=" + str(page)
        res = self._fetch(target_url, host)
        return self._page_form(page, self._parse_cards(res["text"], host))

    def _detail_evidence(self, html):
        if not html:
            return False
        if "/vodplay/" in html:
            return True
        h1m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        h1_text = _strip_html(h1m.group(1)) if h1m and h1m.group(1) else ""
        if h1_text and h1_text != "403 Forbidden" and "data-original" in html:
            return True
        return False

    def _fetch_detail_page(self, detail_url, host):
        res = self._fetch(detail_url, host)
        if 200 <= res["code"] < 300 and self._detail_evidence(res["text"]):
            return res["text"]
        if res.get("validator"):
            raise ValueError(VALIDATOR_FAIL_TEXT)
        if 200 <= res["code"] < 300:
            res2 = self._fetch(detail_url, host)
            if 200 <= res2["code"] < 300 and self._detail_evidence(res2["text"]):
                return res2["text"]
            if res2.get("validator"):
                raise ValueError(VALIDATOR_FAIL_TEXT)
            if 200 <= res2["code"] < 300:
                raise ValueError(DETAIL_FAIL_TEXT)
            raise ValueError(NETWORK_FAIL_TEXT)
        raise ValueError(NETWORK_FAIL_TEXT)

    def _detail(self, raw_id):
        vid = str(raw_id or "").strip()
        if not vid:
            raise ValueError(DETAIL_FAIL_TEXT)
        host = self._resolve_host()
        detail_url = host + "/voddetail/" + vid + ".html"
        html = self._fetch_detail_page(detail_url, host)
        title = ""
        h1m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        if h1m and h1m.group(1):
            title = _strip_html(h1m.group(1))
        if not title:
            tm = re.search(r"<title>([\s\S]*?)</title>", html, re.I)
            if tm and tm.group(1):
                title = _strip_html(tm.group(1))
        if not title:
            title = "影片 " + vid
        poster_raw = ""
        imgm = re.search(r"<img[^>]+data-original=[\"']([^\"']*)[\"'][^>]*>", html, re.I)
        if imgm and imgm.group(1):
            poster_raw = imgm.group(1).strip()
        if not poster_raw:
            ogm = re.search(r"<meta[^>]+property=[\"']og:image[\"'][^>]+content=[\"']([^\"']+)[\"']", html, re.I)
            if ogm and ogm.group(1):
                poster_raw = ogm.group(1).strip()
        poster = _format_poster(poster_raw, host)
        buttons = []
        for bm in BUTTON_RE.finditer(html):
            href = (bm.group(1) or "").strip()
            b_name = _strip_html(bm.group(2) or "")
            if href:
                buttons.append((href, b_name))
        if len(buttons) == 0:
            for bm in ALT_BUTTON_RE.finditer(html):
                href = (bm.group(1) or "").strip()
                b_name = _strip_html(bm.group(2) or "")
                if href:
                    buttons.append((href, b_name))
        if len(buttons) == 0:
            buttons.append(("/vodplay/" + vid + "-1-1.html", "立即播放"))
        episodes = []
        for i, pair in enumerate(buttons):
            href, b_name = pair
            if len(buttons) == 1:
                ep_name = title
            else:
                ep_name = b_name if b_name else ("第 " + str(i + 1) + " 集")
            if href.startswith("http"):
                ep_url = href
            else:
                ep_url = host + (href if href.startswith("/") else "/" + href)
            env = {
                "playUrl": ep_url,
                "itemId": vid,
            }
            episodes.append(_clean_ep_name(ep_name) + "$" + json.dumps(env, ensure_ascii=False))
        body_parts = [
            "标题：" + _director_sanitize(title),
            "片源：" + _director_sanitize(LINE_NAME),
            "编号：" + _director_sanitize(vid),
        ]
        body_line = _director_sanitize(" · ".join(body_parts))
        content = self._brand_block(host) + "\n" + body_line
        vod = {
            "vod_id": str(raw_id),
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "",
            "vod_director": "",
            "vod_remarks": "影视 | 正片",
            "vod_content": content,
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join(episodes),
        }
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            vods = []
            for raw_id in ids:
                vods.append(self._detail(raw_id))
        except ValueError as e:
            return {
                "list": [],
                "msg": str(e),
            }
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "")
        ref = {}
        if raw.startswith("{"):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    ref = parsed
            except Exception:
                ref = {}
        play_page_url = str(ref.get("playUrl") or "")
        item_id = str(ref.get("itemId") or "")
        host = self._resolve_host()
        if not play_page_url:
            if raw.startswith("http"):
                play_page_url = raw
            else:
                play_page_url = host + "/vodplay/" + item_id + "-1-1.html"
        res = self._fetch(play_page_url, host)
        m3u8_list = self._extract_m3u8_list(res["text"])
        headers = {
            "User-Agent": DEFAULT_UA,
            "Referer": host + "/",
        }
        if len(m3u8_list) > 0 and m3u8_list[0].startswith("http"):
            result = {
                "parse": 0,
                "url": m3u8_list[0],
                "header": headers,
            }
            if not _has_media_suffix(m3u8_list[0]):
                result["format"] = "hls"
            return result
        return {
            "parse": 1,
            "url": play_page_url,
            "header": headers,
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

    def destroy(self):
        return None

