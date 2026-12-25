#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：Douban（豆瓣榜单 / 筛选 / 推荐）
==================================================================
由 csp_Douban.jar 的 com.github.catvod.spider.Douban 逆向还原，走豆瓣小程序
的 frodo 接口（rexxar api），与 jar 内的 9 个分类分支一一对应：

    guess_you_like  猜你喜欢     基于观看历史做推荐
    hot_gaia        热门电影     movie/hot_gaia
    tv_hot          热播剧集     subject_collection/{tv_hot|tv_domestic|...}
    anime_hot       热门动漫     tv/recommend?tags=动画,...
    show_hot        热播综艺     subject_collection/{show_hot|...}
    movie           电影筛选     movie/recommend?tags=
    tv              电视筛选     tv/recommend?tags=
    rank_list_movie 电影榜单     subject_collection/{榜单}/items
    rank_list_tv    电视剧榜单   subject_collection/{榜单}/items

请求头完全照抄原 jar（Host / Referer / 微信小程序 UA），否则接口会拒。

⚠️ 关于播放：原 jar 的 Douban 类只重写了 homeContent / categoryContent，
   条目的 vod_id 是 "msearch:豆瓣ID"，靠 App 的「多源搜索」机制去别的站找片源。
   所以这本质上是个**元数据/榜单源**，单独用是不能播的。
   Python 版额外补了 searchContent / detailContent（能看条目信息），
   想真正播放仍需再配一个能出片的站源。

ext 用法：填分类名白名单（逗号分隔），等价于原 jar 读 config.json 的 homePage。
    例："热门电影,热播剧集,电影榜单"
