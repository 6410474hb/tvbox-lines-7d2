#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
骚火电影 (SaoHuo) —— TVBox / CatVodSpider type=3 单文件爬虫

站点：苹果CMS V10 + 自制 saohuo 模板，纯 HTML 抓取，无签名无加密。

页面形态：
    首页      /                    <ul class="v_list"> × N 个区块
    分类      /list/{id}-{page}.html
    搜索      /s----------.html?wd={kw}
    详情      /movie/{id}.html
    播放      /play/{id}-{line}-{ep}.html   → <iframe src="…">

ext 支持三种写法：
    "https://shdy5.us"                直接给片库域名（最快）
    "shdy5.us"                        裸域名
    ""                                走内置域名池
    '{"site":"https://shdy5.us"}'     JSON，可另带 name 改线路名
"""

import gzip
import http.client
import json
import re
import ssl
import sys
import time
import urllib.parse

# ---------------------------------------------------------------- 常量

NAME = "骚火电影"
PLAY_FROM = "骚火"

DEFAULT_SITE = "https://shdy5.us"

# 备用域名池。站点首页会写"最新备用域名"，发布页 http://shapp.us 也会列，
# 这里兜底三个，主域名挂了自动切。
SITES = [
    "https://shdy5.us",
    "https://shdy3.com",
    "https://shdy2.com",
]

# 发布页（导航页），首页挂了时用它找当前域名
NAV_URL = "http://shapp.us/"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36")

TIMEOUT = 12
RETRY = 3                    # 单域名重试次数（源站常 522，多试几次）
PAGE_SIZE = 36               # 列表页一页 36 条（实测）

# 顶级分类。jar 用的是 1/2/20/4，这里保持一致并补上其余剧集子类
CATEGORIES = [
    ("1", "电影"),
    ("2", "电视剧"),
    ("20", "大陆剧"),
    ("4", "动漫"),
]

# 二级筛选。value 直接就是 /list/{v}.html 里的分类 id
FILTER_MAP = {
    "1": [("全部", "1"), ("喜剧", "6"), ("爱情", "7"), ("恐怖", "8"),
          ("动作", "9"), ("科幻", "10"), ("战争", "11"), ("犯罪", "12"),
          ("动画", "13"), ("奇幻", "14"), ("剧情", "15"), ("冒险", "16"),
          ("悬疑", "17"), ("惊悚", "18"), ("其它", "19")],
    "2": [("全部", "2"), ("大陆剧", "20"), ("港剧", "21"), ("韩剧", "22"),
          ("美剧", "23"), ("日剧", "24"), ("英剧", "25"), ("台剧", "26"),
          ("其它", "27")],
    "20": [("全部", "20"), ("大陆剧", "20"), ("港剧", "21"), ("韩剧", "22"),
           ("美剧", "23"), ("日剧", "24"), ("英剧", "25"), ("台剧", "26"),
           ("其它", "27")],
    "4": [("全部", "4"), ("国产动漫", "66"), ("日韩动漫", "67"), ("欧美动漫", "68")],
}


# ---------------------------------------------------------------- 工具

_SSL = ssl.create_default_context()
_SSL.check_hostname = False
_SSL.verify_mode = ssl.CERT_NONE

# host -> (conn, last_used)
_CONN = {}


def _conn(host):
    item = _CONN.get(host)
    if item is not None:
        conn, ts = item
        if time.time() - ts < 60:
            return conn
        try:
            conn.close()
        except Exception:
            pass
    conn = http.client.HTTPSConnection(host, timeout=TIMEOUT, context=_SSL)
    _CONN[host] = (conn, time.time())
    return conn


def _drop_conn(host):
    item = _CONN.pop(host, None)
    if item:
        try:
            item[0].close()
        except Exception:
            pass


def _host_of(url):
    try:
        return urllib.parse.urlsplit(url).hostname or ""
    except Exception:
        return ""


def _abs(url, base):
    url = (url or "").strip()
    if not url:
        return ""
    if url.startswith("//"):
        return "https:" + url
    if re.match(r"^https?://", url, re.I):
        return url
    if url.startswith("/"):
        return base.rstrip("/") + url
    return base.rstrip("/") + "/" + url


RE_ID_TAIL = re.compile(r"(/(?:movie|play)/[^/?#]+\.html)")


def _norm_id(vid):
    """把各种形态的 id 归一成站点内路径

    传进来的可能是完整 URL、路径，甚至被 shell 拼了前缀的脏路径
    （Git Bash 会把 /movie/1.html 改写成 C:/Program Files/Git/movie/1.html），
    这里统一取 /movie/xxx.html 或 /play/xxx.html 那一段。
    """
    vid = (vid or "").strip()
    m = RE_ID_TAIL.search(vid)
    if m:
        return m.group(1)
    return vid


def _path(url):
    """把任意形态的 URL 归一成站点内路径 + query"""
    if not url:
        return "/"
    if not re.match(r"^https?://", url, re.I):
        return url if url.startswith("/") else "/" + url
    p = urllib.parse.urlsplit(url)
    return (p.path or "/") + (("?" + p.query) if p.query else "")


def _unescape(text):
    return (text or "").replace("&amp;", "&").replace("&quot;", '"') \
                       .replace("&#39;", "'").replace("&lt;", "<").replace("&gt;", ">")


_TAG_RE = re.compile(r"(?is)<[^>]+>")
_BR_RE = re.compile(r"(?i)<\s*(br|/p|/div|/li)\s*/?>")


def _strip(text):
    if not text:
        return ""
    text = _BR_RE.sub(" ", text)
    text = _TAG_RE.sub("", text)
    text = _unescape(text)
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------- HTTP

def http_get(url, referer=None, extra=None, retry=None):
    """GET 一个页面，返回 (status, text)。自带 gzip 解压与 keep-alive。"""
    host = _host_of(url)
    if not host:
        return 0, ""
    tries = RETRY if retry is None else retry
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Referer": referer or ("https://" + host + "/"),
    }
    if extra:
        headers.update(extra)
    path = _path(url)
    status, text = 0, ""
    for attempt in range(tries + 1):
        try:
            conn = _conn(host)
            conn.request("GET", path, headers=headers)
            resp = conn.getresponse()
            body = resp.read()
            status = resp.status
            enc = (resp.getheader("Content-Encoding") or "").lower()
            if "gzip" in enc:
                try:
                    body = gzip.decompress(body)
                except Exception:
                    pass
            ctype = resp.getheader("Content-Type") or ""
            charset = "utf-8"
            m = re.search(r"charset=([\w-]+)", ctype, re.I)
            if m:
                charset = m.group(1)
            try:
                text = body.decode(charset, "replace")
            except Exception:
                text = body.decode("utf-8", "replace")
        except Exception:
            _drop_conn(host)
            status, text = 0, ""
        # Cloudflare 522（源站超时）会返回 200 也可能返回 522，统一看正文
        if status == 200 and "cf-error-details" not in text[:4000]:
            return status, text
        if status in (301, 302, 303, 307, 308):
            return status, text
        time.sleep(0.8 + attempt * 0.8)
    return status, text


def looks_like_site(text):
    return bool(text) and "v_list" in text and "cf-error-details" not in text[:4000]


def http_request(url, method="GET", headers=None, body=None, retry=1):
    """通用请求（任意 host，支持 POST），返回 (status, text)。"""
    host = _host_of(url)
    if not host:
        return 0, ""
    hdrs = {"User-Agent": UA, "Accept": "*/*", "Accept-Encoding": "gzip, deflate"}
    if headers:
        hdrs.update(headers)
    if body is not None and not isinstance(body, bytes):
        body = body.encode("utf-8")
    path = _path(url)
    status, text = 0, ""
    for attempt in range(retry + 1):
        try:
            conn = _conn(host)
            conn.request(method, path, body=body, headers=hdrs)
            resp = conn.getresponse()
            raw = resp.read()
            status = resp.status
            if "gzip" in (resp.getheader("Content-Encoding") or "").lower():
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    pass
            text = raw.decode("utf-8", "replace")
            if status < 500:
                return status, text
        except Exception:
            _drop_conn(host)
            status, text = 0, ""
        time.sleep(0.5 + attempt * 0.5)
    return status, text


# ---------------------------------------------------------------- 解析

RE_LI = re.compile(r"(?is)<li(?:\s[^>]*)?>(.*?)</li>")
RE_A = re.compile(r'(?is)<a[^>]+href=["\']([^"\']*)["\'][^>]*>(.*?)</a>')
RE_IMG = re.compile(r'(?is)<img[^>]+>')
RE_NOTE = re.compile(r'(?is)<div class="v_note">(.*?)</div>')
RE_TITLE_ATTR = re.compile(r'(?is)title=["\']([^"\']*)["\']')
RE_DATA_ORIG = re.compile(r'(?is)data-original=["\']([^"\']*)["\']')
RE_SRC = re.compile(r'(?is)src=["\']([^"\']*)["\']')


def _parse_list_block(block, base):
    """从一段 HTML 里抓所有 .v_img 卡片

    注意不能用 `<div class="v_img">(.*?)</div>` 取块：v_note 自己也带 </div>，
    贪婪/非贪婪都会把 v_note 的闭合标签吃掉，导致备注永远是空。按 <li> 切才稳。
    """
    out = []
    seen = set()
    for li in RE_LI.findall(block):
        if 'class="v_img"' not in li:
            continue
        a = RE_A.search(li)
        if not a:
            continue
        href, inner = a.group(1), a.group(2)
        img = RE_IMG.search(li)
        img_tag = img.group(0) if img else ""
        pic = ""
        m = RE_DATA_ORIG.search(img_tag)
        if m:
            pic = m.group(1)
        else:
            m = RE_SRC.search(img_tag)
            if m:
                pic = m.group(1)
        name = ""
        m = RE_TITLE_ATTR.search(img_tag) or RE_TITLE_ATTR.search(li)
        if m:
            name = m.group(1)
        if not name:
            name = _strip(inner)
        note = ""
        m = RE_NOTE.search(li)
        if m:
            note = _strip(m.group(1))
        vid = _path(_unescape(href))
        if not vid or vid in seen:
            continue
        seen.add(vid)
        out.append({
            "vod_id": vid,
            "vod_name": _unescape(name).strip(),
            "vod_pic": _abs(_unescape(pic), base),
            "vod_remarks": note,
        })
    return out


def _parse_home(text, base):
    """首页：多个 <ul class="v_list"> 区块全部拍平，按出现顺序去重"""
    items = []
    seen = set()
    for block in re.findall(r'(?is)<ul class="v_list[^"]*">(.*?)</ul>', text):
        for it in _parse_list_block(block, base):
            if it["vod_id"] in seen:
                continue
            seen.add(it["vod_id"])
            items.append(it)
    if not items:
        items = _parse_list_block(text, base)
    return items


def _parse_page_info(text):
    """<span>1/10</span> → (page, pagecount)"""
    m = re.search(r'(?is)<section class="page">(.*?)</section>', text)
    if not m:
        return 0, 0
    blk = m.group(1)
    m2 = re.search(r"<span>\s*(\d+)\s*/\s*(\d+)\s*</span>", blk)
    if m2:
        return int(m2.group(1)), int(m2.group(2))
    nums = re.findall(r"/list/\d+-(\d+)\.html", blk)
    if nums:
        return 1, max(int(x) for x in nums)
    return 0, 0


def _parse_play_lists(text):
    """详情页 → [(线路名, [(集名, 播放地址), …]), …]"""
    names = []
    m = re.search(r'(?is)<div class="play_from">(.*?)</div>', text)
    if m:
        for li in re.findall(r"(?is)<li[^>]*>(.*?)</li>", m.group(1)):
            name = _strip(li)
            if name:
                names.append(name)

    lines = []
    m = re.search(r'(?is)<ul[^>]+id="play_link"[^>]*>(.*?)</ul>', text)
    if m:
        for idx, li in enumerate(re.findall(r"(?is)<li[^>]*>(.*?)</li>", m.group(1))):
            eps = []
            for href, label in RE_A.findall(li):
                href = _unescape(href).strip()
                if not href or href.startswith("javascript"):
                    continue
                name = _strip(label)
                eps.append((name, href))
            # 页面里的集数是从大到小排的，倒回来才是 1,2,3…
            eps.reverse()
            if not eps:
                continue
            line_name = names[idx] if idx < len(names) else ("线路%d" % (idx + 1))
            if line_name in [x[0] for x in lines]:
                line_name = "%s-%d" % (line_name, idx + 1)
            lines.append((line_name, eps))
    return lines


def _ep_name(name, total):
    name = (name or "").strip()
    if total <= 1:
        return "正片"
    if re.fullmatch(r"\d+", name):
        return "第%s集" % name
    return name or ("第%d集" % (total))


def _parse_info(text):
    """解析详情页信息行

    站点这行有两种形态（评分有时在最前、类型可能只有单个词）：
        大陆 / 2026 / 犯罪,悬疑 / 导演:李路 / 主演:井柏然,…
        6.6分 / 美国 / 2020 / 战争 / 导演:亚伦·施耐德 / 主演:汤姆·汉克斯,…
    所以按"先剔评分和导演主演，再看剩下的位置"来解，不能靠分隔符猜。
    """
    info = {"area": "", "year": "", "type": "", "director": "", "actor": "", "score": ""}
    m = re.search(r'(?is)<section class="grid_box v_info_box">(.*?)</section>', text)
    if not m:
        return info
    p = re.search(r"(?is)<p[^>]*>(.*?)</p>", m.group(1))
    if not p:
        return info
    raw = p.group(1)
    # 去掉"剧情介绍"那个跳转链接
    raw = re.sub(r'(?is)<a[^>]*class="go_more"[^>]*>.*?</a>', "", raw)
    raw = _strip(raw)

    rest = []
    for part in [x.strip() for x in raw.split("/")]:
        if not part:
            continue
        if part.startswith("导演"):
            info["director"] = re.split(r"[:：]", part, maxsplit=1)[-1].strip()
        elif part.startswith("主演"):
            info["actor"] = re.split(r"[:：]", part, maxsplit=1)[-1].strip()
        elif re.fullmatch(r"[\d.]+\s*分", part):
            info["score"] = part
        elif re.fullmatch(r"(19|20)\d{2}", part):
            info["year"] = part
        else:
            rest.append(part)

    if rest:
        info["area"] = rest[0]
        if len(rest) > 1:
            info["type"] = rest[1].replace("，", ",")
    return info


def _clean_content(text):
    if not text:
        return ""
    text = re.sub(r"(?is)<a[^>]*>.*?</a>", "", text)
    text = _strip(text)
    for tail in ("，由骚火电影友情提供", "由骚火电影友情提供"):
        idx = text.find(tail)
        if idx > 0:
            text = text[:idx]
    return text.strip("，。 ,")


# ---------------------------------------------------------------- 播放地址

RE_IFRAME = re.compile(r'(?is)<iframe[^>]+src=["\']([^"\']+)["\']')
RE_M3U8 = re.compile(r'(?i)(https?://[^\s"\'<>]+?\.m3u8[^\s"\'<>]*)')
RE_MP4 = re.compile(r'(?i)(https?://[^\s"\'<>]+?\.mp4[^\s"\'<>]*)')
RE_URL_PARAM = re.compile(r'(?i)[?&](?:url|u|v|src|play)=(https?%3A[^&"\']+|https?://[^&"\']+)')
RE_BOOTSTRAP = re.compile(r"window\.__HHJX_BOOTSTRAP__=(\{.*?\});", re.S)

HHJX_REFERER = "https://hhjx.hhplayer.com/"
_CNA = {"val": "", "ts": 0.0}


def _player_page_media(text):
    """从第三方播放器页里抠直链：mysvg / url 参数 / 裸 m3u8"""
    m = re.search(r"(?is)const\s+mysvg\s*=\s*['\"]([^'\"]+)['\"]", text)
    if m:
        return _unescape(m.group(1))
    m = re.search(r'(?is)(?:art|player)\.url\s*=\s*["\']([^"\']+)["\']', text)
    if m:
        return _unescape(m.group(1))
    m = RE_M3U8.search(text)
    if m:
        return _unescape(m.group(1))
    m = RE_MP4.search(text)
    if m:
        return _unescape(m.group(1))
    return ""


def _is_media(url):
    low = (url or "").lower()
    if not low.startswith("http"):
        return False
    return any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))


def _hhjx_parse(iframe_url, page):
    """hhjx 播放器：页面里带 __HHJX_BOOTSTRAP__，POST /api/parse 换真地址。

    注意 /api/parse 会校验来源，Referer 必须是播放器自己的地址，
    带站点域名会返回 403 非法来源。
    """
    m = RE_BOOTSTRAP.search(page or "")
    if not m:
        return None
    try:
        boot = json.loads(m.group(1))
    except Exception:
        return None
    if not isinstance(boot, dict) or boot.get("error") or not boot.get("url"):
        return None
    payload = {
        "url": boot.get("url"),
        "t": boot.get("t"),
        "key": boot.get("key"),
        "client_fallback": False,
    }
    api = "https://%s/api/parse" % _host_of(iframe_url)
    st, text = http_request(api, method="POST", body=json.dumps(payload), headers={
        "Content-Type": "application/json",
        "Referer": iframe_url,
        "Origin": "https://%s" % _host_of(iframe_url),
    }, retry=2)
    if st != 200 or not text:
        return None
    try:
        data = json.loads(text)
    except Exception:
        return None
    if data.get("code") != 200 or not data.get("url"):
        return None
    return data


def _youku_cna():
    """优酷 ups 接口要一个 CNA（就是 mmstat 的 goldlog.Etag）"""
    now = time.time()
    if _CNA["val"] and now - _CNA["ts"] < 1800:
        return _CNA["val"]
    st, text = http_request("https://log.mmstat.com/eg.js?_=%d" % int(now * 1000),
                            headers={"Referer": HHJX_REFERER}, retry=2)
    m = re.search(r'goldlog\.Etag="([^"]+)"', text or "")
    if not m:
        return ""
    _CNA["val"] = m.group(1)
    _CNA["ts"] = now
    return _CNA["val"]


def _youku_media(vid):
    """优酷 vid → m3u8（最高画质）。失败返回空串。"""
    vid = (vid or "").strip()
    if not vid:
        return ""
    cna = _youku_cna()
    if not cna:
        return ""
    query = urllib.parse.urlencode([
        ("vid", vid), ("ccode", "0564"), ("client_ip", "192.168.1.1"),
        ("utid", cna), ("client_ts", str(int(time.time()))), ("callback", "cb"),
    ])
    st, text = http_request("https://ups.youku.com/ups/get.json?" + query,
                            headers={"Referer": HHJX_REFERER}, retry=2)
    m = re.search(r"cb\((.*)\)\s*$", (text or "").strip(), re.S)
    if not m:
        return ""
    try:
        obj = json.loads(m.group(1))
    except Exception:
        return ""
    data = obj.get("data") or {}
    if data.get("error"):
        return ""
    streams = [s for s in (data.get("stream") or []) if s.get("m3u8_url")]
    if not streams:
        return ""
    streams.sort(key=lambda s: -(int(s.get("width") or 0) * int(s.get("height") or 0)))
    return streams[0]["m3u8_url"].replace("http://", "https://")


# ---------------------------------------------------------------- Spider

class Spider(object):
    def __init__(self):
        self.site = ""
        self.ext = ""
        self.name = PLAY_FROM
        self._home_cache = None

    # ---------- 内部 ----------

    def _get(self, path_or_url, referer=None):
        """在当前 site 上取页面；失败自动切备用域名"""
        url = _abs(path_or_url, self.site) if self.site else path_or_url
        status, text = http_get(url, referer or self.site)
        if status == 200 and "cf-error-details" not in text[:4000]:
            return status, text
        # 当前域名挂了，换池子里的其它域名重试同一路径
        target = _path(path_or_url)
        for alt in SITES + [self.site]:
            if not alt or _host_of(alt) == _host_of(self.site):
                continue
            st, tx = http_get(alt.rstrip("/") + target, alt, retry=1)
            if st == 200 and "cf-error-details" not in tx[:4000]:
                self.site = alt.rstrip("/")
                return st, tx
        return 0, ""

    def _verify(self, base):
        # 只试一轮：init 阶段挂了要快速换下一个域名
        st, tx = http_get(base + "/", base, retry=1)
        return looks_like_site(tx), tx

    def _nav_domain(self):
        """发布页 shapp.us → 第一个可用域名"""
        st, tx = http_get(NAV_URL, NAV_URL)
        if st != 200 or not tx:
            return ""
        m = re.search(r'(?is)<div class="content-top">(.*?)</div>', tx)
        blk = m.group(1) if m else tx
        for href in re.findall(r'(?i)href=["\'](https?://[^"\']+)["\']', blk):
            url = href.rstrip("/")
            if _host_of(url) in ("shapp.us", "www.shapp.us"):
                continue
            ok, _ = self._verify(url)
            if ok:
                return url
        return ""

    def _home_page(self):
        if self._home_cache and time.time() - self._home_cache[1] < 180:
            return self._home_cache[0]
        st, tx = self._get("/")
        if st == 200 and looks_like_site(tx):
            self._home_cache = (tx, time.time())
            return tx
        return ""

    def _filters(self):
        out = {}
        for tid, values in FILTER_MAP.items():
            out[tid] = [{
                "key": "cateId",
                "name": "类型",
                "value": [{"n": n, "v": v} for n, v in values],
            }]
        return out

    # ---------- 生命周期 ----------

    def init(self, extend=""):
        self.ext = (extend or "").strip()
        site = ""
        if self.ext.startswith("{"):
            try:
                obj = json.loads(self.ext)
                if isinstance(obj, dict):
                    site = (obj.get("site") or obj.get("ext") or obj.get("url") or "").strip()
                    self.name = (obj.get("name") or PLAY_FROM).strip() or PLAY_FROM
            except Exception:
                site = ""
        if not site:
            site = self.ext
        if site and not re.match(r"^https?://", site, re.I):
            site = "https://" + site.strip("/")
        site = site.rstrip("/")

        # 1) ext 直接可用
        if site:
            ok, tx = self._verify(site)
            if ok:
                self.site = site
                self._home_cache = (tx, time.time())
                return None

        # 2) 内置域名池
        for cand in SITES:
            ok, tx = self._verify(cand)
            if ok:
                self.site = cand
                self._home_cache = (tx, time.time())
                return None

        # 3) 发布页导航
        nav = self._nav_domain()
        if nav:
            self.site = nav
            return None

        # 4) 全挂：保留 ext，后续请求还有机会
        self.site = site or DEFAULT_SITE
        return None

    # ---------- 首页 ----------

    def homeContent(self, filter_=True):
        classes = [{"type_id": tid, "type_name": name} for tid, name in CATEGORIES]
        page = self._home_page()
        if not page:
            return {"class": classes, "list": []}
        vod_list = _parse_home(page, self.site)
        out = {"class": classes, "list": vod_list}
        if filter_:
            out["filters"] = self._filters()
        return out

    def homeVideoContent(self):
        page = self._home_page()
        return {"list": _parse_home(page, self.site) if page else []}

    # ---------- 分类 ----------

    def categoryContent(self, tid, pg, filter_, extend):
        tid = (tid or "").strip() or "1"
        # 二级筛选：点"喜剧"时 TVBox 传 extend={"cateId":"6"}，tid 还是 "1"
        if isinstance(extend, dict):
            val = (extend.get("cateId") or "").strip()
            if val and re.fullmatch(r"\d+", val):
                tid = val
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1

        st, page = self._get("/list/%s-%d.html" % (tid, pg))
        if st != 200 or not page:
            # 分类不存在或页码越界时，第一页兜底一次
            if pg != 1:
                st, page = self._get("/list/%s-1.html" % tid)
        if st != 200 or not page:
            return {"page": pg, "pagecount": 0, "limit": PAGE_SIZE, "total": 0, "list": []}

        vod_list = _parse_list_block(page, self.site)
        cur, total_pg = _parse_page_info(page)
        if total_pg <= 0:
            total_pg = 1
        return {
            "page": pg,
            "pagecount": total_pg,
            "limit": PAGE_SIZE,
            "total": total_pg * PAGE_SIZE,
            "list": vod_list,
        }

    # ---------- 搜索 ----------

    def searchContent(self, key, quick=False, pg="1"):
        kw = (key or "").strip()
        if not kw:
            return {"list": []}
        path = "/s----------.html?wd=" + urllib.parse.quote(kw)
        st, page = self._get(path)
        if st != 200 or not page:
            return {"list": []}
        vod_list = _parse_list_block(page, self.site)
        # 服务端按词切分做模糊匹配，搜"不存在的片子xyz"会命中"不存在"返回一堆无关片，
        # 这里按片名是否真的含关键词收敛一次，全不沾边就返回空。
        kw_low = kw.lower()
        vod_list = [x for x in vod_list if kw_low in (x.get("vod_name") or "").lower()]
        return {"list": vod_list}

    # ---------- 详情 ----------

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vid = _norm_id(ids[0])
        st, page = self._get(vid)
        if st != 200 or not page:
            return {"list": []}

        # 标题
        name = ""
        m = re.search(r'(?is)<h1 class="v_title">(.*?)</h1>', page)
        if m:
            name = _strip(m.group(1))
        if not name:
            m = re.search(r"(?is)<title>(.*?)</title>", page)
            name = _strip(m.group(1)).split("-")[0].split("_")[0]

        # 封面
        pic = ""
        m = re.search(r'(?is)class="m_background"[^>]+background-image:\s*url\(\s*[\'"]?([^\'")]+)', page)
        if m:
            pic = _unescape(m.group(1)).strip()
        if not pic:
            m = re.search(r'(?is)<img[^>]+data-original=["\']([^"\']+)["\']', page)
            if m:
                pic = _unescape(m.group(1))

        info = _parse_info(page)

        # 简介
        content = ""
        m = re.search(r'(?is)<p class="p_txt[^"]*">(.*?)</p>', page)
        if m:
            content = _clean_content(m.group(1))

        lines = _parse_play_lists(page)
        froms = []
        urls = []
        for line_name, eps in lines:
            pairs = []
            for label, href in eps:
                pairs.append("%s$%s" % (_ep_name(label, len(eps)), _path(_unescape(href))))
            froms.append(line_name)
            urls.append("#".join(pairs))

        # 备注按第一条线路算：电影那种第二条线路挂"高清/预告"的，别算成多集
        remarks = ""
        if lines and len(lines[0][1]) > 1:
            remarks = "共%d集" % len(lines[0][1])

        vod = {
            "vod_id": _norm_id(vid),
            "vod_name": name,
            "vod_pic": _abs(pic, self.site),
            "type_name": info["type"],
            "vod_year": info["year"],
            "vod_area": info["area"],
            "vod_score": info["score"].replace("分", "") if info.get("score") else "",
            "vod_remarks": remarks,
            "vod_actor": info["actor"],
            "vod_director": info["director"],
            "vod_content": content,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }
        return {"list": [vod]}

    # ---------- 播放 ----------

    def _play_result(self, url, parse=0, referer=None):
        """直链不要带 Referer：yishihui 这类 CDN 见到 Referer 就 403，
        不带反而给 206。只有嗅探 iframe 页时才需要站点 Referer。"""
        header = {"User-Agent": UA}
        if referer:
            header["Referer"] = referer
        return {
            "parse": parse,
            "playUrl": "",
            "url": url,
            "header": json.dumps(header, ensure_ascii=False),
        }

    def playerContent(self, flag, pid, vip_flags):
        if not pid:
            return self._play_result("", 0)

        url = _abs(_norm_id(pid), self.site)
        if _is_media(url):
            return self._play_result(url, 0)

        st, page = self._get(url, self.site)
        if st != 200 or not page:
            return self._play_result(url, 1, self.site + "/")

        m = RE_IFRAME.search(page)
        if not m:
            # 少数集数直接把 <video src> / 明文 m3u8 放在页面里
            media = _player_page_media(page)
            if media:
                return self._play_result(media, 0)
            return self._play_result(url, 1, self.site + "/")

        iframe = _abs(_unescape(m.group(1)).strip(), self.site)

        # 1) iframe 里要是明文 m3u8 参数，直接抽
        pm = RE_URL_PARAM.search(iframe)
        if pm:
            cand = urllib.parse.unquote(pm.group(1))
            if _is_media(cand):
                return self._play_result(cand, 0)

        # 2) 播放器页自己带解析接口（hhjx 系列）：换来真实地址
        st2, ptext = http_request(iframe, headers={"Referer": self.site + "/"})
        if st2 == 200 and ptext:
            data = _hhjx_parse(iframe, ptext)
            if data:
                media = (data.get("url") or "").strip()
                ext = (data.get("ext") or "").strip()
                if ext == "youku":
                    # 优酷源：拿 vid 换 m3u8，拿不到就退回嗅探
                    direct = _youku_media(media)
                    if direct:
                        return self._play_result(direct, 0)
                elif _is_media(media):
                    return self._play_result(media, 0)
            else:
                media = _player_page_media(ptext)
                if media and _is_media(media):
                    return self._play_result(media, 0)

        # 3) 兜底：把播放器页丢给 TVBox 嗅探
        return self._play_result(iframe, 1, self.site + "/")


# ---------------------------------------------------------------- CLI

def _dump(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def main(argv):
    action = argv[1] if len(argv) > 1 else "home"
    ext = DEFAULT_SITE

    # 剥掉 --ext 及其值，剩下的都是位置参数
    rest = []
    i = 2
    while i < len(argv):
        a = argv[i]
        if a == "--ext":
            if i + 1 < len(argv):
                ext = argv[i + 1]
                i += 2
                continue
        elif a.startswith("--ext="):
            ext = a.split("=", 1)[1]
        elif not a.startswith("--"):
            rest.append(a)
        i += 1

    sp = Spider()
    sp.init(ext)

    if action in ("home", "ext"):
        out = sp.homeContent(True)
    elif action == "cate":
        tid = rest[0] if rest else "1"
        pg = rest[1] if len(rest) > 1 else "1"
        out = sp.categoryContent(tid, pg, True, {"cateId": rest[2]} if len(rest) > 2 else {})
    elif action == "search":
        out = sp.searchContent(rest[0] if rest else "谷雨", False)
    elif action == "detail":
        out = sp.detailContent([rest[0] if rest else "/movie/50383.html"])
    elif action == "play":
        out = sp.playerContent("", rest[0] if rest else "", None)
    else:
        out = {"error": "unknown action: " + action}
    _dump(out)


if __name__ == "__main__":
    main(sys.argv)
