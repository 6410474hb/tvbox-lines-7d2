# coding=utf-8
# TVBox Python 源 · 女优库
# 2026-12-16 修复：补 Spider 类封装（原版只有模块级函数壳加载不了）；player header 改 dict；searchContent 补 pg。
# 2026-12-17 修复播放兼容：hersav 分片伪装成 videoN.jpeg 且 Content-Type=image/jpeg，实为 MPEG-TS
#   (h264 High 1080p + AAC，GVH-885 实测清单 2434 分片)。部分壳按后缀/Content-Type 选 extractor，
#   报 ExoPlayer "Container Unsupported: None of the available extractors could read the stream"，
#   能嗅探内容的壳则正常。修法：双线路——直连线去掉可疑 format 字段；代理线经 localProxy 重写清单，
#   分片改走本地代理以 video/mp2t 供流。直连播不了的软件换「代理线」。
# 索引分片/搜索分桶逻辑未动。需挂梯（索引与播放域名境外），国内免翻未验。
# 用法：放在 TVBox 配置里  "type": 3, "api": "py文件路径或URL"
# 作者：Zaka

import json
import re
import gzip
import base64
import hashlib
from urllib.parse import quote, unquote, urljoin, parse_qs

# ================== 配置 ==================
API = "https://nvku-idx-7q2m.web.zaka.live"   # 索引服务
PLAY = "https://v.hersav.me"                  # 播放/封面域名
UA = "Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/110 Mobile Safari/537.36"
PAGE_SIZE = 60
SHARD_SIZE = 5000

# ================== 兼容层 ==================
try:
    import requests
    _SESS = requests.Session()
    _SESS.headers.update({"User-Agent": UA})

    def _get(url, timeout=20):
        r = _SESS.get(url, timeout=timeout)
        if r.status_code != 200:
            raise Exception("http %s" % r.status_code)
        return r.content
except Exception:
    import urllib.request

    def _get(url, timeout=20):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        return urllib.request.urlopen(req, timeout=timeout).read()


class JDict(dict):
    """返回给宿主，str() 时输出标准 JSON。"""

    def __str__(self):
        return json.dumps(self, ensure_ascii=False)

    def __repr__(self):
        return json.dumps(self, ensure_ascii=False)


_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")
_CACHE = {}
# 分片很占内存，按目录分池限容
_POOL = {"c/": 2, "s/": 4, "a/": 4}


def _pool_limit(name):
    for pre, n in _POOL.items():
        if name.startswith(pre):
            return pre, n
    return None, 0


def _load(name):
    """按文件名取索引 JSON（自动识别是否已 gzip）。"""
    if name in _CACHE:
        return _CACHE[name]
    raw = _get(API + "/" + name, 30)
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    obj = json.loads(raw.decode("utf-8", "replace"))
    pre, lim = _pool_limit(name)
    if pre:
        old = [k for k in _CACHE if k.startswith(pre)]
        if len(old) >= lim:
            for k in old[:len(old) - lim + 1]:
                _CACHE.pop(k, None)
    _CACHE[name] = obj
    return obj


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _meta():
    return _load("m.json.gz")


def _anames(csv):
    if not csv:
        return ""
    try:
        an = _meta().get("an") or []
        out = []
        for i in str(csv).split(","):
            if not i:
                continue
            k = int(i)
            if 0 <= k < len(an):
                out.append(an[k])
        return ",".join(out)
    except Exception:
        return ""


# ================== vod 组装 ==================
def _vid(h, num, title):
    t = base64.urlsafe_b64encode((title or "")[:60].encode("utf-8")).decode("ascii").rstrip("=")
    return "%s|%s|%s" % (h, num, t)


def _unvid(vid):
    p = str(vid).split("|", 2)
    h = p[0]
    num = p[1] if len(p) > 1 else ""
    title = num
    if len(p) > 2:
        t = p[2]
        try:
            title = base64.urlsafe_b64decode(t + "=" * (-len(t) % 4)).decode("utf-8")
        except Exception:
            title = num
    return h, num, title


