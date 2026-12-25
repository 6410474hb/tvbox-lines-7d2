# 九合一 FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import base64
import gzip
import json
import random
import re
import urllib.parse
import zlib
from urllib.parse import parse_qs, quote, urlparse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = "影视"
TG = "TG群: @channel"
DIRECTOR = "影视"
PLAY_FROM = "默认线路"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
RECT = 1.78
MAX_PROXY_BYTES = 20 * 1024 * 1024
DEFAULT_HOST = "https://6182094.xyz"

ZONE_ORDER = [
    "z1",
    "z2",
    "z3",
    "z4",
    "z5",
    "z6",
    "z7",
    "z8",
    "z9",
]

ZONE_MATRIX = {
    "z1": {
        "name": "一区",
        "host": "https://6182094.xyz",
        "mod": "vod",
        "default": "1",
        "subs": [
            {
                "n": "全部视频",
                "v": "1"
            },
            {
                "n": "香蕉精品",
                "v": "13"
            },
            {
                "n": "制服诱惑",
                "v": "22"
            },
            {
                "n": "国产视频",
                "v": "6"
            },
            {
                "n": "清纯少女",
                "v": "8"
            },
            {
                "n": "辣妹大奶",
                "v": "9"
            },
            {
                "n": "女同专属",
                "v": "10"
            },
            {
                "n": "素人出演",
                "v": "11"
            },
            {
                "n": "角色扮演",
                "v": "12"
            },
            {
                "n": "人妻熟女",
                "v": "20"
            },
            {
                "n": "日韩剧情",
                "v": "23"
            },
            {
                "n": "经典伦理",
                "v": "21"
            },
            {
                "n": "成人动漫",
                "v": "7"
            },
            {
                "n": "精品二区",
                "v": "14"
            },
            {
                "n": "精品三区",
                "v": "40"
            },
        ]
    },
    "z2": {
        "name": "二区",
        "host": "https://6182190.xyz",
        "mod": "vod",
        "default": "1",
        "subs": [
            {
                "n": "全部",
                "v": "1"
            },
            {
                "n": "推荐",
                "v": "6"
            },
            {
                "n": "动漫",
                "v": "9"
            },
            {
                "n": "黑料",
                "v": "31"
            },
            {
                "n": "无码",
                "v": "56"
            },
            {
                "n": "字幕",
                "v": "7"
            },
            {
                "n": "欧美",
                "v": "8"
            },
            {
                "n": "传媒",
                "v": "10"
            },
            {
                "n": "网黄",
                "v": "55"
            },
            {
                "n": "JK",
                "v": "57"
            },
            {
                "n": "国产",
                "v": "54"
            },
            {
                "n": "热门",
                "v": "5"
            },
        ]
    },
    "z3": {
        "name": "三区",
        "host": "https://6182028.xyz",
        "mod": "vod",
        "default": "1",
        "subs": [
            {
                "n": "全部",
                "v": "1"
            },
            {
                "n": "二区",
                "v": "66"
            },
            {
                "n": "日欧",
                "v": "11"
            },
            {
                "n": "动漫",
                "v": "26"
            },
            {
                "n": "无码",
                "v": "8"
            },
            {
                "n": "字幕",
                "v": "7"
            },
            {
                "n": "P站",
                "v": "9"
            },
            {
                "n": "厂牌",
                "v": "6"
            },
            {
                "n": "网黄",
                "v": "12"
            },
            {
                "n": "JK",
                "v": "27"
            },
            {
                "n": "国产",
                "v": "35"
            },
            {
                "n": "热门",
                "v": "10"
            },
        ]
    },
    "z4": {
        "name": "四区",
        "host": "https://6182321.xyz",
        "mod": "art",
        "default": "44",
        "subs": [
            {
                "n": "欧美视频",
                "v": "44"
            },
            {
                "n": "中文字幕2",
                "v": "40"
            },
            {
                "n": "中文字幕",
                "v": "17"
            },
            {
                "n": "无码破解",
                "v": "18"
            },
        ]
    },
    "z5": {
        "name": "五区",
        "host": "https://6182231.xyz",
        "mod": "vod",
        "default": "2",
        "subs": [
            {
                "n": "全部",
                "v": "2"
            },
            {
                "n": "韩国",
                "v": "12"
            },
            {
                "n": "欧美",
                "v": "11"
            },
            {
                "n": "无码",
                "v": "16"
            },
            {
                "n": "直播",
                "v": "23"
            },
            {
                "n": "字幕",
                "v": "14"
            },
            {
                "n": "传媒",
                "v": "58"
            },
            {
                "n": "探花",
                "v": "34"
            },
            {
                "n": "网黄",
                "v": "32"
            },
            {
                "n": "JK",
                "v": "61"
            },
            {
                "n": "国产",
                "v": "15"
            },
            {
                "n": "热门",
                "v": "13"
            },
        ]
    },
    "z6": {
        "name": "六区",
        "host": "https://6182240.xyz",
        "mod": "vod",
        "default": "43",
        "subs": [
            {
                "n": "全部",
                "v": "43"
            },
            {
                "n": "二区",
                "v": "1"
            },
            {
                "n": "韩国",
                "v": "48"
            },
            {
                "n": "网黄",
                "v": "59"
            },
            {
                "n": "中文",
                "v": "46"
            },
            {
                "n": "无码",
                "v": "45"
            },
            {
                "n": "传媒",
                "v": "44"
            },
            {
                "n": "国产",
                "v": "60"
            },
            {
                "n": "精品",
                "v": "47"
            },
        ]
    },
    "z7": {
        "name": "七区",
        "host": "https://6182117.xyz",
        "mod": "vod",
        "default": "40",
        "subs": [
            {
                "n": "网黄UP主",
                "v": "40"
            },
            {
                "n": "国产AV",
                "v": "37"
            },
            {
                "n": "探花AV",
                "v": "43"
            },
            {
                "n": "绿帽淫妻",
                "v": "49"
            },
            {
                "n": "国产传媒",
                "v": "44"
            },
            {
                "n": "福利姬",
                "v": "41"
            },
            {
                "n": "字幕",
                "v": "39"
            },
            {
                "n": "水果π",
                "v": "45"
            },
            {
                "n": "主播直播",
                "v": "42"
            },
            {
                "n": "欧美",
                "v": "38"
            },
            {
                "n": "FC2",
                "v": "66"
            },
            {
                "n": "性爱教学",
                "v": "46"
            },
            {
                "n": "三级",
                "v": "48"
            },
            {
                "n": "动漫",
                "v": "47"
            },
            {
                "n": "精品二区",
                "v": "13"
            },
        ]
    },
    "z8": {
        "name": "八区",
        "host": "https://6182063.xyz",
        "mod": "vod",
        "default": "66",
        "subs": [
            {
                "n": "全部",
                "v": "66"
            },
            {
                "n": "二区",
                "v": "1"
            },
            {
                "n": "日欧",
                "v": "63"
            },
            {
                "n": "动漫",
                "v": "64"
            },
            {
                "n": "无码",
                "v": "65"
            },
            {
                "n": "字幕",
                "v": "69"
            },
            {
                "n": "P站",
                "v": "70"
            },
            {
                "n": "厂牌",
                "v": "68"
            },
            {
                "n": "网黄",
                "v": "71"
            },
            {
                "n": "JK",
                "v": "67"
            },
            {
                "n": "国产",
                "v": "72"
            },
            {
                "n": "热门",
                "v": "73"
            },
        ]
    },
    "z9": {
        "name": "九区",
        "host": "https://6182275.xyz",
        "mod": "vod",
        "default": "35",
        "subs": [
            {
                "n": "全部",
                "v": "35"
            },
            {
                "n": "二区",
                "v": "2"
            },
            {
                "n": "韩国",
                "v": "30"
            },
            {
                "n": "欧美",
                "v": "27"
            },
            {
                "n": "无码",
                "v": "40"
            },
            {
                "n": "字幕",
                "v": "39"
            },
            {
                "n": "传媒",
                "v": "36"
            },
            {
                "n": "网黄",
                "v": "37"
            },
            {
                "n": "黑料",
                "v": "28"
            },
            {
                "n": "JK",
                "v": "26"
            },
            {
                "n": "国产",
                "v": "38"
            },
            {
                "n": "推荐",
                "v": "41"
            },
        ]
    },
}


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.brandActor = TG
        self.brandDirector = DIRECTOR
        self._ua = UA
        self.img_key_589 = b"2019ysapp7527"
        self.remote_pool_js = "https://webimgg.jiekrrj.cn/cf230705/image/2n8/108/18d/2pz/440fca8bd2f8b9b6342e412746428d85.jpg"
        self.zone_order = list(ZONE_ORDER)
        self.domain_pools = {}
        for zid in self.zone_order:
            self.domain_pools[zid] = []
        self.zoneMatrix = json.loads(json.dumps(ZONE_MATRIX))
        self.options = {}
        self._sync_attempted = False

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        self.sync_remote_domain_pools()
        return None

    def sync_remote_domain_pools(self):
        if self._sync_attempted:
            return
        self._sync_attempted = True
        res = self._fetch(self.remote_pool_js, custom_headers={"Accept": "*/*"}, attempts=1)
        text = res.get("text", "")
        if not text:
            return
        match = re.search(r'const\s+zuArr\s*=\s*(\[\[[\s\S]*?\]\]);', text)
        if not match:
            return
        try:
            raw_arr_str = match.group(1).replace("'", '"')
            zu_list = json.loads(raw_arr_str)
        except Exception:
            return
        for idx, num_pool in enumerate(zu_list):
            if idx < len(self.zone_order):
                zid = self.zone_order[idx]
                pool = []
                for num in num_pool:
                    if num:
                        pool.append("https://618%s.xyz" % num)
                self.domain_pools[zid] = pool

    def switch_live_domain(self, zone_slug):
        pool = self.domain_pools.get(zone_slug, [])
        if not pool:
            self.sync_remote_domain_pools()
            pool = self.domain_pools.get(zone_slug, [])
        if pool:
            cur_host = self.zoneMatrix[zone_slug]["host"]
            candidates = []
            for host in pool:
                if host != cur_host:
                    candidates.append(host)
            if candidates:
                new_host = random.choice(candidates)
                self.zoneMatrix[zone_slug]["host"] = new_host
                return new_host
        return self.zoneMatrix[zone_slug]["host"]

    def decrypt(self, text):
        if not text:
            return ""
        try:
            chars = []
            for ch in text:
                chars.append(chr(128 ^ ord(ch)))
            return "".join(chars)
        except Exception:
            return text

    def smart_decrypt(self, text):
        if not text:
            return ""
        has_normal_printable = False
        for ch in text:
            if 32 <= ord(ch) < 128:
                has_normal_printable = True
                break
        if has_normal_printable:
            return text
        return self.decrypt(text)

    def isVideoFormat(self, url):
        low = (url or "").lower()
        suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".avi",
            ".ts",
            ".mpd",
            "index.png"
        )
        for suffix in suffixes:
            if suffix in low:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def _safe_quote_url(self, url_str):
        if not url_str:
            return ""
        parts = urlparse(url_str)
        path = quote(parts.path, safe="/:")
        query = quote(parts.query, safe="=&?:/")
        return urllib.parse.urlunparse((parts.scheme, parts.netloc, path, parts.params, query, parts.fragment))

    def _fetch_result(self, code, text, raw, err, final_url):
        return {
            "code": code,
            "text": text,
            "bytes": raw,
            "err": err,
            "final_url": final_url
        }

    def _fetch(self, target_url, host="", custom_headers=None, raw_bytes=False, attempts=2):
        if not target_url:
            return self._fetch_result(0, "", b"", "", "")
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/") and host:
            target_url = host + target_url
        safe_url = self._safe_quote_url(target_url)
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        if host:
            headers["Referer"] = host + "/"
        if custom_headers:
            headers.update(custom_headers)
        last_err = ""
        for attempt in range(attempts):
            try:
                resp = self.net.req(safe_url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                    "cookie": True
                })
            except Exception as e:
                last_err = str(e)
                if attempt == 0 and attempts > 1:
                    continue
                return self._fetch_result(-1, "", b"", last_err, safe_url)
            if resp.get("error") or not resp.get("code"):
                last_err = str(resp.get("error") or "network error")
                if attempt == 0 and attempts > 1:
                    continue
                return self._fetch_result(-1, "", b"", last_err, safe_url)
            code = resp.get("code", 0)
            if not 200 <= code < 300:
                last_err = "HTTP %s" % code
                if code in (451, 403, 429) and attempt == 0 and attempts > 1:
                    continue
                return self._fetch_result(code, "", b"", last_err, safe_url)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or headers_out.get("content-encoding", "") or ""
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
            if raw_bytes:
                return self._fetch_result(code, "", raw, "", safe_url)
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return self._fetch_result(code, text, raw, "", safe_url)
        return self._fetch_result(-1, "", b"", last_err, safe_url)

    def homeContent(self, filter):
        classes = []
        filters = {}
        for zid in self.zone_order:
            item = self.zoneMatrix[zid]
            classes.append({
                "type_name": item["name"],
                "type_id": zid
            })
            filters[zid] = [
                {
                    "key": "sub",
                    "name": "分类",
                    "init": item["default"],
                    "value": item["subs"]
                }
            ]
        result = {
            "class": classes
        }
        if filter:
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        return {
            "list": []
        }

    def _map_m3u8_url(self, raw_url):
        if not raw_url:
            return ""
        match = re.search(r'/(bktappup/.+\.m3u8|v3/.+\.m3u8|cf\d+/.+\.m3u8)', raw_url)
        if match:
            sub_path = match.group(1)
            target_media_host = "https://6180013.xyz" if "bktappup" in sub_path else "https://6180023.xyz"
            return "%s/m3u8/%s" % (target_media_host, sub_path)
        match_fallback = re.search(r'/(?:api/app/vid/h5/m3u8|m3u8)/([a-zA-Z0-9_\-/]+\.m3u8)', raw_url)
        if match_fallback:
            sub_path = match_fallback.group(1)
            target_media_host = "https://6180013.xyz" if "bktappup" in sub_path else "https://6180023.xyz"
            return "%s/m3u8/%s" % (target_media_host, sub_path)
        return raw_url

    def parse_items(self, html_text, host, zone_slug=""):
        vod_list = []
        pattern = r'(<div[^>]*class=["\'][^"\']*xowe-thumb-bl[^"\']*["\'][^>]*>[\s\S]*?</div>\s*</div>|<a[^>]*class=["\'][^"\']*vodbox[^"\']*["\'][^>]*>[\s\S]*?</a>|<a[^>]*href=["\'][^"\']*(?:/html/|\.html\?)[^"\']*["\'][^>]*>[\s\S]*?</a>)'
        matches = re.findall(pattern, html_text, re.I)
        seen_urls = set()
        for raw_block in matches:
            try:
                href_m = re.search(r'href=["\']([^"\']+)["\']', raw_block, re.I)
                if not href_m:
                    continue
                href = href_m.group(1).replace("&amp;", "&")
                if "/type/id/" in href:
                    continue
                parsed = urlparse(href)
                params = parse_qs(parsed.query)
                v_url = ""
                for key in ("id", "v", "kd", "m"):
                    if key in params and params[key]:
                        v_url = params[key][0].strip()
                        break
                if not v_url:
                    v_url = href if href.startswith("http") else (host + href)
                if zone_slug == "z1" and v_url.isdigit():
                    v_url = "z1_mk://" + v_url
                if zone_slug == "z4" and v_url.endswith(".m3u8"):
                    if not v_url.startswith("http"):
                        v_url = "https://618799.xyz/web" + ("/" if not v_url.startswith("/") else "") + v_url
                if zone_slug in ("z5", "z8", "z9"):
                    v_url = self._map_m3u8_url(v_url)
                if v_url in seen_urls:
                    continue
                seen_urls.add(v_url)
                pic = ""
                pic_cover = re.search(r'data-cover=["\']([^"\']+)["\']', raw_block, re.I)
                if pic_cover:
                    pic = pic_cover.group(1).strip()
                if not pic:
                    pic_m = re.search(r'data-original=["\']([^"\']+)["\']', raw_block, re.I)
                    if pic_m:
                        pic = pic_m.group(1).strip()
                if not pic:
                    pic_src = re.search(r'src=["\']([^"\']+)["\']', raw_block, re.I)
                    if pic_src:
                        pic = pic_src.group(1).strip()
                if not pic:
                    pic = params.get("b", [""])[0] or params.get("pic", [""])[0]
                proxy_pic = ""
                if pic:
                    if pic.startswith("//"):
                        pic = "https:" + pic
                    elif pic.startswith("/"):
                        pic = host + pic
                    proxy_pic = self.proxyUrl({
                        "type": "img",
                        "url": pic,
                        "zone": zone_slug,
                        "host": host
                    })
                title = ""
                km_match = re.search(r'<(?:p|span|div)[^>]*class=["\'][^"\']*km-script[^"\']*["\'][^>]*>([\s\S]*?)</(?:p|span|div)>', raw_block, re.I)
                if km_match:
                    title = self.smart_decrypt(km_match.group(1).strip())
                if not title:
                    clean_inner = re.sub(r'<[^>]+>', '', raw_block).strip()
                    if clean_inner and not clean_inner.startswith("http"):
                        title = self.smart_decrypt(clean_inner)
                if not title:
                    m_path = re.search(r'/html/[a-zA-Z0-9]+/(.+?)\.html', parsed.path)
                    if m_path:
                        title = self.smart_decrypt(m_path.group(1))
                if not title:
                    title = "高清精彩正片"
                title = title.replace("ゐ", "")
                title = title.replace("ゑ", "")
                title = title.replace("ﾌ", " ")
                title = title.strip()
                pack_id = "%s@@%s@@%s@@%s" % (
                    quote(title),
                    quote(v_url),
                    quote(host),
                    quote(proxy_pic)
                )
                vod_list.append({
                    "vod_id": pack_id,
                    "vod_name": title,
                    "vod_pic": proxy_pic,
                    "vod_remarks": format_remarks(BRAND, ""),
                    "style": {
                        "type": "rect",
                        "ratio": RECT
                    }
                })
            except Exception:
                continue
        return vod_list

    def categoryContent(self, tid, pg, filter, extend):
        del filter
        if not isinstance(extend, dict):
            extend = {}
        slug = str(tid).strip("/")
        if slug not in self.zoneMatrix:
            slug = "z1"
        target_zone = self.zoneMatrix[slug]
        host = target_zone["host"]
        mod = target_zone.get("mod", "vod")
        default_sub = target_zone["default"]
        cur_id = str(extend.get("sub", default_sub))
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if page == 1:
            target_url = "%s/index.php/%s/type/id/%s.html" % (host, mod, cur_id)
        else:
            target_url = "%s/index.php/%s/type/id/%s/page/%s.html" % (host, mod, cur_id, page)
        res = self._fetch(target_url, host)
        html_text = res.get("text", "")
        if not html_text or "404" in html_text or res.get("code") != 200:
            old_host = host
            new_host = self.switch_live_domain(slug)
            if new_host != old_host:
                host = new_host
                target_url = target_url.replace(old_host, new_host)
                res = self._fetch(target_url, host)
                html_text = res.get("text", "")
        vod_list = self.parse_items(html_text, host, zone_slug=slug)
        if not vod_list and page == 1:
            target_url_fb = "%s/index.php/%s/type/id/%s/page/1.html" % (host, mod, cur_id)
            res_fb = self._fetch(target_url_fb, host)
            vod_list = self.parse_items(res_fb.get("text", ""), host, zone_slug=slug)
        parsed_pages = 0
        m_page = re.search(r"totalPages='(\d+)'", html_text)
        if m_page:
            try:
                parsed_pages = int(m_page.group(1))
            except Exception:
                parsed_pages = 0
        if not vod_list:
            pagecount = 1
            total = 0
            limit = 20
        else:
            if parsed_pages >= 1:
                pagecount = parsed_pages
            else:
                pagecount = page + 1
            if pagecount < page:
                pagecount = page
            total = 0
            limit = len(vod_list)
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": total,
            "list": vod_list
        }

    def _detail(self, video_id):
        raw_id = str(video_id)
        if "@@" not in raw_id:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        parts = raw_id.split("@@")
        if len(parts) < 3:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        title = urllib.parse.unquote(parts[0]) or "高清正片"
        play_url = urllib.parse.unquote(parts[1])
        host = urllib.parse.unquote(parts[2]) or DEFAULT_HOST
        poster = ""
        if len(parts) > 3:
            poster = urllib.parse.unquote(parts[3])
        if not play_url:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        zone_name = "九合一"
        for zid in self.zone_order:
            if self.zoneMatrix[zid]["host"] == host:
                zone_name = self.zoneMatrix[zid]["name"]
                break
        content_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + host,
            "━" * 28,
            "━" * 7,
            "标题：" + title,
            "分类：" + zone_name,
            "片源：" + PLAY_FROM,
            "编号：" + play_url,
            "相关推荐："
        ]
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(BRAND, "直出正片"),
            "vod_content": "\n".join(content_lines),
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "正片$%s@@%s" % (play_url, host)
        }
        return {
            "list": [
                vod
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = []
            for video_id in ids:
                responses.append(self._detail(video_id))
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
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_target = str(id or "").strip()
        if not raw_target:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        play_url = raw_target
        origin_host = DEFAULT_HOST
        if "@@" in raw_target:
            parts = raw_target.split("@@")
            play_url = parts[0]
            if len(parts) > 1 and parts[1]:
                origin_host = parts[1]
        if play_url.startswith("z1_mk://"):
            mk_id = play_url.replace("z1_mk://", "").strip()
            api_url = "https://h5.xxoo475.org/api/v2/vod/reqplay/" + mk_id
            api_res = self._fetch(api_url, origin_host, custom_headers={
                "Accept": "application/json, text/plain, */*",
                "Connection": "keep-alive"
            })
            vod_url = ""
            if api_res.get("text"):
                try:
                    data = json.loads(api_res["text"])
                    if isinstance(data, dict):
                        url_key = "httpurl_preview" if data.get("retcode") == 3 else "httpurl"
                        inner = data.get("data")
                        if isinstance(inner, dict):
                            vod_url = inner.get(url_key, "") or ""
                except Exception:
                    vod_url = ""
            if vod_url:
                play_url = vod_url.replace("?300", "").strip()
            else:
                return {
                    "parse": 0,
                    "msg": "未找到播放地址"
                }
        if ".m3u8" in play_url.lower() and "cloudfront.net" in play_url:
            z7_headers = {
                "User-Agent": self._ua,
                "Accept": "*/*",
                "Accept-Language": "zh,en;q=0.9,zh-CN;q=0.8",
                "Origin": "https://6182117.xyz",
                "Connection": "keep-alive"
            }
            res_m3u8 = self._fetch(play_url, custom_headers=z7_headers)
            content = res_m3u8.get("text", "")
            if content:
                key_match = re.search(r'#EXT-X-KEY:METHOD=AES-128,URI=["\']([^"\']+)["\']', content)
                if key_match:
                    key_uri = key_match.group(1)
                    parsed_p = urlparse(play_url)
                    base_prefix = "%s://%s%s" % (parsed_p.scheme, parsed_p.netloc, parsed_p.path.rsplit("/", 1)[0])
                    if key_uri.startswith("//"):
                        key_url = "https:" + key_uri
                    elif key_uri.startswith("/"):
                        key_url = "%s://%s%s" % (parsed_p.scheme, parsed_p.netloc, key_uri)
                    elif not key_uri.startswith("http"):
                        key_url = "%s/%s" % (base_prefix, key_uri)
                    else:
                        key_url = key_uri
                    key_res = self._fetch(key_url, custom_headers=z7_headers, raw_bytes=True)
                    key_raw_bytes = key_res.get("bytes", b"")
                    if len(key_raw_bytes) > 0:
                        if len(key_raw_bytes) != 16:
                            key_raw_bytes = key_raw_bytes[:16].ljust(16, b"\0")
                        b64_key = base64.b64encode(key_raw_bytes).decode("ascii")
                        data_uri = "data:application/octet-stream;base64," + b64_key
                        new_content = content.replace(key_match.group(1), data_uri)
                        lines = []
                        for line in new_content.splitlines():
                            l_strip = line.strip()
                            if l_strip and not l_strip.startswith("#"):
                                if not l_strip.startswith("http"):
                                    if l_strip.startswith("/"):
                                        line = "%s://%s%s" % (parsed_p.scheme, parsed_p.netloc, l_strip)
                                    else:
                                        line = "%s/%s" % (base_prefix, l_strip)
                            lines.append(line)
                        full_m3u8_text = "\n".join(lines)
                        m3u8_b64 = base64.b64encode(full_m3u8_text.encode("utf-8")).decode("ascii")
                        return {
                            "parse": 0,
                            "url": "data:application/vnd.apple.mpegurl;base64," + m3u8_b64
                        }
        if not play_url.startswith("http"):
            return {
                "parse": 0,
                "msg": "未找到播放地址"
            }
        origin_val = "https://6182321.xyz" if ("6182321" in origin_host or "618799" in play_url) else "null"
        headers_default = {
            "User-Agent": self._ua,
            "Accept": "*/*",
            "Accept-Language": "zh,en;q=0.9,zh-CN;q=0.8",
            "Sec-Fetch-Dest": "video",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "cross-site",
            "Origin": origin_val
        }
        result = {
            "parse": 0,
            "url": play_url,
            "header": headers_default
        }
        lower_url = play_url.lower()
        media_suffixes = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".avi",
            ".ts",
            ".mpd"
        )
        has_suffix = False
        for suffix in media_suffixes:
            if suffix in lower_url:
                has_suffix = True
                break
        if not has_suffix:
            result["format"] = "hls"
        return result

    def _proxy_param(self, params, key, default=""):
        value = params.get(key, default)
        if isinstance(value, list):
            if value:
                return str(value[0])
            return default
        if value is None:
            return default
        return str(value)

    def _detect_mime(self, data):
        if data.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if data.startswith(b"\x89PNG"):
            return "image/png"
        if data.startswith(b"GIF8"):
            return "image/gif"
        if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return None

    def _proxy_error(self, message):
        return [
            404,
            "text/plain",
            message,
            {}
        ]

    def proxy(self, params):
        if not isinstance(params, dict):
            return self._proxy_error("Invalid Params")
        target_url = self._proxy_param(params, "url", "")
        if not target_url:
            return self._proxy_error("Empty URL")
        zone_flag = self._proxy_param(params, "zone", "")
        origin_host = self._proxy_param(params, "host", DEFAULT_HOST)
        if zone_flag == "z4" or "0734.la" in target_url:
            res = self._fetch(target_url, "https://6182321.xyz", raw_bytes=True, attempts=1)
            raw_bytes = res.get("bytes", b"")
            if not raw_bytes:
                return self._proxy_error("Empty Body")
            if len(raw_bytes) > MAX_PROXY_BYTES:
                return self._proxy_error("Proxy Body Too Large")
            mime = self._detect_mime(raw_bytes)
            if mime:
                return [
                    200,
                    mime,
                    raw_bytes,
                    {}
                ]
            raw = bytearray(raw_bytes)
            for i in range(min(16, len(raw))):
                raw[i] ^= 0x5A
            return [
                200,
                self._detect_mime(raw) or "image/jpeg",
                bytes(raw),
                {}
            ]
        is_decrypt_589 = zone_flag in ("z5", "z8", "z9")
        if not is_decrypt_589:
            for marker in ("6182231", "6182063", "6182275", "lkkwip.cn"):
                if marker in target_url:
                    is_decrypt_589 = True
                    break
        if is_decrypt_589:
            site_map = {
                "z8": "https://6182063.xyz",
                "z9": "https://6182275.xyz"
            }
            origin_site = site_map.get(zone_flag, "https://6182231.xyz")
            res = self._fetch(target_url, custom_headers={"Origin": origin_site}, raw_bytes=True, attempts=1)
            raw_bytes = res.get("bytes", b"")
            if not raw_bytes:
                return self._proxy_error("Empty Body")
            if len(raw_bytes) > MAX_PROXY_BYTES:
                return self._proxy_error("Proxy Body Too Large")
            raw = bytearray(raw_bytes)
            k_len = len(self.img_key_589)
            for i in range(min(100, len(raw))):
                raw[i] ^= self.img_key_589[i % k_len]
            return [
                200,
                self._detect_mime(raw) or "image/jpeg",
                bytes(raw),
                {}
            ]
        res = self._fetch(target_url, origin_host, raw_bytes=True, attempts=1)
        raw = res.get("bytes", b"")
        if raw and len(raw) <= MAX_PROXY_BYTES:
            return [
                200,
                self._detect_mime(raw) or "image/jpeg",
                raw,
                {}
            ]
        res_none = self._fetch(target_url, raw_bytes=True, attempts=1)
        raw_none = res_none.get("bytes", b"")
        if raw_none and len(raw_none) <= MAX_PROXY_BYTES:
            return [
                200,
                self._detect_mime(raw_none) or "image/jpeg",
                raw_none,
                {}
            ]
        return self._proxy_error("Proxy Error")

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0
        }

    def action(self, action):
        return {
            "msg": "运行正常"
        }

    def liveContent(self, url=""):
        return ""

    def destroy(self):
        self.options = {}
        self._sync_attempted = False
        self.domain_pools = {}
        for zid in self.zone_order:
            self.domain_pools[zid] = []

