# 海角情18 Python蜘蛛 v1.1.0 作者：未知 日期：2026-12-03
import base64
import gzip
import hashlib
import json
import re
from urllib.parse import quote, urlparse

try:
    from base.spider import Spider as _Base
except Exception:
    class _Base(object):
        pass

HOST = "https://www.haijiaolove.xyz"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
ENCRYPT_HEAD = 65536
CHUNK = 4 * 1048576
PAGE_SIZE_HTML = 30
PAGE_SIZE_WP = 20
CATEGORIES = {
    "zjgx": "最近更新",
    "hjmz": "海角母子",
    "hjjd": "海角姐弟",
    "hjfn": "海角父女",
    "hjsz": "海角嫂子",
    "hjwf": "海角人妻",
    "origin": "海角原创",
    "hjsets": "海角合集",
    "hjhj": "合集大全",
    "hjrq": "热剧推荐",
    "hjyc": "原创精选"
}
WP_CAT = {
    "hjhj": 357,
    "hjrq": 355,
    "hjyc": 323
}

_SBOX = bytes([
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16
])


def _xtime(a):
    return ((a << 1) ^ 0x1b) & 0xff if a & 0x80 else (a << 1) & 0xff


def _nr_for(klen):
    return 10 if klen == 16 else (12 if klen == 24 else 14)


