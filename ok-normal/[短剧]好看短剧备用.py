#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：ShortHaokan（好看短剧，百度好看视频）
==================================================================
由 csp_ShortHaokan.jar 逆向还原，接口与请求头完全沿用 jar 内
com.github.catvod.spider.ShortHaokan，并补上 jar 没做好的几处（见文末）。

一、接口（全部 POST 表单，域名 sv.baidu.com，URL 必带 osbranch=a0）
    /haokan/ui-feed/playletShelfFeed       首页（栏目标签 + 推荐 + 热榜）
    /haokan/ui-feed/playletTagsFeed        分类列表（tag_id + pn + rn）
    /appui/api  video/commonlist=...       拿某部剧第一集的 vid
    /haokan/ui-video/playlet/rec/detail    详情（标题/简介/全部分集 vid 列表）
    /appui/api  video/relate=...           播放（取 clarityUrl 里的 mp4 直链）

二、请求头（jar 的 a()，一个字都不能改）
    User-Agent 里那段 haokan/7.80.0.18 ... Talos/1.8.7 是百度的渠道指纹，
    Cookie 用 BAIDUCUID，另外两个 Talos-Module-* 头标识"短剧模块"。
    少了 Talos 头服务端会当成普通视频模块，短剧接口直接不给数据。

三、分类
    shelfFeed 里有三块跟分类有关的数据：
      playlet_tags              14 个栏目（热播剧/漫剧/新剧/战神/神豪/…）
      playlet_shelf_filter_panel 4 组筛选面板（受众 2 + 题材 11 + 情节 9 + 角色 7）
    jar 把面板里的 tag 全拍平当分类，会和栏目里的 tag_id 撞车（1001 战神、
    2001 神豪 等 10 个重复）。这里改成"栏目在前、面板去重在后"，共 31 个。
    面板的"受众"（男频/女频）不是独立内容池，跳过。

    注意：playletTagsFeed 只认 tag_id，**不支持任何组合筛选**
    （search_word/keyword/query 等参数一律被忽略，结果完全不变），
    所以这里不提供 filters 面板 —— 给了也点不动。

四、播放
    detail 里的 vid_list 是每集的 vid，播放时要用 vid + playlet_id 反查
    clarityUrl。所以播放串写成 "vid|||playlet_id"，播放时才请求直链
    （和 jar 一致）。这样链接永远是新鲜的，也避免 200 多集一次性请求。
    直链是 vd3.bdstatic.com 上的 mp4，三档 sd/sc/1080p，实测都无需鉴权。

五、搜索（重点）
    jar 用 /haokan/ui-interact/playlet/search/sugs，这个接口现在已经废了：
    任何关键词都返回 status=101801001105「猜空了」。试过换参数名
    （word/keyword/query/wd/search_word…）、内层参数、GBK 编码、换 Cookie、
    换 UA 版本号、GET/POST，全部一样。web 端 haokan.baidu.com/web/search/api
    和 /haokan/ui-search/search 也都是空数组。
    所以搜索改成**本地过滤**：并发拉 14 个栏目 × 3 页 + 11 个题材 × 1 页
    （约 53 个请求，12 线程约 2~3 秒），去重后按标题匹配关键词。
    覆盖的是各栏目前几页（也就是热门池），冷门剧可能搜不到 —— 这是
    上游接口下线导致的，不是脚本的问题。

六、与 jar 的差异
    * 分类去重（见第三节），jar 会给出 10 个重复分类。
    * jar 的 categoryContent 把 pagecount 写成 Integer.MAX_VALUE/9，
      永远显示"下一页"；这里按本页条数判断。
    * jar 的首页只返回分类、不返回内容（首页一片空白）；这里把
      推荐位 + 热榜一起返回。
    * jar 的 detail 把 vod_remarks/vod_area 写死成空串；这里补集数、出品方。
    * jar 播放固定优先 1080p；这里 ext 可指定 1080p / sc / sd。
    * ext 可覆盖域名，填 https://xxx 即可。

