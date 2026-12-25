# iXXX-XnX FongMi 蜘蛛 v1.1.0（未知，2026-12-03）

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

DEFAULT_HOST = "https://ixxx-xnx.click"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ASPECT = 1.33
PAGE_SIZE = 60
TIMEOUT_MS = 8000
RETRY_CODES = [
    451,
    403,
    429,
]
BAR28 = "━" * 28
BAR7 = "━" * 7

CATEGORIES = [
    ('zAdd', '全部', 'zAdd'),
    ('tits', '乳房', 'tits'),
    ('blowjob', '口交', 'blowjob'),
    ('big-tits', '巨乳', 'big tits'),
    ('big-ass', '大屁股', 'big ass'),
    ('hardcore', '重口味', 'hardcore'),
    ('asian', '亚洲', 'asian'),
    ('amateur', '素人', 'amateur'),
    ('big-dick', '大鸡巴', 'big dick'),
    ('milf', '熟女', 'milf'),
    ('creampie', '内射', 'creampie'),
    ('cumshot', '射精', 'cumshot'),
    ('model', '模特', 'model'),
    ('babe', '美女', 'babe'),
    ('anal', '肛交', 'anal'),
    ('cock-riding', '骑乘', 'cock riding'),
    ('tit-fucking', '乳交', 'tit fucking'),
    ('doggystyle', '后入式', 'doggystyle'),
    ('brunette', '棕发', 'brunette'),
    ('petite', '娇小', 'petite'),
    ('young', '年轻', 'young'),
    ('blonde', '金发', 'blonde'),
    ('cum-on-ass', '射臀', 'cum on ass'),
    ('boobs', '奶子', 'boobs'),
    ('japanese', '日本', 'japanese'),
    ('deepthroat', '深喉', 'deepthroat'),
    ('group-sex', '群交', 'group sex'),
    ('cum-on-tits', '射奶', 'cum on tits'),
    ('sexy', '性感', 'sexy'),
    ('orgasm', '高潮', 'orgasm'),
    ('black-cock', '黑人巨根', 'black cock'),
    ('licking', '舔舐', 'licking'),
    ('homemade', '自拍', 'homemade'),
    ('rough', '粗暴', 'rough'),
    ('cowgirl', '女牛仔', 'cowgirl'),
    ('interracial', '跨种族', 'interracial'),
    ('small-tits', '贫乳', 'small tits'),
    ('facial-cumshot', '颜射', 'facial cumshot'),
    ('cum-on-pussy', '射穴', 'cum on pussy'),
    ('threesome', '三人行', 'threesome'),
    ('pov', '第一视角', 'pov'),
    ('natural-tits', '天然巨乳', 'natural tits'),
    ('indian', '印度', 'indian'),
    ('pussy-licking', '舔穴', 'pussy licking'),
    ('masturbation', '自慰', 'masturbation'),
    ('oral-sex', '口活', 'oral sex'),
    ('latin', '拉丁', 'latin'),
    ('shaved-pussy', '白虎', 'shaved pussy'),
    ('pornstar', 'AV明星', 'pornstar'),
    ('pussy-fingering', '指插', 'pussy fingering'),
    ('reality', '真实', 'reality'),
    ('wife', '人妻', 'wife'),
    ('fingering', '指交', 'fingering'),
    ('handjob', '打手枪', 'handjob'),
    ('slut', '荡妇', 'slut'),
    ('jerking', '打飞机', 'jerking'),
    ('ass-licking', '舔臀', 'ass licking'),
    ('ebony', '黑人', 'ebony'),
    ('horny', '发情', 'horny'),
    ('compilation', '合集', 'compilation'),
    ('lesbian', '女同', 'lesbian'),
    ('cum-in-mouth', '口爆', 'cum in mouth'),
    ('fetish', '恋物', 'fetish'),
    ('chinese', '中国', 'chinese'),
    ('stepmom', '继母', 'stepmom'),
    ('ass-to-mouth', '臀口', 'ass to mouth'),
    ('couple', '情侣', 'couple'),
    ('cute', '可爱', 'cute'),
    ('skinny', '骨感', 'skinny'),
    ('tied', '被绑', 'tied'),
    ('old-and-young', '老少配', 'old and young'),
    ('sex-toys', '性玩具', 'sex toys'),
    ('tattoo', '纹身', 'tattoo'),
    ('squirting', '潮吹', 'squirting'),
    ('family-sex', '家庭性爱', 'family sex'),
    ('girlfriend', '女友', 'girlfriend'),
    ('hairy-pussy', '毛穴', 'hairy pussy'),
    ('naughty', '调皮', 'naughty'),
    ('lingerie', '内衣', 'lingerie'),
    ('gangbang', '轮奸', 'gangbang'),
    ('table', '桌子', 'table'),
    ('solo', '单人', 'solo'),
    ('public', '公共场合', 'public'),
    ('european', '欧洲', 'european'),
    ('reverse-cowgirl', '反向女牛仔', 'reverse cowgirl'),
    ('swallow', '吞精', 'swallow'),
    ('domination', '支配', 'domination'),
    ('moaning', '呻吟', 'moaning'),
    ('huge-cock', '巨根', 'huge cock'),
    ('massage', '按摩', 'massage'),
    ('dildo', '假阳具', 'dildo'),
    ('kissing', '接吻', 'kissing'),
    ('stockings', '丝袜', 'stockings'),
    ('fun', '欢乐', 'fun'),
    ('outdoors', '野外', 'outdoors'),
    ('redhead', '红发', 'redhead'),
    ('stepsister', '继姐妹', 'stepsister'),
    ('toys', '玩具', 'toys'),
    ('beautiful', '美丽', 'beautiful'),
    ('orgy', '淫乱派对', 'orgy'),
    ('double-penetration', '双插', 'double penetration'),
    ('closeup', '特写', 'closeup'),
    ('russian', '俄罗斯', 'russian'),
    ('double-blowjob', '双口交', 'double blowjob'),
    ('cuckold', '绿帽', 'cuckold'),
    ('submission', '臣服', 'submission'),
    ('high-heels', '高跟鞋', 'high heels'),
    ('erotic', '情色', 'erotic'),
    ('stepdad', '继父', 'stepdad'),
    ('stripping', '脱衣舞', 'stripping'),
    ('bdsm', 'SM调教', 'bdsm'),
    ('casting', '试镜', 'casting'),
    ('stepdaughter', '继女', 'stepdaughter'),
    ('voyeur', '偷窥', 'voyeur'),
    ('stepbrother', '继兄', 'stepbrother'),
    ('anal-orgasm', '肛交高潮', 'anal orgasm'),
    ('femdom', '女主', 'femdom'),
    ('dirty-talk', '淫语', 'dirty talk'),
    ('panties', '内裤', 'panties'),
    ('pretty', '漂亮', 'pretty'),
    ('american', '美国', 'american'),
    ('sport', '运动', 'sport'),
    ('party', '派对', 'party'),
    ('juicy', '多汁', 'juicy'),
    ('college', '校园', 'college'),
    ('gorgeous', '艳丽', 'gorgeous'),
    ('sweet', '甜美', 'sweet'),
    ('69', '69式', '69'),
    ('bondage', '捆绑', 'bondage'),
    ('shower', '淋浴', 'shower'),
    ('bubble-butt', '蜜桃臀', 'bubble butt'),
    ('nude', '裸体', 'nude'),
    ('thai', '泰国', 'thai'),
    ('webcam', '摄像头', 'webcam'),
    ('office', '办公室', 'office'),
    ('teacher', '教师', 'teacher'),
    ('innocent', '清纯', 'innocent'),
    ('18-year-old', '18岁', '18-year-old'),
    ('housewife', '家庭主妇', 'housewife'),
    ('piercing', '穿孔', 'piercing'),
    ('spanish', '西班牙', 'spanish'),
    ('uniform', '制服', 'uniform'),
    ('romantic', '浪漫', 'romantic'),
    ('ass-worship', '恋臀', 'ass worship'),
    ('ball-licking', '舔蛋', 'ball licking'),
    ('facesitting', '坐脸', 'facesitting'),
    ('czech', '捷克', 'czech'),
    ('glasses', '眼镜', 'glasses'),
    ('punishment', '惩罚', 'punishment'),
    ('long-hair', '长发', 'long hair'),
    ('3d', '3D', '3d'),
    ('money', '金钱', 'money'),
    ('ffm', '两女一男', 'ffm'),
    ('humiliation', '羞辱', 'humiliation'),
    ('sofa', '沙发', 'sofa'),
    ('british', '英国', 'british'),
    ('oiled', '抹油', 'oiled'),
    ('german', '德国', 'german'),
    ('vibrator', '振动棒', 'vibrator'),
    ('hotel', '酒店', 'hotel'),
    ('pantyhose', '连裤袜', 'pantyhose'),
    ('foot-fetish', '恋足', 'foot fetish'),
    ('korean', '韩国', 'korean'),
    ('interview', '采访', 'interview'),
    ('french', '法国', 'french'),
    ('bedroom', '卧室', 'bedroom'),
    ('bukkake', '多人颜射', 'bukkake'),
    ('foursome', '四人行', 'foursome'),
    ('bitch', '贱货', 'bitch'),
    ('doll', '洋娃娃', 'doll'),
    ('philippine', '菲律宾', 'philippine'),
    ('doctor', '医生', 'doctor'),
    ('bikini', '比基尼', 'bikini'),
    ('kitchen', '厨房', 'kitchen'),
    ('exotic', '异域风情', 'exotic'),
    ('upskirt', '裙底', 'upskirt'),
    ('short-hair', '短发', 'short hair'),
    ('pool', '泳池', 'pool'),
    ('bathroom', '浴室', 'bathroom'),
    ('softcore', '软色情', 'softcore'),
    ('cfnm', '着衣女裸男', 'cfnm'),
    ('nurse', '护士', 'nurse'),
    ('gonzo', '纪实', 'gonzo'),
    ('private', '私密', 'private'),
    ('crazy', '疯狂', 'crazy'),
    ('brazilian', '巴西', 'brazilian'),
    ('club', '夜店', 'club'),
    ('secretary', '秘书', 'secretary'),
    ('on-knees', '跪姿', 'on knees'),
    ('pickup', '搭讪', 'pickup'),
    ('peeing', '撒尿', 'peeing'),
    ('mini-skirt', '超短裙', 'mini skirt'),
    ('brutal', '残暴', 'brutal'),
    ('pigtails', '双马尾', 'pigtails'),
    ('cum-swapping', '换精', 'cum swapping'),
    ('cameltoe', '骆驼趾', 'cameltoe'),
    ('dorm', '宿舍', 'dorm'),
    ('latex', '乳胶', 'latex'),
    ('blue-eyes', '蓝眼睛', 'blue eyes'),
    ('19-year-old', '19岁', '19-year-old'),
    ('long-legs', '长腿', 'long legs'),
    ('hungarian', '匈牙利', 'hungarian'),
    ('campus', '校园风', 'campus'),
    ('schoolgirl', '女学生', 'schoolgirl'),
    ('puffynips', '凸乳头', 'puffynips'),]

