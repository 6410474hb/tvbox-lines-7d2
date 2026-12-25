# 短剧one FongMi 爬虫 v1.0.0（Rocky，2026-12-08）
import base64
import gzip
import html as html_lib
import json
import re
import time
import uuid
import zlib
from urllib.parse import quote, unquote, urlsplit

TIMEOUT_MS = 8000
PAGE_SIZE = 24
DEFAULT_HOST = "https://duanju.one"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
LINE_NAME = "默认线路"
RELATED_NAME = "相关推荐"

TAGS = [
    ("Editor-Choice", "小编推荐"),
    ("girl-dom", "GB向"),
    ("ntr", "NTR"),
    ("sm-ai-dramer", "SM调教"),
    ("Xianxia", "仙侠"),
    ("Humiliation", "凌辱"),
    ("story", "剧情"),
    ("Historical", "古装"),
    ("lesbian", "女同"),
    ("Home", "家庭"),
    ("Fantasy", "幻想"),
    ("outdoor", "户外"),
    ("dark-content", "暗黑"),
    ("school", "校园"),
    ("Workplace", "职场"),
    ("exposure-exhibitionism", "露出"),
]

CATEGORIES = [("all", "剧场"), ("updates", "上新"), ("rankings", "排行版")]
for _slug, _name in TAGS:
    CATEGORIES.append(("tag-" + _slug, _name))

CHARGE_FILTER = {
    "key": "charge",
    "name": "收费类型",
    "init": "",
    "value": [
        {"n": "全部", "v": ""},
        {"n": "免费", "v": "free"},
        {"n": "VIP / 积分", "v": "vip"},
        {"n": "已完结", "v": "completed"},
    ],
}

PERIOD_FILTER = {
    "key": "period",
    "name": "周期",
    "init": "today",
    "value": [
        {"n": "今天", "v": "today"},
        {"n": "昨天", "v": "yesterday"},
        {"n": "近7天", "v": "week"},
    ],
}

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def _fold(value):
    text = html_lib.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _banned(text):
    if "导演" in text:
        return True
    if "已为您解析汇聚" in text:
        return True
    if "━" in text:
        return True
    if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text):
        return True
    return False


def _purify_intro(intro):
    kept = []
    for line in str(intro or "").split("\n"):
        folded = _fold(line)
        if folded and not _banned(folded):
            kept.append(folded)
    joined = " ".join(kept)
    if joined and not _banned(joined):
        return joined[:500]
    return ""


def _structured_body(fields):
    elems = []
    for field in fields:
        folded = _fold(field)
        if folded and not _banned(folded):
            elems.append(folded)
    while elems:
        joined = " · ".join(elems)
        if not _banned(joined):
            return joined
        elems.pop()
    return ""


def _sanitize_ep_name(name):
    text = _fold(name)
    text = text.replace("$", "").replace("#", "")
    return text


def _format_remarks(meta=""):
    clean = _fold(meta)
    if clean:
        return "影视 | " + clean
    return "影视"


