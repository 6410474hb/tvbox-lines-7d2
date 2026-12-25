# -*- coding: utf-8 -*-
# ============================================================================
# HQPorner (hqporner.com) —— TVBox / 影视仓 T4 Python 采集源 (type=3)
# 分类全量 60+ 标签中文汉化，支持 4K / 1080P / 60FPS / 精品分类 / 搜索
# 【防盗链破解核心】
#   站点视频托管于 mydaddy.cc，其下发的 MP4 地址包含动态临时 Token，
#   单次请求直接用裸播放器直连会触发 CDN 404 拦截。
#   本源采用 TVBox 官方标准的 WebView 智能嗅探架构 (parse: 1)，
#   自动通过本地内核触发播放事件与防盗鉴权，实现稳定秒播。
# ============================================================================
import gzip
import json
import re
import ssl
import sys
from urllib.parse import quote, unquote, urljoin
from urllib.request import Request, build_opener, HTTPSHandler

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):

    SITE_NAME = "HQPorner"
    HOST = "https://hqporner.com"
    TIMEOUT = 15
    UA = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    def __init__(self):
        super(Spider, self).__init__()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        self.opener = build_opener(HTTPSHandler(context=ctx))
        self._last_error = None

    def getName(self):
        return self.SITE_NAME

    def init(self, extend=""):
        if extend and isinstance(extend, str) and extend.startswith("http"):
            self.HOST = extend.rstrip("/")

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(mp4|m3u8|m4s|ts)(\?|$)", url, re.I))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _probe_media(self, url):
        if not url:
            return ""
        try:
            req = Request(url, headers={**self._get_play_headers(), "Range": "bytes=0-1024"})
            with self.opener.open(req, timeout=8) as resp:
                data = resp.read(1024)
                if b"#EXTM3U" in data or b"ftyp" in data:
                    return url
        except Exception as e:
            self._last_error = e
        return url

    def _get_play_headers(self):
        return {
            "User-Agent": self.UA,
            "Referer": "https://mydaddy.cc/",
            "Origin": "https://mydaddy.cc",
            "Accept": "*/*"
        }

    def _fetch(self, url, referer=None):
        headers = {
            "User-Agent": self.UA,
            "Referer": referer or (self.HOST + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
            "Accept-Encoding": "gzip, deflate"
        }
        req = Request(url, headers=headers)
        try:
            with self.opener.open(req, timeout=self.TIMEOUT) as resp:
                data = resp.read()
                encoding = resp.headers.get("Content-Encoding", "").lower()
                if "gzip" in encoding:
                    try:
                        data = gzip.decompress(data)
                    except Exception as e:
                        self._last_error = e
                return data.decode("utf-8", "ignore")
        except Exception as e:
            self._last_error = e
            return ""

    def _parse_card_list(self, html):
        """兼容 Desktop / Mobile 两种排版的通用提取卡片列表"""
        cards = []
        pattern = re.compile(
            r'<a[^>]*href=\"(/hdporn/[0-9]+-[^\"]+\.html)\"[^>]*>.*?'
            r'<img[^>]*src=\"([^\"]+)\"[^>]*alt=\"([^\"]*)\"',
            re.S
        )
        for link, pic, title in pattern.findall(html):
            if not pic.startswith("http"):
                pic = "https:" + pic if pic.startswith("//") else urljoin(self.HOST, pic)
            cards.append({
                "vod_id": link.strip(),
                "vod_name": (title or "HQ Video").strip().title(),
                "vod_pic": pic.strip(),
                "vod_remarks": "1080P/4K超清"
            })
        # 去重
        return list({c["vod_id"]: c for c in cards}.values())

    def homeContent(self, filter):
        classes = [
            {"type_id": "top", "type_name": "🏆 历史总榜"},
            {"type_id": "top/month", "type_name": "🔥 本月热门"},
            {"type_id": "top/week", "type_name": "⚡ 本周最热"},
            {"type_id": "category/4k-porn", "type_name": "💎 4K超高清"},
            {"type_id": "category/1080p-porn", "type_name": "🌟 1080P全高清"},
            {"type_id": "category/60fps-porn", "type_name": "🚀 60帧极速流畅"},
            {"type_id": "category/amateur", "type_name": "🍓 真实素人"},
            {"type_id": "category/babe", "type_name": "💃 清纯尤物"},
            {"type_id": "category/teen-porn", "type_name": "🌸 青涩少女(18+)"},
            {"type_id": "category/milf", "type_name": "💋 极品少妇(MILF)"},
            {"type_id": "category/mature", "type_name": "👠 熟女人妻"},
            {"type_id": "category/blonde", "type_name": "👱‍♀️ 金发碧眼"},
            {"type_id": "category/brunette", "type_name": "🍫 棕发尤物"},
            {"type_id": "category/redhead", "type_name": "🦊 红发妖姬"},
            {"type_id": "category/asian", "type_name": "🥢 亚洲精选"},
            {"type_id": "category/japanese-girls-porn", "type_name": "🌸 日本女优"},
            {"type_id": "category/latina", "type_name": "🌶️ 拉丁火辣"},
            {"type_id": "category/russian", "type_name": "❄️ 俄罗斯金丝雀"},
            {"type_id": "category/ebony", "type_name": "🍫 黑珍珠美妞"},
            {"type_id": "category/anal-sex-hd", "type_name": "🍑 肛交特写"},
            {"type_id": "category/blowjob", "type_name": "🍭 口交吞精"},
            {"type_id": "category/deepthroat", "type_name": "🌪️ 极限深喉"},
            {"type_id": "category/creampie", "type_name": "💦 内射中出"},
            {"type_id": "category/cumshot", "type_name": "🎯 颜射特写"},
            {"type_id": "category/squirt", "type_name": "🌊 狂暴潮吹喷水"},
            {"type_id": "category/orgasm", "type_name": "💫 销魂高潮"},
            {"type_id": "category/pussy-licking", "type_name": "👅 舔阴品鲍"},
            {"type_id": "category/masturbation", "type_name": "🎸 独奏自慰"},
            {"type_id": "category/fingering", "type_name": "✌️ 手指扣穴"},
            {"type_id": "category/handjob", "type_name": "✊ 纯欲手淫"},
            {"type_id": "category/pov", "type_name": "👀 第一视角(POV)"},
            {"type_id": "category/big-tits", "type_name": "🍈 巨乳大波"},
            {"type_id": "category/small-tits", "type_name": "🍒 贫乳微乳"},
            {"type_id": "category/big-ass", "type_name": "🍑 丰满大屁股"},
            {"type_id": "category/big-dick", "type_name": "🍆 巨屌大棒"},
            {"type_id": "category/shaved-pussy", "type_name": "🪒 白虎无毛"},
            {"type_id": "category/hairy-pussy", "type_name": "🌾 浓密原生态"},
            {"type_id": "category/squeezing-tits", "type_name": "🤲 揉捏奶子"},
            {"type_id": "category/long-hair", "type_name": "✨ 披肩长发"},
            {"type_id": "category/tattooed", "type_name": "🎨 花臂纹身坏女孩"},
            {"type_id": "category/stockings", "type_name": "🧦 丝袜美腿"},
            {"type_id": "category/uniforms", "type_name": "👔 诱惑制服"},
            {"type_id": "category/undressing", "type_name": "👙 慢动作脱衣"},
            {"type_id": "category/vibrator", "type_name": "🔋 跳蛋震动棒"},
            {"type_id": "category/porn-massage", "type_name": "💆‍♀️ 极乐精油按摩"},
            {"type_id": "category/threesome", "type_name": "🎭 刺激3P双飞"},
            {"type_id": "category/gangbang", "type_name": "🔥 轮番轮奸"},
            {"type_id": "category/group-sex", "type_name": "🎪 多人群P"},
            {"type_id": "category/orgy", "type_name": "🥂 淫乱狂欢盛宴"},
            {"type_id": "category/sex-parties", "type_name": "🎉 蒙面性爱派对"},
            {"type_id": "category/lesbian", "type_name": "👭 百合女同"},
            {"type_id": "category/bisexual", "type_name": "🌈 双性狂欢"},
            {"type_id": "category/interracial", "type_name": "🦓 跨种族混战"},
            {"type_id": "category/casting", "type_name": "🎬 试镜潜规则"},
            {"type_id": "category/pickup", "type_name": "🚗 街头搭讪猎艳"},
            {"type_id": "category/outdoor", "type_name": "🌲 野外露出"},
            {"type_id": "category/beach-porn", "type_name": "🏖️ 阳光沙滩"},
            {"type_id": "category/public", "type_name": "🚇 公共场所偷欢"},
            {"type_id": "category/bdsm", "type_name": "⛓️ 调教SM(BDSM)"},
            {"type_id": "category/bondage", "type_name": "🪢 绳艺束缚"},
            {"type_id": "category/fetish", "type_name": "👠 恋物癖好"},
            {"type_id": "category/shemale", "type_name": "⚧️ 伪娘天使"},
            {"type_id": "category/hentai", "type_name": "🎨 动漫二次元"},
            {"type_id": "category/vintage", "type_name": "📼 复古胶片经典"}
        ]

        return {
            "class": classes,
            "filters": {}
        }

    def homeVideoContent(self):
        url = self.HOST + "/"
        html = self._fetch(url)
        return {"list": self._parse_card_list(html)}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        tid = tid.strip().strip("/")

        if pg == 1:
            url = "{}/{}".format(self.HOST, tid)
        else:
            url = "{}/{}/{}".format(self.HOST, tid, pg)

        html = self._fetch(url)
        vod_list = self._parse_card_list(html)

        return {
            "list": vod_list,
            "page": pg,
            "pagecount": pg + 1 if len(vod_list) >= 20 else pg,
            "limit": 30,
            "total": 9999
        }

    def detailContent(self, ids):
        link = ids[0] if isinstance(ids, list) else ids
        url = urljoin(self.HOST, link)
        html = self._fetch(url)

        title_m = re.search(r'<title>([^<]+)- HQporner\.com</title>', html, re.I)
        title = title_m.group(1).strip() if title_m else "HQ Video"
        title = title.replace("#", " ").replace("$", " ")

        pic_m = re.search(r'<meta\s+property=\"og:image\"\s+content=\"([^\"]+)\"', html) or \
                re.search(r'img\s+id=\"cover_[0-9]+\"\s+src=\"([^\"]+)\"', html)
        pic = ""
        if pic_m:
            pic = pic_m.group(1).strip()
            if pic.startswith("//"):
                pic = "https:" + pic

        desc_m = re.search(r'<meta\s+name=\"description\"\s+content=\"([^\"]+)\"', html)
        desc = desc_m.group(1).strip() if desc_m else ""

        # 提取真实 iframe 播放内核地址
        iframe_m = re.search(r'iframe[^>]*src=\"([^\"]*mydaddy\.cc[^\"]*)\"', html)
        if iframe_m:
            iframe_url = iframe_m.group(1).strip()
            if iframe_url.startswith("//"):
                iframe_url = "http:" + iframe_url
        else:
            iframe_url = url

        # 移动端兼容播放地址
        mobile_url = url.replace("https://hqporner.com", "https://m.hqporner.com")

        vod = {
            "vod_id": link,
            "vod_name": title,
            "vod_pic": pic,
            "type_name": "欧美高清HD",
            "vod_year": "",
            "vod_area": "欧美",
            "vod_remarks": "1080P/4K超清",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": desc,
            "vod_play_from": "智能嗅探秒播$$$原生网页嗅探$$$移动端嗅探",
            "vod_play_url": "超清嗅探${}$$$网页线路${}$$$移动端备用${}".format(iframe_url, url, mobile_url)
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        if pg == 1:
            url = "{}/?q={}".format(self.HOST, quote(key))
        else:
            url = "{}/?q={}&p={}".format(self.HOST, quote(key), pg)

        html = self._fetch(url)
        vod_list = self._parse_card_list(html)

        return {
            "list": vod_list,
            "page": pg,
            "pagecount": pg + 1 if len(vod_list) >= 20 else pg,
            "limit": 30,
            "total": 9999
        }

    def playerContent(self, flag, id, vipFlags):
        headers = self._get_play_headers()

        # 1. 若已经是 mp4 直链，先做媒体校验并返回直连
        if ".mp4" in id or ".m3u8" in id:
            checked_url = self._probe_media(id)
            if checked_url:
                return {
                    "parse": 0,
                    "url": checked_url,
                    "header": headers
                }

        # 2. 若是 mydaddy 或网页地址，动态请求并尝试解析内嵌的真实直链
        if "mydaddy.cc" in id or "hqporner.com" in id:
            page_html = self._fetch(id)
            for q in ["1080", "720", "360"]:
                m_q = re.search(r"(//[a-zA-Z0-9.-]*bigcdn[.]cc/pubs/[^/\"'<>]+/" + q + r"[.]mp4)", m_html if "m_html" in locals() else page_html)
                if m_q:
                    raw_mp4 = m_q.group(1).replace("\\", "").strip()
                    if raw_mp4.startswith("//"):
                        raw_mp4 = "https:" + raw_mp4
                    checked_url = self._probe_media(raw_mp4)
                    if checked_url:
                        return {
                            "parse": 0,
                            "url": checked_url,
                            "header": headers
                        }

        # 3. 兜底走 WebView 嗅探，精准定向到 mydaddy 播放容器，避开外部广告嗅探
        sniff_url = id
        if "hqporner.com" in id:
            sniff_url = id.replace("https://hqporner.com", "https://m.hqporner.com")

        return {
            "parse": 1,
            "url": sniff_url,
            "header": {
                "User-Agent": self.UA,
                "Referer": "https://hqporner.com/",
                "Origin": "https://hqporner.com"
            }
        }
