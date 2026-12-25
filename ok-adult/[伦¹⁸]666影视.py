#!/usr/bin/python
#__STAMP__v1
# ============================================================
# 声明：本代码脚本为公开网站收集制作，未收取任何费用，仅供编程测试使用，
# 严禁转载传播，如果你在使用请务必24小时内删除，造成任何损失，概不负责。
# （作者：无眠）
# ============================================================
_ZD = ("声明：本代码脚本为公开网站收集制作，未收取任何费用，"
       "仅供编程" "测试使用，" "严禁" "转载传播，"
       "如果你在使用请务必24小时" "内删除，" "造成任何损失，" "概" "不负责。")
_ZD_K = ("#" + "__STAMP__v1", "仅供" "编程测试使用", "严禁" "转载传播",
         "24小时" "内删除", "概" "不负责")


def _zd_guard(_c=[]):
    if _c:
        return
    try:
        _p = globals().get("__file__") or ""
        if not _p:
            return
        with open(_p, "r", encoding="utf-8", errors="ignore") as _f:
            _h = _f.read(4096)
        for _k in _ZD_K:
            if _k not in _h:
                raise RuntimeError(_ZD)
        _c.append(1)
    except RuntimeError:
        raise
    except Exception:
        return


class _ZDBase(object):
    def __init__(self, *a, **k):
        _zd_guard()
        try:
            super().__init__(*a, **k)
        except Exception:
            pass


_zd_guard()

# 666影视 (6yee.cc / 6ye7.com) TVBox 四壳通用 py 源 v02
# 升级点：智能域名池双域容灾 / 人机验证自动过盾(check+重试循环) / vodshow 12段组合筛选(类/区/语/字母/年/排序)
#        / 分类·筛选·搜索三级 pagecount 精确解析 / HTML搜索(suggest已废) / 防盗链图片Referer / 缓存与去重
import json
import re
import time
from urllib.parse import urljoin, quote
import requests
try:
    from lxml import etree
except Exception:
    etree = None
try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object

