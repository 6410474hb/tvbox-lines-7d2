# 一个就够了 TVBox 爬虫 [v1-1221]（OK 规范）
# 由海阔视界小程序「一个就够了」v16 规则转换：站点 ygjgl.one，
# 点播/写真/漫画/电台四类，接口 /api/list、/api/posts、/api/item、
# /api/episodes、/api/post、/api/play、/api/imgcfg、/api/imgmeta。
# 纯 TVBox/OK 规范：base.spider.Spider + requests/urllib +
# getProxyUrl/localProxy，不依赖宿主私有接口。零配置可用；
# ext 可选 {"cookie":"..."} 注入登录态（播放接口无登录返回 401，
# 收费内容只读账号已有权限，不绕过付费墙）。
# /storage/ 封面为 AES-CBC 加密图，经 localProxy 回源解密出图；
# m3u8 相对路径经 localProxy 改写为绝对地址后下发。
import base64
import gzip
import json
import random
import re
import ssl
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl, quote, unquote, urljoin, urlparse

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

VERSION = "v1-1221"
BASE = "https://ygjgl.one"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
TIMEOUT = 12

VIDEO_SORTS = [("pub_desc", "发布日↓"), ("pub_asc", "发布日↑"),
               ("hot_recent", "近期热度"), ("hot_desc", "总热度"),
               ("views_desc", "播放量")]
POST_SORTS = [("new", "最新发布"), ("hot", "排行榜"), ("rand", "随机")]
POST_RANGES = [("all", "全部时间"), ("month", "本月"),
               ("last_month", "上月"), ("year", "今年"),
               ("7d", "最近7天")]
BASE_TAGS = ["国产", "AI短剧", "日本"]

# ---------------- 纯 Python AES-CBC 解密（库优先，零依赖兜底） ----------------

def _build_sbox():
    p = q = 1
    sbox = [0] * 256
    while True:
        p = p ^ ((p << 1) & 0xFF) ^ (0x1B if p & 0x80 else 0)
        q ^= (q << 1) & 0xFF
        q ^= (q << 2) & 0xFF
        q ^= (q << 4) & 0xFF
        q &= 0xFF
        if q & 0x80:
            q ^= 0x09
        x = q
        s = q
        for _ in range(4):
            s = ((s << 1) | (s >> 7)) & 0xFF
            x ^= s
        sbox[p] = (x ^ 0x63) & 0xFF
        if p == 1:
            break
    sbox[0] = 0x63
    return sbox


_SBOX = _build_sbox()
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36,
         0x6C, 0xD8, 0xAB, 0x4D]


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[i * 4:(i + 1) * 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        temp = list(w[i - 1])
        if i % nk == 0:
            temp = [_SBOX[temp[1]], _SBOX[temp[2]], _SBOX[temp[3]],
                    _SBOX[temp[0]]]
            temp[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - nk][j] ^ temp[j] for j in range(4)])
    return w, nr


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ (0x1B if a & 0x80 else 0)) & 0xFF
        b >>= 1
    return r


