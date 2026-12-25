# -*- coding: utf-8 -*-
# 51短剧 TVBox/FongMi Python Spider
# 站点: https://blue.xdrgcewe.cc  (Nuxt SPA)
# 播放路径: /play/{video_id}/{ep}/  页内 m3u8?auth_key=...

import re
import sys
import json
import base64
import urllib.parse
import urllib.request
import http.cookiejar
import ssl

sys.path.append("..")
from base.spider import Spider


class Spider(Spider):
    host = "https://blue.xdrgcewe.cc"
    UA = (
        "Mozilla/5.0 (Linux; Android 13; Mobile) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Mobile Safari/537.36"
    )
    categories = [
        {"type_name": "首页推荐", "type_id": "home"},
        {"type_name": "排行榜", "type_id": "rank"},
        {"type_name": "剧场", "type_id": "theater"},
        {"type_name": "最新", "type_id": "new"},
    ]

    def init(self, extend=""):
        self.host = "https://blue.xdrgcewe.cc"
        ext = (extend or "").strip()
        if ext.startswith("http"):
            self.host = ext.rstrip("/")
        elif ext.startswith("{"):
            try:
                cfg = json.loads(ext)
                if cfg.get("host"):
                    self.host = str(cfg["host"]).rstrip("/")
            except Exception:
                pass
        self.headers = {
            "User-Agent": self.UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": self.host + "/",
        }
        self._ssl_ctx = ssl.create_default_context()
        self._ssl_ctx.check_hostname = False
        self._ssl_ctx.verify_mode = ssl.CERT_NONE
        self._cj = http.cookiejar.CookieJar()

    def getName(self):
        return "51短剧"

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(?:m3u8|mp4|flv)(?:$|[?#])", str(url or ""), re.I))

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return

    def destroy(self):
        return

    def homeContent(self, filter):
        html = self._get("/")
        videos = self._merge_list(html)
        return {
            "class": list(self.categories),
            "filters": {},
            "list": videos[:30],
        }

    def homeVideoContent(self):
        html = self._get("/")
        return {"list": self._merge_list(html)[:30]}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg) if pg else 1
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "home")
        if tid == "home":
            path = "/"
        elif tid == "rank" or tid == "new":
            path = "/rank/"
        elif tid == "theater":
            path = "/new-theater-category/"
        else:
            path = "/new-theater-category/%s/" % tid
            if page > 1:
                path = "/new-theater-category/%s/page/%s" % (tid, page)
        html = self._get(path)
        videos = self._merge_list(html)
        pagecount = page + 1 if videos else page
        return {
            "list": videos,
            "page": page,
            "pagecount": pagecount,
            "limit": len(videos) or 24,
            "total": pagecount * 24,
        }

    def searchContent(self, key, quick, pg="1"):
        kw = urllib.parse.quote(str(key or "").strip())
        html = self._get("/search?wd=%s" % kw)
        videos = self._merge_list(html)
        return {
            "list": videos,
            "page": 1,
            "pagecount": 1,
            "limit": len(videos) or 24,
            "total": len(videos),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        raw = str(ids[0]).strip()
        m = re.search(r"/play/(\d+)/", raw)
        if m:
            vid = m.group(1)
        else:
            m2 = re.search(r"(\d+)", raw)
            vid = m2.group(1) if m2 else raw
        html = self._get("/play/%s/1/" % vid)
        if not html:
            return {"list": []}
        meta = self._parse_detail_meta(html, vid)
        ep_count = meta["episodes"]
        if ep_count <= 1:
            nums = [int(x) for x in re.findall(r"/play/%s/(\d+)/" % re.escape(vid), html)]
            if nums:
                ep_count = max(max(nums), ep_count)
            em = re.search(r'"episodes"\s*:\s*(\d+)', html)
            if em:
                try:
                    ep_count = max(ep_count, int(em.group(1)))
                except Exception:
                    pass
        if ep_count < 1:
            ep_count = 1
        episodes = []
        for i in range(1, ep_count + 1):
            episodes.append("第%d集$%s/%d" % (i, vid, i))
        vod = {
            "vod_id": vid,
            "vod_name": meta["vod_name"],
            "vod_pic": meta["vod_pic"],
            "vod_content": meta["vod_content"] or meta["vod_name"],
            "vod_play_from": "51短剧",
            "vod_play_url": "#".join(episodes),
            "vod_remarks": "全%d集" % ep_count,
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        val = str(id or "").strip()
        if "$" in val:
            val = val.split("$")[-1].strip()
        if self.isVideoFormat(val) and val.startswith("http"):
            return {
                "parse": 0,
                "url": val,
                "header": self._play_headers(),
            }
        vid, ep = "", "1"
        m = re.search(r"(?:/play/)?(\d+)/(\d+)", val)
        if m:
            vid, ep = m.group(1), m.group(2)
        else:
            m2 = re.search(r"(\d+)", val)
            if m2:
                vid = m2.group(1)
        if not vid:
            return {"parse": 0, "url": "", "msg": "invalid id"}
        page = "/play/%s/%s/" % (vid, ep)
        html = self._get(page)
        m3u8 = self._extract_m3u8(html)
        if m3u8:
            return {
                "parse": 0,
                "url": m3u8,
                "header": self._play_headers(),
            }
        return {
            "parse": 1,
            "url": self._full_url(page),
            "header": self._play_headers(),
        }

    def localProxy(self, param):
        return None

    # -------------------- helpers --------------------
    def _play_headers(self):
        return {
            "User-Agent": self.UA,
            "Referer": self.host + "/",
            "Origin": self.host,
            "Accept": "*/*",
        }

    def _raw_get(self, url, timeout=25):
        try:
            opener = urllib.request.build_opener(
                urllib.request.HTTPCookieProcessor(self._cj),
                urllib.request.HTTPSHandler(context=self._ssl_ctx),
            )
            req = urllib.request.Request(url, headers=self.headers)
            with opener.open(req, timeout=timeout) as resp:
                data = resp.read()
                enc = resp.headers.get_content_charset() or "utf-8"
                return data.decode(enc, errors="ignore")
        except Exception:
            return ""

    def _get(self, path_or_url, timeout=25):
        if path_or_url.startswith("http"):
            url = path_or_url
        else:
            url = self.host.rstrip("/") + (
                path_or_url if path_or_url.startswith("/") else "/" + path_or_url
            )
        try:
            if hasattr(self, "fetch"):
                rsp = self.fetch(url, headers=self.headers)
                if rsp is not None:
                    if isinstance(rsp, str) and len(rsp) > 100:
                        return rsp
                    if hasattr(rsp, "text") and rsp.text and len(rsp.text) > 100:
                        return rsp.text
                    if hasattr(rsp, "content"):
                        return rsp.content.decode("utf-8", errors="ignore")
        except Exception:
            pass
        return self._raw_get(url, timeout=timeout)

    def _full_url(self, u):
        if not u:
            return ""
        u = u.strip().replace("\\u002F", "/").replace("\\/", "/")
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        return self.host.rstrip("/") + (u if u.startswith("/") else "/" + u)

    def _decode_img_path(self, src):
        if not src:
            return ""
        src = src.strip()
        if src.startswith("http"):
            return src
        m = re.search(r"/_img/([A-Za-z0-9_\-+/=]+)", src)
        if m:
            b64 = m.group(1).replace("-", "+").replace("_", "/")
            pad = "=" * (-len(b64) % 4)
            try:
                real = base64.b64decode(b64 + pad).decode("utf-8", "ignore")
                if real.startswith("http"):
                    return real
            except Exception:
                pass
        return self._full_url(src)

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for m in re.finditer(
            r'href="(/play/(\d+)/(\d+)/)"[^>]*>[\s\S]{0,1200}?alt="([^"]*)"',
            html,
        ):
            vid = m.group(2)
            title = m.group(4).strip()
            if vid in seen or not title or title == "广告":
                continue
            block = m.group(0)
            pic = ""
            pm = re.search(r'(?:data-src|src)="(https?://[^"]+|/_img/[^"]+)"', block)
            if pm:
                pic = self._decode_img_path(pm.group(1))
            remark = ""
            rm = re.search(r"(\d+(?:\.\d+)?[Ww万]?播放|全\d+集|共\d+集|\d+集)", block)
            if rm:
                remark = rm.group(1)
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remark,
            })
        if not items:
            for m in re.finditer(r"/play/(\d+)/(\d+)/", html):
                vid = m.group(1)
                if vid in seen:
                    continue
                seen.add(vid)
                items.append({
                    "vod_id": vid,
                    "vod_name": "短剧%s" % vid,
                    "vod_pic": "",
                    "vod_remarks": "",
                })
        return items

    def _parse_nuxt_videos(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for m in re.finditer(
            r'(\d{4,}),"([^"]{1,80})","[^"]*","(https:(?:\\u002F|/)[^"]+)",(\d+)',
            html,
        ):
            vid, title, cover, eps = m.group(1), m.group(2), m.group(3), m.group(4)
            if vid in seen:
                continue
            cover = cover.replace("\\u002F", "/").replace("\\/", "/")
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": cover,
                "vod_remarks": ("全%s集" % eps) if eps else "",
            })
        return items

    def _merge_list(self, html):
        a = self._parse_cards(html)
        b = self._parse_nuxt_videos(html)
        if not a:
            return b
        if not b:
            return a
        seen = set([x["vod_id"] for x in a])
        for x in b:
            if x["vod_id"] not in seen:
                a.append(x)
                seen.add(x["vod_id"])
        return a

    def _parse_detail_meta(self, html, vid):
        info = {
            "vod_name": "",
            "vod_content": "",
            "vod_pic": "",
            "episodes": 1,
        }
        if not html:
            return info
        for m in re.finditer(
            r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>([\s\S]*?)</script>',
            html,
            re.I,
        ):
            try:
                data = json.loads(m.group(1))
            except Exception:
                continue
            if isinstance(data, dict) and data.get("@type") == "VideoObject":
                name = data.get("name") or ""
                name = re.sub(r"第\d+集\s*$", "", name).strip()
                info["vod_name"] = name or info["vod_name"]
                info["vod_content"] = data.get("description") or info["vod_content"]
                thumb = data.get("thumbnailUrl") or ""
                if thumb and "social-default" not in thumb:
                    info["vod_pic"] = thumb
                try:
                    info["episodes"] = int(data.get("numEpisodes") or 1)
                except Exception:
                    pass
        if not info["vod_name"]:
            tm = re.search(r"<title>([^<]+)</title>", html, re.I)
            if tm:
                t = tm.group(1).split("-")[0].strip()
                t = re.sub(r"第\d+集\s*$", "", t).strip()
                info["vod_name"] = t
        if not info["vod_pic"]:
            pm = re.search(
                r'(https://pic\.[^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)',
                html,
                re.I,
            )
            if pm:
                info["vod_pic"] = pm.group(1)
        if not info["vod_name"]:
            info["vod_name"] = "短剧%s" % vid
        if info["episodes"] < 1:
            info["episodes"] = 1
        return info

    def _extract_m3u8(self, html):
        if not html:
            return ""
        ms = re.findall(r'(https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*)', html)
        for u in ms:
            if "auth_key=" in u or "hls." in u:
                return u.replace("&amp;", "&")
        if ms:
            return ms[0].replace("&amp;", "&")
        return ""
