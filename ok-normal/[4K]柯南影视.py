#coding=utf-8
#!/usr/bin/python
"""
柯南影视（knvod.com）TVBox Python 爬虫源 v38（精简版）
按《写源技能 × 遮天法融合版 v2.0》标准编写：
  - 模式 A 基类（继承 base.spider），十二大接口全实现（含
    getDependence）；配置中心 DEFAULT_CONFIG 驱动全部路径，
    代码内不硬编码 API 路径；
  - 九秘以独立模块内置：临（请求头/UA/备用分类/域名候选）、
    兵（Base64+JS escape 解密）、斗（BS4 定位 + 正则提取双路）、
    者（重试分级 + 域名候选降级）、皆（m3u8 清洗）、阵（海报
    代理）、列（防盗链头）、前（播放提取多层策略）、行（随机
    延迟，默认关）；逆字秘本站不适用，enabled=False 保留；
  - RealmAutoRouter 结论：MacCMS v10 HTML 直出、无 SPA、
    无签名/加密墙 → 轮海境；
  - 数据协议：vod_play_from 用 $$$ 分线路，vod_play_url 用
    # 分集、$ 分集名与地址；全部 vod 字段为字符串（本壳 Gson
    按 String 解析，list 值会整单拒收）；playerContent 的
    header 恒为字典，m3u8 直链带 format；localProxy 返回
    [状态码, MIME, body] 三元组、失败映射 404。
  - 显式偏差：filters 按标准备好但 enable_filters 默认关
    （本壳曾因首页下发 filters 丢分类），ext 可开。

站点定案（存档三页 + 盒上实证）：MacCMS v10 + Ds3 模板；
分类 1=电影 2=连续剧 3=动漫 4=综艺；/vshow/ 12 段式，每页
40 条（盒上降级页为转义变体，列表解析含整页去转义兜底）；
详情线路选项卡与集数块按 DOM 顺序配对；搜索首页走
/search/…?wd=、翻页走 index.php 原生路由。

播放协议（2026-11-19 抓包定案）：令牌型线路走网关——
ppy.php?url=令牌&next=//&title=短标题（短标题 = 页面
<title> 以 '-' 截断首段）取 var config（url/pbgjz/dmkey/
next；原文带尾随逗号，解析前剥除），POST 同源 /kk.php
换址（体为紧凑 JSON，key=sha256(整点秒+"knvod")，三整点
偏移以拿到 vip 为准）；响应 url 字段是图片诱饵（数十段
JPG 短列表），真链在 vip（NB.php）：NB 直回完整播放列表，
分片为 .png 伪装 TS（PNG 头 + TS），经本源 localProxy
剥头播放（type=nbm3u8/nbseg）；诱饵判据 = 全图片分片且
段数<60 或总时长<300 秒。playerconfig.js 全部播放器
parse 为空，无站点解析路线。线路组按名称清晰度分档排序
（line_sort 配置：4K → 蓝光/超清 → 高清 → 标清 → 其他）。

诊断：搜索 kndiag 出样本全链报告（分类/线路/config 键/
换址三偏移与完整响应体/判定）。

v38 精简（行为等价，2026-11-19）：删除 v19–v28 考古层
（jsjiami 去混淆 unmask 全套、网关 JS 深挖/扫描/解剖、
网关二跳、令牌字典硬解）与逐版变更日志；上述路径从未在
盒上产出可用结果，现行播放链（解析/换址/vip/剥头/排序）
一字未动，自检与真数据回归全过（见交付说明）。
"""

import base64
import binascii
import hashlib
import zlib
import copy
import html as _html
import json
import random
import re
import sys
import time
from urllib.parse import quote, unquote, urljoin, urlsplit

import requests

try:
    from curl_cffi.requests import Session as _CffiSession
except ImportError:
    _CffiSession = None  # 无指纹库时回退 requests（沙箱即此路）

sys.path.append('..')
try:
    from base.spider import Spider as _HostSpider
except ImportError:  # 沙箱自检环境无宿主基类时用空桩（壳内走真实 base）

    class _HostSpider:
        def __init__(self):
            pass

        def init(self, extend=""):
            pass

        def getName(self):
            return ""

        def destroy(self):
            return None


# ==================== 配置中心（遮天法 DEFAULT_CONFIG） ====================
DEFAULT_CONFIG = {
    # ── 基础信息 ──
    "name": "柯南影视",
    "host": "https://www.knvod.com",
    "api_base": "",
    # ── 域名候选（临字秘·多域轮询，主域故障时按序切换）──
    "domain_candidates": ["https://www.knvod.com", "https://www.knvod.me"],
    # ── API 端点映射（铁律 5：路径只许出现在配置里）──
    "endpoints": {
        "home": "/",
        "category": "/vshow/{seg}.html",
        "detail": "/vdetail/{id}.html",
        "play": "/vplay/{pid}.html",
        "search": "/search/-------------.html?wd={wd}",
        "search_page": "/index.php/vod/search/wd/{wd}/page/{pg}.html",
        "player_config": "/static/js/playerconfig.js",
        "player_config_alt": "/static/ds3/js/playerconfig.js",
    },
    # ── /vshow/ 12 段式段位（存档实证）──
    "show_segments": {"count": 12, "tid": 0, "area": 1, "by": 2,
                      "class": 3, "lang": 4, "page": 8, "year": 11},
    # ── 分页 ──
    "pagination": {"page_size": 40, "page_start": 1},
    # ── 斗字秘·解析配置（BS4 定位块 + 正则提字段，无 BS4 时纯正则）──
    "parsing": {
        "use_bs4": True,
        "fallback_regex": True,
        "list_block_class": "public-list-box",
        "detail_block_class": "anthology-list-box",
    },
    # ── 兵字秘·加密配置（本站为 player_aaaa 的 Base64/escape，非 AES）──
    "encryption": {"enabled": False, "type": "maccms-escape",
                   "key": "", "iv": ""},
    # ── 皆字秘·m3u8 清洗 ──
    "m3u8_clean": {"enabled": True,
                   "ad_keywords": ["ad", "ads", "advert", "preroll", "片头",
                                   "广告", "/gg/", "banner", "promo",
                                   "casino", "博彩", "充值", "slot", "sponsor"]},
    # ── 者字秘·重试与容错 ──
    "retry": {"max_retries": 2, "backoff_factor": 0.5, "timeout": 15,
              "allow_downgrade": True},
    # ── 行字秘·延迟控制 ──
    "delay": {"enabled": False, "min_seconds": 0.3, "max_seconds": 1.0},
    # ── 前字秘·播放提取（多层策略，按序尝试；player_aaaa 层用专用提取器）──
    "player_extract": {"layers": [
        {"name": "player_aaaa变量", "pattern": ""},
        {"name": "video标签src", "pattern": r"""<video[^>]*src=['"]([^'"]+)['"]"""},
        {"name": "source标签src", "pattern": r"""<source[^>]*src=['"]([^'"]+)['"]"""},
        {"name": "iframe标签src", "pattern": r"""<iframe[^>]*src=['"]([^'"]+)['"]"""},
        {"name": "m3u8直链", "pattern": r"""(https?://[^\s"'<>]+\.m3u8[^\s"'<>]*)"""},
        {"name": "mp4直链", "pattern": r"""(https?://[^\s"'<>]+\.mp4[^\s"'<>]*)"""},
        {"name": "JS变量url", "pattern": r"""var\s+(?:video_)?url\s*=\s*['"]([^'"]+)['"]"""},
        {"name": "playurl变量", "pattern": r"""playurl\s*=\s*['"]([^'"]+)['"]"""},
        {"name": "file变量", "pattern": r"""file\s*=\s*['"]([^'"]+)['"]"""},
        {"name": "url参数", "pattern": r"""['"]url['"]\s*:\s*['"](https?://[^'"]+)['"]"""},
    ]},
    # ── 逆字秘（本站不适用，保留配置段）──
    "protobuf": {"enabled": False, "endpoint": ""},
    "signature": {"enabled": False, "type": "md5", "secret_key": ""},
    # ── 备用分类（临字秘 fallback，站点分类实证）──
    "fallback_classes": [
        {"type_id": "1", "type_name": "电影"},
        {"type_id": "2", "type_name": "连续剧"},
        {"type_id": "3", "type_name": "动漫"},
        {"type_id": "4", "type_name": "综艺"},
    ],
    # ── 筛选开关与筛选器（标准 6.2 结构；默认关，见文件头偏差说明）──
    "enable_filters": False,
    "filter": {
        "1": [
            {"key": "area", "name": "地区", "init": "", "value": [
                {"n": "全部", "v": ""}, {"n": "大陆", "v": "大陆"},
                {"n": "港台", "v": "港台"}, {"n": "美国", "v": "美国"},
                {"n": "韩国", "v": "韩国"}, {"n": "日本", "v": "日本"},
                {"n": "英国", "v": "英国"}, {"n": "法国", "v": "法国"},
                {"n": "泰国", "v": "泰国"}, {"n": "印度", "v": "印度"}]},
            {"key": "class", "name": "类型", "init": "", "value": [
                {"n": "全部", "v": ""}, {"n": "剧情", "v": "剧情"},
                {"n": "动作", "v": "动作"}, {"n": "喜剧", "v": "喜剧"},
                {"n": "爱情", "v": "爱情"}, {"n": "科幻", "v": "科幻"},
                {"n": "恐怖", "v": "恐怖"}, {"n": "奇幻", "v": "奇幻"},
                {"n": "动画", "v": "动画"}, {"n": "冒险", "v": "冒险"},
                {"n": "战争", "v": "战争"}, {"n": "武侠", "v": "武侠"},
                {"n": "犯罪", "v": "犯罪"}, {"n": "警匪", "v": "警匪"}]},
            {"key": "lang", "name": "语言", "init": "", "value": [
                {"n": "全部", "v": ""}, {"n": "国语", "v": "国语"},
                {"n": "日语", "v": "日语"}, {"n": "泰语", "v": "泰语"}]},
            {"key": "by", "name": "排序", "init": "", "value": [
                {"n": "时间", "v": "time"}, {"n": "人气", "v": "hits"},
                {"n": "评分", "v": "score"}]},
            {"key": "year", "name": "年份", "init": "", "value": [
                {"n": "全部", "v": ""}] + [
                {"n": str(y), "v": str(y)} for y in range(2026, 2009, -1)]},
        ]
    },
    # ── 请求头（铁律 1：内部双引号已转义）──
    "headers": {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/json, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
        "sec-ch-ua": "\"Chromium\";v=\"129\", \"Not=A?Brand\";v=\"8\"",
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": "\"Windows\"",
        "Upgrade-Insecure-Requests": "1",
    },
    # ── UA 池（临字秘/行字秘·轮换）──
    "ua_pool": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    ],
    # ── 传输层（者字秘·TLS 指纹：curl_cffi 冒充 Chrome 优先）──
    "transport": {"impersonate": "chrome"},
    # ── 线路排序（v35）：按线路名关键词分档，档内保持原序；
    #    无关键词线路成组置后。ext 可覆盖 tiers 或 enabled 关 ──
    "line_sort": {"enabled": True,
                  "tiers": [["4K", "2160"],
                            ["蓝光", "1080", "超清", "1440", "2K"],
                            ["高清", "720", "HD"],
                            ["标清", "普清", "流畅", "480"]]},
    # ── 前字秘·播放网关（令牌型线路拼装；前缀来自用户浏览器存档
    #    实证，ext 的 gateway_prefix 可覆盖为新前缀）──
    "gateway": {"prefixes": ["https://xn--ewr.211997.xyz/ppy.php?url="],
                "exchange_path": "/kk.php",
                "salt": "knvod",
                "mobile_ua": ("Mozilla/5.0 (Linux; Android 12; "
                              "HarmonyOS; TAS-AN00; "
                              "HMSCore 6.16.4.362) "
                              "AppleWebKit/537.36 (KHTML, like "
                              "Gecko) Chrome/132.0.6834.79 "
                              "HuaweiBrowser/17.9.2.302 Mobile "
                              "Safari/537.36"),
                "client_hints": {
                    "sec-ch-ua": ('"Not A(Brand";v="8", '
                                  '"Chromium";v="132", '
                                  '"HuaweiBrowser";v="132"'),
                    "sec-ch-ua-mobile": "?1",
                    "sec-ch-ua-platform": '"Android"'},
                "nav_headers": {
                    "Upgrade-Insecure-Requests": "1",
                    "Accept": ("text/html,application/xhtml+xml,"
                               "application/xml;q=0.9,image/avif,"
                               "image/webp,image/apng,*/*;q=0.8,"
                               "application/signed-exchange;"
                               "v=b3;q=0.7"),
                    "Sec-Fetch-Site": "cross-site",
                    "Sec-Fetch-Mode": "navigate",
                    "Sec-Fetch-Dest": "iframe",
                    "Accept-Language":
                        "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"},
                "post_headers": {
                    "Sec-Fetch-Site": "same-origin",
                    "Sec-Fetch-Mode": "cors",
                    "Sec-Fetch-Dest": "empty",
                    "Accept-Language":
                        "zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7"}},
    # ── 路由判定（RealmAutoRouter 特征扫描结论）──
    "realm": {"name": "轮海", "cms_type": "MacCMS v10",
              "features": {"maccms": True, "modern_spa": False,
                           "signature_wall": False, "encrypt_wall": False}},
    "debug": False,
}

# 配置字典（标准 6.2/6.3 口径：filter 与 player 配置）
config = {
    "player": {},
    "filter": DEFAULT_CONFIG["filter"],
}

MEDIA_RE = re.compile(r"\.(m3u8|mp4|flv|mp3|m4a|mkv|ts)(\?|$)", re.I)


def _s(v):
    """统一字符串化（详情字段恒为 str，防壳按 String 解析拒收）。"""
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return ",".join(str(x) for x in v if str(x) != "")
    return str(v)


def _clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", str(text))
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _is_media(url):
    return bool(url) and (bool(MEDIA_RE.search(url)) or ".m3u8" in url)


# ==================== 临字秘·基础架构 ====================
class LinZiMi:
    """域名候选 / UA 轮换 / 请求头构建 / 备用分类。"""

    @staticmethod
    def random_ua(cfg):
        pool = cfg.get("ua_pool") or []
        if pool:
            return random.choice(pool)
        return cfg.get("headers", {}).get("User-Agent", "")

    @staticmethod
    def build_headers(cfg, extra=None):
        headers = dict(cfg.get("headers", {}))
        headers["User-Agent"] = LinZiMi.random_ua(cfg)
        if extra:
            headers.update(extra)
        return headers

    @staticmethod
    def fallback_classes(cfg):
        return [dict(c) for c in cfg.get("fallback_classes", [])]


