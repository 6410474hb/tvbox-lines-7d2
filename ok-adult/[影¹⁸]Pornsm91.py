# -*- coding: utf-8 -*-
# 91PornSM（https://h5ve.ksepnbir.cc）TVBox/FongMi 站源
# 站点结构（2026-10-10 实测）：
#   合集 16 个：/video/collection/{slug}/（女s/舌奴/炮机/第一视角/人妻/肛塞/皮鞭/凌辱/
#     长靴/制服/盯射/四爱/贞操锁/户外/伪娘/女奴），type_id 用 col_ 前缀（App 不认带 / 的 type_id）
#   视频 7 个：/video/{slug}/（国产sm/日韩sm/欧美sm/动漫sm/调教av/套路直播/玩物直播）
#   列表翻页：{base}page/{pg}/，每页 16 条
#   搜索：/search/video/{urlencode关键词}/
#   详情页播放地址直接内嵌在 JSON-LD VideoObject.contentUrl（m3u8，& 写成 \u0026 / &amp;，需反解）
#   注意：视频 CDN（yd-hls.tktjpm.cn）做 TLS 指纹防爬，只认真实浏览器；App/爬虫直连会被 403，
#     脚本只能保证解析出正确的播放地址，不能保证 App 端播得通
# 封面：站方 AES-128-CBC 加密（key/iv 见站内 plugins/crypto-worker-native.js），
#   明文 JPEG；vod_pic 统一走 localProxy 按需解密，MIME 按魔数返回
import re
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


_AES_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16]


_AES_INV_SBOX = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_v] = _i


_AES_RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]


def _xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff


def _gmul(a, b):
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        a = _xtime(a)
        b >>= 1
    return r


def _aes_key_expansion(key):
    w = [int.from_bytes(key[i*4:(i+1)*4], "big") for i in range(4)]
    for i in range(4, 44):
        t = w[i-1]
        if i % 4 == 0:
            t = (_AES_SBOX[(t >> 16) & 0xff] << 24 |
                 _AES_SBOX[(t >> 8) & 0xff] << 16 |
                 _AES_SBOX[t & 0xff] << 8 |
                 _AES_SBOX[(t >> 24) & 0xff]) ^ (_AES_RCON[i // 4 - 1] << 24)
        w.append(w[i-4] ^ t)
    return [b"".join(x.to_bytes(4, "big") for x in w[i:i+4])
            for i in range(0, 44, 4)]


def _aes_decrypt_block(rks, block):
    s = [block[i] ^ rks[10][i] for i in range(16)]
    for rnd in range(9, 0, -1):
        s = [_AES_INV_SBOX[b] for b in
             (s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],
              s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3])]
        rk = rks[rnd]
        s = [s[i] ^ rk[i] for i in range(16)]
        for c in range(4):
            a0,a1,a2,a3 = s[4*c],s[4*c+1],s[4*c+2],s[4*c+3]
            s[4*c]   = _gmul(a0,0x0e)^_gmul(a1,0x0b)^_gmul(a2,0x0d)^_gmul(a3,0x09)
            s[4*c+1] = _gmul(a0,0x09)^_gmul(a1,0x0e)^_gmul(a2,0x0b)^_gmul(a3,0x0d)
            s[4*c+2] = _gmul(a0,0x0d)^_gmul(a1,0x09)^_gmul(a2,0x0e)^_gmul(a3,0x0b)
            s[4*c+3] = _gmul(a0,0x0b)^_gmul(a1,0x0d)^_gmul(a2,0x09)^_gmul(a3,0x0e)
    s = [_AES_INV_SBOX[b] for b in
         (s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],
          s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3])]
    return bytes(s[i] ^ rks[0][i] for i in range(16))


def _pkcs7_unpad(data):
    """严格 PKCS7 去填充：全部 pad 字节必须一致，否则原样返回"""
    if not data:
        return data
    pad = data[-1]
    if 1 <= pad <= 16 and len(data) >= pad \
            and data[-pad:] == bytes([pad]) * pad:
        return data[:-pad]
    return data


def _aes_cbc_decrypt(key, iv, data):
    """AES-128-CBC 解密（NoPadding）；同样三档实现"""
    data = data[:len(data) - len(data) % 16]
    if len(data) < 16:
        return b""
    try:
        from javax.crypto import Cipher
        from javax.crypto.spec import SecretKeySpec, IvParameterSpec
        _c = Cipher.getInstance("AES/CBC/NoPadding")
        _c.init(_c.DECRYPT_MODE, SecretKeySpec(key, "AES"),
                IvParameterSpec(iv))
        return bytes(bytearray(_c.doFinal(data)))
    except Exception:
        pass
    try:
        from Crypto.Cipher import AES
        return AES.new(key, AES.MODE_CBC, iv).decrypt(data)
    except Exception:
        pass
    rks = _aes_key_expansion(key)
    out = b""
    prev = iv
    for i in range(0, len(data), 16):
        pt = _aes_decrypt_block(rks, data[i:i+16])
        out += bytes(a ^ b for a, b in zip(pt, prev))
        prev = data[i:i+16]
    return out