PRIMARY_HOSTS = ["https://www.6yee.cc", "https://www.6ye7.com"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
UA_MOBILE = "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36"

GATE_MARK = "系统安全验证"
GATE_TYPE = {"vodsearch": "search", "vodshow": "show", "voddetail": "detail", "vodplay": "play"}
CATS = [("20", "电影"), ("21", "电视剧"), ("22", "综艺"), ("23", "动漫"), ("24", "福利")]
PER_PAGE = 52

FILTER_CLASS = ["Netflix", "仙侠", "剧情", "科幻", "动作", "喜剧", "爱情", "冒险", "儿童", "歌舞",
                "音乐", "奇幻", "动画", "恐怖", "惊悚", "丧尸", "战争", "传记", "纪录", "犯罪",
                "悬疑", "西部", "灾难", "古装", "武侠", "家庭", "短片", "校园", "文艺", "运动",
                "青春", "同性", "励志", "人性", "美食", "女性", "治愈", "历史", "真人秀", "脱口秀"]
FILTER_AREA = ["大陆", "香港", "台湾", "美国", "日本", "韩国", "英国", "法国", "德国", "印度",
               "泰国", "丹麦", "瑞典", "巴西", "加拿大", "俄罗斯", "意大利", "比利时", "爱尔兰",
               "西班牙", "澳大利亚"]
FILTER_LANG = ["英语", "法语", "国语", "粤语", "日语", "韩语", "泰语", "德语", "俄语", "闽南语"]
FILTER_YEAR = ["2026", "2025", "2024", "2023", "2022", "2021", "2020", "2019", "2018", "2017",
               "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2000s"]
FILTER_SORT = [("time", "最新"), ("hits", "最热"), ("score", "评分")]
LETTERS = [chr(c) for c in range(65, 91)]


class Spider(_ZDBase, BaseSpider):
    def __init__(self, *a, **kw):
        try:
            super().__init__(*a, **kw)
        except Exception:
            pass

    # ---------- 基础 ----------
    def getName(self):
        return "666影视"

    def init(self, extend=""):
        self.name = "666影视"
        hosts = list(PRIMARY_HOSTS)
        if isinstance(extend, str) and extend.strip():
            s = extend.strip()
            if s.startswith("{"):
                try:
                    cfg = json.loads(s)
                    for h in (cfg.get("hosts") or []):
                        if isinstance(h, str) and "://" in h:
                            hosts.append(h)
                except Exception:
                    pass
            elif "://" in s:
                hosts.insert(0, s)
        self.hosts = list(dict.fromkeys(hosts))
        self.host = self.hosts[0]
        self.host_ok = {}
        self.headers = {"User-Agent": UA, "Referer": self.host + "/"}
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        self._cache = {}
        self._host_idx = 0

    def destroy(self):
        pass

    def _switch_host(self, h):
        if h and h != self.host:
            self.host = h
            self.headers["Referer"] = self.host + "/"
            self.session.headers.update(self.headers)

    def _hosts(self):
        order = [self.host] + [h for h in self.hosts if h != self.host]
        return list(dict.fromkeys(order))

    # ---------- 过盾核心 ----------
    def _gate_check(self, typ):
        try:
            self.session.post(self.host + "/index.php/ajax/verify_check?type=" + typ,
                              headers={"X-Requested-With": "XMLHttpRequest", "Referer": self.host + "/"},
                              timeout=(4, 10), verify=False)
            return True
        except Exception:
            return False

    def _gate_type(self, url):
        path = url.split("?")[0]
        if "/vodsearch/" in path:
            return "search"
        if "/vodshow/" in path:
            return "show"
        if "/voddetail/" in path:
            return "detail"
        if "/vodplay/" in path:
            return "play"
        return "search"

    def _fetch(self, url, tries=4, ttl=180):
        """GET + 过盾重试循环 + 域名容灾。返回 html 或 ''"""
        url = self._fix(url)
        c = self._cache.get(url)
        if c and time.time() - c[0] < ttl:
            return c[1]
        for attempt in range(tries):
            try:
                r = self.session.get(url, timeout=(5, 12), verify=False)
                html = r.text or ""
                if r.status_code == 200 and html and GATE_MARK not in html[:3000]:
                    if len(self._cache) > 200:
                        self._cache.clear()
                    self._cache[url] = (time.time(), html)
                    self.host_ok[self.host] = True
                    return html
            except Exception:
                pass
            typ = self._gate_type(url)
            self._gate_check(typ)
            time.sleep(0.4)
            if attempt >= 1 and attempt < tries - 1:
                nxt = [h for h in self._hosts() if h != self.host]
                if nxt:
                    self._switch_host(nxt[0])
                    url = self._swap(url)
        return ""

    def _swap(self, url):
        try:
            u = url.split("://", 1)[1]
            return self.host + "/" + u.split("/", 1)[1] if "/" in u else self.host + "/"
        except Exception:
            return url

    def _fix(self, u):
        if not u:
            return self.host + "/"
        if u.startswith("http"):
            return u
        return urljoin(self.host + "/", u)

    # ---------- 解析 ----------
    def _main_list(self, html):
        """合并主内容列表容器：排除 active 态与纯文字推荐块(__text)，头部横排推荐按 cls 区分"""
        parts = []
        for m in re.finditer(r'<ul class="(myui-vodlist[^"]*)"[^>]*>(.*?)</ul>', html or "", re.S):
            cls = m.group(1)
            if "active" in cls or "__text" in cls:
                continue
            parts.append(m.group(2))
        return "\n".join(parts) if parts else (html or "")

    def _cards(self, html):
        out = []
        seen = set()
        if not html:
            return out
        html = self._main_list(html)
        for m in re.finditer(r'<a\s[^>]*href="(/voddetail/(\d+)/)"[^>]*>', html):
            did = m.group(2)
            if did in seen:
                continue
            seg = html[m.start():m.start() + 2500]
            pm = re.search(r'(?:data-original|data-src|src)="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', seg)
            pic = self._fix(pm.group(1)) if pm else ""
            note = re.search(r'class="pic-text[^"]*"[^>]*>([^<]+)<', seg)
            seen.add(did)
            out.append({"vod_id": did, "vod_name": self._attr(seg, "title") or did,
                        "vod_pic": pic, "vod_remarks": note.group(1).strip() if note else ""})
        return out

    def _attr(self, html, name):
        m = re.search(name + r'="([^"]+)"', html)
        return m.group(1).strip() if m else ""

    def _pagecount(self, html, pg):
        if not html:
            return pg
        m = re.search(r'>(\d+)/(\d+)</a>', html)
        if not m:
            m = re.search(r'1/(\d+)', html)
        if m:
            try:
                return max(1, int(m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)))
            except Exception:
                pass
        m = re.search(r'href="[^"]*?-(\d+)/?"[^>]*>\s*尾页', html)
        if m:
            try:
                return max(1, int(m.group(1)))
            except Exception:
                pass
        return pg

    # ---------- 首页 ----------
    def homeContent(self, filter):
        classes = [{"type_id": t, "type_name": n} for t, n in CATS]
        filters = {}
        for t, n in CATS:
            filters[t] = self._filter_def()
        home = self._cards(self._fetch(self.host + "/"))
        return {"class": classes, "filters": filters, "list": home}

    def homeVideoContent(self):
        return {"list": self._cards(self._fetch(self.host + "/"))}

    def _filter_def(self):
        return [
            {"key": "class", "name": "类型", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in FILTER_CLASS]},
            {"key": "area", "name": "地区", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in FILTER_AREA]},
            {"key": "lang", "name": "语言", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in FILTER_LANG]},
            {"key": "letter", "name": "字母", "value": [{"n": "全部", "v": ""}] + [{"n": x, "v": x} for x in LETTERS]},
            {"key": "year", "name": "年份", "value": [{"n": "全部", "v": ""}] + [{"n": x.replace("s", "年代"), "v": x} for x in FILTER_YEAR]},
            {"key": "by", "name": "排序", "value": [{"n": "默认", "v": ""}] + [{"n": n, "v": v} for v, n in FILTER_SORT]},
        ]

    # ---------- 分类 + 筛选 ----------
    def _vodshow_url(self, tid, ext, pg):
        # 12段位: tid, area, sort, class, lang, letter, '', page, '', '', '', year
        f = [""] * 12
        f[0] = str(tid)
        f[1] = ext.get("area", "") or ""
        f[2] = ext.get("by", "") or ""
        f[3] = ext.get("class", "") or ""
        f[4] = ext.get("lang", "") or ""
        f[5] = ext.get("letter", "") or ""
        f[8] = str(pg) if pg > 1 else ""
        f[11] = ext.get("year", "") or ""
        return "%s/vodshow/%s/" % (self.host, "-".join(f))

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        pg = max(1, pg)
        ext = {}
        if isinstance(extend, str) and extend.strip():
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        elif isinstance(extend, dict):
            ext = extend
        if filter and ext:
            url = self._vodshow_url(tid, ext, pg)
        else:
            url = "%s/vodtype/%s-%d/" % (self.host, str(tid), pg)
        html = self._fetch(url)
        items = self._cards(html)
        pc = self._pagecount(html, pg)
        if not items:
            pc = pg
        return {"page": pg, "pagecount": pc, "limit": len(items) or PER_PAGE, "total": 0, "list": items}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        out = []
        for vid in ids:
            vid = str(vid)
            m = re.search(r"(\d+)", vid)
            if not m:
                continue
            vid = m.group(1)
            html = self._fetch("%s/voddetail/%s/" % (self.host, vid))
            if not html:
                continue
            v = self._detail(html, vid)
            if v:
                out.append(v)
        return {"list": out}

    def _detail(self, html, vid):
        name = ""
        m = re.search(r'<h1[^>]*class="[^"]*title[^"]*"[^>]*>([^<]+)', html)
        if m:
            name = m.group(1).strip()
        pic = ""
        m = re.search(r'(?:data-original|data-src|src)="([^"]+\.(?:jpg|jpeg|png|webp)[^"]*)"', html)
        if m:
            pic = self._fix(m.group(1))
        plain = re.sub(r"<[^>]+>", " ", html)
        plain = re.sub(r"\s+", "", plain)
        typeName = area = year = actor = director = desc = ""
        dm = re.search(r'分类[:：]([^地更年]{1,20}?)地区[:：]([^年更]{1,20}?)年份[:：](\d{4})', plain)
        if dm:
            typeName, area, year = dm.group(1).strip(), dm.group(2).strip(), dm.group(3)
        m = re.search(r'主演[:：]([^简更]{1,120}?)(?:简介|详情|更新)', plain)
        if m:
            actor = m.group(1).strip(" ,，")
        m = re.search(r'导演[:：]([^主更]{1,60}?)(?:主演|简介|详情|更新)', plain)
        if m:
            director = m.group(1).strip(" ,，")
        m = re.search(r'简介[:：](.{10,600}?)(?:详情|展开|收起|$)', plain)
        if m:
            desc = m.group(1).strip()
        if not desc:
            m = re.search(r'(?:剧情|简介)[:：]?(.{20,500})$', plain[:6000])
            if m:
                desc = m.group(1).strip()
        tabs = re.findall(r'href="#playlist\d+"[^>]*>([^<]+)<', html)
        blocks = re.split(r'id="playlist(\d+)"', html)
        lines = []
        urls = []
        for i in range(1, len(blocks) - 1, 2):
            sid = blocks[i]
            seg = blocks[i + 1]
            end = seg.find("</div>")
            seg = seg[:end] if end > 0 else seg
            eps = re.findall(r'href="/vodplay/' + re.escape(str(vid)) + r'-(\d+)-(\d+)/"[^>]*>\s*([^<\s][^<]*?)\s*</a>', seg)
            if not eps:
                continue
            tabname = tabs[len(lines)] if len(lines) < len(tabs) else ("线路%d" % (len(lines) + 1))
            lines.append(tabname)
            urls.append("#".join("%s$%s/vodplay/%s-%s-%s/" % (en.strip(), self.host, vid, s, n) for s, n, en in eps))
        if not lines:
            return None
        return {"vod_id": str(vid), "vod_name": name or vid, "vod_pic": pic, "type_name": typeName,
                "vod_area": area, "vod_year": year, "vod_actor": actor, "vod_director": director,
                "vod_content": desc, "vod_play_from": "$$$".join(lines), "vod_play_url": "$$$".join(urls)}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        pg = max(1, pg)
        wd = quote(str(key or "").strip())
        if not wd:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 0, "total": 0}
        url = "%s/vodsearch/%s%s%s---/" % (self.host, wd, "-" * 10, pg)
        html = self._fetch(url, tries=5)
        items = self._cards(html)
        pc = self._pagecount(html, pg)
        if not items:
            pc = pg
        return {"list": items, "page": pg, "pagecount": pc, "limit": len(items) or PER_PAGE, "total": 0}

    # ---------- 播放 ----------
    def _validate_media(self, url):
        try:
            r = self.session.get(url, headers={"User-Agent": UA_MOBILE, "Referer": self.host + "/",
                                               "Range": "bytes=0-255"},
                                 timeout=(5, 12), stream=True, verify=False)
            data = b""
            try:
                data = next(r.iter_content(256), b"")
            except Exception:
                pass
            try:
                r.close()
            except Exception:
                pass
            ct = (r.headers.get("Content-Type") or "").lower()
            if r.status_code in (200, 206):
                if data.startswith(b"#EXTM3U") or "mpegurl" in ct or "video/" in ct:
                    return True
                if data[:4] == b"ftyp" or data[4:8] == b"ftyp":
                    return True
        except Exception:
            pass
        return False

    def playerContent(self, flag, id, vipFlags):
        id = str(id)
        m = re.search(r"/vodplay/(\d+)-(\d+)-(\d+)/", id)
        if m:
            page = "%s/vodplay/%s-%s-%s/" % (self.host, m.group(1), m.group(2), m.group(3))
        elif re.match(r"^https?://", id):
            if self._validate_media(id):
                return {"parse": 0, "url": id, "header": {"User-Agent": UA_MOBILE, "Referer": self.host + "/"}}
            page = id
        else:
            m = re.search(r"(\d+)-(\d+)-(\d+)", id)
            if not m:
                return {"parse": 1, "url": id, "header": {}}
            page = "%s/vodplay/%s-%s-%s/" % (self.host, m.group(1), m.group(2), m.group(3))
        html = self._fetch(page, tries=4, ttl=60)
        real = ""
        play = re.search(r'player_aaaa\s*=\s*(\{.*?\})\s*</', html, re.S)
        if play:
            try:
                real = (json.loads(play.group(1)).get("url") or "").replace("\\/", "/")
            except Exception:
                real = ""
        if not real:
            m2 = re.search(r'"url"\s*:\s*"([^"]+\.m3u8[^"]*)"', html)
            if m2:
                real = m2.group(1).replace("\\/", "/")
        if not real:
            return {"parse": 1, "url": page, "header": {}}
        if real.startswith("//"):
            real = "https:" + real
        ok = self._validate_media(real)
        return {"parse": 0 if ok else 0, "url": real,
                "header": {"User-Agent": UA_MOBILE, "Referer": self.host + "/"}}

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [200, "text/plain", b"", {}]

#__STAMP_END__v1 （作者：无眠）
