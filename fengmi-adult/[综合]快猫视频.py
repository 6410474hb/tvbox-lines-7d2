# 快猫视频18 FongMi 爬虫 v1.0.0（Rocky，2026-12-17）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import gzip
import hashlib
import json
import re
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_API = ("http"+"s://api.ikz66r8.xyz")
_SITE = ('ht'+'tps://www.mwx43zd.xyz')
_STREAM = ('https://'+'xkm.m3.arvfiss.top')
_KEY = b"x;j/6olSp})&{ZJD"
_IV = b"znbV%$JN5olCpt<c"
_SALT = 'ohI}-bFpD*z8)W7~REusVa]U`YKQ=[C1&XZ."n5:dl<{?@J6NkO+f%c^"$tevxB>j2M_9;G#y3Tw|gL/HS,Pqr0!Ami(49Y_.~Tan#z{5ZLO,_E(7!vJ^HC5_{Xq5$z*'
_PAGE_SIZE = 40
_UA = ("Mozilla"+"/5.0")

_AES_SBOX = (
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
)
_AES_INV_SBOX = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_v] = _i
_AES_INV_SBOX = tuple(_AES_INV_SBOX)
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _aes_xtime(a):
    return (((a << 1) ^ 0x1b) & 0xff) if (a & 0x80) else ((a << 1) & 0xff)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍


def _aes_gmul(a, b):
    p = 0
    while b:
        if b & 1:
            p ^= a
        a = _aes_xtime(a)
        b >>= 1
    return p


_AES_M02 = tuple(_aes_gmul(i, 0x02) for i in range(256))
_AES_M03 = tuple(_aes_gmul(i, 0x03) for i in range(256))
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
            t = [t[k] ^ ek[-16 + k] for k in range(4)]
            ek += t
    return [ek[i:i + 16] for i in range(0, 176, 16)]


_RK = _aes_expand_key(_KEY)


def _aes_encrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[0])]
    for r in range(1, 11):
        s = [_AES_SBOX[b] for b in s]
        s = [s[0], s[5], s[10], s[15], s[4], s[9], s[14], s[3],
             s[8], s[13], s[2], s[7], s[12], s[1], s[6], s[11]]
        if r < 10:
            o = [0] * 16
            for c in range(4):
                a0, a1, a2, a3 = s[c * 4], s[c * 4 + 1], s[c * 4 + 2], s[c * 4 + 3]
                o[c * 4] = _AES_M02[a0] ^ _AES_M03[a1] ^ a2 ^ a3
                o[c * 4 + 1] = a0 ^ _AES_M02[a1] ^ _AES_M03[a2] ^ a3
                o[c * 4 + 2] = a0 ^ a1 ^ _AES_M02[a2] ^ _AES_M03[a3]
                o[c * 4 + 3] = _AES_M03[a0] ^ a1 ^ a2 ^ _AES_M02[a3]
            s = o
        s = [a ^ b for a, b in zip(s, rk[r])]
    return bytes(s)


def _aes_decrypt_block(blk, rk):
    s = [a ^ b for a, b in zip(blk, rk[10])]
    for r in range(9, 0, -1):
        s = [s[0], s[13], s[10], s[7], s[4], s[1], s[14], s[11],
             s[8], s[5], s[2], s[15], s[12], s[9], s[6], s[3]]
        s = [_AES_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c * 4], s[c * 4 + 1], s[c * 4 + 2], s[c * 4 + 3]
            o[c * 4] = _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3]
            o[c * 4 + 1] = _AES_M09[a0] ^ _AES_M0E[a1] ^ _AES_M0B[a2] ^ _AES_M0D[a3]
            o[c * 4 + 2] = _AES_M0D[a0] ^ _AES_M09[a1] ^ _AES_M0E[a2] ^ _AES_M0B[a3]
            o[c * 4 + 3] = _AES_M0B[a0] ^ _AES_M0D[a1] ^ _AES_M09[a2] ^ _AES_M0E[a3]
        s = o
    s = [s[0], s[13], s[10], s[7], s[4], s[1], s[14], s[11],
         s[8], s[5], s[2], s[15], s[12], s[9], s[6], s[3]]
    s = [_AES_INV_SBOX[b] for b in s]
    return bytes(a ^ b for a, b in zip(s, rk[0]))


