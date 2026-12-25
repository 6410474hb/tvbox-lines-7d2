#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
找剧AI（zhaoju8.com）Python 爬虫源  —— T4 继承式（from base.spider import Spider）

站点画像（全部为 2026-10-24 实测结果，非默认占位值）
--------------------------------------------------------------
站点性质 : Vite + React SPA，纯 JSON API 驱动，无任何服务端渲染 HTML
CMS/接口 : 自研 REST API（前缀 /v1/），接口带 HMAC-SHA256 请求签名
签名算法 : message = "{METHOD}\n{pathname+search}\n{timestamp_ms}\n{nonce}"
           signature = HMAC-SHA256(secret, message).hexdigest()   （分隔符必须是真实换行 \n）
           请求头：x-ai-movie-timestamp / x-ai-movie-nonce / x-ai-movie-signature
                   x-ai-movie-client-name / -client-version / -build-version / -protocol-version
实测接口 :
   首页      GET  /v1/feed/home                             -> sections[]（各分区含 cards[]）
   分类/榜单 GET  /v1/browse/catalog?kind=..&page=&limit=   -> cards[] + pagination(page,total,has_more)
   榜单      GET  /v1/browse/catalog?hot_list_key=..&limit=  -> cards[]
   搜索      GET  /v1/browse/catalog?q=..&page=&limit=       -> cards[]（实测 page>1 为空，搜索仅单页）
   详情      GET  /v1/catalog/{av_id}                        -> episodes[](token) + episode_pagination
   选线路    GET  /v1/playback/resolve/{episode_token}       -> line_options[]（含 provider_id/label/url）
   取地址    POST /v1/playback/resolve-line?view=compact     -> line.url（resolve:// 票据需此步换取真实地址）
播放实测 : m3u8 线路直出地址 200 + application/vnd.apple.mpegurl + #EXTM3U 校验通过；
           resolve_ticket 线路经 resolve-line 换出真实 mp4（200 / video/mp4，可 Range 请求）
分类来源 : 站点内容类型枚举 U=[movie,series,short_drama,anime,variety,documentary,sports,adult]
           + 站点热榜键 tv_domestic/tv_korean/tv_japanese/tv_american/movie_high_score/movie_hot/movie_nowplaying
图标来源 : 站点 manifest 与 favicon 声明的 /assets/zhaoju-z-play.png（1280x1280）
           分类图标取该分类在首页推荐流中的首个封面（真实可达），无封面时回退站点图标
已知边界 : kind=adult（站点枚举里的 18+）匿名请求实测恒返回 0 条卡片
           （adult=true 参数实测等同无筛选），故不放入分类列表，避免出现永久空分类。
           搜索接口无分页能力（实测 page=2 返回 0 条），searchContent 如实返回单页。
