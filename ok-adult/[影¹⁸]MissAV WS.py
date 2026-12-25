# -*- coding: utf-8 -*-
# ============================================================
# TVBox type=3 Python 源 · MissAV（missav.ws 系）
#
# 站点结构（实测）：
#   列表页   https://missav.ws/dm4551182/cn/1pondo?page=3
#            （dm4551182 = 站点实例前缀，分页链接自带；/cn/1pondo 也能开）
#   详情页   https://missav.ws/cn/120126_001          （番号即路径，pondo-xxx 也行）
#   搜索页   https://missav.ws/cn/search/<keyword>    （JS 里 encodeURIComponent）
#   发行商   /cn/makers/<slug>        类型 /cn/genres/<slug>
#   筛选     ?filters=individual|multiple|chinese-subtitle
#            ?sort=released_at|published_at|saved|today_views|weekly_views|monthly_views|views
#
# 播放地址来源：详情页里一段 packer 压缩的 JS，解包后是 3 条 m3u8：
#   source     = .../playlist.m3u8    （自适应 master，含 360/480/720/1080）
#   source842  = .../720p/video.m3u8
#   source1280 = .../1080p/video.m3u8
#   这几个路径带一次性 token，失效要重新抓详情页，所以详情页不长期缓存。
#
# 语法约束：Python 3.8，无第三方依赖（requests 有就用，没有退回 urllib）
# ============================================================
import gzip
import html as _html
import json
import os
import re
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zlib
from urllib.parse import quote, urlencode

try:
    import requests
    HAS_REQUESTS = True
except Exception:
    requests = None
    HAS_REQUESTS = False

try:
    import urllib3
    if HAS_REQUESTS:
        urllib3.disable_warnings()
except Exception:
    pass

try:
    sys.path.append('..')
    from base.spider import Spider as _BaseSpider
except Exception:
    try:
        sys.path.remove('..')
    except Exception:
        pass
    _BaseSpider = None


# ============================================================
# 常量 —— <<< 改这里 >>>
# ============================================================
HOSTS = [
    "https://missav.click",
    "https://missav.rest",
    "https://missav.art",
    "https://missav.ws",
]
SID = "dm4551182"          # 站点实例前缀（missav.ws / missav.art 的分页链接就是它）
LOCALE = "cn"              # cn / en / ja / ko ...
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36")
TIMEOUT = 20
DETAIL_TTL = 120           # m3u8 路径是内容寻址的稳定 token（重抓同片路径不变），可以缓存
HOME_TTL = 300             # 首页/分类页缓存
RUNG_TTL = 21600           # 清晰度实测档案缓存（6 小时，站点画质阶梯按 CDN 主机计）
STATE_TTL = 86400          # 落盘状态有效期（空分类名单等，1 天）

# 落盘状态目录：TVBox 的 Python 引擎是短生命周期进程（每次调用完就退出），
# 内存缓存活不过一次调用，所以空分类名单这类"跨调用"的状态必须落盘。
STATE_DIRS = [
    "/storage/emulated/0/tvbox/py/.missav",
    os.path.join(os.path.expanduser("~"), ".missav_tvbox"),
    os.path.join(tempfile.gettempdir(), "missav_tvbox"),
]

# 站点固定栏目（type_id = 路径，URL = /<sid>/<locale>/<type_id>）
SPECIAL_CATS = [
    ("最近更新", "new"),
    ("新作上市", "release"),
    ("无码流出", "uncensored-leak"),
    ("中文字幕", "chinese-subtitle"),
    ("今日热门", "today-hot"),
    ("本周热门", "weekly-hot"),
    ("本月热门", "monthly-hot"),
]

# 片商（短 slug，站点导航里直接给的）
STUDIO_CATS = [
    ("一本道", "1pondo"),
    ("SIRO", "siro"),
    ("LUXU", "luxu"),
    ("GANA", "gana"),
    ("PRESTIGE", "maan"),
    ("S-CUTE", "scute"),
    ("ARA", "ara"),
    ("FC2", "fc2"),
    ("HEYZO", "heyzo"),
    ("东京热", "tokyohot"),
    ("Caribbeancom", "caribbeancom"),
    ("Caribbeancompr", "caribbeancompr"),
    ("10musume", "10musume"),
    ("pacopacomama", "pacopacomama"),
    ("Gachinco", "gachinco"),
    ("XXX-AV", "xxxav"),
    ("人妻斩", "marriedslash"),
    ("麻豆传媒", "madou"),
    ("TWAV", "twav"),
    ("Furuke", "furuke"),
]

SORT_OPTS = [
    ("发行日期", "released_at"),
    ("最近更新", "published_at"),
    ("收藏数", "saved"),
    ("今日浏览", "today_views"),
    ("本周浏览", "weekly_views"),
    ("本月浏览", "monthly_views"),
    ("总浏览", "views"),
]
FILTER_OPTS = [
    ("单人作品", "individual"),
    ("多人作品", "multiple"),
    ("中文字幕", "chinese-subtitle"),
]

