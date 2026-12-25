# coding: utf-8
"""91吃瓜 (bird.jvuwfhwe.cc) — evidence-only CatVodSpider Python source."""

import json
import re
from html import unescape
from urllib.parse import quote

from base.spider import Spider as BaseSpider

BASE = "https://bird.jvuwfhwe.cc"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
TIMEOUT_MS = 15000

CLASSES = [
    ("zxcghl", "今日吃瓜"),
    ("dydj", "AI短剧"),
    ("stjx", "ST精选"),
    ("mrds", "每日大赛"),
    ("sstp", "实时监控"),
    ("rsdg", "最高点击"),
    ("lpsd", "深夜撸片"),
    ("hjll", "海角乱伦"),
    ("91th", "91探花"),
    ("crdm", "成人动漫"),
    ("zdtop", "91周榜"),
    ("ydtop", "91月榜"),
    ("bcdg", "必吃大瓜"),
    ("whhl", "网红黑料"),
    ("mxhl", "明星黑料"),
    ("qwys", "社会奇闻"),
    ("xyjj", "校园禁忌"),
    ("fclv", "反差靓女"),
    ("tgqg", "投稿求瓜"),
    ("gcwh", "网黄合集"),
    ("aikj", "明星AI"),
    ("zptp", "自拍偷拍"),
    ("lqzk", "猎奇重口"),
]


