# 直播录屏 FongMi 爬虫 v1.1.1（Roman，2026-12-03）
import json
import re
import time

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
DEFAULT_HOST = "https://www.lubosp.com"
HOST_CANDIDATES = [
    "https://www.lubosp.com",
    "https://www.lookluping.xyz",
]
CLASSES = [
    ("new", "最新视频"),
    ("hot", "热门精选"),
    ("zouguang", "走光合集"),
    ("free", "免费视频"),
    ("type01", "抖音快手"),
    ("type01c02", "百万粉丝博主"),
    ("type01c11", "十万粉丝博主"),
    ("type01c12", "高颜值女博主"),
    ("type27", "会议私播"),
    ("type28", "偷拍系列"),
]
VIP_CATS = {
    "type01": "type01",
    "type01c02": "type01/column02",
    "type01c11": "type01/column11",
    "type01c12": "type01/column12",
    "type27": "type27",
    "type28": "toupai/type28",
}
POOL_BASES = [
    "type01",
    "type01/column02",
    "type01/column11",
    "type01/column12",
    "type27",
    "toupai/type28",
    "free",
]
SEARCH_VIP_BASES = [
    "type01",
    "type01/column02",
    "type01/column11",
    "type01/column12",
    "type27",
    "toupai/type28",
]
PATH_GENRES = [
    ("type01/column02", "百万粉丝博主"),
    ("type01/column11", "十万粉丝博主"),
    ("type01/column12", "高颜值女博主"),
    ("toupai/type28", "偷拍系列"),
    ("type27", "会议私播"),
    ("type01", "抖音快手"),
]
SIZE_NEW = 48
SIZE_PAGE = 24
SIZE_HOT = 15
SIZE_SEARCH = 80
FETCH_TIMEOUT = 8000
PROBE_TIMEOUT = 6000
SEARCH_BUDGET = 8.0
POOL_BUDGET = 8.0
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


