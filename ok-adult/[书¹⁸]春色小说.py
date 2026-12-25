# -*- coding: utf-8 -*-
# 春色小说 四壳 Spider（小说分流；本站无漫画分区）
# 站点: https://njrnskirur.18chun3.cfd/
# 路径: /cate?typeid=  /detail/id/{id}.html  /play?id=  /search?k=
# 页面双层混淆: reverse+atob -> loadScript -> var h base64
# 正文在 #chapterContent；标题等用 e(d(base64))
# 仅供个人学习研究

import base64
import re
import time
from html import unescape
from urllib.parse import quote, unquote, urljoin

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        def getName(self):
            return ""

        def init(self, extend=""):
            pass


HOSTS = [
    "https://njrnskirur.18chun3.cfd",
]
UA = (
    "Mozilla/5.0 (Linux; Android 13; Mobile) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Mobile Safari/537.36"
)

# 小说分类（本站无漫画）
NOVEL_TYPES = [
    ("1", "小说·校园言情"),
    ("2", "小说·都市言情"),
    ("3", "小说·古代言情"),
    ("4", "小说·罗曼史"),
    ("5", "小说·耽美"),
    ("6", "小说·百合"),
    ("7", "小说·同人"),
    ("16", "小说·综合其它"),
]
MINOR_KW = (
    "幼女", "幼幼", "萝莉", "蘿莉", "正太", "underage", "loli", "shota",
    "小学生", "初中生", "儿童", "幼童", "炼铜",
)


