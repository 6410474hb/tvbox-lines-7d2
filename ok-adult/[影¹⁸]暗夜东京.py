# -*- coding: utf-8 -*-
"""
satomi.cc (暗夜东京) TVBox Python 源
================================================
实测时间: 2026-11-27/28, 未登录 + 已登录 (本机 Chrome)
站点: https://satomi.cc/  (JS 渲染站, 列表/详情/搜索/分类可匿名浏览)
媒体域名: https://media.satomi.cc/
登录接口: POST /api/auth/login (GET 回 500 而非统一 404, 其余
  /api/user/login、/api/login、/api/auth/signin GET 均 404, 故判定此为登录接口;
  请求体字段名未抓包证实, 本源按 email/password 优先试, 见 _login)

已验证的 JSON 接口 (全部 GET, 无需鉴权, robots.txt 披露):
  首页最新  GET /api/extreme-home/latest?page={pg}
            -> {"data":[...20条...],"success":true,"hasMore":true,"user":null}
            实测 p1: postId 5041..5022, hasMore=true, 无 total/totalPages
  分类列表  GET /api/category/{id}/posts?page={pg}
            -> {"data":{"list":[...18条...],"total":711,"totalPages":40},"success":true}
            单条: postId/title/coverImage/categoryId/tags/viewCount/replyCount/
                  likeCount/authorName/authorAvatar/createdAt
            分类 id 校验 >=5; 实测总量 (2026-11-27):
              8=反差纪实 711条/40页, 11=熟女伦理 124条/7页,
              12=黄果AI 156条/9页, 13=顶级探花 106条/6页, 合计 1097 条
            注意 12 分类 title 为 "" 或 " " (空标题), 标签第 3 个起是剧名,
            如 "AI短剧,AI成人短剧,城中村站街女们,失足女,玩弄", 本源用它作标题兜底
  帖子详情  GET /api/media-post/detail/{id}
            -> {"success":true,"playbackAccess":"LOGIN_REQUIRED","postAuthor":{...},
                "currentUser":null,"post":{...},"mediaList":[...],"comments":[],
                "isLiked":false,"canManagePost":false}
            post: id/title/country/content/authorId/categoryId/viewCount/
                  replyCount/likeCount/createdAt/tags
            mediaList 单项: id/postId/type/imageUrl/isCover/m3u8Url/status/
                        durationSeconds/createTime
              type=1 图片 (image_1..5.jpg + frame_1_1..9.jpg)
              type=2 视频 (imageUrl=poster_1.jpg, durationSeconds 如 1908=31:48)
  相关推荐  GET /api/media-post/{id}/recommendations
            -> {"success":true,"hasMore":true,"items":[{postId/title/categoryId/
                coverImage/videoCount/durationSeconds/viewCount/likeCount/
                reason/match}]}
  风俗导航  GET /api/fuzoku/home | /api/fuzoku/meta | /api/fuzoku/shops
            (本源未用, 仅记录)

未验证 / 已证实 404 (不要再试):
  /api/posts, /api/categories, /api/media, /api/category/8,
  /api/extreme-home/, /api/extreme-home/posts, /api/extreme-home/list,
  /api/extreme-home/featured, /api/extreme-home?page=1,
  /api/hookup/, /api/media-post/search, /api/media-search,
  /api/media-search/search, /api/search, /api/media-post/list
  -> 统一 {"success":false,"errorCode":404,"message":"找不到请求的接口"}
  搜索接口 (2026-11-28 用户本机抓包 + browser.open 复核通过):
  GET /api/media-search/posts?keyword={kw}&page={pg}&size=12&users=12
    -> {"totalResults":53,"totalUsers":0,"success":true,"totalPages":5,
        "pageSize":12,"currentPage":1,"keyword":"反差婊",
        "posts":[{id,createdAt,replyCount,author:{id,avatar,username},
                  coverImage,likeCount,viewCount,title,excerpt,
                  categoryName,categoryId,tags}, ...12条...], "users":[]}
    实测 "反差婊" 53 条/5 页, 每页 12 条, 首条 5041; "伊春燕" 1 条/1 页.
    注意 posts 用 id (不是 postId), 作者是嵌套 author.username,
    categoryName 直接给分类名. 此前猜的 POST /api/media-post/search
    是错的, 已删掉; GET /api/media-post/search 等仍 404, 不要再试.

关键 — 播放需登录, 已登录实测通过 (2026-11-28, 本机 Chrome):
  未登录时详情接口 playbackAccess="LOGIN_REQUIRED", 视频项 m3u8Url 为 null.
  登录后同一接口 playbackAccess="ALLOWED", type=2 视频项下发带签名的 m3u8:
    https://media.satomi.cc/videos/202611/tg_{uuid}/index.m3u8?expires=...&sign=...
    例 5041: durationSeconds 1908 (31:48), expires 为取流后约 30 分钟
    (实测 expires=1795797561, 即 2026-11-28 00:39 CST), 故 m3u8 须现取现播,
    不要缓存. 页面播放器用 blob: 地址, 真链只在详情接口里.
  登录页表单: 邮箱地址 + 密码 + "在这台设备上记住我", 提交后有
  Cloudflare Turnstile 人机验证. 云端浏览器多次提交均被 Turnstile 拒绝
  ("安全验证未通过, 请刷新页面后重试"), 未报账号密码错; 本机 Chrome
  一次通过并登录成功. 因此直接调登录接口可能同样撞 Turnstile,
  本源 _login 只是尽力试, 失败时不影响匿名浏览.
登录用法 (TVBox 源 ext, 三选一, 按优先顺序):
  1) user=邮箱&pass=密码 — spider 在详情前 POST /api/auth/login 换会话
     (请求体未抓包证实, 先试 {"email","password"}, 再试 username/rememberMe
     变体; 成功则 CookieJar 自动带会话 Cookie, 失败则回落匿名)
  2) cookie=xxxx — 把已登录浏览器里的 Cookie 原样贴进来, 最稳,
     尤其在 Turnstile 挡住接口登录时用这个
  3) token=xxxx — 同时发 Authorization: Bearer 与 Cookie: token=
  账号密码不要写进 spider 文件本身, 只放 TVBox 的 ext 里.

用法 (TVBox):
  把本文件按 TVBox Python 源方式加载, ext 留空即可浏览.
"""

