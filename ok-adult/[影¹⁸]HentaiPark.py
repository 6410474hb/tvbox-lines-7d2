#!/usr/bin/python
# coding=utf-8
# TVBox Python Spider: HentaiPark 聚合完整版 v3 (11 站)
# v3: 按用户要求删除三个站 (分类/搜索/详情/播放入口与死代码一并清除),
#   其余 11 站与 v2 一致。
# 合并自两版: 本机实测版 (123AV/黄豆短剧/91短剧/Eporner/XVideos)
#   + 用户上传的第三方版新增站 (Pornhub/肉视频/nhentai/E-Hentai/
#   绅士漫画/Gelbooru, 适配器已去品牌水印、去 base64 明文整理)。
# 视频站走直链播放; 漫画/图集站走 pics:// 看图 (代理/直连两条线)。
# 肉视频为 PNG 伪装 HLS, 走 localProxy 提取 roUd chunk 后播放;
# 短剧封面 AES-CBC 加密, 走 localProxy 解密; 部分站封面/页图走图片代理。
# 详情被拦截的站可在 extend 里传 cookies 尝试:
#   {"cookies": {"pornhub": "name=value; ..."}}。
# 依赖: requests; 短剧封面解密需要 pycryptodome(Crypto)
#   或 cryptography, 官方 python 模组两者都有。
# 真机未验证。

import base64
import html as _html
import html as htmlmod
import html as htmllib
import math
import json
import re
import threading
import time
import urllib.parse
import urllib.request
import warnings
import zlib
from concurrent.futures import ThreadPoolExecutor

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

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
IMG_KEY = b"f5d965df75336270"
IMG_IV = b"97b60394abc2fbe1"

SITES = {
    "av123": "123AV",
    "huangdou": "黄豆短剧",
    "drama91": "91短剧",
    "eporner": "Eporner",
    "xvideos": "XVideos",
    "pornhub": "Pornhub",
    "rouvideo": "肉视频",
    "nhentai": "nhentai",
    "ehentai": "E-Hentai",
    "wnacg": "绅士漫画",
    "gelbooru": "Gelbooru",
}

CATEGORIES = [
    ("av123|hot", "123AV·热门"),
    ("av123|new", "123AV·最新上市"),
    ("av123|recent", "123AV·最近更新"),
    ("huangdou|duanju", "黄豆短剧·AI短剧"),
    ("huangdou|manju", "黄豆短剧·AI漫剧"),
    ("drama91|duanju", "91短剧·短剧"),
    ("drama91|manju", "91短剧·漫剧"),
    ("drama91|zhenrenju", "91短剧·真人剧"),
    ("eporner|top-weekly", "Eporner·本周热门"),
    ("eporner|latest", "Eporner·最新"),
    ("xvideos|best", "XVideos·排行榜"),
]


def _clean(s):
    s = _html.unescape(str(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _b64u(b):
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64u(t):
    t = str(t)
    return base64.urlsafe_b64decode(t + "=" * (-len(t) % 4))


def _aes_cbc_decrypt(data, pkcs7=True):
    try:
        from Crypto.Cipher import AES
        from Crypto.Util.Padding import unpad
        c = AES.new(IMG_KEY, AES.MODE_CBC, IMG_IV)
        plain = c.decrypt(data)
        return unpad(plain, 16) if pkcs7 else plain
    except ImportError:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from cryptography.hazmat.primitives import padding
        dec = Cipher(algorithms.AES(IMG_KEY), modes.CBC(IMG_IV)).decryptor()
        plain = dec.update(data) + dec.finalize()
        if not pkcs7:
            return plain
        unpadder = padding.PKCS7(128).unpadder()
        return unpadder.update(plain) + unpadder.finalize()


def _is_image(b):
    return (b[:3] == b"\xff\xd8\xff" or b[:4] == b"\x89PNG"
            or b[:3] == b"GIF" or (b[:4] == b"RIFF" and b[8:12] == b"WEBP"))


def decrypt_image(raw):
    """短剧站封面 AES-128-CBC 智能解密 (对齐原站 imageDecrypt)。"""
    if _is_image(raw):
        return raw
    if len(raw) >= 16:
        try:
            plain = _aes_cbc_decrypt(raw, pkcs7=True)
            if _is_image(plain):
                return plain
        except Exception:
            pass
        aligned = len(raw) - (len(raw) % 16)
        if aligned >= 16:
            plain = _aes_cbc_decrypt(raw[:aligned], pkcs7=False)
            if _is_image(plain):
                return plain
            pad = plain[-1] if plain else 0
            if 1 <= pad <= 16 and plain[-pad:] == bytes([pad]) * pad:
                plain = plain[:-pad]
                if _is_image(plain):
                    return plain
    raise IOError("cover decrypt not image")



# ---------- Pornhub (移植自上传版适配器, 明文整理) ----------
_ph_BASE = "https://www.pornhub.com"
_ph_KEY = "pornhub"

_ph_CATS = [{"n": "Lesbian", "v": "/video?c=27"}, {"n": "MILF", "v": "/video?c=29"}, {"n": "Anal", "v": "/video?c=35"}, {"n": "Threesome", "v": "/video?c=65"}, {"n": "Mature", "v": "/video?c=28"}, {"n": "Ebony", "v": "/video?c=17"}, {"n": "Japanese", "v": "/video?c=111"}, {"n": "Big Tits", "v": "/video?c=8"}, {"n": "Public", "v": "/video?c=24"}, {"n": "Cartoon", "v": "/video?c=86"}, {"n": "Bondage", "v": "/video?c=10"}, {"n": "Creampie", "v": "/video?c=15"}, {"n": "Gangbang", "v": "/video?c=80"}, {"n": "Big Dick", "v": "/video?c=7"}, {"n": "Masturbation", "v": "/video?c=22"}, {"n": "Squirt", "v": "/video?c=69"}]

_ph_META = {"key": _ph_KEY, "name": "Pornhub", "kind": "video", "classes": [{"id": "recommend", "name": "推荐"}, {"id": "categories", "name": "分类"}], "filters": {"categories": [{"key": "category", "name": "分类", "value": [{"n": "全部", "v": ""}] + _ph_CATS}, {"key": "sort", "name": "排序", "value": [{"n": "相关度", "v": ""}, {"n": "最新", "v": "mr"}, {"n": "最多观看", "v": "mv"}, {"n": "评分", "v": "tr"}, {"n": "时长", "v": "lg"}]}]}, "img_header": {"Referer": "https://www.pornhub.com/"}, "pic_proxy": True}


def _ph_txt(s):
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", htmllib.unescape(s)).strip()


def _ph_page(url, H, headers=None):
    st, text, final = H.get(url, headers=headers)
    if st != 200 or not text:
        return "", final or url
    return text, final or url


def _ph_with_page(url, pg):
    if pg <= 1:
        return url
    parts = urllib.parse.urlsplit(url)
    q = dict(urllib.parse.parse_qsl(parts.query))
    q["page"] = str(pg)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(q), parts.fragment))


def _ph_pagecount(text, pg):
    best = pg
    for m in re.finditer(r"[?&]page=(\d+)", text):
        v = int(m.group(1))
        if v > best:
            best = v
    for m in re.finditer(r"class=\"page_number\"[^>]*>\s*<a[^>]*>(\d+)<", text):
        v = int(m.group(1))
        if v > best:
            best = v
    return best


def _ph_cards(text):
    items = []
    seen = set()
    parts = re.split(r"<li[^>]+data-video-vkey=\"", text)
    for part in parts[1:]:
        m = re.match(r"([a-z0-9]{5,64})\"", part)
        if not m:
            continue
        vkey = m.group(1)
        if vkey in seen:
            continue
        chunk = part[:8000]
        tm = re.search(r"<span class=\"title\">\s*<a[^>]*>(.*?)</a>", chunk, re.S)
        if not tm:
            tm = re.search(r"<img[^>]+title=\"([^\"]+)\"", chunk)
        title = _ph_txt(tm.group(1)) if tm else ""
        im = re.search(r"data-image=\"(https://[^\"]+)\"", chunk)
        if not im:
            im = re.search(r"<img[^>]+src=\"(https://[^\"]+)\"", chunk)
        cover = htmllib.unescape(im.group(1)) if im else ""
        if not title or not cover.startswith("https://"):
            continue
        seen.add(vkey)
        dm = re.search(r"<var class=\"duration\">([^<]+)<", chunk)
        vm = re.search(r"<span class=\"views\"><var>([^<]+)<", chunk)
        remarks = ""
        if dm:
            remarks = dm.group(1).strip()
        if vm:
            remarks = (remarks + " " + vm.group(1).strip() + "观看").strip()
        items.append({"vod_id": "%s|%s" % (_ph_KEY, vkey), "vod_name": title, "vod_pic": cover, "vod_remarks": remarks})
    return items


def _ph_listing(H, cate, pg, filt):
    pg = max(1, int(pg or 1))
    filt = filt or {}
    if cate == "categories":
        cat = filt.get("category") or ""
        if cat:
            if not re.match(r"^/categories/[a-z0-9_-]+$", cat) and not re.match(r"^/video\?c=\d{1,6}$", cat):
                return {"list": [], "pagecount": 1}
            url = _ph_with_page(_ph_BASE + cat, pg)
            text, final = _ph_page(url, H)
            return {"list": _ph_cards(text), "pagecount": _ph_pagecount(text, pg)}
        cate = "recommend"
    if cate != "recommend":
        return {"list": [], "pagecount": 1}
    url = _ph_with_page(_ph_BASE + "/recommended", pg)
    text, final = _ph_page(url, H)
    return {"list": _ph_cards(text), "pagecount": _ph_pagecount(text, pg)}


def _ph_search(H, wd, pg):
    pg = max(1, int(pg or 1))
    wd = (wd or "").strip()
    if not wd:
        return {"list": [], "pagecount": 1}
    url = _ph_BASE + "/video/search?" + urllib.parse.urlencode({"search": wd})
    url = _ph_with_page(url, pg)
    text, final = _ph_page(url, H)
    return {"list": _ph_cards(text), "pagecount": _ph_pagecount(text, pg)}


def _ph_player_data(text):
    m = re.search(r"\bvar\s+flashvars_\d+\s*=\s*", text)
    if not m:
        return None
    start = m.end()
    try:
        data, end = json.JSONDecoder().raw_decode(text[start:])
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    depth = 0
    quoted = False
    escape = False
    i = start
    while i < len(text):
        c = text[i]
        if quoted:
            if escape:
                escape = False
            elif c == "\\":
                escape = True
            elif c == "\"":
                quoted = False
        elif c == "\"":
            quoted = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except Exception:
                    return None
        i += 1
    return None


def _ph_qualities(H, referer):
    text = ""
    qualities = []
    for attempt in range(2):
        text, final = _ph_page(referer, H)
        data = _ph_player_data(text)
        if not data:
            continue
        entries = data.get("mediaDefinitions") or []
        # 实测: MP4 直链被 CDN 以 474 拒绝, flashvars 里的 HLS 清单可达,
        # 优先返回 HLS 各清晰度。
        hls = []
        seen_q = set()
        for e in entries if isinstance(entries, list) else []:
            if not isinstance(e, dict) or e.get("format") != "hls":
                continue
            u2 = e.get("videoUrl") or ""
            try:
                q = int(e.get("quality"))
            except Exception:
                continue
            if u2.startswith("http") and q not in seen_q:
                seen_q.add(q)
                hls.append((q, u2))
        if hls:
            hls.sort(key=lambda x: -x[0])
            return hls, text
        endpoint = None
        for e in entries if isinstance(entries, list) else []:
            if isinstance(e, dict) and e.get("format") == "mp4" and isinstance(e.get("videoUrl"), str):
                endpoint = e.get("videoUrl")
                break
        if not endpoint:
            continue
        try:
            u = urllib.parse.urlparse(endpoint)
        except Exception:
            continue
        if u.path != "/video/get_media":
            continue
        payload, pfinal = _ph_page(endpoint, H, headers={"Referer": referer, "X-Requested-With": "XMLHttpRequest"})
        try:
            qualities = json.loads(payload)
        except Exception:
            qualities = []
        if qualities:
            break
    if not qualities:
        return [], text
    out = []
    seen = set()
    for e in qualities if isinstance(qualities, list) else []:
        if not isinstance(e, dict):
            continue
        u2 = e.get("videoUrl") or ""
        try:
            q = int(e.get("quality"))
        except Exception:
            continue
        if not u2 or q < 144 or q > 4320 or q in seen:
            continue
        seen.add(q)
        out.append((q, urllib.parse.urljoin(_ph_BASE, u2)))
    out.sort(key=lambda x: -x[0])
    return out, text


