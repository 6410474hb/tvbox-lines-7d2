# musicSdk TVBox 爬虫 [v6-1222]（OK 规范）
# v5：默认端口 9527→9528（与 lxserver 冲突），配合服务 [v6-1222]，
# py+ZIP 必须同换；ext 曾手填 9527 的需改 9528 或清空走默认。
# v4：学参考 lxmusic py——榜单封面直取平台原生接口（单请求带图，
# 与服务榜单列表并行合并），不再逐榜补图；热搜 py 侧并发搜首曲补图、
# 空图不缓存；详情不再等补图、stash 异步。配合服务 v4（停重预热）。
# v3：热搜词卡补首曲封面（服务 /hot?cover=1，启动预热）；详情走服务
# 聚合接口一次返回+启动预热全部榜单详情；选集 id 改短 token（歌曲暂存
# 服务 /stash，旧版 100 首×4 线 268KB 拖宿主渲染约 7 秒，现约 15KB）。
# 需服务 v3-1221，旧服务自动降级（热搜无图/分页拉取/打包选集）。
# v2：封面补齐（榜单首曲封面/歌曲缺图并发补/http 升 https）+
# 详情提速（选集载荷瘦身、分页并行、歌词封面并行、进程内缓存）。
# 榜单封面需服务 v2-1221（boards?cover=1），旧服务自动降级无图。
# 配合本地 musicSdk 实验室服务运行（洛雪 musicSdk Node 服务，
# 默认 http://127.0.0.1:9528）：先在 VodPlus 实验室启动服务，
# 再加本源。播放直链需服务包根目录放洛雪音源 user-api.js，
# 未配时如实提示，不伪造直链。ext 可配服务地址：
#   ""（默认 127.0.0.1:9528）/ "http://127.0.0.1:9528" /
#   {"url":"http://127.0.0.1:9528"}
# 分类：五源榜单（酷我/酷狗/QQ/网易/咪咕，点榜单进歌曲集）
# + 歌单广场（筛选切源/排序）+ 热搜（点词进搜索结果集）。
# 详情线路按歌曲实际音质档：Hi-Res/无损/高品/标准。
import base64
import hashlib
import json
import re
import ssl
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode

try:
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
except Exception:
    requests = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def getProxyUrl(self, *args, **kwargs):
                return ""

VERSION = "v6-1222"
DEFAULT_BASE = "http://127.0.0.1:9528"
TIMEOUT = 15
# 歌曲载荷白名单：音源脚本实际用到的字段（id/hash/歌名/歌手等），
# 丢弃 types 明细/lrc/otherSource 等大字段，选集串体积约减六成。
SONG_KEEP = ("name", "singer", "source", "songmid", "hash", "audioId",
             "albumId", "albumName", "interval", "img", "copyrightId")
SOURCES = [("kw", "酷我"), ("kg", "酷狗"), ("tx", "QQ音乐"),
           ("wy", "网易云"), ("mg", "咪咕")]
SOURCE_NAMES = dict(SOURCES)
# 音质档（musicSdk types 实际档位）：高到低
QUALITY_ORDER = ["flac24bit", "flac", "320k", "128k"]
QUALITY_NAMES = {"flac24bit": "Hi-Res", "flac": "无损",
                 "320k": "高品", "128k": "标准"}
# 歌单广场排序 id（各源 sdk 口径，沿用 lxmusic 实证映射）
SORT_IDS = {
    "kw": {"hot": "hot", "new": "new"},
    "kg": {"hot": "6", "new": "7"},
    "tx": {"hot": "5", "new": "2"},
    "wy": {"hot": "hot", "new": "new"},
    "mg": {"hot": "15127315", "new": "15127315"},
}
MAX_EPISODES = 300


def _clean(text):
    return re.sub(r"[$#\r\n]+", " ", str(text or "")).strip()


def _pack(payload):
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _unpack(value):
    try:
        raw = base64.urlsafe_b64decode(
            str(value) + "=" * (-len(str(value)) % 4))
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return {}


def _pic_url(url):
    """封面地址归一：http 升 https（各源图片域实测 https 可达，
    避免宿主 cleartext 拦截），空值返回空串。"""
    url = str(url or "").strip()
    if url.startswith("http://"):
        url = "https://" + url[7:]
    return url if url.startswith("https://") else ""