==================================================================
"""

import json
import os
import re
import ssl
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:                                   # noqa: BLE001
    BaseSpider = object

# ============================ 常量 ============================

APIKEY = "0ac44ae016490db2204ce0a042db2916"        # 原 jar 里硬编码的小程序 apikey
HOST = "https://frodo.douban.com"
PIC_TAIL = ("@Referer=https://api.douban.com/@User-Agent=Mozilla/5.0 "
            "(Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36")

# 豆瓣图床防盗链，原 jar 把 Referer/UA 拼在 vod_pic 后面交给 App 的图片加载器。
# 如果你的 TVBox 版本不认这个约定导致封面全是空白，把这里改成 False。
PIC_HEADER = True

HEADERS = {
    "Host": "frodo.douban.com",
    "Connection": "Keep-Alive",
    "Referer": "https://servicewechat.com/wx2f9b06c1de1ccfca/84/page-frame.html",
    "User-Agent": ("Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/53.0.2785.143 Safari/537.36 "
                   "MicroMessenger/7.0.9.501 NetType/WIFI "
                   "MiniProgramEnv/Windows WindowsWechat"),
}

_SSL = ssl._create_unverified_context()
_TIMEOUT = 15
_COUNT = 20
_HISTORY_FILE = ".douban_history.json"
_HISTORY_MAX = 50

# 分类（顺序与原 jar 一致）
CLASS_IDS = ["guess_you_like", "hot_gaia", "tv_hot", "anime_hot", "show_hot",
             "movie", "tv", "rank_list_movie", "rank_list_tv"]
CLASS_NAMES = ["猜你喜欢", "热门电影", "热播剧集", "热门动漫", "热播综艺",
               "电影筛选", "电视筛选", "电影榜单", "电视剧榜单"]

# 原 jar homeContent() 里硬编码的筛选 JSON，原样内嵌
_FILTERS_JSON = r'''{"hot_gaia":[{"key":"sort","name":"排序","value":[{"n":"热度","v":"recommend"},{"n":"最新","v":"time"},{"n":"评分","v":"rank"}]},{"key":"area","name":"地区","value":[{"n":"全部","v":"全部"},{"n":"华语","v":"华语"},{"n":"欧美","v":"欧美"},{"n":"韩国","v":"韩国"},{"n":"日本","v":"日本"}]}],"tv_hot":[{"key":"type","name":"分类","value":[{"n":"综合","v":"tv_hot"},{"n":"国产剧","v":"tv_domestic"},{"n":"欧美剧","v":"tv_american"},{"n":"日剧","v":"tv_japanese"},{"n":"韩剧","v":"tv_korean"},{"n":"动画","v":"tv_animation"}]}],"anime_hot":[{"key":"类型","name":"类型","value":[{"n":"全部","v":""},{"n":"热血","v":"热血"},{"n":"搞笑","v":"搞笑"},{"n":"恋爱","v":"恋爱"},{"n":"校园","v":"校园"},{"n":"科幻","v":"科幻"},{"n":"奇幻","v":"奇幻"},{"n":"悬疑","v":"悬疑"},{"n":"治愈","v":"治愈"},{"n":"运动","v":"运动"},{"n":"机甲","v":"机甲"},{"n":"少女","v":"少女"},{"n":"少年","v":"少年"}]},{"key":"地区","name":"地区","value":[{"n":"全部","v":""},{"n":"日本","v":"日本"},{"n":"中国大陆","v":"中国大陆"},{"n":"美国","v":"美国"},{"n":"韩国","v":"韩国"},{"n":"英国","v":"英国"},{"n":"法国","v":"法国"}]},{"key":"sort","name":"排序","value":[{"n":"近期热度","v":"T"},{"n":"首播时间","v":"R"},{"n":"高分优先","v":"S"}]},{"key":"年代","name":"年代","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2010年代","v":"2010年代"},{"n":"2000年代","v":"2000年代"},{"n":"90年代","v":"90年代"},{"n":"更早","v":"更早"}]}],"show_hot":[{"key":"type","name":"分类","value":[{"n":"综合","v":"show_hot"},{"n":"国内","v":"show_domestic"},{"n":"国外","v":"show_foreign"}]}],"movie":[{"key":"类型","name":"类型","value":[{"n":"全部类型","v":""},{"n":"喜剧","v":"喜剧"},{"n":"爱情","v":"爱情"},{"n":"动作","v":"动作"},{"n":"科幻","v":"科幻"},{"n":"动画","v":"动画"},{"n":"悬疑","v":"悬疑"},{"n":"犯罪","v":"犯罪"},{"n":"惊悚","v":"惊悚"},{"n":"冒险","v":"冒险"},{"n":"音乐","v":"音乐"},{"n":"历史","v":"历史"},{"n":"奇幻","v":"奇幻"},{"n":"恐怖","v":"恐怖"},{"n":"战争","v":"战争"},{"n":"传记","v":"传记"},{"n":"歌舞","v":"歌舞"},{"n":"武侠","v":"武侠"},{"n":"情色","v":"情色"},{"n":"灾难","v":"灾难"},{"n":"西部","v":"西部"},{"n":"纪录片","v":"纪录片"},{"n":"短片","v":"短片"}]},{"key":"地区","name":"地区","value":[{"n":"全部地区","v":""},{"n":"华语","v":"华语"},{"n":"欧美","v":"欧美"},{"n":"中国","v":"中国"},{"n":"美国","v":"美国"},{"n":"中国香港","v":"中国香港"},{"n":"中国台湾","v":"中国台湾"},{"n":"韩国","v":"韩国"},{"n":"日本","v":"日本"},{"n":"英国","v":"英国"},{"n":"法国","v":"法国"},{"n":"菲律宾","v":"菲律宾"},{"n":"德国","v":"德国"},{"n":"意大利","v":"意大利"},{"n":"西班牙","v":"西班牙"},{"n":"印度","v":"印度"},{"n":"泰国","v":"泰国"},{"n":"俄罗斯","v":"俄罗斯"},{"n":"加拿大","v":"加拿大"},{"n":"澳大利亚","v":"澳大利亚"},{"n":"爱尔兰","v":"爱尔兰"},{"n":"瑞典","v":"瑞典"},{"n":"巴西","v":"巴西"},{"n":"丹麦","v":"丹麦"}]},{"key":"sort","name":"排序","value":[{"n":"近期热度","v":"T"},{"n":"首映时间","v":"R"},{"n":"高分优先","v":"S"}]},{"key":"年代","name":"年代","value":[{"n":"全部年代","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2010年代","v":"2010年代"},{"n":"2000年代","v":"2000年代"},{"n":"90年代","v":"90年代"},{"n":"80年代","v":"80年代"},{"n":"70年代","v":"70年代"},{"n":"60年代","v":"60年代"},{"n":"更早","v":"更早"}]}],"tv":[{"key":"类型","name":"类型","value":[{"n":"不限","v":""},{"n":"电视剧","v":"电视剧"},{"n":"综艺","v":"综艺"}]},{"key":"电视剧形式","name":"电视剧形式","value":[{"n":"不限","v":""},{"n":"喜剧","v":"喜剧"},{"n":"爱情","v":"爱情"},{"n":"悬疑","v":"悬疑"},{"n":"动画","v":"动画"},{"n":"武侠","v":"武侠"},{"n":"古装","v":"古装"},{"n":"家庭","v":"家庭"},{"n":"犯罪","v":"犯罪"},{"n":"科幻","v":"科幻"},{"n":"恐怖","v":"恐怖"},{"n":"历史","v":"历史"},{"n":"战争","v":"战争"},{"n":"动作","v":"动作"},{"n":"冒险","v":"冒险"},{"n":"传记","v":"传记"},{"n":"剧情","v":"剧情"},{"n":"奇幻","v":"奇幻"},{"n":"惊悚","v":"惊悚"},{"n":"灾难","v":"灾难"},{"n":"歌舞","v":"歌舞"},{"n":"音乐","v":"音乐"}]},{"key":"综艺形式","name":"综艺形式","value":[{"n":"不限","v":""},{"n":"真人秀","v":"真人秀"},{"n":"脱口秀","v":"脱口秀"},{"n":"音乐","v":"音乐"},{"n":"歌舞","v":"歌舞"}]},{"key":"地区","name":"地区","value":[{"n":"全部地区","v":""},{"n":"华语","v":"华语"},{"n":"欧美","v":"欧美"},{"n":"中国","v":"中国"},{"n":"美国","v":"美国"},{"n":"中国香港","v":"中国香港"},{"n":"韩国","v":"韩国"},{"n":"日本","v":"日本"},{"n":"英国","v":"英国"},{"n":"泰国","v":"泰国"},{"n":"中国台湾","v":"中国台湾"},{"n":"意大利","v":"意大利"},{"n":"法国","v":"法国"},{"n":"德国","v":"德国"},{"n":"西班牙","v":"西班牙"},{"n":"俄罗斯","v":"俄罗斯"},{"n":"瑞典","v":"瑞典"},{"n":"巴西","v":"巴西"},{"n":"丹麦","v":"丹麦"},{"n":"印度","v":"印度"},{"n":"加拿大","v":"加拿大"},{"n":"爱尔兰","v":"爱尔兰"},{"n":"澳大利亚","v":"澳大利亚"}]},{"key":"sort","name":"排序","value":[{"n":"近期热度","v":"T"},{"n":"首播时间","v":"R"},{"n":"高分优先","v":"S"}]},{"key":"年代","name":"年代","value":[{"n":"全部","v":""},{"n":"2026","v":"2026"},{"n":"2025","v":"2025"},{"n":"2024","v":"2024"},{"n":"2023","v":"2023"},{"n":"2022","v":"2022"},{"n":"2021","v":"2021"},{"n":"2020","v":"2020"},{"n":"2019","v":"2019"},{"n":"2010年代","v":"2010年代"},{"n":"2000年代","v":"2000年代"},{"n":"90年代","v":"90年代"},{"n":"80年代","v":"80年代"},{"n":"70年代","v":"70年代"},{"n":"60年代","v":"60年代"},{"n":"更早","v":"更早"}]},{"key":"平台","name":"平台","value":[{"n":"全部","v":""},{"n":"腾讯视频","v":"腾讯视频"},{"n":"爱奇艺","v":"爱奇艺"},{"n":"优酷","v":"优酷"},{"n":"湖南卫视","v":"湖南卫视"},{"n":"Netflix","v":"Netflix"},{"n":"HBO","v":"HBO"},{"n":"BBC","v":"BBC"},{"n":"NHK","v":"NHK"},{"n":"CBS","v":"CBS"},{"n":"NBC","v":"NBC"},{"n":"tvN","v":"tvN"}]}],"rank_list_movie":[{"key":"榜单","name":"榜单","value":[{"n":"实时热门电影","v":"movie_real_time_hotest"},{"n":"一周口碑电影榜","v":"movie_weekly_best"},{"n":"豆瓣电影Top250","v":"movie_top250"}]}],"rank_list_tv":[{"key":"榜单","name":"榜单","value":[{"n":"实时热门电视","v":"tv_real_time_hotest"},{"n":"华语口碑剧集榜","v":"tv_chinese_best_weekly"},{"n":"全球口碑剧集榜","v":"tv_global_best_weekly"},{"n":"国内口碑综艺榜","v":"show_chinese_best_weekly"},{"n":"国外口碑综艺榜","v":"show_global_best_weekly"}]}]}'''

FILTERS = json.loads(_FILTERS_JSON)


# ============================ 工具 ============================

def _urlopen(url, headers=None):
    req = urllib.request.Request(url, headers=headers or HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=_TIMEOUT, context=_SSL) as resp:
        return resp.read().decode("utf-8", "replace")


def _rating(item):
    """评分：8.7 —— 对齐原 jar 的 optString/optDouble 表现"""
    rating = item.get("rating") or {}
    value = rating.get("value")
    if value is None:
        return "评分："
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return "评分：{0}".format(value)


def _pic_url(url):
    """封面地址 + 防盗链后缀（可用 PIC_HEADER 关掉）"""
    if not url:
        return ""
    return url + PIC_TAIL if PIC_HEADER else url


def _pic(item):
    """封面：优先 pic.normal，其次 cover_url"""
    pic = item.get("pic")
    return _pic_url((pic or {}).get("normal") or item.get("cover_url") or "")


def _clean_title(name):
    """去掉标题里的 (2026)、[HD]、{...} 等噪声，原 jar 的正则"""
    return re.sub(r"\{[^{}]*\}|\[[^\[\]]*\]|\([^()]*\)|（[^（）]*）", "", name or "").strip()


def _tags(ext):
    """把筛选项拼成豆瓣的 tags 串：类型,地区,年代
    原 jar 的做法是把 map 里除 sort 外的值都拼上再去掉结尾逗号；
    这里跳过空值（等价，且不会拼出 ",," 这种脏串）"""
    parts = []
    for key in ("类型", "地区", "年代", "电视剧形式", "综艺形式", "平台"):
        value = (ext or {}).get(key)
        if value and str(value).strip():
            parts.append(str(value).strip())
    return ",".join(parts)


# ============================ 主体 ============================

class Spider(BaseSpider):

    config = {"player": {}, "filter": FILTERS}
    header = {"User-Agent": HEADERS["User-Agent"]}

    def __init__(self):
        self.only = []          # 分类白名单（ext）
        self.last_search = None  # 猜你喜欢的兜底用

    def getName(self):
        return "豆瓣"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    # ------------------------ 初始化 ------------------------

    def init(self, extend=""):
        print("============Douban init: {0}============".format(extend))
        self.only = []
        if extend and isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    text = ",".join(v for v in json.loads(text).values() if isinstance(v, str))
                except Exception:                   # noqa: BLE001
                    pass
            self.only = [x.strip() for x in text.replace("，", ",").split(",") if x.strip()]

    # ------------------------ 请求 ------------------------

    def _http(self, url, headers):
        fetch = getattr(self, "fetch", None)
        if callable(fetch):
            try:
                rsp = fetch(url, headers=headers, timeout=_TIMEOUT)
                text = getattr(rsp, "text", None)
                return text if text is not None else rsp.content.decode("utf-8", "replace")
            except TypeError:
                pass
            except Exception:                       # noqa: BLE001
                pass
        return _urlopen(url, headers)

    def _api(self, path):
        """path 以 / 开头，自动补 host 与 apikey"""
        sep = "&" if "?" in path else "?"
        url = "{0}{1}{2}apikey={3}".format(HOST, path, sep, APIKEY)
        return json.loads(self._http(url, HEADERS))

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter):
        classes = []
        for tid, name in zip(CLASS_IDS, CLASS_NAMES):
            if self.only and name not in self.only:
                continue
            classes.append({"type_id": tid, "type_name": name})

        result = {"class": classes}
        if filter:
            if self.only:
                keys = [c["type_id"] for c in classes]
                result["filters"] = {k: v for k, v in FILTERS.items() if k in keys}
            else:
                result["filters"] = FILTERS

        videos = []
        try:
            data = self._api("/rexxar/api/v2/subject_collection/"
                             "subject_real_time_hotest/items?start=0&count={0}".format(_COUNT))
            videos = self._items(data.get("subject_collection_items") or [])
        except Exception as err:                    # noqa: BLE001
            print("[Douban] 首页失败: {0}".format(err))
        result["list"] = videos
        return result

    def homeVideoContent(self):
        videos = []
        try:
            data = self._api("/rexxar/api/v2/subject_collection/"
                             "subject_real_time_hotest/items?start=0&count={0}".format(_COUNT))
            videos = self._items(data.get("subject_collection_items") or [])
        except Exception:                           # noqa: BLE001
            pass
        return {"list": videos}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if str(pg).isdigit() else 1
        ext = extend or {}
        if isinstance(ext, str):
            try:
                ext = json.loads(ext)
            except Exception:                       # noqa: BLE001
                ext = {}

        try:
            if tid == "guess_you_like":
                videos = self._guess_you_like(page)
            elif tid == "hot_gaia":
                videos = self._hot_gaia(page, ext)
            elif tid == "tv_hot":
                videos = self._collection(page, ext.get("type") or "tv_hot")
            elif tid == "show_hot":
                videos = self._collection(page, ext.get("type") or "show_hot")
            elif tid == "anime_hot":
                videos = self._anime_hot(page, ext)
            elif tid == "movie":
                videos = self._recommend("movie", page, ext)
            elif tid == "tv":
                videos = self._recommend("tv", page, ext)
            elif tid == "rank_list_movie":
                videos = self._collection(page, ext.get("榜单") or "movie_real_time_hotest")
            elif tid == "rank_list_tv":
                videos = self._collection(page, ext.get("榜单") or "tv_real_time_hotest")
            else:
                videos = []
        except Exception as err:                    # noqa: BLE001
            print("[Douban] 分类 {0} 失败: {1}".format(tid, err))
            videos = []

        return {
            "list": videos,
            "page": page,
            "pagecount": 999,
            "limit": _COUNT,
            "total": len(videos),
        }

    # --- 各分类实现 ---

    def _hot_gaia(self, page, ext):
        sort = ext.get("sort") or "recommend"
        area = urllib.parse.quote(ext.get("area") or "全部")
        data = self._api("/rexxar/api/v2/movie/hot_gaia?sort={0}&area={1}&start={2}&count={3}"
                         .format(sort, area, (page - 1) * _COUNT, _COUNT))
        return self._items(data.get("items") or [])

    def _collection(self, page, collection):
        data = self._api("/rexxar/api/v2/subject_collection/{0}/items?start={1}&count={2}"
                         .format(collection, (page - 1) * _COUNT, _COUNT))
        return self._items(data.get("subject_collection_items") or [])

    def _recommend(self, kind, page, ext):
        sort = ext.get("sort") or "T"
        tags = urllib.parse.quote(_tags(ext))
        data = self._api("/rexxar/api/v2/{0}/recommend?sort={1}&tags={2}&start={3}&count={4}"
                         .format(kind, sort, tags, (page - 1) * _COUNT, _COUNT))
        return self._items(data.get("items") or [])

    def _anime_hot(self, page, ext):
        tags = ["动画"]
        for key in ("类型", "地区", "年代"):
            value = ext.get(key)
            if value and str(value).strip():
                tags.append(str(value).strip())
        sort = ext.get("sort") or "T"
        data = self._api("/rexxar/api/v2/tv/recommend?sort={0}&tags={1}&start={2}&count={3}"
                         .format(sort, urllib.parse.quote(",".join(tags)),
                                 (page - 1) * _COUNT, _COUNT))
        return self._items(data.get("items") or [])

    def _guess_you_like(self, page):
        """原 jar 用 App 的观看历史（historyvodname）；拿不到就用自己的本地记录"""
        names = self._read_history()
        index = page - 1
        if not names or index >= len(names):
            return []

        keyword = _clean_title(names[index])
        self.last_search = self._search_raw(keyword)
        best = None
        for item in ((self.last_search or {}).get("items") or []):
            target = item.get("target")
            if not target or not target.get("has_linewatch"):
                continue
            if target.get("title") == keyword:
                best = item
                break
            if best is None:
                best = item

        if best:
            target_type = best.get("target_type")
            target = best.get("target") or {}
            target_id = target.get("id")
            if target_type and target_id:
                try:
                    data = json.loads(self._http(
                        "{0}/rexxar/api/v2/{1}/{2}/recommendations?apiKey={3}"
                        .format(HOST, target_type, target_id, APIKEY), HEADERS))
                    if isinstance(data, list) and data:
                        return self._items(data)
                except Exception:                   # noqa: BLE001
                    pass

        # 兜底：把搜索到的 tv/movie 结果当推荐（原 jar 的 fallback 分支）
        result = []
        for item in ((self.last_search or {}).get("items") or []):
            if item.get("target_type") not in ("tv", "movie"):
                continue
            target = item.get("target") or {}
            result.append({
                "vod_id": "msearch:" + str(target.get("id") or ""),
                "vod_name": target.get("title") or "",
                "vod_pic": _pic_url(target.get("cover_url")),
                "vod_remarks": _rating(target),
            })
        return result

    def _search_raw(self, keyword):
        data = self._api("/rexxar/api/v2/search/weixin?q={0}&start=0&count={1}"
                         .format(urllib.parse.quote(keyword), _COUNT))
        return data

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        """原 jar 没有搜索；这里用豆瓣小程序同一个搜索接口补上"""
        videos = []
        try:
            data = self._search_raw(str(key or ""))
            for item in (data.get("items") or []):
                if item.get("target_type") not in ("tv", "movie"):
                    continue
                target = item.get("target") or {}
                if not target.get("id"):
                    continue
                videos.append({
                    "vod_id": "msearch:" + str(target.get("id")),
                    "vod_name": target.get("title") or "",
                    "vod_pic": _pic_url(target.get("cover_url")),
                    "vod_remarks": _rating(target),
                })
        except Exception as err:                    # noqa: BLE001
            print("[Douban] 搜索失败: {0}".format(err))
        return {"list": videos, "page": 1}

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        raw = ids[0] if isinstance(ids, (list, tuple)) and ids else str(ids)
        sid = str(raw).replace("msearch:", "").replace("douban:", "").strip()

        detail, kind = None, ""
        for try_kind in ("movie", "tv"):
            try:
                data = self._api("/rexxar/api/v2/{0}/{1}".format(try_kind, sid))
                if data.get("title"):
                    detail, kind = data, try_kind
                    break
            except Exception:                       # noqa: BLE001
                continue

        if not detail:
            return {"list": []}

        vod = {
            "vod_id": raw,
            "vod_name": detail.get("title") or "",
            "vod_pic": _pic_url(detail.get("cover_url")),
            "vod_remarks": _rating(detail),
            "vod_year": str(detail.get("year") or ""),
            "vod_area": "/".join(detail.get("countries") or []),
            "vod_actor": "/".join(x.get("name", "") for x in (detail.get("actors") or [])),
            "vod_director": "/".join(x.get("name", "") for x in (detail.get("directors") or [])),
            "vod_class": "/".join(detail.get("genres") or []),
            "vod_content": detail.get("intro") or "",
        }
        # 记进本地历史，"猜你喜欢" 会用
        self._save_history(vod["vod_name"])

        # 豆瓣本身不提供片源：原 jar 靠 App 的 msearch 多源搜索
        return {"list": [vod]}

    def playerContent(self, flag, pid, vipFlags):
        # 没有真实播放地址，把原始标记透传，交给 App 的多源搜索
        return {"parse": 0, "playUrl": "", "url": "", "header": ""}

    # ------------------------ 内部 ------------------------

    def _items(self, array):
        """豆瓣 items → vod；同时剔除没有封面的（原 jar filterItemsWithoutPic）"""
        videos = []
        for item in array or []:
            pic = _pic(item)
            if not pic:                             # 没图直接丢
                continue
            videos.append({
                "vod_id": "msearch:" + str(item.get("id") or ""),
                "vod_name": item.get("title") or "",
                "vod_pic": pic,
                "vod_remarks": _rating(item),
            })
        return videos

    # --- 本地历史（替代 App 的 historyvodname） ---

    def _history_path(self):
        base = ""
        try:
            base = os.path.dirname(os.path.abspath(__file__))
        except Exception:                           # noqa: BLE001
            base = ""
        for folder in (base, tempfile.gettempdir()):
            if not folder:
                continue
            try:
                path = os.path.join(folder, _HISTORY_FILE)
                with open(path, "a", encoding="utf-8"):
                    pass
                return path
            except Exception:                       # noqa: BLE001
                continue
        return ""

    def _read_history(self):
        path = self._history_path()
        if not path:
            return []
        try:
            with open(path, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            return data if isinstance(data, list) else []
        except Exception:                           # noqa: BLE001
            return []

    def _save_history(self, name):
        name = (name or "").strip()
        if not name:
            return
        path = self._history_path()
        if not path:
            return
        names = [n for n in self._read_history() if n != name]
        names.append(name)
        try:
            with open(path, "w", encoding="utf-8") as fp:
                json.dump(names[-_HISTORY_MAX:], fp, ensure_ascii=False)
        except Exception:                           # noqa: BLE001
            pass


# ============================ 本地调试 ============================

if __name__ == "__main__":
    import sys

    argv = sys.argv[1:]
    ext = ""
    if "--ext" in argv:
        idx = argv.index("--ext")
        ext = argv[idx + 1] if len(argv) > idx + 1 else ""
        del argv[idx:idx + 2]

    action = argv[0] if argv else "home"
    arg = argv[1] if len(argv) > 1 else ""

    sp = Spider()
    sp.init(ext)
    out = None

    if action == "home":
        out = sp.homeContent(True)
    elif action == "cate":
        out = sp.categoryContent(arg or "hot_gaia", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "谷雨", False)
    elif action == "detail":
        out = sp.detailContent([arg])
    elif action == "guess":
        out = sp.categoryContent("guess_you_like", "1", True, {})

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:3000])
