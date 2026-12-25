# ibbs FongMi 爬虫 v1.0.0（nl373，2026-12-21）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import html as html_lib
import json
import re
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://www.ibbs.pro")
_DEFAULT_WORKER = ('ht'+'tps://ibbs-video.yishengheqiu7679.workers.dev')
_UA = ('Mozilla/'+'5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 8_000
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_PAGE_SIZE = 24
_RATIO_CARD = 1.33
_RATIO_DETAIL = 1.26

_GROUPS = (
    (("R"+"ecentThread"), "最新视频"),
    (('P'+'opularThread'), "最多浏览"),
    (('Ho'+'tThread'), "最多点赞")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    meta = str(meta or "").strip()
    if meta:
        return brand + " | " + meta
    return brand


class Spider(BaseSpider):
    def __init__(self):
        try:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self.workerUrl = _DEFAULT_WORKER
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self.workerUrl = _DEFAULT_WORKER
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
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
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
            worker = str(options.get("worker") or "").strip()
            if worker:
                worker = worker.rstrip("/")
                if worker.startswith("http://") or worker.startswith("https://"):
                    self.workerUrl = worker
        if isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return ".m3u8" in u or u.endswith(".mp4")

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<script[\s\S]*?</script>", " ", t, flags=re.I)
        t = re.sub(r"<style[\s\S]*?</style>", " ", t, flags=re.I)
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("@@@", " ")
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _absolute(self, url):
        u = str(url or "").strip()
        if not u:
            return ""
        if u.startswith("http://") or u.startswith("https://"):
            return u
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.siteUrl + u
        return self.siteUrl + "/" + u

    def _fetch_once(self, url, options):
        return self.net.req(url, options)

    def _fetch(self, url, referer=None, buffer=0, follow=True):
        headers = {
            ("Use"+"r-Agent"): self._ua,
            "Accept": "*/*",
            ("Co"+"nnection"): ("keep-ali"+"ve"),
            ('Acc'+'ept-Encoding'): ("gzip, de"+"flate")
        }
        if referer:
            headers["Referer"] = referer
        options = {
            "method": "GET",
            "headers": headers,
            "timeout": _TIMEOUT_MS,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            "redirect": 0,
            "buffer": 3
        }
        resp = self._fetch_once(url, options)
        code = resp.get("code", 0)
        if resp.get("error") or code in (403, 429, 451):
            resp = self._fetch_once(url, options)
            code = resp.get("code", 0)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        hops = 0
        while follow and code in (301, 302, 303, 307, 308) and hops < 3:
            resp_headers = resp.get("headers") or {}
            location = resp_headers.get("location") or resp_headers.get("Location") or ""
            if isinstance(location, list):
                location = location[0] if location else ""
            if not location:
                break
            url = urllib.parse.urljoin(url, str(location))
            resp = self._fetch_once(url, options)
            if resp.get("error"):
                raise RuntimeError(str(resp.get("error")))
            code = resp.get("code", 0)
            hops += 1
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        if buffer == 3:
            return code, raw, url
        return code, raw.decode("utf-8", "replace"), url

    def _maybe_gunzip(self, raw):
        if len(raw) >= 2 and raw[0] == 0x1F and raw[1] == 0x8B:
            try:
                import gzip as gzip_lib
                return gzip_lib.decompress(raw)
            except Exception:
                return raw
        return raw

    def _fetch_html(self, url, referer=None, follow=True):
        code, content, final_url = self._fetch(
            url,
            referer=referer or (self.siteUrl + "/"),
            follow=follow
        )
        if isinstance(content, bytes):
            text = content.decode("utf-8", "replace")
        else:
            text = content if isinstance(content, str) else ""
        return code, text, final_url

    def _page(self, cards, pg, full_size, raw_count=None):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {"list": [], "page": pg, ('pagecoun'+'t'): 1, "limit": full_size, "total": 0}
        judged = raw_count if raw_count is not None else len(cards)
        pagecount = pg + 1 if judged >= full_size else pg
        return {
            "list": cards,
            "page": pg,
            ('pagecou'+'nt'): pagecount,
            "limit": full_size,
            "total": len(cards)
        }

    def _parse_cards(self, html_text):
        cards = []
        seen = {}
        raw_count = 0
        list_pattern = re.compile(
            r'<article data-pop-video="([0-9a-f]{24})"><a class="cp-catalog-cover" '
            r'href="/thread/[0-9a-f]{24}\?view=watch"><picture>[\s\S]*?'
            r'<img src="([^"]+)"[^>]*></picture><i class="fa fa-play"></i></a>'
            r'<h2><a href="/thread/[0-9a-f]{24}\?view=watch">([^<]*)</a></h2><p>([\s\S]*?)</p></article>',
            re.I
        )
        for m in list_pattern.finditer(html_text or ""):
            raw_count += 1
            vid = m.group(1)
            if vid in seen:
                continue
            seen[vid] = True
            date_m = re.search(r"(\d{4}/\d{2}/\d{2})", m.group(4))
            meta = date_m.group(1) if date_m else "视频"
            cards.append({
                "vod_id": vid,
                "vod_name": self._clean(m.group(3)),
                "vod_pic": self._absolute(m.group(2)),
                ('vod_rema'+'rks'): format_remarks(_BRAND, meta),
                "style": {"type": "rect", "ratio": _RATIO_CARD}
            })
        if cards:
            return cards, raw_count
        search_pattern = re.compile(
            r'<article data-search-id="([0-9a-f]{24})"><a class="cp-catalog-cover" '
            r'href="/thread/[0-9a-f]{24}\?view=watch"><img src="([^"]+)"[^>]*>'
            r'<i class="fa fa-play"></i></a><h2><a href="/thread/[0-9a-f]{24}\?view=watch">([^<]*)</a></h2>'
            r'<p>([\s\S]*?)</p></article>',
            re.I
        )
        for m in search_pattern.finditer(html_text or ""):
            raw_count += 1
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            vid = m.group(1)
            if vid in seen:
                continue
            seen[vid] = True
            date_m = re.search(r"(\d{4}/\d{2}/\d{2})", m.group(4))
            meta = date_m.group(1) if date_m else "视频"
            cards.append({
                "vod_id": vid,
                "vod_name": self._clean(m.group(3)),
                "vod_pic": self._absolute(m.group(2)),
                ('vod'+'_remarks'): format_remarks(_BRAND, meta),
                "style": {"type": "rect", "ratio": _RATIO_CARD}
            })
        return cards, raw_count

    def _list_page(self, url, pg):
        code, text, final_url = self._fetch_html(url, referer=self.siteUrl + ("/thre"+"adlist?type=video"))
        if code in (404, 410) and pg > 1:
            return self._page([], pg, _PAGE_SIZE)
        if code < 200 or code >= 300:
            raise RuntimeError("列表页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_cards(text)
        if not cards:
            raise RuntimeError("列表页解析为空")
        return self._page(cards, pg, _PAGE_SIZE, raw_count)

    def _brand_content(self, title, type_name, vid, rec_names):
        divider = "".join("━" for _ in range(28))
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            divider
        ]
        lines.append("标题：" + title.replace("━", ""))
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：情色小说论坛")
        lines.append("编号：" + str(vid))
        if rec_names:
            joined = "、".join(rec_names[:6])
            lines.append("相关推荐：" + joined.replace("━", ""))
        content = "\n".join(lines)
        content = content.replace("导演", "执导")
        if "导演" in content:
            raise RuntimeError("简介净化失败")
        return content

    def _episode(self, name, source, vid):
        clean_name = self._clean_ep_name(name)
        return clean_name + "$" + source + "/" + vid + "@@@" + clean_name

    def _parse_episodes(self, html_text, thread_id):
        episodes = []
        pattern = re.compile(
            r'<a href="/thread/[0-9a-f]{24}\?view=watch(?:&amp;reply=[0-9a-f]{24})?" '
            r'data-episode-id="([0-9a-f]{24})" data-episode-source="(thread|reply)" '
            r'data-episode-poster="[^"]*" data-episode-allowed="([^"]*)"[^>]*><span>([^<]*)</span></a>',
            re.I
        )
        for m in pattern.finditer(html_text or ""):
            if m.group(3) != "true":
                continue
            name = self._clean(m.group(4)) or "正片"
            episodes.append(self._episode(name, m.group(2), m.group(1)))
        if not episodes:
            episodes.append(self._episode("正片", "thread", thread_id))
        return episodes

    def _parse_related(self, html_text, self_id):
        related = []
        titles = {}
        title_pattern = re.compile(
            r'<article class="video-related-card" data-pop-video="([0-9a-f]{24})">[\s\S]*?'
            r'<h[23]><a href="/thread/[0-9a-f]{24}\?view=watch">([^<]*)</a></h[23]>',
            re.I
        )
        for m in title_pattern.finditer(html_text or ""):
            titles[m.group(1)] = self._clean(m.group(2))
        seen = {}
        pattern = re.compile(
            r'<article class="video-related-card" data-pop-video="([0-9a-f]{24})">',
            re.I
        )
        for m in pattern.finditer(html_text or ""):
            vid = m.group(1)
            if vid == self_id or vid in seen:
                continue
            seen[vid] = True
            related.append({
                "vid": vid,
                "title": titles.get(vid) or vid
            })
        return related

    def _detail(self, raw_id):
        m = re.search(r"[0-9a-f]{24}", str(raw_id or ""))
        if not m:
            return {"list": [], "msg": "无效的内容 ID"}
        thread_id = m.group(0)
        page_url = ('%s/t'+'hread/%s?view=watch') % (self.siteUrl, thread_id)
        code, text, final_url = self._fetch_html(page_url, referer=self.siteUrl + ('/thread'+'list?type=video'))
        if code in (404, 410):
            return {"list": [], "msg": "该内容不存在或已下线"}
        if code < 200 or code >= 300:
            raise RuntimeError("详情页请求失败: HTTP %s" % code)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        title_m = re.search(r"<h1>([^<]*)</h1>", text)
        title = self._clean(title_m.group(1)) if title_m else ""
        if not title:
            raise RuntimeError("详情页解析失败")
        poster = ""
        poster_m = re.search(r'data-poster="/imagesp/([0-9a-f]{32})"', text)
        if poster_m:
            poster = self._absolute(("/imag"+"esph/960/") + poster_m.group(1) + ".jpg")
        meta_m = re.search(r'<div class="video-watch-meta">([\s\S]*?)</div>', text)
        meta_text = self._clean(meta_m.group(1)) if meta_m else ""
        date_m = re.search(r"(\d{4}/\d{2}/\d{2})", meta_text)
        date_text = date_m.group(1) if date_m else ""
        related = self._parse_related(text, thread_id)
        rec_names = []
        for item in related:
            rec_names.append(item["title"])
        content = self._brand_content(title, "视频", thread_id, rec_names)
        episodes = self._parse_episodes(text, thread_id)
        for item in related:
            episodes.append(self._episode(item["title"], "thread", item["vid"]))
        vod = {
            "vod_id": thread_id,
            "vod_name": title,
            ('type_n'+'ame'): "视频",
            "vod_pic": poster,
            "vod_bg": poster,
            ("vod_back"+"ground"): poster,
            ("v"+"od_banner"): poster,
            ('v'+'od_remarks'): format_remarks(_BRAND, date_text if date_text else "视频"),
            ('vo'+'d_actor'): self.brandActor,
            ("vod"+"_director"): self.brandDirector,
            ("vo"+"d_content"): content,
            ("vod_play"+"_from"): _LINE_MAIN,
            ('vod'+'_play_url'): "#".join(episodes),
            "style": {"type": "rect", "ratio": _RATIO_DETAIL}
        }
        if date_text:
            vod["vod_year"] = date_text[:4]
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        merged = []
        for response in responses:
            merged.extend(response["list"])
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        if "@@@" in raw_id:
            raw_id = raw_id.split("@@@", 1)[0]
        m = re.match(r"^(thread|reply)/([0-9a-f]{24})$", raw_id)
        if not m:
            return {"parse": 0, "msg": "无效的播放 ID"}
        source = m.group(1)
        vid = m.group(2)
        m3u8_url = ("%s/v/%s/"+"%s/master.m3u8") % (self.workerUrl, source, vid)
        try:
            code, raw, final_url = self._fetch(m3u8_url, referer=self.siteUrl + "/", buffer=3)
        except RuntimeError as err:
            return {"parse": 0, "msg": "播放清单获取失败: " + str(err)}
        if code < 200 or code >= 300:
            return {"parse": 0, "msg": "播放清单获取失败: HTTP %s" % code}
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw or "")
        text = text.lstrip("\ufeff").strip()
        if not text.startswith("#EXTM3U"):
            return {"parse": 0, "msg": "播放清单无效，站方可能已改版"}
        headers = {
            ('User-Age'+'nt'): self._ua
        }
        return {"parse": 0, "url": m3u8_url, "header": headers}

    def homeContent(self, filter):
        classes = []
        for group_id, group_name in _GROUPS:
            classes.append({"type_id": group_id, ('type_na'+'me'): group_name})
        return {"class": classes}

    def homeVideoContent(self):
        url = self.siteUrl + ('/threadl'+'ist?type=video&group=RecentThread&pagenumber=1')
        code, text, final_url = self._fetch_html(url)
        if code < 200 or code >= 300:
            raise RuntimeError("首页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_cards(text)
        if not cards:
            raise RuntimeError("首页解析失败: 未取得视频卡片")
        return {"list": cards[:24]}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        group = str(tid or ('Rec'+'entThread'))
        known = [item[0] for item in _GROUPS]
        if group not in known:
            group = ("Recen"+"tThread")
        url = ('%s/t'+'hreadlist?type=video&group=%s&pagenumber=%d') % (
            self.siteUrl,
            urllib.parse.quote(group, safe=""),
            pg
        )
        return self._list_page(url, pg)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if pg > 1:
            return self._page([], pg, _PAGE_SIZE)
        kw = urllib.parse.quote(str(key or "").strip(), safe="")
        if not kw:
            return self._page([], pg, _PAGE_SIZE)
        url = ('%s/sear'+'ch?q=%s&type=video') % (self.siteUrl, kw)
        code, text, final_url = self._fetch_html(url)
        if code < 200 or code >= 300:
            raise RuntimeError("搜索页请求失败: HTTP %s" % code)
        cards, raw_count = self._parse_cards(text)
        if not cards:
            if "搜索结果：0" in text:
                result = self._page([], pg, _PAGE_SIZE)
                result["msg"] = "未找到相关内容"
                return result
            raise RuntimeError("搜索页解析为空")
        return self._page(cards, pg, _PAGE_SIZE, raw_count)

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