def _slim(song, keep_types=False, keep_img=True):
    song = song or {}
    out = {k: song[k] for k in SONG_KEEP
           if song.get(k) not in (None, "")}
    if not keep_img:
        out.pop("img", None)
    elif out.get("img"):
        out["img"] = _pic_url(out["img"])
    # 酷狗按音质取 hash 靠 _types，只留 hash 部分
    if song.get("source") == "kg" and isinstance(song.get("_types"), dict):
        hashes = {q: {"hash": v["hash"]}
                  for q, v in song["_types"].items()
                  if isinstance(v, dict) and v.get("hash")}
        if hashes:
            out["_types"] = hashes
    if keep_types and song.get("types"):
        out["types"] = song["types"]
    return out


# 榜单原生封面（学参考 lxmusic 的 NativeBoardLoader 手法）：平台榜单
# 接口本身带封面字段，单请求全榜有图；与服务 boards 列表按 id 合并。
# 服务逐榜拉首曲+getPic 补图冷开 11 秒且真机多为空，故弃用该路径
# （咪咕无原生口，仍走服务 cover=1，仅 10 榜）。
_NATIVE_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
              "AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/120.0.0.0 Safari/537.36")


def _native_get(url, params=None, headers=None, timeout=8):
    hdrs = {"User-Agent": _NATIVE_UA, "Accept": "application/json"}
    hdrs.update(headers or {})
    if requests is not None:
        return requests.get(url, params=params, headers=hdrs,
                            timeout=timeout).json()
    from urllib.parse import urlencode as _ue
    if params:
        url += "?" + _ue(params)
    req = urllib.request.Request(url, headers=hdrs)
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _native_board_pics(source):
    """返回 {board_id: pic}，失败返回 {}。"""
    try:
        if source == "kg":
            data = _native_get(
                "https://mobileservice.kugou.com/api/v5/rank/list",
                {"version": 9108, "plat": 0, "showtype": 2, "parentid": 0,
                 "apiver": 6, "area_code": 1, "withsong": 1},
                {"Referer": "https://www.kugou.com/"})
            lst = ((data or {}).get("data") or {}).get("info") or []
            return {str(t.get("rankid")): _pic_url(
                str(t.get("imgurl") or "").replace("{size}", "400"))
                for t in lst if t.get("rankid") and t.get("imgurl")}
        if source == "kw":
            data = _native_get(
                "https://wapi.kuwo.cn/api/pc/bang/list",
                {"pn": 1, "rn": 100, "httpsStatus": 1},
                {"Referer": "https://www.kuwo.cn/"})
            out = {}

            def walk(node):
                if not isinstance(node, dict):
                    return
                children = node.get("child") or []
                if children:
                    for c in children:
                        walk(c)
                    return
                sid = node.get("sourceid") or node.get("SOURCEID")
                pic = node.get("pic5") or node.get("pic") or node.get("img")
                if sid and pic:
                    out[str(sid)] = _pic_url(pic)
            walk((data or {}).get("data") or data)
            return out
        if source == "tx":
            body = {"comm": {"ct": 24, "cv": 0},
                    "req_0": {"module": "musicToplist.ToplistInfoServer",
                              "method": "GetAll", "param": {}}}
            data = _native_get(
                "https://u.y.qq.com/cgi-bin/musicu.fcg",
                {"data": json.dumps(body, separators=(",", ":")),
                 "format": "json", "platform": "yqq.json",
                 "needNewCode": 0})
            out = {}
            groups = ((data or {}).get("req_0") or {}).get(
                "data", {}).get("group", []) or []
            for g in groups:
                for t in g.get("toplist", []) or []:
                    pic = (t.get("headPicUrl") or t.get("frontPicUrl")
                           or t.get("picUrl") or "")
                    if t.get("topId") is not None and pic:
                        out[str(t.get("topId"))] = _pic_url(
                            str(pic).replace("{size}", "400"))
            return out
        if source == "wy":
            data = _native_get("https://music.163.com/api/toplist",
                               headers={"Referer": "https://music.163.com/"})
            return {str(t.get("id")): _pic_url(t.get("coverImgUrl"))
                    for t in ((data or {}).get("list") or [])
                    if t.get("id") and t.get("coverImgUrl")}
    except Exception:
        return {}
    return {}


