# 57吃瓜 FongMi 爬虫 v1.1.2（Rocky，2026-12-23）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import json
import random
import re
import gzip
import zlib
import urllib.parse

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 0X1F40

UA = ("Mozil"+"la/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")
BRAND_ACTOR = "🦋 TG群: @tvshare23"
BRAND_DIRECTOR = "🦋 蝴蝶影视"
BRAND_NAME = "57吃瓜"
SITE_URL = ('https:'+'//wyiv.chigaw.com')
CG_URL = ("https://"+"wyiv.chigaw.com")
LIVE_HOST = [""]
HOST_POOL = [
    ("h"+"ttps://wyiv.chigaw.com"),
    ('h'+'ttps://0nk.chigaw.com'),
    ('ht'+'tps://03w.chigaw.com'),
    ("htt"+"ps://waeu.chigaw.com"),
    ("ht"+"tps://57duanju.org"),
    ("https://"+"57cg4.com"),
    ('htt'+'ps://57cg5.com'),
]
IMG_REFERER = ("https://"+"57cg4.com/")
TG_GROUP = ('https://'+'t.me/tvshare23')
PAGE_SIZE = 20
CANNED_DESC = "暂无详细介绍"

CATEGORIES = [
    (('feed_st'+'ream'), "🔥 沉浸连刷"),
    (('cat_aich'+'engduanju'), "成人AI短剧"),
    ("cat_hot", "热门精选"),
    ("cat_jrcg", "今日吃瓜"),
    ("cat_mrds", "每日大赛"),
    (('cat'+'_wanghong'), "网红黑料"),
    (("cat_v"+"ideo"), "网黄合集"),
    (('cat_'+'cheating'), "出轨劈腿"),
    ("cat_live", "直播擦边"),
    (('cat_soc'+'iety'), "社会事件"),
    ("cat_star", "明星八卦"),
    ("cat_all", "全部短剧"),
]
SORT_ROW = {
    "key": "sort", "name": "排序", "init": "",
    "value": [{"n": "最新发布", "v": ""}, {"n": "全站最热", "v": "hot"}, {"n": "飙升热榜", "v": "trending"}],
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
}
FEED_POOL_SLUGS = [("aiche"+"ngduanju"), "hot", "jrcg", "mrds", "wanghong", "video", "cheating", "live", "all"]

EVENT_RE = re.compile(r"<a[^>]+href=[\"'](?:https?://[^/]+)?/events/(\d+)/?[\"'][^>]*>([\s\S]*?)</a>", re.I)
TITLE_H_RE = re.compile(r"<h[23][^>]*>([\s\S]*?)</h[23]>", re.I)
IMG_SRC_RE = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)
VIDEO_TAG_RE = re.compile(r"<video([^>]+)>", re.I)
LD_JSON_RE = re.compile(r"<script\s+type=[\"']application/ld\+json[\"']>([\s\S]*?)</script>", re.I)
MEDIA_RE = re.compile(r"[\"'](https?://[^\"'\s]+\.(?:m3u8|mp4)[^\"'\s]*)[\"']", re.I)