def _name(num, title):
    num = (num or "").upper()
    title = (title or "").strip()
    if num and title and title.upper().find(num) < 0:
        s = num + " " + title
    else:
        s = title or num
    return s[:80]


def _cover(h):
    return PLAY + "/images/av/" + h + ".jpg"


def _vod(it):
    """索引记录 [番号, hash, 标题, 年份, 女优索引, 有封面] -> vod 字典"""
    num = it[0] if len(it) > 0 else ""
    h = it[1] if len(it) > 1 else ""
    title = it[2] if len(it) > 2 else ""
    yr = it[3] if len(it) > 3 else ""
    acts = it[4] if len(it) > 4 else ""
    has = it[5] if len(it) > 5 else 1
    vid = _vid(h, num, title)
    y2 = ("20" + str(yr)) if yr and len(str(yr)) <= 2 else str(yr or "")
    actor = _anames(acts)
    return {
        "vod_id": vid,
        "vod_name": _name(num, title),
        "vod_pic": _cover(h) if has else "",
        "vod_remarks": y2,
        "vod_year": y2,
        "vod_area": "",
        "vod_lang": "",
        "vod_actor": actor,
        "vod_director": "",
        "vod_content": (title or num) + ("\n\n女优： " + actor if actor else "") + ("\n番号： " + str(num).upper() if num else ""),
        "vod_play_from": "女优库$$$代理线",
        "vod_play_url": "正片$" + vid + "$$$正片$" + vid + "#proxy",
    }


# ================== 分类 ==================
def _cats():
    m = _meta()
    out = [{"type_id": "new", "type_name": "最新上架"}]
    for c in m.get("cats") or []:
        out.append({"type_id": "c%s" % c["id"], "type_name": c.get("name", "分类")})
    return out


def _cat_info(tid):
    """返回 (分类名, 分片数, 总条数)"""
    m = _meta()
    if tid == "new":
        return "最新上架", 1, 0
    cid = tid[1:] if tid.startswith("c") else tid
    for c in m.get("cats") or []:
        if str(c["id"]) == str(cid):
            return c.get("name", ""), int(c.get("shards") or 1), int(c.get("n") or 0)
    return "", 0, 0


# ================== 对外接口 ==================
def init(cfg):
    return None


def homeContent(filter=None):
    try:
        return JDict({"class": _cats(), "list": _home_list(), "filters": {}})
    except Exception:
        return JDict({"class": [{"type_id": "new", "type_name": "最新上架"}], "list": []})


def homeVideoContent():
    try:
        return JDict({"list": _home_list()})
    except Exception:
        return JDict({"list": []})


def _home_list():
    try:
        arr = _load("c/new.json.gz")
        return [_vod(it) for it in arr[:24]]
    except Exception:
        return []


def categoryContent(tid, pg, filter=None, extend=None):
    try:
        pg = int(pg)
    except Exception:
        pg = 1
    if pg < 1:
        pg = 1
    try:
        name, shards, total = _cat_info(tid)
        if shards <= 0:
            return JDict({"list": [], "page": pg, "pagecount": 1, "limit": PAGE_SIZE, "total": 0})
        offset = (pg - 1) * PAGE_SIZE
        idx = offset // SHARD_SIZE
        off = offset % SHARD_SIZE
        if idx >= shards:
            return JDict({"page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": offset, "list": []})
        key = "%s_%d" % (tid, idx)
        arr = _load("c/%s.json.gz" % key)
        part = arr[off:off + PAGE_SIZE]
        # 跨分片边界时补上下一片的开头，避免出现半页
        if len(part) < PAGE_SIZE and idx + 1 < shards:
            try:
                nxt = _load("c/%s_%d.json.gz" % (tid, idx + 1))
                part = part + nxt[:PAGE_SIZE - len(part)]
            except Exception:
                pass
        pagecount = (shards * SHARD_SIZE + PAGE_SIZE - 1) // PAGE_SIZE
        return JDict({
            "list": [_vod(it) for it in part],
            "page": pg,
            "pagecount": min(pagecount, 9999),
            "limit": PAGE_SIZE,
            "total": total or (shards * SHARD_SIZE),
        })
    except Exception:
        return JDict({"list": [], "page": pg, "pagecount": pg, "limit": PAGE_SIZE, "total": 0})


