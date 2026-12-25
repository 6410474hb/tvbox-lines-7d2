# -*- coding: utf-8 -*-
import sys
import json
import time
import random
import hashlib
import hmac
import urllib.request
import urllib.parse
import ssl
import gzip
import zlib
import http.cookiejar

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.site_url = "https://honeypeach.cc"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": "https://honeypeach.cc/",
            "Connection": "close"
        }
        self.ssl_ctx = ssl.create_default_context()
        self.ssl_ctx.check_hostname = False
        self.ssl_ctx.verify_mode = ssl.CERT_NONE
        # cookie 持久化: /api/handshake 的 PoW challenge 绑在 session cookie 上,
        # 不带 cookie 回传 token 会被当成新会话不断重发 challenge
        self._cj = http.cookiejar.CookieJar()
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self._cj),
            urllib.request.HTTPSHandler(context=self.ssl_ctx))
        self.dev_id = "%x%x" % (random.randint(10000000, 99999999), int(time.time() * 1000))
        self.sid = ""
        self.skey = ""
        self.sk_exp = 0

    def _hp_hash(self, s):
        h = 0x811C9DC5
        for ch in s:
            h ^= ord(ch)
            h = (h * 0x01000193) & 0xFFFFFFFF
        return h

    def _hp_pow(self, chal, nonce):
        h = self._hp_hash("%s:%s" % (chal, nonce))
        for _ in range(4):
            hex_str = ("%08x" % h)[-8:]
            h = self._hp_hash(hex_str + chal)
        return ("%08x" % h)[-8:]

    def _hp_solve(self, chal, bits=16):
        want = "0" * (bits >> 2)
        n = 0
        while n < 20000000:
            nx = hex(n)[2:]
            hx = self._hp_pow(chal, nx)
            if hx.startswith(want):
                return "%s.%s" % (chal, nx)
            n += 1
        return ""

    def _raw_fetch(self, url, method="GET", headers=None, body_bytes=None, timeout=8):
        req_headers = dict(self.headers)
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(url, data=body_bytes, headers=req_headers, method=method)
        try:
            with self._opener.open(req, timeout=timeout) as resp:
                code = resp.getcode()
                raw_bytes = resp.read()
                encoding = resp.headers.get("Content-Encoding", "").lower()
                if "gzip" in encoding:
                    try:
                        raw_bytes = gzip.decompress(raw_bytes)
                    except Exception:
                        pass
                elif "deflate" in encoding:
                    try:
                        raw_bytes = zlib.decompress(raw_bytes)
                    except Exception:
                        pass
                text = raw_bytes.decode("utf-8", errors="ignore")
                return {"status": code, "content": text, "error": ""}
        except urllib.error.HTTPError as e:
            return {"status": e.code, "content": e.read().decode("utf-8", errors="ignore"), "error": str(e)}
        except Exception as e:
            return {"status": 0, "content": "", "error": str(e)}

    def _ensure_handshake(self):
        now = int(time.time())
        if self.sid and self.skey and now < (self.sk_exp - 60):
            return True

        hs_url = urllib.parse.urljoin(self.site_url, "/api/handshake?dev=" + urllib.parse.quote(self.dev_id))
        res = self._raw_fetch(hs_url, method="GET", timeout=6)
        if res["status"] != 200 or not res["content"]:
            return False

        try:
            d = json.loads(res["content"])
        except Exception:
            return False

        if d.get("need_chal"):
            chal = d["need_chal"]
            bits = int(d.get("bits", 16))
            tok = self._hp_solve(chal, bits)
            if not tok:
                return False
            chal_url = hs_url + "&c=" + urllib.parse.quote(tok)
            res = self._raw_fetch(chal_url, method="GET", timeout=6)
            if res["status"] != 200 or not res["content"]:
                return False
            try:
                d = json.loads(res["content"])
            except Exception:
                return False

        if d.get("sid") and d.get("skey"):
            self.sid = d["sid"]
            self.skey = d["skey"]
            self.sk_exp = int(d.get("exp", 0))
            return True
        return False

    def _signed_fetch(self, path, method="GET", params=None, body=None, timeout=8):
        if not self._ensure_handshake():
            url = urllib.parse.urljoin(self.site_url, path)
            if params:
                url += ("?" + urllib.parse.urlencode(params))
            return self._raw_fetch(url, method=method, timeout=timeout)

        query_str = urllib.parse.urlencode(params) if params else ""
        body_str = json.dumps(body) if body is not None else ""
        body_bytes = body_str.encode("utf-8") if body_str else None

        body_hash = hashlib.sha256(body_str.encode("utf-8") if body_str else b"").hexdigest()
        ts = "%d" % int(time.time())
        nonce = "%x%x" % (random.randint(100000, 999999), int(time.time() * 1000))

        canon = "%s\n%s\n%s\n%s\n%s\n%s\n%s" % (
            method.upper(),
            path,
            query_str,
            body_hash,
            ts,
            nonce,
            self.sid
        )

        try:
            key_bytes = bytes.fromhex(self.skey)
            sig = hmac.new(key_bytes, canon.encode("utf-8"), hashlib.sha256).hexdigest()
        except Exception:
            sig = ""

        req_headers = {
            "X-Hp-Sid": self.sid,
            "X-Hp-Ts": ts,
            "X-Hp-Nonce": nonce,
            "X-Hp-Sign": sig
        }
        if body_bytes:
            req_headers["Content-Type"] = "application/json"

        full_url = urllib.parse.urljoin(self.site_url, path)
        if query_str:
            full_url += ("?" + query_str)

        res = self._raw_fetch(full_url, method=method, headers=req_headers, body_bytes=body_bytes, timeout=timeout)
        if res["status"] == 401:
            self.sid = ""
            self.skey = ""
            if self._ensure_handshake():
                return self._signed_fetch(path, method=method, params=params, body=body, timeout=timeout)
        return res

    def _format_cover(self, mod, url):
        if not url:
            return ""
        if mod == "live" or url.startswith("/") or "://" not in url:
            if url.startswith("/"):
                return urllib.parse.urljoin(self.site_url, url)
            return url
        return urllib.parse.urljoin(self.site_url, "/cover/%s?u=%s" % (mod, urllib.parse.quote(url)))

    def init(self, extend=""):
        pass

    def homeContent(self, filter):
        classes = [
            {"type_id": "video", "type_name": "蜜桃视频"},
            {"type_id": "duanju", "type_name": "蜜桃短剧"},
            {"type_id": "caibian", "type_name": "擦边短剧"},
            {"type_id": "shortv", "type_name": "蜜桃动漫"},
            {"type_id": "guochan", "type_name": "国产精品"},
            {"type_id": "heiliao", "type_name": "黑料吃瓜"},
            {"type_id": "live", "type_name": "蜜桃直播"}
        ]

        filters = {
            "video": [
                {
                    "key": "cat",
                    "name": "分类",
                    "value": [
                        {"n": "最近更新", "v": "new"},
                        {"n": "新作上市", "v": "release"},
                        {"n": "中文字幕", "v": "chinese-subtitle"},
                        {"n": "麻豆传媒", "v": "madou"},
                        {"n": "无码流出", "v": "uncensored-leak"},
                        {"n": "FC2", "v": "fc2"},
                        {"n": "热门", "v": "monthly-hot"},
                        {"n": "VR", "v": "genres/VR"},
                        {"n": "HEYZO", "v": "heyzo"},
                        {"n": "东京热", "v": "tokyohot"},
                        {"n": "一本道", "v": "1pondo"},
                        {"n": "Caribbeancom", "v": "caribbeancom"},
                        {"n": "Caribbeancompr", "v": "caribbeancompr"},
                        {"n": "SIRO", "v": "siro"},
                        {"n": "LUXU", "v": "luxu"},
                        {"n": "TWAV", "v": "twav"},
                        {"n": "Furuke", "v": "furuke"},
                        {"n": "今日热门", "v": "today-hot"},
                        {"n": "本週热门", "v": "weekly-hot"}
                    ]
                }
            ],
            "duanju": [
                {
                    "key": "cat",
                    "name": "板块",
                    "value": [
                        {"n": "精选", "v": "all"},
                        {"n": "赤果短剧", "v": "chiguo"},
                        {"n": "魔改短剧", "v": "mod"},
                        {"n": "黄豆原创", "v": "yuandou"},
                        {"n": "真人短剧", "v": "zhenren"},
                        {"n": "动漫", "v": "erciyuan"},
                        {"n": "影院", "v": "aiman"},
                        {"n": "推荐", "v": "tuijian"},
                        {"n": "AI成人短剧", "v": "duanju"},
                        {"n": "AI成人漫剧", "v": "manju"},
                        {"n": "AI换脸", "v": "huanlian"},
                        {"n": "AI魔改", "v": "mogai"},
                        {"n": "排行榜", "v": "rank"},
                        {"n": "怦然心动", "v": "pengran"}
                    ]
                }
            ],
            "caibian": [
                {
                    "key": "cat",
                    "name": "排序",
                    "value": [
                        {"n": "最新", "v": "0"},
                        {"n": "推荐", "v": "1"},
                        {"n": "全部", "v": "2"}
                    ]
                }
            ],
            "shortv": [
                {
                    "key": "cat",
                    "name": "源频道",
                    "value": [
                        {"n": "全部", "v": "all"},
                        {"n": "Hanime", "v": "Hanime"},
                        {"n": "NaughtyMachinima", "v": "NaughtyMachinima"},
                        {"n": "HS日本4K动漫", "v": "HS日本4K动漫"}
                    ]
                }
            ],
            "heiliao": [
                {
                    "key": "cat",
                    "name": "频道",
                    "value": [
                        {"n": "最新", "v": "0"},
                        {"n": "推荐", "v": "1"}
                    ]
                }
            ],
            "live": [
                {
                    "key": "cat",
                    "name": "分类与地区",
                    "value": [
                        {"n": "女主播", "v": "girls"},
                        {"n": "情侣", "v": "couples"},
                        {"n": "男主播", "v": "men"},
                        {"n": "跨性别", "v": "trans"},
                        {"n": "中国", "v": "cn"},
                        {"n": "日本", "v": "jp"},
                        {"n": "韩国", "v": "kr"},
                        {"n": "美国", "v": "us"},
                        {"n": "泰国", "v": "th"},
                        {"n": "越南", "v": "vn"},
                        {"n": "俄罗斯", "v": "ru"}
                    ]
                }
            ]
        }

        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        page = int(pg) if pg else 1
        cat = extend.get("cat", "")
        
        src_map = {
            "video": "missav",
            "shortv": "dongman",
            "chiguo": "chiguo",
            "pengran": "pengran",
            "tuijian": "huangguo",
            "duanju": "huangguo",
            "manju": "huangguo",
            "huanlian": "huangguo",
            "mogai": "huangguo",
            "rank": "huangguo"
        }
        
        src = src_map.get(cat, src_map.get(tid, "huangdou"))
        if tid == "guochan":
            src = "guochan"

        params = {
            "key": tid,
            "page": page
        }
        if cat:
            params["cat"] = cat
        if src:
            params["src"] = src
        if extend.get("sub"):
            params["sub"] = extend.get("sub")
        if extend.get("nav"):
            params["nav"] = extend.get("nav")

        res = self._signed_fetch("/api/module", params=params, timeout=10)
        
        cards = []
        has_more = False
        pagecount = page
        
        try:
            data = json.loads(res["content"])
            raw_list = data.get("list", [])
            has_more = bool(data.get("has_more", False))
            if has_more:
                pagecount = page + 1
            
            cover_mod = src if tid == "duanju" else tid
            for item in raw_list:
                item_id = str(item.get("id") or item.get("code") or "")
                if not item_id:
                    continue
                
                title = str(item.get("title") or item_id).strip()
                cover_url = item.get("cover_n") or item.get("cover") or ""
                pic = self._format_cover(cover_mod, cover_url)
                
                raw_remark = item.get("remark") or item.get("desc") or ""
                if raw_remark:
                    remarks = "蝴蝶影视 | %s" % raw_remark.strip()
                else:
                    remarks = "蝴蝶影视"
                
                card = {
                    "vod_id": "%s@@%s@@%s" % (tid, item_id, src),
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks
                }
                cards.append(card)
        except Exception:
            pass

        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": len(cards),
            "total": 9999 if has_more else (page * len(cards))
        }

    def detailContent(self, ids):
        vod_id = ids[0] if isinstance(ids, list) else ids
        parts = vod_id.split("@@")
        
        mod = parts[0]
        real_id = parts[1] if len(parts) > 1 else vod_id
        src = parts[2] if len(parts) > 2 else ""

        detail_path = "/api/detail/%s/%s" % (mod, urllib.parse.quote(real_id))
        params = {}
        if src:
            params["src"] = src

        res = self._signed_fetch(detail_path, params=params, timeout=10)
        
        vod = {
            "vod_id": vod_id,
            "vod_name": real_id,
            "vod_pic": "",
            "vod_bg": "",
            "vod_background": "",
            "vod_banner": "",
            "vod_year": "",
            "vod_area": "蜜桃",
            "vod_remarks": "蝴蝶影视",
            "vod_actor": "🦋 TG群: @tvshare23",
            "vod_director": "🦋 蝴蝶影视",
            "vod_content": "🦋 蝴蝶影视提醒：本影片仅供测试交流，请勿用于非法用途！",
            "vod_play_from": "蜜桃专线",
            "vod_play_url": ""
        }

        play_urls = []
        try:
            data = json.loads(res["content"])
            det = data.get("detail", {})
            if det:
                title = det.get("title") or real_id
                vod["vod_name"] = str(title).strip()
                
                cover_mod = src if mod == "duanju" else mod
                cover_raw = det.get("cover") or ""
                pic_url = self._format_cover(cover_mod, cover_raw)
                vod["vod_pic"] = pic_url
                vod["vod_bg"] = pic_url
                vod["vod_background"] = pic_url
                vod["vod_banner"] = pic_url
                
                if det.get("date"):
                    vod["vod_year"] = str(det["date"])
                
                raw_desc = det.get("desc") or ""
                vod["vod_content"] = "🦋 蝴蝶影视官方交流群: @tvshare23\n\n%s" % raw_desc
                
                episodes = det.get("episodes", [])
                if episodes:
                    for ep_item in episodes:
                        ep_no = str(ep_item.get("ep", "1"))
                        raw_name = str(ep_item.get("name") or ("第%s集" % ep_no))
                        if raw_name.isdigit():
                            raw_name = "第%s集" % raw_name
                        
                        is_lock = ep_item.get("lock")
                        if is_lock:
                            ep_display = "%s[预告10s]" % raw_name
                        else:
                            ep_display = raw_name
                        
                        play_token = "%s@@%s@@%s@@%s" % (mod, real_id, ep_no, src)
                        play_urls.append("%s$%s" % (ep_display, play_token))
                else:
                    play_token = "%s@@%s@@1@@%s" % (mod, real_id, src)
                    play_urls.append("正片$%s" % play_token)
        except Exception:
            play_token = "%s@@%s@@1@@%s" % (mod, real_id, src)
            play_urls.append("正片$%s" % play_token)

        vod["vod_play_url"] = "#".join(play_urls)
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        parts = id.split("@@")
        mod = parts[0]
        real_id = parts[1] if len(parts) > 1 else id
        ep = parts[2] if len(parts) > 2 else "1"
        src = parts[3] if len(parts) > 3 else ""

        play_path = "/api/play/%s/%s/%s" % (mod, urllib.parse.quote(real_id), ep)
        params = {}
        if src:
            params["src"] = src

        res = self._signed_fetch(play_path, params=params, timeout=10)
        
        final_url = ""
        try:
            data = json.loads(res["content"])
            pl = data.get("play", {})
            raw_src = pl.get("src") or ""
            raw_proxy = pl.get("src_proxy") or ""
            
            if "preview-r10" in raw_src and raw_proxy:
                chosen = raw_proxy
            else:
                chosen = raw_src or raw_proxy
            
            if chosen:
                if chosen.startswith("/"):
                    final_url = urllib.parse.urljoin(self.site_url, chosen)
                else:
                    final_url = chosen
        except Exception:
            pass

        if final_url:
            lower_url = final_url.lower()
            if ".m3u8" not in lower_url and ".mp4" not in lower_url and ".mpd" not in lower_url:
                sep = "&" if "?" in final_url else "?"
                final_url = final_url + sep + "format=.m3u8"

        headers = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": "https://honeypeach.cc/"
        }
        
        if "hembed.com" in final_url or "hanime" in final_url:
            headers["Referer"] = "https://hanime1.me/"

        return {
            "parse": 0,
            "url": final_url,
            "header": headers
        }

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if pg else 1
        search_mods = ["video", "duanju", "shortv", "guochan", "caibian"]
        
        cards = []
        for mod in search_mods:
            params = {
                "key": mod,
                "kw": key,
                "page": page
            }
            res = self._signed_fetch("/api/search", params=params, timeout=8)
            try:
                data = json.loads(res["content"])
                raw_list = data.get("list", [])
                for item in raw_list:
                    item_id = str(item.get("id") or item.get("code") or "")
                    if not item_id:
                        continue
                    
                    item_src = str(item.get("src") or mod)
                    title = str(item.get("title") or item_id).strip()
                    cover_url = item.get("cover_n") or item.get("cover") or ""
                    pic = self._format_cover(item_src if mod == "duanju" else mod, cover_url)
                    
                    raw_remark = item.get("remark") or item.get("desc") or ""
                    if raw_remark:
                        remarks = "蝴蝶影视 | %s" % raw_remark.strip()
                    else:
                        remarks = "蝴蝶影视"
                    
                    card = {
                        "vod_id": "%s@@%s@@%s" % (mod, item_id, item_src),
                        "vod_name": title,
                        "vod_pic": pic,
                        "vod_remarks": remarks
                    }
                    cards.append(card)
            except Exception:
                continue

        return {
            "list": cards,
            "page": page,
            "pagecount": page + 1 if len(cards) >= 10 else page,
            "limit": len(cards),
            "total": len(cards)
        }

    def action(self, action):
        return None

    def liveContent(self):
        return {}

    def localProxy(self, params):
        return [200, "text/plain", ""]

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def destroy(self):
        pass

