# 夜场微影院 TVBox 爬虫 [v4-1222]（OK 规范）
# 站点 ow63.com（301 跳当前域名 txv593.com，域名会轮换，运行时
# 跟随 ow63.com 跳转发现当前 host 并缓存）。页面为加密壳：
# 真实 HTML 经 ?_sc=1 二进制下发（头: flag/k/n/title + XOR 流
# + deflate-raw 或自研 LZ），本爬虫内嵌解码。零配置。
# 分类与原站对齐：导航 国产/短视频/AI短剧/日本/女优一览/
# 公开片单 + 日本子频道 最近更新/中文字幕/本周热门/无码流出/
# 标签 + 国产分类 17 项（browse）。子分类走 filter。
# 门控实测：封面是 cache.* 套壳地址（base64 原图 + auth_key），
# 本机 okhttp 200 但真机没图（套壳域名/UA 门控/后缀均可疑），
# v2 封面默认走 localProxy 回源（浏览器 UA，失败解码原图兜底），
# ext {"pic":"direct"} 可切回直链。播放带浏览器 UA + Referer。
# v3 真机五分类没图：标签/公开片单封面原为空，补作品首图；
# 无码流出/女优/伦理三级代理单张约 1.5s 且无重试，改为套壳与
# 原图竞速 + 重试 + 进程内字节缓存 + 连接复用。
# v4 用户真机确认有图并要求封面改回直连不用代理：默认下发套壳
# 直链原样（实测 okhttp/Dalvik/浏览器 UA 全分类 200 真图；解码
# 原图 fourhoi.com 全 UA 403，不能用原图直连；UA 后缀宿主若不
# 剥离反而 403，不加）。代理改 ext {"pic":"proxy"} 可选，
# 标签/片单补图与伦理三级坏图占位逻辑保留。
import base64
import html as htmlmod
import json
import re
import struct
import time
import urllib.parse
import zlib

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

VERSION = "v4-1222"
ENTRY = "https://ow63.com"
FALLBACK_HOST = "https://txv593.com"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
TIMEOUT = 15

BROWSE = [
    ("guochan-zipai", "国产自拍", "552583f94e86fc8c7815"),
    ("guochan-chuanmei", "国产传媒", "e562288d617edd3e7d21"),
    ("wanghong-zhubo", "网红主播", "314ce8ff5a55ccff0ce7"),
    ("tanhua-yuepao", "探花约炮", "a83112ed40d3fa11e945"),
    ("wangbao-heiliao", "网曝黑料", "a0c26b75d11bd30445c0"),
    ("luanlun-jinji", "乱伦禁忌", "2763d523921d7bef21ad"),
    ("zhifu-siwa", "制服丝袜", "c2650d8082b6b1aa4f85"),
    ("renqi-shunv", "人妻熟女", "f3bb009e717f23a35f1f"),
    ("shaonv-xuesheng", "少女学生", "d9cf9bc7ad24a9e40cb4"),
    ("zhongwen-zimu", "中文字幕", "77b9cb4de17c3107ed6e"),
    ("riben-youma", "日本有码", "1c56d9d19f2366c4170e"),
    ("riben-wuma", "日本无码", "eb61ee7ac602d8ab4adc"),
    ("riben-nvyou", "日本女优", "23d6837d2f1d602faa2e"),
    ("oumei", "欧美", "c3fac01e64b2223bf906"),
    ("lunli-sanji", "伦理三级", "8ba44a349fe964cdf80c"),
    ("dongman", "动漫", "546155064277069557a5"),
    ("tese-zhuanti", "特色专题", "430bfc1bb870321f88b6"),
]
DSP_SUBS = [
    ("", "全部"), ("ab721c8721885fac31943", "网红达人"),
    ("0d2c13e30290b69255a34", "素人自拍"),
    ("aac32979c01649f148822", "高燃混剪"),
    ("14ed627773fcf497b70437638", "ai短视频"),
    ("1c80126223e60320284a5", "明星大瓜"),
    ("44dec2f6be5efec9828a6", "反差系列"),
    ("ee658b36f751633e6fd27", "原创自拍"),
]
AID_SUBS = [
    ("", "全部"), ("9c0e72a9ecce89c6a7afduanju", "AI成人短剧"),
    ("de25bfba4edd101cdcedmanju", "AI成人漫剧"),
    ("2a30c4d1e82b51370325shipin", "AI成人视频"),
]
AID_TAGS = ["", "都市", "高颜值", "剧情", "现代", "女神", "熟女",
            "男同", "大男主", "乱伦", "校园", "家庭日常", "异国情缘",
            "东方仙侠", "玄幻", "古装权谋", "古代", "女仆", "古装武侠",
            "奇幻故事"]


