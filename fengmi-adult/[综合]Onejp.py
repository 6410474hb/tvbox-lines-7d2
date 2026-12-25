# OneJapanese FongMi 蜘蛛 v1.1.0（未知，2026-12-03）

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

DEFAULT_HOST = "https://onejapanese.com"
WORKER_RAW = "https://huangguo-parser.yishengheqiu7679.workers.dev/raw?url="
THUMB_HOST = "https://thumb.onejapanese.com"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ASPECT = 1.33
PAGE_SIZE_CAT = 116
PAGE_SIZE_SEARCH = 97
TIMEOUT_MS = 8000
RETRY_CODES = [
    451,
    403,
    429,
]
BAR28 = "━" * 28
BAR7 = "━" * 7

CATEGORIES = [
    ('69', '69式', '69'),
    ('amateur', '素人', 'Amateur'),
    ('anal', '肛交', 'Anal'),
    ('asian', '亚洲', 'Asian'),
    ('ass', '美臀', 'Ass'),
    ('bbw', '丰满', 'BBW'),
    ('bdsm', 'SM调教', 'BDSM'),
    ('babes', '美女', 'Babes'),
    ('babysitters', '保姆', 'Babysitter'),
    ('bathroom', '浴室', 'Bathroom'),
    ('beach', '海滩', 'Beach'),
    ('big-cock', '巨根', 'Big Cock'),
    ('big-tits', '巨乳', 'Big Tits'),
    ('bikini', '比基尼', 'Bikini'),
    ('blonde', '金发', 'Blonde'),
    ('blowjob', '口交', 'Blowjob'),
    ('brunette', '棕发', 'Brunette'),
    ('bukkake', '多人颜射', 'Bukkake'),
    ('cfnm', '着衣女裸男', 'CFNM'),
    ('camel-toe', '骆驼趾', 'Cameltoe'),
    ('car', '车震', 'Car'),
    ('cartoon', '卡通', 'Cartoon'),
    ('casting', '试镜', 'Casting'),
    ('celebrities', '明星', 'Celebrities'),
    ('chubby', '微胖', 'Chubby'),
    ('close-up', '特写', 'Close Up'),
    ('college', '校园', 'College'),
    ('compilation', '合集', 'Compilation'),
    ('couple', '情侣', 'Couple'),
    ('creampie', '内射', 'Creampie'),
    ('cuckold', '绿帽', 'Cuckold'),
    ('cum-swap', '交换精液', 'Cum Swap'),
    ('cumshot', '射精', 'Cumshot'),
    ('deep-throat', '深喉', 'Deep Throat'),
    ('double-penetration', '双插', 'Double Penetration'),
    ('emo', '情绪风', 'Emo'),
    ('erotic', '情色', 'Erotic'),
    ('ex-girlfriend', '前女友', 'Ex-Girlfriend'),
    ('extreme', '极端', 'Extreme'),
    ('facial', '颜射', 'Facial'),
    ('femdom', '女主', 'Femdom'),
    ('fetish', '恋物', 'Fetish'),
    ('fingering', '指交', 'Fingering'),
    ('first-time', '初次', 'First Time'),
    ('fisting', '拳交', 'Fisting'),
    ('flashing', '露出', 'Flashing'),
    ('flexible', '柔体', 'Flexible'),
    ('foot', '美足', 'Foot'),
    ('funny', '搞笑', 'Funny'),
    ('gangbang', '轮奸', 'GangBang'),
    ('gaping', '扩张', 'Gaping'),
    ('glamour', '性感写真', 'Glamour'),
    ('glasses', '眼镜', 'Glasses'),
    ('glory-hole', '墙洞', 'Glory Hole'),
    ('gothic', '哥特', 'Gothic'),
    ('granny', '老奶奶', 'Granny'),
    ('group', '群交', 'Group'),
    ('hairy', '多毛', 'Hairy'),
    ('handjob', '打手枪', 'Handjob'),
    ('hardcore', '重口味', 'Hardcore'),
    ('hentai', 'H漫', 'Hentai'),
    ('high-heels', '高跟鞋', 'High Heels'),
    ('homemade', '自拍', 'Homemade'),
    ('insertion', '插入', 'Insertion'),
    ('interracial', '跨种族', 'Interracial'),
    ('kissing', '接吻', 'Kissing'),
    ('latex', '乳胶', 'Latex'),
    ('lesbian', '女同', 'Lesbian'),
    ('lick', '舔舐', 'Lick'),
    ('lingerie', '内衣', 'Lingerie'),
    ('machines', '性爱机器', 'Machines'),
    ('maid', '女仆', 'Maid'),
    ('massage', '按摩', 'Massage'),
    ('masturbation', '自慰', 'Masturbation'),
    ('mature', '成熟', 'Mature'),
    ('medical', '医疗', 'Medical'),
    ('milf', '熟女', 'Milf'),
    ('nipples', '乳头', 'Nipples'),
    ('nurse', '护士', 'Nurse'),
    ('nylon', '尼龙', 'Nylon'),
    ('office', '办公室', 'Office'),
    ('old-with-young', '老少配', 'Old With Girls'),
    ('orgy', '淫乱派对', 'Orgy'),
    ('outdoor', '野外', 'Outdoor'),
    ('pov', '第一视角', 'POV'),
    ('panties', '内裤', 'Panties'),
    ('pantyhose', '连裤袜', 'Pantyhose'),
    ('party', '派对', 'Party'),
    ('piercing', '穿孔', 'Piercing'),
    ('pissing', '撒尿', 'Pissing'),
    ('pool', '泳池', 'Pool'),
    ('pornstar', 'AV明星', 'Pornstar'),
    ('pregnant', '孕妇', 'Pregnant'),
    ('public', '公共场合', 'Public'),
    ('pussy', '小穴', 'Pussy'),
    ('reality', '真实', 'Reality'),
    ('redhead', '红发', 'Redhead'),
    ('rimming', '毒龙', 'Rimming'),
    ('romantic', '浪漫', 'Romantic'),
    ('russian', '俄罗斯', 'Russian'),
    ('schoolgirl', '女学生', 'Schoolgirl'),
    ('secretary', '秘书', 'Secretary'),
    ('shaved', '白虎', 'Shaved'),
    ('shemale', '人妖', 'Shemale'),
    ('skinny', '骨感', 'Skinny'),
    ('small-tits', '贫乳', 'Small Tits'),
    ('smoking', '吸烟', 'Smoking'),
    ('softcore', '软色情', 'Softcore'),
    ('solo', '单人', 'Solo'),
    ('spanking', '打屁股', 'Spanking'),
    ('sport', '运动', 'Sport'),
    ('squirting', '潮吹', 'Squirting'),
    ('stockings', '丝袜', 'Stockings'),
    ('strapon', '假阳具', 'Strapon'),
    ('striptease', '脱衣舞', 'Striptease'),
    ('swallow', '吞精', 'Swallow'),
    ('swingers', '换妻', 'Swingers'),
    ('tattoo', '纹身', 'Tattoo'),
    ('teacher', '教师', 'Teacher'),
    ('teen', '少女', 'Teen'),
    ('threesome', '三人行', 'Threesome'),
    ('titfuck', '乳交', 'Titfuck'),
    ('tits', '乳房', 'Tits'),
    ('toys', '性玩具', 'Toys'),
    ('ugly', '丑女', 'Ugly'),
    ('uniform', '制服', 'Uniform'),
    ('upskirt', '裙底', 'Upskirt'),
    ('vintage', '复古', 'Vintage'),
    ('voyeur', '偷窥', 'Voyeur'),
    ('webcam', '摄像头', 'Webcam'),
    ('wife', '人妻', 'Wife'),
    ('wrestling', '摔跤', 'Wrestling'),
]