def _decrypt_block(block, w, nr):
    s = [block[i] ^ w[nr * 4 + i // 4][i % 4] for i in range(16)]
    for rnd in range(nr - 1, 0, -1):
        # InvShiftRows + InvSubBytes
        t = [0] * 16
        for row in range(4):
            for col in range(4):
                t[col * 4 + row] = _INV_SBOX[s[((col - row) % 4) * 4 + row]]
        s = [t[i] ^ w[rnd * 4 + i // 4][i % 4] for i in range(16)]
        # InvMixColumns
        out = [0] * 16
        for col in range(4):
            a = s[col * 4:col * 4 + 4]
            out[col * 4 + 0] = (_gmul(a[0], 14) ^ _gmul(a[1], 11) ^
                                _gmul(a[2], 13) ^ _gmul(a[3], 9))
            out[col * 4 + 1] = (_gmul(a[0], 9) ^ _gmul(a[1], 14) ^
                                _gmul(a[2], 11) ^ _gmul(a[3], 13))
            out[col * 4 + 2] = (_gmul(a[0], 13) ^ _gmul(a[1], 9) ^
                                _gmul(a[2], 14) ^ _gmul(a[3], 11))
            out[col * 4 + 3] = (_gmul(a[0], 11) ^ _gmul(a[1], 13) ^
                                _gmul(a[2], 9) ^ _gmul(a[3], 14))
        s = out
    t = [0] * 16
    for row in range(4):
        for col in range(4):
            t[col * 4 + row] = _INV_SBOX[s[((col - row) % 4) * 4 + row]]
    return bytes(t[i] ^ w[i // 4][i % 4] for i in range(16))


def _aes_cbc_decrypt(key, iv, data):
    try:
        from Crypto.Cipher import AES
        return AES.new(key, AES.MODE_CBC, iv).decrypt(data)
    except Exception:
        pass
    try:
        from cryptography.hazmat.primitives.ciphers import (
            Cipher, algorithms, modes)
        dec = Cipher(algorithms.AES(key), modes.CBC(iv)).decryptor()
        return dec.update(data) + dec.finalize()
    except Exception:
        pass
    w, nr = _expand_key(key)
    out = bytearray()
    prev = iv
    for off in range(0, len(data) - 15, 16):
        block = data[off:off + 16]
        plain = _decrypt_block(block, w, nr)
        out.extend(plain[i] ^ prev[i] for i in range(16))
        prev = block
    return bytes(out)


def _is_image(data):
    return (data[:2] == b"\xff\xd8" or data[:4] == b"\x89PNG" or
            data[:3] == b"GIF" or data[:4] == b"RIFF" or
            data[:2] == b"BM")


def _image_type(data, fallback="image/jpeg"):
    if data[:2] == b"\xff\xd8":
        return "image/jpeg"
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:3] == b"GIF":
        return "image/gif"
    if data[:4] == b"RIFF":
        return "image/webp"
    if data[:2] == b"BM":
        return "image/bmp"
    return fallback


class Spider(BaseSpider):
    def __init__(self):
        self.cookie = ""
        self.base = BASE
        self._imgcfg = None
        self._imgcfg_at = 0
        self._playlists = {}

    # ---------------- 基础 ----------------

    def getName(self):
        return "一个就够了"

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif extend:
            try:
                cfg = json.loads(str(extend))
            except Exception:
                cfg = {}
        if isinstance(cfg, dict):
            self.cookie = str(cfg.get("cookie") or "")
            if cfg.get("base"):
                self.base = str(cfg["base"]).rstrip("/")
        return None

    def _headers(self, play=False, cookie=True):
        h = {"User-Agent": UA, "Referer": self.base + "/"}
        if play:
            h["Origin"] = self.base
        if cookie and self.cookie:
            h["Cookie"] = self.cookie
        return h

    def _raw(self, url, headers=None, timeout=TIMEOUT):
        headers = dict(headers or self._headers())
        if requests is not None:
            try:
                r = requests.get(url, headers=headers, timeout=timeout,
                                 verify=False)
                return r.status_code, {k.lower(): v for k, v in
                                       r.headers.items()}, r.content
            except Exception:
                pass
        req = urllib.request.Request(url, headers=headers)
        ctx = ssl._create_unverified_context()
        try:
            with urllib.request.urlopen(req, timeout=timeout,
                                        context=ctx) as resp:
                body = resp.read()
                hd = {k.lower(): v for k, v in resp.headers.items()}
                if "gzip" in (hd.get("content-encoding") or "") and \
                        body[:2] == b"\x1f\x8b":
                    body = gzip.decompress(body)
                return resp.status, hd, body
        except urllib.error.HTTPError as e:
            return e.code, {}, e.read() or b""

    def _json(self, path):
        url = path if path.startswith("http") else self.base + path
        try:
            code, _, body = self._raw(url)
            try:
                return code, json.loads(body.decode("utf-8", "ignore"))
            except Exception:
                return code, None
        except Exception:
            return 0, None

    def _abs(self, p):
        p = str(p or "").replace("\\/", "/").replace("&amp;", "&").strip()
        if not p:
            return ""
        if p.startswith("//"):
            return "https:" + p
        if p.startswith("http"):
            return p
        if not p.startswith("/"):
            p = "/" + p
        return self.base + p

    def _proxy_url(self, params):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return ""
        base = str(base)
        sep = "" if base.endswith(("?", "&")) else (
            "&" if "?" in base else "?")
        query = "&".join("%s=%s" % (quote(str(k), safe=""),
                                    quote(str(v), safe=""))
                         for k, v in params.items())
        return base + sep + query

    # ---------------- 封面 ----------------

    def _img_cfg(self, force=False):
        if not force and self._imgcfg and time.time() - self._imgcfg_at < 600:
            return self._imgcfg
        code, j = self._json("/api/imgcfg")
        if j and j.get("k") and j.get("iv") and j.get("h"):
            hosts = []
            for h in j["h"]:
                h = str(h).rstrip("/")
                hosts.append(h if h.startswith("http") else "https://" + h)
            self._imgcfg = {
                "hosts": hosts,
                "key": bytes.fromhex(str(j["k"])[::-1]),
                "iv": bytes.fromhex(str(j["iv"])[::-1]),
            }
            self._imgcfg_at = time.time()
            return self._imgcfg
        return self._imgcfg

    def _pic(self, u):
        u = str(u or "").replace("\\/", "/").replace("&amp;", "&").strip()
        if not u or u.startswith("data:"):
            return ""
        si = u.find("/storage/")
        if si >= 0:
            rel = u[si:]
            proxy = self._proxy_url({"type": "img", "u": rel})
            if proxy:
                return proxy
            cfg = self._img_cfg()
            if cfg and cfg["hosts"]:
                return cfg["hosts"][0] + rel
            return self._abs(rel)
        url = self._abs(u)
        if "@Referer=" in url or "@headers=" in url:
            return url
        return url + "@Referer=" + self.base + "/"

    def _v_cover(self, v):
        ct = (v or {}).get("ct") or (v or {}).get("cs") or \
            (v or {}).get("cover") or ""
        if ct and not str(ct).startswith("data:"):
            return self._pic(ct)
        if v and v.get("id"):
            return self._pic("/img/%s/cover?w=480" % v["id"])
        return ""

    def _p_cover(self, it):
        ct = (it or {}).get("ct") or (it or {}).get("cs") or \
            (it or {}).get("cover") or ""
        if ct and not str(ct).startswith("data:"):
            return self._pic(ct)
        if it and it.get("id"):
            return self._pic("/imgp/%s/cover" % it["id"])
        return ""

    # ---------------- 列表 ----------------

    def _v_cards(self, items):
        out = []
        for v in items or []:
            badge = "免费 " if (v.get("is_free") or
                                (not v.get("is_paid") and
                                 not (v.get("coin") or 0))) else "VIP "
            meta = [str(x) for x in (v.get("actor"), v.get("size"),
                    str(v.get("published") or "")[:10], v.get("duration"))
                    if x]
            out.append({
                "vod_id": "video:%s" % v.get("id"),
                "vod_name": str(v.get("title") or "")[:90],
                "vod_pic": self._v_cover(v),
                "vod_remarks": badge + " ".join(meta),
            })
        return out

    def _p_cards(self, items, fallback):
        out = []
        for it in items or []:
            kind = it.get("kind") or fallback or "image"
            if kind == "audio":
                tag = "电台"
            elif kind == "manga":
                tag = "%s页" % (it.get("image_count") or 0)
            else:
                tag = "%s张" % (it.get("image_count") or 0)
            tags = it.get("tags") or []
            if isinstance(tags, list):
                tags = " ".join(str(t) for t in tags[:2])
            meta = [str(x) for x in (it.get("published"),
                    ("👁%s" % it["views"]) if it.get("views") else "",
                    tags) if x]
            out.append({
                "vod_id": "%s:%s" % (kind, it.get("id")),
                "vod_name": str(it.get("title") or "")[:90],
                "vod_pic": self._p_cover(it),
                "vod_remarks": tag + " " + " ".join(meta),
            })
        return out

    def _list_videos(self, page, q="", sort="pub_desc", tag="", free=False):
        params = {"q": q, "sort": sort, "page": page, "size": 40,
                  "tag": tag}
        if free:
            params["free"] = 1
        qs = "&".join("%s=%s" % (k, quote(str(v), safe=""))
                      for k, v in params.items() if v not in ("", None))
        code, j = self._json("/api/list?" + qs)
        if not j or j.get("items") is None:
            return None
        return self._v_cards(j["items"])

    def _list_posts(self, page, kind="image", q="", sort="new",
                    range_="all", tag=""):
        params = {"kind": kind, "page": page, "size": 24, "q": q,
                  "tag": tag, "range": range_, "sort": sort}
        qs = "&".join("%s=%s" % (k, quote(str(v), safe=""))
                      for k, v in params.items() if v not in ("", None))
        code, j = self._json("/api/posts?" + qs)
        if not j or j.get("items") is None:
            return None
        return self._p_cards(j["items"], kind)

    def _video_tags(self):
        tags = list(BASE_TAGS)
        code, j = self._json("/api/regions")
        items = j if isinstance(j, list) else ((j or {}).get("items") or [])
        for x in items:
            if isinstance(x, dict) and x.get("tag") and not x.get("href") \
                    and x["tag"] not in tags:
                tags.append(x["tag"])
        return tags

    # ---------------- TVBox 接口 ----------------

    def homeContent(self, filter):
        classes = [
            {"type_id": "video", "type_name": "首页/点播"},
            {"type_id": "image", "type_name": "写真"},
            {"type_id": "manga", "type_name": "漫画"},
            {"type_id": "audio", "type_name": "电台"},
        ]
        filters = {}
        if filter:
            tag_values = [{"n": "全部", "v": ""}] + \
                [{"n": t, "v": t} for t in self._video_tags()]
            filters["video"] = [
                {"key": "tag", "name": "标签", "value": tag_values},
                {"key": "free", "name": "范围", "value": [
                    {"n": "全部", "v": ""}, {"n": "免费区", "v": "1"}]},
                {"key": "sort", "name": "排序", "value": [
                    {"n": n, "v": v} for v, n in VIDEO_SORTS]},
            ]
            post_filters = [
                {"key": "sort", "name": "排序", "value": [
                    {"n": n, "v": v} for v, n in POST_SORTS]},
                {"key": "range", "name": "时间", "value": [
                    {"n": n, "v": v} for v, n in POST_RANGES]},
            ]
            for tid in ("image", "manga", "audio"):
                filters[tid] = post_filters
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        cards = self._list_videos(1) or []
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend if isinstance(extend, dict) else {}
        page = int(pg or 1)
        if tid == "video":
            cards = self._list_videos(
                page, sort=extend.get("sort") or "pub_desc",
                tag=extend.get("tag") or "",
                free=str(extend.get("free") or "") == "1")
        else:
            cards = self._list_posts(
                page, kind=tid, sort=extend.get("sort") or "new",
                range_=extend.get("range") or "all")
        cards = cards or []
        return {"list": cards, "page": page,
                "pagecount": page + (1 if cards else 0),
                "limit": len(cards), "total": 9999}

    def searchContent(self, key, quick, pg="1"):
        page = int(pg or 1)
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": page}
        jobs = {
            "video": lambda: self._list_videos(page, q=kw),
            "image": lambda: self._list_posts(page, "image", q=kw),
            "manga": lambda: self._list_posts(page, "manga", q=kw),
            "audio": lambda: self._list_posts(page, "audio", q=kw),
        }
        results = {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(fn): name for name, fn in jobs.items()}
            for fut, name in list(futures.items()):
                try:
                    results[name] = fut.result(timeout=14) or []
                except Exception:
                    results[name] = []
        cards = []
        for name in ("video", "image", "manga", "audio"):
            cards.extend(results.get(name) or [])
        return {"list": cards, "page": page}

    def detailContent(self, ids):
        vid = str(ids[0] if isinstance(ids, (list, tuple)) else ids)
        kind, _, raw_id = vid.partition(":")
        if not raw_id:
            kind, raw_id = "video", vid
        if kind == "video":
            vod = self._detail_video(raw_id)
        elif kind == "audio":
            vod = self._detail_audio(raw_id)
        else:
            vod = self._detail_post(raw_id, kind)
        return {"list": [vod] if vod else []}

    def _detail_video(self, raw_id):
        code, v = self._json("/api/item?id=" + quote(raw_id, safe=""))
        v = v if isinstance(v, dict) else {}
        meta = [x for x in (
            ("演员：" + str(v["actor"])) if v.get("actor") else "",
            str(v.get("published") or "")[:10], v.get("duration"),
            v.get("size")) if x]
        content = " ".join(str(x) for x in meta)
        if v.get("is_paid"):
            content += (" 本片为收费内容（%s 金币，会员期内免费），"
                        "只读账号已有权限，不会自动扣金币。"
                        % (v.get("price") if v.get("price") is not None
                           else "?"))
        if not self.cookie:
            content += " 未注入登录 cookie，播放接口将返回需登录。"
        episodes = []
        code, ep = self._json("/api/episodes?id=" + quote(raw_id, safe=""))
        eps = (ep or {}).get("eps") or []
        if ep and ep.get("ok") and len(eps) >= 2:
            for i, e in enumerate(eps):
                no = (e or {}).get("ep") or (e or {}).get("n") or \
                    (e or {}).get("no") or (i + 1)
                name = (e or {}).get("title") or (e or {}).get("name") or \
                    ("第%s集" % no)
                name = str(name).replace("$", " ").replace("#", " ")
                episodes.append("%s$video:%s:%s" % (name, raw_id, no))
        else:
            episodes.append("播放$video:%s" % raw_id)
        return {
            "vod_id": "video:%s" % raw_id,
            "vod_name": v.get("title") or raw_id,
            "vod_pic": self._v_cover(v) if v else
                       self._pic("/img/%s/cover?w=480" % raw_id),
            "vod_remarks": "[%s] %s" % (
                VERSION, "免费" if (v.get("is_free") or
                                     (not v.get("is_paid") and
                                      not (v.get("coin") or 0)))
                else "VIP"),
            "vod_actor": v.get("actor") or "",
            "vod_content": content,
            "vod_play_from": "播放",
            "vod_play_url": "#".join(episodes),
        }

    def _detail_post(self, raw_id, kind):
        code, j = self._json("/api/post?id=" + quote(raw_id, safe=""))
        post = (j or {}).get("post") or {}
        ims = post.get("ims") or post.get("images") or []
        episodes = []
        if ims:
            for i, p in enumerate(ims):
                raw = p if isinstance(p, str) else \
                    ((p or {}).get("u") or (p or {}).get("url") or "")
                if raw:
                    episodes.append("第%s张$%s" % (
                        i + 1, quote(self._pic(raw), safe="")))
        else:
            total = int(post.get("image_count") or 0)
            for n in range(1, total + 1):
                episodes.append("第%s张$%s" % (
                    n, quote(self._pic("/imgp/%s/%s" % (raw_id, n)),
                             safe="")))
        return {
            "vod_id": "%s:%s" % (kind, raw_id),
            "vod_name": post.get("title") or raw_id,
            "vod_pic": self._p_cover(post) if post else
                       self._pic("/imgp/%s/cover" % raw_id),
            "vod_remarks": "[%s] 共%s张" % (
                VERSION, post.get("image_count") or len(episodes)),
            "vod_content": post.get("description") or post.get("text") or "",
            "vod_play_from": "图片",
            "vod_play_url": "#".join(episodes),
        }

    def _detail_audio(self, raw_id):
        code, j = self._json("/api/post?id=" + quote(raw_id, safe=""))
        post = (j or {}).get("post") or {}
        episodes = []
        if post.get("audio_url"):
            episodes.append("电台音频$%s" % quote(
                self._abs(post["audio_url"]), safe=""))
        if post.get("audio_hls"):
            episodes.append("电台HLS$%s" % quote(
                self._abs(post["audio_hls"]), safe=""))
        return {
            "vod_id": "audio:%s" % raw_id,
            "vod_name": post.get("title") or raw_id,
            "vod_pic": self._p_cover(post) if post else
                       self._pic("/imgp/%s/cover" % raw_id),
            "vod_remarks": "[%s] 电台" % VERSION,
            "vod_content": post.get("description") or "",
            "vod_play_from": "电台",
            "vod_play_url": "#".join(episodes),
        }

    # ---------------- 播放 ----------------

    def _play_info(self, raw_id, ep=""):
        tk = "a" + format(int(time.time() * 1000), "x") + \
            "".join(random.choice("0123456789abcdefghijklmnopqrstuvwxyz")
                    for _ in range(4))
        params = {"id": raw_id, "token": tk}
        if ep not in ("", None):
            params["ep"] = ep
        qs = "&".join("%s=%s" % (k, quote(str(v), safe=""))
                      for k, v in params.items())
        return self._json("/api/play?" + qs)

    def _rewrite_m3u8(self, text, base_url):
        out = []
        for line in text.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                out.append(re.sub(
                    r'URI="([^"]+)"',
                    lambda m: 'URI="%s"' % urljoin(base_url, m.group(1)),
                    line))
            else:
                out.append(urljoin(base_url, s))
        return "\n".join(out) + "\n"

    def _hls_via_proxy(self, url):
        try:
            code, _, body = self._raw(url, headers=self._headers())
            text = body.decode("utf-8", "ignore")
            if code != 200 or "#EXTM3U" not in text[:200]:
                return ""
        except Exception:
            return ""
        rewritten = self._rewrite_m3u8(text, url)
        token = base64.urlsafe_b64encode(
            url.encode()).decode().rstrip("=")[:32] + \
            str(int(time.time()))
        self._playlists[token] = rewritten
        if len(self._playlists) > 20:
            self._playlists.pop(next(iter(self._playlists)))
        proxy = self._proxy_url({"type": "pl", "t": token})
        return (proxy + "&format=.m3u8") if proxy else ""

    def playerContent(self, flag, id, vipFlags):
        token = unquote(str(id or ""))
        header = self._headers(play=True)
        if token.startswith("http"):
            # 电台音频 / 图片集直链
            return {"parse": 0, "url": token, "header": header}
        parts = token.split(":")
        if not parts or parts[0] != "video" or len(parts) < 2:
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        raw_id = parts[1]
        ep = parts[2] if len(parts) > 2 else ""
        code, r = self._play_info(raw_id, ep)
        if not r:
            return {"parse": 0, "url": "",
                    "msg": "播放接口无响应(HTTP %s)" % code}
        if code == 401 or (not r.get("ok") and
                           (r.get("code") == 401 or
                            r.get("need") == "login")):
            return {"parse": 0, "url": "",
                    "msg": "未登录或 Cookie 已失效：请在 ext 注入 "
                           "{\"cookie\":\"...\"} 后重试"}
        if r.get("kind") in ("locked", "none"):
            return {"parse": 0, "url": "",
                    "msg": r.get("msg") or
                    "本片需要金币解锁或开通会员后才能播放"}
        candidates = []
        if r.get("mp4_url"):
            candidates.append((self._abs(r["mp4_url"]), False))
        main = r.get("url") or r.get("m3u8") or r.get("play_url") or \
            r.get("src") or ((r.get("data") or {}).get("url")) or \
            ((r.get("data") or {}).get("m3u8")) or ""
        if main:
            candidates.append((self._abs(main), True))
            sep = "&" if "?" in main else "?"
            candidates.append((self._abs(main) + sep + "cd=1", False))
        for x in r.get("variants") or []:
            u = (x or {}).get("u") or (x or {}).get("url")
            if u:
                candidates.append((self._abs(u), True))
        for url, with_cookie in candidates:
            hdr = self._headers(play=True, cookie=with_cookie)
            if re.search(r"\.mp4(\?|#|$)", url, re.I):
                return {"parse": 0, "url": url, "header": hdr}
            proxy = self._hls_via_proxy(url)
            if proxy:
                return {"parse": 0, "url": proxy, "header": hdr}
            return {"parse": 0, "url": url, "header": hdr,
                    "format": "application/x-mpegURL"}
        return {"parse": 0, "url": "",
                "msg": "未返回播放地址(%s)" % (r.get("msg") or
                                               r.get("kind") or code)}

    # ---------------- 本地代理 ----------------

    def localProxy(self, param=None):
        params = param
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception:
                params = dict(parse_qsl(params))
        params = params if isinstance(params, dict) else {}

        def one(v):
            if isinstance(v, list):
                v = v[0] if v else ""
            return unquote(str(v or ""))

        ptype = one(params.get("type"))
        if ptype == "pl":
            text = self._playlists.get(one(params.get("t")))
            if text is None:
                return [404, "text/plain; charset=utf-8",
                        "playlist expired", {}]
            return [200, "application/vnd.apple.mpegurl",
                    text.encode("utf-8"),
                    {"Cache-Control": "public, max-age=60"}]
        if ptype == "img":
            rel = one(params.get("u"))
            if "/storage/" not in rel:
                return [403, "text/plain; charset=utf-8",
                        "path not allowed", {}]
            rel = rel[rel.find("/storage/"):]
            cfg = self._img_cfg() or self._img_cfg(force=True)
            if not cfg:
                return [502, "text/plain; charset=utf-8",
                        "imgcfg unavailable", {}]
            last = None
            for host in cfg["hosts"]:
                try:
                    code, _, body = self._raw(
                        host + rel, headers=self._headers())
                except Exception as e:
                    last = str(e)
                    continue
                if code != 200 or not body:
                    last = "http %s" % code
                    continue
                if _is_image(body):
                    return [200, _image_type(body), body,
                            {"Cache-Control": "public, max-age=86400"}]
                try:
                    dec = _aes_cbc_decrypt(cfg["key"], cfg["iv"], body)
                    pad = dec[-1] if dec else 0
                    if 1 <= pad <= 16:
                        dec = dec[:-pad]
                except Exception as e:
                    last = str(e)
                    continue
                if _is_image(dec):
                    return [200, _image_type(dec), dec,
                            {"Cache-Control": "public, max-age=86400"}]
                last = "decrypt not image"
            return [502, "text/plain; charset=utf-8",
                    "image fetch failed: %s" % last, {}]
        return [404, "text/plain; charset=utf-8", "not found", {}]

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|mp3)(\?|#|$)",
                              str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}
