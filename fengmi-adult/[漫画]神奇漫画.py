# -*- coding: utf-8 -*-
"""神奇漫画 (sqmh.net) py 源 - FongMi/CatVodSpider 新式 net.req 形态。

注意：这是漫画站，不是视频站。章节内容是 webp 图片序列，没有
m3u8/mp4 直链。忘川是视频播放器、没有漫画阅读器，所以本源只能做到：
分类/列表/搜索/详情/章节列表正常出，点章节时 playerContent 返回
parse=1 + 阅读页地址，交给网页嗅探/WebView 打开原站阅读页看图；
不能像视频源那样在播放器里直接播。

结构（2026-12-15 慢测）：
- 分类 /comics?tag={标签}&sort=total&page=N（SSR，24 条/页）
- 详情 /comic/{id}，章节 /read/{comic_id}/{chapter_id}
  详情页 HTML 只露出最新约 20 话 +「开始阅读」首话，
  其余章节靠站内「展开更多章节」客户端加载，本源拿不到全集。
- 阅读页图片 /image/.../img/{n}.webp 直出，免登录（慢测首话确认）
- 搜索 /search?query={key}（SSR 已验证）
不绕过登录/付费/验证码/WAF：触发挑战返回 blocked_by_waf，忘川弹
「打开浏览器验证」，手动验证后 clearance 由宿主注入 net.req。
ext 可配：{"host": "https://sqmh.net",
           "categories": [{"type_id": "奇幻", "type_name": "奇幻"}]}
"""
import json
import re
import time
from html import unescape
from urllib.parse import quote, urljoin, urlparse

from base.spider import Spider as BaseSpider

_WAF_MARKERS = ("__cdnlah_pow_config", "工作量验证", "just a moment",
                "_cf_chl_opt", "cf-turnstile", "challenges.cloudflare.com",
                "浏览器安全检测", "正在检测浏览器安全")

_TAGS = ["全部", "奇幻", "热血", "都市", "恋爱", "穿越", "逆袭", "武侠",
         "科幻", "悬疑", "校园", "宫廷", "复仇", "治愈", "轻松", "暗黑",
         "禁忌", "欲望", "幻想", "进阶"]


