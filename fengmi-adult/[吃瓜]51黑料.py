# 51黑料 FongMi 爬虫 v1.0.3（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import re
import json
import base64
import urllib.parse
import gzip
import zlib
import html as html_mod
import random
import time

TIMEOUT_MS = 0X1F40
_IMG_KEY = b"f5d965df75336270"
_IMG_IV = b"97b60394abc2fbe1"
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_FEED = "蝴蝶专线$$$🦋 沉浸连刷"

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_AES_SBOX = (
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
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
)
_AES_INV_SBOX = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_v] = _i
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36)


def _aes_xtime(a):
    return (((a << 1) ^ 0x1b) & 0xff) if (a & 0x80) else ((a << 1) & 0xff)


def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a = _aes_xtime(a)
        b >>= 1
    return p


_AES_M09 = tuple(_aes_gmul(i, 0x09) for i in range(256))
_AES_M0B = tuple(_aes_gmul(i, 0x0b) for i in range(256))
_AES_M0D = tuple(_aes_gmul(i, 0x0d) for i in range(256))
_AES_M0E = tuple(_aes_gmul(i, 0x0e) for i in range(256))


def _aes_expand_key(key):
    ek = list(key)
    for i in range(10):
        t = ek[-4:]
        t = t[1:] + t[:1]
        t = [_AES_SBOX[b] for b in t]
        t[0] ^= _AES_RCON[i]
        for _j in range(4):
            t = [t[k] ^ ek[-16+k] for k in range(4)]
            ek += t
    return [ek[i:i+16] for i in range(0, 176, 16)]


def _aes_decrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[10])]
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    for r in range(9, 0, -1):
        s = [s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3]]
        s = [_AES_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c*4], s[c*4+1], s[c*4+2], s[c*4+3]
            o[c*4] = _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3]
            o[c*4+1] = _AES_M09[a0] ^ _AES_M0E[a1] ^ _AES_M0B[a2] ^ _AES_M0D[a3]
            o[c*4+2] = _AES_M0D[a0] ^ _AES_M09[a1] ^ _AES_M0E[a2] ^ _AES_M0B[a3]
            o[c*4+3] = _AES_M0B[a0] ^ _AES_M0D[a1] ^ _AES_M09[a2] ^ _AES_M0E[a3]
        s = o
    s = [s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3]]
    s = [_AES_INV_SBOX[b] for b in s]
    return bytes(a ^ b for a, b in zip(s, rk[0]))