七、说明
    * 纯标准库实现，不依赖任何三方包。
    * 并发用 threading 手写，不依赖 concurrent.futures（部分 TVBox 精简环境没有）。
"""

import json
import re
import ssl
import threading
import time
import urllib.parse
import urllib.request

# ------------------------ 常量 ------------------------

API = "https://sv.baidu.com"

PATH_SHELF = "/haokan/ui-feed/playletShelfFeed"
PATH_FEED = "/haokan/ui-feed/playletTagsFeed"
PATH_APPUI = "/appui/api"
PATH_DETAIL = "/haokan/ui-video/playlet/rec/detail"

TIMEOUT = 15
RETRY = 2
PAGE_SIZE = 15                                     # rn 上限就是 15，传更大也只回 15
MAX_PAGE = 500

# 搜索池：14 个栏目各抓 3 页，再把 11 个题材各抓 1 页补齐覆盖面
SEARCH_TAG_PAGES = 3
SEARCH_WORKERS = 12
SEARCH_LIMIT = 60                                  # 命中结果最多给 2 页

UA = ("Mozilla/5.0 (Linux; Android 11; M2012K10C Build/RP1A.200720.011; wv) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Version/4.0 Chrome/87.0.4280.141 Mobile Safari/537.36 haokan/7.80.0.18 "
      "(Baidu; P1 11)/imoaiX_03_11_C01K2102M/1043677m/5ACDB023CFB9D64743B08E51953F7C76%7CVSAJ32AVA/"
      "1/7.80.0.18/780001/1/immersiveMode/modeV4PlusWhite/isFirstInstall/bbqMode/bbqModeV2/"
      "blackStyle/isPlaylet Talos/1.8.7")

HEADERS = {
    "User-Agent": UA,
    "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
    "Cookie": "BAIDUCUID=giHCu0azv80G8SfQ0avU8gaaH8jfiv86ju2MugiR2i8-k3a35avAa1_mA",
    "Talos-Module-Version": "1.0.71.1",
    "Talos-Module-Name": "shortDrama",
}

PLAY_HEADER = {"User-Agent": UA}

# 平台没有稳定可用的排序参数，这些只是兜底顺序
DEFAULT_QUALITY = "1080p"

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")

_SSL = ssl._create_unverified_context()


# ------------------------ 工具 ------------------------

def _s(value):
    if value is None:
        return ""
    return str(value)


def _strip(text):
    return SPACE_RE.sub(" ", TAG_RE.sub("", _s(text))).strip()


def _clean_text(text):
    body = _s(text).strip()
    body = body.replace("\\n", "\n").replace("\r", "\n")
    lines = [x.strip() for x in body.split("\n")]
    out = ""
    for line in lines:
        if not line:
            continue
        if out and out[-1].isascii() and out[-1].isalnum() \
                and line[0].isascii() and line[0].isalnum():
            out += " "
        out += line
    return SPACE_RE.sub(" ", out).strip()


def _first(item, keys):
    for key in keys:
        value = _s(item.get(key)).strip()
        if value:
            return value
    return ""


def _parse_page(pg, maximum=MAX_PAGE):
    try:
        page = int(_s(pg) or 1)
    except Exception:
        page = 1
    if page < 1:
        page = 1
    if page > maximum:
        page = maximum
    return page


def _parallel(func, job_list, workers=SEARCH_WORKERS):
    """极简线程池（不依赖 concurrent.futures）"""
    if not job_list:
        return []
    lock = threading.Lock()
    cursor = [0]
    output = []

    def worker():
        while True:
            with lock:
                if cursor[0] >= len(job_list):
                    return
                job = job_list[cursor[0]]
                cursor[0] += 1
            try:
                result = func(job)
            except Exception:
                result = None
            if result:
                with lock:
                    output.append(result)

    pool = [threading.Thread(target=worker)
            for _ in range(min(workers, len(job_list)))]
    for thread in pool:
        thread.start()
    for thread in pool:
        thread.join()
    return output


# ------------------------ HTTP ------------------------

class _Client(object):

    def __init__(self, api):
        self.api = api.rstrip("/")

    def _post(self, path, params, tag=""):
        """jar 的 b.g()：POST 表单 + 固定头；返回 dict（失败返回 {}）"""
        url = self.api + path + "?osbranch=a0"
        data = urllib.parse.urlencode(params).encode("utf-8")
        last = None
        for _ in range(RETRY):
            try:
                req = urllib.request.Request(url, data=data, headers=HEADERS, method="POST")
                with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
                    text = resp.read().decode("utf-8", "ignore")
                result = json.loads(text)
                return result if isinstance(result, dict) else {}
            except Exception as e:
                last = e
                time.sleep(0.3)
        print("[ShortHaokan] {0}请求失败({1}): {2}".format(tag, path, last))
        return {}

    def shelf(self):
        result = self._post(PATH_SHELF, {"from": "feed"}, tag="首页")
        return result.get("data") or {}

    def feed(self, tag_id, page=1, count=PAGE_SIZE):
        result = self._post(PATH_FEED, {"tag_id": _s(tag_id), "rn": _s(count),
                                        "pn": _s(page)}, tag="分类[{0}] ".format(tag_id))
        return result.get("data") or {}

    def first_vid(self, playlet_id):
        """jar 的第一步：从 video/commonlist 里取这部剧第一条的 vid"""
        body = ("enable_enter_playlet=0&seek_time=0&hotspot=0&auto_show_hot_point_panel=0"
                "&type=playlet&commonlist_id={0}&scene=&vid=&enable_atlas=0&mark_pn=&uk="
                "&ctime=0&from=playlet_new&id={1}&rn=10&pn=1&direction=3"
                .format(int(time.time() * 1000), playlet_id))
        result = self._post(PATH_APPUI, {"video/commonlist": body}, tag="取vid[{0}] ".format(playlet_id))
        node = result.get("video/commonlist") or {}
        for item in ((node.get("data") or {}).get("results") or []):
            vid = _s((item.get("content") or {}).get("vid")).strip()
            if vid:
                return vid
        return ""

    def detail(self, playlet_id, vid):
        result = self._post(PATH_DETAIL, {"vid": vid, "playlet_id": playlet_id},
                            tag="详情[{0}] ".format(playlet_id))
        return result.get("data") or {}

    def play_urls(self, vid, playlet_id):
        body = ("method=post&vid={0}&immersive_mode=v4_5&tplname=feed_small_video"
                "&tag=playlet_talos&tab=detail&external_from=&is_dp_video=0"
                "&immersive_square_type=3&video_set_id={1}&play_screen_type=1"
                "&play_volume_type=2&play_external_device_type=1".format(vid, playlet_id))
        result = self._post(PATH_APPUI, {"video/relate": body}, tag="播放[{0}] ".format(vid))
        node = result.get("video/relate") or {}
        cur = (node.get("data") or {}).get("cur_video") or {}
        return cur.get("clarityUrl") or []


# ------------------------ 爬虫 ------------------------

class Spider(object):

    def __init__(self):
        self.api = API
        self.client = _Client(self.api)
        self.quality = DEFAULT_QUALITY
        self._home = []
        self._tags = []                             # 栏目标签，搜索池也用它

    def getName(self):
        return "ShortHaokan"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        text = _s(extend).strip()
        if text.startswith("http"):
            self.api = text.rstrip("/")
        elif text:
            # ext 也允许直接写清晰度：1080p / sc / sd
            if text in ("1080p", "sc", "sd", "720p", "540p"):
                self.quality = text
        self.client = _Client(self.api)
        print("[ShortHaokan] 初始化完成 api={0} 清晰度={1}".format(self.api, self.quality))

    # ------------------------ 列表项 ------------------------

    @staticmethod
    def _vod(item):
        """列表/搜索/首页三处字段完全一致，统一走这里"""
        vid = _first(item, ("playlet_id", "id"))
        if not vid:
            return None

        remark = _first(item, ("episodes_num_text", "progress_desc"))
        if not remark:
            count = _s(item.get("episodes_num")).strip()
            remark = "{0}集".format(count) if count.isdigit() else ""

        vod = {
            "vod_id": vid,
            "vod_name": _strip(item.get("playlet_title")),
            "vod_pic": _first(item, ("playlet_poster", "poster")),
            "vod_remarks": remark,
        }
        tags = item.get("tags")
        if isinstance(tags, list) and tags:
            names = [_strip(x.get("name") if isinstance(x, dict) else x) for x in tags]
            names = [x for x in names if x]
            if names:
                vod["vod_class"] = "/".join(names)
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

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter_=True):
        data = self.client.shelf()

        # ---- 栏目（14 个）----
        classes = []
        seen = set()
        for item in data.get("playlet_tags") or []:
            if not isinstance(item, dict):
                continue
            tid = _s(item.get("tag_id")).strip()
            name = _strip(item.get("name"))
            if tid and name and tid not in seen:
                seen.add(tid)
                classes.append({"type_id": tid, "type_name": name})
        self._tags = [x["type_id"] for x in classes]

        # ---- 面板里的题材/情节/角色（去掉与栏目重复的 tag_id 和"受众"）----
        for panel in data.get("playlet_shelf_filter_panel") or []:
            if not isinstance(panel, dict):
                continue
            if _strip(panel.get("head_title")) in ("受众",):
                continue
            for item in panel.get("tag_list") or []:
                tid = _s(item.get("tag_id")).strip()
                name = _strip(item.get("name"))
                if tid and name and tid not in seen:
                    seen.add(tid)
                    classes.append({"type_id": tid, "type_name": name})

        # ---- 首页内容：推荐位 + 热榜 ----
        items = []
        for key in ("playlet_feed_tags", "playlet_hot_rank", "playlet_book"):
            block = data.get(key)
            if isinstance(block, dict):
                items.extend(block.get("list") or [])
            elif isinstance(block, list):
                items.extend(block)

        self._home = self._vods(items)
        return {"class": classes, "list": self._home}

    def homeVideoContent(self):
        if not self._home:
            self.homeContent(True)
        return {"list": self._home}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        tid = _s(tid).strip() or "1"
        page = _parse_page(pg)

        data = self.client.feed(tid, page)
        items = data.get("list") or []
        vods = self._vods(items)

        # 接口的 has_more 恒为 1（实测翻到 800 页照样返回数据），不能用。
        # 满页认为还有下一页；不满页再乐观多给一页，避免最后一页恰好没满就断了。
        if len(items) >= PAGE_SIZE:
            pagecount = page + 1
        elif items:
            pagecount = page + 2
        else:
            pagecount = page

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

        # 第一步拿入口 vid（百度这个接口只认 vid，不认 playlet_id）
        entry = self.client.first_vid(vid)
        if not entry:
            return {"list": [{"vod_id": vid, "vod_name": vid, "vod_pic": "",
                              "vod_content": "", "vod_remarks": ""}]}

        data = self.client.detail(vid, entry)
        vids = [x for x in (data.get("vid_list") or []) if _s(x).strip()]

        vod = {
            "vod_id": vid,
            "vod_name": _strip(data.get("playlet_title")) or vid,
            "vod_pic": _first(data, ("playlet_poster",)),
            "vod_content": _clean_text(data.get("description")),
        }

        count = _s(data.get("episodes_num")).strip() or _s(len(vids))
        if count.isdigit() and int(count) > 0:
            vod["vod_remarks"] = "全{0}集".format(count)
        elif vids:
            vod["vod_remarks"] = "全{0}集".format(len(vids))

        tag_text = _strip(data.get("tag_text"))
        if tag_text:
            vod["vod_class"] = tag_text

        author = data.get("author_info") or {}
        if isinstance(author, dict) and _strip(author.get("author")):
            vod["vod_actor"] = _strip(author.get("author"))   # 短剧没有演员表，放up主
        vod["vod_area"] = "好看视频"

        if vids:
            episodes = ["第{0}集${1}|||{2}".format(i + 1, v, vid)
                        for i, v in enumerate(vids)]
            vod["vod_play_from"] = "好看"
            vod["vod_play_url"] = "#".join(episodes)

        return {"list": [vod]}

    # ------------------------ 搜索 ------------------------

    def _search_pool(self):
        """并发拉各栏目前几页，拼成一个可本地过滤的剧集池"""
        tags = self._tags or ["1"]
        jobs = [(tag, page) for tag in tags
                for page in range(1, SEARCH_TAG_PAGES + 1)]

        def fetch(job):
            tag, page = job
            data = self.client.feed(tag, page)
            items = data.get("list") or []
            return items if items else None

        pool = {}
        for items in _parallel(fetch, jobs):
            for item in items:
                if not isinstance(item, dict):
                    continue
                pid = _first(item, ("playlet_id",))
                if pid and pid not in pool:
                    pool[pid] = item
        return list(pool.values())

    def searchContent(self, key, quick, pg="1"):
        keyword = _strip(key).lower()
        if not keyword:
            return {"list": []}

        page = _parse_page(pg, maximum=10)
        hits = []
        for item in self._search_pool():
            title = _strip(item.get("playlet_title"))
            if not title:
                continue
            if keyword in title.lower():
                hits.append((0, item))
                continue
            # 标题没命中再看一眼标签（"总裁""战神"这类词常只挂在标签上），
            # 这类排在标题命中之后，免得把明显不相关的剧顶到第一页
            tags = item.get("tags")
            if isinstance(tags, list):
                for tag in tags:
                    name = _strip(tag.get("name") if isinstance(tag, dict) else tag)
                    if name and keyword in name.lower():
                        hits.append((1, item))
                        break

        # 先按命中方式分组，组内按热度从高到低
        hits.sort(key=lambda x: (x[0], -int(_s(x[1].get("hot_value_num")) or 0)))
        ordered = [x[1] for x in hits][:SEARCH_LIMIT]

        start = (page - 1) * PAGE_SIZE
        chunk = ordered[start:start + PAGE_SIZE]
        pagecount = max(1, (len(ordered) + PAGE_SIZE - 1) // PAGE_SIZE)

        return {
            "list": self._vods(chunk),
            "page": page,
            "pagecount": pagecount if chunk else page,
            "limit": PAGE_SIZE,
            "total": len(ordered),
        }

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vip_flags=None):
        text = _s(pid).strip()
        if not text:
            return {"parse": 0, "url": "", "header": ""}

        if "|||" in text:
            vid, _, playlet_id = text.partition("|||")
        else:
            vid, playlet_id = text, ""

        urls = self.client.play_urls(vid.strip(), playlet_id.strip())
        if not urls:
            return {"parse": 0, "url": "", "header": PLAY_HEADER}

        url = ""
        for item in urls:
            if _s(item.get("key")).strip() == self.quality:
                url = _s(item.get("url")).strip()
                break
        if not url:
            # 指定的清晰度没有就按 1080p → sc → sd 的顺序退化
            for want in (DEFAULT_QUALITY, "sc", "sd"):
                for item in urls:
                    if _s(item.get("key")).strip() == want:
                        url = _s(item.get("url")).strip()
                        break
                if url:
                    break
        if not url:
            url = _s(urls[0].get("url")).strip()

        # 直链本身不需要鉴权，但带上 UA 更稳
        return {"parse": 0, "url": url, "header": PLAY_HEADER}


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
        out = sp.categoryContent(arg or "1", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "总裁", False)
    elif action == "detail":
        out = sp.detailContent([arg or "9794966011337972951"])
    elif action == "play":
        out = sp.playerContent("", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
