# 花街影院 Python蜘蛛 v1.1.1（nl373，2026-12-01）
import re
import json
import base64
import urllib.parse
import gzip
import zlib
import html as html_mod

TIMEOUT_MS = 8000

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider(object):
        pass

_BRAND = "影视"
_GROUP = "TG群: @channel"
_LINE_MAIN = "默认线路"
_BK_PARSE = "https://chisha.ouuoou.cn/play1a5w1/index.php?url="
_BK_API = "https://chisha.ouuoou.cn/play1a5w1/api.php?mpd="
_IMG_KEY = b"OzoTeoS7D>6Y^@z39JmD"
_ENC_DOMAINS = (
    "cdn.bcebos.com",
    "vfile.meituan.net",
    "huaweicloudobs.ahjxjy.cn",
    "file.zhuyitai.com",
    "oss.zhuyitai.com",
    "ucloudqn.unipus.cn"
)


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://jx2huajy55.a6.yachts"
        self.siteName = "花街影院"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        self.options = {}
        self.extend = ""
        self.cats = [
            ("3", "黑料吃瓜"),
            ("4", "厂牌原创"),
            ("5", "国产精选"),
            ("6", "明星换脸"),
            ("7", "av解说"),
            ("8", "禁漫精选"),
            ("9", "乱伦"),
            ("10", "父女"),
            ("11", "母子"),
            ("12", "兄妹"),
            ("13", "学生"),
            ("14", "嫂子"),
            ("15", "小姨"),
            ("16", "岳母"),
            ("17", "全家"),
            ("18", "猎奇"),
            ("28", "国产大片"),
            ("31", "欧美劲爆"),
            ("32", "直播裸聊"),
            ("33", "反差母狗"),
            ("34", "三级伦理"),
            ("35", "探花约炮"),
            ("66", "有声小说"),
            ("68", "ts人妖"),
            ("69", "AI短剧"),
            ("70", "制服系列"),
            ("72", "萝莉开苞"),
            ("74", "打飞机"),
            ("76", "SM调教"),
            ("77", "户外野战"),
            ("78", "撸管必看"),
            ("79", "缅北禁区"),
            ("80", "战争灵异"),
            ("81", "恶心恐怖"),
            ("82", "小朋友"),
            ("83", "稀缺猎奇"),
            ("84", "人兽乱交"),
            ("85", "暗网"),
            ("86", "深网"),
            ("87", "日韩精品"),
            ("88", "同性恋")
        ]

    def init(self, extend=""):
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        host = ""
        if isinstance(options, dict):
            host_raw = options.get("host") or options.get("web_url") or ""
            host = str(host_raw).strip()
        if not host and isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                host = raw
        if host:
            host = host.rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
        self.options = options
        return None

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return u.endswith(".m3u8") or ".m3u8?" in u

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _to_int(self, v, default=1):
        try:
            return int(v)
        except Exception:
            return default

    def _fetch(self, target_url, referer=""):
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
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }

        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(target_url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3,
                })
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

    def _decode_page(self, html_data):
        if not html_data:
            return ""
        m = re.search(r"var str = '([^']+)'", html_data)
        if not m:
            return html_data
        try:
            d1 = base64.b64decode(m.group(1)).decode("utf-8", errors="ignore")
            d2 = base64.b64decode(d1.strip()).decode("utf-8", errors="ignore")
            return d2 if len(d2) > 1000 else html_data
        except Exception:
            return html_data

    def _fetch_html(self, url, must_contain=None, referer=None):
        res = self._fetch(url, referer=referer)
        if res.get("code", 0) != 200:
            return ""
        html_data = self._decode_page(res.get("text", ""))
        if not must_contain or must_contain in html_data:
            return html_data
        return ""

    @staticmethod
    def _clean(text):
        if not text:
            return ""
        text = html_mod.unescape(text)
        return re.sub(r"<[^>]+>", "", text).strip()

    def _abs_url(self, url):
        if not url:
            return ""
        url = url.strip()
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        return urllib.parse.urljoin(self.siteUrl, url)

    def _is_enc_pic(self, url):
        u = (url or "").lower()
        if u.endswith(".gif"):
            return False
        return any(d in u for d in _ENC_DOMAINS) or u.endswith(".txt")

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        if not self._is_enc_pic(url):
            return url
        try:
            return self.proxyUrl({"type": "img", "url": url})
        except Exception:
            return "%s@Referer=%s@User-Agent=%s" % (
                url,
                self.siteUrl + "/",
                urllib.parse.quote(self._ua, safe="")
            )

    def _extract_cover(self, inner):
        if not inner:
            return ""
        inner = re.sub(r"<!--.*?-->", "", inner, flags=re.S)
        cands = []
        for im in re.finditer(r"<img[^>]+>", inner, re.I):
            tag = im.group(0)
            for attr in ("data-original", "data-src", "data-lazy-src", "data-echo", "srcset", "src"):
                am = re.search(r'%s\s*=\s*["\']([^"\']+)["\']' % attr, tag, re.I)
                if not am:
                    continue
                cand = am.group(1).strip().split()[0]
                if not cand or cand.startswith("data:"):
                    continue
                low = cand.lower()
                if any(k in low for k in ("loading.gif", "placeholder", "blank.", "pixel.", "spinner", "faiusr.com")):
                    continue
                cands.append(cand)
        for cand in cands:
            if self._is_enc_pic(cand):
                return self._proxy_pic(cand)
        for cand in cands:
            low = cand.lower()
            if low.endswith(".gif"):
                continue
            if any(low.endswith(ext) or ext in low for ext in (".jpg", ".jpeg", ".png", ".webp", ".txt")):
                if self._is_enc_pic(cand):
                    return self._proxy_pic(cand)
                return self._abs_url(cand)
        return self._proxy_pic(cands[0]) if cands else ""

    def _parse_vod_list(self, html_data):
        cards = []
        seen = set()
        if not html_data:
            return cards
        for m in re.finditer(r'<li[^>]*class="[^"]*content-item[^"]*"[^>]*>(.*?)</li>', html_data, re.S | re.I):
            inner = m.group(1)
            am = re.search(r'href="(/index\.php/vod/detail/id/(\d+)\.html)"', inner)
            if not am:
                continue
            vid = am.group(2)
            if vid in seen:
                continue
            seen.add(vid)
            title = ""
            tm = re.search(r'title="([^"]{2,120})"', inner)
            if tm:
                title = tm.group(1).strip()
            if not title:
                pm = re.search(r'<div[^>]*class="[^"]*content-text[^"]*"[^>]*>\s*<p>([^<]{2,120})</p>', inner, re.S | re.I)
                if pm:
                    title = pm.group(1).strip()
            title = self._clean(title)
            if not title:
                continue
            pic = self._extract_cover(inner)
            rm_match = re.search(r'<span[^>]+class=[\'"][^\'"]*remarks[^\'"]*[\'"][^>]*>([^<]+)</span>', inner, re.I)
            raw_rm = rm_match.group(1).strip() if rm_match else ""
            cards.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": format_remarks("影视", raw_rm),
                "style": {"type": "rect", "ratio": 1.78}
            })

        if not cards:
            for m in re.finditer(r'href="(/index\.php/vod/detail/id/(\d+)\.html)"[^>]*title="([^"]{2,120})"', html_data):
                vid = m.group(2)
                if vid in seen:
                    continue
                seen.add(vid)
                seg = html_data[max(0, m.start() - 500):m.end() + 1500]
                cards.append({
                    "vod_id": vid,
                    "vod_name": self._clean(m.group(3)),
                    "vod_pic": self._extract_cover(seg),
                    "vod_remarks": "影视",
                    "style": {"type": "rect", "ratio": 1.78}
                })
        return cards

    def _page(self, cards, pg, limit=20):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {"list": [], "page": pg, "pagecount": 1, "limit": limit, "total": 0}
        return {"list": cards, "page": pg, "pagecount": pg + 1, "limit": limit, "total": pg * len(cards) + 100}

    def _brand_head(self):
        return [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl.replace("https://", "").replace("http://", ""),
            "━" * 28,
            "━" * 7
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("片名：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + _BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        lines.append("━" * 7)
        lines.append("影视 | TG群: @channel")
        return "\n".join(lines)

    def _extract_play_url(self, html_data):
        if not html_data:
            return ""
        m = re.search(r'var player_aaaa\s*=\s*(\{.*?\})\s*</script>', html_data, re.S)
        if not m:
            m = re.search(r'var player_aaaa\s*=\s*(\{.*?\});', html_data, re.S)
        if m:
            try:
                um = re.search(r'"url"\s*:\s*"((?:[^"\\]|\\.)*)"', m.group(1))
                if um:
                    url = um.group(1).replace("\\/", "/").strip()
                    if url and self.isVideoFormat(url) and not self._is_sample(url):
                        return url
            except Exception:
                pass
        for pat in [r'"(https?://[^"]+\.m3u8[^"]*)"', r"'(https?://[^']+\.m3u8[^']*)'"]:
            for mm in re.findall(pat, html_data, re.I):
                u = mm.replace("\\/", "/")
                if self.isVideoFormat(u) and not self._is_sample(u):
                    return u
        for mm in re.findall(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html_data, re.I):
            u = mm.replace("\\/", "/")
            if self.isVideoFormat(u) and not self._is_sample(u):
                return u
        return ""

    @staticmethod
    def _is_sample(url):
        low = (url or "").lower()
        return any(k in low for k in ("sample", "test", "preview", "trailer", "advert"))

    def _player_cfg(self, html_data):
        if not html_data:
            return {}
        start = html_data.find("var player_aaaa")
        if start < 0:
            return {}
        js = html_data.find("{", start)
        if js < 0:
            return {}
        depth = 0
        i = js
        while i < len(html_data):
            if html_data[i] == "{":
                depth += 1
            elif html_data[i] == "}":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        try:
            return json.loads(html_data[js:i + 1])
        except Exception:
            return {}

    def _resolve_bkplayer(self, code):
        code = (code or "").strip()
        if not re.match(r"^[0-9a-f]{32}$", code):
            return ""
        parse_url = _BK_PARSE + code
        try:
            res = self._fetch(parse_url, referer=self.siteUrl + "/")
            html_data = res.get("text", "")
            mm = re.search(r"api\.php\?mpd=([0-9a-f]{32})", html_data)
            if not mm:
                return ""
            return _BK_API + mm.group(1)
        except Exception:
            return ""

    def _resolve_play_page(self, play_url):
        ph = self._fetch_html(play_url, must_contain="player_aaaa", referer=self.siteUrl + "/")
        if not ph:
            return ""
        cfg = self._player_cfg(ph)
        raw_play = ""
        if isinstance(cfg, dict):
            raw_play = str(cfg.get("url", "") or "").replace("\\/", "/").strip()
        if raw_play and self.isVideoFormat(raw_play) and not self._is_sample(raw_play):
            return raw_play
        if re.match(r"^[0-9a-f]{32}$", raw_play or ""):
            return self._resolve_bkplayer(raw_play)
        return self._extract_play_url(ph) or ""

    def _mime_of(self, data):
        if data[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:4] == b"GIF8":
            return "image/gif"
        if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            return {"list": [], "msg": "缺少影片 ID"}
        vod = {
            "vod_id": vid,
            "vod_name": vid,
            "vod_pic": "",
            "vod_bg": "",
            "vod_background": "",
            "vod_banner": "",
            "vod_remarks": "影视",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": "",
            "vod_play_from": _LINE_MAIN,
            "vod_play_url": "正片$%s/index.php/vod/play/id/%s/sid/1/nid/1.html" % (self.siteUrl, vid)
        }
        type_name = ""
        durl = "%s/index.php/vod/detail/id/%s.html" % (self.siteUrl, vid)
        dh = self._fetch_html(durl, must_contain="vod/play", referer=self.siteUrl + "/")
        if not dh:
            return {"list": [], "msg": "详情页拉取失败"}
        pic = self._extract_cover(dh)
        vod["vod_pic"] = pic
        vod["vod_bg"] = pic
        vod["vod_background"] = pic
        vod["vod_banner"] = pic
        tm = re.search(r"<title>([^<]+)</title>", dh, re.I)
        if tm:
            t = self._clean(tm.group(1))
            t = re.split(r"详情介绍", t)[0].strip()
            if t:
                vod["vod_name"] = t
        play_url = "%s/index.php/vod/play/id/%s/sid/1/nid/1.html" % (self.siteUrl, vid)
        ph = self._fetch_html(play_url, must_contain="player_aaaa", referer=self.siteUrl + "/")
        if ph:
            cfg = self._player_cfg(ph)
            vd = cfg.get("vod_data", {}) if isinstance(cfg, dict) else {}
            if isinstance(vd, dict):
                if vd.get("vod_name"):
                    vod["vod_name"] = self._clean(str(vd["vod_name"]))
                if vd.get("vod_class"):
                    type_name = self._clean(str(vd["vod_class"]))
            raw_play = ""
            if isinstance(cfg, dict):
                raw_play = str(cfg.get("url", "") or "").replace("\\/", "/").strip()
            if raw_play and self.isVideoFormat(raw_play) and not self._is_sample(raw_play):
                vod["vod_play_url"] = "正片$%s" % raw_play
            elif re.match(r"^[0-9a-f]{32}$", raw_play or ""):
                vod["vod_play_url"] = "正片$%s%s" % (_BK_PARSE, raw_play)
            else:
                m3u8 = self._extract_play_url(ph)
                if m3u8:
                    vod["vod_play_url"] = "正片$%s" % m3u8
        vod["vod_content"] = self._brand_content(vod["vod_name"], type_name, vid, [])
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = [self._detail(video_id) for video_id in ids]
        for response in responses:
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg", "详情解析失败")}
        return {**responses[0], "list": [item for response in responses for item in response["list"]]}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        if raw_id.startswith(_BK_PARSE):
            code = raw_id[len(_BK_PARSE):].strip().split("&")[0]
            api_url = self._resolve_bkplayer(code)
            if api_url:
                return {"parse": 0, "url": api_url, "header": headers, "format": "hls"}
            return {"parse": 1, "url": raw_id, "header": headers}
        if re.match(r"^[0-9a-f]{32}$", raw_id):
            api_url = self._resolve_bkplayer(raw_id)
            if api_url:
                return {"parse": 0, "url": api_url, "header": headers, "format": "hls"}
            return {"parse": 1, "url": _BK_PARSE + raw_id, "header": headers}
        if raw_id.startswith("http") and self.isVideoFormat(raw_id):
            return {"parse": 0, "url": raw_id, "header": headers}
        if raw_id.startswith("http"):
            m3u8 = self._resolve_play_page(raw_id)
            if m3u8:
                if self.isVideoFormat(m3u8):
                    return {"parse": 0, "url": m3u8, "header": headers}
                return {"parse": 0, "url": m3u8, "header": headers, "format": "hls"}
            return {"parse": 1, "url": raw_id, "header": headers}
        if re.match(r"^\d+$", raw_id):
            d = self.detailContent([raw_id])
            items = d.get("list", []) if isinstance(d, dict) else []
            if items:
                ep = items[0].get("vod_play_url", "")
                if "$" in ep:
                    u = ep.split("$", 1)[1]
                    if u.startswith(_BK_PARSE):
                        code = u[len(_BK_PARSE):].strip().split("&")[0]
                        api_url = self._resolve_bkplayer(code)
                        if api_url:
                            return {"parse": 0, "url": api_url, "header": headers, "format": "hls"}
                        return {"parse": 1, "url": u, "header": headers}
                    if u.startswith("http") and self.isVideoFormat(u):
                        return {"parse": 0, "url": u, "header": headers}
                    if u.startswith("http"):
                        m3u8 = self._resolve_play_page(u)
                        if m3u8:
                            if self.isVideoFormat(m3u8):
                                return {"parse": 0, "url": m3u8, "header": headers}
                            return {"parse": 0, "url": m3u8, "header": headers, "format": "hls"}
                        return {"parse": 1, "url": u, "header": headers}
            return {"parse": 0, "msg": "播放地址未返回"}
        return {"parse": 0, "msg": "无效的播放 ID"}

    def homeContent(self, filter):
        classes = []
        for tid, name in self.cats:
            classes.append({"type_id": tid, "type_name": name})
        result = {"class": classes}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        html_data = self._fetch_html(self.siteUrl + "/", must_contain="vod/detail")
        cards = self._parse_vod_list(html_data)
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if pg <= 1:
            url = "%s/index.php/vod/type/id/%s.html" % (self.siteUrl, tid)
        else:
            url = "%s/index.php/vod/type/id/%s/page/%d.html" % (self.siteUrl, tid, pg)
        html_data = self._fetch_html(url, must_contain="vod/detail")
        cards = self._parse_vod_list(html_data)
        return self._page(cards, pg)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        kw = urllib.parse.quote(str(key or "").strip())
        if pg <= 1:
            url = "%s/index.php/vod/search.html?wd=%s" % (self.siteUrl, kw)
        else:
            url = "%s/index.php/vod/search/page/%d/wd/%s.html" % (self.siteUrl, pg, kw)
        html_data = self._fetch_html(url, must_contain="vod/detail")
        cards = self._parse_vod_list(html_data)
        return self._page(cards, pg)

    def action(self, action):
        return {"msg": "不支持此操作"}

    def liveContent(self, url=""):
        return {"list": []}

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return [502, "text/plain", b"proxy fetch failed"]
        if resp.get("error"):
            return [502, "text/plain", b"proxy fetch failed"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, "text/plain", b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = self._mime_of(raw)
        if mime:
            return [200, mime, raw]
        try:
            text = raw.decode("utf-8", errors="ignore").strip()
        except Exception:
            text = ""
        if not text:
            return [502, "text/plain", b"empty"]
        text = re.sub(r"\s+", "", text)
        try:
            binary = base64.b64decode(text)
        except Exception:
            return [404, "text/plain", b"bad image data"]
        out = bytes(b ^ _IMG_KEY[i % len(_IMG_KEY)] for i, b in enumerate(binary))
        mime = self._mime_of(out)
        if not mime:
            return [404, "text/plain", b"bad image magic"]
        return [200, mime, out]

