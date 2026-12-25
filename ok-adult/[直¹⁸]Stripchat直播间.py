import base64
import gzip
import hashlib
import json
import re
import ssl
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider(object):
        pass


class Spider(_BaseSpider):
    _UA = "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
    _CTX = ssl._create_unverified_context()
    _BASES = [
        "https://zh.xlivesex.com",
        "https://zh.stripchats.io",
        "https://zh.stripol.com",
        "https://zh.stripchat.com",
    ]
    _CATS = [
        ("girls/new", "新主播"),
        ("girls/popular", "女主播"),
        ("couples/popular", "情侣"),
        ("men/popular", "男主播"),
        ("trans/popular", "跨性别"),
        ("tag:tagLanguageUkrainian", "乌克兰女主播"),
        ("tag:ethnicityMultiracial", "混血主播"),
        ("tag:tagLanguageVietnamese", "越语"),
        ("tag:ethnicityAsian", "亚洲人"),
        ("tag:ethnicityIndian", "印度人"),
        ("tag:ethnicityMiddleEastern", "阿拉伯人"),
        ("tag:ethnicityEbony", "黑珍珠"),
        ("tag:ethnicityLatino", "拉丁人"),
        ("tag:ethnicityWhite", "白人"),
        ("tag:ageTeen", "青春美女 18+"),
        ("girls/mobile", "移动流"),
        ("tag:doPublicPlace", "户外"),
        ("rate812", "8-12代币"),
        ("tag:ageYoung", "鲜嫩青年 22+"),
        ("tag:ageMilf", "熟女"),
        ("tag:specificsBigTits", "巨乳"),
        ("tag:fuckMachine", "炮机"),
        ("tag:doSquirt", "潮吹"),
        ("tag:doFootjob", "恋足"),
        ("tag:doAnal", "肛交"),
        ("tag:autoTagInteractiveToy", "互动玩具"),
        ("tag:doBlowjob", "口交"),
        ("tag:ageMature", "成熟"),
        ("tag:doMasturbation", "自慰"),
        ("tag:bodyTypeCurvy", "丰满"),
        ("tag:bodyTypePetite", "瘦"),
        ("tag:ageOld", "老奶奶"),
        ("tag:bodyTypeAthletic", "运动型"),
        ("tag:bodyTypeMedium", "中"),
        ("tag:bodyTypeBBW", "大号美女"),
        ("tag:hairColorBlonde", "金发"),
        ("tag:hairColorBlack", "黑"),
        ("tag:hairColorBrown", "棕发小妞"),
        ("tag:hairColorRed", "红发"),
        ("tag:hairColorColorful", "彩色"),
    ]
    _COUNTRIES = {
        "latin": {"co", "mx", "br", "ar", "cl", "pe", "ve", "ec", "gt", "cu", "do", "hn", "py", "sv", "ni", "cr", "pa", "uy", "bo"},
    }

    _KEY_MAP = {
      "Zokee2OhPh9kugh4": "Quean4cai9boJa5a",
      "Zeechoej4aleeshi": "ubahjae7goPoodi6",
      "Ook7quaiNgiyuhai": "EQueeGh2kaewa3ch",
      "Fq6m2TO2ZeBkRPm9": "xb6di1NF9EFXHUwb",
      "GrRncsoByZmsiT6L": "NigHYyOD9l4rvAEb",
      "1Dzcc6OjP73LKbtI": "Y64UVwX5RrIWnOLp",
      "N2oLovTIXb0o28Uj": "ABE7Sj8jh3oPM2ae",
      "NTK9aqcLmNFMWrpQ": "tOcYOap4Ty1l9Jzb",
      "7uUnbD0jMCB9GH32": "lzCQ6QBTnLpB0zMF",
      "Ohi7eTRBpkAuML0l": "kExe29N2sLFrHGqu",
      "OLzu7QlySkG2fVRn": "CsovScFH9VirSJ4Z"
    }
    _FALLBACK_PKEY = "Zokee2OhPh9kugh4"

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self._cache = {}
        self._base = self._BASES[0]

    def getName(self):
        return "Stripchat"

    def init(self, extend="", *args, **kwargs):
        try:
            import threading
            def _warm():
                for tid, _name in self._CATS[:6]:
                    try:
                        self._list(tid, 1)
                    except Exception:
                        pass
            threading.Thread(target=_warm, daemon=True).start()
        except Exception:
            pass

    def destroy(self, *args, **kwargs):
        pass

    def _fetch(self, url, referer=None):
        req = urllib.request.Request(url, headers={
            "User-Agent": self._UA,
            "Accept": "*/*",
            "Accept-Encoding": "identity",
            "Referer": referer or (self._base + "/"),
        })
        with urllib.request.urlopen(req, timeout=10, context=self._CTX) as resp:
            try:
                data = resp.read()
            except Exception as exc:
                data = getattr(exc, "partial", b"") or b""
            if resp.headers.get("Content-Encoding") == "gzip":
                data = gzip.decompress(data)
            return data

    def _blocks(self, pg, tag="girls", tag_filter=None):
        key = "blocks%s%d%s" % (tag, pg, tag_filter or "")
        if key in self._cache:
            return self._cache[key]
        offset = (pg - 1) * 60
        last_err = None
        for base in self._BASES:
            params = {
                "limit": 60,
                "offset": offset,
                "primaryTag": tag,
            }
            if tag_filter:
                params["filterGroupTags"] = '[["%s"]]' % tag_filter
            url = base + "/api/front/v2/models?" + urllib.parse.urlencode(params)
            try:
                data = json.loads(self._fetch(url, base + "/").decode("utf-8", "ignore"))
                blocks = data.get("blocks") or []
                if blocks:
                    self._base = base
                    if len(self._cache) > 20:
                        self._cache.clear()
                    self._cache[key] = blocks
                    return blocks
            except Exception as err:
                last_err = err
        raise last_err or Exception("no blocks")

    def _item(self, m):
        if not m.get("isOnline") or m.get("status") != "public":
            return None
        stream = str(m.get("streamName") or m.get("id") or "")
        if not stream:
            return None
        ts = m.get("popularSnapshotTimestamp") or m.get("snapshotTimestamp") or ""
        pic = "https://img.doppiocdn.net/snapshot/%s/%s" % (stream, ts) if ts else ""
        return {
            "vod_id": stream + "|" + (m.get("username") or ""),
            "vod_name": m.get("username") or stream,
            "vod_pic": pic,
            "vod_remarks": "%s人" % (m.get("viewersCount") or 0),
        }

    def _pic_url(self, path):
        try:
            proxy = self.getProxyUrl()
        except Exception:
            proxy = ""
        if not proxy:
            return self._base + path
        sep = "&" if "?" in proxy else "?"
        return proxy + sep + "type=pic&path=" + urllib.parse.quote(path, safe="")

    def _page_list(self, slug, pg):
        items = []
        seen_ids = set()
        for base in self._BASES * 2:
            try:
                req = urllib.request.Request(base + "/girls/" + slug, headers={
                    "User-Agent": self._UA,
                    "Accept": "text/html",
                    "Accept-Encoding": "gzip",
                    "Referer": base + "/",
                })
                with urllib.request.urlopen(req, timeout=10, context=self._CTX) as resp:
                    chunks = []
                    try:
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            chunks.append(chunk)
                    except Exception as exc:
                        partial = getattr(exc, "partial", b"") or b""
                        if partial:
                            chunks.append(partial)
                    raw = b"".join(chunks)
                if raw[:2] == b"\x1f\x8b":
                    import zlib
                    raw = zlib.decompressobj(31).decompress(raw)
                html = raw.decode("utf-8", "ignore")
            except Exception as exc:
                self._page_err = type(exc).__name__ + " " + str(exc)[:80]
                continue
            self._page_err = "html %d snap %d" % (len(html), html.count("snapshot_blurred"))
            pairs = re.findall(r'alt="([^" ]+)[^"]*"[^>]*src="https://img\.doppiocdn\.net/snapshot(?:_blurred)?/(\d+)/(\d+)"', html)
            if not pairs:
                pairs = [(m.group(3), m.group(1), m.group(2)) for m in re.finditer(r'snapshot(?:_blurred)?/(\d+)/(\d+)"[^>]*alt="([^" ]+)', html)]
            if not pairs:
                pairs = [("", m.group(1), m.group(2)) for m in re.finditer(r'snapshot(?:_blurred)?/(\d+)/(\d+)', html)]
            for username, mid, ts in pairs:
                if mid in seen_ids:
                    continue
                seen_ids.add(mid)
                items.append({
                    "vod_id": mid,
                    "vod_name": username or mid,
                    "vod_pic": "https://img.doppiocdn.net/snapshot/%s/%s" % (mid, ts),
                    "vod_remarks": "",
                })
            if items:
                break
        if not items:
            items = [{"vod_id": "0", "vod_name": "加载失败 " + getattr(self, "_page_err", "未知"), "vod_pic": "", "vod_remarks": slug}]
        return {"page": pg, "pagecount": pg, "limit": len(items), "total": 0, "list": items}

    def _list(self, tid, pg):
        import time
        cache_key = "list%s%d" % (tid, pg)
        cached = self._cache.get(cache_key)
        if cached and time.time() - cached[0] < 180:
            return cached[1]
        result = self._list_uncached(tid, pg)
        if result.get("list"):
            self._cache[cache_key] = (time.time(), result)
            try:
                import threading
                pics = [i.get("vod_pic") for i in result["list"][:30] if i.get("vod_pic")]
                def _prefetch():
                    for pic in pics:
                        try:
                            self._fetch(pic)
                        except Exception:
                            pass
                threading.Thread(target=_prefetch, daemon=True).start()
            except Exception:
                pass
        return result

    def _list_uncached(self, tid, pg):
        if str(tid).startswith("tag:"):
            try:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=6) as pool:
                    pages = list(pool.map(lambda p: self._blocks(p, "girls", str(tid)[4:]), range(pg, pg + 2)))
            except Exception:
                pages = []
                for p in range(pg, pg + 2):
                    try:
                        pages.append(self._blocks(p, "girls", str(tid)[4:]))
                    except Exception:
                        break
            models = []
            seen_ids = set()
            for blocks in pages:
              for block in blocks:
                for m in block.get("models") or []:
                    if m.get("id") not in seen_ids:
                        seen_ids.add(m.get("id"))
                        models.append(m)
            models.sort(key=lambda m: m.get("viewersCount") or 0, reverse=True)
            items = []
            for m in models:
                item = self._item(m)
                if item:
                    items.append(item)
            return {"page": pg, "pagecount": pg + 2, "limit": len(items), "total": 0, "list": items}
        if tid in self._COUNTRIES or tid == "rate812":
            models = []
            seen_ids = set()
            try:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=6) as pool:
                    pages = list(pool.map(lambda p: self._blocks(p, "girls"), range(1, 7)))
            except Exception:
                pages = []
                for page in range(1, 7):
                    try:
                        pages.append(self._blocks(page, "girls"))
                    except Exception:
                        break
            for blocks in pages:
                for block in blocks:
                    for m in block.get("models") or []:
                        ok = (8 <= (m.get("privateRate") or 0) <= 12) if tid == "rate812" else (m.get("country") in self._COUNTRIES[tid])
                        if ok and m.get("id") not in seen_ids:
                            seen_ids.add(m.get("id"))
                            models.append(m)
            models.sort(key=lambda m: m.get("viewersCount") or 0, reverse=True)
            items = []
            for m in models:
                item = self._item(m)
                if item:
                    items.append(item)
            return {"page": pg, "pagecount": pg, "limit": len(items), "total": 0, "list": items}
        tag_name = str(tid).split("/")[0] or "girls"
        try:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=6) as pool:
                pages = list(pool.map(lambda p: self._blocks(p, tag_name), range(pg, pg + 2)))
        except Exception:
            pages = []
            for p in range(pg, pg + 2):
                try:
                    pages.append(self._blocks(p, tag_name))
                except Exception:
                    break
        models = []
        for blocks in pages:
            for block in blocks:
                if block.get("url") == tid:
                    models.extend(block.get("models") or [])
                    break
        models.sort(key=lambda m: m.get("viewersCount") or 0, reverse=True)
        items = []
        seen = set()
        for m in models:
            if m.get("id") in seen:
                continue
            seen.add(m.get("id"))
            item = self._item(m)
            if item:
                items.append(item)
        return {
            "page": pg,
            "pagecount": pg + 1 if len(models) >= 60 else pg,
            "limit": len(items),
            "total": 0,
            "list": items,
        }

    def homeContent(self, filter=False, *args, **kwargs):
        classes = [{"type_id": tid, "type_name": name} for tid, name in self._CATS]
        return {"class": classes, "list": []}

    def homeVideoContent(self, *args, **kwargs):
        return {"list": []}

    def categoryContent(self, tid, pg=1, filter=False, extend=None, *args, **kwargs):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        return self._list(str(tid) or "girls/popular", pg)

    def _proxy_url(self, stream, quality="480p"):
        try:
            proxy = self.getProxyUrl()
        except Exception:
            proxy = ""
        if not proxy:
            proxy = "http://127.0.0.1:9978/proxy?do=py"
        sep = "&" if "?" in proxy else "?"
        return proxy + sep + "type=m3u8&stream=" + urllib.parse.quote(stream, safe="") + "&quality=" + quality + "&ext=.m3u8"

    def detailContent(self, ids, *args, **kwargs):
        if isinstance(ids, str):
            ids = [ids]
        raw = str(ids[0]) if ids else ""
        stream, _, username = raw.partition("|")
        if not stream:
            return {"list": []}
        vod = {
            "vod_id": raw,
            "vod_name": username or stream,
            "vod_pic": "",
            "vod_remarks": "直播",
            "vod_content": "用🪜网络播放比较稳定，碰到个别播不了，一般是刚下播或转私密房，换一个就行了。",
            "vod_play_from": "原画$$$480p$$$240p",
            "vod_play_url": "直播$" + self._proxy_url(stream, "source") + "$$$直播$" + self._proxy_url(stream, "480p") + "$$$直播$" + self._proxy_url(stream, "240p"),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick=False, pg=1, *args, **kwargs):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        result = self._list("girls/popular", pg)
        key_low = (key or "").lower()
        if key_low:
            result["list"] = [i for i in result["list"] if key_low in i["vod_name"].lower()]
            result["limit"] = len(result["list"])
        return result

    def playerContent(self, flag, id, vipFlags=None, *args, **kwargs):
        return {
            "parse": 0,
            "playUrl": "",
            "url": id,
            "header": {
                "User-Agent": self._UA,
                "Referer": self._base + "/",
            },
        }

    def _decode_token(self, token, key, reverse):
        try:
            enc = token[::-1] if reverse else token
            enc += "=" * ((4 - len(enc) % 4) % 4)
            data = base64.b64decode(enc)
            kh = hashlib.sha256(key.encode("utf-8")).digest()
            return bytes(b ^ kh[i % 32] for i, b in enumerate(data)).decode("utf-8", "ignore")
        except Exception:
            return token

    def _playlist(self, stream, quality="480p"):
        master_url = "https://edge-hls.doppiocdn.com/hls/%s/master/%s_auto.m3u8" % (stream, stream)
        master = self._fetch(master_url).decode("utf-8", "ignore")
        pkey = self._FALLBACK_PKEY
        for m in re.finditer(r"#EXT-X-MOUFLON:PSCH:v2:([^\s,]+)", master):
            if m.group(1) in self._KEY_MAP:
                pkey = m.group(1)
                break
        variant_url = None
        lines = master.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF") and i + 1 < len(lines):
                candidate = lines[i + 1].strip()
                if candidate.startswith("http"):
                    if quality == "source" and "480p" not in candidate and "240p" not in candidate:
                        variant_url = candidate
                        break
                    if quality in candidate:
                        variant_url = candidate
                        break
                    if not variant_url:
                        variant_url = candidate
        if not variant_url:
            raise Exception("no variant")
        sep = "&" if "?" in variant_url else "?"
        if "pkey=" not in variant_url:
            variant_url = variant_url + sep + "psch=v2&pkey=" + pkey
        text = self._fetch(variant_url).decode("utf-8", "ignore")
        key = self._KEY_MAP.get(pkey, "")
        out = []
        src_lines = text.splitlines()
        i = 0
        while i < len(src_lines):
            line = src_lines[i]
            if line.startswith("#EXT-X-MOUFLON:URI:"):
                uri = line.split(":", 2)[2]
                match = re.search(r"_([A-Za-z0-9+/=]{10,})", uri)
                if match and key:
                    token = match.group(1)
                    uri = uri.replace(token, self._decode_token(token, key, True))
                out.append(uri)
                i += 2
                continue
            if line.startswith("#EXT-X-MOUFLON:FILE:"):
                enc = line.split(":", 2)[2]
                real = self._decode_token(enc, key, False) if key else enc
                if not real.startswith("http"):
                    real = urllib.parse.urljoin(variant_url, real)
                out.append(real)
                i += 2
                continue
            if line.startswith("#EXT-X-MOUFLON"):
                i += 1
                continue
            out.append(line)
            i += 1
        return "\n".join(out) + "\n"

    def localProxy(self, params=None, *args, **kwargs):
        if isinstance(params, str):
            params = dict(urllib.parse.parse_qsl(params))
        try:
            return self._local_proxy(params)
        except Exception:
            return [404, "text/plain", b"", {}]

    def _local_proxy(self, params):
            try:
                ptype = params.get("type") or ""
            except Exception:
                ptype = ""
            if ptype == "m3u8":
                stream = params.get("stream") or ""
                if not stream:
                    return [404, "text/plain", b"", {}]
                try:
                    text = self._playlist(stream, params.get("quality") or "480p")
                except Exception:
                    return [404, "text/plain", b"", {}]
                if not text:
                    return [404, "text/plain", b"", {}]
                return [200, "application/vnd.apple.mpegurl", text.encode("utf-8"), {}]
            if ptype == "pic":
                path = params.get("path") or ""
                if not path:
                    return [404, "text/plain", b"", {}]
                for base in self._BASES:
                    try:
                        data = self._fetch(base + path, base + "/")
                        if data[:3] == b"\xff\xd8\xff" or data[:4] == b"\x89PNG" or data[:4] == b"RIFF":
                            return [200, "image/jpeg", data, {}]
                    except Exception:
                        continue
                return [404, "text/plain", b"", {}]
            return [404, "text/plain", b"", {}]