CATEGORY_NAMES = dict([(s, z) for s, z, _e in CATEGORIES])
SLUGS = set(CATEGORY_NAMES)
NAME_TO_SLUG = dict([(z.strip().lower(), s) for s, z, _e in CATEGORIES])
NAME_TO_SLUG.update(dict([(e.strip().lower(), s) for s, _z, e in CATEGORIES]))

CARD_RE = re.compile(r'<a class="thumb-image" href="/video/([^"/]+)/"[^>]*>([\s\S]*?)</a>')
DUR_RE = re.compile(r"<span>([^<]*)</span>")
IMG_RE = re.compile(r'<img[^>]+src="([^"]+)"')
TITLE_RE = re.compile(r'<div class="thumb-info">([^<]*)</div>')
ALT_RE = re.compile(r'alt="([^"]*)"')
H1_RE = re.compile(r"<h1[^>]*>([^<]+)</h1>")
TITLE_TAG_RE = re.compile(r"<title>(.*?)</title>")
POSTER_RE = re.compile(r'<video[^>]*poster="([^"]+)"')
SOURCE_RE = re.compile(r'<source[^>]*src="([^"]+)"')
TAGLINK_RE = re.compile(r'href="/category/([A-Za-z0-9\-]+)/"')
PAGA_RE = re.compile(r'<ul class="paga">([\s\S]*?)</ul>')
PAGENUM_RE = re.compile(r">(\d+)</a>")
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