import http.cookiejar
import json
import re
import time
import urllib.parse
import urllib.request

BASE = "https://satomi.cc"

# 首屏(首页)网络超时: 首页打开体验最关键, 用较短超时避免卡死首屏;
# 列表翻页/搜索/详情可稍长, 保持 _get_json 默认 20s.
_HOME_TIMEOUT = 8

# 进程级图片地址缓存: coverImage 同一帖子反复出现(首页/分类/搜索/详情),
# _abs_pic 拼接是无状态纯函数, 但每次都要做字符串判断, 用缓存省掉重复计算。
_ABS_PIC_CACHE = {}
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# 内置 Cookie 槽位 (按用户要求加的, 值留空, 由使用者自己本地填):
#   把已登录浏览器里的 Cookie 字符串贴到下面引号里, 例如
#   DEFAULT_COOKIE = "SESSION=...; forum_presence=...; cf_clearance=..."
#   只填 SESSION 这一项通常就够详情接口认出登录态.
#   千万别贴成 {"cookie": "..."} 这种 JSON 外壳 — Cookie 值里本身就有 ';',
#   带外壳会被当成坏请求头, 列表也会跟着没数据 (已修: 现在会清洗外壳,
#   且坏 Cookie 不再拖垮匿名列表, 但正确写法仍是上面这种纯字符串).
# 注意: Cookie 就是登录态, 会过期 (cf_clearance 更短), 填了之后不要把
# 这个文件发给别人; 失效后重新登录再贴一次, 或改用 ext 的 user=/pass=,
# 让 spider 自己 POST /api/auth/login 换会话.
DEFAULT_COOKIE = "forum_presence=2ea56f1b-8679-4d4c-8821-e5e17e2d984a.5M6dAc_a1iOguLz31TpU4w-30TL7C5T53eZ7g3FKQe8; _ga=GA1.1.503298529.1795791449; SESSION=MTU3NDY1OTctMWQ0ZC00MDMzLWFmMGUtZjkxZDRjYjE0YjZh; _ga_BSHG0ERRY5=GS2.1.s1795794433$o2$g1$t1795796808$j60$l0$h0"

