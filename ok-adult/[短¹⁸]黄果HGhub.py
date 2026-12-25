#!/usr/bin/python
# coding=utf-8
# TVBox Python Spider: 黄果短剧
# 来源: https://github.com/bei123/HuangguoNative (iOS 原生客户端源码静态阅读)
# 接口: dx150-edge-v1 加密网关 (P-256 ECDH + HKDF-SHA256 + AES-256-GCM)
# 封面: AES-128-CBC 加密字节, 走 localProxy 解密后返回真图片
# 依赖: requests + pycryptodome(Crypto) 或 cryptography
#       (官方 runtime-python 模组两者都有; ECDH 为纯 Python 实现)
# 未做: 登录/收藏/评论等 user scope 功能; 真机未验证

import base64
import hashlib
import hmac
import json
import os
import threading
import time
import urllib.parse
import urllib.request

try:
    import requests
except Exception:
    requests = None

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        def getProxyUrl(self, *a, **k):
            return ""

REFERER = "https://huangguoai.com/"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
IMG_UA = "HuangguoAndroid/1.0"
RELAYS = [
    "https://relay.2000gallery.art/routes",
    "https://hg-gohome-relay.zhibei66.workers.dev/routes",
]
FALLBACK_HOSTS = [
    "d2prlw64zv3q3a.cloudfront.net",
    "d2f1636icqru0f.cloudfront.net",
    "huangguoai.com",
]
IMG_KEY = b"f5d965df75336270"
IMG_IV = b"97b60394abc2fbe1"
COVER_FALLBACK_BASE = "https://new2.adjykj.com"
COVER_FALLBACK_HOSTS = ["pic.adjykj.com", "new.adjykj.com",
                        "image.adjykj.com", "pic.aluxvl.cn", "huangguoai.com"]
RETIRED = ("mogai", "huanlian")

# ---- P-256 纯 Python ----
_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
_A = _P - 3
_B = 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b
_GX = 0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296
_GY = 0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5
_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551


def _inv(x):
    return pow(x % _P, _P - 2, _P)


def _add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    x1, y1 = p
    x2, y2 = q
    if x1 == x2 and (y1 + y2) % _P == 0:
        return None
    if p == q:
        m = (3 * x1 * x1 + _A) * _inv(2 * y1) % _P
    else:
        m = (y2 - y1) * _inv(x2 - x1) % _P
    x3 = (m * m - x1 - x2) % _P
    return x3, (m * (x1 - x3) - y1) % _P


def _mul(k, point=(_GX, _GY)):
    r = None
    while k:
        if k & 1:
            r = _add(r, point)
        point = _add(point, point)
        k >>= 1
    return r