class Spider(BaseSpider):
    def init(self, extend=""):
        self.base = BASE
        self.headers = {
            "User-Agent": UA,
            "Referer": self.base + "/",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    def homeContent(self, filter):
        return {
            "class": [{"type_id": tid, "type_name": name} for tid, name in CLASSES],
        }

    def homeVideoContent(self):
        try:
            html = self._get(self.base + "/")
            return {"list": self._parse_cards(html)}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        if pg == "1":
            url = "%s/category/%s/" % (self.base, tid)
        else:
            url = "%s/category/%s/%s/" % (self.base, tid, pg)
        html = self._get(url)
        items = self._parse_cards(html)
        pagecount = self._pagecount_category(html, tid)
        if pagecount < 1:
            pagecount = int(pg) if items else 1
        limit = len(items) if items else 30
        total = pagecount * limit
        return {
            "list": items,
            "page": int(pg),
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
        }

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip()
        if not key:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 30, "total": 0}
        url = "%s/search/%s/" % (self.base, quote(key))
        html = self._get(url)
        items = self._parse_cards(html)
        # 站点搜索页证据仅见第一页列表
        return {
            "list": items,
            "page": 1,
            "pagecount": 1,
            "limit": len(items) if items else 30,
            "total": len(items),
        }

    def detailContent(self, ids):
        out = []
        for raw in ids:
            cid = str(raw).strip().strip("/")
            if cid.startswith("archives/"):
                cid = cid.split("/")[-1]
            html = self._get("%s/archives/%s/" % (self.base, cid))
            title = self._detail_title(html) or cid
            pic = self._detail_pic(html)
            episodes = self._detail_episodes(html)
            if not episodes:
                continue
            play_from = "线路"
            play_url = "#".join(
                "%s$%s|%s" % (name, cid, idx) for idx, name, _url, _ref in episodes
            )
            out.append(
                {
                    "vod_id": cid,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_content": title,
                    "vod_play_from": play_from,
                    "vod_play_url": play_url,
                }
            )
        return {"list": out}

    def playerContent(self, flag, id, vipFlags):
        parts = str(id or "").split("|", 1)
        if len(parts) != 2:
            return {"parse": 0, "url": "", "msg": "无效播放ID"}
        cid, idx_s = parts[0], parts[1]
        try:
            idx = int(idx_s)
        except ValueError:
            return {"parse": 0, "url": "", "msg": "无效集序号"}
        html = self._get("%s/archives/%s/" % (self.base, cid))
        episodes = self._detail_episodes(html)
        if idx < 0 or idx >= len(episodes):
            return {"parse": 0, "url": "", "msg": "集数不存在"}
        _i, _name, embed_url, source_ref = episodes[idx]
        url = ""
        refreshed = self._player_config_urls(cid)
        if refreshed and source_ref and source_ref in refreshed:
            lines = refreshed[source_ref]
            if lines:
                url = lines[0]
        if not url:
            url = embed_url
        if not url:
            return {"parse": 0, "url": "", "msg": "无播放地址"}
        return {
            "parse": 0,
            "url": url,
            "header": {
                "User-Agent": UA,
                "Referer": "%s/archives/%s/" % (self.base, cid),
            },
        }

    # ---- HTTP ----

    def _get(self, url):
        headers = dict(self.headers)
        opts = {"timeout": TIMEOUT_MS, "headers": headers}
        # Prefer net.req (official options form)
        try:
            resp = self.net.req(url, opts)
            if isinstance(resp, dict):
                if resp.get("error"):
                    raise RuntimeError(str(resp["error"]))
                code = int(resp.get("code") or 0)
                if code and not (200 <= code < 300):
                    raise RuntimeError("HTTP %s" % code)
                content = resp.get("content")
                if content is None:
                    return ""
                if isinstance(content, bytes):
                    return content.decode("utf-8", "replace")
                return str(content)
            return str(resp)
        except Exception:
            pass
        # Fallback net.get(url) / net.get(url, headers)
        try:
            return self.net.get(url, headers)
        except TypeError:
            return self.net.get(url)

    def _get_json(self, url, extra_headers=None):
        headers = dict(self.headers)
        if extra_headers:
            headers.update(extra_headers)
        opts = {"timeout": TIMEOUT_MS, "headers": headers}
        try:
            data = self.net.json(url, opts)
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        text = self._get(url) if False else None
        try:
            resp = self.net.req(url, opts)
            if isinstance(resp, dict) and not resp.get("error"):
                content = resp.get("content")
                if isinstance(content, (bytes, bytearray)):
                    content = content.decode("utf-8", "replace")
                return json.loads(content)
        except Exception:
            pass
        if text is None:
            text = self._get(url)
        return json.loads(text)

    # ---- parse ----

    def _parse_cards(self, html):
        items = []
        seen = set()
        for m in re.finditer(
            r'<div class="post-card" id="post-card-(\d+)"\s*>([\s\S]*?)'
            r'<h2 class="post-card-title"[^>]*>([\s\S]*?)</h2>',
            html or "",
        ):
            pid = m.group(1)
            if pid in seen:
                continue
            seen.add(pid)
            body = m.group(2)
            title = unescape(re.sub(r"<[^>]+>", "", m.group(3)))
            title = re.sub(r"\s+热搜 HOT\s*$", "", title)
            title = re.sub(r"\s+", " ", title).strip()
            pic = self._pic_url(self._first_cover(body))
            items.append(
                {
                    "vod_id": pid,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": "",
                }
            )
        return items

    def _norm_url(self, u):
        if not u:
            return ""
        u = unescape(u).strip().replace("\\/", "/")
        if u.startswith("//"):
            u = "https:" + u
        return u

    def _first_cover(self, html):
        """Evidence: covers are in loadBannerDirect("https:\\/\\/pic.biacea.cn/...") on cards;
        detail pages embed the same CDN URLs in body. Skip theme default og:image."""
        html = html or ""
        m = re.search(
            r'loadBannerDirect\(\s*"(https?:\\?/\\?/[^"]+)"',
            html,
            re.I,
        )
        if m:
            return self._norm_url(m.group(1))
        # content CDN first (real covers), not theme static under /usr/themes/
        for m in re.finditer(
            r'(https?:\\?/\\?/[^\s"\'<>]+?\.(?:jpg|jpeg|png|webp))',
            html,
            re.I,
        ):
            u = self._norm_url(m.group(1))
            if not u:
                continue
            if "/usr/themes/" in u or "91cg4.jpg" in u:
                continue
            if "pic.biacea.cn" in u or "/upload" in u:
                return u
        return ""

    def _pagecount_category(self, html, tid):
        nums = [int(x) for x in re.findall(r"/category/%s/(\d+)/" % re.escape(tid), html or "")]
        return max(nums) if nums else 0

    def _detail_title(self, html):
        m = re.search(r"<title>([^<]+)</title>", html or "", re.I)
        if not m:
            return ""
        t = unescape(m.group(1))
        t = re.sub(r"\s*-\s*91吃瓜网\s*$", "", t).strip()
        return t

    def _detail_pic(self, html):
        # Prefer real upload CDN; og:image on this site is often theme default 91cg4.jpg
        pic = self._first_cover(html or "")
        if pic:
            return self._pic_url(pic)
        m = re.search(r'property="og:image"\s+content="([^"]+)"', html or "", re.I)
        if not m:
            m = re.search(r'content="([^"]+)"\s+property="og:image"', html or "", re.I)
        if not m:
            return ""
        u = self._norm_url(m.group(1))
        if "/usr/themes/" in u or "91cg4.jpg" in u:
            return ""
        return self._pic_url(u)

    def _pic_url(self, url):
        """Route cover through App local proxy so image requests carry site Referer.
        Official: self.proxyUrl(params) + proxy(params) -> [status, mime, body, headers]."""
        url = self._norm_url(url)
        if not url:
            return ""
        try:
            if hasattr(self, "proxyUrl") and callable(getattr(self, "proxyUrl")):
                return self.proxyUrl({"url": url})
        except Exception:
            pass
        return url

    def proxy(self, params):
        params = params or {}
        url = str(params.get("url") or "").strip()
        if not url:
            return [404, "text/plain", b""]
        headers = {
            "User-Agent": UA,
            "Referer": self.base + "/",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        try:
            opts = {"headers": headers, "timeout": TIMEOUT_MS, "callTimeout": TIMEOUT_MS}
            resp = self.net.req(url, opts)
            if not isinstance(resp, dict) or resp.get("error"):
                return [502, "text/plain", b""]
            body = resp.get("content")
            if isinstance(body, str):
                body = body.encode("utf-8", "replace")
            if not isinstance(body, (bytes, bytearray)):
                body = bytes(body or b"")
            code = int(resp.get("code") or 0)
            if code < 200 or code >= 300:
                return [code if code else 502, "text/plain", body]
            mime = "image/jpeg"
            low = url.lower()
            if low.endswith(".png"):
                mime = "image/png"
            elif low.endswith(".webp"):
                mime = "image/webp"
            elif low.endswith(".gif"):
                mime = "image/gif"
            return [200, mime, body]
        except Exception:
            return [502, "text/plain", b""]

    def _detail_episodes(self, html):
        eps = []
        for m in re.finditer(r'<div class="dplayer"([^>]*)>', html or "", re.I):
            attrs = m.group(1)
            src = re.search(r'data-player-source="([^"]*)"', attrs)
            source_ref = src.group(1) if src else ""
            vt = re.search(r'data-video_title="([^"]*)"', attrs)
            name = unescape(vt.group(1)) if vt else ("第%s集" % (len(eps) + 1))
            conf_m = re.search(r"data-config='(\{.*?\})'", attrs)
            url = ""
            if conf_m:
                try:
                    conf = json.loads(conf_m.group(1))
                    url = (conf.get("video") or {}).get("url") or ""
                except Exception:
                    url = ""
            eps.append((len(eps), name, url, source_ref))
        return eps

    def _player_config_urls(self, cid):
        url = "%s/action/player-config?cid=%s" % (self.base, quote(str(cid)))
        try:
            body = self._get_json(
                url,
                {
                    "Accept": "application/json",
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
        except Exception:
            return {}
        if not isinstance(body, dict) or body.get("code") != 200:
            return {}
        out = {}
        for item in (body.get("data") or {}).get("players") or []:
            ref = item.get("sourceRef")
            urls = ((item.get("video") or {}).get("urls")) or []
            lines = []
            for u in urls:
                if isinstance(u, dict) and u.get("url"):
                    lines.append(u["url"])
                elif isinstance(u, str):
                    lines.append(u)
            if ref and lines:
                out[ref] = lines
        return out