# coding: utf-8
"""
ofiii_tvbox.py — ofiii 直播代理（TVBox / FongMi / VodPlus Python 爬虫版）

用法（放到 VodPlus/localfiles_zhengli/live/ofiii.py）：
{
    "type": 3,
    "api": "../VodPlus/localfiles_zhengli/live/ofiii.py",
    "ext": {},
    "name": "ofiii",
    "key": "auto_xxxxxxxx"
}

ext 可选：
    {"slice_proxy": true}   # 切片是否走本地代理（默认 true，与原脚本一致）

两种用法同时支持：
  1) 直播源：liveContent() 返回 M3U 文本，每个频道地址是本地代理地址
  2) 点播站：首页分类=频道分组，点进去选频道播放

与原 ofiii.py 的区别：
  - 没有 HTTP 服务器 / token：播放器通过 getProxyUrl() 回调 localProxy()
  - 网络全部走 self.fetch()（由底层接管代理），不再自己建连接池、不再配置代理
  - 缓存放内存里，不写磁盘，不需要清理线程
"""
import base64
import json
import random
import re
import time
from urllib.parse import quote, unquote, urljoin

from base.spider import Spider as BaseSpider


# ============================
# 常量
# ============================
API_URL = "https://cdi.ofiii.com/ofiii_cdi/video/urls"
SITE_URL = "https://www.ofiii.com"
DEFAULT_BUILD_ID = "3ssBYSd7X7F1D9hQbCOoi"
EPG_URL = "https://raw.githubusercontent.com/myhomebox/EPG/refs/heads/main/output/ofiii.xml"

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0")

BROWSER_HEADERS = {
    "accept": "application/json, text/plain, */*",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "cache-control": "no-cache",
    "content-type": "text/plain",
    "origin": "https://www.ofiii.com",
    "pragma": "no-cache",
    "priority": "u=1, i",
    "referer": "https://www.ofiii.com/",
    "sec-ch-ua": '"Microsoft Edge";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-site",
    "user-agent": UA,
}

TS_HEADERS = {
    "accept": "*/*",
    "accept-language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "user-agent": UA,
    "accept-encoding": "identity",  # 不要 gzip，否则 TS 会损坏
}

LOGO = "https://cdn.jsdelivr.net/gh/wanglindl/TVlogo@main/img/%s.png"

# '頻道ID': ('頻道名稱', '台標URL', '分組名稱')
CHANNELS = {
    "4gtv-4gtv009": ("中天新聞台", LOGO % "CTI2", "新聞財經"),
    "4gtv-4gtv040": ("中視", LOGO % "CTV", "綜合其他"),
    "4gtv-4gtv041": ("華視", LOGO % "CTS", "綜合其他"),
    "4gtv-4gtv052": ("華視新聞", LOGO % "CTS1", "新聞財經"),
    "4gtv-4gtv074": ("中視新聞", LOGO % "CTV1", "新聞財經"),
    "4gtv-4gtv076": ("亞洲旅遊台", LOGO % "Asiatravel", "生活旅遊"),
    "4gtv-4gtv084": ("國會頻道1台", LOGO % "guohui1", "綜合其他"),
    "4gtv-4gtv085": ("國會頻道2台", LOGO % "guohui2", "綜合其他"),
    "4gtv-4gtv102": ("東森購物1台", LOGO % "EBC11", "綜合其他"),
    "4gtv-4gtv103": ("東森購物2台", LOGO % "EBC11", "綜合其他"),
    "4gtv-4gtv104": ("第1商業台", "https://p-cdnstatic.svc.litv.tv/pics/logo_litv_4gtv-4gtv104_tv.png", "新聞財經"),
    "4gtv-4gtv156": ("寰宇新聞台灣台", LOGO % "Global3", "新聞財經"),
    "4gtv-4gtv158": ("寰宇財經台", LOGO % "Global4", "新聞財經"),
    "litv-xinchuang01": ("龍華卡通台", LOGO % "LTV9", "兒童卡通"),
    "litv-xinchuang02": ("龍華洋片台", LOGO % "LTV2", "電影戲劇"),
    "litv-xinchuang03": ("龍華電影台", LOGO % "LTV1", "電影戲劇"),
    "litv-xinchuang11": ("龍華日韓台", LOGO % "LTV5", "電影戲劇"),
    "litv-longturn14": ("寰宇新聞台", LOGO % "Global2", "新聞財經"),
    "litv-xinchuang12": ("龍華偶像台", LOGO % "LTV6", "電影戲劇"),
    "litv-xinchuang18": ("龍華戲劇台", LOGO % "LTV4", "電影戲劇"),
    "litv-xinchuang19": ("SMART知識台", LOGO % "smarttv", "生活旅遊"),
    "litv-xinchuang20": ("ELTV生活英語台", LOGO % "ELTA7", "兒童卡通"),
    "litv-xinchuang21": ("龍華經典台", LOGO % "LTV7", "電影戲劇"),
    "litv-xinchuang22": ("台灣戲劇台", LOGO % "Taiwanxiju", "電影戲劇"),
    "litv-ftv16": ("好消息", LOGO % "GoodTV1", "綜合其他"),
    "litv-ftv17": ("好消息2台", LOGO % "GoodTV2", "綜合其他"),
    "iNEWS": ("三立新聞iNEWS", LOGO % "SET3", "新聞財經"),
}

