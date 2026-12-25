# ThisAV FongMi 爬虫 v1.1.0（Rocky，2026-12-03）
import base64
import json
import time
import re
from urllib.parse import quote, unquote, urlsplit

from base.spider import Spider as BaseSpider

DEFAULT_HOST = "https://jable01.com"
NAV_URLS = ["https://x99dh.cc", "https://x99dh.one"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
SITE_NAME = "ThisAV"
PAGE_SIZE = 12
PROXY_MAX_BYTES = 20 * 1024 * 1024
FALLBACK_PIC_HOST = "https://spic2-147.71352.men"
BLOCK_MSG = "ThisAV 暂时无法访问，请稍后再试"
NOT_FOUND_MSG = "未找到该视频"

VIDEO_SORT_OPTIONS = [
    ("default", "默认排序"),
    ("released_at", "发行日期"),
    ("published_at", "最近更新"),
    ("saved", "收藏最多"),
    ("today_views", "今日浏览"),
    ("weekly_views", "本周浏览"),
    ("monthly_views", "本月浏览"),
    ("views", "总浏览数"),
]

VIDEO_FILTER_OPTIONS = [
    ("all", "所有"),
    ("individual", "单人作品"),
    ("multiple", "多人作品"),
    ("chinese-subtitle", "中文字幕"),
]

FALLBACK_ACTRESS_OPTIONS = [
    ("", "全部女优 (默认最新)"),
    ("yua-mikami", "三上悠亚"),
    ("eimi-fukada", "深田咏美"),
    ("kanna-hashimoto", "桥本有菜"),
    ("saeko-matsushita", "松下纱荣子"),
    ("kana-momonogi", "桃乃木香奈"),
    ("minami-aizawa", "相泽南"),
    ("shoko-takahashi", "高桥圣子"),
    ("tsukasa-aoi", "葵司"),
    ("yuna-shiina", "椎名由奈"),
    ("airi-suzumura", "铃村爱里"),
    ("remu-suzumori", "凉森玲梦"),
    ("ichika-matsumoto", "松本一香"),
    ("mirei-uno", "宇野美玲"),
    ("saika-kawakita", "河北彩花"),
    ("miru-sakamichi", "坂道美琉"),
    ("mei-itsukaichi", "五日市芽依"),
    ("karen-kaede", "枫花恋"),
    ("tsubasa-amami", "天海翼"),
    ("julia", "JULIA"),
    ("hitomi", "Hitomi"),
]

FALLBACK_RANKING_OPTIONS = [("", "女优排行榜 (默认最新)")] + FALLBACK_ACTRESS_OPTIONS[1:]

FALLBACK_GENRE_OPTIONS = [
    ("", "全部题材 (默认最新)"),
    ("chinese-subtitle", "中文字幕"),
    ("VR", "VR专区"),
    ("uncensored-leak", "无码流出"),
    ("big-tits", "巨乳"),
    ("beautiful-girl", "美少女"),
    ("married-woman", "人妻"),
    ("mature-woman", "熟女"),
    ("uniform", "制服"),
    ("stockings", "丝袜"),
    ("ol", "OL"),
    ("female-teacher", "女教师"),
    ("nurse", "护士"),
    ("maid", "女仆"),
    ("sailor-suit", "水手服"),
    ("swimsuit", "泳装"),
    ("cosplay", "Cosplay"),
    ("creampie", "中出"),
    ("blowjob", "口交"),
    ("footjob", "足交"),
    ("paizuri", "乳交"),
    ("anal", "肛交"),
    ("3p", "3P"),
    ("group", "群交"),
    ("ntr", "NTR"),
    ("incest", "乱伦"),
    ("rape", "强奸"),
    ("bondage", "捆绑调教"),
    ("lesbian", "女同"),
    ("solo", "单体作品"),
]

FALLBACK_MAKER_OPTIONS = [
    ("", "全部发行商 (默认最新)"),
    ("S1", "S1 NO.1 STYLE"),
    ("MOODYZ", "MOODYZ"),
    ("IdeaPocket", "IDEA POCKET"),
    ("Prestige", "PRESTIGE"),
    ("Premium", "PREMIUM"),
    ("SOD", "SOD Create"),
    ("Madonna", "Madonna"),
    ("Attackers", "ATTACKERS"),
    ("Fitch", "Fitch"),
    ("E-Body", "E-BODY"),
    ("Kawaii", "kawaii*"),
    ("Faleno", "FALENO"),
    ("Dahlia", "DAHLIA"),
    ("Wan", "WANZ FACTORY"),
    ("OPPAI", "OPPAI"),
    ("Honnaka", "本中"),
    ("Das", "DAS"),
    ("Ro", "ROOKIE"),
    ("Tameike", "溜池ゴロー"),
    ("Muku", "无垢"),
]

CLASS_LIST = [
    ("/dm278/cn/chinese-subtitle", "中文字幕"),
    ("/dm539/cn/new", "最近更新"),
    ("/dm635/cn/release", "新作上市"),
    ("/dm817/cn/uncensored-leak", "无码流出"),
    ("filter@@actress", "女优一览"),
    ("filter@@actress_ranking", "女优排行"),
    ("filter@@genre", "全部类型"),
    ("filter@@maker", "全部发行商"),
    ("/cn/genres/VR", "VR专区"),
    ("/dm301/cn/today-hot", "今日热门"),
    ("/dm170/cn/weekly-hot", "本周热门"),
    ("/dm273/cn/monthly-hot", "本月热门"),
    ("/dm597/cn/fc2", "FC2"),
    ("/dm2208642/cn/heyzo", "HEYZO"),
    ("/dm42/cn/tokyohot", "东京热"),
    ("/dm5199603/cn/1pondo", "一本道"),
    ("/dm7704788/cn/caribbeancom", "加勒比"),
    ("/dm91887/cn/caribbeancompr", "加勒比PR"),
    ("/dm7208981/cn/10musume", "天然素人"),
    ("/dm3600557/cn/pacopacomama", "熟女俱乐部"),
    ("/dm150/cn/gachinco", "Gachinco"),
    ("/dm36/cn/siro", "SIRO"),
    ("/dm34/cn/luxu", "LUXU"),
    ("/dm34/cn/gana", "GANA"),
    ("/dm38/cn/scute", "S-CUTE"),
    ("/dm1004/cn/maan", "PRESTIGE"),
    ("/dm34/cn/ara", "ARA"),
    ("/dm33/cn/naughty4610", "顽皮4610"),
    ("/dm37/cn/naughty0930", "顽皮0930"),
    ("/dm63/cn/madou", "麻豆传媒"),
    ("/dm31/cn/twav", "TWAV"),
    ("/dm15/cn/furuke", "Furuke"),
    ("/dm37/cn/marriedslash", "人妻斩"),
    ("/dm42/cn/xxxav", "XXX-AV"),
]

BANNED_SLUGS = {
    "chinese-subtitle": True, "new": True, "release": True,
    "uncensored-leak": True, "today-hot": True, "weekly-hot": True,
    "monthly-hot": True, "genres": True, "actresses": True,
    "makers": True, "series": True, "tags": True, "vip": True,
    "saved": True, "playlists": True, "history": True, "login": True,
    "register": True, "siro": True, "luxu": True, "gana": True,
}

BLOCK_RE = re.compile(r"""<div[^>]+class=["'][^"']*(?:relative\s+group|thumbnail)[^"']*["'][^>]*>([\s\S]*?)(?=<div[^>]+class=["'][^"']*(?:relative\s+group|thumbnail)[^"']*["']|</section>|<footer|<nav\s+aria-label)""", re.I)
LINK_BLOCK_RE = re.compile(r"""<a[^>]+href=["']([^"']*\/(?:cn|dm\d+\/cn)\/([A-Za-z0-9_\-]+))["'][^>]*>([\s\S]*?)</a>""", re.I)
HREF_RE = re.compile(r"""href=["']([^"']*\/(?:cn|dm\d+\/cn)\/([A-Za-z0-9_\-]+))["']""", re.I)
NAME_DIV_RE = re.compile(r"""<div[^>]*class=["'][^"']*(?:title|my-2|font-semibold)[^"']*["'][^>]*>([\s\S]*?)</div>""", re.I)
ALT_RE = re.compile(r"""alt=["']([^"']+)["']""", re.I)
ANCHOR_RE = re.compile(r"<a[^>]*>([\s\S]*?)</a>", re.I)
PIC_RE = re.compile(r"""(?:data-src|data-original|src)=["']([^"']+\.(?:jpg|jpeg|png|webp)[^"']*)["']""", re.I)
DUR_RE = re.compile(r"(\d{1,2}:\d{2}(?::\d{2})?)")
TITLE_RE = re.compile(r"<title>([\s\S]*?)</title>", re.I)
OG_IMAGE_RE = re.compile(r"""<meta\s+property=["']og:image["']\s+content=["']([^"']+)["']""", re.I)
GENRE_A_RE = re.compile(r"""<a[^>]+href=["'][^"']*\/genres\/[^"']+["'][^>]*>([\s\S]*?)</a>""", re.I)
PACKER_RE = re.compile(r"""\}\s*\(\s*['"]([\s\S]*?)['"]\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*['"]([^'"]+)['"]\.split\(['"]\|['"]\)""")
SRC_1280_RE = re.compile(r"""source1280\s*=\s*['"]([^'"]+)['"]""")
SRC_842_RE = re.compile(r"""source842\s*=\s*['"]([^'"]+)['"]""")
SRC_AUTO_RE = re.compile(r"""source\s*=\s*['"]([^'"]+)['"]""")
DOMAIN_RE = re.compile(r"^https?://(([a-zA-Z0-9\-]+\.)+[a-zA-Z]{2,})/")
ORIGIN_RE = re.compile(r"^(https?://[^/]+)", re.I)
B64_BLOCK_RE = re.compile(r"""["']([A-Za-z0-9+/=]{100,})["']""")
PACKER_CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _chr_safe(code):
    try:
        return chr(code)
    except Exception:
        return ""


def decode_entities(text):
    if not text:
        return ""
    t = str(text)
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = t.replace("&quot;", '"').replace("&#039;", "'").replace("&apos;", "'")
    t = re.sub(r"&#x([0-9a-fA-F]+);", lambda m: _chr_safe(int(m.group(1), 16)), t)
    t = re.sub(r"&#(\d+);", lambda m: _chr_safe(int(m.group(1))), t)
    return t


def strip_tags(html):
    if not html:
        return ""
    clean = re.sub(r"<[^>]+>", " ", str(html))
    clean = decode_entities(clean)
    return re.sub(r"[\r\n\t\s]+", " ", clean).strip()


def unwrap_html(raw):
    if not raw:
        return ""
    t = str(raw).strip()
    if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
        try:
            dec = json.loads(t)
            if isinstance(dec, str) and dec:
                return dec
        except Exception:
            t = t[1:-1]
    t = t.replace('\\"', '"').replace("\\/", "/")
    t = t.replace("\\r\\n", "\n").replace("\\n", "\n").replace("\\t", " ")
    return t


def resolve_full_url(raw_url, host):
    if not raw_url:
        return ""
    u = str(raw_url).strip().replace("&amp;", "&")
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return host + u
    if not u.startswith("http"):
        return host + "/" + u
    return u


def extract_relative_path(full_url, host):
    u = str(full_url or "").strip()
    if u.startswith(host):
        rel = u[len(host):]
        return rel if rel else "/"
    m = re.match(r"^https?://[^/]+(/.*)$", u, re.I)
    if m and m.group(1):
        return m.group(1)
    return u if u.startswith("/") else ("/" + u)


def _banned(line):
    text = str(line or "")
    if "导演" in text:
        return True
    if "已为您解析汇聚" in text:
        return True
    if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", text):
        return True
    return False


def _fold(text):
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _summary_field(text):
    value = _fold(text).replace("导演", "")
    if "已为您解析汇聚" in value:
        value = ""
    return _fold(value)


def _structured_body(title, cat, source, code, related):
    parts = []
    for label, value in (("标题：", title), ("分类：", cat), ("片源：", source), ("编号：", code)):
        clean = _summary_field(value)
        if clean and not _banned(clean):
            parts.append(label + clean)
    names = []
    for name in related or []:
        clean = _summary_field(name)
        if clean and not _banned(clean) and clean not in names:
            names.append(clean)
        if len(names) >= 6:
            break
    if names:
        parts.append("相关推荐：" + "、".join(names))
    while parts:
        line = " · ".join(parts)
        if not _banned(line):
            return line
        parts = parts[:-1]
    return ""


def _brand_block(host):
    return "\n".join([
        "影视交流群: @channel",
        "当前主站: " + host,
        "━" * 28,
    ])


def format_remarks(meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % ("影视", clean_meta)
    return "影视"


def _int2base(x, base):
    if x < 0:
        return "-" + _int2base(-x, base)
    res = []
    while x > 0:
        res.append(PACKER_CHARS[x % base])
        x //= base
    return "".join(reversed(res)) if res else "0"


def unpack_packer(p, a, c, k):
    table = {}
    idx = c
    while idx > 0:
        idx -= 1
        key = _int2base(idx, a)
        val = k[idx] if idx < len(k) and k[idx] else key
        table[key] = val
    return re.sub(r"\b\w+\b", lambda m: table.get(m.group(0), m.group(0)), str(p))


def rewrite_domain(url, host):
    return DOMAIN_RE.sub(lambda m: host + "/jmpres/" + m.group(1) + "/", url, count=1)


def _options(pairs):
    return [{"n": name, "v": value} for value, name in pairs]


def _standard_rows():
    return [
        {"key": "sort", "name": "排序", "init": "default", "value": _options(VIDEO_SORT_OPTIONS)},
        {"key": "filters", "name": "过滤", "init": "all", "value": _options(VIDEO_FILTER_OPTIONS)},
    ]


def _slug_rows(label, pairs):
    rows = [{"key": "slug", "name": label, "init": "", "value": _options(pairs)}]
    rows.extend(_standard_rows())
    return rows


def _build_filters():
    filters = {}
    for tid, _name in CLASS_LIST:
        if tid == "filter@@actress":
            filters[tid] = _slug_rows("选择女优", FALLBACK_ACTRESS_OPTIONS)
        elif tid == "filter@@actress_ranking":
            filters[tid] = _slug_rows("热门榜女优", FALLBACK_RANKING_OPTIONS)
        elif tid == "filter@@genre":
            filters[tid] = _slug_rows("选择类型", FALLBACK_GENRE_OPTIONS)
        elif tid == "filter@@maker":
            filters[tid] = _slug_rows("选择发行商", FALLBACK_MAKER_OPTIONS)
        else:
            filters[tid] = _standard_rows()
    return filters


FILTER_MAP = _build_filters()


def _page_result(items, page, msg=""):
    if not items:
        result = {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        if msg:
            result["msg"] = msg
        return result
    pagecount = page + 1 if len(items) >= PAGE_SIZE else page
    return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": 0}


class Spider(BaseSpider):
    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self._custom_host = False
        self._live_host = ""
        self._discover_fail_at = 0.0

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self._custom_host = False
        self._live_host = ""
        self._discover_fail_at = 0.0
        custom = ""
        if isinstance(extend, dict):
            custom = str(extend.get("host") or "").strip()
        elif isinstance(extend, str):
            text = extend.strip()
            if text.startswith("{"):
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        custom = str(data.get("host") or "").strip()
                except Exception:
                    custom = ""
            elif text:
                custom = text
        if custom and custom.startswith("http"):
            self.host = custom.rstrip("/")
            self._custom_host = True
        return None

    def _fetch_raw(self, url, referer):
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else url,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        try:
            result = self.net.req(url, {
                "method": "GET",
                "headers": headers,
                "timeout": 8000,
                "buffer": 3,
            })
            if not isinstance(result, dict) or result.get("error"):
                raise RuntimeError(BLOCK_MSG)
            code = int(result.get("code") or 0)
            body = result.get("content") or b""
            if isinstance(body, str):
                body = body.encode("utf-8", "ignore")
            text = body.decode("utf-8", "ignore") if body else ""
            if 200 <= code < 300 and text:
                return code, unwrap_html(text), url
            return code, (unwrap_html(text) if text else ""), url
        except Exception:
            if url.startswith("https://"):
                http_url = "http://" + url[len("https://"):]
                try:
                    result = self.net.req(http_url, {
                        "method": "GET",
                        "headers": headers,
                        "timeout": 8000,
                        "buffer": 3,
                    })
                    if isinstance(result, dict) and not result.get("error"):
                        code = int(result.get("code") or 0)
                        body = result.get("content") or b""
                        if isinstance(body, str):
                            body = body.encode("utf-8", "ignore")
                        text = body.decode("utf-8", "ignore") if body else ""
                        if 200 <= code < 300 and text:
                            return code, unwrap_html(text), http_url
                except Exception:
                    pass
        return 0, "", url

    def _discover_host(self):
        for nav in NAV_URLS:
            _status, text, _url = self._fetch_raw(nav, nav + "/")
            if not text:
                continue
            blocks = [m.group(1) for m in B64_BLOCK_RE.finditer(text)]
            if not blocks:
                blocks = re.findall(r"[A-Za-z0-9+/=]{1000,}", text)
            for block in blocks:
                try:
                    padded = block + "=" * (-len(block) % 4)
                    decoded = base64.b64decode(padded).decode("utf-8", "ignore")
                    unquoted = unquote(decoded)
                except Exception:
                    continue
                if "MissAV" not in unquoted or "[" not in unquoted:
                    continue
                candidates = []
                try:
                    site_list = json.loads(unquoted)
                except Exception:
                    site_list = None
                if isinstance(site_list, list):
                    for item in site_list:
                        if not isinstance(item, dict) or item.get("name") != "MissAV":
                            continue
                        if item.get("url"):
                            candidates.append(item["url"])
                        urls = item.get("urls")
                        if isinstance(urls, list):
                            for entry in urls:
                                if isinstance(entry, dict) and entry.get("url") and entry["url"] not in candidates:
                                    candidates.append(entry["url"])
                if not candidates:
                    pos = unquoted.find('"name": "MissAV"')
                    if pos >= 0:
                        segment = unquoted[pos:pos + 6000]
                        for found in re.findall(r'"url":\s*"(https?://[^"]+)"', segment):
                            if found not in candidates:
                                candidates.append(found)
                for cand in candidates:
                    om = ORIGIN_RE.match(str(cand))
                    if om and om.group(1):
                        base = om.group(1)
                        chk_status, chk_text, _u = self._fetch_raw(base + "/dm247/cn", base + "/")
                        if chk_status == 200 and chk_text:
                            return base
        return DEFAULT_HOST

    def _get_host(self, force=False):
        if self._custom_host:
            return self.host
        if not force and self._live_host:
            return self._live_host
        if force and self._live_host and time.time() - self._discover_fail_at < 120:
            return self._live_host
        active = self._discover_host()
        if active == DEFAULT_HOST and self._live_host:
            self._discover_fail_at = time.time()
            return self._live_host
        self._live_host = active.rstrip("/")
        self.host = self._live_host
        return self._live_host

    def _fetch_safe(self, path_or_url, custom_referer=""):
        host = self._get_host()
        url = resolve_full_url(path_or_url, host)
        ref = custom_referer if custom_referer else (host + "/dm247/cn")
        status, text, final_url = self._fetch_raw(url, ref)
        if (status in (0, 404, 502, 503) or not text) and not self._custom_host:
            refreshed = self._get_host(force=True)
            if refreshed and refreshed != host:
                retry_url = ORIGIN_RE.sub(refreshed, url, count=1)
                retry_status, retry_text, retry_final = self._fetch_raw(retry_url, refreshed + "/dm247/cn")
                if retry_status != 0 or retry_text:
                    return retry_status, retry_text, refreshed, retry_final
                if status == 404:
                    return status, text, host, final_url
                return retry_status, retry_text, refreshed, retry_final
        return status, text, host, final_url

    def _poster_url(self, raw_pic, host):
        if not raw_pic:
            return ""
        return self.proxyUrl({"type": "img", "url": resolve_full_url(raw_pic, host)})

    def _parse_cards(self, html_text, host):
        items = []
        if not html_text:
            return items
        body = html_text
        if "</nav>" in body:
            body = body.split("</nav>", 1)[1]
        elif "</header>" in body:
            body = body.split("</header>", 1)[1]

        blocks = BLOCK_RE.findall(body)
        if not blocks:
            blocks = [m.group(0) for m in LINK_BLOCK_RE.finditer(body)]

        seen = {}
        for chunk in blocks:
            if not chunk:
                continue
            href_match = HREF_RE.search(chunk)
            if not href_match:
                continue
            raw_href = href_match.group(1).strip()
            dvd_id = href_match.group(2).strip()
            dvd_low = dvd_id.lower()
            if BANNED_SLUGS.get(dvd_low) or seen.get(dvd_low) or len(dvd_id) < 3:
                continue

            vod_name = ""
            name_match = NAME_DIV_RE.search(chunk)
            if name_match:
                cand = strip_tags(name_match.group(1))
                if cand and cand.lower() != dvd_low and len(cand) >= len(dvd_id):
                    vod_name = cand
            if not vod_name:
                alt_match = ALT_RE.search(chunk)
                if alt_match:
                    cand_alt = decode_entities(alt_match.group(1)).strip()
                    if cand_alt and cand_alt.lower() != dvd_low and len(cand_alt) >= len(dvd_id):
                        vod_name = cand_alt
            if not vod_name:
                for am in ANCHOR_RE.finditer(chunk):
                    t_str = strip_tags(am.group(1))
                    if t_str and t_str.lower() != dvd_low and len(t_str) > len(dvd_id):
                        if ("item." not in t_str and "HD" not in t_str and "FHD" not in t_str
                                and "4K" not in t_str and ":" not in t_str and "条影片" not in t_str):
                            vod_name = t_str
                            break
            if not vod_name:
                vod_name = dvd_id.upper()

            raw_pic = ""
            pic_match = PIC_RE.search(chunk)
            if pic_match and "item.dvd_id" not in pic_match.group(1):
                raw_pic = pic_match.group(1).strip()
            else:
                raw_pic = FALLBACK_PIC_HOST + "/" + dvd_low + "/cover-n.jpg"

            dur_match = DUR_RE.search(chunk)
            remarks = format_remarks(dur_match.group(1) if dur_match else "")

            full_url = resolve_full_url(raw_href, host)
            stable_path = extract_relative_path(full_url, host)

            seen[dvd_low] = True
            items.append({
                "vod_id": stable_path,
                "vod_name": vod_name,
                "vod_pic": self._poster_url(raw_pic, host),
                "vod_remarks": remarks,
            })
        return items

    def _detail(self, vod_id):
        target_path = str(vod_id or "").strip()
        if not target_path:
            raise ValueError(NOT_FOUND_MSG)
        status, text, host, _f = self._fetch_safe(target_path)
        if status == 404:
            raise ValueError(NOT_FOUND_MSG)
        if status < 200 or status >= 300 or not text:
            raise RuntimeError("详情请求失败（HTTP " + str(status) + "）")
        detail_url = resolve_full_url(target_path, host)

        title_match = TITLE_RE.search(text)
        raw_title = strip_tags(title_match.group(1)) if title_match else "精彩视频"
        vod_name = raw_title.split(" - ")[0].split(" | ")[0].strip()
        if not vod_name:
            vod_name = "精彩视频"

        poster_match = OG_IMAGE_RE.search(text)
        raw_pic = poster_match.group(1).strip() if poster_match else ""
        poster = self._poster_url(raw_pic, host)

        genres = []
        for gm in GENRE_A_RE.finditer(text):
            g_name = strip_tags(gm.group(1))
            if g_name and "全部" not in g_name and g_name not in genres:
                genres.append(g_name)

        sources = []
        packer_match = PACKER_RE.search(text)
        if packer_match:
            try:
                a_val = int(packer_match.group(2))
                c_val = int(packer_match.group(3))
            except Exception:
                a_val = 0
                c_val = 0
            if a_val and c_val:
                unpacked = unpack_packer(packer_match.group(1), a_val, c_val, packer_match.group(4).split("|"))
                unpacked = unpacked.replace("\\'", "'")
                unpacked = re.sub(r"\\u0026", "&", unpacked, flags=re.I)
                for src_re, line_name in (
                    (SRC_1280_RE, "1080P超清"),
                    (SRC_842_RE, "720P高清"),
                    (SRC_AUTO_RE, "自适应线路"),
                ):
                    sm = src_re.search(unpacked)
                    if sm and sm.group(1) and "sample" not in sm.group(1) and "preview" not in sm.group(1):
                        play_url = rewrite_domain(sm.group(1), host)
                        sources.append((line_name, {
                            "playUrl": play_url,
                            "detailUrl": detail_url,
                            "isDirect": True,
                        }))
        if not sources:
            sources.append(("官方原线", {
                "playUrl": detail_url,
                "detailUrl": detail_url,
                "isDirect": False,
            }))

        play_from = "$$$".join(name for name, _env in sources)
        play_url = "$$$".join(
            "正片$" + json.dumps(env, ensure_ascii=False) for _name, env in sources
        )

        dvd_id = target_path.rstrip("/").split("/")[-1]
        body = _structured_body(vod_name, "、".join(genres), sources[0][0], dvd_id, [])
        content = _brand_block(host)
        if body:
            content = content + "\n" + body

        return {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "type_name": "、".join(genres),
            "vod_remarks": format_remarks(""),
            "vod_content": content,
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }

    def homeContent(self, filter):
        classes = [{"type_id": tid, "type_name": name} for tid, name in CLASS_LIST]
        result = {"class": classes}
        if filter:
            result["filters"] = FILTER_MAP
        return result

    def homeVideoContent(self):
        try:
            _status, text, host, _f = self._fetch_safe("/dm539/cn/new")
            return {"list": self._parse_cards(text, host)}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        extend = extend if isinstance(extend, dict) else {}
        slug = str(extend.get("slug") or "").strip()
        sort = str(extend.get("sort") or "")
        filt = str(extend.get("filters") or "")

        if tid in ("filter@@actress", "filter@@actress_ranking"):
            target = ("/cn/actresses/" + quote(slug, safe="")) if slug else "/dm539/cn/new"
        elif tid == "filter@@genre":
            target = ("/cn/genres/" + quote(slug, safe="")) if slug else "/dm539/cn/new"
        elif tid == "filter@@maker":
            target = ("/cn/makers/" + quote(slug, safe="")) if slug else "/dm539/cn/new"
        else:
            target = str(tid or "").rstrip("/")
            if target and not target.startswith("/") and not target.startswith("http"):
                target = "/" + target
            if not target:
                target = "/dm539/cn/new"

        parts = []
        if page > 1:
            parts.append("page=" + str(page))
        if sort and sort != "default":
            parts.append("sort=" + quote(sort, safe=""))
        if filt and filt != "all":
            parts.append("filters=" + quote(filt, safe=""))
        if parts:
            sep = "&" if "?" in target else "?"
            target = target + sep + "&".join(parts)

        try:
            status, text, host, _f = self._fetch_safe(target)
            if status < 200 or status >= 300 or not text:
                return _page_result([], page, "分类请求失败（HTTP " + str(status) + "）")
            return _page_result(self._parse_cards(text, host), page)
        except Exception as exc:
            return _page_result([], page, str(exc) or BLOCK_MSG)

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip()
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        if not keyword:
            return _page_result([], page)
        path = "/cn/search/" + quote(keyword, safe="")
        if page > 1:
            path = path + "?page=" + str(page)
        try:
            status, text, host, _f = self._fetch_safe(path)
            if status < 200 or status >= 300 or not text:
                return _page_result([], page, "搜索请求失败（HTTP " + str(status) + "）")
            return _page_result(self._parse_cards(text, host), page)
        except Exception as exc:
            return _page_result([], page, str(exc) or BLOCK_MSG)

    def detailContent(self, ids):
        vod_ids = [str(item) for item in (ids or [])]
        if not vod_ids:
            return {"list": []}
        vods = []
        try:
            for vod_id in vod_ids:
                vods.append(self._detail(vod_id))
        except Exception as exc:
            return {"list": [], "msg": str(exc)}
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags):
        host = self._get_host()
        play_url = ""
        detail_url = ""
        is_direct_flag = False
        env = None
        if isinstance(id, str) and id.startswith("{"):
            try:
                parsed = json.loads(id)
                if isinstance(parsed, dict):
                    env = parsed
            except Exception:
                env = None
        if env is not None:
            play_url = str(env.get("playUrl") or "").strip()
            detail_url = str(env.get("detailUrl") or "").strip()
            is_direct_flag = bool(env.get("isDirect"))
        elif id:
            play_url = resolve_full_url(id, host)
        if not detail_url:
            detail_url = host + "/"
        if not play_url:
            return {
                "parse": 1,
                "url": detail_url,
                "header": {"User-Agent": UA, "Referer": host + "/"},
            }
        suffix = urlsplit(play_url).path.lower()
        is_direct = is_direct_flag or suffix.endswith((".m3u8", ".mp4"))
        if is_direct:
            result = {
                "parse": 0,
                "url": play_url,
                "header": {"User-Agent": UA, "Referer": detail_url, "Origin": host},
            }
            if not suffix.endswith((".m3u8", ".mp4", ".flv", ".ts")):
                result["format"] = "hls"
            return result
        return {
            "parse": 1,
            "url": play_url,
            "header": {"User-Agent": UA, "Referer": host + "/"},
        }

    def isVideoFormat(self, url):
        suffix = urlsplit(str(url or "")).path.lower()
        return suffix.endswith((".m3u8", ".mp4", ".flv", ".ts"))

    def manualVideoCheck(self):
        return False

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"code": 0, "msg": "ok"}

    def destroy(self):
        self._live_host = ""
        return None

    def proxy(self, params):
        try:
            if str(params.get("type") or "") != "img":
                return [404, "text/plain; charset=utf-8", ""]
            url = str(params.get("url") or "")
            if not url.startswith("http"):
                return [502, "text/plain; charset=utf-8", ""]
            result = self.net.req(url, {
                "method": "GET",
                "headers": {"User-Agent": UA, "Referer": self._get_host() + "/"},
                "timeout": 8000,
                "buffer": 3,
            })
            if not isinstance(result, dict) or result.get("error"):
                return [502, "text/plain; charset=utf-8", ""]
            code = int(result.get("code") or 0)
            body = result.get("content") or b""
            if isinstance(body, str):
                body = body.encode("utf-8", "ignore")
            if code < 200 or code >= 300 or not body:
                return [502, "text/plain; charset=utf-8", ""]
            if len(body) > PROXY_MAX_BYTES:
                return [502, "text/plain; charset=utf-8", ""]
            if body[:3] == b"\xff\xd8\xff":
                mime = "image/jpeg"
            elif body[:8] == b"\x89PNG\r\n\x1a\n":
                mime = "image/png"
            elif body[:6] in (b"GIF87a", b"GIF89a"):
                mime = "image/gif"
            elif body[:4] == b"RIFF" and body[8:12] == b"WEBP":
                mime = "image/webp"
            else:
                return [502, "text/plain; charset=utf-8", ""]
            return [200, mime, body]
        except Exception:
            return [502, "text/plain; charset=utf-8", ""]

