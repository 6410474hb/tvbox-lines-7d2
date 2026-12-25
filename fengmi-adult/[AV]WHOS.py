# whos.tv 源（蜂蜜最新版 fengmi-new：self.net / proxy(params)，勿与旧 API 混写） v2026-12-19-cover2
# 站点为 AV 以图搜片/资料站；CF 由壳自动弹窗，源不做标记。

import base64
import html as _html
import json
import re
from urllib.parse import quote, unquote, urljoin, urlparse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
DEFAULT_HOST = "https://whos.tv"
# 分类：tid 为多段 slug（videos/* 影片库、frames/* 精彩帧），与站点真实路径一致
CATEGORIES = [
    ("videos/latest", "最新影片"),
    ("videos/popular", "热门影片"),
    ("videos/rating", "评分最高"),
    ("videos/uncensored", "无码影片"),
    ("frames/all", "精彩帧·全部"),
    ("frames/type-clothes", "帧·服装"),
    ("frames/type-location", "帧·场景"),
    ("frames/type-closeup", "帧·特写"),
    ("frames/type-pose", "帧·姿势"),
    ("frames/type-action", "帧·行为"),
    ("frames/type-expression", "帧·表情"),
    ("frames/type-prop", "帧·道具"),
    ("frames/type-other", "帧·其他"),
]
VIDEO_SORTS = [("", "最新发布"), ("popular", "人气最高"), ("rating", "评分最高")]
FRAME_SORTS = [("", "默认"), ("score", "评分"), ("latest", "最新")]
MEDIA_RE = re.compile(r"https?://[^\s\"'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s\"'<>\\]*)?", re.I)
PRIVATE_RE = re.compile(r"^(?:localhost|.*\.(?:local|internal))$|^(?:127\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|169\.254\.|0\.|::1|fe80:)", re.I)


