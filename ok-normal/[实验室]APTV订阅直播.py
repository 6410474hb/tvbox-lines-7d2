# -*- coding: utf-8 -*-
"""
APTV 订阅直播 (TVBox / OK 规范 Python 蜘蛛) [v3-1223]

背景：APTV 是 IPTV 订阅播放器外壳，无内置频道，频道全靠用户订阅。
本蜘蛛把 APTV 的订阅能力做成 TVBox py 形态：填 M3U/TXT 订阅地址，
分组=分类、台标、同名多流多线路、搜索、播放直链带请求头。
Xtream get.php 的 m3u 输出亦可。Stalker/EPG 不支持，如实标注。

ext 用法（任选其一）：
  ""   零配置预置订阅（本机服务在跑即自动出频道，不用手填）：
       本机iptv http://127.0.0.1:1905/interface.m3u
       （需 iptv-koreplay 服务在跑且频道更新完成，首次约数分钟）
       + iptv-org 中国区
       https://iptv-org.github.io/iptv/countries/cn.m3u（165 频道，
       github.io 网络不通时该订阅显示加载失败）
       + 本机咪咕 http://127.0.0.1:1234/m3u（需 migu 服务在跑）
  {"subs":[{"name":"我的订阅","url":"https://.../x.m3u",
            "ua":"可选","referer":"可选"}]}        多订阅
  {"sub":"https://.../x.m3u"} / {"url":"https://.../x.txt"}
  "https://.../a.m3u;https://.../b.txt"           多地址分号/换行分隔
  全局可选 "ua" / "referer" 作用于所有订阅。
"""

import base64
import json
import re
import threading
import time

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

try:
    from base.spider import Spider
except Exception:  # 本机测试时无宿主基类
    class Spider(object):
        def getProxyUrl(self):
            return ""


VERSION = "[v3-1223]"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
DEFAULT_SUBS = [
    {"name": "本机iptv",
     "url": "http://127.0.0.1:1905/interface.m3u", "ua": "", "referer": ""},
    {"name": "iptv-org中国区",
     "url": "https://iptv-org.github.io/iptv/countries/cn.m3u",
     "ua": "", "referer": ""},
    {"name": "本机咪咕",
     "url": "http://127.0.0.1:1234/m3u", "ua": "", "referer": ""},
]
DEFAULT_SUB = DEFAULT_SUBS[0]
REQ_TIMEOUT = 10
CACHE_TTL = 600
ERROR_CACHE_TTL = 30  # 本机服务未就绪(503/未启动)不长缓存，就绪后很快可见
PAGE_SIZE = 100
MAX_SUBS = 10


