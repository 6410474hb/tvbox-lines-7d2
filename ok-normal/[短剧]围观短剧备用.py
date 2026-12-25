#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：ShortWeiguan（围观短剧）
==================================================================
由 csp_ShortWeiguan.jar 逆向还原，接口与参数与 jar 内
com.github.catvod.spider.ShortWeiguan 一致（域名/路径/公共参数全部沿用），
但修掉了 jar 里几处会踩坑的地方，详见文末"与原 jar 的差异"。

一、接口（单域名，明文 JSON，无签名）
    GET  {api}/drama/home/shortVideoTags    分类标签（30 个）
    POST {api}/drama/home/search            列表 / 搜索（body 传参）
    GET  {api}/drama/home/shortVideoDetail  详情（含全部分集与播放直链）
    api = https://api.drama.9ddm.com

二、公共 query（jar 的 c()，每个请求都要带）
    ?version_code=1600&version_name=1.6.0&device_name={MODEL}&device_type=phone
    &is_first_day=true&is_first_24h=true&app_launch_way=icon
    &default_homepage=homepage_interaction&device_owning_firm={BRAND}
    &font_scale=default&os_type=1&clientInfo={md5(10位随机串)}
    clientInfo 是 jar 在 init() 里随手造的：10 位大小写字母+数字 → md5，
    服务端只当设备指纹，不做校验，所以这里初始化时生成一次即可。

三、最关键的一处坑：搜索必须让 audience / order 传空串
    jar 的 categoryContent 传 audience="全部"、order="最新"，
    searchContent 传 audience=""、order="" —— 这不是笔误：
      * audience="" 且 order="" 时，服务端才进"搜索"分支，searchWord 生效；
      * 只要 audience 或 order 有任何值，服务端就走"分类推荐流"，
        把 searchWord 直接丢掉（实测任何关键词都返回同样的 30 条推荐）。
    所以本脚本里：搜索固定空串，分类才带受众/排序。

四、分类与筛选
    type_id "0"        → 推荐（subject 空）
    type_id 中文标签    → 该标签的片库（subject=标签名）
    可选筛选用同一套 body 字段，直接当 extend 的 key：
        audience（男频/女频）、order（最新/最热/最多收藏/高分）、
        episodeCount（1-30集 / 30集以上 / 60集以上 / 90集以上）
    实测生效的只有这三个；shortPlayType / age / ageRange 等字段服务端
    并不认（传了结果也不变），所以没放进筛选面板。

五、播放
    detail 的 data[i].videoClarityList 就是明文 mp4 直链（1080P/720P/480P），
    带 timestamp+sign 但不需要任何 header，直接 200 video/mp4。
    这里把三档做成三条线路（每集按清晰度名对齐），playerContent 返回 parse=0。

六、与原 jar 的差异
    * jar 的 detail 只取顶层 title/vertPoster/description，备注写死"短剧"；
      这里补上集数、年份、标签、出品方。
    * jar 把整个 videoClarityList 数组 base64 塞进播放串，播放时再解出来；
      这里拆成三条独立线路，TVBox 里可以直接看到"1080P/720P/480P"。
    * jar 的 searchContent 把 page 写死 1、pagecount 不返回，等于不能翻页；
      这里按页码请求，满 30 条才认为有下一页。
    * jar 的 categoryContent 一律 page+1（翻到最后一页还会显示"下一页"）；
      这里用满页判断。
    * jar 的搜索只认"搜索"分支，但因为 category/search 共用接口且参数不同，
      它其实永远拿不到搜索结果 —— 见第三节。
    * ext 可覆盖域名，填 https://xxx 即可。

七、说明
    * 纯标准库实现，不依赖任何三方包。
