# TwiXive FongMi 爬虫 v1.0.0（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

import json
import random
import re
import time
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


DEFAULT_HOST = ("http"+"s://twixive.net")
DEFAULT_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
PAGE_SIZE = 50
FEED_MAX_EPISODES = 70
TIMEOUT = 0x1f40

CATEGORIES = [
    {"type_id": ("feed_str"+"eam"), ("t"+"ype_name"): "🔥 沉浸连刷"},
    {"type_id": "day1", ('t'+'ype_name'): "24小时排行"},
    {"type_id": "day3", ('ty'+'pe_name'): "3日排行"},
    {"type_id": "day7", ("typ"+"e_name"): "7日排行"},
    {"type_id": "new", ("ty"+"pe_name"): "最新保存"},
    {"type_id": "trend", ("type_nam"+"e"): "趋势视频"},
]

KIND_SPECS = {
    "day1": ("day", "1", ('/ra'+'nking/24h')),
    "day3": ("day", "3", ("/ranking"+"/3days")),
    "day7": ("day", "7", ('/ranking'+'/7days')),
    "new": ("new", "", "/new"),
    "trend": ("trend", "", ('/trend/'+'videos')),
    ('feed_str'+'eam'): ("trend", "", ('/tr'+'end/videos')),
}


class Spider(BaseSpider):
    def init(self, extend=""):
        self.ext = {}
        if extend:
            try:
                parsed = json.loads(extend)
                if isinstance(parsed, dict):
                    self.ext = parsed
            except Exception:
                self.ext = {}

    def get_host(self):
        host = str(self.ext.get("host") or "").strip() or DEFAULT_HOST
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        host = host.rstrip("/")
        if not re.match(r"^https?://[^\s]+$", host):
            return DEFAULT_HOST
        return host

    def api_headers(self, referer_path):
        return {
            ("User-"+"Agent"): DEFAULT_UA,
            "Referer": self.get_host() + referer_path,
            "Accept": ('appl'+'ication/json'),
        }

    def start_budget(self):
        self.deadline = time.time() + 11.0

    def budget_timeout(self):
        remaining = int((getattr(self, "deadline", time.time() + 11.0) - time.time()) * 0x3e8)
        if remaining < 500:
            raise RuntimeError("请求预算已耗尽，请重试")
        return min(TIMEOUT, remaining)

    def api_get(self, path, referer_path):
        budget = self.budget_timeout()
        resp = self.net.req(self.get_host() + path, {
            "headers": self.api_headers(referer_path),
            "timeout": budget,
            ("call"+"Timeout"): budget,
        })
        return resp

    def parse_json(self, resp, what):
        if not resp or resp.get("error"):
            raise RuntimeError("%s请求失败" % what)
        code = resp.get("code") or 0
        if code < 200 or code >= 300:
            raise RuntimeError("%s请求失败（HTTP %s）" % (what, code))
        try:
            return json.loads(resp.get("content") or "")
        except Exception:
            raise RuntimeError("%s响应解析失败" % what)

    def clean_text(self, text):
        value = re.sub(r"https?://t\.co/[A-Za-z0-9]+", " ", str(text or ""))
        value = re.sub(r"\s+", " ", value)
        return value.strip()

    def sanitize(self, text):
        cleaned_lines = []
        for line in str(text or "").split("\n"):
            cleaned = self.clean_text(line).replace("导演", "")
            if cleaned:
                cleaned_lines.append(cleaned)
        return "\n".join(cleaned_lines)

    def date_part(self, created_at):
        text = str(created_at or "")
        return text[:10] if len(text) >= 10 else ""

    def lookup_date(self, created_at):
        text = str(created_at or "")
        months = {
            "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
            "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
            "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12",
        }
        match = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})\s+\d{1,2}:\d{2}:\d{2}\s+\+\d{4}\s+(\d{4})", text)
        if not match:
            return self.date_part(text)
        day = match.group(2)
        if len(day) < 2:
            day = "0" + day
        return "%s-%s-%s" % (match.group(3), months[match.group(1)], day)

    def author_title(self, author):
        author = author or {}
        name = self.clean_text(author.get("name") or "")
        username = str(author.get("username") or "")
        if name and username:
            return "%s @%s" % (name, username)
        if username:
            return "@" + username
        if name:
            return name
        return "X视频"

    def ratio_of(self, width, height):
        try:
            w = float(width or 0)
            h = float(height or 0)
        except Exception:
            return 0
        if w > 0 and h > 0:
            return round(w / h, 2)
        return 0

    def format_remarks(self, meta):
        clean_meta = re.sub(r"[\r\n\t]+", " ", str(meta or "")).strip()
        if clean_meta:
            return "蝴蝶影视 | %s" % clean_meta
        return "蝴蝶影视"

    def fetch_ranking(self, tid, page):
        spec = KIND_SPECS.get(tid)
        if spec is None:
            raise RuntimeError("未知分类：%s" % tid)
        kind, days, referer = spec
        offset = (page - 1) * PAGE_SIZE
        path = ('/a'+'pi/rankings/video?kind=%s&limit=%s&offset=%s') % (kind, PAGE_SIZE, offset)
        if days:
            path += "&days=" + days
        data = self.parse_json(self.api_get(path, referer), "排行接口")
        items = data.get("items")
        if not isinstance(items, list):
            raise RuntimeError("排行接口结构异常：items 缺失")
        return items

    def ranking_vod(self, entry, is_feed):
        video = (entry or {}).get("video") or {}
        author = video.get("author") or {}
        metrics = (entry or {}).get("metrics") or {}
        post_id = str(video.get("postId") or "")
        vod_id = post_id
        if is_feed and post_id:
            vod_id = ('feed@@m_'+'%s@@%s') % (post_id, int(time.time() * 1_000))
        parts = []
        if metrics.get(("d"+"ownloads")):
            parts.append("下载 %s" % metrics[('d'+'ownloads')])
        if metrics.get("archives"):
            parts.append("保存 %s" % metrics["archives"])
        vod = {
            "vod_id": vod_id,
            "vod_name": self.author_title(author),
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            "vod_pic": str(video.get(('th'+'umbnail')) or ""),
            ("vod"+"_remarks"): self.format_remarks("连刷起播" if is_feed else " · ".join(parts)),
        }
        ratio = self.ratio_of(video.get("width"), video.get("height"))
        if ratio > 0:
            vod["style"] = {"type": "rect", "ratio": ratio}
        return vod

    def user_vod(self, video, user):
        return {
            "vod_id": str(video.get("postId") or ""),
            "vod_name": self.author_title(user),
            "vod_pic": str(video.get(("th"+"umbnail")) or ""),
            ("vod_rema"+"rks"): self.format_remarks(self.date_part(video.get(('cre'+'atedAt')))),
        }

    def page_result(self, vods, raw_count, page, total=None):
        if raw_count >= PAGE_SIZE:
            pagecount = page + 1
        elif raw_count > 0:
            pagecount = page
        else:
            pagecount = 1
        result = {
            "list": vods,
            "page": page,
            ("pagecoun"+"t"): pagecount,
            "limit": PAGE_SIZE,
        }
        result["total"] = total if total is not None else len(vods)
        return result

    def parse_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def homeContent(self, filter):
        return {"class": CATEGORIES}

    def homeVideoContent(self):
        self.start_budget()
        entries = self.fetch_ranking("trend", 1)
        vods = []
        seen = set()
        for entry in entries:
            video = (entry or {}).get("video") or {}
            key = str(video.get("postId") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            vod = self.ranking_vod(entry, False)
            if vod["vod_id"]:
                vods.append(vod)
        if not vods:
            raise RuntimeError("首页内容为空，站方接口可能已改版")
        return {"list": vods}

    def categoryContent(self, tid, pg, filter, extend):
        self.start_budget()
        page = self.parse_page(pg)
        is_feed = tid == ('feed_str'+'eam')
        entries = self.fetch_ranking(tid, page)
        vods = []
        seen = set()
        for entry in entries:
            video = (entry or {}).get("video") or {}
            key = str(video.get("postId") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            vod = self.ranking_vod(entry, is_feed)
            if vod["vod_id"]:
                vods.append(vod)
        if entries and not vods:
            raise RuntimeError("分类列表结构异常：原始行数 %s 但无可出列条目" % len(entries))
        if is_feed:
            random.shuffle(vods)
        return self.page_result(vods, len(entries), page)

    def cursor_key(self, username, page):
        return ('cursor_'+'%s_%s_%s') % (self.get_host(), username, page)

    def read_cursor(self, username, page):
        stored = self.local.get(self.cursor_key(username, page), None)
        if isinstance(stored, dict) and stored.get("cursor"):
            age = time.time() - float(stored.get("ts") or 0)
            if age < 0xe10:
                return str(stored["cursor"])
        return ""

    def write_cursor(self, username, page, cursor):
        try:
            self.local.set(self.cursor_key(username, page), {"cursor": str(cursor), "ts": time.time()})
        except Exception:
            pass

    def rebuild_cursor(self, username, page):
        cursor = ""
        for current in range(1, page):
            path = ("/api/"+"users/%s/videos?limit=%s") % (quote(username, safe=""), PAGE_SIZE)
            if cursor:
                path += "&cursor=" + quote(cursor, safe="")
            resp = self.api_get(path, "/user/" + quote(username, safe=""))
            if resp and resp.get("code") == 404:
                return None
            data = self.parse_json(resp, "用户视频")
            page_info = data.get("pageInfo") or {}
            if not page_info.get(("hasN"+"extPage")) or not page_info.get(('n'+'extCursor')):
                return None
            cursor = str(page_info[("nextCu"+"rsor")])
            self.write_cursor(username, current + 1, cursor)
        return cursor

    def parse_post_id(self, keyword):
        text = str(keyword or "").strip()
        match = re.match(r"^https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]{1,15}/status/(\d{19})(?:[/?#].*)?$", text)
        if match:
            return match.group(1)
        if re.match(r"^\d{19}$", text):
            return text
        return ""

    def lookup_post(self, post_id):
        resp = self.net.req(self.get_host() + ("/api"+"/videos/lookup"), {
            "method": "POST",
            "postType": "json",
            "data": {"postId": str(post_id)},
            "headers": {
                ('Us'+'er-Agent'): DEFAULT_UA,
                "Referer": self.get_host() + "/home",
                ('Content-'+'Type'): ("applica"+"tion/json"),
            },
            "timeout": self.budget_timeout(),
            ('c'+'allTimeout'): self.budget_timeout(),
        })
        return resp

    def lookup_data(self, post_id):
        return self.net.cached(
            ('l'+'ookup_%s_%s') % (self.get_host(), post_id),
            {"ttl": 0x493e0, "stale": False},
            lambda: self._lookup_data_fresh(post_id),
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        )

    def _lookup_data_fresh(self, post_id):
        resp = self.lookup_post(post_id)
        if resp and resp.get("code") in (400, 404, 410):
            return None
        data = self.parse_json(resp, "帖子查询")
        videos = data.get("videos")
        if not isinstance(videos, list) or not videos:
            raise RuntimeError("详情数据缺失：该帖子无视频")
        return data

    def fetch_author_videos(self, username):
        if not username:
            return []
        resp = self.api_get(("/ap"+"i/users/%s/videos?limit=30") % quote(username, safe=""), "/user/" + quote(username, safe=""))
        if resp and resp.get("code") == 404:
            return []
        data = self.parse_json(resp, "同作者视频")
        videos = data.get("videos")
        if not isinstance(videos, list):
            raise RuntimeError("同作者视频结构异常：videos 缺失")
        return videos

    def detail_title(self, data):
        text_title = self.clean_text(data.get("text") or "")
        if text_title:
            return text_title[:60]
        author = data.get("author") or {}
        if author.get("username"):
            return self.author_title(author) + " 的视频"
        return "X视频"

    def clean_episode_name(self, name):
        value = str(name or "").replace("$", " ").replace("#", " ")
        return re.sub(r"\s+", " ", value).strip()

    def build_content(self, body):
        divider = ""
        for _ in range(28):
            divider += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.get_host(),
            divider,
        ]
        clean_body = self.sanitize(body)
        if clean_body:
            lines.append(clean_body)
        return "\n".join(lines)

    def searchContent(self, key, quick, pg="1"):
        self.start_budget()
        keyword = str(key or "").strip()
        page = self.parse_page(pg)
        if not keyword:
            return {"list": [], "page": page, ("pa"+"gecount"): 1, "limit": PAGE_SIZE, "total": 0}
        post_id = self.parse_post_id(keyword)
        if post_id:
            if page > 1:
                return {"list": [], "page": page, ("pagecoun"+"t"): 1, "limit": PAGE_SIZE, "total": 0}
            data = self.lookup_data(post_id)
            if data is None:
                return {"list": [], "page": page, ('pag'+'ecount'): 1, "limit": PAGE_SIZE, "total": 0}
            first = data["videos"][0]
            vod = {
                "vod_id": str(data.get("postId") or post_id),
                "vod_name": self.detail_title(data),
                "vod_pic": str(first.get(("thumbnai"+"l")) or ""),
                ('vod_rema'+'rks'): self.format_remarks(self.lookup_date(data.get(('created'+'At')))),
            }
            variants = first.get("variants") or []
            if variants:
                ratio = self.ratio_of(variants[0].get("width"), variants[0].get("height"))
                if ratio > 0:
                    vod["style"] = {"type": "rect", "ratio": ratio}
            return {"list": [vod], "page": page, ('pagecoun'+'t'): 1, "limit": PAGE_SIZE, "total": 1}
        username = keyword.lstrip("@")
        cursor = ""
        if page > 1:
            cursor = self.read_cursor(username, page)
            if not cursor:
                cursor = self.rebuild_cursor(username, page)
                if cursor is None:
                    return {"list": [], "page": page, ('pag'+'ecount'): 1, "limit": PAGE_SIZE, "total": 0}
        path = ("/api/"+"users/%s/videos?limit=%s") % (quote(username, safe=""), PAGE_SIZE)
        if cursor:
            path += "&cursor=" + quote(cursor, safe="")
        resp = self.api_get(path, "/user/" + quote(username, safe=""))
        if resp and resp.get("code") == 404:
            return {"list": [], "page": page, ('page'+'count'): 1, "limit": PAGE_SIZE, "total": 0}
        if resp and resp.get("code") == 400 and page > 1:
            rebuilt = self.rebuild_cursor(username, page)
            if rebuilt is None:
                return {"list": [], "page": page, ('pagecou'+'nt'): 1, "limit": PAGE_SIZE, "total": 0}
            path = ("/api/"+"users/%s/videos?limit=%s&cursor=%s") % (quote(username, safe=""), PAGE_SIZE, quote(rebuilt, safe=""))
            resp = self.api_get(path, "/user/" + quote(username, safe=""))
            if resp and resp.get("code") == 404:
                return {"list": [], "page": page, ('pageco'+'unt'): 1, "limit": PAGE_SIZE, "total": 0}
        data = self.parse_json(resp, "用户视频")
        videos = data.get("videos")
        if not isinstance(videos, list):
            raise RuntimeError("用户视频接口结构异常：videos 缺失")
        user = data.get("user") or {}
        vods = []
        seen = set()
        for video in videos:
            key = str(video.get("postId") or video.get("id") or "")
            if not key or key in seen:
                continue
            seen.add(key)
            vod = self.user_vod(video, user)
            if vod["vod_id"]:
                vods.append(vod)
        if videos and not vods:
            raise RuntimeError("用户视频结构异常：原始行数 %s 但无可出列条目" % len(videos))
        page_info = data.get("pageInfo") or {}
        if page_info.get(("hasNextP"+"age")) and page_info.get(("n"+"extCursor")):
            self.write_cursor(username, page + 1, str(page_info[('n'+'extCursor')]))
        total = page_info.get(('to'+'talCount'))
        if not isinstance(total, int):
            total = None
        result = self.page_result(vods, len(videos), page, total)
        if vods and page_info.get(("has"+"NextPage")):
            result[("pa"+"gecount")] = page + 1
        elif vods:
            result[("pagecoun"+"t")] = page
        return result

    def _pool_entries(self, item):
        pool, pool_page = item
        try:
            return self.fetch_ranking(pool, pool_page)
        except Exception as error:
            return error

    def _feed_detail(self, raw_id, start_post_id):
        start_data = self.lookup_data(start_post_id)
        if start_data is None:
            return {"list": [], "msg": "未找到该影片"}
        start_title = self.detail_title(start_data)
        start_thumb = str(start_data["videos"][0].get(('thu'+'mbnail')) or "")
        episodes = ["01 · %s$%s" % (self.clean_episode_name(start_title), start_post_id)]
        seen = {start_post_id}
        targets = []
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        pool_pages = [(pool, random.randint(1, 3)) for pool in ("trend", "day1", "day3")]
        pool_results = self.net.map(pool_pages, lambda item, index: self._pool_entries(item), 3)
        pool_errors = [r for r in pool_results if isinstance(r, Exception)]
        if len(pool_errors) == len(pool_results):
            raise pool_errors[0]
        for entries in pool_results:
            if isinstance(entries, Exception):
                continue
            if len(targets) >= FEED_MAX_EPISODES:
                break
            for entry in entries:
                video = (entry or {}).get("video") or {}
                post_id = str(video.get("postId") or "")
                if not post_id or post_id in seen:
                    continue
                seen.add(post_id)
                targets.append((post_id, self.author_title(video.get("author") or {})))
                if len(targets) >= FEED_MAX_EPISODES:
                    break
        random.shuffle(targets)
        for post_id, title in targets:
            seq = len(episodes) + 1
            episodes.append("%02d · %s$%s" % (seq, self.clean_episode_name(title), post_id))
        start_text = self.sanitize(start_data.get("text") or "")
        if start_text:
            body = start_text
        else:
            body = "\n".join([
                "标题：%s" % start_title,
                "分类：短视频",
                "片源：蝴蝶专线",
                "编号：%s" % start_post_id,
            ])
        return {
            "list": [{
                "vod_id": raw_id,
                "vod_name": "🔥 沉浸连刷·" + start_title,
                "vod_pic": start_thumb,
                "vod_bg": start_thumb,
                ("vod_back"+"ground"): start_thumb,
                ('vod_bann'+'er'): start_thumb,
                ('type_na'+'me'): "短视频",
                "vod_year": self.lookup_date(start_data.get(('createdA'+'t')))[:4],
                ('vod'+'_actor'): "🦋 TG群: @tvshare23",
                ("vod_d"+"irector"): "🦋 蝴蝶影视",
                ('vod_'+'remarks'): self.format_remarks("连刷起播"),
                ('vod_con'+'tent'): self.build_content(body),
                ("vod_p"+"lay_from"): "蝴蝶专线",
                ('vod_pl'+'ay_url'): "#".join(episodes),
            }]
        }

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        if raw_id.startswith("feed@@"):
            parts = raw_id.split("@@")
            start_post_id = parts[1] if len(parts) > 1 else ""
            if start_post_id.startswith("m_"):
                start_post_id = start_post_id[2:]
            if not start_post_id:
                raise RuntimeError("连刷条目缺少帖子标识")
            return self._feed_detail(raw_id, start_post_id)
        post_id = raw_id
        if not post_id:
            raise RuntimeError("条目缺少帖子标识")
        data = self.lookup_data(post_id)
        if data is None:
            return {"list": [], "msg": "未找到该影片"}
        first = data["videos"][0]
        author = data.get("author") or {}
        username = str(author.get("username") or "")
        title = self.detail_title(data)
        author_videos = self.fetch_author_videos(username)
        related_episodes = []
        for other in author_videos:
            other_post_id = str(other.get("postId") or "")
            if not other_post_id or other_post_id == post_id:
                continue
            other_name = self.clean_episode_name("%s · %s" % (self.author_title(author), self.date_part(other.get(("createdA"+"t")))))
            related_episodes.append("%s$%s" % (other_name, other_post_id))
        tweet_text = self.sanitize(data.get("text") or "")
        if tweet_text:
            body = tweet_text
        else:
            body = "\n".join([
                "标题：%s" % title,
                "分类：短视频",
                "片源：蝴蝶专线",
                "编号：%s" % post_id,
            ])
        lines = ["蝴蝶专线"]
        urls = ["播放$%s" % post_id]
        if related_episodes:
            lines.append("同作者更多")
            urls.append("#".join(related_episodes))
        poster = str(first.get(("t"+"humbnail")) or "")
        return {
            "list": [{
                "vod_id": raw_id,
                "vod_name": title,
                "vod_pic": poster,
                "vod_bg": poster,
                ('v'+'od_background'): poster,
                ('vo'+'d_banner'): poster,
                ("typ"+"e_name"): "短视频",
                "vod_year": self.lookup_date(data.get(("cr"+"eatedAt")))[:4],
                ("vod_acto"+"r"): "🦋 TG群: @tvshare23",
                ('vod'+'_director'): "🦋 蝴蝶影视",
                ("vod_rema"+"rks"): self.format_remarks(self.lookup_date(data.get(('createdA'+'t')))),
                ('vod_con'+'tent'): self.build_content(body),
                ('vod_play'+'_from'): "$$$".join(lines),
                ('vod'+'_play_url'): "$$$".join(urls),
            }]
        }

    def detailContent(self, ids):
        self.start_budget()
        if not ids:
            return {"list": []}
        responses = self.net.map(ids, lambda video_id, index: self._detail(video_id), 4)
        merged = []
        messages = []
        for response in responses:
            merged.extend(response.get("list") or [])
            if response.get("msg"):
                messages.append(response["msg"])
        result = {"list": merged}
        if messages and not merged:
            result["msg"] = messages[0]
        elif messages:
            result["msg"] = "；".join(messages)
        return result
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def playerContent(self, flag, id, vipFlags):
        self.start_budget()
        post_id = str(id or "")
        if not post_id:
            return {"parse": 0, "url": "", "header": {}, "msg": "缺少播放标识"}
        try:
            data = self.lookup_data(post_id)
        except Exception as error:
            return {"parse": 0, "url": "", "header": {}, "msg": str(error) or type(error).__name__}
        if data is None:
            return {"parse": 0, "url": "", "header": {}, "msg": "该帖子不存在或已被删除"}
        try:
            variants = data["videos"][0].get("variants") or []
            usable = []
            for variant in variants:
                if not isinstance(variant, dict):
                    continue
                url = str(variant.get("url") or "")
                if url.startswith("http"):
                    usable.append(variant)
            if not usable:
                return {"parse": 0, "url": "", "header": {}, "msg": "该视频无可用播放地址"}

            def bitrate_of(item):
                try:
                    return int(item.get("bitrate") or 0)
                except Exception:
                    return 0

            mp4_variants = [v for v in usable if "mp4" in str(v.get(("conte"+"ntType")) or "").lower()]
            pool = mp4_variants if mp4_variants else usable
            pool.sort(key=bitrate_of, reverse=True)
            chosen = pool[0]
            play_url = str(chosen["url"])
            path_part = play_url.split("?")[0].lower()
            content_type = str(chosen.get(('cont'+'entType')) or "").lower()
            if not (path_part.endswith(".mp4") or path_part.endswith(".m3u8")):
                joiner = "&" if "?" in play_url else "?"
                if "mpegurl" in content_type or "m3u8" in content_type:
                    play_url = play_url + joiner + ('format='+'.m3u8')
                elif "mp4" in content_type:
                    play_url = play_url + joiner + ("forma"+"t=.mp4")
            return {
                "parse": 0,
                "url": play_url,
                "header": {('User-A'+'gent'): DEFAULT_UA},
            }
        except Exception as error:
            message = str(error) or type(error).__name__
            return {"parse": 0, "url": "", "header": {}, "msg": message}

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