class Spider(Spider):
    def __init__(self):
        self.subs = [dict(x) for x in DEFAULT_SUBS]
        self.ext_empty = True
        self._cache = {}          # url -> (ts, channels, error)
        self._play = {}           # token -> (url, headers)
        self._lock = threading.Lock()
        self._session = None

    def getName(self):
        return "APTV订阅直播"

    def init(self, extend=""):
        try:
            subs, empty = self._parse_extend(extend)
            self.subs = subs[:MAX_SUBS] or [dict(x) for x in DEFAULT_SUBS]
            self.ext_empty = empty
        except Exception:
            self.subs = [dict(x) for x in DEFAULT_SUBS]
            self.ext_empty = True
        return None

    # ---------- ext ----------
    def _parse_extend(self, extend):
        text = str(extend or "").strip()
        if not text:
            return [dict(x) for x in DEFAULT_SUBS], True
        subs = []
        if text.startswith("{"):
            data = json.loads(text)
            gua = str(data.get("ua") or "")
            gref = str(data.get("referer") or data.get("referrer") or "")
            raw = data.get("subs") or data.get("subscriptions") or []
            if isinstance(raw, dict):
                raw = [raw]
            for i, item in enumerate(raw):
                if isinstance(item, str):
                    item = {"url": item}
                if not isinstance(item, dict):
                    continue
                url = str(item.get("url") or item.get("sub") or "").strip()
                if url:
                    subs.append({
                        "name": str(item.get("name") or "订阅%d" % (i + 1)),
                        "url": url,
                        "ua": str(item.get("ua") or gua),
                        "referer": str(item.get("referer")
                                       or item.get("referrer") or gref)})
            single = str(data.get("sub") or data.get("url") or "").strip()
            if single and not subs:
                subs.append({"name": str(data.get("name") or "我的订阅"),
                             "url": single, "ua": gua, "referer": gref})
            return subs, False
        for i, part in enumerate(re.split(r"[;\n]+", text)):
            part = part.strip()
            if not part:
                continue
            name, url = "", part
            if "$" in part and not part.lower().startswith("http"):
                name, url = part.split("$", 1)
            subs.append({"name": name.strip() or "订阅%d" % (i + 1),
                         "url": url.strip(), "ua": "", "referer": ""})
        return subs, False

    # ---------- 拉取与解析 ----------
    def _fetch(self, sub):
        headers = {"User-Agent": sub.get("ua") or UA}
        if sub.get("referer"):
            headers["Referer"] = sub["referer"]
        if requests is not None:
            if self._session is None:
                self._session = requests.Session()
            resp = self._session.get(sub["url"], headers=headers,
                                     timeout=REQ_TIMEOUT)
            resp.raise_for_status()
            return resp.content.decode("utf-8", "ignore")
        import urllib.request
        req = urllib.request.Request(sub["url"], headers=headers)
        with urllib.request.urlopen(req, timeout=REQ_TIMEOUT) as resp:
            return resp.read().decode("utf-8", "ignore")

    def _channels(self, sub):
        """返回 (channels, error)。channels: [{name,group,logo,lines}]"""
        now = time.time()
        with self._lock:
            hit = self._cache.get(sub["url"])
            if hit and now - hit[0] < (CACHE_TTL if hit[1]
                                       else ERROR_CACHE_TTL):
                return hit[1], hit[2]
        channels, error = [], ""
        try:
            channels = self._parse(self._fetch(sub), sub)
            if not channels:
                error = "订阅已拉取但未解析到频道"
        except Exception as exc:
            error = "订阅拉取失败：%s" % exc
        with self._lock:
            self._cache[sub["url"]] = (now, channels, error)
        return channels, error

    def _parse(self, text, sub):
        merged, order = {}, []

        def add(name, group, logo, url, ua, referer):
            name = (name or "").strip()
            url = (url or "").strip()
            if not name or not url:
                return
            key = name
            if key not in merged:
                merged[key] = {"name": name,
                               "group": (group or "未分组").strip() or "未分组",
                               "logo": (logo or "").strip(), "lines": []}
                order.append(key)
            ch = merged[key]
            if logo and not ch["logo"]:
                ch["logo"] = logo.strip()
            if url not in [ln["url"] for ln in ch["lines"]]:
                ch["lines"].append({
                    "url": url,
                    "ua": ua or sub.get("ua") or "",
                    "referer": referer or sub.get("referer") or ""})

        lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if "#EXTM3U" in text or "#EXTINF" in text:
            name = group = logo = ua = referer = ""
            for raw in lines:
                line = raw.strip()
                if line.startswith("#EXTINF"):
                    attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
                    logo = attrs.get("tvg-logo", "")
                    group = attrs.get("group-title", "")
                    name = line.rsplit(",", 1)[-1].strip() \
                        or attrs.get("tvg-name", "")
                    ua = referer = ""
                elif line.startswith("#EXTGRP:"):
                    group = line[8:].strip()
                elif line.startswith("#EXTVLCOPT:"):
                    opt = line[11:].strip()
                    if opt.lower().startswith("http-user-agent="):
                        ua = opt.split("=", 1)[1].strip()
                    elif opt.lower().startswith("http-referrer="):
                        referer = opt.split("=", 1)[1].strip()
                elif line and not line.startswith("#"):
                    add(name, group, logo, line, ua, referer)
                    name = logo = ua = referer = ""
        else:  # TXT: 分组,#genre# / 频道名,地址（多地址 # 分隔）
            group = "未分组"
            for raw in lines:
                line = raw.strip()
                if not line or "," not in line:
                    continue
                name, rest = line.split(",", 1)
                name, rest = name.strip(), rest.strip()
                if rest.lower().startswith("#genre#"):
                    group = name or "未分组"
                    continue
                for url in rest.split("#"):
                    add(name, group, "", url, "", "")
        return [merged[k] for k in order]

    # ---------- 分类 ----------
    def _all_groups(self):
        """[(tid, type_name, sub, group)]，订阅分组全保留。"""
        out = []
        multi = len(self.subs) > 1
        for si, sub in enumerate(self.subs):
            channels, error = self._channels(sub)
            groups = []
            for ch in channels:
                if ch["group"] not in groups:
                    groups.append(ch["group"])
            if not groups:
                label = ("%s · 加载失败" % sub["name"]) if multi else "加载失败"
                out.append(("%d|__err__" % si, label, sub, None))
                continue
            for group in groups:
                count = sum(1 for c in channels if c["group"] == group)
                label = ("%s · %s (%d)" % (sub["name"], group, count)
                         if multi else "%s (%d)" % (group, count))
                out.append(("%d|%s" % (si, group), label, sub, group))
        return out

    def _vod_id(self, si, name):
        token = base64.urlsafe_b64encode(name.encode("utf-8")).decode()
        return "%d|%s" % (si, token)

    def _vod_item(self, si, ch):
        return {
            "vod_id": self._vod_id(si, ch["name"]),
            "vod_name": ch["name"],
            "vod_pic": ch["logo"],
            "vod_remarks": "%s · %d线路" % (ch["group"], len(ch["lines"])),
        }

    def _prompt_card(self):
        return {
            "vod_id": "prompt",
            "vod_name": "ℹ 已预置 本机iptv + iptv-org中国区 + 本机咪咕订阅",
            "vod_pic": "",
            "vod_remarks": "ext 可填自己的 M3U/TXT 订阅替换",
        }

    # ---------- 宿主接口 ----------
    def homeContent(self, filter):
        groups = self._all_groups()
        result = {"class": [{"type_id": tid, "type_name": label}
                            for tid, label, _, _ in groups],
                  "filters": {}}
        items = []
        if self.ext_empty:
            items.append(self._prompt_card())
        for si, sub in enumerate(self.subs):
            channels, _ = self._channels(sub)
            items.extend(self._vod_item(si, ch) for ch in channels[:30])
            if len(items) >= 31:
                break
        result["list"] = items[:31]
        return result

    def homeVideoContent(self):
        return {"list": self.homeContent(False).get("list") or []}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        tid = str(tid or "")
        si_text, _, group = tid.partition("|")
        try:
            si = int(si_text)
            sub = self.subs[si]
        except Exception:
            return {"page": page, "pagecount": 1, "limit": 0, "total": 0,
                    "list": [], "msg": "分类无效"}
        channels, error = self._channels(sub)
        if group == "__err__" or not channels:
            items = [self._prompt_card()] if self.ext_empty else []
            return {"page": 1, "pagecount": 1, "limit": len(items),
                    "total": len(items), "list": items,
                    "msg": error or "订阅无频道"}
        picked = [c for c in channels if c["group"] == group]
        total = len(picked)
        pagecount = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
        start = (page - 1) * PAGE_SIZE
        items = [self._vod_item(si, c)
                 for c in picked[start:start + PAGE_SIZE]]
        return {"page": page, "pagecount": pagecount,
                "limit": len(items), "total": total, "list": items}

    def detailContent(self, ids):
        vid = str(ids[0]) if ids else ""
        if vid == "prompt":
            return {"list": [{
                "vod_id": "prompt", "vod_name": "APTV 订阅说明",
                "vod_pic": "", "vod_remarks": VERSION,
                "vod_content": (
                    "APTV 无内置频道，频道来自你的订阅。ext 填法："
                    "{\"subs\":[{\"name\":\"我的订阅\",\"url\":"
                    "\"https://.../x.m3u\"}]}，支持多订阅与 ua/referer；"
                    "ext 留空时零配置预置本机 iptv 订阅 "
                    "http://127.0.0.1:1905/interface.m3u（需 iptv 服务"
                    "在跑且频道更新完成，首次约数分钟；未就绪时显示"
                    "加载失败，就绪后重进即可）、iptv-org 中国区订阅 "
                    "https://iptv-org.github.io/iptv/countries/cn.m3u"
                    "（165 频道，含 http/失效/地区限制流，个别播不了"
                    "属流本身问题）与本机咪咕 "
                    "http://127.0.0.1:1234/m3u（需 migu 服务在跑）。"),
                "vod_play_from": "说明", "vod_play_url": "说明$prompt",
            }]}
        si_text, _, token = vid.partition("|")
        try:
            si = int(si_text)
            name = base64.urlsafe_b64decode(token.encode()).decode("utf-8")
            sub = self.subs[si]
        except Exception:
            return {"list": []}
        channels, _ = self._channels(sub)
        ch = next((c for c in channels if c["name"] == name), None)
        if ch is None:
            return {"list": []}
        froms, urls = [], []
        for i, line in enumerate(ch["lines"]):
            flag = "线路%d" % (i + 1)
            play_token = "%s#%d" % (vid, i)
            with self._lock:
                self._play[play_token] = (line["url"], line)
            froms.append(flag)
            urls.append("直播$%s" % play_token)
        return {"list": [{
            "vod_id": vid,
            "vod_name": ch["name"],
            "vod_pic": ch["logo"],
            "vod_remarks": "%s %s" % (ch["group"], VERSION),
            "vod_content": "订阅：%s\n分组：%s\n线路：%d" % (
                sub["name"], ch["group"], len(ch["lines"])),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }]}

    def searchContent(self, key, quick, pg="1"):
        keyword = str(key or "").strip().lower()
        if not keyword:
            return {"page": 1, "pagecount": 1, "limit": 0, "total": 0,
                    "list": []}
        items = []
        for si, sub in enumerate(self.subs):
            channels, _ = self._channels(sub)
            items.extend(self._vod_item(si, c) for c in channels
                         if keyword in c["name"].lower())
        return {"page": 1, "pagecount": 1, "limit": len(items),
                "total": len(items), "list": items}

    def playerContent(self, flag, id, vipFlags):
        token = str(id or "").strip()
        if token == "prompt":
            return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                    "msg": "请在 ext 填订阅地址"}
        with self._lock:
            hit = self._play.get(token)
        if hit is None:
            # 宿主重启后 token 失效：按 vid#序号重建
            vid, _, idx = token.rpartition("#")
            detail = self.detailContent([vid]) if vid else {"list": []}
            with self._lock:
                hit = self._play.get(token)
            if hit is None and not detail.get("list"):
                return {"parse": 0, "url": "", "header": {"User-Agent": UA},
                        "msg": "播放地址已失效，请重新打开频道"}
        url, line = hit
        headers = {"User-Agent": line.get("ua") or UA}
        if line.get("referer"):
            headers["Referer"] = line["referer"]
        return {"parse": 0, "url": url, "header": headers}

    def localProxy(self, param):
        return [404, "text/plain", "not found"]