VIDEO_EXT = (".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".avi")

# ------------------------------------------------------------------
# 已验证的"假分辨率"档位（按 CDN 主机记）
#
# 2026-12 在 c-surrit.mrstcdn.store 实测（120126_001 等）：
#   master playlist 标称         360p 0.71M / 480p 1.08M / 720p 2.04M / 1080p 4.14M
#   全片均匀取样实测码率          360p 0.49M / 480p 0.75M / 720p 1.62M / 1080p 3.50M
#                                 （标称普遍虚高 15%~45%）
#   容器分辨率（SPS 实测）        640x360 / 854x480 / 1280x720 / 1920x1080，与标称一致
#   每像素比特 bpp                0.071 / 0.061 / 0.059 / 0.056 —— 越高档反而越低
#   决定性证据（逐帧解码对比）：
#     · 1080p 缩回 1280x720 后平均梯度 4.028 ≈ 原生 720p 的 4.007
#     · 二者高频残差相关系数 0.994
#     · 720p 放大到 1080p 与原生 1080p 的相关只有 0.941
#   => 1080p 档没有比 720p 多的细节，是放大的画质；这套片源的真实上限是 720p。
# 换 CDN 域名后这表不适用，届时源只报实测值，不下结论。
# ------------------------------------------------------------------
KNOWN_FAKE_RUNGS = {
    "mrstcdn.store": ("1080p", "1080", "2160p"),
}

# ------------------------------------------------------------------
# 站上就是空的分类（2026-12 全量审计：100 个分类逐镜像试到有卡片）
#
# 审计结果：只有「乱伦」在所有镜像上都返回 HTTP 200、正常渲染页面
# （h1、筛选下拉都在），但网格里 0 张卡片 —— 站点自己的 genres 索引页
# 却声称它有 34660 部片，不可信。这条分类点开必然是空白，直接摘掉。
#
# 为什么名单要烤进源码：TVBox 的 Python 引擎是短生命周期进程，每次
# 调用完就退出，内存里的后台体检跑不完就被杀掉了。预置名单 + 落盘
# 状态才是可靠的。
# ------------------------------------------------------------------
BAKED_EMPTY_CATS = [
    "genres/%E4%B9%B1%E4%BC%A6",        # 乱伦
]


def _known_fake(cdn, uri):
    """该 CDN 的这个档位是不是已验证过的放大画质。"""
    for host, dirs in KNOWN_FAKE_RUNGS.items():
        if cdn.endswith(host):
            d = _s(uri).split("/")[0].lower()
            return d in dirs
    return False



# ============================================================
# 工具函数
# ============================================================
def _s(v):
    """None/bytes -> str。"""
    if v is None:
        return ""
    if isinstance(v, bytes):
        try:
            return v.decode("utf-8")
        except Exception:
            return v.decode("utf-8", "replace")
    return str(v)


def _pick(obj, keys, default=""):
    for k in keys:
        if isinstance(obj, dict) and obj.get(k) not in (None, ""):
            return obj.get(k)
    return default


def _unescape(s):
    return _html.unescape(_s(s))


def _strip_tags(s):
    s = re.sub(r"<[^>]+>", " ", _s(s))
    return re.sub(r"\s+", " ", s).strip()


def _b36(i, base):
    """数字 -> base(a) 字符串（a<=62 时与 JS 的 toString(a) 一致）。"""
    if base < 2 or base > 62:
        base = 36
    digits = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if i == 0:
        return "0"
    out = []
    while i > 0:
        out.append(digits[i % base])
        i //= base
    return "".join(reversed(out))


def _is_404(html):
    """站点 404 页的判定（只看 <title>，别被页面脚本里的 '404' 字样误导）。"""
    h = _s(html)
    m = re.search(r"<title>(.*?)</title>", h, re.S)
    t = _unescape(m.group(1)) if m else ""
    if "页面未找到" in t or "404" in t:
        return True
    # 无 title 时退回正文里的中文提示
    return "页面未找到" in h[:20000]


def _state_dir():
    """找一个可写的状态目录（落盘跨调用状态）。"""
    for d in STATE_DIRS:
        try:
            if not os.path.isdir(d):
                os.makedirs(d)
            # 试写
            p = os.path.join(d, ".w")
            with open(p, "w") as f:
                f.write("1")
            try:
                os.remove(p)
            except Exception:
                pass
            return d
        except Exception:
            continue
    return None


def _state_load(name, ttl=STATE_TTL):
    """读落盘状态。"""
    d = _state_dir()
    if not d:
        return None
    p = os.path.join(d, name + ".json")
    try:
        if not os.path.isfile(p):
            return None
        if (time.time() - os.path.getmtime(p)) > ttl:
            return None
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _state_save(name, data):
    """写落盘状态（原子写，避免半截文件）。"""
    d = _state_dir()
    if not d:
        return False
    p = os.path.join(d, name + ".json")
    try:
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, p)
        return True
    except Exception:
        return False


def _http(url, headers=None, timeout=TIMEOUT):
    """GET 统一入口；有 requests 用 requests，否则 urllib（自动解 gzip/deflate）。"""
    h = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "close",
    }
    if headers:
        h.update(headers)
    if HAS_REQUESTS:
        r = requests.get(url, headers=h, timeout=timeout, verify=False)
        if r.status_code >= 400:
            raise RuntimeError("HTTP %s %s" % (r.status_code, url))
        return r.content.decode("utf-8", "replace")
    req = urllib.request.Request(url, headers=h)
    req.add_header("Accept-Encoding", "gzip, deflate")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        enc = (_s(resp.headers.get("Content-Encoding")) or "").lower()
    if enc == "gzip":
        raw = gzip.decompress(raw)
    elif enc == "deflate":
        try:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        except Exception:
            raw = zlib.decompress(raw)
    return raw.decode("utf-8", "replace")


def _http_bytes(url, headers=None, timeout=TIMEOUT):
    """GET，返回原始字节（抓视频分片要用，不能走 UTF-8 解码）。"""
    h = {"User-Agent": UA, "Connection": "close"}
    if headers:
        h.update(headers)
    if HAS_REQUESTS:
        r = requests.get(url, headers=h, timeout=timeout, verify=False)
        if r.status_code >= 400:
            raise RuntimeError("HTTP %s %s" % (r.status_code, url))
        return r.content
    req = urllib.request.Request(url, headers=h)
    req.add_header("Accept-Encoding", "identity")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


_PROBE_SEM = threading.Semaphore(4)   # 探测类请求的全局并发上限，防挤占带宽


def _http_head(url, nbytes=2048, timeout=TIMEOUT):
    """只取一个分片的头 2KB + 总大小。返回 (总大小, 前 n 字节)。

    这个 CDN 会忽略 Range 头（返回 200 全量），所以用流式读取：
    只读前 2KB 就断开连接，无论服务器怎么响应都只花 2KB 流量。
    Content-Range / Content-Length 给出分片总大小（算码率），
    头 2KB 里有 H.264 SPS（算真实分辨率）。"""
    h = {"User-Agent": UA}
    with _PROBE_SEM:
        if HAS_REQUESTS:
            r = requests.get(url, headers=h, timeout=timeout,
                             verify=False, stream=True)
            try:
                if r.status_code >= 400:
                    raise RuntimeError("HTTP %s %s" % (r.status_code, url))
                total = 0
                cr = r.headers.get("Content-Range", "")
                if "/" in cr:
                    try:
                        total = int(cr.split("/")[-1])
                    except Exception:
                        total = 0
                if not total:
                    try:
                        total = int(r.headers.get("Content-Length") or 0)
                    except Exception:
                        total = 0
                data = b""
                try:
                    data = r.raw.read(nbytes, decode_content=True) or b""
                except Exception:
                    data = b""
                return total, data
            finally:
                try:
                    r.close()
                except Exception:
                    pass
        req = urllib.request.Request(url, headers=h)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            total = 0
            try:
                total = int(resp.headers.get("Content-Length") or 0)
            except Exception:
                total = 0
            return total, resp.read(nbytes)


def _fix_pic(url):
    """封面 URL 清洗：协议相对补 https、http 升 https、控制字符剔除。"""
    if not url:
        return ""
    try:
        u = _s(url).strip().strip('"\'')
        u = re.sub(r"[\x00-\x1f\x7f]", "", u)
        for _ in range(5):
            u2 = _html.unescape(u)
            if u2 == u:
                break
            u = u2
        if u.startswith("//"):
            u = "https:" + u
        elif u.startswith("http://"):
            u = "https://" + u[7:]
        if " " in u:
            if "?" in u:
                bp, _, qs = u.partition("?")
                u = bp + "?" + qs.replace(" ", "+")
            else:
                u = u.replace(" ", "%20")
        return u
    except Exception:
        return _s(url)