class Spider(BaseSpider):
    def __init__(self):
        self.host = HOSTS[0]
        self.timeout = 20
        self.headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Referer": self.host + "/",
        }
        self._obf_cache = {}

    def getName(self, *args):
        return "春色小说"

    def getDependence(self, *args):
        return []

    def init(self, extend="", *args):
        if isinstance(extend, str) and extend.strip().startswith("http"):
            self.host = extend.strip().rstrip("/")
        elif isinstance(extend, dict) and extend.get("host"):
            self.host = str(extend["host"]).rstrip("/")
        self.headers["Referer"] = self.host + "/"
        self._obf_cache = {}

    def homeContent(self, filter=False, *args):
        # 小说分流；漫画本站不存在，不造假分类
        classes = [{"type_id": tid, "type_name": name} for tid, name in NOVEL_TYPES]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self, *args):
        try:
            html = self._page("/")
            videos = self._parse_list(html) + self._parse_list_search(html)
            # dedupe
            seen, out = set(), []
            for v in videos:
                if v["vod_id"] in seen:
                    continue
                seen.add(v["vod_id"])
                out.append(v)
            return {"list": self._filter_list(out)[:30]}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend, *args):
        tid = str(tid or "1")
        pg = str(pg or "1")
        page = int(pg) if pg.isdigit() else 1
        if page <= 1:
            path = "/cate?typeid=%s" % tid
        else:
            path = "/cate?typeid=%s&page=%s" % (tid, page)
        try:
            html = self._page(path)
            videos = self._filter_list(self._parse_list(html))
            pagecount = self._pagecount(html)
            return {
                "list": videos,
                "page": page,
                "pagecount": pagecount,
                "limit": 15,
                "total": pagecount * 15,
            }
        except Exception:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 15,
                "total": 0,
            }

    def detailContent(self, ids, *args):
        vid = ids[0] if isinstance(ids, list) and ids else str(ids or "")
        vid = re.sub(r"\D", "", str(vid))
        if not vid:
            return {"list": []}
        # 兼容两种详情路径
        html = None
        for path in ["/detail/id/%s.html" % vid, "/detail?id=%s" % vid]:
            try:
                html = self._page(path)
                if html and ("play?id=" in html or "chapter" in html):
                    break
            except Exception:
                continue
        if not html:
            return {"list": []}

        title = self._h1(html) or ("小说%s" % vid)
        if self._is_minor(title):
            return {"list": []}

        pic = ""
        m = re.search(
            r'<img[^>]+src="(/upload/[^"]+\.(?:webp|jpg|jpeg|png)[^"]*)"',
            html,
            re.I,
        )
        if m:
            pic = self.host + m.group(1)

        author = ""
        m = re.search(r"作者[:：]\s*([^<\s]{1,40})", html)
        if m:
            author = m.group(1).strip()

        # 章节：/play?id=N
        chapters = []
        seen = set()
        for m in re.finditer(
            r'href="(/play\?id=(\d+))"[^>]*>([\s\S]*?)</a>', html
        ):
            path, cid, raw = m.group(1), m.group(2), m.group(3)
            if cid in seen:
                continue
            name = re.sub(r"<[^>]+>", "", raw)
            name = unescape(name).strip()
            name = re.sub(r"\s+", " ", name)
            if not name or name in ("开始阅读",):
                name = "第%s章" % cid
            # 跳过纯导航字
            if name in ("目录", "上一页", "下一页", "首页"):
                continue
            seen.add(cid)
            chapters.append((name, path))

        if not chapters:
            chapters = [("正文", "/play?id=%s" % vid)]

        # 章节过多时限制，避免壳卡死
        if len(chapters) > 300:
            chapters = chapters[:300]

        play_url = "#".join(["%s$%s" % (n, p) for n, p in chapters])
        return {
            "list": [
                {
                    "vod_id": vid,
                    "vod_name": title,
                    "vod_pic": pic,
                    "type_name": "小说",
                    "vod_remarks": "共%d章" % len(chapters),
                    "vod_actor": author,
                    "vod_content": title,
                    "vod_play_from": "小说阅读",
                    "vod_play_url": play_url,
                }
            ]
        }

    def searchContent(self, key, quick, pg="1", *args):
        if not key or self._is_minor(str(key)):
            return {"list": [], "page": 1, "pagecount": 1, "limit": 20, "total": 0}
        page = int(pg) if str(pg).isdigit() else 1
        # k = base64url(utf8)
        raw = base64.b64encode(str(key).encode("utf-8")).decode("ascii")
        enc = raw.replace("+", "-").replace("/", "_").rstrip("=")
        path = "/search?k=%s" % enc
        if page > 1:
            path += "&page=%s" % page
        try:
            html = self._page(path)
            videos = self._filter_list(self._parse_list(html))
            # 搜索页可能用 /detail?id=
            if not videos:
                videos = self._filter_list(self._parse_list_search(html))
            return {
                "list": videos,
                "page": page,
                "pagecount": self._pagecount(html),
                "limit": 20,
                "total": len(videos),
            }
        except Exception:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 20, "total": 0}

    def playerContent(self, flag, id, vipFlags, *args):
        """
        小说章节：优先拉正文拼 data 页；失败则 parse=1 打开章节页。
        """
        path = str(id or "")
        headers = {
            "User-Agent": UA,
            "Referer": self.host + "/",
            "Accept": "text/html,*/*",
        }
        if path.startswith("http") and "play" not in path and path.endswith((".m3u8", ".mp4")):
            return {"parse": 0, "jx": 0, "url": path, "header": headers}

        if not path.startswith("http"):
            if not path.startswith("/"):
                path = "/" + path
            url = self.host + path
        else:
            url = path

        # 尝试提取正文，做成可读 HTML（部分壳/推送可用）
        try:
            html = self._page(path if path.startswith("/") else url.replace(self.host, ""))
            title = self._h1(html) or "章节"
            body = self._chapter_body(html)
            if body and len(body) > 40:
                # 返回章节原站 URL，用 web 解析阅读（四壳最稳）
                return {
                    "parse": 1,
                    "jx": 0,
                    "url": url,
                    "header": headers,
                    "extra": {"title": title, "text_len": len(body)},
                }
        except Exception:
            pass
        return {"parse": 1, "jx": 0, "url": url, "header": headers}

    def isVideoFormat(self, url, *args):
        if not url:
            return False
        u = url.lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv"))

    def manualVideoCheck(self, *args):
        return False

    def localProxy(self, param, *args):
        return [400, "text/plain", b"unsupported"]

    def destroy(self, *args):
        return None

    # ---------- internal ----------
    @staticmethod
    def _is_minor(text):
        t = (text or "").lower()
        return any(k.lower() in t for k in MINOR_KW)

    def _filter_list(self, items):
        return [x for x in items if not self._is_minor(x.get("vod_name") or "")]

    def _get(self, path, retry=3):
        import urllib.request
        import ssl

        ctx = ssl._create_unverified_context()
        last = None
        for i in range(retry):
            try:
                url = path if str(path).startswith("http") else (self.host + path)
                req = urllib.request.Request(url, headers=self.headers)
                return urllib.request.urlopen(
                    req, context=ctx, timeout=self.timeout
                ).read().decode("utf-8", "ignore")
            except Exception as e:
                last = e
                time.sleep(0.35 * (i + 1))
                try:
                    idx = HOSTS.index(self.host)
                except ValueError:
                    idx = 0
                self.host = HOSTS[(idx + 1) % len(HOSTS)]
                self.headers["Referer"] = self.host + "/"
        raise RuntimeError(str(last))

    def _page(self, path):
        """拉取并解开双层混淆，再解码 e(d()) 文本。"""
        raw = self._get(path)
        html = self._unwrap(raw)
        return self._decode_ed(html)

    def _unwrap(self, html):
        if not html:
            return ""
        # 层1: reverse + atob -> loadScript
        if "split('').reverse()" in html or "split(\"\").reverse()" in html:
            m = re.search(
                r"\('([^']+)'\.split\(''\)\.reverse\(\)\.join\(''\)\)", html
            )
            if not m:
                m = re.search(
                    r'\("([^"]+)"\.split\(""\)\.reverse\(\)\.join\(""\)\)', html
                )
            if m:
                try:
                    inner = base64.b64decode(m.group(1)[::-1]).decode("utf-8", "ignore")
                except Exception:
                    inner = html
                m2 = re.search(r'loadScript\("([^"]+)"', inner)
                if m2:
                    js_path = m2.group(1)
                    if js_path in self._obf_cache:
                        return self._obf_cache[js_path]
                    try:
                        js = self._get(js_path)
                        m3 = re.search(r"var h='([^']+)'", js)
                        if m3:
                            page = base64.b64decode(m3.group(1)).decode(
                                "utf-8", "ignore"
                            )
                            self._obf_cache[js_path] = page
                            return page
                    except Exception:
                        pass
                return inner
        # 直接 var h=
        m3 = re.search(r"var h='([^']+)'", html)
        if m3:
            try:
                return base64.b64decode(m3.group(1)).decode("utf-8", "ignore")
            except Exception:
                pass
        return html

    @staticmethod
    def _b64d(s):
        try:
            return base64.b64decode(s).decode("utf-8")
        except Exception:
            try:
                pad = "=" * ((4 - len(s) % 4) % 4)
                return base64.b64decode(s + pad).decode("utf-8", "ignore")
            except Exception:
                return ""

    def _decode_ed(self, html):
        def repl(m):
            return self._b64d(m.group(1))

        html = re.sub(
            r"document\.write\(e\(d\('([^']+)'\)\)\);?", repl, html or ""
        )
        html = re.sub(r"e\(d\('([^']+)'\)\)", repl, html)
        html = re.sub(r"\bd\('([^']+)'\)", repl, html)
        return html

    def _pagecount(self, html):
        html = (html or "").replace("&amp;", "&")
        nums = [int(x) for x in re.findall(r"[?&]page=(\d+)", html)]
        return max(nums) if nums else 1

    def _h1(self, html):
        m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html or "")
        if not m:
            return ""
        t = re.sub(r"<[^>]+>", "", m.group(1))
        return unescape(re.sub(r"\s+", " ", t)).strip()

    def _chapter_body(self, html):
        m = re.search(
            r'id="chapterContent"[^>]*>([\s\S]*?)</div>',
            html or "",
            re.I,
        )
        if not m:
            m = re.search(
                r'class="article-body"[^>]*>([\s\S]*?)</div>',
                html or "",
                re.I,
            )
        if not m:
            return ""
        txt = re.sub(r"<br\s*/?>", "\n", m.group(1), flags=re.I)
        txt = re.sub(r"</p\s*>", "\n", txt, flags=re.I)
        txt = re.sub(r"<[^>]+>", "", txt)
        txt = unescape(txt)
        return re.sub(r"\n{3,}", "\n\n", txt).strip()

    def _parse_list(self, html):
        items = []
        seen = set()
        html = html or ""
        # /detail/id/N.html
        for m in re.finditer(r'href="(/detail/id/(\d+)\.html)"', html):
            path, vid = m.group(1), m.group(2)
            if vid in seen:
                continue
            window = html[max(0, m.start() - 50) : m.end() + 1200]
            title = self._card_title(window)
            if not title:
                title = "小说%s" % vid
            pic = ""
            pm = re.search(
                r'src="(/upload/[^"]+\.(?:webp|jpg|jpeg|png)[^"]*)"',
                window,
                re.I,
            )
            if pm:
                pic = self.host + pm.group(1)
            author = ""
            am = re.search(r"作者[:：]?\s*([^<\s]{1,30})", window)
            if am:
                author = am.group(1).strip()
            seen.add(vid)
            items.append(
                {
                    "vod_id": vid,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": author,
                }
            )
        return items

    def _parse_list_search(self, html):
        items = []
        seen = set()
        for m in re.finditer(r'href="(/detail\?id=(\d+))"', html or ""):
            path, vid = m.group(1), m.group(2)
            if vid in seen:
                continue
            window = html[max(0, m.start() - 50) : m.end() + 1200]
            title = self._card_title(window)
            if not title:
                title = "小说%s" % vid
            pic = ""
            pm = re.search(
                r'src="(/upload/[^"]+\.(?:webp|jpg|jpeg|png)[^"]*)"',
                window,
                re.I,
            )
            if pm:
                pic = self.host + pm.group(1)
            seen.add(vid)
            items.append(
                {
                    "vod_id": vid,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": "",
                }
            )
        return items

    def _card_title(self, window):
        cands = []
        for pat in [
            r'class="row-book-title"[^>]*>([\s\S]*?)</span>',
            r'class="book-name"[^>]*>([\s\S]*?)</a>',
        ]:
            for m in re.finditer(pat, window or ""):
                t = re.sub(r"<[^>]+>", "", m.group(1)).strip()
                t = unescape(re.sub(r"\s+", " ", t))
                if (
                    t
                    and t not in ("开始阅读", "连载", "完结", "重磅")
                    and not t.startswith("http")
                ):
                    cands.append(t)
        if cands:
            cands.sort(key=len, reverse=True)
            return cands[0]
        m = re.search(r'(?:title|alt)="([^"]{2,80})"', window or "")
        if m:
            return unescape(m.group(1)).strip()
        return ""


if __name__ == "__main__":
    sp = Spider()
    sp.init("")
    print("name", sp.getName())
    h = sp.homeContent()
    print("class", [c["type_name"] for c in h.get("class") or []])
    hv = sp.homeVideoContent()
    print("home", len(hv.get("list") or []), (hv.get("list") or [{}])[0])
    c = sp.categoryContent("1", "1", False, {})
    print(
        "cat1",
        len(c.get("list") or []),
        "pc",
        c.get("pagecount"),
        (c.get("list") or [{}])[0].get("vod_name", "")[:40],
    )
    if c.get("list"):
        vid = c["list"][0]["vod_id"]
        d = sp.detailContent([vid])
        item = (d.get("list") or [{}])[0]
        print("detail", item.get("vod_name"), "chs", item.get("vod_remarks"))
        first = (item.get("vod_play_url") or "").split("#")[0]
        play_path = first.split("$")[-1] if first else ""
        p = sp.playerContent("", play_path, [])
        print("player parse", p.get("parse"), "url", (p.get("url") or "")[:80])
    s = sp.searchContent("校园", False, "1")
    print("search", len(s.get("list") or []), (s.get("list") or [{}])[0].get("vod_name", "")[:30])
