#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：ShortQimao（七猫短剧）
==================================================================
由 csp_ShortQimao.jar 逆向还原，接口与签名逻辑与 jar 内
com.github.catvod.spider.ShortQimao 完全一致。

一、接口（两个域名，分工不同）
    GET {store}/api/v1/playlet/index      首页/分类（store = api-store）
    GET {store}/api/v1/playlet/search     搜索
    GET {read}/player/api/v1/playlet/info 详情（read = api-read）
    GET https://neptune.qmplaylet.com/playlet-domain-android.json
                                          域名配置（data.bc=store, data.ks=read）

二、签名（两层，都是 md5，密钥 d3dGiJc651gSQ8w1）
    1) 参数签名  sign = md5( "k1=v1k2=v2..." + 密钥 )
       参数按 key 的字典序（TreeMap）拼接，中间没有任何分隔符，末尾直接跟密钥。
       注意是**原始值**参与签名，URL 里再单独做百分号编码。
    2) 请求头签名 sign = md5( 固定串 + 密钥 )
       固定串把 9 个业务头按字母序拼成 "k=v" 再带 qm-params，形如
       AUTHORIZATION=app-version=10001application-id=com.duoduo.readchannel=va-vivo_lf
       is-white=net-env=1platform=androidqm-params=xxxreg=
       所以只要 qm-params 变了，头签名必须跟着重算 —— 两者不能分开缓存。

三、qm-params（设备指纹，会被字符替换混淆）
    设备信息 dict → 紧凑 JSON → 标准 Base64 → 逐字符替换：
        + → P        / → X        = 和换行保持原样
        0-9 → "MUlErYWbdJ" 对应位
        A-Z → "9saI0oy_HGitgNA8Fk3hfRqC4p" 对应位
        a-z → "mBOuc6Kx5T-2zSZ1VvjQ7DwnLe" 对应位
    替换表是三位一体的（10/26/26），顺序不能动，否则服务端解不出来。

四、播放
    detail 里的 play_list[i].video_url 本身就是 CDN 上的 m3u8 直链，
    所以 playerContent 直接返回 parse=0，不需要嗅探或解析器。
    （实测切片与 AES-128 密钥都无鉴权，可直接拉取）

五、说明
    * 纯标准库实现，不依赖任何三方包。
    * 分页是**游标式**：分类接口用 next_id（从 1 开始，实际就是页码），
      返回体里的 next_id 为空即表示到底了，这里用它来算 pagecount，
      比原 jar 无条件 page+1 更准确（jar 翻到底还会显示"下一页"）。
    * 搜索接口回 meta.total_pages，也拿来算 pagecount，支持翻页
      （原 jar 只请求第 1 页且把 pagecount 写死成 2）。
    * 原 jar 的 homeContent 只返回分类不给内容，首页一片空白；这里把
      同一次请求里的 list（65 条推荐）一起返回，首页直接有海报墙。
    * ext 可选，用来强制指定域名：填 "store域名,read域名"（逗号分隔），
      任一为空则回落到自动获取；不填则走 neptune 配置。