def _ph_detail(H, sid):
    if not re.match(r"^[a-z0-9]{5,64}$", sid or ""):
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": []}
    url = _ph_BASE + "/view_video.php?viewkey=" + sid
    text, final = _ph_page(url, H)
    if "og:title" not in text:
        text, final = _ph_page(url, H)
    tm = re.search(r"<h1[^>]*class=\"title\"[^>]*>(.*?)</h1>", text, re.S)
    if not tm:
        tm = re.search(r"property=\"og:title\"[^>]*content=\"([^\"]*)\"", text)
    name = _ph_txt(tm.group(1)) if tm else ""
    cm = re.search(r"property=\"og:image\"[^>]*content=\"([^\"]*)\"", text)
    pic = htmllib.unescape(cm.group(1)) if cm else ""
    dm = re.search(r"<div class=\"videoDescription\"[^>]*>(.*?)</div>", text, re.S)
    desc = _ph_txt(dm.group(1)) if dm else ""
    tags = []
    seen = set()
    for m in re.finditer(r"href=\"[^\"]*/video/search\?search=([^\"]+)\"[^>]*>([^<]+)<", text):
        kw = urllib.parse.unquote_plus(m.group(1))
        if kw not in seen:
            seen.add(kw)
            tags.append(_ph_txt(m.group(2)))
    quals, ptext = _ph_qualities(H, url)
    eps = []
    for q, u in quals:
        token = json.dumps({"u": u, "r": url})
        eps.append(["%dP" % q, token])
    episodes = [["Pornhub", eps]] if eps else []
    return {"name": name, "pic": pic, "desc": desc, "content": " ".join(tags), "episodes": episodes}


def _ph_play(H, token):
    url = token or ""
    referer = _ph_BASE + "/"
    if url.startswith("{"):
        try:
            data = json.loads(url)
            referer = data.get("r") or referer
            url = data.get("u") or ""
        except Exception:
            pass
    return {"url": url, "header": {"Referer": referer, "User-Agent": H.UA}}


# ---------- 肉视频 (移植自上传版适配器, 明文整理) ----------
_rou_BASE = "https://rou.video"
_rou_KEY = "rouvideo"
_rou_CATS = ["自拍流出", "國產AV", "探花", "日本", "麻豆傳媒", "OnlyFans"]

_rou_META = {
    "key": _rou_KEY,
    "name": "肉视频",
    "kind": "video",
    "classes": [
        {"id": "recommend", "name": "推荐"},
        {"id": "latest", "name": "最新"},
        {"id": "category", "name": "分类"},
    ],
    "filters": {
        "category": [
            {"key": "category", "name": "分类", "value": [{"n": "全部", "v": "all"}] + [{"n": c, "v": c} for c in _rou_CATS]}
        ]
    },
    "img_header": {"Referer": "https://rou.video/"},
    "pic_proxy": False,
}


def _rou_text(s):
    if not s:
        return ""
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return htmlmod.unescape(s).strip()


def _rou_attr(tag, name):
    m = re.search(name + r"\s*=\s*\"([^\"]*)\"", tag)
    if m:
        return htmlmod.unescape(m.group(1))
    m = re.search(name + r"\s*=\s*'([^']*)'", tag)
    if m:
        return htmlmod.unescape(m.group(1))
    return ""


def _rou_abs(u):
    if not u:
        return ""
    u = u.strip()
    if not u:
        return ""
    full = urllib.parse.urljoin(_rou_BASE + "/", u)
    p = urllib.parse.urlparse(full)
    if p.scheme != "https" or not p.hostname:
        return ""
    return full


def _rou_sid(sid):
    s = str(sid or "")
    if "|" in s:
        s = s.split("|", 1)[1]
    return s


def _rou_main(doc):
    m = re.search(r"<main[^>]*>(.*)</main>", doc, flags=re.S)
    return m.group(1) if m else doc


def _rou_cards(seg):
    out = []
    seen = set()
    for m in re.finditer(r"<a\s[^>]*href=\"(/v/([a-z0-9]+))\"[^>]*>(.*?)</a>", seg, flags=re.S):
        vid = m.group(2)
        block = m.group(3)
        if vid in seen:
            continue
        if "<h3" not in block or "<img" not in block:
            continue
        if "AI短劇" in _rou_text(block):
            continue
        hm = re.search(r"<h3[^>]*>(.*?)</h3>", block, flags=re.S)
        title = _rou_text(hm.group(1)) if hm else ""
        im = re.search(r"<img\s[^>]*>", block)
        cover = ""
        if im:
            cover = _rou_abs(_rou_attr(im.group(0), "src") or _rou_attr(im.group(0), "data-src"))
            if not title:
                title = _rou_attr(im.group(0), "alt").strip()
        if not title:
            continue
        seen.add(vid)
        dur = ""
        for sm in re.finditer(r"<span[^>]*>(.*?)</span>", block, flags=re.S):
            t = _rou_text(sm.group(1))
            if t and re.match(r"^(?:\d+小時)?(?:\d+分)?(?:\d+秒)?$", t):
                dur = t
                break
        out.append({"vod_id": "%s|%s" % (_rou_KEY, vid), "vod_name": title, "vod_pic": cover, "vod_remarks": dur})
    return out


def _rou_pagecount(doc, pg):
    total = pg
    doc = doc.replace("&amp;", "&")
    for m in re.finditer(r"[?&]page=(\d+)", doc):
        try:
            total = max(total, int(m.group(1)))
        except Exception:
            pass
    return total


def _rou_fetch(H, path):
    try:
        st, text, _f = H.get(_rou_BASE + path, headers={"Referer": _rou_BASE + "/"})
    except Exception:
        return ""
    if st != 200 or not text:
        return ""
    return text


def _rou_listing(H, cate, pg, filt):
    pg = int(pg or 1)
    if cate == "recommend":
        if pg > 1:
            return {"list": [], "pagecount": 1}
        doc = _rou_fetch(H, "/home")
        if not doc:
            return {"list": [], "pagecount": 1}
        return {"list": _rou_cards(_rou_main(doc)), "pagecount": 1}
    if cate == "latest":
        doc = _rou_fetch(H, "/v?order=createdAt&page=%d" % pg)
        if not doc:
            return {"list": [], "pagecount": pg}
        return {"list": _rou_cards(_rou_main(doc)), "pagecount": _rou_pagecount(doc, pg)}
    tag = "all"
    if filt and filt.get("category"):
        tag = str(filt.get("category"))
    if tag != "all" and tag not in _rou_CATS:
        tag = "all"
    if tag == "all":
        path = "/v?page=%d" % pg
    else:
        path = "/t/%s?page=%d" % (urllib.parse.quote(tag), pg)
    doc = _rou_fetch(H, path)
    if not doc:
        return {"list": [], "pagecount": pg}
    return {"list": _rou_cards(_rou_main(doc)), "pagecount": _rou_pagecount(doc, pg)}


def _rou_search(H, wd, pg):
    pg = int(pg or 1)
    wd = str(wd or "").strip()
    if not wd:
        return {"list": [], "pagecount": pg}
    doc = _rou_fetch(H, "/search?q=%s&page=%d" % (urllib.parse.quote(wd), pg))
    if not doc:
        return {"list": [], "pagecount": pg}
    return {"list": _rou_cards(_rou_main(doc)), "pagecount": _rou_pagecount(doc, pg)}


def _rou_detail(H, sid):
    vid = _rou_sid(sid)
    if not re.match(r"^[a-z0-9]{10,40}$", vid):
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": []}
    doc = _rou_fetch(H, "/v/" + vid)
    if not doc:
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": []}
    data = {}
    for m in re.finditer(r"<script[^>]*type=\"application/ld\+json\"[^>]*>(.*?)</script>", doc, flags=re.S):
        try:
            v = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(v, dict) and (v.get("@type") == "VideoObject" or v.get("name")):
            data = v
            break
    title = str(data.get("name") or "").strip()
    if not title:
        hm = re.search(r"<h1[^>]*>(.*?)</h1>", doc, flags=re.S)
        title = _rou_text(hm.group(1)) if hm else ""
    thumb = data.get("thumbnailUrl")
    if isinstance(thumb, list):
        thumb = thumb[0] if thumb else ""
    cover = _rou_abs(str(thumb or ""))
    if not cover:
        om = re.search(r"property=\"og:image\"\s+content=\"([^\"]+)\"", doc)
        if om:
            cover = _rou_abs(htmlmod.unescape(om.group(1)))
    desc = str(data.get("description") or "")
    tags = []
    km = re.search(r"name=\"keywords\"\s+content=\"([^\"]*)\"", doc)
    if km:
        for t in htmlmod.unescape(km.group(1)).split(","):
            t = t.strip()
            if t and t not in tags:
                tags.append(t)
    content = " ".join(tags)
    full = "%s|%s" % (_rou_KEY, vid)
    return {"name": title, "pic": cover, "desc": desc, "content": content, "episodes": [["原画", [["正片", full]]]]}


def _rou_play(H, token):
    vid = _rou_sid(token)
    return {"url": "%s/api/hls/%s" % (_rou_BASE, vid), "header": {"Referer": "%s/v/%s" % (_rou_BASE, vid), "User-Agent": H.UA}}


# ---------- nhentai (移植自上传版适配器, 明文整理) ----------
_nh_API = "https://nhentai.net/api/v2"
_nh_KEY = "nhentai"
_nh_IMG_HEADER = {"Referer": "https://nhentai.net/"}
_nh_LANG_TAGS = {29963: "中文", 6346: "日文", 12227: "英文"}
_nh_servers = {"at": 0, "images": [], "thumbs": []}

_nh_META = {
    "key": _nh_KEY,
    "name": "nhentai",
    "kind": "comic",
    "classes": [
        {"id": "latest", "name": "最新"},
        {"id": "popular", "name": "热门"},
        {"id": "category", "name": "分类"},
    ],
    "filters": {
        "latest": [
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
        ],
        "popular": [
            {"key": "period", "name": "周期", "value": [{"n": "今日热门", "v": "popular-today"}, {"n": "本周热门", "v": "popular-week"}, {"n": "本月热门", "v": "popular-month"}, {"n": "总热门", "v": "popular"}]},
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
        ],
        "category": [
            {"key": "sort", "name": "排序", "value": [{"n": "最新", "v": "date"}, {"n": "今日热门", "v": "popular-today"}, {"n": "本周热门", "v": "popular-week"}, {"n": "本月热门", "v": "popular-month"}, {"n": "总热门", "v": "popular"}]},
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
            {"key": "category", "name": "分类", "value": [{"n": "全部", "v": ""}, {"n": "同人志", "v": "doujinshi"}, {"n": "漫画", "v": "manga"}]},
        ],
    },
    "img_header": _nh_IMG_HEADER,
    "pic_proxy": False,
}


def _nh_fix_path(p):
    return re.sub(r"(\.(?:jpg|jpeg|png|webp|gif))(?:\.(?:jpg|jpeg|png|webp|gif))+$", r"\1", str(p or ""), flags=re.I)


def _nh_cdn(H):
    now = time.time()
    if _nh_servers["images"] and now - _nh_servers["at"] < 600:
        return _nh_servers
    images = ["https://i%d.nhentai.net" % n for n in (1, 2, 3, 4)]
    thumbs = ["https://t%d.nhentai.net" % n for n in (1, 2, 3, 4)]
    try:
        st, text, _fu = H.get(_nh_API + "/cdn", headers={"Accept": "application/json"})
        if st == 200:
            data = json.loads(text)
            if isinstance(data.get("image_servers"), list) and data["image_servers"]:
                images = [str(x).rstrip("/") for x in data["image_servers"]]
            if isinstance(data.get("thumb_servers"), list) and data["thumb_servers"]:
                thumbs = [str(x).rstrip("/") for x in data["thumb_servers"]]
    except Exception:
        pass
    _nh_servers["images"] = images
    _nh_servers["thumbs"] = thumbs
    _nh_servers["at"] = now
    return _nh_servers


def _nh_thumb(H, p):
    if not p:
        return ""
    p = str(p)
    if p.startswith("http"):
        return p
    return _nh_cdn(H)["thumbs"][0] + "/" + _nh_fix_path(p).lstrip("/")


def _nh_lang_of(tag_ids):
    for tid in tag_ids or []:
        if tid in _nh_LANG_TAGS:
            return _nh_LANG_TAGS[tid]
    return ""


def _nh_query_url(query, sort, pg):
    qs = urllib.parse.urlencode({"query": query or "*", "sort": sort or "date", "page": int(pg)})
    return _nh_API + "/search?" + qs


def _nh_fetch_list(H, query, sort, pg):
    st, text, _fu = H.get(_nh_query_url(query, sort, pg), headers={"Accept": "application/json"})
    if st != 200:
        return {"list": [], "pagecount": int(pg)}
    data = json.loads(text)
    out = []
    for r in data.get("result") or []:
        gid = str(r.get("id") or "")
        if not gid:
            continue
        name = r.get("english_title") or r.get("japanese_title") or gid
        remarks = []
        lang = _nh_lang_of(r.get("tag_ids"))
        if lang:
            remarks.append(lang)
        if r.get("num_pages"):
            remarks.append("%d页" % int(r["num_pages"]))
        out.append({
            "vod_id": "%s|%s" % (_nh_KEY, gid),
            "vod_name": htmlmod.unescape(str(name)),
            "vod_pic": _nh_thumb(H, r.get("thumbnail")),
            "vod_remarks": " ".join(remarks),
        })
    total_pages = data.get("num_pages")
    pagecount = int(total_pages) if total_pages else (int(pg) + (1 if out else 0))
    return {"list": out, "pagecount": pagecount}


