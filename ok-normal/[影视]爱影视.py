# -*- coding: utf-8 -*-
# 爱影视[SMTV]  Python 源（由 smtv.js 移植）
# host: http://222.211.75.252:11888
# play: http://222.211.75.252:1688/Client
import base64
import hashlib
import json
import os
import re
import ssl
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def getProxyUrl(self):
            return ""


class Spider(BaseSpider):
    UA = "Dalvik/2.1.0 (Linux; U; Android 15; RMX5010 Build/AP3A.240617.008)"
    ACCOUNT_RC4_KEY = "GN8ZGa4DmaHQrHhSTyQ3FwnhCQt68EXQ"
    BODY_DATA = "wjBO%2B0pJGs6v%2BcG2gYZNkja9nV80T%2BZb1gOWrqpuyqtTHnW6jUWbY%2FYGdSyQM9EX"
    BODY_SIGN = "cjJ1cjJjclZVVGN3ZlNXSg%3D%3D%0A"
    AUTH_BASIC = "Basic c2hlbm1hOnNoZW5tYQ=="
    OS = "32"

    DEFAULT_LINE_MAP = {
        "BBA": "蓝光①",
        "NBY": "蓝光②",
        "co": "蓝光③",
        "jplink": "蓝光⑤",
        "qq": "腾播",
        "qiyi": "爱播",
        "youku": "优播",
        "mgtv": "芒播",
        "wsym3u8": "备用",
    }

    def init(self, extend=""):
        self.host = "http://222.211.75.252:11888"
        self.play_base = "http://222.211.75.252:1688/Client"
        self.api_base = "http://222.211.75.252:1688"
        self.app = "10000"
        self.edition = "2.0"
        self.appkey = "e47ea5b4d4b8a052606733db21ea779f"
        self.rc4key = "67eb9580d9ededc2a3a48694d1088f13"
        self.sign_key = self.rc4key
        self.acct_mode = "free"
        self.cat_mode = "list"
        self.play_mode = "GET"
        self.machineid = ""
        self.line_map = dict(self.DEFAULT_LINE_MAP)
        self.token = ""
        self.acct_name = ""
        self._vod_name = ""
        self._vod_name_by_url = {}
        self._play_endpoint = ""
        self._ssl = ssl.create_default_context()
        try:
            self._ssl.check_hostname = False
            self._ssl.verify_mode = ssl.CERT_NONE
        except Exception:
            pass
        if extend:
            self._apply_extend(extend)
        self._normalize()
        try:
            self._auto_login()
        except Exception as e:
            print("爱影视登录跳过:", e)
        return

    def getName(self):
        return "爱影视"

    def isVideoFormat(self, url):
        u = str(url or "").lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return

    # ---------------- config ----------------
    def _apply_extend(self, raw):
        s = str(raw or "").strip()
        if not s:
            return
        if s.startswith("http"):
            self.host = s.rstrip("/")
            return
        obj = None
        try:
            obj = json.loads(s)
        except Exception:
            try:
                obj = json.loads(base64.b64decode(s).decode("utf-8", "ignore"))
            except Exception:
                obj = None
        if not isinstance(obj, dict):
            return
        if obj.get("host"):
            self.host = str(obj["host"]).rstrip("/")
        if obj.get("play_base"):
            self.play_base = str(obj["play_base"]).rstrip("/")
        if obj.get("api_base"):
            self.api_base = str(obj["api_base"]).rstrip("/")
        if obj.get("app") not in (None, ""):
            self.app = str(obj["app"])
        if obj.get("edition") not in (None, ""):
            self.edition = str(obj["edition"])
        if obj.get("appkey"):
            self.appkey = str(obj["appkey"])
        if obj.get("rc4key"):
            self.rc4key = str(obj["rc4key"])
        if obj.get("sign_key"):
            self.sign_key = str(obj["sign_key"])
        if obj.get("acct_mode"):
            self.acct_mode = str(obj["acct_mode"])
        if obj.get("machineid"):
            self.machineid = str(obj["machineid"])
        if obj.get("line_map") and isinstance(obj["line_map"], dict):
            self.line_map.update(obj["line_map"])

    def _normalize(self):
        self.host = (self.host or "").rstrip("/")
        self.play_base = (self.play_base or "").rstrip("/")
        self.api_base = (self.api_base or "").rstrip("/")
        if not self.api_base and self.play_base:
            self.api_base = re.sub(r"/Client/?$", "", self.play_base, flags=re.I).rstrip("/")
        if not self.play_base and self.api_base:
            self.play_base = self.api_base + "/Client"

    # ---------------- crypto ----------------
    @staticmethod
    def _rc4_bytes(data, key):
        S = list(range(256))
        j = 0
        kl = len(key)
        for i in range(256):
            j = (j + S[i] + key[i % kl]) & 0xFF
            S[i], S[j] = S[j], S[i]
        i = j = 0
        out = bytearray(len(data))
        for n in range(len(data)):
            i = (i + 1) & 0xFF
            j = (j + S[i]) & 0xFF
            S[i], S[j] = S[j], S[i]
            out[n] = data[n] ^ S[(S[i] + S[j]) & 0xFF]
        return bytes(out)

    def _rc4_encrypt(self, text, key):
        return self._rc4_bytes(
            text.encode("utf-8") if isinstance(text, str) else text,
            key.encode("utf-8") if isinstance(key, str) else key,
        ).hex()

    def _rc4_decrypt(self, text, key):
        if not text:
            return ""
        s = str(text)
        try:
            if re.fullmatch(r"[0-9a-fA-F]+", s) and len(s) % 2 == 0:
                c = bytes.fromhex(s)
            else:
                c = base64.b64decode(s)
        except Exception:
            return s
        return self._rc4_bytes(
            c, key.encode("utf-8") if isinstance(key, str) else key
        ).decode("utf-8", "ignore")

    # ---------------- http ----------------
    def _request(self, url, method="GET", body="", headers=None, timeout=12):
        h = {
            "User-Agent": self.UA,
            "Accept-Language": "zh-CN,zh;q=0.8",
            "Referer": self.host + "/",
        }
        if headers:
            h.update(headers)
        data = None
        if method.upper() == "POST":
            data = body.encode("utf-8") if isinstance(body, str) else body
            h.setdefault(
                "Content-Type", "application/x-www-form-urlencoded; charset=UTF-8"
            )
        req = urllib.request.Request(url, data=data, headers=h, method=method.upper())
        opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=self._ssl)
        )
        with opener.open(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")

    def _form_body(self):
        t = str(int(time.time()))
        key = self._rc4_encrypt(t, t)
        return (
            "app=%s&data=%s&os=%s&sign=%s&time=%s&key=%s&"
            % (self.app, self.BODY_DATA, self.OS, self.BODY_SIGN, t, key)
        )

    # ---------------- account ----------------
    def _account_request(self, act, d):
        data = self._rc4_encrypt(d, self.ACCOUNT_RC4_KEY)
        sign = hashlib.md5(("%s&%s" % (d, self.appkey or self.sign_key)).encode()).hexdigest()
        text = self._request(
            "%s/api.php?app=%s&act=%s" % (self.api_base, self.app, act),
            method="POST",
            body="data=%s&sign=%s" % (data, sign),
        )
        try:
            res = json.loads(text)
        except Exception:
            return ""
        msg = res.get("msg") or ""
        return self._rc4_decrypt(msg, self.ACCOUNT_RC4_KEY) if msg else ""

    def _auto_login(self):
        if not self.api_base:
            return
        name = os.urandom(4).hex()
        t = str(int(time.time()))
        try:
            self._account_request(
                "user_reg",
                "user=%s&password=%s&markcode=%s&t=%s" % (name, name, name, t),
            )
        except Exception:
            pass
        try:
            msg = self._account_request(
                "user_logon",
                "account=%s&password=%s&markcode=%s&t=%s" % (name, name, name, t),
            )
            info = json.loads(msg) if msg and msg.strip().startswith("{") else {}
            token = str(info.get("token") or "")
            self.acct_name = name
            if not self.machineid:
                self.machineid = name
            self.token = token
            if token:
                print("爱影视登录成功", name)
        except Exception as e:
            print("爱影视登录失败", e)
            self.acct_name = name
            if not self.machineid:
                self.machineid = name

    # ---------------- parse helpers ----------------
    @staticmethod
    def _try_json(text):
        if isinstance(text, (dict, list)):
            return text
        if not text or not isinstance(text, str):
            return None
        try:
            return json.loads(text)
        except Exception:
            return None

    def _parse_data(self, text):
        direct = self._try_json(text)
        if isinstance(direct, (dict, list)):
            return direct
        dec = self._rc4_decrypt(text, self.rc4key)
        parsed = self._try_json(dec) if dec else None
        return parsed if isinstance(parsed, (dict, list)) else None

    @staticmethod
    def _extract_list(data):
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for k in ("data", "list", "result", "info", "items", "categories", "types", "class"):
                if isinstance(data.get(k), list):
                    return data[k]
            for v in data.values():
                if isinstance(v, list):
                    return v
        return []

    @staticmethod
    def _normalize_vod_id(raw):
        s = str(raw or "")
        m = re.search(r"(?:^|[?&])ids?=([^&#]+)", s)
        if m:
            return urllib.parse.unquote(m.group(1))
        return s

    def _line_name(self, raw):
        k = str(raw or "")
        return self.line_map.get(k, k)

    def _line_code(self, flag):
        s = str(flag or "")
        for code, name in self.line_map.items():
            if name == s:
                return code
        return s

    def _parse_video_page(self, text):
        data = self._parse_data(text)
        items = self._extract_list(data)
        lst = []
        for it in items:
            if not isinstance(it, dict):
                continue
            lst.append(
                {
                    "vod_id": self._normalize_vod_id(
                        it.get("nextlink") or it.get("vod_id") or it.get("id") or ""
                    ),
                    "vod_name": str(it.get("title") or it.get("vod_name") or ""),
                    "vod_pic": str(it.get("pic") or it.get("vod_pic") or "").replace(
                        "\\/", "/"
                    ),
                    "vod_remarks": str(it.get("state") or it.get("vod_remarks") or ""),
                }
            )
        root = data if isinstance(data, dict) else {}
        pagecount = int(root.get("totalpage") or root.get("pagecount") or 0) or 9999
        total = int(root.get("videonum") or root.get("total") or 0) or 999999
        return {"list": lst, "pagecount": pagecount, "total": total, "limit": len(lst) or 90}

    # ---------------- TVBox API ----------------
    def homeContent(self, filter):
        classes = []
        body = self._form_body()
        urls = [
            "%s/api.php/smtv/Category" % self.host,
        ]
        if self.api_base:
            urls.append("%s/api.php/smtv/Category" % self.api_base)
        for url in urls:
            for method in ("POST", "GET"):
                try:
                    if method == "POST":
                        text = self._request(url, method="POST", body=body)
                    else:
                        text = self._request("%s?%s" % (url, body), method="GET")
                    data = self._parse_data(text)
                    items = self._extract_list(data)
                    for it in items:
                        if not isinstance(it, dict):
                            continue
                        tid = str(
                            it.get("type_id")
                            or it.get("id")
                            or it.get("type_en")
                            or it.get("category_id")
                            or ""
                        ).lower()
                        name = str(
                            it.get("type_name")
                            or it.get("name")
                            or it.get("category_name")
                            or ""
                        )
                        if tid and name and name not in ("直播",):
                            classes.append({"type_id": tid, "type_name": name})
                    if classes:
                        break
                except Exception as e:
                    print("爱影视分类", e)
            if classes:
                break
        if not classes:
            classes = [
                {"type_id": "movie", "type_name": "电影"},
                {"type_id": "tvplay", "type_name": "电视剧"},
                {"type_id": "tvshow", "type_name": "综艺"},
                {"type_id": "comic", "type_name": "动漫"},
            ]
        vods = []
        try:
            vods = self.homeVideoContent().get("list") or []
        except Exception:
            pass
        return {"class": classes, "list": vods}

    def homeVideoContent(self):
        url = "%s/api.php/smtv/vod/?ac=list&class=movie&page=1" % self.host
        body = self._form_body()
        for method in ("POST", "GET"):
            try:
                if method == "POST":
                    text = self._request(url, method="POST", body=body)
                else:
                    text = self._request("%s&%s" % (url, body), method="GET")
                page = self._parse_video_page(text)
                if page["list"]:
                    return {"list": page["list"][:20]}
            except Exception as e:
                print("爱影视推荐", e)
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        page = max(1, int(pg or 1))
        url = "%s/api.php/smtv/vod/?ac=list&class=%s&page=%d" % (
            self.host,
            urllib.parse.quote(str(tid)),
            page,
        )
        try:
            text = self._request(url, method="POST", body=self._form_body())
            data = self._parse_video_page(text)
        except Exception as e:
            print("爱影视分类页", e)
            data = {"list": [], "pagecount": page, "total": 0, "limit": 90}
        return {
            "list": data["list"],
            "page": page,
            "pagecount": data["pagecount"],
            "limit": data["limit"],
            "total": data["total"],
        }

    def detailContent(self, ids):
        result = []
        for vod_id in ids or []:
            if not vod_id:
                continue
            sid = self._normalize_vod_id(vod_id)
            detail_url = "%s/api.php/smtv/vod/?ac=detail&ids=%s" % (
                self.host,
                urllib.parse.quote(sid),
            )
            try:
                text = self._request(detail_url, method="POST", body=self._form_body())
                data = self._parse_data(text)
                if not isinstance(data, dict):
                    # 详情常是 base64/hex RC4
                    dec = self._rc4_decrypt(text, self.rc4key)
                    data = self._try_json(dec) if dec else None
                if not isinstance(data, dict):
                    continue
            except Exception as e:
                print("爱影视详情", e)
                continue
            self._vod_name = str(data.get("title") or "")
            vl = data.get("video_list") if isinstance(data.get("video_list"), list) else []
            play_from = []
            play_url = []
            for it in vl:
                if not isinstance(it, dict):
                    continue
                code = str(it.get("type") or it.get("name") or "")
                play_from.append(self._line_name(code) if it.get("type") else str(it.get("name") or code))
                # 存 type 代号到 flag 映射：展示名用 name，播放用 type
                if it.get("type") and it.get("name"):
                    self.line_map[str(it["type"])] = str(it["name"])
                eps = it.get("list") if isinstance(it.get("list"), list) else []
                parts = []
                for ep in eps:
                    if not isinstance(ep, dict):
                        continue
                    title = str(ep.get("title") or "正片")
                    u = str(ep.get("url") or "")
                    if u:
                        self._vod_name_by_url[u] = self._vod_name
                    parts.append("%s$%s" % (title.replace("#", " ").replace("$", " "), u))
                play_url.append("#".join(parts))
            result.append(
                {
                    "vod_id": sid,
                    "vod_name": str(data.get("title") or ""),
                    "vod_pic": str(data.get("img_url") or "").replace("\\/", "/"),
                    "vod_remarks": str(data.get("trunk") or ""),
                    "vod_content": str(data.get("intro") or ""),
                    "vod_play_from": "$$$".join(play_from),
                    "vod_play_url": "$$$".join(play_url),
                }
            )
        return {"list": result}

    def searchContent(self, key, quick, pg="1"):
        page = max(1, int(pg or 1))
        kw = str(key or "").strip()
        if not kw:
            return {"list": [], "page": page}
        # zm = 关键词，用 quote 编码
        q = urllib.parse.quote(kw, safe="")
        url = "%s/api.php/smtv/vod/?ac=list&zm=%s&page=%d" % (self.host, q, page)
        try:
            text = self._request(url, method="POST", body=self._form_body())
            data = self._parse_video_page(text)
        except Exception as e:
            print("爱影视搜索", e)
            data = {"list": [], "pagecount": page, "total": 0, "limit": 90}
        return {
            "list": data["list"],
            "page": page,
            "pagecount": data["pagecount"],
            "limit": data["limit"],
            "total": data["total"],
        }

    def playerContent(self, flag, id, vipFlags):
        url = str(id or "").strip()
        if "@@" in url:
            url = url.split("@@")[0]
        if "$" in url and not url.startswith("http"):
            url = url.split("$", 1)[-1].strip()
        header = {"User-Agent": self.UA, "Referer": self.host + "/"}
        # 直链
        if url.startswith("http") and self.isVideoFormat(url):
            return {"parse": 0, "jx": "0", "url": url, "header": header}
        # 官网页面需要解析
        if url.startswith("http") and any(
            x in url for x in ("v.qq.com", "iqiyi.com", "youku.com", "mgtv.com")
        ):
            return {"parse": 1, "jx": "1", "url": url, "header": header}
        if url.startswith("http"):
            return {"parse": 1, "jx": "1", "url": url, "header": header}

        line = self._line_code(str(flag or ""))
        # 反查 type 代号：flag 可能是「蓝光①」
        for code, name in list(self.line_map.items()):
            if name == str(flag or ""):
                line = code
                break
        vod_name = self._vod_name_by_url.get(url) or self._vod_name or ""
        name = self.acct_name or self.machineid or "guest"
        machineid = self.machineid or name

        endpoints = []
        if self._play_endpoint:
            endpoints.append(self._play_endpoint)
        if self.play_base:
            endpoints.append(self.play_base.rstrip("/") + "/?")
        if self.api_base:
            endpoints.append(self.api_base.rstrip("/") + "/Client/?")
        if self.host:
            endpoints.append(self.host.rstrip("/") + "/Client/?")

        headers = {
            "User-Agent": self.UA,
            "Authorization": self.AUTH_BASIC,
        }
        for ep in endpoints:
            try:
                params = urllib.parse.urlencode(
                    {
                        "url": url,
                        "app": self.app,
                        "account": name,
                        "password": name,
                        "token": self.token or "",
                        "machineid": machineid,
                        "edition": self.edition,
                        "vodname": vod_name,
                        "line": line,
                        "new": "1",
                    }
                )
                text = self._request(ep + params, method="GET", headers=headers)
                # 可能夹杂其他内容，截取 JSON
                m = re.search(r"\{[\s\S]*\}", text or "")
                if not m:
                    continue
                try:
                    d = json.loads(m.group(0))
                except Exception:
                    # 多余数据时截第一段
                    try:
                        d = json.loads(text[: text.find("}") + 1])
                    except Exception:
                        continue
                dd = d.get("data") if isinstance(d.get("data"), dict) else {}
                u = str(dd.get("url") or "")
                if u and d.get("encrypt") == 1:
                    u = self._rc4_decrypt(u, self.sign_key)
                u = u.replace("\\/", "/")
                if u and u.startswith("http"):
                    self._play_endpoint = ep
                    h2 = dict(header)
                    if isinstance(dd.get("header"), dict):
                        h2.update({str(k): str(v) for k, v in dd["header"].items()})
                    return {"parse": 0, "jx": "0", "url": u, "header": h2}
            except Exception as e:
                print("爱影视播放端点", ep, e)
                continue
        # 兜底：返回原始 id（可能是站外地址或需本地解析）
        if url.startswith("http"):
            return {"parse": 1, "jx": "1", "url": url, "header": header}
        return {"parse": 0, "jx": "0", "url": "", "header": header, "msg": "解析失败"}

    def localProxy(self, param):
        return []