"""

import hashlib
import hmac
import json
import re
import secrets
import time
from urllib.parse import quote, urlencode, urlparse

import requests
from base.spider import Spider

# ---- 站点签名常量（2026-10-24 从 /assets/movie-card-runtime-*.js 提取并实测通过） ----
SECRET = "8f18c8e472a9fefbab7108f5c447f69b48a4b5d34f662ed83163167fc10fb3b8"
HDR_TS = "x-ai-movie-timestamp"
HDR_NONCE = "x-ai-movie-nonce"
HDR_SIG = "x-ai-movie-signature"
CLIENT_NAME = "movie-search-frontend"
CLIENT_VERSION = "1.0.0"
BUILD_VERSION = "20261021T204524Z-98df10a3f414-98df10a3f414-98df10a3f414"
PROTOCOL_VERSION = "2026-07-05.library-v2.playback-v1"

# ---- 分类配置（站点内容类型枚举实测所得） ----
KIND_LABELS = [
    ("series", "电视剧"),
    ("movie", "电影"),
    ("short_drama", "短剧"),
    ("anime", "动漫"),
    ("variety", "综艺"),
    ("documentary", "纪录片"),
    ("sports", "体育"),
]
HOT_LISTS = [
    ("tv_domestic", "国产剧热榜"),
    ("tv_korean", "韩剧在追"),
    ("tv_japanese", "日剧上新"),
    ("tv_american", "美剧续看"),
    ("movie_high_score", "豆瓣高分电影"),
    ("movie_hot", "电影热播"),
    ("movie_nowplaying", "院线热映"),
]
TREND_ID = "trend:day"
TREND_LABEL = "大家都在看"

# 站点 update_status 枚举 -> 中文连载状态（实测取值 ongoing / completed）
STATUS_LABELS = {"ongoing": "连载中", "completed": "已完结"}

# 站点首页推荐流分区 -> 分类图标的对应关系（用于给分类配真实封面）
SECTION_ICON_MAP = {
    "series": "feed_sec_hot_tv_domestic",
    "movie": "feed_sec_hot_movie_hot",
    "tv_domestic": "feed_sec_hot_tv_domestic",
    "tv_korean": "feed_sec_hot_tv_korean",
    "tv_japanese": "feed_sec_hot_tv_japanese",
    "tv_american": "feed_sec_hot_tv_american",
    "movie_high_score": "feed_sec_hot_movie_high_score",
    "movie_hot": "feed_sec_hot_movie_hot",
    "movie_nowplaying": "feed_sec_hot_movie_nowplaying",
}

PAGE_SIZE = 20

# 实测该站搜索接口没有翻页能力（page>1 返回 0 条卡片），故搜索结果恒为单页，
# 不使用伪分页值；宿主请求超出单页时如实返回空列表。
SEARCH_PAGE_COUNT = 1


class Spider(Spider):
    def getName(self):
        return "找剧AI"

    def init(self, extend=""):
        self.name = "找剧AI"
        self.host = "https://zhaoju8.com"
        self.secret = SECRET
        self.icon = self.host + "/assets/zhaoju-z-play.png"
        self.logo = self.host + "/assets/zhaoju-logo-blue.png"
        self.last_error = ""
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
            "Origin": self.host,
            "x-ai-movie-client-name": CLIENT_NAME,
            "x-ai-movie-client-version": CLIENT_VERSION,
            "x-ai-movie-build-version": BUILD_VERSION,
            "x-ai-movie-protocol-version": PROTOCOL_VERSION,
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        # 媒体探测专用会话：站点签名/Origin/Referer 头会被部分播放 CDN 直接 403 拒绝，
        # 故探测时必须用只带 UA 的干净会话（实测 clean session + Range = 206 video/mp4）。
        self.probe_session = requests.Session()
        self.probe_session.headers.update({"User-Agent": self.headers["User-Agent"]})
        self._feed_cache = None
        self._icon_cache = {}
        if isinstance(extend, dict):
            self.host = str(extend.get("host") or self.host).rstrip("/")

    # ------------------------------------------------------------------ 签名与请求
    def _sign(self, method, path):
        ts = str(int(time.time() * 1000))
        nonce = secrets.token_hex(16)
        msg = "%s\n%s\n%s\n%s" % (method.upper(), path, ts, nonce)
        sig = hmac.new(self.secret.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
        return {HDR_TS: ts, HDR_NONCE: nonce, HDR_SIG: sig}

    def _api(self, method, path, body=None, timeout=20, retry=True):
        """path 必须是完整路径（含 ?query），签名与实际请求路径逐字一致。"""
        headers = dict(self.headers)
        headers.update(self._sign(method, path))
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            r = self.session.request(
                method.upper(), self.host + path, data=data, headers=headers,
                timeout=timeout, verify=False, proxies=self.session.proxies or None,
            )
            if r.status_code in (200, 201):
                return r.json()
            # 签名时间戳可能被服务端判定过期，换新签名重试一次
            if r.status_code == 401 and retry:
                return self._api(method, path, body=body, timeout=timeout, retry=False)
            self.last_error = "HTTP %s %s" % (r.status_code, path)
            return {}
        except Exception as exc:
            self.last_error = "%s: %s" % (type(exc).__name__, exc)
            return {}

    def _q(self, params):
        pairs = [(k, str(v)) for k, v in params.items() if v is not None and str(v) != ""]
        return urlencode(pairs, quote_via=quote)

    # ------------------------------------------------------------------ 字段映射
    def _fix(self, url):
        if not url:
            return ""
        url = str(url).strip()
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.host + url
        return url

    def _item(self, card, kind_hint=""):
        kind = str(card.get("content_kind") or kind_hint or "")
        label = dict(KIND_LABELS).get(kind, "")
        remarks = str(card.get("remarks") or "").strip()
        if label and remarks:
            remarks = label + "·" + remarks
        elif label:
            remarks = label
        item = {
            "vod_id": str(card.get("id") or ""),
            "vod_name": str(card.get("title") or ""),
            "vod_pic": self._fix(card.get("poster_url") or card.get("carousel_url") or card.get("backdrop_url") or ""),
            "vod_remarks": remarks,
        }
        year = card.get("year")
        if year:
            item["vod_year"] = str(year)
        area = str(card.get("area") or "").strip()
        if area:
            item["vod_area"] = area
        genres = card.get("genres") or []
        if isinstance(genres, list) and genres:
            item["vod_class"] = ",".join([str(g) for g in genres[:4]])
        if card.get("backdrop_url"):
            item["vod_pic_thumb"] = self._fix(card.get("backdrop_url"))
        return item

    # ------------------------------------------------------------------ 首页
    def _feed(self):
        if self._feed_cache is not None:
            return self._feed_cache
        data = self._api("GET", "/v1/feed/home")
        self._feed_cache = data if isinstance(data, dict) else {}
        return self._feed_cache

    def _section_icons(self):
        """用首页推荐流各分区首个真实封面作为分类图标，取不到则回退站点图标。"""
        icons = {}
        feed = self._feed()
        for sec in feed.get("sections", []) or []:
            cards = sec.get("cards") or []
            if not cards:
                continue
            pic = self._fix(cards[0].get("poster_url") or cards[0].get("carousel_url") or "")
            if pic:
                icons[sec.get("id")] = pic
        return icons

    def _catalog_icon(self, tid):
        """首页推荐流未覆盖的分类，取其列表首个真实封面作为图标（实测可达）。"""
        if tid in self._icon_cache:
            return self._icon_cache[tid]
        params = {"page": 1, "limit": 1}
        if tid.startswith("kind:"):
            params["kind"] = tid.split(":", 1)[1]
        elif tid.startswith("hot:"):
            params["hot_list_key"] = tid.split(":", 1)[1]
        else:
            params["sort"] = "trending"
        pic = ""
        data = self._api("GET", "/v1/browse/catalog?" + self._q(params))
        if isinstance(data, dict):
            cards = data.get("cards") or []
            if cards:
                pic = self._fix(cards[0].get("poster_url") or cards[0].get("carousel_url") or "")
        self._icon_cache[tid] = pic
        return pic

    def homeContent(self, filter):
        icons = self._section_icons()
        classes = []
        folders = []
        for kind, label in KIND_LABELS:
            tid = "kind:" + kind
            classes.append({"type_id": tid, "type_name": label})
            pic = icons.get(SECTION_ICON_MAP.get(kind, "")) or self._catalog_icon(tid) or self.icon
            folders.append({
                "vod_id": tid, "vod_name": label, "vod_pic": pic,
                "vod_remarks": "分类", "vod_tag": "folder",
            })
        for key, label in HOT_LISTS:
            tid = "hot:" + key
            classes.append({"type_id": tid, "type_name": label})
            pic = icons.get(SECTION_ICON_MAP.get(key, "")) or self._catalog_icon(tid) or self.icon
            folders.append({
                "vod_id": tid, "vod_name": label, "vod_pic": pic,
                "vod_remarks": "榜单", "vod_tag": "folder",
            })
        classes.append({"type_id": TREND_ID, "type_name": TREND_LABEL})
        folders.append({
            "vod_id": TREND_ID, "vod_name": TREND_LABEL,
            "vod_pic": icons.get("feed_sec_everyone_watching") or self._catalog_icon(TREND_ID) or self.icon,
            "vod_remarks": "榜单", "vod_tag": "folder",
        })
        filters = {}
        for kind, _label in KIND_LABELS:
            filters["kind:" + kind] = [{
                "key": "sort", "name": "排序",
                "value": [
                    {"n": "最新", "v": "latest"},
                    {"n": "热播", "v": "trending"},
                ],
            }]
        return {
            "class": classes,
            "list": folders,
            "filters": filters,
        }

    def homeVideoContent(self):
        feed = self._feed()
        out = []
        seen = set()
        for sec in feed.get("sections", []) or []:
            for card in sec.get("cards") or []:
                vid = str(card.get("id") or "")
                if not vid or vid in seen:
                    continue
                seen.add(vid)
                out.append(self._item(card))
        return {"list": out}

    # ------------------------------------------------------------------ 分类与榜单
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        tid = str(tid or "").strip()
        params = {"page": pg, "limit": PAGE_SIZE}
        if tid == TREND_ID:
            params["sort"] = "trending"
        elif tid.startswith("hot:"):
            params["hot_list_key"] = tid.split(":", 1)[1]
        else:
            if tid.startswith("kind:"):
                kind = tid.split(":", 1)[1]
            else:
                kind = tid or "series"
            params["kind"] = kind
            sort = ""
            if isinstance(extend, dict):
                sort = str(extend.get("sort") or "").strip()
            if sort == "trending":
                params["sort"] = "trending"
            elif sort == "latest":
                params["intent"] = "latest_catalog"
        data = self._api("GET", "/v1/browse/catalog?" + self._q(params))
        if not isinstance(data, dict):
            data = {}
        cards = data.get("cards") or []
        pagination = data.get("pagination") or {}
        try:
            total = int(pagination.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        limit = PAGE_SIZE
        if pagination.get("has_more"):
            pagecount = pg + 1
            if total:
                pagecount = max(pagecount, (total + limit - 1) // limit)
        else:
            pagecount = pg
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": limit,
            "total": total if total else len(cards),
            "list": [self._item(c) for c in cards],
        }

    # ------------------------------------------------------------------ 搜索
    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() and int(pg) > 0 else 1
        params = {"q": key, "page": pg, "limit": PAGE_SIZE}
        data = self._api("GET", "/v1/browse/catalog?" + self._q(params))
        if not isinstance(data, dict):
            data = {}
        cards = data.get("cards") or []
        pagination = data.get("pagination") or {}
        try:
            total = int(pagination.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        # 实测该搜索接口无翻页能力（page>1 返回 0 条），如实返回单页结果
        pagecount = SEARCH_PAGE_COUNT
        if cards and pg > SEARCH_PAGE_COUNT:
            pagecount = pg
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total if total else len(cards),
            "list": [self._item(c) for c in cards],
        }

    # ------------------------------------------------------------------ 详情与线路
    def _resolve(self, token):
        data = self._api("GET", "/v1/playback/resolve/" + quote(str(token), safe=""))
        if not isinstance(data, dict):
            return []
        lines = data.get("line_options") or []
        return lines if isinstance(lines, list) else []

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, list) and ids else ids
        vid = str(vid or "").strip()
        detail = self._api("GET", "/v1/catalog/" + quote(vid, safe=""))
        if not isinstance(detail, dict) or not detail.get("episodes"):
            return {"list": []}
        episodes = detail.get("episodes") or []
        vod = {
            "vod_id": vid,
            "vod_name": str(detail.get("title") or ""),
            "vod_pic": self._fix(detail.get("poster_url") or detail.get("carousel_url") or ""),
            "vod_year": str(detail.get("year") or ""),
            "vod_area": str(detail.get("area") or ""),
            "vod_lang": str(detail.get("language") or ""),
            "vod_remarks": str(
                detail.get("remarks")
                or detail.get("episode_progress_text")
                or STATUS_LABELS.get(str(detail.get("update_status") or ""), "")
            ),
            "vod_content": str(detail.get("description") or ""),
        }
        genres = detail.get("genres") or []
        if isinstance(genres, list):
            vod["vod_class"] = ",".join([str(g) for g in genres])
        actors = detail.get("actors") or []
        if isinstance(actors, list):
            vod["vod_actor"] = ",".join([str(a) for a in actors[:12]])
        directors = detail.get("directors") or []
        if isinstance(directors, list):
            vod["vod_director"] = ",".join([str(d) for d in directors])
        if detail.get("backdrop_url"):
            vod["vod_pic_thumb"] = self._fix(detail.get("backdrop_url"))

        ep_list = []
        for idx, ep in enumerate(episodes):
            token = str(ep.get("token") or "").strip()
            if not token:
                continue
            name = str(ep.get("title") or "").strip() or ("第%d集" % (idx + 1))
            ep_list.append((name, token))

        # 用首集实测该剧可用线路，形成多线路（站点实测不同剧集线路集合一致）
        line_opts = self._resolve(ep_list[0][1]) if ep_list else []
        lines = []
        seen_provider = set()
        for opt in line_opts:
            pid = str(opt.get("provider_id") or "").strip()
            if not pid or pid in seen_provider:
                continue
            seen_provider.add(pid)
            label = str(opt.get("label") or "").strip() or pid
            lines.append((label, pid))

        from_list = []
        url_list = []
        if lines:
            for label, pid in lines:
                from_list.append(label)
                entries = []
                for name, token in ep_list:
                    entries.append("%s$%s|%s" % (name, token, pid))
                url_list.append("#".join(entries))
        else:
            from_list.append(self.name)
            url_list.append("#".join(["%s$%s" % (name, token) for name, token in ep_list]))

        if len(from_list) != len(url_list) or not ep_list:
            return {"list": []}
        vod["vod_play_from"] = "$$$".join(from_list)
        vod["vod_play_url"] = "$$$".join(url_list)
        return {"list": [vod]}

    # ------------------------------------------------------------------ 播放
    def _is_media(self, url):
        path = urlparse(str(url or "")).path.lower()
        return bool(re.search(r"\.(?:m3u8|mp4)(?:$|[?#])", path)) or ".m3u8" in str(url).lower() or ".mp4" in str(url).lower()

    def _probe_media(self, url):
        """媒体门禁：只有实测通过（m3u8 含 #EXTM3U / 视频 MIME / ftyp 魔数）才允许 parse:0。

        站点直出线路含多种 CDN：部分 mp4 源只有带 Range 的请求才返回 206 与真实
        媒体头（实测裸 GET 会被拒），故先按 Range 探测，再退化为普通 GET。
        """
        if not url:
            return ""
        for rng in ("bytes=0-4095", ""):
            try:
                headers = {"User-Agent": self.headers["User-Agent"]}
                if rng:
                    headers["Range"] = rng
                r = self.probe_session.get(
                    url, headers=headers, timeout=20, verify=False, stream=True,
                    allow_redirects=True, proxies=self.probe_session.proxies or None,
                )
                if r.status_code >= 400:
                    r.close()
                    continue
                head = next(r.iter_content(4096), b"")
                ctype = (r.headers.get("Content-Type") or "").lower()
                final = r.url or url
                r.close()
                if ".m3u8" in str(final).lower() or "mpegurl" in ctype:
                    if b"#EXTM3U" in head:
                        return final
                    continue
                if b"ftyp" in head[:16] or "video/" in ctype:
                    return final
                if "octet-stream" in ctype and self._is_media(final):
                    return final
            except Exception:
                continue
        return ""

    def _resolve_line(self, ticket):
        data = self._api(
            "POST", "/v1/playback/resolve-line?view=compact",
            body={"ticket": str(ticket)}, timeout=25,
        )
        if not isinstance(data, dict):
            return ""
        line = data.get("line") or {}
        return str(line.get("url") or "").strip()

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        token, _, provider = raw.partition("|")
        lines = self._resolve(token)
        chosen = None
        if provider:
            for opt in lines:
                if str(opt.get("provider_id") or "") == provider:
                    chosen = opt
                    break
        if chosen is None:
            for opt in lines:
                if opt.get("selected"):
                    chosen = opt
                    break
        if chosen is None and lines:
            chosen = lines[0]
        url = str((chosen or {}).get("url") or "").strip()
        if url.startswith("resolve://"):
            url = self._resolve_line(url[len("resolve://"):])
        if not url:
            return {"parse": 1, "url": "", "header": json.dumps({"User-Agent": self.headers["User-Agent"]})}
        media = self._probe_media(url)
        play_url = media or url
        netloc = urlparse(play_url).netloc
        header = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": ("https://%s/" % netloc) if netloc else (self.host + "/"),
        }
        return {"parse": 0 if media else 1, "url": play_url, "header": json.dumps(header)}