def _abs_url(url, host):
    url = (url or "").strip()
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return host + url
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
        low = url.lower()
        try:
            parts = urllib.parse.urlparse(low)
        except Exception:
            return False
        if parts.path.endswith("/video.php") and "video=" in parts.query:
            return True
        u = low.split("?")[0]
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
        for m in CARD_RE.finditer(html_text):
            slug = m.group(1)
            if slug in seen:
                continue
            chunk = m.group(2)
            im = IMG_RE.search(chunk)
            pic = _abs_url(im.group(1), self.host) if im else ""
            if not pic:
                continue
            dm = DUR_RE.search(chunk)
            dur = _clean(dm.group(1)) if dm else ""
            tm = TITLE_RE.search(chunk)
            title = _clean(tm.group(1)) if tm else ""
            if not title:
                am = ALT_RE.search(chunk)
                title = _clean(am.group(1)) if am else ""
            if not title:
                title = slug.replace("-", " ").strip()
            if not title:
                title = "视频"
            seen.add(slug)
            remarks = "影视"
            if dur:
                remarks += " | " + dur
            items.append({
                "vod_id": slug + "@@" + dur,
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

    def _pagecount(self, html_text, pg, item_count):
        pm = PAGA_RE.search(html_text)
        if pm:
            nums = []
            for p in PAGENUM_RE.findall(pm.group(1)):
                try:
                    nums.append(int(p))
                except ValueError:
                    continue
            if nums:
                return max([pg] + nums)
        if item_count >= PAGE_SIZE:
            return pg + 1
        return pg

    def homeContent(self, filter=False):
        classes = [{"type_id": slug, "type_name": zh}
                   for slug, zh, _e in CATEGORIES[:100]]
        result = {"class": classes}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        res = self._fetch(self.host + "/top/")
        if res.get("code") != 200 or not res.get("text"):
            return {"list": []}
        return {"list": self._parse_cards(res.get("text", ""))}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = self._page_no(pg)
        slug = str(tid or "").strip().strip("/")
        if slug not in SLUGS:
            slug = NAME_TO_SLUG.get(slug.lower(), slug)
        url = self.host + "/category/" + slug + "/"
        if pg > 1:
            url += str(pg) + "/"
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        html_text = res.get("text", "")
        items = self._parse_cards(html_text)
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        pagecount = self._pagecount(html_text, pg, len(items))
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_no(pg)
        if not key or not str(key).strip():
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        q = urllib.parse.quote(
            re.sub(r"\s+", "+", str(key).strip()), safe="+")
        url = self.host + "/search/" + q + "/"
        if pg > 1:
            url += str(pg) + "/"
        res = self._fetch(
            url,
            headers_custom={
                "Content-Type": "application/x-www-form-urlencoded",
            },
            data=b"",
        )
        if res.get("code") != 200 or not res.get("text"):
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        html_text = res.get("text", "")
        items = self._parse_cards(html_text)
        if not items:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
            }
        pagecount = self._pagecount(html_text, pg, len(items))
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = 0
        return {
            "list": items,
            "page": pg,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
        }

    def _parse_detail(self, html_text, vid, slug, dur):
        hm = H1_RE.search(html_text)
        title = _strip_tags(hm.group(1)) if hm else ""
        if not title:
            tm = TITLE_TAG_RE.search(html_text)
            if tm:
                title = _strip_tags(tm.group(1))
                suffix = " - iXXX-XnX Porn"
                if title.endswith(suffix):
                    title = title[:-len(suffix)].strip()
        if not title:
            return None
        poster = ""
        pm = POSTER_RE.search(html_text)
        if pm:
            poster = _abs_url(pm.group(1), self.host)
        has_source = SOURCE_RE.search(html_text) is not None
        tags = []
        ti = html_text.find("categories-row")
        if ti >= 0:
            window = html_text[ti:ti + 2000]
            for t in TAGLINK_RE.findall(window):
                if t not in tags:
                    tags.append(t)
        related = []
        for it in self._parse_cards(html_text):
            if it["vod_id"].split("@@")[0] != slug:
                related.append((it["vod_id"], it["vod_name"]))
        if not has_source and not related:
            return None
        cat = ""
        for t in tags:
            if t != "zAdd" and t in CATEGORY_NAMES:
                cat = t
                break
        cat_name = CATEGORY_NAMES.get(cat, "")
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.host,
            BAR28,
            BAR7,
        ]
        fb = ["标题：" + title]
        cat_line = "分类：" + cat_name
        tag_names = [CATEGORY_NAMES[t] for t in tags
                     if t != "zAdd" and t in CATEGORY_NAMES
                     and CATEGORY_NAMES[t] != cat_name]
        if tag_names:
            cat_line += " · " + "、".join(tag_names)
        fb.append(cat_line)
        if has_source:
            fb.append("片源：默认线路")
        fb.append("编号：" + slug)
        if related:
            fb.append("相关推荐：")
            for i, (_rid, rname) in enumerate(related[:6]):
                fb.append(str(i + 1) + ". " + rname)
        content = "\n".join(lines) + "\n" + "\n".join(fb)
        remarks = "影视"
        if dur:
            remarks += " | " + dur
        watch_url = self.host + "/video/" + slug + "/"
        froms = []
        urls = []
        if has_source:
            froms.append("默认线路")
            urls.append("正片$" + watch_url)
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
        slug = parts[0] if parts else ""
        if not slug:
            raise ValueError("影片编号无效")
        dur = parts[1] if len(parts) > 1 else ""
        url = self.host + "/video/" + urllib.parse.quote(slug, safe="") + "/"
        res = self._fetch(url)
        if res.get("code") != 200 or not res.get("text"):
            raise ValueError("详情加载失败")
        vod = self._parse_detail(res.get("text", ""), vid, slug, dur)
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
        url = _abs_url(m.group(1), self.host)
        return (
            0,
            url,
            {
                "User-Agent": USER_AGENT,
                "Referer": watch_url,
            },
        )

    def playerContent(self, flag, id, vipFlags=None):
        if not id or not isinstance(id, str):
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        value = id.strip()
        desc = ""
        if value.startswith("rel:"):
            vid = value[4:].strip()
            if not vid:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            detail = self.detailContent([vid])
            vods = detail.get("list") or []
            if not vods:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": detail.get("msg") or "相关视频详情加载失败",
                }
            play_url = vods[0].get("vod_play_url", "")
            if not play_url:
                return {"parse": 0, "url": "", "msg": "相关视频无播放源"}
            first_ep = play_url.split("$$$")[0].split("#")[0]
            if "$" not in first_ep:
                return {"parse": 0, "url": "", "msg": "相关视频播放源解析失败"}
            value = first_ep.split("$", 1)[1]
            if value.startswith("rel:"):
                return {"parse": 0, "url": "", "msg": "相关视频无播放源"}
            desc = vods[0].get("vod_name", "")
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
        if desc:
            result["desc"] = desc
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

