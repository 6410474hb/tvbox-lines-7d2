# 乱伦伊甸园 FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import gzip
import re
import zlib
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    HOST = "https://yan.llydy53.cc"
    PREFIX = "/rk.php"
    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    TIMEOUT_MS = 8000
    PAGE_LIMIT = 27
    BRAND = "影视"
    ACTOR = "TG群: @channel"
    DIRECTOR = "影视"
    PLAY_FROM = "默认线路"

    CATS = [
        {
            "type_id": "10019",
            "type_name": "国产精品",
        },
        {
            "type_id": "10020",
            "type_name": "国产传媒",
        },
        {
            "type_id": "10021",
            "type_name": "黑料吃瓜",
        },
        {
            "type_id": "10015",
            "type_name": "亚洲有码",
        },
        {
            "type_id": "10016",
            "type_name": "亚洲无码",
        },
        {
            "type_id": "10018",
            "type_name": "中字字幕",
        },
        {
            "type_id": "10017",
            "type_name": "激情欧美",
        },
        {
            "type_id": "10022",
            "type_name": "成人动漫",
        },
        {
            "type_id": "10023",
            "type_name": "三级伦理",
        },
        {
            "type_id": "10024",
            "type_name": "巨乳美乳",
        },
        {
            "type_id": "10026",
            "type_name": "强奸乱伦",
        },
        {
            "type_id": "10027",
            "type_name": "少女萝莉",
        },
        {
            "type_id": "10028",
            "type_name": "制服丝袜",
        },
        {
            "type_id": "10029",
            "type_name": "人妻熟女",
        },
    ]

    def init(self, extend=""):
        self.extend = extend or ""
        self.host = self.HOST
        if self.extend:
            if self.extend.startswith("http"):
                self.host = self.extend.rstrip("/")
            else:
                self.host = self.extend
        self.siteUrl = self.host
        self.base = self.host + self.PREFIX
        self.headers = {
            "User-Agent": self.UA,
            "Referer": self.host + "/",
            "Connection": "keep-alive",
            "Accept-Encoding": "gzip, deflate",
        }
        self._cat_seen = {}
        self._search_seen = {}
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".avi",
            ".ts",
            ".mpd",
        )
        for suffix in suffixes:
            if suffix in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def _fetch(self, url, retries=2):
        for attempt in range(retries + 1):
            if attempt > 0:
                self.net.sleep(1000)
            try:
                resp = self.net.req(url, {
                    "headers": self.headers,
                    "timeout": self.TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True,
                })
            except Exception:
                continue
            if resp.get("error"):
                continue
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
            if raw[:2] == b"\x1f\x8b" or enc == "gzip":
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
            text = raw.decode("utf-8", "ignore")
            if code == 200 and len(text) > 500:
                return text
        return ""

    def _fix(self, u):
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.host + u
        return u

    def _clean_episode(self, name):
        text = str(name or "")
        text = text.replace("$", "＄")
        text = text.replace("#", "＃")
        return text.strip()

    def _format_remarks(self, meta):
        clean_meta = str(meta or "").strip()
        clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
        if clean_meta:
            return "%s | %s" % (self.BRAND, clean_meta)
        return self.BRAND

    def _brand_content(self, title, cat_name, vid, related_titles):
        lines = []
        lines.append("影视官方交流群：@channel")
        lines.append("当前主站：" + self.host)
        lines.append("━" * 28)
        lines.append("━" * 7)
        lines.append("标题：" + title)
        if cat_name:
            lines.append("分类：" + cat_name)
        lines.append("片源：" + self.PLAY_FROM)
        lines.append("编号：" + vid)
        if related_titles:
            lines.append("相关推荐：" + "、".join(related_titles[:6]))
        return "\n".join(lines)

    def _extract_m3u8(self, text):
        if not text:
            return ""
        mm = re.search(r'new\s+HlsJsPlayer\s*\(\s*\{[^}]*"url":\s*"(https?://[^"]+\.m3u8)"', text, re.S)
        if mm:
            m3u8 = mm.group(1)
        else:
            mm = re.search(r'"url":\s*"(https?://[^"]+\.m3u8)"', text)
            if mm:
                m3u8 = mm.group(1)
            else:
                mm = re.search(r'(https?://[^\s"\'<>]+\.m3u8)', text)
                m3u8 = mm.group(1) if mm else ""
        if not m3u8:
            return ""
        if "localhost" in m3u8 or "127.0.0.1" in m3u8:
            return ""
        return m3u8.replace("\\u002F", "/").replace("\\/", "")

    def _detail_url(self, vid):
        return "%s/vod/detail/id/%s.html" % (self.base, vid)

    def _parse_list(self, text):
        if not text:
            return []
        items = []
        seen = set()
        pattern = r'<div class="item[^"]*">\s*<a href="(/rk\.php/vod/detail/id/(\d+)\.html)"[^>]*>(.*?)</a>'
        for m in re.finditer(pattern, text, re.S):
            vid = m.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            block = m.group(3)
            title = ""
            tm = re.search(r'<strong class="title">(.*?)</strong>', block, re.S)
            if tm:
                title = re.sub(r"<[^>]+>", "", tm.group(1)).strip()
            if not title:
                title = "视频%s" % vid
            pic = ""
            pm = re.search(r'data-src="([^"]+)"', block)
            if pm:
                pic = self._fix(pm.group(1))
            if not pic or "load5.gif" in pic:
                pm = re.search(r'<img[^>]+src="([^"]+)"', block)
                if pm and "load5.gif" not in pm.group(1) and "data:image" not in pm.group(1):
                    pic = self._fix(pm.group(1))
            remarks = ""
            dm = re.search(r"<em>([^<]*)</em>", block)
            if dm:
                remarks = dm.group(1).strip()
            item = {}
            item["vod_id"] = vid
            item["vod_name"] = title
            item["vod_pic"] = pic
            item["vod_remarks"] = self._format_remarks(remarks)
            item["style"] = {
                "type": "rect",
                "ratio": 1.78,
            }
            items.append(item)
        return items

    def homeContent(self, filter):
        return {
            "class": self.CATS,
        }

    def homeVideoContent(self):
        items = self._parse_list(self._fetch(self.base + "?shareName=daffe345"))
        return {
            "list": items[:24],
            "page": 1,
            "pagecount": 1,
            "limit": 24,
            "total": len(items),
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = 1
        try:
            page = int(pg) if pg else 1
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if page == 1:
            url = "%s/vod/type/id/%s.html" % (self.base, tid)
        else:
            url = "%s/vod/type/id/%s/page/%s.html" % (self.base, tid, page)
        text = self._fetch(url)
        items = self._parse_list(text)
        pagecount = 1
        pages = [int(x) for x in re.findall(r"/page/(\d+)\.html", text or "") if x.isdigit()]
        if pages:
            pagecount = max(pages)
        if page == 1:
            self._cat_seen[tid] = set()
        seen = self._cat_seen.setdefault(tid, set())
        items = [it for it in items if it["vod_id"] not in seen]
        seen.update(it["vod_id"] for it in items)
        total = len(items) if pagecount <= 1 else 0
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": self.PAGE_LIMIT,
            "total": total,
        }

    def _detail(self, vid):
        vid = str(vid)
        text = self._fetch(self._detail_url(vid))
        if not text:
            return None, "详情加载失败，请稍后重试"
        title = ""
        h1m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S)
        if h1m:
            title = re.sub(r"<[^>]+>", "", h1m.group(1)).strip()
        if not title:
            tm = re.search(r"<title>(.*?)</title>", text, re.S)
            if tm:
                title = tm.group(1).strip().replace("_乱伦伊甸园", "").strip()
        if not title:
            title = "视频%s" % vid
        if "页面发生错误" in title:
            return None, "未找到该影片"
        cat_name = ""
        cm = re.search(r'<li class="selected"><a href="/rk\.php/vod/type/id/\d+\.html"[^>]*>([^<]+)</a>', text)
        if cm:
            cat_name = cm.group(1).strip()
        pic = ""
        pm = re.search(r'"poster":\s*"([^"]+)"', text)
        if pm:
            pic = pm.group(1)
        if not pic:
            pm = re.search(r'data-src="(https?://[^"]+)"', text)
            if pm:
                pic = pm.group(1)
        m3u8 = self._extract_m3u8(text)
        related = []
        ri = text.find("related-videos")
        if ri != -1:
            related = self._parse_list(text[ri:])
        related = [it for it in related if it["vod_id"] != vid][:8]
        related_titles = [it["vod_name"] for it in related]
        first_value = m3u8 if m3u8 else self._detail_url(vid)
        eps = ["正片$" + first_value]
        for it in related:
            ep_name = self._clean_episode(it["vod_name"])
            ep_value = self._detail_url(it["vod_id"]) + "@@@" + ep_name
            eps.append("%s$%s" % (ep_name, ep_value))
        vod = {}
        vod["vod_id"] = vid
        vod["vod_name"] = title
        vod["vod_pic"] = pic
        vod["vod_bg"] = pic
        vod["vod_background"] = pic
        vod["vod_banner"] = pic
        vod["vod_type"] = cat_name
        vod["vod_actor"] = self.ACTOR
        vod["vod_director"] = self.DIRECTOR
        vod["vod_remarks"] = self.BRAND
        vod["vod_content"] = self._brand_content(title, cat_name, vid, related_titles)
        vod["vod_play_from"] = self.PLAY_FROM
        vod["vod_play_url"] = "#".join(eps)
        return vod, ""

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            vod, msg = self._detail(video_id)
            if vod is None:
                return {
                    "list": [],
                    "msg": msg,
                }
            vods.append(vod)
        return {"list": vods}

    def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg) if pg else 1
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if page == 1:
            url = "%s/vod/search/wd/%s.html" % (self.base, quote(key))
        else:
            url = "%s/vod/search/wd/%s/page/%s.html" % (self.base, quote(key), page)
        text = self._fetch(url)
        items = self._parse_list(text)
        pagecount = 1
        pages = [int(x) for x in re.findall(r"/page/(\d+)\.html", text or "") if x.isdigit()]
        if pages:
            pagecount = max(pages)
        if page == 1:
            self._search_seen[key] = set()
        seen = self._search_seen.setdefault(key, set())
        items = [it for it in items if it["vod_id"] not in seen]
        seen.update(it["vod_id"] for it in items)
        total = len(items) if pagecount <= 1 else 0
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": self.PAGE_LIMIT,
            "total": total,
        }

    def _play_headers(self):
        return {
            "Referer": self.host + "/",
            "User-Agent": self.UA,
            "Origin": self.host,
        }

    def _direct_result(self, url):
        result = {
            "parse": 0,
            "url": url,
            "header": self._play_headers(),
        }
        path = url.split("?")[0].lower()
        suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".webm",
            ".ts",
            ".mpd",
            ".avi",
            ".mov",
        )
        has_suffix = False
        for suffix in suffixes:
            if path.endswith(suffix) or ".m3u8" in path:
                has_suffix = True
                break
        if not has_suffix:
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        sid = str(id or "").strip()
        if not sid:
            return {
                "parse": 0,
                "msg": "播放地址无效",
            }
        if "@@@" in sid:
            durl = sid.split("@@@")[0]
            text = self._fetch(durl)
            m3u8 = self._extract_m3u8(text)
            if m3u8:
                return self._direct_result(m3u8)
            return {
                "parse": 0,
                "msg": "播放地址解析失败",
            }
        if sid.startswith("http") and ".m3u8" in sid:
            return self._direct_result(sid)
        if sid.startswith("http") and "/vod/detail/id/" in sid:
            text = self._fetch(sid)
            m3u8 = self._extract_m3u8(text)
            if m3u8:
                return self._direct_result(m3u8)
            return {
                "parse": 0,
                "msg": "播放地址解析失败",
            }
        vid = sid
        text = self._fetch(self._detail_url(vid))
        if not text:
            return {
                "parse": 0,
                "msg": "详情加载失败，请稍后重试",
            }
        m3u8 = self._extract_m3u8(text)
        if m3u8:
            return self._direct_result(m3u8)
        return {
            "parse": 0,
            "msg": "播放地址解析失败",
        }

