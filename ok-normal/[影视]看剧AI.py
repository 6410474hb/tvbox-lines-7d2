# coding=utf-8
"""
TVBox Python 源：看剧AI (kanju1.ai -> kanju91.com)
====================================================
仅供个人学习、研究接口协议使用，请勿上传、分享或用于任何商业用途。

接口要点（逆向自站点 Web 前端）：
  1. 所有 /v1/* 请求都要求 HMAC-SHA256 签名，签名串为：
         METHOD \n path?query \n timestamp_ms \n nonce
     密钥由前端 JS 内置（见 SIGN_KEY）。
  2. path?query 必须使用「已 URL 编码」的形态参与签名，中文搜索词也不例外。
  3. 目录：/v1/feed/home（首页板块）、/v1/browse/catalog（分类/搜索/翻页）
  4. 详情：/v1/catalog/{id}/detail  +  /v1/catalog/{id}/episodes
  5. 播放：/v1/playback/resolve/{episode_token}  ->  line_options[]
           /v1/playback/resolve-line  {ticket}    ->  最终 m3u8/mp4 直链

清晰度选择（重要）：
  站点把 1080P 官方线排在 4K 之前（preference_weight 更高），
  直接按站点顺序或权重取会永远拿到 1080。本源改为：
    ① 按线路名显式解析清晰度（4K/1080/720…）作为主排序键；
    ② 先串行解析排名第一的线路（通常就是 4K），命中即返回；
    ③ 若失败（片源缺失/片头占位图/限流 429）再并发兜底。
  resolve-line 有频率限制，不能一次性满并发，否则会 429 而退回低清晰度。

宿主兼容：TVBox(js) / CatVodSpider / 影视仓 等主流 Python 源宿主。
"""

import hashlib
import hmac
import json
import random
import re
import time
from urllib.parse import quote

import requests
from base.spider import Spider as BaseSpider


# ----------------------------------------------------------------------------
# 配置
# ----------------------------------------------------------------------------
SITES = [
    "https://kanju91.com",
    "https://kanju1.ai",
]

SIGN_KEY = "557d0e4ae929f438da6bd84412374e6086b8af09b3fed54bf22601d5bf8c54a0"

BUILD_VERSION = "dianyingtiantang-v2026.10.18.1-library-download-f05b45a438ff-web"
PROTOCOL_VERSION = "2026-07-05.library-v2.playback-v1"
CLIENT_NAME = "dianyingtiantang-frontend"
CLIENT_VERSION = "1.0.0"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")

# 解析线路时的并发数 / 最多尝试条数
# 站点对 resolve-line 有频率限制（429 请求太频繁），并发不宜过高
LINE_WORKERS = 4
LINE_TRY_LIMIT = 10

# 兼容旧宿主的异常打印函数
try:
    print
except Exception:  # pragma: no cover
    def print(*args, **kwargs):
        pass


def _log(*args):
    try:
        print("[kanju]", *args)
    except Exception:
        pass


