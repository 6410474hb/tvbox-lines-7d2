# xHamster FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import base64
import gzip
import html
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = "影视"
TG = "TG群: @channel"
DIRECTOR = "影视"
PLAY_FROM = "默认线路"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
RECT = 1.78
CACHE_KEY = "xhamster_live_host"
DEFAULT_HOST = "https://zh.xhamster01.net"
NAV_URLS = [
    "https://x99dh.net",
    "https://x99dh.lat"
]
VIDEO_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".ts",
    ".mpd"
)

CLASSES = [
    ("/newest", "🔥 最新视频"),
    ("/best", "🏆 最佳视频"),
    ("/most-viewed", "👀 最多观看"),
    ("/best/weekly", "⭐ 每周最佳"),
    ("/best/monthly", "👑 每月最佳"),
    ("/categories/4k", "4K 色情"),
    ("/categories/hd", "高清视频 HD"),
    ("/categories/vr", "虚拟现实 VR"),
    ("/categories/18-years-old", "18岁"),
    ("/categories/threesome", "3P"),
    ("/categories/chinese", "中国人 🇨🇳"),
    ("/categories/asian", "亚洲人"),
    ("/categories/housewives", "人妻"),
    ("/categories/milf", "人母"),
    ("/categories/russian", "俄罗斯人 🇷🇺"),
    ("/categories/cuckold", "共享妻子"),
    ("/categories/creampie", "内射"),
    ("/categories/cheating", "出轨"),
    ("/categories/hentai", "卡通 / 动漫"),
    ("/categories/indonesian", "印尼人 🇮🇩"),
    ("/categories/indian", "印度人 🇮🇳"),
    ("/categories/transgender", "变性色情 ⚧"),
    ("/categories/blowjob", "口交"),
    ("/categories/cum-in-mouth", "口爆"),
    ("/categories/taiwanese", "台湾人 🇹🇼"),
    ("/categories/compilation", "合集"),
    ("/categories/gay", "同性恋 ♿"),
    ("/categories/doggy-style", "后入式"),
    ("/categories/colombian", "哥伦比亚人 🇨🇴"),
    ("/categories/first-time", "处女 18+"),
    ("/categories/vintage", "复古"),
    ("/categories/gangbang", "多对一群交"),
    ("/categories/big-tits", "大奶子"),
    ("/categories/big-ass", "大屁股"),
    ("/categories/big-dick", "大肉棒"),
    ("/categories/bbc", "大黑屌"),
    ("/categories/natural-tits", "天然巨乳"),
    ("/categories/femdom", "女主调教"),
    ("/categories/lesbian", "女同"),
    ("/categories/masturbation", "女性自慰"),
    ("/categories/for-women", "女性色情 ♀"),
    ("/categories/cowgirl", "女牛仔"),
    ("/categories/granny", "奶奶 / 老熟女"),
    ("/categories/wife", "妻子"),
    ("/categories/petite", "娇小"),
    ("/categories/college", "学生 18+"),
    ("/categories/babes", "宝贝"),
    ("/categories/housewife", "家庭主妇"),
    ("/categories/homemade", "家庭自制"),
    ("/categories/cumshots", "射精"),
    ("/categories/nepali", "尼泊尔人 🇳🇵"),
    ("/categories/pregnant", "怀孕"),
    ("/categories/couples", "情侣"),
    ("/categories/anime", "成人动漫"),
    ("/categories/mature", "成熟"),
    ("/categories/massage", "按摩"),
    ("/categories/bdsm", "捆绑 SM"),
    ("/categories/story", "故事"),
    ("/categories/uncensored", "无码"),
    ("/categories/jav", "日本 AV"),
    ("/categories/japanese", "日本人 🇯🇵"),
    ("/categories/celebrity", "明星"),
    ("/categories/european", "欧洲人"),
    ("/categories/hairy", "毛发浓密"),
    ("/categories/thai", "泰国人 🇹🇭"),
    ("/categories/close-up", "特写"),
    ("/categories/rough-sex", "粗暴性爱"),
    ("/categories/amateur", "素人"),
    ("/categories/american", "美国人 🇺🇸"),
    ("/categories/beauty", "美女"),
    ("/categories/group-sex", "群交"),
    ("/categories/old-mature", "老熟女"),
    ("/categories/anal", "肛交"),
    ("/categories/bbw", "胖美女"),
    ("/categories/cunnilingus", "舔阴"),
    ("/categories/erotica", "色情作品"),
    ("/categories/filipino", "菲律宾女人 🇵🇭"),
    ("/categories/nudity", "裸体"),
    ("/categories/vietnamese", "越南人 🇻🇳"),
    ("/categories/footjob", "足交"),
    ("/categories/hardcore", "重口味"),
]

