#!/usr/bin/env python
# -*- coding: utf-8 -*-
# 高考模拟 FongMi 蜘蛛 v1.0.0（Butterfly，2026-12-03）
import json
import re
import time
import random

try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        pass

TIMEOUT_MS = 8000


def format_remarks(brand, meta):
    meta = (meta or "").strip()
    meta = re.sub(r"\s+", " ", meta)
    if meta:
        return "%s | %s" % (brand, meta)
    return brand


class Spider(BaseSpider):
    DOMAIN_API = "https://lwncnss3api.cc/api/getapi.php"
    DOMAIN_CACHE_KEY = "domain_cache_3n"
    CACHE_EXPIRE = 3600
    CHANNEL_CODES = ["", "default", "test", "vbtqg9d8"]
    DEAD_PATTERNS = ("cloudfront.net",)
    DEAD_PREFIXES = ("lld",)
    BACKUP_DOMAINS = [
        "ldngksapi.cc",
        "lagh23ksapi.cc",
        "ldagwhdgpi.cc",
        "lwetasdf3api.cc",
        "lwasga289api.cc",
        "lw2wthchhaapi.cc",
        "lwncnss3api.cc",
        "lw23412gaapi.cc"
    ]
    REG_GAP = 1.2
    REG_TRY = 5
    VOD_CLASSES = [
    '重口猎奇',
    '迷奸强奸',
    '校园霸凌',
    '真实乱伦',
    '监控偷拍',
    '学生破处',
    '淫荡孕妇',
    '萝莉',
    "小学",
    "初中",
    "高中",
    "小马",
    "人妖伪娘",
    '户外露出',
    '绿帽抓奸',
    '反差母犬',
    '少女媚黑',
    '暗网萝莉',
    '少女萝莉',
    '学生',
    '自慰',
    'JK',
    '母子通奸',
    '父女禁恋',
    '兄妹相爱',
    '姐弟情深',
    '舅侄畸恋',
    '全家乱P',
    '师生淫乱',
    '偷窥偷拍',
    '裸聊实录',
    '主播大秀',
    '原创自拍',
    '车震野战',
    'SM捆绑',
    '探花大神',
    '勾引搭讪',
    '最新热点',
    '独家精选',
    '学生校园',
    '网红网暴',
    '热门大瓜',
    '明星黑幕',
    '反差母狗',
    '领导干部',
    '百合',
    '足交',
    '丝袜',
    '内射',
    'Cospaly',
    '换妻Club',
    '偷窥萝莉'
    ]
    DEVICES = [
        ("ONEPLUS A5000", "OPR6.170623.013"),
        ("Pixel 4", "QQ3A.200805.001"),
        ("SM-G973F", "QP1A.190711.020"),
        ("Mi 9", "PKQ1.181121.001"),
        ("Redmi Note 8", "QKQ1.200114.002"),
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.token = None
        self.last_reg = 0.0
        self.cache = {}
        self.domains = []
        self.working_domains = []
        self.channel_idx = 0
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        self._load_domains()
        if len(self.domains) < 3:
            self.domains.extend(self.BACKUP_DOMAINS)
            self.domains = list(set(self.domains))
            self.domains = [d for d in self.domains if self._valid_domain(d)]
            if not self.domains:
                self.domains = self.BACKUP_DOMAINS.copy()
        return None

    def _valid_domain(self, d):
        if not d or not isinstance(d, str) or '.' not in d:
            return False
        low = d.lower()
        for p in self.DEAD_PATTERNS:
            if p in low:
                return False
        for p in self.DEAD_PREFIXES:
            if low.startswith(p):
                return False
        return True

    def _rotate_channel(self):
        self.channel_idx = (self.channel_idx + 1) % len(self.CHANNEL_CODES)
        self.token = None


    def isVideoFormat(self, url):
        if not url:
            return False
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def _load_domains(self):
        try:
            cache_data = self.local.get(self.DOMAIN_CACHE_KEY)
        except Exception:
            cache_data = None
        if isinstance(cache_data, dict):
            cache_time = cache_data.get("cache_time", 0)
            if time.time() - cache_time < self.CACHE_EXPIRE:
                domains = cache_data.get("domains", [])
                self.domains = [d for d in domains if self._valid_domain(d)]
                if self.domains:
                    return
        self._fetch_domains()

    def _fetch_domains(self):
        try:
            resp = self.net.req(self.DOMAIN_API, {"timeout": TIMEOUT_MS, "buffer": 0})
        except Exception:
            self.domains = self.BACKUP_DOMAINS.copy()
            return
        if resp.get("error") or not 200 <= resp.get("code", 0) < 300:
            self.domains = self.BACKUP_DOMAINS.copy()
            return
        text = resp.get("content", "")
        try:
            data = json.loads(text)
        except Exception:
            domains = re.findall(r"[\w\-\.]+\.(?:com|cc|net|org|site|top|xyz)", text)
            if domains:
                self.domains = list(set(domains))
                self._save_cache(self.domains)
                return
            self.domains = self.BACKUP_DOMAINS.copy()
            return
        if not isinstance(data, dict) or data.get("code") != 200:
            self.domains = self.BACKUP_DOMAINS.copy()
            return
        domains = data.get("data", [])
        blacklist = data.get("blackdomain", [])
        if isinstance(domains, str):
            try:
                domains = json.loads(domains)
            except Exception:
                domains = [domains]
        if not isinstance(domains, list):
            domains = [str(domains)] if domains else []
        all_domains = list(set(domains + blacklist))
        self.domains = [d for d in all_domains if self._valid_domain(d)]
        if not self.domains:
            self.domains = self.BACKUP_DOMAINS.copy()
        priority_domains = [d for d in domains if d and "." in d]
        other_domains = [d for d in self.domains if d not in priority_domains]
        self.domains = priority_domains + other_domains
        if self.domains:
            self._save_cache(all_domains)
        else:
            self.domains = self.BACKUP_DOMAINS.copy()

    def _save_cache(self, domains):
        try:
            self.local.set(self.DOMAIN_CACHE_KEY, {
                "domains": domains,
                "cache_time": time.time()
            })
        except Exception:
            pass

    def _get_base_url(self):
        if not self.domains:
            self._load_domains()
            if not self.domains:
                return "https://dag29jmgma1g.site"
        if self.working_domains:
            for domain in self.working_domains[:]:
                for protocol in ["https", "http"]:
                    url = "%s://%s/api/setapp.php" % (protocol, domain)
                    try:
                        resp = self.net.req(url, {"timeout": TIMEOUT_MS, "buffer": 0})
                    except Exception:
                        continue
                    if resp.get("error"):
                        continue
                    if resp.get("code", 0) == 200:
                        return "%s://%s" % (protocol, domain)
                self.working_domains.remove(domain)
        for domain in self.domains:
            for protocol in ["https", "http"]:
                url = "%s://%s/api/setapp.php" % (protocol, domain)
                try:
                    resp = self.net.req(url, {"timeout": TIMEOUT_MS, "buffer": 0})
                except Exception:
                    continue
                if resp.get("error"):
                    continue
                if resp.get("code", 0) == 200:
                    self.working_domains.append(domain)
                    return "%s://%s" % (protocol, domain)
        return "https://dag29jmgma1g.site"

    def _request_api(self, path, method="post", data=None, _depth=0):
        if _depth > 4:
            return None
        base_url = self._get_base_url()
        url = base_url + path
        try:
            headers = self._headers()
            if method.lower() == "get":
                resp = self.net.req(url, {
                    "headers": headers,
                    "timeout": TIMEOUT_MS
                })
            else:
                resp = self.net.req(url, {
                    "method": "POST",
                    "postType": "form",
                    "data": data or {},
                    "headers": headers,
                    "timeout": TIMEOUT_MS
                })
        except Exception:
            domain = base_url.replace("https://", "").replace("http://", "")
            if domain in self.working_domains:
                self.working_domains.remove(domain)
            return self._request_api(path, method, data, _depth + 1)
        if resp.get("error"):
            domain = base_url.replace("https://", "").replace("http://", "")
            if domain in self.working_domains:
                self.working_domains.remove(domain)
            return self._request_api(path, method, data, _depth + 1)
        return self._parse_json(resp.get("content", ""))

    def _ua(self):
        m, b = random.choice(self.DEVICES)
        a = random.choice(["8.0.0", "9", "10", "11", "12"])
        c = random.randint(120, 138)
        return (
            "Mozilla/5.0 (Linux; Android %s; %s Build/%s; wv) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 "
            "Chrome/%s.0.%s.%s "
            "Mobile Safari/537.36 uni-app Html5Plus/1.0 (Immersed/24.0)"
            % (a, m, b, c, random.randint(0, 7204), random.randint(100, 200))
        )

    def _headers(self):
        return {
            "User-Agent": self._ua(),
            "Connection": "Keep-Alive",
        }

    def _parse_json(self, text):
        t = (text or "").strip()
        if not t:
            return None
        try:
            return json.loads(t)
        except Exception:
            return None

    def _find_first(self, obj, key):
        if isinstance(obj, dict):
            if key in obj and obj[key] not in (None, ""):
                return str(obj[key])
            for v in obj.values():
                r = self._find_first(v, key)
                if r is not None:
                    return r
        elif isinstance(obj, list):
            for x in obj:
                r = self._find_first(x, key)
                if r is not None:
                    return r
        return None

    def _find_all(self, obj, key, out=None):
        if out is None:
            out = []
        if isinstance(obj, dict):
            if key in obj and obj[key] not in (None, ""):
                out.append(str(obj[key]))
            for v in obj.values():
                self._find_all(v, key, out)
        elif isinstance(obj, list):
            for x in obj:
                self._find_all(x, key, out)
        return out

    def _collect_items(self, obj, out=None):
        if out is None:
            out = []
        if isinstance(obj, dict):
            if "vod_id" in obj and obj["vod_id"] not in (None, ""):
                pic = ""
                pic = self._find_first(obj, "vod_pic") or ""
                if not pic:
                    pic = self._find_first(obj, "vod_img") or ""
                if not pic:
                    pic = self._find_first(obj, "pic") or ""
                if not pic:
                    pic = self._find_first(obj, "cover") or ""
                if not pic:
                    pic = self._find_first(obj, "image") or ""

                if pic and pic.startswith("//"):
                    pic = "https:" + pic
                elif pic and pic.startswith("/") and not pic.startswith("//"):
                    base = self._get_base_url()
                    pic = base + pic

                out.append({
                    "vod_id": str(obj["vod_id"]),
                    "vod_name": str(obj.get("vod_name") or obj.get("name") or ""),
                    "vod_pic": pic,
                    "vod_remarks": str(obj.get("vod_remarks") or obj.get("remarks") or obj.get("status") or obj.get("vod_total_time") or "")
                })
            else:
                for v in obj.values():
                    self._collect_items(v, out)
        elif isinstance(obj, list):
            for x in obj:
                self._collect_items(x, out)
        return out

    def _collect_detail(self, obj):
        result = {
            "vod_id": "",
            "vod_name": "",
            "vod_pic": "",
            "vod_content": "",
            "vod_play_url": "",
            "vod_actor": "",
            "vod_director": "",
            "type_name": "",
        }

        result["vod_id"] = self._find_first(obj, "vod_id") or ""
        result["vod_name"] = self._find_first(obj, "vod_name") or self._find_first(obj, "name") or ""

        pic = self._find_first(obj, "vod_pic") or ""
        if not pic:
            pic = self._find_first(obj, "vod_img") or ""
        if not pic:
            pic = self._find_first(obj, "pic") or ""
        if not pic:
            pic = self._find_first(obj, "cover") or ""
        if not pic:
            pic = self._find_first(obj, "image") or ""
        if not pic:
            pic = self._find_first(obj, "poster") or ""

        if pic and pic.startswith("//"):
            pic = "https:" + pic
        elif pic and pic.startswith("/") and not pic.startswith("//"):
            base = self._get_base_url()
            pic = base + pic
        result["vod_pic"] = pic

        result["vod_content"] = self._find_first(obj, "vod_content") or self._find_first(obj, "description") or self._find_first(obj, "desc") or ""
        result["vod_actor"] = self._find_first(obj, "vod_actor") or self._find_first(obj, "actor") or ""
        result["vod_director"] = self._find_first(obj, "vod_director") or self._find_first(obj, "director") or ""
        result["type_name"] = self._find_first(obj, "type_name") or self._find_first(obj, "type") or self._find_first(obj, "vod_class") or ""

        raw_urls = self._find_all(obj, "vod_play_url")
        play_urls = []
        for raw in raw_urls:
            play_urls.extend(self._extract_play_urls(raw))
        play_urls = list(dict.fromkeys(play_urls))
        result["vod_play_url"] = "#".join(["第" + str(i + 1) + "集$" + url for i, url in enumerate(play_urls)])

        return result

    def _rate_limited(self, body):
        if not isinstance(body, dict):
            return False
        msg = str(body.get("msg", ""))
        return "频繁" in msg or "太快" in msg or "频率" in msg

    def _extract_play_urls(self, raw):
        if not raw:
            return []
        s = str(raw).strip()
        if not s or s.lower() in ("null", "none", "undefined"):
            return []
        parts = [p for p in s.split("#") if p.strip()]
        if not parts:
            parts = [s]
        out = []
        for part in parts:
            part = part.strip()
            if "$" in part:
                part = part.split("$")[-1].strip()
            if self._ok_url(part) and part not in out:
                out.append(part)
        return out

    def _ok_url(self, u):
        if not u:
            return False
        s = u.strip()
        if not s or s.lower() in ("null", "none", "undefined"):
            return False
        if "$" in s:
            s = s.split("$")[-1].strip()
        return s.startswith(("http://", "https://", "magnet:")) or "http://" in s or "https://" in s

    def _newreg_once(self, channel_code=None):
        if channel_code is None:
            channel_code = self.CHANNEL_CODES[self.channel_idx % len(self.CHANNEL_CODES)]
        body = self._request_api("/api/newreg.php", "post", data={
            "device": "android",
            "ntoken": "",
            "channel_code": channel_code
        })
        if body is None:
            return None, False
        msg = str(body.get("msg", "")) if isinstance(body, dict) else ""
        if "暂停注册" in msg or "渠道" in msg:
            self._rotate_channel()
            return None, False
        if self._rate_limited(body):
            return None, True
        t = None
        if isinstance(body, dict):
            u = body.get("user")
            if isinstance(u, dict) and u.get("token"):
                t = str(u["token"])
        if not t:
            t = self._find_first(body, "token")
        return t, False

    def _refresh_token(self):
        for i in range(self.REG_TRY):
            gap = self.REG_GAP - (time.time() - self.last_reg)
            if gap > 0:
                self.net.sleep(int(gap * 1000))
            t, limited = self._newreg_once()
            if t:
                self.token = t
                self.last_reg = time.time()
                return t
            if limited:
                wait = min(30.0, 2.0 * (2 ** i) + random.uniform(0.2, 1.0))
                self.net.sleep(int(wait * 1000))
            else:
                self.net.sleep(int(self.REG_GAP * 1000))
        return None

    def _get_token(self, force=False):
        if force or not self.token:
            return self._refresh_token()
        return self.token

    def _api_vlist(self, vodclass, num):
        data = {
            "num": str(num),
            "pid": "4",
            "area": "全部",
            "vodclass": vodclass,
            "vodyear": "全部",
            "sort": "1",
            "type": "undefined",
        }
        return self._request_api("/api/vlist.php", "post", data=data)

    def _api_detail(self, vod_id, tok):
        data = {
            "id": str(vod_id),
            "token": tok,
            "channel": "",
        }
        return self._request_api("/api/Get_vod_list.php", "post", data=data)

    def homeContent(self, filter):
        cats = []
        for cls in self.VOD_CLASSES:
            cats.append({"type_name": cls, "type_id": cls})
        return {"class": cats, "filters": {}}

    def homeVideoContent(self):
        if self.VOD_CLASSES:
            return self.categoryContent(self.VOD_CLASSES[0], "1", None, {})
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg) if pg else 1
        except Exception:
            page = 1
        if page < 1:
            page = 1
        try:
            tok = self._get_token()
            if not tok:
                return {"list": [], "page": page, "pagecount": 1, "limit": 30, "total": 0}
            offset = (page - 1) * 30
            body = self._api_vlist(tid, offset)
            if body is None:
                return {"list": [], "page": page, "pagecount": 1, "limit": 30, "total": 0}
            items = self._collect_items(body)
            vlist = []
            for item in items:
                vlist.append({
                    "vod_id": item["vod_id"],
                    "vod_name": item["vod_name"],
                    "vod_pic": item.get("vod_pic", ""),
                    "vod_remarks": format_remarks("影视", item.get("vod_remarks", ""))
                })
            pagecount = page + 1 if len(vlist) >= 30 else page
            return {
                "list": vlist,
                "page": page,
                "pagecount": pagecount,
                "limit": 30,
                "total": 0
            }
        except Exception:
            return {"list": [], "page": page, "pagecount": 1, "limit": 30, "total": 0}

    def _detail(self, video_id):
        vid = str(video_id)
        cache_key = "detail_" + vid
        if cache_key in self.cache:
            return {"list": [self.cache[cache_key]]}
        tok = self._get_token()
        if not tok:
            raise ValueError("未找到该影片")
        body = self._api_detail(vid, tok)
        if body is None:
            raise ValueError("未找到该影片")
        detail = self._collect_detail(body)
        if not detail["vod_id"] and not detail["vod_play_url"]:
            raise ValueError("未找到该影片")
        base_url = self._get_base_url()
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + base_url,
            "━" * 28,
            "━" * 7,
        ]
        actor = detail["vod_actor"]
        if actor:
            actor_line = "%s | %s" % (actor, "TG群: @channel")
        else:
            actor_line = "TG群: @channel"
        blurb = (detail["vod_content"] or "").strip()
        if blurb:
            vod_content = "\n".join(brand_lines) + "\n" + blurb
        else:
            content_lines = [
                "标题：" + (detail["vod_name"] or ""),
                "分类：" + (detail["type_name"] or ""),
                "片源：" + base_url,
                "编号：" + str(detail["vod_id"] or vid),
            ]
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(content_lines)
        result = {
            "vod_id": vid,
            "vod_name": detail["vod_name"] or "未知",
            "vod_pic": detail["vod_pic"],
            "vod_bg": detail["vod_pic"],
            "vod_background": detail["vod_pic"],
            "vod_banner": detail["vod_pic"],
            "type_name": detail["type_name"] or "课程",
            "vod_content": vod_content,
            "vod_actor": actor_line,
            "vod_director": "影视",
            "vod_remarks": format_remarks("影视", detail["type_name"]),
            "vod_play_from": "默认线路",
            "vod_play_url": detail["vod_play_url"]
        }
        self.cache[cache_key] = result
        return {"list": [result]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {"list": [], "msg": str(e) or "未找到该影片"}
            if not response.get("list"):
                return {"list": [], "msg": response.get("msg") or "未找到该影片"}
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg) if pg else 1
        except Exception:
            page = 1
        if page < 1:
            page = 1
        results = []
        for cls in self.VOD_CLASSES:
            try:
                tok = self._get_token()
                if not tok:
                    continue
                body = self._api_vlist(cls, 0)
                if body is None:
                    continue
                items = self._collect_items(body)
                for item in items:
                    if key.lower() in item["vod_name"].lower():
                        results.append({
                            "vod_id": item["vod_id"],
                            "vod_name": item["vod_name"],
                            "vod_pic": item.get("vod_pic", ""),
                            "vod_remarks": format_remarks("影视", item.get("vod_remarks", ""))
                        })
            except Exception:
                continue
            if len(results) >= 30:
                break
        return {
            "list": results[:30],
            "page": page,
            "pagecount": 1,
            "limit": 30,
            "total": 0
        }

    def playerContent(self, flag, id, vipFlags=None):
        if not isinstance(vipFlags, list):
            vipFlags = []
        if not id:
            return {"parse": 0, "playUrl": "", "url": "", "header": {}}
        play_id = str(id)
        if play_id.startswith(("http://", "https://")):
            return {
                "parse": 0,
                "playUrl": "",
                "url": play_id,
                "header": {
                    "User-Agent": self._ua(),
                    "Referer": self._get_base_url()
                }
            }
        try:
            detail = self.detailContent([play_id])
            if detail.get("list"):
                play_url = detail["list"][0].get("vod_play_url", "")
                if play_url:
                    parts = play_url.split("#")
                    if parts:
                        first = parts[0]
                        if "$" in first:
                            url = first.split("$")[-1]
                        else:
                            url = first
                        if url.startswith(("http://", "https://")):
                            return {
                                "parse": 0,
                                "playUrl": "",
                                "url": url,
                                "header": {
                                    "User-Agent": self._ua(),
                                    "Referer": self._get_base_url()
                                }
                            }
        except Exception:
            pass
        return {
            "parse": 0,
            "playUrl": "",
            "url": "",
            "header": {}
        }

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

