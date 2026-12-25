# -*- coding: utf-8 -*-
# 懂片帝 (dongpian.ai) 影视源 —— TVBox / CatVod 通用 Python Spider
# 接口：/v1/feed/home、/v1/browse/catalog、/v1/catalog/{id}、/v1/playback/resolve/{token}
# 支持：首页推荐、分类筛选+翻页、详情+选集、搜索、多线路播放
import gzip
import hashlib
import hmac
import json
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API_HOST = "https://www.dongpian.ai"
SIGN_KEY = "8b9a908a05eac640e1ee06f52acaa741bfe4ba9e004eeffdbeb635e532e06666"

CLIENT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "accept": "application/json",
    "x-ai-movie-client-name": "movie-search-frontend",
    "x-ai-movie-client-version": "1.0.0",
    "x-ai-movie-build-version": "dongpiandi-v2026.12.14.3-episode-fullscreen-fb7a7813c5dd-web",
    "x-ai-movie-protocol-version": "2026-07-05.library-v2.playback-v1",
    "X-AI-Movie-Site-Host": "www.dongpian.ai",
}

TIMEOUT = 12
MAX_LINES = 4          # 详情页导出几条线路
PAGE_SIZE = 20

CATEGORIES = [
    ("电影", "movie"),
    ("电视剧", "series"),
    ("动漫", "anime"),
    ("综艺", "variety"),
    ("短剧", "short_drama"),
]
KIND_NAMES = dict((tid, name) for name, tid in CATEGORIES)

GENRES = {
    "movie": [
        "喜剧", "爱情", "动作", "犯罪", "科幻", "奇幻", "冒险", "灾难", "恐怖", "惊悚", "剧情", "战争", "歌舞", "经典",
        "悬疑", "动画", "同性", "网络电影",
    ],
    "series": [
        "偶像", "爱情", "言情", "古装", "历史", "玄幻", "谍战", "历险", "都市", "科幻", "军旅", "喜剧", "武侠", "江湖",
        "罪案", "青春", "家庭", "战争", "悬疑", "穿越", "宫廷", "神话", "商战", "警匪", "动作", "惊悚", "剧情", "同性", "奇幻",
    ],
    "anime": [
        "热血", "格斗", "机战", "少女", "竞技", "科幻", "魔幻", "爆笑", "推理", "冒险", "恋爱", "校园", "治愈", "泡面",
        "穿越", "灵异", "耽美", "剧场版",
    ],
    "variety": [
        "真人秀", "选秀", "网综", "脱口秀", "搞笑", "竞技", "情感", "访谈", "演唱会", "晚会",
    ],
    "short_drama": [
        "真人剧", "AI漫剧", "偶像", "爱情", "言情", "古装", "历史", "玄幻", "谍战", "都市", "历险", "科幻", "军旅", "喜剧",
        "武侠", "江湖", "罪案", "青春", "家庭", "战争", "悬疑", "穿越", "宫廷", "神话", "商战", "警匪", "动作", "惊悚",
        "剧情", "同性", "奇幻", "女性", "系统", "逆袭", "无敌", "乡村", "古风", "赘婿", "萌宝", "种田", "犯罪", "年代",
        "志怪", "战神", "婚姻", "现言", "宫斗", "友情", "职场", "民国", "法律", "抗战", "时空", "反转", "仙侠", "末世",
        "体育", "刑侦", "成长", "游戏", "脑洞", "冒险", "恐怖", "古代", "医疗", "推理", "灾难", "搞笑", "玄学", "轻喜剧",
        "家族", "超凡", "日常", "伦理", "重生", "经营", "温情",
    ],
}

AREAS = [
    ("全部", ""),
    ("大陆", "中国大陆"),
    ("香港", "中国香港"),
    ("台湾", "中国台湾"),
    ("日本", "日本"),
    ("韩国", "韩国"),
    ("欧美", "欧美"),
    ("英国", "英国"),
    ("泰国", "泰国"),
]

LANGUAGES = [
    ("全部", ""),
    ("国语", "国语"),
    ("粤语", "粤语"),
    ("英语", "英语"),
    ("韩语", "韩语"),
    ("日语", "日语"),
    ("西班牙语", "西班牙语"),
    ("法语", "法语"),
    ("德语", "德语"),
    ("意大利语", "意大利语"),
    ("泰国语", "泰国语"),
]

YEARS = [
    ("全部", ""),
    ("今年", "year=2026"),
    ("去年", "year=2025"),
    ("更早", "year_lte=2024"),
    ("90年代", "year_gte=1990&year_lte=1999"),
    ("80年代", "year_gte=1980&year_lte=1989"),
    ("1980年以前", "year_lte=1979"),
]