def _b64url(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64url(s):
    s = str(s).strip()
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _hkdf(ikm, salt, info, length=32):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


# ---- AES (Crypto 优先, cryptography 兜底) ----
def _aes_gcm_encrypt(key, iv, aad, plain):
    try:
        from Crypto.Cipher import AES
        c = AES.new(key, AES.MODE_GCM, nonce=iv)
        c.update(aad)
        ct, tag = c.encrypt_and_digest(plain)
        return ct + tag
    except ImportError:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM(key).encrypt(iv, plain, aad)


def _aes_gcm_decrypt(key, iv, aad, ct_tag):
    try:
        from Crypto.Cipher import AES
        c = AES.new(key, AES.MODE_GCM, nonce=iv)
        c.update(aad)
        return c.decrypt_and_verify(ct_tag[:-16], ct_tag[-16:])
    except ImportError:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        return AESGCM(key).decrypt(iv, ct_tag, aad)


def _aes_cbc_decrypt(data):
    try:
        from Crypto.Cipher import AES
        return AES.new(IMG_KEY, AES.MODE_CBC, IMG_IV).decrypt(data)
    except ImportError:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        d = Cipher(algorithms.AES(IMG_KEY), modes.CBC(IMG_IV)).decryptor()
        return d.update(data) + d.finalize()


def _is_image(b):
    return (b[:3] == b"\xff\xd8\xff" or b[:4] == b"\x89PNG" or
            b[:3] == b"GIF" or (b[:4] == b"RIFF" and b[8:12] == b"WEBP"))


def decrypt_image(raw):
    """对齐 DxCrypto.decryptImageBytesSmart。"""
    if _is_image(raw):
        return raw
    if len(raw) < 16:
        raise ValueError("image too short")
    aligned = len(raw) - len(raw) % 16
    plain = _aes_cbc_decrypt(raw[:aligned])
    # PKCS7 去填充
    if plain:
        pad = plain[-1]
        if 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad:
            cand = plain[:-pad]
            if _is_image(cand):
                return cand
    if _is_image(plain):
        return plain
    raise ValueError("decrypt not image")


class Spider(_BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.name = "黄果短剧"
        self.host = None
        self.host_at = 0
        self.cover_base = COVER_FALLBACK_BASE
        self.cover_hosts = list(COVER_FALLBACK_HOSTS)
        self.sessions = {}
        self.lock = threading.Lock()
        self.visitor_id = os.urandom(16).hex()
        self.session = requests.Session() if requests else None
        self.last_error = ""

    def init(self, extend=""):
        return True

    def getName(self):
        return self.name

    def isVideoFormat(self, url):
        return any(f in str(url).lower()
                   for f in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    # ---------- HTTP ----------
    def _http(self, method, url, body=None, headers=None, timeout=20):
        h = {"User-Agent": UA, "Referer": REFERER,
             "Accept": "application/json"}
        if headers:
            h.update(headers)
        if self.session is not None:
            last = None
            for _ in range(3):
                try:
                    r = self.session.request(method, url, data=body,
                                             headers=h, timeout=timeout)
                    return r.status_code, r.content
                except Exception as e:  # 代理/连接抖动重试
                    last = e
                    time.sleep(0.5)
            raise last
        req = urllib.request.Request(url, data=body, headers=h, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def _get_json(self, url, timeout=10):
        code, raw = self._http("GET", url, timeout=timeout)
        if code != 200:
            raise IOError("http %s %s" % (code, url))
        return json.loads(raw.decode("utf-8", "ignore"))

    # ---------- 线路 ----------
    def _ensure_host(self, force=False):
        if self.host and not force and time.time() - self.host_at < 1800:
            return self.host
        hosts = []
        for relay in RELAYS:
            try:
                data = self._get_json(relay, timeout=8)
                for e in data.get("endpoints") or []:
                    h = str(e).replace("https://", "").replace("http://", "")
                    h = h.split("/")[0].strip().lower()
                    if h and h not in hosts:
                        hosts.append(h)
                if hosts:
                    break
            except Exception as e:
                self.last_error = "relay %s" % e
        for h in FALLBACK_HOSTS:
            if h not in hosts:
                hosts.append(h)
        for h in hosts:
            try:
                cfg = self._get_json("https://%s/api/site/config" % h,
                                     timeout=8)
                if isinstance(cfg, dict) and ("data" in cfg or "status" in cfg):
                    self.host = h
                    self.host_at = time.time()
                    self._apply_cover_config(cfg)
                    self.sessions = {}
                    return h
            except Exception as e:
                self.last_error = "probe %s %s" % (h, e)
        raise IOError("no endpoint available: %s" % self.last_error)

    def _apply_cover_config(self, cfg):
        try:
            webp = (cfg.get("data") or {}).get("webp") or {}
            base = str(webp.get("base") or "").strip().rstrip("/")
            if base.startswith("http"):
                self.cover_base = base
            hosts = [str(x).replace("https://", "").split("/")[0]
                     for x in (webp.get("hosts") or []) if str(x).strip()]
            if hosts:
                self.cover_hosts = hosts
        except Exception:
            pass

    # ---------- 加密网关 ----------
    def _handshake(self, scope):
        host = self._ensure_host()
        d = int.from_bytes(os.urandom(32), "big") % (_N - 1) + 1
        x, y = _mul(d)
        pub = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
        body = json.dumps({"v": 1, "type": "hello",
                           "client_pub": _b64url(pub)}).encode()
        code, raw = self._http(
            "POST", "https://%s/api/%s/request" % (host, scope), body=body,
            headers={"Content-Type": "application/json"})
        if code != 200:
            raise IOError("hello http %s" % code)
        hello = json.loads(raw.decode("utf-8", "ignore"))
        kid, sid = hello["kid"], hello["sid"]
        site = hello.get("site") or "huangguoai.com"
        server_pub = _unb64url(hello["server_pub"])
        salt = _unb64url(hello["salt"])
        if len(server_pub) != 65 or server_pub[0] != 4:
            raise IOError("bad server_pub")
        sx = int.from_bytes(server_pub[1:33], "big")
        sy = int.from_bytes(server_pub[33:65], "big")
        shared = _mul(d, (sx, sy))[0].to_bytes(32, "big")
        info = "dx150-edge-v1\n%s\n%s\n%s\n%s" % (scope, site, kid, sid)
        sess = {
            "kid": kid, "sid": sid, "info": info, "seq": 1,
            "req": _hkdf(shared, salt, (info + "\nreq").encode()),
            "res": _hkdf(shared, salt, (info + "\nres").encode()),
            "expires": int(hello.get("expires_at") or 0),
            "offset": int(hello.get("server_time") or time.time()) - int(time.time()),
        }
        self.sessions[scope] = sess
        return sess

    def _edge(self, scope, method, path, body_json=""):
        with self.lock:
            try:
                return self._edge_once(scope, method, path, body_json)
            except Exception as e:
                msg = str(e)
                if "session_expired" in msg or "replay" in msg:
                    self.sessions.pop(scope, None)
                    return self._edge_once(scope, method, path, body_json)
                # 连接层失败: 换一条线路重握手再试一次
                if any(k in msg for k in ("Connection", "Proxy", "timed out",
                                          "Timeout", "EOF", "reset")):
                    self.host = None
                    self.sessions = {}
                    self._ensure_host(force=True)
                    return self._edge_once(scope, method, path, body_json)
                raise

    def _edge_once(self, scope, method, path, body_json=""):
        sess = self.sessions.get(scope)
        if not sess or sess["expires"] - time.time() <= 5 or sess["seq"] >= 16384:
            sess = self._handshake(scope)
        seq = sess["seq"]
        ts = int(time.time()) + sess["offset"]
        inner = {"request": {
            "method": method.upper(), "path": path,
            "body": base64.b64encode(body_json.encode()).decode() if body_json else "",
            "content_type": "application/json" if body_json else "",
            "visitor_id": self.visitor_id, "channel_code": "",
        }}
        plain = json.dumps(inner, separators=(",", ":")).encode()
        iv = seq.to_bytes(12, "big")
        aad = ("%s\nreq\n%d\n%d" % (sess["info"], seq, ts)).encode()
        ct = _aes_gcm_encrypt(sess["req"], iv, aad, plain)
        host = self._ensure_host()
        body = json.dumps({"v": 1, "type": "call", "kid": sess["kid"],
                           "sid": sess["sid"], "seq": seq, "ts": ts,
                           "ciphertext": _b64url(ct)}).encode()
        code, raw = self._http(
            "POST", "https://%s/api/%s/request" % (host, scope), body=body,
            headers={"Content-Type": "application/json"})
        if code != 200:
            raise IOError("call http %s %s" % (code, raw[:200]))
        resp = json.loads(raw.decode("utf-8", "ignore"))
        if resp.get("type") == "error":
            raise IOError(str(resp.get("error") or "edge error"))
        if (resp.get("kid") != sess["kid"] or resp.get("sid") != sess["sid"]
                or int(resp.get("seq") or 0) != seq
                or int(resp.get("ts") or 0) != ts):
            raise IOError("response mismatch")
        aad = ("%s\nres\n%d\n%d" % (sess["info"], seq, ts)).encode()
        wrapped = json.loads(_aes_gcm_decrypt(
            sess["res"], iv, aad, _unb64url(resp["ciphertext"])).decode())
        sess["seq"] = seq + 1
        status = int(wrapped.get("status") or 0)
        biz = base64.b64decode(wrapped.get("body") or b"").decode(
            "utf-8", "ignore")
        if status != 200:
            raise IOError("inner http %s %s" % (status, biz[:200]))
        return json.loads(biz) if biz else {}

    # ---------- 封面 ----------
    def _cover_url(self, raw):
        s = str(raw or "").strip()
        if not s:
            return ""
        if s.startswith("http://") or s.startswith("https://"):
            return s
        return self.cover_base + (s if s.startswith("/") else "/" + s)

    def _pic(self, raw):
        url = self._cover_url(raw)
        if not url:
            return ""
        try:
            proxy = self.getProxyUrl()
        except Exception:
            proxy = ""
        if proxy:
            e64 = base64.b64encode(url.encode()).decode()
            return "%s&url=%s&type=img" % (proxy, urllib.parse.quote(e64, safe=""))
        # 无 localProxy 的客户端兜底: 原图 + Referer 后缀
        # (字节仍是 AES 加密的, 大概率不出图, 见报告)
        return url + "@Referer=" + REFERER

    def localProxy(self, param):
        try:
            if (param or {}).get("type") != "img":
                return [404, "text/plain", "", {}]
            raw_url = urllib.parse.unquote(str(param.get("url") or ""))
            try:
                url = base64.b64decode(raw_url).decode()
            except Exception:
                url = _unb64url(raw_url).decode()
            if not url.startswith("http"):
                return [404, "text/plain", "", {}]
            candidates = [url]
            parts = urllib.parse.urlparse(url)
            for h in self.cover_hosts:
                cand = urllib.parse.urlunparse(
                    ("https", h, parts.path, "", parts.query, ""))
                if cand not in candidates:
                    candidates.append(cand)
            for cand in candidates[:4]:
                try:
                    code, content = self._http(
                        "GET", cand, timeout=15,
                        headers={"User-Agent": IMG_UA, "Accept": "image/*"})
                    if code != 200 or not content:
                        continue
                    img = decrypt_image(content)
                    ctype = "image/jpeg"
                    if img[:4] == b"\x89PNG":
                        ctype = "image/png"
                    elif img[:4] == b"RIFF":
                        ctype = "image/webp"
                    elif img[:3] == b"GIF":
                        ctype = "image/gif"
                    return [200, ctype, img, {}]
                except Exception as e:
                    self.last_error = "pic %s" % e
            return [404, "text/plain", "", {}]
        except Exception as e:
            self.last_error = "localProxy %s" % e
            return [404, "text/plain", "", {}]

    def proxyPic(self, params):
        return self.localProxy(params)

    # ---------- 数据转换 ----------
    def _card(self, d):
        if not isinstance(d, dict):
            return None
        vid = str(d.get("id") or d.get("video_id") or "")
        if not vid:
            return None
        remarks = []
        if d.get("badge"):
            remarks.append(str(d["badge"]))
        if d.get("score"):
            remarks.append(str(d["score"]))
        if d.get("episode_count"):
            remarks.append("%s集" % d["episode_count"])
        if d.get("is_finished"):
            remarks.append("完结")
        return {
            "vod_id": vid,
            "vod_name": str(d.get("title") or ""),
            "vod_pic": self._pic(d.get("cover")),
            "vod_remarks": " ".join(remarks),
        }

    def _cards(self, items):
        out, seen = [], set()
        for it in items or []:
            c = self._card(it)
            if c and c["vod_id"] not in seen:
                seen.add(c["vod_id"])
                out.append(c)
        return out

    def _page(self, data, pg):
        items = self._cards((data or {}).get("items"))
        pag = (data or {}).get("pagination") or {}
        pages = int(pag.get("pages") or data.get("pages") or 0)
        total = int(pag.get("total") or data.get("total") or len(items))
        if pages <= 1 and total > len(items) and items:
            pages = (total + len(items) - 1) // len(items)
        return {"list": items, "page": int(pg), "pagecount": max(pages, 1),
                "limit": 20, "total": total}

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter=False):
        classes = [{"type_id": "__latest", "type_name": "最新上新"}]
        try:
            raw = self._edge("public", "GET", "/api/site/categories/video")
            for it in (raw.get("data") or {}).get("items") or []:
                route = str(it.get("route") or "")
                name = str(it.get("name") or "")
                if not route or any(r in route.lower() for r in RETIRED):
                    continue
                classes.append({"type_id": route, "type_name": name or route})
        except Exception as e:
            self.last_error = "categories %s" % e
            print("[黄果短剧] 分类失败: %s" % e)
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        try:
            raw = self._edge("dynamic", "GET", "/api/home")
            data = raw.get("data") or {}
            items = []
            items += data.get("featured") or []
            items += data.get("latest") or []
            for sec in data.get("cate_rec") or []:
                if isinstance(sec, dict):
                    items += sec.get("videos") or []
            lst = self._cards(items)
            if lst:
                return {"list": lst}
            raise IOError("home empty")
        except Exception as e:
            self.last_error = "home %s" % e
            print("[黄果短剧] 首页失败, 退最新列表: %s" % e)
            try:
                raw = self._edge("public", "GET", "/api/home/latest?page=1")
                return {"list": self._cards((raw.get("data") or {}).get("items"))}
            except Exception as e2:
                self.last_error = "latest %s" % e2
                return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            if tid == "__latest":
                raw = self._edge("public", "GET",
                                 "/api/home/latest?page=%d" % pg)
            else:
                route = urllib.parse.quote(str(tid), safe="")
                raw = self._edge(
                    "public", "GET",
                    "/api/videos/category/%s?page=%d&size=20" % (route, pg))
            return self._page(raw.get("data") or {}, pg)
        except Exception as e:
            self.last_error = "category %s" % e
            print("[黄果短剧] 分类列表失败 %s p%s: %s" % (tid, pg, e))
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": 20, "total": 0}

    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        try:
            raw = self._edge("dynamic", "GET",
                             "/api/videos/%s" % urllib.parse.quote(vid, safe=""))
            d = raw.get("data") or {}
            eps = []
            for e in d.get("episodes") or []:
                if not isinstance(e, dict):
                    continue
                num = int(e.get("ep_num") or 0)
                if num <= 0:
                    continue
                locked = int(e.get("status") or 0) != 1
                # 集标题常是长简介, 统一用集号
                name = "第%d集" % num
                if locked:
                    name += "(锁定)"
                eps.append("%s$%s_%d" % (name.replace("$", " ").replace("#", " "),
                                         vid, num))
            if not eps:
                count = int(d.get("episode_count") or 1)
                eps = ["第%d集$%s_%d" % (i, vid, i)
                       for i in range(1, count + 1)]
            tags = d.get("tags") or []
            author = d.get("author") or {}
            vod = {
                "vod_id": vid,
                "vod_name": str(d.get("title") or ""),
                "vod_pic": self._pic(d.get("cover")),
                "vod_remarks": ("完结" if d.get("is_finished") else "连载中"),
                "vod_year": "",
                "vod_area": "",
                "vod_actor": str(author.get("name") or "") if isinstance(author, dict) else "",
                "vod_director": "",
                "vod_content": str(d.get("description") or d.get("desc") or ""),
                "type_name": " ".join(str(t) for t in tags if t),
                "vod_play_from": "黄果短剧",
                "vod_play_url": "#".join(eps),
            }
            return {"list": [vod]}
        except Exception as e:
            self.last_error = "detail %s" % e
            print("[黄果短剧] 详情失败 %s: %s" % (vid, e))
            return {"list": []}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        try:
            q = urllib.parse.quote(str(key), safe="")
            raw = self._edge("dynamic", "GET",
                             "/api/search?q=%s&page=%d" % (q, pg))
            return self._page(raw.get("data") or {}, pg)
        except Exception as e:
            self.last_error = "search %s" % e
            print("[黄果短剧] 搜索失败 %s: %s" % (key, e))
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": 20, "total": 0}

    def playerContent(self, flag, id, vipFlags):
        header = json.dumps({"User-Agent": UA, "Referer": REFERER})
        try:
            vid, _, ep = str(id).rpartition("_")
            if not vid or not ep.isdigit():
                raise IOError("bad play id %s" % id)
            raw = self._edge(
                "playback", "POST",
                "/api/videos/%s/episodes/%s/playback"
                % (urllib.parse.quote(vid, safe=""), ep),
                body_json="{}")
            streams = (raw.get("data") or {}).get("streams") or {}
            url = streams.get("main") or streams.get("hevc") \
                or streams.get("preview") or ""
            if not url:
                raise IOError("playback url empty")
            return {"parse": 0, "url": url, "header": header}
        except Exception as e:
            self.last_error = "player %s" % e
            print("[黄果短剧] 播放失败 %s: %s" % (id, e))
            return {"parse": 1, "url": "", "header": header}