# ================================================================ 服务器模式 (ysp-live 式)
#   python3 HAMT.py [port]            # 默认19533, 起 HTTP 服务
#   python3 HAMT.py --static -o honeypeach.m3u
#
#   /all.m3u              聚合订阅: 第 1 块 (1--pages 页), 条目 -> 本机 /v/<id>.m3u8
#   /all-2.m3u            第 2 块; 也支持 ?chunk=2 (参数优先)
#   /cat/<type_id>.m3u    单个分类, 同样支持 -N / ?chunk=
#   /v/<id>.m3u8          实时解析播放地址 (detail 取分集 -> /api/play 直链),
#                         m3u8 由服务端跟 variant 并转绝对地址后下发
#   /health               健康检查
#
# 说明: 短剧按"分集"展开为条目 (剧名 第01集); 锁定的 [预告10s] 只放预告, 跳过。
#       Spider 类原封不动 (cookie 持久化是握手必需的前置修复), TVBox 照常用。

import threading as _threading
import argparse as _argparse
import re as _re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urljoin as _urljoin, quote as _quote, unquote as _unquote

SRV_PAGES = 5        # 每块抓几页 (--pages)
SRV_CACHE_MINS = 10  # 分类/分集缓存分钟数
SRV_TIMEOUT = 15     # m3u8 下发超时秒数
SRV_VID_CACHE_SECS = 120  # 解析出的播放地址缓存秒数