SORTS = [
    ("最热", "heat_desc"),
    ("最新", "updated_desc"),
]


def _build_filters():
    out = {}
    for name, tid in CATEGORIES:
        genres = [{"n": "全部", "v": ""}] + [{"n": g, "v": g} for g in GENRES.get(tid, [])]
        out[tid] = [
            {"key": "genre", "name": "分类", "value": genres},
            {"key": "area", "name": "地区", "value": [{"n": n, "v": v} for n, v in AREAS]},
            {"key": "language", "name": "语言", "value": [{"n": n, "v": v} for n, v in LANGUAGES]},
            {"key": "year", "name": "年份", "value": [{"n": n, "v": v} for n, v in YEARS]},
            {"key": "sort", "name": "排序", "value": [{"n": n, "v": v} for n, v in SORTS]},
        ]
    return out


FILTERS = _build_filters()


def _clean(text):
    if text is None:
        return ""
    text = str(text)
    text = re.sub(r"<[^>]+>", "", text)
    return text.replace("\r", "").strip()


def _sign(method, path, ts, nonce):
    msg = "%s\n%s\n%s\n%s" % (method, path, ts, nonce)
    return hmac.new(
        SIGN_KEY.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def _q(value):
    return urllib.parse.quote(str(value), safe="")


class Spider(object):
    def __init__(self):
        self.host = API_HOST
        self._cache = {}

    # ---------- 基础 ----------
    def init(self, extend=""):
        ext = (extend or "").strip()
        if ext.startswith("http"):
            self.host = ext.rstrip("/")
        return None

    def _http(self, path, method="GET", payload=None, retry=1):
        url = self.host + path
        ts = str(int(time.time() * 1000))
        nonce = "".join(random.choice("0123456789abcdef") for _ in range(32))
        headers = dict(CLIENT_HEADERS)
        headers["x-ai-movie-timestamp"] = ts
        headers["x-ai-movie-nonce"] = nonce
        headers["x-ai-movie-signature"] = _sign(method, path, ts, nonce)
        data = None
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["content-type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            resp = urllib.request.urlopen(req, timeout=TIMEOUT)
            raw = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                raw = gzip.decompress(raw)
            return json.loads(raw.decode("utf-8", "ignore"))
        except Exception:
            if retry > 0:
                time.sleep(0.4)
                return self._http(path, method, payload, retry - 1)
            return {}

    def _card_to_vod(self, card):
        if not isinstance(card, dict):
            return {}
        pic = card.get("poster_url") or card.get("carousel_url") or card.get("backdrop_url") or ""
        return {
            "vod_id": card.get("id") or "",
            "vod_name": _clean(card.get("title")),
            "vod_pic": pic,
            "vod_remarks": _clean(card.get("remarks")),
            "vod_year": str(card.get("year") or ""),
            "vod_area": _clean(card.get("area")),
            "vod_actor": "、".join([_clean(a) for a in (card.get("actors") or [])][:6]),
            "vod_director": "、".join([_clean(d) for d in (card.get("directors") or [])][:3]),
            "type_name": KIND_NAMES.get(card.get("content_kind"), ""),
            "vod_tag": "",
            "vod_content": "",
        }

    # ---------- 首页 ----------
    def homeVideoContent(self):
        videos = []
        try:
            data = self._http("/v1/feed/home")
            for section in (data.get("sections") or []):
                seen = set(v.get("vod_id") for v in videos)
                for card in (section.get("cards") or []):
                    vod = self._card_to_vod(card)
                    if vod.get("vod_id") and vod["vod_id"] not in seen:
                        vod["vod_tag"] = _clean(section.get("title"))[:10]
                        videos.append(vod)
                        seen.add(vod["vod_id"])
                    if len(videos) >= 120:
                        break
                if len(videos) >= 120:
                    break
        except Exception:
            pass
        return {"list": videos}

    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name} for name, tid in CATEGORIES]
        result = {"class": classes, "list": []}
        if filter:
            result["filters"] = FILTERS
        try:
            result["list"] = self.homeVideoContent().get("list", [])
        except Exception:
            result["list"] = []
        return result

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if pg < 1:
            pg = 1
        params = [("kind", tid), ("page", str(pg)), ("limit", str(PAGE_SIZE))]
        ext = extend or {}
        if ext.get("genre"):
            params.append(("genre", ext["genre"]))
        if ext.get("area"):
            params.append(("area", ext["area"]))
        if ext.get("language"):
            params.append(("language", ext["language"]))
        if ext.get("sort"):
            params.append(("sort", ext["sort"]))
        year = ext.get("year") or ""
        if year:
            for piece in year.split("&"):
                if "=" in piece:
                    k, v = piece.split("=", 1)
                    params.append((k, v))
        path = "/v1/browse/catalog?" + urllib.parse.urlencode(params)
        data = self._http(path)
        videos = [self._card_to_vod(c) for c in (data.get("cards") or [])]
        videos = [v for v in videos if v.get("vod_id")]
        pagecount = pg + 1 if len(videos) >= PAGE_SIZE else pg
        return {
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": 999999,
            "list": videos,
        }

    # ---------- 详情 ----------
    def _collect_episodes(self, cid, first_page):
        episodes = list(first_page.get("episodes") or [])
        pagination = first_page.get("episode_pagination") or {}
        guard = 0
        while pagination.get("has_more") and guard < 8:
            guard += 1
            offset = pagination.get("offset", 0) + pagination.get("limit", len(episodes))
            more = self._http(
                "/v1/catalog/%s?episodes=window&episode_limit=%d&episode_offset=%d"
                % (_q(cid), int(pagination.get("limit") or 500), int(offset))
            )
            chunk = more.get("episodes") or []
            if not chunk:
                break
            known = set(e.get("token") for e in episodes)
            for ep in chunk:
                if ep.get("token") and ep["token"] not in known:
                    episodes.append(ep)
            pagination = more.get("episode_pagination") or {}
        return episodes

    def _resolve(self, token, kind, index, count):
        path = "/v1/playback/resolve/%s?%s" % (
            _q(token),
            urllib.parse.urlencode(
                {
                    "content_kind": kind or "movie",
                    "episode_index": str(index),
                    "episode_count": str(count),
                }
            ),
        )
        return self._http(path)

    def _line_rank(self, line):
        # 直链 m3u8 最稳，其次 http 直链，官方票据线路（常只给预告片）排最后
        url = line.get("url") or ""
        weight = int(line.get("preference_weight") or 0)
        if url.startswith("http") and (line.get("url_kind") == "m3u8" or ".m3u8" in url.lower()):
            return (0, -weight)
        if url.startswith("http"):
            return (1, -weight)
        return (2, -weight)

    def _pick_lines(self, line_options):
        usable = [l for l in (line_options or []) if l.get("url")]
        usable.sort(key=self._line_rank)
        lines, seen = [], set()
        for line in usable:
            key = line.get("playback_source_id") or line.get("provider_id") or line.get("url")
            if key in seen:
                continue
            seen.add(key)
            lines.append(line)
            if len(lines) >= MAX_LINES:
                break
        return lines

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        cid = ids[0]
        if isinstance(ids, str):
            cid = ids
        data = self._http("/v1/catalog/%s?episodes=window&episode_limit=500" % _q(cid))
        if not data or not data.get("id"):
            return {"list": []}

        kind = data.get("content_kind") or "movie"
        episodes = self._collect_episodes(cid, data)
        episodes = [e for e in episodes if e.get("token")]

        vod = {
            "vod_id": data.get("id") or cid,
            "vod_name": _clean(data.get("title")),
            "vod_pic": data.get("poster_url") or data.get("backdrop_url") or "",
            "vod_remarks": _clean(data.get("remarks") or data.get("episode_progress_text")),
            "vod_year": str(data.get("year") or ""),
            "vod_area": _clean(data.get("area")),
            "vod_lang": _clean(data.get("language")),
            "vod_actor": "、".join([_clean(a) for a in (data.get("actors") or [])][:8]),
            "vod_director": "、".join([_clean(d) for d in (data.get("directors") or [])][:4]),
            "type_name": KIND_NAMES.get(kind, ""),
            "vod_total": data.get("episode_count") or len(episodes),
            "vod_serial": str(data.get("current_episode_count") or len(episodes)),
            "vod_content": _clean(data.get("description")),
            "vod_play_from": "",
            "vod_play_url": "",
        }

        if not episodes:
            return {"list": [vod]}

        count = len(episodes)
        direct, ticket = [], []
        try:
            options = self._resolve(episodes[0]["token"], kind, 0, count).get("line_options") or []
        except Exception:
            options = []
        for line in options:
            url = line.get("url") or ""
            if not url:
                continue
            if url.startswith("http"):
                direct.append(line)
            else:
                ticket.append(line)

        lines = self._pick_lines(direct)
        if not lines and ticket:
            # 只有官方票据线路时试一次二次解析（部分片需 App 登录，能出就出）
            line = ticket[0]
            url = line.get("url") or ""
            real = self._resolve_line(url[10:]) if url.startswith("resolve://") else ""
            if real:
                line = dict(line)
                line["url"] = real
                line["provider_name"] = (_clean(line.get("provider_name")) or "官方") + "(官方)"
                lines = [line]

        if not lines:
            vod["vod_play_from"] = "暂无可用源"
            vod["vod_play_url"] = "暂无可用源$%s|%s|0|%d|" % (episodes[0]["token"], kind, count)
            return {"list": [vod]}

        froms, urls = [], []
        for line in lines:
            source_id = line.get("playback_source_id") or ""
            play_entries = []
            for index, ep in enumerate(episodes):
                name = _clean(ep.get("display_name") or ep.get("title") or ("第%d集" % (index + 1)))
                play_entries.append(
                    "%s$%s|%s|%d|%d|%s" % (name, ep["token"], kind, index, count, source_id)
                )
            froms.append(_clean(line.get("provider_name")) or "线路")
            urls.append("#".join(play_entries))

        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod]}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        path = "/v1/browse/catalog?%s" % urllib.parse.urlencode(
            [("q", key), ("page", str(pg)), ("limit", str(PAGE_SIZE))]
        )
        data = self._http(path)
        videos = [self._card_to_vod(c) for c in (data.get("cards") or [])]
        videos = [v for v in videos if v.get("vod_id")]
        return {"list": videos, "page": pg}

    # ---------- 播放 ----------
    def _resolve_line(self, ticket):
        data = self._http(
            "/v1/playback/resolve-line?view=compact", method="POST", payload={"ticket": ticket}
        )
        line = data.get("line") or {}
        return line.get("url") or ""

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "")
        parts = raw.split("|")
        token = parts[0] if parts else ""
        kind = parts[1] if len(parts) > 1 and parts[1] else "movie"
        index = parts[2] if len(parts) > 2 and parts[2] else "0"
        count = parts[3] if len(parts) > 3 and parts[3] else "1"
        want = parts[4] if len(parts) > 4 else ""

        data = self._resolve(token, kind, index, count)
        lines = [l for l in (data.get("line_options") or []) if l.get("url")]

        chosen = None
        if want:
            for line in lines:
                if line.get("playback_source_id") == want or line.get("provider_id") == want:
                    chosen = line
                    break
        if chosen is None:
            picked = self._pick_lines(lines)
            chosen = picked[0] if picked else (lines[0] if lines else None)

        url = ""
        if chosen:
            url = chosen.get("url") or ""
            if url.startswith("resolve://"):
                url = self._resolve_line(url[10:])
            elif chosen.get("resolve_ticket") and not url.startswith("http"):
                url = self._resolve_line(chosen["resolve_ticket"])
            elif chosen.get("resolve_mode") == "parse" and not url.startswith("http"):
                url = self._resolve_line(chosen.get("resolve_ticket") or "")

        if not url:
            return {"parse": 0, "playUrl": "", "url": "", "header": ""}

        return {
            "parse": 0,
            "playUrl": "",
            "url": url,
            "header": {
                "User-Agent": CLIENT_HEADERS["User-Agent"],
                "Referer": self.host + "/",
            },
        }

    def localProxy(self, param):
        return []