def _nh_clauses(filt, keyword):
    words = []
    if keyword:
        words.append(keyword)
    lang = (filt or {}).get("language") or ""
    if lang and "language:" not in (keyword or ""):
        words.append("language:%s" % lang)
    cat = (filt or {}).get("category") or ""
    if cat:
        words.append("category:%s" % cat)
    return " ".join(words).strip()


def _nh_listing(H, cate, pg, filt):
    pg = max(1, int(pg or 1))
    filt = filt or {}
    if cate == "popular":
        sort = filt.get("period") or filt.get("sort") or "popular-week"
        query = _nh_clauses(filt, "")
    elif cate == "category":
        sort = filt.get("sort") or "date"
        query = _nh_clauses(filt, "")
    else:
        sort = filt.get("sort") or "date"
        query = _nh_clauses(filt, "")
    return _nh_fetch_list(H, query or "*", sort, pg)


def _nh_search(H, wd, pg):
    pg = max(1, int(pg or 1))
    query = str(wd or "").strip()
    return _nh_fetch_list(H, query or "*", "date", pg)


def _nh_sid(sid):
    s = str(sid or "")
    if "|" in s:
        s = s.split("|", 1)[1]
    m = re.search(r"(\d{1,12})", s)
    return m.group(1) if m else ""


def _nh_fetch_detail(H, sid):
    st, text, _fu = H.get(_nh_API + "/galleries/" + urllib.parse.quote(sid), headers={"Accept": "application/json"})
    if st != 200:
        return None
    data = json.loads(text)
    if not data or not data.get("id"):
        return None
    return data


def _nh_detail(H, sid):
    gid = _nh_sid(sid)
    d = _nh_fetch_detail(H, gid)
    if not d:
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": [["图集", [["全集", gid]]]]}
    title = d.get("title") or {}
    name = title.get("english") or title.get("pretty") or str(d.get("id"))
    cover = ""
    if isinstance(d.get("cover"), dict):
        cover = d["cover"].get("path") or ""
    if not cover and isinstance(d.get("thumbnail"), dict):
        cover = d["thumbnail"].get("path") or ""
    by_type = {}
    for t in d.get("tags") or []:
        by_type.setdefault(t.get("type") or "", []).append(str(t.get("name") or ""))
    parts = []
    for label, key in (("原作", "parody"), ("角色", "character"), ("作者", "artist"), ("社团", "group"), ("语言", "language"), ("分类", "category"), ("标签", "tag")):
        if by_type.get(key):
            parts.append("%s：%s" % (label, ", ".join(by_type[key])))
    if d.get("num_pages"):
        parts.append("页数：%d" % int(d["num_pages"]))
    if d.get("num_favorites"):
        parts.append("收藏：%d" % int(d["num_favorites"]))
    desc = " / ".join(parts)
    sub = title.get("japanese") or ""
    content = (sub + "\n" + desc).strip() if sub else desc
    return {"name": htmlmod.unescape(str(name)), "pic": _nh_thumb(H, cover), "desc": desc, "content": content, "episodes": [["图集", [["全集", gid]]]]}


def _nh_play(H, token=None, sid=None):
    gid = _nh_sid(token if token is not None else sid)
    d = _nh_fetch_detail(H, gid)
    pics = []
    if d:
        images = _nh_cdn(H)["images"]
        for i, p in enumerate(d.get("pages") or []):
            path = p.get("path") if isinstance(p, dict) else ""
            if path:
                pics.append(images[i % len(images)] + "/" + _nh_fix_path(path).lstrip("/"))
    return {"pics": pics, "header": dict(_nh_IMG_HEADER)}


# ---------- E-Hentai (移植自上传版适配器, 明文整理) ----------
_eh_BASE = "https://e-hentai.org"
_eh_API = "https://api.e-hentai.org/api.php"
_eh_KEY = "ehentai"
_eh_IMG_HEADER = {"Referer": "https://e-hentai.org/"}
_eh_CAT_BITS = {"Misc": 1, "Doujinshi": 2, "Manga": 4, "Artist CG": 8, "Game CG": 16, "Image Set": 32, "Cosplay": 64, "Asian Porn": 128, "Non-H": 256, "Western": 512}
_eh_CAT_LABELS = {"Doujinshi": "同人志", "Manga": "漫画", "Artist CG": "画师CG", "Game CG": "游戏CG", "Western": "西方", "Non-H": "非H", "Image Set": "图集", "Cosplay": "Cosplay", "Asian Porn": "亚洲", "Misc": "杂项", "Private": "私有"}
_eh_LANG_LABELS = {"chinese": "中文", "japanese": "日文", "english": "英文", "korean": "韩文"}
_eh_cursors = {}
_eh_showkeys = {}

_eh_META = {
    "key": _eh_KEY,
    "name": "E-Hentai",
    "kind": "comic",
    "classes": [
        {"id": "latest", "name": "最新"},
        {"id": "popular", "name": "当前热门"},
        {"id": "toplist", "name": "排行榜"},
    ],
    "filters": {
        "latest": [
            {"key": "category", "name": "分类", "value": [{"n": "全部", "v": ""}, {"n": "同人志", "v": "Doujinshi"}, {"n": "漫画", "v": "Manga"}, {"n": "画师CG", "v": "Artist CG"}, {"n": "游戏CG", "v": "Game CG"}, {"n": "西方", "v": "Western"}, {"n": "非H", "v": "Non-H"}, {"n": "图集", "v": "Image Set"}, {"n": "Cosplay", "v": "Cosplay"}, {"n": "亚洲", "v": "Asian Porn"}, {"n": "杂项", "v": "Misc"}]},
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
        ],
        "popular": [
            {"key": "category", "name": "分类", "value": [{"n": "全部", "v": ""}, {"n": "同人志", "v": "Doujinshi"}, {"n": "漫画", "v": "Manga"}, {"n": "画师CG", "v": "Artist CG"}, {"n": "游戏CG", "v": "Game CG"}, {"n": "西方", "v": "Western"}, {"n": "非H", "v": "Non-H"}, {"n": "图集", "v": "Image Set"}, {"n": "Cosplay", "v": "Cosplay"}, {"n": "亚洲", "v": "Asian Porn"}, {"n": "杂项", "v": "Misc"}]},
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
        ],
        "toplist": [
            {"key": "period", "name": "周期", "value": [{"n": "昨日", "v": "15"}, {"n": "近一月", "v": "13"}, {"n": "近一年", "v": "12"}, {"n": "总榜", "v": "11"}]},
            {"key": "category", "name": "分类", "value": [{"n": "全部", "v": ""}, {"n": "同人志", "v": "Doujinshi"}, {"n": "漫画", "v": "Manga"}, {"n": "画师CG", "v": "Artist CG"}, {"n": "游戏CG", "v": "Game CG"}, {"n": "西方", "v": "Western"}, {"n": "非H", "v": "Non-H"}, {"n": "图集", "v": "Image Set"}, {"n": "Cosplay", "v": "Cosplay"}, {"n": "亚洲", "v": "Asian Porn"}, {"n": "杂项", "v": "Misc"}]},
            {"key": "language", "name": "语言", "value": [{"n": "不限", "v": ""}, {"n": "中文", "v": "chinese"}, {"n": "日文", "v": "japanese"}, {"n": "英文", "v": "english"}]},
        ],
    },
    "img_header": _eh_IMG_HEADER,
    "pic_proxy": False,
}

_eh_last = [0.0]


def _eh_wait():
    now = time.time()
    gap = 0.4 - (now - _eh_last[0])
    if gap > 0:
        time.sleep(gap)
    _eh_last[0] = time.time()


def _eh_get(H, url, headers=None):
    _eh_wait()
    hd = {"Cookie": "nw=1"}
    if headers:
        hd.update(headers)
    return H.get(url, headers=hd)


def _eh_post_json(H, url, payload, headers=None):
    _eh_wait()
    hd = {"Content-Type": "application/json"}
    if headers:
        hd.update(headers)
    return H.post(url, data=json.dumps(payload), headers=hd)


def _eh_parse_listing(text):
    seen = set()
    pairs = []
    for m in re.finditer(r"/g/(\d+)/([0-9a-f]{10})", text or ""):
        if m.group(1) not in seen:
            seen.add(m.group(1))
            pairs.append([int(m.group(1)), m.group(2)])
    nxt = re.search(r"id=\"unext\"\s+href=\"[^\"]*?(?:[?&]|&amp;)next=(\d+)", text or "")
    found = re.search(r"Found(?: about)? ([\d,]+) results?", text or "")
    total = int(found.group(1).replace(",", "")) if found else None
    return pairs, (nxt.group(1) if nxt else None), total


def _eh_gdata(H, pairs):
    out = []
    for i in range(0, len(pairs), 25):
        chunk = pairs[i:i + 25]
        st, text, _fu = _eh_post_json(H, _eh_API, {"method": "gdata", "gidlist": chunk, "namespace": 1})
        if st != 200:
            continue
        try:
            data = json.loads(text)
        except Exception:
            continue
        for meta in data.get("gmetadata") or []:
            if isinstance(meta, dict) and not meta.get("error"):
                out.append(meta)
    order = {}
    for idx, pair in enumerate(pairs):
        order[pair[0]] = idx
    out.sort(key=lambda m: order.get(m.get("gid"), 9999))
    return out


def _eh_tag_groups(tags):
    groups = {}
    for raw in tags or []:
        t = str(raw)
        if ":" in t:
            ns, name = t.split(":", 1)
        else:
            ns, name = "misc", t
        groups.setdefault(ns, []).append(name)
    return groups


def _eh_to_vod(meta):
    groups = _eh_tag_groups(meta.get("tags"))
    lang = ""
    for cand in groups.get("language") or []:
        if cand not in ("translated", "rewrite"):
            lang = cand
            break
    remarks = []
    cat = _eh_CAT_LABELS.get(meta.get("category") or "", meta.get("category") or "")
    if cat:
        remarks.append(cat)
    if lang:
        remarks.append(_eh_LANG_LABELS.get(lang, lang))
    if meta.get("filecount"):
        remarks.append("%s页" % meta.get("filecount"))
    if meta.get("rating"):
        remarks.append("★%s" % meta.get("rating"))
    thumb = str(meta.get("thumb") or "").replace("s.exhentai.org", "ehgt.org")
    return {
        "vod_id": "%s|%s/%s" % (_eh_KEY, meta.get("gid"), meta.get("token")),
        "vod_name": htmlmod.unescape(str(meta.get("title") or meta.get("gid") or "")),
        "vod_pic": thumb,
        "vod_remarks": " ".join(remarks),
    }


def _eh_matches(meta, filt):
    filt = filt or {}
    cat = filt.get("category") or ""
    if cat and (meta.get("category") or "") != cat:
        return False
    lang = filt.get("language") or ""
    if lang and ("language:%s" % lang) not in [str(t) for t in (meta.get("tags") or [])]:
        return False
    return True


def _eh_search_params(keyword, filt):
    filt = filt or {}
    params = {}
    words = []
    kw = str(keyword or "").strip()
    if kw:
        words.append(kw)
    lang = filt.get("language") or ""
    if lang and "language:" not in kw:
        words.append("language:%s" % lang)
    _eh_search = " ".join(words).strip()
    if _eh_search:
        params["f_search"] = _eh_search
    cat = filt.get("category") or ""
    if cat and cat in _eh_CAT_BITS:
        params["f_cats"] = str(1023 & ~_eh_CAT_BITS[cat])
    return params


def _eh_list_url(base_path, params):
    if params:
        return base_path + "?" + urllib.parse.urlencode(params)
    return base_path


def _eh_fetch_page(H, cache_key, base_path, params, pg):
    pg = max(1, int(pg or 1))
    curs = _eh_cursors.setdefault(cache_key, {})
    cur_pg = 1
    if pg in curs or pg == 1:
        cur_pg = pg
    else:
        known = [p for p in curs.keys() if p < pg]
        cur_pg = max(known) if known else 1
    pairs = []
    total = None
    nxt = None
    while True:
        p = dict(params)
        cursor = curs.get(cur_pg)
        if cur_pg > 1 and cursor:
            p["next"] = str(cursor)
        st, text, _fu = _eh_get(H, _eh_list_url(base_path, p))
        if st != 200:
            return {"list": [], "pagecount": cur_pg}
        pairs, nxt, total = _eh_parse_listing(text)
        if nxt:
            curs[cur_pg + 1] = nxt
        if cur_pg >= pg:
            break
        if not nxt:
            break
        cur_pg += 1
    metas = _eh_gdata(H, pairs)
    return metas, total, nxt, cur_pg