def _hms(sec):
    """秒 -> 0:56:35。"""
    try:
        sec = int(sec)
    except Exception:
        return ""
    if sec <= 0:
        return ""
    h = sec // 3600
    m = (sec % 3600) // 60
    s = sec % 60
    if h:
        return "%d:%02d:%02d" % (h, m, s)
    return "%d:%02d" % (m, s)


# ============================================================
# packer 解包（详情页里那段 eval(function(p,a,c,k,e,d){...})）
# ============================================================
_PACK_RE = re.compile(
    r"eval\(function\(p,a,c,k,e,d\)\{.*?\}\('((?:[^'\\]|\\.)*)',\s*(\d+),\s*(\d+),\s*"
    r"'((?:[^'\\]|\\.)*)'\.split\('\|'\),\s*(\d+),\s*\{\}\)\)", re.S)


def _unpack(html):
    """还原详情页里的压缩 JS，返回 {变量名: 值}。"""
    out = {}
    m = _PACK_RE.search(_s(html))
    if not m:
        return out
    payload = m.group(1).replace("\\'", "'").replace("\\/", "/")
    base = int(m.group(2))
    count = int(m.group(3))
    keys = m.group(4).split("|")
    tbl = {}
    for i in range(count):
        k = _b36(i, base)
        tbl[k] = keys[i] if i < len(keys) and keys[i] else k

    def _rep(mm):
        w = mm.group(0)
        return tbl.get(w, w)

    text = re.sub(r"\b\w+\b", _rep, payload)
    for kv in re.findall(r"([A-Za-z_$][\w$]*)\s*=\s*'([^']*)'", text):
        out[kv[0]] = kv[1]
    return out


# ============================================================
# HTML 解析
# ============================================================
def _split_id(vid):
    """'pondo-102026_001' -> ('pondo', '102026_001')；'102026_001' -> ('', '102026_001')"""
    m = re.match(r"^([a-z0-9]+(?:-[a-z0-9]+)*)-(\d.*)$", _s(vid))
    if m:
        return m.group(1), m.group(2)
    return "", _s(vid)


def _norm_title(name):
    """去掉番号前缀后的标题，用于同标题判重。"""
    s = _unescape(name)
    s = re.sub(r"^(?:[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*[-_])?\d{5,}[-_]\d{2,4}\s*", "", s)
    s = re.sub(r"[\s　·・\-—_|]+", "", s)
    return s.lower()


def _dedupe(cards):
    """去掉列表里的重复条目。

    站点把同一部片子用 'pondo-102026_001' 和 '102026_001' 两种番号各挂一次，
    同一页里挨着出现，看着就是重复。规则：番号相同且一条带前缀一条不带 -> 合并；
    标题相同也合并。合并后保留不带前缀（更规范）的那条。
    """
    out = []
    by_code = {}
    by_title = {}
    for c in cards:
        pre, code = _split_id(c["vod_id"])
        nt = _norm_title(c.get("vod_name", ""))
        hit = None
        if code and code in by_code:
            idx = by_code[code]
            opre, _ = _split_id(out[idx]["vod_id"])
            if (pre == "") != (opre == ""):
                hit = idx
        if hit is None and nt and nt in by_title:
            hit = by_title[nt]
        if hit is not None:
            if pre == "":                      # 当前这条更规范，就地替换
                out[hit] = c
                if code:
                    by_code[code] = hit
                if nt:
                    by_title[nt] = hit
            continue
        out.append(c)
        idx = len(out) - 1
        if code:
            by_code[code] = idx
        if nt:
            by_title[nt] = idx
    return out


def _parse_cards(html, do_dedupe=True):
    """列表/搜索页 -> 卡片列表。"""
    out = []
    html = _s(html)
    chunks = html.split('class="thumbnail group"')
    for ch in chunks[1:]:
        m = re.search(r'<a\s+href="([^"]+)"', ch)
        if not m:
            continue
        href = m.group(1).strip()
        dvd = href.rstrip("/").split("/")[-1]
        dvd = urllib.parse.unquote(dvd)
        if not dvd or dvd.lower() in ("cn", "en", "ja", "ko"):
            continue
        cover = ""
        mc = re.search(r'data-src="(https?://[^"]+/cover[^"]*\.jpg)"', ch)
        if mc:
            cover = mc.group(1)
        if not cover:
            cover = "https://d-surrit.mrstcdn.store/%s/cover-t.jpg" % quote(dvd)
        dur = ""
        md = re.search(r">\s*(\d{1,2}:\d{2}:\d{2})\s*<", ch)
        if md:
            dur = md.group(1)
        title = ""
        mt = re.findall(r'<a[^>]*alt="[^"]*"[^>]*>\s*([^<>]{2,200}?)\s*</a>', ch)
        if mt:
            title = _unescape(mt[-1]).strip()
        if not title:
            mi = re.search(r"<img[^>]*alt=\"([^\"]*)\"", ch)
            if mi:
                title = _unescape(mi.group(1)).strip()
        out.append({
            "vod_id": dvd,
            "vod_name": title or dvd,
            "vod_pic": _fix_pic(cover),
            "vod_remarks": dur,
        })
    return _dedupe(out) if do_dedupe else out


def _max_page(html):
    """从分页导航里取最大页码（取不到给 1）。"""
    pages = []
    for p in re.findall(r"page=(\d+)", _s(html)):
        try:
            pages.append(int(p))
        except Exception:
            pass
    return max(pages) if pages else 1


def _meta(html, prop):
    m = re.search(r'<meta\s+property="%s"\s+content="([^"]*)"' % re.escape(prop), _s(html))
    if not m:
        m = re.search(r'<meta\s+content="([^"]*)"\s+property="%s"' % re.escape(prop), _s(html))
    return _unescape(m.group(1)) if m else ""