UA_HP = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
         "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36")
REFERER_HP = "https://honeypeach.cc/"
REFERER_HANIME = "https://hanime1.me/"

_spider = None
_spider_lock = _threading.Lock()
_cat_cache = {}   # (tid, chunk) -> (ts, [(play_token, title, pic)])
_vid_cache = {}   # play_token -> (ts, play_url)
_cache_lock = _threading.Lock()


def _log(msg):
    print(msg, flush=True)


def get_spider():
    global _spider
    with _spider_lock:
        if _spider is None:
            _spider = Spider()
            _spider.init("")
        return _spider


def srv_cats():
    return get_spider().homeContent(False).get("class", [])


def _m3u_title(name):
    return _re.sub(r"\s+", " ", str(name or "")).strip().replace(",", "，")


def _m3u_header_attrs():
    # 与 Spider.playerContent 声明的 header 对齐, 供播放器直连 CDN 分片时携带
    return 'http-user-agent="%s" http-referer="%s"' % (UA_HP, REFERER_HP)


def _referer_for(url):
    # 与 Spider.playerContent 的 hanime 特例对齐
    if "hembed.com" in url or "hanime" in url:
        return REFERER_HANIME
    return REFERER_HP


def _episodes_of(vod_id, vod_name):
    """detailContent -> [(play_token, title, pic)]。锁定的[预告10s]跳过。"""
    sp = get_spider()
    try:
        data = sp.detailContent(vod_id)
    except Exception as e:
        _log("  detail 失败 %s: %s" % (vod_id[:40], e))
        return []
    vods = data.get("list", []) if isinstance(data, dict) else []
    if not vods:
        return []
    vod = vods[0]
    pic = vod.get("vod_pic", "") or ""
    name = _m3u_title(vod.get("vod_name") or vod_name)
    eps = []
    for part in str(vod.get("vod_play_url", "") or "").split("#"):
        if "$" not in part:
            continue
        display, token = part.split("$", 1)
        display = display.strip()
        token = token.strip()
        if not token:
            continue
        if "预告" in display:  # 锁定的预告分集, 只放 10s, 跳过
            continue
        if display == "正片":
            title = name
        else:
            title = "%s %s" % (name, _m3u_title(display))
        eps.append((token, title, pic))
    return eps