# ==================== 兵字秘·解密 ====================
class BingZiMi:
    """Base64 解码 + JS escape 还原（MacCMS player_aaaa 的 encrypt 体系）。"""

    @staticmethod
    def js_unescape(text):
        if not text:
            return ""

        def _u(m):
            try:
                return chr(int(m.group(1), 16))
            except ValueError:
                return m.group(0)

        text = re.sub(r"%u([0-9a-fA-F]{4})", _u, text)

        def _x(m):
            try:
                return chr(int(m.group(1), 16))
            except ValueError:
                return m.group(0)

        return re.sub(r"%([0-9a-fA-F]{2})", _x, text)

    @staticmethod
    def _zlib_try(raw):
        for wbits in (zlib.MAX_WBITS, -15):
            try:
                out = zlib.decompress(raw, wbits)
                return out.decode("utf-8", "ignore").strip(), ""
            except zlib.error as e:
                last = str(e)
        try:
            out = zlib.decompressobj().decompress(raw)
            text = out.decode("utf-8", "ignore").strip()
            if "http" in text:
                return text, ""
        except zlib.error as e:
            last = str(e)
        return "", last

    @staticmethod
    def _b64_try(s):
        for decoder in (base64.urlsafe_b64decode, base64.b64decode):
            try:
                return decoder(s + "=" * (-len(s) % 4))
            except (ValueError, TypeError):
                continue
        return None

    @staticmethod
    def decode_token_url(value, explain=None):
        """eJw 令牌多策略解码：整串/最长 Base64 段/双层 Base64/字节逆序，
        每路再试 zlib 解压。explain 为列表时回填各路结果供诊断。"""
        s = (value or "").strip()
        candidates = []
        if re.fullmatch(r"eJ[A-Za-z0-9_\-+/]{16,}={0,2}", s):
            candidates.append(("整串", s))
        runs = re.findall(r"eJ[A-Za-z0-9_\-+/]{16,}={0,2}", s)
        if runs and runs[0] != s:
            candidates.append(("最长段", max(runs, key=len)))
        for label, cand in candidates:
            raw = BingZiMi._b64_try(cand)
            if raw is None:
                if explain is not None:
                    explain.append(f"{label}: b64失败")
                continue
            text, err = BingZiMi._zlib_try(raw)
            if text:
                if explain is not None:
                    explain.append(f"{label}: zlib成功")
                return text
            if explain is not None:
                explain.append(f"{label}: zlib失败({err[:40]}) head={raw[:4].hex()}")
            # 双层 Base64：raw 本身是 ASCII 的 Base64 文本时再解一层
            try:
                inner_s = raw.decode("ascii").strip()
            except UnicodeDecodeError:
                inner_s = ""
            if inner_s and re.fullmatch(r"[A-Za-z0-9_\-+/]{16,}={0,2}", inner_s):
                raw2 = BingZiMi._b64_try(inner_s)
                if raw2:
                    text2, err2 = BingZiMi._zlib_try(raw2)
                    if text2:
                        if explain is not None:
                            explain.append(f"{label}+双层b64: 成功")
                        return text2
                    if explain is not None:
                        explain.append(f"{label}+双层b64: zlib失败({err2[:40]})")
            # 字节逆序后再解压（个别网关的廉价混淆）
            text3, _e3 = BingZiMi._zlib_try(raw[::-1])
            if text3:
                if explain is not None:
                    explain.append(f"{label}+逆序: 成功")
                return text3
        return ""

    @staticmethod
    def decode_player_url(raw, encrypt):
        url = raw or ""
        try:
            enc = int(encrypt or 0)
        except (TypeError, ValueError):
            enc = 0
        try:
            if enc == 1:
                url = BingZiMi.js_unescape(url)
            elif enc == 2:
                url = BingZiMi.js_unescape(
                    base64.b64decode(url).decode("utf-8", "ignore"))
        except (ValueError, TypeError) as e:
            print(f"[KN][兵字秘] url decode failed encrypt={enc}: {e}")
            return raw or ""
        if url.startswith("//"):
            url = "https:" + url
        return url


# ==================== 斗字秘·解析（BS4 定位 + 正则提取） ====================
class DouZiMi:
    """列表/详情解析。BS4 可用时用 BS4 切块、块内正则提字段；
    无 BS4 或 BS4 异常时纯正则（fallback_regex），两路输出一致。"""

    @staticmethod
    def _split_blocks_bs4(page_html, block_class):
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            return None  # None 表示 BS4 不可用（区别于找到 0 块）
        try:
            soup = BeautifulSoup(page_html, "html.parser")
            return [str(d) for d in soup.find_all(
                "div", class_=lambda c: bool(c) and block_class in c)]
        except Exception as e:
            print(f"[KN][斗字秘] BS4 split failed ({block_class}): {e}")
            return []

    @staticmethod
    def _split_blocks_regex(page_html, block_class):
        return re.findall(
            re.escape(block_class) + r'.*?(?=' + re.escape(block_class) + r'|\Z)',
            page_html, re.S)

    @staticmethod
    def _item_from_block(blk):
        vid, tag = None, ""
        for pat in (r'<a[^>]*?/vdetail/(\d+)\.html[^>]*>',
                    r'<a[^>]*?/detail/(\d+)\.html[^>]*>',
                    r'<a[^>]*?/vod/detail/id/(\d+)[^>]*>',
                    r'<a[^>]*?/detail/id/(\d+)[^>]*>'):
            ma = re.search(pat, blk)
            if ma:
                vid, tag = ma.group(1), ma.group(0)
                break
        if not vid:
            md = re.search(r'data-(?:id|vod)="(\d+)"', blk)
            if md:
                vid = md.group(1)
        if not vid:
            return None
        name = ""
        mt = re.search(r'title="([^"]*)"', tag) or re.search(r"title='([^']*)'", tag)
        if mt:
            name = _clean(mt.group(1))
        if not name and tag:
            pos = blk.find(tag)
            if pos >= 0:
                mt2 = re.match(r'(.*?)</a>', blk[pos + len(tag):], re.S)
                if mt2:
                    name = _clean(mt2.group(1))
        if not name:
            mspan = re.search(r'class="time-title[^"]*"[^>]*>([^<]+)<', blk)
            if mspan:
                name = _clean(mspan.group(1))
        pic = ""
        mp = (re.search(r'data-src="([^"]+)"', blk)
              or re.search(r"data-src='([^']+)'", blk)
              or re.search(r'data-original="([^"]+)"', blk))
        if mp:
            pic = mp.group(1)
        if pic.startswith("//"):
            pic = "https:" + pic
        mr = re.search(r'public-list-prb[^>]*>(.*?)</span>', blk, re.S)
        return {"vod_id": vid, "vod_name": name, "vod_pic": pic,
                "vod_remarks": _clean(mr.group(1)) if mr else ""}

    @staticmethod
    def _items_from_blocks(blocks):
        items, seen = [], set()
        for blk in blocks or []:
            try:
                it = DouZiMi._item_from_block(blk)
            except (ValueError, IndexError, AttributeError) as e:
                print(f"[KN][斗字秘] single list item failed: {e}")
                continue  # 单条失败不中断整页（验证清单）
            if it and it["vod_id"] not in seen:
                seen.add(it["vod_id"])
                items.append(it)
        return items

    @staticmethod
    def _items_from_page(page_html):
        items, seen = [], set()
        pat = (r'<a[^>]*?(?:/vdetail/|/detail/)(\d+)\.html[^>]*>'
               r'|<a[^>]*?/(?:vod/detail/id|detail/id)/(\d+)[^>]*>')
        for m in re.finditer(pat, page_html):
            vid = m.group(1) or m.group(2)
            if not vid or vid in seen:
                continue
            seen.add(vid)
            mt = (re.search(r'title="([^"]*)"', m.group(0))
                  or re.search(r"title='([^']*)'", m.group(0)))
            items.append({"vod_id": vid,
                          "vod_name": _clean(mt.group(1)) if mt else "",
                          "vod_pic": "", "vod_remarks": ""})
        return items

    @staticmethod
    def parse_list_items(page_html, cfg):
        items = DouZiMi._parse_list_core(page_html, cfg)
        if not items and page_html and '\\"' in page_html:
            # 降级页为转义形态：整页去转义一层再解析（与播放页同源问题）
            items = DouZiMi._parse_list_core(
                QianZiMi._js_unescape_str(page_html), cfg)
        return items

    @staticmethod
    def _parse_list_core(page_html, cfg):
        if not page_html:
            return []
        block_class = cfg.get("parsing", {}).get("list_block_class",
                                                 "public-list-box")
        best = DouZiMi._items_from_blocks(
            DouZiMi._split_blocks_regex(page_html, block_class))
        bs4_blocks = DouZiMi._split_blocks_bs4(page_html, block_class)
        if bs4_blocks:
            alt = DouZiMi._items_from_blocks(bs4_blocks)
            if len(alt) > len(best):
                best = alt
        if not best:
            best = DouZiMi._items_from_page(page_html)
        return best

    @staticmethod
    def list_debug(page_html, cfg):
        """诊断用：三路解析各自的块数/条数，定位是哪一路失效。"""
        block_class = cfg.get("parsing", {}).get("list_block_class",
                                                 "public-list-box")
        re_blocks = DouZiMi._split_blocks_regex(page_html or "", block_class)
        bs4_blocks = DouZiMi._split_blocks_bs4(page_html or "", block_class)
        return {
            "bs4_ok": bs4_blocks is not None,
            "bs4_blocks": len(bs4_blocks or []),
            "bs4_items": len(DouZiMi._items_from_blocks(bs4_blocks)),
            "re_blocks": len(re_blocks),
            "re_items": len(DouZiMi._items_from_blocks(re_blocks)),
            "page_items": len(DouZiMi._items_from_page(page_html or "")),
        }

    @staticmethod
    def parse_detail(page_html, vid):
        vod, names, sources = DouZiMi._parse_detail_core(page_html, vid)
        if not sources and page_html and '\\"' in page_html:
            vod2, names2, sources2 = DouZiMi._parse_detail_core(
                QianZiMi._js_unescape_str(page_html), vid)
            if sources2:
                return vod2, names2, sources2
        return vod, names, sources

    @staticmethod
    def _parse_detail_core(page_html, vid):
        vod = {"vod_id": vid}
        if not page_html:
            return vod, [], {}
        mn = re.search(r'class="slide-info-title[^"]*"[^>]*>([^<]+)<', page_html)
        if not mn:
            mn = re.search(r"<title>《([^》]+)》", page_html)
        vod["vod_name"] = _clean(mn.group(1)) if mn else ""
        mp = re.search(r'class="detail-pic">.*?data-src="([^"]+)"', page_html, re.S)
        if not mp:
            mp = re.search(r'class="detail-pic">.*?src="([^"]+)"', page_html, re.S)
        pic = mp.group(1) if mp else ""
        if pic.startswith("//"):
            pic = "https:" + pic
        vod["vod_pic"] = pic
        fields = {}
        for m in re.finditer(r"<em[^>]*>\s*([^<：:]{2,6})[：:]\s*</em>([^<]*)", page_html):
            key = _clean(m.group(1))
            if key and key not in fields:
                fields[key] = _clean(m.group(2))
        vod["vod_actor"] = _s(fields.get("主演", ""))
        vod["vod_director"] = _s(fields.get("导演", ""))
        vod["vod_year"] = _s(fields.get("年份", ""))
        vod["vod_area"] = _s(fields.get("地区", ""))
        vod["type_name"] = _s(fields.get("类型", ""))
        if not vod["vod_year"]:
            my = re.search(r'class="slide-info-remarks"[^>]*>\s*<a[^>]*>(\d{4})</a>', page_html)
            if my:
                vod["vod_year"] = my.group(1)
        mr = re.search(r"<strong[^>]*>\s*备注\s*[：:]?\s*</strong>(.*?)</div>", page_html, re.S)
        vod["vod_remarks"] = _clean(mr.group(1)) if mr else ""
        mc = re.search(r'<meta name="description" content="([^"]*)"', page_html)
        content = _clean(mc.group(1)) if mc else ""
        mj = re.search(r"剧情介绍[：:]?\s*</[^>]+>(.*?)(?:</div>|</p>)", page_html, re.S)
        if mj and len(_clean(mj.group(1))) > 10:
            content = _clean(mj.group(1))
        vod["vod_content"] = content
        tab_names = []
        mt_tab = re.search(r'class="anthology-tab[^"]*"(.*?)</div>\s*</div>', page_html, re.S)
        tab_seg = mt_tab.group(1) if mt_tab else page_html
        for m in re.finditer(r'class="swiper-slide"[^>]*>(.*?)</a>', tab_seg, re.S):
            name = _clean(re.sub(r'<span class="badge">.*?</span>', "", m.group(1), flags=re.S))
            if name:
                tab_names.append(name)
        blocks = re.split(r'class="anthology-list-box[^"]*"', page_html)[1:]
        sources = []
        for blk in blocks:
            eps = {}
            for m in re.finditer(r'href="[^"]*?/vplay/' + re.escape(vid) + r'-(\d+)-(\d+)\.html"[^>]*>([^<]*)<', blk):
                sid, nid = m.group(1), int(m.group(2))
                eps[nid] = (sid, _clean(m.group(3)) or f"第{nid}集")
            if eps:
                sources.append((next(iter(eps.values()))[0], sorted(eps.items())))
        names = [tab_names[i] if i < len(tab_names) else f"线路{sid}"
                 for i, (sid, _e) in enumerate(sources)]
        return vod, names, {sid: eps for sid, eps in sources}


# ==================== 皆字秘·m3u8 清洗 ====================
class JieZiMi:
    """按配置关键词剔除广告分片行（及其紧邻的 EXTINF）。"""

    @staticmethod
    def clean_m3u8(text, cfg):
        conf = cfg.get("m3u8_clean", {})
        if not conf.get("enabled") or not text or "#EXTM3U" not in text:
            return text
        keywords = [k.lower() for k in conf.get("ad_keywords", [])]
        lines = text.splitlines()
        out = []
        skip_next = False
        for line in lines:
            low = line.lower()
            if skip_next and not line.startswith("#"):
                skip_next = False
                continue
            skip_next = False
            if line.startswith("#EXTINF"):
                out.append(line)
                continue
            if not line.startswith("#") and any(k in low for k in keywords):
                if out and out[-1].startswith("#EXTINF"):
                    out.pop()
                continue
            out.append(line)
        return "\n".join(out)


