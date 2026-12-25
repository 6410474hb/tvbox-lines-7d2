# ASMR月亮 FongMi 爬虫 v1.0.0（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import gzip as gzip_lib
import html as html_lib
import json
import re
import time
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://asmrmoon.com")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_DEFAULT_COVER = ("https://"+"asmrmoon.com/img/cover.jpeg")
_AUDIO_EXT = (".mp3", ".m4a", ".wav", ".flac", ".ogg", ".opus", ".m3u8")
_IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")

_TYPES = (
    ("中文音声", "中文音声"),
    ("日韩音声", "日韩音声"),
    ("English", "English")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _natural_key(name):
    parts = re.split(r"(\d+)", str(name or ""))
    key = []
    for part in parts:
        if part.isdigit():
            key.append((1, int(part), ""))
        else:
            key.append((0, 0, part))
    return key


def _extract_adts(data):
    d = bytes(data or b"")
    audio_pid = -1
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
    i = 0
    while i + 188 <= len(d) and audio_pid < 0:
        if d[i] != 0x47:
            break
        pid = ((d[i + 1] & 0x1F) << 8) | d[i + 2]
        pusi = (d[i + 1] & 0x40) != 0
        afc = (d[i + 3] >> 4) & 0x3
        if afc == 0:
            i += 188
            continue
        off = i + 4
        if afc in (2, 3):
            off += 1 + d[off]
        if pid not in (0, 17) and pusi and afc != 2:
            p = off + 1 + d[off]
            if p + 12 <= i + 188 and d[p] == 0x02:
                section_length = ((d[p + 1] & 0x0F) << 8) | d[p + 2]
                prog_info_len = ((d[p + 10] & 0x0F) << 8) | d[p + 11]
                q = p + 12 + prog_info_len
                end = min(p + 3 + section_length - 4, i + 188)
                while q + 5 <= end:
                    st = d[q]
                    epid = ((d[q + 1] & 0x1F) << 8) | d[q + 2]
                    es_info_len = ((d[q + 3] & 0x0F) << 8) | d[q + 4]
                    if st == 0x0F:
                        audio_pid = epid
                        break
                    q += 5 + es_info_len
        i += 188
    if audio_pid < 0:
        return b""
    chunks = []
    pes_open = False
    pes_remaining = 0
    i = 0
    while i + 188 <= len(d):
        if d[i] != 0x47:
            break
        pid = ((d[i + 1] & 0x1F) << 8) | d[i + 2]
        if pid == audio_pid:
            pusi = (d[i + 1] & 0x40) != 0
            afc = (d[i + 3] >> 4) & 0x3
            if afc not in (0, 2):
                off = i + 4
                if afc == 3:
                    off += 1 + d[off]
                if pusi:
                    pes_open = False
                    pes_remaining = 0
                    if off + 9 <= i + 188 and d[off] == 0x00 and d[off + 1] == 0x00 and d[off + 2] == 0x01:
                        sid = d[off + 3]
                        if 0xC0 <= sid <= 0xDF:
                            pes_len = (d[off + 4] << 8) | d[off + 5]
                            header_data_len = d[off + 8]
                            skip = 9 + header_data_len
                            if off + skip <= i + 188:
                                pes_open = True
                                pes_remaining = pes_len - 3 - header_data_len if pes_len > 0 else 10 ** 9
                                avail = min(i + 188 - (off + skip), pes_remaining)
                                if avail > 0:
                                    chunks.append(d[off + skip:off + skip + avail])
                                    pes_remaining -= avail
                elif pes_open and pes_remaining > 0:
                    avail = min(i + 188 - off, pes_remaining)
                    if avail > 0:
                        chunks.append(d[off:off + avail])
                        pes_remaining -= avail
        i += 188
    out = b"".join(chunks)
    if not out:
        return b""
    start = -1
    k = 0
    while k + 7 <= len(out):
        if out[k] != 0xFF or (out[k + 1] & 0xF6) != 0xF0:
            k += 1
            continue
        sr_idx = (out[k + 2] >> 2) & 0x0F
        if sr_idx >= 13:
            k += 1
            continue
        frame_len = ((out[k + 3] & 0x03) << 11) | (out[k + 4] << 3) | ((out[k + 5] >> 5) & 0x07)
        if frame_len <= 7:
            k += 1
            continue
        nx = k + frame_len
        if nx + 1 < len(out) and out[nx] == 0xFF and (out[nx + 1] & 0xF6) == 0xF0:
            start = k
            break
        if nx >= len(out):
            start = k
            break
        k += 1
    if start < 0:
        return b""
    return out[start:]


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群：@tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群：@tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
            if host:
                host = host.rstrip("/")
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
        if isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return self._ext_of(path) in _AUDIO_EXT

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _maybe_gunzip(self, raw):
        if len(raw) >= 2 and raw[0] == 0x1F and raw[1] == 0x8B:
            try:
                return gzip_lib.decompress(raw)
            except Exception:
                return raw
        return raw

    def _remaining_ms(self, deadline):
        left = int((deadline - time.monotonic()) * 0X3E8)
        if left < 500:
            left = 500
        return min(_TIMEOUT_MS, left)

    def _req(self, url, options):
        return self.net.req(url, options)

    def _alist(self, path, body, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "POST",
            "postType": "json",
            "headers": {
                ('U'+'ser-Agent'): self._ua,
                ('C'+'ontent-Type'): ('applica'+'tion/json'),
                "Accept": ("app"+"lication/json"),
                ('Accept-E'+'ncoding'): ("gzip,"+" deflate")
            },
            "data": body,
            "timeout": timeout,
            ("call"+"Timeout"): timeout,
            "redirect": 0,
            "buffer": 3
        }
        resp = self._req(self.siteUrl + path, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if code < 200 or code >= 300:
            raise RuntimeError("站方接口 HTTP %s" % code)
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            raise RuntimeError("站方接口返回非 JSON")
        if payload.get("code") != 200:
            raise RuntimeError("站方接口错误: %s" % str(payload.get("message") or payload.get("code")))
        return payload.get("data") or {}

    def _fetch_bytes(self, url, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "GET",
            "headers": {
                ("User-A"+"gent"): self._ua,
                "Accept": "*/*",
                ("Accept"+"-Encoding"): ("gz"+"ip, deflate")
            },
            "timeout": timeout,
            ("callT"+"imeout"): timeout,
            "redirect": 1,
            "buffer": 3
        }
        resp = self._req(url, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if code < 200 or code >= 300:
            raise RuntimeError("拉取失败 HTTP %s" % code)
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        return self._maybe_gunzip(raw)

    def _list_dir(self, path, page, per_page, deadline):
        return self._alist(("/api"+"/fs/list"), {"path": path, "page": page, "per_page": per_page}, deadline)

    def _list_all(self, path, deadline, acc):
        out = []
        page = 1
        pages = 1
        while page <= pages and page <= 20:
            if acc["calls"] >= 160:
                break
            if time.monotonic() > deadline:
                break
            acc["calls"] += 1
            data = self._list_dir(path, page, 200, deadline)
            content = data.get("content") or []
            out.extend(content)
            pages = self._to_int(data.get(('p'+'ages_total')), 1)
            if not content:
                break
            page += 1
        return out

    def _ext_of(self, name):
        lower = str(name or "").lower()
        idx = lower.rfind(".")
        return lower[idx:] if idx >= 0 else ""

    def _collect_audio(self, path, prefix, depth, acc, deadline):
        if depth > 4 or len(acc["files"]) >= 800 or acc["dirs"] >= 120 or acc["calls"] >= 160:
            return
        if time.monotonic() > deadline:
            return
        acc["dirs"] += 1
        items = self._list_all(path, deadline, acc)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        subdirs = []
        for item in items:
            if len(acc["files"]) >= 800:
                return
            name = str(item.get("name") or "")
            if not name:
                continue
            child_path = path + "/" + name
            if item.get("is_dir"):
                subdirs.append((child_path, name))
            else:
                ext = self._ext_of(name)
                if ext in _AUDIO_EXT:
                    display = name[:len(name) - len(ext)] if ext else name
                    label = (prefix + " / " + display) if prefix else display
                    acc["files"].append({"name": label, "path": child_path})
                elif ext in _IMAGE_EXT and not acc[("cover_"+"path")]:
                    acc[("cove"+"r_path")] = child_path
        for child_path, name in subdirs:
            next_prefix = (prefix + " / " + name) if prefix else name
            self._collect_audio(child_path, next_prefix, depth + 1, acc, deadline)
            if len(acc["files"]) >= 800 or acc["dirs"] >= 120 or acc["calls"] >= 160:
                return

    def _card(self, cat, author):
        return {
            "vod_id": "/" + cat + "/" + author,
            "vod_name": author,
            "vod_pic": _DEFAULT_COVER,
            ('vo'+'d_remarks'): format_remarks(_BRAND, cat),
            "style": {"type": "rect", "ratio": 1.0}
        }

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({"type_id": type_id, ('type_nam'+'e'): type_name})
        return {"class": classes}

    def homeVideoContent(self):
        deadline = time.monotonic() + 11.0
        data = self._list_dir("/" + _TYPES[0][0], 1, 30, deadline)
        cards = []
        for item in data.get("content") or []:
            if item.get("is_dir"):
                cards.append(self._card(_TYPES[0][0], str(item.get("name") or "")))
        if not cards:
            raise RuntimeError("首页解析失败: 未取得卡片")
        return {"list": cards[:20]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        cat = str(tid or "")
        known = False
        for type_id, type_name in _TYPES:
            if type_id == cat:
                known = True
        if not known:
            raise RuntimeError("未知分类: " + cat)
        deadline = time.monotonic() + 11.0
        data = self._list_dir("/" + cat, pg, 30, deadline)
        total = self._to_int(data.get("total"), 0)
        pages = self._to_int(data.get(("pages_t"+"otal")), 1)
        cards = []
        for item in data.get("content") or []:
            if item.get("is_dir"):
                cards.append(self._card(cat, str(item.get("name") or "")))
        if not cards and pg <= 1 and total > 0:
            raise RuntimeError("分类解析失败: 有数据但零卡片")
        if total <= 0:
            return {"list": [], "page": pg, ('p'+'agecount'): 1, "limit": 30, "total": 0}
        return {"list": cards, "page": pg, ('p'+'agecount'): pages, "limit": 30, "total": total}

    def searchContent(self, key, quick, pg=1):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": pg, ('pagecou'+'nt'): 1, "limit": 50, "total": 0}
        deadline = time.monotonic() + 11.0
        data = self._alist(("/ap"+"i/fs/search"), {
            "parent": "/",
            "keywords": keyword,
            "scope": 0,
            "page": pg,
            "per_page": 50
        }, deadline)
        content = data.get("content") or []
        seen = {}
        cards = []
        for item in content:
            parent = str(item.get("parent") or "")
            segs = [s for s in parent.split("/") if s]
            cat = ""
            author = ""
            if item.get("is_dir"):
                if len(segs) == 1:
                    cat = segs[0]
                    author = str(item.get("name") or "")
                elif len(segs) >= 2:
                    cat = segs[0]
                    author = segs[1]
            elif len(segs) >= 2:
                cat = segs[0]
                author = segs[1]
            known = False
            for type_id, type_name in _TYPES:
                if type_id == cat:
                    known = True
            if not known or not author:
                continue
            dedupe_key = cat + "/" + author
            if dedupe_key in seen:
                continue
            seen[dedupe_key] = True
            cards.append(self._card(cat, author))
        pagecount = pg + 1 if len(content) >= 50 else pg
        site_total = self._to_int(data.get("total"), 0)
        total = site_total if site_total > 0 else len(cards)
        return {"list": cards, "page": pg, ('pagecoun'+'t'): pagecount, "limit": 50, "total": total}

    def _parse_author_path(self, video_id):
        raw = str(video_id or "")
        parts = [s for s in raw.split("/") if s]
        if len(parts) != 2:
            return None
        for type_id, type_name in _TYPES:
            if type_id == parts[0]:
                return parts[0], parts[1]
        return None

    def _content_text(self, cat, first_name):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            "━" * 28
        ]
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        body_parts = [cat]
        if first_name:
            body_parts.append(first_name)
        lines.append(" · ".join(body_parts))
        return "\n".join(lines)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        msgs = []
        deadline = time.monotonic() + 11.0
        for video_id in ids:
            response = self._detail(video_id, deadline)
            if response.get("list"):
                merged.extend(response["list"])
            elif response.get("msg"):
                msgs.append(str(response["msg"]))
        if not merged:
            return {"list": [], "msg": msgs[0] if msgs else "详情解析失败"}
        result = {"list": merged}
        if msgs:
            result["msg"] = "；".join(msgs)
        return result

    def _detail(self, video_id, deadline=None):
        parsed = self._parse_author_path(video_id)
        if not parsed:
            return {"list": [], "msg": "无效的内容 ID"}
        cat, author = parsed
        if deadline is None:
            deadline = time.monotonic() + 11.0
        acc = {"files": [], ("cover"+"_path"): "", "dirs": 0, "calls": 0}
        try:
            self._collect_audio("/" + cat + "/" + author, "", 0, acc, deadline)
        except Exception as err:
            if ("obje"+"ct not found") in str(err) or ("not fo"+"und") in str(err):
                return {"list": [], "msg": "未找到该影片"}
            return {"list": [], "msg": "详情请求失败: " + str(err)}
        if not acc["files"]:
            return {"list": [], "msg": "未找到该影片"}
        files = sorted(acc["files"], key=lambda f: _natural_key(f["name"]))
        cover = _DEFAULT_COVER
        if acc[("cover_"+"path")]:
            try:
                got = self._alist(("/a"+"pi/fs/get"), {"path": acc[("cover"+"_path")]}, deadline)
                raw_url = str(got.get("raw_url") or "")
                if raw_url.startswith("http"):
                    cover = raw_url
            except Exception:
                cover = _DEFAULT_COVER
        episodes = []
        for item in files:
            safe_path = item["path"].replace("$", "%24").replace("#", "%23")
            episodes.append(self._clean_ep_name(item["name"]) + "$" + safe_path)
        vod = {
            "vod_id": "/" + cat + "/" + author,
            "vod_name": author,
            "vod_pic": cover,
            ("vod_"+"remarks"): format_remarks(_BRAND, cat),
            "vod_year": "",
            "vod_area": "",
            ('v'+'od_actor'): self.brandActor,
            ("vod_di"+"rector"): self.brandDirector,
            ("vod_"+"content"): self._content_text(cat, self._clean_ep_name(files[0]["name"])),
            ('vo'+'d_play_from'): _LINE_MAIN,
            ('vod_play'+'_url'): "#".join(episodes),
            "style": {"type": "rect", "ratio": 1.0}
        }
        return {"list": [vod]}

    def _validate_file_path(self, raw):
        raw = urllib.parse.unquote(str(raw or ""))
        parts = [s for s in raw.split("/") if s]
        if len(parts) < 3:
            return ""
        for seg in parts:
            if seg in (".", ".."):
                return ""
        known = False
        for type_id, type_name in _TYPES:
            if type_id == parts[0]:
                known = True
        if not known:
            return ""
        path = "/" + "/".join(parts)
        if self._ext_of(path) not in _AUDIO_EXT:
            return ""
        return path

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        path = self._validate_file_path(str(id or "").strip())
        if not path:
            return {"parse": 0, "msg": "无效的播放标识"}
        if self._ext_of(path) == ".m3u8":
            play_url = self.proxyUrl({"type": "hls", "path": path})
            if not play_url:
                return {"parse": 0, "msg": "本地代理不可用，无法下发清单"}
            separator = "&" if "?" in play_url else "?"
            play_url = play_url + separator + ("format="+".m3u8")
            return {"parse": 0, "url": play_url, "header": {('U'+'ser-Agent'): self._ua}}
        deadline = time.monotonic() + 11.0
        try:
            got = self._alist(('/'+'api/fs/get'), {"path": path}, deadline)
        except Exception as err:
            return {"parse": 0, "msg": "取链失败: " + str(err)}
        url = str(got.get("raw_url") or "")
        if not url.startswith("http"):
            return {"parse": 0, "msg": "音频地址获取失败，站方可能已改版"}
        separator = "&" if "?" in url else "?"
        url = url + separator + "format=" + self._ext_of(path)
        return {"parse": 0, "url": url, "header": {('User-Ag'+'ent'): self._ua}}

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        ptype = str(params.get("type") or "")
        if ptype == "hls":
            return self._proxy_playlist(params)
        if ptype == "seg":
            return self._proxy_segment(params)
        return [404, ("tex"+"t/plain; charset=utf-8"), ('Proxy no'+'t configured'), {}]

    def _proxy_playlist(self, params):
        path = self._validate_file_path(str(params.get("path") or ""))
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if not path or self._ext_of(path) != ".m3u8":
            return [400, ("text/"+"plain; charset=utf-8"), "bad path", {}]
        deadline = time.monotonic() + 11.0
        try:
            got = self._alist(("/api"+"/fs/get"), {"path": path}, deadline)
            raw_url = str(got.get("raw_url") or "")
            if not raw_url.startswith("http"):
                return [502, ("text/p"+"lain; charset=utf-8"), ("no raw"+"_url"), {}]
            body = self._fetch_bytes(raw_url, deadline)
        except Exception as err:
            return [502, ("te"+"xt/plain; charset=utf-8"), ("playl"+"ist fetch failed: ") + str(err), {}]
        text = body.decode("utf-8", "replace")
        if text.startswith("\ufeff"):
            text = text[1:]
        text = text.lstrip()
        if not text.startswith("#EXTM3U"):
            return [502, ("text"+"/plain; charset=utf-8"), ('p'+'laylist fetch failed'), {}]
        out = []
        for line in text.split("\n"):
            if line.startswith("#ASMR-"):
                continue
            if line and not line.startswith("#"):
                seg_url = urllib.parse.urljoin(raw_url, line.strip())
                parsed = urllib.parse.urlparse(seg_url)
                if parsed.scheme != "https" or parsed.hostname != ("cdn.as"+"mrmoon.com"):
                    return [502, ("text"+"/plain; charset=utf-8"), ('ba'+'d segment line'), {}]
                out.append(self.proxyUrl({"type": "seg", "u": seg_url}))
            else:
                out.append(line)
        return [200, ('applicat'+'ion/vnd.apple.mpegurl'), "\n".join(out), {}]

    def _proxy_segment(self, params):
        raw = str(params.get("u") or "")
        parsed = urllib.parse.urlparse(raw)
        if parsed.scheme != "https" or parsed.hostname != ("cdn.asm"+"rmoon.com"):
            return [400, ('t'+'ext/plain; charset=utf-8'), ('b'+'ad seg url'), {}]
        if not parsed.path.startswith("/hls/"):
            return [400, ('text/pl'+'ain; charset=utf-8'), ("bad"+" seg url"), {}]
        deadline = time.monotonic() + 11.0
        try:
            body = self._fetch_bytes(raw, deadline)
        except Exception as err:
            return [502, ('text/pla'+'in; charset=utf-8'), ("seg f"+"etch failed: ") + str(err), {}]
        try:
            adts = _extract_adts(body)
        except Exception:
            return [502, ("text"+"/plain; charset=utf-8"), ("seg pa"+"rse failed"), {}]
        if len(adts) < 100:
            return [502, ("text/p"+"lain; charset=utf-8"), ("no"+" audio track"), {}]
        return [200, ("audio"+"/aac"), adts, {}]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
