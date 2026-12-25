# 暴风资源 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import re
import json
import gzip
import zlib
import urllib.parse
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 30


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    CLASSES = [
        ("21", "动作片"), ("22", "喜剧片"), ("23", "恐怖片"), ("24", "科幻片"),
        ("25", "爱情片"), ("26", "剧情片"), ("27", "战争片"), ("28", "纪录片"),
        ("29", "理论片"), ("31", "国产剧"), ("32", "欧美剧"), ("33", "香港剧"),
        ("34", "韩国剧"), ("35", "台湾剧"), ("36", "日本剧"), ("37", "海外剧"),
        ("38", "泰国剧"), ("40", "国产动漫"), ("41", "日韩动漫"), ("42", "欧美动漫"),
        ("43", "港台动漫"), ("44", "海外动漫"), ("46", "大陆综艺"), ("47", "港台综艺"),
        ("48", "日韩综艺"), ("49", "欧美综艺"), ("50", "动画片"), ("51", "电影解说"),
        ("52", "预告片"), ("54", "足球"), ("55", "篮球"), ("56", "网球"),
        ("57", "斯诺克"), ("58", "短剧大全"), ("59", "重生民国"), ("60", "穿越年代"),
        ("61", "现代言情"), ("62", "反转爽文"), ("63", "女恋总裁"), ("64", "闪婚离婚"),
        ("65", "都市脑洞"), ("66", "古装仙侠"), ("67", "福利"), ("68", "AI漫剧")
    ]
    YEARS = [str(y) for y in range(2026, 1989, -1)]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "暴风资源"
        self.siteUrl = "http://bfzyapi.com"
        self.apiPath = "/api.php/provide/vod/"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _enc(self, value):
        return quote(str(value if value is not None else ""), safe="")

    def _decode_body(self, resp):
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        resp_headers = resp.get("headers") or {}
        enc = ""
        if isinstance(resp_headers, dict):
            enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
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
        return raw.decode("utf-8", errors="ignore")

    def _fetch(self, url, ua=None, method="GET", data=None, headers=None, tries=2):
        h = {"Accept-Encoding": "gzip, deflate", "Connection": "keep-alive"}
        if ua:
            h["User-Agent"] = ua
        if headers:
            h.update(headers)
        options = {"headers": h, "timeout": TIMEOUT_MS, "buffer": 3, "cookie": True}
        if data is not None:
            options["method"] = method
            options["body"] = list(data)
        last = ""
        for i in range(tries):
            try:
                resp = self.net.req(url, options)
            except Exception:
                last = ""
                if i < tries - 1:
                    self.net.sleep(500)
                continue
            if resp.get("error"):
                last = ""
                if i < tries - 1:
                    self.net.sleep(500)
                continue
            code = resp.get("code", 0)
            text = self._decode_body(resp)
            if code != 429 and code < 500:
                return code, text
            last = text
            if i < tries - 1:
                self.net.sleep(500)
        return 0, last

    def _api(self, query):
        url = self.siteUrl + self.apiPath + query
        code, text = self._fetch(url, ua=self.ua, headers={"Referer": self.siteUrl + "/", "Accept": "application/json"})
        if code != 200:
            raise ValueError("HTTP %s" % code)
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("bad json")
        if data.get("code") is not None and int(data.get("code")) != 1:
            raise ValueError("api code %s" % data.get("code"))
        return data

    def _clean(self, value):
        text = str(value if value is not None else "")
        text = re.sub(r"<[^>]+>", "", text)
        text = text.replace("&amp;", "&").replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", text).strip()

    def _count_copy(self, text):
        if "解析汇聚" in text:
            return True
        return bool(re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text))

    def _banned(self, text):
        if "导演" in text:
            return True
        return self._count_copy(text)

    def _clean_desc(self, value):
        raw = re.sub(r"<br\s*/?>", "\n", str(value or ""), flags=re.I)
        kept = []
        for line in re.split(r"[\r\n]+", raw):
            text = self._clean(line)
            if not text:
                continue
            if self._banned(text):
                continue
            kept.append(text)
        body = re.sub(r"\s+", " ", " ".join(kept)).strip()
        if body in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介"):
            return ""
        if self._banned(body):
            return ""
        return body

    def _summary_field(self, value):
        text = self._clean(value)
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
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary(self, desc, parts):
        lines = self._brand_block()
        body = self._clean_desc(desc)
        if not body:
            body = self._structured_body(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _card(self, row):
        if not isinstance(row, dict):
            return None
        vid = str(row.get("vod_id") or "")
        title = self._clean(row.get("vod_name") or "")
        if not vid or not title:
            return None
        remarks = self._clean(row.get("vod_remarks") or "")
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": row.get("vod_pic") if isinstance(row.get("vod_pic"), str) else "",
            "vod_remarks": format_remarks(self.brandName, remarks),
            "style": {"type": "rect", "ratio": 0.70}
        }

    def _cards(self, rows):
        out = []
        seen = set()
        for row in rows or []:
            card = self._card(row)
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                out.append(card)
        return out

    def _result(self, data, page):
        cards = self._cards(data.get("list") or [])
        try:
            pagecount = int(data.get("pagecount") or 0)
        except Exception:
            pagecount = 0
        try:
            total = int(data.get("total") or 0)
        except Exception:
            total = 0
        if not cards:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if pagecount < 1:
            pagecount = page + 1 if len(cards) >= 20 else page
        return {"list": cards, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        return page if page >= 1 else 1

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name in self.CLASSES]
        result = {"class": classes}
        if filter:
            year_values = [{"n": "全部", "v": ""}] + [{"n": y, "v": y} for y in self.YEARS]
            result["filters"] = {}
            for tid, name in self.CLASSES:
                result["filters"][tid] = [{"key": "year", "name": "按年份", "init": "", "value": year_values}]

        return result

    def homeVideoContent(self):
        try:
            data = self._api("?ac=videolist&pg=1")
        except Exception:
            return {"list": []}
        return {"list": self._cards(data.get("list") or [])}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        valid = [t for t, n in self.CLASSES]
        if str(tid) not in valid:
            return self._empty(page)
        year = ""
        if isinstance(extend, dict):
            cand = str(extend.get("year") or "")
            if cand in self.YEARS:
                year = cand

        query = "?ac=videolist&t=" + self._enc(tid) + "&pg=" + str(page)
        if year:
            query += "&year=" + year

        try:
            data = self._api(query)
        except Exception:
            return self._empty(page)
        return self._result(data, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = self._clean(key or "")
        if not keyword:
            return self._empty(page)
        try:
            data = self._api("?ac=videolist&wd=" + self._enc(keyword) + "&pg=" + str(page))
        except Exception:
            return self._empty(page)
        return self._result(data, page)


    def _parse_play(self, play_url, play_from):
        sources = []
        if not play_url:
            return sources
        line_texts = str(play_url).split("$$$")
        from_names = str(play_from or "").split("$$$")
        for li, line_text in enumerate(line_texts):
            eps = []
            for seg in line_text.split("#"):
                if not seg:
                    continue
                at = seg.find("$")
                if at == -1:
                    name, url = "第%s集" % (len(eps) + 1), seg
                else:
                    name, url = seg[:at] or ("第%s集" % (len(eps) + 1)), seg[at + 1:]
                if not url or not url.startswith("http"):
                    continue
                name = name.replace("$", "_").replace("#", "_")
                eps.append((name, url))
            if not eps:
                continue
            if len(line_texts) > 1:
                fn = self._clean(from_names[li] if li < len(from_names) else "")
                sname = "默认线路·" + (fn if fn else str(li + 1))
            else:
                sname = self.lineName
            sources.append((sname, eps))
        return sources

    def _detail_row(self, vid):
        data = self._api("?ac=videolist&ids=" + self._enc(vid))
        rows = data.get("list") or []
        if not rows:
            raise ValueError("未找到该影片")
        return rows[0]

    def _detail(self, video_id):
        vid = str(video_id or "")
        if not vid:
            raise ValueError("empty video id")
        x = self._detail_row(vid)
        title = self._clean(x.get("vod_name") or "")
        if not title:
            raise ValueError("影片标题缺失")
        sources = self._parse_play(x.get("vod_play_url") or "", x.get("vod_play_from") or "")
        if not sources:
            raise ValueError("该影片暂无播放线路")
        play_from = []
        play_url = []
        for li, (sname, eps) in enumerate(sources):
            play_from.append(sname)
            parts = []
            for idx, (name, url) in enumerate(eps):
                value = json.dumps({"vid": vid, "li": li, "idx": idx}, separators=(",", ":"))
                parts.append("%s$%s" % (name, value))
            play_url.append("#".join(parts))
        cat_name = self._clean(x.get("type_name") or "")
        structured = ["标题：%s" % title]
        if cat_name:
            structured.append("分类：%s" % cat_name)
        structured.append("片源：%s" % play_from[0])
        structured.append("编号：%s" % vid)
        remarks = self._clean(x.get("vod_remarks") or "")
        poster = x.get("vod_pic") if isinstance(x.get("vod_pic"), str) else ""
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, remarks),
            "vod_content": self._summary(x.get("vod_content") or "", structured),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url)
        }
        if cat_name:
            vod["type_name"] = cat_name
        if x.get("vod_year"):
            vod["vod_year"] = str(x["vod_year"])
        return {"list": [vod]}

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

    def _play_result(self, url, headers):
        result = {"parse": 0, "url": url, "header": headers}
        path = urlsplit(str(url or "")).path.lower()
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        text = str(id or "").strip()
        ref = {}
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    ref = parsed
            except Exception:
                ref = {}
        headers = {"User-Agent": self.ua, "Referer": self.siteUrl + "/"}
        vid = str(ref.get("vid") or "")
        if not vid:
            if text and not text.startswith("{"):
                return self._play_result(text, headers)
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        try:
            li = int(ref.get("li") or 0)
            idx = int(ref.get("idx"))
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        try:
            x = self._detail_row(vid)
            sources = self._parse_play(x.get("vod_play_url") or "", x.get("vod_play_from") or "")
            url = sources[li][1][idx][1]
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放信息获取失败"}

        return self._play_result(url, headers)

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