CATEGORY_NAMES = dict([(s, z) for s, z, _e in CATEGORIES])
SLUGS = set(CATEGORY_NAMES)
NAME_TO_SLUG = dict([(z.strip().lower(), s) for s, z, _e in CATEGORIES])
NAME_TO_SLUG.update(dict([(e.strip().lower(), s) for s, _z, e in CATEGORIES]))
SORTS = [
    ("", "最受欢迎"),
    ("newest-videos", "最新"),
    ("longest-videos", "最长"),
]
SORT_VALUES = set([v for v, _n in SORTS])

CARD_C_RE = re.compile(r'<span>([^<]+)</span><a[^>]*href="/c/\?g=([^&]+)&t=(\d+)&i=(\d+)&c=([^"]+)"[^>]*><img src="([^"]+)"[^>]*></a><p>([^<]*)</p>')
CARD_V_RE = re.compile(r'<span>([^<]+)</span><a[^>]*href="/\?viewkey=([A-Za-z0-9]+)&category=([^"]+)"[^>]*><img src="([^"]+)"[^>]*></a><p>([^<]*)</p>')
H1_RE = re.compile(r"<h1[^>]*>([^<]+)</h1>")
TITLE_RE = re.compile(r"<title>(.*?)</title>")
POSTER_RE = re.compile(r'<video[^>]*poster="([^"]+)"')
SOURCE_RE = re.compile(r'<source[^>]*src="([^"]+)"')
ZBQ_RE = re.compile(r'<span class="zbq">([^<]+)</span>')
TAG_LINK_RE = re.compile(r'<a href="/([a-z0-9\-]+)/">([^<]+)</a>')
PAGE_LINK_RE = re.compile(r'href="/\?k=[^"]*?&page=(\d+)"')
YEAR_RE = re.compile(r"\((19\d\d|20\d\d)\)")