def _xor(b, k):
    b = bytearray(b)
    for i in range(len(b)):
        k ^= (k << 13) & 0xffffffff
        k &= 0xffffffff
        k ^= k >> 17
        k ^= (k << 5) & 0xffffffff
        k &= 0xffffffff
        b[i] ^= (k >> 16) & 255
    return bytes(b)


def _lz(b, n):
    o = bytearray(n)
    p = q = 0
    while p < len(b):
        f = b[p]
        p += 1
        for _ in range(8):
            if p >= len(b):
                break
            if f & 1:
                x, y = b[p], b[p + 1]
                p += 2
                d = ((x << 6) | (y >> 2)) + 1
                ln = (y & 3) + 3
                if ln == 6:
                    ln += b[p]
                    p += 1
                for r in range(q - d, q - d + ln):
                    o[q] = o[r]
                    q += 1
            else:
                o[q] = b[p]
                q += 1
                p += 1
            f >>= 1
    return bytes(o[:q])


def _clean(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    return re.sub(r"\s+", " ", htmlmod.unescape(t)).strip()


class Spider(BaseSpider):
    def __init__(self):
        self.host = ""
        self.ext_host = ""
        self.pic_mode = "direct"
        self._cache = {}
        self._img_cache = {}
        self._tag_pic_cache = {}
        self._session = requests.Session() if requests is not None else None

    def getName(self):
        return "夜场微影院"

    def init(self, extend=""):
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend.strip().startswith("{") else {}
            self.ext_host = (ext.get("host") or "").rstrip("/")
            if ext.get("pic") in ("direct", "proxy"):
                self.pic_mode = ext["pic"]
        except Exception:
            pass

    # ---------- 网络 ----------
    def _get_raw(self, url, timeout=TIMEOUT):
        if requests is not None:
            r = requests.get(url, headers={"User-Agent": UA},
                             timeout=timeout, verify=False)
            return r.status_code, r.content, r.url
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), resp.geturl()

    def _discover(self):
        if self.ext_host:
            self.host = self.ext_host
            return self.host
        if self.host:
            return self.host
        try:
            _, _, final = self._get_raw(ENTRY + "/", timeout=10)
            p = urllib.parse.urlparse(final)
            if p.netloc:
                self.host = "%s://%s" % (p.scheme, p.netloc)
                return self.host
        except Exception:
            pass
        self.host = FALLBACK_HOST
        return self.host

    def _page(self, path):
        """取真实 HTML（解加密壳），失败换 host 重试一次。"""
        for attempt in range(2):
            host = self._discover()
            sep = "&" if "?" in path else "?"
            try:
                code, body, _ = self._get_raw(host + path + sep + "_sc=1")
            except Exception:
                code, body = 0, b""
            if code == 200 and len(body) > 11 and body[:1] != b"{":
                try:
                    flag = body[0]
                    k, n = struct.unpack(">II", body[1:9])
                    tl = struct.unpack(">H", body[9:11])[0]
                    c = _xor(body[11 + tl:], k)
                    if flag == 76:  # L
                        return _lz(c, n).decode("utf-8", "ignore")
                    return zlib.decompress(c, -15).decode("utf-8", "ignore")
                except Exception:
                    pass
            if attempt == 0:
                self.host = "" if host != FALLBACK_HOST else ENTRY
                if self.host == ENTRY:
                    self.host = FALLBACK_HOST
                    break
        return ""

    # ---------- 卡片解析 ----------
    def _cards(self, page_html):
        h = re.sub(r'<script type="application/ld\+json">.*?</script>',
                   "", page_html, flags=re.S)
        out, seen = [], set()
        pat = re.compile(
            r'<a\b[^>]*href="(/screen/([A-Za-z0-9\-]+)|'
            r'/duanshipin/play/([A-Za-z0-9\-]+)|'
            r'/aiduju/play/([A-Za-z0-9\-]+))"[^>]*>(.*?)</a>', re.S)
        for m in pat.finditer(h):
            if m.group(2):
                vid = "screen:" + m.group(2)
            elif m.group(3):
                vid = "dsp:" + m.group(3)
            else:
                vid = "aid:" + m.group(4)
            if vid in seen:
                continue
            inner = m.group(5)
            img = re.search(r'<img[^>]+src="([^"]+)"', inner)
            pic = htmlmod.unescape(img.group(1)) if img else ""
            pic = self._pic(pic)
            title_m = re.search(r'title="([^"]+)"', m.group(0)[:400])
            alt_m = re.search(r'alt="([^"]*)"', inner)
            strong = re.search(r"<strong[^>]*>(.*?)</strong>", inner, re.S)
            name = ""
            for cand in (title_m, alt_m, strong):
                if cand and _clean(cand.group(1)):
                    name = _clean(cand.group(1))
                    break
            if not name:
                name = _clean(inner)[:60]
            if not name:
                continue
            seen.add(vid)
            dur = re.search(r"(\d{1,2}:\d{2}(?::\d{2})?)", _clean(inner))
            remark = dur.group(1) if dur else ""
            upd = re.search(r"(更新至第\d+集|全\d+集)", _clean(inner))
            if upd:
                remark = upd.group(1)
            out.append({"vod_id": vid, "vod_name": name,
                        "vod_pic": pic, "vod_remarks": remark})
        return out

    def _result(self, cards, pg):
        return {"list": cards, "page": pg,
                "pagecount": pg + 1 if cards else pg,
                "limit": max(len(cards), 1), "total": 999999}


    # ---------- 封面 ----------
    @staticmethod
    def _orig_pic(pic):
        """cache 套壳地址解码出原图 URL，解不出返回空。"""
        m = re.search(r"/base/([A-Za-z0-9+/=]+)\.cache", pic or "")
        if not m:
            return ""
        b = m.group(1)
        try:
            u = base64.b64decode(b + "=" * (-len(b) % 4)).decode()
            return u if u.startswith("http") else ""
        except Exception:
            return ""

    def _pic(self, pic):
        """封面下发形态：默认套壳直链原样下发（不用代理）；
        ext {"pic":"proxy"} 才走 localProxy 回源。解码原图
        fourhoi.com 全 UA 403，不作直连形态。"""
        if not pic:
            return ""
        if pic.startswith("/"):
            pic = self._discover() + pic
        if self.pic_mode != "proxy":
            return pic
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return pic
        sep = "&" if "?" in base else "?"
        return base + sep + "type=img&u=" + urllib.parse.quote(pic, safe="")

    # ---------- 分类 ----------
    def homeContent(self, filter):
        classes = [
            {"type_id": "home", "type_name": "首页推荐"},
            {"type_id": "guochan", "type_name": "国产"},
            {"type_id": "duanshipin", "type_name": "短视频"},
            {"type_id": "aiduju", "type_name": "AI短剧"},
            {"type_id": "jav", "type_name": "日本"},
            {"type_id": "new-release", "type_name": "最近更新"},
            {"type_id": "chinese-subtitle", "type_name": "中文字幕(JAV)"},
            {"type_id": "trending", "type_name": "本周热门"},
            {"type_id": "uncensored-leak", "type_name": "无码流出"},
            {"type_id": "tags", "type_name": "标签"},
            {"type_id": "all_models", "type_name": "女优一览"},
            {"type_id": "playlists", "type_name": "公开片单"},
        ]
        for slug, name, _ in BROWSE:
            classes.append({"type_id": "browse:" + slug, "type_name": name})
        filters = {
            "duanshipin": [{"key": "sub", "name": "子分类", "value": [
                {"n": n, "v": v} for v, n in DSP_SUBS]}],
            "aiduju": [
                {"key": "sub", "name": "子分类", "value": [
                    {"n": n, "v": v} for v, n in AID_SUBS]},
                {"key": "tag", "name": "标签", "value": [
                    {"n": t or "全部", "v": t} for t in AID_TAGS]}],
            "all_models": [{"key": "sort", "name": "排序", "value": [
                {"n": "按作品数量", "v": "videos"},
                {"n": "按出道年份", "v": "debut"}]}],
        }
        order_filter = [{"key": "order", "name": "排序", "value": [
            {"n": "最新", "v": "latest"}, {"n": "热门", "v": "popular"}]}]
        for slug, _, _ in BROWSE:
            filters["browse:" + slug] = order_filter
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        return {"list": self._cards(self._page("/"))[:30]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        ext = extend if isinstance(extend, dict) else {}
        if tid == "home":
            cards = self._cards(self._page("/"))
            return self._result(cards if pg == 1 else [], pg)
        if tid == "guochan":
            cards = self._cards(self._page("/guochan"))
            return self._result(cards if pg == 1 else [], pg)
        if tid == "jav":
            cards = self._cards(self._page("/jav"))
            return self._result(cards if pg == 1 else [], pg)
        if tid == "duanshipin":
            sub = ext.get("sub", "")
            path = ("/duanshipin/category/" + sub) if sub else "/duanshipin"
            if pg > 1:
                path += "?page=%d" % pg
            return self._result(self._cards(self._page(path)), pg)
        if tid == "aiduju":
            sub, tag = ext.get("sub", ""), ext.get("tag", "")
            if tag:
                path = "/aiduju/tag/" + urllib.parse.quote(tag)
            elif sub:
                path = "/aiduju/category/" + sub
            else:
                path = "/aiduju"
            if pg > 1:
                path += "?page=%d" % pg
            return self._result(self._cards(self._page(path)), pg)
        if tid in ("new-release", "chinese-subtitle", "trending",
                   "uncensored-leak"):
            path = "/" + tid + ("/page/%d" % pg if pg > 1 else "")
            return self._result(self._cards(self._page(path)), pg)
        if tid.startswith("browse:"):
            slug = tid[7:]
            bid = next((i for s, _, i in BROWSE if s == slug), "")
            order = ext.get("order", "latest")
            path = "/browse/%s%s" % (bid, slug)
            if pg > 1:
                path += "/page/%d" % pg
            path += "?order=" + order
            cards = self._cards(self._page(path))
            if slug == "lunli-sanji":
                cards = self._fix_bad_pics(cards)
            return self._result(cards, pg)
        if tid == "tags":
            if pg > 1:
                return self._result([], pg)
            h = self._page("/tags")
            cards = []
            for m in re.finditer(
                    r'tag-directory-card[^>]*href="/lookup\?keyword=([^"]+)"'
                    r'.*?tag-directory-name">([^<]+)<'
                    r'.*?tag-directory-count[^>]*>([^<]+)<', h, re.S):
                kw = urllib.parse.unquote(m.group(1))
                cards.append({"vod_id": "tag:" + kw,
                              "vod_name": _clean(m.group(2)),
                              "vod_pic": self._tag_pic_cache.get(kw, ""),
                              "vod_remarks": _clean(m.group(3)) + " 部"})
            # 标签卡原站无封面字段：并发取各标签作品集首图补上，
            # 进程内缓存，失败留空不阻塞列表。
            missing = [c for c in cards if not c["vod_pic"]]
            if missing:
                from concurrent.futures import ThreadPoolExecutor

                def fill(card):
                    kw = card["vod_id"][4:]
                    try:
                        found = self._cards(self._page(
                            "/zh/lookup?keyword=" + urllib.parse.quote(kw)))
                        for f in found:
                            if f["vod_pic"]:
                                card["vod_pic"] = f["vod_pic"]
                                self._tag_pic_cache[kw] = f["vod_pic"]
                                break
                    except Exception:
                        pass
                try:
                    with ThreadPoolExecutor(max_workers=9) as pool:
                        list(pool.map(fill, missing, timeout=25))
                except Exception:
                    pass
            return self._result(cards, pg)
        if tid == "all_models":
            sort = ext.get("sort", "videos")
            path = "/all_models?sort=%s&p=%d" % (sort, pg)
            h = self._page(path)
            cards, seen = [], set()
            for m in re.finditer(
                    r'href="/model\?id=(\d+)&(?:amp;)?name=([^"]+)"[^>]*>'
                    r'(.*?)</a>', h, re.S):
                mid = m.group(1)
                if mid in seen:
                    continue
                seen.add(mid)
                inner = m.group(3)
                img = re.search(r'<img[^>]+src="([^"]+)"', inner)
                name = urllib.parse.unquote(m.group(2))
                small = re.search(r"<small[^>]*>(.*?)</small>", inner, re.S)
                cards.append({
                    "vod_id": "model:%s:%s" % (mid, name),
                    "vod_name": name,
                    "vod_pic": self._pic(htmlmod.unescape(img.group(1))) if img else "",
                    "vod_remarks": _clean(small.group(1)) if small else ""})
            return self._result(cards, pg)
        if tid == "playlists":
            if pg > 1:
                return self._result([], pg)
            return self._result([{
                "vod_id": "playlist-info", "vod_name": "公开片单（会员功能）",
                "vod_pic": self._playlist_pic(),
                "vod_remarks": "原站片单由会员 JS 加载，无服务端数据"}], pg)
        return self._result([], pg)

    def _fix_bad_pics(self, cards):
        """伦理三级源图多为乱码字节（魔数不对，宿主拒显）：
        并发校验，坏图换同分类首张真图，无真图用首页首图。"""
        from concurrent.futures import ThreadPoolExecutor

        def raw_url(card):
            pic = card["vod_pic"]
            if "type=img" in pic:
                q = urllib.parse.parse_qs(urllib.parse.urlparse(pic).query)
                return q.get("u", [""])[0]
            return pic

        def ok(card):
            # 只读头字节验魔数，不整图下载，列表不被校验拖慢。
            url = raw_url(card)
            if not url:
                return False
            if url in self._img_cache:
                return True
            try:
                if self._session is not None:
                    r = self._session.get(url, headers={
                        "User-Agent": UA,
                        "Referer": self._discover() + "/"},
                        timeout=4, verify=False, stream=True)
                    head = next(r.iter_content(64), b"")
                    r.close()
                    return r.status_code == 200 and bool(self._img_type(head))
                res = self._fetch_img(url)
                return isinstance(res, list)
            except Exception:
                return False
        try:
            with ThreadPoolExecutor(max_workers=10) as pool:
                flags = list(pool.map(ok, cards, timeout=30))
        except Exception:
            return cards
        good = next((c["vod_pic"] for c, f in zip(cards, flags) if f), "")
        if not good:
            good = self._playlist_pic()
        if good:
            for c, f in zip(cards, flags):
                if not f:
                    c["vod_pic"] = good
        return cards

    def _playlist_pic(self):
        """公开片单无服务端数据：用首页首图作占位封面，缓存复用。"""
        pic = self._cache.get("playlist_pic", "")
        if pic:
            return pic
        try:
            for c in self._cards(self._page("/")):
                if c["vod_pic"]:
                    pic = c["vod_pic"]
                    break
        except Exception:
            pic = ""
        if pic:
            self._cache["playlist_pic"] = pic
        return pic

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        kw = urllib.parse.quote(key)
        path = ("/zh/lookup?keyword=" + kw if pg == 1
                else "/lookup/page/%d?keyword=%s" % (pg, kw))
        return self._result(self._cards(self._page(path)), pg)

    # ---------- 详情 ----------
    def _detail_path(self, vid):
        kind, _, rest = vid.partition(":")
        if kind == "screen":
            return "/screen/" + rest
        if kind == "dsp":
            return "/duanshipin/play/" + rest
        if kind == "aid":
            return "/aiduju/play/" + rest
        return ""

    def _collection_detail(self, vid, name, fetch_cards):
        cards = fetch_cards()
        eps = []
        for c in cards[:200]:
            eps.append("%s$%s" % (c["vod_name"].replace("$", " ")
                                   .replace("#", " ")[:40], c["vod_id"]))
        return {"vod_id": vid, "vod_name": name,
                "vod_pic": cards[0]["vod_pic"] if cards else "",
                "vod_remarks": "[%s] 共 %d 部" % (VERSION, len(cards)),
                "vod_play_from": "作品集",
                "vod_play_url": "#".join(eps)}

    def detailContent(self, ids):
        vid = ids[0] if ids else ""
        kind, _, rest = vid.partition(":")
        if vid == "playlist-info":
            return {"list": [{
                "vod_id": vid, "vod_name": "公开片单（会员功能）",
                "vod_pic": self._playlist_pic(),
                "vod_remarks": "[%s]" % VERSION,
                "vod_content": "原站公开片单由会员系统 JS 加载，"
                               "服务端无数据，无法在爬虫内列出。",
                "vod_play_from": "说明", "vod_play_url": "无$none"}]}
        if kind == "tag":
            kw = rest
            def fetch():
                out, seen = [], set()
                for p in range(1, 6):
                    path = ("/zh/lookup?keyword=" + urllib.parse.quote(kw)
                            if p == 1 else "/lookup/page/%d?keyword=%s"
                            % (p, urllib.parse.quote(kw)))
                    cards = self._cards(self._page(path))
                    new = [c for c in cards if c["vod_id"] not in seen]
                    seen.update(c["vod_id"] for c in new)
                    out.extend(new)
                    if not new:
                        break
                return out
            return {"list": [self._collection_detail(vid, "标签：" + kw,
                                                     fetch)]}
        if kind == "model":
            mid, _, name = rest.partition(":")
            def fetch():
                out, seen = [], set()
                for p in range(1, 11):
                    path = "/model?id=%s&name=%s" % (
                        mid, urllib.parse.quote(name))
                    if p > 1:
                        path += "&p=%d" % p
                    cards = self._cards(self._page(path))
                    new = [c for c in cards if c["vod_id"] not in seen]
                    seen.update(c["vod_id"] for c in new)
                    out.extend(new)
                    if not new:
                        break
                return out
            return {"list": [self._collection_detail(vid, name, fetch)]}
        path = self._detail_path(vid)
        if not path:
            return {"list": []}
        h = self._page(path)
        title = ""
        tm = re.search(r"<title>(.*?)</title>", h, re.S)
        if tm:
            title = _clean(tm.group(1)).split("—")[0].strip()
        pic_m = re.search(r'property="og:image" content="([^"]+)"', h) or \
            re.search(r'<img[^>]+src="(https://cache[^"]+)"', h)
        pic = self._pic(htmlmod.unescape(pic_m.group(1))) if pic_m else ""
        if kind == "aid":
            eps = sorted(set(int(x) for x in
                             re.findall(r"\?ep=(\d+)", h)))
            if not eps:
                eps = [1]
            play = "#".join("第%d集$aid:%s:%d" % (e, rest, e) for e in eps)
            return {"list": [{
                "vod_id": vid, "vod_name": title, "vod_pic": pic,
                "vod_remarks": "[%s] 共%d集" % (VERSION, len(eps)),
                "vod_play_from": "直连$$$代理",
                "vod_play_url": play + "$$$" + play}]}
        play_id = vid
        return {"list": [{
            "vod_id": vid, "vod_name": title, "vod_pic": pic,
            "vod_remarks": "[%s]" % VERSION,
            "vod_play_from": "直连$$$代理",
            "vod_play_url": "播放$%s$$$播放$%s" % (play_id, play_id)}]}

    # ---------- 播放 ----------
    def _stream(self, play_id):
        parts = play_id.split(":")
        kind = parts[0]
        if kind == "aid" and len(parts) >= 3:
            path = "/aiduju/play/%s?ep=%s" % (parts[1], parts[2])
        elif kind in ("screen", "dsp", "aid"):
            path = self._detail_path(":".join(parts[:2]))
        else:
            return ""
        h = self._page(path)
        h = htmlmod.unescape(h).replace("\\/", "/").replace("\\u0026", "&")
        if kind == "aid":
            # 全部集地址在 ai-playback-data JSON 的 episodes 数组里，
            # ?ep=N 不改变服务端返回，按下标取集。
            jm = re.search(r'id="ai-playback-data">(.*?)</script>', h, re.S)
            if jm:
                try:
                    eps = json.loads(jm.group(1)).get("episodes") or []
                    idx = int(parts[2]) - 1 if len(parts) >= 3 else 0
                    if 0 <= idx < len(eps):
                        return eps[idx]
                except Exception:
                    pass
        urls = re.findall(r'https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', h)
        urls = [u for u in urls if "cache." not in u.split("/")[2]]
        if not urls:
            urls = re.findall(r'https?://[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', h)
        return urls[0] if urls else ""

    def _proxy_url(self, target):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return target
        return base + "?url=" + urllib.parse.quote(target, safe="")

    def playerContent(self, flag, id, vipFlags):
        url = self._stream(id)
        header = {"User-Agent": UA, "Referer": self._discover() + "/"}
        if not url:
            return {"parse": 0, "url": "", "header": header,
                    "msg": "未取到播放地址（源站可能已下线）"}
        if flag == "代理":
            url = self._proxy_url(url)
        return {"parse": 0, "url": url, "header": header}


    @staticmethod
    def _img_type(body):
        if body[:2] == b"\xff\xd8":
            return "image/jpeg"
        if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            return "image/webp"
        if body[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if body[:3] == b"GIF":
            return "image/gif"
        head = body[:256].lstrip()
        if head.startswith(b"<svg") or (head.startswith(b"<?xml")
                                         and b"<svg" in body[:1024]):
            return "image/svg+xml"
        return ""

    def _fetch_img(self, url):
        try:
            if self._session is not None:
                r = self._session.get(url, headers={
                    "User-Agent": UA,
                    "Referer": self._discover() + "/"},
                    timeout=8, verify=False)
                code, body = r.status_code, r.content
            else:
                code, body, _ = self._get_raw(url, timeout=8)
        except Exception:
            return None
        if code == 200 and self._img_type(body):
            return [200, self._img_type(body), body]
        if code == 200 and body:
            return "bad"  # 源图本身乱码，换候选也一样
        return None

    def _proxy_img(self, target):
        """封面回源：套壳与原图竞速，失败重试一轮，字节进程缓存。"""
        target = urllib.parse.unquote(target or "")
        if not target.startswith("http"):
            return [404, "text/plain", "no img"]
        cached = self._img_cache.get(target)
        if cached:
            return cached
        cands = [target]
        orig = self._orig_pic(target)
        if orig and orig != target:
            cands.append(orig)
        from concurrent.futures import ThreadPoolExecutor, as_completed
        for _ in range(2):
            try:
                with ThreadPoolExecutor(max_workers=len(cands)) as pool:
                    futs = [pool.submit(self._fetch_img, u) for u in cands]
                    for fut in as_completed(futs, timeout=10):
                        res = fut.result()
                        if isinstance(res, list):
                            if len(self._img_cache) > 300:
                                self._img_cache.clear()
                            self._img_cache[target] = res
                            return res
            except Exception:
                pass
        return [502, "text/plain", "img upstream fail"]

    def localProxy(self, param):
        if isinstance(param, dict) and param.get("type") == "img":
            return self._proxy_img(param.get("u", ""))
        target = param.get("url", "") if isinstance(param, dict) else ""
        if not target:
            return [404, "text/plain", "no url"]
        try:
            code, body, _ = self._get_raw(target)
        except Exception:
            return [502, "text/plain", "upstream fail"]
        text = body.decode("utf-8", "ignore")
        if "#EXTM3U" in text:
            lines = []
            for line in text.splitlines():
                s = line.strip()
                if s and not s.startswith("#"):
                    abs_u = urllib.parse.urljoin(target, s)
                    if ".m3u8" in abs_u:
                        line = self._proxy_url(abs_u)
                    else:
                        line = abs_u
                elif 'URI="' in line:
                    line = re.sub(r'URI="([^"]+)"',
                                  lambda m: 'URI="%s"' % urllib.parse.urljoin(
                                      target, m.group(1)), line)
                lines.append(line)
            return [200, "application/vnd.apple.mpegurl",
                    "\n".join(lines)]
        return [code, "application/octet-stream", body]
