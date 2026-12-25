#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AvGood TVBox Spider
===================
目标站: https://avgood.com

站点原理（实测结论）
------------------
1. 站里有两套东西：
   - 「AV资源库」(有码/无码/欧美…)：只有 magnet 磁力链接，没有播放器，TVBox 播不了。
   - 「在线区」(664 / 665 91精选 / 804 麻豆 / 673 三级伦理 及其子分类)：页面里带一个播放器 iframe。
2. 在线区播放链路（这才是能播的部分）：
   详情页 /c/<aid>.html
     -> <iframe src="/remote_play/video/play/<pid>.html">   或 /share/<pid>（会 302 到同一个播放页）
     -> 播放页 JS 里 ajax_url = /remote_play/index.php/play/ajax/<pid>.html
     -> 该接口返回 JSON: {"zt":0,"playlink":"/remote_play/api/m3u8.php?id=..&max=0&sign=..&f=m3u8", ...}
     -> m3u8.php 返回标准 HLS 清单（AES-128 加密，分片后缀伪装成 .jpg，实际 content-type 是 video/mp2t）
3. sign 对同一个视频是固定的，清单接口不校验 Referer / Cookie，可以直接交给播放器。

实现要点
--------
* 分类只放「能在线播」的区，不放只有磁力的 AV 资源库。
* detailContent 解析出 pid（播放器 id），playerContent 再去换 m3u8 直链。
* 直链地址会被改写成 /remote_play/api/m3u8.php/play.m3u8?...&sign=..
  —— 站点原本是 /api/m3u8.php?... 没有 .m3u8 后缀，ExoPlayer 一类按后缀判断类型的
  播放器会当成普通文件去打，直接黑屏；实测这个接口接受 path-info，加一段 /play.m3u8
  依然返回同一份清单，这样 URL 以 .m3u8 结尾就稳了。
* 【重要】该站的 AES key 和分片要求请求带 Referer: https://avgood.com/，
  不带 Referer 取 key 会 404（分片本身不挑）。所以 playerContent 一定把 Referer
  放进 header 返回，播放器对 HLS 子请求一般会沿用这个 header。
  万一你的壳不转发 header，把 LOCAL_PLAYLIST 打开走本地清单试试。
* 清单里的分片/密钥如果是相对路径会自动补成绝对地址。
* 返回值统一走 _ret()：默认返回 dict（你的壳会自己再序列化一次）；
  如果你的壳要的是 JSON 字符串，把下面 RETURN_JSON 改成 True。