class Spider(BaseSpider):
    def __init__(self):
        self.base = DEFAULT_BASE
        self._pic_cache = {}
        self._boards_cache = {}
        self._collection_cache = {}
        self._lyric_cache = {}
        self._hot_cache = {}
        self._stash_cache = {}
        self._cache_lock = threading.Lock()

    def getName(self):
        return "musicSdk"

    def init(self, extend=""):
        ext = extend
        if isinstance(ext, str) and ext.strip().startswith("{"):
            try:
                ext = json.loads(ext)
            except Exception:
                ext = {}
        if isinstance(ext, dict):
            url = ext.get("url") or ext.get("server") or ""
        else:
            url = str(ext or "")
        url = url.strip().rstrip("/")
        if url:
            self.base = url if "://" in url else "http://" + url
        return None

    # ---------- 服务请求 ----------
    def _req(self, path, params=None, body=None, timeout=None):
        """返回 (data, err)。服务未启动/接口报错时 err 为提示文案。"""
        url = self.base + path
        if params:
            url += "?" + urlencode(params)
        headers = {"Accept": "application/json"}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        try:
            if requests is not None:
                r = requests.request(
                    "POST" if data else "GET", url, headers=headers,
                    data=data, timeout=timeout or TIMEOUT)
                status, content = r.status_code, r.content
            else:
                req = urllib.request.Request(url, data=data,
                                             headers=headers)
                ctx = ssl._create_unverified_context()
                try:
                    with urllib.request.urlopen(
                            req, timeout=timeout or TIMEOUT, context=ctx) as resp:
                        status, content = resp.status, resp.read()
                except urllib.error.HTTPError as e:
                    status, content = e.code, e.read()
        except Exception:
            return None, ("musicSdk 服务未启动或地址不对（%s）：先在 "
                          "VodPlus 实验室启动 musicSdk 服务再打开本源"
                          % self.base)
        try:
            payload = json.loads(content.decode("utf-8", "ignore"))
        except Exception:
            return None, "musicSdk 服务返回异常（HTTP %s）" % status
        if payload.get("code") != 0:
            msg = str(payload.get("msg") or "musicSdk 接口报错")
            if status == 501 or "未配置音源" in msg:
                return None, ("musicSdk 未配音源：把洛雪音源改名 "
                              "user-api.js 放到 musicSdk 包根目录后"
                              "重启服务")
            return None, msg
        return payload.get("data"), ""

    def _err_card(self, msg):
        return {"vod_id": _pack({"kind": "err", "msg": msg}),
                "vod_name": "⚠ " + msg[:60], "vod_pic": "",
                "vod_remarks": "[%s]" % VERSION}

    def _page(self, items, pg, total=None, limit=30):
        total = len(items) if total is None else int(total or 0)
        pagecount = max(pg, (total + limit - 1) // limit) if total else pg
        return {"list": items, "page": pg, "pagecount": pagecount,
                "limit": limit, "total": total}

    # ---------- 卡片 ----------
    def _song_card(self, song):
        song = _slim(song, keep_types=True)
        if not song.get("img") and song.get("source") == "tx" \
                and song.get("albumId"):
            # QQ 封面可由 albumId 直接拼，零请求
            song["img"] = ("https://y.gtimg.cn/music/photo_new/"
                           "T002R500x500M000%s.jpg" % song["albumId"])
        name = _clean(song.get("name")) or "未知歌曲"
        singer = _clean(song.get("singer"))
        remarks = " · ".join(x for x in [
            SOURCE_NAMES.get(song.get("source"), song.get("source") or ""),
            _clean(song.get("interval"))] if x)
        return {"vod_id": _pack({"kind": "song", "song": song}),
                "vod_name": name, "vod_pic": song.get("img") or "",
                "vod_remarks": remarks,
                "vod_actor": singer,
                "vod_content": _clean(song.get("albumName"))}

    def _fill_pics(self, songs, max_fill=36, deadline=5.0):
        """给缺封面的歌曲并发补图（/pic，服务侧有缓存）：总时限
        deadline 秒，超时未回的留空不阻塞列表；结果进程内缓存。"""
        todo = []
        for song in songs:
            if song.get("img"):
                song["img"] = _pic_url(song["img"])
                continue
            key = (song.get("source"), str(song.get("songmid")),
                   str(song.get("hash") or ""))
            with self._cache_lock:
                cached = self._pic_cache.get(key)
            if cached:
                song["img"] = cached
            elif len(todo) < max_fill:
                todo.append((key, song))
        if not todo:
            return songs

        def fetch(item):
            key, song = item
            data, err = self._req(
                "/pic", body={"source": song.get("source") or "kw",
                              "songInfo": _slim(song)},
                timeout=deadline)
            pic = _pic_url(data) if not err and isinstance(data, str) else ""
            if pic:
                song["img"] = pic
                with self._cache_lock:
                    self._pic_cache[key] = pic
            return pic

        pool = ThreadPoolExecutor(max_workers=10)
        try:
            list(pool.map(fetch, todo, timeout=deadline + 1))
        except Exception:
            pass
        finally:
            pool.shutdown(wait=False)
        return songs

    def _qualities(self, song):
        types = song.get("types") or []
        have = {}
        for t in types:
            if isinstance(t, dict) and t.get("type"):
                have[t["type"]] = t.get("size") or ""
        ordered = [q for q in QUALITY_ORDER if q in have]
        ordered += [q for q in have if q not in QUALITY_ORDER]
        return ordered or ["128k"], have

    # ---------- 首页/分类 ----------
    def homeContent(self, filter):
        classes = [{"type_id": "board_" + sid,
                    "type_name": name + "榜单"} for sid, name in SOURCES]
        classes.append({"type_id": "playlists", "type_name": "歌单广场"})
        classes.append({"type_id": "hot", "type_name": "热搜"})
        filters = {
            "playlists": [
                {"key": "source", "name": "来源", "value": [
                    {"n": name, "v": sid} for sid, name in SOURCES]},
                {"key": "sort", "name": "排序", "value": [
                    {"n": "最热", "v": "hot"}, {"n": "最新", "v": "new"}]},
            ],
            "hot": [
                {"key": "source", "name": "来源", "value": [
                    {"n": name, "v": sid} for sid, name in SOURCES]},
            ],
        }
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        data, err = self._req("/leaderboard/list",
                              {"source": "kw", "id": "93", "page": 1},
                              timeout=15)
        if err or not isinstance(data, dict):
            return {"list": []}
        songs = (data.get("list") or [])[:12]
        self._fill_pics(songs, max_fill=12, deadline=4)
        return {"list": [self._song_card(s) for s in songs]}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = max(int(pg), 1)
        except Exception:
            pg = 1
        extend = extend if isinstance(extend, dict) else {}
        if tid.startswith("board_"):
            return self._boards(tid[6:], pg)
        if tid == "playlists":
            return self._playlists(pg, extend)
        if tid == "hot":
            return self._hot(pg, extend)
        return self._page([], pg)

    def _boards(self, source, pg):
        # v4：服务 plain 榜单列表（快）与平台原生封面（单请求带图）
        # 并行，按 id 合并；咪咕无原生口走服务 cover=1。空图结果
        # 不进进程缓存，下次打开重试（v3 空图被缓存整进程是回归源）。
        with self._cache_lock:
            items = self._boards_cache.get(source)
        if items is None:
            if source == "mg":
                data, err = self._req(
                    "/leaderboard/boards",
                    {"source": source, "cover": 1}, timeout=20)
                pics = {}
            else:
                pool = ThreadPoolExecutor(max_workers=2)
                try:
                    f_data = pool.submit(
                        self._req, "/leaderboard/boards",
                        {"source": source}, None, 12)
                    f_pics = pool.submit(_native_board_pics, source)
                    data, err = f_data.result(timeout=14)
                    try:
                        pics = f_pics.result(timeout=9)
                    except Exception:
                        pics = {}
                finally:
                    pool.shutdown(wait=False)
            if err:
                return self._page([self._err_card(err)], pg)
            boards = (data or {}).get("list") or []
            items = []
            for b in boards:
                bid = str(b.get("bangid") or b.get("id"))
                img = _pic_url(b.get("img") or b.get("pic")) or pics.get(bid, "")
                items.append({
                    "vod_id": _pack({"kind": "board", "source": source,
                                     "id": bid,
                                     "name": b.get("name") or "",
                                     "img": img}),
                    "vod_name": _clean(b.get("name")) or "榜单",
                    "vod_pic": img,
                    "vod_remarks": SOURCE_NAMES.get(source, source)})
            if source != "mg":
                self._fill_board_pics(source, items)
            have = sum(1 for it in items if it["vod_pic"])
            if items and have >= len(items) * 0.5:
                with self._cache_lock:
                    self._boards_cache[source] = items
        return self._page(items, pg, total=len(items),
                          limit=max(len(items), 1))

    def _fill_board_pics(self, source, items, deadline=3.5):
        """原生图没覆盖到的少数榜（id 集合不一致）并发拉榜内首曲补图，
        总时限 deadline 秒，超时留空不阻塞整页。"""
        missing = [it for it in items if not it["vod_pic"]]
        if not missing:
            return items

        def fetch(item):
            payload = _unpack(item["vod_id"])
            try:
                data, err = self._req(
                    "/leaderboard/list",
                    {"source": source, "id": payload.get("id"), "page": 1},
                    timeout=6)
                songs = ((data or {}).get("list") or []) if not err else []
                first = next((x for x in songs if x.get("img")),
                             songs[0] if songs else None)
                img = _pic_url(first.get("img")) if first else ""
                if first and not img:
                    pic_data, pic_err = self._req(
                        "/pic", body={"source": source,
                                      "songInfo": _slim(first)}, timeout=5)
                    if not pic_err and isinstance(pic_data, str):
                        img = _pic_url(pic_data)
            except Exception:
                img = ""
            if img:
                item["vod_pic"] = img
                payload["img"] = img
                item["vod_id"] = _pack(payload)
            return img

        pool = ThreadPoolExecutor(max_workers=10)
        try:
            futures = [pool.submit(fetch, it) for it in missing]
            end = time.time() + deadline
            for fut in futures:
                try:
                    fut.result(timeout=max(end - time.time(), 0.1))
                except Exception:
                    pass
        finally:
            pool.shutdown(wait=False)
        return items

    def _playlists(self, pg, extend):
        source = extend.get("source") or "kw"
        sort = SORT_IDS.get(source, {}).get(extend.get("sort") or "hot",
                                            "hot")
        data, err = self._req("/songlist/list",
                              {"source": source, "sort": sort, "page": pg})
        if err:
            return self._page([self._err_card(err)], pg)
        data = data or {}
        items = []
        for p in data.get("list") or []:
            remarks = " · ".join(x for x in [
                _clean(p.get("author")),
                (str(p.get("total")) + "首") if p.get("total") else "",
                _clean(p.get("play_count"))] if x)
            items.append({
                "vod_id": _pack({"kind": "playlist", "source": source,
                                 "id": str(p.get("id")),
                                 "name": p.get("name") or "",
                                 "img": _pic_url(p.get("img"))}),
                "vod_name": _clean(p.get("name")) or "歌单",
                "vod_pic": _pic_url(p.get("img")),
                "vod_remarks": remarks})
        return self._page(items, pg, total=data.get("total"),
                          limit=int(data.get("limit") or 30))

    def _hot(self, pg, extend):
        # v4：学参考 py——词条逐个搜首曲取封面，但并发执行（参考是
        # 串行靠 lxserver 本地快）；首曲无 img 再 /pic 补。空图不缓存
        # 整页（v3 服务预热期补图失败被缓存 30 分钟+py 整进程）。
        source = extend.get("source") or "kw"
        with self._cache_lock:
            items = self._hot_cache.get(source)
        if items is None:
            data, err = self._req("/hot", {"source": source}, timeout=12)
            if err:
                return self._page([self._err_card(err)], pg)
            words = []
            for w in (data or {}).get("list") or []:
                word = str(w.get("word") or "") if isinstance(w, dict) else str(w)
                if word:
                    words.append(word)
            words = words[:30]

            def cover(word):
                with self._cache_lock:
                    hit = self._pic_cache.get(("hot", source, word))
                if hit:
                    return hit
                img = ""
                try:
                    found, ferr = self._req(
                        "/search", {"source": source, "kw": word,
                                    "page": 1, "limit": 5}, timeout=7)
                    songs = ((found or {}).get("list") or []) if not ferr else []
                    first = next((x for x in songs if x.get("img")),
                                 songs[0] if songs else None)
                    if first:
                        img = _pic_url(first.get("img"))
                        if not img:
                            pic_data, pic_err = self._req(
                                "/pic", body={"source": source,
                                              "songInfo": _slim(first)},
                                timeout=6)
                            if not pic_err and isinstance(pic_data, str):
                                img = _pic_url(pic_data)
                except Exception:
                    img = ""
                if img:
                    with self._cache_lock:
                        self._pic_cache[("hot", source, word)] = img
                return img

            imgs = [""] * len(words)
            pool = ThreadPoolExecutor(max_workers=10)
            try:
                futures = [pool.submit(cover, w) for w in words]
                deadline = time.time() + 8
                for i, fut in enumerate(futures):
                    try:
                        imgs[i] = fut.result(
                            timeout=max(deadline - time.time(), 0.1))
                    except Exception:
                        pass
            finally:
                pool.shutdown(wait=False)
            items = [{
                "vod_id": _pack({"kind": "hotword", "source": source,
                                 "word": word, "img": img}),
                "vod_name": _clean(word), "vod_pic": img,
                "vod_remarks": SOURCE_NAMES.get(source, source) + "热搜"}
                for word, img in zip(words, imgs)]
            have = sum(1 for it in items if it["vod_pic"])
            if items and have >= len(items) * 0.5:
                with self._cache_lock:
                    self._hot_cache[source] = items
        return self._page(items, pg, total=len(items),
                          limit=max(len(items), 1))

    # ---------- 搜索 ----------
    def _search_parallel(self, key, pg):
        """五源并行搜索，总时限 8 秒：慢源/挂源不拖整页，
        先回的结果先用（旧版 source=all 等最慢源，实测 12.8s）。"""
        def fetch(sid):
            data, err = self._req(
                "/search", {"source": sid, "kw": key, "page": pg,
                            "limit": 30}, timeout=9)
            if err:
                return sid, None, err
            return sid, ((data or {}).get("list") or []), ""

        groups, errs = {}, []
        pool = ThreadPoolExecutor(max_workers=len(SOURCES))
        try:
            futures = {pool.submit(fetch, sid): sid
                       for sid, _name in SOURCES}
            deadline = time.time() + 6
            for fut, sid in futures.items():
                try:
                    _sid, lst, err = fut.result(
                        timeout=max(deadline - time.time(), 0.1))
                except Exception:
                    continue
                if err:
                    errs.append(err)
                elif lst is not None:
                    groups[sid] = lst
        finally:
            pool.shutdown(wait=False)
        return groups, errs

    def searchContent(self, key, quick, pg="1"):
        try:
            pg = max(int(pg), 1)
        except Exception:
            pg = 1
        groups, errs = self._search_parallel(key, pg)
        if not groups:
            # 全源无结果：服务未启动等错误如实提示，否则空列表
            if errs and "未启动" in errs[0]:
                return self._page([self._err_card(errs[0])], pg)
            return self._page([], pg)
        # 跨源结果按源轮询混排，避免前排全是同一源
        ordered = [groups.get(sid) or [] for sid, _name in SOURCES]
        songs, seen = [], set()
        for i in range(max((len(g) for g in ordered), default=0)):
            for group in ordered:
                if i < len(group):
                    s = group[i]
                    mark = (s.get("source"), str(s.get("songmid")))
                    if mark not in seen:
                        seen.add(mark)
                        songs.append(s)
        songs = songs[:60]
        self._fill_pics(songs, max_fill=24, deadline=3)
        return self._page([self._song_card(s) for s in songs],
                          pg, total=len(songs) + (60 if pg == 1 else 0),
                          limit=60)

    # ---------- 详情 ----------
    def detailContent(self, ids):
        payload = _unpack(ids[0]) if ids else {}
        kind = payload.get("kind")
        if kind == "err":
            msg = payload.get("msg") or ""
            return {"list": [{"vod_id": ids[0], "vod_name": "提示",
                              "vod_pic": "", "vod_remarks": "[%s]" % VERSION,
                              "vod_content": msg,
                              "vod_play_from": "提示",
                              "vod_play_url": "提示$" + _pack(
                                  {"kind": "err", "msg": msg})}]}
        if kind == "song":
            return {"list": [self._song_detail(payload.get("song") or {})]}
        if kind in ("board", "playlist", "hotword"):
            return {"list": [self._collection_detail(payload)]}
        return {"list": []}

    def _song_detail(self, song):
        song = _slim(song, keep_types=True)
        source = song.get("source") or "kw"
        pic = _pic_url(song.get("img"))
        if not pic and source == "tx" and song.get("albumId"):
            pic = ("https://y.gtimg.cn/music/photo_new/"
                   "T002R500x500M000%s.jpg" % song["albumId"])
        lyric_key = (source, str(song.get("songmid")),
                     str(song.get("hash") or ""))
        with self._cache_lock:
            content = self._lyric_cache.get(lyric_key, "")
            pic = pic or self._pic_cache.get(lyric_key, "")

        # 封面与歌词并行取（旧版串行，歌词一等 4 秒多），各 8 秒上限，
        # 失败不阻塞详情；结果缓存，重开秒回。
        def fetch_pic():
            data, err = self._req("/pic", body={"source": source,
                                                "songInfo": song},
                                  timeout=8)
            return _pic_url(data) if not err and isinstance(data, str) else ""

        def fetch_lyric():
            data, err = self._req("/lyric", body={"source": source,
                                                  "songInfo": song},
                                  timeout=8)
            if err or not isinstance(data, dict) or not data.get("lyric"):
                return ""
            lines = []
            for line in str(data["lyric"]).splitlines():
                text = re.sub(r"^\[[^\]]*\]", "", line).strip()
                if text and not text.startswith(
                        ("[ti", "[ar", "[al", "[kuwo", "[ver", "[offset")):
                    lines.append(text)
            return "\n".join(lines[:60])

        jobs = {}
        pool = ThreadPoolExecutor(max_workers=2)
        try:
            if not pic:
                jobs["pic"] = pool.submit(fetch_pic)
            if not content:
                jobs["lyric"] = pool.submit(fetch_lyric)
            for name, fut in jobs.items():
                try:
                    value = fut.result(timeout=9)
                except Exception:
                    value = ""
                if name == "pic" and value:
                    pic = value
                elif name == "lyric" and value:
                    content = value
        finally:
            pool.shutdown(wait=False)
        with self._cache_lock:
            if pic:
                self._pic_cache[lyric_key] = pic
            if content:
                self._lyric_cache[lyric_key] = content
        if pic:
            song["img"] = pic
        qualities, sizes = self._qualities(song)
        lines_from, lines_url = [], []
        for q in qualities:
            lines_from.append(QUALITY_NAMES.get(q, q))
            ep_name = QUALITY_NAMES.get(q, q)
            if sizes.get(q):
                ep_name += " " + str(sizes[q])
            lines_url.append("%s$%s" % (_clean(ep_name), _pack(
                {"kind": "play", "song": _slim(song, keep_img=False),
                 "quality": q})))
        return {
            "vod_id": _pack({"kind": "song", "song": song}),
            "vod_name": _clean(song.get("name")) or "未知歌曲",
            "vod_pic": pic,
            "vod_remarks": "[%s] %s" % (
                VERSION, SOURCE_NAMES.get(source, source)),
            "vod_actor": _clean(song.get("singer")),
            "vod_director": _clean(song.get("albumName")),
            "vod_content": content or _clean(song.get("albumName")),
            "vod_play_from": "$$$".join(lines_from),
            "vod_play_url": "$$$".join(lines_url)}

    def _collection_songs(self, payload):
        kind, source = payload.get("kind"), payload.get("source") or "kw"
        cache_key = (kind, source, str(payload.get("id")
                                       or payload.get("word") or ""))
        with self._cache_lock:
            hit = self._collection_cache.get(cache_key)
        if hit:
            return list(hit[0]), hit[1], ""
        if kind == "hotword":
            data, err = self._req(
                "/search", {"source": source, "kw": payload.get("word"),
                            "page": 1, "limit": 30}, timeout=10)
            if err:
                return [], 0, err
            songs = (data or {}).get("list") or []
            self._fill_pics(songs, max_fill=12, deadline=3)
            return songs, len(songs), ""
        # v3 服务聚合接口：并行分页一次返回（榜单详情启动已预热）；
        # 旧服务无此接口时降级为下面的分页拉取。
        agg = ("/leaderboard/detail" if kind == "board"
               else "/songlist/detailall")
        data, err = self._req(agg, {"source": source,
                                    "id": payload.get("id")}, timeout=25)
        if not err and isinstance(data, dict) and data.get("list"):
            songs = (data.get("list") or [])[:MAX_EPISODES]
            total = int(data.get("total") or len(songs))
            with self._cache_lock:
                self._collection_cache[cache_key] = (list(songs), total)
            return songs, total, ""
        path = ("/leaderboard/list" if kind == "board"
                else "/songlist/detail")

        def fetch_page(page):
            return self._req(path, {"source": source,
                                    "id": payload.get("id"),
                                    "page": page}, timeout=15)

        # 先取第 1 页定总页数，其余页并行（旧版逐页串行等满 300 首）
        data, err = fetch_page(1)
        if err:
            return [], 0, err
        data = data or {}
        songs = list(data.get("list") or [])
        total = int(data.get("total") or len(songs))
        limit = int(data.get("limit") or len(songs) or 100)
        pages = min(5, (min(total, MAX_EPISODES) + limit - 1) // limit)
        if pages > 1 and len(songs) < min(total, MAX_EPISODES):
            pool = ThreadPoolExecutor(max_workers=pages - 1)
            try:
                results = list(pool.map(fetch_page,
                                        range(2, pages + 1), timeout=20))
            except Exception:
                results = []
            finally:
                pool.shutdown(wait=False)
            for page_data, page_err in results:
                if not page_err and isinstance(page_data, dict):
                    songs.extend(page_data.get("list") or [])
        songs = songs[:MAX_EPISODES]
        if songs:
            with self._cache_lock:
                self._collection_cache[cache_key] = (list(songs), total)
        return songs, total, ""

    def _collection_detail(self, payload):
        songs, total, err = self._collection_songs(payload)
        name = _clean(payload.get("name") or payload.get("word")) or "歌单"
        if err and not songs:
            return {"vod_id": _pack(payload), "vod_name": name,
                    "vod_pic": _pic_url(payload.get("img")),
                    "vod_remarks": "[%s]" % VERSION, "vod_content": err,
                    "vod_play_from": "提示",
                    "vod_play_url": "提示$" + _pack(
                        {"kind": "err", "msg": err})}
        # 每首歌音质只算一次；选集载荷瘦身（去封面/大字段）
        prepared = []
        union = []
        for s in songs:
            have, _sizes = self._qualities(s)
            prepared.append((s, have, _slim(s, keep_img=False)))
            for tier in have:
                if tier not in union:
                    union.append(tier)
        union.sort(key=lambda q: QUALITY_ORDER.index(q)
                   if q in QUALITY_ORDER else 99)
        # 选集 id 短 token：歌曲暂存服务 /stash（进程内也留一份），
        # play_url 从 268KB（100 首×4 线打包）降到约 15KB，宿主
        # 渲染不再卡数秒。旧服务无 /stash 时降级打包选集。
        tokens = []
        items = {}
        for _s, _have, slim_song in prepared:
            token = hashlib.md5(json.dumps(
                slim_song, ensure_ascii=False, sort_keys=True
            ).encode("utf-8")).hexdigest()[:16]
            tokens.append(token)
            items[token] = slim_song
            with self._cache_lock:
                self._stash_cache[token] = slim_song
        # stash 只是服务重启后的备份，进程缓存是主路径：异步发，
        # 不让详情等它（v3 同步等，服务忙时拖数秒）。旧服务无
        # /stash 时 token 仍靠进程缓存可用。
        def _stash_async(payload_items):
            try:
                self._req("/stash", body={"items": payload_items},
                          timeout=10)
            except Exception:
                pass
        threading.Thread(target=_stash_async, args=(items,),
                         daemon=True).start()
        use_token = True
        lines_from, lines_url = [], []
        for tier in union:
            eps = []
            for (s, have, slim_song), token in zip(prepared, tokens):
                quality = tier if tier in have else have[0]
                ep = "%s - %s" % (_clean(s.get("name")),
                                  _clean(s.get("singer")))
                ep_id = ("s:%s:%s" % (token, quality)) if use_token \
                    else _pack({"kind": "play", "song": slim_song,
                                "quality": quality})
                eps.append("%s$%s" % (_clean(ep), ep_id))
            lines_from.append(QUALITY_NAMES.get(tier, tier))
            lines_url.append("#".join(eps))
        remarks = "[%s] 共%d首" % (VERSION, total or len(songs))
        if total > len(songs):
            remarks += "（已列前%d首）" % len(songs)
        pic = _pic_url(payload.get("img"))
        if not pic and songs:
            pic = _pic_url(songs[0].get("img"))
        # v4：详情封面只用现成图（榜单原生图/首曲 img），不再等
        # 补图请求（v3 这里最长等 5 秒，是详情慢的一段）。
        return {"vod_id": _pack(payload), "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks,
                "vod_content": name,
                "vod_play_from": "$$$".join(lines_from),
                "vod_play_url": "$$$".join(lines_url)}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        # 短 token 选集：进程缓存或服务 /stash 取回歌曲
        if isinstance(id, str) and id.startswith("s:"):
            parts = id.split(":")
            token = parts[1] if len(parts) > 1 else ""
            quality = parts[2] if len(parts) > 2 else "128k"
            with self._cache_lock:
                song = self._stash_cache.get(token)
            if not song:
                data, err = self._req("/stash", {"id": token}, timeout=6)
                if err or not isinstance(data, dict):
                    return {"parse": 0, "url": "",
                            "msg": err or "选集已过期，重新打开详情即可"}
                song = data
            return self._play(song, quality)
        payload = _unpack(id)
        if payload.get("kind") == "err":
            return {"parse": 0, "url": "",
                    "msg": payload.get("msg") or ""}
        song = payload.get("song") or {}
        quality = payload.get("quality") or "128k"
        return self._play(song, quality)

    def _play(self, song, quality):
        data, err = self._req("/musicUrl", body={
            "source": song.get("source") or "kw",
            "quality": quality, "songInfo": song}, timeout=30)
        if err:
            return {"parse": 0, "url": "", "msg": err}
        url = data if isinstance(data, str) else (
            (data or {}).get("url") or "")
        if not url:
            return {"parse": 0, "url": "",
                    "msg": "musicSdk 音源未返回播放地址"}
        return {"parse": 0, "url": url,
                "header": {"User-Agent": "Mozilla/5.0"}}

    def localProxy(self, param):
        return [404, "text/plain", ""]

    def destroy(self):
        return None