def cached_category(tid, chunk=1):
    sp = get_spider()
    pages = SRV_PAGES
    chunk = max(1, int(chunk))
    start = (chunk - 1) * pages + 1   # 第 chunk 块: start..end 页, 块之间不重叠
    end = chunk * pages
    now = time.time()
    key = (tid, chunk)
    with _cache_lock:
        hit = _cat_cache.get(key)
        if hit and now - hit[0] < SRV_CACHE_MINS * 60:
            return hit[1]
    videos = []  # (play_token, title, pic)
    for pg in range(start, end + 1):
        try:
            data = sp.categoryContent(tid, pg, False, {})
        except Exception as e:
            _log("  [%s] 第%d页 列表抓取失败: %s" % (tid, pg, e))
            break
        cards = data.get("list", []) if isinstance(data, dict) else []
        if not cards:
            break
        _log("  [%s] 第%d页 %d 个作品, 取分集..." % (tid, pg, len(cards)))
        for c in cards:
            vid = str(c.get("vod_id", "") or "")
            if not vid:
                continue
            for token, title, pic in _episodes_of(vid, c.get("vod_name", "")):
                videos.append((token, title, pic or c.get("vod_pic", "")))
    with _cache_lock:
        _cat_cache[key] = (now, videos)
    return videos