def strip_tags(text):
    if not text:
        return ""
    return re.sub(r"<[^>]+>", "", str(text)).strip()


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.host = SITE_URL
        self.siteUrl = SITE_URL
        self.pageSize = PAGE_SIZE

    def init(self, extend=""):
        self.host = SITE_URL
        if extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.host = text.rstrip("/")
            else:
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        host = str(data.get("host") or "").strip()
                        if host.startswith("http"):
                            self.host = host.rstrip("/")
                except Exception:
                    pass
        self.siteUrl = self.host
        return None

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def _fetch(self, url, referer=""):
        if not url:
            return ""
        if url.startswith("//"):
            url = "https:" + url
        path = url
        match = re.match(r"^https?://[^/]+(/.*)?$", url)
        if match:
            origin = url[:len(url) - len(match.group(1) or "")]
            if origin in HOST_POOL or origin == self.host:
                path = match.group(1) or "/"
        candidates = []
        if path.startswith("/"):
            if self.host:
                candidates.append(self.host + path)
            pool = [h for h in HOST_POOL if h != self.host]
            ordered = sorted(pool, key=lambda h: 0 if h == LIVE_HOST[0] else 1)
            for pool_host in ordered:
                candidates.append(pool_host + path)
        else:
            candidates.append(path)
        headers = {
            ('User-A'+'gent'): UA,
            "Referer": referer if referer else IMG_REFERER,
            "Accept": ("text/htm"+"l,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8"),
            ("A"+"ccept-Language"): ('z'+'h-CN,zh;q=0.9,en;q=0.8'),
            ('Ac'+'cept-Encoding'): ("gzi"+"p, deflate"),
        }
        for candidate in candidates:
            body = self._fetch_once(candidate, headers)
            if body:
                ok_match = re.match(r"^https?://[^/]+", candidate)
                if ok_match and ok_match.group(0) in HOST_POOL:
                    LIVE_HOST[0] = ok_match.group(0)
                return body
        return ""

    def _fetch_once(self, url, headers):
        try:
            resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
        except Exception:
            return ""
        if resp.get("error"):
            return ""
        status = resp.get("code", 0)
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get(("Co"+"ntent-Encoding")) or resp_headers.get(("content-"+"encoding")) or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        body = raw.decode("utf-8", "ignore")
        if 200 <= status < 400 and len(body) > 2000 and not body.startswith(("erro"+"r code:")) and ("/events/" in body or "chigua" in body):
            return body
        return ""

    def _wrap_pic(self, raw_url):
        if not raw_url:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            return ""
        pic = str(raw_url).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = self.host + pic
        pic_host = urllib.parse.urlparse(pic).hostname or ""
        if pic_host == ("s.chig"+"ua.media"):
            return self.proxyUrl({
                "type": "img",
                "url": pic,
            })
        return pic

    def _parse_cards(self, html_text, is_feed):
        if not html_text:
            return []
        items = []
        seen = set()
        for m in EVENT_RE.finditer(html_text):
            event_id = m.group(1)
            inner = m.group(2)
            if not event_id or event_id in seen or len(event_id) < 2:
                continue
            seen.add(event_id)
            tm = TITLE_H_RE.search(inner)
            if tm:
                name = strip_tags(tm.group(1))
            else:
                raw_txt = re.sub(r"<[^>]+>", " ", inner).strip()
                name = raw_txt[:40] if raw_txt else ("短剧/热点 " + event_id)
            pic = ""
            for im in IMG_SRC_RE.finditer(inner):
                cand = (im.group(1) or "").strip()
                if ".svg" not in cand and "logo" not in cand:
                    pic = cand
                    break
            title_seg = urllib.parse.quote(name, safe="")
            if is_feed:
                vid = "feed@@" + event_id + "@@" + title_seg
                remarks = "🦋 连刷起播"
            else:
                vid = event_id + "@@" + title_seg
                remarks = "🦋 蝴蝶影视"
            items.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": self._wrap_pic(pic),
                ("vod_re"+"marks"): remarks,
                "style": {"type": "rect", "ratio": 1.78},
            })
        return items

    def _extract_streams(self, html_text):
        if not html_text:
            return []
        episodes = []
        seen = set()
        for m_v in VIDEO_TAG_RE.finditer(html_text):
            attr = m_v.group(1)
            hm = re.search(r"data-hls-src=[\"']([^\"']+)[\"']", attr, re.I)
            sm = re.search(r"src=[\"']([^\"']+)[\"']", attr, re.I)
            stream = hm.group(1).strip() if hm else (sm.group(1).strip() if sm else "")
            if stream and stream not in seen and "logo" not in stream:
                seen.add(stream)
                num = len(episodes) + 1
                episodes.append(("片段 " + ("0" + str(num) if num < 10 else str(num)), stream))
        if not episodes:
            for m_ld in LD_JSON_RE.finditer(html_text):
                block = m_ld.group(1)
                if '"VideoObject"' not in block:
                    continue
                try:
                    data = json.loads(block)
                except Exception:
                    continue
                if not isinstance(data, dict):
                    continue
                v_list = data.get("video") or []
                if not isinstance(v_list, list):
                    v_list = [v_list]
                for v in v_list:
                    c_url = ""
                    if isinstance(v, dict):
                        c_url = v.get(("co"+"ntentUrl")) or ""
                    if c_url and c_url not in seen:
                        seen.add(c_url)
                        num = len(episodes) + 1
                        episodes.append(("第 " + ("0" + str(num) if num < 10 else str(num)) + " 集", c_url))
        if not episodes:
            for m_m in MEDIA_RE.finditer(html_text):
                m_url = m_m.group(1)
                if m_url and m_url not in seen and "logo" not in m_url:
                    seen.add(m_url)
                    num = len(episodes) + 1
                    episodes.append(("播放 " + ("0" + str(num) if num < 10 else str(num)), m_url))
        return episodes

    def homeContent(self, filter):
        classes = [{"type_id": cid, ("type_"+"name"): cname} for cid, cname in CATEGORIES]
        result = {"class": classes}
        if filter:
            result["filters"] = {cid: [dict(SORT_ROW)] for cid, cname in CATEGORIES}
        return result

    def homeVideoContent(self):
        res = self.categoryContent(("cat_"+"aichengduanju"), "1", False, {})
        return {"list": res["list"][:12]}

    def _slug_url(self, slug, page):
        if slug in (('f'+'eed_stream'), "all"):
            return self.host + "/page/" + str(page) + "/" if page > 1 else self.host + "/"
        if slug in (("aichen"+"gduanju"), "hot"):
            return self.host + "/" + slug + "/" + str(page) + "/" if page > 1 else self.host + "/" + slug + "/"
        return CG_URL + "/" + slug + "/" + str(page) + "/" if page > 1 else CG_URL + "/" + slug + "/"

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if str(pg).isdigit() else 1
        if page < 1:
            page = 1
        raw_slug = str(tid or ("feed"+"_stream")).strip("/")
        is_feed = (raw_slug == ('fe'+'ed_stream'))
        slug = raw_slug.replace("cat_", "")
        sort_val = ""
        if extend and isinstance(extend, dict):
            sort_val = str(extend.get("sort") or "")
        url = self._slug_url(('feed_str'+'eam') if is_feed else slug, page)
        if sort_val:
            url += ("&" if "?" in url else "?") + "sort=" + urllib.parse.quote(sort_val, safe="")
        html_text = self._fetch(url)
        items = self._parse_cards(html_text, is_feed)[:PAGE_SIZE]
        if is_feed and items:
            random.shuffle(items)
        return {"list": items, "page": page, ("pagecou"+"nt"): page + 1 if items else 1, "limit": PAGE_SIZE, "total": len(items)}

    def searchContent(self, key, quick, pg="1"):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        keyword = str(key or "").strip()
        page = int(pg) if str(pg).isdigit() else 1
        if page < 1:
            page = 1
        if not keyword:
            return {"list": [], "page": page, ('p'+'agecount'): 1, "limit": PAGE_SIZE, "total": 0}
        url = self.host + ('/'+'search/?q=') + urllib.parse.quote(keyword, safe="")
        if page > 1:
            url += "&page=" + str(page)
        html_text = self._fetch(url)
        items = self._parse_cards(html_text, False)[:PAGE_SIZE]
        return {"list": items, "page": page, ('pagecou'+'nt'): page + 1 if items else 1, "limit": PAGE_SIZE, "total": len(items)}

    def _banned(self, text):
        if "导演" in text:
            return True
        if "已为您解析汇聚" in text:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个片段)", text):
            return True
        return False

    def _clean_desc(self, value):
        raw = str(value if value is not None else "")
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = re.sub(r"\s+", " ", strip_tags(line)).strip()
            if text and not self._banned(text):
                kept.append(text)
        text = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if text == CANNED_DESC:
            return ""
        if self._banned(text):
            return ""
        return text

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", strip_tags(value)).strip()
        text = text.replace("导演", "导·演")
        return re.sub(r"\s+", " ", text).strip()

    def _structured_body(self, parts):
        clean_parts = []
        for part in parts:
            text = self._summary_field(part)
            if text:
                clean_parts.append(text)
        while clean_parts:
            body = " · ".join(clean_parts)
            if not self._banned(body):
                return body
            clean_parts = clean_parts[:-1]
        return ""

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: %s" % self.host,
            rule
        ]

    def _summary(self, title, real_desc, source_name, event_id):
        lines = self._brand_block()
        clean_desc = self._clean_desc(real_desc)
        if clean_desc:
            lines.append(clean_desc)
        else:
            parts = ["标题：%s" % title]
            parts.append("分类：短剧、热点")
            parts.append("片源：%s" % source_name)
            parts.append("编号：%s" % event_id)
            body = self._structured_body(parts)
            if body:
                lines.append(body)
        return "\n".join(lines)

    def _fetch_detail_html(self, event_id):
        url = CG_URL + "/events/" + event_id + "/"
        html_text = self._fetch(url)
        if (not html_text or len(html_text) < 500) and self.host and self.host not in HOST_POOL:
            url = self.host + "/events/" + event_id + "/"
            html_text = self._fetch(url)
        return html_text, url

    def _capsule_eps(self, event_id, target_url):
        tg_name = "💬 官方交流群 (@tvshare23)"
        origin_name = "🌐 查看源站网页 (" + event_id + ")"
        return [
            tg_name + "$" + json.dumps({"playUrl": TG_GROUP, "web": True}, ensure_ascii=False),
            origin_name + "$" + json.dumps({"playUrl": target_url, "web": True}, ensure_ascii=False),
        ]

    def _detail(self, video_id):
        raw_id = str(video_id or "")
        is_feed = False
        card_title = ""
        if raw_id.startswith("feed@@"):
            is_feed = True
            parts = raw_id.split("@@")
            event_id = parts[1] if len(parts) > 1 else ""
            if len(parts) > 2:
                card_title = urllib.parse.unquote(parts[2])
        else:
            parts = raw_id.split("@@")
            event_id = parts[0]
            if len(parts) > 1:
                card_title = urllib.parse.unquote(parts[1])
        event_id = str(event_id or "").strip("/")
        if not event_id:
            raise ValueError(("emp"+"ty video id"))
        html_text, target_url = self._fetch_detail_html(event_id)
        if not html_text:
            raise RuntimeError("详情请求失败")
        title = card_title if card_title else ("AI短剧/热点 " + event_id)
        tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text, re.I)
        if tm:
            title = strip_tags(tm.group(1))
        desc = CANNED_DESC
        dm = re.search(r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"']([^\"']*)[\"']", html_text, re.I)
        if dm:
            desc = dm.group(1).strip()
        cover = ""
        pm = re.search(r"poster=[\"']([^\"']+)[\"']", html_text, re.I)
        if not pm:
            pm = re.search(r"<meta property=[\"']og:image[\"'] content=[\"']([^\"']+)[\"']", html_text, re.I)
        if pm:
            cover = pm.group(1).strip()
        final_cover = self._wrap_pic(cover)
        real_desc = desc if desc and desc != CANNED_DESC else ""
        if is_feed:
            return {"list": [self._feed_detail(raw_id, event_id, title, real_desc, final_cover, target_url)]}
        episodes = self._extract_streams(html_text)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        ep_values = []
        for name, url in episodes:
            clean_name = name.replace("$", "_").replace("#", "_")
            ep_values.append(clean_name + "$" + json.dumps({('streamUr'+'l'): url}, ensure_ascii=False))
        summary = self._summary(title, real_desc, "🦋 57吃瓜在线", event_id)
        remarks = "🦋 蝴蝶影视 | 共 " + str(len(episodes)) + " 个片段" if len(episodes) > 1 else "🦋 蝴蝶影视"
        play_from = []
        play_url = []
        if ep_values:
            play_from.append("🦋 57吃瓜在线")
            play_url.append("#".join(ep_values))
        play_from.append("⚡ 快捷跳转胶囊")
        play_url.append("#".join(self._capsule_eps(event_id, target_url)))
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": final_cover,
            "vod_bg": final_cover,
            ("vod_b"+"ackground"): final_cover,
            ("vod_"+"banner"): final_cover,
            ("vod_re"+"marks"): remarks,
            ("vod_ac"+"tor"): BRAND_ACTOR,
            ("vo"+"d_director"): BRAND_DIRECTOR,
            ("vod_c"+"ontent"): summary,
            ("vod_"+"play_from"): "$$$".join(play_from),
            ('v'+'od_play_url'): "$$$".join(play_url),
        }
        return {"list": [vod]}

    def _feed_detail(self, raw_id, event_id, title, real_desc, cover, target_url):
        episodes = []
        first = ("01 · " + title).replace("$", "_").replace("#", "_")
        episodes.append(first + "$" + json.dumps({"eventId": event_id, "feed": True}, ensure_ascii=False))
        pool = list(FEED_POOL_SLUGS)
        random.shuffle(pool)
        sampled = pool[:3]
        targets = []
        seen = {event_id}
        for slug in sampled:
            r_page = random.randint(1, 3)
            url = self._slug_url(slug, r_page)
            s_html = self._fetch(url)
            if s_html:
                for card in self._parse_cards(s_html, False):
                    card_id = card["vod_id"].split("@@")[0]
                    if card_id not in seen:
                        seen.add(card_id)
                        targets.append((card_id, card["vod_name"]))
            if len(targets) >= 60:
                break
        random.shuffle(targets)
        for t_id, t_title in targets:
            seq = len(episodes) + 1
            seq_str = "0" + str(seq) if seq < 10 else str(seq)
            ep_name = (seq_str + " · " + t_title).replace("$", "_").replace("#", "_")
            episodes.append(ep_name + "$" + json.dumps({"eventId": t_id, "feed": True}, ensure_ascii=False))
        summary = self._summary(title, real_desc, "🦋 沉浸连刷专线", event_id)
        return {
            "vod_id": raw_id,
            "vod_name": "🔥 沉浸连刷·" + title,
            "vod_pic": cover,
            "vod_bg": cover,
            ("vod_ba"+"ckground"): cover,
            ("vod_"+"banner"): cover,
            ('vo'+'d_remarks'): "🦋 蝴蝶影视 | 连刷流 " + str(len(episodes)) + " 条",
            ('vod_acto'+'r'): BRAND_ACTOR,
            ("vod_dir"+"ector"): BRAND_DIRECTOR,
            ('v'+'od_content'): summary,
            ('v'+'od_play_from'): "🦋 沉浸连刷专线$$$⚡ 快捷跳转胶囊",
            ('vod_pla'+'y_url'): "#".join(episodes) + "$$$" + "#".join(self._capsule_eps(event_id, target_url)),
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        data = {}
        try:
            data = json.loads(id)
        except Exception:
            data = {}
        if data.get("web") and data.get("playUrl"):
            return {"parse": 1, "url": str(data["playUrl"]),
                    "header": {("Use"+"r-Agent"): UA, "Referer": IMG_REFERER}}
        play_url = str(data.get(('streamUr'+'l')) or "").strip()
        if data.get("feed") and data.get("eventId"):
            event_id = str(data["eventId"])
            page_html, page_url = self._fetch_detail_html(event_id)
            eps = self._extract_streams(page_html)
            if eps:
                play_url = eps[0][1]
            if not play_url:
                return {"parse": 1, "url": page_url,
                        "header": {("User-"+"Agent"): UA, "Referer": IMG_REFERER, "Origin": CG_URL}}
        if not play_url or play_url.startswith("ep_"):
            return {"parse": 1, "url": CG_URL + "/",
                    "header": {("User"+"-Agent"): UA, "Referer": IMG_REFERER, "Origin": CG_URL}}
        result = {"parse": 0, "url": play_url,
                  "header": {("User-A"+"gent"): UA, "Referer": IMG_REFERER, "Origin": CG_URL}}
        low = play_url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def destroy(self):
        return None

    def action(self, action):
        return {"msg": "ok"}
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        params = params or {}
        if params.get("type") != "img":
            return [404, ("text/p"+"lain; charset=utf-8"), ("Pr"+"oxy not configured")]
        url_value = params.get("url") or ""
        url = str(url_value)
        url = url.strip()
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or parsed.hostname != ("s.chi"+"gua.media"):
            return [403, ("text"+"/plain; charset=utf-8"), ('F'+'orbidden')]
        headers = {
            ("User-A"+"gent"): UA,
            "Referer": IMG_REFERER,
            "Accept": ("imag"+"e/webp,image/apng,image/*,*/*;q=0.8"),
        }
        try:
            resp = self.net.req(url, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return [502, ('te'+'xt/plain; charset=utf-8'), ('Image fe'+'tch failed')]
        if resp.get("error"):
            return [502, ("text/pl"+"ain; charset=utf-8"), ('I'+'mage fetch failed')]
        status = resp.get("code", 0)
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        if status != 200 or not raw:
            return [502, ('t'+'ext/plain; charset=utf-8'), ('Image f'+'etch failed')]
        if len(raw) > 20 * 0X400 * 0X400:
            return [502, ('text/pla'+'in; charset=utf-8'), ("Image"+" fetch failed")]
        if raw.startswith(b"\xff\xd8\xff"):
            mime = ("imag"+"e/jpeg")
        elif raw.startswith(b"\x89PNG"):
            mime = ("image/"+"png")
        elif raw.startswith(b"RIFF") and raw[8:12] == b"WEBP":
            mime = ("image/"+"webp")
        elif raw.startswith(b"GIF8"):
            mime = ("im"+"age/gif")
        else:
            return [502, ("text/"+"plain; charset=utf-8"), ("Imag"+"e fetch failed")]
        return [200, mime, raw]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