def _eh_listing(H, cate, pg, filt):
    pg = max(1, int(pg or 1))
    filt = filt or {}
    if cate == "popular":
        st, text, _fu = _eh_get(H, _eh_BASE + "/popular")
        if st != 200:
            return {"list": [], "pagecount": 1}
        pairs, _nxt, _total = _eh_parse_listing(text)
        metas = [m for m in _eh_gdata(H, pairs) if _eh_matches(m, filt)]
        return {"list": [_eh_to_vod(m) for m in metas], "pagecount": 1}
    if cate == "toplist":
        tl = filt.get("period") or "15"
        params = {"tl": str(tl)}
        if pg > 1:
            params["p"] = str(pg - 1)
        st, text, _fu = _eh_get(H, _eh_list_url("https://e-hentai.org/toplist.php", params))
        if st != 200:
            return {"list": [], "pagecount": pg}
        pairs, _nxt, _total = _eh_parse_listing(text)
        metas = [m for m in _eh_gdata(H, pairs) if _eh_matches(m, filt)]
        return {"list": [_eh_to_vod(m) for m in metas], "pagecount": 200}
    cache_key = "latest|%s" % json.dumps(filt, sort_keys=True)
    params = _eh_search_params("", filt)
    res = _eh_fetch_page(H, cache_key, _eh_BASE + "/", params, pg)
    if isinstance(res, dict):
        return res
    metas, total, nxt, cur_pg = res
    pagecount = int((total + 24) // 25) if total else (cur_pg + (1 if nxt else 0))
    return {"list": [_eh_to_vod(m) for m in metas], "pagecount": pagecount}


def _eh_search(H, wd, pg):
    pg = max(1, int(pg or 1))
    cache_key = "search|%s" % str(wd or "")
    params = _eh_search_params(wd, {})
    res = _eh_fetch_page(H, cache_key, _eh_BASE + "/", params, pg)
    if isinstance(res, dict):
        return res
    metas, total, nxt, cur_pg = res
    pagecount = int((total + 24) // 25) if total else (cur_pg + (1 if nxt else 0))
    return {"list": [_eh_to_vod(m) for m in metas], "pagecount": pagecount}


def _eh_sid(sid):
    s = str(sid or "")
    if "|" in s:
        s = s.split("|", 1)[1]
    m = re.search(r"(\d+)[_/ ]([0-9a-f]{10})", s)
    if m:
        return int(m.group(1)), m.group(2)
    m = re.search(r"/g/(\d+)/([0-9a-f]{10})", s)
    if m:
        return int(m.group(1)), m.group(2)
    return None, None


def _eh_meta(H, gid, token):
    metas = _eh_gdata(H, [[gid, token]])
    return metas[0] if metas else None


def _eh_detail(H, sid):
    gid, token = _eh_sid(sid)
    plain = "%s/%s" % (gid, token) if gid else str(sid or "")
    meta = _eh_meta(H, gid, token) if gid else None
    if not meta:
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": [["图集", [["全集", plain]]]]}
    vod = _eh_to_vod(meta)
    groups = _eh_tag_groups(meta.get("tags"))
    parts = []
    ns_labels = (("language", "语言"), ("parody", "原作"), ("character", "角色"), ("artist", "作者"), ("group", "社团"), ("cosplayer", "Coser"), ("female", "女性"), ("male", "男性"), ("mixed", "混合"), ("other", "其他"))
    for ns, label in ns_labels:
        if groups.get(ns):
            parts.append("%s：%s" % (label, ", ".join(groups[ns])))
    if meta.get("category"):
        parts.append("分类：%s" % _eh_CAT_LABELS.get(meta["category"], meta["category"]))
    if meta.get("filecount"):
        parts.append("页数：%s" % meta.get("filecount"))
    if meta.get("uploader"):
        parts.append("上传者：%s" % htmlmod.unescape(str(meta["uploader"])))
    desc = " / ".join(parts)
    sub = htmlmod.unescape(str(meta.get("title_jpn") or ""))
    content = (sub + "\n" + desc).strip() if sub else desc
    return {"name": vod["vod_name"], "pic": vod["vod_pic"], "desc": desc, "content": content, "episodes": [["图集", [["全集", plain]]]]}


def _eh_parse_gallery_page(text, gid):
    entries = []
    for m in re.finditer(r"href=\"([^\"]*/s/[0-9a-f]{10}/%d-(\d+)[^\"]*)\"" % gid, text or ""):
        entries.append((int(m.group(2)) - 1, htmlmod.unescape(m.group(1))))
    nums = []
    for m in re.finditer(r"<table class=\"ptt\".*?</table>", text or "", re.S):
        for n in re.finditer(r">(\d+)<", m.group(0)):
            nums.append(int(n.group(1)))
    entries.sort(key=lambda x: x[0])
    seen = {}
    for idx, link in entries:
        seen[idx] = link
    return seen, (max(nums) if nums else 1)


def _eh_gallery_links(H, gid, token):
    url = "%s/g/%d/%s/" % (_eh_BASE, gid, token)
    st, text, _fu = _eh_get(H, url)
    if st != 200:
        return {}, 0
    links, thumb_pages = _eh_parse_gallery_page(text, gid)
    per_page = len(links) or 20
    for p in range(1, thumb_pages):
        st, text, _fu = _eh_get(H, url + "?" + urllib.parse.urlencode({"p": str(p)}))
        if st != 200:
            continue
        more, _tp = _eh_parse_gallery_page(text, gid)
        links.update(more)
    return links, per_page


def _eh_parse_single(text):
    m = re.search(r"<img id=\"img\" src=\"([^\"]+)\"", text or "")
    url = htmlmod.unescape(m.group(1)) if m else ""
    nl = re.search(r"nl\('([^']+)'\)", text or "")
    sk = re.search(r"showkey\s*=\s*\"([^\"]+)\"", text or "")
    return url, (nl.group(1) if nl else None), (sk.group(1) if sk else None)


def _eh_play(H, token=None, sid=None):
    raw = token if token is not None else sid
    gid, gtoken = _eh_sid(raw)
    if not gid:
        return {"pics": [], "header": dict(_eh_IMG_HEADER)}
    links, _per = _eh_gallery_links(H, gid, gtoken)
    if not links:
        return {"pics": [], "header": dict(_eh_IMG_HEADER)}
    gkey = "%d/%s" % (gid, gtoken)
    showkey = _eh_showkeys.get(gkey)
    page_headers = {"Referer": "%s/g/%d/%s/" % (_eh_BASE, gid, gtoken)}
    indexes = sorted(links.keys())
    # 先取第一页拿到 showkey, 其余页用 showpage 接口并行取 (串行逐页太慢,
    # 实测 6 路并行 30 页约 3 秒且无失败)。
    first_url = ""
    if not showkey:
        st, text, _fu = _eh_get(H, links[indexes[0]], headers=page_headers)
        if st == 200:
            first_url, _nl, sk = _eh_parse_single(text)
            if sk:
                showkey = sk
                _eh_showkeys[gkey] = sk

    def fetch(index):
        link = links[index]
        url = ""
        if showkey:
            imgkey_m = re.search(r"/s/([0-9a-f]{10})/", link)
            if imgkey_m:
                prev = links.get(index - 1, link)
                try:
                    st, text, _fu = _eh_post_json(
                        H, _eh_API,
                        {"method": "showpage", "gid": gid,
                         "page": index + 1, "imgkey": imgkey_m.group(1),
                         "showkey": showkey},
                        headers={"Origin": _eh_BASE, "Referer": prev})
                    if st == 200:
                        data = json.loads(text)
                        url, _nl, _sk = _eh_parse_single(
                            str(data.get("i3") or "")
                            + str(data.get("i6") or ""))
                except Exception:
                    url = ""
        if not url:
            try:
                st, text, _fu = _eh_get(H, link, headers=page_headers)
                if st == 200:
                    url, _nl, _sk = _eh_parse_single(text)
            except Exception:
                url = ""
        return index, url

    results = {}
    if first_url:
        results[indexes[0]] = first_url
    rest = [i for i in indexes if i not in results]
    if rest:
        with ThreadPoolExecutor(max_workers=6) as ex:
            for index, url in ex.map(fetch, rest):
                if url:
                    results[index] = url
    pics = [results[i] for i in indexes if results.get(i)]
    return {"pics": pics, "header": dict(_eh_IMG_HEADER)}


# ---------- 绅士漫画 (移植自上传版适配器, 明文整理) ----------
_wn_ORIGINS = ["https://www.wn001.cfd", "https://www.wn002.cfd", "https://www.wn10.cfd", "https://www.wnacg.com", "https://www.wnacg.ru"]
_wn_KEY = "wnacg"
_wn_IMG_HEADER = {"Referer": "https://www.wnacg.com/"}
_wn_CATS = [
    ("5", "同人志"), ("1", "同人志（汉化）"), ("12", "同人志（日文）"), ("16", "同人志（英文）"),
    ("6", "单行本"), ("9", "单行本（汉化）"), ("13", "单行本（日文）"), ("17", "单行本（英文）"),
    ("7", "短篇"), ("10", "短篇（汉化）"), ("14", "短篇（日文）"), ("18", "短篇（英文）"),
    ("19", "韩漫"), ("38", "韩漫合集"), ("2", "CG画集"), ("37", "AI图集"), ("22", "3D漫画"), ("3", "Cosplay"),
]
_wn_CAT_MAP = dict(_wn_CATS)
_wn_origin = [_wn_ORIGINS[3]]

_wn_classes = [{"id": "latest", "name": "最新"}, {"id": "ranking", "name": "排行榜"}]
for _cid, _cname in _wn_CATS:
    _wn_classes.append({"id": _cid, "name": _cname})
_wn_filters = {
    "ranking": [
        {"key": "period", "name": "周期", "value": [{"n": "今日", "v": "day"}, {"n": "本周", "v": "week"}, {"n": "本月", "v": "month"}, {"n": "今年", "v": "year"}]},
    ],
}

_wn_META = {
    "key": _wn_KEY,
    "name": "绅士漫画",
    "kind": "comic",
    "classes": _wn_classes,
    "filters": _wn_filters,
    "img_header": _wn_IMG_HEADER,
    "pic_proxy": False,
}


def _wn_text(s):
    s = re.sub(r"<[^>]+>", " ", str(s or ""))
    return re.sub(r"\s+", " ", htmlmod.unescape(s)).strip()


def _wn_img_url(value, origin):
    raw = str(value or "").strip()
    if not raw:
        return ""
    if raw.startswith("//"):
        raw = "https://" + raw.lstrip("/")
    elif raw.startswith("/"):
        raw = origin + raw
    elif not raw.startswith("http"):
        raw = origin + "/" + raw
    return raw.replace("http://", "https://", 1)


def _wn_origins_order():
    out = [_wn_origin[0]]
    for o in _wn_ORIGINS:
        if o not in out:
            out.append(o)
    return out


def _wn_request(H, path, check=None):
    last = None
    for origin in _wn_origins_order():
        try:
            st, text, _fu = H.get(origin + path, headers={"Referer": origin + "/"})
            if st != 200:
                last = (st, text)
                continue
            if check and not check(text):
                last = (st, text)
                continue
            _wn_origin[0] = origin
            return text, origin
        except Exception as e:
            last = e
    return None, None


def _wn_pagecount(text, pg):
    nums = []
    for m in re.finditer(r"-page-(\d+)", text or ""):
        nums.append(int(m.group(1)))
    for m in re.finditer(r"[?&]p=(\d+)", text or ""):
        nums.append(int(m.group(1)))
    pc = max(nums) if nums else int(pg)
    return max(pc, int(pg))


def _wn_parse_list(text, origin, pg):
    items = []
    seen = set()
    blocks = re.split(r"class=\"[^\"]*gallary_item[^\"]*\"", text or "")
    for block in blocks[1:]:
        am = re.search(r"href=\"([^\"]*/photos-index-aid-(\d+)\.html)\"[^>]*>(.*?)</a>", block, re.S)
        if not am:
            continue
        aid = am.group(2)
        if aid in seen:
            continue
        seen.add(aid)
        title = _wn_text(am.group(3))
        im = re.search(r"<img[^>]+(?:data-original|src)=\"([^\"]+)\"", block)
        if not title:
            tm = re.search(r"title=\"([^\"]+)\"", block)
            title = htmlmod.unescape(tm.group(1)) if tm else aid
        info_m = re.search(r"class=\"info_col[^\"]*\"[^>]*>(.*?)</div>", block, re.S)
        info = _wn_text(info_m.group(1)) if info_m else _wn_text(block[:1200])
        remarks = []
        pm = re.search(r"(\d+)\s*張圖片", info)
        if pm:
            remarks.append("%s页" % pm.group(1))
        dm = re.search(r"\d{4}-\d{2}-\d{2}", info)
        if dm:
            remarks.append(dm.group(0))
        cm = re.search(r"cate-(\d+)", block)
        if cm and _wn_CAT_MAP.get(cm.group(1)):
            remarks.append(_wn_CAT_MAP[cm.group(1)])
        items.append({
            "vod_id": "%s|%s" % (_wn_KEY, aid),
            "vod_name": title,
            "vod_pic": _wn_img_url(im.group(1) if im else "", origin),
            "vod_remarks": " ".join(remarks),
        })
    return {"list": items, "pagecount": _wn_pagecount(text, pg)}


def _wn_listing(H, cate, pg, filt):
    pg = max(1, int(pg or 1))
    filt = filt or {}
    cate = str(cate or "latest")
    if cate == "ranking":
        period = filt.get("period") or "week"
        if period not in ("day", "week", "month", "year"):
            period = "week"
        path = "/albums-favorite_ranking-page-%d-type-%s.html" % (pg, period)
    elif cate in _wn_CAT_MAP:
        if pg == 1:
            path = "/albums-index-cate-%s.html" % cate
        else:
            path = "/albums-index-page-%d-cate-%s.html" % (pg, cate)
    else:
        path = "/albums.html" if pg == 1 else "/albums-index-page-%d.html" % pg
    text, origin = _wn_request(H, path, check=lambda t: "gallary_item" in t or "gallary_wrap" in t)
    if text is None:
        return {"list": [], "pagecount": pg}
    return _wn_parse_list(text, origin, pg)


def _wn_search(H, wd, pg):
    pg = max(1, int(pg or 1))
    query = str(wd or "").strip()
    if not query:
        return _wn_listing(H, "latest", pg, {})
    if re.match(r"(?i)tag:", query):
        tag = query[4:].strip().strip("\"")
        if not tag:
            return {"list": [], "pagecount": pg}
        path = "/albums-index-page-%d-tag-%s.html" % (pg, urllib.parse.quote(tag))
    else:
        path = "/search/?q=%s&f=_all&s=create_time_DESC&syn=yes&p=%d" % (urllib.parse.quote(query), pg)
    text, origin = _wn_request(H, path, check=lambda t: "gallary_item" in t or "sr_compact" in t or "gallary_wrap" in t)
    if text is None:
        return {"list": [], "pagecount": pg}
    return _wn_parse_list(text, origin, pg)


def _wn_sid(sid):
    s = str(sid or "")
    if "|" in s:
        s = s.split("|", 1)[1]
    m = re.search(r"(\d{1,9})", s)
    return m.group(1) if m else ""


def _wn_detail(H, sid):
    aid = _wn_sid(sid)
    path = "/photos-index-aid-%s.html?order=asc&mode=list" % aid
    text, origin = _wn_request(H, path, check=lambda t: "userwrap" in t)
    if text is None:
        return {"name": "", "pic": "", "desc": "", "content": "", "episodes": [["图集", [["全集", aid]]]]}
    hm = re.search(r"class=\"userwrap[^\"]*\"[^>]*>.*?<h2[^>]*>(.*?)</h2>", text, re.S)
    name = _wn_text(hm.group(1)) if hm else aid
    cm = re.search(r"class=\"[^\"]*uwthumb[^\"]*\"[^>]*>.*?<img[^>]+src=\"([^\"]+)\"", text, re.S)
    pic = _wn_img_url(cm.group(1), origin) if cm else ""
    labels = []
    for lm in re.finditer(r"<label[^>]*>(.*?)</label>", text, re.S):
        labels.append(_wn_text(lm.group(1)))
    joined = " ".join(labels)
    category = ""
    for lab in labels:
        if lab.startswith("分類：") or lab.startswith("分类："):
            category = lab.split("：", 1)[1].strip()
    pm = re.search(r"頁數：(\d+)|页数：(\d+)", joined)
    pages = ""
    if pm:
        pages = pm.group(1) or pm.group(2)
    dm = re.search(r"class=\"uwconn[^\"]*\"[^>]*>.*?<p[^>]*>(.*?)</p>", text, re.S)
    desc_raw = _wn_text(dm.group(1)) if dm else ""
    desc_raw = re.sub(r"^簡介：|^简介：", "", desc_raw).strip()
    tags = []
    for tm in re.finditer(r"class=\"[^\"]*tagshow[^\"]*\"[^>]*>(.*?)</a>", text, re.S):
        t = _wn_text(tm.group(1))
        if t:
            tags.append(t)
    parts = []
    if category:
        parts.append("分类：%s" % category)
    if pages:
        parts.append("页数：%s" % pages)
    if tags:
        parts.append("标签：%s" % ", ".join(tags))
    desc = " / ".join(parts)
    content = (desc_raw + "\n" + desc).strip() if desc_raw else desc
    return {"name": name, "pic": pic, "desc": desc, "content": content, "episodes": [["图集", [["全集", aid]]]]}


def _wn_clean_json(raw):
    out = []
    i = 0
    quoted = False
    escaped = False
    n = len(raw)
    while i < n:
        ch = raw[i]
        if quoted:
            out.append(ch)
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == "\"":
                quoted = False
            i += 1
            continue
        if ch == "\"":
            quoted = True
            out.append(ch)
            i += 1
            continue
        if ch == ",":
            j = i + 1
            while j < n and raw[j] in " \t\r\n":
                j += 1
            if j < n and raw[j] in "}]":
                i += 1
                continue
        out.append(ch)
        i += 1
    return "".join(out)


def _wn_init_data(text):
    m = re.search(r"mReader\.initData\(\s*\{", text or "")
    if not m:
        return None
    start = m.end() - 1
    depth = 0
    quoted = False
    escaped = False
    end = start
    while end < len(text):
        ch = text[end]
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == "\"":
                quoted = False
        elif ch == "\"":
            quoted = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break
        end += 1
    if depth != 0:
        return None
    raw = text[start:end + 1]
    try:
        return json.loads(_wn_clean_json(raw))
    except Exception:
        return None


def _wn_play(H, token=None, sid=None):
    aid = _wn_sid(token if token is not None else sid)
    path = "/photos-item-aid-%s.html" % aid
    text, origin = _wn_request(H, path, check=lambda t: "mReader.initData" in t)
    pics = []
    if text is not None:
        data = _wn_init_data(text)
        if data and isinstance(data.get("page_url"), list):
            for raw in data["page_url"]:
                u = _wn_img_url(raw, origin)
                if u:
                    pics.append(u)
    header = {"Referer": (_wn_origin[0] + "/")}
    return {"pics": pics, "header": header}


# ---------- Gelbooru (移植自上传版适配器, 明文整理) ----------
_gel_BASE = "https://gelbooru.com"
_gel_KEY = "gelbooru"
_gel_PAGE_SIZE = 42
_gel_RATINGS = ["", "general", "sensitive", "questionable", "explicit"]
_gel_SORTS = ["", "score", "date"]

_gel_META = {
    "key": _gel_KEY,
    "name": "Gelbooru",
    "kind": "comic",
    "classes": [
        {"id": "popular", "name": "热门"},
    ],
    "filters": {
        "popular": [
            {"key": "rating", "name": "站点分级", "value": [
                {"n": "全部", "v": ""},
                {"n": "General", "v": "general"},
                {"n": "Sensitive", "v": "sensitive"},
                {"n": "Questionable", "v": "questionable"},
                {"n": "Explicit", "v": "explicit"},
            ]},
            {"key": "sort", "name": "排序", "value": [
                {"n": "评分", "v": "score"},
                {"n": "最新", "v": "date"},
            ]},
        ]
    },
    "img_header": {"Referer": "https://gelbooru.com/"},
    "pic_proxy": True,
}


def _gel_text(s):
    if not s:
        return ""
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    return htmlmod.unescape(s).strip()


def _gel_attr(tag, name):
    m = re.search(name + r"\s*=\s*\"([^\"]*)\"", tag)
    if m:
        return htmlmod.unescape(m.group(1))
    m = re.search(name + r"\s*=\s*'([^']*)'", tag)
    if m:
        return htmlmod.unescape(m.group(1))
    return ""


def _gel_site(u):
    if not u:
        return ""
    full = urllib.parse.urljoin(_gel_BASE + "/", str(u).strip())
    p = urllib.parse.urlparse(full)
    if p.scheme != "https" or not p.hostname:
        return ""
    if p.hostname == "gelbooru.com" or p.hostname.endswith(".gelbooru.com"):
        return full
    return ""


def _gel_sid(sid):
    s = str(sid or "")
    if "|" in s:
        s = s.split("|", 1)[1]
    return s



def _gel_safe_get(H, url, headers=None):
    try:
        return H.get(url, headers=headers)
    except Exception:
        return 0, "", url

def _gel_words(keyword, rating, sort, score=None):
    words = str(keyword or "").strip().split()
    words = [w for w in words if w]
    if rating:
        words = [w for w in words if not re.match(r"^-?rating:", w, flags=re.I)]
    if sort:
        words = [w for w in words if not re.match(r"^-?sort:", w, flags=re.I)]
    if rating:
        words.append("rating:%s" % rating)
    if sort:
        words.append("sort:score:desc" if sort == "score" else "sort:id:desc")
    return words


def _gel_cards(doc):
    out = []
    seen = set()
    for m in re.finditer(r"<a\s[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", doc, flags=re.S):
        href = htmlmod.unescape(m.group(1))
        if "page=post" not in href or "s=view" not in href or "id=" not in href:
            continue
        u = _gel_site(href)
        if not u:
            continue
        q = urllib.parse.parse_qs(urllib.parse.urlparse(u).query)
        ids = q.get("id") or []
        if not ids or not re.match(r"^\d{1,12}$", ids[0]):
            continue
        pid = ids[0]
        if pid in seen:
            continue
        block = m.group(2)
        im = re.search(r"<img\s[^>]*>", block)
        if not im:
            continue
        cover = _gel_site(_gel_attr(im.group(0), "src") or _gel_attr(im.group(0), "data-src"))
        if not cover:
            continue
        seen.add(pid)
        title = _gel_attr(im.group(0), "alt").strip() or ("Gelbooru #%s" % pid)
        out.append({"vod_id": "%s|%s" % (_gel_KEY, pid), "vod_name": title, "vod_pic": cover, "vod_remarks": ""})
    return out


def _gel_list_url(words, pg):
    pid = (pg - 1) * _gel_PAGE_SIZE
    return "%s/index.php?page=post&s=list&tags=%s&pid=%d" % (_gel_BASE, urllib.parse.quote(" ".join(words)), pid)


def _gel_listing(H, cate, pg, filt):
    pg = int(pg or 1)
    filt = filt or {}
    rating = str(filt.get("rating") or "")
    sort = str(filt.get("sort") if filt.get("sort") is not None else "score")
    if rating not in _gel_RATINGS:
        rating = ""
    if sort not in _gel_SORTS:
        sort = "score"
    url = _gel_list_url(_gel_words("", rating, sort), pg)
    st, text, _f = _gel_safe_get(H, url, headers={"Referer": _gel_BASE + "/"})
    if st != 200 or not text:
        return {"list": [], "pagecount": pg}
    items = _gel_cards(text)
    return {"list": items, "pagecount": pg + 1 if len(items) >= _gel_PAGE_SIZE else pg}


def _gel_search(H, wd, pg):
    pg = int(pg or 1)
    url = _gel_list_url(_gel_words(str(wd or ""), "", ""), pg)
    st, text, _f = _gel_safe_get(H, url, headers={"Referer": _gel_BASE + "/"})
    if st != 200 or not text:
        return {"list": [], "pagecount": pg}
    items = _gel_cards(text)
    return {"list": items, "pagecount": pg + 1 if len(items) >= _gel_PAGE_SIZE else pg}


def _gel_detail_data(H, sid):
    pid = _gel_sid(sid)
    if not re.match(r"^\d{1,12}$", pid):
        return "", "", ""
    url = "%s/index.php?page=post&s=view&id=%s" % (_gel_BASE, pid)
    st, text, _f = _gel_safe_get(H, url, headers={"Referer": _gel_BASE + "/"})
    if st != 200 or not text:
        return "", "", ""
    doc = text
    im = re.search(r"<img\s[^>]*id=\"image\"[^>]*>", doc)
    if not im:
        im = re.search(r"<img\s[^>]*>", doc[doc.find("id=\"image\"") - 200:doc.find("id=\"image\"") + 400]) if "id=\"image\"" in doc else None
    img_src = _gel_attr(im.group(0), "src") if im else ""
    original = ""
    for m in re.finditer(r"<a\s[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", doc, flags=re.S):
        if re.search(r"original image", _gel_text(m.group(2)), flags=re.I):
            original = htmlmod.unescape(m.group(1))
            break
    cover = _gel_site(original or img_src)
    tm = re.search(r"<title[^>]*>(.*?)</title>", doc, flags=re.S)
    ptitle = _gel_text(tm.group(1)) if tm else ""
    title = ptitle.split(" - Image View")[0].strip() or ("Gelbooru #%s" % pid)
    desc = ""
    sm = re.search(r"id=\"tag-sidebar\"[^>]*>(.*?)</ul>", doc, flags=re.S)
    if not sm:
        sm = re.search(r"class=\"tag-list\"[^>]*>(.*?)</ul>", doc, flags=re.S)
    if sm:
        desc = re.sub(r"\s+", " ", _gel_text(sm.group(1)))[:500]
    return title, cover, desc


def _gel_detail(H, sid):
    pid = _gel_sid(sid)
    title, cover, desc = _gel_detail_data(H, sid)
    full = "%s|%s" % (_gel_KEY, pid)
    return {"name": title, "pic": cover, "desc": desc, "content": desc, "episodes": [["图集", [["全集", full]]]]}


def _gel_play(H, token):
    _t, cover, _d = _gel_detail_data(H, token)
    pics = [cover] if cover else []
    return {"pics": pics, "header": {"Referer": "https://gelbooru.com/", "User-Agent": H.UA}}

# 新增站适配器注册表: site -> (META, listing, search, detail, play)
ADAPTERS = {
    "pornhub": (_ph_META, _ph_listing, _ph_search, _ph_detail, _ph_play),
    "rouvideo": (_rou_META, _rou_listing, _rou_search, _rou_detail, _rou_play),
    "nhentai": (_nh_META, _nh_listing, _nh_search, _nh_detail, _nh_play),
    "ehentai": (_eh_META, _eh_listing, _eh_search, _eh_detail, _eh_play),
    "wnacg": (_wn_META, _wn_listing, _wn_search, _wn_detail, _wn_play),
    "gelbooru": (_gel_META, _gel_listing, _gel_search, _gel_detail, _gel_play),
}


class _AdapterHTTP(object):
    """给移植适配器用的 HTTP 层: get/post 返回 (status, text, final_url),
    getb 返回 (status, bytes)。走 Spider 的 requests 会话 (带 cookie jar),
    这是上传版 urllib 层多站列表为空的主要修复点。"""

    UA = UA

    def __init__(self, spider, site):
        self._spider = spider
        self._site = site
        self.last_headers = {}

    def _headers(self, headers):
        hd = dict(headers or {})
        cookie = self._spider._cookies.get(self._site, "")
        if cookie:
            existing = None
            for k in list(hd.keys()):
                if k.lower() == "cookie":
                    existing = k
                    break
            if existing:
                if cookie not in hd[existing]:
                    hd[existing] = hd[existing] + "; " + cookie
            else:
                hd["Cookie"] = cookie
        return hd

    def get(self, url, headers=None, timeout=12):
        code, raw, hdrs, final = self._spider._http_full(
            "GET", url, headers=self._headers(headers), timeout=timeout)
        self.last_headers = hdrs
        return code, raw.decode("utf-8", "ignore"), final

    def post(self, url, data=None, headers=None, timeout=12):
        hd = self._headers(headers)
        body = data
        if isinstance(data, dict):
            body = urllib.parse.urlencode(data).encode("utf-8")
            if not any(k.lower() == "content-type" for k in hd):
                hd["Content-Type"] = "application/x-www-form-urlencoded"
        elif isinstance(data, str):
            body = data.encode("utf-8")
        code, raw, hdrs, final = self._spider._http_full(
            "POST", url, body=body, headers=hd, timeout=timeout)
        self.last_headers = hdrs
        return code, raw.decode("utf-8", "ignore"), final

    def getb(self, url, headers=None, timeout=12):
        code, raw, hdrs, final = self._spider._http_full(
            "GET", url, headers=self._headers(headers), timeout=timeout)
        self.last_headers = hdrs
        return code, raw


def _roud_chunk(data):
    """肉视频 PNG 伪装 HLS: 从 PNG 的 roUd chunk 里取出真实清单/分片。"""
    if not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = 8
    total = len(data)
    while pos + 8 <= total:
        ln = int.from_bytes(data[pos:pos + 4], "big")
        typ = data[pos + 4:pos + 8]
        if typ == b"roUd":
            return data[pos + 8:pos + 8 + ln]
        if ln < 0 or pos + 12 + ln > total + 4:
            break
        pos += 12 + ln
    return None


def _mime_of(data):
    if not data:
        return "application/octet-stream"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[:3] == b"GIF":
        return "image/gif"
    if data[4:8] == b"ftyp":
        return "image/avif"
    return "application/octet-stream"


class Spider(_BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.name = "HentaiPark"
        self.session = requests.Session() if requests else None
        self.lock = threading.Lock()
        self.last_error = ""
        self._cookies = {}
        self._img_cache = {}

    def init(self, extend=""):
        # extend 可传 JSON: {"cookies": {"pornhub": "name=value; ...", ...}}
        # 或 {"pornhub": "name=value; ..."}; 用于详情被拦截的站手动带 cookie。
        ext = extend
        if isinstance(ext, str) and ext.strip():
            try:
                ext = json.loads(ext)
            except Exception:
                ext = {}
        if isinstance(ext, dict):
            ck = ext.get("cookies")
            if isinstance(ck, dict):
                for k, v in ck.items():
                    if isinstance(v, str) and v:
                        self._cookies[str(k)] = v
            for k in list(SITES.keys()):
                v = ext.get(k)
                if isinstance(v, str) and v:
                    self._cookies[k] = v
        return True

    def getName(self):
        return self.name

    def isVideoFormat(self, url):
        u = str(url or "")
        if u.startswith("pics://") or "rou=pl" in u:
            return True
        return any(f in u.lower()
                   for f in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    # ---------- HTTP ----------
    def _http_full(self, method, url, body=None, headers=None, timeout=20,
                   json_body=None):
        h = {"User-Agent": UA,
             "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
        if headers:
            h.update(headers)
        if self.session is not None:
            last = None
            # 真机网络下个别站会出现证书校验失败或桌面 UA 被门禁拦截而
            # 本机正常的情况: 依次尝试 默认 -> 关证书校验 -> 移动 UA。
            # 只在前一次失败/被拦时才走兜底, 正常站行为不变。
            mobile = dict(h)
            mobile["User-Agent"] = (
                "Mozilla/5.0 (Linux; Android 13; Pixel 7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Mobile Safari/537.36")
            queue = [(h, True)]
            tried = set()
            while queue and len(tried) < 3:
                hd, verify = queue.pop(0)
                key = (hd.get("User-Agent"), verify)
                if key in tried:
                    continue
                tried.add(key)
                try:
                    if not verify:
                        warnings.filterwarnings(
                            "ignore", message="Unverified HTTPS request.*")
                    r = self.session.request(method, url, data=body,
                                             json=json_body, headers=hd,
                                             timeout=timeout, verify=verify)
                    if r.status_code in (403, 503):
                        queue.append((mobile, verify))
                        if verify:
                            queue.append((hd, False))
                        if queue and len(tried) < 3:
                            continue
                    return (r.status_code, r.content, dict(r.headers),
                            r.url)
                except Exception as e:
                    last = e
                    # 只有证书类错误才值得关校验重试; 连接被断/超时重试
                    # 同一入口只会拖慢到客户端超时, 直接交上层换镜像。
                    msg = str(e).lower()
                    if verify and ("certificate" in msg or "ssl" in msg):
                        queue.append((hd, False))
                    else:
                        queue = []
            raise last
        data = body
        if json_body is not None:
            data = json.dumps(json_body).encode()
            h["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=h,
                                     method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(), dict(r.headers.items()), r.geturl()
        except urllib.error.HTTPError as e:
            return e.code, e.read(), dict(e.headers.items()), e.geturl() or url

    def _http(self, method, url, body=None, headers=None, timeout=20,
              json_body=None):
        code, raw, hdrs, _final = self._http_full(
            method, url, body=body, headers=headers, timeout=timeout,
            json_body=json_body)
        return code, raw, hdrs

    def _get_text(self, url, referer=None, timeout=20):
        headers = {"Referer": referer} if referer else None
        code, raw, _ = self._http("GET", url, headers=headers,
                                  timeout=timeout)
        if code != 200:
            raise IOError("http %s %s" % (code, url))
        return raw.decode("utf-8", "ignore")

    def _get_json(self, url, referer=None, timeout=25):
        return json.loads(self._get_text(url, referer, timeout))

    # ---------- 通用 ----------
    def _proxy_base(self):
        try:
            return self.getProxyUrl() or ""
        except Exception:
            return ""

    def _proxy_join(self, query):
        base = self._proxy_base()
        if not base:
            return ""
        sep = "&" if "?" in base else "?"
        return base + sep + query

    def _pic(self, site, url):
        url = str(url or "").strip()
        if not url:
            return ""
        if site in ("huangdou", "drama91"):
            # 封面字节 AES-CBC 加密, 走 localProxy 解密
            joined = self._proxy_join(
                "type=img&url=" + urllib.parse.quote(
                    base64.b64encode(url.encode()).decode(), safe=""))
            if joined:
                return joined
            return url + "@Referer=https://%s/" % (
                "aihuangdou.com" if site == "huangdou" else "91crdjai.com")
        meta = (ADAPTERS.get(site) or [{}])[0]
        if meta.get("pic_proxy"):
            joined = self._proxy_join(
                "type=pic&k=%s&u=%s" % (site, _b64u(url.encode())))
            if joined:
                return joined
        return url

    def localProxy(self, param):
        try:
            p = param or {}
            if isinstance(p, str):
                p = dict(urllib.parse.parse_qsl(p))
            if p.get("rou"):
                return self._rou_proxy(p.get("rou"), p.get("u") or "")
            ptype = p.get("type") or ""
            if ptype == "img":
                return self._drama_pic_proxy(p.get("url") or p.get("u") or "")
            if ptype == "pic":
                return self._generic_pic_proxy(p.get("k") or "",
                                               p.get("u") or "")
            return [404, "text/plain", "", {}]
        except Exception as e:
            self.last_error = "localProxy %s" % e
            print("[HentaiPark] localProxy 失败: %s" % e)
            return [404, "text/plain", "", {}]

    def _drama_pic_proxy(self, raw_url):
        raw_url = urllib.parse.unquote(str(raw_url or ""))
        try:
            url = base64.b64decode(raw_url).decode()
        except Exception:
            url = _unb64u(raw_url).decode()
        if not url.startswith("http"):
            return [404, "text/plain", "", {}]
        code, content, _ = self._http("GET", url, timeout=15)
        if code != 200 or not content:
            return [404, "text/plain", "", {}]
        img = decrypt_image(content)
        return [200, _mime_of(img), img, {}]

    def _generic_pic_proxy(self, site, raw_u):
        try:
            url = _unb64u(str(raw_u or "")).decode()
        except Exception:
            url = str(raw_u or "")
        if not url.startswith("http"):
            return [404, "text/plain", "", {}]
        if url in self._img_cache:
            data = self._img_cache[url]
            return [200, _mime_of(data), data, {}]
        meta = (ADAPTERS.get(site) or [{}])[0]
        hd = dict(meta.get("img_header") or {})
        http = _AdapterHTTP(self, site)
        for i in range(3):
            try:
                code, data = http.getb(url, headers=hd, timeout=20)
                if code == 200 and data and _mime_of(data) != "application/octet-stream":
                    if len(self._img_cache) > 24:
                        self._img_cache.clear()
                    self._img_cache[url] = data
                    return [200, _mime_of(data), data, {}]
            except Exception:
                pass
            time.sleep(0.4 * (i + 1))
        return [404, "text/plain", "", {}]

    def _rou_proxy(self, mode, raw_u):
        try:
            url = _unb64u(str(raw_u or "")).decode()
        except Exception:
            url = str(raw_u or "")
        if not url.startswith("http"):
            return [404, "text/plain", "", {}]
        code, data, _ = self._http(
            "GET", url, headers={"Referer": "https://rou.video/"},
            timeout=25)
        if code != 200 or not data:
            return [404, "text/plain", "", {}]
        chunk = _roud_chunk(data)
        if mode == "seg":
            if chunk:
                if chunk[:1] == b"\x47":
                    return [200, "video/MP2T", chunk, {}]
                if len(chunk) > 1 and chunk[1:2] == b"\x47":
                    return [200, "video/MP2T", chunk[1:], {}]
                # key 等非分片内容原样返回
                return [200, "application/octet-stream", chunk, {}]
            return [200, _mime_of(data), data, {}]
        if not chunk:
            return [404, "text/plain", "", {}]
        if chunk[:7] == b"#EXTM3U":
            text = chunk.decode("utf-8", "ignore")
        else:
            try:
                raw = chunk[1:] if chunk[:1] == b"\x01" else chunk
                text = zlib.decompress(raw).decode("utf-8", "ignore")
            except Exception:
                return [404, "text/plain", "", {}]
        lines = []
        for line in text.splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                absu = urllib.parse.urljoin(url, s)
                joined = self._proxy_join("rou=seg&u=" + _b64u(absu.encode()))
                lines.append(joined or absu)
            elif s.startswith("#") and 'URI="' in s:
                def _rw(m):
                    absu = urllib.parse.urljoin(url, m.group(1))
                    joined = self._proxy_join(
                        "rou=seg&u=" + _b64u(absu.encode()))
                    return 'URI="%s"' % (joined or absu)
                lines.append(re.sub(r'URI="([^"]+)"', _rw, line))
            else:
                lines.append(line)
        body = "\n".join(lines).encode("utf-8")
        return [200, "application/vnd.apple.mpegurl", body, {}]

    def proxyPic(self, params):
        return self.localProxy(params)

    def _vod(self, site, vid, title, cover, remarks=""):
        return {
            "vod_id": "%s|%s" % (site, vid),
            "vod_name": _clean(title),
            "vod_pic": self._pic(site, cover),
            "vod_remarks": remarks or SITES.get(site, site),
        }

    def _page_result(self, items, pg, pages=1, total=None):
        return {"list": items, "page": int(pg),
                "pagecount": max(int(pages or 1), 1), "limit": 24,
                "total": total if total is not None else len(items)}

    @staticmethod
    def _max_page(text, pattern):
        pages = [int(x) for x in re.findall(pattern, text)]
        return max(pages) if pages else 1

    # ---------- 123AV ----------
    def _av123_cards(self, text):
        items, seen = [], set()
        for m in re.finditer(
                r'href="/cn/v/([a-z0-9][a-z0-9_-]+)"[^>]*>\s*'
                r'<img class="card__img" src="([^"]+)" alt="([^"]*)"',
                text):
            vid, cover, title = m.group(1), m.group(2), m.group(3)
            if vid in seen:
                continue
            seen.add(vid)
            items.append(self._vod("av123", vid, title, cover, "123AV"))
        if not items:  # 兜底: 任意顺序的封面图
            for m in re.finditer(
                    r'href="/cn/v/([a-z0-9][a-z0-9_-]+)"', text):
                vid = m.group(1)
                if vid in seen:
                    continue
                seen.add(vid)
                items.append(self._vod("av123", vid, vid.upper(), "",
                                       "123AV"))
        return items

    def _av123_list(self, path, pg, params=None):
        url = "https://123av.com" + path
        if pg > 1 or params:
            q = dict(params or {})
            if pg > 1:
                q["page"] = pg
            url += "?" + urllib.parse.urlencode(q)
        text = self._get_text(url)
        items = self._av123_cards(text)
        pages = max(self._max_page(text, r"[?&]page=(\d+)"), pg)
        return self._page_result(items, pg, pages,
                                 len(items) * pages if pages > 1 else len(items))

    def _av123_episodes(self, text):
        m = re.search(r"player\(JSON\.parse\('((?:\\.|[^'\\])*)'\)", text)
        if not m:
            return []
        def literal(v):
            return re.sub(
                r"\\(u[0-9a-f]{4}|x[0-9a-f]{2}|[\\/'\"nrt])",
                lambda e: chr(int(e.group(1)[1:], 16))
                if e.group(1)[0] in "ux"
                else {"n": "\n", "r": "\r", "t": "\t"}.get(e.group(1),
                                                           e.group(1)),
                v, flags=re.I)
        try:
            data = json.loads(literal(m.group(1)))
        except Exception:
            return []
        return [e for e in data if isinstance(e, dict) and e.get("url")]

    def _av123_detail(self, vid):
        text = self._get_text("https://123av.com/cn/v/%s" % vid)
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if m:
            title = _clean(m.group(1))
        cover = ""
        m = re.search(r'property="og:image" content="([^"]+)"', text)
        if m:
            cover = m.group(1)
        if not cover:
            eps = self._av123_episodes(text)
            if eps:
                pm = re.search(r"[?&]poster=([^&]+)", eps[0]["url"])
                if pm:
                    cover = urllib.parse.unquote(pm.group(1))
        if not title:
            raise IOError("123av detail empty")
        return {
            "vod_id": "av123|%s" % vid, "vod_name": title,
            "vod_pic": self._pic("av123", cover), "vod_remarks": "123AV",
            "vod_year": "", "vod_area": "", "vod_actor": "",
            "vod_director": "", "vod_content": "", "type_name": "",
            "vod_play_from": "123AV",
            "vod_play_url": "播放$av123|%s" % vid,
        }

    def _av123_play(self, vid):
        text = self._get_text("https://123av.com/cn/v/%s" % vid)
        eps = self._av123_episodes(text)
        if not eps:
            raise IOError("123av no episode")
        token_m = re.search(r"/e/([a-z0-9_]+)", eps[0]["url"], re.I)
        if not token_m:
            raise IOError("123av token empty")
        token = token_m.group(1)
        origin = "https://sadie-shop.site"
        referer = "%s/e/%s" % (origin, token)
        data = self._get_json("%s/stream?id=%s" % (origin, token),
                              referer=referer)
        url = ((data.get("media") or {}).get("stream") or "")
        if not url.startswith("http"):
            raise IOError("123av stream empty")
        # 实测: 清单默认 UA 403, 浏览器 UA + Referer + Origin 才 200
        header = {"User-Agent": UA, "Referer": referer, "Origin": origin}
        return url, header

    # ---------- 短剧站 (黄豆 / 91短剧, 同构) ----------
    _DRAMA = {
        "huangdou": {"base": "https://aihuangdou.com",
                     "channels": {"duanju": "duanju", "manju": "dongman-sm"}},
        "drama91": {"base": "https://91crdjai.com",
                    "channels": {"duanju": "duanju", "manju": "dongman-sm",
                                 "zhenrenju": "zhibo-huifang"}},
    }

    def _drama_cards(self, site, text):
        items, seen = [], set()
        if site == "huangdou":
            pat = (r'href="/drama/(\d+)/"[^>]*data-track-item-name="([^"]*)"'
                   r'.*?<img[^>]+(?:data-src|src)="([^"]+)"')
            for m in re.finditer(pat, text, re.S):
                vid, title, cover = m.group(1), m.group(2), m.group(3)
                if vid in seen or "drama-loading" in cover:
                    continue
                seen.add(vid)
                items.append(self._vod(site, vid, title, cover,
                                       SITES[site]))
        else:
            pat = (r'href="/(duanju|manju|zhenrenju|shipin)/(\d+)'
                   r'(?:-[^"/]*)?/"[^>]*data-track-item-name="([^"]*)"'
                   r'.*?<img[^>]+(?:data-src|src)="([^"]+)"')
            for m in re.finditer(pat, text, re.S):
                vid = "%s/%s" % (m.group(1), m.group(2))
                if vid in seen:
                    continue
                seen.add(vid)
                items.append(self._vod(site, vid, m.group(3), m.group(4),
                                       SITES[site]))
        return items

    def _drama_list(self, site, category, pg):
        cfg = self._DRAMA[site]
        channel = cfg["channels"][category]
        url = ("%s/api/list/fragment?scope=%s&key=%s&sort=hot&page=%d"
               % (cfg["base"],
                  "ninechannel" if site == "huangdou" else "category",
                  channel, pg))
        text = self._get_text(url, referer=cfg["base"] + "/")
        items = self._drama_cards(site, text)
        pages = 1
        m = re.search(r'data-pages="(\d+)"', text)
        if m:
            pages = int(m.group(1))
        return self._page_result(items, pg, pages,
                                 len(items) * pages if pages > 1 else len(items))

    def _drama_search(self, site, key, pg):
        cfg = self._DRAMA[site]
        kw = urllib.parse.quote(str(key), safe="")
        if site == "huangdou":
            path = "/search/video/%s/%s" % (kw, "%d/" % pg if pg > 1 else "")
        else:
            path = "/search/%s/%s" % (kw, "%d/" % pg if pg > 1 else "")
        text = self._get_text(cfg["base"] + path, referer=cfg["base"] + "/")
        items = self._drama_cards(site, text)
        pages = 1
        m = re.search(r'data-pages="(\d+)"', text)
        if m:
            pages = int(m.group(1))
        return items, pages

    def _drama_detail(self, site, vid):
        cfg = self._DRAMA[site]
        if site == "huangdou":
            url = "%s/drama/%s/" % (cfg["base"], vid)
        else:
            url = "%s/%s/" % (cfg["base"], vid)
        text = self._get_text(url, referer=cfg["base"] + "/")
        title = ""
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if m:
            title = _clean(m.group(1))
        cover = ""
        m = re.search(r'<img[^>]+data-src="(https://[^"]+)"', text)
        if m:
            cover = m.group(1)
        eps = []
        if site == "huangdou":
            nums = sorted(set(int(x) for x in re.findall(
                r'href="/video/%s/(\d+)/"' % re.escape(vid), text)))
            if not nums and re.search(r'href="/video/%s/"' % re.escape(vid),
                                      text):
                nums = [1]
        else:
            nums = sorted(set(int(x) for x in re.findall(
                r'href="/%s(?:-[^"/]*)?/(\d+)/"' % re.escape(vid), text)))
            if not nums:
                nums = [1]
        for n in nums:
            eps.append("第%d集$%s|%s_%d" % (n, site, vid, n))
        if not title:
            raise IOError("%s detail empty" % site)
        return {
            "vod_id": "%s|%s" % (site, vid), "vod_name": title,
            "vod_pic": self._pic(site, cover), "vod_remarks": SITES[site],
            "vod_year": "", "vod_area": "", "vod_actor": "",
            "vod_director": "", "vod_content": "", "type_name": "",
            "vod_play_from": SITES[site],
            "vod_play_url": "#".join(eps),
        }

    def _drama_play(self, site, vid, ep):
        cfg = self._DRAMA[site]
        numeric = vid.split("/")[-1]
        code, raw, _ = self._http(
            "POST",
            "%s/api/videos/%s/episodes/%s/playback"
            % (cfg["base"], numeric, ep),
            json_body={},
            headers={"Referer": cfg["base"] + "/", "Origin": cfg["base"]})
        if code != 200:
            raise IOError("%s playback http %s" % (site, code))
        result = json.loads(raw.decode("utf-8", "ignore"))
        data = result.get("data") or {}
        if result.get("status") != 1 or not data:
            raise IOError("%s playback empty" % site)
        url = ((data.get("streams") or {}).get("main") or "")
        if not url.startswith("http"):
            raise IOError("%s stream empty" % site)
        header = {"User-Agent": UA, "Referer": cfg["base"] + "/"}
        cdn = data.get("cdn") or {}
        if cdn.get("m3u8Enabled") and cdn.get("authValue"):
            header["x-cdn-auth"] = str(cdn["authValue"])
            header["x-cdn-app"] = str(cdn.get("app") or "")
        return url, header

    # ---------- Eporner ----------
    def _eporner_api(self, path, params):
        q = dict(params)
        q["format"] = "json"
        return self._get_json("https://www.eporner.com/api/v2/video" + path
                              + "?" + urllib.parse.urlencode(q))

    def _eporner_card(self, v):
        thumb = (v.get("default_thumb") or {}).get("src") or v.get("thumb")
        return self._vod("eporner", v.get("id"), v.get("title"), thumb,
                         str(v.get("length_min") or "Eporner"))

    def _eporner_list(self, order, pg, keyword="all"):
        data = self._eporner_api("/search/", {
            "query": keyword, "per_page": 24, "page": pg, "order": order})
        items = [self._eporner_card(v) for v in data.get("videos") or []
                 if v.get("id") and v.get("title")]
        pages = int(data.get("total_pages") or 1)
        return self._page_result(items, pg, pages,
                                 int(data.get("total_count") or len(items)))

    def _eporner_detail(self, vid):
        data = self._eporner_api("/id/", {"id": vid})
        v = data.get("video") or data
        if not v.get("title"):
            raise IOError("eporner detail empty")
        card = self._eporner_card(v)
        return {
            "vod_id": card["vod_id"], "vod_name": card["vod_name"],
            "vod_pic": card["vod_pic"], "vod_remarks": "Eporner",
            "vod_year": "", "vod_area": "", "vod_actor": "",
            "vod_director": "",
            "vod_content": _clean(v.get("description")),
            "type_name": str(v.get("keywords") or ""),
            "vod_play_from": "Eporner",
            "vod_play_url": "播放$eporner|%s" % vid,
        }

    def _eporner_play(self, vid):
        data = self._eporner_api("/id/", {"id": vid})
        v = data.get("video") or data
        hashv = str(v.get("hash") or "")
        page_url = str(v.get("url")
                       or "https://www.eporner.com/video-%s/" % vid)
        if not hashv:
            page = self._get_text(page_url)
            m = re.search(r"EP\.video\.player\.hash\s*=\s*['\"]([a-f0-9]{32})['\"]",
                          page, re.I)
            hashv = m.group(1) if m else ""
        if not hashv:
            raise IOError("eporner hash empty")

        def b36(n):
            digits = "0123456789abcdefghijklmnopqrstuvwxyz"
            out = ""
            while n:
                n, r = divmod(n, 36)
                out = digits[r] + out
            return out or "0"

        transformed = "".join(b36(int(hashv[i:i + 8], 16))
                              for i in range(0, 32, 8))
        media = self._get_json(
            "https://www.eporner.com/xhr/video/%s?%s" % (
                urllib.parse.quote(vid, safe=""),
                urllib.parse.urlencode({
                    "hash": transformed, "device": "generic",
                    "domain": "www.eporner.com", "fallback": "false"})))
        sources = ((media.get("sources") or {}).get("mp4")
                   or media.get("sources") or {})
        out = []
        for label, entry in sources.items():
            url = entry if isinstance(entry, str) else (entry or {}).get("src")
            if url and str(url).startswith("https://"):
                quality = int(re.sub(r"\D", "", str(label)) or 0)
                out.append((quality, str(url)))
        if not out:
            raise IOError("eporner no mp4")
        out.sort(reverse=True)
        pick = next((u for q, u in out if q <= 1080), out[-1][1])
        header = {"User-Agent": UA, "Referer": "https://www.eporner.com/"}
        return pick, header

    # ---------- XVideos ----------
    def _xvideos_cards(self, text):
        items, seen = [], set()
        for block in re.split(r'class="thumb-block', text)[1:]:
            m = re.search(r'href="(/video\.([a-z0-9]+)/[^"]+)"', block)
            if not m or m.group(2) in seen:
                continue
            img = re.search(r'data-src="(https://[^"]+)"', block)
            title = ""
            tm = re.search(r'class="title"[^>]*>.*?<a[^>]+title="([^"]+)"',
                           block, re.S)
            if tm:
                title = tm.group(1)
            else:
                tm = re.search(r'<a[^>]+href="/video\.[^"]+"[^>]*>(.*?)</a>',
                               block, re.S)
                if tm:
                    title = _clean(tm.group(1))
            if not title:
                continue
            seen.add(m.group(2))
            vid = m.group(1).lstrip("/")
            items.append(self._vod("xvideos", vid, title,
                                   img.group(1) if img else "", "XVideos"))
        return items

    def _xvideos_list(self, pg, keyword=None):
        if keyword:
            url = "https://www.xvideos.com/?" + urllib.parse.urlencode(
                {"k": keyword, "sort": "relevance",
                 **({"p": pg - 1} if pg > 1 else {})})
        else:
            url = "https://www.xvideos.com/best" + (
                "/%d" % (pg - 1) if pg > 1 else "")
        text = self._get_text(url)
        items = self._xvideos_cards(text)
        # /best 按日期分页, 总页数未知; 有列表就给下一页
        pages = pg + 1 if items else pg
        return self._page_result(items, pg, pages, len(items) * pages)

    def _xvideos_detail(self, vid):
        url = "https://www.xvideos.com/" + vid
        text = self._get_text(url)
        title = cover = ""
        m = re.search(r'property="og:title" content="([^"]+)"', text)
        if m:
            title = _clean(m.group(1))
        m = re.search(r'property="og:image" content="([^"]+)"', text)
        if m:
            cover = m.group(1)
        if not title:
            raise IOError("xvideos detail empty")
        return {
            "vod_id": "xvideos|%s" % vid, "vod_name": title,
            "vod_pic": self._pic("xvideos", cover),
            "vod_remarks": "XVideos", "vod_year": "", "vod_area": "",
            "vod_actor": "", "vod_director": "", "vod_content": "",
            "type_name": "", "vod_play_from": "XVideos",
            "vod_play_url": "播放$xvideos|%s" % vid,
        }

    def _xvideos_play(self, vid):
        url = "https://www.xvideos.com/" + vid
        text = self._get_text(url)
        for method in ("setVideoUrlHigh", "setVideoUrlLow", "setVideoHLS"):
            m = re.search(r"html5player\.%s\('([^']+)'\)" % method, text)
            if m:
                media = m.group(1).replace("\\/", "/")
                header = {"User-Agent": UA, "Referer": url}
                return media, header
        raise IOError("xvideos no media")


    # ---------- 新增站适配器分发 ----------
    def _adapter_http(self, site):
        return _AdapterHTTP(self, site)

    def _fix_adapter_cards(self, site, cards):
        out = []
        for c in cards or []:
            if not isinstance(c, dict) or not c.get("vod_id"):
                continue
            c = dict(c)
            c["vod_name"] = _clean(c.get("vod_name"))
            if c.get("vod_pic"):
                c["vod_pic"] = self._pic(site, c.get("vod_pic"))
            if not c.get("vod_remarks"):
                c["vod_remarks"] = SITES.get(site, site)
            out.append(c)
        return out

    def _adapter_category(self, site, sub, pg, extend):
        meta, listing, _search, _detail, _play = ADAPTERS[site]
        filt = extend if isinstance(extend, dict) else {}
        r = listing(self._adapter_http(site), sub, pg, filt) or {}
        items = self._fix_adapter_cards(site, r.get("list") or [])
        pages = int(r.get("pagecount") or 1)
        return self._page_result(items, pg, pages,
                                 len(items) * pages if pages > 1 else len(items))

    def _adapter_search(self, site, key, pg):
        _meta, _listing, search, _detail, _play = ADAPTERS[site]
        r = search(self._adapter_http(site), key, pg) or {}
        items = self._fix_adapter_cards(site, r.get("list") or [])
        return items, int(r.get("pagecount") or 1), len(items)

    def _adapter_detail(self, site, vid):
        meta, _listing, _search, detail, _play = ADAPTERS[site]
        d = {}
        for attempt in range(2):
            try:
                d = detail(self._adapter_http(site), vid) or {}
            except Exception as e:
                print("[HentaiPark] %s 详情重试失败: %s" % (site, e))
                d = {}
            if d.get("name"):
                break
            time.sleep(0.8)
        if not d.get("name"):
            raise IOError("%s detail empty (可能被拦截/需 cookie)" % site)
        vod = {
            "vod_id": "%s|%s" % (site, vid),
            "vod_name": _clean(d.get("name")),
            "vod_pic": self._pic(site, d.get("pic") or ""),
            "vod_remarks": SITES.get(site, site),
            "vod_year": "", "vod_area": "", "vod_actor": "",
            "vod_director": "",
            "vod_content": _clean(d.get("content") or d.get("desc") or ""),
            "type_name": "",
        }
        if meta.get("kind") == "comic":
            token = _b64u(str(vid).encode())
            vod["vod_play_from"] = "代理看图$$$直连看图"
            vod["vod_play_url"] = ("全集$%s|px:%s$$$全集$%s|dir:%s"
                                    % (site, token, site, token))
            return vod
        froms, urls = [], []
        for line in d.get("episodes") or []:
            if not line or len(line) < 2:
                continue
            eps = []
            for ep in line[1] or []:
                if not ep or len(ep) < 2:
                    continue
                eps.append("%s$%s|%s" % (
                    str(ep[0]).replace("$", " ").replace("#", " "),
                    site, _b64u(str(ep[1]).encode())))
            if eps:
                froms.append(str(line[0]))
                urls.append("#".join(eps))
        if not froms:
            raise IOError("%s detail no episodes" % site)
        vod["vod_play_from"] = "$$$".join(froms)
        vod["vod_play_url"] = "$$$".join(urls)
        return vod

    def _adapter_play(self, site, rest):
        meta, _listing, _search, _detail, play = ADAPTERS[site]
        http = self._adapter_http(site)
        if meta.get("kind") == "comic":
            mode, _, token = rest.partition(":")
            if mode not in ("px", "dir") or not token:
                raise IOError("bad comic play id")
            vid = _unb64u(token).decode()
            r = play(http, vid) or {}
            pics = [str(u) for u in (r.get("pics") or []) if u]
            if not pics:
                raise IOError("%s no pics" % site)
            if mode == "px":
                wrapped = []
                for u in pics:
                    joined = self._proxy_join(
                        "type=pic&k=%s&u=%s" % (site, _b64u(u.encode())))
                    wrapped.append(joined or u)
                pics = wrapped
            return "pics://" + "&&".join(pics), {"User-Agent": UA}
        token = _unb64u(rest).decode()
        r = {}
        for attempt in range(2):
            try:
                r = play(http, token) or {}
            except Exception as e:
                print("[HentaiPark] %s 播放重试失败: %s" % (site, e))
                r = {}
            if r.get("url"):
                break
            time.sleep(0.8)
        url = str(r.get("url") or "")
        if not url:
            raise IOError("%s play url empty" % site)
        header = dict(r.get("header") or {})
        header.setdefault("User-Agent", UA)
        if site == "rouvideo":
            joined = self._proxy_join("rou=pl&u=" + _b64u(url.encode()))
            if joined:
                return joined, header
            print("[HentaiPark] 肉视频无 localProxy, 直连清单大概率不可播")
        return url, header

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name}
                   for tid, name in CATEGORIES]
        filters = {}
        for site, (meta, _l, _s, _d, _p) in ADAPTERS.items():
            tids = set()
            for c in meta.get("classes") or []:
                tid = "%s|%s" % (site, c.get("id"))
                tids.add(tid)
                classes.append({
                    "type_id": tid,
                    "type_name": "%s·%s" % (meta.get("name") or site,
                                            c.get("name") or c.get("id"))})
            for cid, rows in (meta.get("filters") or {}).items():
                tid = "%s|%s" % (site, cid)
                if tid in tids and isinstance(rows, list) and rows:
                    filters[tid] = rows
        out = {"class": classes}
        if filter:
            out["filters"] = filters
        return out

    def homeVideoContent(self):
        items = []
        for tid in ("av123|hot", "huangdou|duanju",
                    "eporner|top-weekly", "pornhub|recommend",
                    "nhentai|latest"):
            try:
                res = self.categoryContent(tid, 1, False, {})
                items.extend((res.get("list") or [])[:8])
            except Exception as e:
                print("[HentaiPark] 首页 %s 失败: %s" % (tid, e))
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        site, _, sub = str(tid).partition("|")
        try:
            if site == "av123":
                return self._av123_list("/cn/" + sub, pg)
            if site in ("huangdou", "drama91"):
                return self._drama_list(site, sub, pg)
            if site == "eporner":
                return self._eporner_list(sub, pg)
            if site == "xvideos":
                return self._xvideos_list(pg)
            if site in ADAPTERS:
                return self._adapter_category(site, sub, pg, extend)
            raise IOError("unknown category %s" % tid)
        except Exception as e:
            self.last_error = "category %s" % e
            print("[HentaiPark] 分类失败 %s p%s: %s" % (tid, pg, e))
            return self._page_result([], pg, 1, 0)

    def detailContent(self, ids):
        vod_id = str(ids[0]) if ids else ""
        site, _, vid = vod_id.partition("|")
        try:
            if site == "av123":
                vod = self._av123_detail(vid)
            elif site in ("huangdou", "drama91"):
                vod = self._drama_detail(site, vid)
            elif site == "eporner":
                vod = self._eporner_detail(vid)
            elif site == "xvideos":
                vod = self._xvideos_detail(vid)
            elif site in ADAPTERS:
                vod = self._adapter_detail(site, vid)
            else:
                raise IOError("unknown site %s" % site)
            return {"list": [vod]}
        except Exception as e:
            self.last_error = "detail %s" % e
            print("[HentaiPark] 详情失败 %s: %s" % (vod_id, e))
            return {"list": []}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg) if str(pg).isdigit() else 1
        jobs = [
            ("av123", lambda: (self._av123_list(
                "/cn/search", pg, {"keyword": key, "sort": "relevant"}
            )["list"], 1, 0)),
            ("huangdou", lambda: (*self._drama_search("huangdou", key, pg), 0)),
            ("drama91", lambda: (*self._drama_search("drama91", key, pg), 0)),
            ("eporner", lambda: (self._eporner_list(
                "top-weekly", pg, keyword=key)["list"], 1, 0)),
            ("xvideos", lambda: (self._xvideos_list(pg, keyword=key)["list"],
                                 1, 0)),
        ]
        for site in ADAPTERS:
            jobs.append((site, (lambda s: lambda: self._adapter_search(
                s, key, pg))(site)))

        def run(job):
            site, fn = job
            try:
                got, got_pages, _ = fn()
                return site, got[:12], int(got_pages or 1)
            except Exception as e:
                print("[HentaiPark] 搜索 %s 失败: %s" % (site, e))
                return site, [], 1

        items, pages = [], 1
        with ThreadPoolExecutor(max_workers=6) as ex:
            for _site, got, got_pages in ex.map(run, jobs):
                items.extend(got)
                pages = max(pages, got_pages)
        return self._page_result(items, pg, pages, len(items))

    def playerContent(self, flag, id, vipFlags):
        header = json.dumps({"User-Agent": UA})
        try:
            site, _, rest = str(id).partition("|")
            if site == "av123":
                url, hdr = self._av123_play(rest)
            elif site in ("huangdou", "drama91"):
                vid, _, ep = rest.rpartition("_")
                if not vid or not ep.isdigit():
                    raise IOError("bad play id %s" % id)
                url, hdr = self._drama_play(site, vid, ep)
            elif site == "eporner":
                url, hdr = self._eporner_play(rest)
            elif site == "xvideos":
                url, hdr = self._xvideos_play(rest)
            elif site in ADAPTERS:
                url, hdr = self._adapter_play(site, rest)
            else:
                raise IOError("unknown site %s" % site)
            if not url:
                raise IOError("play url empty")
            return {"parse": 0, "url": url, "header": json.dumps(hdr)}
        except Exception as e:
            self.last_error = "player %s" % e
            print("[HentaiPark] 播放失败 %s: %s" % (id, e))
            return {"parse": 1, "url": "", "header": header}