def _b64url_encode(text):
    raw = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return raw.replace("+", "-").replace("/", "_").rstrip("=")


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self._cookie = ""
        self._worker = ""

    def init(self, extend=""):
        self.siteUrl = DEFAULT_HOST
        self._cookie = ""
        self._worker = ""
        data = {}
        if isinstance(extend, dict):
            data = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        data = parsed
                except Exception:
                    data = {}
            elif text.startswith("http"):
                data = {"host": text}
        host = str(data.get("host") or "").strip()
        if host:
            if not host.startswith("http"):
                host = "https://" + host
            self.siteUrl = host.rstrip("/")
        self._cookie = str(data.get("cookie") or "").strip()
        worker = str(data.get("workerUrl") or "").strip()
        if worker and worker.lower() != "none":
            if not worker.startswith("http"):
                worker = "https://" + worker
            self._worker = worker.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".mp4", ".m3u8", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def homeContent(self, filter):
        result = {
            "class": [
                {"type_id": cid, "type_name": cname}
                for cid, cname in CATEGORIES
            ]
        }
        if filter:
            filters = {}
            for cid, _cname in CATEGORIES:
                if cid == "updates":
                    filters[cid] = [PERIOD_FILTER]
                elif cid == "rankings":
                    continue
                else:
                    filters[cid] = [CHARGE_FILTER]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        fetched = self._fetch("/")
        if not 200 <= fetched["status"] < 300:
            raise RuntimeError("http " + str(fetched["status"]))
        items = self._parse_cards(fetched["text"])
        if not items and not self._is_list_page(fetched["text"]):
            raise RuntimeError("列表解析失败：页面结构异常")
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        extend = extend if isinstance(extend, dict) else {}
        cid = str(tid or "all").strip()
        if cid in ("updates", "rankings") and page > 1:
            return self._page_form([], page, 1, 0)
        if cid == "updates":
            period = str(extend.get("period") or "today")
            target = "/updates"
            if period and period != "today":
                target += "?period=" + quote(period, safe="")
        elif cid == "rankings":
            target = "/rankings"
        elif cid.startswith("tag-"):
            target = "/tag/" + quote(cid[4:], safe="")
            target += "?page=" + str(page)
            charge = str(extend.get("charge") or "")
            if charge:
                target += "&filter=" + quote(charge, safe="")
        elif cid == "all":
            target = "/?page=" + str(page)
            charge = str(extend.get("charge") or "")
            if charge:
                target += "&filter=" + quote(charge, safe="")
        else:
            raise ValueError("未知分类：" + cid)
        fetched = self._fetch(target)
        if fetched["status"] in (404, 410):
            return self._page_form([], page, 1, 0)
        if not 200 <= fetched["status"] < 300:
            raise RuntimeError("http " + str(fetched["status"]))
        items = self._parse_cards(fetched["text"])
        if not items and not self._is_list_page(fetched["text"]):
            raise RuntimeError("列表解析失败：页面结构异常")
        if cid in ("updates", "rankings"):
            return self._page_form(items, page, 1, 0)
        pagecount = self._parse_pagecount(fetched["text"], page)
        total = self._parse_total(fetched["text"])
        return self._page_form(items, page, pagecount, total)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = _fold(key)
        if not keyword:
            return self._page_form([], page, 1, 0)
        target = "/?q=" + quote(keyword, safe="") + "&page=" + str(page)
        fetched = self._fetch(target)
        if fetched["status"] in (404, 410):
            return self._page_form([], page, 1, 0)
        if not 200 <= fetched["status"] < 300:
            raise RuntimeError("http " + str(fetched["status"]))
        items = self._parse_cards(fetched["text"])
        if not items and not self._is_list_page(fetched["text"]):
            raise RuntimeError("列表解析失败：页面结构异常")
        pagecount = self._parse_pagecount(fetched["text"], page)
        total = self._parse_total(fetched["text"])
        return self._page_form(items, page, pagecount, total)

    def _detail(self, video_id):
        slug = str(video_id or "").strip()
        if not slug:
            raise ValueError("未找到该剧集")
        fetched = self._fetch("/drama/" + quote(slug, safe=""), allow_404=True)
        if fetched["status"] in (404, 410):
            raise ValueError("未找到该剧集")
        if not 200 <= fetched["status"] < 300:
            raise RuntimeError("http " + str(fetched["status"]))
        text = fetched["text"]
        tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", text)
        title = _fold(tm.group(1)) if tm else ""
        episodes = self._parse_episodes(text)
        if not title and not episodes:
            raise ValueError("未找到该剧集")
        if not title or not episodes:
            raise RuntimeError("详情解析失败：标题或选集缺失")
        pm = re.search(r'property="og:image" content="([^"]+)"', text)
        if not pm:
            pm = re.search(r'poster="([^"]+)"', text)
        poster = self._full_url(pm.group(1)) if pm else ""
        intro = self._parse_intro(text)
        tags = self._parse_tags(text)
        related = self._parse_related(text)
        paid_count = 0
        ep_strs = []
        for ep in episodes:
            if ep["paid"]:
                paid_count += 1
            env = json.dumps(
                {"slug": slug, "kind": ep["kind"], "key": ep["key"]},
                ensure_ascii=False,
            )
            ep_strs.append(_sanitize_ep_name(ep["name"]) + "$" + env)
        play_from = LINE_NAME
        play_url = "#".join(ep_strs)
        if related:
            rel_strs = []
            for item in related:
                rel_strs.append(
                    _sanitize_ep_name(item["title"]) + "$rel:" + item["slug"]
                )
            play_from = LINE_NAME + "$$$" + RELATED_NAME
            play_url = play_url + "$$$" + "#".join(rel_strs)
        meta = "共" + str(len(episodes)) + "集"
        meta += " · 部分付费" if paid_count else " · 全部免费"
        vod = {
            "vod_id": slug,
            "vod_name": title,
            "vod_pic": self._pic_url(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_year": "",
            "vod_remarks": _format_remarks(meta),
            "vod_actor": BRAND_ACTOR,
            "vod_director": BRAND_DIRECTOR,
            "vod_content": self._summary(title, intro, tags, slug, related),
            "vod_play_from": play_from,
            "vod_play_url": play_url,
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
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "")
        if raw.startswith("rel:"):
            return self._resolve_related(raw[4:])
        slug = ""
        kind = "ep"
        key = ""
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                slug = str(data.get("slug") or "")
                kind = str(data.get("kind") or "ep")
                key = str(data.get("key") or "")
        except Exception:
            slug = ""
        if not slug or not key:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        return self._resolve_episode(slug, kind, key)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        params = params if isinstance(params, dict) else {}
        if str(params.get("type") or "") != "img":
            return [404, "text/plain; charset=utf-8", "not found"]
        target = str(params.get("url") or "")
        if not target.startswith("http"):
            return [404, "text/plain; charset=utf-8", "bad url"]
        try:
            fetched = self._fetch(target, raw=True)
        except Exception:
            return [502, "text/plain; charset=utf-8", "fetch failed"]
        body = fetched["bytes"] or b""
        if not 200 <= fetched["status"] < 300 or not body:
            return [502, "text/plain; charset=utf-8", "fetch failed"]
        if len(body) > 20 * 1024 * 1024:
            return [502, "text/plain; charset=utf-8", "too large"]
        mime = self._image_mime(body)
        if not mime:
            return [502, "text/plain; charset=utf-8", "not image"]
        return [200, mime, body]

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def _page_form(self, items, page, pagecount, total):
        if not items:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        result = {
            "list": items,
            "page": page,
            "pagecount": pagecount if pagecount >= page else page,
            "limit": PAGE_SIZE,
        }
        if total:
            result["total"] = total
        return result

    def _is_list_page(self, text):
        return (
            "drama-grid" in text
            or "filter-row" in text
            or "部作品" in text
            or "updates-page" in text
            or "rankings-heading" in text
        )

    def _parse_pagecount(self, text, page):
        pages = [int(x) for x in re.findall(r"[?&]page=(\d+)", text)]
        if pages:
            return max(max(pages), page)
        return page

    def _parse_total(self, text):
        m = re.search(r"(\d+)\s*部作品", text)
        return int(m.group(1)) if m else 0

    def _brand_block(self):
        rule = ""
        for _i in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: " + self.siteUrl,
            rule,
        ]

    def _summary(self, title, intro, tags, slug, related):
        body = _purify_intro(intro)
        if not body:
            fields = [title]
            if tags:
                fields.append(tags[0])
            fields.append("短剧one")
            fields.append(slug)
            rel_names = []
            for item in related[:6]:
                rel_names.append(item["title"])
            if rel_names:
                fields.append("相关推荐：" + "、".join(rel_names))
            body = _structured_body(fields)
        lines = self._brand_block()
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _full_url(self, target):
        url = str(target or "").strip()
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("http"):
            return url
        return self.siteUrl + (url if url.startswith("/") else "/" + url)

    def _pic_url(self, poster):
        if not poster:
            return ""
        try:
            return self.proxyUrl({"type": "img", "url": poster})
        except Exception:
            return poster + "@Referer=" + quote(self.siteUrl + "/", safe="")

    def _card(self, slug, title, cover, count_text, badge, tags, extra=""):
        meta = ""
        if count_text:
            meta = count_text + "集"
        if badge and badge != "免费":
            meta = (meta + " · " + badge) if meta else badge
        if extra:
            meta = (meta + " · " + extra) if meta else extra
        item = {
            "vod_id": slug,
            "vod_name": title,
            "vod_pic": self._pic_url(self._full_url(cover)),
            "vod_remarks": _format_remarks(meta),
        }
        if tags:
            item["vod_class"] = ",".join(tags)
        return item

    def _card_tags(self, inner, div_class, tag_name):
        tags = []
        tg = re.search(
            r'<div class="' + div_class + r'">([\s\S]*?)</div>', inner
        )
        if tg:
            for m in re.finditer(r"<" + tag_name + r"[^>]*>([^<]+)</" + tag_name + r">", tg.group(1)):
                value = _fold(m.group(1))
                if value:
                    tags.append(value)
        return tags

    def _parse_cards(self, text):
        items = []
        seen = {}
        for m in re.finditer(
            r'<a class="drama-card" href="[^"]*/drama/([^"/]+)">([\s\S]*?)</a>',
            text,
        ):
            slug = m.group(1)
            inner = m.group(2)
            if slug in seen:
                continue
            tm = re.search(r"<h2>([^<]*)</h2>", inner)
            title = _fold(tm.group(1)) if tm else ""
            if not title:
                continue
            seen[slug] = 1
            im = re.search(r'<img src="([^"]+)"', inner)
            bm = re.search(r'<span class="badge (?:free|paid)">([^<]*)</span>', inner)
            cm = re.search(r'<span class="episode-count">(\d+)\s*集</span>', inner)
            items.append(
                self._card(
                    slug,
                    title,
                    im.group(1) if im else "",
                    cm.group(1) if cm else "",
                    _fold(bm.group(1)) if bm else "",
                    self._card_tags(inner, "card-tags", "span"),
                )
            )
        if items:
            return items
        items = self._parse_update_cards(text, seen)
        if items:
            return items
        items = self._parse_ranking_cards(text, seen)
        if items:
            return items
        return self._parse_cards_fallback(text, seen)

    def _parse_update_cards(self, text, seen):
        items = []
        for m in re.finditer(
            r'<article class="update-card">([\s\S]*?)</article>', text
        ):
            inner = m.group(1)
            sm = re.search(
                r'class="update-detail" href="[^"]*/drama/([^"/]+)"', inner
            )
            tm = re.search(r"<h3><a[^>]*>([^<]*)</a></h3>", inner)
            if not sm or not tm:
                continue
            slug = sm.group(1)
            title = _fold(tm.group(1))
            if not title or slug in seen:
                continue
            seen[slug] = 1
            im = re.search(r'<img src="([^"]+)"', inner)
            bm = re.search(
                r'<span class="update-access-badge">([^<]*)</span>', inner
            )
            cm = re.search(r"共\s*(\d+)\s*集", inner)
            rm = re.search(r'<p class="update-range">([\s\S]*?)</p>', inner)
            items.append(
                self._card(
                    slug,
                    title,
                    im.group(1) if im else "",
                    cm.group(1) if cm else "",
                    _fold(bm.group(1)) if bm else "",
                    self._card_tags(inner, "update-tags", "a"),
                    _fold(rm.group(1)) if rm else "",
                )
            )
        return items

    def _parse_ranking_cards(self, text, seen):
        items = []
        for m in re.finditer(
            r'<a class="ranking-link" href="[^"]*/drama/([^"/]+)">([\s\S]*?)</a>',
            text,
        ):
            slug = m.group(1)
            inner = m.group(2)
            if slug in seen:
                continue
            tm = re.search(r"<h3>([^<]*)</h3>", inner)
            title = _fold(tm.group(1)) if tm else ""
            if not title:
                continue
            seen[slug] = 1
            im = re.search(r'<img src="([^"]+)"', inner)
            cm = re.search(r"(\d+)\s*个分集", inner)
            badge = ""
            for sm in re.finditer(r"<span[^>]*>([^<]*)</span>", inner):
                value = _fold(sm.group(1))
                if value in ("免费", "部分付费", "付费"):
                    badge = value
            pm = re.search(r"<b>([\d,]+)</b><span>次播放</span>", inner)
            extra = (pm.group(1) + "次播放") if pm else ""
            items.append(
                self._card(
                    slug,
                    title,
                    im.group(1) if im else "",
                    cm.group(1) if cm else "",
                    badge,
                    [],
                    extra,
                )
            )
        return items

    def _parse_cards_fallback(self, text, seen):
        items = []
        for m in re.finditer(
            r'<a[^>]+href="[^"]*/drama/([^"/]+)"[^>]*>([\s\S]*?)</a>', text
        ):
            slug = m.group(1)
            tag = m.group(0)[: m.group(0).index(">") + 1]
            if slug in seen:
                continue
            if "/ep/" in tag or "/special/" in tag:
                continue
            title = self._fallback_title(tag, m.group(2))
            if not title:
                continue
            seen[slug] = 1
            im = re.search(r'<img[^>]+src="([^"]+)"', m.group(2))
            items.append(
                self._card(slug, title, im.group(1) if im else "", "", "", [])
            )
        return items

    def _fallback_title(self, tag, inner):
        tt = re.search(r'title="([^"]*)"', tag)
        if tt and _fold(tt.group(1)):
            return _fold(tt.group(1))
        h2 = re.search(r"<h2[^>]*>([^<]*)</h2>", inner)
        if h2 and _fold(h2.group(1)):
            return _fold(h2.group(1))
        tc = re.search(r'class="[^"]*title[^"]*"[^>]*>([^<]+)<', inner)
        if tc and _fold(tc.group(1)):
            return _fold(tc.group(1))
        text = _fold(inner)
        for mark in ("免费", "部分付费", "付费", "需权益"):
            at = text.find(mark)
            if at > 0:
                text = text[:at]
        return text[:40].strip()

    def _parse_episodes(self, text):
        episodes = []
        seen = {}

        def push(kind, key, paid):
            uid = kind + ":" + key
            if uid in seen:
                return
            seen[uid] = 1
            if kind == "special":
                name = "特辑" + key.replace("sp-", "")
            else:
                name = "第" + key + "集"
            if paid:
                name += "（需权益）"
            episodes.append(
                {"kind": kind, "key": key, "paid": paid, "name": name}
            )

        for m in re.finditer(
            r'<a class="[^"]*episode-(free|paid)" href="[^"]*/(ep|special)/([A-Za-z0-9-]+)"[^>]*>',
            text,
        ):
            push(m.group(2), m.group(3), m.group(1) == "paid")
        for m in re.finditer(
            r'<a[^>]+href="[^"]*/special/([A-Za-z0-9-]+)"[^>]*>([\s\S]*?)</a>',
            text,
        ):
            push("special", m.group(1), "需权益" in _fold(m.group(2)))
        episodes.sort(
            key=lambda ep: (
                0 if ep["kind"] == "ep" else 1,
                int(ep["key"].replace("sp-", "") or 0)
                if ep["key"].replace("sp-", "").isdigit()
                else 0,
            )
        )
        return episodes

    def _parse_related(self, text):
        related = []
        for m in re.finditer(
            r'<a class="related-drama" href="/drama/([^"]+)" title="([^"]*)"[^>]*>[\s\S]*?<img class="related-drama-cover" src="([^"]+)"',
            text,
        ):
            related.append(
                {
                    "slug": m.group(1),
                    "title": _fold(m.group(2)),
                    "cover": m.group(3),
                }
            )
        return related

    def _parse_intro(self, text):
        intro = ""
        dm = re.search(r'drama-description-content">([\s\S]*?)</div>', text)
        if dm:
            lines = []
            for para in dm.group(1).split("</p>"):
                value = _fold(para)
                if value:
                    lines.append(value)
            intro = "\n".join(lines)
        if not intro:
            og = re.search(r'property="og:description" content="([^"]*)"', text)
            if og:
                intro = re.sub(
                    r"^《[^》]*》第\s*\d+\s*集。", "", _fold(og.group(1))
                )
        return intro

    def _parse_tags(self, text):
        tags = []
        tg = re.search(r'series-tags">([\s\S]*?)</div>', text)
        if tg:
            for m in re.finditer(r"<a[^>]*>([^<]+)</a>", tg.group(1)):
                value = _fold(m.group(1))
                if value:
                    tags.append(value)
        return tags

    def _resolve_related(self, slug):
        slug = str(slug or "").strip()
        if not slug:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        try:
            fetched = self._fetch("/drama/" + quote(slug, safe=""), allow_404=True)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放地址获取失败"}
        if fetched["status"] in (404, 410):
            return {"parse": 0, "url": "", "msg": "未找到该剧集"}
        episodes = self._parse_episodes(fetched["text"])
        if not episodes:
            return {"parse": 0, "url": "", "msg": "未找到选集"}
        return self._resolve_episode(slug, episodes[0]["kind"], episodes[0]["key"])

    def _resolve_episode(self, slug, kind, key):
        segment = "special" if kind == "special" else "ep"
        ep_url = (
            self.siteUrl
            + "/drama/"
            + quote(slug, safe="")
            + "/"
            + segment
            + "/"
            + quote(key, safe="")
        )
        try:
            page = self._fetch(
                ep_url, allow_404=True, cookie=bool(self._cookie)
            )
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放地址获取失败"}
        if page["status"] in (404, 410):
            return {"parse": 0, "url": "", "msg": "未找到该集"}
        if not 200 <= page["status"] < 300:
            return {
                "parse": 0,
                "url": "",
                "msg": "播放页请求失败（HTTP " + str(page["status"]) + "）",
            }
        ep_id = self._episode_id_from_page(page["text"])
        locked = (
            "需要观看权益" in page["text"]
            or 'data-player-can-watch="0"' in page["text"]
        )
        if ep_id:
            grant = self._grant_src(ep_id, ep_url)
            if grant["kind"] == "gone":
                return {"parse": 0, "url": "", "msg": "未找到该集"}
            if grant["kind"] == "src":
                return self._direct_result(grant["url"], ep_url)
        elif not locked:
            return {"parse": 0, "url": "", "msg": "播放解析失败：未找到播放信息"}
        if not self._cookie:
            return {
                "parse": 0,
                "url": "",
                "msg": "该集为付费集，需站方 VIP 或积分购买整部，并在 ext 中填入登录 Cookie 后重试",
            }
        if not ep_id:
            ep_id = self._episode_id_from_list(slug, kind, key)
        if not ep_id:
            return {
                "parse": 0,
                "url": "",
                "msg": "未能取得该集播放信息，请确认登录 Cookie 有效后重试",
            }
        return self._session_result(ep_id, ep_url, page["text"])

    def _episode_id_from_page(self, text):
        m = re.search(r'data-public-media-url="[^"]*/player/public-media/(\d+)"', text)
        if m:
            return m.group(1)
        m = re.search(r'data-playback-episode="(\d+)"', text)
        if m:
            return m.group(1)
        m = re.search(r'"episodeId":(\d+)', text)
        if m:
            return m.group(1)
        return ""

    def _episode_id_from_list(self, slug, kind, key):
        started = time.time()
        try:
            fetched = self._fetch(
                "/drama/" + quote(slug, safe=""), allow_404=True, cookie=True
            )
        except Exception:
            return ""
        episodes = self._parse_episodes(fetched["text"])
        target = None
        for ep in episodes:
            if ep["kind"] == kind and ep["key"] == key:
                target = ep
                break
        if not target:
            return ""
        anchor = self._episode_id_from_page(fetched["text"])
        if not anchor:
            return ""
        segment = "special" if kind == "special" else "ep"
        for page_no in range(1, 5):
            if time.time() - started > 9:
                return ""
            try:
                listing = self._fetch(
                    "/player/drama/"
                    + quote(slug, safe="")
                    + "/list/"
                    + anchor
                    + "?page="
                    + str(page_no),
                    allow_404=True,
                    cookie=True,
                )
            except Exception:
                return ""
            for m in re.finditer(
                r'<a[^>]+href="[^"]*/(ep|special)/([A-Za-z0-9-]+)"[^>]*>',
                listing["text"],
            ):
                if m.group(1) == segment and m.group(2) == key:
                    dm = re.search(r'data-[a-z-]*id="(\d+)"', m.group(0))
                    if not dm:
                        dm = re.search(r"public-media/(\d+)", m.group(0))
                    if dm:
                        return dm.group(1)
            if "?page=" + str(page_no + 1) not in listing["text"]:
                break
        return ""

    def _grant_src(self, ep_id, ep_url):
        target = self.siteUrl + "/player/public-media/" + ep_id + "/grant"
        page = self._fetch(target, referer=ep_url, allow_404=True)
        if page["status"] in (404, 410):
            return {"kind": "gone"}
        if not 200 <= page["status"] < 300:
            raise RuntimeError("播放授权请求失败（HTTP " + str(page["status"]) + "）")
        try:
            data = json.loads(page["text"] or "")
        except Exception:
            raise RuntimeError("播放授权响应解析失败")
        if isinstance(data, dict):
            src = str(data.get("src") or "")
            if src.startswith("http"):
                return {"kind": "src", "url": src}
        return {"kind": "paid"}

    def _wrap_cdn(self, url):
        if not self._worker:
            return url
        if not url.startswith("https://cdn.duanju.one/"):
            return url
        return self._worker + "/m/ep.mp4?u=" + _b64url_encode(url)

    def _direct_result(self, url, ep_url):
        headers = {
            "User-Agent": UA,
            "Referer": ep_url,
            "Origin": self.siteUrl,
        }
        return {"parse": 0, "url": self._wrap_cdn(url), "header": headers}

    def _session_result(self, ep_id, ep_url, page_text):
        csrf = ""
        cm = re.search(r'name="csrf-token" content="([^"]+)"', page_text)
        if cm:
            csrf = cm.group(1)
        if not csrf:
            try:
                ctx = self._fetch(
                    "/player/context/" + ep_id,
                    referer=ep_url,
                    cookie=True,
                    allow_404=True,
                )
            except Exception:
                return {"parse": 0, "url": "", "msg": "播放会话准备失败"}
            if ctx["status"] in (401, 403, 419):
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "登录已失效，请重新填写登录 Cookie",
                }
            if not 200 <= ctx["status"] < 300:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "播放会话准备失败（HTTP " + str(ctx["status"]) + "）",
                }
            try:
                data = json.loads(ctx["text"] or "")
                if isinstance(data, dict):
                    csrf = str(data.get("csrf") or "")
            except Exception:
                csrf = ""
        if not csrf:
            return {"parse": 0, "url": "", "msg": "播放会话准备失败：未取得校验令牌"}
        inst = "fongmi-" + uuid.uuid4().hex[:24]
        payload = {
            "episode": int(ep_id),
            "player": inst,
            "instance": inst,
            "sequence": 1,
            "attempt": 1,
            "replace": False,
        }
        try:
            res = self._post_json(
                "/player/sessions/acquire", payload, ep_url, csrf
            )
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放会话建立失败"}
        status = res["status"]
        text = res["text"]
        if status == 429:
            if "vip_daily_playback_limit" in text:
                return {"parse": 0, "url": "", "msg": "VIP 今日播放额度已用完，请明日再试"}
            return {"parse": 0, "url": "", "msg": "今日观看额度已用完，请明日再试或升级会员"}
        if status == 409:
            return {
                "parse": 0,
                "url": "",
                "msg": "已有其他设备或页面正在播放，请先停止其他播放后重试",
            }
        if status in (401, 403, 419):
            return {
                "parse": 0,
                "url": "",
                "msg": "登录已失效，请重新填写登录 Cookie",
            }
        if not 200 <= status < 300:
            return {
                "parse": 0,
                "url": "",
                "msg": "播放会话建立失败（HTTP " + str(status) + "）",
            }
        try:
            data = json.loads(text or "")
        except Exception:
            data = None
        src = ""
        if isinstance(data, dict):
            src = str(data.get("src") or "")
        if src.startswith("/"):
            src = self.siteUrl + src
        if not src.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放会话建立失败：未取得播放地址"}
        headers = {
            "User-Agent": UA,
            "Referer": ep_url,
            "Origin": self.siteUrl,
        }
        if urlsplit(src).netloc == urlsplit(self.siteUrl).netloc:
            headers["Cookie"] = self._cookie
        return {"parse": 0, "url": src, "header": headers}

    def _image_mime(self, body):
        if body.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if body.startswith(b"\x89PNG"):
            return "image/png"
        if body.startswith(b"GIF8"):
            return "image/gif"
        if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _header_value(self, headers, name):
        if not isinstance(headers, dict):
            return ""
        for key in headers:
            if str(key).lower() == name.lower():
                value = headers[key]
                if isinstance(value, list):
                    return str(value[0]) if value else ""
                return str(value)
        return ""

    def _decode_body(self, resp):
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        enc = self._header_value(resp.get("headers"), "Content-Encoding")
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
        return text, raw

    def _is_challenge(self, text, status):
        if re.search(r"<title>[^<]*Just a moment", text):
            return True
        if re.search(r"<title>[^<]*Attention Required", text):
            return True
        if (
            status in (403, 503)
            and "challenge-platform" in text
            and "drama-card" not in text
            and "data-series-player" not in text
        ):
            return True
        if "Sorry, you have been blocked" in text:
            return True
        return False

    def _fetch(self, target, referer="", allow_404=False, cookie=False, raw=False):
        url = target if target.startswith("http") else self._full_url(target)
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if cookie and self._cookie:
            headers["Cookie"] = self._cookie
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(
                    url,
                    {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3},
                )
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                raise RuntimeError(last_err or "网络请求失败")
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                raise RuntimeError(last_err)
            status = int(resp.get("code", 0) or 0)
            text, body = self._decode_body(resp)
            if self._is_challenge(text, status):
                if attempt == 0:
                    continue
                raise RuntimeError("站点触发人机验证，暂时无法访问，请稍后重试")
            if status in (429, 451) and attempt == 0:
                continue
            if allow_404 and status in (404, 410):
                return {"status": status, "text": text, "bytes": body}
            if not 200 <= status < 300 and not raw:
                if status in (404, 410):
                    return {"status": status, "text": text, "bytes": body}
            return {"status": status, "text": text, "bytes": body}
        raise RuntimeError(last_err or "网络请求失败")

    def _post_json(self, target, payload, referer, csrf):
        url = target if target.startswith("http") else self._full_url(target)
        headers = {
            "User-Agent": UA,
            "Referer": referer,
            "Content-Type": "application/json",
            "X-CSRF-TOKEN": csrf,
            "X-Requested-With": "XMLHttpRequest",
            "Cookie": self._cookie,
        }
        resp = self.net.req(
            url,
            {
                "method": "POST",
                "postType": "json",
                "data": payload,
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            },
        )
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        text, _body = self._decode_body(resp)
        return {"status": int(resp.get("code", 0) or 0), "text": text}

