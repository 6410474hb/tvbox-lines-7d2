#!/usr/bin/python
#__STAMP__v1
# ============================================================
# 声明：本代码脚本为公开网站收集制作，未收取任何费用，仅供编程测试使用，
# 严禁转载传播，如果你在使用请务必24小时内删除，造成任何损失，概不负责。
# （作者：无眠）
# ============================================================
_ZD = ("声明：本代码脚本为公开网站收集制作，未收取任何费用，"
       "仅供编程" "测试使用，" "严禁" "转载传播，"
       "如果你在使用请务必24小时" "内删除，" "造成任何损失，" "概" "不负责。")
_ZD_K = ("#" + "__STAMP__v1", "仅供" "编程测试使用", "严禁" "转载传播",
         "24小时" "内删除", "概" "不负责")


def _zd_guard(_c=[]):
    if _c:
        return
    try:
        _p = globals().get("__file__") or ""
        if not _p:
            return
        with open(_p, "r", encoding="utf-8", errors="ignore") as _f:
            _h = _f.read(4096)
        for _k in _ZD_K:
            if _k not in _h:
                raise RuntimeError(_ZD)
        _c.append(1)
    except RuntimeError:
        raise
    except Exception:
        return


class _ZDBase(object):
    def __init__(self, *a, **k):
        _zd_guard()
        try:
            super().__init__(*a, **k)
        except Exception:
            pass


_zd_guard()

# 四站聚合源 v01：饭搭子影视(fdzys.net) + 懂片帝(dongpian17.com) + 森森影视(sensenmovie.xyz)
# vod_id 前缀路由：fs_ / dp_ / ss_ ；分类与搜索聚合三站，播放按前缀分流
import json
import re
import time
import hmac
import hashlib
import secrets
from urllib.parse import urljoin, quote, urlencode
import requests
try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

FD_HOSTS = ["https://fdzys.net", "https://fdzys.com"]
FD_CATS = [("fs_movie", "电影"), ("fs_tv", "电视剧"), ("fs_dongman", "动漫"),
           ("fs_zongyi", "综艺"), ("fs_tiyu", "体育"), ("fs_duanju", "短剧")]
FD_FILTERS = {
    "fs_movie": [("全部", "all"), ("连续剧", "lianxuju"), ("纪录片", "jilupian")],
}
for _k in ("fs_tv", "fs_dongman", "fs_zongyi", "fs_tiyu", "fs_duanju"):
    FD_FILTERS[_k] = FD_FILTERS["fs_movie"]

DP_HOST = "https://dongpian17.com"
DP_SECRET = ("8b9a908a05eac640e1ee06f52ac" "aa741bfe4ba9e004eeffdbeb" "635e532e06666")
DP_CATS = [("dp_movie", "电影"), ("dp_tv", "电视剧"), ("dp_variety", "综艺"), ("dp_anime", "动漫")]

SS_HOST = "https://sensenmovie.xyz"
SS_CATS = [("ss_movie", "电影"), ("ss_tv", "电视剧"), ("ss_anime", "动漫")]

def _hdr(ua=None):
    return '{"User-Agent": "' + (ua or UA) + '"}'


CACHE_TTL = 300
CACHE_MAX = 240