def _parse_detail(html):
    """详情页 -> 元数据 + 播放地址。"""
    html = _s(html)
    d = {}
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    d["title"] = _strip_tags(m.group(1)) if m else _meta(html, "og:title")
    m = re.search(r"<span>(?:番号|號碼|番号|Code)</span>\s*<span[^>]*>([^<]+)</span>", html)
    d["code"] = _unescape(m.group(1)).strip() if m else ""
    m = re.search(r'<time[^>]*datetime="([^"]+)"[^>]*>([^<]+)</time>', html)
    d["date"] = _unescape(m.group(2)).strip() if m else _meta(html, "og:video:release_date")
    d["duration"] = _hms(_meta(html, "og:video:duration"))
    d["pic"] = _fix_pic(_meta(html, "og:image"))
    tags = []
    for t in re.findall(r'<meta\s+property="og:video:tag"\s+content="([^"]*)"', html):
        t = _unescape(t).strip()
        if t and t not in tags:
            tags.append(t)
    d["tags"] = tags
    m = re.search(r"<span>标籤:</span>(.*?)</div>", html, re.S)
    if m:
        for t in re.findall(r'>([^<>]{1,20})</a>', m.group(1)):
            t = _unescape(t).strip()
            if t and t not in tags:
                tags.append(t)
        d["tags"] = tags
    m = re.search(r"<span>标题:</span>\s*<span[^>]*>([^<]+)</span>", html)
    if m:
        d["subtitle"] = _unescape(m.group(1)).strip()
    else:
        d["subtitle"] = ""
    unpacked = _unpack(html)
    d["m3u8"] = {
        "master": unpacked.get("source", ""),
        "p720": unpacked.get("source842", ""),
        "p1080": unpacked.get("source1280", ""),
    }
    return d


def _parse_index_links(html, kind):
    """发行商页 / 类型页 -> [(名称, slug)]。"""
    out = []
    seen = set()
    for m in re.finditer(
            r'<a\s+href="https?://[^"]+/%s/([^"]+)"[^>]*>\s*([^<]{1,40}?)\s*</a>' % kind,
            _s(html)):
        slug = urllib.parse.unquote(m.group(1))
        name = _unescape(m.group(2)).strip()
        if not name or "条影片" in name or slug in seen:
            continue
        seen.add(slug)
        out.append((name, slug))
    return out


# ============================================================
# 清晰度实测 —— 站点标的 1080p 未必是真 1080p
#
# master playlist 里的 RESOLUTION / BANDWIDTH 是站点自己写的，可以虚标。
# 这里自己量：
#   ① 真实分辨率 —— 从 TS 分片里找 H.264 SPS，用 exp-golomb 解出宽高
#   ② 真实码率   —— 取前几片的字节数 / EXTINF 时长
#   ③ 每像素比特 bpp —— 高档位的 bpp 若低于低档位，说明它是放大出来的
# ============================================================
class _Bits(object):
    """H.264 比特读取器（exp-golomb）。"""

    def __init__(self, data):
        self.d = data
        self.p = 0

    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.d[self.p >> 3] >> (7 - (self.p & 7))) & 1)
            self.p += 1
        return v

    def ue(self):
        lz = 0
        while self.u(1) == 0:
            lz += 1
        v = 1
        for _ in range(lz):
            v = (v << 1) | self.u(1)
        return v - 1

    def se(self):
        k = self.ue()
        return (k + 1) // 2 if k % 2 else -(k // 2)


def _scaling_list(br, count):
    last = 8
    nxt = 8
    for _ in range(count):
        if nxt != 0:
            d = br.se()
            nxt = (last + d + 256) % 256
        last = nxt if nxt != 0 else last


def _sps_size(data):
    """从 TS 分片字节里解出真实宽高和帧率，解不出返回 (0, 0, 0)。"""
    if isinstance(data, str):
        data = data.encode("latin-1", "ignore")
    data = data or b""
    for i in range(len(data) - 8):
        if data[i] == 0 and data[i + 1] == 0 and data[i + 2] == 1 and (data[i + 3] & 0x1F) == 0x07:
            nal = re.sub(rb"\x00\x00\x03", b"\x00\x00", data[i + 4:i + 4 + 300])
            try:
                br = _Bits(nal)
                prof = br.u(8)
                br.u(8)
                br.u(8)
                br.ue()
                cf = 1
                if prof in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
                    cf = br.ue()
                    if cf == 3:
                        br.u(1)
                    br.ue()
                    br.ue()
                    br.u(1)
                    if br.u(1):
                        _scaling_list(br, 8 if cf != 3 else 12)
                        if cf == 3:
                            _scaling_list(br, 12)
                br.ue()
                pct = br.ue()
                if pct == 0:
                    br.ue()
                elif pct == 1:
                    br.u(1)
                    br.se()
                    br.se()
                    n = br.ue()
                    for _ in range(n):
                        br.se()
                br.ue()
                br.u(1)
                wmb = br.ue() + 1
                hmap = br.ue() + 1
                fmo = br.u(1)
                if not fmo:
                    br.u(1)
                br.u(1)
                cl = cr = ct = cb = 0
                if br.u(1):
                    cl = br.ue()
                    cr = br.ue()
                    ct = br.ue()
                    cb = br.ue()
                w = wmb * 16 - (cl + cr) * 2
                h = hmap * 16 * (2 - fmo) - (ct + cb) * 2
                # VUI 里的帧率信息（解析失败不影响分辨率）
                fps = 0.0
                try:
                    if br.u(1):
                        if br.u(1):                     # aspect_ratio_info_present_flag
                            arc = br.u(8)
                            if arc == 255:
                                br.u(16)
                                br.u(16)
                        if br.u(1):                     # overscan_info_present_flag
                            br.u(1)
                        if br.u(1):                     # video_signal_type_present_flag
                            br.u(3)
                            br.u(1)
                            if br.u(1):                 # colour_description_present_flag
                                br.u(8)
                                br.u(8)
                                br.u(8)
                        if br.u(1):                     # chroma_loc_info_present_flag
                            br.ue()
                            br.ue()
                        if br.u(1):                     # timing_info_present_flag
                            num = br.u(32)
                            scale = br.u(32)
                            if num:
                                fps = scale / float(num * 2)
                except Exception:
                    fps = 0.0
                return w, h, fps
            except Exception:
                return 0, 0, 0.0
    return 0, 0, 0.0


def _parse_master(text):
    """master playlist -> [{'w','h','bw','uri'}]。"""
    out = []
    for m in re.finditer(r"#EXT-X-STREAM-INF:([^\n]+)\n([^\n]+)", _s(text)):
        attrs = m.group(1)
        uri = m.group(2).strip()
        res = re.search(r"RESOLUTION=(\d+)x(\d+)", attrs)
        bw = re.search(r"AVERAGE-BANDWIDTH=(\d+)", attrs) or re.search(r"BANDWIDTH=(\d+)", attrs)
        out.append({
            "w": int(res.group(1)) if res else 0,
            "h": int(res.group(2)) if res else 0,
            "bw": int(bw.group(1)) if bw else 0,
            "uri": uri,
        })
    return out


