#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：SP360（360影视 / 360kan）
==================================================================
由 csp_SP360.jar 逆向还原，逻辑与 jar 内 com.github.catvod.spider.SP360 一致。

一、特点
    这个是**公开 JSONP 接口**，没有签名、没有加密、也不需要 Cookie，是几个源里最简单的。
    但它的播放地址只到"网页"级别（腾讯/爱奇艺/优酷/芒果的播放页），本身不给流，
    所以 playerContent 返回 parse=1，交给 TVBox 的嗅探/解析器去取真实地址。

二、接口
    https://api.web.360kan.com/v1/rank?cat=2&callback=                       首页推荐（电影榜）
    https://api.web.360kan.com/v1/filter/list?catid=&rank=&cat=&year=&area=&act=&size=35&callback=
                                                                              分类列表
    https://api.web.360kan.com/v1/detail?cat=&id=&callback=                   详情（含播放页）
    https://api.web.360kan.com/v1/detail?...&site=&start=&end=&callback=       剧集分集
    https://api.web.360kan.com/v1/detail?...&site=&year=&callback=             综艺按期
    https://api.so.360kan.com/index?force_v=1&kw=&from=&pageno=1&v_ap=1&tab=all
                                                                              搜索

三、详情里的三种播放结构（jar 用三个分支处理）
    allepidetail   剧集：先查 allupinfo[site] 拿总集数，再按 200 集一批拉 allepidetail[site]
    defaultepisode 综艺：按 tag 里的年份逐个查 defaultepisode，标题用 "period name"
    都没有          电影：直接取 playlinksdetail[site].default_url，标题固定"正片"

四、说明
    * 纯标准库实现，不依赖任何三方包。
    * ext 是**站点黑名单**（原 jar 的 this.b）：逗号分隔的站点名，列在黑名单里的线路会被跳过，
      例如 ext 填 "youku,qq" 就只保留爱奇艺和芒果。留空表示不屏蔽。
    * 首页只有 4 个分类（电影/电视剧/综艺/动漫），筛选配置按 jar 内置的那份原样内嵌。