class Spider(BaseSpider):
    _pic_cache = {}

    def init(self, extend=""):
        self.site_url = "https://h5ve.ksepnbir.cc"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
            "Referer": self.site_url + "/",
        }
        try:
            import json as _json
            cfg = _json.loads(extend) if extend and extend.strip() else {}
            host = str(cfg.get("host", "")).strip().rstrip("/")
            if host:
                self.site_url = host
                self.headers["Referer"] = host + "/"
        except Exception:
            pass
        # 封面 AES-128-CBC（站内 crypto-worker-native.js：MEDIA_KEY/MEDIA_IV）
        self._cover_key = b"f5d965df75336270"
        self._cover_iv = b"97b60394abc2fbe1"

    def getName(self):
        return "91PornSM"

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u or u.endswith(".mp4")

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    # ---------------- 网络 ----------------
    def _fetch(self, url, timeout=10):
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers=self.headers)
                return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
            except Exception:
                time.sleep(0.5)
        return ""

    def _fetch_bytes(self, url, timeout=20):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.site_url + "/"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception:
            return b""

    # ---------------- 封面解密 ----------------
    @staticmethod
    def _mime(data):
        if not data or len(data) < 12:
            return ""
        if data[:2] == b"\xff\xd8":
            return "image/jpeg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _decrypt_cover(self, raw):
        if not raw:
            return b""
        if self._mime(raw):
            return raw
        try:
            pt = _aes_cbc_decrypt(self._cover_key, self._cover_iv, bytes(raw))
            pt = _pkcs7_unpad(pt) or pt
            if self._mime(pt):
                return pt
        except Exception:
            pass
        return b""

    def _proxy_pic_url(self, pic):
        if not pic or pic.startswith("http://127.0.0.1"):
            return pic
        base = ""
        try:
            base = self.getProxyUrl() or ""
        except Exception:
            pass
        if not base:
            base = "http://127.0.0.1:9978/proxy?do=py"
        sep = "&" if "?" in base else "?"
        return "%s%surl=%s" % (base, sep, urllib.parse.quote(pic, safe=""))

    # ---------------- 解析 ----------------
    @staticmethod
    def _unescape(s):
        if not s:
            return ""
        return (s.replace("\\u0026", "&").replace("\\U0026", "&")
                 .replace("&amp;", "&").replace("&#38;", "&").replace("&#x26;", "&"))

    def _parse_cards(self, html):
        result = []
        seen = set()
        for m in re.finditer(r'<a class="video-card"[^>]*href="(/video/(\d+)/)"[^>]*>.*?alt="([^"]+)"[^>]*data-src="(https?://[^"]+)"', html, re.S):
            href, vid, title, pic = m.group(1), m.group(2), m.group(3), m.group(4)
            if vid in seen:
                continue
            seen.add(vid)
            result.append({
                "vod_id": href,
                "vod_name": title.strip(),
                "vod_pic": self._proxy_pic_url(pic),
                "vod_remarks": "",
            })
        if not result:
            for m in re.finditer(r'<a class="video-card"[^>]*href="(/video/(\d+)/)"[^>]*>.*?alt="([^"]+)"', html, re.S):
                href, vid, title = m.group(1), m.group(2), m.group(3)
                if vid in seen:
                    continue
                seen.add(vid)
                result.append({
                    "vod_id": href,
                    "vod_name": title.strip(),
                    "vod_pic": "",
                    "vod_remarks": "",
                })
        return result

    # ---------------- TVBox 接口 ----------------
    def homeContent(self, filter):
        cats = [
            ("col_nvs", "女s"), ("col_shenu", "舌奴"),
            ("col_paoji", "炮机"), ("col_dysj", "第一视角"),
            ("col_renqi", "人妻"), ("col_gangsai", "肛塞"),
            ("col_pibian", "皮鞭"), ("col_lingru", "凌辱"),
            ("col_changxue", "长靴"), ("col_zhifu", "制服"),
            ("col_dinshe", "盯射"), ("col_siai", "四爱"),
            ("col_zhencaosuo", "贞操锁"), ("col_huwai", "户外"),
            ("col_weiniang", "伪娘"), ("col_nvnu", "女奴"),
            ("guochan-sm", "国产sm"), ("rihan-sm", "日韩sm"),
            ("oumei-sm", "欧美sm"), ("dongman-sm", "动漫sm"),
            ("tiaojiao-av", "调教av"), ("taolu-zhibo", "套路直播"),
            ("wanwu-zhibo", "玩物直播"),
        ]
        return {"class": [{"type_id": c, "type_name": n} for c, n in cats], "filters": {}}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        if tid.startswith("col_"):
            slug = "collection/" + tid[4:]
        else:
            slug = tid
        base = "%s/video/%s/" % (self.site_url, slug)
        url = base if pg <= 1 else base + "page/%d/" % pg
        cards = self._parse_cards(self._fetch(url))
        pgcount = pg + 1 if len(cards) >= 16 else pg
        return {"list": cards, "page": pg, "pagecount": pgcount, "limit": 24, "total": 0}

    def detailContent(self, ids):
        href = ids[0]
        url = href if href.startswith("http") else self.site_url + href
        html = self._fetch(url)
        title = re.search(r"<title>([^<-]+)", html)
        play_url = ""
        m = re.search(r'"contentUrl"\s*:\s*"(https?://[^"]+?\.m3u8[^"]*)"', html)
        if m:
            play_url = self._unescape(m.group(1))
        if not play_url:
            m = re.search(r'vodplayhtml/([A-Za-z0-9]+)\.html', html)
            if m:
                data = self._fetch("%s/vodplayhtml/%s.html" % (self.site_url, m.group(1)))
                jm = re.search(r'"url"\s*:\s*"([^"]+)"', data)
                if jm:
                    play_url = self._unescape(jm.group(1))
        pic = re.search(r'og:image[^>]*content="([^"]+)"', html)
        return {"list": [{
            "vod_id": href,
            "vod_name": title.group(1).strip() if title else "",
            "vod_pic": self._proxy_pic_url(pic.group(1)) if pic else "",
            "vod_play_from": "在线播放",
            "vod_play_url": "正片$" + play_url if play_url else "",
        }]}

    def playerContent(self, flag, id, vipFlags):
        return {"parse": 0, "url": id.strip(),
                "header": {"User-Agent": self.headers["User-Agent"],
                           "Referer": self.site_url + "/"}}

    def searchContent(self, key, quick, pg="1"):
        kw = urllib.parse.quote(key)
        cards = self._parse_cards(self._fetch("%s/search/video/%s/" % (self.site_url, kw)))
        return {"list": cards, "page": 1, "pagecount": 1, "limit": 24, "total": len(cards)}

    def localProxy(self, params):
        try:
            if not isinstance(params, dict):
                params = {}
            url = (params.get("url") or params.get("pic") or "").strip()
            if url.startswith("http://127.0.0.1"):
                return [400, "text/plain; charset=utf-8", b"bad url"]
            if url.startswith("http"):
                if url in self._pic_cache:
                    return self._pic_cache[url]
                raw = self._fetch_bytes(url, timeout=20)
                img = self._decrypt_cover(raw)
                if img:
                    res = [200, self._mime(img) or "image/jpeg", img]
                    if len(self._pic_cache) < 60:
                        self._pic_cache[url] = res
                    return res
                return [502, "text/plain; charset=utf-8", b"decrypt failed"]
        except Exception:
            pass
        return [200, "text/plain; charset=utf-8", b""]