class Spider(BaseSpider):

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def getName(self):
        return "看剧AI"

    def init(self, extend=""):
        """host 由 TVBox 注入（如 https://kanju91.com），失败时回退内置站点。"""
        self.base = (extend or "").strip().rstrip("/")
        if not self.base.startswith("http"):
            self.base = SITES[0]

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Referer": self.base + "/",
            "Origin": self.base,
            "x-ai-movie-client-name": CLIENT_NAME,
            "x-ai-movie-client-version": CLIENT_VERSION,
            "x-ai-movie-build-version": BUILD_VERSION,
            "x-ai-movie-protocol-version": PROTOCOL_VERSION,
        })

        # 探测真实接口域名（kanju1.ai 是跳转页，实际接口在 kanju91.com）
        try:
            self.base = self._canonical()
            self.session.headers.update({
                "Referer": self.base + "/",
                "Origin": self.base,
            })
        except Exception as e:
            _log("canonical probe fail:", e)

        self._guest_login()
        return self

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    def _canonical(self):
        """
        两个域名都能直接访问接口（kanju1.ai 与主站共用同一后端），
        因此优先沿用宿主传入的 host，仅在它不可用时按 SITES 顺序探测。
        """
        candidates = []
        for h in [self.base] + SITES:
            h = (h or "").strip().rstrip("/")
            if h.startswith("http") and h not in candidates:
                candidates.append(h)

        for h in candidates:
            try:
                r = self.session.get(h + "/v1/runtime/bootstrap", timeout=8)
                if r.status_code == 200:
                    return h
            except Exception:
                continue
        return self.base

    def _guest_login(self):
        """创建匿名会话（可选，但能拿到 ai_movie_session，成功率更稳）。"""
        if getattr(self, "_logging_in", False):
            return
        self._logging_in = True
        try:
            aid = "web_%s" % "".join(random.choice("0123456789abcdef") for _ in range(32))
            self._post("/v1/users/anonymous", {"anonymous_id": aid}, retry=False, timeout=10)
        except Exception as e:
            _log("guest login skipped:", e)
        finally:
            self._logging_in = False

    # ------------------------------------------------------------------
    # 签名请求
    # ------------------------------------------------------------------
    @staticmethod
    def _nonce():
        """
        服务端对 (nonce) 做去重校验，并发下随机数碰撞会返回
        "Request signature nonce was already used"，因此用 uuid4 保证唯一。
        """
        try:
            import uuid
            return uuid.uuid4().hex
        except Exception:
            return "%032x" % random.getrandbits(128)
    def _sign(self, path_query, method="GET", body=None):
        ts = str(int(time.time() * 1000))
        nonce = self._nonce()
        msg = "%s\n%s\n%s\n%s" % (method.upper(), path_query, ts, nonce)
        sig = hmac.new(SIGN_KEY.encode("utf-8"),
                       msg.encode("utf-8"),
                       hashlib.sha256).hexdigest()
        headers = {
            "x-ai-movie-timestamp": ts,
            "x-ai-movie-nonce": nonce,
            "x-ai-movie-signature": sig,
        }
        if body is not None:
            headers["Content-Type"] = "application/json"
        return headers

    def _request(self, path, params=None, method="GET", body=None, retry=True, timeout=20):
        """
        组装 path?query（已编码）+ 签名后请求。
        params 为 list of (key, value)，保证参数顺序就是签名顺序。
        """
        qs = ""
        if params:
            qs = "?" + "&".join(
                "%s=%s" % (k, quote(str(v), safe="")) for k, v in params
            )
        path_query = path + qs
        url = self.base + path_query
        headers = self._sign(path_query, method, body)

        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False, separators=(",", ":"))

        net_retry = 1 if retry else 0   # 网络异常重试次数
        rl_retry = 2                    # 429 限流退避次数（与 retry 无关）
        attempts = 1 + max(net_retry, 0) + rl_retry

        for attempt in range(attempts):
            try:
                if method.upper() == "POST":
                    r = self.session.post(url, data=data, headers=headers, timeout=timeout)
                else:
                    r = self.session.get(url, headers=headers, timeout=timeout)
            except Exception as e:
                if net_retry > 0:
                    net_retry -= 1
                    time.sleep(0.4)
                    continue
                _log("request fail:", path, e)
                return None

            if 200 <= r.status_code < 300:
                try:
                    return r.json()
                except Exception:
                    _log("bad json:", path, r.text[:120])
                    return None

            if r.status_code == 401 and attempt == 0 and retry:
                # 签名过期 / 会话丢失：重建会话后重试一次
                self._guest_login()
                headers = self._sign(path_query, method, body)
                continue

            if r.status_code == 429 and rl_retry > 0:
                # 频率限制：退避后重签（nonce/timestamp 必须换新）再试
                rl_retry -= 1
                time.sleep(0.8 + random.random() * 0.7)
                headers = self._sign(path_query, method, body)
                continue

            _log("http %s:" % r.status_code, path, r.text[:160])
            return None
        return None

    def _get(self, path, params=None, **kw):
        return self._request(path, params, "GET", None, **kw)

    def _post(self, path, body, **kw):
        return self._request(path, None, "POST", body, **kw)

    # ------------------------------------------------------------------
    # 工具
    # ------------------------------------------------------------------
    @staticmethod
    def _num(v):
        try:
            x = int(v)
            return x
        except Exception:
            return 0

    @staticmethod
    def _img(url):
        """站点海报多为 gimg0.baidu.com 代理地址，原样交给宿主即可。"""
        return url or ""

    def _kind_name(self, kind, card=None):
        m = {
            "movie": "电影",
            "series": "剧集",
            "anime": "动漫",
            "variety": "综艺",
            "documentary": "纪录片",
            "short_drama": "短剧",
        }
        return m.get(kind, "影视")

    def _vod(self, c):
        kind = c.get("content_kind") or ""
        remarks = c.get("remarks") or ""
        if not remarks:
            remarks = self._kind_name(kind, c)
        areas = []
        if c.get("year"):
            areas.append(str(c.get("year")))
        if c.get("area"):
            areas.append(c.get("area"))
        if kind:
            areas.append(self._kind_name(kind))

        return {
            "vod_id": c.get("id") or c.get("selected_variant_id") or "",
            "vod_name": c.get("title") or "",
            "vod_pic": self._img(c.get("poster_url") or c.get("carousel_url")),
            "vod_remarks": remarks,
            "vod_year": str(c.get("year") or ""),
            "vod_area": c.get("area") or "",
            "vod_lang": c.get("language") or "",
            "vod_actor": "、".join(c.get("actors") or []),
            "vod_director": "、".join(c.get("directors") or []),
            "vod_content": c.get("description") or "",
            "vod_tag": self._kind_name(kind),
            "type_name": " / ".join([x for x in areas if x]),
        }

    # ------------------------------------------------------------------
    # 首页
    # ------------------------------------------------------------------
    def homeContent(self, filter):
        cats = [
            {"type_id": "movie", "type_name": "电影"},
            {"type_id": "series", "type_name": "剧集"},
            {"type_id": "anime", "type_name": "动漫"},
            {"type_id": "variety", "type_name": "综艺"},
            {"type_id": "documentary", "type_name": "纪录片"},
            {"type_id": "short_drama", "type_name": "短剧"},
        ]

        filters = {}
        for t in ["movie", "series", "anime", "variety", "documentary", "short_drama"]:
            filters[t] = [
                {
                    "key": "area",
                    "name": "地区",
                    "value": [
                        {"n": "全部", "v": ""},
                        {"n": "中国大陆", "v": "中国大陆"},
                        {"n": "美国", "v": "美国"},
                        {"n": "韩国", "v": "韩国"},
                        {"n": "日本", "v": "日本"},
                        {"n": "中国香港", "v": "中国香港"},
                        {"n": "中国台湾", "v": "中国台湾"},
                        {"n": "英国", "v": "英国"},
                        {"n": "法国", "v": "法国"},
                    ],
                },
                {
                    "key": "year",
                    "name": "年份",
                    "value": [{"n": "全部", "v": ""}] + [
                        {"n": str(y), "v": str(y)} for y in range(2026, 2009, -1)
                    ],
                },
                {
                    "key": "genre",
                    "name": "类型",
                    "value": [{"n": "全部", "v": ""}] + [
                        {"n": x, "v": x} for x in
                        ["剧情", "喜剧", "动作", "爱情", "科幻", "悬疑", "恐怖", "犯罪",
                         "动画", "奇幻", "冒险", "战争", "历史", "纪录", "古装", "武侠"]
                    ],
                },
            ]

        try:
            data = self._get("/v1/feed/home", [
                ("scope", "public"), ("mode", "preview"),
                ("sections", "12"), ("cards", "18"),
            ])
        except Exception as e:
            _log("home feed fail:", e)
            data = None

        videos = []
        if data:
            seen = set()
            for sec in data.get("sections") or []:
                for c in sec.get("cards") or []:
                    vid = c.get("id") or ""
                    if not vid or vid in seen:
                        continue
                    seen.add(vid)
                    v = self._vod(c)
                    # 首页列表带上板块名，便于区分
                    if sec.get("title") and sec.get("title") not in v["vod_remarks"]:
                        v["vod_remarks"] = "%s · %s" % (sec.get("title"), v["vod_remarks"])
                    videos.append(v)

        return {"class": cats, "filters": filters, "list": videos}

    # ------------------------------------------------------------------
    # 分类 / 搜索
    # ------------------------------------------------------------------
    def _catalog(self, page, keyword=None, kind=None, area=None, year=None, genre=None):
        # 注意：服务端只接受这几个参数名（area / genre / year / kind / q），
        # 传错会被 400 拒绝；参数值在 _request 里统一 quote。
        params = [("page", str(page)), ("limit", "20")]
        if keyword:
            params.append(("q", keyword))
        if kind:
            params.append(("kind", kind))
        if area:
            params.append(("area", area))
        if year:
            params.append(("year", year))
        if genre:
            params.append(("genre", genre))

        data = self._get("/v1/browse/catalog", params)
        if not data:
            return [], 0, page

        cards = data.get("cards") or []
        videos = []
        kept = {}  # (归一化标题, 类型) -> [(原标题, 年份)]

        def _is_dup(norm, kind, year):
            for _t, y2 in kept.get((norm, kind), []):
                if y2 and year and y2 != year:
                    continue      # 同名不同年：不同作品，保留
                return True
            return False

        def _is_variant(norm, kind):
            # 「庆余年,全世界…(别名)」与「庆余年,全世界…$别名」这类同源变体
            for n2, k2 in kept_variant:
                if k2 != kind:
                    continue
                short, long_ = (norm, n2) if len(norm) <= len(n2) else (n2, norm)
                if len(short) >= 8 and long_.startswith(short):
                    return True
            return False

        kept_variant = []

        for c in cards:
            vid = c.get("id")
            title = (c.get("title") or "").strip()
            # 搜索结果里同一部剧常有多个版本（标点/后缀不同），归一化后去重
            norm = re.sub(r"[\s,，、:：·.。()（）【】\[\]《》$!！?？\-—_]+", "", title).lower()
            kind = c.get("content_kind") or ""
            year = str(c.get("year") or "")
            if not vid or not norm or _is_dup(norm, kind, year) or _is_variant(norm, kind):
                continue
            kept.setdefault((norm, kind), []).append((title, year))
            if norm not in [n for n, _ in kept_variant]:
                kept_variant.append((norm, kind))
            videos.append(self._vod(c))

        pg = data.get("pagination") or {}
        total = self._num(pg.get("total"))
        has_more = bool(pg.get("has_more"))
        next_page = self._num(pg.get("next_page")) or (page + 1 if has_more else page)
        return videos, total, next_page

    def homeVideoContent(self):
        return {"list": self.homeContent(False).get("list", [])}

    @staticmethod
    def _pagecount(page, total, videos, nextp):
        if total:
            return max(page, (total + 19) // 20)
        return nextp if videos else page

    def categoryContent(self, tid, pg, filter, extend):
        page = self._num(pg) or 1
        extend = extend or {}
        tid = tid or ""

        keyword = None
        kind = tid if tid in ("movie", "series", "anime", "variety",
                              "documentary", "short_drama") else None
        if tid.startswith("search:"):
            keyword = tid[len("search:"):]

        videos, total, nextp = self._catalog(
            page,
            keyword=keyword,
            kind=kind,
            area=(extend.get("area") or "").strip(),
            year=(extend.get("year") or "").strip(),
            genre=(extend.get("genre") or "").strip(),
        )

        return {
            "page": page,
            "pagecount": self._pagecount(page, total, videos, nextp),
            "limit": 20,
            "total": total,
            "list": videos,
        }

    def searchContent(self, key, quick, pg="1"):
        page = self._num(pg) or 1
        videos, total, nextp = self._catalog(page, keyword=key)
        return {
            "page": page,
            "pagecount": self._pagecount(page, total, videos, nextp),
            "limit": 20,
            "total": total,
            "list": videos,
        }

    # ------------------------------------------------------------------
    # 详情
    # ------------------------------------------------------------------
    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vod_id = ids[0] if isinstance(ids, (list, tuple)) else ids
        vod_id = str(vod_id)

        detail = self._get("/v1/catalog/%s/detail" % quote(vod_id, safe="")) or {}
        if not detail.get("title"):
            # 部分场景只有基础接口
            detail = self._get("/v1/catalog/%s" % quote(vod_id, safe="")) or detail

        eps = self._episodes(vod_id)

        # 按 episode_track 分组（正片 / 预告 / 花絮…）
        tracks = {}
        order = []
        for e in eps:
            track = e.get("episode_track") or "main"
            if track not in tracks:
                tracks[track] = []
                order.append(track)
            tracks[track].append(e)

        track_label = {"main": "正片", "trailer": "预告", "extra": "花絮", "extras": "花絮"}

        play_from = []
        play_url = []
        for track in order:
            items = tracks[track]
            label = detail.get("title") or ""
            if track != "main":
                label = "%s-%s" % (label, track_label.get(track, track))
            names, urls = [], []
            for e in items:
                ep_title = e.get("title") or ("第%s集" % (e.get("number") or ""))
                token = e.get("token") or ""
                if not token:
                    continue
                names.append(ep_title.replace("$", " ").replace("#", " "))
                # 播放值：集名$集token
                urls.append("%s$%s" % (names[-1], token))
            if urls:
                play_from.append(label)
                play_url.append("#".join(urls))

        vod = {
            "vod_id": vod_id,
            "vod_name": detail.get("title") or "",
            "vod_pic": self._img(detail.get("poster_url") or detail.get("backdrop_url")),
            "vod_remarks": detail.get("remarks") or detail.get("episode_progress_text") or "",
            "vod_year": str(detail.get("year") or ""),
            "vod_area": detail.get("area") or "",
            "vod_lang": detail.get("language") or "",
            "vod_actor": "、".join(detail.get("actors") or []),
            "vod_director": "、".join(detail.get("directors") or []),
            "vod_content": detail.get("description") or "",
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        if detail.get("content_kind"):
            vod["vod_tag"] = self._kind_name(detail.get("content_kind"))

        return {"list": [vod]}

    def _episodes(self, vod_id):
        eps = []
        offset = 0
        limit = 48
        for _ in range(30):
            data = self._get(
                "/v1/catalog/%s/episodes" % quote(vod_id, safe=""),
                [("limit", str(limit)), ("offset", str(offset))],
            )
            if not data:
                break
            batch = data.get("episodes") or []
            eps.extend(batch)
            pg = data.get("episode_pagination") or {}
            if not pg.get("has_more") or not batch:
                break
            offset = self._num(pg.get("next_offset")) or (offset + limit)
        return eps

    # ------------------------------------------------------------------
    # 播放
    # ------------------------------------------------------------------
    def playerContent(self, flag, id, vipFlags):
        token = id or ""
        if "$" in token:
            token = token.split("$")[-1]

        headers = {
            "User-Agent": UA,
            "Referer": self.base + "/",
            "Origin": self.base,
        }

        if not token:
            return {"parse": 1, "playUrl": "", "url": "", "header": headers}

        try:
            url = self._resolve_playable(token)
        except Exception as e:
            _log("playerContent error:", e)
            url = ""

        if url:
            return {
                "parse": 0,
                "playUrl": "",
                "url": url,
                "header": headers,
            }

        # 兜底：交给宿主用网页播放器嗅探
        return {
            "parse": 1,
            "playUrl": "",
            "url": "%s/player/%s" % (self.base, token),
            "header": headers,
        }

    def _resolve_playable(self, token):
        """
        1) resolve 拿到线路列表（偶发单次超时，必须重试）
        2) 按清晰度排序，分批尝试 ticket
        3) 取第一条 m3u8/mp4 直链；官方线路的片头占位图会被过滤
        """
        data = None
        for attempt in range(3):
            data = self._get("/v1/playback/resolve/%s?view=compact" %
                             quote(token, safe=""), None, retry=False, timeout=25)
            if data and data.get("line_options"):
                break
            if attempt < 2:
                time.sleep(0.5 + attempt * 0.5)
        if not data:
            return ""

        lines = data.get("line_options") or []
        if not lines:
            return ""

        # 统一排序后再解析，避免「已解析的直链」绕过清晰度比较
        try:
            lines = sorted(lines, key=self._line_score)
        except Exception:
            pass
        lines = lines[:LINE_TRY_LIMIT]

        # 其中若已带直链，按排序顺序记录，但不能直接 return
        # （否则会抢在更高清晰度的待解析线路之前，例如 1080zyk 的直链盖过 4K）
        direct = {}
        for idx, ln in enumerate(lines):
            u = ln.get("url") or ""
            if ln.get("resolved") and u.startswith("http") and self._is_media(u):
                direct[idx] = u

        # 构建「线路 -> 待解析 ticket」的有序队列
        pending = []
        for idx, ln in enumerate(lines):
            t = ln.get("resolve_ticket") or ""
            u = ln.get("url") or ""
            if not t and u.startswith("resolve://"):
                t = u[len("resolve://"):]
            # 已带直链的线路不再重复解析
            if t and idx not in direct:
                pending.append((idx, t))

        if not pending:
            for idx in sorted(direct):
                return direct[idx]
            return ""

        # 先看已带直链的线路：如果它比所有待解析线路排名都靠前，直接用
        if direct:
            first_direct = min(direct)
            if first_direct < pending[0][0] and self._is_media(direct[first_direct]):
                return direct[first_direct]

        # 核心策略：先串行请求排名第一的线路（通常就是 4K）。
        # 站点对 resolve-line 有限流，一次满并发容易被 429 打断，
        # 只发 1 个请求命中率最高、也最快；失败再并发下一批兜底。
        first_idx, first_ticket = pending[0]
        url = self._resolve_one(first_ticket, retries=2)
        if url and self._is_media(url):
            return url

        # 首条失败（片源缺失/占位图/限流），再按批次并发兜底
        pos = 1
        while pos < len(pending):
            batch = pending[pos:pos + LINE_WORKERS]
            pos += len(batch)

            idx, url = self._resolve_lines_first(batch)
            if idx is not None and url and self._is_media(url):
                return url

        for idx in sorted(direct):
            u = direct[idx]
            if u and self._is_media(u):
                return u
        return ""

    def _resolve_one(self, ticket, retries=1):
        """解析单个 ticket，失败重试（服务端偶发 404/429）。"""
        for a in range(retries):
            d = self._post("/v1/playback/resolve-line?view=compact",
                           {"ticket": ticket}, retry=False, timeout=20)
            if d:
                u = (d.get("line") or {}).get("url") or ""
                if u:
                    return u
            if a + 1 < retries:
                time.sleep(0.5)
        return ""

    @staticmethod
    def _quality(label):
        """从线路名解析清晰度等级，数值越大越清晰。"""
        s = (label or "").upper()
        for key, rank in (("8K", 8000), ("4K", 4000), ("2K", 2000),
                          ("2160", 2160), ("1440", 1440), ("1080", 1080),
                          ("720", 720), ("540", 540), ("480", 480)):
            if key in s:
                return rank
        if "超清" in s or "蓝光" in s or "高清" in s:
            return 900
        if "标清" in s:
            return 400
        return 600  # 未标注的按中等处理

    def _line_score(self, ln):
        """
        排序键（升序）：清晰度 -> 流类型 -> 站点权重 -> 非官方线优先。

        必须用清晰度做主序：站点把 1080 系列排在 4K 之前（preference_weight 更高），
        直接按站点权重排就永远拿不到 4K。
        """
        label = ln.get("label") or ""

        q = self._quality(label)

        # 流类型：m3u8（HLS，可自适应）> 已解析直链 > 其余待解析
        if ln.get("url_kind") == "m3u8":
            stream_rank = 0
        elif ln.get("resolved") and (ln.get("url") or "").startswith("http"):
            stream_rank = 1
        else:
            stream_rank = 2

        weight = self._num(ln.get("preference_weight"))

        # 官方线的 ticket 偶尔返回片头占位图，但成本极低（过滤即可），
        # 这里只做同级微调，不影响清晰度主序
        official = 1 if "官方" in label else 0

        return (-q, stream_rank, -weight, official)

    @staticmethod
    def _is_media(u):
        if not u or not u.startswith("http"):
            return False
        low = u.lower().split("?")[0]
        # 过滤图片（官方线路的片头占位图）
        if re.search(r"\.(jpg|jpeg|png|webp|gif|avif)$", low):
            return False
        return True

    def _resolve_lines_first(self, batch, timeout=15.0):
        """
        并发解析一小批 (idx, ticket)，**一旦排名靠前的线路成功就立即返回**。

        站点接口单次响应可能 1~9s，若等待整批完成会白等最慢那条；
        这里按 0.1s 轮询，命中即走，直接省掉几秒等待。
        返回 (idx, url) 或 (None, "")。
        """
        results = {}

        def work(idx, t):
            attempts = 2 if idx == batch[0][0] else 1   # 最优先线路多给一次机会
            for a in range(attempts):
                d = self._post("/v1/playback/resolve-line?view=compact",
                               {"ticket": t}, retry=False, timeout=15)
                if d:
                    u = (d.get("line") or {}).get("url") or ""
                    if u:
                        results[idx] = u
                        return
                if a == 0:
                    time.sleep(0.3)

        try:
            from concurrent.futures import ThreadPoolExecutor
            pool = ThreadPoolExecutor(max_workers=LINE_WORKERS)
            try:
                for idx, t in batch:
                    pool.submit(work, idx, t)

                deadline = time.time() + timeout
                while time.time() < deadline:
                    if results:
                        # 已有一条成功；再给它极短的窗口，看更靠前的线路是否也返回
                        best = min(results)
                        if best == batch[0][0]:
                            return best, results[best]
                        time.sleep(0.15)
                        if results:
                            best = min(results)
                            return best, results[best]
                    time.sleep(0.1)
            finally:
                pool.shutdown(wait=False)
        except Exception as e:
            _log("parallel resolve fallback:", e)
            for idx, t in batch:
                if idx not in results:
                    work(idx, t)
            if results:
                best = min(results)
                return best, results[best]

        if results:
            best = min(results)
            return best, results[best]
        return None, ""

    # ------------------------------------------------------------------
    # 本地代理（部分线路要求特定 Referer，宿主播放失败时可用）
    # ------------------------------------------------------------------
    def localProxy(self, params):
        try:
            url = params.get("url") or ""
            if not url:
                return [404, "text/plain", "missing url"]
            r = self.session.get(url, headers={
                "User-Agent": UA,
                "Referer": self.base + "/",
            }, timeout=20)
            return [200, "application/vnd.apple.mpegurl", r.content]
        except Exception as e:
            return [500, "text/plain", str(e)]
