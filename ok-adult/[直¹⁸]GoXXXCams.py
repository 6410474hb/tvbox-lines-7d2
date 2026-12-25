# -*- coding: utf-8 -*-
# GoXXXCams Spider (T4 / py)
# 站点结构(实测 2026-10-24):
#   本体: BongaCams 白牌站(whitelabel), 页面/接口与 BongaCams 同构。
#   列表: GET /tools/listing_v3.php?livetab=<tab>&is_mobile=1&offset=<n>&limit=36
#         &sorting=camscore[&category=<code>] —— 必须先访问首页拿会话 Cookie,
#         并带 X-Requested-With: XMLHttpRequest, 否则返回 null。
#         返回 JSON: total_count + models[{username, display_name, viewers, vq,
#         esid(如 live-edge-us70), thumb_image(含 {ext} 占位)}]。offset 真分页。
#   分类: 直播标签页 livetab = female / male / transsexual / new;
#         热门分类用 category=<code>(挂 female 标签页, code 来自站内
#         headerCategories, 共 37 个)。
#   详情: 免详情页, vod_id = "username|esid" 直带房间名与边缘节点。
#   播放: https://mobile-edge-<esid后缀>.bcvcdn.com/hls/stream_<username>/playlist.m3u8
#         (普通 GET 实测 #EXTM3U, 多档变体); 备选 live-edge-<后缀> 同路径。
#   搜索: 同一 listing 接口加 model_search[display_name][text]=<词>
#         &_online_filter=0 (站方手机端同款参数, 按 female 标签池搜，
#         非全站搜索，只回该标签池结果)。
#   分类为 2026-10-24 实测内置表（4 个标签页 + 37 个热门分类），
#   复测时确认是否为最新全集。
#   封面: i.bgicdn.com 直链 jpg(thumb_image 的 {ext} 换 jpg), 实测真 JPEG。
import re
import ssl
import time
import json
import gzip
import math
import urllib.request
import urllib.parse
import http.client
from http.cookiejar import CookieJar

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):

    # 直播标签页
    TABS = [
        ("tab:female", "女生直播"),
        ("tab:male", "男生直播"),
        ("tab:transsexual", "跨性别"),
        ("tab:new", "新主播"),
    ]
    # 热门分类 (code, 中文名) —— 站内 headerCategories 实测 37 个, 挂 female 页
    CATS = [
        ("anal", "肛交"), ("babes", "辣妹"), ("big-tits", "波霸"),
        ("blonde", "金发女"), ("brunette", "褐色女郎"), ("college-girls", "大学生"),
        ("hairy-pussy", "阴毛茂密"), ("mature", "熟女"), ("medium-tits", "中等乳房"),
        ("redhead", "红发"), ("shaved-pussy", "剃光的阴户"), ("squirt", "潮吹"),
        ("small-tits", "平胸女"), ("teens-18", "青少年+18"), ("toys", "玩具"),
        ("bbw", "BBW"), ("big-ass", "大屁股"), ("asian", "亚洲人"),
        ("ebony", "黑人"), ("white-girls", "白人女孩"), ("latina", "拉丁裔"),
        ("curvy", "曲线美"), ("petite", "娇小型"), ("muscle", "肌肉"),
        ("granny", "大妈"), ("lesbian", "女同"), ("fetish", "恋物"),
        ("smoking", "吸烟"), ("group-sex", "群交"), ("huge-tits", "巨乳"),
        ("housewives", "主妇"), ("pornstar", "情色明星"), ("pregnant", "孕妇"),
        ("bondage", "捆绑"), ("arab", "阿拉伯"), ("indian", "印度"),
        ("best-for-privates", "最适合私聊"),
    ]
    LIMIT = 36

    def __init__(self):
        self.site_url = "https://cn.goxxxcams.com"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        self.cookie_jar = CookieJar()
        self.opener = self._build_opener()
        # 节流：接口限流保护，非全局无意义延时；命中限流时另走 _backoff 递增重试。
        self._throttle = 0.5
        self._last_req = 0.0
        self._retry = 2
        self._backoff = 0.5
        self._primed = False
        self._model_cache = {}

    # ---------- 基础网络层(模板同构) ----------
    def _build_opener(self):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        https_handler = urllib.request.HTTPSHandler(context=ctx)
        cookie_handler = urllib.request.HTTPCookieProcessor(self.cookie_jar)
        return urllib.request.build_opener(https_handler, cookie_handler)

    def _decode_body(self, raw, resp=None):
        if not raw:
            return ""
        try:
            enc = ""
            if resp is not None:
                try:
                    enc = (resp.headers.get("Content-Encoding") or "").lower()
                except Exception:
                    enc = ""
            if "gzip" in enc or raw[:2] == b"\x1f\x8b":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            return raw.decode("utf-8", errors="ignore")
        except Exception:
            return ""

    def _fetch(self, url, retry=None, referer=None, xhr=False):
        if retry is None:
            retry = self._retry
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        if xhr:
            headers["X-Requested-With"] = "XMLHttpRequest"
            headers["Accept"] = "application/json, text/javascript, */*; q=0.01"
        gap = time.time() - self._last_req
        if gap < self._throttle:
            time.sleep(self._throttle - gap)
        self._last_req = time.time()
        for i in range(retry + 1):
            try:
                req = urllib.request.Request(url, headers=headers)
                with self.opener.open(req, timeout=12) as resp:
                    raw = resp.read()
                    if not raw:
                        raise IOError("empty response")
                    return {"success": True, "html": self._decode_body(raw, resp), "data": raw}
            except http.client.IncompleteRead as e:
                if e.partial:
                    return {"success": True, "html": self._decode_body(bytes(e.partial)), "data": bytes(e.partial)}
            except Exception:
                if i < retry:
                    time.sleep(self._backoff * (i + 1))
        return {"success": False, "html": "", "data": b""}

    def _fetch_bytes(self, url, timeout=15, referer=None):
        headers = dict(self.headers)
        if referer:
            headers["Referer"] = referer
        try:
            req = urllib.request.Request(url, headers=headers)
            with self.opener.open(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in enc:
                    try:
                        raw = gzip.decompress(raw)
                    except Exception:
                        pass
                return raw
        except http.client.IncompleteRead as e:
            return bytes(e.partial or b"")
        except Exception:
            return b""

    # ---------- 站点接口 ----------
    def _prime(self):
        """listing 接口要求先有首页会话 Cookie, 否则返回 null。"""
        if self._primed:
            return
        res = self._fetch(self.site_url + "/", retry=1)
        if res.get("success"):
            self._primed = True

    def _api(self, params):
        for attempt in range(2):
            self._prime()
            qs = urllib.parse.urlencode(params)
            url = "%s/tools/listing_v3.php?%s" % (self.site_url, qs)
            res = self._fetch(url, referer=self.site_url + "/", xhr=True)
            if res.get("success"):
                try:
                    data = json.loads(res.get("html") or "")
                except Exception:
                    data = None
                if isinstance(data, dict) and data.get("status") == "success":
                    return data
            # 返回 null 多为会话失效: 丢弃已刷标记, 重新拿 Cookie 再试一次
            self._primed = False
        return None

    def _card(self, m):
        username = str(m.get("username") or "").strip()
        if not username:
            return None
        esid = str(m.get("esid") or "").strip()
        name = str(m.get("display_name") or username).strip() or username
        pic = str(m.get("thumb_image") or "").replace("{ext}", "jpg")
        remarks_bits = []
        viewers = m.get("viewers")
        if isinstance(viewers, int):
            remarks_bits.append("%d人观看" % viewers)
        vq = str(m.get("vq") or "")
        if vq:
            remarks_bits.append(vq)
        vod = {
            "vod_id": "%s|%s" % (username, esid),
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": " · ".join(remarks_bits),
        }
        self._model_cache[username.lower()] = m
        return vod

    def _listing(self, params, pg):
        params = dict(params)
        params.setdefault("is_mobile", "1")
        params.setdefault("sorting", "camscore")
        params["offset"] = str((pg - 1) * self.LIMIT)
        params["limit"] = str(self.LIMIT)
        data = self._api(params)
        if not data:
            return [], 0
        cards = []
        seen = set()
        for m in data.get("models") or []:
            card = self._card(m)
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                cards.append(card)
        try:
            total = int(data.get("total_count") or 0)
        except Exception:
            total = 0
        return cards, total

    def _lookup(self, username):
        """按用户名精确查一条模型记录(拿 esid / 封面), 找不到返回 None。"""
        key = (username or "").lower()
        if key in self._model_cache:
            return self._model_cache[key]
        data = self._api({
            "livetab": "female",
            "is_mobile": "1",
            "sorting": "camscore",
            "offset": "0",
            "limit": "36",
            "_online_filter": "0",
            "model_search[display_name][text]": username,
        })
        if data:
            for m in data.get("models") or []:
                self._model_cache[str(m.get("username") or "").lower()] = m
                if str(m.get("username") or "").lower() == key:
                    return m
        return self._model_cache.get(key)

    def _stream_candidates(self, username, esid):
        # esid 实测两种形态: "live-edge-us70"(带地区) 与 "live-edge4"(旧编号)。
        # 主机规则(与站内 JS 一致): mobile-edge<后缀>.bcvcdn.com, 即 esid 把
        # "live-" 换成 "mobile-"; esid 原样作主机是第二候选, 两者均实测可播。
        esid = str(esid or "").strip()
        if not esid:
            return []
        hosts = []
        if esid.startswith("live-"):
            hosts.append("mobile-" + esid[len("live-"):])
        hosts.append(esid)
        urls = []
        for h in hosts:
            u = "https://%s.bcvcdn.com/hls/stream_%s/playlist.m3u8" % (h, username)
            if u not in urls:
                urls.append(u)
        return urls

    def _probe_media(self, url):
        """普通 GET 探活: m3u8 必须含 #EXTM3U 才算可播(禁用 HEAD/Range)。"""
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.site_url + "/",
            })
            with self.opener.open(req, timeout=10) as resp:
                raw = resp.read(4096)
            return b"#EXTM3U" in raw
        except Exception:
            return False

    # ---------- 壳接口 ----------
    def init(self, extend=""):
        cfg = {}
        if extend:
            try:
                cfg = json.loads(extend) if isinstance(extend, str) else dict(extend)
            except Exception:
                cfg = {}
        if isinstance(cfg, dict):
            host = cfg.get("host") or cfg.get("site_url")
            if host:
                self.site_url = str(host).rstrip("/")
                self._primed = False
            if cfg.get("cookie"):
                self.headers["Cookie"] = str(cfg["cookie"])
            extra = cfg.get("headers")
            if isinstance(extra, dict):
                for k, v in extra.items():
                    self.headers[str(k)] = str(v)
        return True

    def getName(self):
        return "GoXXXCams"

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name in self.TABS]
        classes += [{"type_id": "cat:" + code, "type_name": name} for code, name in self.CATS]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        cards, _ = self._listing({"livetab": "female"}, 1)
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        tid = str(tid or "tab:female")
        if tid.startswith("cat:"):
            params = {"livetab": "female", "category": tid[4:]}
        elif tid.startswith("tab:"):
            params = {"livetab": tid[4:]}
        else:
            params = {"livetab": "female"}
        cards, total = self._listing(params, pg)
        if total > 0:
            pagecount = int(math.ceil(total / float(self.LIMIT)))
        else:
            pagecount = pg + 1 if len(cards) >= self.LIMIT else pg
        return {
            "list": cards,
            "page": pg,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": total,
        }

    def detailContent(self, ids):
        raw = str(ids[0]).strip() if ids else ""
        if not raw:
            return {"list": []}
        if "|" in raw:
            username, esid = raw.split("|", 1)
        else:
            username, esid = raw, ""
        username = username.strip()
        pic = ""
        name = username
        if username:
            m = self._lookup(username)
            if m:
                esid = esid or str(m.get("esid") or "")
                pic = str(m.get("thumb_image") or "").replace("{ext}", "jpg")
                name = str(m.get("display_name") or username)
        vod = {
            "vod_id": "%s|%s" % (username, esid),
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": "直播中",
            "vod_content": "主播 %s 正在直播, 点播即进直播间(HLS)。" % username,
            "vod_play_from": "直播",
            "vod_play_url": "直播间$%s|%s" % (username, esid),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        raw = str(id or "").strip()
        header = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": self.site_url + "/",
        }
        if raw.startswith("http") and self.isVideoFormat(raw):
            return {"parse": 0, "url": raw, "header": header}
        if "|" in raw:
            username, esid = raw.split("|", 1)
        else:
            username, esid = raw, ""
        username = username.strip()
        if username and not esid:
            m = self._lookup(username)
            if m:
                esid = str(m.get("esid") or "")
        for url in self._stream_candidates(username, esid):
            if self._probe_media(url):
                return {"parse": 0, "url": url, "header": header}
        # 探活不过(主播已下线或边缘拒绝): 回退房间页让壳嗅探
        return {"parse": 1, "url": "%s/%s" % (self.site_url, username), "header": header}

    def searchContent(self, key, quick, pg="1"):  # 仅 female 标签池本地搜索，非全站搜索
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        key = str(key or "").strip()
        if not key:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 0, "total": 0}
        cards, total = self._listing({
            "livetab": "female",
            "_online_filter": "0",
            "model_search[display_name][text]": key,
        }, pg)
        if total > 0:
            pagecount = int(math.ceil(total / float(self.LIMIT)))
        else:
            pagecount = pg + 1 if len(cards) >= self.LIMIT else pg
        return {
            "list": cards,
            "page": pg,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": total,
        }

    def localProxy(self, params):
        # 本站封面为 i.bgicdn.com 直链 jpg, 无需代理; 保留 pic 透传(3 段返回)
        try:
            if isinstance(params, dict) and params.get("type") == "pic":
                url = params.get("url", "")
                if url:
                    raw = self._fetch_bytes(url, timeout=15, referer=self.site_url + "/")
                    if raw[:2] == b"\xff\xd8":
                        return [200, "image/jpeg", raw]
                    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
                        return [200, "image/webp", raw]
                    if raw[:4] == b"\x89PNG":
                        return [200, "image/png", raw]
        except Exception:
            pass
        return [200, "text/plain; charset=utf-8", b""]

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4") or ".mp4?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass
