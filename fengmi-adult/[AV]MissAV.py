# MissAV FongMi 爬虫 v1.0.1（nl373，2026-12-13）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import re
import json
import urllib.parse
import gzip
import zlib
import html as html_mod

TIMEOUT_MS = 8000
_IMG_MAX_BYTES = 20 * 1024 * 1024
_DEFAULT_SITE = "https://missav.fans"
_MIRROR_SITES = (
    "https://missav.fans",
    "https://missav.media",
    "https://missav.li",
    "https://missav.ws"
)

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def _int2base(x, base):
    chars = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if x < 0:
        return "-" + _int2base(-x, base)
    res = ""
    while x > 0:
        res = chars[x % base] + res
        x = x // base
    return res or "0"


_WORD_RE = re.compile(r"\b\w+\b", re.ASCII)


def _unpack_packer(p, a, c, k):
    d = {}
    cc = c
    while cc > 0:
        cc -= 1
        key = _int2base(cc, a)
        if cc < len(k) and k[cc]:
            val = k[cc]
        else:
            val = key
        d[key] = val
    return _WORD_RE.sub(lambda m: d.get(m.group(0), m.group(0)), p)


_BANNED_SLUGS = {
    "chinese-subtitle",
    "new",
    "release",
    "uncensored-leak",
    "today-hot",
    "weekly-hot",
    "monthly-hot",
    "genres",
    "actresses",
    "makers",
    "series",
    "tags",
    "vip",
    "saved",
    "playlists",
    "history",
    "login",
    "register",
    "siro",
    "luxu",
    "gana"
}


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = _DEFAULT_SITE
        self._active_host = _DEFAULT_SITE
        self._ext_host = ""
        self.siteName = "MissAV"
        self.tgGroup = "https://t.me/tvshare23"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        self.options = {}
        self.categoryLabels = {
            "chinese_subtitle": "中文字幕",
            "new": "最近更新",
            "release": "新作上市",
            "uncensored_leak": "无码流出",
            "today_hot": "今日热门",
            "weekly_hot": "本周热门",
            "monthly_hot": "本月热门",
            "vr": "VR",
            "fc2": "FC2",
            "heyzo": "HEYZO",
            "tokyohot": "东京热",
            "1pondo": "一本道",
            "caribbeancom": "加勒比",
            "caribbeancompr": "加勒比PR",
            "10musume": "天然素人",
            "pacopacomama": "熟女俱乐部",
            "gachinco": "Gachinco",
            "siro": "SIRO",
            "luxu": "LUXU",
            "gana": "GANA",
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            "scute": "S-CUTE",
            "maan": "PRESTIGE",
            "ara": "ARA",
            "naughty4610": "顽皮4610",
            "naughty0930": "顽皮0930",
            "madou": "麻豆传媒",
            "twav": "TWAV",
            "furuke": "Furuke",
            "marriedslash": "人妻斩",
            "xxxav": "XXX-AV"
        }
        self.categoryRoutes = {
            "chinese_subtitle": "/dm278/cn/chinese-subtitle",
            "new": "/dm539/cn/new",
            "release": "/dm635/cn/release",
            "uncensored_leak": "/dm817/cn/uncensored-leak",
            "today_hot": "/dm301/cn/today-hot",
            "weekly_hot": "/dm170/cn/weekly-hot",
            "monthly_hot": "/dm273/cn/monthly-hot",
            "actresses": "/cn/actresses",
            "actresses_ranking": "/cn/actresses/ranking",
            "genres": "/cn/genres",
            "makers": "/cn/makers",
            "vr": "/cn/genres/VR",
            "fc2": "/dm597/cn/fc2",
            "heyzo": "/dm2208642/cn/heyzo",
            "tokyohot": "/dm42/cn/tokyohot",
            "1pondo": "/dm5199603/cn/1pondo",
            "caribbeancom": "/dm7704788/cn/caribbeancom",
            "caribbeancompr": "/dm91887/cn/caribbeancompr",
            "10musume": "/dm7208981/cn/10musume",
            "pacopacomama": "/dm3600557/cn/pacopacomama",
            "gachinco": "/dm150/cn/gachinco",
            "siro": "/dm36/cn/siro",
            "luxu": "/dm34/cn/luxu",
            "gana": "/dm34/cn/gana",
            "scute": "/dm38/cn/scute",
            "maan": "/dm1004/cn/maan",
            "ara": "/dm34/cn/ara",
            "naughty4610": "/dm33/cn/naughty4610",
            "naughty0930": "/dm37/cn/naughty0930",
            "madou": "/dm63/cn/madou",
            "twav": "/dm31/cn/twav",
            "furuke": "/dm15/cn/furuke",
            "marriedslash": "/dm37/cn/marriedslash",
            "xxxav": "/dm42/cn/xxxav"
        }
        self.color_palette = [
            ("1e3a8a", "60a5fa"),
            ("14532d", "4ade80"),
            ("701a75", "f472b6"),
            ("7c2d12", "fb923c"),
            ("1f2937", "38bdf8"),
            ("312e81", "818cf8"),
            ("831843", "fb7185"),
            ("064e3b", "34d399"),
            ("3b0764", "c084fc")
        ]

    def init(self, extend=""):
        opts = {}
        if isinstance(extend, dict):
            opts = dict(extend)
        elif isinstance(extend, str) and extend.strip():
            try:
                parsed = json.loads(extend)
            except Exception:
                parsed = {}
            if isinstance(parsed, dict):
                opts = parsed
            else:
                opts = {}
        self.options = opts
        host = opts.get("host") or opts.get("web_url") or opts.get("url") or ""
        if isinstance(host, str) and host.strip().startswith("http"):
            self._ext_host = host.strip().rstrip("/")
            self.siteUrl = self._ext_host
        else:
            self._ext_host = ""
            self.siteUrl = _DEFAULT_SITE
        self._active_host = self.siteUrl
        return None

    def isVideoFormat(self, url):
        if not url or not isinstance(url, str):
            return False
        u = url.lower()
        for suffix in (
            ".m3u8",
            ".mp4",
            ".flv",
            ".mkv",
            ".avi",
            ".ts",
            ".mpd",
            "index.png"
        ):
            if suffix in u:
                return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _to_int(self, value, default=1):
        try:
            return int(value)
        except Exception:
            return default

    def _hosts(self):
        hosts = []
        for host in (self.siteUrl,) + _MIRROR_SITES:
            clean = str(host or "").strip().rstrip("/")
            if clean and clean not in hosts:
                hosts.append(clean)
        return hosts

    def _path_of(self, url):
        raw = str(url or "").strip()
        if raw.startswith("http"):
            parts = urllib.parse.urlsplit(raw)
            path = parts.path or "/"
            if parts.query:
                path = path + "?" + parts.query
            return path
        if raw.startswith("/"):
            return raw
        return "/" + raw

    def _is_site_page(self, text):
        if not text or len(text) < 3000:
            return False
        if "<title>" not in text:
            return False
        return "MissAV" in text

    def _fetch_raw(self, target_url, referer=""):
        headers = {
            "User-Agent": self._ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate"
        }
        if referer:
            headers["Referer"] = referer
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3
        }
        resp = None
        err = ""
        for attempt in (1, 2):
            try:
                resp = self.net.req(target_url, options)
                err = ""
            except Exception as e:
                err = str(e) or e.__class__.__name__
                resp = None
            if resp is None:
                break
            code = int(resp.get("code") or 0)
            if code != 429 or attempt == 2:
                break
            self.net.sleep(500)
        if resp is None:
            return {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": err,
                "final_url": target_url
            }
        code = int(resp.get("code") or 0)
        raw = resp.get("content") or b""
        if isinstance(raw, str):
            raw = raw.encode("utf-8", "ignore")
        head = resp.get("headers") or {}
        head_l = {}
        for k, v in head.items():
            head_l[str(k).lower()] = v
        enc = str(head_l.get("content-encoding") or "").lower()
        try:
            if "gzip" in enc:
                raw = gzip.decompress(raw)
            elif "deflate" in enc:
                raw = zlib.decompress(raw)
        except Exception:
            pass
        try:
            text = raw.decode("utf-8", "ignore")
        except Exception:
            text = ""
        return {
            "code": code,
            "text": text,
            "bytes": raw,
            "err": "",
            "final_url": target_url
        }

    def _fetch_site(self, url_or_path):
        path = self._path_of(url_or_path)
        hosts = self._hosts()
        last_err = ""
        for host in hosts:
            target = host + path
            r = self._fetch_raw(target, host + "/")
            code = int(r.get("code") or 0)
            text = r.get("text") or ""
            if code in (200, 404, 410) and self._is_site_page(text):
                self._active_host = host
                r["host"] = host
                r["final_url"] = target
                return r
            if r.get("err"):
                last_err = "%s: %s" % (host, r.get("err"))
            elif code == 200:
                last_err = "%s: HTTP 200 but not a MissAV page" % host
            else:
                last_err = "%s: HTTP %d" % (host, code)
        raise RuntimeError(
            "MissAV 请求失败（已试 %d 个镜像）: %s"
            % (len(hosts), last_err or "no response")
        )

    def _clean(self, text):
        if not text:
            return ""
        t = html_mod.unescape(str(text))
        t = re.sub(r"<[^>]+>", "", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        for mark in (
            "@@@",
            "$",
            "#"
        ):
            t = t.replace(mark, " ")
        t = re.sub(r"\s+", " ", t).strip()
        return t

    def _abs_url(self, url):
        if not url:
            return ""
        u = str(url).strip()
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("http"):
            return u
        if u.startswith("/"):
            return self._active_host + u
        return urllib.parse.urljoin(self._active_host + "/", u)

    def _mime_of(self, data):
        if not data:
            return None
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if data[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return None

    def _normalize_pic(self, raw_pic):
        if not raw_pic:
            return ""
        pic = str(raw_pic).strip()
        if pic.startswith("//"):
            pic = "https:" + pic
        elif pic.startswith("/"):
            pic = urllib.parse.urljoin(self._active_host, pic)
        return pic.split("@Referer")[0].split("@User-Agent")[0].strip()

    def _proxy_pic(self, raw_pic):
        pure = self._normalize_pic(raw_pic)
        if not pure:
            return ""
        try:
            return self.proxyUrl(
                {
                    "type": "img",
                    "url": pure
                }
            )
        except Exception:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            return (
                pure
                + "@Referer="
                + self._active_host
                + "/@User-Agent="
                + self._ua
            )

    def _parse_cards(self, html, mode="video", category_label=""):
        if not html:
            return []
        body = html
        if "</nav>" in body:
            body = body.split("</nav>", 1)[1]
        elif "</header>" in body:
            body = body.split("</header>", 1)[1]
        vod_list = []
        seen_ids = set()
        if mode in ("actress", "actress_ranking"):
            is_ranking = mode == "actress_ranking"
            chunks = re.findall(
                r'(<div[^>]*>\s*<a[^>]+href=["\'][^"\']*/actresses/[^"\']+["\'][^>]*>[\s\S]*?</div>\s*</div>)',
                body
            )
            if not chunks:
                chunks = re.findall(
                    r'(<a[^>]+href=["\'][^"\']*/actresses/[^"\']+["\'][^>]*>[\s\S]*?</a>\s*<div[\s\S]*?</div>)',
                    body
                )
            for block in chunks:
                href_m = re.search(
                    r'href=["\']([^"\']*/actresses/[^"\']+)["\']',
                    block
                )
                if not href_m:
                    continue
                href = href_m.group(1).strip()
                if href.endswith("/actresses/ranking") or "actresses/ranking" in href:
                    continue
                if href in seen_ids:
                    continue
                seen_ids.add(href)
                pic_m = re.search(
                    r'(?:data-src|data-original|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']',
                    block,
                    re.I
                )
                clean_pic = self._proxy_pic(
                    pic_m.group(1).strip() if pic_m else ""
                )
                alt_m = re.search(
                    r'alt=["\']([^"\']+)["\']',
                    block
                )
                title = alt_m.group(1).strip() if alt_m else ""
                if not title:
                    txt_cands = re.findall(r'>([^<]+)<', block)
                    for tc in txt_cands:
                        t = tc.strip()
                        if t and not any(
                            k in t for k in (
                                "影片",
                                "条",
                                "條",
                                "部",
                                "出道",
                                "年",
                                "第",
                                "名",
                                "Ranking"
                            )
                        ):
                            if len(t) >= 2 and not t.isdigit():
                                title = t
                                break
                if not title:
                    title = "女优"
                title = html_mod.unescape(title)
                if is_ranking:
                    rank_m = re.search(r'(第\s*\d+\s*名)', block)
                    sub_desc = rank_m.group(1).replace(" ", "") if rank_m else ""
                    remarks_text = sub_desc if sub_desc else ""
                else:
                    count_m = re.search(
                        r'(\d+)\s*(?:条影片|條影片|部影片|部)',
                        block
                    )
                    debut_m = re.search(
                        r'(\d{4})\s*(?:出道|年出道)',
                        block
                    )
                    meta_arr = []
                    if count_m:
                        meta_arr.append("%s部" % count_m.group(1))
                    if debut_m:
                        meta_arr.append("%s出道" % debut_m.group(1))
                    sub_desc = " · ".join(meta_arr) if meta_arr else ""
                    remarks_text = sub_desc if sub_desc else ""
                display_name = (
                    "%s\n%s" % (title, sub_desc)
                ) if sub_desc else title
                full_href = (
                    href if href.startswith("http")
                    else urllib.parse.urljoin(self._active_host, href)
                )
                vod_list.append(
                    {
                        "vod_id": "folder@" + full_href,
                        "vod_name": display_name,
                        "vod_pic": clean_pic if clean_pic else (
                            "https://dummyimage.com/300x300/222222/ffffff.png&text="
                            + urllib.parse.quote(title[:4])
                        ),
                        "vod_remarks": format_remarks(
                            "蝴蝶影视",
                            remarks_text
                        ),
                        "vod_tag": "folder",
                        "style": {
                            "type": "oval",
                            "ratio": 1.0
                        }
                    }
                )
            return vod_list
        if mode in ("genres", "makers"):
            target_key = "genres" if mode == "genres" else "makers"
            cell_pattern = (
                r'(<div>\s*<a[^>]+href=["\'][^"\']*/'
                + target_key
                + r'/[^"\']+["\'][^>]*>[\s\S]*?</div>)'
            )
            cells = re.findall(cell_pattern, body)
            for idx, cell in enumerate(cells):
                href_m = re.search(
                    r'href=["\']([^"\']*/'
                    + target_key
                    + r'/[^"\']+)["\']',
                    cell
                )
                if not href_m:
                    continue
                clean_href = href_m.group(1).strip()
                if clean_href in seen_ids or clean_href.endswith(
                    ("/" + target_key, "/" + target_key + "/")
                ):
                    continue
                seen_ids.add(clean_href)
                title_m = re.search(
                    r'<a[^>]+class=["\'][^"\']*text-nord13[^"\']*["\'][^>]*>([\s\S]*?)</a>',
                    cell
                )
                if not title_m:
                    title_m = re.search(
                        r'<a[^>]+href=["\'][^"\']*/'
                        + target_key
                        + r'/[^"\']+["\'][^>]*>([\s\S]*?)</a>',
                        cell
                    )
                raw_title = title_m.group(1).strip() if title_m else ""
                title = html_mod.unescape(
                    re.sub(r'<[^>]+>', '', raw_title)
                ).strip()
                if not title:
                    continue
                count_m = re.search(
                    r'(\d+)\s*(?:条影片|條影片|部影片|部)',
                    cell
                )
                remarks = (
                    "%s部" % count_m.group(1)
                ) if count_m else ""
                first_char = title[0].strip().upper()
                bg_color, fg_color = self.color_palette[
                    idx % len(self.color_palette)
                ]
                card_pic = "https://dummyimage.com/640x360/%s/%s.png&text=%s" % (
                    bg_color,
                    fg_color,
                    urllib.parse.quote(first_char)
                )
                full_href = (
                    clean_href if clean_href.startswith("http")
                    else urllib.parse.urljoin(self._active_host, clean_href)
                )
                vod_list.append(
                    {
                        "vod_id": "folder@" + full_href,
                        "vod_name": title,
                        "vod_pic": card_pic,
                        "vod_remarks": format_remarks(
                            "蝴蝶影视",
                            remarks
                        ),
                        "vod_tag": "folder",
                        "style": {
                            "type": "rect",
                            "ratio": 1.78
                        }
                    }
                )
            return vod_list
        card_chunks = []
        if 'class="relative group' in body:
            card_chunks = body.split('class="relative group')[1:]
        elif 'class="thumbnail' in body:
            card_chunks = body.split('class="thumbnail')[1:]
        else:
            card_chunks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*(?:missav\.[^"\']+|/[^"\']+)["\'][^>]*>[\s\S]*?</a>)',
                body
            )
        for ch in card_chunks:
            href_m = re.search(
                r'href=["\']([^"\']*/(?:cn|dm\d+/cn)/([A-Za-z0-9_-]+))["\']',
                ch
            )
            if not href_m:
                continue
            full_href, dvd_id = href_m.groups()
            dvd_low = dvd_id.lower()
            if dvd_low in _BANNED_SLUGS or dvd_low in seen_ids or len(dvd_id) < 3:
                continue
            seen_ids.add(dvd_low)
            title = ""
            name_div_m = re.search(
                r'<div[^>]*class=["\'][^"\']*(?:title|my-2|font-semibold)[^"\']*["\'][^>]*>([\s\S]*?)</div>',
                ch
            )
            if name_div_m:
                cand_title = re.sub(
                    r'<[^>]+>',
                    '',
                    name_div_m.group(1)
                ).strip()
                if cand_title and cand_title.lower() != dvd_low and len(cand_title) >= len(dvd_id):
                    title = cand_title
            if not title:
                alt_m = re.search(
                    r'alt=["\']([^"\']+)["\']',
                    ch
                )
                if alt_m:
                    cand_alt = alt_m.group(1).strip()
                    if cand_alt and cand_alt.lower() != dvd_low and len(cand_alt) >= len(dvd_id):
                        title = cand_alt
            if not title:
                txt_cands = re.findall(r'>([^<]{4,120})<', ch)
                for tc in txt_cands:
                    t_str = tc.strip()
                    if t_str and t_str.lower() != dvd_low and len(t_str) > len(dvd_id):
                        if not any(
                            k in t_str for k in (
                                "item.",
                                "HD",
                                "FHD",
                                "4K",
                                ":",
                                "条影片"
                            )
                        ):
                            title = t_str
                            break
            if not title:
                title = dvd_id.upper()
            title = html_mod.unescape(title)
            pic_m = re.search(
                r'(?:data-src|data-original|src)=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']',
                ch,
                re.I
            )
            if pic_m and "item.dvd_id" not in pic_m.group(1):
                raw_pic = pic_m.group(1).strip()
            else:
                raw_pic = "https://fourhoi.com/%s/cover-t.jpg" % dvd_id
            clean_pic = self._proxy_pic(raw_pic)
            dur_m = re.search(r'(\d{1,2}:\d{2}(?::\d{2})?)', ch)
            dur = dur_m.group(1) if dur_m else ""
            if category_label:
                remarks_text = (
                    category_label + " · " + dur
                ) if dur else category_label
            else:
                remarks_text = dur
            full_url = (
                full_href if full_href.startswith("http")
                else urllib.parse.urljoin(self._active_host, full_href)
            )
            vod_list.append(
                {
                    "vod_id": full_url,
                    "vod_name": title,
                    "vod_pic": clean_pic,
                    "vod_remarks": format_remarks(
                        "蝴蝶影视",
                        remarks_text
                    ),
                    "style": {
                        "type": "rect",
                        "ratio": 1.78
                    }
                }
            )
        return vod_list

    def _page(self, cards, pg, html_text=""):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        pagecount = 0
        if html_text:
            nums = re.findall(r"[?&]page=(\d+)", html_text)
            if nums:
                pagecount = max(int(n) for n in nums)
        if pagecount < 1:
            if len(cards) >= 12:
                pagecount = pg + 1
            else:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                pagecount = pg
        return {
            "list": cards,
            "page": pg,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": len(cards)
        }

    def _brand_lines(self):
        rule = ""
        for _i in range(28):
            rule += "━"
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self._active_host,
            rule
        ]

    def _vod_content(self, desc, title, type_name, vid, rec_names):
        body = ""
        if desc:
            kept = []
            for line in str(desc).splitlines():
                clean_line = re.sub(r"\s+", " ", line).strip()
                if not clean_line:
                    continue
                if "导演" in clean_line:
                    continue
                if "已为您解析汇聚" in clean_line:
                    continue
                kept.append(clean_line)
            body = " ".join(kept).strip()
        if not body:
            fields = []
            for value in (title, type_name, self.siteName, vid):
                clean_value = re.sub(
                    r"\s+", " ", str(value or "")
                ).strip()
                if clean_value and "导演" not in clean_value:
                    fields.append(clean_value)
            if rec_names:
                names = []
                for name in rec_names[:6]:
                    clean_name = re.sub(
                        r"\s+", " ", str(name or "")
                    ).strip()
                    if clean_name and "导演" not in clean_name:
                        names.append(clean_name)
                if names:
                    fields.append("相关推荐：" + "、".join(names))
            body = " · ".join(fields)
        lines = self._brand_lines()
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _extract_packer_sources(self, html):
        if not html:
            return None
        m = re.search(
            r"eval\(function\(p,a,c,k,e,d\)\{(.*?)\}\('(.*?)',\s*(\d+),\s*(\d+),\s*'(.*?)'\.split\('\|'\)",
            html,
            re.S
        )
        if not m:
            return None
        p = m.group(2)
        a = int(m.group(3))
        c = int(m.group(4))
        k = m.group(5).split('|')
        dec = _unpack_packer(p, a, c, k)
        dec = dec.replace("\\'", "'").replace('\\"', '"')

        def pick(pat):
            mm = re.search(pat, dec)
            return mm.group(1) if mm else ""

        s1280 = pick(r"source1280\s*=\s*['\"]([^'\"]+)['\"]")
        s842 = pick(r"source842\s*=\s*['\"]([^'\"]+)['\"]")
        sAuto = pick(r"source\s*=\s*['\"]([^'\"]+)['\"]")
        if not s1280 and not s842 and not sAuto:
            return None
        return {
            "s1280": s1280,
            "s842": s842,
            "sAuto": sAuto
        }

    def _extract_surrit_uuid(self, html):
        if not html:
            return ""
        hls_match = re.search(
            r'hls\.loadSource\(["\']https?://[^/]+/([a-f0-9-]{36})/playlist\.m3u8["\']\)',
            html
        )
        if hls_match:
            return hls_match.group(1)
        urls_block = re.search(
            r'urls:\s*\[\s*["\']([^"\']+)["\']',
            html
        )
        if urls_block:
            target_link = urls_block.group(1)
            if "sample" not in target_link and "preview" not in target_link:
                u_m = re.search(r'([a-f0-9-]{36})', target_link)
                if u_m:
                    return u_m.group(1)
        scripts = re.findall(r'<script[^>]*>([\s\S]*?)</script>', html)
        for sc in scripts:
            if ("surrit.com" in sc or "sixyik.com" in sc) and "sample" not in sc:
                uuids = re.findall(
                    r'([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})',
                    sc
                )
                for u in uuids:
                    u_pos = sc.find(u)
                    surround = sc[
                        max(0, u_pos - 40):min(len(sc), u_pos + 60)
                    ]
                    if not any(
                        bad in surround for bad in (
                            "user_uuid",
                            "sample",
                            "preview",
                            "thumbnail",
                            "recombee"
                        )
                    ):
                        return u
        cands = re.findall(
            r'https?://(?:[a-z0-9-]+\.)?(?:surrit\.com|sixyik\.com)/([a-f0-9-]{36})/(?:playlist\.m3u8)?',
            html
        )
        for c in cands:
            c_pos = html.find(c)
            if "sample" not in html[
                max(0, c_pos - 30):min(len(html), c_pos + 60)
            ]:
                return c
        return ""

    def _extract_players(self, html):
        players = []
        packer = self._extract_packer_sources(html)
        if packer:
            for name, key in (
                ("1080P 超清专线", "s1280"),
                ("720P 高清专线", "s842"),
                ("自适应极速专线", "sAuto")
            ):
                url = packer.get(key) or ""
                if not url:
                    continue
                if "sample" in url or "preview" in url:
                    continue
                players.append((name, url))
        if not players:
            uuid = self._extract_surrit_uuid(html)
            if uuid:
                full_m = re.search(
                    r'https?://[a-z0-9.-]*surrit\.com/%s/playlist\.m3u8' % re.escape(uuid),
                    html,
                    re.I
                )
                if full_m:
                    real_m3u8 = full_m.group(0)
                else:
                    real_m3u8 = "https://surrit.com/%s/playlist.m3u8" % uuid
                players.append(("超清原画正片", real_m3u8))
        return players

    def _extract_genres(self, html):
        names = []
        if not html:
            return names
        if "</nav>" in html:
            html = html.split("</nav>", 1)[1]
        for m in re.finditer(
            r'<a[^>]+href=["\'](?:https?://[^"\']+)?/cn/genres/([^"\']+)["\'][^>]*>([^<]+)</a>',
            html,
            flags=re.IGNORECASE
        ):
            name = self._clean(m.group(2))
            if name and name not in names:
                names.append(name)
        return names

    def _extract_recs(self, html, self_url):
        recs = []
        if not html:
            return recs
        cards = self._parse_cards(html, "video")
        seen = set()
        for card in cards:
            url = card.get("vod_id") or ""
            if not url or url == self_url:
                continue
            if self._path_of(url) == self._path_of(self_url):
                continue
            if url in seen:
                continue
            seen.add(url)
            title = self._clean_ep_name(card.get("vod_name") or "")
            if not title:
                continue
            recs.append((url, title))
            if len(recs) >= 12:
                break
        return recs

    def _detail(self, video_id):
        raw = str(video_id or "").strip()
        if not raw:
            return {
                "list": [],
                "msg": "无效视频ID"
            }
        if raw.startswith("folder@"):
            return {
                "list": [],
                "msg": "目录链接不是视频"
            }
        origin_href = ""
        vid = raw
        if "@@" in raw:
            vid, origin_href = raw.split("@@", 1)
        if origin_href:
            target = origin_href
        elif vid.startswith("http"):
            target = vid
        else:
            target = "/dm247/cn/" + vid
        target = target.split("#", 1)[0]
        target_path = self._path_of(target).split("?", 1)[0]
        dvd = target_path.rstrip("/").split("/")[-1]
        candidates = [target]
        fallback = "/dm247/cn/" + dvd
        if self._path_of(fallback) != self._path_of(target):
            candidates.append(fallback)
        html = ""
        served_url = ""
        not_found = False
        last_error = None
        for u in candidates:
            try:
                res = self._fetch_site(u)
            except RuntimeError as e:
                last_error = e
                continue
            if int(res.get("code") or 0) != 200:
                not_found = True
                continue
            html = res.get("text") or ""
            served_url = res.get("final_url") or u
            break
        if not html:
            if not_found and last_error is None:
                return {
                    "list": [],
                    "msg": "未找到该影片"
                }
            if last_error is not None:
                raise last_error
            raise RuntimeError("MissAV 详情页拉取失败")
        target = served_url
        title_m = re.search(r'<title>(.*?)</title>', html, re.I)
        vod_name = vid.upper() if not vid.startswith("http") else dvd.upper()
        if title_m:
            t_raw = title_m.group(1).split(" | ")[0].split(" - ")[0].strip()
            if t_raw:
                vod_name = t_raw
        vod_name = html_mod.unescape(vod_name)
        actress_matches = re.findall(
            r'<a[^>]+href=["\'][^"\']*/actresses/[^"\']+["\'][^>]*>([\s\S]*?)</a>',
            html
        )
        clean_actresses = []
        for a in actress_matches:
            name = re.sub(r'<[^>]+>', '', a).strip()
            if name and not any(
                k in name for k in (
                    "排行",
                    "Ranking",
                    "一览",
                    "SEP",
                    "OCT",
                    "NOV",
                    "202"
                )
            ):
                if name not in clean_actresses:
                    clean_actresses.append(name)
        if clean_actresses:
            actor_text = ", ".join(clean_actresses + [self.brandActor])
        else:
            actor_text = self.brandActor
        desc_m = re.search(
            r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']*)["\']',
            html
        )
        desc = desc_m.group(1).strip() if desc_m else ""
        genres = self._extract_genres(html)
        type_name = genres[0] if genres else ""
        players = self._extract_players(html)
        recs = self._extract_recs(html, target)
        rec_names = [t for _, t in recs]
        vod_content = self._vod_content(
            html_mod.unescape(desc),
            vod_name,
            type_name,
            dvd,
            rec_names
        )
        og_pic_m = re.search(
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            html
        )
        poster_m = re.search(r'poster=["\']([^"\']+)["\']', html)
        if og_pic_m and og_pic_m.group(1).strip():
            clean_pic = og_pic_m.group(1).strip()
        elif poster_m and poster_m.group(1).strip():
            clean_pic = poster_m.group(1).strip()
        else:
            clean_pic = "https://fourhoi.com/%s/cover-n.jpg" % dvd
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        pure_pic = self._normalize_pic(clean_pic)
        episodes = []
        for i, (p_name, p_url) in enumerate(players):
            if i == 0:
                value = target
            else:
                value = target + "?player=" + str(i)
            episodes.append("%s$%s" % (p_name, value))
        for rec_url, rec_title in recs:
            episodes.append(
                "%s$%s@@@%s" % (rec_title, rec_url, rec_title)
            )
        if not episodes:
            episodes.append("正片$" + target)
        return {
            "list": [
                {
                    "vod_id": raw,
                    "vod_name": vod_name,
                    "vod_pic": self._proxy_pic(pure_pic),
                    "vod_bg": pure_pic,
                    "vod_background": pure_pic,
                    "vod_banner": pure_pic,
                    "vod_actor": actor_text,
                    "vod_director": self.brandDirector,
                    "vod_remarks": "蝴蝶影视",
                    "vod_content": vod_content,
                    "type_name": type_name,
                    "vod_play_from": "蝴蝶专线",
                    "vod_play_url": "#".join(episodes),
                    "style": {
                        "type": "rect",
                        "ratio": 1.78
                    }
                }
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        out = []
        for vid in ids:
            res = self._detail(vid)
            if not res.get("list"):
                return {
                    "list": [],
                    "msg": res.get("msg") or "详情页拉取失败"
                }
            out.extend(res["list"])
        return {
            "list": out
        }

    def playerContent(self, flag, id, vipFlags):
        if vipFlags is None or not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if "@@@" in raw:
            raw = raw.split("@@@", 1)[0]
        if raw.startswith("http") and self.isVideoFormat(raw):
            return {
                "parse": 0,
                "url": raw,
                "header": {
                    "User-Agent": self._ua,
                    "Referer": self._active_host + "/",
                    "Origin": self._active_host,
                    "Accept": "*/*",
                    "Connection": "keep-alive"
                }
            }
        index = 0
        detail_url = raw
        if "?player=" in raw:
            detail_url, idx_str = raw.rsplit("?player=", 1)
            try:
                index = int(idx_str)
            except Exception:
                index = 0
        if not detail_url.startswith("http"):
            detail_url = "/dm247/cn/" + detail_url
        res = self._fetch_site(detail_url)
        if int(res.get("code") or 0) != 200:
            return {
                "parse": 0,
                "msg": "未找到该影片"
            }
        html = res.get("text") or ""
        served_host = res.get("host") or self._active_host
        players = self._extract_players(html)
        if not players or index < 0 or index >= len(players):
            return {
                "parse": 0,
                "msg": "播放地址未返回"
            }
        url = players[index][1]
        headers = {
            "User-Agent": self._ua,
            "Referer": served_host + "/",
            "Origin": served_host,
            "Accept": "*/*",
            "Connection": "keep-alive"
        }
        if ".m3u8" in url.lower():
            return {
                "parse": 0,
                "url": url,
                "header": headers
            }
        return {
            "parse": 0,
            "url": url,
            "header": headers,
            "format": "hls"
        }

    def homeContent(self, filter):
        classes = [
            {"type_name": "中文字幕", "type_id": "chinese_subtitle"},
            {"type_name": "最近更新", "type_id": "new"},
            {"type_name": "新作上市", "type_id": "release"},
            {"type_name": "无码流出", "type_id": "uncensored_leak"},
            {"type_name": "女优一览", "type_id": "actresses"},
            {"type_name": "女优排行", "type_id": "actresses_ranking"},
            {"type_name": "全部类型", "type_id": "genres"},
            {"type_name": "全部发行商", "type_id": "makers"},
            {"type_name": "VR 专区", "type_id": "vr"},
            {"type_name": "今日热门", "type_id": "today_hot"},
            {"type_name": "本周热门", "type_id": "weekly_hot"},
            {"type_name": "本月热门", "type_id": "monthly_hot"},
            {"type_name": "FC2", "type_id": "fc2"},
            {"type_name": "HEYZO", "type_id": "heyzo"},
            {"type_name": "东京热", "type_id": "tokyohot"},
            {"type_name": "一本道", "type_id": "1pondo"},
            {"type_name": "加勒比", "type_id": "caribbeancom"},
            {"type_name": "加勒比PR", "type_id": "caribbeancompr"},
            {"type_name": "天然素人", "type_id": "10musume"},
            {"type_name": "熟女俱乐部", "type_id": "pacopacomama"},
            {"type_name": "Gachinco", "type_id": "gachinco"},
            {"type_name": "SIRO", "type_id": "siro"},
            {"type_name": "LUXU", "type_id": "luxu"},
            {"type_name": "GANA", "type_id": "gana"},
            {"type_name": "S-CUTE", "type_id": "scute"},
            {"type_name": "PRESTIGE", "type_id": "maan"},
            {"type_name": "ARA", "type_id": "ara"},
            {"type_name": "顽皮4610", "type_id": "naughty4610"},
            {"type_name": "顽皮0930", "type_id": "naughty0930"},
            {"type_name": "麻豆传媒", "type_id": "madou"},
            {"type_name": "TWAV", "type_id": "twav"},
            {"type_name": "Furuke", "type_id": "furuke"},
            {"type_name": "人妻斩", "type_id": "marriedslash"},
            {"type_name": "XXX-AV", "type_id": "xxxav"}
        ]
        result = {
            "class": classes
        }
        if filter:
            filter_sort = {
                "key": "sort",
                "name": "排序",
                "init": "default",
                "value": [
                    {"n": "默认排序", "v": "default"},
                    {"n": "发行日期", "v": "released_at"},
                    {"n": "最近更新", "v": "published_at"},
                    {"n": "收藏最多", "v": "saved"},
                    {"n": "今日浏览", "v": "today_views"},
                    {"n": "本周浏览", "v": "weekly_views"},
                    {"n": "本月浏览", "v": "monthly_views"},
                    {"n": "总浏览数", "v": "views"}
                ]
            }
            filter_type = {
                "key": "filters",
                "name": "过滤",
                "init": "all",
                "value": [
                    {"n": "所有", "v": "all"},
                    {"n": "单人作品", "v": "individual"},
                    {"n": "多人作品", "v": "multiple"},
                    {"n": "中文字幕", "v": "chinese-subtitle"}
                ]
            }
            height_ranges = [
                "131-135",
                "136-140",
                "141-145",
                "146-150",
                "151-155",
                "156-160",
                "161-165",
                "166-170",
                "171-175",
                "176-180",
                "181-185",
                "186-190"
            ]
            filter_actress_height = {
                "key": "height",
                "name": "身高",
                "init": "all",
                "value": [{"n": "选择身高", "v": "all"}] + [
                    {"n": "%scm" % r, "v": r} for r in height_ranges
                ]
            }
            cups = [
                "A",
                "B",
                "C",
                "D",
                "E",
                "F",
                "G",
                "H",
                "I",
                "J",
                "K",
                "L",
                "M",
                "N",
                "O",
                "P",
                "Q"
            ]
            filter_actress_cup = {
                "key": "cup",
                "name": "罩杯",
                "init": "all",
                "value": [{"n": "选择罩杯", "v": "all"}] + [
                    {"n": "%s 罩杯" % c, "v": c} for c in cups
                ]
            }
            filter_actress_age = {
                "key": "age",
                "name": "年龄",
                "init": "all",
                "value": [
                    {"n": "选择年龄", "v": "all"},
                    {"n": "< 20", "v": "<20"},
                    {"n": "20 - 30", "v": "20-30"},
                    {"n": "30 - 40", "v": "30-40"},
                    {"n": "40 - 50", "v": "40-50"},
                    {"n": "50 - 60", "v": "50-60"},
                    {"n": "> 60", "v": ">60"}
                ]
            }
            years = [str(y) for y in range(2026, 2007, -1)]
            filter_actress_debut = {
                "key": "debut",
                "name": "出道年份",
                "init": "all",
                "value": [{"n": "选择出道年份", "v": "all"}] + [
                    {"n": "%s 以前" % y, "v": y} for y in years
                ]
            }
            filter_actress_sort = {
                "key": "sort",
                "name": "排序",
                "init": "default",
                "value": [
                    {"n": "默认排序", "v": "default"},
                    {"n": "影片最多", "v": "videos"}
                ]
            }
            filters_dict = {}
            for item in classes:
                cid = item["type_id"]
                if cid == "actresses":
                    filters_dict[cid] = [
                        filter_actress_sort,
                        filter_actress_height,
                        filter_actress_cup,
                        filter_actress_age,
                        filter_actress_debut
                    ]
                elif cid not in ("actresses_ranking", "genres", "makers"):
                    filters_dict[cid] = [filter_sort, filter_type]
            result["filters"] = filters_dict
        return result

    def homeVideoContent(self):
        res = self._fetch_site("/dm247/cn")
        if int(res.get("code") or 0) != 200:
            return {
                "list": []
            }
        vod_list = self._parse_cards(res.get("text", ""), "video")
        return {
            "list": vod_list[:16]
        }
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍

    def categoryContent(self, tid, pg, filter, extend):
        slug = str(tid).strip()
        page = int(pg) if str(pg).isdigit() else 1
        if slug.startswith("folder@"):
            target_url = slug.replace("folder@", "")
            parse_mode = "video"
        else:
            route_path = self.categoryRoutes.get(
                slug,
                self.categoryRoutes["chinese_subtitle"]
            )
            target_url = route_path
            if slug == "actresses":
                parse_mode = "actress"
            elif slug == "actresses_ranking":
                parse_mode = "actress_ranking"
            elif slug in ("genres", "makers"):
                parse_mode = slug
            else:
                parse_mode = "video"
        query_parts = []
        if page > 1:
            query_parts.append("page=%d" % page)
        if isinstance(extend, dict):
            if parse_mode == "actress":
                for param_k in ("height", "cup", "age", "debut"):
                    val = extend.get(param_k)
                    if val and val != "all":
                        query_parts.append(
                            "%s=%s" % (
                                param_k,
                                urllib.parse.quote(str(val))
                            )
                        )
                sort_val = extend.get("sort")
                if sort_val and sort_val != "default":
                    query_parts.append("sort=%s" % sort_val)
            elif parse_mode == "video":
                active_sort = extend.get("sort", "default")
                if active_sort and active_sort != "default":
                    query_parts.append("sort=%s" % active_sort)
                active_filters = extend.get("filters", "all")
                if active_filters and active_filters != "all":
                    query_parts.append("filters=%s" % active_filters)
        if query_parts:
            sep = "&" if "?" in target_url else "?"
            target_url = "%s%s%s" % (
                target_url,
                sep,
                "&".join(query_parts)
            )
        res = self._fetch_site(target_url)
        if int(res.get("code") or 0) != 200:
            return self._page([], page, "")
        cat_label = (
            self.categoryLabels.get(slug, "")
            if parse_mode == "video" else ""
        )
        vod_list = self._parse_cards(
            res.get("text", ""),
            parse_mode,
            cat_label
        )
        return self._page(vod_list, page, res.get("text", ""))

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if str(pg).isdigit() else 1
        search_url = "/cn/search/%s" % urllib.parse.quote(str(key))
        if page > 1:
            search_url = "%s?page=%d" % (search_url, page)
        res = self._fetch_site(search_url)
        if int(res.get("code") or 0) != 200:
            return self._page([], page, "")
        vod_list = self._parse_cards(res.get("text", ""), "video")
        return self._page(vod_list, page, res.get("text", ""))

    def action(self, action):
        return {
            "msg": "ok"
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        url = ""
        if isinstance(params, dict):
            url = params.get("url") or ""
        if not url or not str(url).startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(
                str(url),
                {
                    "headers": {
                        "User-Agent": self._ua,
                        "Referer": self._active_host + "/",
                        "Accept": "*/*"
                    },
                    "timeout": TIMEOUT_MS,
                    "buffer": 3
                }
            )
        except Exception as e:
            return [502, "text/plain", str(e).encode("utf-8", "ignore")]
        code = int(resp.get("code") or 0)
        if code < 200 or code >= 300:
            return [502, "text/plain", b"bad status"]
        data = resp.get("content") or b""
        if isinstance(data, str):
            data = data.encode("utf-8", "ignore")
        if len(data) > _IMG_MAX_BYTES:
            return [502, "text/plain", b"too large"]
        mime = self._mime_of(data)
        if not mime:
            return [404, "text/plain", b"bad image magic"]
        return [200, mime, data]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
