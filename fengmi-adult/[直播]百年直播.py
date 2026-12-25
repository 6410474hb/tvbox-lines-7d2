# 百年直播18 Python蜘蛛 v1.1.0 作者：未知 2026-12-03
# -*- coding: utf-8 -*-

import gzip
import json
import re
import urllib.parse
import zlib

TIMEOUT_MS = 8000

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def _format_remarks(brand, meta):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(
        r"[\r\n\t]+",
        " ",
        clean_meta
    ).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


PLATFORM_CLASSES = [
    {"type_id": "jsonkawayi.txt", "type_name": "卡哇伊"},
    {"type_id": "jsonmihu.txt", "type_name": "咪狐"},
    {"type_id": "jsonhuahudie.txt", "type_name": "花蝴蝶"},
    {"type_id": "jsonmitao.txt", "type_name": "蜜桃"},
    {"type_id": "jsonfanjiashequ.txt", "type_name": "番茄社区"},
    {"type_id": "jsonLOVE.txt", "type_name": "LOVE"},
    {"type_id": "jsonxiaodaji.txt", "type_name": "小妲己"},
    {"type_id": "json77zhibo.txt", "type_name": "77直播"},
    {"type_id": "jsonyiyi.txt", "type_name": "依依"},
    {"type_id": "jsonrichu.txt", "type_name": "日出"},
    {"type_id": "jsoncaihong.txt", "type_name": "彩虹"},
    {"type_id": "jsonjiujiu.txt", "type_name": "久久"},
    {"type_id": "jsonyami.txt", "type_name": "亚米"},
    {"type_id": "jsondielian.txt", "type_name": "蝶恋"},
    {"type_id": "jsonyeyaoji.txt", "type_name": "夜妖姬"},
    {"type_id": "jsontaolu.txt", "type_name": "套路"},
    {"type_id": "jsonyinghua.txt", "type_name": "樱花"},
    {"type_id": "jsonxiangse.txt", "type_name": "享色"},
    {"type_id": "jsonhonglangman.txt", "type_name": "红浪漫"},
    {"type_id": "jsonjinyu.txt", "type_name": "金鱼"},
    {"type_id": "jsontaohua.txt", "type_name": "桃花"},
    {"type_id": "jsonhuafang.txt", "type_name": "花房"},
    {"type_id": "jsonxiaoxiannu.txt", "type_name": "小仙女"},
    {"type_id": "jsonshijuexiu.txt", "type_name": "视觉秀"},
    {"type_id": "jsonxiaotianshi.txt", "type_name": "小天使"},
    {"type_id": "jsonyizhibo.txt", "type_name": "一直播"},
    {"type_id": "jsoncaiyun.txt", "type_name": "彩云"},
    {"type_id": "jsonanyu.txt", "type_name": "暗语"},
    {"type_id": "jsonmimi.txt", "type_name": "咪咪"},
    {"type_id": "jsonjiaomei.txt", "type_name": "娇媚"},
    {"type_id": "jsonhuanggua.txt", "type_name": "黄瓜"},
    {"type_id": "jsonsequ.txt", "type_name": "色趣"},
    {"type_id": "jsonnuomi.txt", "type_name": "糯米"},
    {"type_id": "jsonxiaomifeng.txt", "type_name": "小蜜蜂"},
    {"type_id": "jsonxiaohongmao.txt", "type_name": "小红帽"},
    {"type_id": "jsontaohuayun.txt", "type_name": "桃花运"},
    {"type_id": "jsonkugua.txt", "type_name": "苦瓜"},
    {"type_id": "jsonaiaini.txt", "type_name": "爱爱你"},
    {"type_id": "jsonyinghuayui.txt", "type_name": "樱花雨i"},
    {"type_id": "jsonpanta.txt", "type_name": "盘他"},
    {"type_id": "jsonyese.txt", "type_name": "夜色"},
    {"type_id": "jsonhudie.txt", "type_name": "蝴蝶"},
    {"type_id": "jsonxiaotianxian.txt", "type_name": "小天仙"},
    {"type_id": "jsonxingqu.txt", "type_name": "杏趣"},
    {"type_id": "jsonxiaohuaidan.txt", "type_name": "小坏蛋"},
    {"type_id": "jsonpiaoxue.txt", "type_name": "飘雪"},
    {"type_id": "jsonyingtao.txt", "type_name": "樱桃"},
    {"type_id": "jsonaosika.txt", "type_name": "奥斯卡"},
    {"type_id": "jsonkaluli.txt", "type_name": "卡路里"},
    {"type_id": "jsonhonggaoliang.txt", "type_name": "红高粱"},
    {"type_id": "jsonfubao.txt", "type_name": "付宝"},
    {"type_id": "jsonxiaohuangshu.txt", "type_name": "小黄书"},
    {"type_id": "jsonersao.txt", "type_name": "二嫂"},
    {"type_id": "jsonhuaguoshan.txt", "type_name": "花果山"},
    {"type_id": "jsonyunlu.txt", "type_name": "云鹿"},
    {"type_id": "jsonboluo.txt", "type_name": "菠萝"},
    {"type_id": "jsonxingbaobei.txt", "type_name": "星宝贝"},
    {"type_id": "jsonyeyan.txt", "type_name": "夜艳"},
    {"type_id": "jsonqixiannus.txt", "type_name": "七仙女s"},
    {"type_id": "jsonyelaixiang.txt", "type_name": "夜来香"},
    {"type_id": "jsonailing.txt", "type_name": "爱零"},
    {"type_id": "jsonshibajin.txt", "type_name": "十八禁"},
    {"type_id": "jsonlanguifang.txt", "type_name": "兰桂坊"},
    {"type_id": "jsonDancelife.txt", "type_name": "Dancelife"},
    {"type_id": "jsonxiaomengzhu.txt", "type_name": "小萌猪"},
    {"type_id": "jsonhudiefei.txt", "type_name": "蝴蝶飞"},
    {"type_id": "jsonyoumeng.txt", "type_name": "幽梦"},
    {"type_id": "jsonliguiting.txt", "type_name": "丽柜厅"},
    {"type_id": "jsonjiaolong.txt", "type_name": "蛟龙"},
    {"type_id": "jsonyanruyu.txt", "type_name": "颜如玉"},
    {"type_id": "jsonchengxiu.txt", "type_name": "橙秀"},
    {"type_id": "jsonbaoyul.txt", "type_name": "豹娱l"},
    {"type_id": "jsonxiaohualuo.txt", "type_name": "小花螺"},
    {"type_id": "jsonhuanghou.txt", "type_name": "皇后"},
    {"type_id": "jsonxinzhilian.txt", "type_name": "心之恋"},
    {"type_id": "jsontaimeil.txt", "type_name": "台妹l"},
    {"type_id": "jsonailian.txt", "type_name": "爱恋"},
    {"type_id": "json903yule.txt", "type_name": "903娱乐"},
    {"type_id": "jsonjiuweihu.txt", "type_name": "九尾狐"},
    {"type_id": "jsonyouwudao.txt", "type_name": "尤物岛"},
    {"type_id": "jsontanke.txt", "type_name": "坦克"},
    {"type_id": "jsonhaojiyou.txt", "type_name": "好基友"},
    {"type_id": "jsonyenulang.txt", "type_name": "夜女郎"},
    {"type_id": "jsonjiaochuan.txt", "type_name": "娇喘"},
    {"type_id": "jsonmangguopai.txt", "type_name": "芒果派"},
    {"type_id": "jsonmeiyan.txt", "type_name": "媚颜"},
    {"type_id": "jsonfengliu.txt", "type_name": "风流"},
    {"type_id": "jsonyelu.txt", "type_name": "夜律"},
    {"type_id": "jsonlinglong.txt", "type_name": "玲珑"},
    {"type_id": "jsonyuhuo.txt", "type_name": "浴火"},
    {"type_id": "jsoncuiniao.txt", "type_name": "翠鸟"},
    {"type_id": "jsonxingyunxing.txt", "type_name": "幸运星"},
    {"type_id": "jsontaxiu.txt", "type_name": "她秀"},
    {"type_id": "jsonzhaocaimao.txt", "type_name": "招财猫"},
    {"type_id": "jsonshuangdie.txt", "type_name": "双碟"},
    {"type_id": "jsontangguo.txt", "type_name": "糖果"},
    {"type_id": "jsonmemeda.txt", "type_name": "么么哒"},
    {"type_id": "jsonxiaoxinggan.txt", "type_name": "小性感"},
    {"type_id": "jsonxiaomiaochong.txt", "type_name": "小喵宠"},
    {"type_id": "jsontunulang.txt", "type_name": "兔女郎"},
    {"type_id": "jsonshuimeiren.txt", "type_name": "睡美人"},
    {"type_id": "jsonjinbei.txt", "type_name": "金呗"},
    {"type_id": "jsonmeixi.txt", "type_name": "美夕"},
    {"type_id": "jsonxiaoyao.txt", "type_name": "小妖"},
    {"type_id": "jsonyuezhibo.txt", "type_name": "约直播"},
    {"type_id": "jsonhuaxianzi.txt", "type_name": "花仙子"},
    {"type_id": "jsontuhao.txt", "type_name": "土豪"},
    {"type_id": "jsonhongzhuang.txt", "type_name": "红妆"},
    {"type_id": "jsonniuniu.txt", "type_name": "妞妞"},
    {"type_id": "jsonyanhou.txt", "type_name": "艳后"},
    {"type_id": "jsonmoon.txt", "type_name": "moon"},
    {"type_id": "jsonlanmao.txt", "type_name": "蓝猫"},
    {"type_id": "jsonmeirenzhuang.txt", "type_name": "美人妆"},
    {"type_id": "jsonruxiang.txt", "type_name": "入巷"},
    {"type_id": "jsonchijiunan.txt", "type_name": "持久男"},
    {"type_id": "jsonqingxin.txt", "type_name": "倾心"},
    {"type_id": "jsonxiaojingling.txt", "type_name": "小精灵"},
    {"type_id": "jsonouyu.txt", "type_name": "偶遇"},
    {"type_id": "jsonhuihui.txt", "type_name": "灰灰"},
    {"type_id": "jsonmaotouying.txt", "type_name": "猫头鹰"},
    {"type_id": "jsonxihuanni.txt", "type_name": "喜欢你"},
    {"type_id": "jsonyechun.txt", "type_name": "夜纯"},
    {"type_id": "jsonxingbo.txt", "type_name": "杏播"},
    {"type_id": "jsonmingliu.txt", "type_name": "名流"},
    {"type_id": "jsonxiaolajiao.txt", "type_name": "小辣椒"},
    {"type_id": "jsonwenxiangshe.txt", "type_name": "蚊香社"},
    {"type_id": "jsonqianshou.txt", "type_name": "牵手"},
    {"type_id": "jsonqingqu.txt", "type_name": "情趣"},
    {"type_id": "jsonlanyueliang.txt", "type_name": "蓝月亮"},
    {"type_id": "jsonxiaomianao.txt", "type_name": "小棉袄"},
]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "百年直播"
        self.siteUrl = "http://api.vipmisss.com:81/xcdsw"
        self.tgGroup = "https://t.me/channel"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.cacheKeyPlatforms = "lytvs_bainian_platforms_py_v1"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.feedChannels = [
            {
                "id": "feed_hot",
                "name": "🔥 全网聚合·热门直播连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/ff0844/ffffff.png&text=HOT_LIVE_FEED"
            },
            {
                "id": "feed_top_platforms",
                "name": "✨ 精选大台·多平台全连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/6a11cb/ffffff.png&text=TOP_PLATFORMS_FEED"
            }
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            ext_str = extend.strip()
            if ext_str.startswith("http"):
                self.siteUrl = ext_str.rstrip("/")
            else:
                try:
                    self.options = json.loads(ext_str)
                except Exception:
                    self.options = {}
        host = ""
        if isinstance(self.options, dict):
            host = self.options.get("host", "")
        if isinstance(host, str) and host.strip().startswith("http"):
            self.siteUrl = host.strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        return any(
            ext in low
            for ext in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".mkv",
                ".ts",
                ".mpd"
            )
        )

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _clean_text(self, val):
        if val is None:
            return ""
        s = re.sub(r"<[^>]+>", "", str(val))
        s = s.replace("&amp;", "&")
        s = s.replace("&lt;", "<")
        s = s.replace("&gt;", ">")
        s = s.replace("&quot;", '"')
        s = s.replace("&#039;", "'")
        s = s.replace("&#39;", "'")
        s = s.replace("&nbsp;", " ")
        s = re.sub(r"[\$#\r\n\t]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def _abs_img(self, img):
        if not img:
            return ""
        u = str(img).strip().replace("\\/", "/")
        if u.startswith("http"):
            return u
        if u.startswith("//"):
            return "http:" + u
        if u.startswith("/"):
            return "%s%s" % (self.siteUrl, u)
        return "%s/%s" % (self.siteUrl, u)

    def _api_json(self, path):
        clean_path = path
        if not str(path).startswith("/"):
            clean_path = "/%s" % str(path)
        url = "%s%s" % (self.siteUrl, clean_path)
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": "application/json, text/plain, */*",
            "Connection": "keep-alive"
        }
        for attempt in range(2):
            try:
                resp = self.net.req(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                )
            except Exception:
                if attempt == 0:
                    continue
                break
            if resp.get("error"):
                if attempt == 0:
                    continue
                break
            code = resp.get("code", 0)
            if not 200 <= code < 300:
                if attempt == 0:
                    continue
                break
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "")
                if isinstance(enc, list):
                    if enc:
                        enc = enc[0]
                    else:
                        enc = ""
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
            try:
                data = json.loads(text)
            except Exception:
                return {}
            if isinstance(data, dict):
                return data
            return {}
        return {}

    def _load_platforms(self):
        data = self._api_json("/json.txt")
        pts = []
        if isinstance(data, dict):
            pts = data.get("pingtai", [])
        out = []
        seen = set()
        if isinstance(pts, list):
            for pt in pts:
                if not isinstance(pt, dict):
                    continue
                raw_addr = str(pt.get("address") or "").strip().lstrip("/")
                name = self._clean_text(pt.get("title"))
                if not raw_addr:
                    continue
                if not name:
                    continue
                if raw_addr in seen:
                    continue
                seen.add(raw_addr)
                out.append(
                    {
                        "id": raw_addr,
                        "name": name,
                        "icon": self._abs_img(
                            pt.get("xinimg") or pt.get("img") or ""
                        )
                    }
                )
        return out

    def _get_platforms(self):
        try:
            platforms = self.net.cached(
                self.cacheKeyPlatforms,
                {
                    "ttl": 600000,
                    "stale": False
                },
                self._load_platforms
            )
        except Exception:
            return self._load_platforms()
        if isinstance(platforms, list):
            return platforms
        return []

    def _fetch_platform_rooms(self, platform_id):
        data = self._api_json("/%s" % str(platform_id).lstrip("/"))
        raw_list = []
        if isinstance(data, dict):
            raw_list = data.get("zhubo", [])
        rooms = []
        if isinstance(raw_list, list):
            for idx, zb in enumerate(raw_list):
                if not isinstance(zb, dict):
                    continue
                addr = str(zb.get("address") or "").strip()
                if not addr:
                    continue
                if "rtmp" in addr.lower():
                    continue
                title = self._clean_text(zb.get("title"))
                if not title:
                    title = "主播 %d" % (idx + 1)
                img = self._abs_img(zb.get("img") or "")
                rooms.append(
                    {
                        "title": title,
                        "playUrl": addr,
                        "poster": img
                    }
                )
        return rooms

    def _encode_room_id(self, title, play_url, poster, platform_id=""):
        payload = "%s|%s|%s|%s" % (title, play_url, poster, platform_id)
        return "room@@%s" % urllib.parse.quote(payload, safe="")

    def _decode_room_id(self, raw_id):
        s = str(raw_id or "")
        if s.startswith("room@@"):
            s = s[len("room@@"):]
        try:
            dec = urllib.parse.unquote(s)
            parts = dec.split("|")
            if len(parts) >= 2:
                return {
                    "title": parts[0],
                    "addr": parts[1],
                    "img": parts[2] if len(parts) >= 3 else "",
                    "platformId": parts[3] if len(parts) >= 4 else ""
                }
        except Exception:
            pass
        return {
            "title": "",
            "addr": s,
            "img": "",
            "platformId": ""
        }

    def _poster_url(self, raw_url):
        if not raw_url:
            return ""
        return self.proxyUrl(
            {
                "type": "img",
                "url": raw_url
            }
        )

    def _image_mime(self, raw):
        if raw.startswith(b"\xff\xd8\xff"):
            return "image/jpeg"
        if raw.startswith(b"\x89PNG\r\n\x1a\n"):
            return "image/png"
        if raw.startswith(b"GIF8"):
            return "image/gif"
        if raw.startswith(b"RIFF") and len(raw) >= 12:
            if raw[8:12] == b"WEBP":
                return "image/webp"
        return ""

    def proxy(self, params):
        target = ""
        if isinstance(params, dict):
            target = str(params.get("url") or "")
        if not target:
            return [
                404,
                "text/plain",
                b"missing url"
            ]
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": "image/*,*/*"
        }
        try:
            resp = self.net.req(
                target,
                {
                    "headers": headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3
                }
            )
        except Exception as exc:
            return [
                502,
                "text/plain",
                ("proxy fetch failed: %s" % str(exc)).encode("utf-8")
            ]
        if resp.get("error"):
            return [
                502,
                "text/plain",
                ("proxy fetch failed: %s" % str(resp.get("error"))).encode("utf-8")
            ]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [
                502,
                "text/plain",
                ("proxy upstream HTTP %s" % code).encode("utf-8")
            ]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20971520:
            return [
                502,
                "text/plain",
                b"proxy body over 20 MiB"
            ]
        mime = self._image_mime(raw)
        if not mime:
            return [
                502,
                "text/plain",
                b"proxy unknown image magic"
            ]
        return [
            200,
            mime,
            raw
        ]

    def homeContent(self, filter):
        categories = [
            {
                "type_id": "continuous_feed",
                "type_name": "📺 连刷模式"
            }
        ]
        for pt in PLATFORM_CLASSES:
            if len(categories) >= 100:
                break
            categories.append(
                {
                    "type_id": pt["type_id"],
                    "type_name": pt["type_name"]
                }
            )
        result = {
            "class": categories
        }
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        platforms = self._get_platforms()
        if not platforms:
            return {"list": []}
        rooms = self._fetch_platform_rooms(platforms[0]["id"])
        items = []
        for r in rooms[:20]:
            items.append(
                {
                    "vod_id": self._encode_room_id(
                        r["title"],
                        r["playUrl"],
                        r["poster"],
                        platforms[0]["id"]
                    ),
                    "vod_name": r["title"],
                    "vod_pic": self._poster_url(r["poster"]),
                    "vod_remarks": _format_remarks(
                        self.brandName,
                        "正在直播"
                    ),
                    "style": {
                        "type": "oval",
                        "ratio": 1.0
                    }
                }
            )
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        clean_tid = str(tid or "continuous_feed").strip()
        if page > 1:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        if clean_tid == "continuous_feed":
            platforms = self._get_platforms()
            feed_items = []
            for idx, ch in enumerate(self.feedChannels):
                cover = ""
                if platforms:
                    if idx == 0:
                        target_pt = platforms[0]
                    elif len(platforms) > 1:
                        target_pt = platforms[1]
                    else:
                        target_pt = platforms[0]
                    sample_rooms = self._fetch_platform_rooms(
                        target_pt["id"]
                    )
                    if sample_rooms:
                        if sample_rooms[0].get("poster"):
                            cover = sample_rooms[0]["poster"]
                pic = cover
                if not pic:
                    pic = ch["fallbackPoster"]
                feed_items.append(
                    {
                        "vod_id": ch["id"],
                        "vod_name": ch["name"],
                        "vod_pic": self._poster_url(pic),
                        "vod_remarks": _format_remarks(
                            self.brandName,
                            "自动切台"
                        ),
                        "style": {
                            "type": "oval",
                            "ratio": 1.0
                        }
                    }
                )
            return {
                "list": feed_items,
                "page": 1,
                "pagecount": 1,
                "limit": len(feed_items),
                "total": len(feed_items)
            }
        rooms = self._fetch_platform_rooms(clean_tid)
        if not rooms:
            return {
                "list": [],
                "page": 1,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        items = []
        for rm in rooms:
            items.append(
                {
                    "vod_id": self._encode_room_id(
                        rm["title"],
                        rm["playUrl"],
                        rm["poster"],
                        clean_tid
                    ),
                    "vod_name": rm["title"],
                    "vod_pic": self._poster_url(rm["poster"]),
                    "vod_remarks": _format_remarks(
                        self.brandName,
                        "直播中"
                    ),
                    "style": {
                        "type": "oval",
                        "ratio": 1.0
                    }
                }
            )
        return {
            "list": items,
            "page": 1,
            "pagecount": 1,
            "limit": len(items),
            "total": len(items)
        }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = self._clean_text(key).lower()
        if not keyword:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        if page > 1:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0
            }
        platforms = self._get_platforms()
        matched = []
        for pt in platforms[:8]:
            rooms = self._fetch_platform_rooms(pt["id"])
            for r in rooms:
                if keyword in r["title"].lower():
                    matched.append(
                        {
                            "vod_id": self._encode_room_id(
                                r["title"],
                                r["playUrl"],
                                r["poster"],
                                pt["id"]
                            ),
                            "vod_name": r["title"],
                            "vod_pic": self._poster_url(r["poster"]),
                            "vod_remarks": _format_remarks(
                                self.brandName,
                                pt["name"]
                            ),
                            "style": {
                                "type": "oval",
                                "ratio": 1.0
                            }
                        }
                    )
        limit = len(matched)
        if not matched:
            limit = 20
        return {
            "list": matched,
            "page": 1,
            "pagecount": 1,
            "limit": limit,
            "total": len(matched)
        }

    def _build_content(self, title, platform_id, related_titles):
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ]
        lines = list(brand_lines)
        lines.append("标题：" + title)
        lines.append("分类：百年直播")
        lines.append("片源：" + self.siteUrl)
        lines.append("编号：" + platform_id)
        for rel_title in related_titles[:6]:
            lines.append(rel_title)
        return "\n".join(lines)

    def _feed_detail(self, item_id):
        ch = self.feedChannels[0]
        for c in self.feedChannels:
            if c["id"] == item_id:
                ch = c
                break
        platforms = self._get_platforms()
        target_pts = []
        if item_id == "feed_hot":
            target_pts = platforms[:3]
        else:
            target_pts = platforms[2:6]
        if not target_pts:
            target_pts = platforms[:2]
        all_rooms = []
        for pt in target_pts:
            all_rooms.extend(self._fetch_platform_rooms(pt["id"]))
        episodes = []
        seen_urls = set()
        first_poster = ""
        idx = 1
        for room in all_rooms:
            p_url = room.get("playUrl", "")
            if not p_url:
                continue
            if p_url in seen_urls:
                continue
            seen_urls.add(p_url)
            if not first_poster and room.get("poster"):
                first_poster = room["poster"]
            ep_name = ("%d. %s" % (idx, room["title"])).replace("$", "")
            ep_name = ep_name.replace("#", "")
            episodes.append("%s$%s" % (ep_name, p_url))
            idx += 1
        if not episodes:
            raise RuntimeError("no live rooms for " + item_id)
        cover_img = first_poster
        if not cover_img:
            cover_img = ch["fallbackPoster"]
        related_titles = []
        for room in all_rooms[:6]:
            related_titles.append(room.get("title", ""))
        content = self._build_content(ch["name"], item_id, related_titles)
        remarks = "%s · %d位在线" % (self.brandName, len(episodes))
        vod = {
            "vod_id": item_id,
            "vod_name": ch["name"],
            "vod_pic": self._poster_url(cover_img),
            "vod_bg": cover_img,
            "vod_background": cover_img,
            "vod_banner": cover_img,
            "type_name": "百年直播",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": remarks,
            "vod_content": content,
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def _room_detail(self, item_id):
        info = self._decode_room_id(item_id)
        title = info.get("title") or "在线直播"
        addr = info.get("addr") or ""
        img = info.get("img") or ""
        platform_id = info.get("platformId") or ""
        if not addr:
            raise RuntimeError("room address missing: " + item_id)
        if not addr.startswith("http"):
            raise RuntimeError("room address not http: " + item_id)
        episodes_out = []
        ep_first_name = title.replace("$", "")
        ep_first_name = ep_first_name.replace("#", "")
        if not ep_first_name:
            ep_first_name = "直播房间 1"
        episodes_out.append("%s$%s" % (ep_first_name, addr))
        sibling_titles = []
        if platform_id:
            sibling_rooms = self._fetch_platform_rooms(platform_id)
            seen_addrs = set()
            seen_addrs.add(addr)
            for s_idx, s_rm in enumerate(sibling_rooms):
                s_url = s_rm.get("playUrl", "")
                if not s_url:
                    continue
                if s_url in seen_addrs:
                    continue
                seen_addrs.add(s_url)
                s_name = s_rm.get("title") or ("直播房间 %d" % (s_idx + 2))
                s_name = s_name.replace("$", "")
                s_name = s_name.replace("#", "")
                episodes_out.append("%s$%s" % (s_name, s_url))
                sibling_titles.append(s_rm.get("title") or s_name)
        number = platform_id
        if not number:
            number = item_id
        content = self._build_content(title, number, sibling_titles)
        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": self._poster_url(img),
            "vod_bg": img,
            "vod_background": img,
            "vod_banner": img,
            "type_name": "百年直播",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": _format_remarks(
                self.brandName,
                "直播中"
            ),
            "vod_content": content,
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episodes_out)
        }
        return {"list": [vod]}

    def _detail(self, video_id):
        item_id = str(video_id).strip()
        if not item_id:
            raise RuntimeError("empty detail id")
        if item_id.startswith("feed_"):
            return self._feed_detail(item_id)
        return self._room_detail(item_id)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = []
            for video_id in ids:
                responses.append(self._detail(video_id))
        except Exception as exc:
            msg = str(exc)
            if not msg:
                msg = "detail failed"
            return {
                "list": [],
                "msg": msg
            }
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = str(id or "").strip()
        if play_url.startswith("room@@"):
            info = self._decode_room_id(play_url)
            play_url = info.get("addr", "")
        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Origin": self.siteUrl
        }
        if not play_url:
            return {
                "parse": 0,
                "url": "",
                "header": headers,
                "msg": "no playable url"
            }
        return {
            "parse": 0,
            "url": play_url,
            "header": headers
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

