#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：ShortHema（河马短剧）
==================================================================
由 csp_ShortHema.jar 逆向还原，逻辑与 jar 内
com.github.catvod.spider.ShortHema 一致。

一、接口（全部 POST，同一个网关）
    {gateway}/free-video-portal/portal/1125   首页 / 分类列表
    {gateway}/free-video-portal/portal/1131   详情（videoInfo + chapterList）
    {gateway}/free-video-portal/portal/1139   单集播放地址
    {gateway}/free-video-portal/portal/1802   搜索
    gateway = https://freevideo.zqqds.cn

二、报文加密（AES-128-CBC + PKCS5，纯 Python 实现）
    key = "dzkjgfyxgshylgzm"
    iv  = "apiupdownedcrypt"
    * 请求体：业务参数 JSON → AES 加密 → Base64，直接把 Base64 当 body 发出去
      （Content-Type 仍写 application/json，服务端自己解）
    * 响应体：{"data": "<Base64>"} 或 {"datas": "<Base64>"} → Base64 解码 → AES 解密 → JSON
      若两者都没有，说明这个接口本来就没加密，直接当 JSON 用

三、请求头
    alg: HG45LKBS                        固定暗号
    datas: <设备信息 JSON 的密文>        全局只算一次，服务端返回 code=8 时需重算重试
    x-request-id: UUID
    User-Agent: okhttp/4.10.0

    设备信息明文：version 3.6.0 / pname com.dz.hmjc / mchid HMJC1000001 / nchid HMJC1000004
                  utdid 7d2e96f3ed64e228ef1b337de386cdce / utdidTmp "A"+yyyyMMddHHmmss+"TVBX"
                  os android / osv 30 / manu Xiaomi / model M2012K10C / p 36 …
    其中 session1 = session2 = 同一个随机 UUID，installTime 为毫秒时间戳。

四、数据模型
    首页 1125 回 channelGroupData[{channelGroupId, channelGroupName, channelData[{channelId, channelName}]}]
               + columnData[{videoData[...]}]，列表项统一走 bookId / bookName / coverWap /
               finishStatusCn / updateNum / videoStarsNum
    分类 1125 的翻页是**游标** pageFlag：第 1 页传 ""，之后传"上一页返回的 pageFlag"
               （服务端每次 +1），另有 channelId 做组内二级筛选
    详情 1131 回 videoInfo{bookName, coverWap, introduction, protagonist, finishStatusCn}
               + chapterList[{chapterId, chapterName, isCharge}]
    播放 1139 回 chapterInfo[0].content = {mp4Url, mp4UrlRate, mp4SwitchUrl[]}，直链 mp4

五、说明
    * 纯标准库实现，不依赖任何三方包（AES 是手写的）。
    * 播放是直链 mp4，parse=0 即可，不需要嗅探/解析器。优先取 mp4SwitchUrl（H.264），
      因为 jar 优先的 mp4Url 是 wzh265（H.265），部分盒子硬解不了；
      ext 里写 "h265" 可改回 jar 的原始优先级。
    * 搜索：jar 用的是 /portal/1803，但该接口现在服务端已忽略 keyword（任何关键词都固定
      返回同样的 5 条推荐）。这里改用同一套签名下的 /portal/1802，关键词真实生效。
    * jar 的 play_url 把同一份剧集列表拼了三遍（用 $$$ 分隔），但 play_from 只给了一个名字"河马"，
      多出来的两组在 TVBox 里是无名线路。这里只输出一组。
    * jar 把热度 "15.4万分" 塞进了 vod_year（e.q() 对应 vod_year），这里是字段错用，已丢弃。
    * 分类的 hasMore 永远是 true，深翻会绕回前面的内容（实测"热播"组总共就三十来条，
      第 3 页起全是重复）。这里按分类累计已出过的 bookId，某页全是老面孔就当作到底。
    * ext 可选：填 http 开头的地址可覆盖网关；填 "h265" 切到 H.265 优先；两个可逗号组合。