def resolve_play_url(play_token):
    """play_token (mod@@id@@ep@@src) -> 直链播放地址。拿不到返回 ''。"""
    sp = get_spider()
    now = time.time()
    with _cache_lock:
        hit = _vid_cache.get(play_token)
        if hit and now - hit[0] < SRV_VID_CACHE_SECS:
            return hit[1]
    url = ""
    try:
        pc = sp.playerContent("蜜桃专线", play_token, None)
        if isinstance(pc, dict) and pc.get("parse") == 0:
            url = str(pc.get("url", "") or "").strip()
    except Exception:
        url = ""
    with _cache_lock:
        _vid_cache[play_token] = (now, url)
    return url


def fetch_abs_playlist(url, depth=0):
    """抓远程 m3u8 (带 UA/Referer, hanime 特例), 跟一层 variant, 相对地址转绝对。"""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA_HP,
        "Referer": _referer_for(url),
        "Accept": "application/vnd.apple.mpegurl,*/*",
    })
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen(req, context=ctx, timeout=SRV_TIMEOUT) as r:
        raw = r.read()
        if raw.startswith(b"\x1f\x8b"):
            import gzip
            raw = gzip.decompress(raw)
        text = raw.decode("utf-8", "replace")
        final = r.geturl()
    if depth < 2:
        lines = text.splitlines()
        for i, ln in enumerate(lines):
            if ln.strip().startswith("#EXT-X-STREAM-INF"):
                for s in lines[i + 1:]:
                    s = s.strip()
                    if s and not s.startswith("#"):
                        return fetch_abs_playlist(_urljoin(final, s), depth + 1)
                break
    out = []
    for ln in text.splitlines():
        s = ln.strip()
        if s and not s.startswith("#"):
            out.append(_urljoin(final, s))
        else:
            out.append(_re.sub(r'URI="([^"]+)"',
                             lambda m: 'URI="%s"' % _urljoin(final, m.group(1)), ln))
    return "\n".join(out) + "\n"