# ============================================================
# API 层
# ============================================================
class ApiClient(object):
    """站点抓取层：多镜像 + 两种 URL 形式自动故障转移。

    镜像健康度：某镜像连续失败就进冷却（默认 5 分钟），冷却期内跳过，
    避免每次请求都在同一个坏镜像上耗掉 20 秒超时（这是分类点开全空的
    主因——missav.click 限流后，源在同一镜像上反复超时）。
    """

    COOLDOWN = 300          # 坏镜像冷却秒数
    FAIL_LIMIT = 1         # 连续失败几次进冷却
    PROBE_TIMEOUT = 8      # 探测类请求的超时（比正常请求短，避免拖住用户）

    def __init__(self, hosts=None, sid=SID, locale=LOCALE, timeout=TIMEOUT):
        self.hosts = [h.rstrip("/") for h in (hosts or HOSTS) if h]
        self.host = self.hosts[0] if self.hosts else ""
        self.sid = sid or ""
        self.locale = locale or "cn"
        self.timeout = timeout
        self.lock = threading.Lock()
        self._fail = {}        # host -> 连续失败次数
        self._cool = {}        # host -> 冷却到期时间戳

    # ---- 镜像健康度 ----
    def _order_hosts(self):
        """按健康度排镜像：健康的在前，冷却中的丢到最后。

        missav.ws 走 Cloudflare 挑战，普通 HTTP 客户端必超时，
        所以给它加一个「惩罚权重」，排在正常镜像后面。
        """
        now = time.time()
        with self.lock:
            def key(h):
                cool = self._cool.get(h, 0) > now
                fails = self._fail.get(h, 0)
                base = 2 if cool else (0 if fails == 0 else 1)
                # Cloudflare 挑战站额外惩罚
                if "missav.ws" in h:
                    base += 3
                return (base, fails)
            return sorted(self.hosts, key=key)

    def _mark_ok(self, host):
        with self.lock:
            self._fail.pop(host, None)
            self._cool.pop(host, None)

    def _mark_fail(self, host):
        with self.lock:
            n = self._fail.get(host, 0) + 1
            self._fail[host] = n
            if n >= self.FAIL_LIMIT:
                self._cool[host] = time.time() + self.COOLDOWN

    # ---- URL ----
    def build(self, host, sid, path, page=None, extra=None):
        segs = []
        if sid:
            segs.append(sid)
        segs.append(self.locale)
        segs.append(path.lstrip("/"))
        url = host + "/" + "/".join(segs)
        q = {}
        try:
            pg = int(page or 1)
        except Exception:
            pg = 1
        if pg > 1:
            q["page"] = pg
        if extra:
            for k, v in extra.items():
                if v not in (None, ""):
                    q[k] = _s(v)
        if q:
            url += "?" + urlencode(q)
        return url

    # ---- 请求（镜像 x 前缀形式 全部尝试）----
    def fetch(self, path, page=None, extra=None, must=None, timeout=None):
        """抓一个页面。must = 页面必须包含的标记（任一命中即算成功）。"""
        to = timeout or self.timeout
        sids = []
        if self.sid:
            sids.append(self.sid)
        sids.append("")
        last = None
        for host in self._order_hosts():
            for sid in sids:
                url = self.build(host, sid, path, page, extra)
                try:
                    html = _http(url, timeout=to)
                except Exception as e:
                    last = e
                    self._mark_fail(host)
                    continue
                if not html or len(html) < 3000:
                    last = RuntimeError("short page %s" % url)
                    self._mark_fail(host)
                    continue
                if must:
                    ok = False
                    for token in must:
                        if token in html:
                            ok = True
                            break
                    if not ok:
                        last = RuntimeError("missing marker %s" % url)
                        self._mark_fail(host)
                        continue
                self._mark_ok(host)
                with self.lock:
                    self.host = host
                    self.sid = sid
                return html
        raise last or RuntimeError("fetch failed: %s" % path)

    # ---- 端点 ----
    def listing(self, tid, page=1, extra=None):
        """分类/栏目列表页。

        校验标记用 'MissAV'（每个正常页面的 title 都有），而不是
        'class="thumbnail group"' —— 因为站上确实存在空分类（乱伦），
        用缩略图当标记会把空分类误判成抓取失败，然后白白遍历所有镜像。
        """
        html = self.fetch(tid, page=page, extra=extra, must=["MissAV"],
                          timeout=self.PROBE_TIMEOUT)
        if _is_404(html):
            raise RuntimeError("not found: %s" % tid)
        return html

    def search(self, kw, page=1):
        return self.fetch("search/" + quote(kw, safe=""), page=page,
                          must=["MissAV"])

    def detail(self, dvd_id):
        return self.fetch(dvd_id, must=["og:video:duration", "video_details"])

    def category_empty(self, tid):
        """这个分类在站上是不是空的（站上存在空分类，如「乱伦」）。"""
        try:
            html = self.listing(tid, 1)
        except Exception:
            return False
        return not _parse_cards(html)

    def index(self, kind):
        return self.fetch(kind, must=["/cn/%s/" % kind, "条影片"])

    # ---- 清晰度实测 ----
    def master(self, master_url):
        """master playlist 原文。"""
        return _http(master_url, timeout=self.timeout)

    def probe_rung(self, master_url, rung, sample=4):
        """实测一个清晰度档位。

        返回 {'w','h','mbps','bpp','fps','declared_w','declared_h','declared_bw'}
        —— w/h 是 SPS 里的真实分辨率，mbps 是实测码率。

        成本：1 个档位 playlist + 4 个 Range 2KB 请求。
        Content-Range 给分片总大小（算码率），第 0 个采样的前 2KB
        里有 H.264 SPS（算真实分辨率和帧率）。不下整片。
        """
        base = master_url.rsplit("/", 1)[0]
        rung_dir = rung["uri"].rsplit("/", 1)[0] if "/" in rung["uri"] else ""
        seg_base = (base + "/" + rung_dir + "/") if rung_dir else (base + "/")
        pl = _http(base + "/" + rung["uri"], timeout=self.timeout)
        items = re.findall(r"#EXTINF:([\d.]+),\s*\n([^\n]+)", pl)
        if not items:
            return None
        n = len(items)
        # 全片均匀取 4 片
        idxs = []
        for i in range(sample):
            k = min(n - 1, int(n * (i + 0.5) / float(sample)))
            if k not in idxs:
                idxs.append(k)
        sizes = [0] * len(idxs)
        heads = [None] * len(idxs)

        def _one(j):
            try:
                sizes[j], head = _http_head(
                    seg_base + items[idxs[j]][1].strip(), timeout=self.timeout)
                if j == 0:
                    heads[j] = head
            except Exception:
                sizes[j] = 0

        ths = [threading.Thread(target=_one, args=(j,)) for j in range(len(idxs))]
        for t in ths:
            t.daemon = True
            t.start()
        for t in ths:
            t.join(15)

        durs = [float(items[k][0]) for k in idxs]
        dur = sum(d for d, s in zip(durs, sizes) if s)
        total = sum(sizes)
        real = (0, 0, 0.0)
        for hd in heads:
            if hd:
                real = _sps_size(hd)
                if real[0]:
                    break
        w, h, fps = real
        if not fps:
            fps = 25.0
        mbps = (total * 8.0 / dur / 1e6) if dur else 0.0
        bpp = (mbps * 1e6 / (fps * w * h)) if (w and h) else 0.0
        return {
            "w": w, "h": h, "mbps": mbps, "bpp": bpp, "fps": fps,
            "declared_w": rung.get("w", 0), "declared_h": rung.get("h", 0),
            "declared_bw": rung.get("bw", 0),
            "uri": rung.get("uri", ""),
        }


