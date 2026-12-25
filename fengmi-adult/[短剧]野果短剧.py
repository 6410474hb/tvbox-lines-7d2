# 野果短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import base64
import json
import re
import urllib.parse
from urllib.parse import urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 14
SEARCH_PAGE_SIZE = 10


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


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
_AES_INV = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV[_v] = _i
_AES_RCON = (0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36)


def _aes_xtime(x):
    return ((x << 1) ^ (0x1b if x & 0x80 else 0)) & 0xff


def _aes_gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _aes_xtime(a)
        b >>= 1
    return r


def _aes_expand_key(key):
    w = list(key)
    r = 0
    while len(w) < 176:
        t = w[-4:]
        if len(w) % 16 == 0:
            t = [_AES_SBOX[t[1]] ^ _AES_RCON[r], _AES_SBOX[t[2]], _AES_SBOX[t[3]], _AES_SBOX[t[0]]]
            r += 1
        for i in range(4):
            w.append(w[-16] ^ t[i])
    return w


def _aes_decrypt_block(w, block):
    s = [block[i] ^ w[160 + i] for i in range(16)]
    for rnd in range(9, 0, -1):
        t = [0] * 16
        for row in range(4):
            for col in range(4):
                t[col * 4 + row] = s[((col - row) % 4) * 4 + row]
        s = [_AES_INV[b] for b in t]
        s = [s[i] ^ w[rnd * 16 + i] for i in range(16)]
        o = [0] * 16
        for col in range(4):
            a0, a1, a2, a3 = s[col * 4], s[col * 4 + 1], s[col * 4 + 2], s[col * 4 + 3]
            o[col * 4] = _aes_gmul(a0, 14) ^ _aes_gmul(a1, 11) ^ _aes_gmul(a2, 13) ^ _aes_gmul(a3, 9)
            o[col * 4 + 1] = _aes_gmul(a0, 9) ^ _aes_gmul(a1, 14) ^ _aes_gmul(a2, 11) ^ _aes_gmul(a3, 13)
            o[col * 4 + 2] = _aes_gmul(a0, 13) ^ _aes_gmul(a1, 9) ^ _aes_gmul(a2, 14) ^ _aes_gmul(a3, 11)
            o[col * 4 + 3] = _aes_gmul(a0, 11) ^ _aes_gmul(a1, 13) ^ _aes_gmul(a2, 9) ^ _aes_gmul(a3, 14)
        s = o
    t = [0] * 16
    for row in range(4):
        for col in range(4):
            t[col * 4 + row] = s[((col - row) % 4) * 4 + row]
    s = [_AES_INV[b] for b in t]
    s = [s[i] ^ w[i] for i in range(16)]
    return bytes(s)