if __name__ == "__main__":
    sp = Spider()
    sp.init("{}")
    ok = True

    def check(name, cond, extra=""):
        global ok
        print(("PASS" if cond else "FAIL"), name, extra)
        if not cond:
            ok = False

    # 1. homeContent 静态 23 分类
    hc = sp.homeContent(True)
    check("home 23 分类", len(hc["class"]) == 23, str(len(hc["class"])))
    # 2. 分类列表 p1/p2
    c1 = sp.categoryContent("col_nvs", "1", False, {})
    check("col_nvs p1 非空", len(c1["list"]) > 0, "%d 条" % len(c1["list"]))
    check("col_nvs p1 封面走代理", c1["list"][0]["vod_pic"].startswith("http://127.0.0.1:9978/proxy?do=py&url="))
    c2 = sp.categoryContent("col_nvs", "2", False, {})
    check("col_nvs p2 非空", len(c2["list"]) > 0, "%d 条" % len(c2["list"]))
    check("p1/p2 不重复", c1["list"][0]["vod_id"] != c2["list"][0]["vod_id"])
    cv = sp.categoryContent("guochan-sm", "1", False, {})
    check("guochan-sm p1 非空", len(cv["list"]) > 0, "%d 条" % len(cv["list"]))
    # 3. 详情：主片 m3u8（非关联视频）、& 已反解
    d = sp.detailContent([c1["list"][0]["vod_id"]])
    v = d["list"][0]
    pu = v["vod_play_url"]
    check("详情播串非空", pu.startswith("正片$http"), pu[:80])
    check("播串无 &amp;", "&amp;" not in pu and "\\u0026" not in pu)
    check("播串是 m3u8", ".m3u8" in pu)
    # 4. 搜索
    s = sp.searchContent("女王", False, "1")
    check("搜索非空", len(s["list"]) > 0, "%d 条" % len(s["list"]))
    # 5. localProxy 解密封面
    raw_pic = urllib.parse.unquote(c1["list"][0]["vod_pic"].split("url=", 1)[1])
    r = sp.localProxy({"url": raw_pic})
    check("localProxy 3 段", isinstance(r, list) and len(r) == 3 and isinstance(r[2], bytes),
          "%s %dB" % (r[1], len(r[2])))
    check("解密出 JPEG", r[1] == "image/jpeg" and r[2][:2] == b"\xff\xd8")
    print("ALL PASS" if ok else "SOME FAIL")