def detailContent(ids):
    try:
        vid = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids)
        h, num, title = _unvid(vid)
        vod = _vod([num, h, title, "", "", 1])
        return JDict({"list": [vod]})
    except Exception:
        return JDict({"list": []})


def searchContent(key, quick=None, pg="1"):
    try:
        res = _search(str(key or "").strip())
        return JDict({"list": res, "page": 1, "pagecount": 1, "limit": len(res), "total": len(res)})
    except Exception:
        return JDict({"list": [], "page": 1, "pagecount": 1, "limit": 0, "total": 0})


def _search(q):
    if not q:
        return []
    nk = _norm(q)
    out = []
    seen = set()

    def add(it):
        h = it[1] if len(it) > 1 else ""
        if not h or h in seen:
            return
        seen.add(h)
        out.append(_vod(it))

    # ---- 1) 番号 / 英文数字：走前缀分桶 ----
    if nk:
        try:
            keys = _load("kb.json.gz")
        except Exception:
            keys = []
        cand = []
        for k in keys:
            if nk.startswith(k) or k.startswith(nk):
                cand.append(k)
        # 桶键是叶子前缀：输入以桶键开头时，最长那个桶就是全集
        exact = sorted([k for k in cand if nk.startswith(k)], key=len, reverse=True)
        expand = sorted([k for k in cand if k.startswith(nk) and not nk.startswith(k)], key=len)
        pick = exact[:1] if exact else expand[:4]
        for k in pick:
            try:
                arr = _load("s/%s.json.gz" % k)
            except Exception:
                continue
            ql = q.lower()
            for it in arr:
                num = str(it[0])
                if nk in _norm(num):
                    add(it)
                elif ql in num.lower():
                    add(it)
                if len(out) >= 80:
                    break
            if len(out) >= 80:
                break

    # ---- 2) 女优名 / 中文：走女优分桶 ----
    if len(out) < 40 and len(q) >= 2:
        try:
            m = _meta()
            an = m.get("an") or []
            ql = q.lower()

            def _sim(n):
                k = 0
                for a, b in zip(n, q):
                    if a == b:
                        k += 1
                    else:
                        break
                return (k, -abs(len(n) - len(q)))

            names = [n for n in an if ql in n.lower()]
            names.sort(key=_sim, reverse=True)
            names = names[:4]
            # 中文才放宽：简繁 / 异体字写法不同时用前两字再补一轮
            if _CJK.search(q) and len(q) >= 2 and (not names or len(out) < 12):
                extra = [n for n in an if q[:2].lower() in n.lower() and n not in names]
                extra.sort(key=_sim, reverse=True)
                names.extend(extra[:4])
            names = names[:6]
            for nm in names:
                b = int(hashlib.md5(nm.encode("utf-8")).hexdigest(), 16) % 128
                try:
                    pack = _load("a/%d.json.gz" % b)
                except Exception:
                    continue
                for grp in pack:
                    if grp[0] != nm:
                        continue
                    for it in grp[1]:
                        # 女优桶记录: [番号, hash, 标题]
                        add([it[0], it[1], it[2] if len(it) > 2 else "", "", "", 1])
                    break
                if len(out) >= 80:
                    break
        except Exception:
            pass

    return out[:80]


def _play_url(id):
    h = str(id).split("#")[0].split("|")[0]
    return "%s/%s/%s.m3u8" % (PLAY, h, h)