# ============================================================
# Spider —— TVBox 契约
# ============================================================
class Spider(_BaseSpider if _BaseSpider else object):
    """MissAV 影视源。"""

    def __init__(self):
        self.api = ApiClient()
        self._cache = {}
        self._order = []
        self._lock = threading.Lock()
        self._cats = None           # 分类缓存
        self._cats_time = 0.0
        self._dedupe_on = True       # 列表去重（同一片子两种番号只留一条）

    # -------------------------------------------------- 基础
    def getName(self):
        return "MissAV"                       # <<< 改这里 >>>

    def init(self, extend=""):
        """配置：{"host":"https://missav.click","sid":"dm4551182","locale":"cn"}
        或 host=a;host=b;sid=dm4551182;locale=cn"""
        txt = _s(extend).strip()
        if not txt:
            return
        cfg = {}
        try:
            if txt.startswith("{"):
                cfg = json.loads(txt)
        except Exception:
            cfg = {}
        if not cfg:
            for part in re.split(r"[;&,\s]+", txt):
                if "=" in part:
                    k, _, v = part.partition("=")
                    cfg[k.strip().lower()] = v.strip()
        hosts = cfg.get("hosts")
        if not hosts:
            one = cfg.get("host")
            if one:
                # 用户指定的主站放最前，默认镜像保留在后面做故障转移
                hosts = [one] + [h for h in HOSTS if h.rstrip("/") != one.rstrip("/")]
            else:
                hosts = list(HOSTS)
        if isinstance(hosts, str):
            hosts = [h for h in re.split(r"[,\s]+", hosts) if h]
        hosts = [h.rstrip("/") for h in hosts if h]
        if hosts:
            self.api.hosts = hosts
            self.api.host = hosts[0]
        sid = _pick(cfg, ("sid", "prefix"))
        if sid is not None:
            self.api.sid = _s(sid).strip()
        locale = _pick(cfg, ("locale", "lang"))
        if locale:
            self.api.locale = _s(locale).strip() or "cn"
        dd = _pick(cfg, ("dedupe",))
        if dd != "":
            self._dedupe_on = _s(dd).strip().lower() not in ("0", "false", "off", "no")

    def destroy(self):
        with self._lock:
            self._cache.clear()
            self._order = []

    def isVideoFormat(self, url):
        u = _s(url).lower()
        return any(e in u for e in VIDEO_EXT)

    def manualVideoCheck(self):
        return False

    # -------------------------------------------------- 缓存
    def _cache_get(self, key, ttl):
        now = time.time()
        with self._lock:
            it = self._cache.get(key)
            if it and now - it[0] < ttl:
                return it[1]
        return None

    def _cache_put(self, key, val, ttl=HOME_TTL):
        with self._lock:
            self._cache[key] = (time.time(), val)
            if key not in self._order:
                self._order.append(key)
            while len(self._order) > 60:
                self._cache.pop(self._order.pop(0), None)

    # -------------------------------------------------- 分类
    def _build_cats(self):
        """分类表：固定栏目 + 片商 + 发行商 + 类型。"""
        cats = []
        for name, tid in SPECIAL_CATS:
            cats.append({"type_id": tid, "type_name": name})
        for name, tid in STUDIO_CATS:
            cats.append({"type_id": tid, "type_name": name})
        # 发行商 / 类型 从站内索引页抓，抓不到就用静态兜底
        try:
            makers = _parse_index_links(self.api.index("makers"), "makers")
            for name, slug in makers:
                cats.append({"type_id": "makers/" + quote(slug, safe=""), "type_name": name})
        except Exception:
            pass
        try:
            genres = _parse_index_links(self.api.index("genres"), "genres")
            for name, slug in genres:
                cats.append({"type_id": "genres/" + quote(slug, safe=""), "type_name": name})
        except Exception:
            pass
        return cats

    def _cats_all(self):
        cached = self._cache_get("__cats__", HOME_TTL)
        if cached:
            return cached
        cats = self._build_cats()
        if cats:
            self._cache_put("__cats__", cats)
            # 后台跑一遍空分类体检：站上确实存在空分类（如「乱伦」渲染不出卡片），
            # 体检结果写进 __empty__，下一次 homeContent 就把它们从分类表里摘掉。
            self._ensure_empty_check(cats)
        return cats

    def _ensure_empty_check(self, cats):
        """后台体检所有分类，把站上就是空的分类记下来（每轮只跑一次）。

        100 个分类串行要 100+ 秒，改成 6 路并发，压到 20 秒内。
        """
        with self._lock:
            if getattr(self, "_empty_checking", False):
                return
            self._empty_checking = True

        def worker():
            empty = []
            try:
                results = [None] * len(cats)

                def one(i, c):
                    try:
                        html = self.api.listing(c["type_id"], 1)
                        results[i] = (c["type_id"], not _parse_cards(html))
                    except Exception:
                        results[i] = None

                ths = []
                for i, c in enumerate(cats):
                    t = threading.Thread(target=one, args=(i, c))
                    t.daemon = True
                    t.start()
                    ths.append(t)
                    if len(ths) >= 6:
                        ths[0].join(30)
                        ths.pop(0)
                for t in ths:
                    t.join(30)
                for r in results:
                    if r and r[1]:
                        empty.append(r[0])
                if empty:
                    self._cache_put("__empty__", empty, HOME_TTL * 6)
                    # 落盘（跨调用有效：Python 引擎每次调用完就退出）
                    old = _state_load("empty_cats") or []
                    merged = sorted(set(old) | set(empty))
                    _state_save("empty_cats", merged)
            finally:
                with self._lock:
                    self._empty_checking = False

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()

    def _empty_cats(self):
        """站上就是空的分类名单。

        三层来源：
          ① BAKED_EMPTY_CATS —— 审计时烤进源码的名单（TVBox 的 Python 引擎
             每次调用完就退出，后台体检根本跑不完，所以必须预置）
          ② 落盘状态 —— 上次体检的结果（跨调用有效）
          ③ 内存缓存
        """
        out = set(BAKED_EMPTY_CATS)
        saved = _state_load("empty_cats")
        if isinstance(saved, list):
            out.update(saved)
        out.update(self._cache_get("__empty__", HOME_TTL * 6) or [])
        return out

    def _filters(self):
        sort = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for n, v in SORT_OPTS]
        flt = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for n, v in FILTER_OPTS]
        return [
            {"key": "sort", "name": "排序", "value": sort},
            {"key": "filters", "name": "类型", "value": flt},
        ]

    # -------------------------------------------------- TVBox 接口
    def homeContent(self, filter=False):
        cats = self._cats_all()
        empty = set(self._empty_cats())
        if empty:
            cats = [c for c in cats if c["type_id"] not in empty]
        result = {"class": cats, "filters": {}, "list": []}
        if filter:
            f = self._filters()
            for c in cats:
                result["filters"][c["type_id"]] = f
        return result

    def homeVideoContent(self):
        cached = self._cache_get("__home__", HOME_TTL)
        if cached:
            return {"list": cached}
        try:
            html = self.api.listing("new", 1)
            lst = _parse_cards(html, self._dedupe_on)
        except Exception:
            return {"list": []}
        if lst:
            self._cache_put("__home__", lst)
        return {"list": lst}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        tid = _s(tid).strip("/")
        extra = {}
        if isinstance(extend, dict):
            for k in ("sort", "filters"):
                if extend.get(k):
                    extra[k] = _s(extend.get(k))
        key = "cat:%s:%s:%s" % (tid, pg, json.dumps(extra, sort_keys=True))
        cached = self._cache_get(key, HOME_TTL)
        if cached:
            return cached
        try:
            html = self.api.listing(tid, pg or 1, extra)
        except Exception as e:
            return {"list": [], "page": int(pg or 1), "pagecount": 0,
                    "limit": 0, "total": 0, "msg": "分类失败: %s" % e}
        lst = _parse_cards(html, self._dedupe_on)
        if not lst and tid not in self._empty_cats():
            # 这个镜像给出 0 张卡片：换个镜像再试一次（区分「镜像抽风」
            # 和「站上真的没片子」）
            for host in self.api.hosts:
                if host == self.api.host:
                    continue
                alt = ApiClient(hosts=[host], sid=self.api.sid,
                                locale=self.api.locale, timeout=self.api.timeout)
                try:
                    html2 = alt.listing(tid, pg or 1, extra)
                except Exception:
                    continue
                lst2 = _parse_cards(html2, self._dedupe_on)
                if lst2:
                    lst = lst2
                    html = html2
                    with self.api.lock:
                        self.api.host = host
                    break
        pagecount = _max_page(html) or 1
        ret = {"list": lst,
               "page": int(pg or 1),
               "pagecount": pagecount,
               "limit": len(lst) or 20,
               "total": pagecount * (len(lst) or 20)}
        if lst:
            self._cache_put(key, ret)
        return ret

    def searchContent(self, keyword, quick=False, pg=1):
        kw = _s(keyword).strip()
        if not kw:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 0, "total": 0}
        try:
            html = self.api.search(kw, pg or 1)
        except Exception as e:
            return {"list": [], "page": int(pg or 1), "pagecount": 0,
                    "msg": "搜索失败: %s" % e}
        lst = _parse_cards(html, self._dedupe_on)
        pagecount = _max_page(html) or 1
        return {"list": lst,
                "page": int(pg or 1),
                "pagecount": pagecount,
                "limit": len(lst) or 20,
                "total": pagecount * (len(lst) or 20)}

    # -------------------------------------------------- 详情
    # -------------------------------------------------- 清晰度实测
    def _rungs(self, master_url, wait=True):
        """实测各清晰度档位，给出诚实的线路名。

        站点在 master playlist 里标的 RESOLUTION / BANDWIDTH 可以虚标，
        这里自己量：SPS 真实分辨率 + 抽样分片实测码率。
        另外 KNOWN_FAKE_RUNGS 里记着已验证过的"假分辨率"档（见该表注释）。

        wait=False：快路径。实测档案没缓存时不等探测完成，先返回用声明值
        起名的线路，同时把探测丢到后台线程去跑（结果写缓存，下次打开
        详情页就能看到实测标签）。第一次打开详情页必须秒开，探测几秒
        在后台做。
        """
        cdn = re.sub(r"^https?://", "", master_url).split("/")[0]
        base = master_url.rsplit("/", 1)[0]
        try:
            rungs = _parse_master(self.api.master(master_url))
        except Exception:
            return [], cdn, base
        if not rungs:
            return [], cdn, base
        # 实测档案按 CDN 主机 + 档位组合缓存（token 路径每部片子不同，档位组合才稳定）
        sig = "|".join([r["uri"] for r in rungs])
        ckey = "rungs:" + cdn + "|" + sig
        cached = self._cache_get(ckey, RUNG_TTL)
        if cached:
            return self._label_rungs(cached, base, cdn), cdn, base
        if not wait:
            # 后台探测（线程里再查一次缓存，避免并发重复探测）
            self._ensure_probe(master_url, cdn, base, rungs, ckey)
            plain = [dict(r, w=0, h=0, mbps=0.0, bpp=0.0, fps=0.0,
                          declared_w=r.get("w", 0), declared_h=r.get("h", 0),
                          declared_bw=r.get("bw", 0)) for r in rungs]
            return self._label_rungs(plain, base, cdn), cdn, base
        measured = self._probe_all(master_url, rungs)
        if measured:
            self._cache_put(ckey, measured, RUNG_TTL)
        return self._label_rungs(measured, base, cdn), cdn, base

    def _ensure_probe(self, master_url, cdn, base, rungs, ckey):
        """确保有一个后台线程在探测这套档位（同一时刻只起一个）。"""
        with self._lock:
            if getattr(self, "_probing", None) == ckey:
                return
            self._probing = ckey

        def worker():
            try:
                if self._cache_get(ckey, RUNG_TTL):
                    return
                measured = self._probe_all(master_url, rungs)
                if measured:
                    self._cache_put(ckey, measured, RUNG_TTL)
            except Exception:
                pass
            finally:
                with self._lock:
                    if getattr(self, "_probing", None) == ckey:
                        self._probing = None

        t = threading.Thread(target=worker)
        t.daemon = True
        t.start()

    def _probe_all(self, master_url, rungs):
        """并行探测各档位（threading 实现，不依赖 concurrent.futures）。"""
        results = [None] * len(rungs)
        errors = []

        def one(i, r):
            try:
                p = self.api.probe_rung(master_url, r)
            except Exception as e:
                errors.append(e)
                p = None
            if p:
                p["uri"] = r["uri"]
            results[i] = p

        threads = []
        for i, r in enumerate(rungs):
            t = threading.Thread(target=one, args=(i, r))
            t.daemon = True
            t.start()
            threads.append(t)
        for t in threads:
            t.join(30)
        measured = [p for p in results if p]
        measured.sort(key=lambda x: x.get("h") or x.get("declared_h") or 0)
        return measured


    @staticmethod
    def _label_rungs(measured, base, cdn):
        """给实测档位起诚实的名字，并排好播放顺序。"""
        out = []
        for cur in measured:
            fake = False
            if cur.get("w") and cur.get("declared_w") and (
                    cur["w"] != cur["declared_w"] or cur["h"] != cur["declared_h"]):
                fake = True
            if _known_fake(cdn, cur.get("uri", "")):
                fake = True
            h = cur.get("h") or cur.get("declared_h") or 0
            extra = []
            if cur.get("mbps"):
                extra.append("%.1fM" % cur["mbps"])
            if fake:
                extra.append("放大")
            cur = dict(cur)
            cur["fake"] = fake
            cur["label"] = ("%dP" % h if h else "高清") + ("·" + "·".join(extra) if extra else "")
            cur["url"] = base + "/" + cur["uri"]
            out.append(cur)
        # 真档位在前（清晰度从高到低），放大的假档位排后面，自适应单独一条
        real = [r for r in out if not r["fake"]]
        fake = [r for r in out if r["fake"]]
        return list(reversed(real)) + list(reversed(fake))

    def _rung_note(self, rungs):
        """给详情页写一行实测结论。"""
        if not rungs:
            return ""
        bits = []
        any_measured = False
        for r in rungs:
            if r.get("mbps"):
                any_measured = True
                bits.append("%s 容器%dx%d 实测%.2fMbps(标称%.2fMbps) bpp=%.4f%s" % (
                    r.get("label", ""), r.get("w", 0), r.get("h", 0), r.get("mbps", 0.0),
                    (r.get("declared_bw", 0) / 1e6), r.get("bpp", 0.0),
                    " → 放大画质，非真高分辨率" if r.get("fake") else ""))
            else:
                bits.append("%s 标称%dx%d 标称%.2fMbps（实测进行中）" % (
                    r.get("label", ""), r.get("declared_w", 0), r.get("declared_h", 0),
                    r.get("declared_bw", 0) / 1e6))
        if not any_measured:
            return ""
        return "清晰度实测 | " + " ; ".join(bits)

    # -------------------------------------------------- 详情
    def detailContent(self, ids):
        vod_id = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        vod_id = _s(vod_id).strip()
        if not vod_id:
            return {"list": []}
        cached = self._cache_get(vod_id, DETAIL_TTL)
        if cached:
            return {"list": [cached]}
        try:
            html = self.api.detail(vod_id)
        except Exception as e:
            return {"list": [], "msg": "详情失败: %s" % e}
        d = _parse_detail(html)

        m3u8 = d.get("m3u8") or {}
        master = m3u8.get("master") or ""
        lines = []
        note = ""
        if master:
            # 快路径：实测档案没缓存时不阻塞详情页（第一次打开秒出，
            # 探测在后台跑，6 小时内再进来就是实测标签）
            rungs, _cdn, _base = self._rungs(master, wait=False)
            for r in rungs:
                lines.append((r["label"], r["url"]))
            note = self._rung_note(rungs)
        if not lines:
            # 兜底：站点结构变了就按 packer 里的变量名给，不写具体分辨率
            if m3u8.get("p1080"):
                lines.append(("高清A", m3u8["p1080"]))
            if m3u8.get("p720"):
                lines.append(("高清B", m3u8["p720"]))
        if master:
            lines.append(("自适应", master))
        if not lines:
            return {"list": [], "msg": "未取到播放地址"}

        name = d.get("title") or d.get("code") or vod_id
        code = d.get("code") or ""
        date = d.get("date") or ""
        tags = d.get("tags") or []
        content = []
        if tags:
            content.append("标签: " + ", ".join(tags))
        if note:
            content.append(note)
        if d.get("subtitle"):
            content.append(d["subtitle"])
        vod = {
            "vod_id": vod_id,
            "vod_name": name,
            "vod_pic": d.get("pic") or "",
            "type_name": code,
            "vod_year": (date[:4] if len(date) >= 4 else ""),
            "vod_area": "日本",
            "vod_remarks": d.get("duration") or "",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": "\n".join(content),
            "vod_play_from": "$$$".join([n for n, _ in lines]),
            "vod_play_url": "$$$".join(["正片$" + u for _, u in lines]),
        }
        self._cache_put(vod_id, vod, DETAIL_TTL)
        return {"list": [vod]}

    # -------------------------------------------------- 播放
    def playerContent(self, flag, id, vipFlags):
        url = _s(id).strip()
        header = json.dumps({"User-Agent": UA, "Referer": self.api.host + "/"})
        if not url:
            return {"parse": 0, "playUrl": "", "url": "", "header": header}
        if url.startswith("http://"):
            url = "https://" + url[7:]
        if self.isVideoFormat(url.split("?")[0]) or ".m3u8" in url:
            return {"parse": 0, "playUrl": "", "url": url, "header": header}
        return {"parse": 1, "playUrl": "", "url": url, "header": header}