# ==================== 阵字秘·代理地址 ====================
class ZhenZiMi:
    """海报/资源代理地址拼装（走壳 getProxyUrl + 本源 localProxy）。"""

    @staticmethod
    def proxy_url(proxy_base, url, typ="img"):
        sep = "&" if "?" in proxy_base else "?"
        return f"{proxy_base}{sep}url={quote(url, safe='')}&type={typ}"


# ==================== 列字秘·防盗链穿透 ====================
class LieZiMi:
    """播放/代理请求头：UA + 站内 Referer（防盗链校验靠这两项）。"""

    @staticmethod
    def hotlink_headers(cfg, host):
        return {"User-Agent": LinZiMi.random_ua(cfg), "Referer": host + "/"}


# ==================== 前字秘·播放提取 ====================
class QianZiMi:
    @staticmethod
    def extract_gateway(html_text):
        """从播放页（先整页去转义）里猎 .php?url= 播放网关地址。
        返回 (完整网关地址, 网关基址) 或 ("", "")。"""
        if not html_text:
            return "", ""
        text = html_text
        if "\\/" in text or '\\"' in text:
            text = QianZiMi._js_unescape_str(text)
        m = re.search(r"https?://[^\s\"'<>]+?\.php\?url=[^\s\"'<>]+", text)
        if not m:
            return "", ""
        full = m.group(0).replace("&amp;", "&")
        base = full.split("?url=", 1)[0] + "?url="
        return full, base

    @staticmethod
    def extract_media_from_player_page(html_text):
        """解析网关播放页（artplayer 类）内联配置里的媒体直链。"""
        if not html_text:
            return ""
        pats = (
            r'"url"\s*:\s*"(https?://[^"]+?\.(?:m3u8|mp4)[^"]*)"',
            r"url\s*:\s*'(https?://[^']+?\.(?:m3u8|mp4)[^']*)'",
            r"(https?://[^\s\"'<>]+?\.m3u8[^\s\"'<>]*)",
            r"(https?://[^\s\"'<>]+?\.mp4[^\s\"'<>]*)",
        )
        for pat in pats:
            m = re.search(pat, html_text)
            if m:
                return m.group(1).replace("\\/", "/").replace("&amp;", "&")
        return ""


    @staticmethod
    def page_title(html_text):
        """播放页短标题：<title> 以 '-' 截断的首段（站点 JS 拼
        网关 iframe 时用的正是这个形态，抓包实证：页面标题
        '连续剧《嫁金钗》27在线观看-柯南影视-…' → 网关 title
        参数 '连续剧《嫁金钗》30在线观看'）。"""
        m = re.search(r"<title>([^<]*)</title>", html_text or "")
        if not m:
            return ""
        return m.group(1).split("-")[0].strip()

    @staticmethod
    def build_gateway(prefix, token, next_url="", title=""):
        """按网关前缀拼播放网关全址：prefix + 令牌 + &next=下一集
        + &title=播放页标题。形态实证自用户浏览器存档与抓包
        （ppy.php?url=令牌&next=//…&title=…）。"""
        if not prefix or not token:
            return ""
        url = prefix + token
        if next_url:
            url += "&next=" + next_url
        if title:
            url += "&title=" + quote(title, safe="")
        return url

    @staticmethod
    def exchange_key(salt, ts):
        """网关换址 key：sha256(整点秒 + salt)。
        2026-11-19 抓包实证：整点 1795068000 + "knvod" →
        f102d074…816 与浏览器 POST 体逐字一致。"""
        hour = (int(ts) // 3600) * 3600
        return hashlib.sha256(
            f"{hour}{salt}".encode("utf-8")).hexdigest()

    @staticmethod
    def build_exchange_body(pcfg, key):
        """换址 POST 体：JSON 紧凑串（url/pbgjz/dmkey/key），
        与 player.js 的 JSON.stringify 输出同形。"""
        return json.dumps(
            {"url": pcfg.get("url", ""),
             "pbgjz": pcfg.get("pbgjz", ""),
             "dmkey": pcfg.get("dmkey", ""), "key": key},
            ensure_ascii=False, separators=(",", ":"))

    @staticmethod
    def parse_exchange_obj(text):
        """换址响应解析：回 (code, url, vip)；非 JSON 回
        (None, "", "")。2026-11-19 实证：url 常为图片诱饵，
        真链在 vip（NB.php）。"""
        if not text:
            return None, "", ""
        try:
            obj = json.loads(text)
        except ValueError:
            return None, "", ""
        if not isinstance(obj, dict):
            return None, "", ""
        return (obj.get("code"), str(obj.get("url") or ""),
                str(obj.get("vip") or ""))

    def extract_media_wide(html_text):
        """网关页宽模式抓直链：先走内联配置模式，再对去转义文本
        跑通用媒体模式（m3u8/mp4/video/source/file 变量）。"""
        if not html_text:
            return ""
        got = QianZiMi.extract_media_from_player_page(html_text)
        if got:
            return got
        text = html_text.replace("\\/", "/").replace("&amp;", "&")
        pats = (
            r"(https?://[^\s\"'<>]+?\.m3u8[^\s\"'<>]*)",
            r"(https?://[^\s\"'<>]+?\.mp4[^\s\"'<>]*)",
            r"<video[^>]*\ssrc=\"(https?://[^\"]+)\"",
            r"<source[^>]*\ssrc=\"(https?://[^\"]+)\"",
            r"\"file\"\s*:\s*\"(https?://[^\"]+)\"",
            r"var\s+url\s*=\s*\"(https?://[^\"]+)\"",
        )
        for pat in pats:
            m = re.search(pat, text)
            if m and _is_media(m.group(1)):
                return m.group(1)
        return ""

    @staticmethod
    def extract_player_config(html_text):
        """提取网关页内联 var config = {...} 配置对象（配平取对象 +
        _field 宽容取值），返回 dict（至少含 url 时才有意义）。"""
        if not html_text:
            return {}
        m = re.search(r"(?:var\s+|window\.)?config\s*=", html_text)
        if not m:
            return {}
        obj_text = QianZiMi._extract_object(html_text, m.end())
        if not obj_text:
            return {}
        try:
            obj = json.loads(obj_text)
            if isinstance(obj, dict):
                return obj
        except (ValueError, TypeError):
            pass
        # 网关页 config 带尾随逗号（"next":"//",}），剥后再试
        try:
            obj = json.loads(re.sub(r",\s*([}\]])", r"\1", obj_text))
            if isinstance(obj, dict):
                return obj
        except (ValueError, TypeError):
            pass
        out = {}
        for key in ("url", "pbgjz", "dmkey", "title", "next",
                    "id", "type"):
            val = QianZiMi._field(obj_text, key)
            if val:
                out[key] = val
        return out

    def resolve_config_url(value, depth=0):
        """网关 config 的 url 解码链：直链直接用；eJ 令牌走兵字秘
        解码，解出直链用之，解出 JSON 再挖内层 url 递归（≤2 层）。"""
        v = (value or "").strip().replace("\\/", "/")
        if not v:
            return ""
        if _is_media(v):
            return v
        if v.startswith("eJ") and depth <= 2:
            dec = BingZiMi.decode_token_url(v)
            if dec:
                if dec.startswith("{"):
                    try:
                        obj = json.loads(dec)
                    except (ValueError, TypeError):
                        obj = {}
                    if isinstance(obj, dict) and obj.get("url"):
                        return QianZiMi.resolve_config_url(
                            str(obj["url"]), depth + 1)
                if _is_media(dec):
                    return dec
                if dec.startswith("http") and depth == 0:
                    return QianZiMi.resolve_config_url(dec, depth + 1)
        return ""


    def _extract_object(page_html, start):
        i = page_html.find("{", start)
        if i < 0:
            return ""
        depth = 0
        in_str = ""
        esc = False
        for j in range(i, len(page_html)):
            ch = page_html[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == in_str:
                    in_str = ""
            elif ch in ("'", '"'):
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return page_html[i:j + 1]
        return page_html[i:]

    @staticmethod
    def _field(obj, key):
        k = re.escape(key)
        m = re.search(r'"' + k + r'"\s*:\s*"((?:[^"\\]|\\.)*)"', obj)
        if m:
            raw = m.group(1)
            try:
                return json.loads('"' + raw + '"')
            except ValueError:
                return raw.replace("\\/", "/")
        m = re.search(r"'" + k + r"'\s*:\s*'((?:[^'\\]|\\.)*)'", obj)
        if m:
            return m.group(1).replace("\\/", "/")
        m = re.search(r'(?<![\w"\'])' + k + r'\s*:\s*"((?:[^"\\]|\\.)*)"', obj)
        if m:
            return m.group(1).replace("\\/", "/")
        m = re.search(r'"?' + k + r'"?\s*:\s*(\d+)', obj)
        if m:
            return m.group(1)
        return None

    @staticmethod
    def _js_unescape_str(s):
        """JS 字符串去转义一层：unicode 转义与反斜杠序列还原。"""
        def _u(m):
            try:
                return chr(int(m.group(1), 16))
            except ValueError:
                return m.group(0)
        s = re.sub(r"\\u([0-9a-fA-F]{4})", _u, s)

        def _e(m):
            ch = m.group(1)
            return {"n": "\n", "t": "\t", "r": "\r"}.get(ch, ch)
        return re.sub(r"\\(.)", _e, s)

    @staticmethod
    def _read_js_string(text, quote_pos):
        """从 quote_pos（引号处）读 JS 字符串字面量，返回未去转义的内文。"""
        q = text[quote_pos]
        out = []
        i = quote_pos + 1
        while i < len(text):
            ch = text[i]
            if ch == "\\":
                if i + 1 < len(text):
                    out.append(text[i:i + 2])
                    i += 2
                    continue
                break
            if ch == q:
                return "".join(out)
            out.append(ch)
            i += 1
        return "".join(out)

    @staticmethod
    def _fields_from_text(text):
        if not text:
            return None
        url = QianZiMi._field(text, "url")
        if url is None:
            return None
        enc = QianZiMi._field(text, "encrypt")
        frm = QianZiMi._field(text, "from")
        try:
            enc_i = int(enc) if enc is not None else 0
        except (TypeError, ValueError):
            enc_i = 0
        return {"url": url, "encrypt": enc_i, "from": frm or ""}

    @staticmethod
    def extract_player_aaaa(page_html):
        """三种形态：1) var player_aaaa={...} 直对象；2) 嵌在 JS 字符串里的
        转义 JSON（盒上实证，JSON.parse 还原）；3) 整段去转义回退。"""
        if not page_html:
            return None
        for m in re.finditer(r"player_aaaa", page_html):
            st = m.start()
            tail = page_html[st:st + 80]
            eq = tail.find("=")
            if eq < 0 and "{" not in tail:
                continue
            if eq >= 0:
                after = page_html[st + eq + 1:st + eq + 220]
                mq = re.search(r'JSON\.parse\s*\(\s*(["\'])', after) or re.match(r'\s*(["\'])', after)
                if mq and "{" not in after[:mq.start()]:
                    qpos = st + eq + 1 + mq.start() + mq.group(0).rfind(mq.group(1))
                    raw = QianZiMi._read_js_string(page_html, qpos)
                    if raw and "url" in raw:
                        got = QianZiMi._fields_from_text(QianZiMi._js_unescape_str(raw))
                        if got:
                            return got
            obj = QianZiMi._extract_object(page_html, st)
            if obj and len(obj) >= 10:
                got = QianZiMi._fields_from_text(obj)
                if got:
                    return got
            region = page_html[st:st + 120000]
            if '\\"' in region or "\\/" in region:
                got = QianZiMi._fields_from_text(QianZiMi._js_unescape_str(region))
                if got:
                    return got
        return None

    @staticmethod
    def extract(page_html, cfg):
        """返回 (kind, value)：kind=aaaa 时 value 为 player 信息字典；
        kind=url 时 value 为正则层命中的地址；都没有返回 (None, None)。"""
        info = QianZiMi.extract_player_aaaa(page_html)
        if info:
            return "aaaa", info
        layers = cfg.get("player_extract", {}).get("layers", [])
        for layer in layers:
            pattern = layer.get("pattern") or ""
            if not pattern:
                continue  # player_aaaa 层已在上方专用处理
            try:
                m = re.search(pattern, page_html or "", re.S)
            except re.error as e:
                print(f"[KN][前字秘] layer {layer.get('name')} bad pattern: {e}")
                continue
            if m and m.group(1):
                return "url", _html.unescape(m.group(1))
        return None, None


    # ---------- 网关 JS 去混淆（obfuscator.io 字符串表） ----------
    _B64_JSJIAMI = ("abcdefghijklmnopqrstuvwxyz"
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789+/=")

def _parse_player_list(config_js):
    """解析 playerconfig.js 的 player_list（大括号配平后逐播放器抽 ps/parse）。"""
    out = {}
    if not config_js:
        return out
    seg = config_js
    m = re.search(r"player_list\s*=\s*", config_js)
    if m:
        obj = QianZiMi._extract_object(config_js, m.end())
        if obj:
            seg = obj
    for km in re.finditer(r'"([^"]+)"\s*:\s*\{([^{}]*)\}', seg):
        body = km.group(2)
        mp = re.search(r'"parse"\s*:\s*"([^"]*)"', body)
        ms = re.search(r'"ps"\s*:\s*"?(\d)"?', body)
        out[km.group(1)] = {
            "parse": mp.group(1).replace("\\/", "/") if mp else "",
            "ps": ms.group(1) if ms else "",
            "show": (re.search(r'"show"\s*:\s*"([^"]*)"', body) or [None, ""])[1]
            if re.search(r'"show"\s*:\s*"([^"]*)"', body) else "",
        }
    return out


# ==================== Spider（模式 A，十二大接口） ====================

class Spider(_HostSpider):
    def __init__(self):
        self.cfg = copy.deepcopy(DEFAULT_CONFIG)
        self.host = self.cfg["host"]
        self.ext = {}
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update(LinZiMi.build_headers(self.cfg))
        self._player_list = None
        self._player_cfg_text = ""
        self._page_cache = {}
        self._play_report = []
        self._host_tried = set()
        self._proxies = {}
        self._cffi = None
        if _CffiSession is not None:
            try:
                self._cffi = _CffiSession(
                    impersonate=self.cfg.get("transport", {}).get(
                        "impersonate", "chrome"))
                self._cffi.headers.update(LinZiMi.build_headers(self.cfg))
            except Exception as e:
                print(f"[KN] curl_cffi session init failed: {e}")
                self._cffi = None

    # ---------- 基础接口 ----------
    def getDependence(self):
        return []

    def getName(self):
        return self.cfg.get("name", "柯南影视")

    def init(self, extend=""):
        print("============{0}============".format(extend))
        cfg_ext = {}
        if isinstance(extend, dict):
            cfg_ext = extend
        elif isinstance(extend, str) and extend.strip():
            text = extend.strip()
            if text.startswith("{"):
                try:
                    obj = json.loads(text)
                except json.JSONDecodeError as e:
                    print(f"[KN] init extend JSON invalid: {e}")
                    obj = None
                if isinstance(obj, dict):
                    cfg_ext = obj
            elif text.startswith("http"):
                cfg_ext = {"host": text}
        self.ext = cfg_ext
        host = str(cfg_ext.get("host") or "").strip().rstrip("/")
        if host.startswith("http"):
            self.host = host
            self.cfg["host"] = host
        gw_prefix = str(cfg_ext.get("gateway_prefix") or "").strip()
        if gw_prefix.startswith("http"):
            self.cfg.setdefault("gateway", {})["prefixes"] = [gw_prefix]
        gw_salt = str(cfg_ext.get("gateway_salt") or "").strip()
        if gw_salt:
            self.cfg.setdefault("gateway", {})["salt"] = gw_salt
        gw_ep = str(cfg_ext.get("gateway_exchange_path") or "").strip()
        if gw_ep:
            self.cfg.setdefault("gateway", {})[
                "exchange_path"] = gw_ep
        if "enable_filters" in cfg_ext:
            self.cfg["enable_filters"] = bool(cfg_ext.get("enable_filters"))
        proxy = str(cfg_ext.get("proxy") or "").strip()
        if proxy:
            self._proxies = {"http": proxy, "https": proxy}
            self.session.proxies.update(self._proxies)
        self.session.headers.update(
            LinZiMi.build_headers(self.cfg, {"Referer": self.host + "/"}))
        if self._cffi is not None:
            self._cffi.headers.update(
                LinZiMi.build_headers(self.cfg, {"Referer": self.host + "/"}))

    def destroy(self):
        try:
            self.session.close()
        except requests.RequestException as e:
            print(f"[KN] session close failed: {e}")
        return None

    def action(self, action):
        # 壳动作回调占位：本站无动作协议，action 仅记录不处理
        print(f"[KN] action ignored: {action}")
        return {}

    # ---------- 者字秘·安全调用（分级异常 + 重试 + 域名候选降级） ----------
    def _get(self, url, headers=None, transport=None):
        """统一 GET：默认 curl_cffi（Chrome TLS 指纹），无库/指定时 requests。"""
        timeout = self.cfg["retry"]["timeout"]
        use_cffi = transport == "cffi" or (transport is None and self._cffi is not None)
        if use_cffi and self._cffi is not None:
            hdrs = LinZiMi.build_headers(self.cfg, {"Referer": self.host + "/"})
            if headers:
                for hk, hv in headers.items():
                    if hv is None:
                        hdrs.pop(hk, None)
                    else:
                        hdrs[hk] = hv
            kw = {"headers": hdrs, "timeout": timeout}
            if self._proxies:
                kw["proxies"] = self._proxies
            return self._cffi.get(url, **kw)
        return self.session.get(url, headers=headers, timeout=timeout)

    def _post(self, url, data, headers=None):
        timeout = self.cfg["retry"]["timeout"]
        if headers and any(v is None for v in headers.values()):
            merged = dict(self.session.headers)
            for hk, hv in headers.items():
                if hv is None:
                    merged.pop(hk, None)
                else:
                    merged[hk] = hv
            headers = merged
        return self.session.post(url, data=data, headers=headers,
                                 timeout=timeout)

    def _fetch(self, url, retry=None, transport=None, headers=None):
        retry_cfg = self.cfg.get("retry", {})
        max_retries = retry_cfg.get("max_retries", 2) if retry is None else retry
        backoff = retry_cfg.get("backoff_factor", 0.5)
        delay_cfg = self.cfg.get("delay", {})
        if delay_cfg.get("enabled"):
            time.sleep(random.uniform(delay_cfg.get("min_seconds", 0.3),
                                      delay_cfg.get("max_seconds", 1.0)))
        last_err = None
        for attempt in range(max_retries + 1):
            try:
                r = self._get(url, headers=headers, transport=transport)
                if r.status_code == 200:
                    r.encoding = "utf-8"
                    return r.text
                print(f"[KN] fetch HTTP {r.status_code}: {url}")
                if r.status_code in (403, 404):
                    return ""
                if r.status_code in (520, 521, 522, 523, 524):
                    alt = self._alt_host_url(url)
                    if alt:
                        return self._fetch(alt, retry=0, transport=transport)
                    return ""
            except requests.Timeout as e:
                last_err = e
                print(f"[KN] fetch timeout attempt {attempt}: {url}")
            except requests.ConnectionError as e:
                last_err = e
                print(f"[KN] fetch conn error attempt {attempt}: {url}: {e}")
                alt = self._alt_host_url(url)
                if alt:
                    return self._fetch(alt, retry=0, transport=transport)
            except requests.RequestException as e:
                last_err = e
                print(f"[KN] fetch request error attempt {attempt}: {url}: {e}")
            except Exception as e:
                # curl_cffi 自有异常类型与 requests 不完全同源，单独兜底记录
                last_err = e
                print(f"[KN] fetch transport error attempt {attempt} "
                      f"({type(e).__name__}): {url}: {e}")
            if attempt < max_retries and backoff:
                time.sleep(backoff * (attempt + 1))
        if last_err:
            print(f"[KN] fetch gave up: {url}: {last_err}")
        return ""

    def _fetch_cached(self, url):
        """播放页缓存：诊断与 playerContent 共用一份拉取结果，
        避免同页重复请求触发站点限流（v10 诊断 0B 的教训）。"""
        if url in self._page_cache:
            return self._page_cache[url]
        text = self._fetch(url)
        if text:
            if len(self._page_cache) > 12:
                self._page_cache.clear()
            self._page_cache[url] = text
        return text

    def _alt_host_url(self, url):
        """临字秘·域名候选：当前 host 故障时换下一个候选域名（每个只试一次）。"""
        candidates = self.cfg.get("domain_candidates", [])
        for cand in candidates:
            cand = cand.rstrip("/")
            if cand and cand not in self._host_tried and not url.startswith(cand):
                self._host_tried.add(cand)
                if url.startswith(self.host):
                    return cand + url[len(self.host):]
                return cand + "/" + url.lstrip("/").split("/", 3)[-1] \
                    if url.count("/") >= 3 else cand + "/"
        return ""

    # ---------- URL 构建（路径全部来自 config endpoints） ----------
    def _url(self, endpoint_key, **kw):
        tpl = self.cfg.get("endpoints", {}).get(endpoint_key, "")
        return self.host + tpl.format(**kw)

    def _show_url(self, tid, pg, flt=None):
        seg_cfg = self.cfg.get("show_segments", {})
        count = int(seg_cfg.get("count", 12))
        segs = [""] * count
        segs[int(seg_cfg.get("tid", 0))] = str(tid)
        segs[int(seg_cfg.get("page", 8))] = str(pg)
        if isinstance(flt, dict):
            for key in ("area", "by", "class", "lang", "year"):
                val = str(flt.get(key) or "").strip()
                if val and key in seg_cfg:
                    segs[int(seg_cfg[key])] = quote(val, safe="")
        return self._url("category", seg="-".join(segs))

    def _pic(self, url):
        """阵字秘：海报走壳代理（getProxyUrl 可用时），否则直链。"""
        if not url:
            return ""
        try:
            proxy = self.getProxyUrl()
            if isinstance(proxy, str) and proxy.startswith("http") and "proxy" in proxy:
                return ZhenZiMi.proxy_url(proxy, url, "img")
        except AttributeError:
            pass  # 宿主基类无 getProxyUrl（沙箱/部分壳），直链
        except Exception as e:
            print(f"[KN] getProxyUrl unavailable, direct pic: {e}")
        return url

    def _wrap_list(self, items):
        return [{"vod_id": _s(it.get("vod_id", "")),
                 "vod_name": _s(it.get("vod_name", "")),
                 "vod_pic": self._pic(_s(it.get("vod_pic", ""))),
                 "vod_remarks": _s(it.get("vod_remarks", ""))} for it in items]

    # ---------- 首页 ----------
    def homeContent(self, filter):
        result = {"class": LinZiMi.fallback_classes(self.cfg)}
        if filter and self.cfg.get("enable_filters"):
            result["filters"] = self.cfg.get("filter", {})
        return result

    def homeVideoContent(self):
        text = self._fetch(self._url("home"))
        items = DouZiMi.parse_list_items(text, self.cfg)
        return {"list": self._wrap_list(items[:36])}

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except (TypeError, ValueError):
            page = 1
        if page < 1:
            page = 1
        if not isinstance(extend, dict):
            extend = {}
        # filter=False 时忽略筛选条件（标准骨架口径）；tid 必须使用（已知问题 7）
        flt = extend if filter else {}
        text = self._fetch(self._show_url(tid, page, flt))
        items = DouZiMi.parse_list_items(text, self.cfg)
        page_size = int(self.cfg.get("pagination", {}).get("page_size", 40))
        pagecount = page
        mt = re.search(r'href="[^"]*?/vshow/[^-]*-(?:[^-]*-){7}(\d+)---\.html"[^>]*>\s*尾页', text or "")
        if mt:
            try:
                pagecount = int(mt.group(1))
            except ValueError:
                pagecount = page
        elif len(items) >= page_size:
            pagecount = page + 1
        return {"list": self._wrap_list(items), "page": page,
                "pagecount": pagecount, "limit": page_size,
                "total": pagecount * page_size}

    # ---------- 详情 ----------
    def _sort_line_pairs(self, pairs):
        """线路组按名称清晰度分档（line_sort 配置）：返回排序后
        的 (线路名, 集串) 列表；稳定排序，档内保持原序。"""
        cfg = self.cfg.get("line_sort", {}) or {}
        if not cfg.get("enabled", True):
            return pairs
        tiers = cfg.get("tiers") or []

        def tier_of(name):
            up = str(name or "").upper()
            for ti, kws in enumerate(tiers):
                for kw in kws:
                    if str(kw).upper() in up:
                        return ti
            return len(tiers)

        return sorted(pairs, key=lambda p: tier_of(p[0]))

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            id_list = [str(x) for x in ids if str(x) != ""]
        elif ids:
            id_list = [str(ids)]
        else:
            id_list = []
        vods = []
        for vid in id_list:  # 已知问题 9：遍历所有 ids
            if vid == "kndiag":
                vods.append(self._diag_vod())
                continue
            text = self._fetch(self._url("detail", id=vid))
            vod, names, sources = DouZiMi.parse_detail(text, vid)
            vod["vod_pic"] = self._pic(vod.get("vod_pic", ""))
            for key in ("vod_name", "vod_actor", "vod_director", "vod_year",
                        "vod_area", "type_name", "vod_remarks", "vod_content"):
                vod[key] = _s(vod.get(key, ""))
            pairs = []
            keys = list(sources.keys())
            for i, name in enumerate(names):
                sid = keys[i] if i < len(keys) else ""
                eps = sources.get(sid, [])
                if not eps:
                    continue
                pairs.append((name, "#".join(
                    f"{ep_name}${vid}-{sid}-{nid}"
                    for nid, (_sv, ep_name) in eps)))
            pairs = self._sort_line_pairs(pairs)
            vod["vod_play_from"] = "$$$".join(p[0] for p in pairs)
            vod["vod_play_url"] = "$$$".join(p[1] for p in pairs)
            vods.append(vod)
        return {"list": vods}

    # ---------- 搜索 ----------
    def searchContent(self, key, quick, pg="1"):
        kw = _s(key).strip()
        if kw == "kndiag":
            return {"list": [{"vod_id": "kndiag", "vod_name": "柯南影视诊断",
                              "vod_pic": "", "vod_remarks": "点开看探针"}]}
        if not kw:
            return {"list": [], "page": 1, "pagecount": 0}
        try:
            page = int(pg)
        except (TypeError, ValueError):
            page = 1
        if page < 1:
            page = 1
        if page <= 1:
            url = self._url("search", wd=quote(kw))
        else:
            url = self._url("search_page", wd=quote(kw, safe=""), pg=page)
        text = self._fetch(url)
        items = DouZiMi.parse_list_items(text, self.cfg)
        page_size = int(self.cfg.get("pagination", {}).get("page_size", 40))
        # quick（聚合快速搜索）只回当前页、不做可翻页推断
        if quick:
            pagecount = page
        else:
            pagecount = page + 1 if len(items) >= page_size else page
        return {"list": self._wrap_list(items), "page": page,
                "pagecount": pagecount, "limit": page_size,
                "total": pagecount * page_size}

    # ---------- 站点播放线路（playerconfig） ----------
    def _get_player_list(self, page_html=""):
        if self._player_list is not None:
            return self._player_list
        candidates = []
        if page_html:
            for m in re.finditer(r'<script[^>]+src="([^"]*playerconfig[^"]*)"', page_html):
                src = m.group(1).replace("\\/", "/")
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    src = self.host + src
                elif not src.startswith("http"):
                    src = self.host + "/" + src
                candidates.append(src.split("?")[0])
        for key in ("player_config", "player_config_alt"):
            u = self._url(key)
            if u not in candidates:
                candidates.append(u)
        result = {}
        for url in candidates:
            text = self._fetch(url, retry=0)
            if text and "player_list" in text:
                self._player_cfg_text = text
                result = _parse_player_list(text)
                if result:
                    print(f"[KN] playerconfig loaded from {url}: {len(result)} players")
                    break
        self._player_list = result
        return result

    def _site_parse_resolve(self, parse_url, raw_url):
        """源内请求站点解析接口换直链（JSON/跳转/m3u8 文本均认）。"""
        if not parse_url or not raw_url:
            return ""
        target = parse_url + raw_url
        try:
            r = self._get(target, headers=LieZiMi.hotlink_headers(self.cfg, self.host))
            if r.status_code != 200:
                print(f"[KN] site parse HTTP {r.status_code}: {target[:80]}")
                return ""
            if _is_media(r.url) and r.url != target:
                return r.url
            text = r.text or ""
            try:
                obj = json.loads(text)
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict):
                for key in ("url", "data", "playUrl", "link"):
                    val = obj.get(key)
                    if isinstance(val, str) and _is_media(val):
                        return val
                    if isinstance(val, dict):
                        inner = val.get("url")
                        if isinstance(inner, str) and _is_media(inner):
                            return inner
            mm = re.search(r'https?://[^"\']+?\.m3u8[^"\']*', text)
            if mm:
                return _html.unescape(mm.group(0))
        except requests.Timeout:
            print(f"[KN] site parse timeout: {target[:80]}")
        except requests.RequestException as e:
            print(f"[KN] site parse failed: {e}")
        return ""

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags):
        pid = _s(id)
        header = LieZiMi.hotlink_headers(self.cfg, self.host)
        if pid == "kndiag":
            return {"parse": 0, "jx": 0, "playUrl": "", "url": "", "header": header}
        play_url = self._url("play", pid=pid)
        self._play_report = []
        text = self._fetch_cached(play_url)
        kind, value = QianZiMi.extract(text, self.cfg)
        is_vip_line = bool(vipFlags) and flag in (vipFlags or [])
        if kind == "aaaa":
            info = value
            real = BingZiMi.decode_player_url(info["url"], info["encrypt"])
            if real and not real.startswith("http"):
                token_dec = BingZiMi.decode_token_url(real)
                if token_dec:
                    print(f"[KN] url token decoded: {token_dec[:80]}")
                    real = token_dec
            if real.startswith("http"):
                if _is_media(real):
                    out = {"parse": 0, "jx": 0, "playUrl": "", "url": real,
                           "header": header}
                    if ".m3u8" in real:
                        out["format"] = "application/x-mpegURL"
                    return out
                # 非直链：按 flag（线路名）与 from 双路查站点播放线路（已知问题 8）
                plist = self._get_player_list(text)
                pcfg = plist.get(info["from"]) or {}
                if not pcfg:
                    for _code, cand in plist.items():
                        if cand.get("show") and cand.get("show") == flag:
                            pcfg = cand
                            break
                parse_url = pcfg.get("parse", "") or self.cfg.get(
                    "player", {}).get(flag, "")
                if parse_url:
                    if not is_vip_line:
                        resolved = self._site_parse_resolve(parse_url, real)
                        if resolved:
                            out = {"parse": 0, "jx": 0, "playUrl": "",
                                   "url": resolved, "header": header}
                            if ".m3u8" in resolved:
                                out["format"] = "application/x-mpegURL"
                            return out
                    return {"parse": 1, "jx": 1, "playUrl": parse_url,
                            "url": real, "header": header}
                print(f"[KN] no site parse for flag={flag} from={info['from']}")
                return {"parse": 1, "jx": 1, "playUrl": "", "url": real,
                        "header": header}
            print(f"[KN] player url not http after decode: {real[:60]}")
        elif kind == "url":
            real = value
            if real.startswith("//"):
                real = "https:" + real
            if _is_media(real):
                out = {"parse": 0, "jx": 0, "playUrl": "", "url": real,
                       "header": header}
                if ".m3u8" in real:
                    out["format"] = "application/x-mpegURL"
                return out
            if real.startswith("http"):
                return {"parse": 1, "jx": 1, "playUrl": "", "url": real,
                        "header": header}
        # 网关路线（v11）：令牌型线路走 _gateway_route（页内猎 +
        # config 前缀拼装，逐候选拉网关页抓直链），细节入 _play_report。
        tok = real if kind in ("aaaa", "url") else ""
        gw = self._gateway_route(flag, pid, text, tok, header)
        if gw is not None and gw.get("parse") == 0:
            return gw
        # 间歇失败兜底：缓存页令牌可能已过期，现拉播放页换
        # 新令牌再走一次网关路线（令牌相同则不重复试）
        fresh = self._fetch(play_url)
        if fresh and fresh != text:
            kind2, value2 = QianZiMi.extract(fresh, self.cfg)
            tok2 = ""
            if kind2 == "aaaa":
                real2 = BingZiMi.decode_player_url(
                    value2["url"], value2["encrypt"])
                if real2 and not real2.startswith("http"):
                    dec2 = BingZiMi.decode_token_url(real2)
                    if dec2:
                        real2 = dec2
                tok2 = real2 or ""
            elif kind2 == "url":
                tok2 = value2 or ""
            if tok2 and tok2 != tok:
                gw2 = self._gateway_route(flag, pid, fresh, tok2,
                                          header)
                if gw2 is not None and gw2.get("parse") == 0:
                    return gw2
                if gw is None:
                    gw = gw2
        if gw is not None:
            return gw
        # 兜底：播放页原址交壳解析（不甩空）
        return {"parse": 1, "jx": 1, "playUrl": "", "url": play_url,
                "header": header}

    def _next_play_url(self, pid):
        """由当前集 pid（vid-sid-nid）推下一集播放页的
        协议相对地址，供网关 &next= 参数（存档实证形态）。"""
        parts = str(pid).split("-")
        if len(parts) != 3:
            return ""
        try:
            nid = int(parts[2])
        except ValueError:
            return ""
        host = self.host.split("://", 1)[-1].rstrip("/")
        path = self.cfg["endpoints"]["play"].format(
            pid=f"{parts[0]}-{parts[1]}-{nid + 1}")
        return "//" + host + path

    def _gateway_route(self, flag, pid, text, token, header):
        """v11 令牌线路：网关全址先从播放页猎、猎不到按
        config["gateway"]["prefixes"] 拼装（多候选逐个试），拉
        网关页宽模式抓直链；抓不到回 parse=1 网关全址交壳。
        全过程写入 self._play_report 供 kndiag 回读。"""
        candidates = []
        gw_full, _base = QianZiMi.extract_gateway(text)
        if gw_full:
            candidates.append(("页内", gw_full))
        nxt = self._next_play_url(pid)
        ptitle = QianZiMi.page_title(text)
        for pfx in (self.cfg.get("gateway", {}).get("prefixes") or []):
            replica = QianZiMi.build_gateway(pfx, token, "//",
                                             ptitle)
            if replica and all(replica != c[1] for c in candidates):
                candidates.append(("复刻", replica))
            built = QianZiMi.build_gateway(pfx, token, nxt, ptitle)
            if built and all(built != c[1] for c in candidates):
                candidates.append(("拼装", built))
            if ptitle:
                plain = QianZiMi.build_gateway(pfx, token, nxt)
                if plain and all(plain != c[1] for c in candidates):
                    candidates.append(("拼装无标题", plain))
        report = []
        fallback = None
        for src, full in candidates[:4]:
            base, tok_val, suffix = full, token, ""
            if "?url=" in full:
                b, rest = full.split("?url=", 1)
                base = b + "?url="
                tok_val = rest.split("&", 1)[0]
                suffix = ("&" + rest.split("&", 1)[1]) if "&" in rest else ""
            if fallback is None:
                fallback = {"parse": 1, "jx": 1, "playUrl": base,
                            "url": tok_val + suffix, "header": header}
            gw_html = ""
            try:
                gw_cfg0 = self.cfg.get("gateway", {}) or {}
                gw_hdrs = {
                    "Referer": None,
                    "User-Agent":
                        str(gw_cfg0.get("mobile_ua") or "")}
                gw_hdrs.update(gw_cfg0.get("client_hints") or {})
                gw_hdrs.update(gw_cfg0.get("nav_headers") or {})
                r = self._get(full, headers=gw_hdrs)
                if r.status_code == 200:
                    r.encoding = "utf-8"
                    gw_html = r.text or ""
                else:
                    report.append(f"网关[{src}]: HTTP{r.status_code} {full[:60]}")
                    continue
            except requests.Timeout:
                report.append(f"网关[{src}]: 超时")
                continue
            except requests.RequestException as e:
                report.append(f"网关[{src}]: 失败 {type(e).__name__}")
                continue
            pcfg2 = QianZiMi.extract_player_config(gw_html)
            if pcfg2:
                cu = str(pcfg2.get("url") or "")
                self._last_config_url = cu
                media2 = QianZiMi.resolve_config_url(cu) if cu else ""
                report.append(
                    f"网关config: 键{','.join(list(pcfg2)[:6])} "
                    f"url长{len(cu)} 解: "
                    + (media2[:64] if media2 else "未解"))
                if media2:
                    self._play_report = report
                    out = {"parse": 0, "jx": 0, "playUrl": "",
                           "url": media2, "header": header}
                    if ".m3u8" in media2:
                        out["format"] = "application/x-mpegURL"
                    return out
            if pcfg2:
                media_x, note_x = self._gateway_exchange(
                    full, pcfg2)
                report.append("换址实测: " + note_x)
                if media_x:
                    self._play_report = report
                    gw_cfg = self.cfg.get("gateway", {}) or {}
                    spx = urlsplit(full)
                    mhead = {
                        "User-Agent":
                            str(gw_cfg.get("mobile_ua") or ""),
                        "Referer":
                            f"{spx.scheme}://{spx.netloc}/"}
                    out = {"parse": 0, "jx": 0, "playUrl": "",
                           "url": media_x, "header": mhead}
                    if ".m3u8" in media_x:
                        out["format"] = "application/x-mpegURL"
                    return out
            media = QianZiMi.extract_media_wide(gw_html)
            report.append(f"网关[{src}]: 页{len(gw_html)}B 媒体: "
                          + (media[:64] if media else "未抓到"))
            if media:
                self._play_report = report
                out = {"parse": 0, "jx": 0, "playUrl": "", "url": media,
                       "header": header}
                if ".m3u8" in media:
                    out["format"] = "application/x-mpegURL"
                return out
        if not candidates:
            report.append("网关: 页内未猎到且无可用前缀")
        self._play_report = report
        return fallback

    def _gateway_exchange(self, gw_full, pcfg):
        """v29–v32 直连换址（抓包实证协议）：POST 网关同源
        /kk.php（key=sha256(整点秒+salt)），响应以 **vip
        （NB.php）为真链主路**：GET vip 取重定向直链、播放
        列表（走本地代理）或页内媒体；url 字段多为图片诱饵
        （meituan op_ticket 的 JPG 分片假流），仅无 vip 时
        作备选且须过诱饵校验。返回 (媒体, 备注)。"""
        gw_cfg = self.cfg.get("gateway", {}) or {}
        salt = str(gw_cfg.get("salt") or "")
        path = str(gw_cfg.get("exchange_path") or "/kk.php")
        mua = str(gw_cfg.get("mobile_ua") or "")
        hints = dict(gw_cfg.get("client_hints") or {})
        sp = urlsplit(gw_full)
        origin = f"{sp.scheme}://{sp.netloc}"
        ep = path if path.startswith("http") else origin + path
        notes = []
        obj_code, f_url, f_vip = None, "", ""
        url_only = ""
        last_body = ""
        for off in (0, -3600, 3600):
            key = QianZiMi.exchange_key(salt, time.time() + off)
            payload = QianZiMi.build_exchange_body(pcfg, key)
            hdrs = {
                "Content-Type":
                    "application/x-www-form-urlencoded; charset=UTF-8",
                "Referer": None,
                "Origin": origin,
                "X-Requested-With": "XMLHttpRequest",
                "User-Agent": mua,
                "Accept":
                    "application/json, text/javascript, */*; q=0.01"}
            hdrs.update(hints)
            hdrs.update(gw_cfg.get("post_headers") or {})
            try:
                r = self._post(ep, payload.encode("utf-8"),
                               headers=hdrs)
            except requests.RequestException as e:
                return "", f"POST失败 {type(e).__name__}"
            r.encoding = "utf-8"
            body = r.text or ""
            last_body = body
            c_code, c_url, c_vip = QianZiMi.parse_exchange_obj(body)
            tag = f"@{off // 3600:+d}h code={c_code}"
            if c_code is None:
                tag += " 非JSON:" + body[:60].replace("\n", " ")
                notes.append(tag)
                continue
            tag += f" vip={'有' if c_vip else '无'}"
            if c_url:
                tag += " url=" + urlsplit(c_url).netloc
            notes.append(tag)
            if obj_code is None:
                obj_code = c_code
            if c_vip:
                obj_code, f_url, f_vip = c_code, c_url, c_vip
                break
            if c_url and not url_only:
                url_only = c_url
        if not f_vip:
            if url_only:
                f_url = url_only
                notes.append("三偏移无vip，url作备选验真")
            if last_body:
                notes.append("响应体:" + self._san(last_body)[:300])
        web_hdrs = {"Referer": None, "User-Agent": mua}
        web_hdrs.update(hints)
        web_hdrs.update(gw_cfg.get("post_headers") or {})
        if f_vip:
            try:
                vr = self._get(f_vip, headers=web_hdrs)
                final = str(getattr(vr, "url", "") or "")
                vr.encoding = "utf-8"
                vbody = vr.text or ""
                if final and _is_media(final):
                    ok, why = self._verify_playlist(final, web_hdrs)
                    if ok:
                        notes.append("vip直链命中 " + final[:52])
                        return final, " ".join(notes)
                    notes.append("vip直链" + why)
                if vbody.lstrip().startswith("#EXTM3U"):
                    if self._playlist_is_decoy(vbody):
                        notes.append("vip播放列表为图片诱饵")
                    elif self._playlist_segs_are_images(vbody):
                        # .png 伪装 TS：走本地代理剥头
                        try:
                            proxy = self.getProxyUrl()
                            if (isinstance(proxy, str)
                                    and proxy.startswith("http")
                                    and "proxy" in proxy):
                                notes.append("vip伪装列表走剥头代理")
                                return (ZhenZiMi.proxy_url(
                                    proxy, f_vip, "nbm3u8"),
                                    " ".join(notes))
                        except Exception as e:
                            print(f"[KN] nb proxy unavailable: {e}")
                        notes.append("vip伪装列表直回")
                        return f_vip, " ".join(notes)
                    else:
                        try:
                            proxy = self.getProxyUrl()
                            if (isinstance(proxy, str)
                                    and proxy.startswith("http")
                                    and "proxy" in proxy):
                                notes.append("vip播放列表走代理")
                                return (ZhenZiMi.proxy_url(
                                    proxy, f_vip, "m3u8"),
                                    " ".join(notes))
                        except Exception as e:
                            print(f"[KN] vip proxy unavailable: {e}")
                        notes.append("vip播放列表直回")
                        return f_vip, " ".join(notes)
                vm = QianZiMi.extract_media_wide(vbody)
                if vm:
                    notes.append("vip页媒体命中 " + vm[:52])
                    return vm, " ".join(notes)
                notes.append(f"vip未命中 HTTP{vr.status_code} "
                             f"{len(vbody)}B")
            except requests.RequestException as e:
                notes.append(f"vip失败 {type(e).__name__}")
        if f_url and _is_media(f_url):
            ok, why = self._verify_playlist(f_url, web_hdrs)
            if ok:
                notes.append("url备选命中 " + f_url[:52])
                return f_url, " ".join(notes)
            notes.append("url备选" + why)
        return "", " ".join(notes) + " 未命中"

    @staticmethod
    def _playlist_is_decoy(body):
        """播放列表诱饵判定（v34）：分片全为图片扩展名 **且**
        规模小（段数<60 或总时长<300 秒）才是诱饵。实测对照：
        美图诱饵 24 段 JPG/72 秒；NB.php 真列表 436 段 .png
        伪装 TS/2186 秒——图片扩展名本身是伪装、不是诱饵。"""
        segs = [ln.strip() for ln in (body or "").splitlines()
                if ln.strip() and not ln.startswith("#")]
        if not segs:
            return False
        img = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
        if not all(s.split("?")[0].lower().endswith(img)
                   for s in segs):
            return False
        total = 0.0
        for m in re.finditer(r"#EXTINF:([\d.]+)", body or ""):
            try:
                total += float(m.group(1))
            except ValueError:
                pass
        return len(segs) < 60 or total < 300

    @staticmethod
    def _playlist_segs_are_images(body):
        segs = [ln.strip() for ln in (body or "").splitlines()
                if ln.strip() and not ln.startswith("#")]
        img = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
        return bool(segs) and all(
            s.split("?")[0].lower().endswith(img) for s in segs)

    @staticmethod
    def _ts_start(data):
        """找 TS 流起点：首个 0x47 且 +188/+376 仍为 0x47 的
        偏移（PNG 头伪装分片剥头用）；找不到回 0。"""
        if not data:
            return 0
        limit = min(len(data) - 376, 65536)
        for o in range(max(limit, 0)):
            if (data[o] == 0x47 and data[o + 188] == 0x47
                    and data[o + 376] == 0x47):
                return o
        return 0

    def _verify_playlist(self, url, headers):
        """m3u8 地址验真：拉播放列表查图片诱饵；非 m3u8
        或拉不到都放行。返回 (是否可用, 备注)。"""
        if ".m3u8" not in url:
            return True, ""
        try:
            r = self._get(url, headers=headers)
            r.encoding = "utf-8"
            body = r.text or ""
        except requests.RequestException:
            return True, ""
        if body.lstrip().startswith("#EXTM3U") and \
                self._playlist_is_decoy(body):
            return False, "为图片诱饵"
        return True, ""

    def localProxy(self, param):
        p = param
        if isinstance(p, str):
            try:
                p = json.loads(p)
            except json.JSONDecodeError:
                p = {}
        if not isinstance(p, dict):
            p = {}
        try:
            typ = p.get("type")
            raw = unquote(str(p.get("url") or ""))
            if typ == "img" and raw:
                r = self._get(raw, transport="requests")
                if r.status_code == 200 and r.content:
                    ctype = r.headers.get("Content-Type", "image/jpeg").split(";")[0]
                    return [200, ctype, r.content]
            elif typ == "nbm3u8" and raw:
                gw_cfg = self.cfg.get("gateway", {}) or {}
                hdrs = {"User-Agent": str(gw_cfg.get("mobile_ua")
                                          or "")}
                hdrs.update(gw_cfg.get("client_hints") or {})
                r = self._get(raw, headers=hdrs)
                if r.status_code == 200 and r.text:
                    proxy = self.getProxyUrl()
                    out = []
                    for ln in r.text.splitlines():
                        s = ln.strip()
                        if s and not s.startswith("#"):
                            absu = urljoin(raw, s)
                            out.append(ZhenZiMi.proxy_url(
                                proxy, absu, "nbseg"))
                        else:
                            out.append(ln)
                    return [200, "application/vnd.apple.mpegurl",
                            "\n".join(out)]
            elif typ == "nbseg" and raw:
                gw_cfg = self.cfg.get("gateway", {}) or {}
                hdrs = {"User-Agent": str(gw_cfg.get("mobile_ua")
                                          or "")}
                r = self._get(raw, headers=hdrs)
                if r.status_code == 200 and r.content:
                    data = r.content
                    off = self._ts_start(data)
                    if off:
                        data = data[off:]
                    return [200, "video/MP2T", data]
            elif typ == "m3u8" and raw:
                r = self._get(raw, headers=LieZiMi.hotlink_headers(self.cfg, self.host))
                if r.status_code == 200 and r.text:
                    cleaned = JieZiMi.clean_m3u8(r.text, self.cfg)
                    return [200, "application/vnd.apple.mpegurl", cleaned]
            return [404, "text/plain", ""]
        except requests.Timeout:
            print("[KN] localProxy timeout")
            return [404, "text/plain", ""]
        except requests.RequestException as e:
            print(f"[KN] localProxy failed: {e}")
            return [404, "text/plain", ""]

    # ---------- 格式判断 ----------
    def isVideoFormat(self, url):
        video_exts = ['.m3u8', '.mp4', '.flv', '.mkv', '.avi', '.ts', '.mpg']
        return any(ext in _s(url).lower() for ext in video_exts)

    def manualVideoCheck(self):
        return False

    # ---------- 诊断 ----------
    def _probe(self, label, url):
        try:
            r = self._get(url)
            extra = ""
            if label == "播放页":
                extra = " player_aaaa=" + ("命中" if "player_aaaa" in r.text else "未命中")
            return f"{label}: HTTP {r.status_code} {len(r.content)}B{extra}"
        except requests.RequestException as e:
            return f"{label}: 失败 {e}"

    @staticmethod
    def _san(text):
        return "".join(ch if ord(ch) >= 32 else " " for ch in str(text))

    def _diag_wrap(self, lines):
        content = self._san(" | ".join(lines))[:5200]
        return {"vod_id": "kndiag", "vod_name": "柯南影视诊断", "vod_pic": "",
                "vod_remarks": "诊断", "vod_content": content,
                "vod_play_from": "诊断", "vod_play_url": "状态$kndiag"}

    def _diag_vod(self):
        """kndiag 精简诊断：分类计数 → 样本详情 → 逐线探
        player_aaaa → 真 playerContent 跑主线并回读
        _play_report（config 键/换址三偏移/响应体/判定）。"""
        lines = [f"host={self.host}"]
        lines.append("传输: " + ("curl_cffi(Chrome指纹)"
                                  if self._cffi is not None
                                  else "requests(本机无指纹库)"))
        cat_text = self._fetch(self._show_url("1", 1), retry=0)
        items = DouZiMi.parse_list_items(cat_text, self.cfg)
        lines.append(f"分类: {len(cat_text)}B 列表{len(items)}条")
        if not items:
            lines.append("样本: 分类无条目，诊断止步")
            return self._diag_wrap(lines)
        sample_id = str(items[0].get("vod_id", ""))
        det = self.detailContent([sample_id])
        vod = (det.get("list") or [{}])[0]
        lines.append(f"样本: {sample_id} {_s(vod.get('vod_name', ''))}")
        froms = (vod.get("vod_play_from") or "").split("$$$") \
            if vod.get("vod_play_from") else []
        groups = (vod.get("vod_play_url") or "").split("$$$") \
            if vod.get("vod_play_url") else []
        cand = []
        for gi, grp in enumerate(groups[:3]):
            first = grp.split("#")[0] if grp else ""
            if "$" not in first:
                continue
            ep_name, _, ep_pid = first.partition("$")
            cand.append((froms[gi] if gi < len(froms) else "",
                         ep_name, ep_pid))
        if not cand:
            lines.append("样本详情无线路，诊断止步")
            return self._diag_wrap(lines)
        main = None
        for flag_i, ep_name, ep_pid in cand:
            text_i = self._fetch_cached(self._url("play", pid=ep_pid))
            info_i = QianZiMi.extract_player_aaaa(text_i)
            if info_i:
                real_i = BingZiMi.decode_player_url(
                    info_i["url"], info_i["encrypt"])
                kind_i = "http" if real_i.startswith("http") else "令牌"
                lines.append(f"线[{flag_i}]: 页{len(text_i)}B "
                             f"from={info_i['from']} url={kind_i}"
                             f"长{len(info_i['url'])}")
                if kind_i == "令牌" and main is None:
                    main = (flag_i, ep_pid)
            else:
                lines.append(f"线[{flag_i}]: 页{len(text_i)}B aaaa未提取")
        pick = main if main is not None else cand[0][:2]
        if main is None:
            lines.append("样本前3线无令牌型，判定取第1线")
        pc = self.playerContent(pick[0], pick[1], [])
        for rline in self._play_report:
            lines.append(rline)
        lines.append(f"判定: parse={pc.get('parse')} "
                     f"playUrl={str(pc.get('playUrl', ''))[:36]} "
                     f"url={str(pc.get('url', ''))[:56]}")
        return self._diag_wrap(lines)

# ==================== 自检（铁律 8 / 验证清单 10.3） ====================
def self_test():
    ok = 0
    total = 0

    def check(name, cond):
        nonlocal ok, total
        total += 1
        if cond:
            ok += 1
        print(("PASS " if cond else "FAIL ") + name)

    sp = Spider()
    check("class name & no-arg instance", type(sp).__name__ == "Spider")
    check("getDependence []", sp.getDependence() == [])
    check("getName from config", sp.getName() == "柯南影视")
    check("subclass of host base", isinstance(sp, _HostSpider))
    hc = sp.homeContent(False)
    check("homeContent class only (filters gated)", list(hc.keys()) == ["class"]
          and len(hc["class"]) == 4)
    sp_on = Spider()
    sp_on.cfg["enable_filters"] = True
    hc_on = sp_on.homeContent(True)
    check("homeContent filters when enabled", "filters" in hc_on
          and "1" in hc_on["filters"])
    check("show url from config segments",
          sp._show_url("1", 2).endswith("/vshow/1--------2---.html"))
    check("detail url from endpoints",
          sp._url("detail", id="177").endswith("/vdetail/177.html"))
    check("headers sec-ch-ua escaped", '\\"' not in sp.cfg["headers"]["sec-ch-ua"]
          and '"Chromium"' in sp.cfg["headers"]["sec-ch-ua"])

    list_html = """
    <div class="public-list-box public-pic-b"><div class="public-list-div">
      <a class="public-list-exp" href="/vdetail/177.html" title="哈哈哈哈哈第六季">
        <img class="lazy" data-src="https://img.jisuimage.com/cover/a.jpg"/></a>
      <span class="public-list-prb">更新至第10集</span></div></div>
    <div class="public-list-box public-pic-b"><div class="public-list-div">
      <a class="public-list-exp" href="/vdetail/41.html" title="乘风2026">
        <img class="lazy" data-src="https://viptulz.com/upload/b.webp"/></a>
      <span class="public-list-prb">正片</span></div></div>
    """
    items = DouZiMi.parse_list_items(list_html, sp.cfg)
    check("list parse (DouZiMi)", len(items) == 2 and items[0]["vod_id"] == "177"
          and items[0]["vod_remarks"] == "更新至第10集")

    detail_html = """
    <div class="detail-pic"><img data-src="https://img.example/p.jpg"/></div>
    <h3 class="slide-info-title hide">测试剧</h3>
    <ul><li><em class="cor4">主演：</em>张三</li><li><em class="cor4">年份：</em>2026</li></ul>
    <div class="anthology-tab nav-swiper"><div class="swiper-wrapper">
      <a class="swiper-slide"><i class="fa"></i>&nbsp;甲线<span class="badge">2</span></a>
      <a class="swiper-slide"><i class="fa"></i>&nbsp;乙线<span class="badge">1</span></a>
    </div></div>
    <div class="anthology-list-box none"><ul>
      <li><a href="/vplay/9-3-2.html">第2集</a></li>
      <li><a href="/vplay/9-3-1.html">第1集</a></li></ul></div>
    <div class="anthology-list-box none"><ul>
      <li><a href="/vplay/9-6-1.html">第1集</a></li></ul></div>
    """
    vod, names, sources = DouZiMi.parse_detail(detail_html, "9")
    check("detail pairing & eps asc", names == ["甲线", "乙线"]
          and list(sources.keys()) == ["3", "6"]
          and [n for n, _ in sources["3"]] == [1, 2])
    check("detail fields are str", all(isinstance(vod[k], str) for k in
          ("vod_name", "vod_actor", "vod_year", "vod_pic")))

    plain = "https://cdn.example.com/v/1/index.m3u8"
    seg = json.dumps({"url": plain, "encrypt": 0, "from": "test"})
    info = QianZiMi.extract_player_aaaa(f"<script>var player_aaaa={seg}</script>")
    check("QianZiMi extract aaaa", bool(info and info["url"] == plain))
    esc = "".join("%{:02X}".format(b) for b in plain.encode("ascii"))
    check("BingZiMi encrypt1", BingZiMi.decode_player_url(esc, 1) == plain)
    enc2 = base64.b64encode(esc.encode("ascii")).decode("ascii")
    check("BingZiMi encrypt2", BingZiMi.decode_player_url(enc2, 2) == plain)
    filler = "<div>填充</div>" * 1200
    page_late = ("<script>if(window.player_aaaa){load(player_aaaa)}</script>"
                 + filler + f'<script>var player_aaaa={seg}</script>')
    check("extract late assignment",
          bool(QianZiMi.extract_player_aaaa(page_late)))
    big_obj = {"flag": "play", "vod_data": {"vod_actor": "演" * 20000},
               "url": plain, "encrypt": 0, "from": "x"}
    check("extract huge vod_data", bool(QianZiMi.extract_player_aaaa(
        f"<script>var player_aaaa={json.dumps(big_obj, ensure_ascii=False)}</script>")))
    info_sq = QianZiMi.extract_player_aaaa(
        "<script>var player_aaaa={'url':'" + plain + "','encrypt':0,'from':'sq'}</script>")
    check("extract single quotes", bool(info_sq and info_sq["from"] == "sq"))
    kind_i, val_i = QianZiMi.extract(
        '<iframe src="https://player.example.com/p?url=x"></iframe>', sp.cfg)
    check("layer iframe hit", kind_i == "url" and "player.example.com" in val_i)

    cfg_js = ('var MacPlayerConfig = {}; MacPlayerConfig.player_list = {'
              '"qq":{"show":"腾讯线","ps":"1","parse":"https://jx.site.com/?url="},'
              '"ikm3u8":{"show":"爱坤","ps":"0","parse":""}};')
    plist = _parse_player_list(cfg_js)
    check("player_list parse", plist.get("qq", {}).get("parse") == "https://jx.site.com/?url="
          and plist.get("qq", {}).get("show") == "腾讯线")

    class _Resp:
        def __init__(self, text="", status=200, url=""):
            self.text = text
            self.status_code = status
            self.url = url
            self.content = text.encode()
            self.headers = {}

    page_url = "https://v.qq.com/x/cover/abc.html"
    play_page = ('<script src="/static/js/playerconfig.js"></script>'
                 f'<script>var player_aaaa={json.dumps({"url": page_url, "encrypt": 0, "from": "qq"})}</script>')

    class _PlaySession:
        def get(self, url, timeout=None, headers=None):
            if "playerconfig" in url:
                return _Resp(cfg_js, url=url)
            if "jx.site.com" in url:
                return _Resp("<html>no json</html>", url=url)
            return _Resp(play_page, url=url)

    sp2 = Spider()
    sp2._cffi = None
    sp2.session = _PlaySession()
    pc = sp2.playerContent("腾讯线", "9-1-1", [])
    check("flag used: show-name line -> site playUrl", pc["parse"] == 1
          and pc.get("playUrl") == "https://jx.site.com/?url="
          and isinstance(pc["header"], dict))

    class _PlaySession2(_PlaySession):
        def get(self, url, timeout=None, headers=None):
            if "jx.site.com" in url:
                return _Resp(json.dumps({"code": 200, "url": plain}), url=url)
            return super().get(url, timeout=timeout, headers=headers)

    sp3 = Spider()
    sp3._cffi = None
    sp3.session = _PlaySession2()
    pc3 = sp3.playerContent("腾讯线", "9-1-1", [])
    check("site parse resolved -> parse0+format", pc3["parse"] == 0
          and pc3["url"] == plain
          and pc3.get("format") == "application/x-mpegURL")

    class _DirectSession:
        def get(self, url, timeout=None, headers=None):
            return _Resp(f'<script>var player_aaaa={json.dumps({"url": plain, "encrypt": 0, "from": "ikm3u8"})}</script>', url=url)

    sp4 = Spider()
    sp4._cffi = None
    sp4.session = _DirectSession()
    pc4 = sp4.playerContent("爱坤", "9-1-1", [])
    check("direct m3u8 -> parse0+format+header dict", pc4["parse"] == 0
          and pc4["url"] == plain and isinstance(pc4["header"], dict)
          and pc4.get("format") == "application/x-mpegURL")

    # detailContent：ids 字符串/列表/多 id（已知问题 9）
    class _DetailSession:
        def get(self, url, timeout=None, headers=None):
            return _Resp(detail_html, url=url)

    sp5 = Spider()
    sp5._cffi = None
    sp5.session = _DetailSession()
    d1 = sp5.detailContent("9")
    d2 = sp5.detailContent(["9", "9"])
    check("detail ids str/list/multi", len(d1["list"]) == 1 and len(d2["list"]) == 2)
    v0 = d1["list"][0]
    check("detail separators $$$ # $", "$$$" in v0["vod_play_from"]
          and "#" in v0["vod_play_url"] and "$" in v0["vod_play_url"])

    # categoryContent 使用 tid（已知问题 7）：mock 校验请求 URL
    seen_urls = []

    class _CatSession:
        def get(self, url, timeout=None, headers=None):
            seen_urls.append(url)
            return _Resp(list_html + '<a href="/vshow/2--------1565---.html">尾页</a>', url=url)

    sp6 = Spider()
    sp6._cffi = None
    sp6.session = _CatSession()
    cat = sp6.categoryContent("2", "3", False, {})
    check("category tid+pg in url, tail pagecount",
          seen_urls and "/vshow/2--------3---.html" in seen_urls[0]
          and cat["pagecount"] == 1565 and len(cat["list"]) == 2)

    # 皆字秘 m3u8 清洗 + localProxy 三元组/404
    m3u8 = ("#EXTM3U\n#EXTINF:5,\nhttps://cdn.example.com/ad123.ts\n"
            "#EXTINF:5,\nhttps://cdn.example.com/seg1.ts\n")
    cleaned = JieZiMi.clean_m3u8(m3u8, sp.cfg)
    check("JieZiMi removes ad segment", "ad123.ts" not in cleaned
          and "seg1.ts" in cleaned)

    class _BadSession:
        def get(self, *a, **k):
            raise requests.RequestException("down")

    sp7 = Spider()
    sp7._cffi = None
    sp7.session = _BadSession()
    res = sp7.localProxy({"type": "img", "url": "https://x.example/a.jpg"})
    check("localProxy [code,mime,body] & failure 404",
          isinstance(res, list) and len(res) == 3 and res[0] == 404)
    check("isVideoFormat", sp.isVideoFormat("https://x/a.m3u8")
          and not sp.isVideoFormat("https://x/a.html"))
    check("manualVideoCheck False", sp.manualVideoCheck() is False)

    tol_html = ('<div class="public-list-box"><a title="顺序剧" href="/vdetail/55.html">'
                '<img data-src="//img.example/x.jpg"/></a>'
                '<span class="public-list-prb">HD</span></div>'
                "<div class='public-list-box'><a href='/vdetail/56.html' title='单引剧'>"
                "<img data-src='https://img.example/y.jpg'/></a></div>")
    tol = DouZiMi.parse_list_items(tol_html, sp.cfg)
    check("list tolerant attr order/quotes", len(tol) == 2
          and tol[0]["vod_name"] == "顺序剧" and tol[1]["vod_name"] == "单引剧"
          and tol[0]["vod_pic"].startswith("https://"))
    dbg_t = DouZiMi.list_debug(list_html, sp.cfg)
    check("list_debug counts", dbg_t["re_items"] == 2 and dbg_t["page_items"] == 2)

    BS = chr(92)
    inner = ('{"flag":"play","encrypt":0,"link":"//vplay/177-1-1.html",'
             '"url":"https://cdn.example.com/v/index.m3u8","from":"qq"}')
    esc = inner.replace(BS, BS + BS).replace('"', BS + '"').replace('/', BS + '/')
    page_str = ('<script>var player_aaaa_str = "' + esc + '";'
                'var player_aaaa = JSON.parse(player_aaaa_str);</script>')
    got_str = QianZiMi.extract_player_aaaa(page_str)
    check("extract string-embedded aaaa (box form)", bool(got_str)
          and got_str["url"] == "https://cdn.example.com/v/index.m3u8"
          and got_str["from"] == "qq")
    alt_html = ('<div class="public-list-box"><a href="/detail/88.html">'
                '<img data-src="https://img.example/z.jpg"/></a>'
                '<span class="public-list-prb">正片</span></div>')
    alt = DouZiMi.parse_list_items(alt_html, sp.cfg)
    check("list alt detail route", len(alt) == 1 and alt[0]["vod_id"] == "88"
          and alt[0]["vod_remarks"] == "正片")

    import zlib as _zlib
    tok = base64.urlsafe_b64encode(
        _zlib.compress("https://v.qq.com/x/cover/abc123.html".encode())).decode()
    check("token decode roundtrip",
          BingZiMi.decode_token_url(tok) == "https://v.qq.com/x/cover/abc123.html")
    check("token decode rejects plain url",
          BingZiMi.decode_token_url("https://a.b/c.m3u8") == "")

    class _TokenSession:
        def get(self, url, timeout=None, headers=None):
            if "playerconfig" in url:
                return _Resp(cfg_js, url=url)
            return _Resp('<script>var player_aaaa={"url":"' + tok
                         + '","encrypt":0,"from":"QAQ"}</script>', url=url)

    sp8 = Spider()
    sp8._cffi = None
    sp8.session = _TokenSession()
    pc8 = sp8.playerContent("QAQ线路", "9-1-1", [])
    check("token url -> real page fallback parse1",
          pc8["parse"] == 1 and pc8["url"] == "https://v.qq.com/x/cover/abc123.html")
    tok_m = base64.urlsafe_b64encode(
        _zlib.compress(plain.encode())).decode()

    class _TokenSession2:
        def get(self, url, timeout=None, headers=None):
            return _Resp('<script>var player_aaaa={"url":"' + tok_m
                         + '","encrypt":0,"from":"QAQ"}</script>', url=url)

    sp9 = Spider()
    sp9._cffi = None
    sp9.session = _TokenSession2()
    pc9 = sp9.playerContent("QAQ线路", "9-1-1", [])
    check("token url -> m3u8 parse0", pc9["parse"] == 0 and pc9["url"] == plain)
    esc_page = list_html.replace("\\", "\\\\").replace('"', '\\"').replace("/", "\\/")
    esc_items = DouZiMi.parse_list_items(esc_page, sp.cfg)
    check("escaped list page unescape fallback", len(esc_items) == 2
          and esc_items[0]["vod_id"] == "177")

    expl = []
    got_expl = BingZiMi.decode_token_url(tok, expl)
    check("token explain success path", got_expl.startswith("https://")
          and any("成功" in e for e in expl))
    tok2 = base64.urlsafe_b64encode(base64.urlsafe_b64encode(
        _zlib.compress(plain.encode()))).decode()
    check("token double-b64 (not eJ-prefixed, skipped by design)",
          BingZiMi.decode_token_url(tok2) == "")

    esc_page = 'var s = "<iframe src=\\"https:\\/\\/gw.example.com\\/ppy.php?url=eJxTOKEN&next=\\/vplay\\/1-1-2.html\\">"'
    gw_full, gw_base = QianZiMi.extract_gateway(esc_page)
    check("gateway extract from escaped page",
          gw_base == "https://gw.example.com/ppy.php?url=" and "eJxTOKEN" in gw_full)
    art = 'var cfg = {"url": "https://cdn.example.com/v/9.m3u8?sign=1", "id": "x"}'
    check("media extract from artplayer page",
          QianZiMi.extract_media_from_player_page(art).startswith("https://cdn.example.com"))

    # v11 网关路线（离线夹具）
    check("build_gateway shape",
          QianZiMi.build_gateway("https://gw.example.com/ppy.php?url=",
                                 "TOK", "//h.example.com/vplay/1-2-4.html")
          == "https://gw.example.com/ppy.php?url=TOK&next=//h.example.com/vplay/1-2-4.html")
    check("build_gateway empty token", QianZiMi.build_gateway("https://g/", "") == "")
    check("media wide escaped json",
          QianZiMi.extract_media_wide(
              '{"url":"https:\\/\\/cdn.example.com\\/v\\/a.m3u8"}')
          == "https://cdn.example.com/v/a.m3u8")
    check("media wide plain mp4",
          QianZiMi.extract_media_wide(
              "<html>var x='https://cdn.example.com/v/b.mp4';</html>")
          == "https://cdn.example.com/v/b.mp4")
    check("next play url",
          Spider()._next_play_url("138906-13-27")
          == "//www.knvod.com/vplay/138906-13-28.html")

    class _FakeResp:
        def __init__(self, text):
            self.status_code = 200
            self.text = text
            self.encoding = None
            self.url = ""
            self.content = text.encode("utf-8")

    sp_gw = Spider()
    sp_gw._get = lambda url, headers=None, transport=None: _FakeResp(
        '{"url":"https://cdn.example.com/v/a.m3u8"}')
    out_gw = sp_gw._gateway_route("超快①", "11-2-3", "", "TOK136", {})
    check("gateway route media -> parse0",
          out_gw.get("parse") == 0
          and out_gw.get("url", "").endswith("a.m3u8"))
    sp_gw2 = Spider()
    sp_gw2._get = lambda url, headers=None, transport=None: _FakeResp(
        "<html>no media here</html>")
    out_gw2 = sp_gw2._gateway_route("超快①", "11-2-3", "", "TOK136", {})
    check("gateway route no-media -> parse1 gateway",
          out_gw2.get("parse") == 1
          and out_gw2.get("playUrl", "").endswith("ppy.php?url=")
          and out_gw2.get("url", "").startswith("TOK136"))
    check("gateway report recorded", len(sp_gw2._play_report) >= 2)

    pcfg_t = QianZiMi.extract_player_config(
        '<script>var config = {"url":"TOK2","title":"x","next":"/v/2"}</script>')
    check("player config extract", pcfg_t.get("url") == "TOK2"
          and pcfg_t.get("title") == "x")
    tok_cfg = base64.urlsafe_b64encode(zlib.compress(
        "https://cdn.example.com/v/cfg.m3u8".encode())).decode()
    check("config url token resolve",
          QianZiMi.resolve_config_url(tok_cfg)
          == "https://cdn.example.com/v/cfg.m3u8")
    tok_json = base64.urlsafe_b64encode(zlib.compress(
        '{"url": "https://cdn.example.com/v/inner.m3u8"}'.encode())).decode()
    check("config url json dig",
          QianZiMi.resolve_config_url(tok_json)
          == "https://cdn.example.com/v/inner.m3u8")
    sp_gw3 = Spider()
    sp_gw3._get = lambda url, headers=None, transport=None: _FakeResp(
        '<script>var config = {"url":"' + tok_cfg + '","title":"t"}</script>')
    out_gw3 = sp_gw3._gateway_route("超快①", "11-2-3", "", "TOK136", {})
    check("gateway config route -> parse0",
          out_gw3.get("parse") == 0
          and out_gw3.get("url", "").endswith("cfg.m3u8"))


    # v30 换址加固：整点偏移重试 + 头/体形态 + vip 兜底
    _orig_time = time.time
    time.time = lambda: 1795068000 + 1800
    try:
        key_prev = QianZiMi.exchange_key("knvod", 1795068000 - 1800)
        seen_posts = []

        class _FakeRespPost:
            def __init__(self, text):
                self.text = text
                self.status_code = 200
                self.encoding = None
                self.url = ""

        def _fake_post_factory(accept_key):
            def _fp(url, data, headers=None):
                seen_posts.append((url, data, headers or {}))
                body = json.loads(data.decode("utf-8"))
                if body.get("key") == accept_key:
                    return _FakeRespPost(
                        '{"code":200,"type":"m3u8",'
                        '"url":"https://cdn.example.com/via.m3u8"}')
                return _FakeRespPost('{"code":403,"msg":"bad key"}')
            return _fp

        sp_ex = Spider()
        sp_ex.init("")
        sp_ex._post = _fake_post_factory(key_prev)
        media_ex, note_ex = sp_ex._gateway_exchange(
            "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
            {"url": "TOK&next=//", "pbgjz": "草，操",
             "dmkey": "d" * 32})
        check("exchange hour-offset retry",
              media_ex.endswith("via.m3u8") and len(seen_posts) == 3)
        _u0, _d0, _h0 = seen_posts[0]
        _b0 = json.loads(_d0.decode("utf-8"))
        check("exchange post shape",
              _u0 == "https://xn--ewr.211997.xyz/kk.php"
              and list(_b0) == ["url", "pbgjz", "dmkey", "key"]
              and _h0.get("X-Requested-With") == "XMLHttpRequest"
              and _h0.get("sec-ch-ua-mobile") == "?1"
              and "Android" in (_h0.get("User-Agent") or ""))

        sp_vip = Spider()
        sp_vip.init("")
        sp_vip._post = lambda url, data, headers=None: _FakeRespPost(
            '{"code":200,"url":"",'
            '"vip":"https://gw2.example.com/NB.php?id=1"}')

        def _vip_get(url, headers=None, transport=None):
            resp = _FakeRespPost("<html></html>")
            resp.url = "https://cdn.example.com/final.m3u8"
            return resp

        sp_vip._get = _vip_get
        media_vip, _note_vip = sp_vip._gateway_exchange(
            "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
            {"url": "TOK", "pbgjz": "", "dmkey": ""})
        check("exchange vip fallback",
              media_vip == "https://cdn.example.com/final.m3u8")
    finally:
        time.time = _orig_time
    # v31 浏览器复刻端到端：网关 GET 无 Referer + sec-fetch，
    # config 的 pbgjz/dmkey 原样进 POST 体，响应回真链
    gw_page_full = (
        '<script>var config = {"url":"TOK&next=//",'
        '"pbgjz":"草，操","dmkey":"' + "f" * 32 + '",'
        '"next":"//"}</script>')
    seen_get_hdrs = []
    seen_post_body = []

    class _FakeRespFull:
        def __init__(self, text):
            self.text = text
            self.status_code = 200
            self.encoding = None
            self.url = ""

    sp_rep = Spider()
    sp_rep.init("")

    def _rep_get(url, headers=None, transport=None):
        seen_get_hdrs.append(headers or {})
        return _FakeRespFull(gw_page_full)

    def _rep_post(url, data, headers=None):
        seen_post_body.append(data.decode("utf-8"))
        return _FakeRespFull(
            '{"code":200,"type":"m3u8",'
            '"url":"https://cdn.example.com/rep.m3u8"}')

    sp_rep._get = _rep_get
    sp_rep._post = _rep_post
    out_rep = sp_rep._gateway_route("超快①", "11-2-3", "", "TOK", {})
    _gh = seen_get_hdrs[0] if seen_get_hdrs else {}
    _pb = json.loads(seen_post_body[0]) if seen_post_body else {}
    check("browser replica end-to-end",
          out_rep.get("parse") == 0
          and out_rep.get("url", "").endswith("rep.m3u8")
          and _gh.get("Referer") is None
          and _gh.get("Sec-Fetch-Dest") == "iframe"
          and "HuaweiBrowser" in (_gh.get("User-Agent") or "")
          and _pb.get("pbgjz") == "草，操"
          and _pb.get("dmkey") == "f" * 32)
    # v32 vip 主路 + 诱饵校验
    _code_t, _url_t, _vip_t = QianZiMi.parse_exchange_obj(
        '{"code":400,"url":"https://decoy.example.com/x.m3u8",'
        '"vip":"https://gw.example.com/NB.php?id=1"}')
    check("exchange obj parse",
          _code_t == 400 and _url_t.endswith("x.m3u8")
          and _vip_t.endswith("NB.php?id=1"))
    _ts_playlist = ("#EXTM3U\n#EXT-X-TARGETDURATION:4\n"
                    "#EXTINF:4,\nhttps://cdn.example.com/s1.ts\n"
                    "#EXTINF:4,\nhttps://cdn.example.com/s2.ts\n")
    _img_playlist = ("#EXTM3U\n#EXT-X-TARGETDURATION:3\n"
                     "#EXTINF:3,\nhttps://img.example.com/a.jpg\n"
                     "#EXTINF:3,\nhttps://img.example.com/b.jpg\n")
    check("playlist decoy detect",
          Spider._playlist_is_decoy(_img_playlist)
          and not Spider._playlist_is_decoy(_ts_playlist))

    class _FakeRespV32:
        def __init__(self, text, url=""):
            self.text = text
            self.status_code = 200
            self.encoding = None
            self.url = url

    sp_v32 = Spider()
    sp_v32.init("")
    sp_v32._post = lambda url, data, headers=None: _FakeRespV32(
        '{"code":400,'
        '"url":"https://decoy.example.com/x.m3u8",'
        '"vip":"https://gw.example.com/NB.php?id=1"}')
    sp_v32._get = lambda url, headers=None, transport=None: \
        _FakeRespV32(_ts_playlist, url=url)
    media_32, _n32 = sp_v32._gateway_exchange(
        "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
        {"url": "TOK", "pbgjz": "", "dmkey": ""})
    check("exchange vip playlist wins over decoy url",
          media_32 == "https://gw.example.com/NB.php?id=1")

    sp_v32b = Spider()
    sp_v32b.init("")
    sp_v32b._post = lambda url, data, headers=None: _FakeRespV32(
        '{"code":400,"url":"https://decoy.example.com/x.m3u8"}')
    sp_v32b._get = lambda url, headers=None, transport=None: \
        _FakeRespV32(_img_playlist, url=url)
    media_32b, _n32b = sp_v32b._gateway_exchange(
        "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
        {"url": "TOK", "pbgjz": "", "dmkey": ""})
    check("exchange decoy-only rejected", media_32b == "")
    # v33 回归：真网关页 config 带尾随逗号，四键必须全解析
    real_cfg_page = (
        '<script type="text/javascript">\n'
        '        var config = {\n'
        '            "url":"TOK&next=//&title=x",\n'
        '            "pbgjz":"草，操",\n'
        '            "dmkey":"' + "a1" * 16 + '",\n'
        '            "next":"//",\n'
        '\t\t};\n'
        '\t\tstray.start();\n'
        '    </script>')
    pcfg_real = QianZiMi.extract_player_config(real_cfg_page)
    check("player config trailing comma full keys",
          pcfg_real.get("url") == "TOK&next=//&title=x"
          and pcfg_real.get("pbgjz") == "草，操"
          and pcfg_real.get("dmkey") == "a1" * 16
          and pcfg_real.get("next") == "//")
    # v34: NB 真列表（.png 伪装、大规模）不得判诱饵 + 剥头链
    _nb_like = "#EXTM3U\n" + "".join(
        f"#EXTINF:5.0,\nhttps://nadou.example.com/s{i}.png\n"
        for i in range(120))
    check("nb-like playlist not decoy",
          not Spider._playlist_is_decoy(_nb_like)
          and Spider._playlist_segs_are_images(_nb_like))
    _ts_packets = b"".join(b"\x47" + bytes(187) for _ in range(4))
    _fake_seg = b"\x89PNG\r\n\x1a\n" + bytes(33) + _ts_packets
    check("ts start offset 41", Spider._ts_start(_fake_seg) == 41
          and Spider._ts_start(_ts_packets) == 0)

    class _FakeRespNB:
        def __init__(self, text="", content=b"", url=""):
            self.text = text
            self.content = content
            self.status_code = 200
            self.encoding = None
            self.url = url
            self.headers = {}

    sp_nb = Spider()
    sp_nb.init("")
    sp_nb.getProxyUrl = lambda: "http://127.0.0.1:9978/proxy?do=py"
    sp_nb._get = lambda url, headers=None, transport=None: \
        _FakeRespNB(content=_fake_seg, url=url)
    seg_out = sp_nb.localProxy(
        {"type": "nbseg", "url": "https://nadou.example.com/s0.png"})
    check("nbseg strips png header",
          seg_out[0] == 200 and seg_out[2][:1] == b"\x47"
          and len(seg_out[2]) == len(_ts_packets))
    sp_nb._get = lambda url, headers=None, transport=None: \
        _FakeRespNB(text=_nb_like, url=url)
    pl_out = sp_nb.localProxy(
        {"type": "nbm3u8", "url": "https://gw.example.com/NB.php?id=1"})
    check("nbm3u8 rewrites segments to nbseg",
          pl_out[0] == 200 and "type=nbseg" in pl_out[2]
          and "nadou.example.com" in pl_out[2])
    sp_nb._post = lambda url, data, headers=None: _FakeRespNB(
        text='{"code":400,'
             '"url":"https://decoy.example.com/x.m3u8",'
             '"vip":"https://gw.example.com/NB.php?id=1"}')
    sp_nb._get = lambda url, headers=None, transport=None: \
        _FakeRespNB(text=_nb_like,
                    url="https://gw.example.com/NB.php?id=1")
    media_nb, _nnb = sp_nb._gateway_exchange(
        "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
        {"url": "TOK", "pbgjz": "x", "dmkey": "y"})
    check("exchange vip disguised playlist via strip proxy",
          "type=nbm3u8" in media_nb)
    # v35 线路名分档排序（稳定、成对不乱序）
    sp35 = Spider()
    sp35.init("")
    pairs35 = [("超快U", "u1"), ("蓝光4K线", "u2"), ("高清", "u3"),
               ("不卡①", "u4"), ("1080P超清", "u5"), ("标清", "u6")]
    sorted35 = sp35._sort_line_pairs(pairs35)
    check("line sort by quality name",
          [p[0] for p in sorted35] == ["蓝光4K线", "1080P超清",
                                       "高清", "标清", "超快U",
                                       "不卡①"]
          and [p[1] for p in sorted35] == ["u2", "u5", "u3", "u6",
                                           "u1", "u4"])
    # v36: 0h 只回诱饵、+1h 回 vip → 必须猎到 vip
    _orig_time36 = time.time
    time.time = lambda: 1795068000 + 1800
    try:
        key_now36 = QianZiMi.exchange_key("knvod", 1795068000 + 1800)
        key_next36 = QianZiMi.exchange_key(
            "knvod", 1795068000 + 1800 + 3600)

        class _FakeResp36:
            def __init__(self, text, url=""):
                self.text = text
                self.status_code = 200
                self.encoding = None
                self.url = url

        def _post36(url, data, headers=None):
            body = json.loads(data.decode("utf-8"))
            if body.get("key") == key_next36:
                return _FakeResp36(
                    '{"code":200,"url":"https://decoy.example.com'
                    '/x.m3u8","vip":"https://gw.example.com'
                    '/NB.php?id=9"}')
            if body.get("key") == key_now36:
                return _FakeResp36(
                    '{"code":400,"url":"https://decoy.example.com'
                    '/x.m3u8"}')
            return _FakeResp36('{"code":403}')

        sp36 = Spider()
        sp36.init("")
        sp36._post = _post36
        sp36._get = lambda url, headers=None, transport=None: \
            _FakeResp36("#EXTM3U\n#EXTINF:5,\n"
                        "https://cdn.example.com/s1.ts\n", url=url)
        media36, _n36 = sp36._gateway_exchange(
            "https://xn--ewr.211997.xyz/ppy.php?url=TOK",
            {"url": "TOK", "pbgjz": "x", "dmkey": "y"})
        check("exchange hunts vip across offsets",
              media36 == "https://gw.example.com/NB.php?id=9")
    finally:
        time.time = _orig_time36

    # v36: 缓存页令牌过期 → 现拉换新令牌重试成功
    sp36b = Spider()
    sp36b.init("")
    page_a = ('<script>var player_aaaa={"from":"QAQ",'
              '"url":"eJTOKA","encrypt":0};</script>')
    page_b = ('<script>var player_aaaa={"from":"QAQ",'
              '"url":"eJTOKB","encrypt":0};</script>')
    sp36b._url = lambda kind, pid=None: \
        "https://www.knvod.com/vplay/1-1-1.html"
    sp36b._fetch_cached = lambda url: page_a
    sp36b._fetch = lambda url, **kw: page_b
    seen_toks = []

    def _route36(flag, pid, text, token, header):
        seen_toks.append(token)
        if token == "eJTOKB":
            return {"parse": 0, "jx": 0, "playUrl": "",
                    "url": "https://cdn.example.com/ok.m3u8",
                    "header": {}}
        return {"parse": 1, "jx": 1, "playUrl": "", "url": token,
                "header": {}}

    sp36b._gateway_route = _route36
    out36 = sp36b.playerContent("超快U", "1-1-1", [])
    check("player fresh-token retry",
          out36.get("parse") == 0 and seen_toks == ["eJTOKA",
                                                    "eJTOKB"])
    # v37: 短标题截断 + 复刻候选形态（对抓包查询结构）
    check("page title short form",
          QianZiMi.page_title(
              "<title>连续剧《嫁金钗》27在线观看-柯南影视-追热播"
              "电视剧-看最新电影</title>")
          == "连续剧《嫁金钗》27在线观看")
    _rep_url = QianZiMi.build_gateway(
        "https://xn--ewr.211997.xyz/ppy.php?url=", "TOK", "//",
        "连续剧《嫁金钗》30在线观看")
    _rep_q = dict(p.split("=", 1) for p in
                  _rep_url.split("?", 1)[1].split("&"))
    check("gateway replica shape",
          _rep_q.get("url") == "TOK" and _rep_q.get("next") == "//"
          and unquote(_rep_q.get("title", ""))
          == "连续剧《嫁金钗》30在线观看")
    check("gateway build with title",
          QianZiMi.build_gateway(
              "https://gw.example.com/ppy.php?url=", "TOK",
              "//www.knvod.com/vplay/1-1-1.html", "剧名 第1集")
          == "https://gw.example.com/ppy.php?url=TOK"
             "&next=//www.knvod.com/vplay/1-1-1.html"
             "&title=%E5%89%A7%E5%90%8D%20%E7%AC%AC1%E9%9B%86")

    print(f"SELF-TEST {ok}/{total}")
    return ok == total


if __name__ == "__main__":
    if "--live" in sys.argv:
        sp = Spider()
        sp.init("")
        print(f"名称: {sp.getName()}  依赖: {sp.getDependence()}")
        print("=== homeContent ===")
        print(json.dumps(sp.homeContent(True), ensure_ascii=False))
        print("home videos:", len(sp.homeVideoContent().get("list", [])))
        cat = sp.categoryContent("1", "1", False, {})
        print("category1:", len(cat.get("list", [])), "pagecount:", cat.get("pagecount"))
        sr = sp.searchContent("沧元图", False, "1")
        print("search:", len(sr.get("list", [])))
        if cat.get("list"):
            det = sp.detailContent([cat["list"][0]["vod_id"]])
            print(json.dumps(det, ensure_ascii=False)[:600])
            v = det["list"][0]
            first = (v.get("vod_play_url", "").split("#")[0].split("$")[-1])
            if first:
                print("play:", json.dumps(sp.playerContent(
                    v.get("vod_play_from", "").split("$$$")[0], first, []),
                    ensure_ascii=False))
        print("diag:", sp._diag_vod()["vod_content"])
    else:
        sys.exit(0 if self_test() else 1)