"""

import base64
import json
import ssl
import time
import urllib.request
import uuid

# ------------------------ 常量 ------------------------

GATEWAY = "https://freevideo.zqqds.cn"

PATH_HOME = "/free-video-portal/portal/1125"
PATH_DETAIL = "/free-video-portal/portal/1131"
PATH_PLAY = "/free-video-portal/portal/1139"
PATH_SEARCH = "/free-video-portal/portal/1802"      # jar 写的是 1803，那个已失效

AES_KEY = "dzkjgfyxgshylgzm"
AES_IV = "apiupdownedcrypt"
ALG = "HG45LKBS"

TIMEOUT = 15
RETRY = 2
PAGE_SIZE = 18
MAX_PAGE = 100                                     # 兜底页数上限

# 播放器 UA（jar 里是拼接 Build.MODEL）
PLAY_UA = ("aliplayer(appv=2.7.1&av=7.1.0&av2=7.1.0_46933858"
           "&os=android&ov=11&dm=M2012K10C)")

_SSL = ssl._create_unverified_context()


# ============================ 纯 Python AES ============================

_SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
]
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = [0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xt(a):
    a <<= 1
    return (a ^ 0x1B) & 0xFF if a & 0x100 else a


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xt(a)
        b >>= 1
    return r


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // nk]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return w, nr


def _shift_rows(s):
    # state 扁平下标 i = r + 4c，第 r 行左移 r 位
    return [s[(i % 4) + 4 * (((i // 4) + (i % 4)) & 3)] for i in range(16)]


def _inv_shift_rows(s):
    return [s[(i % 4) + 4 * (((i // 4) - (i % 4)) & 3)] for i in range(16)]


def _mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a = s[4 * c:4 * c + 4]
        out[4 * c + 0] = _gmul(a[0], 2) ^ _gmul(a[1], 3) ^ a[2] ^ a[3]
        out[4 * c + 1] = a[0] ^ _gmul(a[1], 2) ^ _gmul(a[2], 3) ^ a[3]
        out[4 * c + 2] = a[0] ^ a[1] ^ _gmul(a[2], 2) ^ _gmul(a[3], 3)
        out[4 * c + 3] = _gmul(a[0], 3) ^ a[1] ^ a[2] ^ _gmul(a[3], 2)
    return out


def _inv_mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a = s[4 * c:4 * c + 4]
        out[4 * c + 0] = _gmul(a[0], 14) ^ _gmul(a[1], 11) ^ _gmul(a[2], 13) ^ _gmul(a[3], 9)
        out[4 * c + 1] = _gmul(a[0], 9) ^ _gmul(a[1], 14) ^ _gmul(a[2], 11) ^ _gmul(a[3], 13)
        out[4 * c + 2] = _gmul(a[0], 13) ^ _gmul(a[1], 9) ^ _gmul(a[2], 14) ^ _gmul(a[3], 11)
        out[4 * c + 3] = _gmul(a[0], 11) ^ _gmul(a[1], 13) ^ _gmul(a[2], 9) ^ _gmul(a[3], 14)
    return out


class AES(object):
    """AES-128/192/256，只保留 CBC 需要的分块运算"""

    def __init__(self, key):
        if isinstance(key, str):
            key = key.encode("utf-8")
        self.w, self.nr = _expand_key(key)

    def enc_block(self, block):
        s = [block[i] ^ self.w[i >> 2][i & 3] for i in range(16)]
        for r in range(1, self.nr + 1):
            s = [_SBOX[b] for b in s]
            s = _shift_rows(s)
            if r != self.nr:
                s = _mix_columns(s)
            base = r * 4
            s = [s[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
        return bytes(s)

    def dec_block(self, block):
        base = self.nr * 4
        s = [block[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
        for r in range(self.nr - 1, -1, -1):
            s = _inv_shift_rows(s)
            s = [_INV_SBOX[b] for b in s]
            base = r * 4
            s = [s[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
            if r:
                s = _inv_mix_columns(s)
        return bytes(s)


def _pad(data):
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def _unpad(data):
    if not data:
        return data
    n = data[-1]
    return data[:-n] if 0 < n <= 16 else data


def _aes_encrypt(text):
    """Java: a3.a(JSONObject) → AES/CBC/PKCS5 → Base64(NO_WRAP)"""
    a, data = AES(AES_KEY), _pad(text.encode("utf-8"))
    prev, out = AES_IV.encode("utf-8"), []
    for i in range(0, len(data), 16):
        blk = bytes(x ^ y for x, y in zip(data[i:i + 16], prev))
        prev = a.enc_block(blk)
        out.append(prev)
    return base64.b64encode(b"".join(out)).decode("ascii")


def _aes_decrypt(text):
    """Java: Cipher.init(DECRYPT) → new String(bytes, UTF-8)"""
    raw = base64.b64decode(text)
    a = AES(AES_KEY)
    prev, out = AES_IV.encode("utf-8"), []
    for i in range(0, len(raw) - len(raw) % 16, 16):
        blk = raw[i:i + 16]
        out.append(bytes(x ^ y for x, y in zip(a.dec_block(blk), prev)))
        prev = blk
    return _unpad(b"".join(out)).decode("utf-8", "replace")


# ------------------------ 报文 ------------------------

def _dump(obj):
    """紧凑 JSON（顺序即 dict 插入顺序，与 Java JSONObject 一致）"""
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def _device_datas():
    """jar b.l()：设备信息 JSON → 加密 → 作为 datas 头"""
    stamp = time.strftime("%Y%m%d%H%M%S")
    session = str(uuid.uuid4())
    device = {
        "version": "3.6.0",
        "pname": "com.dz.hmjc",
        "channelCode": "HMJC1000001",
        "utdidTmp": "A" + stamp + "TVBX",
        "token": "",
        "utdid": "7d2e96f3ed64e228ef1b337de386cdce",
        "os": "android",
        "osv": 30,
        "brand": "Redmi",
        "model": "M2012K10C",
        "manu": "Xiaomi",
        "userId": "",
        "launch": "shortcut",
        "mchid": "HMJC1000001",
        "nchid": "HMJC1000004",
        "session1": session,
        "session2": session,
        "startScene": "shortcut",
        "recSwitch": True,
        "installTime": int(time.time() * 1000),
        "p": 36,
    }
    return _aes_encrypt(_dump(device))


def _decode(blob):
    """响应里 data/datas 是密文；没有就说明没加密"""
    if not isinstance(blob, str):
        return None
    try:
        return json.loads(_aes_decrypt(blob))
    except Exception:
        return None


# ------------------------ 工具 ------------------------

def _s(value):
    if value is None:
        return ""
    return str(value)


def _first_http(value):
    """jar a()：字符串取自身，数组取第一个 http 元素"""
    if isinstance(value, str):
        return value if value.startswith("http") else ""
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and item.startswith("http"):
                return item
    if isinstance(value, dict):
        for item in value.values():
            url = _first_http(item)
            if url:
                return url
    return ""


# ------------------------ 爬虫 ------------------------

class Spider(object):

    def __init__(self):
        self.gateway = GATEWAY
        self.prefer_h265 = False
        self._datas = ""                            # datas 头缓存
        self._seen = {}                             # 分类已出过的 bookId，用于检测翻页兜圈

    def getName(self):
        return "ShortHema"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        text = (extend or "").replace("，", ",").strip()
        for part in [x.strip() for x in text.split(",") if x.strip()]:
            if part.startswith("http"):
                self.gateway = part.rstrip("/")
            elif part.lower() in ("h265", "265", "hevc"):
                self.prefer_h265 = True
        self._datas = ""
        print("[ShortHema] 初始化完成 gateway={0} 编码偏好={1}".format(
            self.gateway, "H.265" if self.prefer_h265 else "H.264"))

    # ------------------------ 请求 ------------------------

    def _post(self, path, payload, tag="", retried=False):
        """AES 加密 POST；code=8 表示 datas 过期，重算后重试一次"""
        if not self._datas:
            self._datas = _device_datas()

        body = _aes_encrypt(_dump(payload))
        headers = {
            "User-Agent": "okhttp/4.10.0",
            "Content-Type": "application/json; charset=utf-8",
            "alg": ALG,
            "datas": self._datas,
            "x-request-id": str(uuid.uuid4()),
        }

        last = None
        for _ in range(RETRY):
            try:
                req = urllib.request.Request(self.gateway + path, data=body.encode("utf-8"),
                                             headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=TIMEOUT, context=_SSL) as resp:
                    top = json.loads(resp.read().decode("utf-8", "ignore"))
            except Exception as e:
                last = e
                time.sleep(0.4)
                continue

            if not isinstance(top, dict):
                return {}

            code = top.get("code")
            # 有密文体就直接解，解出来就是业务数据
            for key in ("data", "datas"):
                if top.get(key):
                    data = _decode(top[key])
                    if isinstance(data, dict):
                        return data

            if code not in (None, 0, 8):
                print("[ShortHema] {0}接口报错 code={1} msg={2}".format(tag, code, top.get("msg")))
                return {}

            if code == 8 and not retried:
                # datas 失效：重新生成设备信息再试一次
                self._datas = _device_datas()
                headers["datas"] = self._datas
                return self._post(path, payload, tag, retried=True)

            return top

        print("[ShortHema] {0}请求失败: {1}".format(tag, last))
        return {}

    # ------------------------ 列表项 ------------------------

    @staticmethod
    def _vod(item):
        book_id = _s(item.get("bookId")).strip()
        if not book_id:
            return None
        remark = _s(item.get("finishStatusCn")).strip()
        update = _s(item.get("updateNum")).strip()
        if update:
            remark = "{0}/{1}集".format(remark, update) if remark else "{0}集".format(update)
        return {
            "vod_id": book_id,
            "vod_name": _s(item.get("bookName")).strip(),
            "vod_pic": _s(item.get("coverWap")).strip(),
            "vod_remarks": remark,
        }

    def _vods(self, items):
        out = []
        for item in items or []:
            if isinstance(item, dict):
                vod = self._vod(item)
                if vod:
                    out.append(vod)
        return out

    @staticmethod
    def _collect(payload):
        """jar c()：先收 columnData[].videoData，全空时退回顶层 videoData"""
        vods = []
        for column in payload.get("columnData") or []:
            if not isinstance(column, dict):
                continue
            vods += [x for x in (column.get("videoData") or []) if isinstance(x, dict)]
        if not vods:
            vods = [x for x in (payload.get("videoData") or []) if isinstance(x, dict)]
        return vods

    # ------------------------ 首页 ------------------------

    def homeContent(self, filter_=True):
        payload = self._post(PATH_HOME, {
            "recSwitch": True,
            "pageFlag": "",
            "theaterSubscriptSwitch": True,
        }, tag="首页")

        classes, filters = [], {}
        for group in payload.get("channelGroupData") or []:
            if not isinstance(group, dict):
                continue
            gid = _s(group.get("channelGroupId")).strip()
            if not gid:
                continue
            gname = _s(group.get("channelGroupName")).strip()
            # jar：分组名"全部"改叫"推荐"
            classes.append({"type_id": gid,
                            "type_name": "推荐" if gname == "全部" else gname})

            values = []
            for channel in group.get("channelData") or []:
                if not isinstance(channel, dict):
                    continue
                cid = _s(channel.get("channelId")).strip()
                cname = _s(channel.get("channelName")).strip()
                if cid:
                    # 二级筛选用 "channelId@名字"，名字只是给人看的
                    values.append({"n": cname, "v": "{0}@{1}".format(cid, cname)})
            if values:
                filters[gid] = [{"key": "class", "name": "类型", "value": values}]

        return {"class": classes,
                "list": self._vods(self._collect(payload)),
                "filters": filters if filter_ else {}}

    def homeVideoContent(self):
        return {"list": self.homeContent(False).get("list", [])}

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        tid = _s(tid).strip() or "157"
        try:
            page = int(_s(pg) or 1)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        # extend 里的 "class" 形如 "964@穿越"，取 @ 前面的 channelId
        channel_id = 0
        raw = ""
        if isinstance(extend, dict):
            raw = _s(extend.get("class")).strip()
        if raw and "@" in raw:
            try:
                channel_id = int(raw.split("@")[0])
            except Exception:
                channel_id = 0

        payload = {"recSwitch": True,
                   # 游标：第 1 页传空串，之后传上一页的 pageFlag（服务端每次 +1）
                   "pageFlag": str(page - 1) if page > 1 else "",
                   "theaterSubscriptSwitch": True,
                   "channelGroupId": int(tid) if tid.lstrip("-").isdigit() else tid}
        if channel_id > 0:
            payload["channelId"] = channel_id

        data = self._post(PATH_HOME, payload, tag="分类[{0}] ".format(tid))
        items = self._collect(data)
        vods = self._vods(items)

        # 服务端翻到底会绕回前面几页（实测第 51 页与第 1 页同一批），而 hasMore 永远是 true。
        # 所以按分类累计已出过的 bookId，某页全是老面孔就当作到底，避免无限重复。
        key = "{0}|{1}".format(tid, channel_id)
        ids = [_s(x.get("bookId")) for x in items if _s(x.get("bookId"))]
        if page == 1:
            self._seen[key] = set(ids)
        else:
            seen = self._seen.setdefault(key, set())
            fresh = [x for x in ids if x not in seen]
            if ids and not fresh:
                vods = []
            seen.update(ids)

        has_more = bool(data.get("hasMore"))
        if not has_more and len(items) >= PAGE_SIZE:
            has_more = True
        pagecount = page + 1 if (vods and has_more and page < MAX_PAGE) else page

        return {"list": vods,
                "page": page,
                "pagecount": pagecount,
                "limit": PAGE_SIZE,
                "total": len(vods)}

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        book_id = _s(ids[0] if isinstance(ids, (list, tuple)) and ids else ids).strip()
        if not book_id:
            return {"list": []}

        data = self._post(PATH_DETAIL, {
            "bookId": book_id,
            "needNextChapter": 0,
            "isNeedAlias": "",
            "bookAlias": "",
            "resolutionRate": "1080P",
        }, tag="详情[{0}] ".format(book_id))

        # jar：videoInfo 为空时整个响应体当详情用
        info = data.get("videoInfo") if isinstance(data.get("videoInfo"), dict) else data
        if not info:
            return {"list": [{"vod_id": book_id, "vod_name": book_id,
                              "vod_pic": "", "vod_remarks": ""}]}

        # protagonist 是数组，jar 直接 optString 会拿到 ["A","B"] 这种串，这里正常拼接
        actors = info.get("protagonist")
        if isinstance(actors, list):
            actors = "/".join(_s(x).strip() for x in actors if _s(x).strip())
        else:
            actors = _s(actors).strip()

        vod = {
            "vod_id": book_id,
            "vod_name": _s(info.get("bookName")).strip() or book_id,
            "vod_pic": _s(info.get("coverWap")).strip(),
            "vod_remarks": _s(info.get("finishStatusCn")).strip(),
            "vod_content": _s(info.get("introduction")).strip(),
            "vod_actor": actors,
        }

        chapters = data.get("chapterList")
        if not isinstance(chapters, list):
            chapters = info.get("chapterList")
        if not isinstance(chapters, list) or not chapters:
            return {"list": [vod]}

        episodes = []
        for index, chapter in enumerate(chapters):
            if not isinstance(chapter, dict):
                continue
            cid = _s(chapter.get("chapterId")).strip()
            if not cid:
                continue
            name = _s(chapter.get("chapterName")).strip() or "第{0}集".format(index + 1)
            # 播放串：bookId@chapterId
            episodes.append("{0}${1}@{2}".format(name, book_id, cid))

        if episodes:
            vod["vod_play_from"] = "河马"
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

        payload = {"keyword": keyword, "page": page, "size": 15, "hotWordType": 2}
        data = self._post(PATH_SEARCH, payload, tag="搜索[{0}] ".format(keyword))
        items = data.get("searchVos")
        if not isinstance(items, list):
            items = data.get("content")
        vods = self._vods(items)

        # 一页 15 条，满页就认为还有下一页
        pagecount = page + 1 if len(vods) >= 15 else page

        return {"list": vods,
                "page": page,
                "pagecount": pagecount,
                "limit": 15,
                "total": len(vods)}

    # ------------------------ 播放 ------------------------

    def _pick_url(self, content, flag):
        """jar d()：优先按线路名取，再 mp4Url，再 mp4SwitchUrl，最后扫所有字段"""
        if isinstance(content, str):
            return content if content.startswith("http") else ""
        if isinstance(content, list):
            return _first_http(content)
        if not isinstance(content, dict):
            return ""

        if flag and content.get(flag):
            url = _first_http(content.get(flag))
            if url:
                return url

        # jar 顺序是 mp4Url → mp4SwitchUrl；mp4Url 是 H.265(wzh265)，默认反过来更通用
        order = ("mp4Url", "mp4SwitchUrl") if self.prefer_h265 else ("mp4SwitchUrl", "mp4Url")
        for key in order:
            url = _first_http(content.get(key))
            if url:
                return url

        for value in content.values():
            url = _first_http(value)
            if url:
                return url
        return ""

    def playerContent(self, flag, pid, vip_flags=None):
        text = _s(pid).strip()
        if "@" not in text:
            return {"parse": 0, "url": "", "header": ""}

        book_id, chapter_id = text.split("@", 1)
        if not book_id or not chapter_id:
            return {"parse": 0, "url": "", "header": ""}

        data = self._post(PATH_PLAY, {
            "bookId": book_id,
            "chapterId": chapter_id,
            "unClockType": "load",
            "tierPlaySource": None,
            "chapterIds": [chapter_id],
            "omap": {
                "expId": None,
                "logId": None,
                "originName": "bigdata_rec",
                "recId": None,
                "scene": "dzmf_video_sc_reco",
                "sceneId": "dzmf_video_sc_reco",
                "strategyId": "godum7go",
                "strategyName": "omap",
            },
        }, tag="播放[{0}] ".format(chapter_id))

        info = data.get("chapterInfo")
        if isinstance(info, list) and info:
            info = info[0]
        elif not isinstance(info, dict):
            info = {}

        url = self._pick_url(info.get("content"), flag)
        if not url:
            # jar 的兜底：content 没拿到就看广告位里的视频
            ad = data.get("ad")
            if isinstance(ad, dict):
                url = self._pick_url(ad.get("content"), flag)

        if not url:
            print("[ShortHema] 播放[{0}] 未取到地址".format(chapter_id))
            return {"parse": 0, "url": "", "header": ""}

        return {"parse": 0, "url": url, "header": {"User-Agent": PLAY_UA}}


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
        out = sp.categoryContent(arg or "157", "1", True, {})
    elif action == "search":
        out = sp.searchContent(arg or "总裁", False)
    elif action == "detail":
        out = sp.detailContent([arg or "41000466184"])
    elif action == "play":
        out = sp.playerContent("河马", arg, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:4000])
