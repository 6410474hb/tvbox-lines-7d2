# 暗夜蜜桃 FongMi 爬虫 v1.0.1（nl373，2026-12-05）
import hashlib
import hmac as hmac_lib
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


class Spider(BaseSpider):
    SITE = "https://mitaoline.com"
    REFERER = "https://honeypeach.cc/"
    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    TIMEOUT_MS = 8000
    BRAND = "影视"
    BRAND_GROUP = "影视官方交流群：@channel"
    BRAND_ACTOR = "TG群: @channel"
    BRAND_DIRECTOR = "影视"
    PLAY_FROM = "默认线路"
    DRAMA_MODS = (
        "duanju",
        "hongtao",
        "hbo",
    )
    SEARCH_MODS = (
        "video",
        "duanju",
        "hongtao",
        "hbo",
        "shortv",
        "guochan",
        "caibian",
    )
    RATIO_MAP = {
        "video": 1.49,
        "duanju": 0.75,
        "hongtao": 0.75,
        "caibian": 0.75,
        "hbo": 0.68,
        "shortv": 1.78,
        "guochan": 1.78,
        "heiliao": 1.78,
        "live": 1.0,
    }
    PAGE_SIZE_MAP = {
        "video": 12,
    }
    SRC_MAP = {
        "huangtao": "duoju86",
        "huangguo": "huangguo",
        "yeguo": "duoju86",
        "chengguo": "duoju86",
        "yizk": "duoju86",
        "huangdou": "huangdou",
        "chiguo": "chiguo",
        "pengran": "pengran",
        "erciyuan": "huangdou",
        "jinbi": "huangdou",
        "huiyuan": "huangdou",
        "tc": "duoju89",
        "nx": "duoju89",
        "gz": "duoju89",
        "ds": "duoju89",
        "xh": "duoju89",
        "xy": "duoju89",
        "manju": "huangdou",
        "unclassified": "duoju89",
        "meiju": "huangdou",
        "hanju": "huangdou",
    }
    CATEGORIES = [
        (
            "video",
            "蜜桃视频",
            [
                (
                    "cat",
                    "分类",
                    [
                        ("", "全部"),
                        ("new", "最近更新"),
                        ("release", "新作上市"),
                        ("chinese-subtitle", "中文字幕"),
                        ("madou", "麻豆传媒"),
                        ("uncensored-leak", "无码流出"),
                        ("fc2", "FC2"),
                        ("monthly-hot", "热门"),
                        ("genres/VR", "VR"),
                        ("heyzo", "HEYZO"),
                        ("tokyohot", "东京热"),
                        ("1pondo", "一本道"),
                        ("caribbeancom", "Caribbeancom"),
                        ("caribbeancompr", "Caribbeancompr"),
                        ("siro", "SIRO"),
                        ("luxu", "LUXU"),
                        ("twav", "TWAV"),
                        ("furuke", "Furuke"),
                        ("today-hot", "今日热门"),
                        ("weekly-hot", "本週热门"),
                    ],
                ),
            ],
        ),
        (
            "duanju",
            "蜜桃短剧",
            [
                (
                    "cat",
                    "厂牌分类",
                    [
                        ("", "全部"),
                        ("huangtao", "黄桃短剧"),
                        ("huangguo", "黄果短剧"),
                        ("yeguo", "野果短剧"),
                        ("chengguo", "橙果短剧"),
                        ("yizk", "一直看短剧"),
                        ("huangdou", "黄豆短剧"),
                        ("chiguo", "赤果短剧"),
                        ("pengran", "怦然心动"),
                        ("erciyuan", "动漫"),
                        ("jinbi", "金币专区"),
                        ("huiyuan", "会员专区"),
                    ],
                ),
                (
                    "sub",
                    "二级筛选",
                    [
                        ("0", "全部/精选/推荐"),
                        ("1", "子类1(AI短剧/野果原创/国漫)"),
                        ("2", "子类2(AI漫剧/真人短剧/民国/日漫)"),
                        ("3", "子类3(魔改漫剧/悬疑/动画同人)"),
                        ("4", "子类4(网红改编/单体作品/游戏同人)"),
                        ("5", "子类5(影视魔改/排行榜)"),
                        ("6", "子类6(国漫AI/都市艳遇)"),
                        ("7", "子类7(魔改短剧/恋爱情感)"),
                        ("8", "子类8(爆爽逆袭)"),
                        ("9", "子类9(职场沉浮)"),
                        ("10", "子类10(家庭伦理)"),
                        ("11", "子类11(奇幻修仙)"),
                    ],
                ),
            ],
        ),
        (
            "hongtao",
            "红桃短剧",
            [
                (
                    "cat",
                    "频道",
                    [
                        ("", "全部"),
                        ("tc", "甜宠言情"),
                        ("nx", "逆袭爽剧"),
                        ("gz", "古装传奇"),
                        ("ds", "都市生活"),
                        ("xh", "玄幻奇幻"),
                        ("xy", "悬疑热血"),
                        ("manju", "正经漫剧"),
                        ("unclassified", "未分类短剧"),
                    ],
                ),
            ],
        ),
        (
            "caibian",
            "擦边短剧",
            [
                (
                    "cat",
                    "排序",
                    [
                        ("0", "最新"),
                        ("1", "推荐"),
                        ("2", "全部"),
                    ],
                ),
            ],
        ),
        (
            "shortv",
            "蜜桃动漫",
            [
                (
                    "cat",
                    "源频道",
                    [
                        ("all", "全部"),
                        ("Hanime", "Hanime"),
                        ("NaughtyMachinima", "NaughtyMachinima"),
                        ("HS日本4K动漫", "HS日本4K动漫"),
                    ],
                ),
            ],
        ),
        (
            "guochan",
            "国产精品",
            [],
        ),
        (
            "heiliao",
            "黑料吃瓜",
            [
                (
                    "cat",
                    "频道",
                    [
                        ("0", "最新"),
                        ("1", "推荐"),
                    ],
                ),
            ],
        ),
        (
            "hbo",
            "HBO精选",
            [
                (
                    "cat",
                    "剧集类型",
                    [
                        ("meiju", "美剧"),
                        ("hanju", "韩剧"),
                    ],
                ),
            ],
        ),
        (
            "live",
            "蜜桃直播",
            [
                (
                    "cat",
                    "分类与地区",
                    [
                        ("", "全部"),
                        ("girls", "女主播"),
                        ("couples", "情侣"),
                        ("men", "男主播"),
                        ("trans", "跨性别"),
                        ("cn", "中国"),
                        ("jp", "日本"),
                        ("kr", "韩国"),
                        ("us", "美国"),
                        ("th", "泰国"),
                        ("vn", "越南"),
                        ("ru", "俄罗斯"),
                    ],
                ),
            ],
        ),
    ]

    def init(self, extend=""):
        self.auth = None
        self._auth_fail_at = 0
        self.dev = format(random.randint(10000000, 99999999), "x")
        self.dev = self.dev + format(int(time.time() * 1000), "x")

    def _hp_hash(self, s):
        h = 0x811C9DC5
        for ch in str(s):
            h ^= ord(ch)
            h = (h * 0x01000193) & 0xFFFFFFFF
        return h

    def _to_hex8(self, n):
        return format(n & 0xFFFFFFFF, "08x")[-8:]

    def _hp_pow(self, chal, nonce):
        h = self._hp_hash(str(chal) + ":" + str(nonce))
        for _ in range(4):
            h = self._hp_hash(self._to_hex8(h) + str(chal))
        return self._to_hex8(h)

    def _hp_solve(self, chal, bits=16):
        want = "0" * (int(bits) >> 2)
        n = 0
        while n < 2000000:
            nx = format(n, "x")
            if self._hp_pow(chal, nx).startswith(want):
                return str(chal) + "." + nx
            n += 1
        return ""

    def _base_headers(self):
        return {
            "User-Agent": self.UA,
            "Referer": self.REFERER,
            "Accept": "application/json, text/plain, */*",
        }

    def _fetch_json(self, url, headers):
        for attempt in range(2):
            try:
                resp = self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": self.TIMEOUT_MS,
                        "buffer": 3,
                    },
                )
            except Exception:
                if attempt == 0:
                    continue
                return 0, {}
            if not isinstance(resp, dict):
                if attempt == 0:
                    continue
                return 0, {}
            code = resp.get("code", 0)
            content = resp.get("content", "")
            if isinstance(content, bytes):
                content = content.decode("utf-8", "replace")
            try:
                data = json.loads(content) if content else {}
            except Exception:
                data = {}
            if not isinstance(data, dict):
                data = {}
            return code, data
        return 0, {}

    def _handshake(self):
        hs_url = self.SITE + "/api/handshake?dev="
        hs_url = hs_url + urllib.parse.quote(self.dev, safe="")
        status, data = self._fetch_json(hs_url, self._base_headers())
        if isinstance(data, dict) and data.get("need_chal"):
            tok = self._hp_solve(
                str(data["need_chal"]),
                int(data.get("bits") or 16),
            )
            if not tok:
                self._auth_fail_at = int(time.time())
                return None
            status, data = self._fetch_json(
                hs_url + "&c=" + urllib.parse.quote(tok, safe=""),
                self._base_headers(),
            )
        if isinstance(data, dict) and data.get("sid") and data.get("skey"):
            try:
                exp = int(data.get("exp") or (int(time.time()) + 7200))
            except Exception:
                exp = int(time.time()) + 7200
            self.auth = {
                "sid": str(data["sid"]),
                "skey": str(data["skey"]),
                "exp": exp,
            }
            return self.auth
        self._auth_fail_at = int(time.time())
        return None

    def _ensure_auth(self):
        now = int(time.time())
        if self.auth and now < self.auth["exp"] - 60:
            return self.auth
        if now - self._auth_fail_at < 60:
            return None
        return self._handshake()

    def _build_query(self, params):
        parts = []
        for k, v in params.items():
            if v is not None and str(v) != "":
                parts.append(
                    urllib.parse.quote(str(k), safe="-_.!~*'()")
                    + "="
                    + urllib.parse.quote(str(v), safe="-_.!~*'()")
                )
        return "&".join(parts)

    def _signed(self, path, params, retried=False):
        query = self._build_query(params)
        full_url = self.SITE + path
        if query:
            full_url = full_url + "?" + query
        auth = self._ensure_auth()
        if not auth:
            status, data = self._fetch_json(
                full_url,
                {
                    "User-Agent": self.UA,
                    "Referer": self.REFERER,
                },
            )
            return data if isinstance(data, dict) else {}
        ts = str(int(time.time()))
        nonce = format(random.randint(100000, 999999), "x")
        nonce = nonce + format(int(time.time() * 1000), "x")
        body_hash = hashlib.sha256(b"").hexdigest()
        canon = "GET\n" + path + "\n" + query + "\n" + body_hash + "\n" + ts + "\n" + nonce + "\n" + auth["sid"]
        try:
            key_bytes = bytes.fromhex(auth["skey"])
        except Exception:
            key_bytes = auth["skey"].encode("utf-8")
        sig = hmac_lib.new(
            key_bytes,
            canon.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        headers = self._base_headers()
        headers["X-Hp-Sid"] = auth["sid"]
        headers["X-Hp-Ts"] = ts
        headers["X-Hp-Nonce"] = nonce
        headers["X-Hp-Sign"] = sig
        status, data = self._fetch_json(full_url, headers)
        if status == 401 and not retried:
            self.auth = None
            if self._handshake():
                return self._signed(path, params, retried=True)
        return data if isinstance(data, dict) else {}

    def _format_cover(self, mod, raw_url):
        if not raw_url:
            return ""
        pic = str(raw_url).strip()
        if mod == "live" or pic.startswith("/"):
            if pic.startswith("/"):
                pic = self.SITE + pic
        elif pic.startswith("http://") or pic.startswith("https://"):
            encoded = urllib.parse.quote(pic, safe="")
            pic = self.SITE + "/cover/" + mod + "?u=" + encoded
        return pic

    def _ratio(self, mod):
        return self.RATIO_MAP.get(mod, 1.49)

    def _page_size(self, tid):
        return self.PAGE_SIZE_MAP.get(tid, 30)

    def _card(self, tid, item_id, src, item):
        title = str(item.get("title") or item_id).strip()
        cover_mod = src if tid in self.DRAMA_MODS else tid
        poster = self._format_cover(
            cover_mod,
            item.get("cover_n") or item.get("cover") or "",
        )
        remark = str(item.get("remark") or item.get("desc") or "").strip()
        remarks = self.BRAND + " | " + remark if remark else self.BRAND
        return {
            "vod_id": tid + "@@" + item_id + "@@" + src,
            "vod_name": title,
            "vod_pic": poster,
            "vod_remarks": remarks,
            "style": {
                "type": "rect",
                "ratio": self._ratio(tid),
            },
        }

    def _items_from(self, tid, src, data):
        out = []
        raw_list = []
        if isinstance(data, dict) and isinstance(data.get("list"), list):
            raw_list = data.get("list")
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            item_id = str(item.get("id") or item.get("code") or "")
            if not item_id:
                continue
            out.append(self._card(tid, item_id, src, item))
        return out

    def _page(self, tid, page, data, items):
        total = len(items)
        if isinstance(data, dict):
            raw_total = data.get("total")
            if isinstance(raw_total, int) and not isinstance(raw_total, bool):
                total = raw_total
        pagecount = 1
        if isinstance(data, dict):
            raw_pages = data.get("pages")
            if isinstance(raw_pages, int) and not isinstance(raw_pages, bool) and raw_pages >= 1:
                pagecount = raw_pages
            elif data.get("has_more") is False:
                pagecount = page
            elif items:
                pagecount = page + 1
        if not items:
            pagecount = 1
        limit = len(items) if items else self._page_size(tid)
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def homeContent(self, filter=False):
        classes = []
        for cid, name, _rows in self.CATEGORIES:
            classes.append(
                {
                    "type_id": cid,
                    "type_name": name,
                }
            )
        result = {"class": classes}
        if filter:
            filters = {}
            for cid, name, rows in self.CATEGORIES:
                if rows:
                    built_rows = []
                    for k, n, opts in rows:
                        built_opts = []
                        for vv, vn in opts:
                            built_opts.append(
                                {
                                    "n": vn,
                                    "v": vv,
                                }
                            )
                        built_rows.append(
                            {
                                "key": k,
                                "name": n,
                                "value": built_opts,
                            }
                        )
                    filters[cid] = built_rows
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        items, data = self._category_items("video", 1, {})
        return self._page("video", 1, data, items)

    def _category_query(self, tid, page, ext):
        cat = str(ext.get("cat") or "")
        if ext.get("sub") is not None:
            sub = str(ext.get("sub"))
        else:
            sub = ""
        q = {
            "key": tid,
            "page": page,
        }
        src = "huangdou"
        if tid == "duanju":
            cat_val = cat or "huangtao"
            src = self.SRC_MAP.get(cat_val, "duoju86")
            q["cat"] = cat_val
            q["src"] = src
            if sub != "":
                q["sub"] = sub
            else:
                q["sub"] = 0
        elif tid == "hongtao":
            cat_val = cat or "tc"
            src = self.SRC_MAP.get(cat_val, "huangdou")
            q["cat"] = cat_val
            q["src"] = src
            q["sub"] = 0
        elif tid == "hbo":
            cat_val = cat or "meiju"
            src = "huangdou"
            q["cat"] = cat_val
            q["src"] = src
            q["sub"] = 0
        elif tid == "caibian":
            q["key"] = "duanju"
            cat_val = cat or "0"
            src = "huangdou"
            q["cat"] = cat_val
            q["src"] = src
            q["nav"] = "caibian"
            q["sub"] = cat_val
        elif tid == "guochan":
            src = "guochan"
            q["src"] = src
        elif tid == "video":
            src = "missav"
            q["src"] = src
            if cat:
                q["cat"] = cat
        elif tid == "shortv":
            src = "dongman"
            q["src"] = src
            if cat:
                q["cat"] = cat
        else:
            if cat:
                q["cat"] = cat
        return q, src

    def _category_items(self, tid, page, ext):
        q, src = self._category_query(tid, page, ext)
        data = self._signed("/api/module", q)
        items = self._items_from(tid, src, data)
        return items, data

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        real_tid = str(tid or "video")
        items, data = self._category_items(real_tid, page, ext)
        return self._page(real_tid, page, data, items)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        keyword = str(key or "")
        items = []
        for mod in self.SEARCH_MODS:
            data = self._signed(
                "/api/search",
                {
                    "key": mod,
                    "kw": keyword,
                    "page": page,
                },
            )
            raw_list = []
            if isinstance(data, dict) and isinstance(data.get("list"), list):
                raw_list = data.get("list")
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                item_id = str(item.get("id") or item.get("code") or "")
                if not item_id:
                    continue
                item_src = str(item.get("src") or mod)
                items.append(self._card(mod, item_id, item_src, item))
        limit = len(items) if items else 30
        return {
            "list": items,
            "page": page,
            "pagecount": page if items else 1,
            "limit": limit,
            "total": len(items),
        }

    def _brand_head(self):
        lines = []
        lines.append(self.BRAND_GROUP)
        lines.append("当前主站：" + self.SITE)
        lines.append("━" * 28)
        lines.append("━" * 7)
        return lines

    def _category_text(self, det):
        genres = det.get("genres")
        if isinstance(genres, list) and genres:
            names = []
            for g in genres:
                if isinstance(g, dict) and g.get("name"):
                    names.append(str(g["name"]))
            if names:
                return "、".join(names)
        site = det.get("site")
        if site:
            return str(site)
        area = det.get("area")
        if area:
            return str(area)
        return ""

    def _detail_one(self, raw_id):
        parts = raw_id.split("@@")
        if len(parts) > 0 and parts[0]:
            mod = parts[0]
        else:
            mod = "video"
        if len(parts) > 1 and parts[1]:
            real_id = parts[1]
        else:
            real_id = raw_id
        if len(parts) > 2:
            src = parts[2]
        else:
            src = ""
        params = {}
        if src:
            params = {"src": src}
        data = self._signed(
            "/api/detail/" + mod + "/" + urllib.parse.quote(real_id, safe=""),
            params,
        )
        if not isinstance(data, dict):
            return None
        if data.get("code") is not None and str(data.get("code")) != "1":
            return None
        det = data.get("detail")
        if not isinstance(det, dict) or not det:
            return None
        title = str(det.get("title") or real_id).strip()
        cover_mod = src if mod in self.DRAMA_MODS else mod
        poster = self._format_cover(cover_mod, det.get("cover") or "")
        desc = str(det.get("desc") or "").strip()
        episodes = []
        raw_eps = det.get("episodes")
        if not isinstance(raw_eps, list):
            raw_eps = []
        for ep_item in raw_eps:
            if not isinstance(ep_item, dict):
                continue
            if ep_item.get("ep") is not None:
                ep_no = str(ep_item.get("ep"))
            else:
                ep_no = "1"
            ep_name = str(ep_item.get("name") or ("第" + ep_no + "集"))
            if re.fullmatch(r"\d+", ep_name):
                ep_name = "第" + ep_name + "集"
            if ep_item.get("lock"):
                ep_name = ep_name + "[预告10s]"
            val = json.dumps(
                {
                    "mod": mod,
                    "realId": real_id,
                    "ep": ep_no,
                    "src": src,
                },
                ensure_ascii=False,
            )
            episodes.append(ep_name + "$" + val)
        if not episodes:
            val = json.dumps(
                {
                    "mod": mod,
                    "realId": real_id,
                    "ep": "1",
                    "src": src,
                },
                ensure_ascii=False,
            )
            episodes.append("正片$" + val)
        lines = self._brand_head()
        if desc:
            lines.append(desc)
        else:
            lines.append("标题：" + title)
            category = self._category_text(det)
            if category:
                lines.append("分类：" + category)
            lines.append("片源：" + self.BRAND)
            lines.append("编号：" + real_id)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_remarks": self.BRAND,
            "vod_actor": self.BRAND_ACTOR,
            "vod_director": self.BRAND_DIRECTOR,
            "vod_content": "\n".join(lines),
            "vod_play_from": self.PLAY_FROM,
            "vod_play_url": "#".join(episodes),
            "style": {
                "type": "rect",
                "ratio": self._ratio(mod),
            },
        }
        if det.get("date"):
            vod["vod_year"] = str(det.get("date"))[:4]
        return vod

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        out = []
        for raw in ids:
            vod = self._detail_one(str(raw or ""))
            if vod is None:
                return {
                    "list": [],
                    "msg": "详情获取失败，请稍后再试",
                }
            out.append(vod)
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        mod = "video"
        real_id = ""
        ep = "1"
        src = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                mod = str(data.get("mod") or "video")
                real_id = str(data.get("realId") or "")
                ep = str(data.get("ep") or "1")
                src = str(data.get("src") or "")
        except Exception:
            pass
        headers = {
            "User-Agent": self.UA,
            "Referer": self.REFERER,
        }
        if not real_id:
            return {
                "parse": 0,
                "playUrl": "",
                "url": "",
                "header": headers,
                "msg": "缺少播放参数",
            }
        params = {}
        if src:
            params = {"src": src}
        data = self._signed(
            "/api/play/" + mod + "/" + urllib.parse.quote(real_id, safe="") + "/" + ep,
            params,
        )
        pl = {}
        if isinstance(data, dict) and isinstance(data.get("play"), dict):
            pl = data.get("play")
        raw_src = str(pl.get("src") or "")
        raw_proxy = str(pl.get("src_proxy") or "")
        if raw_proxy:
            if "preview-r10" in raw_src or "hembed.com" in raw_src or "hanime" in raw_src:
                chosen = raw_proxy
            else:
                chosen = raw_src or raw_proxy
        else:
            chosen = raw_src
        final_url = ""
        if chosen:
            if chosen.startswith("/"):
                final_url = self.SITE + chosen
            else:
                final_url = chosen
        if not final_url:
            return {
                "parse": 0,
                "playUrl": "",
                "url": "",
                "header": headers,
                "msg": "站方暂无该视频的可播地址，请稍后再试",
            }
        if "hembed.com" in final_url or "hanime" in final_url:
            headers["Referer"] = "https://hanime1.me/"
        result = {
            "parse": 0,
            "playUrl": "",
            "url": final_url,
            "header": headers,
        }
        lower = final_url.lower()
        path_part = lower.split("?")[0]
        if "m3u8" in path_part:
            if ".m3u8" not in lower and ".mp4" not in lower and ".mpd" not in lower:
                result["format"] = "hls"
        return result

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