"""

import hashlib
import json
import random
import re
import ssl
import string
import time
import urllib.parse
import urllib.request

# ------------------------ 常量 ------------------------

API = "https://api.drama.9ddm.com"
PATH_TAGS = "/drama/home/shortVideoTags"
PATH_SEARCH = "/drama/home/search"
PATH_DETAIL = "/drama/home/shortVideoDetail"

TIMEOUT = 15
RETRY = 2
PAGE_SIZE = 30                                     # 服务端把 pageSize 钉死在 30，传大也没用
MAX_PAGE = 200                                     # 兜底页数上限，防止异常情况下无限翻页

DEVICE_MODEL = "M2012K10C"
DEVICE_BRAND = "Redmi"

UA = "okhttp/5.1.0"

# jar 里 init() 写死的设备参数（version_code/version_name 等）
BASE_QUERY = [
    ("version_code", "1600"),
    ("version_name", "1.6.0"),
    ("device_name", DEVICE_MODEL),
    ("device_type", "phone"),
    ("is_first_day", "true"),
    ("is_first_24h", "true"),
    ("app_launch_way", "icon"),
    ("default_homepage", "homepage_interaction"),
    ("device_owning_firm", DEVICE_BRAND),
    ("font_scale", "default"),
    ("os_type", "1"),
]

# 分类页的筛选项（value 的 v 直接当 body 字段值，空串表示不筛）
FILTER_DEFS = [
    ("audience", "受众", [("全部", ""), ("男频", "男频"), ("女频", "女频")]),
    ("order", "排序", [("最新", "最新"), ("最热", "最热"),
                       ("最多收藏", "最多收藏"), ("高分", "高分")]),
    ("episodeCount", "集数", [("全部", ""), ("1-30集", "1-30集"),
                             ("30集以上", "30集以上"),
                             ("60集以上", "60集以上"),
                             ("90集以上", "90集以上")]),
]

PLAY_HEADER = {
    "User-Agent": "okhttp/5.1.0",
    "Referer": "https://h5.drama.9ddm.com/",
}

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")

_SSL = ssl._create_unverified_context()


# ------------------------ 工具 ------------------------

def _s(value):
    """接口里大量字段是数字/None，统一转字符串（None → ""）"""
    if value is None:
        return ""
    return str(value)


def _strip(text):
    """去掉可能出现的富文本标签 / 多余空白"""
    return SPACE_RE.sub(" ", TAG_RE.sub("", _s(text))).strip()


def _clean_text(text):
    """简介：接口给的是带首尾引号、内含排版换行的字符串，压成一行
    换行两侧都是英文/数字时才补空格，中文直接连起来（否则会出现"大儿子 许春生"这种断句）"""
    body = _s(text).strip()
    if len(body) >= 2 and body[0] in "\"'" and body[-1] == body[0]:
        body = body[1:-1]
    body = body.replace("\\n", "\n").replace("\r", "\n")

    lines = [x.strip() for x in body.split("\n")]
    out = ""
    for line in lines:
        if not line:
            continue
        if out and (out[-1].isascii() and out[-1].isalnum()) \
                and (line[0].isascii() and line[0].isalnum()):
            out += " "
        out += line
    return SPACE_RE.sub(" ", out).strip()


def _first(item, keys):
    for key in keys:
        value = _s(item.get(key)).strip()
        if value:
            return value
    return ""


def _new_client_id():
    """jar init()：10 位随机大小写字母+数字 → md5，作为 clientInfo"""
    chars = string.ascii_letters + string.digits
    raw = "".join(random.choice(chars) for _ in range(10))
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _parse_page(pg):
    try:
        page = int(_s(pg) or 1)
    except Exception:
        page = 1
    if page < 1:
        page = 1
    if page > MAX_PAGE:
        page = MAX_PAGE
    return page


def _parse_extend(extend):
    """extend 可能是 dict / JSON 串 / "k=v&k2=v2"，统一成 dict"""
    if isinstance(extend, dict):
        return {(_s(k)): _s(v) for k, v in extend.items()}
    text = _s(extend).strip()
    if not text:
        return {}
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return {(_s(k)): _s(v) for k, v in data.items()}
        except Exception:
            pass
    out = {}
    for pair in text.replace("&amp;", "&").split("&"):
        if "=" in pair:
            key, _, value = pair.partition("=")
            out[key.strip()] = urllib.parse.unquote(value.strip())
    return out


# ------------------------ HTTP ------------------------

class _Client(object):
    """负责拼公共 query、发请求、解析 JSON"""

    def __init__(self, api):
        self.api = api.rstrip("/")
        self.client_id = _new_client_id()

    def _url(self, path, extra=None):
        query = list(BASE_QUERY)
        query.append(("clientInfo", self.client_id))
        for key, value in (extra or []):
            query.append((key, value))
        return self.api + path + "?" + urllib.parse.urlencode(query, safe="")

    def request(self, path, body=None, extra=None, tag=""):
        """body 为 None 走 GET，否则 POST JSON（jar 里 l()/f() 两个方法）"""
        url = self._url(path, extra)
        headers = {"User-Agent": UA}
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"

        last = None
        for _ in range(RETRY):
            try:
                req = urllib.request.Request(url, data=data, headers=headers,
                                             method="POST" if data is not None else "GET")
                with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
                    text = resp.read().decode("utf-8", "ignore")
                result = json.loads(text)
                if not isinstance(result, dict):
                    return {}
                code = _s(result.get("code")).strip()
                if code and code != "200":
                    # 常见：code=500 服务器内部错误（oneId 不存在 / 参数越界）
                    print("[ShortWeiguan] {0}接口返回 code={1} msg={2}".format(
                        tag, code, _s(result.get("msg"))))
                    return {}
                return result
            except Exception as e:                  # 网络抖动重试一次
                last = e
                time.sleep(0.4)
        print("[ShortWeiguan] {0}请求失败({1}): {2}".format(tag, path, last))
        return {}


# ------------------------ 爬虫 ------------------------

class Spider(object):

    def __init__(self):
        self.api = API
        self.client = _Client(self.api)
        self._home = []                             # 首页缓存，供 homeVideoContent 复用
        self._tags = []                             # 标签列表缓存

    def getName(self):
        return "ShortWeiguan"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        text = _s(extend).strip()
        if text.startswith("http"):
            self.api = text.rstrip("/")
        elif text.startswith("{"):
            try:
                conf = json.loads(text)
                if isinstance(conf, dict) and _s(conf.get("api")).startswith("http"):
                    self.api = _s(conf.get("api")).rstrip("/")
            except Exception:
                pass
        self.client = _Client(self.api)
        print("[ShortWeiguan] 初始化完成 api={0} clientInfo={1}".format(
            self.api, self.client.client_id))

    # ------------------------ 列表项 ------------------------

    @staticmethod
    def _vod(item):
        """jar 的 b()：oneId / title / horzPoster / episodeCount
        这里封面优先竖版（短剧在 TVBox 里都是竖图位）"""
        vid = _first(item, ("oneId", "id"))
        if not vid:
            return None
        count = _s(item.get("episodeCount")).strip()
        vod = {
            "vod_id": vid,
            "vod_name": _strip(item.get("title")),
            "vod_pic": _first(item, ("vertPoster", "horzPoster", "vertMidPoster")),
            "vod_remarks": "{0}集".format(count) if count.isdigit() else _strip(
                item.get("upperLeftCornerLabel")),
        }
        tags = item.get("shortPlayTag")
        if isinstance(tags, list) and tags:
            vod["vod_class"] = "/".join([_s(x).strip() for x in tags if _s(x).strip()])
        return vod

    def _vods(self, items):
        out = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            vod = self._vod(item)
            if vod:
                out.append(vod)
        return out

    # ------------------------ 请求封装 ------------------------

    def _list(self, subject="", keyword="", page=1, audience="", order="",
              episode_count="", tag=""):
        """列表/搜索共用的 body（jar 的 categoryContent / searchContent）"""
        body = {
            "audience": audience or "",
            "order": order or "",
            "page": page,
            "pageSize": PAGE_SIZE,
            "searchWord": keyword or "",
            "subject": subject or "",
        }
        if episode_count:
            body["episodeCount"] = episode_count
        data = self.client.request(PATH_SEARCH, body=body, tag=tag)
        items = data.get("data")
        return items if isinstance(items, list) else []

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter_=True):
        data = self.client.request(PATH_TAGS, tag="标签")
        tags = [_s(x).strip() for x in (data.get("tags") or []) if _s(x).strip()]
        self._tags = tags

        classes = [{"type_id": "0", "type_name": "推荐"}]
        for name in tags:
            classes.append({"type_id": name, "type_name": name})

        filters = {}
        if filter_:
            block = []
            for key, name, values in FILTER_DEFS:
                block.append({
                    "key": key,
                    "name": name,
                    "value": [{"n": label, "v": value} for label, value in values],
                })
            for cls in classes:
                filters[cls["type_id"]] = block

        self._home = self._vods(self._list(tag="首页"))
        return {"class": classes, "filters": filters, "list": self._home}

    def homeVideoContent(self):
        if not self._home:
            self.homeContent(True)
        return {"list": self._home}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        tid = _s(tid).strip() or "0"
        page = _parse_page(pg)
        extra = _parse_extend(extend)

        # type_id "0" 是推荐（subject 空），其余直接当标签名
        subject = "" if tid == "0" else tid
        vods = self._vods(self._list(
            subject=subject,
            page=page,
            audience=extra.get("audience", ""),
            order=extra.get("order", ""),
            episode_count=extra.get("episodeCount", ""),
            tag="分类[{0}] ".format(tid),
        ))

        # 接口不返回总数，满页才认为还有下一页
        pagecount = page + 1 if len(vods) >= PAGE_SIZE else page

        return {
            "list": vods,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": len(vods),
        }

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = _s(ids[0]).strip() if ids else ""
        else:
            vid = _s(ids).strip()
        if not vid:
            return {"list": []}

        data = self.client.request(
            PATH_DETAIL,
            extra=[("oneId", vid), ("page", "1"), ("pageSize", "1000"),
                   ("userId", "0"), ("queryAll", "true")],
            tag="详情[{0}] ".format(vid))

        episodes = data.get("data")
        if not isinstance(episodes, list):
            episodes = []

        title = _strip(data.get("title")) or vid
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": _first(data, ("vertPoster", "vertBackPoster", "vertMidPoster")),
            "vod_content": _clean_text(data.get("description")),
        }

        total = _s(data.get("totalEpisodeCount")).strip()
        if not total:
            total = _s(len(episodes))
        # 服务端偶尔少给几集（如 total=72 实际只有 71 集），以实际能播的集数为准
        actual = len(episodes)
        if actual:
            vod["vod_remarks"] = "全{0}集".format(actual)
        elif total.isdigit() and int(total) > 0:
            vod["vod_remarks"] = "全{0}集".format(total)

        year = _s(data.get("publishedYear")).strip()
        if not year:
            year = _s(data.get("publishDate")).strip()[:4]
        if year.isdigit():
            vod["vod_year"] = year

        tags = data.get("shortPlayTag")
        if isinstance(tags, list) and tags:
            vod["vod_class"] = "/".join([_s(x).strip() for x in tags if _s(x).strip()])

        cp_name = _strip(data.get("cpName"))
        if cp_name:
            # 短剧没有演员表，把出品方放在"演员"位方便在详情页看到
            vod["vod_actor"] = cp_name

        # ---- 分集：三档清晰度做成三条线路 ----
        #
        # 每集带 videoClarityList[{name,url}]（1080P/720P/480P）。
        # 线路名取"全剧出现过的清晰度并按清晰度排序"，每集按名字对齐；
        # 某一集缺某档时用该集最高清补位，避免出现空 URL 的集。
        names = []
        for ep in episodes:
            for item in (ep.get("videoClarityList") or []):
                name = _s(item.get("name")).strip()
                if name and name not in names:
                    names.append(name)
        names.sort(key=lambda x: _resolution(x), reverse=True)

        if names:
            lines = []
            for name in names:
                cells = []
                for ep in episodes:
                    clarity = ep.get("videoClarityList") or []
                    url = ""
                    for item in clarity:
                        if _s(item.get("name")).strip() == name:
                            url = _s(item.get("url")).strip()
                            break
                    if not url and clarity:
                        url = _s(clarity[0].get("url")).strip()
                    if not url:
                        continue
                    order = _s(ep.get("playOrder")).strip()
                    if not order.isdigit():
                        order = _s(len(cells) + 1)
                    order = str(int(order))
                    cells.append("第{0}集${1}".format(order, url))
                if cells:
                    lines.append((name, cells))

            if lines:
                vod["vod_play_from"] = "$$$".join([x[0] for x in lines])
                vod["vod_play_url"] = "$$$".join(["#".join(x[1]) for x in lines])

        return {"list": [vod]}

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        keyword = _s(key).strip()
        if not keyword:
            return {"list": []}

        page = _parse_page(pg)
        # 关键：搜索时 audience / order 必须为空串，否则服务端走推荐流、丢掉关键词
        vods = self._vods(self._list(keyword=keyword, page=page,
                                     tag="搜索[{0}] ".format(keyword)))

        pagecount = page + 1 if len(vods) >= PAGE_SIZE else page

        return {
            "list": vods,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": len(vods),
        }

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vip_flags=None):
        url = _s(pid).strip()
        if not url:
            return {"parse": 0, "url": "", "header": ""}
        # 详情里已是 CDN 上的 mp4 直链（带 timestamp+sign，无鉴权），parse=0 直接播
        return {"parse": 0, "url": url, "header": PLAY_HEADER}


def _resolution(name):
    """把 "1080P" 之类的清晰度名转成可排序的数字，认不出就当 0"""
    match = re.search(r"(\d+)", _s(name))
    return int(match.group(1)) if match else 0


if __name__ == "__main__":
    import sys

    sp = Spider()
    action = sys.argv[1] if len(sys.argv) > 1 else "home"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    sp.init(arg if action == "ext" else "")

    out = None
    if action == "home":
        out = sp.homeContent(True)
    elif action == "cate":
        out = sp.categoryContent(arg or "0", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "总裁", False)
    elif action == "detail":
        out = sp.detailContent([arg or "110000073941363388"])
    elif action == "play":
        out = sp.playerContent("", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