def _enc_text(text):
    data = text.encode("utf-8")
    pad = 16 - len(data) % 16
    data += bytes([pad]) * pad
    out = b""
    prev = _IV
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        prev = _aes_encrypt_block(blk, _RK)
        out += prev
    return out.hex().upper()


def _dec_text(hexs):
    raw = bytes.fromhex(hexs.strip())
    if not raw or len(raw) % 16:
        raise RuntimeError(('a'+'pi response not aes hex'))
    out = bytearray()
    prev = _IV
    for i in range(0, len(raw), 16):
        blk = _aes_decrypt_block(raw[i:i + 16], _RK)
        out += bytes(a ^ b for a, b in zip(blk, prev))
        prev = raw[i:i + 16]
    pad = out[-1]
    if 1 <= pad <= 16 and bytes(out[-pad:]) == bytes([pad]) * pad:
        del out[-pad:]
    if out[:2] == b"\x1f\x8b":
        out = bytearray(gzip.decompress(bytes(out)))
    return bytes(out).decode("utf-8")


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.api = _API
        self.siteUrl = _SITE
        self.stream = _STREAM
        self._items = {}

    def init(self, extend=""):
        opts = {}
        if isinstance(extend, dict):
            opts = extend
        elif extend:
            try:
                opts = json.loads(extend)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            except Exception:
                opts = {}
        if isinstance(opts, dict):
            if opts.get("api"):
                self.api = str(opts["api"]).rstrip("/")
            if opts.get("site"):
                self.siteUrl = str(opts["site"]).rstrip("/")
            if opts.get("stream"):
                self.stream = str(opts["stream"]).rstrip("/")
        return None

    def _api_request(self, path, params):
        params = dict(params)
        q = "&".join(
            urllib.parse.quote(str(k), safe="") + "=" + urllib.parse.quote(str(params[k]), safe="")
            for k in sorted(params)
        )
        params[('s'+'ignature')] = hashlib.md5((q + _SALT).encode("utf-8")).hexdigest().upper()
        form = {
            "data": _enc_text(json.dumps(params, separators=(",", ":"))),
            ('device_'+'version'): "h5",
            ("dev"+"ice_type"): "",
            ('version_'+'code'): "1.0",
            "device": "h5",
            ("api_t"+"oken"): "",
            "c_name": ("deve"+"loper-default"),
        }
        return self.api + path, {
            "method": "POST",
            "postType": "form",
            "data": form,
            "headers": {
                ("Conten"+"t-Type"): ("applic"+"ation/x-www-form-urlencoded; charset=UTF-8"),
                ("Us"+"er-Agent"): _UA,
                "Origin": self.siteUrl,
                "Referer": self.siteUrl + "/",
            },
            "timeout": 8_000,
            "buffer": 3,
        }

    def _api_decode(self, resp):
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %s" % code)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        data = json.loads(_dec_text(raw.decode("utf-8", "ignore")))
        if not isinstance(data, dict):
            raise RuntimeError(('api'+' response not object'))
        return data

    def _api(self, path, params):
        url, options = self._api_request(path, params)
        return self._api_decode(self.net.req(url, options))

    def _cover(self, cover):
        cover = str(cover or "")
        return re.sub(r"^(https?://[^/]+)//+", r"\1/", cover)

    def _cover_date(self, cover):
        parts = str(cover or "").split("/cover/")
        if len(parts) < 2:
            return ""
        return parts[1].split("/", 1)[0]

    def _cover_stream(self, cover):
        cover = str(cover or "")
        if ("vip.c"+"over") in cover:
            return cover.rsplit(".", 1)[0] + ".mp4"
        if "/cover/" in cover:
            path = cover.split("/cover/", 1)[1].rsplit(".", 1)[0]
            return self.stream + ('/upl'+'oads/video/') + path + ('_wm.mp4'+'/index.m3u8')
        return ""

    def _remember(self, x):
        vid = str(x.get("id") or "")
        if not vid:
            return
        item = {
            "id": vid,
            "title": str(x.get("title") or ""),
            "cover": self._cover(x.get("cover")),
            "gold": x.get("gold") or 0,
            "nickname": str(x.get("nickname") or ""),
            ("play_"+"time"): str(x.get(('play_t'+'ime')) or ""),
        }
        self._items[vid] = item
        try:
            self.local.set("item_" + vid, item)
        except Exception:
            pass

    def _cached(self, vid):
        vid = str(vid)
        if vid in self._items:
            return self._items[vid]
        try:
            item = self.local.get("item_" + vid, None)
        except Exception:
            item = None
        if isinstance(item, dict) and item.get("cover"):
            self._items[vid] = item
            return item
        return {}

    def _card(self, x):
        vid = str(x.get("id") or "")
        title = str(x.get("title") or vid).replace("$", " ").replace("#", " ")
        meta = []
        if x.get("gold"):
            meta.append(str(x["gold"]) + "金币")
        if x.get(("play_tim"+"e")):
            meta.append(str(x[("p"+"lay_time")]))
        if x.get("nickname"):
            meta.append(str(x["nickname"]))
        remarks = "蝴蝶影视 | " + " ".join(meta) if meta else "蝴蝶影视"
        ratio = 1.78
        try:
            w = float(x.get("width") or 0)
            h = float(x.get("height") or 0)
            if w > 0 and h > 0:
                ratio = round(w / h, 2)
        except Exception:
            ratio = 1.78
        cover = self._cover(x.get("cover"))
        pic = self.proxyUrl({"type": "img", "url": cover}) if cover else ""
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            ('v'+'od_remarks'): remarks,
            "style": {"type": "rect", "ratio": ratio},
        }

    def _list_raw(self, tid, page, extend):
        if str(tid) == "vip":
            tag = str((extend or {}).get("tag") or "31")
            try:
                tag_id = int(tag)
            except Exception:
                tag_id = 31
            params = {"type": 10, "page": page, "perPage": _PAGE_SIZE, "tag_id": tag_id}
        else:
            try:
                typ = int(tid)
            except Exception:
                raise RuntimeError(('un'+'known category %s') % tid)
            api_page = page + 269 if typ == 9 else page
            params = {"type": typ, "page": api_page, "perPage": _PAGE_SIZE}
        data = self._api(("/ap"+"i/video/index"), params)
        if data.get("code") != 200:
            raise RuntimeError(str(data.get("msg") or data.get("message") or ("li"+"st failed")))
        lst = ((data.get("data") or {}).get(("video_li"+"st")) or [])
        return lst if isinstance(lst, list) else []

    def _cards(self, raw):
        cards = []
        for x in raw:
            if not isinstance(x, dict) or x.get("type") != 1:
                continue
            if x.get("gold") and self._cover_date(x.get("cover")) > "20261019":
                continue
            if not str(x.get("id") or "") or not x.get("cover"):
                continue
            self._remember(x)
            cards.append(self._card(x))
        return cards

    def homeContent(self, filter):
        result = {
            "class": [
                {"type_id": "2", ('typ'+'e_name'): "最新"},
                {"type_id": "9", ("type_nam"+"e"): "付费"},
                {"type_id": "vip", ('type_nam'+'e'): "VIP专享"},
                {"type_id": "1", ('type_na'+'me'): "精选"},
                {"type_id": "11", ('type_nam'+'e'): "原创"},
                {"type_id": "3", ('typ'+'e_name'): "热门"},
            ]
        }
        if filter:
            tags = [31, 16, 30, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 14, 15, 17]
            result["filters"] = {
                "vip": [
                    {
                        "key": "tag",
                        "name": "标签",
                        "init": "31",
                        "value": [{"n": "标签" + str(t), "v": str(t)} for t in tags],
                    }
                ]
            }
        return result

    def homeVideoContent(self):
        raw = self._list_raw("1", 1, {})
        return {"list": self._cards(raw)}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        raw = self._list_raw(str(tid), page, extend if isinstance(extend, dict) else {})
        cards = self._cards(raw)
        if not raw:
            return {"list": [], "page": page, ("pagec"+"ount"): 1, "limit": _PAGE_SIZE, "total": 0}
        pagecount = page + 1
        return {
            "list": cards,
            "page": page,
            ('page'+'count'): pagecount,
            "limit": _PAGE_SIZE,
            "total": pagecount * _PAGE_SIZE,
        }

    def _info(self, vid):
        data = self._api(('/api/vi'+'deo/info'), {"video_id": int(vid)})
        code = data.get("code")
        msg = str(data.get("msg") or data.get("message") or "")
        if code == 200:
            vi = ((data.get("data") or {}).get(("video"+"_info")) or {})
            return vi if isinstance(vi, dict) else {}, ""
        if code == 401:
            return {}, msg
        raise RuntimeError(msg or ('info f'+'ailed code %s') % code)

    def _content(self, title, vid, body, note):
        lines = [
            "🦋 蝴蝶影视官方交流群：@tvshare23",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        if note:
            lines.append(note)
        if body:
            lines.append(str(body)[:2_000])
        else:
            lines.append("标题：" + title)
            lines.append("分类：快猫视频")
            lines.append("片源：" + self.siteUrl)
            lines.append("编号：" + str(vid))
        return "\n".join(lines)

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid.isdigit():
            return None
        vi, msg = self._info(vid)
        cached = self._cached(vid)
        if not vi and not cached:
            return None
        title = str(vi.get("title") or cached.get("title") or vid)
        title = title.replace("$", " ").replace("#", " ")
        cover = self._cover(vi.get("cover") or cached.get("cover"))
        nickname = str(vi.get("nickname") or cached.get("nickname") or "")
        actor = (nickname + " 🦋 TG群: @tvshare23") if nickname else "🦋 TG群: @tvshare23"
        note = ""
        remarks = "蝴蝶影视"
        if not vi and msg:
            note = msg
            remarks = "蝴蝶影视 | " + msg
        elif vi.get("gold") and str(vi.get("gold")) != "0":
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            remarks = "蝴蝶影视 | " + str(vi.get("gold")) + "金币"
        pic = self.proxyUrl({"type": "img", "url": cover}) if cover else ""
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": cover,
            ("vod_bac"+"kground"): cover,
            ('v'+'od_banner'): cover,
            ('v'+'od_actor'): actor,
            ('vod_dir'+'ector'): "🦋 蝴蝶影视",
            ("vod"+"_remarks"): remarks,
            ('vod_cont'+'ent'): self._content(title, vid, vi.get(("descr"+"iption")), note),
            ("vod_"+"play_from"): "蝴蝶专线",
            ("vod_pl"+"ay_url"): "正片$" + vid,
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        missing = []
        for video_id in ids:
            vod = self._detail(video_id)
            if vod is None:
                missing.append(str(video_id))
            else:
                vods.append(vod)
        if missing:
            if len(ids) == 1:
                return {"list": []}
            return {"list": [], "msg": "视频不存在或已冻结删除：" + ",".join(missing)}
        return {"list": vods}

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip().lower()
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        cards = []
        seen = set()
        answered = False
        last_err = None
        requests = []
        for tid in ("1", "2", "11", "3"):
            url, options = self._api_request(
                ("/api/v"+"ideo/index"),
                {"type": int(tid), "page": page, "perPage": _PAGE_SIZE},
            )
            requests.append({"url": url, "options": options})
        try:
            responses = self.net.batch(requests, 4)
        except Exception as e:
            raise e
        for resp in responses:
            try:
                data = self._api_decode(resp)
                if data.get("code") != 200:
                    raise RuntimeError(str(data.get("msg") or ("se"+"arch list failed")))
                raw = ((data.get("data") or {}).get(("video"+"_list")) or [])
            except Exception as e:
                last_err = e
                continue
            answered = True
            for x in raw:
                if not isinstance(x, dict) or x.get("type") != 1:
                    continue
                if x.get("gold") and self._cover_date(x.get("cover")) > "20261019":
                    continue
                vid = str(x.get("id") or "")
                if not vid or vid in seen or not x.get("cover"):
                    continue
                if keyword and keyword not in str(x.get("title") or "").lower():
                    continue
                seen.add(vid)
                self._remember(x)
                cards.append(self._card(x))
        if not answered:
            raise last_err if last_err else RuntimeError(("sear"+"ch failed"))
        if not cards and page > 1:
            return {"list": [], "page": page, ('p'+'agecount'): 1, "limit": _PAGE_SIZE, "total": 0}
        pagecount = page + 1
        return {
            "list": cards,
            "page": page,
            ("pageco"+"unt"): pagecount,
            "limit": _PAGE_SIZE,
            "total": pagecount * _PAGE_SIZE,
        }

    def playerContent(self, flag, id, vipFlags):
        vid = str(id or "").strip()
        if not vid.isdigit():
            return {"parse": 0, "msg": "播放编号无效"}
        url = ""
        definitive = ""
        last_err = None
        try:
            vi, msg = self._info(vid)
            if vi:
                url = str(vi.get("m3u8_url") or vi.get(("vip_"+"m3u8_url")) or "")
                if not url:
                    url = self._cover_stream(vi.get("cover"))
                if not url:
                    url = str(vi.get(('no'+'rmal_url')) or vi.get("vip_url") or "")
            else:
                definitive = msg
        except Exception as e:
            last_err = e
        if not url:
            cached = self._cached(vid)
            if cached:
                url = self._cover_stream(cached.get("cover"))
        if not url:
            if definitive:
                return {"parse": 0, "msg": definitive}
            if last_err is not None:
                raise last_err
            return {"parse": 0, "msg": "未取到播放地址"}
        url = url.replace(('://xkmts'+'.djycmc.com/'), ("://xkm."+"m3.arvfiss.top/"))
        return {"parse": 0, "url": url, "header": {('U'+'ser-Agent'): _UA}}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def proxy(self, params):
        url = str((params or {}).get("url") or "")
        if not url.startswith("http"):
            return [404, ('t'+'ext/plain'), b"not found"]
        resp = self.net.req(url, {
            "headers": {('User-Ag'+'ent'): _UA, "Referer": self.siteUrl + "/"},
            "timeout": 0X1F40,
            "buffer": 3,
        })
        if resp.get("error"):
            return [502, ("te"+"xt/plain"), str(resp.get("error")).encode("utf-8")]
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not 200 <= code < 300 or not raw:
            return [502, ("text/pla"+"in"), b"upstream %s" % code]
        if len(raw) > 20 * 1024 * 0X400:
            return [502, ("text/pla"+"in"), b"image too large"]
        if raw[:3] == b"\xff\xd8\xff":
            mime = ('image/jp'+'eg')
        elif raw[:8] == b"\x89PNG\r\n\x1a\n":
            mime = ('image/p'+'ng')
        elif raw[:4] == b"GIF8":
            mime = ('image/gi'+'f')
        elif raw[:4] == b"RIFF":
            mime = ('ima'+'ge/webp')
        else:
            return [502, ("text/"+"plain"), b"not image"]
        return [200, mime, raw]

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return ".m3u8" in low or ".mp4" in low

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url):
        return ""

    def destroy(self):
        self._items = {}
        return None

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