class Spider(_ZDBase, BaseSpider):
    def __init__(self, *a, **kw):
        try:
            super().__init__(*a, **kw)
        except Exception:
            pass
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA})
        self.s.verify = False
        self._cache = {}
        self._fd_host = ""
        self._dp_ready = False

    def getName(self):
        return "四站聚合"

    def init(self, extend=""):
        try:
            import urllib3
            urllib3.disable_warnings()
        except Exception:
            pass
        return True

    def _ck(self, key):
        v = self._cache.get(key)
        if v and time.time() - v[0] < CACHE_TTL:
            return v[1]
        return None

    def _sc(self, key, val):
        if val is None:
            return
        if len(self._cache) >= CACHE_MAX:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = (time.time(), val)

    def _html(self, url, tries=2):
        ck = self._ck(url)
        if ck is not None:
            return ck
        hosts = FD_HOSTS
        last_err = ""
        for t in range(tries):
            for h in hosts:
                try:
                    r = self.s.get(h + url if url.startswith("/") else url,
                                   timeout=12)
                    if r.status_code == 200 and r.text:
                        txt = r.text
                        self._sc(url, txt)
                        self._fd_host = h
                        return txt
                except Exception as e:
                    last_err = str(e)
        return ""

    def _fd_base(self):
        return self._fd_host or FD_HOSTS[0]

    def _dp_headers(self, path, method="GET"):
        ts = str(int(time.time() * 1000))
        nonce = secrets.token_hex(16)
        msg = "%s\n%s\n%s\n%s" % (method, path, ts, nonce)
        sig = hmac.new(DP_SECRET.encode(), msg.encode(), hashlib.sha256).hexdigest()
        h = {"Accept": "application/json", "User-Agent": UA,
             "x-ai-movie-timestamp": ts, "x-ai-movie-nonce": nonce,
             "x-ai-movie-signature": sig}
        return h

    def _dp(self, path, method="GET", body=None, retries=2):
        ck = self._ck(method + path)
        if ck is not None:
            return ck
        if not self._dp_ready:
            try:
                self.s.post(DP_HOST + "/v1/users/anonymous", json={},
                            headers=self._dp_headers("/v1/users/anonymous", "POST"),
                            timeout=12)
                self._dp_ready = True
            except Exception:
                pass
        data = json.dumps(body).encode() if body is not None else None
        for t in range(retries):
            try:
                hh = self._dp_headers(path, method)
                if data is not None:
                    hh["Content-Type"] = "application/json"
                r = self.s.request(method, DP_HOST + path, data=data,
                                   headers=hh, timeout=12)
                if r.status_code in (200, 201):
                    d = r.json()
                    self._sc(method + path, d)
                    return d
                if r.status_code == 401 and body is not None:
                    self._dp_ready = False
                    continue
                if r.status_code == 400:
                    return {}
            except Exception:
                continue
        return {}

    def _ss(self, path):
        ck = self._ck(path)
        if ck is not None:
            return ck
        try:
            r = self.s.get(SS_HOST + path, headers={"Accept": "application/json",
                                                    "User-Agent": UA}, timeout=12)
            if r.status_code == 200:
                d = r.json()
                self._sc(path, d)
                return d
        except Exception:
            pass
        return {}

    def _card(self, vid, name, pic, remark="", year=""):
        it = {"vod_id": vid, "vod_name": name, "vod_pic": pic}
        tag = remark or (str(year) if year else "")
        if tag:
            it["vod_remarks"] = tag
        return it

    def _fd_cards(self, html):
        out = []
        blocks = re.split(r'class="myui-vodbox-content"', html)
        for b in blocks[1:]:
            b = b[:3000]
            mp = re.search(r'<a href="(?:https://fdzys\.(?:net|com))?(/[a-z]+/[a-z0-9-]+)"', b)
            if not mp:
                continue
            path = mp.group(1)
            if "/all" in path and len(path.split("/")) < 3:
                continue
            img = re.search(r'data-src="([^"]+\.(?:jpg|webp|png)[^"]*)"', b)
            alt = re.search(r'alt="([^"]+)"', b)
            tag = re.search(r'class="tag[^"]*"[^>]*>([^<]{2,30})<', b)
            if not alt or not img:
                continue
            if "loading.png" in img.group(1):
                continue
            out.append(self._card("fs_" + path, alt.group(1),
                                  urljoin(self._fd_base(), img.group(1)),
                                  tag.group(1).strip() if tag else ""))
        seen = set()
        uniq = []
        for c in out:
            if c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                uniq.append(c)
        return uniq

    def homeContent(self, filter):
        classes = []
        filters = {}
        for cid, name in FD_CATS:
            classes.append({"type_id": cid, "type_name": name})
            fl = [{"key": "sub", "name": "筛选", "value":
                   [{"n": n, "v": v} for n, v in FD_FILTERS.get(cid, [])]},
                  {"key": "year", "name": "年份", "value":
                   [{"n": "全部", "v": ""}] + [{"n": str(y), "v": str(y)}
                                               for y in range(2026, 2019, -1)]},
                  {"key": "area", "name": "地区", "value":
                   [{"n": "全部", "v": ""}, {"n": "大陆", "v": "dalu"},
                    {"n": "美国", "v": "meiguo"}, {"n": "香港", "v": "xianggang"},
                    {"n": "台湾", "v": "taiwan"}, {"n": "日本", "v": "riben"},
                    {"n": "韩国", "v": "hanguo"}, {"n": "泰国", "v": "taiguo"},
                    {"n": "印度", "v": "yindu"}]},
                  {"key": "lang", "name": "语言", "value":
                   [{"n": "全部", "v": ""}, {"n": "国语", "v": "guoyu"},
                    {"n": "粤语", "v": "yueyu"}, {"n": "英语", "v": "yingyu"},
                    {"n": "日语", "v": "riyu"}, {"n": "韩语", "v": "hanyu"}]},
                  {"key": "sort", "name": "排序", "value":
                   [{"n": "默认", "v": ""}, {"n": "最热", "v": "hot"},
                    {"n": "最新", "v": "latest"}, {"n": "评分", "v": "score"}]}]
            filters[cid] = fl
        for cid, name in DP_CATS:
            classes.append({"type_id": cid, "type_name": "懂片·" + name})
            filters[cid] = [{"key": "year", "name": "年份", "value":
                             [{"n": "全部", "v": ""}] +
                             [{"n": str(y), "v": str(y)} for y in range(2026, 2019, -1)]},
                            {"key": "genre", "name": "类型", "value":
                             [{"n": "全部", "v": ""}, {"n": "剧情", "v": "剧情"},
                              {"n": "动作", "v": "动作"}, {"n": "喜剧", "v": "喜剧"},
                              {"n": "爱情", "v": "爱情"}, {"n": "科幻", "v": "科幻"},
                              {"n": "奇幻", "v": "奇幻"}, {"n": "悬疑", "v": "悬疑"},
                              {"n": "惊悚", "v": "惊悚"}, {"n": "恐怖", "v": "恐怖"},
                              {"n": "犯罪", "v": "犯罪"}, {"n": "冒险", "v": "冒险"},
                              {"n": "古装", "v": "古装"}, {"n": "都市", "v": "都市"},
                              {"n": "战争", "v": "战争"}, {"n": "动画", "v": "动漫"}]},
                            {"key": "area", "name": "地区", "value":
                             [{"n": "全部", "v": ""}, {"n": "中国大陆", "v": "中国大陆"},
                              {"n": "中国香港", "v": "中国香港"}, {"n": "中国台湾", "v": "中国台湾"},
                              {"n": "美国", "v": "美国"}, {"n": "日本", "v": "日本"},
                              {"n": "韩国", "v": "韩国"}, {"n": "英国", "v": "英国"},
                              {"n": "法国", "v": "法国"}, {"n": "泰国", "v": "泰国"},
                              {"n": "印度", "v": "印度"}]},
                            {"key": "sort", "name": "排序", "value":
                             [{"n": "最新", "v": "newest"}, {"n": "最热", "v": "trending"}]}]
        for cid, name in SS_CATS:
            classes.append({"type_id": cid, "type_name": "森森·" + name})
            filters[cid] = [{"key": "year", "name": "年份", "value":
                             [{"n": "全部", "v": ""}] +
                             [{"n": str(y), "v": str(y)} for y in range(2026, 2019, -1)]},
                            {"key": "area", "name": "地区", "value":
                             [{"n": "全部", "v": ""}, {"n": "大陆", "v": "大陆"},
                              {"n": "中国大陆", "v": "中国大陆"}, {"n": "香港", "v": "香港"},
                              {"n": "台湾", "v": "台湾"}, {"n": "美国", "v": "美国"},
                              {"n": "日本", "v": "日本"}, {"n": "韩国", "v": "韩国"},
                              {"n": "英国", "v": "英国"}, {"n": "法国", "v": "法国"}]}]
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        out = []
        h = self._html("/")
        if h:
            out.extend(self._fd_cards(h)[:24])
        d = self._dp("/v1/browse/catalog?sort=trending&window=week&kind=movie&page=1&limit=12")
        for c in d.get("cards", []):
            out.append(self._card("dp_" + c.get("id", ""),
                                  c.get("title", ""), c.get("poster_url", ""),
                                  c.get("remarks", ""), c.get("year", "")))
        s = self._ss("/api/catalog/homepage")
        for key in ("movie", "tv", "anime"):
            for it in (s.get("sections", {}) or {}).get(key, [])[:8]:
                out.append(self._card("ss_%s_%s" % (key, it.get("id", "")),
                                      it.get("title", ""), it.get("poster_url", ""),
                                      "", it.get("release_year", "")))
        seen = set()
        uniq = []
        for c in out:
            if c["vod_id"] in seen or not c["vod_name"]:
                continue
            seen.add(c["vod_id"])
            uniq.append(c)
        return {"list": uniq[:60]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        extend = extend or {}
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except Exception:
                extend = {}
        if tid.startswith("fs_"):
            return self._cat_fd(tid, pg, extend)
        if tid.startswith("dp_"):
            return self._cat_dp(tid, pg, extend)
        if tid.startswith("ss_"):
            return self._cat_ss(tid, pg, extend)
        return {"page": pg, "pagecount": pg, "limit": 0, "total": 0, "list": []}

    def _cat_fd(self, tid, pg, extend):
        cat = tid[3:]
        sub = str(extend.get("sub", "") or "all")
        year = str(extend.get("year", "") or "")
        area = str(extend.get("area", "") or "")
        lang = str(extend.get("lang", "") or "")
        sort = str(extend.get("sort", "") or "")
        if pg <= 1:
            path = "/%s/%s" % (cat, sub)
        else:
            path = "/%s/%s?page=%d" % (cat, sub, pg)
        h = self._html(path)
        # 独立维度筛选（站点组合段位不稳定，lang 用查询参数，year/area 用后缀段）
        if year or area or lang or sort:
            parts = []
            if year:
                parts.append(year)
            elif area:
                parts.append(area)
            q = []
            if lang:
                q.append("lang=" + lang)
            if pg > 1:
                q.append("page=%d" % pg)
            base = "/%s/%s%s" % (cat, sub, ("-" + "-".join(parts)) if parts else "")
            path = base + ("/" + sort if sort else "") + \
                ("?" + "&".join(q) if q else "")
            h = self._html(path)
        cards = self._fd_cards(h)
        maxpg = 1
        for m in re.finditer(r'/%s/%s\?page=(\d+)' % (cat, sub), h):
            maxpg = max(maxpg, int(m.group(1)))
        return {"page": pg, "pagecount": maxpg if cards else 1,
                "limit": len(cards), "total": len(cards) * maxpg, "list": cards}

    def _cat_dp(self, tid, pg, extend):
        kind = {"dp_movie": "movie", "dp_tv": "series", "dp_variety": "variety",
                "dp_anime": "anime"}.get(tid, "movie")
        sort = str(extend.get("sort", "") or "newest")
        if sort not in ("newest", "trending"):
            sort = "newest"
        year = str(extend.get("year", "") or "")
        genre = str(extend.get("genre", "") or "")
        area = str(extend.get("area", "") or "")
        q = "sort=%s&window=week&kind=%s&page=%d&limit=20" % (sort, kind, pg)
        if year:
            q += "&year=" + quote(year)
        if genre:
            q += "&genre=" + quote(genre)
        if area:
            q += "&area=" + quote(area)
        d = self._dp("/v1/browse/catalog?" + q)
        cards = []
        for c in d.get("cards", []):
            cards.append(self._card("dp_" + c.get("id", ""), c.get("title", ""),
                                    c.get("poster_url", ""), c.get("remarks", ""),
                                    c.get("year", "")))
        pginfo = d.get("pagination", {}) or {}
        total = pginfo.get("total") or 0
        if total:
            pagecount = max(1, -(-int(total) // 20))
        elif pginfo.get("has_more"):
            pagecount = pg + 1
        else:
            pagecount = pg
        return {"page": pg, "pagecount": pagecount,
                "limit": len(cards), "total": total or len(cards),
                "list": cards}

    def _cat_ss(self, tid, pg, extend):
        sec = tid[3:]
        year = str(extend.get("year", "") or "")
        area = str(extend.get("area", "") or "")
        # 站点 works 的 genre/year/area 参数不生效（实测与基线一致），改本地过滤
        cur = ""
        seen = set()
        pool = []
        has_more = False
        want = pg * 24
        maxp = min(max(pg, 1), 70)
        for _i in range(maxp):
            u = ("/api/catalog/works?section=%s&limit=24&pagination=cursor" % sec)
            if cur:
                u += "&after=" + quote(cur)
            d = self._ss(u)
            items = d.get("items", []) or []
            has_more = bool(d.get("has_more"))
            for it in items:
                iid = it.get("id")
                if iid in seen:
                    continue
                seen.add(iid)
                if year and str(it.get("release_year") or "") != year:
                    continue
                if area and str(it.get("area") or "") != area:
                    continue
                pool.append(it)
            if year or area:
                # 本地过滤下多抓几页凑够
                if len(pool) >= want:
                    break
            elif len(pool) >= want:
                break
            nxt = d.get("next_cursor") or ""
            has_more = bool(d.get("has_more"))
            if not items or not nxt:
                break
            cur = nxt
        if year or area:
            pagecount = max(1, -(-len(pool) // 24))
        else:
            pagecount = pg + 1 if has_more else pg
        start = (pg - 1) * 24
        cards = [self._card("ss_%s_%s" % (sec, it.get("id", "")), it.get("title", ""),
                            it.get("poster_url", ""),
                            str(it.get("imdb_rating") or ""), it.get("release_year", ""))
                 for it in pool[start:start + 24]]
        return {"page": pg, "pagecount": pagecount,
                "limit": len(cards), "total": len(pool), "list": cards}

    def detailContent(self, ids):
        if not isinstance(ids, list):
            ids = [ids]
        vid = str(ids[0])
        if vid.startswith("fs_"):
            return self._det_fd(vid[3:])
        if vid.startswith("dp_"):
            return self._det_dp(vid[3:])
        if vid.startswith("ss_"):
            return self._det_ss(vid[3:])
        return {"list": []}

    def _det_fd(self, path):
        h = self._html(path)
        if not h:
            return {"list": []}
        title = re.search(r'<h1[^>]*>([^<]+)', h) or \
            re.search(r'<title>([^<_]+)', h)
        pic = re.search(r'(?:data-src|src)="([^"]*(?:upload/vod|cover)[^"]+\.(?:jpg|webp|png)[^"]*)"', h)
        desc = re.search(r'class="intro">(.*?)</div>\s*</div>\s*</div>', h, re.S)
        directors = re.search(r'导演：([^<]{2,120})', h)
        actors = re.search(r'(?:主演|演员)：([^<]{2,200})', h)
        lang = re.search(r'class="item-top" title="([^"]+)"', h)
        score = re.search(r'class="score">\s*([\d.]+)\s*</div>', h)
        tabs = []
        tab_names = {}
        for m in re.finditer(r'<li class="swiper-slide[^"]*"\s+data-sid="(\d+)"[^>]*>(.{0,500}?)</li>', h, re.S):
            txt = re.sub(r'<!--.*?-->', ' ', m.group(2))
            a = re.search(r'swiper-slide-text[^>]*>([^<]+)<', txt)
            if a:
                tab_names[m.group(1)] = a.group(1).strip()
        seen_sid = set()
        for m in re.finditer(r'id="playlist(\d+)"[^>]*data-sid="(\d+)"', h):
            pid, sid = m.group(1), m.group(2)
            if sid not in seen_sid:
                seen_sid.add(sid)
                tabs.append((sid, tab_names.get(sid, "线路%s" % sid)))
        cat = path.strip("/").split("/")[0]
        vod = {"vod_id": "fs_" + path,
               "vod_name": title.group(1).strip() if title else "",
               "vod_pic": urljoin(self._fd_base(), pic.group(1)) if pic else "",
               "type_name": cat,
               "vod_remarks": lang.group(1) if lang else "",
               "vod_score": score.group(1) if score else "",
               "vod_director": directors.group(1).strip() if directors else "",
               "vod_actor": actors.group(1).strip() if actors else "",
               "vod_content": re.sub(r'<[^>]+>|\s+', ' ', desc.group(1)).strip() if desc else ""}
        froms = []
        urls = []
        for sid, name in tabs:
            blk = re.search(
                r'id="playlist%s"[^>]*>(.*?)(?=id="playlist\d|</div>\s*</div>\s*</div>)' % (sid + "1"),
                h, re.S)
            if not blk:
                continue
            eps = re.findall(r'href="((?:https://fdzys\.(?:net|com))?/%s/[^"]+)"[^>]*>([^<]+)</a>'
                             % cat, blk.group(1))
            eps = [(e if e.startswith("http") else self._fd_base() + e, t.strip())
                   for e, t in eps]
            def _keep(u):
                mm = re.search(r'\?sid=(\d+)', u)
                if mm:
                    return mm.group(1) == sid
                return sid == "1"
            eps = [(e, t) for e, t in eps if _keep(e)]
            if not eps:
                continue
            froms.append(name.strip())
            seg = "#".join("%s$%s" % (t, e) for e, t in eps)
            urls.append(seg)
        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod] if froms else []}

    def _det_dp(self, cid):
        d = self._dp("/v1/catalog/" + cid)
        if not d or d.get("title") is None:
            return {"list": []}
        vod = {"vod_id": "dp_" + cid, "vod_name": d.get("title", ""),
               "vod_pic": d.get("poster_url", ""),
               "type_name": "懂片·" + str(d.get("content_kind", "")),
               "vod_remarks": d.get("remarks", "") or d.get("episode_progress_text", ""),
               "vod_year": str(d.get("year") or ""),
               "vod_area": d.get("area", ""),
               "vod_director": ",".join(d.get("directors", []) or []),
               "vod_actor": ",".join(d.get("actors", []) or []),
               "vod_content": re.sub(r"<[^>]+>|\s+", " ", d.get("description", "")).strip()}
        eps = d.get("episodes", []) or []
        if not eps:
            d2 = self._dp("/v1/catalog/%s/episodes?limit=48&offset=0" % cid)
            eps = (d2.get("episodes", []) or []) if isinstance(d2, dict) else []
        froms = []
        urls = []
        if eps:
            tokens = []
            for e in eps:
                tok = e.get("token") or e.get("id") or ""
                name = e.get("display_name") or e.get("title") or "正片"
                if tok:
                    tokens.append("%s$dp_ep:%s" % (name, tok))
            if tokens:
                froms.append("懂片帝")
                urls.append("#".join(tokens))
        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod] if froms else []}

    def _det_ss(self, key):
        parts = key.split("_")
        wid = parts[-1] if parts else ""
        d = self._ss("/api/catalog/works/" + wid)
        work = (d.get("work") or {}) if isinstance(d, dict) else {}
        if not work:
            return {"list": []}
        vod = {"vod_id": "ss_" + key, "vod_name": work.get("title", ""),
               "vod_pic": work.get("poster_url", ""),
               "type_name": "森森·" + str(work.get("kind", "")),
               "vod_year": str(work.get("release_year") or ""),
               "vod_area": work.get("area", ""),
               "vod_score": str(work.get("imdb_rating") or ""),
               "vod_content": re.sub(r"<[^>]+>|\s+", " ",
                                     work.get("description", "")).strip()}
        froms = []
        urls = []
        for ln in d.get("lines", []) or []:
            name = ln.get("line_name") or ln.get("source_name") or "线路"
            purl = ln.get("play_url", "")
            gk = ln.get("group_key", "")
            if not purl:
                continue
            if gk.endswith("m3u8") or ".m3u8" in purl or purl.startswith("http"):
                if froms and froms[-1] == name:
                    continue
                if ".m3u8" in purl:
                    froms.append(name)
                    urls.append("正片$%s" % purl)
                elif "/share/" in purl:
                    real = self._share2m3u8(purl)
                    if real:
                        froms.append(name)
                        urls.append("正片$%s" % real)
        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod] if froms else []}

    def _share2m3u8(self, url):
        ck = self._ck("share:" + url)
        if ck:
            return ck
        try:
            r = self.s.get(url, headers={"User-Agent": UA,
                                         "Referer": url}, timeout=12)
            if r.status_code != 200:
                return ""
            m = re.search(r'const url = "([^"]+)"', r.text)
            if not m:
                return ""
            real = urljoin(r.url, m.group(1).replace("&amp;", "&"))
            self._sc("share:" + url, real)
            return real
        except Exception:
            return ""

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        out = []
        if pg == 1:
            h = self._html("/yu-%s-xianguan-de-yingpian-shippin-zhibo" % quote(key))
            if h:
                out.extend(self._fd_cards(h)[:20])
            d = self._dp("/v1/browse/catalog?q=%s&page=1&limit=12" % quote(key))
            for c in d.get("cards", []):
                out.append(self._card("dp_" + c.get("id", ""), c.get("title", ""),
                                      c.get("poster_url", ""), c.get("remarks", ""),
                                      c.get("year", "")))
            for sec in ("movie", "tv", "anime"):
                s = self._ss("/api/catalog/works?q=%s&section=%s&limit=8&pagination=cursor"
                             % (quote(key), sec))
                for it in s.get("items", []):
                    out.append(self._card("ss_%s_%s" % (sec, it.get("id", "")),
                                          it.get("title", ""), it.get("poster_url", ""),
                                          str(it.get("imdb_rating") or ""),
                                          it.get("release_year", "")))
        seen = set()
        uniq = []
        for c in out:
            if c["vod_id"] in seen or not c["vod_name"]:
                continue
            seen.add(c["vod_id"])
            uniq.append(c)
        pagecount = 1 if pg <= 1 else pg
        return {"page": pg, "pagecount": pagecount, "limit": len(uniq),
                "total": len(uniq), "list": uniq}

    def _probe_media(self, url):
        try:
            r = self.s.get(url, headers={"User-Agent": UA,
                                         "Range": "bytes=0-4095"}, timeout=10, stream=True)
            try:
                data = next(r.iter_content(4096), b"")
                ctype = r.headers.get("Content-Type", "").lower()
                ok = (b"#EXTM3U" in data or "mpegurl" in ctype or b"ftyp" in data[:32]
                      or "video/" in ctype)
                return r.url if (r.status_code in (200, 206) and ok) else ""
            finally:
                r.close()
        except Exception:
            return ""

    def playerContent(self, flag, id, vipFlags):
        id = str(id)
        hdr = _hdr()
        if id.startswith("dp_ep:"):
            tok = id[6:]
            try:
                res = self._dp("/v1/playback/resolve/%s?view=compact" % tok, retries=1)
                lines = res.get("line_options", []) or []
                best = None
                for ln in lines:
                    u = ln.get("url", "")
                    if u.startswith("resolve://"):
                        best = u.split("resolve://", 1)[1]
                        break
                    if u.startswith("http"):
                        return {"parse": 0, "url": u,
                                "header": _hdr()}
                if best:
                    j = self._dp("/v1/playback/resolve-line?view=compact", "POST",
                                 {"ticket": best}, retries=2)
                    url = (j.get("line") or {}).get("url", "")
                    if url and not url.startswith("resolve:"):
                        if self._probe_media(url):
                            return {"parse": 0, "url": url,
                                    "header": _hdr()}
                        return {"parse": 1, "url": url, "header": hdr}
            except Exception:
                pass
            return {"parse": 1, "url": "", "header": hdr}
        if id.startswith("fs_") or id.startswith("http") or id.startswith("/"):
            if id.startswith("fs_"):
                path = id[3:]
            elif id.startswith("http"):
                path = id
            else:
                path = self._fd_base() + id
            play_url = path
            if not play_url.startswith("http"):
                play_url = self._fd_base() + play_url
            h = self._html(play_url)
            m = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*<', h, re.S)
            if m:
                try:
                    j = json.loads(m.group(1))
                    url = j.get("url", "")
                    if url and ".m3u8" in url:
                        if self._probe_media(url):
                            return {"parse": 0, "url": url,
                                    "header": _hdr()}
                        return {"parse": 0, "url": url,
                                "header": _hdr()}
                    if url and "/share/" in url:
                        real = self._share2m3u8(url)
                        if real:
                            return {"parse": 0, "url": real,
                                    "header": _hdr()}
                except Exception:
                    pass
            return {"parse": 1, "url": play_url, "header": hdr}
        return {"parse": 1, "url": id, "header": hdr}

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.s.close()
        except Exception:
            pass

    def localProxy(self, param):
        return [200, "text/plain", b"", {}]

#__STAMP_END__v1 （作者：无眠）
