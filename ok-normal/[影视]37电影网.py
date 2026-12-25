import re, json
try:
    import requests as _requests
except Exception:
    _requests = None
from urllib.parse import quote as _quote
import html as _html


class Spider:
    def __init__(self):
        self.site = "https://www.37dyw.com"
        self.name = "37电影网"
        self.header = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 13; SM-S9080) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Referer": self.site,
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        self.s = self.session = self.sess = _requests.Session() if _requests else None
        self._extend = {}
        self._show_tpl = {}
        self._cats = [(1, "电影"), (2, "电视剧"), (3, "综艺"), (4, "动漫"), (20, "记录片"), (23, "短剧"), (25, "小电影")]
        self._filters = {
            1: [self._mkf("class", "类型", ["喜剧", "爱情", "恐怖", "动作", "科幻", "剧情", "战争", "警匪", "犯罪", "动画", "奇幻", "武侠", "冒险", "枪战", "悬疑", "惊悚", "经典", "青春", "文艺", "微电影", "古装", "历史", "运动", "农村", "儿童", "网络电影"]),
                self._mkf("area", "地区", ["大陆", "香港", "台湾", "美国", "法国", "英国", "日本", "韩国", "德国", "泰国", "印度", "意大利", "西班牙", "加拿大", "其他"]),
                self._mkf("year", "年代", ["2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010"])],
            2: [self._mkf("class", "类型", ["古装", "战争", "青春偶像", "喜剧", "家庭", "犯罪", "动作", "奇幻", "剧情", "历史", "经典", "乡村", "情景", "商战", "网剧", "其他"]),
                self._mkf("area", "地区", ["内地", "韩国", "香港", "台湾", "日本", "美国", "泰国", "英国", "新加坡", "其他"]),
                self._mkf("year", "年代", ["2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2009", "2008", "2006", "2005", "2004"])],
            3: [self._mkf("class", "类型", ["选秀", "情感", "访谈", "播报", "旅游", "音乐", "美食", "纪实", "曲艺", "生活", "游戏互动", "财经", "求职"]),
                self._mkf("area", "地区", ["内地", "港台", "日韩", "欧美"]),
                self._mkf("year", "年代", ["2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2009", "2008", "2007", "2006", "2005", "2004"])],
            4: [self._mkf("class", "类型", ["情感", "科幻", "热血", "推理", "搞笑", "冒险", "校园", "动作", "机战", "运动", "战争", "少年", "少女", "社会", "原创", "亲子", "益智", "励志", "其他"]),
                self._mkf("area", "地区", ["国产", "日本", "欧美", "其他"]),
                self._mkf("year", "年代", ["2018", "2017", "2016", "2015", "2014", "2013", "2012", "2011", "2010", "2009", "2008", "2007", "2006", "2005", "2004"])],
        }

    def _mkf(self, key, name, opts):
        return {"key": key, "name": name, "value": [{"n": "全部", "v": ""}] + [{"n": o, "v": o} for o in opts]}

    def getDependence(self):
        return []

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        if not url:
            return False
        u = str(url).lower()
        return u.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".avi")) or "m3u8" in u

    def getName(self):
        return self.name

    def destroy(self):
        pass

    def action(self, action):
        return {}

    def _get(self, url, referer=None):
        h = dict(self.header)
        if referer:
            h["Referer"] = referer
        if self.s is not None:
            try:
                r = self.s.get(url, headers=h, timeout=12, allow_redirects=True)
                if r.status_code < 400:
                    if not r.encoding or r.encoding.lower() in ("iso-8859-1", "ascii"):
                        r.encoding = "utf-8"
                    return r.text
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=12) as resp:
                return resp.read().decode("utf-8", "ignore")
        except Exception:
            return ""

    def _u(self, u):
        if not u:
            return u
        u = u.strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        if u.startswith("/"):
            m = re.match(r"(https?://[^/]+)", self.site)
            return (m.group(1) if m else self.site) + u
        return self.site.rstrip("/") + "/" + u.lstrip("/")

    def _player_json(self, html):
        i = html.find("player_aaaa")
        if i < 0:
            return None
        j = html.find("{", i)
        if j < 0:
            return None
        depth = 0
        k = j
        in_str = False
        esc = False
        while k < len(html):
            ch = html[k]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(html[j:k + 1])
                        except Exception:
                            return None
            k += 1
        return None

    def _items(self, html):
        out = []
        seen = set()
        if not html:
            return out
        for am in re.finditer(r'<a\s[^>]*?href="([^"]*(?:voddetail|xiangqing)/\d+\.html)"[^>]*?>', html):
            pm = re.search(r'((?:voddetail|xiangqing)/\d+\.html)', am.group(1))
            if not pm:
                continue
            vid = "/" + pm.group(1)
            if vid in seen:
                continue
            tag = am.group(0)
            tm = re.search(r'title="([^"]+)"', tag)
            name = _html.unescape(tm.group(1)).strip() if tm else ""
            pic = ""
            im = re.search(r'data-original="([^"]+)"', tag)
            if im:
                pic = im.group(1)
            tail = html[am.end():am.end() + 900]
            if not pic:
                im2 = re.search(r'<img[^>]+data-original="([^"]+)"', tail)
                if im2:
                    pic = im2.group(1)
            if not name:
                nm = re.search(r'<div[^>]*class="[^"]*module-poster-item-title[^"]*"[^>]*>([^<]+)</div>', tail)
                if not nm:
                    nm = re.search(r'<span[^>]*class="[^"]*module-paper-item-infotitle[^"]*"[^>]*>([^<]+)</span>', tail)
                if nm:
                    name = _html.unescape(nm.group(1)).strip()
            remarks = ""
            rm = re.search(r'<span[^>]*class="[^"]*pic-text[^"]*"[^>]*>([^<]*)</span>', tail)
            if rm:
                remarks = _html.unescape(rm.group(1)).strip()
            else:
                rm2 = re.search(r'<div[^>]*class="[^"]*module-item-note[^"]*"[^>]*>([^<]*)</div>', tail)
                if rm2:
                    remarks = _html.unescape(rm2.group(1)).strip()
                else:
                    pm = re.search(r'module-paper-item-infotitle[^<]*</span>\s*<p>([^<]{1,30})</p>', tail)
                    if pm:
                        remarks = _html.unescape(pm.group(1)).strip()
            if not name:
                continue
            seen.add(vid)
            out.append({"vod_id": vid, "vod_name": name, "vod_pic": self._u(pic) if pic else "", "vod_remarks": remarks})
        return out

    def _pagecount(self, html, n, pg, limit):
        m = re.search(r'<span class="num">\d+/(\d+)</span>', html)
        if m:
            try:
                pc = int(m.group(1))
                if pc >= 1:
                    return pc
            except Exception:
                pass
        m2 = re.search(r'href="[^"]*?-\d+-(\d+)\.html">尾页</a>', html)
        if m2:
            try:
                pc = int(m2.group(1))
                if pc >= 1:
                    return pc
            except Exception:
                pass
        return pg + 1 if n >= limit else pg

    def _show_p1(self, tid, cls, area, year):
        parts = [str(tid), _quote(area) if area else "", "", _quote(cls) if cls else "", "", "", "", "", "", "", "", year]
        return self.site + "/vodshow/" + "-".join(parts) + ".html"

    def _learn_tpl(self, p1, p2, pg):
        i = 0
        n = min(len(p1), len(p2))
        while i < n and p1[i] == p2[i]:
            i += 1
        j1 = len(p1)
        j2 = len(p2)
        while j1 > i and j2 > i and p1[j1 - 1] == p2[j2 - 1]:
            j1 -= 1
            j2 -= 1
        if not p2[i:j2] or not p2[i:j2].isdigit():
            return None
        tpl = p1[:i] + "{pg}" + p1[j1:]
        self._show_tpl[p1] = tpl
        return tpl.replace("{pg}", str(pg))

    def _show_url(self, p1, pg):
        if pg <= 1:
            return p1
        tpl = self._show_tpl.get(p1)
        if tpl:
            return tpl.replace("{pg}", str(pg))
        html = self._get(p1)
        if not html:
            return None
        m = re.search(r'href="([^"]+)"[^>]*>尾页</a>', html)
        if m:
            return self._learn_tpl(p1, self._u(m.group(1)), pg)
        m2 = re.search(r'href="([^"]+)"[^>]*>2</a>', html)
        if m2:
            return self._learn_tpl(p1, self._u(m2.group(1)), pg)
        return None

    def init(self, extend=""):
        self._extend = {}
        if isinstance(extend, dict):
            self._extend = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                e = json.loads(extend)
                if isinstance(e, dict):
                    self._extend = e
            except Exception:
                pass

    def homeContent(self, filter=None):
        html = self._get(self.site)
        cats = [{"type_id": str(t), "type_name": n} for t, n in self._cats]
        filters = {}
        for t, flist in self._filters.items():
            filters[str(t)] = flist
        vod_list = self._items(html) if html else []
        return {"class": cats, "filters": filters, "list": vod_list}

    def homeVideoContent(self):
        html = self._get(self.site)
        return {"list": self._items(html) if html else []}

    def categoryContent(self, tid, pg=1, filter=None, extend=None):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        ext = {}
        if isinstance(extend, dict):
            ext = extend
        elif isinstance(extend, str) and extend.strip():
            try:
                e = json.loads(extend)
                if isinstance(e, dict):
                    ext = e
            except Exception:
                ext = {}
        tid = str(tid)
        m = re.search(r'vodtype/(\d+)', tid)
        if m:
            tid = m.group(1)
        else:
            m2 = re.search(r'vodshow/(\d+)-([^-]*)-[^-]*-([^-]*)-[^-]*-[^-]*-[^-]*-[^-]*-[^-]*-[^-]*-[^-]*-([^\.]*)', tid)
            if m2:
                tid = m2.group(1)
                if not ext:
                    from urllib.parse import unquote as _unq
                    ext = {"area": _unq(m2.group(2)), "class": _unq(m2.group(3)), "year": m2.group(4)}
        cls = str(ext.get("class", "") or "")
        area = str(ext.get("area", "") or "")
        year = str(ext.get("year", "") or "")
        if cls == "全部":
            cls = ""
        if area == "全部":
            area = ""
        if year == "全部":
            year = ""
        flist = None
        try:
            flist = self._filters.get(int(tid))
        except Exception:
            flist = None
        if flist:
            allowed = {}
            for f in flist:
                allowed[f["key"]] = set(v["v"] for v in f["value"])
            if cls and cls not in allowed.get("class", set()):
                cls = ""
            if area and area not in allowed.get("area", set()):
                area = ""
            if year and year not in allowed.get("year", set()):
                year = ""
        if cls or area or year:
            p1 = self._show_p1(tid, cls, area, year)
            if pg > 1:
                url = self._show_url(p1, pg)
                if url is None:
                    return {"list": [], "page": pg, "pagecount": 1, "limit": 36, "total": 36}
            else:
                url = p1
        else:
            url = self.site + "/vodtype/%s-%d.html" % (tid, pg)
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 36, "total": pg * 36}
        vod_list = self._items(html)
        pc = self._pagecount(html, len(vod_list), pg, 36)
        return {"list": vod_list, "page": pg, "pagecount": pc, "limit": 36, "total": pc * 36}

    def detailContent(self, ids):
        vid = ids
        if isinstance(ids, (list, tuple)):
            vid = ids[0] if ids else ""
        vid = str(vid).strip()
        if not vid:
            return {"list": []}
        if "$" in vid:
            vid = vid.rsplit("$", 1)[1]
        m = re.search(r'((?:voddetail|xiangqing)/\d+\.html)', vid)
        if m:
            path = "/" + m.group(1)
            kind = "xiangqing" if m.group(1).startswith("xiangqing") else "voddetail"
        elif vid.isdigit():
            path = "/voddetail/%s.html" % vid
            kind = "voddetail"
        else:
            return {"list": []}
        html = self._get(self._u(path))
        if not html:
            return {"list": []}
        if kind == "xiangqing":
            return self._detail_xq(path, html)
        return self._detail_vod(path, html)

    def _clean_title(self, t):
        t = (t or "").strip()
        t = t.split(" - ")[0].strip()
        m = re.match(r"^(.*?)(?:详情介绍|在线观看|迅雷下载|手机观看|免费观看|全集)", t)
        if m and m.group(1).strip():
            t = m.group(1).strip()
        return t.rstrip(" -").strip()

    def _info_from(self, block, info):
        for lm in re.finditer(r'<span[^>]*>([^<：]+)：</span>(.*?)(?=<span[^>]*>[^<：]+：</span>|</p>|</div>|$)', block, re.S):
            label = lm.group(1).strip()
            vals = [_html.unescape(a).strip() for a in re.findall(r'<a[^>]*>([^<]+)</a>', lm.group(2)) if a.strip()]
            if not vals:
                continue
            if label == "类型" and not info["type"]:
                info["type"] = "/".join(vals)
            elif label == "地区" and not info["area"]:
                info["area"] = "/".join(vals)
            elif label == "年份" and not info["year"]:
                info["year"] = vals[0]
            elif label == "主演" and not info["actor"]:
                info["actor"] = ", ".join(vals)
            elif label == "导演" and not info["director"]:
                info["director"] = ", ".join(vals)

    def _sort_play(self, items):
        nums = []
        for it in items:
            name = it.rsplit("$", 1)[0] if "$" in it else it
            mm = re.search(r"(\d+)", name)
            if not mm:
                return items
            nums.append(int(mm.group(1)))
        if len(set(nums)) != len(nums):
            return items
        return [it for _, it in sorted(zip(nums, items), key=lambda x: x[0])]

    def _vod_sources(self, html, title):
        links = []
        for m in re.finditer(r'<a[^>]+href=["\'](/vodplay/(\d+)-(\d+)-(\d+)\.html)["\'][^>]*>(.*?)</a>', html, re.S):
            name = _html.unescape(re.sub(r"<[^>]+>", "", m.group(5))).strip()
            name = re.sub(r"\s+", " ", name)
            if name in ("立即播放", "播放", "立即观看", "在线播放", "开始播放", "播放正片", "立即收看", "点击播放"):
                continue
            if "btn" in m.group(0).split(">", 1)[0]:
                continue
            links.append((m.start(), m.group(3), m.group(4), m.group(1), name))
        if not links:
            for m in re.finditer(r'["\'](/vodplay/(\d+)-(\d+)-(\d+)\.html)["\']', html):
                links.append((m.start(), m.group(3), m.group(4), m.group(1), ""))
        groups = {}
        order = []
        for pos, sid, nid, href, name in links:
            if sid not in groups:
                groups[sid] = {"pos": pos, "eps": [], "seen": set()}
                order.append(sid)
            if nid in groups[sid]["seen"]:
                continue
            groups[sid]["seen"].add(nid)
            if not name:
                name = "第%s集" % nid
            groups[sid]["eps"].append("%s$%s" % (name, self._u(href)))
        out = []
        skip = {"播放地址", "选集", "在线播放", "剧情介绍", "详细信息", "猜你喜欢", "相关推荐", "下载地址"}
        for idx, sid in enumerate(order):
            g = groups[sid]
            eps = self._sort_play(g["eps"])
            sname = ""
            head = html[max(0, g["pos"] - 8000):g["pos"]]
            for hm in reversed(list(re.finditer(r'<h[123][^>]*>(.*?)</h[123]>', head, re.S))):
                t = _html.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
                t = re.sub(r"\s+", " ", t)
                if t and t != title and t not in skip:
                    sname = t
                    break
            if not sname:
                sname = "线路%d" % (idx + 1)
            if eps:
                out.append((sname, eps))
        return out

    def _detail_vod(self, path, html):
        lp = html.find("/vodplay/")
        stop = {"剧情介绍", "剧情简介", "简介", "播放地址", "选集", "在线播放", "详细信息", "猜你喜欢", "相关推荐", "下载地址", "影片信息", "演员表"}
        title = ""
        for tm in re.finditer(r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*([^<]+?)\s*</h3>', html):
            if lp >= 0 and tm.start() >= lp:
                break
            t = _html.unescape(tm.group(1)).strip()
            if t and t not in stop:
                title = t
                break
        if not title:
            tm2 = re.search(r'<title>([^<]+)</title>', html)
            if tm2:
                title = self._clean_title(_html.unescape(tm2.group(1)))
        if not title:
            for hm in re.finditer(r'<h[12][^>]*>(.*?)</h[12]>', html, re.S):
                if lp >= 0 and hm.start() >= lp:
                    break
                if "logo" in hm.group(0).split(">", 1)[0].lower():
                    continue
                t = _html.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
                t = re.sub(r"\s+", " ", t)
                if t and t not in stop:
                    title = t
                    break
        fb = self._vod_sources(html, title)
        if not title:
            src_names = set(s for s, _ in fb)
            for hm in re.finditer(r'<h[123][^>]*>(.*?)</h[123]>', html, re.S):
                if lp >= 0 and hm.start() >= lp:
                    break
                t = _html.unescape(re.sub(r"<[^>]+>", "", hm.group(1))).strip()
                t = re.sub(r"\s+", " ", t)
                if t and t not in src_names and t not in stop:
                    title = t
                    break
        pic = ""
        ims = re.findall(r'data-original="(/upload/vod/[^"]+)"', html)
        if ims:
            pic = self._u(ims[0])
        if not pic:
            im3 = re.search(r'<img[^>]+(?:data-src|src)="([^"]*upload/vod[^"]*)"', html)
            if im3:
                pic = self._u(im3.group(1))
        if not pic:
            og = re.search(r'property="og:image" content="([^"]+)"', html)
            if og:
                pic = self._u(og.group(1))
        info = {"type": "", "area": "", "year": "", "actor": "", "director": ""}
        for dm in re.finditer(r'<p class="data">(.*?)</p>', html, re.S):
            self._info_from(dm.group(1), info)
        if not any(info.values()):
            self._info_from(html, info)
        desc = ""
        dm = re.search(r'<div[^>]*class="[^"]*stui-content__desc[^"]*"[^>]*>(.*?)</div>', html, re.S)
        if dm:
            desc = _html.unescape(re.sub(r"<[^>]+>", "", dm.group(1))).strip()
            desc = re.sub(r"\s+", " ", desc)
        if not desc:
            dm2 = re.search(r'name="description" content="([^"]+)"', html)
            if dm2:
                desc = _html.unescape(dm2.group(1))
                if "剧情介绍：" in desc:
                    desc = desc.split("剧情介绍：", 1)[1]
                desc = desc.strip()
        sources = []
        for pm in re.finditer(r'<h3[^>]*class="[^"]*title[^"]*"[^>]*>\s*([^<]+?)\s*</h3>\s*</div>\s*<ul[^>]*class="[^"]*playlist[^"]*"[^>]*>(.*?)</ul>', html, re.S):
            sname = _html.unescape(pm.group(1)).strip()
            eps = []
            for em in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([^<]+)</a>', pm.group(2)):
                ename = _html.unescape(em.group(2)).strip()
                eurl = self._u(em.group(1))
                eps.append("%s$%s" % (ename, eurl))
            eps = self._sort_play(eps)
            if eps:
                sources.append((sname, eps))
        n_strict = sum(len(eps) for _, eps in sources)
        n_fb = sum(len(eps) for _, eps in fb)
        if not sources or n_fb > n_strict:
            sources = fb
        play_from = "$$$".join(s for s, _ in sources)
        play_url = "$$$".join("#".join(eps) for _, eps in sources)
        return {"list": [{"vod_id": path, "vod_name": title, "vod_pic": pic, "vod_actor": info["actor"], "vod_director": info["director"], "vod_area": info["area"], "vod_year": info["year"], "type_name": info["type"], "vod_content": desc, "vod_play_from": play_from, "vod_play_url": play_url}]}

    def _detail_xq(self, path, html):
        title = ""
        hm = re.search(r'<h1[^>]*>\s*<a[^>]*>([^<]+)</a>', html)
        if hm:
            title = _html.unescape(hm.group(1)).strip()
        if not title:
            tm = re.search(r'<title>([^<]+)</title>', html)
            if tm:
                title = self._clean_title(_html.unescape(tm.group(1)))
        pic = ""
        for im in re.finditer(r'<img[^>]+src="([^"]+)"[^>]*>', html):
            tag = im.group(0)
            if 'width="223"' in tag or 'height="310"' in tag:
                pic = self._u(im.group(1))
                break
        if not pic:
            og = re.search(r'property="og:image" content="([^"]+)"', html)
            if og:
                pic = self._u(og.group(1))
        desc = ""
        dm = re.search(r'<p[^>]*class="[^"]*pIntro[^"]*"[^>]*>\s*<span>(.*?)</span>', html, re.S)
        if dm:
            desc = _html.unescape(re.sub(r"<[^>]+>", "", dm.group(1))).strip()
        if not desc:
            dm2 = re.search(r'name="description" content="([^"]+)"', html)
            if dm2:
                desc = _html.unescape(dm2.group(1))
                if "剧情介绍：" in desc:
                    desc = desc.split("剧情介绍：", 1)[1]
                desc = desc.strip()
        play_url = ""
        bm = re.search(r'href="(/bofang/\d+-\d+-\d+\.html)"', html)
        if bm:
            play_url = "播放$" + self._u(bm.group(1))
        return {"list": [{"vod_id": path, "vod_name": title, "vod_pic": pic, "vod_content": desc, "vod_play_from": "在线播放" if play_url else "", "vod_play_url": play_url}]}

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        if pg < 1:
            pg = 1
        key = str(key or "").strip()
        if not key:
            return {"list": []}
        q = _quote(key)
        if pg <= 1:
            url = self.site + "/vodsearch/" + q + "-" * 13 + ".html"
        else:
            url = self.site + "/vodsearch/" + q + "-" * 10 + str(pg) + "-" * 3 + ".html"
        html = self._get(url)
        if not html:
            return {"list": [], "page": pg, "pagecount": pg, "limit": 35, "total": pg * 35}
        vod_list = self._items(html)
        pc = self._pagecount(html, len(vod_list), pg, 35)
        return {"list": vod_list, "page": pg, "pagecount": pc, "limit": 35, "total": pc * 35}

    def playerContent(self, flag, ids, vipFlags=None):
        url = ids
        if isinstance(ids, (list, tuple)):
            url = ids[0] if ids else ""
        url = str(url or "").strip()
        if not url:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        if "$" in url:
            url = url.rsplit("$", 1)[1]
        url = url.split("#")[0]
        if not url.startswith("http"):
            url = self._u(url)
        u = url.lower()
        if u.endswith((".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".avi")) or ".m3u8" in u:
            return {"parse": 0, "url": url, "header": dict(self.header)}
        html = self._get(url, referer=self.site)
        if not html:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        found = ""
        via_iframe = False
        data = self._player_json(html)
        if data:
            found = data.get("url", "") or ""
        if not found:
            m3 = re.search(r'(https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*)', html)
            if m3:
                found = m3.group(1)
        if not found:
            m4 = re.search(r'<iframe[^>]+src="([^"]+)"', html)
            if m4:
                found = m4.group(1)
                via_iframe = True
        if not found:
            return {"parse": 0, "url": "", "header": dict(self.header)}
        found = found.strip()
        if found.startswith("//"):
            found = "https:" + found
        elif not found.startswith("http"):
            found = self._u(found)
        return {"parse": 1 if via_iframe else 0, "url": found, "header": dict(self.header)}

    def localProxy(self, param):
        u = param.get("url", "") if isinstance(param, dict) else ""
        if not u:
            return [403, "text/plain", b"", None]
        h = dict(self.header)
        if self.s is not None:
            try:
                r = self.s.get(u, headers=h, timeout=15)
                return [200, r.headers.get("Content-Type", "application/octet-stream"), r.content, None]
            except Exception:
                pass
        try:
            import urllib.request
            req = urllib.request.Request(u, headers=h)
            with urllib.request.urlopen(req, timeout=15) as resp:
                return [200, resp.headers.get("Content-Type", "application/octet-stream"), resp.read(), None]
        except Exception:
            return [403, "text/plain", b"", None]
