import json
import re
import urllib.parse
import urllib.request
import zlib
import gzip
import io

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from spider import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def __init__(self):
                pass

SITE = "https://www.kuaigan47.top"
API = SITE + "/factory/api/category.php"
SEARCH_API = SITE + "/factory/api/search.php"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
LIMIT = 12

CATS = [
    ("454", "国产传媒"),
    ("455", "探花交友"),
    ("456", "网曝黑料"),
    ("457", "绿帽出轨"),
    ("458", "国产乱伦"),
    ("460", "主播自拍"),
    ("461", "户外露出"),
    ("490", "福利姬"),
    ("462", "中文字幕"),
    ("463", "无码破解"),
    ("464", "熟女人妻"),
    ("465", "巨乳美乳"),
    ("466", "少女萝莉"),
    ("468", "强奸乱伦"),
    ("469", "SM调教"),
    ("489", "VR视角"),
    ("459", "剧情演绎"),
    ("467", "制服诱惑"),
    ("483", "欧美视频"),
    ("484", "成人动漫"),
    ("485", "三级伦理"),
    ("486", "AI换脸"),
    ("487", "AV解说"),
    ("488", "女同性恋"),
]

ALL_IDS = ",".join([c[0] for c in CATS])

TAG_ROLE = ["探花", "学生", "人妻", "老师", "少妇", "阿姨", "学妹", "护士", "空姐", "校花", "姐姐", "女友", "主播", "技师", "足浴店", "妈妈", "闺蜜", "老婆", "同事", "处女", "母子", "兄妹", "父女", "熟女", "萝莉", "少女", "妹妹", "女上司", "按摩师", "女神", "秘书", "美容师", "后妈", "丈母娘", "儿媳", "女仆", "兔女郎", "外围", "楼凤", "绿茶", "厂妹", "模特", "嫩模", "保姆", "辅导员", "伴娘"]
TAG_ACT = ["乱伦", "调教", "绿帽", "偷情", "勾引", "乳交", "内射", "颜射", "口爆", "双飞", "强推", "吞精", "出轨", "多p", "深喉", "自慰", "打飞机", "嫖娼", "失禁", "足交", "露出", "户外", "偷拍", "野战", "约炮", "面试", "潜规则", "强制", "按摩", "骑乘", "3p", "口交", "淫语", "凌辱", "跳蛋", "轮奸", "潮吹", "羞耻", "迷奸", "下药", "灌醉", "仙人跳", "绿奴", "字母圈", "冰火", "毒龙", "门事件", "裸贷", "磕炮", "连麦"]
TAG_BODY = ["巨乳", "长腿", "美乳", "丰满", "大奶", "大屁股", "蜜桃臀", "娇小", "翘臀", "苗条", "白嫩", "微胖", "高挑", "粉嫩", "肥臀", "紧致", "平乳", "爆乳", "e奶", "美臀", "巨臀", "孕妇", "无毛", "一线天", "名器", "极品", "骨感", "水多", "紧逼", "黑木耳", "蝴蝶唇", "白虎", "反差"]
TAG_CLOTH = ["黑丝", "JK", "眼镜", "丝袜", "蕾丝", "女仆", "白丝", "双马尾", "肉丝", "高跟", "瑜伽裤", "短裙", "免脱", "兔女郎", "紧身裤", "包臀裙", "开档", "吊带袜", "丁字裤", "情趣内衣", "校服", "内裤", "紧身裙", "泳装", "迷你裙", "长靴", "制服", "旗袍", "运动服", "汉服", "厂服", "护士服", "空姐服", "吊带", "网袜", "渔网袜", "职业装", "睡衣", "肚兜"]
TAG_SCENE = ["酒店", "浴室", "车载", "教室", "办公室", "厕所", "电梯", "公园", "电影院", "宿舍", "医院", "阳台", "公交车", "地铁", "更衣室", "出租屋", "宾馆", "民宿", "车震", "野外", "楼梯间", "KTV", "会所", "洗浴中心", "按摩店", "试衣间", "网吧", "厂房", "库房", "厨房"]