def _clean(s):
    s = _html.unescape(str(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _quality(url, label=""):
    t = (str(label) + " " + str(url)).lower()
    for pat, val in ((r"2160|4k|uhd", 2160), (r"1440|2k", 1440),
                     (r"1080|fhd|fullhd", 1080), (r"720|hd", 720),
                     (r"480|sd", 480), (r"360", 360), (r"240", 240)):
        if re.search(pat, t):
            return val
    m = re.search(r"(\d{3,4})p", t)
    return int(m.group(1)) if m else 0


def _unpack_packed(text):
    """Dean Edwards packed 解包（限长防大输入拖死）。"""
    out = []
    for m in re.finditer(r"eval\(function\(p,a,c,k,e,[dr]\).*?\}\('(.*?)',(\d+),(\d+),'(.*?)'\.split\('\|'\)", text[:600000], re.S):
        try:
            p, a, c, k = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4).split("|")
            if a > 62 or c > 20000:
                continue
            def enc(n):
                s = ""
                while n >= a:
                    s = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"[n % a] + s
                    n //= a
                return "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"[n] + s
            d = {enc(i): (k[i] if i < len(k) and k[i] else enc(i)) for i in range(c)}
            out.append(re.sub(r"\b\w+\b", lambda x: d.get(x.group(0), x.group(0)), p))
        except Exception:
            pass
    return out


class Spider(BaseSpider):
    host = DEFAULT_HOST
    headers = {"User-Agent": UA, "Referer": DEFAULT_HOST + "/"}

    # ---------- 网络层（profile 专属，生成时注入） ----------

    def init(self, extend=""):
        text = str(extend or "").strip()
        self.extend = {}
        host = ""
        if text.startswith("{"):
            try:
                self.extend = json.loads(text)
                host = str(self.extend.get("host", "") or "")
            except Exception:
                self.extend = {}
        elif text.startswith("http"):
            host = text
        self.host = host.rstrip("/") if host.startswith("https://") else DEFAULT_HOST
        self.headers = {"User-Agent": UA, "Referer": self.host + "/"}
        try:
            ua = self.net.getUserAgent()
            if ua and str(ua).startswith("Mozilla/"):
                self.headers["User-Agent"] = str(ua)
        except Exception:
            pass

    def _get(self, url):
        resp = self.net.req(url, {"headers": dict(self.headers), "timeout": 12000,
                                  "cookie": True})
        if not isinstance(resp, dict) or resp.get("error"):
            raise RuntimeError(str((resp or {}).get("error") or "request failed"))
        code = int(resp.get("code") or 0)
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %d: %s" % (code, url))
        content = resp.get("content") or ""
        if isinstance(content, (bytes, bytearray)):
            return bytes(content).decode("utf-8", "ignore")
        if isinstance(content, list):
            return bytes((b & 0xFF) for b in content).decode("utf-8", "ignore")
        return str(content)

    def _get_bytes(self, url):
        resp = self.net.req(url, {"headers": dict(self.headers), "timeout": 12000,
                                  "cookie": True, "buffer": 3})
        if not isinstance(resp, dict) or resp.get("error"):
            raise RuntimeError("request failed")
        code = int(resp.get("code") or 0)
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %d" % code)
        content = resp.get("content") or b""
        if isinstance(content, list):
            content = bytes((b & 0xFF) for b in content)
        elif isinstance(content, str):
            content = content.encode("utf-8", "ignore")
        mime = ""
        for k, v in (resp.get("headers") or {}).items():
            if str(k).lower() == "content-type":
                mime = str(v).split(";")[0]
        return bytes(content), mime

    def proxy(self, params):
        status, mime, body, headers = self._proxy_fetch(params)
        return [status, mime, body, headers]

    def danmaku(self, id, emit):
        def stop():
            pass
        return stop


    # ---------- 工具 ----------
    def _abs(self, url):
        return urljoin(self.host + "/", _html.unescape(str(url or "")).strip())


    def _pic_from(self, chunk, last=False):
        """封面提取：懒加载真实图优先，跳过 data:/svg 占位与 logo。
        旧正则 <img[^>]+(?:data-src|src)= 贪婪匹配会取到最后一个属性，
        data-src 在前、src=占位svg 在后时误取占位图（实测封面全空根因）。"""
        # 真实形态（2026-12-19 Wayback 快照实证）：封面是
        # <div data-cover-src="<hex>">，hex 解码后单字节 XOR（key 逐图不同，
        # 由首字节与 'h' 异或反推），明文为 https://v.hersav.me/images/av/*.jpg，
        # 直连 200 无需 Referer/UA。页面里根本没有封面 <img>。
        covers = re.findall(r'data-cover-src=["\']([0-9a-fA-F]{20,})["\']', chunk or "")
        for val in (reversed(covers) if last else covers):
            try:
                raw = bytes.fromhex(val)
            except Exception:
                continue
            if not raw:
                continue
            key = raw[0] ^ 0x68  # 'h' of https://
            try:
                url = bytes(b ^ key for b in raw).decode("utf-8", "ignore").strip("\x00 \t\r\n")
            except Exception:
                continue
            if url.startswith("https://") and re.search(
                    r"\.(?:jpe?g|png|webp|avif|gif)(?:\?|$)", url.lower()):
                return url
        cands = []
        tags = list(re.finditer(r"<(?:img|source)\b[^>]*>", chunk or "", re.I))
        for tag in (reversed(tags) if last else tags):
            attrs = dict((k.lower(), v) for k, v in
                         re.findall(r"([a-zA-Z-]+)\s*=\s*[\"']([^\"']*)[\"']", tag.group(0)))
            for key in ("data-src", "data-original", "data-lazy-src", "data-url",
                        "data-srcset", "srcset", "poster", "src"):
                val = (attrs.get(key) or "").strip()
                if not val:
                    continue
                if key.endswith("srcset"):
                    parts = [p.strip().split()[0] for p in val.split(",") if p.strip()]
                    val = parts[-1] if parts else ""
                cands.append(val)
        for m in re.finditer(r"background(?:-image)?\s*:\s*url\([\"']?([^)\"']+)", chunk or "", re.I):
            cands.append(m.group(1))
        for val in cands:
            u = _html.unescape(val).strip()
            low = u.lower()
            if not u or low.startswith("data:") or ".svg" in low \
                    or "placeholder" in low or "logo" in low or "favicon" in low:
                continue
            if re.search(r"\.(?:jpe?g|png|webp|avif|gif)(?:\?|$)", low) \
                    or "hersav.me" in low or "badnews.me" in low:
                return self._abs(u)
        return ""

    def _page(self, pg):
        try:
            return max(1, int(str(pg)))
        except Exception:
            return 1

    def _classes(self, page_html=""):
        seen, out = set(), []
        for tid, name in CATEGORIES:
            if tid not in seen:
                seen.add(tid)
                out.append({"type_id": tid, "type_name": name})
        # 合并页面导航里的 frames/type-* 新分类（多段 slug 不过滤）
        for m in re.finditer(r'href=["\'](?:/en)?/frames/(type-[a-z0-9-]+)["\']', page_html or ""):
            tid = "frames/" + m.group(1)
            if tid not in seen:
                seen.add(tid)
                out.append({"type_id": tid, "type_name": "帧·" + m.group(1)[5:]})
        return out

    def _filters(self, classes):
        out = {}
        for c in classes:
            tid = c["type_id"]
            if tid.startswith("videos/"):
                out[tid] = [
                    {"key": "sort", "name": "排序",
                     "value": [{"n": n, "v": v} for v, n in VIDEO_SORTS]},
                    {"key": "uncensored", "name": "无码",
                     "value": [{"n": "全部", "v": ""}, {"n": "仅无码", "v": "1"}]},
                ]
            else:
                out[tid] = [{"key": "sort", "name": "排序",
                             "value": [{"n": n, "v": v} for v, n in FRAME_SORTS]}]
        return out

    # ---------- 入口 ----------
    def homeContent(self, filter):
        classes = self._classes()
        try:
            classes = self._classes(self._get(self.host + "/frames"))
        except Exception:
            pass  # 失败仍返回完整内置分类，不单兜底
        return {"class": classes, "filters": self._filters(classes) if filter else {}}

    def homeVideoContent(self):
        try:
            return {"list": self._parse_list(self._get(self.host + "/videos"))}
        except Exception as e:
            return {"list": [], "msg": str(e)}

    def _cat_url(self, tid, pg, extend):
        parts = [p for p in str(tid or "").split("/") if p and p not in (".", "..")]
        if len(parts) != 2 or parts[0] not in ("videos", "frames") \
                or not re.fullmatch(r"[a-z0-9-]+", parts[1]):
            raise RuntimeError("bad tid: %s" % tid)
        sort = str((extend or {}).get("sort", "") or "")
        if sort not in ("", "score", "latest", "popular", "rating"):
            sort = ""
        if parts[0] == "videos":
            if parts[1] not in ("latest", "popular", "rating", "uncensored"):
                raise RuntimeError("bad tid: %s" % tid)
            # 分类预设为默认，extend 筛选可覆盖/叠加（真消费）
            vsort = {"popular": "popular", "rating": "rating"}.get(parts[1], "")
            if sort in ("popular", "rating"):
                vsort = sort
            elif sort == "latest":
                vsort = ""
            unc = "1" if parts[1] == "uncensored" else ""
            if str((extend or {}).get("uncensored", "") or "") == "1":
                unc = "1"
            params = []
            if vsort:
                params.append("sort=" + vsort)
            if unc:
                params.append("uncensored=1")
            url = self.host + "/videos" + ("/page-%d" % pg if pg > 1 else "")
            if params:
                url += "?" + "&".join(params)
        else:
            base = "/frames" if parts[1] == "all" else "/frames/" + parts[1]
            url = self.host + base + ("/page-%d" % pg if pg > 1 else "")
            if sort:
                url += "?sort=" + sort
        return url

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._page(pg)
        try:
            page = self._get(self._cat_url(tid, pg, extend or {}))
            items = self._parse_list(page)
            m = re.search(r"page\s*\d+\s*/\s*(\d+)|(\d+)\s*/\s*(\d+)\s*页", page)
            if m:
                pagecount = int(next(g for g in m.groups() if g))
            else:
                nums = [int(x) for x in re.findall(r"/page-(\d+)", page)]
                pagecount = max(nums) if nums else (pg + 1 if items else pg)
            return {"list": items, "page": pg, "pagecount": max(pagecount, pg),
                    "limit": len(items) or 20, "total": 0}
        except Exception as e:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 20,
                    "total": 0, "msg": str(e)}

    def _parse_list(self, page):
        items, seen = [], set()
        page = page or ""
        # 以详情链接为锚点切卡片：/videos/<code> 与 /frames/<id>
        anchors = list(re.finditer(r'href=["\']((?:/en)?/(?:videos/[a-z0-9][a-z0-9-]*|frames/\d+))["\']', page))
        for idx, m in enumerate(anchors):
            path = m.group(1)
            if path.startswith("/en/"):
                path = path[3:]
            if path in seen or re.fullmatch(r"/(?:videos|frames)/page-\d+", path):
                continue  # 分页链接不是影片条目（曾混入列表凑成 17 条）
            # 窗口不越过相邻卡片锚点；含链接前的封面 img（卡片常见 img 在标题链接前）
            lo = anchors[idx - 1].end() if idx else max(0, m.start() - 2000)
            hi = anchors[idx + 1].start() if idx + 1 < len(anchors) else m.start() + 2500
            chunk = page[m.start():min(hi, m.start() + 2500)]
            before = page[max(lo, m.start() - 2000):m.start()]
            # 封面 img 紧贴链接前（标题链接型卡片）优先取它，避免串到下一张卡；
            # 链接包裹 img 型卡片则取链接后第一张
            near = list(re.finditer(r"<(?:img|source)\b|background(?:-image)?\s*:", before, re.I))
            if near and len(before) - near[-1].start() < 900:
                pic = self._pic_from(before, last=True) or self._pic_from(chunk)
            else:
                pic = self._pic_from(chunk) or self._pic_from(before, last=True)
            title = ""
            tm = re.search(r'title=["\']([^"\']{2,})["\']', chunk) or \
                re.search(r'alt=["\']([^"\']{2,})["\']', chunk)
            if tm:
                title = _clean(tm.group(1))
            if not title:
                seg = re.sub(r"<[^>]+>", " ", chunk[:1200])
                title = _clean(seg)[:120]
            code = path.rsplit("/", 1)[-1]
            if not title or title.lower() in ("play", "view"):
                title = code.upper()
            seen.add(path)
            remarks = code.upper()
            rm = re.search(r"(?:评分|rating|score)[^0-9]{0,12}([0-5](?:\.\d)?)", chunk, re.I) or \
                re.search(r">\s*([0-5]\.\d)\s*<", chunk)
            if rm and float(rm.group(1)) > 0:
                remarks += " ★" + rm.group(1)
            dm = re.search(r"(\d{2,3})\s*(?:分钟|minutes|min)", chunk, re.I)
            if dm:
                remarks += " " + dm.group(1) + "分钟"
            items.append({"vod_id": path.lstrip("/"), "vod_name": title,
                          "vod_pic": pic, "vod_remarks": remarks})
        return items

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        return {"list": [self._detail(i) for i in ids]}  # 保序不去重，单笔失败抛出

    def _detail(self, vid):
        vid = str(vid).strip().lstrip("/")
        if vid.startswith("en/"):
            vid = vid[3:]
        if not re.fullmatch(r"(?:videos/[a-z0-9][a-z0-9-]*|frames/\d+)", vid):
            raise RuntimeError("bad id: %s" % vid)
        page = self._get(self.host + "/" + vid)
        title = ""
        m = re.search(r"<title>(.*?)</title>", page, re.S) or \
            re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
        if m:
            title = _clean(m.group(1)).split("|")[0].strip()
        pic = ""
        m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page) or \
            re.search(r'content=["\']([^"\']+)["\'][^>]+property=["\']og:image', page)
        if m and ".svg" not in m.group(1).lower() \
                and "cover-zh" not in m.group(1).lower() \
                and "/static/cover" not in m.group(1).lower():
            pic = self._abs(m.group(1))
        if not pic:
            pic = self._pic_from(page)
        cast = ",".join(dict.fromkeys(
            _clean(x) for x in re.findall(r'href=["\'](?:/en)?/actresses/([^/"\']+)', page)))
        cast = unquote(cast)
        year = ""
        m = re.search(r"(20\d{2})-\d{2}-\d{2}", page)
        if m:
            year = m.group(1)
        name = title or vid.rsplit("/", 1)[-1].upper()
        def _field(*labels):
            for lab in labels:
                mm = re.search(lab + r"[^<]{0,8}</[^>]+>\s*<[^>]+>([^<]{1,60})<", page, re.I) or \
                    re.search(lab + r"\s*[:：]\s*([^<|]{1,60})", page, re.I)
                if mm:
                    return _clean(mm.group(1))
            return ""
        studio = _field("Studio", "片商", "制作商")
        duration = _field("Duration", "时长")
        rating = _field("Video rating", "评分")
        # 线路：站内播放页一条（播放时再解析直链/嗅探）；页内已有直链则直达
        direct = self._scan_direct(page)
        play_val = direct or vid
        return {"vod_id": vid, "vod_name": name, "vod_pic": pic,
                "vod_actor": cast, "vod_year": year,
                "vod_director": studio, "vod_remarks": " ".join(
                    x for x in (("★" + rating) if rating else "", duration) if x),
                "vod_content": _clean(re.search(
                    r'name=["\']description["\'][^>]+content=["\']([^"\']*)', page).group(1))
                if re.search(r'name=["\']description["\'][^>]+content=["\']([^"\']*)', page) else "",
                "vod_play_from": "whos",
                "vod_play_url": "正片$" + play_val.replace("$", "%24").replace("#", "%23")}

    def searchContent(self, key, quick, pg="1"):
        pg = self._page(pg)
        key = str(key or "").strip()
        if not key:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 20, "total": 0}
        base = self.host + "/videos" + ("/page-%d" % pg if pg > 1 else "")
        candidates = [base + "?%s=%s" % (k, quote(key, safe=""))
                      for k in ("search", "keyword", "q")]
        last = None
        for url in candidates:
            try:
                items = [i for i in self._parse_list(self._get(url))
                         if i["vod_id"].startswith("videos/")]
                if items:
                    return {"list": items, "page": pg, "pagecount": pg + 1,
                            "limit": len(items), "total": 0}
            except Exception as e:
                last = e
        # 番号形态直接命中详情
        if re.fullmatch(r"[A-Za-z]{2,10}-?\d{2,7}(?:-[A-Za-z]+)?", key) and pg == 1:
            code = key.lower()
            return {"list": [{"vod_id": "videos/" + code, "vod_name": key.upper(),
                              "vod_pic": "", "vod_remarks": key.upper()}],
                    "page": 1, "pagecount": 1, "limit": 1, "total": 1}
        if last is not None:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 20,
                    "total": 0, "msg": str(last)}
        return {"list": [], "page": pg, "pagecount": pg, "limit": 20, "total": 0}

    # ---------- 播放 ----------
    def _scan_direct(self, page):
        """逐层提取：packed 解包 > qualities/sources 变量 > base64 块 > 裸扫。"""
        if not page:
            return ""
        texts = _unpack_packed(page) + [page.replace("\\/", "/")]
        cands = []
        for text in texts:
            for m in re.finditer(r'(?:file|src|url|source|hls|playlist)["\']?\s*[:=]\s*["\']([^"\']+\.(?:m3u8|mp4)[^"\']*)', text, re.I):
                cands.append((self._abs(m.group(1)), text[max(0, m.start()-80):m.start()]))
            for m in MEDIA_RE.finditer(text):
                cands.append((m.group(0), ""))
            # base64 块里藏直链（限量）
            for m in re.finditer(r"[A-Za-z0-9+/=_-]{40,2000}", text[:400000]):
                s = m.group(0)
                if "m3u8" in s or "mp4" in s:
                    continue
                try:
                    dec = base64.b64decode(s + "=" * (-len(s) % 4), validate=False).decode("utf-8", "ignore")
                except Exception:
                    continue
                for mm in MEDIA_RE.finditer(dec):
                    cands.append((mm.group(0), ""))
                if len(cands) > 60:
                    break
        uniq = {}
        for url, label in cands:
            url = _html.unescape(url)
            if urlparse(url).scheme in ("http", "https"):
                uniq[url] = max(uniq.get(url, 0), _quality(url, label))
        if not uniq:
            return ""
        return max(uniq.items(), key=lambda kv: kv[1])[0]

    def _best_quality(self, url):
        """master 清单取最高 variant 直接返回（默认最高清）。"""
        if ".m3u8" not in url.lower():
            return url
        try:
            text = self._get(url)
        except Exception:
            return url
        if "#EXT-X-STREAM-INF" not in text:
            return url
        best, best_score = url, -1
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF"):
                bw = re.search(r"BANDWIDTH=(\d+)", line)
                res = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
                score = int(res.group(2)) * 10000000 + (int(bw.group(1)) if bw else 0) if res \
                    else (int(bw.group(1)) if bw else 0)
                for j in range(i + 1, min(i + 3, len(lines))):
                    u = lines[j].strip()
                    if u and not u.startswith("#"):
                        if score > best_score:
                            best, best_score = urljoin(url, u), score
                        break
        return best

    def playerContent(self, flag, id, vipFlags):
        pid = unquote(str(id or ""))
        header = {"User-Agent": self.headers.get("User-Agent", UA)}
        if MEDIA_RE.fullmatch(pid) or re.search(r"\.(?:m3u8|mp4)(?:\?|$)", pid, re.I):
            return {"parse": 0, "url": self._best_quality(self._abs(pid)), "header": header}
        page_url = self._abs("/" + pid.lstrip("/")) if not pid.startswith("http") else pid
        try:
            page = self._get(page_url)
        except Exception:
            return {"parse": 1, "url": page_url, "header": header}
        direct = self._scan_direct(page)
        if not direct:
            for m in re.finditer(r'<iframe[^>]+src=["\']([^"\']+)["\']', page):
                try:
                    direct = self._scan_direct(self._get(self._abs(m.group(1))))
                except Exception:
                    direct = ""
                if direct:
                    break
        if direct:
            return {"parse": 0, "url": self._best_quality(direct), "header": header}
        # 站点为搜索/资料站，播放可能需登录积分；静态无直链时交壳嗅探播放页
        return {"parse": 1, "url": page_url, "header": header}

    def liveContent(self, url):
        return {"list": []}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(?:m3u8|mp4)(?:\?|$)", str(url or ""), re.I))

    def action(self, action):
        return None

    def destroy(self):
        pass

    # ---------- proxy ----------
    def _proxy_fetch(self, params):
        params = params or {}
        url = unquote(str(params.get("url", "") or ""))
        p = urlparse(url)
        host = (p.hostname or "").lower()
        if p.scheme != "https" or not host or p.username or p.password \
                or not (host == "whos.tv" or host.endswith(".hersav.me")
                        or host == "hersav.me" or host.endswith(".badnews.me")):
            return 403, "text/plain", b"forbidden", {}
        try:
            body, mime = self._get_bytes(url)
            return 200, mime or "application/octet-stream", body, {"Cache-Control": "no-store"}
        except Exception:
            return 502, "text/plain", b"bad gateway", {}