def _clean_text(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    s = s.replace("&quot;", '"')
    s = re.sub(r"&#0?39;", "'", s)
    s = s.replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", s).strip()


def _wrap_pic(pic, host):
    pic = (pic or "").strip()
    pic = re.sub(r"^[\"']", "", pic)
    pic = re.sub(r"[\"']$", "", pic)
    pic = pic.replace("&amp;", "&")
    if not pic:
        return ""
    if pic.startswith("//"):
        return "https:" + pic
    if not re.match(r"https?://", pic, re.I):
        return (host or "") + (pic if pic.startswith("/") else "/" + pic)
    return pic


def _parse_vip_items(html):
    items = []
    seen = set()
    for li in re.findall(r"<li[^>]*>[\s\S]*?</li>", html or "", re.I):
        im = re.search(r'<img[^>]+(?:data-original|src)="([^"]+)"', li, re.I)
        if not im or "vod.jpg" not in im.group(1):
            continue
        pic = im.group(1).replace("&amp;", "&").strip()
        if pic in seen:
            continue
        name = ""
        hm = re.search(r"<h2[^>]*>([\s\S]*?)</h2>", li, re.I)
        if hm:
            name = _clean_text(hm.group(1))
        if not name:
            tm = re.search(r'<a[^>]+title="([^"]*)"', li, re.I)
            if not tm:
                tm = re.search(r'<img[^>]+alt="([^"]*)"', li, re.I)
            if tm:
                name = tm.group(1).strip()
        if not name or len(name) > 100:
            continue
        am = re.search(r'<a[^>]+href="([^"]+\.html)"', li, re.I)
        path = am.group(1).strip().lstrip("/").split("?")[0] if am else ""
        if path.endswith(".html"):
            path = path[:-5]
        if not re.match(r"^(free/|type|toupai/)", path):
            path = ""
        rm = re.search(r"ico-left[^>]*>([^<]+)<", li, re.I)
        seen.add(pic)
        items.append({
            "vod_id": "vip@" + pic.replace("vod.jpg", "index.m3u8") + "@@" + path,
            "vod_name": name[:50],
            "vod_pic": pic,
            "vod_remarks": rm.group(1).strip() if rm else "",
            "_path": path,
        })
    return items


def _parse_free_items(html, host):
    items = []
    seen = set()
    text = html or ""
    for m in re.finditer(r'<a href="([^"]*?/(\d+)\.html)"([^>]*)>([\s\S]*?)</a>', text, re.I):
        path = m.group(1).strip().lstrip("/")
        if not path.startswith("free/"):
            continue
        vid = m.group(2)
        if vid in seen:
            continue
        tm = re.search(r'title="([^"]*)"', m.group(3), re.I)
        name = tm.group(1).strip() if tm else _clean_text(m.group(4))
        if not name or len(name) > 100:
            continue
        seen.add(vid)
        after = text[m.end():m.end() + 800]
        img = re.search(r'<img[^>]+(?:data-original|original|src)="([^"]+)"', after, re.I)
        items.append({
            "vod_id": path,
            "vod_name": name[:50],
            "vod_pic": _wrap_pic(img.group(1) if img else "", host),
            "vod_remarks": "",
            "_path": path,
        })
    return items


def _parse_buy(html):
    b = re.search(r'buyvideo" classid="(\d+)" xxid="(\d+)"', html or "")
    if not b:
        b = re.search(r'classid="(\d+)"[^>]*xxid="(\d+)"', html or "")
    if b:
        return b.group(1), b.group(2)
    return "26", ""


def _parse_related(html):
    text = html or ""
    idx = text.find("相关推荐")
    if idx < 0:
        return []
    ul = re.search(r"<ul[^>]*>([\s\S]*?)</ul>", text[idx:], re.I)
    if not ul:
        return []
    return _parse_vip_items(ul.group(1))


def _is_detail_page(text):
    if not text or "buyvideo" not in text:
        return False
    if re.search(r"<h1[^>]*>[^<]+</h1>", text, re.I):
        return True
    return bool(re.search(r"<title>[^<]*--", text, re.I))


def _sanitize_element(text):
    folded = re.sub(r"\s+", " ", text or "").strip()
    return folded.replace("导演", "导·演")


def _is_banned_body(text):
    if "\r" in text or "\n" in text:
        return True
    if "已为您解析汇聚" in text or "专线直连" in text:
        return True
    if "导演" in text:
        return True
    if re.search(r"共\s*\d+\s*(集|首|期|部)", text):
        return True
    if re.search(r"━", text):
        return True
    return False


class Spider(BaseSpider):
    _host = None
    _pool = None

    def init(self, extend=""):
        self._host = None
        self._pool = None
        return None

    def destroy(self):
        self._host = None
        self._pool = None
        return None

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _clear_host(self, host):
        if getattr(self, "_host", None) and self._host == host:
            self._host = None

    def _get_host(self):
        if getattr(self, "_host", None):
            return self._host
        batch_items = []
        for cand in HOST_CANDIDATES:
            batch_items.append({
                "url": cand + "/",
                "options": {
                    "headers": {
                        "User-Agent": UA,
                        "Referer": cand + "/",
                    },
                    "timeout": PROBE_TIMEOUT,
                    "buffer": 3,
                },
            })
        try:
            results = self.net.batch(batch_items, 2)
        except Exception:
            results = []
        for cand, resp in zip(HOST_CANDIDATES, results):
            try:
                if not resp or resp.get("error"):
                    continue
                code = resp.get("code") or 0
                body = resp.get("content") or b""
                if 200 <= code < 400 and len(body) > 100:
                    self._host = cand
                    return cand
            except Exception:
                continue
        self._host = DEFAULT_HOST
        return DEFAULT_HOST

    def _fetch(self, target, method="GET", form=None, referer=None):
        host = self._get_host()
        full = target or ""
        if full.startswith("//"):
            full = "https:" + full
        elif full.startswith("/"):
            full = host + full
        headers = {
            "User-Agent": UA,
            "Referer": referer or (host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        options = {
            "headers": headers,
            "timeout": FETCH_TIMEOUT,
            "buffer": 3,
        }
        if method == "POST":
            options["method"] = "POST"
            options["postType"] = "form"
            options["data"] = form or {}
        try:
            resp = self.net.req(full, options)
        except Exception:
            self._clear_host(host)
            raise
        if resp.get("error"):
            self._clear_host(host)
            raise RuntimeError(str(resp["error"]))
        code = resp.get("code") or 0
        if code >= 400:
            self._clear_host(host)
        body = resp.get("content") or b""
        if isinstance(body, bytes):
            text = body.decode("utf-8", errors="replace")
        else:
            text = str(body)
        return {
            "text": text,
            "status": code,
            "host": host,
        }

    def _batch_fetch(self, targets, deadline=None):
        host = self._get_host()
        if deadline is not None:
            out = []
            idx = 0
            while idx < len(targets):
                if time.monotonic() >= deadline:
                    out.extend([None] * (len(targets) - idx))
                    return out
                out.extend(self._batch_fetch(targets[idx:idx + 4]))
                idx += 4
            return out
        batch_items = []
        for target in targets:
            full = target or ""
            if full.startswith("//"):
                full = "https:" + full
            elif full.startswith("/"):
                full = host + full
            batch_items.append({
                "url": full,
                "options": {
                    "headers": {
                        "User-Agent": UA,
                        "Referer": host + "/",
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                    },
                    "timeout": FETCH_TIMEOUT,
                    "buffer": 3,
                },
            })
        try:
            results = self.net.batch(batch_items, 4)
        except Exception:
            return [None] * len(targets)
        out = []
        for resp in results:
            try:
                if not resp or resp.get("error"):
                    out.append(None)
                    continue
                code = resp.get("code") or 0
                if code >= 400:
                    self._clear_host(host)
                body = resp.get("content") or b""
                if isinstance(body, bytes):
                    text = body.decode("utf-8", errors="replace")
                else:
                    text = str(body)
                out.append({
                    "text": text,
                    "status": code,
                    "host": host,
                })
            except Exception:
                out.append(None)
        return out

    def _pub(self, item):
        card = {
            "vod_id": item["vod_id"],
            "vod_name": item["vod_name"],
            "vod_pic": item["vod_pic"],
            "vod_remarks": item["vod_remarks"],
        }
        if item["vod_pic"]:
            card["style"] = {
                "type": "rect",
                "ratio": 0.56,
            }
        return card

    def _page_form(self, items, page, limit, pagecount, total):
        return {
            "list": [self._pub(it) for it in items],
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def _empty_form(self, page, limit):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": limit,
            "total": 0,
        }

    def _known_count(self, items, page, limit):
        n = len(items)
        if n == 0:
            return self._empty_form(page, limit)
        total = (page - 1) * limit + n
        pagecount = page + 1 if n >= limit else page
        return self._page_form(items, page, limit, pagecount, total)

    def _get_pool(self):
        if getattr(self, "_pool", None) is not None:
            return self._pool
        targets = []
        for base in POOL_BASES:
            for pg in (1, 2, 3):
                if pg == 1:
                    targets.append("/" + base + "/")
                else:
                    targets.append("/" + base + "/index_" + str(pg) + ".html")
        results = self._batch_fetch(targets, deadline=time.monotonic() + POOL_BUDGET)
        pool = []
        seen = set()
        base_broken = set()
        for idx, resp in enumerate(results):
            base = POOL_BASES[idx // 3]
            if base in base_broken:
                continue
            if resp is None:
                base_broken.add(base)
                continue
            html = resp["text"]
            if not html or "信息提示" in html[:2000]:
                base_broken.add(base)
                continue
            items = _parse_vip_items(html)
            if not items:
                base_broken.add(base)
                continue
            for it in items:
                if it["vod_id"] not in seen:
                    seen.add(it["vod_id"])
                    pool.append(it)
        self._pool = pool
        return pool

    def homeContent(self, filter):
        classes = []
        for cid, name in CLASSES:
            classes.append({
                "type_id": cid,
                "type_name": name,
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        try:
            r = self._fetch("/")
            items = _parse_vip_items(r["text"])
            if not items:
                items = _parse_free_items(r["text"], r["host"])
            items = items[:SIZE_NEW]
        except Exception:
            items = []
        return {
            "list": [self._pub(it) for it in items],
        }

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._page_num(pg)
        if tid == "new":
            if pg > 1:
                return self._empty_form(pg, SIZE_NEW)
            try:
                items = _parse_vip_items(self._fetch("/")["text"])[:SIZE_NEW]
            except Exception:
                items = []
            return self._known_count(items, pg, SIZE_NEW)
        if tid == "hot":
            if pg > 1:
                return self._empty_form(pg, SIZE_HOT)
            try:
                text = self._fetch("/")["text"]
                hm = re.search(r'<div class="hide">\s*<ul[^>]*>([\s\S]*?)</ul>', text, re.I)
                if not hm:
                    hm = re.search(r'class="hide"[^>]*>\s*<ul[^>]*>([\s\S]*?)</ul>', text, re.I)
                items = _parse_vip_items(hm.group(1)) if hm else []
            except Exception:
                items = []
            limit = len(items) if items else SIZE_HOT
            return self._page_form(items, pg, limit, 1, len(items))
        if tid == "zouguang":
            hits = [it for it in self._get_pool() if "走光" in it["vod_name"]]
            total = len(hits)
            if total == 0:
                return self._empty_form(pg, SIZE_PAGE)
            pagecount = (total + SIZE_PAGE - 1) // SIZE_PAGE
            start = (pg - 1) * SIZE_PAGE
            page_items = hits[start:start + SIZE_PAGE]
            if not page_items:
                return self._empty_form(pg, SIZE_PAGE)
            return self._page_form(page_items, pg, SIZE_PAGE, pagecount, total)
        base = VIP_CATS.get(tid)
        if base:
            url = "/" + base + "/" if pg == 1 else "/" + base + "/index_" + str(pg) + ".html"
            try:
                html = self._fetch(url)["text"]
            except Exception:
                return self._empty_form(pg, SIZE_PAGE)
            if not html or "信息提示" in html[:2000]:
                return self._empty_form(pg, SIZE_PAGE)
            items = _parse_vip_items(html)
            return self._known_count(items, pg, SIZE_PAGE)
        url = "/free/" if pg == 1 else "/free/index_" + str(pg) + ".html"
        try:
            r = self._fetch(url)
            html = r["text"]
        except Exception:
            return self._empty_form(pg, SIZE_PAGE)
        if not html or "信息提示" in html[:2000]:
            return self._empty_form(pg, SIZE_PAGE)
        items = _parse_free_items(html, r["host"])
        return self._known_count(items, pg, SIZE_PAGE)

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_num(pg)
        if pg > 1:
            return self._empty_form(pg, SIZE_SEARCH)
        key = (key or "").strip().lower()
        if not key:
            return self._empty_form(1, SIZE_SEARCH)
        host = self._get_host()
        items = []
        seen = set()
        free_targets = []
        for p in (1, 2, 3, 4, 5):
            if p == 1:
                free_targets.append("/free/")
            else:
                free_targets.append("/free/index_" + str(p) + ".html")
        deadline = time.monotonic() + SEARCH_BUDGET
        for resp in self._batch_fetch(free_targets, deadline=deadline):
            if len(items) >= SIZE_SEARCH:
                break
            if resp is None:
                continue
            html = resp["text"]
            if not html or "信息提示" in html[:2000]:
                continue
            for it in _parse_free_items(html, host):
                if key in it["vod_name"].lower() and it["vod_id"] not in seen:
                    seen.add(it["vod_id"])
                    items.append(it)
        if len(items) < SIZE_SEARCH and time.monotonic() < deadline:
            vip_targets = ["/" + base + "/" for base in SEARCH_VIP_BASES]
            for resp in self._batch_fetch(vip_targets, deadline=deadline):
                if len(items) >= SIZE_SEARCH:
                    break
                if resp is None:
                    continue
                html = resp["text"]
                if not html or "信息提示" in html[:2000]:
                    continue
                for it in _parse_vip_items(html):
                    if key in it["vod_name"].lower() and it["vod_id"] not in seen:
                        seen.add(it["vod_id"])
                        items.append(it)
        items = items[:SIZE_SEARCH]
        limit = len(items) if items else SIZE_SEARCH
        return self._page_form(items, 1, limit, 1, len(items))

    def _genre_of(self, path, fallback):
        for prefix, name in PATH_GENRES:
            if (path or "").startswith(prefix):
                return name
        return fallback

    def _summary(self, host, name, genre, number, rel_items):
        sep = ""
        for _ in range(28):
            sep += "━"
        parts = []
        if name:
            parts.append(("name", _sanitize_element(name)))
        if genre:
            parts.append(("genre", _sanitize_element(genre)))
        parts.append(("source", "正片"))
        if number:
            parts.append(("number", _sanitize_element(str(number))))
        rel_names = []
        for it in (rel_items or [])[:6]:
            rel_names.append(_sanitize_element(it["vod_name"]))
        rel_names = [n for n in rel_names if n]
        if rel_names:
            parts.append(("rel", "、".join(rel_names)))
        parts = [(kind, text) for kind, text in parts if text]
        body = " · ".join(text for kind, text in parts)
        for strip_kind in ("rel", "number", "genre", "name"):
            if not _is_banned_body(body):
                break
            parts = [(kind, text) for kind, text in parts if kind != strip_kind]
            body = " · ".join(text for kind, text in parts)
        if _is_banned_body(body):
            body = ""
        lines = [
            "影视交流群: @channel",
            "当前主站: " + host,
            sep,
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _vod(self, vid, name, pic, genre, number, ep_value, rel_items=None):
        host = self._get_host()
        rel_items = rel_items or []
        name = re.sub(r"\s+", " ", name or "").strip()
        content = self._summary(host, name, genre, number, rel_items)
        main_name = name.replace("$", "_").replace("#", "_")
        episodes = [main_name + "$" + ep_value]
        self_id = vid[4:] if vid.startswith("rel:") else vid
        for it in rel_items:
            if it["vod_id"] == self_id or it["vod_id"] == vid:
                continue
            ep_name = re.sub(r"\s+", " ", it["vod_name"] or "").strip()
            ep_name = ep_name.replace("$", "_").replace("#", "_")
            episodes.append(ep_name + "$rel:" + it["vod_id"])
        return {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_class": genre,
            "vod_content": content,
            "vod_play_from": "正片",
            "vod_play_url": "#".join(episodes),
        }

    def _fetch_detail_page(self, path):
        last_exc = None
        evidence_fail = False
        for attempt in range(2):
            try:
                resp = self._fetch("/" + path + ".html")
            except Exception as e:
                last_exc = e
                continue
            if resp["status"] == 404:
                raise ValueError("Detail page not found (HTTP 404)")
            if resp["status"] == 200 and _is_detail_page(resp["text"]):
                return resp["text"]
            evidence_fail = True
            last_exc = ValueError("Detail page invalid")
        if evidence_fail:
            raise ValueError("Detail page invalid")
        if last_exc is not None:
            raise last_exc
        raise ValueError("Detail page invalid")

    def _detail(self, video_id):
        raw_id = video_id
        vid = video_id
        if vid.startswith("rel:"):
            vid = vid[4:]
        host = self._get_host()
        if vid.startswith("vip@"):
            parts = vid[4:].split("@@")
            m3u8 = parts[0]
            path = parts[1] if len(parts) > 1 else ""
            if not m3u8:
                raise ValueError("Invalid vip id")
            name = "会员视频"
            pic = m3u8.replace("index.m3u8", "vod.jpg")
            rel_items = []
            number = ""
            num_m = re.search(r"(\d+)$", path)
            if num_m:
                number = num_m.group(1)
            if path:
                try:
                    text = self._fetch_detail_page(path)
                except ValueError:
                    raise
                except Exception:
                    text = ""
                if text:
                    hm = re.search(r"<h1[^>]*>([^<]+)</h1>", text, re.I)
                    if hm and hm.group(1).strip():
                        name = hm.group(1).strip()
                    segs = m3u8.split("/")
                    hash_seg = segs[-2] if len(segs) >= 2 else ""
                    own = ""
                    for u in re.findall(r'<img[^>]+src="([^"]*?/video/[^"]+)"', text, re.I):
                        if hash_seg and hash_seg in u:
                            own = u
                            break
                    if own:
                        pic = _wrap_pic(own, host)
                    rel_items = _parse_related(text)
            genre = self._genre_of(path, "会员视频")
            return self._vod(raw_id, name, pic, genre, number, vid, rel_items)
        path = re.sub(r"\.html$", "", (vid or "").lstrip("/"))
        if not path:
            raise ValueError("Invalid detail id")
        html = self._fetch_detail_page(path)
        name = ""
        h1 = re.search(r"<h1[^>]*>([^<]+)</h1>", html, re.I)
        if h1:
            name = h1.group(1).strip()
        if not name:
            t = re.search(r"<title>([^<]*)</title>", html, re.I)
            name = t.group(1).strip() if t else vid
        pic = ""
        for x in _parse_vip_items(html):
            if x["_path"] == path:
                pic = x["vod_pic"]
                break
        cid, buy_xid = _parse_buy(html)
        aidm = re.search(r"(\d+)", path)
        xid = buy_xid or (aidm.group(1) if aidm else "")
        ep = "free@" + path + "@@" + cid + "@@" + xid
        number = xid
        return self._vod(raw_id, name, pic, "免费视频", number, ep, _parse_related(html))

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        try:
            vods = []
            for video_id in ids:
                vods.append(self._detail(video_id))
        except Exception as e:
            return {
                "list": [],
                "msg": str(e),
            }
        return {
            "list": vods,
        }

    def playerContent(self, flag, id, vipFlags):
        flags = list(vipFlags) if vipFlags else []
        headers = {
            "User-Agent": UA,
            "Referer": self._get_host() + "/",
            "Origin": self._get_host(),
        }
        try:
            return self._resolve(id, headers)
        except Exception as e:
            return {
                "parse": 0,
                "msg": str(e),
            }

    def _play_result(self, url, headers):
        result = {
            "parse": 0,
            "url": url,
            "header": headers,
        }
        path = re.split(r"[?#]", url)[0].lower()
        known = False
        for suffix in MEDIA_SUFFIXES:
            if path.endswith(suffix):
                known = True
                break
        if not known:
            result["format"] = "hls"
        return result

    def _resolve(self, ep, headers):
        host = self._get_host()
        ep = ep or ""
        if ep.startswith("rel:"):
            ep = ep[4:]
        path = ""
        cid = ""
        xid = ""
        if ep.startswith("vip@"):
            parts = ep[4:].split("@@")
            m3u8 = parts[0]
            path = parts[1] if len(parts) > 1 else ""
            if m3u8 and ".m3u8" in m3u8:
                return self._play_result(m3u8, headers)
        elif ep.startswith("free@"):
            rest = ep[5:].split("@@")
            path = rest[0]
            cid = rest[1] if len(rest) > 1 else ""
            xid = rest[2] if len(rest) > 2 else ""
        else:
            raise ValueError("Invalid resolve target")
        path = re.sub(r"\.html$", "", path.lstrip("/"))
        if not path:
            raise ValueError("Invalid resolve target")
        if not xid:
            text = self._fetch_detail_page(path)
            cid, buy_xid = _parse_buy(text)
            aidm = re.search(r"(\d+)", path)
            xid = buy_xid or (aidm.group(1) if aidm else "")
        resp = self._fetch(
            "/e/moyublog/bofang/",
            method="POST",
            form={
                "id": xid,
                "classid": cid,
            },
            referer=host + "/",
        )
        nr = resp["text"] or ""
        try:
            obj = json.loads(nr)
            if isinstance(obj, dict) and obj.get("nr"):
                nr = str(obj["nr"])
        except Exception:
            pass
        m = re.search(r"url:\s*[\"']([^\"']+)[\"']", nr)
        if m:
            return self._play_result(m.group(1).replace("\\/", "/"), headers)
        sm = re.search(r"src\s*=\s*[\"']?\s*\\?(/e/DownSys/play/[^\"']+)", nr)
        if sm:
            page_url = host + sm.group(1).replace("\\/", "/").replace(" ", "")
            text = self._fetch(page_url)["text"]
            m2 = re.search(r"url:\s*[\"']([^\"']+)[\"']", text)
            if m2:
                return self._play_result(m2.group(1).replace("\\/", "/"), headers)
        raise ValueError("No stream url")

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain",
            "",
            {},
        ]