def _aes_cbc_decrypt(key_str, iv_str, cipher_b64):
    try:
        key = key_str.encode("utf-8")
        iv = iv_str.encode("utf-8")
        data = base64.b64decode(cipher_b64)
        if not data or len(data) % 16 != 0:
            return ""
        w = _aes_expand_key(key)
        out = bytearray()
        prev = iv
        for i in range(0, len(data), 16):
            blk = data[i:i + 16]
            dec = _aes_decrypt_block(w, blk)
            out += bytes(dec[j] ^ prev[j] for j in range(16))
            prev = blk
        if out:
            pad = out[-1]
            if 0 < pad <= 16:
                del out[len(out) - pad:]
        return bytes(out).decode("utf-8", "replace")
    except Exception:
        return ""


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "野果短剧"
        self.siteUrl = "https://www.yeguodj.com"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "野果专线"
        self.posterRatio = 0.75
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        self.options = {}
        self.home_cache = None
        self.placeholder = "https://dummyimage.com/600x800/1e293b/ffffff.png&text=NO_COVER"
        self.coverProxy = "https://huangguo.wulii.de5.net"
        self.coverToken = "hg8f3a2c91b7e04d6a"
        self.apiKey = "2acf7e91e9864673"
        self.apiIv = "1c29882d3ddfcfd6"
        self.classes = [
            {"type_id": "explore", "type_name": "发现"},
            {"type_id": "rank", "type_name": "排行榜"},
            {"type_id": "bg39", "type_name": "校园"},
            {"type_id": "bg40", "type_name": "都市"},
            {"type_id": "bg41", "type_name": "年代"},
            {"type_id": "bg43", "type_name": "古代"},
            {"type_id": "bg44", "type_name": "玄幻"},
            {"type_id": "bg45", "type_name": "末世"},
            {"type_id": "bg46", "type_name": "灵异"},
            {"type_id": "st23", "type_name": "禁忌伦理"},
            {"type_id": "st24", "type_name": "职场反差"},
            {"type_id": "st25", "type_name": "改造调教"},
            {"type_id": "st26", "type_name": "出轨绿帽"},
            {"type_id": "st27", "type_name": "高H剧情"},
            {"type_id": "st28", "type_name": "后宫多人"},
            {"type_id": "st29", "type_name": "逆袭系统"},
            {"type_id": "th7", "type_name": "野果原创"},
            {"type_id": "th8", "type_name": "真人短剧"},
            {"type_id": "th9", "type_name": "魔改漫剧"},
            {"type_id": "th10", "type_name": "网红改编"},
            {"type_id": "th11", "type_name": "PMV裸舞"},
            {"type_id": "th47", "type_name": "成人综艺"},
            {"type_id": "th50", "type_name": "精品里番"},
            {"type_id": "th54", "type_name": "3D同人"}
        ]
        self.bgMap = {"bg39": 39, "bg40": 40, "bg41": 41, "bg43": 43, "bg44": 44, "bg45": 45, "bg46": 46}
        self.settingMap = {"st23": 23, "st24": 24, "st25": 25, "st26": 26, "st27": 27, "st28": 28, "st29": 29}
        self.themeMap = {"th7": 7, "th8": 8, "th9": 9, "th10": 10, "th11": 11, "th47": 47, "th50": 50, "th54": 54}
        self.timeValues = [1, 2, 3, 4]
        self.recommendValues = [1, 2]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        self.home_cache = None
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".ts", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.home_cache = None
        return None

    def _headers(self):
        return {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl,
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json;charset=UTF-8"
        }

    def _sleep(self):
        try:
            self.net.sleep(500)
        except Exception:
            pass

    def _fetch(self, url, body):
        urls = [url]
        if url.startswith("https://"):
            urls.append("http://" + url[8:])
        for u in urls:
            for attempt in range(3):
                options = {
                    "method": "POST",
                    "postType": "json",
                    "data": body or {},
                    "headers": self._headers(),
                    "timeout": TIMEOUT_MS
                }
                try:
                    resp = self.net.req(u, options)
                except Exception:
                    self._sleep()
                    continue
                if resp.get("error"):
                    self._sleep()
                    continue
                if not 200 <= resp.get("code", 0) < 300:
                    self._sleep()
                    continue
                raw = resp.get("content")
                if isinstance(raw, bytes):
                    raw = raw.decode("utf-8", "replace")
                text = str(raw or "")
                if text.strip():
                    try:
                        parsed = json.loads(text)
                    except Exception:
                        parsed = None
                    if isinstance(parsed, dict):
                        return text
                self._sleep()
        return ""

    def _api_post(self, path, body):
        text = self._fetch(self.siteUrl + "/api.php" + path, body)
        if not text:
            return {}
        try:
            obj = json.loads(text)
        except Exception:
            return {}
        if not isinstance(obj, dict):
            return {}
        data = obj.get("data")
        if isinstance(data, str) and len(data) > 20:
            plain = _aes_cbc_decrypt(self.apiKey, self.apiIv, data)
            if plain:
                try:
                    obj["data"] = json.loads(plain)
                except Exception:
                    pass
        return obj

    def _unwrap(self, res):
        if not isinstance(res, dict):
            return {}
        x = res.get("data") if res.get("data") is not None else res
        if isinstance(x, dict) and isinstance(x.get("data"), dict):
            return x["data"]
        return x if isinstance(x, dict) else {}

    def _api_msg(self, inner):
        if isinstance(inner, dict) and inner.get("status") == 0:
            msg = str(inner.get("msg") or "").strip()
            if msg:
                return msg
        return ""

    def _api_call(self, path, body):
        res = {}
        inner = {}
        msg = ""
        for attempt in range(3):
            res = self._api_post(path, body)
            if not res:
                return res, {}, ""
            inner = self._unwrap(res)
            if isinstance(inner, dict) and inner.get("video_id") is None and isinstance(inner.get("data"), dict):
                inner = inner["data"]
            if not isinstance(inner, dict):
                inner = {}
            msg = self._api_msg(inner)
            if msg != "参数错误":
                return res, inner, msg
            if attempt < 2:
                self._sleep()
        return res, inner, msg

    def _strip_tags(self, text):
        if not text:
            return ""
        s = str(text)
        s = re.sub(r"<[^>]+>", "", s)
        s = s.replace("&nbsp;", " ").replace("&amp;", "&").replace("&quot;", '"')
        s = s.replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", s).strip()

    def _remarks(self, meta):
        clean = self._strip_tags(meta).replace("\r", " ").replace("\n", " ").replace("\t", " ").strip()
        clean = re.sub(r"\s+", " ", clean)
        return format_remarks(self.brandName, clean)

    def _pic(self, pic_url):
        p = str(pic_url or "").strip()
        if not p:
            return self.placeholder
        if p.startswith("//"):
            p = "https:" + p
        elif p.startswith("/"):
            p = self.siteUrl + p
        sep = "&" if "?" in self.coverProxy else "?"
        return (self.coverProxy + sep + "url=" + urllib.parse.quote(p, safe="")
                + "&token=" + urllib.parse.quote(self.coverToken, safe=""))

    def _card(self, it):
        if not isinstance(it, dict):
            return None
        raw_id = it.get("video_id") if it.get("video_id") is not None else it.get("id")
        vid = str(raw_id or "").strip()
        if not vid:
            return None
        title = str(it.get("title") or it.get("video_title") or it.get("name") or vid).strip()
        raw_pic = str(it.get("cover") or it.get("cover_img") or it.get("pic") or "").strip()
        ep = it.get("episode_count") or it.get("episodes") or it.get("total_serial") or ""
        remark = str(it.get("update_status") or it.get("serialize_status_text") or "").strip()
        if not remark and ep:
            remark = "更新至" + str(ep) + "集"
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(raw_pic),
            "vod_remarks": self._remarks(remark),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }

    def _card_list(self, payload):
        inner = self._unwrap(payload)
        arr = []
        if isinstance(inner, dict):
            if isinstance(inner.get("list"), list):
                arr = inner["list"]
            elif isinstance(inner.get("top_list"), list):
                arr = inner["top_list"]
        out = []
        for it in arr:
            card = self._card(it)
            if card:
                out.append(card)
        return out

    def _precise_int(self, value):
        if isinstance(value, bool):
            return 0
        if isinstance(value, int):
            return value
        text = str(value or "").strip()
        if re.match(r"^\d+$", text):
            return int(text)
        return 0

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page, page_size=PAGE_SIZE):
        return {"list": [], "page": page, "pagecount": 1, "limit": page_size, "total": 0}

    def _list_result(self, res, page, page_size=PAGE_SIZE):
        items = self._card_list(res)
        if not items:
            return self._empty(page, page_size)
        inner = self._unwrap(res)
        total = self._precise_int(inner.get("total")) if isinstance(inner, dict) else 0
        if total > 0:
            pagecount = (total + page_size - 1) // page_size
            if pagecount < page:
                pagecount = page
        elif isinstance(inner, dict) and inner.get("has_more") is False:
            pagecount = page
        else:
            pagecount = page + 1
        return {"list": items, "page": page, "pagecount": pagecount, "limit": page_size, "total": total}

    def _filter_rows(self):
        return [
            {
                "key": "time", "name": "时间", "init": "",
                "value": [
                    {"n": "全部", "v": ""},
                    {"n": "7天内", "v": "1"},
                    {"n": "14天内", "v": "2"},
                    {"n": "30天内", "v": "3"},
                    {"n": "90天内", "v": "4"}
                ]
            },
            {
                "key": "recommend", "name": "推荐", "init": "",
                "value": [
                    {"n": "全部", "v": ""},
                    {"n": "最新", "v": "1"},
                    {"n": "最热", "v": "2"}
                ]
            }
        ]

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            filters = {}
            for item in self.classes:
                if item["type_id"] != "rank":
                    filters[item["type_id"]] = self._filter_rows()
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        if self.home_cache is not None:
            return {"list": self.home_cache}
        res = self._api_post("/api/home/homePage", {})
        inner = self._unwrap(res)
        combined = []
        if isinstance(inner, dict):
            if isinstance(inner.get("top_list"), list):
                combined.extend(inner["top_list"])
            mods = inner.get("modules") if isinstance(inner.get("modules"), dict) else {}
            mod_list = mods.get("list") if isinstance(mods.get("list"), list) else []
            for mod in mod_list:
                if isinstance(mod, dict):
                    if isinstance(mod.get("list"), list):
                        combined.extend(mod["list"])
                    elif mod.get("video_id"):
                        combined.append(mod)
        seen = set()
        items = []
        for raw in combined:
            card = self._card(raw)
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                items.append(card)
                if len(items) >= PAGE_SIZE:
                    break
        if not items:
            items = self._card_list(self._api_post("/api/theater/exploreList", {"page": 1, "limit": PAGE_SIZE}))
        self.home_cache = items
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "explore")
        if cid == "rank":
            res = self._api_post("/api/theater/videoRank", {"page": page, "limit": PAGE_SIZE})
            return self._list_result(res, page)
        body = {"page": page, "limit": PAGE_SIZE}
        if cid in self.bgMap:
            body["background"] = self.bgMap[cid]
        elif cid in self.settingMap:
            body["setting"] = self.settingMap[cid]
        elif cid in self.themeMap:
            body["theme"] = self.themeMap[cid]
        extend = extend if isinstance(extend, dict) else {}
        time_value = self._precise_int(extend.get("time"))
        if time_value in self.timeValues:
            body["time"] = time_value
        recommend_value = self._precise_int(extend.get("recommend"))
        if recommend_value in self.recommendValues:
            body["recommend"] = recommend_value
        res = self._api_post("/api/theater/exploreList", body)
        return self._list_result(res, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        if not str(key or "").strip():
            return self._empty(page, SEARCH_PAGE_SIZE)
        res = self._api_post("/api/search/result", {"keyword": str(key), "page": page})
        return self._list_result(res, page, SEARCH_PAGE_SIZE)

    def _vid_value(self, vid):
        if re.match(r"^\d+$", str(vid)):
            return int(vid)
        return vid

    def _banned(self, text):
        if "导演" in text:
            return True
        if "解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text):
            return True
        return False

    def _clean_desc(self, value):
        raw = str(value if value is not None else "")
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = self._strip_tags(line)
            if text and not self._banned(text):
                kept.append(text)
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        text = self._strip_tags(value)
        text = text.replace("导演", "导·演")
        return re.sub(r"\s+", " ", text).strip()

    def _structured_body(self, parts):
        clean_parts = []
        for part in parts:
            text = self._summary_field(part)
            if text:
                clean_parts.append(text)
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            kept = [p for p in clean_parts if not self._banned(p)]
            if len(kept) == len(clean_parts):
                clean_parts = clean_parts[:-1]
            else:
                clean_parts = kept
        return ""

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary(self, title, desc, vid, related_names):
        lines = self._brand_block()
        clean_desc = self._clean_desc(desc)
        if clean_desc:
            lines.append(clean_desc)
            return "\n".join(lines)
        parts = ["标题：%s" % title]
        parts.append("片源：%s" % self.lineName)
        parts.append("编号：%s" % vid)
        names = []
        for name in related_names[:6]:
            clean_name = self._summary_field(name)
            if clean_name:
                names.append(clean_name)
        if names:
            parts.append("相关推荐：%s" % "、".join(names))
        body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            raise ValueError("empty video id")
        res, info, msg = self._api_call("/api/playlet/detail", {"video_id": self._vid_value(vid)})
        if not res:
            raise RuntimeError("详情请求失败")
        if msg == "参数错误":
            raise RuntimeError("详情接口异常：参数错误")
        if msg:
            raise ValueError(msg)
        if info.get("video_id") is None and not info.get("title"):
            raise RuntimeError("详情接口异常")
        title = str(info.get("title") or info.get("name") or "").strip()
        if not title:
            raise RuntimeError("详情接口异常：缺少标题")
        raw_pic = str(info.get("cover") or info.get("cover_img") or "").strip()
        raw_desc = str(info.get("description") or info.get("intro") or "").strip()
        eps = info.get("episodes") if isinstance(info.get("episodes"), list) else []
        episodes = []
        for i, ep in enumerate(eps):
            if not isinstance(ep, dict):
                continue
            ep_no = str(ep.get("sort") or ep.get("episode") or (i + 1)).strip()
            ep_title = str(ep.get("title") or ("第" + ep_no + "集")).strip()
            ep_title = re.sub(r"[$#\r\n\t]+", "", ep_title)
            if not ep_title:
                ep_title = "第" + ep_no + "集"
            val = json.dumps({"vid": vid, "ep": ep_no}, ensure_ascii=False)
            episodes.append(ep_title + "$" + val)
        if not episodes:
            raise RuntimeError("该视频暂无可播放选集")
        related_names = []
        related = info.get("related_list") if isinstance(info.get("related_list"), list) else []
        for item in related:
            if not isinstance(item, dict):
                continue
            rvid = str(item.get("video_id") or item.get("id") or "").strip()
            rtitle = str(item.get("title") or item.get("name") or "").strip()
            if rtitle and rvid != vid:
                related_names.append(rtitle)
        pic = self._pic(raw_pic)
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": self._remarks("全" + str(len(episodes)) + "集"),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": self._summary(title, raw_desc, vid, related_names),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        vid = ""
        ep = "1"
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                vid = str(data.get("vid") or "")
                ep = str(data.get("ep") or "1")
        except Exception:
            pass
        headers = {"User-Agent": self._ua, "Referer": self.siteUrl + "/", "Origin": self.siteUrl}
        if not vid:
            return {"parse": 0, "url": "", "msg": "播放参数无效", "header": headers}
        body = {"video_id": self._vid_value(vid), "ep": int(ep) if re.match(r"^\d+$", ep) else ep}
        res, info, msg = self._api_call("/api/playlet/play", body)
        if not res:
            return {"parse": 0, "url": "", "msg": "播放请求失败", "header": headers}
        if isinstance(info, dict) and not info.get("video_url") and isinstance(info.get("data"), dict):
            info = info["data"]
        if not isinstance(info, dict):
            info = {}
        if msg == "参数错误":
            return {"parse": 0, "url": "", "msg": "播放接口异常：参数错误", "header": headers}
        if msg:
            return {"parse": 0, "url": "", "msg": msg, "header": headers}
        video_url = ""
        ep_all = info.get("episodeAll")
        if isinstance(ep_all, list) and ep_all:
            for i, item in enumerate(ep_all):
                if not isinstance(item, dict):
                    continue
                item_ep = str(item.get("sort") or item.get("episode") or item.get("index") or (i + 1)).strip()
                if item_ep == ep:
                    video_url = str(item.get("video_url") or "").strip()
                    break
            if not video_url and str(info.get("episode_sort") or "").strip() == ep:
                video_url = str(info.get("video_url") or "").strip()
        elif info.get("video_url"):
            video_url = str(info.get("video_url")).strip()
        if video_url.startswith("http"):
            result = {"parse": 0, "url": video_url, "header": headers}
            path = urlsplit(video_url).path.lower()
            if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
                result["format"] = "hls"
            return result
        return {"parse": 0, "url": "", "msg": "未获取到播放地址", "header": headers}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