# ============================================================
# 入口：TVBox 用 py_source 直接加载本文件；直接跑则自测。
# ============================================================
if __name__ == "__main__":
    sp = Spider()
    sp.init('{}')
    print("name    :", sp.getName())
    h = sp.homeContent(True)
    print("classes :", len(h.get("class") or []))
    for c in (h.get("class") or [])[:12]:
        print("   ", c["type_id"], "|", c["type_name"])
    print("--- home ---")
    for v in (sp.homeVideoContent().get("list") or [])[:3]:
        print("   ", v)
    print("--- category 1pondo p3 ---")
    cat = sp.categoryContent("1pondo", 3, False, {})
    print("   pagecount:", cat.get("pagecount"), "count:", len(cat.get("list") or []))
    for v in (cat.get("list") or [])[:3]:
        print("   ", v)
    print("--- search 120126 ---")
    for v in (sp.searchContent("120126").get("list") or [])[:3]:
        print("   ", v)
    print("--- detail ---")
    ids = [v["vod_id"] for v in (sp.searchContent("120126").get("list") or [])[:1]]
    if ids:
        d = sp.detailContent(ids)["list"][0]
        print("   name:", d["vod_name"], "| remarks:", d["vod_remarks"], "| year:", d["vod_year"])
        print("   from:", d["vod_play_from"])
        print("   url :", d["vod_play_url"][:160])
        first = d["vod_play_url"].split("$$$")[0].split("#")[0].split("$")[1]
        print("   play:", sp.playerContent(d["vod_play_from"].split("$$$")[0], first, {}))
