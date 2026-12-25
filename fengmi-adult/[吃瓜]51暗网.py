# 51暗网18 FongMi 爬虫 v1.0.1（Rocky，2026-12-18）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import base64
import json
import random
import re
import time
from urllib.parse import quote

TIMEOUT_MS = 0X1F40
PAGE_SIZE = 20
DEFAULT_HOST = ("https"+"://51aw.com")
UA = ('Mozill'+'a/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
LINE_NAME = "蝴蝶专线"
FEED_LINE_NAME = "🦋 沉浸连刷专线"
RELATED_LINE_NAME = "猜你喜欢"
CATEGORIES = [
    (("feed_str"+"eam"), "🔥 沉浸连刷"),
    (("r"+"oot_home"), "全部最新"),
    ("jrrg", "今日吃瓜"),
    ("qwrs", "全网热搜"),
    ("awcg", "暗网爆料"),
    ("dywh", "暗网网红"),
    ("whhj", "网黄合集"),
    ("mrds", "每日大赛"),
    (('m'+'eiri-top'), "每日top"),
    ("aidj", "AI短剧"),
    ("dmtt", "动漫天堂"),
    ("fcll", "暗网反差"),
    (('an'+'wangluanlun'), "暗网乱伦"),
    ("hwaw", "海外大片"),
    ("sxzq", "暗网视频"),
    ("awdz", "暗网AV解说"),
    ("cunzhi", "寸止挑战"),
    ("awlq", "暗网猎奇"),
    ("sjb", "暗网怪谈"),
    (("dar"+"k-history"), "暗史档案"),
    ("tanhua", "精选探花"),
]

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class _NotFound(Exception):
    pass


def _fold(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _strip_tags(value):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = text.replace("&amp;", "&")
    text = text.replace("&lt;", "<")
    text = text.replace("&gt;", ">")
    text = text.replace("&quot;", '"')
    text = text.replace("&#39;", "'")
    text = text.replace("&#039;", "'")
    text = text.replace("&nbsp;", " ")
    return _fold(text)


def _clean_ep_name(value):
    return _fold(str(value or "").replace("$", " ").replace("#", " "))


def _image_mime(body):
    if body.startswith(b"\xff\xd8\xff"):
        return ("im"+"age/jpeg")
    if body.startswith(b"\x89PNG\r\n\x1a\n"):
        return ("image/pn"+"g")
    if body.startswith(b"RIFF") and body[8:12] == b"WEBP":
        return ('ima'+'ge/webp')
    if body.startswith(b"GIF8"):
        return ("image/gi"+"f")
    return ""


def _is_encrypted_poster(url):
    return bool(re.match(
        r"^https://pic\.[a-z0-9][a-z0-9-]*\.cn//?upload_[0-9]+/"
        r"[^?#\s]+\.(?:jpe?g|png|webp|gif)(?:\?[^#\s]*)?$",
        str(url or ""),
    ))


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
    for r in range(9, 0, -1):
        s = [s[0],s[13],s[10],s[7],s[4],s[1],s[14],s[11],s[8],s[5],s[2],s[15],s[12],s[9],s[6],s[3]]
        s = [_AES_INV_SBOX[b] for b in s]
        s = [a ^ b for a, b in zip(s, rk[r])]
        o = [0] * 16
        for c in range(4):
            a0, a1, a2, a3 = s[c*4], s[c*4+1], s[c*4+2], s[c*4+3]
            o[c*4]   = _AES_M0E[a0] ^ _AES_M0B[a1] ^ _AES_M0D[a2] ^ _AES_M09[a3]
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


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self._crypto = None
        self._crypto_ready = False

    def init(self, extend=""):
        self.siteUrl = DEFAULT_HOST
        data = {}
        if isinstance(extend, dict):
            data = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    data = parsed
            elif text.startswith("http"):
                data = {"host": text}
        host = str(data.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = str(url or "").lower().split("?")[0]
        return path.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _headers(self):
        return {
            ('User-Age'+'nt'): UA,
            "Referer": self.siteUrl + "/",
        }

    def _request(self, url, buffer=0):
        options = {
            "headers": self._headers(),
            "timeout": TIMEOUT_MS,
            "buffer": buffer,
        }
        response = self.net.req(url, options)
        if not isinstance(response, dict):
            raise RuntimeError("51暗网接口异常")
        if response.get("error"):
            raise RuntimeError(str(response.get("error")))
        return response

    def _fetch_text(self, url):
        response = self._request(url)
        code = response.get("code") or 0
        content = response.get("content")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
        if not isinstance(content, str):
            content = ""
        return code, content

    def _poster_url(self, raw):
        if not raw:
            return ""
        url = str(raw).replace("&amp;", "&")
        if url.startswith("//"):
            url = "https:" + url
        if _is_encrypted_poster(url):
            try:
                return self.proxyUrl({"type": "img", "url": url})
            except Exception:
                return ""
        return url

    def _parse_cards(self, html):
        cards = []
        seen = {}
        pattern = re.compile(
            r'href="(?:https?:\/\/[^"\/]+)?\/archives\/(\d+)\/"'
            r"[\s\S]*?post-card-\1"
            r"[\s\S]*?loadBannerDirect\('([^']+)'"
            r'[\s\S]*?<h2 class="post-card-title" itemprop="headline">'
            r"([\s\S]*?)</h2>"
        )
        for match in pattern.finditer(html):
            aid = match.group(1)
            if aid in seen:
                continue
            title = _strip_tags(match.group(3))
            title = re.sub(
                r"\s*(热搜\s*HOT|HOT|置顶|独家|NEW)\s*$",
                "",
                title,
                flags=re.I,
            )
            if not title or re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服|校园", title):
                continue
            seen[aid] = True
            cards.append({
                "aid": aid,
                "title": title,
                "poster": match.group(2),
            })
        return cards

    def _to_vod_cards(self, cards, feed):
        items = []
        stamp = str(int(time.time() * 0x3e8))
        for card in cards:
            if feed:
                vod_id = "feed@@" + card["aid"] + "@@" + stamp
            else:
                vod_id = card["aid"]
            items.append({
                "vod_id": vod_id,
                "vod_name": card["title"],
                "vod_pic": self._poster_url(card["poster"]),
                ("vo"+"d_remarks"): "蝴蝶影视",
                "style": {"type": "rect", "ratio": 2.03},
            })
        return items

    def _empty_page(self, page):
        return {
            "list": [],
            "page": page,
            ("pagec"+"ount"): 1,
            "limit": PAGE_SIZE,
            "total": 0,
        }

    def _list_result(self, url, page, feed, allow_404_empty):
        code, html = self._fetch_text(url)
        if code == 404 and allow_404_empty:
            return self._empty_page(page)
        if code >= 400:
            raise RuntimeError("51暗网列表获取失败（HTTP %s）" % code)
        if not html:
            raise RuntimeError("51暗网列表获取失败（空响应）")
        cards = self._parse_cards(html)
        if not cards:
            return self._empty_page(page)
        if feed and page == 1:
            random.shuffle(cards)
        has_next = 'rel="next"' in html
        if not has_next:
            has_next = bool(re.search(
                r'href="[^"]+/' + str(page + 1) + r'/"[^>]*>\s*下一页',
                html,
            ))
        pagecount = page + 1 if has_next else page
        return {
            "list": self._to_vod_cards(cards, feed),
            "page": page,
            ("page"+"count"): pagecount,
            "limit": PAGE_SIZE,
            "total": pagecount * PAGE_SIZE,
        }

    def _cat_url(self, cid, page):
        if cid in (('r'+'oot_home'), ("feed_s"+"tream")):
            if page > 1:
                return self.siteUrl + "/page/" + str(page) + "/"
            return self.siteUrl + "/"
        if page > 1:
            return self.siteUrl + ("/cat"+"egory/") + cid + "/" + str(page) + "/"
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return self.siteUrl + ('/c'+'ategory/') + cid + "/"

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in CATEGORIES:
            classes.append({
                "type_id": type_id,
                ('type_nam'+'e'): type_name,
            })
        result = {"class": classes}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        code, html = self._fetch_text(self.siteUrl + "/")
        if code >= 400 or not html:
            raise RuntimeError("51暗网首页获取失败（HTTP %s）" % code)
        cards = self._parse_cards(html)
        random.shuffle(cards)
        return {"list": self._to_vod_cards(cards, True)}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or ("feed_st"+"ream")).strip()
        return self._list_result(
            self._cat_url(cid, page),
            page,
            cid == ('f'+'eed_stream'),
            page > 1,
        )

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = _fold(key)
        if not keyword:
            return self._empty_page(page)
        url = self.siteUrl + "/search/" + quote(keyword, safe="") + "/"
        if page > 1:
            url += str(page) + "/"
        return self._list_result(url, page, False, page > 1)

    def _brand_content(self, body):
        rule = ""
        for _index in range(28):
            rule += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            rule,
        ]
        line = _fold(body)
        if line and "导演" not in line and "已为您解析汇聚" not in line:
            lines.append(line)
        return "\n".join(lines)

    def _extract_videos(self, html):
        videos = []
        pattern = re.compile(
            r'class="dplayer"\s+data-video_id="(\d+)"'
            r'\s+data-video_title="([^"]*)"'
        )
        for match in pattern.finditer(html):
            videos.append({
                "vid": match.group(1),
                "title": _strip_tags(match.group(2)),
            })
        return videos

    def _extract_related(self, html):
        related = []
        seen = {}
        pattern = re.compile(
            r'class="xqbj-recommand-list-item[^"]*"'
            r'\s+data-cid="(\d+)"[\s\S]*?alt="([^"]*)"'
        )
        for match in pattern.finditer(html):
            aid = match.group(1)
            if aid in seen:
                continue
            title = _strip_tags(match.group(2))
            if not title or re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服|校园", title):
                continue
            seen[aid] = True
            related.append({"aid": aid, "title": title})
            if len(related) >= 20:
                break
        return related

    def _feed_detail(self, raw_id, aid, title, desc, videos):
        episodes = []
        for index in range(len(videos)):
            seq = len(episodes) + 1
            name = "%02d · %s" % (seq, _clean_ep_name(title))
            episodes.append(name + "$" + aid + "@@" + str(index))
        if not episodes:
            name = "01 · " + _clean_ep_name(title)
            episodes.append(name + "$" + aid + "@@0")
        pool = ["jrrg", "qwrs", "awcg", "mrds", ('r'+'oot_home'), "whhj"]
        random.shuffle(pool)
        pool = pool[:3]
        seen = {aid: True}
        for cid in pool:
            if len(episodes) >= 70:
                break
            try:
                page = 1 + random.randint(0, 2)
                code, html = self._fetch_text(self._cat_url(cid, page))
                if code >= 400 or not html:
                    continue
                cards = self._parse_cards(html)
                random.shuffle(cards)
                for card in cards:
                    if len(episodes) >= 70:
                        break
                    if card["aid"] in seen:
                        continue
                    seen[card["aid"]] = True
                    seq = len(episodes) + 1
                    name = "%02d · %s" % (
                        seq,
                        _clean_ep_name(card["title"]),
                    )
                    episodes.append(name + "$" + card["aid"] + "@@0")
            except Exception:
                continue
        return {
            "vod_id": raw_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": "",
            "vod_bg": "",
            ('vod_bac'+'kground'): "",
            ("vod"+"_banner"): "",
            ('vod_acto'+'r'): BRAND_ACTOR,
            ("vod_d"+"irector"): BRAND_DIRECTOR,
            ("vod_"+"remarks"): "蝴蝶影视 | 连刷流",
            ("vod_co"+"ntent"): self._brand_content(desc or title),
            ("vod_pl"+"ay_from"): FEED_LINE_NAME,
            ("vo"+"d_play_url"): "#".join(episodes),
            "style": {"type": "rect", "ratio": 2.03},
        }

    def _detail(self, raw_id):
        raw_id = str(raw_id or "").strip()
        feed = raw_id.startswith("feed@@")
        if feed:
            parts = raw_id.split("@@")
            aid = parts[1] if len(parts) > 1 else ""
        else:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            aid = raw_id
        if not re.match(r"^\d+$", aid or ""):
            raise _NotFound("未找到该影片")
        code, html = self._fetch_text(
            self.siteUrl + ("/arch"+"ives/") + aid + "/")
        if code == 404:
            raise _NotFound("未找到该影片")
        if code >= 400 or not html:
            raise RuntimeError("51暗网详情获取失败（HTTP %s）" % code)
        title_match = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html, re.I)
        title = _strip_tags(title_match.group(1)) if title_match else ""
        if not title or re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服|校园", title):
            raise _NotFound("未找到该影片")
        desc_match = re.search(
            r'<meta[^>]+name="description"[^>]+content="([^"]*)"',
            html,
            re.I,
        )
        desc = _strip_tags(desc_match.group(1))[:180] if desc_match else ""
        if desc and re.search(r"萝莉|未成年|学生|少女|幼女|JK|制服|校园", desc):
            desc = ""
        videos = self._extract_videos(html)
        if feed:
            vod = self._feed_detail(raw_id, aid, title, desc, videos)
            return {"list": [vod]}
        episodes = []
        for index in range(len(videos)):
            if len(videos) > 1:
                name = "片段" + str(index + 1)
            else:
                name = "正片"
            episodes.append(name + "$" + aid + "@@" + str(index))
        lines = []
        urls = []
        if episodes:
            lines.append(LINE_NAME)
            urls.append("#".join(episodes))
        related = self._extract_related(html)
        if related:
            rel_eps = []
            for item in related:
                name = _clean_ep_name(item["title"])
                rel_eps.append(name + "$" + item["aid"] + "@@0")
            lines.append(RELATED_LINE_NAME)
            urls.append("#".join(rel_eps))
        if desc:
            body = desc
        else:
            body = title + " · 编号 " + aid
            rel_names = []
            for item in related[:6]:
                rel_names.append(item["title"])
            if rel_names:
                body += " · 相关推荐：" + "、".join(rel_names)
        if len(episodes) > 1:
            remarks = "蝴蝶影视 | 共" + str(len(episodes)) + "个片段"
        else:
            remarks = "蝴蝶影视"
        vod = {
            "vod_id": aid,
            "vod_name": title,
            "vod_pic": "",
            "vod_bg": "",
            ("vod_"+"background"): "",
            ('v'+'od_banner'): "",
            ("vod_ac"+"tor"): BRAND_ACTOR,
            ("vod_"+"director"): BRAND_DIRECTOR,
            ('vo'+'d_remarks'): remarks,
            ('vod_cont'+'ent'): self._brand_content(body),
            ("vod_pla"+"y_from"): "$$$".join(lines),
            ('v'+'od_play_url'): "$$$".join(urls),
            "style": {"type": "rect", "ratio": 2.03},
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        items = []
        try:
            for video_id in ids:
                response = self._detail(video_id)
                items.extend(response.get("list") or [])
        except Exception as error:
            if len(ids) > 1:
                message = _fold(error) or "详情获取失败"
                return {"list": [], "msg": message}
            if isinstance(error, _NotFound):
                return {"list": []}
            raise
        return {"list": items}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        parts = value.split("@@")
        aid = parts[0] if parts else ""
        try:
            index = int(parts[1]) if len(parts) > 1 else 0
        except Exception:
            index = 0
        if index < 0:
            index = 0
        if not re.match(r"^\d+$", aid):
            return {"parse": 0, "url": "", "msg": "51暗网播放参数无效"}
        code, html = self._fetch_text(
            self.siteUrl + ('/'+'archives/') + aid + "/")
        if code == 404:
            raise RuntimeError("51暗网该帖不存在")
        if code >= 400 or not html:
            raise RuntimeError("51暗网播放页获取失败（HTTP %s）" % code)
        text = html.replace("\\/", "/")
        urls = []
        for match in re.finditer(r'"video":\{"url":"([^"]+)"', text):
            urls.append(match.group(1).replace("&amp;", "&"))
        if not urls:
            raise RuntimeError("51暗网该帖无可播视频")
        play_url = urls[index] if index < len(urls) else urls[0]
        if ".m3u8" not in play_url.lower().split("?")[0]:
            if "?" in play_url:
                play_url += ('&format'+'=.m3u8')
            else:
                play_url += ("?fo"+"rmat=.m3u8")
        return {
            "parse": 0,
            "url": play_url,
            "header": self._headers(),
        }

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def _decrypt_poster(self, body):
        if not self._crypto_ready:
            self._crypto_ready = True
            try:
                from java import jclass
                self._crypto = jclass(('com.gith'+'ub.catvod.utils.Crypto'))
            except Exception:
                self._crypto = None
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if self._crypto is not None:
            try:
                encoded = base64.b64encode(body).decode("ascii")
                result = self._crypto.aes(
                    "AES/CBC",
                    False,
                    encoded,
                    True,
                    ("f5d96"+"5df75336270"),
                    ("97b6"+"0394abc2fbe1"),
                    True,
                )
                if isinstance(result, str) and result:
                    if not result.startswith("String:"):
                        plain = base64.b64decode(result)
                        if _image_mime(plain):
                            return plain
            except Exception:
                self._crypto = None
        engine = FastAesCbc(
            b"f5d965df75336270",
            b"97b60394abc2fbe1",
        )
        return engine.decrypt(body)

    def proxy(self, params):
        params = params if isinstance(params, dict) else {}
        if str(params.get("type") or "") != "img":
            return [404, ("text/p"+"lain; charset=utf-8"), ("not fo"+"und")]
        url = str(params.get("url") or "").strip()
        if not _is_encrypted_poster(url):
            return [404, ("te"+"xt/plain; charset=utf-8"), "bad url"]
        try:
            response = self._request(url, buffer=3)
        except Exception:
            return [502, ("text/"+"plain; charset=utf-8"), ("fetc"+"h failed")]
        code = response.get("code") or 0
        body = response.get("content")
        if isinstance(body, str):
            body = body.encode("utf-8")
        if not 200 <= code < 300 or not body:
            return [502, ('t'+'ext/plain; charset=utf-8'), ("fetch "+"failed")]
        if len(body) > 20 * 0X400 * 1_024:
            return [502, ('te'+'xt/plain; charset=utf-8'), ('too larg'+'e')]
        mime = _image_mime(body)
        if mime:
            return [200, mime, body]
        try:
            plain = self._decrypt_poster(body)
        except Exception:
            return [502, ("text/pl"+"ain; charset=utf-8"), ('d'+'ecrypt failed')]
        mime = _image_mime(plain)
        if not mime:
            return [502, ('t'+'ext/plain; charset=utf-8'), ('decrypt'+' failed')]
        return [200, mime, plain]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