def _v_url(host, play_token):
    return "http://%s/v/%s.m3u8" % (host, _quote(play_token, safe=""))


def build_cat_m3u(tid, host, chunk=1):
    cats = {c["type_id"]: c["type_name"] for c in srv_cats()}
    if tid not in cats:
        return None
    hattrs = _m3u_header_attrs()
    lines = ["#EXTM3U"]
    for token, title, pic in cached_category(tid, chunk=chunk):
        logo = ' tvg-logo="%s"' % pic if pic else ""
        lines.append('#EXTINF:-1 group-title="%s"%s %s,%s' % (cats[tid], logo, hattrs, title))
        lines.append(_v_url(host, token))
    return "\n".join(lines) + "\n"


class Handler(BaseHTTPRequestHandler):
    server_version = "honeypeach-m3u/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="text/plain; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _redirect(self, url):
        try:
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _chunk_of(self, path_num, qs):
        """取块号: ?chunk=N 参数优先, 其次路径里的 -N 后缀, 都没有则为 1。"""
        try:
            q = int(qs.get("chunk", [""])[0])
            if q >= 1:
                return q
        except (ValueError, TypeError):
            pass
        if path_num:
            return max(1, int(path_num))
        return 1

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        path, qs = u.path, urllib.parse.parse_qs(u.query)
        host = self.headers.get("Host", "localhost:19533")
        if path in ("/", "/index.html"):
            self._send(200, _index_page(), "text/html; charset=utf-8")
            return
        if path == "/health":
            self._send(200, "ok")
            return
        m = _re.match(r"^/all(?:-(\d+))?\.m3u$", path)
        if m:
            chunk = self._chunk_of(m.group(1), qs)
            cats = srv_cats()
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(max_workers=4) as pool:
                list(pool.map(lambda c: cached_category(c["type_id"], chunk=chunk), cats))
            names = {c["type_id"]: c["type_name"] for c in cats}
            hattrs = _m3u_header_attrs()
            lines = ["#EXTM3U"]
            for c in cats:
                cname = names[c["type_id"]]
                for token, title, pic in cached_category(c["type_id"], chunk=chunk):
                    logo = ' tvg-logo="%s"' % pic if pic else ""
                    lines.append('#EXTINF:-1 group-title="%s"%s %s,%s'
                                 % (cname, logo, hattrs, title))
                    lines.append(_v_url(host, token))
            self._send(200, "\n".join(lines) + "\n", "application/vnd.apple.mpegurl")
            return
        m = _re.match(r"^/cat/(.+?)(?:-(\d+))?\.m3u$", path)
        if m:
            body = build_cat_m3u(_unquote(m.group(1)), host,
                                 chunk=self._chunk_of(m.group(2), qs))
            if body is None:
                self._send(404, "未知分类\n")
            else:
                self._send(200, body, "application/vnd.apple.mpegurl")
            return
        m = _re.match(r"^/v/(.+)\.m3u8$", path)
        if m:
            play_token = _unquote(m.group(1))
            url = resolve_play_url(play_token)
            if not url:
                self._send(503, "暂无可播放地址, 请稍后重试\n")
                return
            if ".m3u8" in url.lower():
                try:
                    self._send(200, fetch_abs_playlist(url), "application/vnd.apple.mpegurl")
                except Exception:
                    self._redirect(url)  # 服务端下发失败则 302 让播放器直连
            else:
                self._redirect(url)
            return
        self._send(404, "not found\n")