"""

import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

# ------------------------ 常量 ------------------------

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36")

API = "https://api.web.360kan.com"
SEARCH_API = "https://api.so.360kan.com"
REFERER = "https://api.web.360kan.com"

TIMEOUT = 15
PAGE_SIZE = 35
EP_BATCH = 200                                    # 分集一次拉 200 集（jar 里的 200 常量）
RETRY = 8                                         # jar 的 c()：最多 8 次，每次间隔 500ms

# 分类 id -> 详情页路径段（jar 里的 switch，用来拼 detailReferer）
DETAIL_PATH = {"1": "m", "2": "tv", "3": "va", "4": "ct"}

# 列表里要丢弃的标题（原 jar 的硬编码过滤）
BLOCK_TITLES = ("儿大女人成人",)
BLOCK_WORDS = ("detailReferer", "闭幕式", "赏析")

_SSL = ssl._create_unverified_context()

# jar 内置的筛选配置（homeContent 里那段 JSON，只保留 1~4 四个分类）
FILTERS = json.loads('{"1":[{"key":"class","name":"剧情","value":[{"n":"全部","v":""},{"n":"喜剧","v":"喜剧"},{"n":"爱情","v":"爱情"},{"n":"恐怖","v":"恐怖"},{"n":"动作","v":"动作"},{"n":"科幻","v":"科幻"},{"n":"剧情","v":"剧情"},{"n":"战争","v":"战争"},{"n":"警匪","v":"警匪"},{"n":"犯罪","v":"犯罪"},{"n":"古装","v":"古装"},{"n":"奇幻","v":"奇幻"},{"n":"武侠","v":"武侠"},{"n":"冒险","v":"冒险"},{"n":"枪战","v":"枪战"},{"n":"恐怖","v":"恐怖"},{"n":"悬疑","v":"悬疑"},{"n":"惊悚","v":"惊悚"},{"n":"历史","v":"历史"}]},{"key":"area","name":"地区","value":[{"n":"全部","v":""},{"n":"中国大陆","v":"中国大陆"},{"n":"中国香港","v":"中国香港"},{"n":"中国台湾","v":"中国台湾"},{"n":"美国","v":"美国"},{"n":"法国","v":"法国"},{"n":"英国","v":"英国"},{"n":"日本","v":"日本"},{"n":"韩国","v":"韩国"},{"n":"德国","v":"德国"},{"n":"泰国","v":"泰国"},{"n":"印度","v":"印度"},{"n":"意大利","v":"意大利"},{"n":"西班牙","v":"西班牙"},{"n":"加拿大","v":"加拿大"},{"n":"其他","v":"其他"}]},{"key":"year","name":"年份","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2018","v":"2018"},{"n":"2017","v":"2017"},{"n":"2016","v":"2016"},{"n":"2015","v":"2015"},{"n":"2014","v":"2014"},{"n":"2013","v":"2013"},{"n":"2012","v":"2012"},{"n":"2011","v":"2011"},{"n":"2010","v":"2010"}]},{"key":"by","name":"排序","value":[{"n":"时间","v":"time"},{"n":"人气","v":"hits"},{"n":"评分","v":"score"}]}],"2":[{"key":"class","name":"剧情","value":[{"n":"全部","v":""},{"n":"喜剧","v":"喜剧"},{"n":"爱情","v":"爱情"},{"n":"恐怖","v":"恐怖"},{"n":"动作","v":"动作"},{"n":"科幻","v":"科幻"},{"n":"剧情","v":"剧情"},{"n":"战争","v":"战争"},{"n":"警匪","v":"警匪"},{"n":"犯罪","v":"犯罪"},{"n":"古装","v":"古装"},{"n":"奇幻","v":"奇幻"},{"n":"武侠","v":"武侠"},{"n":"冒险","v":"冒险"},{"n":"枪战","v":"枪战"},{"n":"悬疑","v":"悬疑"},{"n":"惊悚","v":"惊悚"},{"n":"历史","v":"历史"}]},{"key":"area","name":"地区","value":[{"n":"全部","v":""},{"n":"中国大陆","v":"中国大陆"},{"n":"中国香港","v":"中国香港"},{"n":"中国台湾","v":"中国台湾"},{"n":"美国","v":"美国"},{"n":"法国","v":"法国"},{"n":"英国","v":"英国"},{"n":"日本","v":"日本"},{"n":"韩国","v":"韩国"},{"n":"德国","v":"德国"},{"n":"泰国","v":"泰国"},{"n":"印度","v":"印度"},{"n":"意大利","v":"意大利"},{"n":"西班牙","v":"西班牙"},{"n":"加拿大","v":"加拿大"},{"n":"其他","v":"其他"}]},{"key":"year","name":"年份","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2018","v":"2018"},{"n":"2017","v":"2017"},{"n":"2016","v":"2016"},{"n":"2015","v":"2015"},{"n":"2014","v":"2014"},{"n":"2013","v":"2013"},{"n":"2012","v":"2012"},{"n":"2011","v":"2011"},{"n":"2010","v":"2010"}]},{"key":"by","name":"排序","value":[{"n":"时间","v":"time"},{"n":"人气","v":"hits"},{"n":"评分","v":"score"}]}],"3":[{"key":"area","name":"地区","value":[{"n":"全部","v":""},{"n":"大陆","v":"大陆"},{"n":"美国","v":"美国"},{"n":"英国","v":"英国"},{"n":"日本","v":"日本"}]},{"key":"year","name":"年份","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2018","v":"2018"},{"n":"2017","v":"2017"},{"n":"2016","v":"2016"},{"n":"2015","v":"2015"},{"n":"2014","v":"2014"},{"n":"2013","v":"2013"},{"n":"2012","v":"2012"},{"n":"2011","v":"2011"},{"n":"2010","v":"2010"},{"n":"2009","v":"2009"},{"n":"2008","v":"2008"},{"n":"2007","v":"2007"},{"n":"2006","v":"2006"},{"n":"2005","v":"2005"},{"n":"2004","v":"2004"}]},{"key":"by","name":"排序","value":[{"n":"时间","v":"time"},{"n":"人气","v":"hits"},{"n":"评分","v":"score"}]}],"4":[{"key":"area","name":"地区","value":[{"n":"全部","v":""},{"n":"中国大陆","v":"中国大陆"},{"n":"中国香港","v":"中国香港"},{"n":"中国台湾","v":"中国台湾"},{"n":"美国","v":"美国"},{"n":"法国","v":"法国"},{"n":"英国","v":"英国"},{"n":"日本","v":"日本"},{"n":"韩国","v":"韩国"}]},{"key":"year","name":"年份","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2018","v":"2018"},{"n":"2017","v":"2017"},{"n":"2016","v":"2016"},{"n":"2015","v":"2015"},{"n":"2014","v":"2014"},{"n":"2013","v":"2013"},{"n":"2012","v":"2012"},{"n":"2011","v":"2011"},{"n":"2010","v":"2010"},{"n":"2009","v":"2009"},{"n":"2008","v":"2008"},{"n":"2007","v":"2007"},{"n":"2006","v":"2006"},{"n":"2005","v":"2005"},{"n":"2004","v":"2004"}]},{"key":"by","name":"排序","value":[{"n":"时间","v":"time"},{"n":"人气","v":"hits"},{"n":"评分","v":"score"}]}]}')

# ------------------------ HTTP ------------------------


def _http(url, referer=REFERER):
    """原 jar b()：GET + UA + Referer"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "*/*",
    })
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
        raw = resp.read()
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except Exception:                          # noqa: BLE001
            continue
    return raw.decode("utf-8", "replace")


def _fetch(url, marker, referer=REFERER):
    """原 jar c()：接口偶发返回空/风控页，重试到出现 marker 为止"""
    text = ""
    for _ in range(RETRY):
        try:
            text = _http(url, referer)
        except Exception as err:                   # noqa: BLE001
            print("[SP360] 请求失败: {0}".format(err))
            text = ""
        if marker in text:
            return text
        time.sleep(0.5)
    return text


def _json(text):
    """360 的接口带 callback= 但实际返回纯 JSON；仍兼容包了一层 callback(...) 的情况"""
    if not text:
        return {}
    text = text.strip()
    if not text.startswith("{") and not text.startswith("["):
        i, j = text.find("("), text.rfind(")")
        if 0 <= i < j:
            text = text[i + 1:j]
    try:
        return json.loads(text)
    except Exception:                              # noqa: BLE001
        return {}


def _join(value):
    """原 jar a()：JSONArray 直接 toString 去掉引号/中括号，用逗号连"""
    if not value:
        return ""
    if isinstance(value, str):
        return value
    return ",".join(str(v) for v in value)


# ------------------------ 爬虫 ------------------------


class Spider(object):

    def __init__(self):
        self.block = set()                         # ext：线路黑名单

    def getName(self):
        return "SP360"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        # 原 jar init()：ext 直接当作站点黑名单字符串存下来
        text = (extend or "").replace("，", ",").replace("\n", ",")
        self.block = set(x.strip() for x in text.split(",") if x.strip())
        print("[SP360] 初始化完成{0}".format(
            "，屏蔽线路: " + ",".join(sorted(self.block)) if self.block else ""))

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter_=True):
        classes = [
            {"type_id": "1", "type_name": "电影"},
            {"type_id": "2", "type_name": "电视剧"},
            {"type_id": "3", "type_name": "综艺"},
            {"type_id": "4", "type_name": "动漫"},
        ]
        return {"class": classes, "filters": FILTERS if filter_ else {}}

    def homeVideoContent(self):
        """原 jar homeVideoContent()：电影榜，Referer 是榜单页"""
        videos = []
        text = _http(API + "/v1/rank?cat=2&callback=",
                     "https://www.360kan.com/rank/dianying")
        for item in (_json(text).get("data") or []):
            if not isinstance(item, dict):
                continue
            ent_id = str(item.get("ent_id") or "")
            if not ent_id:
                continue
            videos.append({
                "vod_id": self._vid(1, "", ent_id),
                "vod_name": item.get("title") or "",
                "vod_pic": self._pic(item.get("cover")),
                "vod_remarks": _join(item.get("moviecat")),
            })
        return {"list": videos}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        extend = extend or {}
        by = extend.get("by") or "ranklatest"
        cat = extend.get("class") or ""
        year = extend.get("year") or ""
        area = extend.get("area") or ""
        act = extend.get("actor") or ""

        qs = ("rank={0}&cat={1}&year={2}&area={3}&act={4}").format(
            by, urllib.parse.quote(cat), urllib.parse.quote(year),
            urllib.parse.quote(area), urllib.parse.quote(act))
        url = "{0}/v1/filter/list?catid={1}&{2}&size={3}".format(API, tid, qs, PAGE_SIZE)
        if str(pg) != "1":
            url += "&pageno={0}".format(pg)         # jar 里 pageno 在 size 之后
        url += "&callback="

        data = _json(_fetch(url, '"msg":"ok"')).get("data") or {}
        videos = []
        for item in (data.get("movies") or []):
            if not isinstance(item, dict):
                continue
            name = item.get("title") or ""
            if not name or name in BLOCK_TITLES:
                continue
            if any(w in name for w in BLOCK_WORDS):
                continue
            videos.append({
                "vod_id": self._vid(tid, name, item.get("id") or ""),
                "vod_name": name,
                "vod_pic": self._pic(item.get("cdncover")),
                "vod_remarks": self._remark(tid, item),
            })

        total = int(data.get("total") or 0)
        page = int(pg) if str(pg).isdigit() else 1
        pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE if total else 999
        return {
            "list": videos,
            "page": page,
            "pagecount": min(pagecount, 999),
            "limit": PAGE_SIZE,
            "total": total or 999999,
        }

    @staticmethod
    def _remark(tid, item):
        """原 jar 的备注逻辑：剧集/动漫看 upinfo 与 total，综艺看 tag"""
        if tid in ("2", "4"):
            up = str(item.get("upinfo") or "")
            total = str(item.get("total") or "")
            if not up:
                return ""
            return "已完结" if up == total else "更新至{0}集".format(up)
        if tid == "3":
            tag = item.get("tag")
            return "更新至{0}".format(tag) if tag else ""
        return ""

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        try:
            info = json.loads(vid) if isinstance(vid, str) and vid.startswith("{") else {}
        except Exception:                          # noqa: BLE001
            info = {}
        detail_url = info.get("detailUrl") or ""
        if not detail_url:
            print("[SP360] 无效的 vod_id")
            return {"list": []}
        referer = info.get("detailReferer") or REFERER
        # jar 用 detailUrl 去掉 &callback= 作为后续请求的前缀
        base = detail_url.split("&callback=")[0]

        data = _json(_fetch(detail_url, '"msg":"Success"', referer)).get("data") or {}
        if not data:
            print("[SP360] 详情为空")
            return {"list": []}

        sites = [str(s) for s in (data.get("playlink_sites") or [])]
        play_from, play_url = [], []

        if "allepidetail" in data:
            # 剧集：allupinfo 拿集数 -> 分批拉 allepidetail
            for site in sites:
                if self._blocked(site):
                    continue
                try:
                    info_data = _json(_fetch(
                        "{0}&site={1}&callback=".format(base, site),
                        '"msg":"Success"', referer)).get("data") or {}
                except Exception:                  # noqa: BLE001
                    continue
                upinfo = info_data.get("allupinfo") or {}
                try:
                    count = int(upinfo.get(site) or 0)
                except Exception:                  # noqa: BLE001
                    count = 0
                eps = self._episodes(base, site, count, referer, "allepidetail")
                if eps:
                    play_from.append(site)
                    play_url.append("#".join(eps))

        elif "defaultepisode" in data:
            # 综艺：按 tag 里的年份逐期拉
            tag = data.get("tag") or {}
            for site in sites:
                if self._blocked(site):
                    continue
                eps = []
                for year in tag.keys():
                    arr = _json(_fetch(
                        "{0}&site={1}&year={2}&callback=".format(base, site, year),
                        '"msg":"Success"', referer)).get("data", {}).get("defaultepisode") or []
                    for item in arr:
                        if not isinstance(item, dict):
                            continue
                        label = "{0} {1}".format(item.get("period") or "",
                                                 item.get("name") or "").strip()
                        url = item.get("url") or ""
                        if url:
                            eps.append("{0}${1}".format(label or "正片", url))
                if eps:
                    play_from.append(site)
                    play_url.append("#".join(eps))

        else:
            # 电影：每个站点一条"正片"
            detail_map = data.get("playlinksdetail") or {}
            for site in sites:
                if self._blocked(site):
                    continue
                url = (detail_map.get(site) or {}).get("default_url")
                if url:
                    play_from.append(site)
                    play_url.append("正片${0}".format(url))

        vod = {
            "vod_id": vid,
            "vod_name": data.get("title") or "",
            "vod_pic": self._pic(data.get("cdncover")),
            "type_name": _join(data.get("moviecategory")),
            "vod_year": self._year(data.get("pubdate")),
            "vod_area": _join(data.get("area")),
            "vod_remarks": "",
            "vod_actor": _join(data.get("actor")),
            "vod_director": _join(data.get("director")),
            "vod_content": data.get("description") or "",
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        return {"list": [vod]}

    def _episodes(self, base, site, count, referer, key):
        """原 jar 的分页逻辑：每 200 集一次，start 从 1 开始"""
        eps = []
        # jar 用 while 里 n3 起点 0、end=min(n3+200, count)，start=n3+1
        start = 0
        while start < count:
            end = min(start + EP_BATCH, count)
            url = "{0}&start={1}&end={2}&site={3}&callback=".format(
                base, start + 1, end, site)
            data = _json(_fetch(url, '"msg":"Success"', referer)).get("data") or {}
            arr = (data.get(key) or {}).get(site) or []
            for item in arr:
                if not isinstance(item, dict):
                    continue
                num = item.get("playlink_num") or ""
                u = item.get("url") or ""
                if u:
                    eps.append("第{0}集${1}".format(num, u))
            start = end
        return eps

    def _blocked(self, site):
        """原 jar this.b.contains(site)：ext 里列出的站点直接跳过（这里按名字精确匹配）"""
        return site in self.block

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        kw = urllib.parse.quote(key)
        url = ("{0}/index?force_v=1&kw={1}&from=&pageno={2}&v_ap=1&tab=all"
               .format(SEARCH_API, kw, pg))
        text = _http(url, "https://so.360kan.com/?kw={0}".format(kw))
        rows = (_json(text).get("data") or {}).get("longData", {}).get("rows") or []

        videos = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            name = item.get("titleTxt") or item.get("title") or ""
            if not name or name in BLOCK_TITLES:
                continue
            cat_id = str(item.get("cat_id") or "")
            videos.append({
                "vod_id": self._vid(cat_id, name, item.get("en_id") or "",
                                    item.get("url") or ""),
                "vod_name": name,
                "vod_pic": self._pic(item.get("cover")),
                "vod_remarks": item.get("cat_name") or "",
            })
        return {"list": videos}

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vip_flags=None):
        """
        原 jar 只做两件事：把各大站的播放页地址归一化 + 交给 TVBox 解析。
        真正取流由 TVBox 的嗅探/解析完成（parse=1），本源码本身不含片源。
        """
        url = (pid or "").strip()
        if not url:
            return {"parse": 0, "url": url, "header": {"User-Agent": UA}}

        url = self._normalize(url)
        return {
            "parse": 1,
            "jx": 1,
            "url": url,
            "header": {"User-Agent": UA},
        }

    @staticmethod
    def _normalize(url):
        """原 jar playerContent 的地址归一化"""
        if "v.youku.com" in url:
            i = url.find("vid=")
            if i < 0:
                return url
            start = i + 4
            end = url.find("&", start)
            vid = url[start:] if end == -1 else url[start:end]
            return "https://v.youku.com/v_show/id_{0}.html".format(vid)
        for host in ("v.qq.com", "www.iqiyi.com", "www.mgtv.com"):
            if host in url:
                i = url.find(".html")
                return url[:i + 5] if i >= 0 else url
        return url

    # ------------------------ 工具 ------------------------

    @staticmethod
    def _vid(cat, name, mid, referer=""):
        """vod_id 是 JSON 串：详情地址 + Referer（原 jar 的做法）"""
        cat = str(cat)
        detail_url = "{0}/v1/detail?cat={1}&id={2}&callback=".format(API, cat, mid)
        if not referer:
            path = DETAIL_PATH.get(cat, "")
            referer = "https://www.360kan.com/{0}/{1}.html".format(path, mid) if path else ""
        return json.dumps({"detailUrl": detail_url, "detailReferer": referer},
                          ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def _pic(url):
        """cdncover 是 //p5.qhimg.com/... 这种省略协议的形式"""
        url = (url or "").strip()
        if not url:
            return ""
        if url.startswith("//"):
            return "https:" + url
        return url

    @staticmethod
    def _year(pubdate):
        """pubdate 是完整日期，TVBox 只显示年份"""
        text = str(pubdate or "").strip()
        return text[:4] if len(text) >= 4 and text[:4].isdigit() else text


if __name__ == "__main__":
    import sys

    sp = Spider()
    action = sys.argv[1] if len(sys.argv) > 1 else "home"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    sp.init(arg if action == "ext" else "")

    out = None
    if action == "home":
        out = sp.homeContent(True)
    elif action == "video":
        out = sp.homeVideoContent()
    elif action == "cate":
        out = sp.categoryContent(arg or "1", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "庆余年", False)
    elif action == "detail":
        out = sp.detailContent([arg])
    elif action == "play":
        out = sp.playerContent("", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
