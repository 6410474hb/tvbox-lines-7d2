# 萝莉社 FongMi 蜘蛛 v1.0.0（Butterfly，2026-12-03）
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 8000

import re
import json
import gzip
import zlib
from urllib.parse import quote, unquote


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_label(text):
    if not text:
        return ""
    t = re.sub(r'<[^>]+>', '', str(text))
    t = re.sub(r'[\r\n\t\$\#]+', ' ', t).strip()
    return t[:24]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "萝莉社"
        self.siteUrl = "https://app-1.xx16x.shop"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _fetch(self, target_url, data=None, referer="", headers_custom=None):
        if not target_url:
            return {"code": 0, "text": "", "bytes": b"", "err": "", "final_url": ""}
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url

        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive"
        }
        if headers_custom:
            headers.update(headers_custom)

        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        if data is not None:
            options["method"] = "POST"
            if isinstance(data, dict):
                options["postType"] = "form"
                options["data"] = data
                headers["X-Requested-With"] = "XMLHttpRequest"
            elif isinstance(data, str):
                options["body"] = data
            elif isinstance(data, bytes):
                options["body"] = list(data)

        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(target_url, options)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {"code": code, "text": text, "bytes": b"", "err": "HTTP %s" % code, "final_url": target_url}
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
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
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {"code": code, "text": text, "bytes": raw, "err": "", "final_url": target_url}

        return {"code": -1, "text": "", "bytes": b"", "err": last_err, "final_url": target_url}

    def _clean_m3u8_url(self, raw_str):
        if not raw_str:
            return ""
        m = re.search(r'(https?://(?:(?!localhost|127\.0\.0\.1)[^\s"\'\$<>])+\.m3u8[^\s"\'\$<>]*)', raw_str)
        if m:
            return m.group(1).replace("\\u002F", "/").replace("\\/", "")
        return ""

    def _extract_stream_from_html(self, html, page_url):
        prev_m = re.search(r'data-preview=["\']([^"\']+\.m3u8[^"\']*)["\']', html, re.I)
        if prev_m:
            return self._clean_m3u8_url(prev_m.group(1))

        src_m = re.search(r'<(?:source|video)[^>]+src=["\']([^"\']+\.m3u8[^"\']*)["\']', html, re.I)
        if src_m:
            return self._clean_m3u8_url(src_m.group(1))

        var_m = re.search(r'(?:videoUrl|playUrl|hlsUrl|url|source|path)\s*[:=]\s*["\']([^"\']+\.m3u8[^"\']*)["\']', html, re.I)
        if var_m:
            return self._clean_m3u8_url(var_m.group(1))

        all_m3u8 = re.findall(r'https?://[^\s"\'\$<>]+\.m3u8[^\s"\'\$<>]*', html)
        for cand in all_m3u8:
            clean = self._clean_m3u8_url(cand)
            if clean:
                return clean
        return ""

    def _parse_card_list(self, html):
        cards = []
        raw_blocks = re.findall(r'(<a[^>]+href=["\'](?:/|\./)?\?play-\d+-\d+-\.html["\'][\s\S]*?</a>)', html, re.I)
        seen_ids = set()

        for block in raw_blocks:
            href_m = re.search(r'href=["\']([^"\']*\?play-(\d+)-\d+-\.html)["\']', block, re.I)
            if not href_m:
                continue
            vod_id = href_m.group(2).strip()

            if vod_id in seen_ids:
                continue
            seen_ids.add(vod_id)

            img_m = re.search(r'(?:data-original|data-src|data-echo|src)=["\']([^"\']+)["\']', block, re.I)
            pic = img_m.group(1).strip() if img_m else ""
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = self.siteUrl + pic

            title_m = re.search(r'(?:alt|title)=["\']([^"\']+)["\']', block, re.I)
            name = ""
            if title_m:
                name = title_m.group(1).strip()
            if not name:
                text_clean = re.sub(r'<[^>]+>', '', block).strip()
                lines = [l.strip() for l in text_clean.split("\n") if l.strip()]
                name = lines[0] if lines else "视频"

            remarks_m = re.search(r'<span[^>]+class=["\'][^"\']*(?:duration|remarks|time|hd|tag)[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            raw_remarks = re.sub(r'<[^>]+>', '', remarks_m.group(1)).strip() if remarks_m else ""

            cards.append({
                "vod_id": vod_id,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": format_remarks("影视", raw_remarks),
                "style": {"type": "rect", "ratio": 1.78}
            })

        return cards

    def homeContent(self, filter):
        classes = [
            {"type_id": "抖音", "type_name": "抖音"},
            {"type_id": "吃瓜", "type_name": "吃瓜"},
            {"type_id": "国产", "type_name": "国产"},
            {"type_id": "情色", "type_name": "情色"},
            {"type_id": "师生", "type_name": "师生"},
            {"type_id": "美腿", "type_name": "美腿"},
            {"type_id": "硬核", "type_name": "硬核"},
            {"type_id": "字幕", "type_name": "字幕"},
            {"type_id": "有码", "type_name": "有码"},
            {"type_id": "制服", "type_name": "制服"},
            {"type_id": "写真", "type_name": "写真"},
            {"type_id": "捆绑", "type_name": "捆绑"},
            {"type_id": "自淫", "type_name": "自淫"},
            {"type_id": "亚洲", "type_name": "亚洲"},
            {"type_id": "人妖", "type_name": "人妖"},
            {"type_id": "无码", "type_name": "无码"},
            {"type_id": "传媒", "type_name": "传媒"},
            {"type_id": "私拍", "type_name": "私拍"},
            {"type_id": "中文", "type_name": "中文"},
            {"type_id": "日本", "type_name": "日本"},
            {"type_id": "欧美", "type_name": "欧美"},
            {"type_id": "乱伦", "type_name": "乱伦"},
            {"type_id": "动漫", "type_name": "动漫"},
            {"type_id": "伦理", "type_name": "伦理"},
            {"type_id": "萝莉", "type_name": "萝莉"},
            {"type_id": "重口", "type_name": "重口"},
            {"type_id": "偷拍", "type_name": "偷拍"},
            {"type_id": "情侣", "type_name": "情侣"},
            {"type_id": "幼齿", "type_name": "幼齿"},
            {"type_id": "三级", "type_name": "三级"},
            {"type_id": "主播", "type_name": "主播"},
            {"type_id": "明星", "type_name": "明星"},
            {"type_id": "女优", "type_name": "女优"},
            {"type_id": "网红", "type_name": "网红"},
            {"type_id": "自拍", "type_name": "自拍"},
            {"type_id": "精品", "type_name": "精品"},
            {"type_id": "网曝", "type_name": "网曝"},
            {"type_id": "卡通", "type_name": "卡通"},
            {"type_id": "素人", "type_name": "素人"},
            {"type_id": "颜射", "type_name": "颜射"},
            {"type_id": "同性", "type_name": "同性"},
            {"type_id": "丝袜", "type_name": "丝袜"},
            {"type_id": "群交", "type_name": "群交"},
            {"type_id": "人妻", "type_name": "人妻"},
            {"type_id": "新人", "type_name": "新人"},
            {"type_id": "熟女", "type_name": "熟女"},
            {"type_id": "巨乳", "type_name": "巨乳"},
            {"type_id": "换脸", "type_name": "换脸"},
            {"type_id": "探花", "type_name": "探花"},
            {"type_id": "少女", "type_name": "少女"},
            {"type_id": "独家", "type_name": "独家"},
            {"type_id": "美女", "type_name": "美女"},
            {"type_id": "黑料", "type_name": "黑料"},
            {"type_id": "直播", "type_name": "直播"},
            {"type_id": "韩国", "type_name": "韩国"},
            {"type_id": "专区", "type_name": "专区"},
            {"type_id": "暗网", "type_name": "暗网"},
            {"type_id": "解说", "type_name": "解说"},
            {"type_id": "VR", "type_name": "VR"},
            {"type_id": "sm", "type_name": "sm"}
        ]

        sort_values = [
            {"n": "默认排序", "v": ""},
            {"n": "最新点播", "v": "db"},
            {"n": "最多点击", "v": "h"},
            {"n": "最多弹幕", "v": "d"},
            {"n": "最新弹幕", "v": "dt"},
            {"n": "最多评论", "v": "p"},
            {"n": "最新评论", "v": "pt"},
            {"n": "最多收藏", "v": "s"},
            {"n": "最新收藏", "v": "st"},
            {"n": "最多点赞", "v": "z"},
            {"n": "最新点赞", "v": "zt"}
        ]

        filters = {}
        for c in classes:
            filters[c["type_id"]] = [
                {
                    "key": "rq",
                    "name": "排序",
                    "init": "",
                    "value": sort_values
                }
            ]

        result = {"class": classes}
        if filter:
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        res = self._fetch(self.siteUrl + "/")
        cards = self._parse_card_list(res.get("text", ""))
        return {"list": cards[:16]}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        sort_key = ""
        if isinstance(extend, dict):
            sort_key = extend.get("rq", "")

        cat_encoded = quote(str(tid).strip())
        if page == 1:
            req_url = "%s/?fenlei=%s" % (self.siteUrl, cat_encoded)
        else:
            req_url = "%s/?fenlei=%s-%d.html" % (self.siteUrl, cat_encoded, page)

        if sort_key:
            req_url += ("&rq=%s" % sort_key)

        res = self._fetch(req_url)
        cards = self._parse_card_list(res.get("text", ""))

        if not cards:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }

        return {
            "list": cards,
            "page": page,
            "pagecount": page + 1,
            "limit": len(cards),
            "total": 0
        }

    def _detail(self, video_id):
        target_id = str(video_id).strip()
        detail_url = "%s/?play-%s-1-.html" % (self.siteUrl, target_id)

        res = self._fetch(detail_url)
        html = res.get("text", "")
        if res.get("err") or not html:
            raise ValueError("未找到该影片")

        title_m = re.search(r'<title>(.*?)</title>', html, re.I)
        raw_title = title_m.group(1).split("-在线播放")[0].strip() if title_m else "超清正片"

        desc = ""
        desc_m = re.search(r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']', html, re.I)
        if desc_m:
            desc = desc_m.group(1).strip()

        main_stream = self._extract_stream_from_html(html, detail_url)
        first_payload = "%s@@@%s" % (main_stream if main_stream else target_id, quote(raw_title))
        episodes = ["正片$%s" % first_payload]

        rec_matches = re.findall(r'<a[^>]+href=["\'](?:/|\./)?\?play-(\d+)-\d+-\.html["\'][^>]*>([\s\S]*?)</a>', html, re.I)
        seen_rec = set([target_id])
        rec_idx = 1
        rec_names = []

        for rec_id, inner in rec_matches:
            if rec_id in seen_rec:
                continue
            seen_rec.add(rec_id)

            t_m = re.search(r'(?:alt|title)=["\']([^"\']+)["\']', inner)
            rec_title = t_m.group(1) if t_m else re.sub(r'<[^>]+>', '', inner).strip()
            rec_title = clean_label(rec_title)

            if not rec_title or len(rec_title) < 2:
                continue

            rec_names.append(rec_title)
            ep_payload = "%s@@@%s" % (rec_id, quote(rec_title))
            episodes.append("%02d·%s$%s" % (rec_idx, rec_title, ep_payload))
            rec_idx += 1
            if rec_idx > 24:
                break

        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        if desc:
            vod_content = "\n".join(brand_lines) + "\n" + desc
        else:
            fallback_lines = [
                "标题：" + raw_title,
                "片源：" + self.siteUrl,
                "编号：" + target_id,
            ]
            if rec_names:
                fallback_lines.append("相关推荐：")
                for i, t in enumerate(rec_names[:6]):
                    fallback_lines.append("%d. %s" % (i + 1, t))
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(fallback_lines)

        vod = {
            "vod_id": target_id,
            "vod_name": raw_title,
            "vod_pic": "",
            "vod_bg": "",
            "vod_background": "",
            "vod_banner": "",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks("影视", "全%s集" % len(episodes)),
            "vod_content": vod_content,
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "未找到该影片"
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片"
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_val = str(id).strip()
        target = raw_val
        desc_title = ""

        if "@@@" in raw_val:
            parts = raw_val.split("@@@", 1)
            target = parts[0]
            desc_title = unquote(parts[1])

        real_stream = ""
        if ".m3u8" in target.lower() or ".mp4" in target.lower():
            real_stream = target
        else:
            detail_url = "%s/?play-%s-1-.html" % (self.siteUrl, target)
            res = self._fetch(detail_url)
            html = res.get("text", "")
            real_stream = self._extract_stream_from_html(html, detail_url)

        if not real_stream:
            return {
                "parse": 0,
                "msg": "未找到可播放地址"
            }

        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }

        result = {
            "parse": 0,
            "playUrl": "",
            "url": real_stream,
            "header": headers
        }
        if desc_title:
            result["desc"] = desc_title
        low = real_stream.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