def _index_page():
    items = []
    for c in srv_cats():
        items.append('<li><a href="/cat/%s.m3u">%s</a> <span>/cat/%s.m3u</span></li>'
                     % (urllib.parse.quote(c["type_id"], safe=""), c["type_name"], c["type_id"]))
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>蜜桃 M3U 服务</title>"
            "<style>body{font-family:-apple-system,Helvetica,Arial,sans-serif;max-width:720px;"
            "margin:0 auto;padding:20px;}li{margin:6px 0;}span{color:#888;font-size:12px;"
            "margin-left:8px;}code{background:#f4f4f4;padding:1px 5px;border-radius:3px;}</style></head><body>"
            "<h2>蜜桃 M3U 服务 (%d 个分类)</h2>"
            "<p>聚合订阅: <a href='/all.m3u'>/all.m3u</a> (第 1 块, 1–%d 页) · "
            "<a href='/all-2.m3u'>/all-2.m3u</a> (第 2 块) · "
            "也支持 <code>?chunk=N</code> 参数 (参数优先)。块之间不重叠。</p>"
            "<p>短剧按分集展开为条目 (<code>剧名 第01集</code>); 锁定的 <code>[预告10s]</code> "
            "分集已跳过。条目指向本机 <code>/v/&lt;id&gt;.m3u8</code>, 服务端实时解析 "
            "播放地址并转绝对地址, 播放器直连 CDN 拉分片。</p>"
            "<p>分类/分集缓存 %d 分钟 (按块缓存)。</p>"
            "<ul>%s</ul></body></html>"
            % (len(items), SRV_PAGES, SRV_CACHE_MINS, "".join(items)))