# ---------------- 本地自测 ----------------
if __name__ == "__main__":
    s = Spider()
    s.init("")
    print("== home ==")
    home = s.homeContent(True)
    print("分类:", [c["type_name"] for c in home["class"]], "首页数量:", len(home["list"]))
    if home["list"]:
        print("样例:", home["list"][0]["vod_name"], home["list"][0]["vod_remarks"])

    print("\n== 分类 ==")
    cat = s.categoryContent("series", 1, True, {"sort": "updated_desc"})
    print("剧集第1页:", len(cat["list"]), "|", cat["list"][0]["vod_name"] if cat["list"] else "-")

    print("\n== 搜索 ==")
    res = s.searchContent("庆余年", False, "1")
    print("结果:", len(res["list"]), "|", [v["vod_name"] for v in res["list"][:5]])

    if res["list"]:
        vid = res["list"][0]["vod_id"]
        print("\n== 详情 ==")
        det = s.detailContent([vid])["list"][0]
        print(det["vod_name"], "线路:", det["vod_play_from"])
        first = det["vod_play_url"].split("$$$")[0].split("#")[0]
        print("首集:", first[:60])
        play_id = first.split("$", 1)[1]
        print("\n== 播放 ==")
        play = s.playerContent("", play_id, [])
        print("解析地址:", play["url"])