class FastAesCbc(object):
    def __init__(self, key, iv):
        self.rk = _aes_expand_key(key)
        self.iv = bytes(iv)

    def decrypt(self, data):
        out = bytearray()
        prev = self.iv
        for i in range(0, len(data) - 15, 16):
            blk = _aes_decrypt_block(data[i:i+16], self.rk)
            out += bytes(a ^ b for a, b in zip(blk, prev))
            prev = data[i:i+16]
        if not out:
            return b""
        pad = out[-1]
        if 1 <= pad <= 16 and bytes(out[-pad:]) == bytes([pad]) * pad:
            del out[-pad:]
        return bytes(out)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = ("https"+"://jetyz1.wqbxlomb.cc")
        self._host_candidates = [
            ('https:'+'//jetyz1.wqbxlomb.cc'),
            ("https://"+"51hlws.com")
        ]
        self._custom_host = False
        self._gate_cookie = ""
        self.siteName = "51黑料"
        self.tgGroup = ("h"+"ttps://t.me/tvshare23")
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._crypto = None
        self._ua = ('M'+'ozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36')
        self.options = {}
        self.extend = ""
        self.cats = [
            ("AIfuli", "精选动漫"),
            ("AVnvyou", "AV女优"),
            (('bi'+'chiregua'), "必吃热瓜"),
            (("bil"+"ujingping"), "网黄专区"),
            (("go"+"uxueduanju"), "AI短剧"),
            (("jingxuan"+"heji"), "探花精选"),
            (('jin'+'riheiliao'), "今日黑料"),
            (("lieqizho"+"ngkou"), "猎奇重口"),
            (('luanluns'+'hequ'), "乱伦社区"),
            (('shenghu'+'oheiliao'), "素人私拍"),
            (('toupaixi'+'emi'), "偷拍泄密"),
            (('wan'+'ghongheiliao'), "明星网红"),
            (("xiaoy"+"uanyinluan"), "校园淫乱"),
            (('zhut'+'idasai'), "主题大赛")
        ]

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host_raw = options.get("host") or options.get("web_url") or ""
            host = str(host_raw).strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
                self._custom_host = True
        self.options = options
        return None

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _to_int(self, v, default=1):
        try:
            return int(v)
        except Exception:
            return default

    def _gate_cookie_read(self):
        if self._gate_cookie:
            return self._gate_cookie
        try:
            saved = self.local.get(('heiliao'+'_gate_cookie'))
        except Exception:
            saved = None
        if isinstance(saved, dict) and saved.get("v"):
            if time.time() - float(saved.get("ts") or 0) < 3_600:
                self._gate_cookie = str(saved.get("v"))
        return self._gate_cookie

    def _gate_cookie_write(self, pair):
        self._gate_cookie = pair
        try:
            self.local.set(('he'+'iliao_gate_cookie'), {"v": pair, "ts": time.time()})
        except Exception:
            pass

    @staticmethod
    def _is_gate_page(text):
        s = text or ""
        if ('/archive'+'s/') in s:
            return False
        if "<article" in s:
            return False
        if ("<title>"+"Loading</title>") in s:
            return True
        if len(s) > 4000:
            return False
        return "hlch_r" in s and "cookie" in s

    @staticmethod
    def _extract_gate_cookie(text):
        s = text or ""
        m = re.search(r"document[.]cookie\s*=\s*'([^']+)'", s)
        if not m:
            m = re.search(r'document[.]cookie\s*=\s*"([^"]+)"', s)
        if not m:
            m = re.search(r"document[.]cookie\s*=\s*`([^`]+)`", s)
        if not m:
            return ""
        pair = m.group(1).split(";")[0].strip()
        eq = pair.find("=")
        if eq < 1:
            return ""
        if pair[:eq] != "hlch":
            return ""
        if not pair[eq + 1:]:
            return ""
        return pair

    def _gate_cookie_clear(self):
        self._gate_cookie = ""
        try:
            self.local.set(('h'+'eiliao_gate_cookie'), {"v": "", "ts": 0})
        except Exception:
            pass

    def _fetch(self, target_url, referer="", deadline=None):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", ('fi'+'nal_url'): ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url

        headers = {
            ("Use"+"r-Agent"): self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": ("te"+"xt/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"),
            ("Accept-L"+"anguage"): ('zh-'+'CN,zh;q=0.9,en;q=0.8'),
            ("Accept-E"+"ncoding"): ('gzip, de'+'flate'),
            ('Connect'+'ion'): ('keep-ali'+'ve')
        }
        cookie = self._gate_cookie_read()
        if cookie:
            headers["Cookie"] = cookie

        if deadline is None:
            deadline = time.time() + 11
        last_err = ""
        net_retries = 0
        gate_rounds = 0
        last_pair = ""
        while True:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            remain_ms = int((deadline - time.time()) * 1000)
            if remain_ms < 0X4B0:
                return {"code": -1, "text": "", "bytes": b"", "err": last_err or ("budge"+"t exhausted"), ('fina'+'l_url'): target_url}
            timeout_ms = TIMEOUT_MS if remain_ms > TIMEOUT_MS else remain_ms
            try:
                resp = self.net.req(target_url, {
                    "headers": headers,
                    "timeout": timeout_ms,
                    ('callTim'+'eout'): remain_ms,
                    "buffer": 3,
                })
            except Exception as e:
                last_err = str(e)
                net_retries += 1
                if net_retries <= 2:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, ("final"+"_url"): target_url}
            if resp.get("error"):
                last_err = str(resp.get("error"))
                net_retries += 1
                if net_retries <= 2:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, ('final_'+'url'): target_url}
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if headers.get("Cookie") and 400 <= code < 500 and code != 404 and net_retries < 2:
                    self._gate_cookie_clear()
                    headers.pop("Cookie", None)
                    net_retries += 1
                    continue
                if code in (451, 403, 429) and net_retries < 2:
                    net_retries += 1
                    time.sleep(0.5)
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {"code": code, "text": text, "bytes": b"", "err": "HTTP %s" % code, ("final_ur"+"l"): target_url}
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get(("C"+"ontent-Encoding"), "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        pass
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            if self._is_gate_page(text):
                pair = self._extract_gate_cookie(text)
                if pair:
                    self._gate_cookie_write(pair)
                gate_rounds += 1
                if pair and pair != last_pair and gate_rounds <= 3:
                    last_pair = pair
                    headers["Cookie"] = pair
                    time.sleep(0.4)
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": ('s'+'ite gate not passed'), ('fi'+'nal_url'): target_url}
            return {"code": code, "text": text, "bytes": raw, "err": "", ("fin"+"al_url"): target_url}

        return {"code": -1, "text": "", "bytes": b"", "err": last_err, ("fi"+"nal_url"): target_url}

    def _fetch_html_code(self, url, referer=None, deadline=None):
        if deadline is None:
            deadline = time.time() + 11
        res = self._fetch(url, referer=referer, deadline=deadline)
        code = res.get("code", 0)
        if code == 200:
            return res.get("text", ""), 200
        saw404 = code == 404
        fault = None if saw404 else code
        tried_all = True
        if not self._custom_host and url.startswith(self.siteUrl):
            pending = [c for c in self._host_candidates if c != self.siteUrl]
            for cand in pending:
                if deadline - time.time() < 3:
                    tried_all = False
                    break
                alt = cand + url[len(self.siteUrl):]
                alt_res = self._fetch(alt, referer=cand + "/", deadline=deadline)
                alt_code = alt_res.get("code", 0)
                if alt_code == 200:
                    self.siteUrl = cand
                    return alt_res.get("text", ""), 200
                if alt_code == 404:
                    saw404 = True
                elif fault is None:
                    fault = alt_code
        if fault is not None:
            return "", fault
        if saw404 and tried_all:
            return "", 404
        if saw404:
            return "", -1
        return "", code

    def _fetch_html(self, url, must_contain=None, referer=None, deadline=None):
        html_data, code = self._fetch_html_code(url, referer=referer, deadline=deadline)
        if code != 200:
            return ""
        if not must_contain or must_contain in html_data:
            return html_data
        return ""

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        text = html_mod.unescape(text)
        return re.sub(r"<[^>]+>", "", text).strip()

    @staticmethod
    def _clean_ep_name(text):
        t = str(text or "").strip()
        t = t.replace("@@@", " ")
        t = re.sub(r"[$#\r\n\t]+", " ", t).strip()
        return t

    def _abs_url(self, url):
        if not url:
            return ""
        url = url.strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.siteUrl, url)

    @staticmethod
    def _mime_of(data):
        if data[:3] == b"\xff\xd8\xff":
            return ("image/jp"+"eg")
        if data[:4] == b"\x89PNG":
            return ('ima'+'ge/png')
        if data[:4] == b"GIF8":
            return ("image/gi"+"f")
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return ('image/we'+'bp')
        return ""

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        try:
            return self.proxyUrl({"type": "img", "url": url})
        except Exception:
            return ('%s@Refe'+'rer=%s@User-Agent=%s') % (
                url,
                self.siteUrl + "/",
                urllib.parse.quote(self._ua, safe="")
            )

    def _parse_vod_list(self, html_data, feed=False):
        cards = []
        seen = set()
        if not html_data:
            return cards
        for m in re.finditer(r"<article[^>]*>(.*?)</article>", html_data, re.S | re.I):
            inner = m.group(1)
            am = re.search(r'href="(?:https?://[^"/]+)?/archives/(\d+)/"', inner)
            if not am:
                continue
            vid = am.group(1)
            if vid in seen:
                continue
            seen.add(vid)
            title = ""
            tm = re.search(r'alt="([^"]*)"', inner)
            if tm:
                title = self._clean(tm.group(1))
            if not title:
                continue
            pic = ""
            pm = re.search(r'z-image-loader-url="([^"]+)"', inner)
            if pm:
                pic = self._proxy_pic(pm.group(1))
            if feed:
                card_id = "feed/" + vid
            else:
                card_id = "vod/" + vid
            cards.append({
                "vod_id": card_id,
                "vod_name": title,
                "vod_pic": pic,
                ('vod_rema'+'rks'): format_remarks("蝴蝶影视", "现场实录"),
                "style": {"type": "rect", "ratio": 2.03}
            })
        return cards

    def _page(self, cards, pg, limit=30):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {"list": [], "page": pg, ('pag'+'ecount'): 1, "limit": limit, "total": 0}
        return {"list": cards, "page": pg, ("pagec"+"ount"): pg + 1, "limit": limit, "total": pg * len(cards) + 100}

    def _brand_head(self):
        host = self.siteUrl.replace("https://", "").replace("http://", "")
        return [
            "🦋 蝴蝶影视官方交流群：@tvshare23",
            "当前主站：" + host,
            "━" * 28,
            "━" * 7
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("片名：" + title)
        if type_name:
            lines.append("分类：" + type_name)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        lines.append("片源：" + _BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        lines.append("━" * 7)
        lines.append("🦋 蝴蝶影视 | TG群: @tvshare23")
        return "\n".join(lines)

    def _extract_players(self, html_data):
        players = []
        if not html_data:
            return players
        for m in re.finditer(r'<div class="dplayer"[^>]*>', html_data, re.I):
            tag = m.group(0)
            tm = re.search(r'data-video_title="([^"]*)"', tag)
            cm = re.search(r"data-config='([^']*)'", tag)
            if not cm:
                continue
            try:
                cfg = json.loads(cm.group(1).replace("\\/", "/"))
            except Exception:
                continue
            video = cfg.get("video") if isinstance(cfg, dict) else None
            if not isinstance(video, dict):
                continue
            url = str(video.get("url") or "").strip()
            if not url:
                continue
            title = self._clean(tm.group(1)) if tm else ""
            players.append((title, url))
        return players

    def _extract_recs(self, html_data, self_aid):
        recs = []
        if not html_data:
            return recs
        idx = html_data.find("相关文章推荐")
        if idx < 0:
            return recs
        win = html_data[idx:idx + 2000]
        cut_a = win.find("关键词")
        cut_b = win.find(("post-e"+"ntry-actions"))
        cut = -1
        if cut_a >= 0 and cut_b >= 0:
            cut = cut_a if cut_a < cut_b else cut_b
        elif cut_a >= 0:
            cut = cut_a
        elif cut_b >= 0:
            cut = cut_b
        if cut >= 0:
            win = win[:cut]
        seen = set()
        md_pat = r"\[([^\]]+?)<br>\]\(<a[^>]*href=\"[^\"]*/archives/(\d+)/\)\""
        for m in re.finditer(md_pat, win):
            aid = m.group(2)
            if not aid or aid == self_aid or aid in seen:
                continue
            seen.add(aid)
            title = self._clean(m.group(1).replace("<br>", " "))
            if not title:
                continue
            recs.append((aid, title))
        an_pat = r'<a[^>]*href="[^"]*/archives/(\d+)/"[^>]*>([^<]*)</a>'
        for m in re.finditer(an_pat, win):
            aid = m.group(1)
            if not aid or aid == self_aid or aid in seen:
                continue
            seen.add(aid)
            title = self._clean(m.group(2))
            if not title:
                continue
            recs.append((aid, title))
        return recs

    def _extract_sub_links(self, html_data, self_aid):
        subs = []
        if not html_data:
            return subs
        start = html_data.find(("post"+"-content"))
        if start < 0:
            return subs
        seg = html_data[start:start + 40000]
        seen = set()
        for m in re.finditer(r'<a[^>]*href="(?:https?://[^"/]+)?/archives/(\d+)/"[^>]*>([^<]*)</a>', seg):
            aid = m.group(1)
            if not aid or aid == self_aid or aid in seen:
                continue
            seen.add(aid)
            title = self._clean(m.group(2))
            subs.append((aid, title))
            if len(subs) >= 25:
                break
        return subs

    def _parse_detail(self, html_data, aid):
        title = ""
        tm = re.search(r'"headline":\s*"([^"]+)"', html_data)
        if tm:
            title = self._clean(tm.group(1))
        if not title:
            tm = re.search(r"<title>([^<]+)</title>", html_data, re.I)
            if tm:
                title = self._clean(tm.group(1))
                title = title.split(" - 51黑料网")[0].strip()
        desc = ""
        dm = re.search(r'<meta name="description" content="([^"]*)"', html_data)
        if dm:
            desc = self._clean(dm.group(1))
        section = ""
        sm = re.search(r'"articleSection":\s*"([^"]+)"', html_data)
        if sm:
            section = self._clean(sm.group(1))
        keywords = ""
        km = re.search(r'"keywords":\s*"([^"]*)"', html_data)
        if km:
            keywords = self._clean(km.group(1))
        pic = ""
        pm = re.search(r'<meta itemprop="image" content="([^"]+)"', html_data)
        if pm:
            pic = self._proxy_pic(pm.group(1))
        players = self._extract_players(html_data)
        recs = self._extract_recs(html_data, aid)
        subs = []
        if not players:
            subs = self._extract_sub_links(html_data, aid)
        return {
            "title": title,
            "desc": desc,
            "section": section,
            "keywords": keywords,
            "pic": pic,
            "players": players,
            "recs": recs,
            "subs": subs
        }

    def _detail(self, video_id, deadline=None):
        vid = str(video_id or "").strip()
        if not vid:
            return {"list": [], "msg": "缺少影片 ID"}
        if vid.startswith("feed/"):
            return self._feed_detail(vid[5:], deadline=deadline)
        if vid.startswith("vod/"):
            aid = vid[4:]
        elif re.match(r"^\d+$", vid):
            aid = vid
        else:
            return {"list": [], "msg": "无效的影片 ID"}
        if not aid:
            return {"list": [], "msg": "缺少影片 ID"}
        durl = ('%s/arc'+'hives/%s/') % (self.siteUrl, aid)
        html_data, code = self._fetch_html_code(durl, referer=self.siteUrl + "/", deadline=deadline)
        if code == 404:
            return {"list": [], "msg": "未找到该影片"}
        if code != 200 or not html_data:
            return {"list": [], "msg": "详情页拉取失败"}
        det = self._parse_detail(html_data, aid)
        if det["title"] == "页面未找到":
            return {"list": [], "msg": "未找到该影片"}
        title = det["title"] or aid
        rec_names = []
        for rec_aid, rec_title in det["recs"]:
            rec_names.append(rec_title)
        if det["desc"]:
            lines = self._brand_head()
            lines.append(det["desc"])
            lines.append("━" * 7)
            lines.append("🦋 蝴蝶影视 | TG群: @tvshare23")
            content = "\n".join(lines)
        else:
            content = self._brand_content(title, det["section"], aid, rec_names)
        episodes = []
        players = det["players"]
        for i in range(len(players)):
            p_title, p_url = players[i]
            base = re.sub(r"\d+$", "", p_title).strip()
            if len(players) == 1:
                name = base if base else title
            else:
                name = base + " P" + str(i + 1) if base else "P" + str(i + 1)
            name = self._clean_ep_name(name)
            if not name:
                name = "P" + str(i + 1)
            value = "vod/" + aid + "/" + str(i)
            episodes.append(name + "$" + value)
        for rec_aid, rec_title in det["recs"]:
            name = self._clean_ep_name(rec_title)
            if not name:
                continue
            value = "vod/" + rec_aid + "/0@@@" + name
            episodes.append(name + "$" + value)
        if not episodes:
            for sub_aid, sub_title in det["subs"]:
                name = self._clean_ep_name(sub_title)
                if not name:
                    name = "子帖" + sub_aid
                value = "vod/" + sub_aid + "/0@@@" + name
                episodes.append(name + "$" + value)
        if not episodes:
            if not det["title"] or det["title"] == "Loading":
                return {"list": [], "msg": "详情解析失败"}
            episodes.append("正片$vod/" + aid + "/0")
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": det["pic"],
            "vod_bg": det["pic"],
            ("vod_back"+"ground"): det["pic"],
            ("v"+"od_banner"): det["pic"],
            ('v'+'od_remarks'): format_remarks("蝴蝶影视", "现场实录"),
            ('vo'+'d_actor'): self.brandActor,
            ("vod"+"_director"): self.brandDirector,
            ("vo"+"d_content"): content,
            ("vod_play"+"_from"): _LINE_MAIN,
            ('vod'+'_play_url'): "#".join(episodes),
            "style": {"type": "rect", "ratio": 2.03}
        }
        if det["section"]:
            vod[("type_nam"+"e")] = det["section"]
        if det["keywords"]:
            vod["vod_tag"] = det["keywords"].replace(",", "、")
        return {"list": [vod]}

    def _feed_detail(self, aid, deadline=None):
        aid = str(aid or "").strip()
        if not aid:
            return {"list": [], "msg": "缺少影片 ID"}
        durl = ('%s/archi'+'ves/%s/') % (self.siteUrl, aid)
        if deadline is None:
            deadline = time.time() + 11
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        html_data, code = self._fetch_html_code(durl, referer=self.siteUrl + "/", deadline=deadline)
        if code == 404:
            return {"list": [], "msg": "未找到该影片"}
        if code != 200 or not html_data:
            return {"list": [], "msg": "详情页拉取失败"}
        det = self._parse_detail(html_data, aid)
        if det["title"] == "页面未找到":
            return {"list": [], "msg": "未找到该影片"}
        title = det["title"] or aid
        if det["desc"]:
            lines = self._brand_head()
            lines.append(det["desc"])
            lines.append("━" * 7)
            lines.append("🦋 蝴蝶影视 | TG群: @tvshare23")
            content = "\n".join(lines)
        else:
            rec_names = []
            for rec_aid, rec_title in det["recs"]:
                rec_names.append(rec_title)
            content = self._brand_content(title, det["section"], aid, rec_names)
        try:
            pool = self._sample_pool(aid, deadline=deadline)
        except Exception:
            pool = []
        episodes = []
        first_title = self._clean_ep_name(title)
        if not first_title:
            first_title = aid
        episodes.append("01 · " + first_title + "$vod/" + aid + "/0@@@" + first_title)
        seq = 2
        for pool_aid, pool_title, _pool_pic in pool:
            seq_str = ("0" + str(seq)) if seq < 10 else str(seq)
            name = self._clean_ep_name(pool_title)
            if not name:
                continue
            value = "vod/" + pool_aid + "/0@@@" + name
            episodes.append(seq_str + " · " + name + "$" + value)
            seq += 1
        vod = {
            "vod_id": "feed/" + aid,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": det["pic"],
            "vod_bg": det["pic"],
            ('vod_bac'+'kground'): det["pic"],
            ('vod_bann'+'er'): det["pic"],
            ('vod'+'_remarks'): format_remarks("蝴蝶影视", "现场实录"),
            ("vod_a"+"ctor"): self.brandActor,
            ('vod_'+'director'): self.brandDirector,
            ('vod_con'+'tent'): content,
            ("vod_p"+"lay_from"): _LINE_FEED,
            ('vod_pl'+'ay_url'): "#".join(episodes) + "$$$" + "#".join(episodes),
            "style": {"type": "rect", "ratio": 2.03}
        }
        if det["section"]:
            vod[("type_nam"+"e")] = "沉浸连刷"
        return {"list": [vod]}

    def _sample_pool(self, exclude_aid, deadline=None):
        if deadline is None:
            deadline = time.time() + 11
        pool = []
        seen = set()
        seen.add(str(exclude_aid))
        sources = []
        home_html, home_code = self._fetch_html_code(self.siteUrl + "/", referer=self.siteUrl + "/", deadline=deadline)
        sources.append(home_html)
        slugs = []
        for slug, _name in self.cats:
            slugs.append(slug)
        random.shuffle(slugs)
        cat_html = ""
        cat_code = -1
        if deadline - time.time() > 3:
            cat_html, cat_code = self._fetch_html_code(("%"+"s/category/%s/") % (self.siteUrl, slugs[0]), referer=self.siteUrl + "/", deadline=deadline)
        sources.append(cat_html)
        if home_code != 200 and cat_code != 200:
            raise Exception(('f'+'eed sample fetch failed'))
        for html_data in sources:
            cards = self._parse_vod_list(html_data)
            for card in cards:
                card_id = str(card.get("vod_id") or "")
                if not card_id.startswith("vod/"):
                    continue
                card_aid = card_id[4:]
                if card_aid in seen:
                    continue
                seen.add(card_aid)
                pool.append((card_aid, str(card.get("vod_name") or ""), str(card.get("vod_pic") or "")))
        random.shuffle(pool)
        return pool[:30]

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        start = time.time()
        n = len(ids)
        responses = []
        for i, video_id in enumerate(ids):
            share_deadline = start + 11 * (i + 1) / n
            floor_deadline = time.time() + 1.5
            if share_deadline < floor_deadline:
                share_deadline = floor_deadline
            total_deadline = start + 11
            if share_deadline > total_deadline:
                share_deadline = total_deadline
            responses.append(self._detail(video_id, deadline=share_deadline))
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        return {**responses[0], "list": [item for response in responses for item in response["list"]]}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        if "@@@" in raw_id:
            raw_id = raw_id.split("@@@", 1)[0]
        headers = {
            ('Us'+'er-Agent'): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        aid = ""
        index = 0
        m = re.match(r"^vod/(\d+)/(\d+)$", raw_id)
        if m:
            aid = m.group(1)
            index = int(m.group(2))
        elif re.match(r"^\d+$", raw_id):
            aid = raw_id
            index = 0
        elif raw_id.startswith("http") and self.isVideoFormat(raw_id):
            return {"parse": 0, "url": raw_id, "header": headers}
        else:
            return {"parse": 0, "msg": "无效的播放 ID"}
        durl = ("%s/"+"archives/%s/") % (self.siteUrl, aid)
        html_data, code = self._fetch_html_code(durl, referer=self.siteUrl + "/")
        if code == 404:
            return {"parse": 0, "msg": "未找到该影片"}
        if code != 200 or not html_data:
            return {"parse": 0, "msg": "详情页拉取失败"}
        headers = {
            ("Us"+"er-Agent"): self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        players = self._extract_players(html_data)
        if index < 0 or index >= len(players):
            return {"parse": 0, "msg": "播放地址未返回"}
        url = players[index][1]
        if url and self.isVideoFormat(url):
            return {"parse": 0, "url": url, "header": headers}
        return {"parse": 0, "msg": "播放地址未返回"}

    def homeContent(self, filter):
        classes = []
        classes.append({"type_id": ("feed_str"+"eam"), ('typ'+'e_name'): "🔥 沉浸连刷"})
        for tid, name in self.cats:
            classes.append({"type_id": tid, ("type_nam"+"e"): name})
        result = {"class": classes}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        html_data, code = self._fetch_html_code(self.siteUrl + "/")
        if code != 200:
            raise Exception(('home fet'+'ch failed: %s') % code)
        cards = self._parse_vod_list(html_data)
        if not cards:
            raise Exception(('home pa'+'rse empty'))
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if str(tid) == ('feed_str'+'eam'):
            pool = self._sample_pool("", deadline=time.time() + 11)
            if not pool:
                raise Exception(('fee'+'d pool empty'))
            cards = []
            for pool_aid, pool_title, pool_pic in pool:
                cards.append({
                    "vod_id": "feed/" + pool_aid,
                    "vod_name": pool_title,
                    "vod_pic": pool_pic,
                    ("vod_r"+"emarks"): format_remarks("蝴蝶影视", "现场实录"),
                    "style": {"type": "rect", "ratio": 2.03}
                })
            return self._page(cards, pg)
        if pg <= 1:
            url = ('%s/c'+'ategory/%s/') % (self.siteUrl, tid)
        else:
            url = ('%s/cate'+'gory/%s/%d/') % (self.siteUrl, tid, pg)
        html_data, code = self._fetch_html_code(url)
        if code == 404:
            return self._page([], pg)
        if code != 200:
            raise Exception(("categ"+"ory fetch failed: %s") % code)
        cards = self._parse_vod_list(html_data)
        return self._page(cards, pg)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip())
        if not kw:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            return self._page([], pg)
        if pg <= 1:
            url = ('%s/sea'+'rch/%s/') % (self.siteUrl, kw)
        else:
            url = ("%s/searc"+"h/%s/%d/") % (self.siteUrl, kw, pg)
        html_data, code = self._fetch_html_code(url)
        if code == 404:
            return self._page([], pg)
        if code != 200:
            raise Exception(("s"+"earch fetch failed: %s") % code)
        cards = self._parse_vod_list(html_data)
        return self._page(cards, pg)

    def action(self, action):
        return {"msg": "不支持此操作"}

    def liveContent(self, url=""):
        return {"list": []}

    def _native_decrypt(self, raw):
        if self._crypto is None:
            try:
                from java import jclass
                self._crypto = jclass(('c'+'om.github.catvod.utils.Crypto'))
            except Exception:
                self._crypto = False
        if not self._crypto:
            raise RuntimeError(('na'+'tive crypto unavailable'))
        data_b64 = base64.b64encode(raw).decode("ascii")
        key = _IMG_KEY.decode("ascii")
        iv = _IMG_IV.decode("ascii")
        res = self._crypto.aes("AES/CBC", False, data_b64, True, key, iv, True)
        if not isinstance(res, str):
            raise ValueError(("nat"+"ive crypto bad return"))
        if res.startswith("String:"):
            raise ValueError(res[:120])
        return base64.b64decode(res)

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, ("te"+"xt/plain"), b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    ("User-Age"+"nt"): self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return [502, ('tex'+'t/plain'), b"proxy fetch failed"]
        if resp.get("error"):
            return [502, ("text/pla"+"in"), b"proxy fetch failed"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, ('text/pla'+'in'), b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20 * 0x400 * 0X400:
            return [502, ('text/pla'+'in'), b"body over 20MiB"]
        mime = self._mime_of(raw)
        if mime:
            return [200, mime, raw]
        if len(raw) % 16 != 0:
            return [404, ('tex'+'t/plain'), b"bad image data"]
        try:
            dec = self._native_decrypt(raw)
        except Exception:
            try:
                dec = FastAesCbc(_IMG_KEY, _IMG_IV).decrypt(raw)
            except Exception:
                return [404, ("text/"+"plain"), b"bad image data"]
        mime = self._mime_of(dec)
        if not mime:
            return [404, ('text'+'/plain'), b"bad image magic"]
        return [200, mime, dec]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