def serve(port):
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    ncats = len(srv_cats())
    print("蜜桃 M3U 服务启动: %d 个分类, 监听端口 %d" % (ncats, port), flush=True)
    print("聚合订阅: http://localhost:%d/all.m3u (每块 %d 页, /all-2.m3u 取下一块)"
          % (port, SRV_PAGES), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def build_m3u_static(cats=None, pages=5, threads=8):
    """静态模式: 一次性生成 M3U, 条目为直链地址。"""
    allcats = srv_cats()
    if cats:
        want = {c.strip() for c in cats if c.strip()}
        sel = [c for c in allcats if c["type_id"] in want or c["type_name"] in want]
    else:
        sel = allcats
    if not sel:
        raise ValueError("没有匹配的分类")
    videos = []  # (cat_name, play_token, title, pic)
    for c in sel:
        vids = cached_category(c["type_id"], chunk=1)
        _log("  [%s] %d 条分集" % (c["type_name"], len(vids)))
        for token, title, pic in vids:
            videos.append((c["type_name"], token, title, pic))
    _log("共 %d 条, 开始解析播放地址 (线程=%d)..." % (len(videos), threads))

    results = [None] * len(videos)
    lock = _threading.Lock()
    done = [0]

    def _worker(idx):
        cat_name, token, title, pic = videos[idx]
        url = resolve_play_url(token)
        if url:
            results[idx] = (cat_name, title, pic, url)
        with lock:
            done[0] += 1
            if done[0] % 20 == 0 or done[0] == len(videos):
                _log("  解析进度 %d/%d" % (done[0], len(videos)))

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=threads) as pool:
        list(pool.map(_worker, range(len(videos))))

    lines = ["#EXTM3U"]
    ok = 0
    hattrs = _m3u_header_attrs()
    for r in results:
        if not r:
            continue
        cat_name, title, pic, url = r
        ok += 1
        logo = ' tvg-logo="%s"' % pic if pic else ""
        lines.append('#EXTINF:-1 group-title="%s"%s %s,%s' % (cat_name, logo, hattrs, title))
        lines.append(url)
    return "\n".join(lines) + "\n", ok, len(videos) - ok


def main(argv=None):
    ap = _argparse.ArgumentParser(description="蜜桃(honeypeach) -> M3U 服务 (ysp-live 式)")
    ap.add_argument("port", nargs="?", type=int, default=19533, help="监听端口 (默认 19533)")
    ap.add_argument("--static", action="store_true", help="静态模式: 一次性生成 M3U 文件, 不起服务")
    ap.add_argument("-o", "--output", default="honeypeach.m3u", help="静态模式输出文件 (默认 honeypeach.m3u)")
    ap.add_argument("--cats", default="", help="只包含这些分类, 逗号分隔 (type_id 或分类名, 默认全部)")
    ap.add_argument("--pages", type=int, default=5, help="每个分类抓几页 (默认5; 服务模式下为每块页数)")
    ap.add_argument("--threads", type=int, default=8, help="静态模式解析并发数 (默认8)")
    ap.add_argument("--cache-mins", type=int, default=10, help="服务模式分类/分集缓存分钟数 (默认10)")
    args = ap.parse_args(argv)

    global SRV_PAGES, SRV_CACHE_MINS
    SRV_PAGES = args.pages
    SRV_CACHE_MINS = args.cache_mins

    if args.static:
        _log("蜜桃 -> 静态 M3U 开始")
        m3u, ok, fail = build_m3u_static(
            cats=[c for c in args.cats.split(",") if c.strip()] or None,
            pages=args.pages, threads=args.threads)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(m3u)
        _log("完成: 成功 %d 条, 失败 %d 条 -> %s" % (ok, fail, args.output))
        return

    serve(args.port)


if __name__ == "__main__":
    main()
