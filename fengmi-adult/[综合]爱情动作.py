# -*- coding: utf-8 -*-
"""爱情动作 py 源（blue92 导航收录，第八批） - FongMi/CatVodSpider 新式 net.req 形态。

2026-12-15 慢测：首页列表解析 55 条，首条详情仅占位 mp4、直链未确认，通用解析+parse=1 嗅探兜底。域名会轮换，ext.host 可改；搜索路径未验证。
不绕过挑战/登录/付费：检测到挑战返回 blocked_by_waf，忘川弹
「打开浏览器验证」，手动验证后 clearance 由宿主注入 net.req。
解析器通用形态：MacCMS /vodtype//voddetail//vodplay/、静态站
/category/N/ + /vd/{id}/（含无引号属性）、根路径数字 ID 等。
成人源，默认隐藏、慢测限速。
ext 可配：{"host": "https://域名",
           "categories": [{"type_id": "/vodtype/1.html", "type_name": "电影"}],
           "search_path": "/vodsearch/{key}----------1---.html"}
type_id 直接填分类页路径即可。
"""
import json
import re
from html import unescape
from urllib.parse import quote, urljoin, urlparse

from base.spider import Spider as BaseSpider

_WAF_MARKERS = ("正在验证", "浏览器安全检测", "正在检测浏览器安全", "__cdnlah_pow_config",
                "工作量验证", "just a moment", "attention required",
                "cf-chl", "challenge-platform", "_cf_chl_opt", "入口验证", "人机验证")