M3U8_MIME = "application/vnd.apple.mpegurl"
BUILD_ID_TTL = 3600
PUID_TTL = 3600
TS_CACHE_TTL = 60
TS_CACHE_MAX = 24


# ============================
# 小工具
# ============================
def _b64e(text):
    return base64.urlsafe_b64encode(text.encode("utf-8")).decode("ascii").rstrip("=")


def _b64d(text):
    text = text + "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text.encode("ascii")).decode("utf-8")


def _device_id():
    r = random.randint
    return "%04x%04x-%04x-%04x-%04x-%04x%04x%04x" % (
        r(0, 0xffff), r(0, 0xffff), r(0, 0xffff),
        r(0, 0x0fff) | 0x4000, r(0, 0x3fff) | 0x8000,
        r(0, 0xffff), r(0, 0xffff), r(0, 0xffff))


def _one(v):
    """localProxy 的参数值可能是 str 或 list，统一取第一个字符串。"""
    if isinstance(v, (list, tuple)):
        v = v[0] if v else ""
    return v or ""


class Spider(BaseSpider):
    # ---------------- 生命周期 ----------------
    def getName(self):
        return "ofiii"

    def getDependence(self):
        return []

    def init(self, extend=""):
        opts = {}
        if isinstance(extend, dict):
            opts = extend
        elif isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                opts = json.loads(extend)
            except ValueError:
                opts = {}
        self.slice_proxy = bool(opts.get("slice_proxy", True))
        self._puid = None
        self._puid_exp = 0
        self._build_id = None
        self._build_exp = 0
        self._ts_cache = {}  # key -> (expire, bytes)

    def destroy(self):
        self._ts_cache = {}

    def isVideoFormat(self, url):
        return bool(re.search(r"\.(m3u8|mp4|ts)(\?|$)", url or "", re.I))

    def manualVideoCheck(self):
        return False

    # ---------------- 直播源 ----------------
    def liveContent(self, url):
        lines = ['#EXTM3U x-tvg-url="%s"' % EPG_URL]
        for cid, (name, logo, group) in CHANNELS.items():
            lines.append('#EXTINF:-1 tvg-id="%s" tvg-name="%s" tvg-logo="%s" group-title="%s",%s'
                         % (name, name, logo, group, name))
            lines.append(self._play_url(cid))
        return "\n".join(lines) + "\n"

    # ---------------- 点播站形式 ----------------
    def homeContent(self, filter):
        groups = []
        for _, (_, _, g) in CHANNELS.items():
            if g not in groups:
                groups.append(g)
        classes = [{"type_id": "all", "type_name": "全部"}]
        classes += [{"type_id": g, "type_name": g} for g in groups]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        return {"list": self._vod_list(None)}

    def categoryContent(self, tid, pg, filter, extend):
        items = self._vod_list(tid)
        # 频道数量很少，一页返回全部
        return {"list": items if str(pg or "1") == "1" else [],
                "page": int(pg or 1), "pagecount": 1,
                "limit": len(items), "total": len(items)}

    def detailContent(self, ids):
        out = []
        for cid in ids:
            base_id = cid.split("@@", 1)[0]
            if base_id not in CHANNELS:
                continue
            name, logo, group = CHANNELS[base_id]
            out.append({
                "vod_id": cid, "vod_name": name, "vod_pic": logo,
                "type_name": group, "vod_play_from": "ofiii",
                "vod_play_url": "直播$" + cid,
            })
        return {"list": out}

    def searchContent(self, key, quick, pg="1"):
        key = (key or "").strip().lower()
        items = [v for v in self._vod_list(None)
                 if key and key in v["vod_name"].lower()]
        return {"list": items, "page": 1}

    def playerContent(self, flag, id, vipFlags):
        cid = id.split("@@", 1)[0]
        if cid not in CHANNELS:
            return {"parse": 0, "url": ""}
        # 返回本地代理地址，由 localProxy 去官网取流并改写
        return {"parse": 0, "url": self._play_url(id), "header": {"user-agent": UA}}

    # ---------------- 本地代理（核心） ----------------
    def localProxy(self, param):
        try:
            ts = _one(param.get("ts"))
            if ts:
                return self._proxy_ts(_b64d(ts))
            cid = _one(param.get("id"))
            program_id = ""
            if "@@" in cid:
                cid, program_id = cid.split("@@", 1)
            if not cid:
                return [400, "text/plain", "missing id", {}]
            return self._proxy_channel(cid, program_id)
        except Exception as e:
            self.log({"action": "localProxy_fail", "error": repr(e)})
            return [500, "text/plain", "error: %r" % e, {}]

    # ============================
    # 内部实现
    # ============================
    def _purl(self, **kw):
        base = self.getProxyUrl()
        sep = "&" if "?" in base else "?"
        return base + sep + "&".join("%s=%s" % (k, quote(str(v), safe="@")) for k, v in kw.items())

    def _play_url(self, cid):
        return self._purl(id=cid)

    def _vod_list(self, group):
        out = []
        for cid, (name, logo, g) in CHANNELS.items():
            if group in (None, "", "all") or g == group:
                out.append({"vod_id": cid, "vod_name": name, "vod_pic": logo, "vod_remarks": g})
        return out

    def _get(self, url, headers=None, timeout=10):
        """GET，仅 200/206 返回 Response，其余返回 None。"""
        try:
            r = self.fetch(url, headers=headers or BROWSER_HEADERS, timeout=timeout)
        except Exception as e:
            self.log({"action": "fetch_fail", "url": url, "error": repr(e)})
            return None
        if r is None or r.status_code not in (200, 206):
            return None
        return r

    def _get_puid(self):
        now = time.time()
        if not self._puid or now > self._puid_exp:
            self._puid = _device_id()
            self._puid_exp = now + PUID_TTL
        return self._puid

    def _get_build_id(self):
        now = time.time()
        if self._build_id and now < self._build_exp:
            return self._build_id
        bid = DEFAULT_BUILD_ID
        r = self._get(SITE_URL + "/channel/watch/litv-xinchuang22", {
            "user-agent": UA, "referer": SITE_URL + "/", "origin": SITE_URL})
        if r is not None:
            text = r.text or ""
            m = (re.search(r"_next/static/([^/]+)/_buildManifest\.js", text)
                 or re.search(r'"buildId":"([^"]+)"', text))
            if m:
                bid = m.group(1)
        self._build_id, self._build_exp = bid, now + BUILD_ID_TTL
        return bid

    @staticmethod
    def _pick_program(programs, program_id):
        if program_id:
            for p in programs:
                if p.get("asset_id") == program_id:
                    return p["asset_id"]
        now = int(time.time() * 1000)
        for p in programs:
            start = p.get("p_start") or 0
            end = p.get("p_end")
            if end is None:
                end = 2 ** 63 - 1
            if start <= now <= end:
                return p.get("asset_id", "")
        return programs[0].get("asset_id", "") if programs else ""

    def _live_play_url(self, cid):
        url = ("%s?device_type=pc&device_id=%s&media_type=channel&asset_id=%s&_t=%d"
               "&project_num=OFWEB00&puid=%s" % (API_URL, _device_id(), cid, int(time.time()), self._get_puid()))
        r = self._get(url)
        if r is None:
            return ""
        urls = (r.json() or {}).get("asset_urls") or []
        return urls[0] if urls else ""

    def _vod_play_url(self, cid, program_id):
        jurl = "%s/_next/data/%s/channel/watch/%s.json" % (SITE_URL, self._get_build_id(), cid)
        r = self._get(jurl)
        if r is None:
            return ""
        try:
            programs = r.json()["pageProps"]["channel"]["vod_channel_schedule"]["programs"]
        except (KeyError, TypeError, ValueError):
            programs = []
        asset = self._pick_program(programs, program_id)
        if not asset:
            return ""
        url = ("%s?device_type=pc&device_id=%s&media_type=playout-channel&asset_id=%s"
               "%%23%s&project_num=OFWEB00&puid=%s"
               % (API_URL, _device_id(), cid, asset, self._get_puid()))
        r = self._get(url)
        if r is None:
            return ""
        urls = (r.json() or {}).get("asset_urls") or []
        return urls[0] if urls else ""

    def _proxy_channel(self, cid, program_id=""):
        if cid not in CHANNELS:
            return [404, "text/plain", "channel not found", {}]
        # ofiii 开头的是点播频道，其余是直播频道
        if cid.startswith("ofiii"):
            play_url = self._vod_play_url(cid, program_id)
        else:
            play_url = self._live_play_url(cid)
        if not play_url.startswith(("http://", "https://")):
            return [503, "text/plain", "no play url", {}]
        text = self._build_playlist(play_url)
        if not text:
            return [502, "text/plain", "playlist failed", {}]
        return [200, M3U8_MIME, text, {"Cache-Control": "no-store"}]

    def _build_playlist(self, m3u8_url):
        """取主清单 → 选最高码率 → 取子清单 → 改写切片地址。"""
        r = self._get(m3u8_url)
        if r is None:
            return ""
        master = r.text or ""
        playlist_url, playlist = m3u8_url, master

        if "#EXT-X-STREAM-INF" in master:
            best_bw, best_uri = -1, ""
            lines = master.splitlines()
            for i, line in enumerate(lines):
                if not line.startswith("#EXT-X-STREAM-INF"):
                    continue
                m = re.search(r"BANDWIDTH=(\d+)", line)
                bw = int(m.group(1)) if m else 0
                for nxt in lines[i + 1:]:
                    nxt = nxt.strip()
                    if nxt and not nxt.startswith("#"):
                        if bw > best_bw:
                            best_bw, best_uri = bw, nxt
                        break
            if not best_uri:
                return ""
            playlist_url = urljoin(m3u8_url, best_uri)
            r2 = self._get(playlist_url)
            if r2 is None:
                return ""
            playlist = r2.text or ""

        return self._rewrite(playlist, playlist_url)

    def _rewrite(self, playlist, base):
        out = []
        for line in playlist.splitlines():
            s = line.strip()
            if not s:
                out.append(line)
            elif s.startswith("#"):
                # KEY / MAP 里的 URI 转绝对地址
                out.append(re.sub(r'URI="([^"]+)"',
                                  lambda m: 'URI="%s"' % urljoin(base, m.group(1)), line))
            else:
                absu = urljoin(base, s)
                if self.slice_proxy and ".m3u8" not in absu.split("?")[0]:
                    out.append(self._purl(ts=_b64e(absu)))
                else:
                    out.append(absu)
        return "\n".join(out) + "\n"

    def _proxy_ts(self, ts_url):
        now = time.time()
        hit = self._ts_cache.get(ts_url)
        if hit and hit[0] > now:
            return [200, "video/MP2T", hit[1], {"X-Cache": "HIT"}]
        r = self._get(ts_url, TS_HEADERS, timeout=15)
        if r is None:
            return [502, "text/plain", "ts fetch failed", {}]
        body = r.content
        # 小缓存：同一个切片被重复请求时不再回源
        if len(self._ts_cache) >= TS_CACHE_MAX:
            for k in [k for k, v in self._ts_cache.items() if v[0] <= now] or list(self._ts_cache)[:8]:
                self._ts_cache.pop(k, None)
        self._ts_cache[ts_url] = (now + TS_CACHE_TTL, body)
        return [200, "video/MP2T", body, {"X-Cache": "MISS"}]