def _re1(pat, text, flags=0):
    m = re.search(pat, text, flags)
    return m.group(1).strip() if m else ""


def _abs(url):
    if not url:
        return ""
    if url.startswith("http"):
        return url
    if url.startswith("//"):
        return "https:" + url
    return urllib.parse.urljoin(SITE, url)


def _tag_values(tags):
    out = [{"n": "全部", "v": ""}]
    for t in tags:
        out.append({"n": t, "v": t})
    return out


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self._headers = {
            "User-Agent": UA,
            "Referer": SITE + "/",
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

    def getName(self):
        return "快感研究所"

    def init(self, extend):
        pass

    def _http(self, url, timeout=15):
        req = urllib.request.Request(url, headers=self._headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
        except Exception:
            return ""
        if raw[:2] == b"\x1f\x8b":
            try:
                raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
            except Exception:
                try:
                    raw = zlib.decompress(raw, 16 + zlib.MAX_WBITS)
                except Exception:
                    pass
        try:
            return raw.decode("utf-8", "ignore")
        except Exception:
            return ""

    def _api(self, url):
        txt = self._http(url)
        if not txt:
            return {}
        try:
            return json.loads(txt)
        except Exception:
            return {}

    def _item(self, it):
        vid = it.get("url") or ""
        title = (it.get("title") or "").strip()
        if not vid or not title:
            return None
        pic = _abs(it.get("cover_image_url") or "")
        remarks = it.get("category") or ""
        tags = it.get("tags") or []
        if tags:
            remarks = ",".join(tags[:3])
        return {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remarks,
        }

    def _parse_api_list(self, data):
        out = []
        seen = set()
        for it in data.get("data") or []:
            v = self._item(it)
            if not v:
                continue
            if v["vod_id"] in seen:
                continue
            seen.add(v["vod_id"])
            out.append(v)
        pg = data.get("pagination") or {}
        total = 0
        try:
            total = int(pg.get("totalHits") or 0)
        except Exception:
            total = 0
        pagecount = 0
        if total > 0:
            pagecount = (total + LIMIT - 1) // LIMIT
        return out, pagecount, total

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name} for cid, name in CATS]
        filters = {}
        one = [
            {"key": "sort", "name": "排序", "value": [{"n": "最新", "v": "latest"}, {"n": "热门", "v": "daily"}]},
            {"key": "tag_role", "name": "角色", "value": _tag_values(TAG_ROLE)},
            {"key": "tag_act", "name": "行为", "value": _tag_values(TAG_ACT)},
            {"key": "tag_body", "name": "身材", "value": _tag_values(TAG_BODY)},
            {"key": "tag_cloth", "name": "服饰", "value": _tag_values(TAG_CLOTH)},
            {"key": "tag_scene", "name": "场景", "value": _tag_values(TAG_SCENE)},
        ]
        for cid, name in CATS:
            filters[cid] = one
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        url = API + "?" + urllib.parse.urlencode({"id": ALL_IDS, "field": "category_id", "sort": "latest", "page": 1})
        data = self._api(url)
        out, pagecount, total = self._parse_api_list(data)
        return {"list": out, "page": 1, "pagecount": pagecount, "limit": LIMIT, "total": total}

    def _extend(self, extend):
        if isinstance(extend, dict):
            return extend
        if isinstance(extend, str) and extend.strip():
            try:
                d = json.loads(extend)
                if isinstance(d, dict):
                    return d
            except Exception:
                pass
            out = {}
            for part in extend.split("&"):
                if "=" in part:
                    k, v = part.split("=", 1)
                    out[urllib.parse.unquote(k)] = urllib.parse.unquote(v)
            return out
        return {}

    def categoryContent(self, tid, pg, filter, extend):
        ex = self._extend(extend)
        sort = ex.get("sort") or "latest"
        params = [("id", tid), ("field", "category_id"), ("sort", sort), ("page", str(pg))]
        for key in ("tag_role", "tag_act", "tag_body", "tag_cloth", "tag_scene"):
            v = (ex.get(key) or "").strip()
            if v:
                params.append(("tags[]", v))
        url = API + "?" + urllib.parse.urlencode(params, doseq=True)
        data = self._api(url)
        out, pagecount, total = self._parse_api_list(data)
        return {"list": out, "page": int(pg), "pagecount": pagecount, "limit": LIMIT, "total": total}

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = ids[0]
        else:
            vid = ids
        url = _abs(vid)
        html = self._http(url)
        title = _re1(r"<h1[^>]*>([^<]+)</h1>", html)
        if not title:
            title = _re1(r"<title>([^<]+)</title>", html)
            title = title.split(" - ")[0].strip()
        pic = _abs(_re1(r'og:image"\s+content="([^"]+)"', html))
        if not pic:
            pic = _abs(_re1(r'poster="([^"]+)"', html))
        m3u8 = _re1(r'data-m3u8="([^"]+)"', html)
        tags = re.findall(r'video-tags-display.*?</div>', html, re.S)
        remarks = ""
        if tags:
            tnames = re.findall(r'>([^<>]+)</a>', tags[0])
            remarks = ",".join([t.strip() for t in tnames if t.strip()][:5])
        play_from = "超清正片"
        if m3u8:
            play_url = "正片$" + m3u8
        else:
            play_url = "正片$" + url
        related = []
        for m in re.finditer(r'<li>\s*<a href="(/videos/\d+/\d+\.html)">.*?data-smart-src="([^"]+)"[^>]*>.*?related-video-title">([^<]+)</div>', html, re.S):
            href, cover, rtitle = m.group(1), m.group(2), m.group(3).strip()
            if href == vid:
                continue
            related.append((href, _abs(cover), rtitle))
            if len(related) >= 24:
                break
        eps = []
        if m3u8:
            eps.append("正片$" + m3u8)
        else:
            eps.append("正片$" + url)
        for href, cover, rtitle in related:
            name = "相关·" + re.sub(r"[\\/:*?\"<>|#$]", "", rtitle)[:20]
            eps.append(name + "$" + _abs(href))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": remarks,
            "vod_play_from": play_from,
            "vod_play_url": "#".join(eps),
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        params = [("q", key), ("type", "video"), ("page", str(page))]
        url = SEARCH_API + "?" + urllib.parse.urlencode(params)
        data = self._api(url)
        out, pagecount, total = self._parse_api_list(data)
        return {"list": out, "page": page, "pagecount": pagecount, "limit": LIMIT, "total": total}

    def playerContent(self, flag, id, vipFlags):
        if ".m3u8" in id:
            return {"parse": 0, "url": id, "header": {"User-Agent": UA, "Referer": SITE + "/"}}
        html = self._http(_abs(id))
        m3u8 = _re1(r'data-m3u8="([^"]+)"', html)
        if m3u8:
            return {"parse": 0, "url": m3u8, "header": {"User-Agent": UA, "Referer": SITE + "/"}}
        mp4 = _re1(r'(https?://[^\s"\'<>]+\.mp4[^\s"\'<>]*)', html)
        if mp4:
            return {"parse": 0, "url": mp4, "header": {"User-Agent": UA, "Referer": SITE + "/"}}
        return {"parse": 0, "url": _abs(id), "header": {"User-Agent": UA, "Referer": SITE + "/"}}

    def localProxy(self, param):
        if isinstance(param, dict):
            url = param.get("url") or ""
        else:
            url = param
        if not url:
            return None
        req = urllib.request.Request(_abs(url), headers=self._headers)
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                body = r.read()
                ctype = r.headers.get("Content-Type", "")
        except Exception:
            return None
        return [200, ctype, body]

    def isVideoFormat(self, url):
        if not url:
            return False
        u = url.lower()
        return u.endswith(".m3u8") or u.endswith(".mp4") or ".m3u8" in u or ".mp4" in u