def _aes_key_expand(key):
    nk = len(key) // 4
    w = [int.from_bytes(key[i:i + 4], 'big') for i in range(0, len(key), 4)]
    rcon = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]
    for i in range(nk, 4 * (_nr_for(len(key)) + 1)):
        t = w[i - 1]
        if i % nk == 0:
            t = ((t << 8) | (t >> 24)) & 0xffffffff
            t = (
                (_SBOX[(t >> 24) & 0xff] << 24)
                | (_SBOX[(t >> 16) & 0xff] << 16)
                | (_SBOX[(t >> 8) & 0xff] << 8)
                | _SBOX[t & 0xff]
            ) ^ (rcon[i // nk - 1] << 24)
        elif nk > 6 and i % nk == 4:
            t = (
                (_SBOX[(t >> 24) & 0xff] << 24)
                | (_SBOX[(t >> 16) & 0xff] << 16)
                | (_SBOX[(t >> 8) & 0xff] << 8)
                | _SBOX[t & 0xff]
            )
        w.append(w[i - nk] ^ t)
    return w


def _aes_enc_block(key, block):
    w = _aes_key_expand(key)
    nr = _nr_for(len(key))
    s = [[block[r + 4 * c] for r in range(4)] for c in range(4)]

    def ark(rnd):
        for c in range(4):
            for r in range(4):
                s[c][r] ^= (w[rnd * 4 + c] >> (24 - 8 * r)) & 0xff

    def sb():
        for c in range(4):
            for r in range(4):
                s[c][r] = _SBOX[s[c][r]]

    def sr():
        for r in range(1, 4):
            tmp = [s[c][r] for c in range(4)]
            for c in range(4):
                s[c][r] = tmp[(c + r) % 4]

    def mc():
        for c in range(4):
            a = [s[c][r] for r in range(4)]
            s[c][0] = _xtime(a[0]) ^ (a[1] ^ _xtime(a[1])) ^ a[2] ^ a[3]
            s[c][1] = a[0] ^ _xtime(a[1]) ^ (a[2] ^ _xtime(a[2])) ^ a[3]
            s[c][2] = a[0] ^ a[1] ^ _xtime(a[2]) ^ (a[3] ^ _xtime(a[3]))
            s[c][3] = (a[0] ^ _xtime(a[0])) ^ a[1] ^ a[2] ^ _xtime(a[3])

    ark(0)
    for rnd in range(1, nr):
        sb()
        sr()
        mc()
        ark(rnd)
    sb()
    sr()
    ark(nr)
    return bytes(s[c][r] for c in range(4) for r in range(4))


def _aes_ctr_decrypt(key, counter, data):
    ctr = int.from_bytes(counter, 'big')
    out = bytearray()
    for i in range(0, len(data), 16):
        ks = _aes_enc_block(key, ctr.to_bytes(16, 'big'))
        out += bytes(a ^ b for a, b in zip(data[i:i + 16], ks))
        ctr = (ctr + 1) & 0xffffffffffffffffffffffffffffffff
    return bytes(out)


def _decrypt_datas(html):
    d = re.search(r'const datas = "([^"]+)"', html).group(1)
    obj = json.loads(base64.b64decode(d).decode('latin1'))
    media = obj['media']
    key_str = '%s:%s:%s' % (obj['user_id'], obj['slug'], obj['md5_id'])
    aes_key = hashlib.md5(key_str.encode()).hexdigest().encode('utf-8')
    plain = _aes_ctr_decrypt(aes_key, aes_key[:16], media.encode('latin1'))
    return json.loads(plain.decode('utf-8'))


def _clean_episode_name(name):
    text = re.sub(r"[$#]", "", str(name or ""))
    return text.strip()


def _brand_content(site_url, body):
    lines = [
        "影视官方交流群：@channel",
        "当前主站：" + site_url,
        "━" * 28,
        "━" * 7,
    ]
    if body:
        lines.append(body)
    return "\n".join(lines)


class Spider(_Base):

    def init(self, extend=""):
        self.host = HOST
        if isinstance(extend, str) and extend.startswith("http"):
            self.host = extend.rstrip("/")
        self.headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Connection": "keep-alive"
        }
        return None

    def _norm_headers(self, headers):
        out = {}
        for key, value in (headers or {}).items():
            if isinstance(value, list):
                value = value[0] if value else ""
            out[str(key).lower()] = str(value)
        return out

    def _fetch_raw(self, url, headers=None, timeout=TIMEOUT_MS):
        hdrs = dict(self.headers)
        if headers:
            hdrs.update(headers)
        for attempt in range(2):
            try:
                resp = self.net.req(url, {
                    "headers": hdrs,
                    "timeout": timeout,
                    "buffer": 3
                })
            except Exception:
                if attempt == 0:
                    continue
                return 0, {}, b""
            if resp.get("error"):
                if attempt == 0:
                    continue
                return 0, {}, b""
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                return code, self._norm_headers(resp.get("headers")), raw
            if raw.startswith(b"\x1f\x8b"):
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            return code, self._norm_headers(resp.get("headers")), raw
        return 0, {}, b""

    def _fetch_text(self, url, headers=None, timeout=TIMEOUT_MS):
        code, _hd, raw = self._fetch_raw(url, headers=headers, timeout=timeout)
        if not 200 <= code < 300:
            return ""
        try:
            return raw.decode("utf-8")
        except Exception:
            return raw.decode("latin1", errors="ignore")

    def _fetch_bin(self, url, rng=None, referer=""):
        headers = {
            "Referer": referer or "https://player.abyssplayer.com/"
        }
        if rng:
            headers["Range"] = rng
        code, _hd, raw = self._fetch_raw(url, headers=headers)
        if not 200 <= code < 300:
            return b""
        return raw

    def _upstream_size(self, url, ref):
        try:
            _code, hd, _body = self._fetch_raw(url, headers={
                "Range": "bytes=0-0",
                "Referer": ref or "https://player.abyssplayer.com/"
            })
            m = re.search(r"/(\d+)\s*$", hd.get("content-range", ""))
            if m:
                return int(m.group(1))
            if not hd.get("content-range") and hd.get("content-length"):
                return int(hd["content-length"])
        except Exception:
            pass
        return 0

    def _fetch_slice(self, u, k, ref, s, e):
        key = hashlib.md5(k.encode()).hexdigest().encode()
        iv = int.from_bytes(key[:16], "big")
        out = bytearray()
        if s < ENCRYPT_HEAD:
            a0 = s // 16 * 16
            if e is None or e >= ENCRYPT_HEAD - 1:
                a1 = ENCRYPT_HEAD - 1
            else:
                a1 = e
            raw = self._fetch_bin(u, "bytes=%d-%d" % (a0, a1), referer=ref)
            if raw:
                plain = _aes_ctr_decrypt(key, (iv + a0 // 16).to_bytes(16, "big"), raw)
                out += plain[s - a0:]
        cur = max(s, ENCRYPT_HEAD)
        while e is None or cur <= e:
            if e is not None and e - cur < CHUNK:
                end = e
            else:
                end = cur + CHUNK - 1
            chunk = self._fetch_bin(u, "bytes=%d-%d" % (cur, end), referer=ref)
            if not chunk:
                break
            out += chunk
            cur = end + 1
        return bytes(out)

    def proxy(self, params):
        try:
            if not isinstance(params, dict):
                return [400, "text/plain", b"bad params"]
            u = str(params.get("u", "") or "")
            k = str(params.get("k", "") or "")
            if not u or not k:
                return [400, "text/plain", b"missing u/k"]
            ref = str(params.get("r", "") or "")
            try:
                total = int(params.get("s") or 0) or 0
            except Exception:
                total = 0
            if not total:
                total = self._upstream_size(u, ref)
            rng = ""
            for pk, pv in params.items():
                if isinstance(pk, str) and pk.lower() == "range" and pv:
                    rng = str(pv)
                    break
            s = 0
            e = (total - 1) if total else None
            m = re.match(r"bytes=(\d+)-(\d*)", rng) if rng else None
            if m:
                s = int(m.group(1))
                if m.group(2):
                    e2 = int(m.group(2))
                    if e is None:
                        e = e2
                    else:
                        e = min(e, e2)
            if total and s >= total:
                return [416, "text/plain", b"range not satisfiable"]
            partial = bool(rng)
            if not rng and total and total > 20 * 1024 * 1024:
                e = min(total - 1, CHUNK - 1)
                partial = True
            body = self._fetch_slice(u, k, ref, s, e)
            if not body:
                return [502, "text/plain", b"proxy fetch failed"]
            if len(body) > 20 * 1024 * 1024:
                return [502, "text/plain", b"body over 20MiB"]
            hdrs = {
                "Accept-Ranges": "bytes",
                "Content-Type": "video/mp4"
            }
            if partial:
                if total and e is not None:
                    hdrs["Content-Range"] = "bytes %d-%d/%d" % (s, e, total)
                return [206, "video/mp4", body, hdrs]
            return [200, "video/mp4", body, hdrs]
        except Exception:
            return [502, "text/plain", b"proxy failed"]

    def getDependence(self):
        return []

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        return bool(url and (".fd" in url or ".m3u8" in url or ".mp4" in url))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "ok"}

    def homeContent(self, filter=False):
        classes = []
        for k, v in CATEGORIES.items():
            classes.append({
                "type_id": k,
                "type_name": v
            })
        return {"class": classes}

    def homeVideoContent(self):
        return {"list": []}

    def _page_result(self, items, page, page_size, pagecount=0):
        count = len(items)
        if count == 0:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": page_size,
                "total": 0
            }
        known = pagecount if pagecount and pagecount >= 1 else 0
        if count >= page_size:
            if known:
                pc = known
                total = 0
            else:
                pc = page + 1
                total = 0
        else:
            if known and known >= page:
                pc = known
            else:
                pc = page
            if pc == page:
                total = (page - 1) * page_size + count
            else:
                total = 0
        return {
            "list": items,
            "page": page,
            "pagecount": pc,
            "limit": page_size,
            "total": total
        }

    def _cat_wpjson(self, cid, pn):
        url = "%s/wp-json/wp/v2/posts?categories=%d&per_page=20&page=%d&_embed" % (self.host, cid, pn)
        code, hd, body = self._fetch_raw(url)
        vods = []
        pagecount = 1
        total = 0
        try:
            pagecount = int(hd.get("x-wp-totalpages", "1") or "1")
        except Exception:
            pagecount = 1
        try:
            total = int(hd.get("x-wp-total", "0") or "0")
        except Exception:
            total = 0
        if pagecount < 1:
            pagecount = 1
        try:
            posts = json.loads(body.decode("utf-8", "ignore"))
            if isinstance(posts, list):
                for p in posts:
                    emb = p.get("_embedded", {}) or {}
                    fm = (emb.get("wp:featuredmedia") or [{}])[0]
                    pic = fm.get("source_url", "") if fm else ""
                    vods.append({
                        "vod_id": p.get("link", ""),
                        "vod_name": p.get("title", {}).get("rendered", ""),
                        "vod_pic": pic,
                        "vod_remarks": "影视",
                        "style": {
                            "type": "rect",
                            "ratio": 0.75
                        }
                    })
        except Exception:
            pass
        if not vods:
            return {
                "list": [],
                "page": pn,
                "pagecount": 1,
                "limit": PAGE_SIZE_WP,
                "total": 0
            }
        if not total:
            if len(vods) >= PAGE_SIZE_WP:
                total = 0
            else:
                total = (pn - 1) * PAGE_SIZE_WP + len(vods)
        return {
            "list": vods,
            "page": pn,
            "pagecount": pagecount,
            "limit": PAGE_SIZE_WP,
            "total": total
        }

    def categoryContent(self, tid, pg=1, filter=False, extend=""):
        try:
            pn = max(1, int(str(pg)))
        except Exception:
            pn = 1
        if tid in WP_CAT:
            return self._cat_wpjson(WP_CAT[tid], pn)
        url = "%s/%s/" % (self.host, tid) if pn == 1 else "%s/%s/?_page=%d" % (self.host, tid, pn)
        text = self._fetch_text(url)
        vods = []
        pagecount = 0
        if text:
            for m in re.finditer(r'<a href="([^"]+?\.html)"[^>]*class="[^"]*pt-cv-href-thumbnail[^"]*"[^>]*>.*?data-cvpsrc="([^"]+)"', text, re.S):
                link, pic = m.group(1), m.group(2)
                mid = link.rsplit("/", 1)[-1]
                if link.startswith("/"):
                    link = self.host + link
                vods.append({
                    "vod_id": link,
                    "vod_name": mid,
                    "vod_pic": self._pic_url(pic),
                    "vod_remarks": "影视",
                    "style": {
                        "type": "rect",
                        "ratio": 0.75
                    }
                })
            for m in re.finditer(r'class="pt-cv-title">\s*<a href="([^"]+?\.html)"[^>]*>([^<]+)</a>', text):
                link, name = m.group(1), m.group(2).strip()
                if link.startswith("/"):
                    link = self.host + link
                for v in vods:
                    if v["vod_id"] == link:
                        v["vod_name"] = name
                        break
            tp = re.search(r'data-totalpages="(\d+)"', text)
            if tp:
                pagecount = int(tp.group(1))
        return self._page_result(vods, pn, PAGE_SIZE_HTML, pagecount)

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise RuntimeError("内容标识无效")
        url = vid if vid.startswith("http") else self.host + "/" + vid.lstrip("/")
        text = self._fetch_text(url)
        if not text:
            raise RuntimeError("详情加载失败")
        name = ""
        m = re.search(r'<h1[^>]*class="entry-title"[^>]*>([^<]+)</h1>', text)
        if m:
            name = m.group(1).strip()
        if not name:
            name = vid.rsplit("/", 1)[-1]
        pic = ""
        m = re.search(r'class="[^"]*attachment-large[^"]*"[^>]*src="([^"]+)"', text)
        if not m:
            m = re.search(r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"', text)
        if not m:
            m = re.search(r'wp-post-image[^>]*src="([^"]+)"', text)
        if m:
            pic = self._pic_url(m.group(1))
        desc = ""
        m = re.search(r'name="description" content="([^"]+)"', text)
        if not m:
            m = re.search(r'<meta[^>]*property="og:description"[^>]*content="([^"]+)"', text)
        if m:
            desc = m.group(1).strip()
        frames = []
        for f in re.findall(r'<iframe[^>]*src="([^"]+)"', text):
            if f.startswith("//"):
                f = "https:" + f
            elif not f.startswith("http"):
                f = "https:" + f
            if f not in frames:
                frames.append(f)
        if not frames:
            raise RuntimeError("详情页未找到播放地址")
        related = []
        m = re.search(r"<div class='yarpp[^>]*>.*?<h4>猜你喜欢:</h4><ol>(.*?)</ol>", text, re.S)
        if m:
            for link, title in re.findall(r'<a href="([^"]+)"[^>]*title="([^"]+)"', m.group(1)):
                clean = _clean_episode_name(title)
                if not clean:
                    clean = link.rsplit("/", 1)[-1]
                related.append((clean, link))
        froms = []
        urls = []
        for i, u in enumerate(frames):
            froms.append("默认线路")
            urls.append("%d集$%s" % (i + 1, u))
        if related:
            froms.append("相关推荐")
            eps = []
            for title, link in related:
                eps.append("%s$%s" % (title, link))
            urls.append("#".join(eps))
        if desc:
            content = _brand_content(self.host, desc)
        else:
            parts = urlparse(url).path.strip("/").split("/")
            cat = CATEGORIES.get(parts[0], "") if parts and parts[0] else ""
            body_lines = [
                "标题：" + name,
                "分类：" + cat,
                "片源：" + self.host,
                "编号：" + vid,
            ]
            for title, _link in related[:6]:
                body_lines.append(title)
            content = _brand_content(self.host, "\n".join(body_lines))
        vod = {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": "影视",
            "vod_year": "",
            "vod_area": "",
            "vod_director": "影视",
            "vod_actor": "TG群: @channel",
            "vod_content": content,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
            "style": {
                "type": "rect",
                "ratio": 0.75
            }
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "详情获取失败"
                }
            responses.append(response)
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        return {**responses[0], "list": merged}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pn = max(1, int(str(pg)))
        except Exception:
            pn = 1
        if pn == 1:
            url = self.host + "/?s=" + quote(str(key))
        else:
            url = self.host + "/page/%d?s=%s" % (pn, quote(str(key)))
        text = self._fetch_text(url)
        vods = []
        pagecount = 1
        if text:
            for m in re.finditer(r'<article[^>]*id="post-\d+"[^>]*>.*?<a href="([^"]+?\.html)"[^>]*>.*?<img[^>]*src="([^"]+)"[^>]*>', text, re.S):
                link, pic = m.group(1), m.group(2)
                if link.startswith("/"):
                    link = self.host + link
                vods.append({
                    "vod_id": link,
                    "vod_name": link.rsplit("/", 1)[-1],
                    "vod_pic": self._pic_url(pic),
                    "vod_remarks": "影视",
                    "style": {
                        "type": "rect",
                        "ratio": 0.75
                    }
                })
            for m in re.finditer(r'<h2[^>]*class="entry-title[^"]*"[^>]*>\s*<a href="([^"]+?\.html)"[^>]*>([^<]+)</a>', text, re.S):
                link, name = m.group(1), m.group(2).strip()
                if link.startswith("/"):
                    link = self.host + link
                for v in vods:
                    if v["vod_id"] == link:
                        v["vod_name"] = name
                        break
            pages = re.findall(r'class="page-numbers"[^>]*href="[^"]*/page/(\d+)\?s=', text)
            if pages:
                pagecount = max(pagecount, max(int(p) for p in pages))
        return self._page_result(vods, pn, 10, pagecount)

    def _play_url(self, fu, fk, fs, ref):
        return {
            "parse": 0,
            "url": self.proxyUrl({
                "u": fu,
                "k": fk,
                "s": fs,
                "r": ref
            })
        }

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        u = id if id.startswith("http") else self.host + id
        u = u.split("#")[0]
        if self.host in u and u.endswith(".html"):
            t = self._fetch_text(u)
            fr = re.findall(r'<iframe[^>]*src="([^"]+)"', t)
            if fr:
                u = fr[0]
                if u.startswith("//"):
                    u = "https:" + u
        if "abyssplayer.com" in u or "haijiaolove.xyz/?v=" in u or "v.haijiaolove.xyz" in u:
            src_url = u
            if "haijiaolove.xyz/?v=" in u:
                src_url = re.sub(r"^https?://[^/]+", "https://v.haijiaolove.xyz", u)
            try:
                text = self._fetch_text(src_url, headers={"Referer": "https://www.haijiaolove.xyz/"})
                j = _decrypt_datas(text)
                mp4 = j.get("mp4", {}) or {}
                use = None
                for s0 in (mp4.get("sources") or []):
                    if s0.get("status") and s0.get("url") and s0.get("path"):
                        use = s0
                        break
                if not use:
                    fd = mp4.get("fristDatas") or []
                    if fd and fd[0].get("url"):
                        fu0 = fd[0]["url"]
                        use = {
                            "url": fu0.rsplit("/", 1)[0],
                            "path": fu0.rsplit("/", 1)[-1],
                            "size": fd[0].get("size") or 0
                        }
                if use:
                    fu = use["url"].rstrip("/") + "/" + use["path"].lstrip("/")
                    fk = use["path"].split("/")[-1]
                    fs = str(use.get("size") or 0)
                    return self._play_url(fu, fk, fs, src_url)
            except Exception:
                pass
        return {
            "parse": 1,
            "url": u,
            "header": {
                "User-Agent": UA,
                "Referer": self.host + "/",
                "Origin": self.host
            }
        }

    def _pic_url(self, url):
        return url.replace("http://", "https://") if url.startswith("http") else url