class Spider(BaseSpider):
    # 类属性默认值：不依赖 init 先行（宿主可能未调 init 就调方法）
    host = "https://sqmh.net"
    categories = [{"type_id": t, "type_name": t} for t in _TAGS]
    _headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36", "Referer": "https://sqmh.net/"}

    @staticmethod
    def _page(pg):
        # 自带实现：旧宿主基类可能没有 _page
        try:
            return max(1, int(str(pg).strip()))
        except Exception:
            return 1

    def getName(self):
        return "神奇漫画"

    def init(self, extend=""):
        self.host = "https://sqmh.net"
        self.categories = [{"type_id": t, "type_name": t} for t in _TAGS]
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend.strip():
            if extend.strip().startswith("http"):
                cfg = {"host": extend.strip()}
            else:
                try:
                    cfg = json.loads(extend)
                except Exception:
                    cfg = {}
        if isinstance(cfg, dict):
            if cfg.get("host"):
                self.host = str(cfg["host"]).rstrip("/")
            cats = cfg.get("categories")
            if isinstance(cats, list) and cats:
                self.categories = [
                    {"type_id": str(c.get("type_id", "")), "type_name": str(c.get("type_name", ""))}
                    for c in cats if isinstance(c, dict) and c.get("type_id") is not None
                ]
        self._headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
            "Referer": self.host + "/",
        }
        return None

    # ---------- network ----------
    def _get(self, path):
        url = path if path.startswith("http") else self.host + path
        last = None
        for attempt in range(2):
            if attempt:
                time.sleep(1.5)
            resp = self.net.req(url, {"headers": dict(self._headers), "timeout": 25000, "cookie": True})
            code = resp.get("code", 0)
            content = resp.get("content") or ""
            if isinstance(content, bytes):
                content = content.decode("utf-8", "ignore")
            low = content.lower()
            if code in (403, 492) or any(m in low for m in _WAF_MARKERS):
                raise RuntimeError("blocked_by_waf: %s 挑战需要可见浏览器或站点授权接口"
                                   % urlparse(url).netloc)
            if code == 200:
                return content
            last = code
            if code and code < 500:
                break
        raise RuntimeError("http_%s" % last)

    # ---------- parsing ----------
    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()

    def _parse_list(self, html):
        """卡片：<a href="/comic/{id}"><img alt="《标题》封面" src=封面>标题 标签…</a>"""
        items, seen = [], set()
        for m in re.finditer(r'href=["\'](?:https?://[^"\']+)?/comic/([A-Za-z0-9]+)["\'][^>]*>(.*?)</a>',
                             html, re.S | re.I):
            vid, inner = m.group(1), m.group(2)
            if vid in seen:
                continue
            img = re.search(r'<img[^>]+alt=["\']([^"\']*)["\'][^>]*>', inner, re.I)
            src = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', inner, re.I)
            title = ""
            if img:
                title = re.sub(r"^《|》封面$", "", self._clean(img.group(1))).strip()
            text = self._clean(inner)
            if not title:
                title = text.split(" ")[0] if text else ""
            if not title:
                continue
            seen.add(vid)
            remarks = text[len(title):].strip(" |") if text.startswith(title) else ""
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": urljoin(self.host + "/", unescape(src.group(1))) if src else "",
                "vod_remarks": remarks,
            })
        return items

    def _list_result(self, path, pg):
        try:
            html = self._get(path)
        except Exception as e:
            return {"page": pg, "pagecount": 0, "limit": 0, "total": 0, "list": [], "msg": str(e)}
        lst = self._parse_list(html)
        return {"page": pg, "pagecount": pg + 1 if lst else pg,
                "limit": len(lst), "total": 0, "list": lst}

    # ---------- spider API ----------
    def homeContent(self, filter=False):
        return {"class": list(self.categories), "filters": {}, "list": []}

    def homeVideoContent(self):
        result = self._list_result("/comics?tag=%s&sort=total&page=1" % quote("全部"), 1)
        return {"list": result["list"], **({"msg": result["msg"]} if result.get("msg") else {})}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._page(pg)
        tag = str(tid or "全部").strip() or "全部"
        path = "/comics?tag=%s&sort=total&page=%d" % (quote(tag), pg)
        return self._list_result(path, pg)

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            vid = str(vid).strip().strip("/")
            vid = vid.rsplit("/comic/", 1)[-1].split("/")[0].split("?")[0]
            try:
                html = self._get("/comic/" + vid)
            except Exception as e:
                out.append({"vod_id": vid, "vod_name": "", "vod_pic": "",
                            "vod_play_from": "神奇漫画", "vod_play_url": "",
                            "vod_content": str(e)})
                continue
            tm = re.search(r"<title[^>]*>《([^》]+)》", html, re.I)
            title = self._clean(tm.group(1)) if tm else vid
            pic_m = re.search(r'<img[^>]+alt=["\']《%s》封面["\'][^>]+src=["\']([^"\']+)'
                              % re.escape(title), html, re.I) \
                or re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
            text = self._clean(re.sub(r"<script.*?</script>", " ", html, flags=re.S | re.I))
            latest = ""
            lm = re.search(r"最新章节：\s*(\S+(?:\s+\S+){0,2})", text)
            if lm:
                latest = lm.group(1).strip()
            desc = ""
            dm = re.search(r"简介：\s*(.+?)\s*开始阅读", text)
            if dm:
                desc = dm.group(1).strip()
            # 章节：最新约 20 话（倒序）+ 开始阅读（首话）；去重后按话号升序
            chapters, seen = [], set()
            for href, label in re.findall(
                    r'href=["\'](/read/%s/[A-Za-z0-9]+)["\'][^>]*>(.*?)</a>' % re.escape(vid),
                    html, re.S | re.I):
                label = self._clean(label)
                if href in seen or not label:
                    continue
                seen.add(href)
                num = re.search(r"第(\d+)话", label)
                chapters.append((int(num.group(1)) if num else 0, label, href))
            chapters.sort(key=lambda c: c[0])
            play_url = "#".join("%s$%s" % (label.replace("$", " ").replace("#", " "), href)
                                for _, label, href in chapters)
            out.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": urljoin(self.host + "/", unescape(pic_m.group(1))) if pic_m else "",
                "vod_remarks": latest,
                "vod_content": desc,
                "vod_play_from": "神奇漫画",
                "vod_play_url": play_url,
            })
        return {"list": out}

    def searchContent(self, key, quick, pg="1"):
        pg = self._page(pg)
        path = "/search?query=%s" % quote(str(key))
        return self._list_result(path, pg)

    def playerContent(self, flag, id, vipFlags):
        pid = str(id).strip()
        path = pid if pid.startswith("/") else "/" + pid
        url = pid if pid.startswith("http") else self.host + path
        # 漫画章节是图片序列、无视频直链：parse=1 交给网页打开阅读页看图。
        # 先探一次确认阅读页可达/是否被 WAF 拦，避免点进去才发现是挑战页。
        try:
            html = self._get(path)
        except Exception as e:
            return {"parse": 0, "playUrl": "", "url": "", "header": {}, "msg": str(e)}
        raw = re.findall(r'<img[^>]+(?:data-src|src)=["\']([^"\']+)["\']', html, re.I)
        pics, seen = [], set()
        for u in raw:
            if "/image/" not in u:
                continue
            full = urljoin(self.host + "/", unescape(u))
            if full not in seen:
                seen.add(full)
                pics.append(full)
        if not pics:
            return {"parse": 1, "playUrl": "", "url": url,
                    "header": dict(self._headers),
                    "msg": "未取到章节图片，已打开原站阅读页"}
        # 与能看的漫画源一致：parse=0 + url=首图 + pics=全章图片序列，
        # 宿主据 pics 进图片阅读；parse=1 嗅探阅读页会卡在获取播放信息。
        return {"parse": 0, "playUrl": "", "url": pics[0], "pics": pics,
                "header": dict(self._headers)}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return True
