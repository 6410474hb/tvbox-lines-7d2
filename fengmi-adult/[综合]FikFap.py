# FikFap FongMi 爬虫 v1.0.0（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import gzip as gzip_lib
import html as html_lib
import json
import random
import re
import time
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://fikfap.com")
_API_HOST = ('ht'+'tps://api.fikfap.com')
_UA = ('Mozilla/'+'5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 8_000
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_FEED_MAX = 70
_TAG_FALLBACK = (
    "hardcore",
    "amateur",
    "blowjob",
    "anal",
    "milf",
    "lesbian",
    ("t"+"hreesome"),
    "creampie"
)

_TYPES = (
    (('f'+'eed_stream'), "🔥 沉浸连刷"),
    ("tag", "标签"),
    (('co'+'llections'), "合集"),
    ("authors", "作者")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群：@tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._cursors = {}

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群：@tvshare23"
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        self.brandDirector = "🦋 蝴蝶影视"
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
            if host:
                host = host.rstrip("/")
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
        if isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(".mp4") or path.endswith(".m3u8")

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _maybe_gunzip(self, raw):
        if len(raw) >= 2 and raw[0] == 0x1F and raw[1] == 0x8B:
            try:
                return gzip_lib.decompress(raw)
            except Exception:
                return raw
        return raw

    def _remaining_ms(self, deadline):
        left = int((deadline - time.monotonic()) * 0X3E8)
        if left < 500:
            left = 500
        return min(_TIMEOUT_MS, left)

    def _anon_id(self):
        def part():
            return "%04x" % random.randint(0, 0XFFFF)
        return part() + part() + "-" + part() + "-4" + part()[1:] + "-a" + part()[1:] + "-" + part() + part() + part()

    def _req(self, url, options):
        return self.net.req(url, options)

    def _api(self, path, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "GET",
            "headers": {
                ("Us"+"er-Agent"): self._ua,
                "Origin": self.siteUrl,
                "Referer": self.siteUrl + "/",
                ("Authoriz"+"ation-Anonymous"): self._anon_id(),
                "Accept": ('app'+'lication/json'),
                ("Accept-E"+"ncoding"): ('gzip, de'+'flate')
            },
            "timeout": timeout,
            ('callTim'+'eout'): timeout,
            "redirect": 0,
            "buffer": 3
        }
        resp = self._req(_API_HOST + "/" + path, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            data = None
        if code == 404 and isinstance(data, dict) and data.get("code") == ('NOT_FOUN'+'D'):
            raise RuntimeError("站方查无: " + str(data.get("detail") or data.get("title") or path))
        if code < 200 or code >= 300 or data is None:
            err = RuntimeError("接口请求失败（HTTP %s）path=%s" % (code, path))
            err.code = str(data.get("code")) if isinstance(data, dict) and data.get("code") else ""
            raise err
        return data

    def _fetch_text(self, url, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "GET",
            "headers": {
                ('Use'+'r-Agent'): self._ua,
                "Referer": self.siteUrl + "/",
                "Accept": "*/*",
                ("Accep"+"t-Encoding"): ('gzip'+', deflate')
            },
            "timeout": timeout,
            ('callTim'+'eout'): timeout,
            "redirect": 1,
            "buffer": 3
        }
        resp = self._req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if code < 200 or code >= 300:
            raise RuntimeError("拉取失败 HTTP %s" % code)
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        return self._maybe_gunzip(raw)

    def _probe_mp4(self, url, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "GET",
            "headers": {
                ("User-"+"Agent"): self._ua,
                "Referer": self.siteUrl + "/",
                "Range": ('bytes='+'0-1023'),
                ("Accept-E"+"ncoding"): ("g"+"zip, deflate")
            },
            "timeout": timeout,
            ('c'+'allTimeout'): timeout,
            "redirect": 1,
            "buffer": 3
        }
        try:
            resp = self._req(url, options)
        except Exception:
            return False
        if resp.get("error"):
            return False
        return resp.get("code", 0) in (200, 206)

    def _poster(self, url):
        if not url:
            return ""
        return self.proxyUrl({"type": "img", "u": url})

    def _post_title(self, post):
        label = self._clean(post.get("label") if post else "")
        if label:
            return label
        author = post.get("author") if post else None
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        username = self._clean(author.get("username")) if author else ""
        if username:
            return username + " 的短视频"
        return "短视频 " + str(post.get("postId") if post else "")

    def _duration_text(self, seconds):
        total = max(0, self._to_int(seconds, 0))
        return "%d:%02d" % (total // 60, total % 60)

    def _post_card(self, post, feed_mode):
        post_id = str(post.get("postId"))
        vod_id = "feed@@m_" + post_id + "@@" + str(int(time.time() * 1000)) if feed_mode else "post@@" + post_id
        return {
            "vod_id": vod_id,
            "vod_name": self._post_title(post),
            "vod_pic": self._poster(str(post.get(('thumbna'+'ilStreamUrl')) or "")),
            ("vod"+"_remarks"): "连刷起播" if feed_mode else self._duration_text(post.get("duration")),
            "style": {"type": "rect", "ratio": 0.56}
        }

    def _post_cards(self, posts, feed_mode):
        cards = []
        seen = {}
        for post in posts or []:
            if not post or not post.get("postId"):
                continue
            pid = str(post.get("postId"))
            if pid in seen:
                continue
            seen[pid] = True
            cards.append(self._post_card(post, feed_mode))
        return cards

    def _pagecount(self, raw_count, pg, full_size):
        if raw_count >= full_size:
            return pg + 1
        if raw_count > 0:
            return pg
        return pg - 1 if pg > 1 else 1

    def _cursor_for(self, key, pg, fetch_page, deadline):
        if pg <= 1:
            return ""
        cache_key = key + "_" + str(pg)
        entry = self._cursors.get(cache_key)
        if entry and time.monotonic() - entry[1] < 0xe10:
            return entry[0]
        after_id = ""
        current = 1
        while current < pg and current <= 20:
            if time.monotonic() > deadline:
                return "__END__"
            posts = fetch_page(after_id)
            if not posts:
                return "__END__"
            after_id = str(posts[-1].get("postId"))
            current += 1
        if current < pg:
            return "__END__"
        self._cursors[cache_key] = (after_id, time.monotonic())
        return after_id

    def _remember_cursor(self, key, pg, posts):
        if not posts:
            return
        self._cursors[key + "_" + str(pg + 1)] = (str(posts[-1].get("postId")), time.monotonic())

    def _latest_posts(self, after_id, deadline):
        path = ("posts?so"+"rt=new&useDistinctUserIds=true&minimumScore=-20")
        if after_id:
            path += ('&af'+'terId=') + urllib.parse.quote(str(after_id), safe="")
        data = self._api(path, deadline)
        return data if isinstance(data, list) else []

    def _tag_posts(self, tag, sort, after_id, deadline):
        path = ("hashtags"+"/label/") + urllib.parse.quote(str(tag), safe="") + ('/posts?s'+'ort=') + urllib.parse.quote(str(sort), safe="")
        if after_id:
            path += ('&afterI'+'d=') + urllib.parse.quote(str(after_id), safe="")
        data = self._api(path, deadline)
        return data if isinstance(data, list) else []

    def _author_posts(self, username, after_id, deadline):
        path = ('profile/'+'username/') + urllib.parse.quote(str(username), safe="") + "/posts"
        if after_id:
            path += ('?af'+'terId=') + urllib.parse.quote(str(after_id), safe="")
        data = self._api(path, deadline)
        return data if isinstance(data, list) else []

    def _collection_posts(self, collection_id, after_id, deadline):
        path = ("colle"+"ctions/") + urllib.parse.quote(str(collection_id), safe="") + "/posts"
        if after_id:
            path += ('?aft'+'erId=') + urllib.parse.quote(str(after_id), safe="")
        data = self._api(path, deadline)
        return data if isinstance(data, list) else []

    def _tag_options(self, deadline):
        entry = self._cursors.get("__tags__")
        if entry and time.monotonic() - entry[1] < 0x15180 and entry[0]:
            return entry[0]
        labels = list(_TAG_FALLBACK)
        try:
            data = self._api(("disc"+"overies/hashtags"), deadline)
            found = []
            for item in data if isinstance(data, list) else []:
                if item and item.get("label") and len(found) < 40:
                    found.append(str(item.get("label")))
            if found:
                labels = found
            self._cursors["__tags__"] = (labels, time.monotonic())
        except Exception:
            pass
        return labels

    def _collect_pages(self, fetch_page, max_pages, deadline):
        all_posts = []
        after_id = ""
        for _page in range(max_pages):
            if time.monotonic() > deadline:
                break
            posts = fetch_page(after_id)
            if not posts:
                break
            all_posts.extend(posts)
            if len(posts) < 21:
                break
            after_id = str(posts[-1].get("postId"))
        return all_posts

    def _feed_queue(self, first_post, deadline):
        seen = {str(first_post.get("postId")): True}
        pool = []

        def add_posts(posts):
            for item in posts or []:
                if item and item.get("postId"):
                    pid = str(item.get("postId"))
                    if pid not in seen:
                        seen[pid] = True
                        pool.append(item)

        labels = list(_TAG_FALLBACK)
        random.shuffle(labels)
        labels = labels[:2]
        jobs = [
            lambda: add_posts(self._api("feed", deadline).get("posts")),
            lambda: add_posts(self._latest_posts("", deadline)),
            lambda: add_posts(self._tag_posts(labels[0], "random", "", deadline)),
            lambda: add_posts(self._tag_posts(labels[1], "top", "", deadline))
        ]
        author = first_post.get("author") or {}
        author_name = self._clean(author.get("username"))
        if author_name:
            jobs.append(lambda: add_posts(self._author_posts(author_name, "", deadline)))
        for job in jobs:
            if time.monotonic() > deadline:
                break
            try:
                job()
            except Exception:
                pass
        random.shuffle(pool)
        return [first_post] + pool[:_FEED_MAX - 1]

    def _episodes(self, posts, numbered):
        parts = []
        seen = {}
        for post in posts or []:
            if not post or not post.get("postId"):
                continue
            pid = str(post.get("postId"))
            if pid in seen:
                continue
            seen[pid] = True
            seq = len(parts) + 1
            name = ("%02d · " % seq) + self._post_title(post) if numbered else self._post_title(post)
            parts.append(self._clean_ep_name(name) + "$" + pid)
        return "#".join(parts)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def _content_text(self, body):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            "━" * 28
        ]
        clean_body = self._clean(body).replace("导演", "")
        clean_body = re.sub(r"共\s*\d+\s*(集|条|个)", "", clean_body)
        clean_body = clean_body.replace("━", "")
        if clean_body:
            lines.append(clean_body)
        return "\n".join(lines)

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({"type_id": type_id, ('ty'+'pe_name'): type_name})
        result = {"class": classes}
        if filter:
            deadline = time.monotonic() + 11.0
            labels = self._tag_options(deadline)
            tag_values = []
            for label in labels:
                tag_values.append({"n": "#" + label, "v": label})
            result["filters"] = {
                ('feed_str'+'eam'): [
                    {
                        "key": "sort",
                        "name": "排序",
                        "value": [
                            {"n": "为了你", "v": "foryou"},
                            {"n": "最新", "v": "latest"}
                        ]
                    }
                ],
                "tag": [
                    {"key": "tag", "name": "标签", "value": tag_values},
                    {
                        "key": "sort",
                        "name": "排序",
                        "value": [
                            {"n": "热门", "v": "top"},
                            {"n": "最新", "v": "new"},
                            {"n": "随机", "v": "random"}
                        ]
                    }
                ]
            }
        return result

    def homeVideoContent(self):
        deadline = time.monotonic() + 11.0
        data = self._api("feed", deadline)
        cards = self._post_cards(data.get("posts"), True)
        if not cards:
            raise RuntimeError("首页解析失败: feed 无帖子")
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        extend = extend if isinstance(extend, dict) else {}
        deadline = time.monotonic() + 11.0
        if tid == ("feed_st"+"ream"):
            if extend.get("sort") == "latest":
                after_id = self._cursor_for("latest", pg, lambda cursor: self._latest_posts(cursor, deadline), deadline)
                if after_id == "__END__":
                    return {"list": [], "page": pg, ('p'+'agecount'): pg - 1, "limit": 21, "total": 0}
                posts = self._latest_posts(after_id, deadline)
                self._remember_cursor("latest", pg, posts)
                cards = self._post_cards(posts, True)
                pagecount = pg + 1 if posts else (pg - 1 if pg > 1 else 1)
                return {"list": cards, "page": pg, ('p'+'agecount'): pagecount, "limit": 21, "total": len(cards)}
            data = self._api("feed", deadline)
            cards = self._post_cards(data.get("posts"), True)
            if not cards and pg <= 1:
                raise RuntimeError("连刷解析失败: feed 无帖子")
            return {"list": cards, "page": pg, ('pagecou'+'nt'): pg + 1 if cards else pg - 1, "limit": 21, "total": len(cards)}
        if tid == ("col"+"lections"):
            data = self._api(('discover'+'ies/collections?page=') + str(pg), deadline)
            arr = data if isinstance(data, list) else []
            cards = []
            for entry in arr:
                if not entry or not entry.get(("colle"+"ctionId")):
                    continue
                thumb = entry.get(("thum"+"bnailPost")) or {}
                cards.append({
                    "vod_id": "coll@@" + str(entry.get(("collec"+"tionId"))),
                    "vod_name": self._clean(entry.get("label")) or "合集",
                    "vod_pic": self._poster(str(thumb.get(("thumbn"+"ailStreamUrl")) or "")),
                    ("vo"+"d_remarks"): format_remarks(_BRAND, str(entry.get(("postA"+"mount"))) + " 条" if entry.get(("post"+"Amount")) else ""),
                    "style": {"type": "rect", "ratio": 0.56}
                })
            if not cards and arr:
                raise RuntimeError("合集解析失败: 有数据但零卡片")
            return {"list": cards, "page": pg, ('p'+'agecount'): self._pagecount(len(arr), pg, 10), "limit": 10, "total": len(cards)}
        if tid == "authors":
            if pg > 1:
                return {"list": [], "page": pg, ("pageco"+"unt"): 1, "limit": 10, "total": 0}
            data = self._api(("disc"+"overies/users"), deadline)
            arr = data if isinstance(data, list) else []
            cards = []
            for entry in arr:
                if not entry or not entry.get("username"):
                    continue
                cards.append({
                    "vod_id": "user@@" + str(entry.get("username")),
                    "vod_name": "@" + str(entry.get("username")),
                    "vod_pic": str(entry.get(('th'+'umbnailUrl')) or ""),
                    ('vod_rema'+'rks'): format_remarks(_BRAND, str(entry.get(("countPo"+"sts"))) + " 条" if entry.get(('c'+'ountPosts')) else "")
                })
            if not cards and arr:
                raise RuntimeError("作者解析失败: 有数据但零卡片")
            return {"list": cards, "page": pg, ('p'+'agecount'): 1, "limit": 10, "total": len(cards)}
        tag = str(extend.get("tag") or "") if tid == "tag" else str(tid or "")
        if not tag:
            labels = self._tag_options(deadline)
            tag = labels[0] if labels else "hardcore"
        sort = extend.get("sort") if extend.get("sort") in ("top", "new", "random") else "top"
        key = "tag_" + tag + "_" + sort
        after_id = self._cursor_for(key, pg, lambda cursor: self._tag_posts(tag, sort, cursor, deadline), deadline)
        if after_id == "__END__":
            return {"list": [], "page": pg, ('pagecou'+'nt'): pg - 1, "limit": 21, "total": 0}
        posts = self._tag_posts(tag, sort, after_id, deadline)
        self._remember_cursor(key, pg, posts)
        cards = self._post_cards(posts, False)
        if not cards and posts:
            raise RuntimeError("标签解析失败: 有数据但零卡片")
        return {"list": cards, "page": pg, ("pag"+"ecount"): self._pagecount(len(posts), pg, 21), "limit": 21, "total": len(cards)}

    def searchContent(self, key, quick, pg=1):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        keyword = self._clean(key)
        if not keyword:
            return {"list": [], "page": pg, ('pagecoun'+'t'): 1, "limit": 21, "total": 0}
        deadline = time.monotonic() + 11.0
        if keyword.startswith("#"):
            tag = keyword[1:].strip()
            if not tag:
                return {"list": [], "page": pg, ("pagec"+"ount"): 1, "limit": 21, "total": 0}
            ckey = "tag_" + tag + "_top"
            after_id = self._cursor_for(ckey, pg, lambda cursor: self._tag_posts(tag, "top", cursor, deadline), deadline)
            if after_id == "__END__":
                return {"list": [], "page": pg, ("page"+"count"): pg - 1, "limit": 21, "total": 0}
            posts = self._tag_posts(tag, "top", after_id, deadline)
            self._remember_cursor(ckey, pg, posts)
            cards = self._post_cards(posts, False)
            return {"list": cards, "page": pg, ("pageco"+"unt"): self._pagecount(len(posts), pg, 21), "limit": 21, "total": len(cards)}
        if keyword.startswith("@"):
            username = keyword[1:].strip()
            if not username:
                return {"list": [], "page": pg, ("pageco"+"unt"): 1, "limit": 21, "total": 0}
            ckey = "user_" + username
            after_id = self._cursor_for(ckey, pg, lambda cursor: self._author_posts(username, cursor, deadline), deadline)
            if after_id == "__END__":
                return {"list": [], "page": pg, ("pa"+"gecount"): pg - 1, "limit": 21, "total": 0}
            posts = self._author_posts(username, after_id, deadline)
            self._remember_cursor(ckey, pg, posts)
            cards = self._post_cards(posts, False)
            return {"list": cards, "page": pg, ("pagec"+"ount"): self._pagecount(len(posts), pg, 21), "limit": 21, "total": len(cards)}
        if pg > 1:
            return {"list": [], "page": pg, ("page"+"count"): 1, "limit": 21, "total": 0}
        try:
            data = self._api(('s'+'earch?q=') + urllib.parse.quote(keyword, safe=""), deadline)
        except RuntimeError as err:
            if getattr(err, "code", "") == ("BAD_RE"+"QUEST"):
                return {"list": [], "page": pg, ("page"+"count"): 1, "limit": 21, "total": 0}
            raise
        cards = self._post_cards(data.get("posts"), False)
        for entry in data.get("users") or []:
            if entry and entry.get("username"):
                cards.append({
                    "vod_id": "user@@" + str(entry.get("username")),
                    "vod_name": "@" + str(entry.get("username")),
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                    "vod_pic": str(entry.get(('th'+'umbnailUrl')) or ""),
                    ('vod_rema'+'rks'): format_remarks(_BRAND, "作者")
                })
        for entry in data.get(("collect"+"ions")) or []:
            if entry and entry.get(('c'+'ollectionId')):
                thumb = entry.get(('t'+'humbnailPost')) or {}
                cards.append({
                    "vod_id": "coll@@" + str(entry.get(('collect'+'ionId'))),
                    "vod_name": self._clean(entry.get("label")) or "合集",
                    "vod_pic": self._poster(str(thumb.get(("thu"+"mbnailStreamUrl")) or "")),
                    ('vod_rema'+'rks'): format_remarks(_BRAND, "合集"),
                    "style": {"type": "rect", "ratio": 0.56}
                })
        for entry in data.get("hashtags") or []:
            if entry and entry.get("label"):
                thumb = entry.get(("thumb"+"nailPost")) or {}
                cards.append({
                    "vod_id": "tag@@" + str(entry.get("label")),
                    "vod_name": "#" + str(entry.get("label")),
                    "vod_pic": self._poster(str(thumb.get(("thum"+"bnailStreamUrl")) or "")),
                    ("vod_re"+"marks"): format_remarks(_BRAND, "标签"),
                    "style": {"type": "rect", "ratio": 0.56}
                })
        return {"list": cards, "page": pg, ("pageco"+"unt"): 1, "limit": 21, "total": len(cards)}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        msgs = []
        start = time.monotonic()
        total = len(ids)
        for index, video_id in enumerate(ids):
            deadline = start + 11.0 * (index + 1) / total
            response = self._detail(video_id, deadline)
            if response.get("list"):
                merged.extend(response["list"])
            elif response.get("msg"):
                msgs.append(str(response["msg"]))
        if not merged:
            return {"list": [], "msg": msgs[0] if msgs else "详情解析失败"}
        result = {"list": merged}
        if msgs:
            result["msg"] = "；".join(msgs)
        return result

    def _detail(self, video_id, deadline):
        raw = str(video_id or "")
        parts = raw.split("@@")
        kind = parts[0] if parts else ""
        try:
            if kind == "coll":
                collection_id = parts[1] if len(parts) > 1 else ""
                meta = self._api(("co"+"llections/") + urllib.parse.quote(collection_id, safe=""), deadline)
                posts = self._collect_pages(lambda cursor: self._collection_posts(collection_id, cursor, deadline), 5, deadline)
                if not posts:
                    return {"list": [], "msg": "合集无帖子或不存在"}
                thumb = meta.get(("thumb"+"nailPost")) or {}
                vod = {
                    "vod_id": raw,
                    "vod_name": self._clean(meta.get("label")) or "合集",
                    "vod_pic": self._poster(str(thumb.get(("thum"+"bnailStreamUrl")) or "")),
                    ('v'+'od_remarks'): format_remarks(_BRAND, str(meta.get(("postAm"+"ount"))) + " 条" if meta.get(("post"+"Amount")) else ""),
                    ('vo'+'d_actor'): self.brandActor,
                    ('vod_dire'+'ctor'): self.brandDirector,
                    ("vod_con"+"tent"): self._content_text(self._clean(meta.get(('d'+'escription'))) or (self._clean(meta.get("label")) + " · 合集")),
                    ('v'+'od_play_from'): _LINE_MAIN,
                    ('vod_pla'+'y_url'): self._episodes(posts, False),
                    "style": {"type": "rect", "ratio": 0.56}
                }
                return {"list": [vod]}
            if kind == "user":
                username = parts[1] if len(parts) > 1 else ""
                posts = self._collect_pages(lambda cursor: self._author_posts(username, cursor, deadline), 5, deadline)
                if not posts:
                    return {"list": [], "msg": "作者无作品或不存在: " + username}
                author = posts[0].get("author") or {}
                vod = {
                    "vod_id": raw,
                    "vod_name": "@" + username,
                    "vod_pic": str(author.get(("thu"+"mbnailUrl")) or ""),
                    ('vod_rema'+'rks'): format_remarks(_BRAND, "作者作品"),
                    ("vod_a"+"ctor"): username,
                    ("vod_"+"director"): self.brandDirector,
                    ("vod_co"+"ntent"): self._content_text(self._clean(author.get(("descri"+"ption"))) or ("@" + username + " · 作者作品")),
                    ("vo"+"d_play_from"): _LINE_MAIN,
                    ("vod_p"+"lay_url"): self._episodes(posts, False)
                }
                return {"list": [vod]}
            if kind == "tag":
                tag = parts[1] if len(parts) > 1 else ""
                posts = self._collect_pages(lambda cursor: self._tag_posts(tag, "top", cursor, deadline), 5, deadline)
                if not posts:
                    return {"list": [], "msg": "标签无帖子或不存在: " + tag}
                vod = {
                    "vod_id": raw,
                    "vod_name": "#" + tag,
                    "vod_pic": self._poster(str(posts[0].get(("thum"+"bnailStreamUrl")) or "")),
                    ('v'+'od_remarks'): format_remarks(_BRAND, "标签热门"),
                    ("vod_ac"+"tor"): self.brandActor,
                    ("vod_"+"director"): self.brandDirector,
                    ('vo'+'d_content'): self._content_text("#" + tag + " · 标签热门"),
                    ('vod_play'+'_from'): _LINE_MAIN,
                    ("vod_pla"+"y_url"): self._episodes(posts, False),
                    "style": {"type": "rect", "ratio": 0.56}
                }
                return {"list": [vod]}
            if kind == "feed":
                post_id = (parts[1] if len(parts) > 1 else "").replace("m_", "", 1)
            elif kind == "post":
                post_id = parts[1] if len(parts) > 1 else ""
            else:
                post_id = raw.replace("m_", "", 1)
            if not re.match(r"^\d+$", post_id):
                return {"list": [], "msg": "详情缺少帖子 id"}
            post = self._api("posts/" + post_id, deadline)
            queue = self._feed_queue(post, deadline)
            author = post.get("author") or {}
            tag_labels = []
            for item in post.get("hashtags") or []:
                if item and item.get("label") and len(tag_labels) < 8:
                    tag_labels.append(str(item.get("label")))
            body_parts = [self._post_title(post)]
            if author.get("username"):
                body_parts.append("@" + str(author.get("username")))
            if tag_labels:
                body_parts.append("#" + " #".join(tag_labels))
            vod = {
                "vod_id": raw,
                "vod_name": self._post_title(post),
                "vod_pic": self._poster(str(post.get(('t'+'humbnailStreamUrl')) or "")),
                ('v'+'od_remarks'): format_remarks(_BRAND, self._duration_text(post.get("duration"))),
                "vod_year": str(post.get(('created'+'At')) or "")[:4],
                ("vod"+"_actor"): str(author.get("username")) if author.get("username") else self.brandActor,
                ('vod_dire'+'ctor'): self.brandDirector,
                ("vod_c"+"ontent"): self._content_text(" · ".join(body_parts)),
                ("vod_"+"play_from"): _LINE_MAIN,
                ("vod_pl"+"ay_url"): self._episodes(queue, True),
                "style": {"type": "rect", "ratio": 0.56}
            }
            return {"list": [vod]}
        except RuntimeError as err:
            if "站方查无" in str(err):
                return {"list": [], "msg": "未找到该影片"}
            return {"list": [], "msg": "详情请求失败: " + str(err)}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        post_id = str(id or "").strip()
        if not re.match(r"^\d+$", post_id):
            return {"parse": 0, "msg": "播放缺少帖子 id"}
        deadline = time.monotonic() + 11.0
        try:
            post = self._api("posts/" + post_id, deadline)
        except RuntimeError as err:
            if "站方查无" in str(err):
                return {"parse": 0, "msg": "未找到该影片"}
            return {"parse": 0, "msg": "取链失败: " + str(err)}
        stream_url = str(post.get(("videoS"+"treamUrl")) or "")
        if not stream_url.startswith("http"):
            return {"parse": 0, "msg": "站方播放地址缺失"}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        headers = {
            ("Us"+"er-Agent"): self._ua,
            "Referer": self.siteUrl + "/"
        }
        marker = ("/play"+"list.m3u8")
        marker_index = stream_url.find(marker)
        if marker_index >= 0:
            heights = []
            try:
                body = self._fetch_text(stream_url, deadline)
                text = body.decode("utf-8", "replace")
                heights = [int(m) for m in re.findall(r"RESOLUTION=(\d+)x\d+", text)]
            except Exception:
                heights = []
            for tier in (720, 480, 360, 240):
                if tier in heights:
                    mp4 = stream_url[:marker_index] + "/play_" + str(tier) + "p.mp4" + stream_url[marker_index + len(marker):]
                    if self._probe_mp4(mp4, deadline):
                        separator = "&" if "?" in mp4 else "?"
                        return {"parse": 0, "url": mp4 + separator + ("form"+"at=.mp4"), "header": headers}
            separator = "&" if "?" in stream_url else "?"
            return {"parse": 0, "url": stream_url + separator + ('f'+'ormat=.m3u8'), "header": headers}
        path = urllib.parse.urlsplit(stream_url).path.lower()
        if path.endswith(".mp4"):
            separator = "&" if "?" in stream_url else "?"
            return {"parse": 0, "url": stream_url + separator + ("format"+"=.mp4"), "header": headers}
        if path.endswith(".m3u8"):
            separator = "&" if "?" in stream_url else "?"
            return {"parse": 0, "url": stream_url + separator + ("form"+"at=.m3u8"), "header": headers}
        return {"parse": 0, "msg": "站方播放地址形态未实证"}

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        ptype = str(params.get("type") or "")
        if ptype == "img":
            return self._proxy_image(params)
        return [404, ('te'+'xt/plain; charset=utf-8'), ('Proxy no'+'t configured'), {}]

    def _proxy_image(self, params):
        raw = str(params.get("u") or "")
        parsed = urllib.parse.urlparse(raw)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or not (host == ("b-cdn.n"+"et") or host.endswith(('.'+'b-cdn.net'))):
            return [400, ('t'+'ext/plain; charset=utf-8'), "bad url", {}]
        deadline = time.monotonic() + 11.0
        try:
            body = self._fetch_text(raw, deadline)
        except Exception as err:
            return [502, ('text/pl'+'ain; charset=utf-8'), ("fet"+"ch failed: ") + str(err), {}]
        if len(body) < 3 or len(body) > 20 * 0x400 * 1_024:
            return [502, ("text/"+"plain; charset=utf-8"), ("fetc"+"h failed"), {}]
        if body[:3] == b"\xff\xd8\xff":
            mime = ("image/"+"jpeg")
        elif body[:4] == b"\x89PNG":
            mime = ("image/"+"png")
        elif body[:4] == b"GIF8":
            mime = ("im"+"age/gif")
        elif body[:4] == b"RIFF":
            mime = ("image"+"/webp")
        else:
            return [502, ("text"+"/plain; charset=utf-8"), ('n'+'ot image'), {}]
        return [200, mime, body, {}]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