作者备注：只在 TVBox 的 Python(chaquopy) 环境跑，别在电脑上直接 import 运行。
"""

import os
import re
import json
import time
import hashlib
import tempfile
import threading
from urllib.parse import urljoin, quote

import requests

from base.spider import Spider


# ============================ 可调配置 ============================

HOST = "https://avgood.com"          # 站点主域（换域名只改这里）
UA = ("Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36")

RETURN_JSON = False   # False=返回 dict（WebHTV/chaquo 壳需要）；True=返回 json 字符串
LOCAL_PLAYLIST = False  # True=把 m3u8 落成本地文件再播；默认 False（直链已带 .m3u8 后缀）
TIMEOUT = 12          # 单次请求超时（秒）
DEBUG = False         # True 时 print 调试日志（adb logcat 可见）


# ============================ 分类表 ============================
# 全部是实测有内容、且视频页带播放器的分类
CATS = [
    ("664", "在线区·最新"),
    ("665", "91精选"),
    ("675", "91·亚洲无码"),
    ("676", "91·亚洲有码"),
    ("677", "91·偷拍自拍"),
    ("678", "91·欧美性爱"),
    ("679", "91·动漫卡通"),
    ("680", "91·三级情色"),
    ("681", "91·性感写真"),
    ("682", "91·中文字幕"),
    ("683", "91·熟母少妇"),
    ("684", "91·潮吹喷射"),
    ("685", "91·中文动漫"),
    ("686", "91·多P乱伦"),
    ("687", "91·Cosplay"),
    ("804", "麻豆传媒"),
    ("760", "麻豆·精品推荐"),
    ("761", "麻豆·国产色情"),
    ("762", "麻豆·主播直播"),
    ("763", "麻豆·亚洲无码"),
    ("764", "麻豆·亚洲有码"),
    ("765", "麻豆·中文字幕"),
    ("766", "麻豆·巨乳美乳"),
    ("767", "麻豆·人妻熟女"),
    ("768", "麻豆·强奸乱伦"),
    ("769", "麻豆·欧美精品"),
    ("770", "麻豆·萝莉少女"),
    ("771", "麻豆·伦理三级"),
    ("772", "麻豆·成人动漫"),
    ("773", "麻豆·自拍偷拍"),
    ("774", "麻豆·制服丝袜"),
    ("775", "麻豆·口交颜射"),
    ("776", "麻豆·日本精品"),
    ("777", "麻豆·Cosplay"),
    ("778", "麻豆·素人自拍"),
    ("779", "麻豆·台湾辣妹"),
    ("780", "麻豆·韩国御姐"),
    ("781", "麻豆·唯美港姐"),
    ("782", "麻豆·东南亚AV"),
    ("783", "麻豆·欺辱凌辱"),
    ("784", "麻豆·剧情介绍"),
    ("785", "麻豆·多人多P"),
    ("786", "麻豆·91探花"),
    ("787", "麻豆·网红流出"),
    ("788", "麻豆·野外露出"),
    ("789", "麻豆·古装扮演"),
    ("790", "麻豆·女优系列"),
    ("791", "麻豆·可爱学生"),
    ("792", "麻豆·风情旗袍"),
    ("793", "麻豆·兽耳系列"),
    ("794", "麻豆·瑜伽裤"),
    ("795", "麻豆·闷骚护士"),
    ("796", "麻豆·网曝门"),
    ("797", "麻豆·传媒出品"),
    ("798", "麻豆·女同性恋"),
    ("800", "麻豆·男同性恋"),
    ("801", "麻豆·恋腿狂魔"),
    ("673", "三级伦理"),
    ("745", "三级·香港伦理"),
    ("746", "三级·国产伦理"),
    ("747", "三级·日本伦理"),
    ("748", "三级·韩国伦理"),
    ("749", "三级·欧美伦理"),
]

# 排序筛选（对应站内 filter-btn）
# 注意：站点自己的「时间」筛选（?time=week/month/year）实测大面积返回空列表，
# 是站方的问题，放进来只会让用户点了变空白，所以这里不提供，只保留排序。
FILTERS = {
    "sort": [
        {"n": "最新", "v": ""},
        {"n": "动态", "v": "senddate"},
        {"n": "收藏排行", "v": "like"},
        {"n": "浏览排行", "v": "click"},
        {"n": "点赞排行", "v": "zan"},
    ],
}


# ============================ 工具函数 ============================

def _log(msg):
    if DEBUG:
        print("[avgood-spider] %s" % msg)


def _clean(s):
    """去标签 + 去 HTML 实体 + 压空白"""
    if not s:
        return ""
    s = re.sub(r"<[^>]+>", "", s)
    s = (s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
          .replace("&quot;", '"').replace("&#039;", "'").replace("&apos;", "'")
          .replace("&nbsp;", " "))
    s = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), s)
    return re.sub(r"\s+", " ", s).strip()


def _abs(u):
    """相对地址补全成绝对地址"""
    if not u:
        return ""
    u = u.strip()
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("http://") or u.startswith("https://"):
        return u
    return urljoin(HOST + "/", u.lstrip("/"))


def _dur(title):
    """从标题里抽时长，如 [07:55]"""
    m = re.search(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\]", title or "")
    return m.group(1) if m else ""


# ============================ 主类 ============================

class Spider(Spider):

    def __init__(self):
        self.host = HOST
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/json,*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        })
        self.timeout = TIMEOUT
        self._lock = threading.Lock()
        self._play_cache = {}     # aid -> pid，详情页解析结果缓存
        self._resolve_cache = {}  # pid -> (m3u8 url, ts)
        self._m3u_cache = {}      # m3u8 url -> 本地文件路径

    # ---------------- 基础接口 ----------------

    def getName(self):
        return "AvGood"

    def init(self, extend=""):
        self.extend = extend or ""
        # 站点没登录也能看列表和播放，不需要 cookie
        return None

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    # ---------------- 返回包装 ----------------

    def _ret(self, obj):
        """统一出口：dict 还是 json 字符串，看 RETURN_JSON"""
        if RETURN_JSON:
            return json.dumps(obj, ensure_ascii=False)
        return obj

    # ---------------- HTTP ----------------

    def _get(self, url, referer=None, timeout=None, retry=2):
        url = _abs(url)
        last = None
        for i in range(retry + 1):
            try:
                headers = {}
                if referer:
                    headers["Referer"] = referer
                r = self.session.get(url, headers=headers,
                                     timeout=timeout or self.timeout)
                if r.status_code == 200:
                    return r
                last = "HTTP %s" % r.status_code
            except Exception as e:
                last = "%s: %s" % (type(e).__name__, e)
            if i < retry:
                time.sleep(0.4)
        raise RuntimeError("请求失败 %s (%s)" % (url, last))

    def _get_text(self, url, referer=None, timeout=None):
        r = self._get(url, referer=referer, timeout=timeout)
        # 站点是 utf-8，个别页面写成 gbk 的兜一下
        enc = r.encoding
        if not enc or enc.lower() in ("iso-8859-1", "ascii"):
            enc = "utf-8"
        try:
            return r.content.decode(enc, "replace")
        except Exception:
            return r.text

    def _get_json(self, url, referer=None, timeout=None):
        return json.loads(self._get_text(url, referer=referer, timeout=timeout))

    # ================= 列表解析 =================

    def _parse_list(self, html):
        """解析 /c/<tid>/ 列表页里的 grid-item 卡片"""
        out = []
        chunks = re.split(r'<div class="grid-item">', html)
        for c in chunks[1:]:
            m = re.search(r'<a class="card" href="/c/(\d+)\.html"', c)
            if not m:
                continue
            aid = m.group(1)
            pic = ""
            pm = re.search(r'data-original="([^"]+)"', c) or \
                 re.search(r'<img[^>]+src="(?!data:)([^"]+)"', c)
            if pm:
                pic = _abs(pm.group(1))
            tm = re.search(r'<h3 class="card-title">([\s\S]*?)</h3>', c)
            name = _clean(tm.group(1)) if tm else ("作品 " + aid)
            tag = ""
            gm = re.search(r'<span class="tag tag-category" title="([^"]*)"', c)
            if gm:
                tag = _clean(gm.group(1))
            dur = _dur(name)
            name_show = re.sub(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*$", "", name).strip()
            out.append({
                "vod_id": aid,
                "vod_name": name_show or name,
                "vod_pic": pic,
                "vod_remarks": dur or tag,
            })
        return out

    # ================= 首页 =================

    def homeContent(self, filter=False):
        classes = [{"type_id": tid, "type_name": name} for tid, name in CATS]
        filters = {}
        if filter:
            for tid, _ in CATS:
                filters[tid] = [
                    {"key": "sort", "name": "排序", "value": FILTERS["sort"]},
                ]
        lst = []
        try:
            lst = self._category_list("664", 1, {})
        except Exception as e:
            _log("homeContent 取列表失败: %s" % e)
        return self._ret({"class": classes, "filters": filters, "list": lst})

    def homeVideoContent(self):
        try:
            return self._ret({"list": self._category_list("664", 1, {})})
        except Exception as e:
            _log("homeVideoContent 失败: %s" % e)
            return self._ret({"list": []})

    # ================= 分类 =================

    def _category_list(self, tid, pg, extend):
        pg = int(pg or 1)
        url = "%s/c/%s/" % (HOST, tid)
        if pg > 1:
            url += "%d/" % pg
        qs = []
        sort = (extend or {}).get("sort") or ""
        tm = (extend or {}).get("time") or ""
        if sort:
            qs.append("sort=" + quote(sort))
        if tm:
            qs.append("time=" + quote(tm))
        if qs:
            url += "?" + "&".join(qs)
        _log("分类 %s 第 %s 页: %s" % (tid, pg, url))
        html = self._get_text(url)
        return self._parse_list(html)

    def categoryContent(self, tid, pg, filter=False, extend=None):
        pg = int(pg or 1)
        try:
            lst = self._category_list(tid, pg, extend or {})
        except Exception as e:
            _log("categoryContent 失败: %s" % e)
            lst = []
        # 一页固定 24 条，取满就往下一页翻，取不满就是最后一页
        pagecount = pg + 1 if len(lst) >= 20 else pg
        return self._ret({
            "list": lst,
            "page": pg,
            "pagecount": pagecount,
            "limit": 24,
            "total": 999999 if lst else 0,
        })

    # ================= 详情 =================

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            aid = str(ids[0])
        else:
            aid = str(ids).split(",")[0]
        aid = aid.strip()
        url = "%s/c/%s.html" % (HOST, aid)
        _log("详情 %s" % url)
        html = self._get_text(url, referer=HOST + "/")

        # 标题
        tm = re.search(r"<h1[^>]*>([\s\S]*?)</h1>", html)
        name = _clean(tm.group(1)) if tm else ("作品 " + aid)
        if not name:
            name = "作品 " + aid
        dur = _dur(name)
        name_show = re.sub(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*$", "", name).strip()

        # 封面
        pic = ""
        for pat in (r'data-original="(/remote/(?:pic|thumb)[^"]+)"',
                    r'<img[^>]+src="(/remote/pic[^"]+)"',
                    r'data-original="(/[^"]*?\.(?:jpg|jpeg|png|webp))"'):
            pm = re.search(pat, html)
            if pm:
                pic = _abs(pm.group(1))
                break

        # 类别
        cate = ""
        cm = re.search(r"类别：\s*(?:</?[^>]+>\s*)*([^<\s][^<]{0,30})", html)
        if cm:
            cate = _clean(cm.group(1))

        # 播放器 id（同一个作品反复进详情时缓存一下，少打一次请求）
        if aid in self._play_cache:
            pid = self._play_cache[aid]
        else:
            pid = self._find_pid(html, referer=url)
            self._play_cache[aid] = pid

        # 磁力（AV 资源库里那批没有播放器，只有磁力）
        magnets = []
        for mm in re.finditer(r"magnet:\?xt=urn:btih:[A-Za-z0-9]+[^\"'\s<]*", html):
            v = mm.group(0).replace("&amp;", "&")
            if v not in magnets:
                magnets.append(v)

        desc_parts = []
        if cate:
            desc_parts.append("类别：" + cate)
        if dur:
            desc_parts.append("时长：" + dur)
        if pid:
            desc_parts.append("在线片源：可播")
        elif magnets:
            desc_parts.append("该条目只有磁力/BT种子，没有在线片源，TVBox 无法直接播放。"
                              "把下面的磁力链接复制到支持 BT 的工具里看。")
        else:
            desc_parts.append("该条目暂无可用片源。")
        if magnets:
            desc_parts.append("磁力：" + "\n".join(magnets[:3]))

        if pid:
            play_from = "AvGood"
            play_url = "正片$" + pid
        else:
            play_from = "暂无在线片源"
            play_url = ""
            if magnets:
                play_from = "磁力(需BT工具)"
                play_url = "复制磁力$" + magnets[0]

        vod = {
            "vod_id": aid,
            "vod_name": name_show or name,
            "vod_pic": pic,
            "type_name": cate or "在线视频",
            "vod_year": "",
            "vod_area": "日本" if "无码" in cate or "有码" in cate else "",
            "vod_remarks": dur or ("磁力" if (magnets and not pid) else ""),
            "vod_actor": "",
            "vod_director": "",
            "vod_content": "\n".join(desc_parts),
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return self._ret({"list": [vod]})

    def _find_pid(self, html, referer=None):
        """从详情页拿播放器 id：/remote_play/video/play/<pid>.html 或 /share/<pid>"""
        m = re.search(r'<iframe[^>]+src="([^"]+)"', html)
        if not m:
            return ""
        src = _abs(m.group(1))
        return self._pid_from_url(src, referer=referer)

    def _pid_from_url(self, url, referer=None):
        # 直接是播放页
        if "/remote_play/video/play/" in url:
            pid = url.split("?")[0].rstrip("/").split("/")[-1]
            return pid.replace(".html", "")
        # /share/xxxx 会 302 到播放页，跟一下
        if "/share/" in url:
            try:
                page = self._get_text(url, referer=referer or HOST + "/")
                pm = re.search(r"var\s+player_id\s*=\s*'([^']+)'", page)
                if pm:
                    return pm.group(1)
                pm = re.search(r"/remote_play/video/play/([^/\"']+)\.html", page)
                if pm:
                    return pm.group(1)
            except Exception as e:
                _log("解析 share 页失败: %s" % e)
            return url.rstrip("/").split("/")[-1]
        # 外链播放器，取不到
        return ""

    # ================= 播放 =================

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "").strip()
        if pid.endswith(".html"):
            pid = pid[:-5]
        # 兼容传进来的是播放页地址/带参数的情况
        m = re.search(r"/play/([^/\"'?]+)$", pid)
        if m:
            pid = m.group(1)
        pid = pid.split("?")[0].strip()
        _log("playerContent flag=%s id=%s pid=%s" % (flag, id, pid))

        try:
            m3u8_url, playlist = self._resolve(pid)
            target = m3u8_url
            if LOCAL_PLAYLIST:
                local = self._save_playlist(m3u8_url, playlist)
                if local:
                    target = local
            _log("播放地址 -> %s" % target)
            return self._ret({
                "parse": 0,
                "url": target,
                "playUrl": "",
                "header": {
                    "User-Agent": UA,
                    "Referer": HOST + "/",
                },
            })
        except Exception as e:
            _log("playerContent 失败: %s" % e)
            return self._ret({
                "parse": 0,
                "url": "",
                "playUrl": "",
                "msg": str(e),
            })

    def _resolve(self, pid):
        """pid -> (m3u8 直链, 清单文本)"""
        if not pid:
            raise RuntimeError("该条目没有在线片源")
        now = time.time()
        cached = self._resolve_cache.get(pid)
        if cached and now - cached[2] < 1800:
            return cached[0], cached[1]

        ajax = "%s/remote_play/index.php/play/ajax/%s.html" % (HOST, pid)
        ref = "%s/remote_play/video/play/%s.html" % (HOST, pid)
        data = self._get_json(ajax, referer=ref)
        zt = data.get("zt")
        if str(zt) != "0":
            raise RuntimeError("站点返回：%s" % (zt or "未知错误"))

        playlink = data.get("playlink") or ""
        if not playlink:
            raise RuntimeError("没拿到播放地址")

        base = _abs(playlink)
        # 关键一步：站点的清单地址是 /api/m3u8.php?id=..&sign=..，没有 .m3u8 后缀，
        # ExoPlayer 一类按后缀判断媒体类型的播放器会当成普通文件处理，直接黑屏。
        # 实测这个接口接受 path-info，改成 /api/m3u8.php/play.m3u8?... 依然返回同一份清单，
        # 但 URL 以 .m3u8 结尾，所有播放器都能正确识别成 HLS。
        base = base.replace("/m3u8.php?", "/m3u8.php/play.m3u8?")
        # cdn.list 里有几条线路就依次试，实测多数只有线路1 有效
        lines = (data.get("cdn") or {}).get("list") or ["线路1"]
        last = ""
        for idx in range(max(1, min(len(lines), 2))):
            url = re.sub(r"max=\d+", "max=%d" % idx, base)
            try:
                text = self._get_text(url, referer=ref)
            except Exception as e:
                last = str(e)
                continue
            if text.lstrip().startswith("#EXTM3U") and "#EXTINF" in text:
                text = self._fix_playlist(text, url)
                self._resolve_cache[pid] = (url, text, now)
                return url, text
            last = text[:60]
        raise RuntimeError("片源失效（%s）" % (last or "清单为空"))

    def _fix_playlist(self, text, base_url):
        """相对路径补绝对；顺手去掉非标准标签，避免个别播放器报错"""
        out = []
        for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            s = line.strip()
            if not s:
                continue
            if s.startswith("#"):
                # 未知的 #X- 扩展标签（站点塞的线路信息）去掉
                if s.startswith("#X-") and not s.startswith("#EXT-X"):
                    continue
                # key 的相对地址
                if "#EXT-X-KEY" in s and 'URI="' in s:
                    s = re.sub(r'URI="([^"]+)"',
                               lambda m: 'URI="%s"' % _abs(m.group(1)), s)
                out.append(s)
            else:
                out.append(_abs(s) if not s.startswith("http") else s)
        if out and not out[-1].startswith("#EXT-X-ENDLIST") and "#EXT-X-ENDLIST" not in out:
            out.append("#EXT-X-ENDLIST")
        return "\n".join(out) + "\n"

    # ---------------- 本地清单落盘 ----------------

    def _cache_dirs(self):
        dirs = []
        try:
            dirs.append(tempfile.gettempdir())
        except Exception:
            pass
        dirs += [
            "/data/local/tmp",
            "/sdcard/Download",
            "/storage/emulated/0/Download",
            "/sdcard/Android/data",
        ]
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            dirs.append(os.path.join(here, "cache"))
        except Exception:
            pass
        return dirs

    def _save_playlist(self, url, text):
        """把清单写成 .m3u8 本地文件，返回路径；写不了就返回 None（用远程地址）"""
        with self._lock:
            hit = self._m3u_cache.get(url)
            if hit and os.path.exists(hit):
                return hit
        name = "avgood_%s.m3u8" % hashlib.md5(url.encode("utf-8")).hexdigest()[:16]
        for d in self._cache_dirs():
            try:
                if not d or not os.path.isdir(d):
                    continue
                p = os.path.join(d, name)
                with open(p, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
                if os.path.getsize(p) > 0:
                    with self._lock:
                        self._m3u_cache[url] = p
                    _log("清单已落盘: %s" % p)
                    return p
            except Exception:
                continue
        return None

    # ================= 搜索 =================

    def _parse_search(self, html):
        out = []
        chunks = re.split(r'<div class="result-card">', html)
        for c in chunks[1:]:
            am = re.search(r'<a href="/c/(\d+)\.html"', c)
            if not am:
                continue
            aid = am.group(1)
            tm = re.search(r'<h3 class="result-title">([\s\S]*?)</h3>', c)
            name = _clean(tm.group(1)) if tm else ("作品 " + aid)
            pic = ""
            pm = re.search(r'<img src="([^"]+)"', c)
            if pm and not pm.group(1).startswith("data:"):
                pic = _abs(pm.group(1))
            dm = re.search(r'<p class="result-description">([\s\S]*?)</p>', c)
            desc = _clean(dm.group(1)) if dm else ""
            dur = _dur(name)
            name_show = re.sub(r"\s*\[\d{1,2}:\d{2}(?::\d{2})?\]\s*$", "", name).strip()
            # 标题里带时长的基本是在线区条目；只有番号+标签的多半是磁力区
            remark = dur if dur else ("磁力" if "标签：" in desc else "")
            out.append({
                "vod_id": aid,
                "vod_name": name_show or name,
                "vod_pic": pic,
                "vod_remarks": remark,
            })
        return out

    def searchContent(self, key, quick=False, pg="1"):
        try:
            pg = int(pg or 1)
        except Exception:
            pg = 1
        url = ("%s/c/s/?q=%s&f=full&typeid=0&s=1&m=2&syn=yes&p=%d"
               % (HOST, quote(str(key or "")), pg))
        _log("搜索: %s" % url)
        try:
            lst = self._parse_search(self._get_text(url, referer=HOST + "/"))
        except Exception as e:
            _log("搜索失败: %s" % e)
            lst = []
        return self._ret({"list": lst, "page": pg,
                          "pagecount": pg + 1 if len(lst) >= 20 else pg})

    def searchVideoContent(self, key, quick=False, pg="1"):
        return self.searchContent(key, quick, pg)


# ============================ 本地自测（手机上不会走到） ============================
if __name__ == "__main__":
    s = Spider()
    s.init()
    print("== 分类", len(CATS))
    lst = s._category_list("664", 1, {})
    print("== 列表", len(lst), lst[0] if lst else None)
    if lst:
        aid = lst[0]["vod_id"]
        d = s.detailContent([aid])
        v = d["list"][0] if isinstance(d, dict) else d
        print("== 详情", v["vod_name"], "|", v["vod_play_from"], "|", v["vod_play_url"])
        if v["vod_play_url"]:
            pid = v["vod_play_url"].split("$")[-1]
            p = s.playerContent(v["vod_play_from"], pid)
            print("== 播放", p if isinstance(p, dict) else p)
