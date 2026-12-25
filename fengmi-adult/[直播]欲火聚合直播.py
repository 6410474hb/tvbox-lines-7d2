# 欲火聚合直播 FongMi 爬虫 v1.1.1（Roman，2026-12-01）

import json
import re
import time

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

HOSTS = [
    "http://api.maiyoux.com:81/mf",
    "http://api.vipmisss.com:81/xcdsw",
]
DEFAULT_HOST = HOSTS[0]
UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36"
PROBE_PATH = "/json.txt"
PAGE_SIZE = 60
CAT_LIMIT = 98
OVERFLOW_ID = "__more__"
BRAND_NAME = "影视"
LINE_NAME = "正片"
HOST_FAIL_TTL = 600
PLAT_CACHE_TTL = 600
COVER_CACHE_TTL = 600
TIMEOUT_MS = 8000
FEED_LIMIT = 48
SEARCH_CAP = 60
SEARCH_BUDGET_S = 8.0
POSTER_RATIO = 1.0
MEDIA_SUFFIXES = (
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
)

PLATFORMS_SNAPSHOT = [
    ["jsonkawayi.txt", "卡哇伊"],
    ["jsonmihu.txt", "咪狐"],
    ["jsonhuahudie.txt", "花蝴蝶"],
    ["jsonmitao.txt", "蜜桃"],
    ["jsonfanjiashequ.txt", "番茄社区"],
    ["jsonLOVE.txt", "LOVE"],
    ["jsonxiaodaji.txt", "小妲己"],
    ["json77zhibo.txt", "77直播"],
    ["jsonyiyi.txt", "依依"],
    ["jsonrichu.txt", "日出"],
    ["jsoncaihong.txt", "彩虹"],
    ["jsonjiujiu.txt", "久久"],
    ["jsonyami.txt", "亚米"],
    ["jsondielian.txt", "蝶恋"],
    ["jsonyeyaoji.txt", "夜妖姬"],
    ["jsontaolu.txt", "套路"],
    ["jsonyinghua.txt", "樱花"],
    ["jsonxiangse.txt", "享色"],
    ["jsonhonglangman.txt", "红浪漫"],
    ["jsonjinyu.txt", "金鱼"],
    ["jsontaohua.txt", "桃花"],
    ["jsonhuafang.txt", "花房"],
    ["jsonxiaoxiannu.txt", "小仙女"],
    ["jsonshijuexiu.txt", "视觉秀"],
    ["jsonxiaotianshi.txt", "小天使"],
    ["jsonyizhibo.txt", "一直播"],
    ["jsoncaiyun.txt", "彩云"],
    ["jsonanyu.txt", "暗语"],
    ["jsonmimi.txt", "咪咪"],
    ["jsonjiaomei.txt", "娇媚"],
    ["jsonhuanggua.txt", "黄瓜"],
    ["jsonsequ.txt", "色趣"],
    ["jsonnuomi.txt", "糯米"],
    ["jsonxiaomifeng.txt", "小蜜蜂"],
    ["jsonxiaohongmao.txt", "小红帽"],
    ["jsontaohuayun.txt", "桃花运"],
    ["jsonkugua.txt", "苦瓜"],
    ["jsonaiaini.txt", "爱爱你"],
    ["jsonyinghuayui.txt", "樱花雨i"],
    ["jsonpanta.txt", "盘他"],
    ["jsonyese.txt", "夜色"],
    ["jsonhudie.txt", "蝴蝶"],
    ["jsonxiaotianxian.txt", "小天仙"],
    ["jsonxingqu.txt", "杏趣"],
    ["jsonxiaohuaidan.txt", "小坏蛋"],
    ["jsonpiaoxue.txt", "飘雪"],
    ["jsonyingtao.txt", "樱桃"],
    ["jsonaosika.txt", "奥斯卡"],
    ["jsonkaluli.txt", "卡路里"],
    ["jsonhonggaoliang.txt", "红高粱"],
    ["jsonfubao.txt", "付宝"],
    ["jsonxiaohuangshu.txt", "小黄书"],
    ["jsonersao.txt", "二嫂"],
    ["jsonhuaguoshan.txt", "花果山"],
    ["jsonyunlu.txt", "云鹿"],
    ["jsonboluo.txt", "菠萝"],
    ["jsonxingbaobei.txt", "星宝贝"],
    ["jsonyeyan.txt", "夜艳"],
    ["jsonqixiannus.txt", "七仙女s"],
    ["jsonyelaixiang.txt", "夜来香"],
    ["jsonailing.txt", "爱零"],
    ["jsonshibajin.txt", "十八禁"],
    ["jsonlanguifang.txt", "兰桂坊"],
    ["jsonDancelife.txt", "Dancelife"],
    ["jsonxiaomengzhu.txt", "小萌猪"],
    ["jsonhudiefei.txt", "蝴蝶飞"],
    ["jsonyoumeng.txt", "幽梦"],
    ["jsonliguiting.txt", "丽柜厅"],
    ["jsonjiaolong.txt", "蛟龙"],
    ["jsonyanruyu.txt", "颜如玉"],
    ["jsonchengxiu.txt", "橙秀"],
    ["jsonbaoyul.txt", "豹娱l"],
    ["jsonxiaohualuo.txt", "小花螺"],
    ["jsonhuanghou.txt", "皇后"],
    ["jsonxinzhilian.txt", "心之恋"],
    ["jsontaimeil.txt", "台妹l"],
    ["jsonailian.txt", "爱恋"],
    ["json903yule.txt", "903娱乐"],
    ["jsonjiuweihu.txt", "九尾狐"],
    ["jsonyouwudao.txt", "尤物岛"],
    ["jsontanke.txt", "坦克"],
    ["jsonhaojiyou.txt", "好基友"],
    ["jsonyenulang.txt", "夜女郎"],
    ["jsonjiaochuan.txt", "娇喘"],
    ["jsonmangguopai.txt", "芒果派"],
    ["jsonmeiyan.txt", "媚颜"],
    ["jsonfengliu.txt", "风流"],
    ["jsonyelu.txt", "夜律"],
    ["jsonlinglong.txt", "玲珑"],
    ["jsonyuhuo.txt", "浴火"],
    ["jsoncuiniao.txt", "翠鸟"],
    ["jsonxingyunxing.txt", "幸运星"],
    ["jsontaxiu.txt", "她秀"],
    ["jsonzhaocaimao.txt", "招财猫"],
    ["jsonshuangdie.txt", "双碟"],
    ["jsontangguo.txt", "糖果"],
    ["jsonmemeda.txt", "么么哒"],
    ["jsonxiaoxinggan.txt", "小性感"],
    ["jsonxiaomiaochong.txt", "小喵宠"],
    ["jsontunulang.txt", "兔女郎"],
    ["jsonshuimeiren.txt", "睡美人"],
    ["jsonjinbei.txt", "金呗"],
    ["jsonmeixi.txt", "美夕"],
    ["jsonxiaoyao.txt", "小妖"],
    ["jsonyuezhibo.txt", "约直播"],
    ["jsonhuaxianzi.txt", "花仙子"],
    ["jsontuhao.txt", "土豪"],
    ["jsonhongzhuang.txt", "红妆"],
    ["jsonniuniu.txt", "妞妞"],
    ["jsonyanhou.txt", "艳后"],
    ["jsonmoon.txt", "moon"],
    ["jsonlanmao.txt", "蓝猫"],
    ["jsonmeirenzhuang.txt", "美人妆"],
    ["jsonruxiang.txt", "入巷"],
    ["jsonchijiunan.txt", "持久男"],
    ["jsonqingxin.txt", "倾心"],
    ["jsonxiaojingling.txt", "小精灵"],
    ["jsonouyu.txt", "偶遇"],
    ["jsonhuihui.txt", "灰灰"],
    ["jsonmaotouying.txt", "猫头鹰"],
    ["jsonxihuanni.txt", "喜欢你"],
    ["jsonyechun.txt", "夜纯"],
    ["jsonxingbo.txt", "杏播"],
    ["jsonmingliu.txt", "名流"],
    ["jsonxiaolajiao.txt", "小辣椒"],
    ["jsonwenxiangshe.txt", "蚊香社"],
    ["jsonqianshou.txt", "牵手"],
    ["jsonqingqu.txt", "情趣"],
    ["jsonlanyueliang.txt", "蓝月亮"],
    ["jsonxiaomianao.txt", "小棉袄"],
]