"""

import base64
import hashlib
import json
import re
import ssl
import time
import urllib.parse
import urllib.request

# ------------------------ 常量 ------------------------

STORE_API = "https://api-store.qmplaylet.com"     # jar 的 this.a
READ_API = "https://api-read.qmplaylet.com"       # jar 的 this.b
DOMAIN_API = "https://neptune.qmplaylet.com/playlet-domain-android.json"

SECRET = "d3dGiJc651gSQ8w1"                       # 两层签名共用的密钥
AUTH = "6bcc46919d10d06a"                         # 设备授权码 / sourceuid 同值

TIMEOUT = 15
RETRY = 2
PAGE_SIZE = 20

TAG_RE = re.compile(r"<[^>]+>")

# qm-params 的字符替换表（顺序敏感，不可调换）
SUB_DIGIT = "MUlErYWbdJ"
SUB_UPPER = "9saI0oy_HGitgNA8Fk3hfRqC4p"
SUB_LOWER = "mBOuc6Kx5T-2zSZ1VvjQ7DwnLe"

# 设备指纹，字段顺序即 jar 里 LinkedHashMap 的插入顺序（JSON 序列化按此顺序）
DEVICE = [
    ("static_score", "0.8"),
    ("uuid", "00000000-6f7c-e347-0000-000000000000"),
    ("device-id", "202504012213236fa2ed536aed584e0cc8a6a09fe2f2d4016cdc5bc74f2d5f"),
    ("mac", ""),
    ("sourceuid", "9494817a02a93435"),
    ("refresh-type", "0"),
    ("model", "M2012K10C"),
    ("wlb-imei", ""),
    ("AUTHORIZATION", AUTH),
    ("brand", "Redmi"),
    ("oaid", ""),
    ("oaid-no-cache", ""),
    ("sys-ver", "11"),
    ("trusted-id", ""),
    ("phone-level", "H"),
    ("imei", ""),
    ("wlb-uid", AUTH),
    ("session-id", ""),                            # 每次请求填当前毫秒
]

# 固定的业务请求头（除了 qm-params / sign 都是常量，顺序按字母序参与头签名）
BASE_HEADERS = {
    "authorization": "",
    "reg": "",
    "is-white": "",
    "user-agent": "webviewversion/0",
    "net-env": "1",
    "channel": "va-vivo_lf",
    "platform": "android",
    "application-id": "com.duoduo.read",
    "app-version": "10001",
    "no-permiss": "3",
}

# 头签名的固定串（9 个头按字母序拼好，qm-params 用 %s 占位，末尾留 reg=）
HEAD_SIGN_TMPL = ("AUTHORIZATION=app-version=10001application-id=com.duoduo.read"
                  "channel=va-vivo_lfis-white=net-env=1platform=android"
                  "qm-params={0}reg=")

PLAY_HEADER = {
    "User-Agent": "webviewversion/0",
    "Referer": "Dalvik/2.1.0 (Linux; U; Android 11; M2012K10C Build/RP1A.200720.011)",
}

_SSL = ssl._create_unverified_context()


# ------------------------ 签名 ------------------------

def _md5(text):
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _subst(text):
    """qm-params 的字符替换（与 jar 里那段 switch 逐分支对应）"""
    out = []
    for ch in text:
        if ch == "+":
            out.append("P")
        elif ch == "/":
            out.append("X")
        elif "0" <= ch <= "9":
            out.append(SUB_DIGIT[ord(ch) - 48])
        elif "A" <= ch <= "Z":
            out.append(SUB_UPPER[ord(ch) - 65])
        elif "a" <= ch <= "z":
            out.append(SUB_LOWER[ord(ch) - 97])
        else:
            out.append(ch)                          # '=' 等原样保留
    return "".join(out)


def _qm_params():
    """设备信息 → 紧凑 JSON → Base64 → 字符混淆"""
    device = dict(DEVICE)
    device["session-id"] = str(int(time.time() * 1000))
    raw = json.dumps(device, ensure_ascii=False, separators=(",", ":"))
    return _subst(base64.b64encode(raw.encode("utf-8")).decode("ascii"))


def _headers():
    """生成带 qm-params 与头签名的请求头（每次请求重新生成）"""
    qm = _qm_params()
    headers = dict(BASE_HEADERS)
    headers["qm-params"] = qm
    headers["sign"] = _md5(HEAD_SIGN_TMPL.format(qm) + SECRET)
    return headers


def _sign_params(params):
    """参数签名：key 字典序拼 "k=v"（无分隔符）+ 密钥，取 md5"""
    raw = "".join("{0}={1}".format(k, params[k]) for k in sorted(params))
    return _md5(raw + SECRET)


# ------------------------ HTTP ------------------------

def _get(api, path, params, tag=""):
    """GET + 双层签名；返回解析后的 dict（失败返回 {}）"""
    query = dict(params)
    query["sign"] = _sign_params(query)

    # 签名用原始值，URL 里再单独编码（jar 是裸拼，okhttp 自己会编码，效果一致）
    url = api + path + "?" + "&".join(
        "{0}={1}".format(k, urllib.parse.quote(str(v), safe=""))
        for k, v in query.items())

    last = None
    for _ in range(RETRY):
        try:
            req = urllib.request.Request(url, headers=_headers())
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
                text = resp.read().decode("utf-8", "ignore")
            data = json.loads(text)
            if isinstance(data, dict) and data.get("errors"):
                # 例如 {"errors":{"code":"44010120","title":"验签失败"}}
                err = data["errors"]
                last = "接口报错: {0}".format(
                    err.get("title") or err.get("details") or err)
                print("[ShortQimao] {0}{1}".format(tag, last))
                return {}
            return data if isinstance(data, dict) else {}
        except Exception as e:                      # 网络抖动重试一次
            last = e
            time.sleep(0.4)
    print("[ShortQimao] {0}请求失败({1} {2}): {3}".format(tag, api, path, last))
    return {}


# ------------------------ 工具 ------------------------

def _s(value):
    """接口里大量字段是数字/None，统一转字符串（None → ""）"""
    if value is None:
        return ""
    return str(value)


def _strip(text):
    """标题里带 <font color=...> 高亮标签（搜索接口），去掉"""
    return TAG_RE.sub("", _s(text)).strip()


def _first(item, keys):
    for key in keys:
        value = _s(item.get(key)).strip()
        if value:
            return value
    return ""


# ------------------------ 爬虫 ------------------------

class Spider(object):

    def __init__(self):
        self.store = STORE_API
        self.read = READ_API
        self._home = []                             # 首页缓存，供 homeVideoContent 复用

    def getName(self):
        return "ShortQimao"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        # ext 可强制指定域名："store,read"，留空则走 neptune 配置
        text = (extend or "").replace("，", ",").strip()
        if text:
            parts = [x.strip().rstrip("/") for x in text.split(",")]
            if parts and parts[0].startswith("http"):
                self.store = parts[0]
            if len(parts) > 1 and parts[1].startswith("http"):
                self.read = parts[1]
        self._refresh_domain()
        print("[ShortQimao] 初始化完成 store={0} read={1}".format(self.store, self.read))

    def _refresh_domain(self):
        """jar init()：拉一次域名配置，bc=store、ks=read，失败就保留默认域名"""
        try:
            req = urllib.request.Request(DOMAIN_API, headers={"User-Agent": "okhttp/4.10.0"})
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
                data = json.loads(resp.read().decode("utf-8", "ignore")).get("data") or {}
            store = _s(data.get("bc")).rstrip("/")
            read = _s(data.get("ks")).rstrip("/")
            if store.startswith("http"):
                self.store = store
            if read.startswith("http"):
                self.read = read
        except Exception as e:
            print("[ShortQimao] 域名配置获取失败，使用默认域名: {0}".format(e))

    # ------------------------ 列表项 ------------------------

    @staticmethod
    def _vod(item):
        """jar b()：playlet_id 优先，搜索接口只有 id；封面/集数各有多个候选字段"""
        vid = _s(item.get("playlet_id")) or _s(item.get("id"))
        if not vid:
            return None
        remark = _first(item, ("total_episode_num", "total_num", "sub_title"))
        # 集数字段有时是纯数字（33），有时自带"集"（100集），纯数字补个"集"好看点
        if remark.isdigit():
            remark += "集"
        return {
            "vod_id": vid,
            "vod_name": _strip(item.get("title")),
            "vod_pic": _first(item, ("image_link", "image", "cover",
                                     "vertical_cover", "playlet_cover")),
            "vod_remarks": remark,
        }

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
        data = _get(self.store, "/api/v1/playlet/index",
                    {"tag_id": "0", "playlet_privacy": "1", "operation": "1"},
                    tag="首页").get("data") or {}

        classes = []
        for item in data.get("tag_items") or []:
            if not isinstance(item, dict):
                continue
            tid = _s(item.get("tag_id")).strip()
            if tid:
                classes.append({"type_id": tid,
                                "type_name": _s(item.get("tag_name")).strip()})

        self._home = self._vods(data.get("list"))
        return {"class": classes, "list": self._home}

    def homeVideoContent(self):
        if not self._home:
            self.homeContent(True)
        return {"list": self._home}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        tid = _s(tid) or "0"
        try:
            page = int(_s(pg) or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        # jar：tag_id=0 走 playlet_privacy=0，其余走 1
        data = _get(self.store, "/api/v1/playlet/index", {
            "tag_id": tid,
            "next_id": str(page),
            "playlet_privacy": "0" if tid == "0" else "1",
        }, tag="分类[{0}] ".format(tid)).get("data") or {}

        vods = self._vods(data.get("list"))
        next_id = _s(data.get("next_id")).strip()
        # 游标为空 = 到底了；有游标才认为还有下一页（比 jar 的 page+1 准确）
        pagecount = page + 1 if (vods and next_id) else page

        return {
            "list": vods,
            "page": page,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": len(vods),
        }

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        vid = _s(ids[0] if isinstance(ids, (list, tuple)) and ids else ids).strip()
        if not vid:
            return {"list": []}

        data = _get(self.read, "/player/api/v1/playlet/info",
                    {"playlet_id": vid}, tag="详情[{0}] ".format(vid)).get("data")

        # jar：data 为空时退回一个只有 id 的空条目，避免 TVBox 报错
        if not isinstance(data, dict) or not data:
            return {"list": [{"vod_id": vid, "vod_name": vid,
                              "vod_pic": "", "vod_remarks": ""}]}

        vod = {
            "vod_id": vid,
            "vod_name": _strip(data.get("title")) or vid,
            "vod_pic": _first(data, ("image_link", "image", "cover")),
            "vod_content": _s(data.get("intro")).strip(),
        }

        # 集数备注：is_over=1 表示完结
        total = _s(data.get("total_episode_num")).strip()
        if total:
            vod["vod_remarks"] = ("全{0}集".format(total) if _s(data.get("is_over")) == "1"
                                  else "更新至{0}集".format(total))

        episodes = []
        for index, item in enumerate(data.get("play_list") or []):
            if not isinstance(item, dict):
                continue
            url = _s(item.get("video_url")).strip()
            if not url:
                continue
            sort = _s(item.get("sort")).strip() or str(index + 1)
            episodes.append("第{0}集${1}".format(sort, url))

        if episodes:
            vod["vod_play_from"] = "七猫"
            vod["vod_play_url"] = "#".join(episodes)

        return {"list": [vod]}

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        keyword = _s(key).strip()
        if not keyword:
            return {"list": []}
        try:
            page = int(_s(pg) or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        data = _get(self.store, "/api/v1/playlet/search", {
            "extend": "",
            "page": str(page),
            "wd": keyword,
            "read_preference": "0",
            # jar 里塞的那个 "0" 参数：授权码 + 当前毫秒，参与签名也参与查询
            "0": AUTH + str(int(time.time() * 1000)),
        }, tag="搜索[{0}] ".format(keyword)).get("data") or {}

        vods = self._vods(data.get("list"))

        total_pages = 0
        try:
            total_pages = int(_s((data.get("meta") or {}).get("total_pages")) or 0)
        except Exception:
            total_pages = 0
        if total_pages <= 0:
            total_pages = page + 1 if vods else page

        return {
            "list": vods,
            "page": page,
            "pagecount": total_pages,
            "limit": PAGE_SIZE,
            "total": len(vods),
        }

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vip_flags=None):
        url = _s(pid).strip()
        if not url:
            return {"parse": 0, "url": "", "header": ""}
        # 详情里的 video_url 已是 CDN m3u8 直链，parse=0 直接播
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
        out = sp.categoryContent(arg or "571", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "豪门", False)
    elif action == "detail":
        out = sp.detailContent([arg or "21277"])
    elif action == "play":
        out = sp.playerContent("", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