def playerContent(flag, id, vipFlags=None):
    # 模块级无 getProxyUrl，代理线在此降级直连；Spider.playerContent 处理真代理
    try:
        return JDict({
            "parse": 0,
            "playUrl": "",
            "url": _play_url(id),
            "header": {"User-Agent": UA, "Referer": PLAY + "/"},
            "jx": 0,
        })
    except Exception:
        return JDict({"parse": 0, "playUrl": "", "url": "", "header": ""})


def _rewrite_playlist(text, base_url, proxy_base):
    out = []
    for raw in text.replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            if 'URI="' in line:
                line = re.sub(r'URI="([^"]+)"',
                              lambda m: 'URI="%s"' % urljoin(base_url, m.group(1)), line)
            out.append(line)
            continue
        abs_url = urljoin(base_url, line)
        if proxy_base:
            sep = "&" if "?" in proxy_base else "?"
            abs_url = "%s%surl=%s&type=ts#.ts" % (proxy_base, sep, quote(abs_url, safe=""))
        else:
            abs_url = abs_url + "?x=.ts"
        out.append(abs_url)
    return "\n".join(out) + "\n"


def isVideoFormat(url):
    u = str(url or "").lower()
    return u.find(".m3u8") >= 0 or u.find(".mp4") >= 0


def manualVideoCheck():
    return False


def destroy():
    _CACHE.clear()
    return None


# ================== Spider 类封装（壳契约） ==================
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    _BaseSpider = object


class Spider(_BaseSpider):
    def getName(self):
        return "女优库"

    def getDependence(self):
        return []

    def init(self, extend=""):
        return init(extend)

    def homeContent(self, filter=False):
        return homeContent(filter)

    def getHomeContent(self, filter=False):
        return homeContent(filter)

    def homeVideoContent(self):
        return homeVideoContent()

    def categoryContent(self, tid, pg, filter=False, extend=None):
        return categoryContent(tid, pg, filter, extend)

    def detailContent(self, ids):
        return detailContent(ids)

    def searchContent(self, key, quick=False, pg="1"):
        return searchContent(key, quick, pg)

    def playerContent(self, flag, id, vipFlags=None):
        try:
            if str(flag) == "代理线" or str(id).endswith("#proxy"):
                proxy_base = ""
                try:
                    proxy_base = str(self.getProxyUrl() or "")
                except Exception:
                    pass
                if proxy_base:
                    sep = "&" if "?" in proxy_base else "?"
                    url = "%s%surl=%s&type=m3u8#.m3u8" % (
                        proxy_base, sep, quote(_play_url(id), safe=""))
                    return JDict({"parse": 0, "playUrl": "", "url": url,
                                  "header": {"User-Agent": UA}, "jx": 0})
        except Exception:
            pass
        return playerContent(flag, id, vipFlags)

    def liveContent(self, url):
        return []

    def localProxy(self, param):
        # 代理线：清单重写（.jpeg 伪装分片改走代理），分片以 video/mp2t 供流
        try:
            if isinstance(param, dict):
                url = unquote(str(param.get("url") or ""))
            else:
                q = parse_qs(str(param or ""))
                url = unquote((q.get("url") or [""])[0])
            if not url.startswith("http"):
                return [404, "text/plain", b"invalid url"]
            if ".m3u8" in url.split("?")[0]:
                text = _get(url, 20).decode("utf-8", "ignore")
                if "#EXTM3U" not in text[:64]:
                    return [502, "text/plain", b"upstream playlist unavailable"]
                proxy_base = ""
                try:
                    proxy_base = str(self.getProxyUrl() or "")
                except Exception:
                    pass
                return [200, "application/vnd.apple.mpegurl",
                        _rewrite_playlist(text, url, proxy_base)]
            return [200, "video/mp2t", _get(url, 30)]
        except Exception:
            return [502, "text/plain", b"proxy error"]

    def isVideoFormat(self, url):
        return isVideoFormat(url)

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return ""

    def destroy(self):
        return destroy()