class Spider(BaseSpider):
    # 类属性默认值：不依赖 init 先行（旧宿主 1.5.6 基类无 _page 等 helper）
    host = "https://jiuza.lol"
    categories = [{'type_id': '/', 'type_name': '最新'}]
    search_path = "/vodsearch/{key}----------{pg}---.html"
    _headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36",
                "Referer": "https://jiuza.lol/"}

    @staticmethod
    def _page(pg):
        try:
            return max(1, int(str(pg).strip()))
        except Exception:
            return 1

    def getName(self):
        return "爱情动作"

    def init(self, extend=""):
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
            if cfg.get("search_path"):
                self.search_path = str(cfg["search_path"])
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
    _verify_note = ""

    def _try_verify(self, url):
        # 1.6.0 宿主自动弹窗要求状态码+挑战标记同时命中；裸 403 没标记时
        # 不弹窗。源主动调宿主验证入口（旧版无 base.waf 则跳过，不崩）。
        # 宿主 prompt_verify 有 90 秒冷却：后台预热/批量检测先触发过一次
        # （弹窗被取消或后台启动失败）后，用户手动打开也会被冷却挡住、
        # 秒回 False 且不弹窗。手动路径先清冷却再调；失败原因记进 msg。
        try:
            from base import waf as _waf
        except Exception as e:
            self._verify_note = "no-waf:%s" % type(e).__name__
            return False
        try:
            host = _waf.host_of(url)
            cooldown = getattr(_waf, "_COOLDOWN", None)
            if isinstance(cooldown, dict):
                cooldown.pop(host, None)
            ok = bool(_waf.prompt_verify(url))
            self._verify_note = "verify-ok" if ok else "verify-cancelled-or-timeout"
            return ok
        except Exception as e:
            self._verify_note = "verify-exc:%s:%s" % (type(e).__name__, e)
            return False


    _last_diag = ""

    def _req_headers(self, url):
        # 验证后仍被拦的排查（2026-12-16 真机 verify-ok 后列表仍 403）：
        # 不只靠宿主 net 包装注入，源自己读宿主存的放行凭据显式带上
        # Cookie + 发放 UA（显式头在宿主 session 合并里优先），并补齐
        # 浏览器导航头（此前只有 UA+Referer，WAF 可能按非浏览器请求
        # 重新挑战）。cookie 名记进诊断（只记名不记值）。
        headers = dict(self._headers)
        headers.update({
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
        })
        self._ck_names = "none"
        try:
            from base import waf as _waf
            entry = _waf.lookup(url)
            if entry and entry.get("cookie"):
                headers["Cookie"] = entry["cookie"]
                if entry.get("ua"):
                    headers["User-Agent"] = entry["ua"]
                names = [p.split("=", 1)[0].strip() for p in entry["cookie"].split(";") if "=" in p]
                self._ck_names = ",".join(names[:8]) or "empty"
        except Exception as e:
            self._ck_names = "err:%s" % type(e).__name__
        return headers


    @staticmethod
    def _is_challenge(code, content, low):
        # 真机 2026-12-16: jiujiu 验证后重试 code:200 len:58029
        # title:日本無碼-久久情色網 ck:cf_clearance 仍报 blocked——真实页
        # 里也带 cf-chl/challenge-platform 等 CF 脚本标记，裸标记判定误伤。
        # 收紧：拦截状态码才算；200 只认挑战页标题，或小页面带强标记。
        if code in (403, 429, 492, 503):
            return True
        if code != 200:
            return False
        t = re.search(r"<title>(.*?)</title>", content, re.S | re.I)
        title = (t.group(1) if t else "").lower()
        if any(m in title for m in ("just a moment", "attention required",
                                    "安全检测", "工作量验证", "浏览器安全")):
            return True
        if len(content) < 30000 and any(m in low for m in (
                "__cdnlah_pow_config", "工作量验证", "浏览器安全检测",
                "正在检测浏览器安全", "_cf_chl_opt")):
            return True
        return False

    def _get(self, path, _retried=False):
        url = path if path.startswith("http") else self.host + (path if path.startswith("/") else "/" + path)
        resp = self.net.req(url, {"headers": self._req_headers(url), "timeout": 15000, "cookie": True})
        code = resp.get("code", 0)
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        low = content.lower()
        _t = re.search(r"<title>(.*?)</title>", content, re.S | re.I)
        self._last_diag = "code:%s len:%s ck:%s title:%s" % (code, len(content), getattr(self, "_ck_names", "?"), self._clean(_t.group(1))[:30] if _t else "-")
        # 设备实测（2026-12-15）站点对手机返回 403 而非 492：
        # 同样归为 WAF 拦截，忘川下一包才会弹「打开浏览器验证」
        # （只报 http_403 时宿主不弹按钮）。不绕过挑战。
        if self._is_challenge(code, content, low):
            host = urlparse(url).netloc
            if not _retried and self._try_verify(url):
                try:
                    # 先热根路径：部分 PoW 放行要先落首页激活/种 session cookie
                    self.net.req(self.host + "/", {"headers": self._req_headers(self.host + "/"), "timeout": 15000, "cookie": True})
                except Exception:
                    pass
                return self._get(path, _retried=True)
            raise RuntimeError("blocked_by_waf: %s 挑战需要可见浏览器或站点授权接口 [%s]" % (host, (self._verify_note or "no-verify") + " " + self._last_diag))
        if code != 200:
            raise RuntimeError("http_%s" % code)
        return content

    # ---------- parsing ----------
    @staticmethod
    def _clean(text):
        return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", text or ""))).strip()

    _DETAIL_RE = re.compile(
        r'<a[^>]+href=(?:["\'])?([^\s"\'>]*(?:/voddetail/|/detail/|/movie/|/vd/|/xq/|/v/)\d+[^\s"\'>]*'
        r'|[^\s"\'>]*/(?:index\.php/)?vod/(?:detail|play)/id/\d+[^\s"\'>]*'
        r'|[^\s"\'>]*/play/\d+-\d+-\d+[^\s"\'>]*'
        r'|[^\s"\'>]*/watch/[A-Za-z0-9]+/[^\s"\'>]*'
        r'|[^\s"\'>]*/vod/player\.html\?[^\s"\'>]*id=\d+[^\s"\'>]*'
        r'|[^\s"\'>]*/play/[A-Za-z0-9]{6,}[^\s"\'>]*'
        r'|[^\s"\'>]*/[a-z]{2}/[a-z_]+_content/\d+/[^\s"\'>]+\.html'
        r'|[^\s"\'>]*/video/(?:\d+/[^\s"\'>]+|[A-Za-z0-9][A-Za-z0-9_-]+/?)'
        r'|[^\s"\'>]*/(?:fc2ppv|xvideo)/[^\s"\'>]+/'
        r'|/[A-Z]{2,}\d*-\d+-[A-Z-]+/'
        r'|/\d{4,}(?:\.html)?)(?:["\'])?[^>]*>(.*?)</a>',
        re.S | re.I)

    def _extract_pic(self, fragment):
        # 封面可能在 img 的懒加载属性、src，或 background-image 里
        m = re.search(r'<img[^>]+(?:data-src|data-original|data-lazy-src|src)=(?:["\'])?([^\s"\'>]+)', fragment, re.I)
        if not m:
            m = re.search(r'background(?:-image)?\s*:\s*url\((?:["\'])?([^"\')]+)', fragment, re.I)
        if not m:
            return ""
        pic = unescape(m.group(1)).strip()
        if not pic or pic.startswith("data:") or "placeholder" in pic or "loading" in pic:
            # 懒加载占位图不算封面，再找 data-* 真图
            m2 = re.search(r'<img[^>]+(?:data-src|data-original|data-lazy-src)=(?:["\'])?([^\s"\'>]+)', fragment, re.I)
            pic = unescape(m2.group(1)).strip() if m2 else ""
            if not pic or pic.startswith("data:"):
                return ""
        return urljoin(self.host + "/", pic)

    def _parse_list(self, html):
        # 本站列表封面图与标题是两个分开的同链接 <a>：封面链接 img
        # alt 为空取不到标题、标题链接里没有图。先按详情链接建封面
        # 映射，再给标题条目回填（与 aide_mimi 同型问题）。
        matches = list(self._DETAIL_RE.finditer(html))
        pic_map = {}
        for m in matches:
            vid = urljoin(self.host + "/", unescape(m.group(1)))
            pic = self._extract_pic(m.group(0))
            if pic and vid not in pic_map:
                pic_map[vid] = pic
        items, seen = [], set()
        for m in matches:
            href, inner = unescape(m.group(1)), m.group(2)
            vid = urljoin(self.host + "/", href)
            if vid in seen:
                continue
            alt = re.search(r'<img[^>]+alt=["\']([^"\']*)', inner, re.I)
            title_attr = re.search(r'title=["\']([^"\']+)', m.group(0), re.I)
            title = self._clean(alt.group(1)) if alt and alt.group(1).strip() else \
                self._clean(title_attr.group(1)) if title_attr else self._clean(inner)
            if not title:
                continue
            seen.add(vid)
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self._extract_pic(m.group(0)) or pic_map.get(vid, ""),
                "vod_remarks": "",
            })
        return items

    def _parse_categories(self, html):
        cats, seen = [], set()
        for m in re.finditer(
                r'<a[^>]+href=(?:["\'])?([^\s"\'>]*(?:/vodtype/|/category/|/c/|/p/)\d+[^\s"\'>]*'
                r'|[^\s"\'>]*/(?:index\.php/)?vod/type/id/\d+[^\s"\'>]*'
                r'|[^\s"\'>]*/type/\d+[^\s"\'>]*'
                r'|[^\s"\'>]*/genre/\d+/\d+'
                r'|[^\s"\'>]*/sort/[a-z]+/'
                r'|[^\s"\'>]*/vod/index\.html\?type_id=\d+'
                r'|[^\s"\'>]*/category/[A-Za-z][A-Za-z ]*/)(?:["\'])?[^>]*>(.*?)</a>',
                html, re.S | re.I):
            path, name = unescape(m.group(1)), self._clean(m.group(2))
            if not name or len(name) > 12 or path in seen:
                continue
            seen.add(path)
            cats.append({"type_id": path, "type_name": name})
        return cats[:30]

    def _list_result(self, path, pg):
        try:
            html = self._get(path)
        except Exception as e:
            return {"page": pg, "pagecount": 0, "limit": 0, "total": 0, "list": [], "msg": str(e)}
        lst = self._parse_list(html)
        return {"page": pg, "pagecount": pg + 1 if lst else pg,
                "limit": len(lst), "total": 0, "list": lst}

    @staticmethod
    def _media_urls(html):
        text = html.replace("\\/", "/")
        text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), text)
        urls = re.findall(r'https?://[^\s"\'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s"\'<>\\]*)?', text, re.I)
        return [unescape(u) for u in dict.fromkeys(urls)]

    # ---------- spider API ----------
    def homeContent(self, filter=False):
        cats = list(self.categories)
        try:
            found = self._parse_categories(self._get("/"))
            if found:
                cats = found
        except Exception:
            pass
        return {"class": cats, "filters": {}, "list": []}

    def homeVideoContent(self):
        result = self._list_result(self.categories[0]["type_id"], 1)
        return {"list": result["list"], **({"msg": result["msg"]} if result.get("msg") else {})}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._page(pg)
        path = str(tid or "/")
        if pg > 1:
            if re.search(r"\d+\.html$", path):
                path = re.sub(r"(\d+)(\.html)$", r"\g<1>-%d\g<2>" % pg, path)
            else:
                path += ("&" if "?" in path else "?") + "page=%d" % pg
        return self._list_result(path, pg)

    def detailContent(self, ids):
        out = []
        for vid in ids or []:
            vid = str(vid).strip()
            url = vid if vid.startswith("http") else urljoin(self.host + "/", vid)
            try:
                html = self._get(url)
            except Exception as e:
                out.append({"vod_id": vid, "vod_name": "", "vod_pic": "",
                            "vod_play_from": "爱情动作", "vod_play_url": "",
                            "vod_content": str(e)})
                continue
            title_m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
            title = self._clean(title_m.group(1)).split("-")[0].split("_")[0].strip() if title_m else vid
            pic_m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)', html, re.I) or \
                re.search(r'content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']', html, re.I) or \
                re.search(r'name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)', html, re.I)
            detail_pic = urljoin(self.host + "/", unescape(pic_m.group(1))) if pic_m else ""
            if not detail_pic:
                # 无 og:image 时取详情封面 img（detail-img 等常见 class）
                dm = re.search(r'<img[^>]+class=["\'][^"\']*(?:detail-img|vod-pic|poster|cover)[^"\']*["\'][^>]*>', html, re.I)
                detail_pic = self._extract_pic(dm.group(0)) if dm else ""
            # 播放页链接（集数）：/vodplay/ /play/ 等
            eps, seen = [], set()
            for m in re.finditer(r'<a[^>]+href=(?:["\'])?([^\s"\'>]*(?:/vodplay/|/play/)\d+[^\s"\'>]*|[^\s"\'>]*/(?:index\.php/)?vod/play/id/\d+[^\s"\'>]*)(?:["\'])?[^>]*>(.*?)</a>',
                                 html, re.S | re.I):
                ep_url = urljoin(self.host + "/", unescape(m.group(1)))
                name = self._clean(m.group(2)) or "播放"
                if ep_url in seen or len(name) > 30:
                    continue
                seen.add(ep_url)
                eps.append("%s$%s" % (name, ep_url))
            if not eps:
                eps = ["播放$%s" % url]
            out.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": detail_pic,
                "vod_remarks": "",
                "vod_content": "",
                "vod_play_from": "爱情动作",
                "vod_play_url": "#".join(eps),
            })
        return {"list": out}

    def searchContent(self, key, quick, pg="1"):
        pg = self._page(pg)
        path = self.search_path.replace("{key}", quote(str(key))).replace("{pg}", str(pg))
        return self._list_result(path, pg)

    def playerContent(self, flag, id, vipFlags):
        vid = str(id).strip()
        if re.search(r"\.(m3u8|mp4)(\?|$)", vid, re.I):
            return {"parse": 0, "playUrl": "", "url": vid, "header": dict(self._headers)}
        url = vid if vid.startswith("http") else urljoin(self.host + "/", vid)
        try:
            html = self._get(url)
        except Exception as e:
            return {"parse": 0, "playUrl": "", "url": "", "header": {}, "msg": str(e)}
        urls = self._media_urls(html)
        if urls:
            return {"parse": 0, "playUrl": "", "url": urls[0], "header": dict(self._headers)}
        return {"parse": 1, "playUrl": "", "url": url,
                "header": dict(self._headers), "msg": "未找到直链，交给网页嗅探"}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4)(\?|$)", str(url), re.I))

    def manualVideoCheck(self):
        return True
