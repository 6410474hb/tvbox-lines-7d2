# ZXC影视 FongMi 蜘蛛 v1.1.0（未知，2026-12-03）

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

SITE_NAME = "ZXC影视"
DEFAULT_HOST = "https://www.zxctube.com"
USER_AGENT = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
ASPECT_CAT = 1.67
ASPECT_SEARCH = 1.78
PAGE_SIZE = 119
TIMEOUT_MS = 8000
BAR28 = "━" * 28
BAR7 = "━" * 7
GROUP_LINE = "影视官方交流群：@channel"
HOME_CATEGORY = "amateur"

CATEGORIES = [
    ('indian', '印度', 'Indian'),
    ('amateur', '素人', 'Amateur'),
    ('erotic', '情色', 'Erotic'),
    ('hidden-cam', '偷拍', 'Hidden Cam'),
    ('ass', '美臀', 'Ass'),
    ('hardcore', '重口味', 'Hardcore'),
    ('anal', '肛交', 'Anal'),
    ('asian', '亚洲', 'Asian'),
    ('voyeur', '偷窥', 'Voyeur'),
    ('first-time', '初次', 'First Time'),
    ('wife', '人妻', 'Wife'),
    ('college', '校园', 'College'),
    ('babes', '美女', 'Babes'),
    ('arab', '阿拉伯', 'Arab'),
    ('flashing', '露出', 'Flashing'),
    ('bdsm', 'SM调教', 'BDSM'),
    ('big-tits', '巨乳', 'Big Tits'),
    ('massage', '按摩', 'Massage'),
    ('milf', '熟女', 'Milf'),
    ('shemale', '人妖', 'Shemale'),
    ('bbw', '丰满', 'BBW'),
    ('teen', '少女', 'Teen'),
    ('romantic', '浪漫', 'Romantic'),
    ('celebrities', '明星', 'Celebrities'),
    ('big-cock', '巨根', 'Big Cock'),
    ('secretary', '秘书', 'Secretary'),
    ('teacher', '教师', 'Teacher'),
    ('mature', '成熟', 'Mature'),
    ('gay-twink', '男同小鲜肉', 'Gay Twink'),
    ('toilet', '厕所', 'Toilet'),
    ('69', '69式', '69'),
    ('webcam', '摄像头', 'Webcam'),
    ('brunette', '棕发', 'Brunette'),
    ('bathroom', '浴室', 'Bathroom'),
    ('cuckold', '绿帽', 'Cuckold'),
    ('blowjob', '口交', 'Blowjob'),
    ('granny', '老奶奶', 'Granny'),
    ('schoolgirl', '女学生', 'Schoolgirl'),
    ('couple', '情侣', 'Couple'),
    ('russian', '俄罗斯', 'Russian'),
    ('gangbang', '轮奸', 'GangBang'),
    ('homemade', '自拍', 'Homemade'),
    ('outdoor', '野外', 'Outdoor'),
    ('softcore', '软色情', 'Softcore'),
    ('lesbian', '女同', 'Lesbian'),
    ('pissing', '撒尿', 'Pissing'),
    ('babysitters', '保姆', 'Babysitter'),
    ('blonde', '金发', 'Blonde'),
    ('ex-girlfriend', '前女友', 'Ex-Girlfriend'),
    ('small-tits', '贫乳', 'Small Tits'),
    ('kissing', '接吻', 'Kissing'),
    ('public', '公共场合', 'Public'),
    ('creampie', '内射', 'Creampie'),
    ('vintage', '复古', 'Vintage'),
    ('threesome', '三人行', 'Threesome'),
    ('sport', '运动', 'Sport'),
    ('bisexual', '双性恋', 'Bisexual'),
    ('office', '办公室', 'Office'),
    ('old-with-young', '老少配', 'Old With Girls'),
    ('lick', '舔舐', 'Lick'),
    ('medical', '医疗', 'Medical'),
    ('gay-bear', '同志熊族', 'Gay Bear'),
    ('hairy', '多毛', 'Hairy'),
    ('european', '欧洲', 'European'),
    ('double-penetration', '双插', 'Double Penetration'),
    ('swingers', '换妻', 'Swingers'),
    ('cartoon', '卡通', 'Cartoon'),
    ('casting', '试镜', 'Casting'),
    ('masturbation', '自慰', 'Masturbation'),
    ('handjob', '打手枪', 'Handjob'),
    ('cumshot', '射精', 'Cumshot'),
    ('car', '车震', 'Car'),
    ('interracial', '跨种族', 'Interracial'),
    ('close-up', '特写', 'Close Up'),
    ('group', '群交', 'Group'),
    ('spanking', '打屁股', 'Spanking'),
    ('compilation', '合集', 'Compilation'),
    ('beach', '海滩', 'Beach'),
    ('ebony', '黑人', 'Ebony'),
    ('deep-throat', '深喉', 'Deep Throat'),
    ('chubby', '微胖', 'Chubby'),
    ('reality', '真实', 'Reality'),
    ('pregnant', '孕妇', 'Pregnant'),
    ('tattoo', '纹身', 'Tattoo'),
    ('maid', '女仆', 'Maid'),
    ('tits', '乳房', 'Tits'),
    ('cfnm', '着衣女裸男', 'CFNM'),
    ('upskirt', '裙底', 'Upskirt'),
    ('femdom', '女主', 'Femdom'),
    ('latin', '拉丁', 'Latin'),
    ('extreme', '极端', 'Extreme'),
    ('bikini', '比基尼', 'Bikini'),
    ('party', '派对', 'Party'),
    ('funny', '搞笑', 'Funny'),
    ('lingerie', '内衣', 'Lingerie'),
    ('fingering', '指交', 'Fingering'),
    ('pussy', '小穴', 'Pussy'),
    ('fetish', '恋物', 'Fetish'),
    ('nipples', '乳头', 'Nipples'),
    ('strapon', '假阳具', 'Strapon'),
    ('pornstar', 'AV明星', 'Pornstar'),
    ('uniform', '制服', 'Uniform'),
    ('nurse', '护士', 'Nurse'),
    ('pov', '第一视角', 'POV'),
    ('skinny', '骨感', 'Skinny'),
    ('midget', '侏儒', 'Midget'),
    ('crossdresser', '变装', 'Crossdresser'),
    ('facial', '颜射', 'Facial'),
    ('wrestling', '摔跤', 'Wrestling'),
    ('solo', '单人', 'Solo'),
    ('panties', '内裤', 'Panties'),
    ('camel-toe', '骆驼趾', 'Cameltoe'),
    ('orgy', '淫乱派对', 'Orgy'),
    ('fisting', '拳交', 'Fisting'),
    ('stockings', '丝袜', 'Stockings'),
    ('glamour', '性感写真', 'Glamour'),
    ('redhead', '红发', 'Redhead'),
    ('swallow', '吞精', 'Swallow'),
    ('ugly', '丑女', 'Ugly'),
    ('squirting', '潮吹', 'Squirting'),
    ('high-heels', '高跟鞋', 'High Heels'),
    ('machines', '性爱机器', 'Machines'),
    ('emo', '情绪风', 'Emo'),
    ('cum-swap', '交换精液', 'Cum Swap'),
    ('titfuck', '乳交', 'Titfuck'),
    ('gothic', '哥特', 'Gothic'),
    ('striptease', '脱衣舞', 'Striptease'),
    ('bukkake', '多人颜射', 'Bukkake'),
    ('nylon', '尼龙', 'Nylon'),
    ('flexible', '柔体', 'Flexible'),
    ('pool', '泳池', 'Pool'),
    ('glasses', '眼镜', 'Glasses'),
    ('glory-hole', '墙洞', 'Glory Hole'),
    ('latex', '乳胶', 'Latex'),
    ('foot', '美足', 'Foot'),
    ('gaping', '扩张', 'Gaping'),
    ('smoking', '吸烟', 'Smoking'),
    ('toys', '性玩具', 'Toys'),
    ('rimming', '毒龙', 'Rimming'),
    ('shaved', '白虎', 'Shaved'),
    ('pantyhose', '连裤袜', 'Pantyhose'),
    ('piercing', '穿孔', 'Piercing'),
    ('caucasian', '白人', 'Caucasian'),
    ('insertion', '插入', 'Insertion'),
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

CLINK_RE = re.compile(r'href="/c/\?g=([^&]+)&t=(\d+)&i=(\d+)&c=([a-z0-9\-]+)"')
WATCH_RE = re.compile(r'href="/\?watch=([A-Za-z0-9]+)(?:&cat=([a-z0-9\-]+))?"')
DATASRC_RE = re.compile(r'data-src="([^"]+)"')
IMGSRC_RE = re.compile(r'<img[^>]*src="([^"]+)"')
DUR_RE = re.compile(r'<span class="ash"><i[^>]*></i>\s*([0-9:]+)</span>')
YVV_RE = re.compile(r'<div class="yvv">(.*?)</div>', re.S)
TAG_RE = re.compile(r'>([^<]+)</a>')
TITLE_RE = re.compile(r"<title>(.*?)</title>")
POSTER_RE = re.compile(r'<video[^>]*poster="([^"]+)"')
M3U8_RE = re.compile(r"https?://[^\s\"'<>]+\.m3u8[^\s\"'<>]*")
KNOWN_DUR_RE = re.compile(r"knownDuration['\"]?\s*:\s*([0-9]+)")
CANON_RE = re.compile(r'<link rel="canonical" href="([^"]+)"')
PAGE_LINK_RE = re.compile(r'href="/\?k=[^"]*?&p=(\d+)"')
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
        target = base64.b64decode(urllib.parse.unquote(g)[::-1]).decode("utf-8")
    except Exception:
        return ("", "")
    m = re.match(r"/\?watch=([A-Za-z0-9]+)&cat=(.+)", target)
    if not m:
        return ("", "")
    return (m.group(1), m.group(2))


def _fmt_duration(seconds):
    try:
        s = int(seconds)
    except (TypeError, ValueError):
        return ""
    if s < 0:
        return ""
    return "%d:%02d" % (s // 60, s % 60)


def _abs_pic(url):
    url = (url or "").strip()
    if url.startswith("//"):
        return "https:" + url
    return url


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

    def _fetch(self, url, headers=None, data=None):
        if not url:
            return (0, "")
        fetch_url = url
        if fetch_url.startswith("//"):
            fetch_url = "https:" + fetch_url
        elif fetch_url.startswith("/"):
            fetch_url = self.host + fetch_url
        hdrs = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        if headers:
            hdrs.update(headers)
        options = {
            "headers": hdrs,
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
        best = (0, "")
        for attempt in range(2):
            try:
                resp = self.net.req(fetch_url, options)
            except Exception:
                if attempt == 0:
                    continue
                return best
            if resp.get("error"):
                if attempt == 0:
                    continue
                return best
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
                return (code, text)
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
            if len(text) > len(best[1]):
                best = (code, text)
            return best
        return best

    def _parse_cards(self, html_text, aspect):
        items = []
        seen = set()
        for seg in html_text.split('<div class="hxy">')[1:]:
            vid = ""
            cat = ""
            cm = CLINK_RE.search(seg)
            if cm:
                vid, cat = _decode_g(cm.group(1))
                if not vid:
                    continue
            else:
                wm = WATCH_RE.search(seg)
                if not wm:
                    continue
                vid = wm.group(1)
                cat = wm.group(2) or ""
            if vid in seen:
                continue
            thumb = ""
            dm = DATASRC_RE.search(seg)
            if dm:
                thumb = dm.group(1).strip()
            if not thumb:
                im = IMGSRC_RE.search(seg)
                if im:
                    thumb = im.group(1).strip()
            if not thumb or thumb.endswith("/e.png"):
                continue
            thumb = _abs_pic(thumb)
            dur = ""
            um = DUR_RE.search(seg)
            if um:
                dur = um.group(1).strip()
            tags = []
            ym = YVV_RE.search(seg)
            if ym:
                for t in TAG_RE.findall(ym.group(1)):
                    t = _clean(t)
                    if t and t not in tags:
                        tags.append(t)
            if len(tags) >= 2:
                title = tags[0] + " · " + tags[1]
            elif len(tags) == 1:
                title = tags[0]
            else:
                cname = CATEGORY_NAMES.get(cat, "")
                if not cname:
                    cname = "视频"
                title = cname
                if dur:
                    title += " " + dur
            seen.add(vid)
            remarks = "影视"
            if dur:
                remarks += " | " + dur
            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": thumb,
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": aspect},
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
        code, html_text = self._fetch(self.host + "/" + HOME_CATEGORY + "/")
        if code != 200 or not html_text:
            return {"list": []}
        return {"list": self._parse_cards(html_text, ASPECT_CAT)}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = self._page_no(pg)
        if pg > 1:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": 0}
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
        code, html_text = self._fetch(url)
        if code != 200 or not html_text:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": 0}
        items = self._parse_cards(html_text, ASPECT_CAT)
        return {"list": items, "page": pg, "pagecount": 1,
                "limit": PAGE_SIZE, "total": len(items)}

    def searchContent(self, key, quick, pg="1"):
        pg = self._page_no(pg)
        if not key or not str(key).strip():
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": 0}
        q = urllib.parse.quote_plus(str(key).strip())
        url = self.host + "/?k=" + q
        if pg > 1:
            url += "&p=" + str(pg)
        code, html_text = self._fetch(url)
        if code != 200 or not html_text:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": 0}
        items = self._parse_cards(html_text, ASPECT_SEARCH)
        if not items:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": PAGE_SIZE, "total": 0}
        pagecount = 1
        for p in PAGE_LINK_RE.findall(html_text):
            try:
                n = int(p)
            except ValueError:
                continue
            if n > pagecount:
                pagecount = n
        if pg >= pagecount:
            total = (pagecount - 1) * PAGE_SIZE + len(items)
        else:
            total = pagecount * PAGE_SIZE
        return {"list": items, "page": pg, "pagecount": pagecount,
                "limit": PAGE_SIZE, "total": total}

    def searchContentPage(self, key, quick, pg="1"):
        return self.searchContent(key, quick, pg)

    def _parse_detail(self, html_text, vid):
        tm = TITLE_RE.search(html_text)
        if not tm:
            return None
        title = _strip_tags(tm.group(1))
        if not title:
            return None
        poster = ""
        pm = POSTER_RE.search(html_text)
        if pm:
            poster = _abs_pic(pm.group(1))
        has_source = M3U8_RE.search(html_text) is not None
        dur = ""
        km = KNOWN_DUR_RE.search(html_text)
        if km:
            dur = _fmt_duration(km.group(1))
        cat = ""
        cm = CANON_RE.search(html_text)
        if cm:
            params = urllib.parse.parse_qs(
                urllib.parse.urlparse(cm.group(1)).query)
            if params.get("cat"):
                cat = params["cat"][0]
        related = []
        for it in self._parse_cards(html_text, ASPECT_CAT):
            if it["vod_id"] != vid:
                related.append((it["vod_id"], it["vod_name"]))
        if not cat:
            fm = CLINK_RE.search(html_text)
            if fm:
                cat = fm.group(4)
        if not has_source and not related:
            return None
        cat_name = CATEGORY_NAMES.get(cat, "")
        lines = [GROUP_LINE,
                 "当前主站：" + self.host, BAR28, BAR7]
        fb = ["标题：" + title]
        fb.append("分类：" + cat_name)
        if has_source:
            fb.append("片源：默认线路")
        fb.append("编号：" + vid)
        if related:
            fb.append("相关推荐：")
            for i, (_rid, rname) in enumerate(related[:6]):
                fb.append(str(i + 1) + ". " + rname)
        content = "\n".join(lines) + "\n" + "\n".join(fb)
        remarks = "影视"
        if dur:
            remarks += " | " + dur
        froms = []
        urls = []
        if has_source:
            froms.append("默认线路")
            urls.append("正片$" + self.host + "/?watch=" + vid)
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
            "vod_pic": poster,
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
        url = self.host + "/?watch=" + urllib.parse.quote(video_id, safe="")
        code, html_text = self._fetch(url)
        if code != 200 or not html_text:
            return {"list": [], "msg": "详情加载失败"}
        vod = self._parse_detail(html_text, video_id)
        if vod is None:
            return {"list": [], "msg": "详情解析失败"}
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        if isinstance(ids, (list, tuple)):
            vids = [str(v).strip() for v in ids]
        else:
            vids = [str(ids).strip()]
        for vid in vids:
            if not vid or "/" in vid or any(c.isspace() for c in vid):
                return {"list": [], "msg": "影片编号无效"}
        responses = [self._detail(vid) for vid in vids]
        return {**responses[0], "list": [item for response in responses for item in response["list"]]}

    def _resolve_watch(self, watch_url):
        code, html_text = self._fetch(watch_url)
        if code != 200 or not html_text:
            raise ValueError("详情加载失败")
        m = M3U8_RE.search(html_text)
        if not m:
            raise ValueError("无播放源")
        return (0, m.group(0),
                {"User-Agent": USER_AGENT, "Referer": watch_url})

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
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
                return {"parse": 0, "url": "", "msg":
                        detail.get("msg") or "相关视频详情加载失败"}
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
        result = {"parse": parse, "url": url, "header": header}
        if desc:
            result["desc"] = desc
        return result

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", b"not found"]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {}

    def destroy(self):
        return None