FEED_CHANNELS = [
    {
        "id": "feed_hot",
        "name": "🔥 全网聚合·热门直播连刷",
    },
    {
        "id": "feed_top_platforms",
        "name": "✨ 精选大台·多平台全连刷",
    },
]

ROOM_GENRES = "欲火聚合,在线直播,高清秒播"
FEED_GENRES = "📺 连刷直通车,专属,欲火聚合"
FEED_IDS = (
    "feed_hot",
    "feed_top_platforms",
)
PLATFORM_RE = re.compile(r"^[\w.\-]+$")


def _origin_of(u):
    m = re.match(r"^(https?://[^/]+)", str(u or ""), re.I)
    return m.group(1) if m else ""


def _stem(u):
    return str(u or "").split("#", 1)[0].split("?", 1)[0]


def _clean_name(name):
    return str(name or "").replace("$", "_").replace("#", "_")


def _to_page(pg):
    try:
        page = int(pg)
    except Exception:
        page = 1
    return page if page > 0 else 1


def _is_known_media(url):
    path = str(url or "").split("?")[0].split("#")[0].lower().rstrip("/")
    for suffix in MEDIA_SUFFIXES:
        if path.endswith(suffix):
            return True
    return False


class Spider(BaseSpider):
    def __init__(self):
        self._custom_host = ""
        self._host_winner = ""
        self._host_fail_at = 0.0
        self._plats = None
        self._plats_at = 0.0
        self._cover_cache = {}
        try:
            super().__init__()
        except Exception:
            pass

    def init(self, extend=""):
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "").strip()
        elif extend:
            try:
                obj = json.loads(extend)
                if isinstance(obj, dict):
                    custom = str(obj.get("host") or "").strip()
            except Exception:
                s = str(extend).strip()
                if s.startswith("http"):
                    custom = s
        if custom and custom.startswith("http"):
            self._custom_host = custom.rstrip("/")
        return None

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _probe_host(self, host):
        options = {
            "headers": {
                "User-Agent": UA,
            },
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        try:
            resp = self.net.req(host + PROBE_PATH, options)
        except Exception:
            return None
        if not isinstance(resp, dict) or resp.get("error"):
            return None
        code = resp.get("code") or 0
        if code < 200 or code >= 400:
            return None
        content = resp.get("content")
        if isinstance(content, bytes):
            text = content.decode("utf-8", "replace")
        else:
            text = str(content or "")
        if "pingtai" in text:
            return host
        return None

    def _pick_fastest(self):
        if self._host_fail_at and time.time() - self._host_fail_at < HOST_FAIL_TTL:
            return None
        winner = None
        seen = set()
        for h in HOSTS:
            hh = str(h or "").strip().rstrip("/")
            if not hh or not re.match(r"^https?://", hh, re.I) or hh in seen:
                continue
            seen.add(hh)
            winner = self._probe_host(hh)
            if winner:
                break
        if winner:
            self._host_winner = winner
            return winner
        self._host_fail_at = time.time()
        return None

    def _active_host(self):
        if self._custom_host:
            return self._custom_host
        if self._host_winner:
            return self._host_winner
        return self._pick_fastest() or DEFAULT_HOST

    def _clear_cached_host(self, host):
        if self._host_winner and self._host_winner.rstrip("/") == host:
            self._host_winner = ""

    def _req_text(self, full_url):
        headers = {
            "User-Agent": UA,
            "Referer": (_origin_of(full_url) or self._active_host()) + "/",
            "Accept": "application/json,*/*;q=0.8",
        }
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        try:
            resp = self.net.req(full_url, options)
        except Exception:
            raise ValueError("页面请求失败")
        if not isinstance(resp, dict) or resp.get("error"):
            raise ValueError("页面请求失败")
        code = resp.get("code") or 0
        if code >= 400 or code < 200:
            raise ValueError("页面请求失败")
        content = resp.get("content")
        if isinstance(content, bytes):
            return content.decode("utf-8", "replace")
        return str(content or "")

    def _fetch_text(self, full_url, retry=True):
        try:
            return self._req_text(full_url)
        except ValueError:
            if not retry:
                raise
            base = None
            for h in HOSTS:
                hh = h.rstrip("/")
                if full_url.startswith(hh):
                    base = hh
                    break
            if base:
                self._clear_cached_host(base)
                winner = self._pick_fastest()
                if winner and winner != base:
                    return self._fetch_text(winner + full_url[len(base):], retry=False)
            raise

    def _parse_evidence(self, text, evidence_key):
        try:
            data = json.loads(text)
        except Exception:
            return None
        if isinstance(data, dict) and isinstance(data.get(evidence_key), list):
            return data
        return None

    def _fetch_json(self, path, evidence_key):
        host = self._active_host()
        if re.match(r"^https?://", str(path), re.I):
            url = str(path)
        else:
            p = str(path)
            url = host + (p if p.startswith("/") else "/" + p)
        data = self._parse_evidence(self._fetch_text(url), evidence_key)
        if data is not None:
            return data
        data = self._parse_evidence(self._fetch_text(url), evidence_key)
        if data is not None:
            return data
        raise ValueError("页面请求失败")

    def _abs_url(self, u, host):
        u = str(u or "").strip().replace("\\/", "/")
        if not u:
            return ""
        if u.startswith("http"):
            return u
        if u.startswith("//"):
            return "http:" + u
        if u.startswith("/"):
            return host + u
        return host + "/" + u

    def _platforms(self):
        now = time.time()
        if self._plats is not None and now - self._plats_at < PLAT_CACHE_TTL:
            return self._plats
        host = self._active_host()
        data = self._fetch_json(PROBE_PATH, "pingtai")
        out = []
        for p in data.get("pingtai") or []:
            if isinstance(p, dict) and p.get("address") and p.get("title"):
                out.append({
                    "addr": re.sub(r"^/+", "", str(p["address"])),
                    "title": str(p["title"]),
                    "pic": self._abs_url(str(p.get("xinimg") or p.get("img") or ""), host),
                    "number": str(p.get("Number") or ""),
                })
        if out:
            self._plats = out
            self._plats_at = now
        return out

    def _rooms(self, platform_addr):
        target = platform_addr if platform_addr.startswith("/") else "/" + platform_addr
        data = self._fetch_json(target, "zhubo")
        host = self._active_host()
        out = []
        for r in data.get("zhubo") or []:
            if isinstance(r, dict) and r.get("address"):
                addr = str(r["address"]).strip()
                if not addr or re.search(r"rtmp", addr, re.I):
                    continue
                out.append({
                    "addr": addr,
                    "title": str(r.get("title") or "直播"),
                    "pic": self._abs_url(str(r.get("img") or ""), host),
                })
        return out

    def _rooms_safe(self, platform_addr):
        try:
            return self._rooms(platform_addr)
        except Exception:
            return []

    def _rooms_parallel(self, addrs):
        if not addrs:
            return []

        def mapper(addr, index):
            try:
                return self._rooms(addr)
            except Exception:
                return None

        return self.net.map(list(addrs), mapper, 8)

    def _room_card(self, platform_addr, r):
        card = {
            "vod_id": platform_addr + "@@" + r["addr"],
            "vod_name": r["title"],
            "vod_pic": r["pic"],
            "vod_remarks": BRAND_NAME + " | 直播中",
        }
        if r["pic"]:
            card["style"] = {
                "type": "rect",
                "ratio": POSTER_RATIO,
            }
        return card

    def _feed_cards(self):
        plats = self._platforms()
        cards = []
        for f, ch in enumerate(FEED_CHANNELS):
            cover = ""
            try:
                ent = self._cover_cache.get(ch["id"])
                if ent and time.time() - ent[1] < COVER_CACHE_TTL:
                    cover = ent[0]
                if not cover and plats:
                    target = plats[0] if f == 0 else (plats[1] if len(plats) > 1 else plats[0])
                    sample = self._rooms(target["addr"])
                    if sample and sample[0]["pic"]:
                        cover = sample[0]["pic"]
                        self._cover_cache[ch["id"]] = (cover, time.time())
            except Exception:
                cover = cover or ""
            card = {
                "vod_id": ch["id"],
                "vod_name": ch["name"],
                "vod_pic": cover,
                "vod_remarks": BRAND_NAME + " | 自动切台",
            }
            if cover:
                card["style"] = {
                    "type": "rect",
                    "ratio": POSTER_RATIO,
                }
            cards.append(card)
        return cards

    def _page_form(self, items, page, total):
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE if total > 0 else 1
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _empty_page(self, page):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def homeContent(self, filter):
        classes = [
            {
                "type_id": "continuous_feed",
                "type_name": "📺 连刷模式",
            },
        ]
        for addr, title in PLATFORMS_SNAPSHOT[:CAT_LIMIT]:
            classes.append({
                "type_id": addr,
                "type_name": title,
            })
        if len(PLATFORMS_SNAPSHOT) > CAT_LIMIT:
            classes.append({
                "type_id": OVERFLOW_ID,
                "type_name": "更多平台",
            })
        return {
            "class": classes,
        }

    def homeVideoContent(self):
        try:
            return {
                "list": self._feed_cards(),
            }
        except Exception:
            return {
                "list": [],
            }

    def categoryContent(self, tid, pg, filter, extend):
        page = _to_page(pg)
        cid = str(tid or "continuous_feed")
        if cid == "continuous_feed":
            if page > 1:
                return self._page_form([], page, len(FEED_CHANNELS))
            try:
                cards = self._feed_cards()
            except Exception:
                return self._empty_page(page)
            return self._page_form(cards, page, len(cards))
        if cid == OVERFLOW_ID:
            try:
                plats = self._platforms()
            except Exception:
                return self._empty_page(page)
            rest = plats[CAT_LIMIT:]
            all_items = []
            for i in range(0, len(rest), 8):
                batch = rest[i:i + 8]
                results = self._rooms_parallel([p["addr"] for p in batch])
                for p, rs in zip(batch, results):
                    if rs is None:
                        continue
                    for r in rs:
                        all_items.append(self._room_card(p["addr"], r))
            start = (page - 1) * PAGE_SIZE
            return self._page_form(all_items[start:start + PAGE_SIZE], page, len(all_items))
        try:
            rs = self._rooms(cid)
        except Exception:
            return self._empty_page(page)
        all_items = [self._room_card(cid, r) for r in rs]
        start = (page - 1) * PAGE_SIZE
        return self._page_form(all_items[start:start + PAGE_SIZE], page, len(all_items))

    def searchContent(self, key, quick, pg="1"):
        page = _to_page(pg)
        if page > 1:
            return self._empty_page(page)
        kw = str(key or "").strip().lower()
        if not kw:
            return self._empty_page(page)
        try:
            plats = self._platforms()
        except Exception:
            return self._empty_page(page)
        hits = []
        seen = set()

        def add(p, r):
            k = p["addr"] + "@@" + r["addr"]
            if k in seen or len(hits) >= SEARCH_CAP:
                return
            seen.add(k)
            hits.append(self._room_card(p["addr"], r))

        matched = [p for p in plats if kw in p["title"].lower()]
        matched_addrs = set(p["addr"] for p in matched)
        rest = [p for p in plats if p["addr"] not in matched_addrs]
        for p in matched:
            try:
                for r in self._rooms(p["addr"]):
                    add(p, r)
            except Exception:
                pass
            if len(hits) >= SEARCH_CAP:
                return {
                    "list": hits,
                    "page": page,
                    "pagecount": 1,
                    "limit": PAGE_SIZE,
                    "total": len(hits),
                }
        scan_start = time.time()
        for i in range(0, len(rest), 8):
            if len(hits) >= SEARCH_CAP:
                break
            if time.time() - scan_start > SEARCH_BUDGET_S:
                break
            batch = rest[i:i + 8]
            results = self._rooms_parallel([p["addr"] for p in batch])
            for p, rs in zip(batch, results):
                if rs is None:
                    continue
                for r in rs:
                    if kw in r["title"].lower():
                        add(p, r)
        return {
            "list": hits,
            "page": page,
            "pagecount": 1,
            "limit": PAGE_SIZE,
            "total": len(hits),
        }

    def _summary(self, host, body):
        sep = ""
        for _ in range(28):
            sep += "━"
        lines = [
            "影视交流群: @channel",
            "当前主站: " + host,
            sep,
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _envelope(self, play_url, title, pic):
        return json.dumps(
            {
                "playUrl": play_url,
                "title": title,
                "pic": pic,
            },
            ensure_ascii=False,
        )

    def _detail_feed(self, vid):
        host = self._active_host()
        ch = FEED_CHANNELS[0]
        for c in FEED_CHANNELS:
            if c["id"] == vid:
                ch = c
                break
        plats = self._platforms()
        targets = plats[0:4] if vid == "feed_hot" else plats[4:9]
        if len(targets) == 0:
            targets = plats[0:3]
        results = self._rooms_parallel([p["addr"] for p in targets])
        all_rooms = []
        for rs in results:
            if rs:
                all_rooms.extend(rs)
        episodes = []
        seen = set()
        idx = 1
        for room in all_rooms:
            if not room or not room["addr"] or room["addr"] in seen:
                continue
            seen.add(room["addr"])
            name = _clean_name("{0}. {1}".format(idx, room["title"]))
            episodes.append((
                name,
                self._envelope(room["addr"], room["title"], room["pic"]),
                room["pic"],
            ))
            idx += 1
        if not episodes:
            episodes.append((
                _clean_name("暂无在线主播"),
                self._envelope("", "无信号", ""),
                "",
            ))
        n = len(episodes)
        body = "【连刷功能提示】在播放器中开启“自动连播”或直接手势上下划动选集，即可秒速无缝切台！"
        vod = {
            "vod_id": vid,
            "vod_name": ch["name"],
            "vod_pic": episodes[0][2],
            "vod_class": FEED_GENRES,
            "vod_actor": "",
            "vod_director": "",
            "vod_remarks": BRAND_NAME + " | 共" + str(n) + "位在线",
            "vod_content": self._summary(host, body),
            "vod_play_from": LINE_NAME,
            "vod_play_url": "#".join("{0}${1}".format(nm, env) for nm, env, _ in episodes),
        }
        for k in ("vod_bg", "vod_background", "vod_banner"):
            vod[k] = vod["vod_pic"]
        return vod

    def _detail_room(self, vid):
        host = self._active_host()
        cut = vid.find("@@")
        platform = vid[:cut] if cut >= 0 else ""
        room_addr = vid[cut + 2:] if cut >= 0 else vid
        rs = []
        if platform:
            rs = self._rooms_safe(platform)
        idx = -1
        for i, r in enumerate(rs):
            if r["addr"] == room_addr:
                idx = i
                break
        if idx < 0:
            for i, r in enumerate(rs):
                if _stem(r["addr"]) == _stem(room_addr):
                    idx = i
                    break
        if idx >= 0:
            queue = (rs[idx:] + rs[:idx])[:FEED_LIMIT]
        elif rs:
            queue = rs[:FEED_LIMIT]
        else:
            queue = [{
                "addr": room_addr,
                "title": "直播",
                "pic": "",
            }]
        first = queue[0]
        play_url = "#".join(
            "{0}${1}".format(
                _clean_name(r["title"]),
                self._envelope(r["addr"], r["title"], r["pic"]),
            )
            for r in queue
        )
        body = (
            "主播名: " + (first["title"] or "直播") + "\n"
            "房间状态: 正在公开直播中\n"
            "如遇卡顿可在右上角切换主站节点。"
        )
        vod = {
            "vod_id": vid,
            "vod_name": first["title"] or "直播",
            "vod_pic": first["pic"] or "",
            "vod_class": ROOM_GENRES,
            "vod_actor": first["title"] if rs else "",
            "vod_director": "",
            "vod_remarks": BRAND_NAME + " | 直播中",
            "vod_content": self._summary(host, body),
            "vod_play_from": LINE_NAME,
            "vod_play_url": play_url,
        }
        for k in ("vod_bg", "vod_background", "vod_banner"):
            vod[k] = vod["vod_pic"]
        return vod

    def _detail(self, raw):
        if raw in FEED_IDS:
            return self._detail_feed(raw)
        cut = raw.find("@@")
        if cut > 0:
            platform = raw[:cut]
            addr = raw[cut + 2:]
            addr_low = addr.lower()
            if PLATFORM_RE.match(platform) and (addr_low.startswith("http://") or addr_low.startswith("https://")):
                return self._detail_room(raw)
        raise ValueError("缺少直播标识")

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        if not ids:
            return {
                "list": [],
            }
        try:
            items = [self._detail(str(raw_id)) for raw_id in ids]
        except ValueError as exc:
            return {
                "list": [],
                "msg": str(exc) or "页面请求失败",
            }
        return {
            "list": items,
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = ""
        raw = str(id or "")
        try:
            obj = json.loads(raw)
            if isinstance(obj, dict):
                play_url = str(obj.get("playUrl") or "")
        except Exception:
            if raw.lower().startswith("http://") or raw.lower().startswith("https://"):
                play_url = raw
        if play_url:
            low = play_url.lower()
            if not (low.startswith("http://") or low.startswith("https://")):
                play_url = ""
        if not play_url:
            return {
                "parse": 0,
                "msg": "直播信号已离线或流解析失败",
            }
        host = self._active_host()
        result = {
            "parse": 0,
            "url": play_url,
            "header": {
                "User-Agent": UA,
                "Referer": _origin_of(host) + "/",
            },
        }
        if not _is_known_media(play_url):
            result["format"] = "hls"
        return result

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain",
            "",
            {},
        ]