def _clean(text):
    if not text:
        return ""
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _strip_tags(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]*>", "", text)
    return _clean(text)


def _clean_ep_name(text):
    text = _clean(text)
    text = text.replace("$", "＄").replace("#", "＃")
    return text


def _decode_g(g):
    try:
        s = urllib.parse.unquote(g)[::-1]
        s += "=" * (-len(s) % 4)
        target = base64.b64decode(s).decode("utf-8")
    except Exception:
        return ("", "")
    m = re.match(r"/\?viewkey=([A-Za-z0-9]+)&category=(.+)", target)
    if not m:
        return ("", "")
    return (m.group(1), m.group(2))


def _thumb_url(i):
    if not i:
        return ""
    return THUMB_HOST + "/t/" + i + ".jpg"


def _abs_pic(url):
    url = (url or "").strip()
    if url.startswith("//"):
        return "https:" + url
    return url

def _img_mime(raw):
    if raw.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if raw.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if raw.startswith(b"GIF87a") or raw.startswith(b"GIF89a"):
        return "image/gif"
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    return ""


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.host = DEFAULT_HOST
        self.proxy_base = ""

    def init(self, extend=""):
        self.host = DEFAULT_HOST
        self.proxy_base = ""
        ext = extend
        if isinstance(ext, str) and ext.strip():
            ext_s = ext.strip()
            if ext_s.startswith("http"):
                self.host = ext_s.rstrip("/")
                return
            try:
                ext = json.loads(ext_s)
            except Exception:
                ext = {}
        if isinstance(ext, dict):
            h = ext.get("host") or ext.get("domain") or ""
            if isinstance(h, str) and h.startswith("http"):
                self.host = h.rstrip("/")
            pb = ext.get("proxy_base") or ""
            if isinstance(pb, str):
                self.proxy_base = pb

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        u = url.lower().split("?")[0]
        return (u.endswith(".m3u8") or u.endswith(".mp4")
                or u.endswith(".mkv") or u.endswith(".ts")
                or u.endswith(".flv") or u.endswith(".avi")
                or u.endswith(".mov") or u.endswith(".webm"))

    def manualVideoCheck(self):
        return False

    def _pic(self, url):
        url = (url or "").strip()
        if not url:
            return ""
        return self.proxyUrl({"type": "img", "url": url})

    def _fetch(self, target_url, referer="", headers_custom=None, data=None):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": "",
                "final_url": "",
            }
        fetch_url = target_url
        if fetch_url.startswith("//"):
            fetch_url = "https:" + fetch_url
        elif fetch_url.startswith("/"):
            fetch_url = self.host + fetch_url
        try:
            host = urllib.parse.urlparse(fetch_url).hostname or ""
        except Exception:
            host = ""
        if host.endswith("onejapanese.com"):
            fetch_url = WORKER_RAW + urllib.parse.quote(fetch_url, safe="")
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Connection": "keep-alive",
        }
        if referer:
            headers["Referer"] = referer
        if headers_custom:
            headers.update(headers_custom)
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        if data is not None:
            options["method"] = "POST"
            if isinstance(data, bytes):
                options["body"] = list(data)
            elif isinstance(data, dict):
                options["postType"] = "form"
                options["data"] = data
            elif isinstance(data, str):
                options["body"] = data
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(fetch_url, options)
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": fetch_url,
                }
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": fetch_url,
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in RETRY_CODES and attempt == 0:
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {
                    "code": code,
                    "text": text,
                    "bytes": b"",
                    "err": "HTTP %s" % code,
                    "final_url": fetch_url,
                }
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
            return {
                "code": code,
                "text": text,
                "bytes": raw,
                "err": "",
                "final_url": fetch_url,
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": fetch_url,
        }

    def _parse_cards(self, html_text):
        items = []
        seen = set()
        for m in CARD_C_RE.finditer(html_text):
            dur = _clean(m.group(1))
            viewkey, cat = _decode_g(m.group(2))
            if not viewkey:
                continue
            if viewkey in seen:
                continue
            iid = m.group(4)
            title = _clean(m.group(7))
            seen.add(viewkey)
            pic = _thumb_url(iid)
            if not pic:
                pic = _abs_pic(m.group(6))
                if "wwv4.com" in pic:
                    pic = ""
            if not title:
                title = CATEGORY_NAMES.get(cat, "视频")
                if dur:
                    title += " " + dur
            remarks = "影视"
            if dur:
                remarks += " | " + dur
            items.append({
                "vod_id": "@@".join([viewkey, cat, iid, dur]),
                "vod_name": title,
                "vod_pic": self._pic(pic),
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": ASPECT},
            })
        for m in CARD_V_RE.finditer(html_text):
            dur = _clean(m.group(1))
            viewkey = m.group(2)
            cat = m.group(3)
            if viewkey in seen:
                continue
            title = _clean(m.group(5))
            seen.add(viewkey)
            pic = _abs_pic(m.group(4))
            if "wwv4.com" in pic:
                pic = ""
            if not title:
                title = CATEGORY_NAMES.get(cat, "视频")
                if dur:
                    title += " " + dur
            remarks = "影视"
            if dur:
                remarks += " | " + dur
            items.append({
                "vod_id": "@@".join([viewkey, cat, "", dur]),
                "vod_name": title,
                "vod_pic": self._pic(pic),
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": ASPECT},
            })
        return items

    def _page_no(self, pg):
        try:
            pg = int(pg)
        except (TypeError, ValueError):
            pg = 1
        if pg < 1:
            pg = 1
        return pg

    def homeContent(self, filter=False):
        classes = [{"type_id": slug, "type_name": zh}
                   for slug, zh, _en in CATEGORIES[:100]]
        result = {"class": classes}
        if filter:
            filters = {}
            for slug, _zh, _en in CATEGORIES[:100]:
                filters[slug] = [{
                    "key": "sort",
                    "name": "排序",
                    "init": "",
                    "value": [{"n": n, "v": v} for v, n in SORTS],
                }]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        res = self._fetch(self.host + "/")
        if res.get("code") != 200 or not res.get("text"):
            return {"list": []}
        return {"list": self._parse_cards(res.get("text", ""))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = self._page_no(pg)
        slug = str(tid or "").strip().strip("/")
        if slug not in SLUGS:
            slug = NAME_TO_SLUG.get(slug.lower(), slug)
        sort = ""
        ext = extend
        if isinstance(ext, str) and ext.strip():
            try:
                ext = json.loads(ext)
            except Exception:
                ext = None
        if isinstance(ext, dict):
            v = ext.get("sort")
            if isinstance(v, str) and v in SORT_VALUES:
                sort = v
        url = self.host + "/" + slug + "/"
        if sort:
            url += sort + "/"
        if pg > 1:
            url += "?page=" + str(pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE_CAT,
                "total": 0,
            }
        html_text = res.get("text", "")
        items = self._parse_cards(html_text)
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE_CAT,
                "total": 0,
            }
        if len(items) >= PAGE_SIZE_CAT:
            pagecount = pg + 1
        else:
            pagecount = pg
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE_CAT + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE_CAT,
            "total": total,
        }

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_no(pg)
        if not key or not str(key).strip():
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE_SEARCH,
                "total": 0,
            }
        q = urllib.parse.quote_plus(str(key).strip())
        url = self.host + "/?k=" + q
        if pg > 1:
            url += "&page=" + str(pg)
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE_SEARCH,
                "total": 0,
            }
        html_text = res.get("text", "")
        items = self._parse_cards(html_text)
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE_SEARCH,
                "total": 0,
            }
        pagecount = 1
        for p in PAGE_LINK_RE.findall(html_text):
            try:
                n = int(p)
            except ValueError:
                continue
            if n > pagecount:
                pagecount = n
        if pagecount <= 1 and len(items) >= PAGE_SIZE_SEARCH:
            pagecount = pg + 1
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE_SEARCH + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE_SEARCH,
            "total": total,
        }

    def _parse_detail(self, html_text, vid, viewkey, cat, iid, dur):
        cards = self._parse_cards(html_text)
        title = ""
        for it in cards:
            if it["vod_id"].split("@@")[0] == viewkey:
                title = it["vod_name"]
                break
        if not title:
            hm = H1_RE.search(html_text)
            if hm:
                title = _strip_tags(hm.group(1))
        if not title:
            tm = TITLE_RE.search(html_text)
            if tm:
                title = _strip_tags(tm.group(1))
        if not title:
            return None
        if not dur:
            zm = ZBQ_RE.search(html_text)
            if zm:
                dur = _clean(zm.group(1))
        poster = ""
        pm = POSTER_RE.search(html_text)
        if pm:
            poster = _abs_pic(pm.group(1))
        if not poster:
            poster = _thumb_url(iid)
        tags = []
        ti = html_text.find("Tags")
        if ti >= 0:
            window = html_text[ti:ti + 2000]
            for _slug, name in TAG_LINK_RE.findall(window):
                name = _clean(name)
                if name and name not in tags:
                    tags.append(name)
                if len(tags) >= 8:
                    break
        has_source = SOURCE_RE.search(html_text) is not None
        related = []
        for it in cards:
            if it["vod_id"].split("@@")[0] != viewkey:
                related.append((it["vod_id"], it["vod_name"]))
        if not has_source and not related:
            return None
        cat_name = CATEGORY_NAMES.get(cat, "")
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            BAR28,
            BAR7,
        ]
        fb = ["标题：" + title]
        cat_line = "分类：" + cat_name
        if tags:
            cat_line += " · " + "、".join(tags)
        fb.append(cat_line)
        fb.append("片源：默认线路")
        fb.append("编号：" + viewkey)
        if related:
            fb.append("相关推荐：")
            for i, (_rid, rname) in enumerate(related[:6]):
                fb.append(str(i + 1) + ". " + rname)
        content = "\n".join(lines) + "\n" + "\n".join(fb)
        remarks = "影视"
        if dur:
            remarks += " | " + dur
        watch_url = self.host + "/?viewkey=" + viewkey + "&category=" + cat
        froms = ["默认线路"]
        urls = ["正片$" + watch_url]
        if related:
            froms.append("相关推荐")
            urls.append("#".join([_clean_ep_name(name) + "$rel:" + rid
                                  for rid, name in related]))
        year = ""
        ym = YEAR_RE.search(title)
        if ym:
            year = ym.group(1)
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self._pic(poster),
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_year": year,
            "type_name": cat_name,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid or "/" in vid or any(c.isspace() for c in vid):
            raise ValueError("影片编号无效")
        parts = vid.split("@@")
        viewkey = parts[0] if parts else ""
        if not viewkey:
            raise ValueError("影片编号无效")
        cat = parts[1] if len(parts) > 1 else ""
        iid = parts[2] if len(parts) > 2 else ""
        dur = parts[3] if len(parts) > 3 else ""
        url = "%s/?viewkey=%s&category=%s" % (
            self.host,
            urllib.parse.quote(viewkey, safe=""),
            urllib.parse.quote(cat, safe=""),
        )
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        vod = self._parse_detail(res.get("text", ""), vid, viewkey, cat, iid, dur)
        if vod is None:
            raise ValueError("详情解析失败")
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
                    "msg": str(e) or "详情加载失败",
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "详情加载失败",
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _resolve_watch(self, watch_url):
        res = self._fetch(watch_url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        m = SOURCE_RE.search(res.get("text", ""))
        if not m:
            raise ValueError("无播放源")
        return (
            0,
            m.group(1),
            {
                "User-Agent": USER_AGENT,
                "Referer": watch_url,
            },
        )

    def playerContent(self, flag, id, vipFlags=None):
        if not id or not isinstance(id, str):
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        value = id.strip()
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            parts = vid.split("@@")
            viewkey = parts[0] if parts else ""
            cat = parts[1] if len(parts) > 1 else ""
            if not viewkey:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            value = "%s/?viewkey=%s&category=%s" % (
                self.host,
                urllib.parse.quote(viewkey, safe=""),
                urllib.parse.quote(cat, safe=""),
            )
        if not value.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        try:
            parse, url, header = self._resolve_watch(value)
        except ValueError as e:
            return {"parse": 0, "url": "", "msg": str(e)}
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放解析失败"}
        result = {
            "parse": parse,
            "url": url,
            "header": header,
        }
        low = url.lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def proxy(self, params):
        target_url = ""
        try:
            target_url = (params or {}).get("url", "")
        except Exception:
            target_url = ""
        target_url = (target_url or "").strip()
        if not target_url.startswith("http"):
            return [404, "text/plain", b"Missing url"]
        headers = {
            "User-Agent": USER_AGENT,
            "Referer": self.host + "/",
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Connection": "keep-alive",
        }
        try:
            resp = self.net.req(target_url, {
                "headers": headers,
                "timeout": TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception as e:
            return [404, "text/plain", ("Proxy error: %s" % str(e)).encode("utf-8")]
        if resp.get("error"):
            return [404, "text/plain", b"Proxy error"]
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if not 200 <= code < 300:
            return [404, "text/plain", b"Upstream error"]
        if len(raw) > 20 * 1024 * 1024:
            return [413, "text/plain", b"Image too large"]
        mime = _img_mime(raw)
        if not mime:
            return [404, "text/plain", b"Bad image magic"]
        return [200, mime, raw]


    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        return None