CATEGORIES = [
    {"type_id": "latest", "type_name": "最新影像"},
    {"type_id": "8", "type_name": "反差纪实"},
    {"type_id": "11", "type_name": "熟女伦理"},
    {"type_id": "12", "type_name": "黄果AI"},
    {"type_id": "13", "type_name": "顶级探花"},
]
CAT_NAME = {c["type_id"]: c["type_name"] for c in CATEGORIES}

# 搜索 (已验证, 见文件头): GET /api/media-search/posts?keyword=&page=&size=12&users=12
SEARCH_URL = "/api/media-search/posts?keyword={kw}&page={pg}&size=12&users=12"


def _fmt_dur(sec):
    try:
        sec = int(sec)
    except Exception:
        return ""
    if sec <= 0:
        return ""
    h, m = divmod(sec, 3600)
    m, s = divmod(m, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%02d:%02d" % (m, s)


def _abs_pic(u):
    if not u:
        return ""
    v = _ABS_PIC_CACHE.get(u)
    if v is not None:
        return v
    if u.startswith("http"):
        v = u
    elif u.startswith("//"):
        v = "https:" + u
    elif u.startswith("/"):
        v = BASE + u
    else:
        v = u
    # 只缓存有限数量, 防止极端情况下字典无限膨胀
    if len(_ABS_PIC_CACHE) < 4096:
        _ABS_PIC_CACHE[u] = v
    return v


def _clean_cookie(v):
    """Cookie 值里本身就有 ';' 分隔多项, 不能按 ';' 切.
    兼容几种贴法, 都只取纯 Cookie 字符串, 不要 JSON 外壳:
      "SESSION=...; _ga=..."                  -> 原样
      {"cookie": "SESSION=...; _ga=..."}      -> 取 cookie 字段
      'cookie=SESSION=...; _ga=...'           -> 去掉 cookie= 前缀
    返回 "" 表示没有可用 Cookie."""
    if v is None:
        return ""
    if isinstance(v, dict):
        return _clean_cookie(v.get("cookie") or v.get("Cookie") or "")
    if not isinstance(v, str):
        return ""
    s = v.strip().strip('"').strip("'").strip()
    if s.startswith("{"):
        try:
            j = json.loads(s)
            if isinstance(j, dict):
                return _clean_cookie(j.get("cookie") or j.get("Cookie") or "")
        except Exception:
            pass
        # 不是合法 JSON 但套了 {} 外壳: 去掉首尾花括号再试一次
        s = s.strip("{}").strip()
        if s.startswith('"cookie"'):
            try:
                j = json.loads("{" + s + "}")
                if isinstance(j, dict):
                    return _clean_cookie(j.get("cookie") or "")
            except Exception:
                pass
    if s.lower().startswith("cookie="):
        s = s[len("cookie="):].strip().strip('"').strip("'")
    # 去掉末尾多余的 } / " (贴 JSON 时常带上)
    s = s.rstrip('}').rstrip('"').strip()
    return s


def _parse_ext(ext):
    """解析 TVBox ext. 关键: Cookie 值含 ';', 必须整段取, 不能按 ';' 切,
    否则 SESSION 等后半段会被切掉 / 变成别的 key, 导致登录失效.
    兼容: dict / JSON 字符串 {"cookie": "...", "user": ...} /
    "user=..&pass=.." / "cookie=SESSION=...; _ga=..." (cookie 放最后)."""
    if isinstance(ext, dict):
        d = dict(ext)
        if "cookie" in d:
            d["cookie"] = _clean_cookie(d["cookie"])
        return d
    if not ext or not isinstance(ext, str):
        return {}
    s = ext.strip()
    if s.startswith("{"):
        try:
            j = json.loads(s)
            if isinstance(j, dict):
                return _parse_ext(j)
        except Exception:
            pass
    d = {}
    # 先整段取出 cookie= 之后的内容 (它可能含 ';', 且通常在最后)
    m = re.search(r"(?:^|[;&])cookie=", s, re.IGNORECASE)
    if m:
        head, tail = s[:m.start()], s[m.end():]
        # cookie 后若还跟了 &user= / &pass= / &token=, 把那部分切回普通解析
        cut = re.search(r"&(user|pass|password|email|username|token)=", tail, re.IGNORECASE)
        if cut:
            d.update(_parse_ext(head + tail[cut.start():]))
            tail = tail[:cut.start()]
        d["cookie"] = _clean_cookie(tail)
        s = head
    for part in re.split(r"[;&]", s):
        if "=" in part:
            k, v = part.split("=", 1)
            d[k.strip().strip('"{')] = v.strip().strip('"}')
    return d


class Spider:
    def __init__(self, ext=""):
        self.ext = _parse_ext(ext)
        # 优先级: ext 的 cookie= > 文件里内置的 DEFAULT_COOKIE
        # (DEFAULT_COOKIE 也可能是误贴成 {"cookie": "..."} 的 JSON/字典, 一并清洗)
        self.cookie = _clean_cookie(self.ext.get("cookie", "") or DEFAULT_COOKIE)
        self.token = self.ext.get("token", "")
        # user/pass 优先用 email 别名, 其次 username
        self.user = (self.ext.get("user") or self.ext.get("email")
                     or self.ext.get("username") or "")
        self.password = self.ext.get("pass") or self.ext.get("password") or ""
        self._jar = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._jar))
        self._login_tried = False
        self._logged_in = bool(self.cookie or self.token)

    # ---------- http ----------
    def _headers(self):
        h = {
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Referer": BASE + "/",
        }
        if self.cookie:
            h["Cookie"] = self.cookie
        if self.token:
            h["Authorization"] = "Bearer " + self.token
            if not self.cookie:
                h["Cookie"] = "token=" + self.token
        return h

    def _get_json(self, path, timeout=20):
        url = BASE + path if path.startswith("/") else path
        req = urllib.request.Request(url, headers=self._headers())
        try:
            with self._opener.open(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "ignore")
        except Exception:
            # Cookie 写坏 (如带了 {"cookie": ...} 外壳) 时服务端可能直接拒掉,
            # 不能让它把列表也拖垮: 去掉 Cookie/Token 再试一次匿名请求.
            # 列表/搜索本来就是匿名的, 只有详情才真需要登录.
            if not (self.cookie or self.token):
                raise
            h = {k: v for k, v in self._headers().items()
                 if k not in ("Cookie", "Authorization")}
            req2 = urllib.request.Request(url, headers=h)
            with self._opener.open(req2, timeout=timeout) as r:
                raw = r.read().decode("utf-8", "ignore")
        return json.loads(raw)

    def _post_json(self, path, data):
        url = BASE + path
        body = json.dumps(data).encode("utf-8")
        h = self._headers()
        h["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=body, headers=h, method="POST")
        with self._opener.open(req, timeout=20) as r:
            raw = r.read().decode("utf-8", "ignore")
        return json.loads(raw) if raw.strip() else {}

    def _login(self):
        """POST /api/auth/login 换会话. 请求体未抓包证实, 按常见变体依次试.
        成功标志: success=true, 或 CookieJar 拿到会话 Cookie, 或返回 token.
        任何一步失败都静默回落匿名浏览, 不抛错 (Turnstile 可能挡住接口登录)."""
        if self._login_tried or self._logged_in or not (self.user and self.password):
            return self._logged_in
        self._login_tried = True
        bodies = [
            {"email": self.user, "password": self.password},
            {"email": self.user, "password": self.password, "rememberMe": True},
            {"username": self.user, "password": self.password},
            {"email": self.user, "password": self.password, "remember": True},
        ]
        for body in bodies:
            try:
                j = self._post_json("/api/auth/login", body)
            except Exception:
                continue
            token = ""
            if isinstance(j, dict):
                token = (j.get("token") or j.get("accessToken") or ""
                         if not isinstance(j.get("data"), dict)
                         else (j.get("data") or {}).get("token") or "")
            has_cookie = any(c.name for c in self._jar)
            if (isinstance(j, dict) and j.get("success")) or token or has_cookie:
                if token:
                    self.token = token
                self._logged_in = True
                return True
            # success=false 可能是字段名不对, 继续试下一个变体
        return False

    def _ensure_login(self):
        if not self._logged_in:
            self._login()

    # ---------- list mapping ----------
    @staticmethod
    def _vod_from_list_item(it):
        pid = it.get("postId") or it.get("id")
        title = (it.get("title") or "").strip()
        if not title:
            # 黄果AI 分类 title 为空, 标签形如 "AI短剧,AI成人短剧,<剧名>,..."
            tags = [t.strip() for t in (it.get("tags") or "").split(",") if t.strip()]
            skip = {"AI短剧", "AI成人短剧", "AI换脸", "换脸", "剧情"}
            rest = [t for t in tags if t not in skip]
            title = rest[0] if rest else (tags[0] if tags else "无标题 #%s" % pid)
        dur = _fmt_dur(it.get("durationSeconds"))
        remarks = ""
        if dur:
            remarks = dur
        vc = it.get("viewCount")
        if vc is not None:
            remarks = (remarks + " · " if remarks else "") + "%s浏览" % vc
        if it.get("videoCount"):
            remarks = (remarks + " · " if remarks else "") + "%s段" % it.get("videoCount")
        created = (it.get("createdAt") or "")[:10]
        author = it.get("author") or {}
        author_name = it.get("authorName") or (
            author.get("username") if isinstance(author, dict) else "") or ""
        return {
            "vod_id": str(pid),
            "vod_name": title,
            "vod_pic": _abs_pic(it.get("coverImage") or ""),
            "vod_remarks": remarks,
            "vod_year": created[:4],
            "vod_actor": author_name,
            "vod_tag": it.get("tags") or "",
            "vod_area": "",
            "vod_director": it.get("categoryName") or "",
        }

    def _category_page(self, tid, pg):
        j = self._get_json("/api/category/%s/posts?page=%s" % (tid, pg))
        data = j.get("data") or {}
        lst = data.get("list") or []
        total_pages = data.get("totalPages") or 0
        return [self._vod_from_list_item(x) for x in lst if x.get("postId") or x.get("id")], total_pages

    def _latest_page(self, pg):
        # /api/extreme-home/latest: data 是直接的列表, 无 totalPages, 靠 hasMore 翻页
        j = self._get_json("/api/extreme-home/latest?page=%s" % pg, timeout=_HOME_TIMEOUT)
        lst = j.get("data") or []
        has_more = bool(j.get("hasMore"))
        vods = [self._vod_from_list_item(x) for x in lst if x.get("postId") or x.get("id")]
        # TVBox 要一个 pagecount; 有更多就给当前页+1, 让它能继续翻
        return vods, (int(pg) + 1 if has_more else int(pg))

    # 首页列表内存缓存: homeContent 是打开 TVBox 就触发的高频接口,
    # 命中缓存时直接返回, 免掉一次网络往返, 首屏几乎瞬时。
    _home_cache = None
    _home_cache_ts = 0.0
    _HOME_CACHE_TTL = 60  # 秒

    # ---------- TVBox 入口 ----------
    def homeContent(self, filter=False):
        # 优先命中缓存 (60s 内), 避免每次打开都同步等网络, 首屏秒开.
        if (self._home_cache is not None
                and time.time() - self._home_cache_ts < self._HOME_CACHE_TTL):
            return self._home_cache
        try:
            vods, _ = self._latest_page(1)
        except Exception:
            # 网络失败时若有过期缓存, 用过期缓存兜底而不是返回空首页
            if self._home_cache is not None:
                return self._home_cache
            vods = []
        result = {"class": CATEGORIES, "list": vods, "filters": {}}
        self._home_cache = result
        self._home_cache_ts = time.time()
        return result

    def homeVideoContent(self):
        return self.homeContent()

    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = str(tid)
        try:
            if tid in ("latest", "0"):
                vods, pagecount = self._latest_page(int(pg))
            else:
                vods, pagecount = self._category_page(tid, int(pg))
        except Exception:
            return {"list": [], "page": int(pg), "pagecount": 0, "total": 0}
        return {"list": vods, "page": int(pg),
                "pagecount": int(pagecount or 0), "total": 0}

    def detailContent(self, ids):
        pid = str(ids[0]) if isinstance(ids, (list, tuple)) else str(ids)
        # 详情是唯一需要登录的接口: 有 user/pass 时先登录换 m3u8, 再取详情
        # (m3u8 带 expires+sign, 约 30 分钟有效, 每次点播都现取)
        self._ensure_login()
        j = self._get_json("/api/media-post/detail/%s" % pid)
        post = j.get("post") or {}
        media = j.get("mediaList") or []
        author = j.get("postAuthor") or {}
        playback = j.get("playbackAccess") or ""

        pics = [m for m in media if m.get("type") == 1]
        videos = [m for m in media if m.get("type") == 2]
        cover = ""
        for m in pics:
            if m.get("isCover"):
                cover = m.get("imageUrl") or ""
                break
        if not cover and pics:
            cover = pics[0].get("imageUrl") or ""
        if not cover and videos:
            cover = videos[0].get("imageUrl") or ""

        remarks = []
        for v in videos:
            d = _fmt_dur(v.get("durationSeconds"))
            if d:
                remarks.append(d)
        if videos:
            remarks.append("%d段视频" % len(videos))
        remarks.append("%s浏览" % post.get("viewCount", ""))
        if playback == "LOGIN_REQUIRED":
            remarks.append("需登录播放")

        vod = {
            "vod_id": pid,
            "vod_name": post.get("title") or "",
            "vod_pic": _abs_pic(cover),
            "vod_year": (post.get("createdAt") or "")[:4],
            "vod_area": post.get("country") or "",
            "vod_actor": author.get("username") or post.get("authorName") or "",
            "vod_director": CAT_NAME.get(str(post.get("categoryId") or ""), ""),
            "vod_tag": post.get("tags") or "",
            "vod_content": (post.get("content") or "").strip(),
            "vod_remarks": " · ".join([r for r in remarks if r]),
            "vod_play_from": "satomi",
            "vod_play_url": "",
        }

        # 有 m3u8 才给播放线路 (匿名时为 null, 登录后若接口下发则自动可播)
        plays = []
        for i, v in enumerate(videos, 1):
            m3u8 = v.get("m3u8Url")
            if not m3u8:
                continue
            d = _fmt_dur(v.get("durationSeconds"))
            name = "视频%d" % i + (" " + d if d else "")
            plays.append("%s$%s" % (name, m3u8))
        if plays:
            vod["vod_play_url"] = "#".join(plays)
        elif videos:
            # 无可播地址时不编造 m3u8, 留空并在备注里写明需登录
            vod["vod_play_from"] = "satomi(需登录)"
        return {"list": [vod]}

    @staticmethod
    def _extract_list(j):
        if not isinstance(j, dict):
            return []
        if isinstance(j.get("posts"), list):
            return j["posts"]
        if isinstance(j.get("data"), dict):
            return j["data"].get("list") or []
        if isinstance(j.get("data"), list):
            return j["data"]
        if isinstance(j.get("list"), list):
            return j["list"]
        if isinstance(j.get("items"), list):
            return j["items"]
        return []

    def searchContent(self, key, quick=False, pg="1"):
        kw = urllib.parse.quote(key)
        try:
            j = self._get_json(SEARCH_URL.format(kw=kw, pg=pg))
        except Exception:
            return {"list": []}
        lst = self._extract_list(j)
        vods = [self._vod_from_list_item(x) for x in lst
                if x.get("postId") or x.get("id")]
        return {"list": vods, "page": int(pg) if str(pg).isdigit() else 1,
                "pagecount": int(j.get("totalPages") or 0),
                "total": int(j.get("totalResults") or 0)}

    def playerContent(self, flag, id, vipFlags=None):
        # detail 已直接给 m3u8, 无需二次解析; parse:0 直播
        return {"parse": 0, "url": id, "header": {"User-Agent": UA, "Referer": BASE + "/"}}

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, "text/plain", None, "satomi spider: localProxy not used"]