def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


def json_unescape(text):
    raw = str(text or "")
    try:
        return json.loads('"%s"' % raw)
    except Exception:
        return raw


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self.options = {}
        self._host_ready = False

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        cached_host = self._local_get(CACHE_KEY)
        if cached_host and str(cached_host).startswith("http"):
            self.siteUrl = str(cached_host).strip().rstrip("/")
            self._host_ready = True
        return None

    def isVideoFormat(self, url):
        low = (url or "").lower()
        return any(k in low for k in VIDEO_EXTS)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _local_get(self, key):
        try:
            return self.local.get(key)
        except Exception:
            return None

    def _local_set(self, key, value):
        try:
            self.local.set(key, value)
        except Exception:
            pass

    def _local_delete(self, key):
        try:
            self.local.delete(key)
        except Exception:
            pass

    def _decompress(self, raw, enc=""):
        if not raw:
            return b""
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                return gzip.decompress(raw)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                return zlib.decompress(raw)
            except Exception:
                try:
                    return zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return raw

    def _decode_body(self, resp):
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        headers_out = resp.get("headers") or {}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get("Content-Encoding", "") or ""
            if not enc:
                enc = headers_out.get("content-encoding", "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        decomp = self._decompress(raw, enc)
        try:
            return decomp.decode("utf-8")
        except Exception:
            return decomp.decode("latin1", errors="ignore")

    def _refresh_site_url_from_nav(self):
        headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Cache-Control": "max-age=0",
            "Connection": "close",
            "Sec-Ch-Ua": '"Chromium";v="128", "Not;A=Brand";v="24", "Google Chrome";v="128"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1"
        }
        for nav in NAV_URLS:
            try:
                resp = self.net.req(
                    nav,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                )
            except Exception:
                continue
            if resp.get("error"):
                continue
            html_text = self._decode_body(resp)
            if not html_text:
                continue
            b64_blocks = re.findall(r'["\']([A-Za-z0-9+/=]{100,})["\']', html_text)
            for block in b64_blocks:
                try:
                    dec = base64.b64decode(block).decode("utf-8", errors="ignore")
                    unq = urllib.parse.unquote(dec)
                    if "[" in unq and "{" in unq and "xhamster" in unq.lower():
                        site_list = json.loads(unq)
                        if isinstance(site_list, list):
                            for item in site_list:
                                if str(item.get("name", "")).strip().lower() == "xhamster":
                                    direct_target_url = item.get("url", "").strip()
                                    if direct_target_url:
                                        parsed = urllib.parse.urlparse(direct_target_url)
                                        base_host = "%s://%s" % (parsed.scheme, parsed.netloc)
                                        self.siteUrl = base_host
                                        self._local_set(CACHE_KEY, base_host)
                                        return True
                except Exception:
                    continue
        cached_host = self._local_get(CACHE_KEY)
        if cached_host and str(cached_host).startswith("http"):
            self.siteUrl = str(cached_host).strip().rstrip("/")
            return True
        self.siteUrl = DEFAULT_HOST
        return False

    def _ensure_host(self):
        if not self._host_ready:
            self._host_ready = True
            self._refresh_site_url_from_nav()

    def _switch_host(self, target_url):
        old_host = urllib.parse.urlparse(self.siteUrl).netloc
        self._local_delete(CACHE_KEY)
        if self._refresh_site_url_from_nav():
            new_host = urllib.parse.urlparse(self.siteUrl).netloc
            if new_host and new_host != old_host:
                return target_url.replace(old_host, new_host)
        return ""

    def _fetch(self, target_url, referer="", check_host=True):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "err": ""
            }
        self._ensure_host()
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else (self.siteUrl + "/newest"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(
                    target_url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                )
            except Exception as e:
                last_err = str(e)
                if check_host and attempt == 0:
                    switched = self._switch_host(target_url)
                    if switched:
                        target_url = switched
                        continue
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err
                }
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if check_host and attempt == 0:
                    switched = self._switch_host(target_url)
                    if switched:
                        target_url = switched
                        continue
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err
                }
            code = resp.get("code", 0)
            text = self._decode_body(resp)
            if code in (404, 451, 502, 503) and check_host and attempt == 0:
                switched = self._switch_host(target_url)
                if switched:
                    target_url = switched
                    continue
            if code in (451, 403, 429) and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            err = ""
            if not 200 <= code < 300:
                err = "HTTP %s" % code
            return {
                "code": code,
                "text": text,
                "err": err
            }
        return {
            "code": -1,
            "text": "",
            "err": last_err
        }

    def homeContent(self, filter):
        return {
            "class": [
                {
                    "type_id": tid,
                    "type_name": name
                }
                for tid, name in CLASSES
            ]
        }

    def homeVideoContent(self):
        return {"list": []}

    def _extract_balanced_array(self, text, start_idx):
        if start_idx < 0 or start_idx >= len(text) or text[start_idx] != "[":
            return None
        depth = 0
        in_str = False
        escaped = False
        i = start_idx
        while i < len(text):
            ch = text[i]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "[":
                    depth += 1
                elif ch == "]":
                    depth -= 1
                    if depth == 0:
                        return text[start_idx:i + 1]
            i += 1
        return None

    def _pick_str(self, obj, keys):
        if not isinstance(obj, dict):
            return ""
        for k in keys:
            v = obj.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        return ""

    def _parse_json_list(self, html_text):
        cards = []
        seen = set()
        anchors = []
        for key in ('"videoThumbProps":[', '"videoListProps":[', '"items":['):
            pos = html_text.find(key)
            if pos != -1:
                anchors.append(html_text.find("[", pos))
        for anchor in anchors:
            arr_text = self._extract_balanced_array(html_text, anchor)
            if not arr_text:
                continue
            try:
                data = json.loads(arr_text)
            except Exception:
                continue
            if not isinstance(data, list):
                continue
            for item in data:
                if not isinstance(item, dict):
                    continue
                page_url = self._pick_str(
                    item,
                    (
                        "pageURL",
                        "pageUrl",
                        "url"
                    )
                )
                if not page_url:
                    continue
                path = page_url
                if path.startswith("http"):
                    m = re.search(r"/videos/[^/?#]+", path)
                    if m:
                        path = m.group(0)
                if not path.startswith("/videos/"):
                    continue
                if path in seen:
                    continue
                img = self._pick_str(
                    item,
                    (
                        "thumbURL",
                        "thumbUrl",
                        "imageURL",
                        "imageUrl"
                    )
                )
                if not img:
                    img = self._pick_str(
                        item.get("cover"),
                        (
                            "thumbURL",
                            "thumbUrl",
                            "imageURL",
                            "url"
                        )
                    )
                if img.startswith("//"):
                    img = "https:" + img
                title = self._pick_str(
                    item,
                    (
                        "title",
                        "name"
                    )
                )
                if not title:
                    clean_slug = path.rsplit("-", 1)[0].rsplit("/", 1)[-1].replace("-", " ")
                    title = clean_slug.capitalize() if clean_slug else ""
                dur = item.get("duration")
                if isinstance(dur, (int, float)) and dur > 0:
                    total = int(dur)
                    meta = "%d:%02d" % (total // 60, total % 60)
                else:
                    meta = "HD"
                seen.add(path)
                payload = {
                    "url": path,
                    "title": html.unescape(title)
                }
                b64_info = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("utf-8")
                cards.append(
                    {
                        "vod_id": "pkg_" + b64_info,
                        "vod_name": html.unescape(title),
                        "vod_pic": img,
                        "vod_actor": TG,
                        "vod_remarks": format_remarks(BRAND, meta),
                        "style": {
                            "type": "rect",
                            "ratio": RECT
                        }
                    }
                )
            if cards:
                return cards
        return cards

    def _parse_vod_list(self, html_text):
        if not html_text:
            return []
        return self._parse_json_list(html_text)

    def _page_result(self, cards, page):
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
            "pagecount": page + 1 if len(cards) >= 12 else page,
            "limit": 20,
            "total": 0
        }

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page_num = int(pg)
        except Exception:
            page_num = 1
        if page_num < 1:
            page_num = 1
        path = str(tid).strip()
        if path.endswith("/"):
            path = path[:-1]
        if "/search/" in path:
            sep = "&" if "?" in path else "?"
            req_url = "%s%spage=%d" % (path, sep, page_num)
        else:
            req_url = "%s/%d" % (path, page_num) if page_num > 1 else path
        res = self._fetch(req_url)
        cards = self._parse_vod_list(res.get("text", ""))
        return self._page_result(cards, page_num)

    def _clean_stream_url(self, raw_url):
        url = str(raw_url or "").replace("\\/", "/")
        if "localhost" in url or "127.0.0.1" in url:
            return ""
        return url

    def _extract_stream(self, html_text):
        if not html_text:
            return ""
        m_hls = re.search(r'https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*', html_text)
        if m_hls:
            stream_url = self._clean_stream_url(m_hls.group(0))
            if stream_url:
                return stream_url
        unescaped = html_text.replace("\\/", "/")
        m_hls2 = re.search(r'https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*', unescaped)
        if m_hls2:
            stream_url = self._clean_stream_url(m_hls2.group(0))
            if stream_url:
                return stream_url
        m_mp4 = re.search(r'https?://[^"\'\s<>]+\.mp4[^"\'\s<>]*', unescaped)
        if m_mp4:
            return self._clean_stream_url(m_mp4.group(0))
        return ""

    def _extract_related(self, html_text, self_path):
        related = []
        seen = set()
        for m in re.finditer(r'"pageURL":"((?:[^"\\]|\\.)*?)"', html_text):
            raw_url = m.group(1).replace("\\/", "/")
            pm = re.search(r"/videos/[^/?#]+", raw_url)
            if not pm:
                continue
            path = pm.group(0)
            if path == self_path or path in seen:
                continue
            window = html_text[max(0, m.start() - 800):m.start()]
            title = ""
            for tm in re.finditer(r'"title":"((?:[^"\\]|\\.)*)"', window):
                title = json_unescape(tm.group(1))
            title = html.unescape(str(title or "")).strip()
            if not title:
                clean_slug = path.rsplit("-", 1)[0].rsplit("/", 1)[-1].replace("-", " ")
                title = clean_slug.capitalize() if clean_slug else "推荐"
            seen.add(path)
            related.append((path, title))
            if len(related) >= 30:
                break
        return related

    def _parse_title_tag(self, html_text):
        name_m = re.search(r"<title>([^<]+)</title>", html_text, re.I)
        if not name_m:
            return "", ""
        raw_title = html.unescape(name_m.group(1).strip())
        cats = ""
        if " — " in raw_title:
            head, tail = raw_title.split(" — ", 1)
            cats = tail.split("|")[0].strip()
            cats = re.sub(r"\s*HD\s*色情视频\s*$", "", cats).strip()
            return head.strip(), cats
        for brand in ["- xHamster", "| xHamster", "xHamster"]:
            raw_title = raw_title.replace(brand, "")
        return raw_title.strip(" -|_"), cats

    def _detail(self, video_id):
        raw_id = str(video_id)
        target_path = ""
        cached_title = ""
        if raw_id.startswith("pkg_"):
            try:
                b64_str = raw_id[4:]
                pad = len(b64_str) % 4
                if pad:
                    b64_str += "=" * (4 - pad)
                pkg = json.loads(base64.urlsafe_b64decode(b64_str.encode("utf-8")).decode("utf-8"))
                target_path = pkg.get("url", "")
                cached_title = pkg.get("title", "")
            except Exception:
                target_path = raw_id
        else:
            target_path = raw_id.strip()
        if not target_path.startswith("/videos/"):
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        res = self._fetch(target_path)
        html_text = res.get("text", "")
        if res.get("code") != 200 or not html_text:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        tag_title, cats = self._parse_title_tag(html_text)
        vod_name = cached_title or tag_title
        if not vod_name:
            h1_m = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html_text, re.I)
            if h1_m:
                clean_h1 = re.sub(r"<[^>]+>", "", h1_m.group(1)).strip()
                if clean_h1:
                    vod_name = html.unescape(clean_h1)
        if not vod_name:
            vod_name = "xHamster 极速正片"
        vod_pic = ""
        pic_m = re.search(r'property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html_text, re.I)
        if not pic_m:
            pic_m = re.search(r'poster:\s*["\']([^"\']+)["\']', html_text)
        if pic_m:
            vod_pic = pic_m.group(1).strip()
            if vod_pic.startswith("//"):
                vod_pic = "https:" + vod_pic
        if not vod_pic:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        stream_url = self._extract_stream(html_text)
        related = self._extract_related(html_text, target_path)
        episodes = []
        if stream_url:
            episodes.append("自适应原画$%s" % stream_url)
        for rel_path, rel_title in related:
            label = clean_ep_name(rel_title) or "推荐"
            episodes.append("%s$%s%s@@@%s" % (label, self.siteUrl, rel_path, label))
        if not episodes:
            return {
                "list": [],
                "msg": "未找到播放地址"
            }
        slug = target_path.rsplit("/", 1)[-1]
        id_m = re.search(r"-(xh\w+)$", slug)
        vid_code = id_m.group(1) if id_m else slug
        rel_names = "、".join([rel_title for rel_path, rel_title in related[:6]])
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ]
        body_lines = [
            "标题：" + html.unescape(vod_name),
            "分类：" + cats,
            "片源：" + PLAY_FROM,
            "编号：" + vid_code,
            "相关推荐：" + rel_names
        ]
        vod = {
            "vod_id": raw_id,
            "vod_name": html.unescape(vod_name),
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_actor": TG,
            "vod_director": DIRECTOR,
            "vod_remarks": format_remarks(BRAND, "HD原画"),
            "vod_content": "\n".join(brand_lines) + "\n" + "\n".join(body_lines),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "找不到该影片"
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if not raw:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        play_url = ""
        if "@@@" in raw:
            detail_url = raw.split("@@@", 1)[0].strip()
            res = self._fetch(detail_url, referer=self.siteUrl + "/")
            text = res.get("text", "") if res.get("code") == 200 else ""
            play_url = self._extract_stream(text) if text else ""
            if not play_url:
                return {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
        elif "/videos/" in raw and ".m3u8" not in raw.lower() and ".mp4" not in raw.lower():
            res = self._fetch(raw, referer=self.siteUrl + "/")
            text = res.get("text", "") if res.get("code") == 200 else ""
            play_url = self._extract_stream(text) if text else ""
            if not play_url:
                return {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
        elif raw.startswith("http"):
            play_url = self._clean_stream_url(raw)
            if not play_url:
                return {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
        else:
            return {
                "parse": 0,
                "msg": "未找到播放地址"
            }
        headers = {
            "User-Agent": UA,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        result = {
            "parse": 0,
            "url": play_url,
            "header": headers
        }
        low = play_url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def searchContent(self, key, quick, pg="1"):
        try:
            page_num = int(pg)
        except Exception:
            page_num = 1
        if page_num < 1:
            page_num = 1
        if not key or not str(key).strip():
            return {
                "list": [],
                "page": page_num,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        encoded_key = urllib.parse.quote(str(key).strip(), safe="").replace("%20", "+")
        search_url = "/search/videos+%s" % encoded_key
        if page_num > 1:
            search_url = "%s?page=%d" % (search_url, page_num)
        res = self._fetch(search_url)
        cards = self._parse_vod_list(res.get("text", ""))
        return self._page_result(cards, page_num)

    def action(self, action):
        if action == "toast":
            return {"msg": "当前有效主站: %s" % self.siteUrl}
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

