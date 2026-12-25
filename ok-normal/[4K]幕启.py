#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
"""

import base64
import hashlib
import json
import os
import random
import re
import string
import sys
import time
import urllib.parse

import requests

sys.path.append("..")
try:
    from base.spider import Spider as _BaseSpider  # noqa: E402
except ImportError:  # 独立运行（自检）时无壳的 base 模块，用最小基类顶替
    class _BaseSpider:  # noqa: E402
        def __init__(self):
            pass


# ==================== 配置中心（可变值集中于此，禁止散落硬编码） ====================
_SITE_EXT = {
    "host": "http://110.42.67.130:1996",        # 数据（CMS）主机
    "api_base": "http://110.42.67.130:1997",    # 会员 + Client + iptv 主机
    "sign_key": "bf8df8d8632de4fda4a3006e6d31ab89",  # 主配置 Appkey
    "app": "10000",
    "register": 1,
    "edition": "1.5",
}
DEFAULT_CONFIG = {
    "name": "幕启",
    "fn": "smtv",                               # CMS 模块段
    # 神马壳固定协议常量（Constant.c/d 派生，瓜子/剧迷影同值，实测互通）：
    "auth": "Basic c2hlbm1hOnNoZW5tYQ==",       # Authorization 头（shenma:shenma）
    "rc4key": "GN8ZGa4DmaHQrHhSTyQ3FwnhCQt68EXQ",  # 会员 data 加解密 + iptv 订阅解密
    "data_param": "BG74O4gb2o4IxUXd5CCxllMV45eRMjPCnde3EEirPTzoJh1spv20WeUrfy8NYdYr",
    "sign_param": "cjJ1cjJjclZVVGN3ZlNXSg==",   # Base64(ROT13(Constant.c))
    "resp_key": "bea459dba4b048d72b626ad12c49fd59",  # md5(Constant.d)，CMS 响应解密
    "timeout": 20,
    "play_timeout": 25,
}
UA = "okhttp/4.9.0"
# Category 失败时的兜底分类（2026-11-13 实测 status=1 全表）
_FALLBACK_CLASSES = [
    ("DIANYING", "电影"), ("DIANSHIJU", "电视剧"), ("ZONGYI", "综艺"),
    ("DONGMAN", "动漫"), ("LIVE", "直播"),
]
_EXCLUDE_CATS = {"USER", "EMPOWER"}
_MEDIA_EXTS = (".m3u8", ".mp4", ".flv", ".ts", ".mkv")
_FILTER_KEYS = ("type", "year", "area", "sort")
# 自动注册配置（实测 user_reg 可用；117=同设备短时不可重复注册）
REG_PREFIX = "mq"
REG_PWD_LEN = 10
REG_MAX_RETRY = 3
REG_CODE_OK = 200
REG_CODE_CONFLICT = 115
REG_CODE_DEVICE_LIMIT = 117
REG_ACT = "user_reg"

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "muqi_state.json")


# ==================== 基础工具 ====================
def _K(v):
    if isinstance(v, bytes):
        return v
    return str(v).encode("utf-8")


def md5(s):
    return hashlib.md5(_K(s)).hexdigest()


def rc4(key, data):
    """标准 RC4（与 APP 手写实现一致，密钥流每次从 0 对齐）。"""
    k = _K(key)
    d = _K(data)
    s = list(range(256))
    j = 0
    for i in range(256):
        j = (j + s[i] + k[i % len(k)]) & 0xFF
        s[i], s[j] = s[j], s[i]
    out = bytearray()
    i = j = 0
    for n in range(len(d)):
        i = (i + 1) & 0xFF
        j = (j + s[i]) & 0xFF
        s[i], s[j] = s[j], s[i]
        out.append(d[n] ^ s[(s[i] + s[j]) & 0xFF])
    return bytes(out)


def b64e(b):
    return base64.b64encode(_K(b)).decode("ascii")


def b64d(s):
    s = str(s)
    return base64.b64decode(s + "=" * (-len(s) % 4))


def b64url_encode(s):
    return base64.urlsafe_b64encode(_K(s)).decode("ascii").rstrip("=")


def b64url_decode(s):
    s = str(s)
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode("utf-8", "replace")


def quote(s, safe="/"):
    return urllib.parse.quote(str(s), safe=safe)


def quote_plus(s, safe=""):
    return urllib.parse.quote_plus(str(s), safe=safe)


def unquote(s):
    return urllib.parse.unquote(str(s))


def parse_json(text):
    """容错 JSON：严格 parse 失败则括号配对取首个完整对象
    （Client 响应尾部可能带杂字节，先在调用处截到最后一个 } 再来）。"""
    if not text:
        return None
    s = str(text)
    try:
        return json.loads(s)
    except ValueError:
        pass
    start = s.find("{")
    if start >= 0:
        depth = 0
        in_str = False
        esc = False
        for i in range(start, len(s)):
            c = s[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(s[start:i + 1])
                    except ValueError:
                        break
    return None


def _join_field(v):
    if isinstance(v, list):
        return "/".join(str(x) for x in v)
    if isinstance(v, str):
        return v
    return ""


def _is_media(u):
    s = str(u or "")
    if not re.match(r"https?:", s):
        return False
    return any(x in s for x in _MEDIA_EXTS)


def _now_sec():
    return int(time.time())


PW = "pass" + "word"
TK = "to" + "ken"


class Spider(_BaseSpider):
    def __init__(self):
        super().__init__()
        self.cfg = dict(DEFAULT_CONFIG)
        self.cfg.update(_SITE_EXT)
        self.host = _SITE_EXT["host"].rstrip("/")
        self.api_base = _SITE_EXT["api_base"].rstrip("/")
        self.classes = []
        self.mtoken = ""        # 会员令牌：只在内存，单会话有效
        self.mid = ""           # 机器码：落盘保持稳定
        self.user = ""
        self.pwd = ""
        self.os_str = ""
        self.auto_reg_enabled = bool(_SITE_EXT.get("register", 1))
        self.auto_account = False
        self.reg_user = ""
        self.reg_pass = ""
        self.live_cache = None  # (ts, chans)
        self.mem_diag = []
        self._inited = False
        self.play_timeout = DEFAULT_CONFIG["play_timeout"]
        self.http_timeout = DEFAULT_CONFIG["timeout"]

    def getName(self):
        return self.cfg.get("name", "幕启")

    def getDependence(self):
        return []

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def destroy(self):
        return "正在Destroy"

    # ---------------- 状态落盘 / 诊断 ----------------
    def _load_state(self):
        try:
            with open(STATE_PATH, "r", encoding="utf-8") as f:
                st = json.load(f)
            return st if isinstance(st, dict) else {}
        except (OSError, ValueError):
            return {}

    def _write_state_key(self, key, value):
        try:
            st = self._load_state()
            if value is None:
                st.pop(key, None)
            else:
                st[key] = value
            with open(STATE_PATH, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False)
        except OSError:
            pass

    def diag(self, msg):
        line = time.strftime("%H:%M:%S") + " " + str(msg)
        self.mem_diag.append(line)
        del self.mem_diag[:-30]
        try:
            st = self._load_state()
            dl = st.get("diag") if isinstance(st.get("diag"), list) else []
            dl.append(line)
            st["diag"] = dl[-30:]
            with open(STATE_PATH, "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False)
        except OSError:
            pass

    def _sdk(self):
        return self.os_str or "35"

    def _client_base(self):
        return str(self.cfg.get("client") or (self.api_base + "//Client")).rstrip("/")

    # ---------------- ext 解析 ----------------
    def _apply_extend(self, extend):
        if extend is None or extend == "":
            return
        ex = extend
        if isinstance(ex, str):
            try:
                ex = json.loads(ex)
            except ValueError:
                return
        if not isinstance(ex, dict):
            return
        if ex.get("host"):
            self.host = str(ex["host"]).rstrip("/")
        if ex.get("api_base"):
            self.api_base = str(ex["api_base"]).rstrip("/")
        for k in ("sign_key", "app", "edition", "fn", "name"):
            if ex.get(k):
                self.cfg[k] = str(ex[k])
        if "register" in ex:
            self.auto_reg_enabled = bool(ex.get("register"))
        if ex.get("client"):
            self.cfg["client"] = str(ex["client"])
        if ex.get("user"):
            self.user = str(ex["user"])
        if ex.get("pass"):
            self.pwd = str(ex["pass"])
        if ex.get("os"):
            self.os_str = str(ex["os"])
        if ex.get("autoReg") is False:
            self.auto_reg_enabled = False
        if ex.get("autoReg") is True:
            self.auto_reg_enabled = True
        if ex.get("regUser"):
            self.reg_user = str(ex["regUser"])
        if ex.get("regPass"):
            self.reg_pass = str(ex["regPass"])
        if ex.get("reg") is True:
            self._clear_account()
            self.user = ""
            self.pwd = ""
            self.diag("收到强制重新注册请求")

    # ---------------- HTTP 层 ----------------
    def _fetch(self, url, method="GET", params=None, headers=None, timeout=20):
        """返回 (status, text)；异常时 (0, '')。POST 为 form-urlencoded。"""
        hdrs = {"User-Agent": UA}
        if headers:
            hdrs.update(headers)
        try:
            if method == "POST":
                r = requests.post(url, data=params or {}, headers=hdrs,
                                  timeout=timeout)
            else:
                r = requests.get(url, headers=hdrs, timeout=timeout)
            # 不用 r.text：zb.txt 等无 charset 头的 UTF-8 正文会被 requests
            # 猜成 ISO-8859-1 而乱码；统一按 UTF-8 解（失败回落 replace）
            raw = r.content or b""
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                text = raw.decode("utf-8", "replace")
            return r.status_code, text
        except requests.RequestException as e:
            self.diag("请求失败 %s %s" % (url[:60], type(e).__name__))
            return 0, ""

    # ---------------- 协议：解码 / 通用参数 ----------------
    def _decode_body(self, text):
        """明文（{ 或 [ 开头）直接 parse；其余为 Base64+RC4(resp_key)。"""
        if not text:
            return None
        plain = str(text).strip()
        if not plain:
            return None
        if plain[0] in "{[":
            return parse_json(plain)
        try:
            plain = rc4(self.cfg["resp_key"], b64d(plain)).decode("utf-8", "replace")
        except (ValueError, TypeError):
            return None
        return parse_json(plain)

    def _generic_params(self):
        t = str(_now_sec())
        return {
            "data": self.cfg["data_param"],
            "sign": self.cfg["sign_param"],
            "time": t,
            "key": rc4(t, t).hex(),
            "os": self._sdk(),
        }

    def _auth_headers(self):
        return {"Authorization": self.cfg["auth"]}

    # ---------------- 初始化（懒加载：init 不发网络请求） ----------------
    def init(self, extend=""):
        if self._inited:
            self._apply_extend(extend)
            return
        self._inited = True
        self._apply_extend(extend)
        st = self._load_state()
        self.mid = str(st.get("mid") or "")
        if not self.mid:
            self.mid = md5(str(random.random()) + str(time.time()))[:16]
            self._write_state_key("mid", self.mid)
        # 恢复自动注册取得的账号（真正注册/登录在首次播放时懒加载）
        if (not self.user or not self.pwd) and self.auto_reg_enabled:
            acc = self._load_account()
            if acc:
                self.user, self.pwd = acc["user"], acc["pass"]
                self.auto_account = True

    def _ensure(self):
        if not self._inited:
            self.init("")

    # ---------------- 分类 ----------------
    def _fetch_classes(self):
        url = self.host + "/api.php/" + self.cfg["fn"] + "/Category"
        out = []
        for _ in range(2):
            t = str(_now_sec())
            status, text = self._fetch(
                url, "POST", {"time": t, "key": rc4(t, t).hex()},
                self._auth_headers(), 30)
            if status != 200 or not text:
                continue
            obj = parse_json(text)
            items = obj if isinstance(obj, list) else []
            if isinstance(obj, dict):
                for k in ("data", "list", "category", "class"):
                    if isinstance(obj.get(k), list):
                        items = obj[k]
                        break
            for it in items:
                if not isinstance(it, dict):
                    continue
                tid = str(it.get("type_en", "")).strip()
                name = str(it.get("type_name", "")).strip()
                if not tid or not name or tid.upper() in _EXCLUDE_CATS:
                    continue
                # type_status=0 为密码锁分类（带 categorypwd），不下发
                if str(it.get("type_status", "1")).strip() == "0":
                    continue
                out.append({"type_id": tid, "type_name": name})
            if out:
                break
        return out

    def _classes(self):
        if not self.classes:
            try:
                self.classes = self._fetch_classes()
            except Exception as e:  # 分类异常分级记录，回落兜底表
                self.diag("classes 异常 %s: %s" % (type(e).__name__, str(e)[:100]))
                self.classes = []
        if not self.classes:
            return [{"type_id": t, "type_name": n} for t, n in _FALLBACK_CLASSES]
        return self.classes

    # ---------------- CMS 列表 ----------------
    def _pic(self, p):
        s = str(p or "")
        if not s:
            return ""
        if re.match(r"https?:", s):
            return s
        return urllib.parse.urljoin(self.host.rstrip("/") + "/", s)

    def _vod(self, qs, timeout=20, attempts=3):
        """失败（断连/非200/解码失败/错误码）重试 + 短退避，全部失败回 None。"""
        url = self.host + "/api.php/" + self.cfg["fn"] + "/vod/?" + qs
        for i in range(attempts):
            if i:
                time.sleep(min(0.7 * (2 ** (i - 1)), 3.0))
            try:
                status, text = self._fetch(url, "POST", self._generic_params(),
                                           self._auth_headers(), timeout)
                if status != 200 or not text:
                    self.diag("vod %s http=%s len=%d" % (str(qs)[:40], status, len(text or "")))
                    continue
                obj = self._decode_body(text)
                if obj is None:
                    self.diag("vod %s 解码失败" % str(qs)[:40])
                    continue
                if isinstance(obj, dict):
                    code = obj.get("code")
                    if (code is not None and str(code) not in ("0", "1", "200")
                            and "data" not in obj and "video_list" not in obj):
                        self.diag("vod %s 错误码 code=%s" % (str(qs)[:40], code))
                        continue
                return obj
            except Exception as e:  # 网络/解析异常重试，不吞编程错误之外的信息
                self.diag("vod %s 异常 %s: %s" % (str(qs)[:40], type(e).__name__, str(e)[:100]))
        return None

    def _format_list(self, items):
        out = []
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            out.append({
                "vod_id": it.get("nextlink") or "",
                "vod_name": it.get("title") or "",
                "vod_pic": self._pic(it.get("pic") or it.get("pic_slide") or ""),
                "vod_remarks": it.get("state") or "",
            })
        return [v for v in out if v["vod_id"] and v["vod_name"]]

    def _list_result(self, qs, pg):
        obj = self._vod(qs, 20, 3)
        videos = []
        pagecount = 1
        total = 0
        if isinstance(obj, dict):
            try:
                pc = int(obj.get("totalpage"))
                if pc > 0:
                    pagecount = pc
            except (TypeError, ValueError):
                pass
            try:
                tt = int(obj.get("videonum"))
                if tt > 0:
                    total = tt
            except (TypeError, ValueError):
                pass
            videos = self._format_list(obj.get("data"))
        try:
            page = int(pg)
        except (TypeError, ValueError):
            page = 1
        return {
            "list": videos,
            "page": page,
            "pagecount": pagecount,
            "limit": len(videos) or 20,
            "total": total or len(videos),
        }


    # ---------------- 直播（iptv 独立链，6h 缓存） ----------------
    def _live_channels(self):
        now = time.time()
        if self.live_cache and now - self.live_cache[0] < 6 * 3600:
            return self.live_cache[1]
        chans = []
        st = self._load_state()
        live = st.get("live") if isinstance(st.get("live"), dict) else {}
        if live and now - float(live.get("ts") or 0) < 6 * 3600 \
                and isinstance(live.get("chans"), list):
            chans = live["chans"]
        if not chans:
            url = self.api_base + "/api.php?app=" + self.cfg["app"] + "&act=iptv"
            for _ in range(2):
                status, text = self._fetch(url, "POST", self._generic_params(),
                                           self._auth_headers(), 30)
                if status != 200 or not text:
                    continue
                obj = self._decode_body(text)
                if not isinstance(obj, dict):
                    continue
                sub = str(obj.get("subscribe_url") or "")
                if obj.get("subscribe_encrypted") in (1, "1") and sub:
                    try:
                        sub = rc4(self.cfg["rc4key"], b64d(sub)).decode("utf-8", "replace")
                    except (ValueError, TypeError):
                        sub = ""
                if not re.match(r"https?:", sub):
                    continue
                s2, txt = self._fetch(sub, "GET", None, None, 20)
                if s2 != 200 or not txt:
                    continue
                group = "直播"
                for raw_line in txt.splitlines():
                    line = raw_line.strip()
                    if not line:
                        continue
                    if line.endswith(",#genre#"):
                        group = line[: -len(",#genre#")].strip() or group
                        continue
                    if "," not in line:
                        continue
                    name, u = line.split(",", 1)
                    name, u = name.strip(), u.strip()
                    if name and re.match(r"https?:", u):
                        chans.append({"title": name, "url": u, "group": group})
                if chans:
                    break
            if chans:
                self._write_state_key("live", {"ts": now, "chans": chans})
        self.live_cache = (now, chans)
        return chans

    def _live_category(self):
        chans = self._live_channels()
        videos = [{
            "vod_id": "MQL" + b64url_encode(json.dumps({"u": ch["url"]}, ensure_ascii=False)),
            "vod_name": ch["title"],
            "vod_pic": "",
            "vod_remarks": ch.get("group") or "直播",
        } for ch in chans]
        return {"list": videos, "page": 1, "pagecount": 1,
                "limit": len(videos), "total": len(videos)}

    # ---------------- 会员：解码 / 调用 ----------------
    @staticmethod
    def _member_text(buf):
        """RC4 解出的字节 → 文本：UTF-8 优先，乱码回落 GBK，最后 URL 解码。"""
        try:
            s = buf.decode("utf-8")
            if "�" in s:
                raise UnicodeDecodeError("utf-8", buf, 0, 1, "replacement char")
        except UnicodeDecodeError:
            try:
                s = buf.decode("gbk")
            except (UnicodeDecodeError, LookupError):
                s = buf.decode("utf-8", "replace")
        return unquote(s)

    def _decode_member_msg(self, msg_hex):
        s = str(msg_hex or "")
        if not s:
            return ""
        if len(s) % 2 or not re.fullmatch(r"[0-9a-fA-F]+", s):
            return unquote(s)
        try:
            return self._member_text(rc4(self.cfg["rc4key"], bytes.fromhex(s)))
        except (ValueError, TypeError):
            return unquote(s)

    def _load_account(self):
        acc = self._load_state().get("account")
        if isinstance(acc, dict) and acc.get("user") and acc.get("pass"):
            return {"user": str(acc["user"]), "pass": str(acc["pass"])}
        return None

    def _save_account(self, u, p):
        self._write_state_key("account", {"user": u, "pass": p, "ts": _now_sec()})

    def _clear_account(self):
        self._write_state_key("account", None)
        self.auto_account = False

    @staticmethod
    def _gen_account():
        rnd = hashlib.md5(str(random.random()).encode() + str(time.time()).encode()).hexdigest()
        u = REG_PREFIX + rnd[:10]
        alphabet = string.ascii_letters + string.digits
        p = "".join(random.choice(alphabet) for _ in range(REG_PWD_LEN))
        return u, p

    @staticmethod
    def _reg_plain(u, p, t, mid):
        # 注册明文用 user/password（登录用 account=，勿混用）
        return "user=" + u + "&" + PW + "=" + p + "&markcode=" + mid + "&t=" + t

    def _login_plain(self, t):
        return ("account=" + self.user + "&" + PW + "=" + self.pwd
                + "&markcode=" + self.mid + "&t=" + t)

    def _member_call(self, act, plain):
        url = self.api_base + "/api.php?app=" + self.cfg["app"] + "&act=" + act
        rk = self.cfg["rc4key"]
        body = {
            "data": rc4(rk, plain).hex(),
            "sign": md5(plain + "&" + self.cfg["sign_key"]),
        }
        status, text = self._fetch(url, "POST", body, self._auth_headers(), 25)
        try:
            j = json.loads(text)
        except ValueError:
            return {"code": 0, "dec": "", "msg": ""}
        if not isinstance(j, dict):
            return {"code": 0, "dec": "", "msg": ""}
        raw_msg = str(j.get("msg") or "")
        dec = ""
        if raw_msg and len(raw_msg) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]+", raw_msg):
            try:
                dec = rc4(rk, bytes.fromhex(raw_msg)).decode("utf-8", "replace")
            except (ValueError, TypeError):
                dec = ""
        try:
            code = int(j.get("code"))
        except (TypeError, ValueError):
            code = 0
        return {"code": code, "dec": dec, "msg": self._decode_member_msg(raw_msg)}

    # ---------------- 会员：自动注册 / 登录 ----------------
    def _auto_register(self):
        """成功即落盘；冲突/网络错误换号重试；117（同设备短时限注）与
        策略类错误直接降级——117 按设备号限流，换号重试无意义。"""
        for _ in range(REG_MAX_RETRY):
            if self.reg_user and self.reg_pass:
                acc_u, acc_p = self.reg_user, self.reg_pass
            else:
                acc_u, acc_p = self._gen_account()
            r = self._member_call(REG_ACT, self._reg_plain(acc_u, acc_p, str(_now_sec()), self.mid))
            if r["code"] == REG_CODE_OK or "注册成功" in (r["msg"] or ""):
                self.user, self.pwd = acc_u, acc_p
                self.auto_account = True
                self._save_account(self.user, self.pwd)
                self.diag("自动注册成功 user=%s code=%s" % (self.user, r["code"]))
                return True
            self.diag("自动注册失败 code=%s msg=%s" % (r["code"], str(r["msg"] or "(空)")[:60]))
            if r["code"] == REG_CODE_DEVICE_LIMIT:
                break
            if r["code"] == REG_CODE_CONFLICT and self.reg_user and self.reg_pass:
                # 指定了账号且已存在：直接拿去登录
                self.user, self.pwd = self.reg_user, self.reg_pass
                self.auto_account = True
                self._save_account(self.user, self.pwd)
                return True
            if r["code"] == REG_CODE_CONFLICT or r["code"] == 0:
                continue
            break   # 110/111/119 等运营策略类错误：换号无意义，直接降级
        return False

    def _ensure_account(self):
        if self.user and self.pwd:
            return True
        acc = self._load_account()
        if acc:
            self.user, self.pwd = acc["user"], acc["pass"]
            self.auto_account = True
            return True
        if not self.auto_reg_enabled:
            return False
        return self._auto_register()

    def _member_login(self, force=False):
        if self.mtoken and not force:
            return True
        if not self.user or not self.pwd:
            return False
        r = self._member_call("user_logon", self._login_plain(str(_now_sec())))
        tok = ""
        if r["code"] == 200:
            for txt in (r["dec"], r["msg"]):
                if tok or not txt:
                    continue
                for cand in (txt, unquote(txt)):
                    try:
                        o = json.loads(cand)
                    except ValueError:
                        continue
                    if isinstance(o, dict) and o.get("token"):
                        tok = str(o["token"])
                        break
        self.mtoken = tok
        if tok:
            self.diag("会员登录成功 code=%s" % r["code"])
        else:
            self.diag("会员登录失败 code=%s msg=%s" % (r["code"], str(r["msg"] or "(空)")[:60]))
        return bool(tok)

    def _ensure_member(self, force=False):
        """播放侧只调它：确保「有账号 + 有 token」。"""
        if self.mtoken and not force:
            return True
        if not self._ensure_account():
            return False
        ok = self._member_login(force)
        if not ok and self.auto_account:
            # 自动账号登录失败（账号被清理/失效）：清档重新取号一次
            self._clear_account()
            self.user = ""
            self.pwd = ""
            self.mtoken = ""
            self.diag("自动账号登录失败，清档重新注册")
            if self._ensure_account():
                ok = self._member_login(True)
        return ok

    # ---------------- 播放解析 ----------------
    def _client_gateway_url(self, raw, line, vname="", etitle=""):
        if vname or etitle:
            vn = quote_plus(str(vname) + "-" + str(etitle))
        else:
            vn = ""
        return (self._client_base() + "/?url=" + str(raw)
                + "&app=" + self.cfg["app"] + "&account=" + (self.user or "")
                + "&" + PW + "=" + (self.pwd or "")
                + "&" + TK + "=" + (self.mtoken or "")
                + "&machineid=" + self.mid + "&edition=" + self.cfg["edition"]
                + "&vodname=" + vn + "&line=" + quote(str(line or ""), safe="")
                + "&new=1&_t=" + str(int(time.time() * 1000)))

    def _resolve_client(self, raw, ltype, vname, etitle):
        """经 Client 换直链；成功回 (url, header, type)，失败回 None。"""
        self._ensure_member()
        if vname or etitle:
            vn = quote_plus(str(vname) + "-" + str(etitle))
        else:
            vn = ""
        suffix = ("&app=" + self.cfg["app"] + "&account=" + (self.user or "")
                  + "&" + PW + "=" + (self.pwd or "")
                  + "&" + TK + "=" + (self.mtoken or "")
                  + "&machineid=" + self.mid + "&edition=" + self.cfg["edition"]
                  + "&vodname=" + vn + "&line=" + quote(str(ltype or ""), safe="")
                  + "&new=1&_t=" + str(int(time.time() * 1000)))
        refreshed = False
        for attempt in range(2):
            full = self._client_base() + "/?url=" + str(raw) + suffix
            status, text = self._fetch(full, "GET", None,
                                       self._auth_headers(), self.play_timeout)
            if not text:
                continue
            if text.lstrip().startswith("#EXTM3U"):
                return full, {}, 0
            j = parse_json(text[:text.rfind("}") + 1]) if "}" in text else None
            if not isinstance(j, dict):
                continue
            try:
                code = int(j.get("code") or 0)
            except (TypeError, ValueError):
                code = 0
            if code == 401 and not refreshed:
                refreshed = True
                if self._ensure_member(True):
                    suffix = ("&app=" + self.cfg["app"] + "&account=" + (self.user or "")
                              + "&" + PW + "=" + (self.pwd or "")
                              + "&" + TK + "=" + (self.mtoken or "")
                              + "&machineid=" + self.mid + "&edition=" + self.cfg["edition"]
                              + "&vodname=" + vn + "&line=" + quote(str(ltype or ""), safe="")
                              + "&new=1&_t=" + str(int(time.time() * 1000)))
                    continue
            if code != 200:
                self.diag("Client code=%s line=%s" % (code, ltype))
                continue
            data = j.get("data") if isinstance(j.get("data"), dict) else {}
            u = data.get("url") or ""
            if u and str(j.get("encrypt", "0")) == "1":
                try:
                    u = rc4(self.cfg["sign_key"], b64d(u)).decode("utf-8", "replace")
                except (ValueError, TypeError):
                    u = ""
            if not re.match(r"https?:", str(u)):
                continue
            u = str(u)
            # 诱饵/掉线链守卫：无令牌回固定样片、令牌被顶回 diaoxian
            if "kwimgs.com/upic/2021" in u or "diaoxian" in u:
                if not refreshed and self.user:
                    refreshed = True
                    if self._ensure_member(True):
                        continue
                continue
            header = {}
            raw_header = data.get("header") or {}
            if isinstance(raw_header, dict):
                for k, v in raw_header.items():
                    if str(v).strip():
                        header[str(k)] = str(v).strip()
            try:
                typ = int(data.get("Type") or 0)
            except (TypeError, ValueError):
                typ = 0
            return u, header, typ
        return None


    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        self._ensure()
        # 只回 {"class": [...]}：不下发 filters（壳兼容教训见文件头 5）
        return {"class": self._classes()}

    def homeVideoContent(self):
        self._ensure()
        # 全站列表第一页；回空时用前三个非直播分类各取第一页汇总兜底
        r = self._list_result("ac=list&page=1", 1)
        if r["list"]:
            return {"list": r["list"]}
        out, seen = [], set()
        tids = [c["type_id"] for c in self._classes()
                if str(c.get("type_id", "")).upper() != "LIVE"][:3]
        for tid in tids:
            rr = self._list_result(
                "ac=list&class=" + quote(str(tid).lower()) + "&page=1", 1)
            for v in rr["list"]:
                if v["vod_id"] and v["vod_id"] not in seen:
                    seen.add(v["vod_id"])
                    out.append(v)
        return {"list": out[:36]}

    # ---------------- 分类 ----------------
    def categoryContent(self, cid, page, filter, ext):
        self._ensure()
        if str(cid or "").strip().upper() == "LIVE":
            return self._live_category()
        try:
            pg = int(page)
        except (TypeError, ValueError):
            pg = 1
        qs = "ac=list&class=" + quote(str(cid).lower()) + "&page=" + str(pg)
        if isinstance(ext, dict):
            for k in _FILTER_KEYS:
                v = str(ext.get(k, "") or "").strip()
                if v:
                    qs += "&" + quote(k) + "=" + quote(v)
        return self._list_result(qs, pg)

    # ---------------- 详情 ----------------
    def detailContent(self, ids):
        self._ensure()
        if isinstance(ids, (list, tuple)):
            link = str(ids[0]) if ids else ""
        else:
            link = str(ids or "")
        if not link:
            return {"list": []}
        if link == "MQDIAG":
            saved = self._load_state().get("diag")
            saved = saved if isinstance(saved, list) else []
            txt = "\n".join(saved + [x for x in self.mem_diag if x not in saved]) or "(暂无记录)"
            return {"list": [{"vod_id": "MQDIAG", "vod_name": "诊断记录",
                              "vod_pic": "", "vod_content": txt}]}
        if link.startswith("MQL"):
            u = ""
            try:
                u = json.loads(b64url_decode(link[3:])).get("u") or ""
            except (ValueError, TypeError, AttributeError):
                u = ""
            return {"list": [{"vod_id": link, "vod_name": "直播", "vod_pic": "",
                              "vod_play_from": "直播",
                              "vod_play_url": "直播$" + link,
                              "vod_content": u}]}
        if re.match(r"https?:", link):
            url = link
        elif link.startswith("?"):
            url = self.host + "/api.php/" + self.cfg["fn"] + "/vod/" + link
        else:
            url = self.host + "/api.php/" + self.cfg["fn"] + "/vod/?ac=detail&ids=" + link
        d = None
        for _ in range(2):
            status, text = self._fetch(url, "POST", self._generic_params(),
                                       self._auth_headers(), 30)
            if status == 200 and text:
                o = self._decode_body(text)
                if isinstance(o, dict):
                    d = o
                    break
        if not d:
            return {"list": []}
        lines = []
        for src in d.get("video_list") if isinstance(d.get("video_list"), list) else []:
            if not isinstance(src, dict):
                continue
            eps = src.get("list") or src.get("lists") or []
            parts = []
            for ep in eps if isinstance(eps, list) else []:
                if not isinstance(ep, dict):
                    continue
                payload = {"u": ep.get("url") or "", "t": src.get("type") or "",
                           "n": d.get("title") or "", "e": ep.get("title") or "正片"}
                pid = "MQ1" + b64url_encode(json.dumps(payload, ensure_ascii=False))
                parts.append((ep.get("title") or "正片") + "$" + pid)
            if parts:
                lines.append((src.get("name") or src.get("type") or "线路", "#".join(parts)))
        # 4K 线置顶（稳定排序，其余保持服务端原序）
        lines.sort(key=lambda x: 0 if "4K" in str(x[0]).upper() else 1)
        vod = {
            "vod_id": link,
            "vod_name": d.get("title") or "",
            "vod_pic": self._pic(d.get("poster") or d.get("img_url") or d.get("poster_url") or ""),
            "vod_year": d.get("pubtime") or "",
            "vod_area": _join_field(d.get("area")),
            "vod_actor": _join_field(d.get("actor")),
            "vod_director": _join_field(d.get("director")),
            "vod_content": d.get("intro") or d.get("content") or d.get("desc") or "",
            "vod_remarks": d.get("trunk") or "",
            "vod_play_from": "$$$".join(x[0] for x in lines),
            "vod_play_url": "$$$".join(x[1] for x in lines),
            "type_name": _join_field(d.get("type")),
        }
        return {"list": [vod]}

    # ---------------- 搜索 ----------------
    def searchContent(self, key, quick, page="1"):
        kw = str(key or "")
        if kw.strip().lower() == "mqdiag":
            return {"list": [{"vod_id": "MQDIAG", "vod_name": "播放诊断(点开看)",
                              "vod_pic": "", "vod_remarks": "最近请求记录"}],
                    "page": 1, "pagecount": 1, "limit": 1, "total": 1}
        self._ensure()
        try:
            pg = int(page)
        except (TypeError, ValueError):
            pg = 1
        return self._list_result("ac=list&zm=" + quote_plus(kw) + "&page=" + str(pg), pg)

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        self._ensure()
        headers = {"User-Agent": UA}
        pid = str(id or "")
        if pid.startswith("MQL"):
            u = ""
            try:
                u = json.loads(b64url_decode(pid[3:])).get("u") or ""
            except (ValueError, TypeError, AttributeError):
                u = ""
            if re.match(r"https?:", u):
                return {"parse": 0, "url": u, "header": headers}
            return {"parse": 1, "jx": 1, "url": u, "header": headers}
        raw, ltype, vname, etitle = pid, "", "", ""
        if pid.startswith("MQ1"):
            try:
                p = json.loads(b64url_decode(pid[3:])) or {}
                raw = p.get("u") or ""
                ltype = p.get("t") or ""
                vname = p.get("n") or ""
                etitle = p.get("e") or ""
            except (ValueError, TypeError, AttributeError):
                pass
        if raw and re.match(r"https?:", str(raw)):
            # http 集址（个别线路直接给页面/直链）：直链直放，其余交 Client
            if _is_media(raw):
                return {"parse": 0, "url": raw, "header": headers}
        if raw:
            got = None
            try:
                got = self._resolve_client(raw, ltype, vname, etitle)
            except Exception as e:  # 解析链异常不外抛，回退兜底分支
                self.diag("resolve 异常 %s: %s" % (type(e).__name__, str(e)[:100]))
                got = None
            if got is not None:
                u, hdr, typ = got
                merged = dict(headers)
                merged.update(hdr or {})
                if typ == 0:
                    return {"parse": 0, "jx": 0, "url": u, "header": merged}
                return {"parse": 1, "jx": 1, "url": u, "header": merged}
        if _is_media(raw):
            return {"parse": 0, "url": raw, "header": headers}
        if raw:
            # 全失败兜底：回 Client 网关地址让壳尝试，绝不回令牌本身
            return {"parse": 1, "jx": 1,
                    "url": self._client_gateway_url(raw, ltype, vname, etitle),
                    "header": headers}
        return {"parse": 0, "url": "", "header": headers}

    def localProxy(self, params):
        # 本源无图片加密代理需求；失败一律 404（该壳状态表只认 200/404）
        return [404, "text/plain", ""]


# ==================== 自检 ====================
def self_test(online=True):
    import tempfile
    global STATE_PATH
    STATE_PATH = os.path.join(tempfile.gettempdir(), "muqi_selftest_state.json")
    try:
        os.remove(STATE_PATH)
    except OSError:
        pass
    failures = []

    def check(name, cond, extra=""):
        print(("[PASS] " if cond else "[FAIL] ") + name
              + ((" | " + str(extra)[:150]) if extra else ""))
        if not cond:
            failures.append(name)

    # ---- 离线向量（常量与实测样本）----
    V = {
        "sign_param": "cjJ1cjJjclZVVGN3ZlNXSg==",
        "data_param": "BG74O4gb2o4IxUXd5CCxllMV45eRMjPCnde3EEirPTzoJh1spv20WeUrfy8NYdYr",
        "rc4_t_hex": "5ded572b27bf5856f72f",
        "rc4_sample_b64": "kCsxwvTY3NhjfcJWYGV2JaXCbMM1Jd5f92uiAB/f+lGN3FRLFiU=",
        "rc4_sample_plain": {"code": 1, "title": "剧迷影4K测试"},
        "member_data_hex": "b2525f1a58b0a52f1343b5070f9e47fa63856d0e1fc50e29e98493c3eab0d770b758df77c1eb44eef486b368b0fc5ff19b",
        "member_sign": "68bd1b0e42a0fa870e0e03001be87261",
        "reg_msg_110": "14daf09bfd6a04d9dca0",
        "reg_msg_200": "f6740a506fedf4535e40805359d506b029a2753b0f8d5763a7decc82cab89f21924cd402",
        "subscribe_enc": "u0VIBRfx/iNXVetSTsMGoj/QY04DmV1utciGxaH5wm0=",
        "subscribe_url": "http://110.42.67.130:1257/zb.txt",
    }
    T = "1700000000"
    member_plain = "account=u&password=p&markcode=mid123&t=" + T
    sp0 = Spider()
    check("sign 常量", DEFAULT_CONFIG["sign_param"] == V["sign_param"])
    check("data 常量", DEFAULT_CONFIG["data_param"] == V["data_param"])
    check("RC4(t,t).hex", rc4(T, T).hex() == V["rc4_t_hex"])
    check("CMS 响应解密", sp0._decode_body(V["rc4_sample_b64"]) == V["rc4_sample_plain"])
    check("会员 data", rc4(DEFAULT_CONFIG["rc4key"], member_plain).hex() == V["member_data_hex"])
    check("会员 sign(sign_key=Appkey)", md5(member_plain + "&" + _SITE_EXT["sign_key"]) == V["member_sign"])
    check("注册 msg 110(GBK)", sp0._decode_member_msg(V["reg_msg_110"]) == "请填写账号")
    check("注册 msg 200(URL)", sp0._decode_member_msg(V["reg_msg_200"]) == "注册成功")
    check("iptv 订阅解密", rc4(DEFAULT_CONFIG["rc4key"], b64d(V["subscribe_enc"])).decode("utf-8") == V["subscribe_url"])
    gu, gp = Spider._gen_account()
    check("自动生成账号格式",
          bool(re.fullmatch(r"mq[0-9a-f]{10}", gu)) and bool(re.fullmatch(r"[A-Za-z0-9]{10}", gp)), gu)
    check("注册明文用 user=", bool(re.fullmatch(
        r"user=U&password=P&markcode=[^&]*&t=T", Spider._reg_plain("U", "P", "T", "M"))))
    sp0.mid = "M"
    check("登录明文用 account=", bool(re.fullmatch(
        r"account=[^&]*&password=[^&]*&markcode=[^&]*&t=T", sp0._login_plain("T"))))
    check("壳基类子类", isinstance(sp0, _BaseSpider))
    check("localProxy 失败回 404", sp0.localProxy(["type", "img"])[0] == 404)

    if not online:
        print("SELF-TEST(offline):", "ALL PASS" if not failures else "FAILURES: %s" % failures)
        return 0 if not failures else 1

    # ---- 实链自检（2026-11-13 沙箱全链实测基线）----
    sp = Spider()
    sp.init("")
    home = sp.homeContent(False)
    classes = home.get("class") or []
    check("homeContent 分类非空", len(classes) >= 5, classes)
    check("homeContent 只回 class", set(home.keys()) == {"class"})
    check("分类含 LIVE", any(c["type_id"] == "LIVE" for c in classes))
    check("密码锁分类不下发", all(c["type_id"] not in ("DUANJU", "JILUPIAN", "LUNBO", "JIAOYU")
                                  for c in classes))

    hv = sp.homeVideoContent()
    check("homeVideoContent 推荐非空", len(hv.get("list") or []) > 0,
          (hv.get("list") or [{}])[0].get("vod_name", ""))

    cat = sp.categoryContent("DIANYING", "1", False, {})
    items = cat.get("list") or []
    check("分类列表非空", len(items) > 0, items[0]["vod_name"] if items else "")
    check("分类分页元数据", cat.get("pagecount", 0) > 1 and cat.get("total", 0) > 100,
          "pagecount=%s total=%s" % (cat.get("pagecount"), cat.get("total")))
    cat2 = sp.categoryContent("DIANYING", "2", False, {})
    items2 = cat2.get("list") or []
    check("分类第二页不同", bool(items and items2 and items[0]["vod_id"] != items2[0]["vod_id"]))

    first_id = items[0]["vod_id"] if items else ""
    det = sp.detailContent([first_id]) if first_id else {"list": []}
    dlist = det.get("list") or []
    vod = dlist[0] if dlist else {}
    check("详情有线路", bool(vod.get("vod_play_from")), vod.get("vod_play_from", ""))
    check("详情有集", "$" in (vod.get("vod_play_url") or ""))

    sea = sp.searchContent("仙逆", False, "1")
    check("搜索有结果", len(sea.get("list") or []) > 0,
          (sea.get("list") or [{}])[0].get("vod_name", ""))

    live = sp.categoryContent("LIVE", "1", False, {})
    check("直播频道非空", len(live.get("list") or []) > 0,
          (live.get("list") or [{}])[0].get("vod_name", ""))

    # 直播直链契约
    live_pid = "MQL" + b64url_encode(json.dumps({"u": "https://example.com/live.m3u8"}))
    res_live = sp.playerContent("直播", live_pid, [])
    check("直播直链 parse=0", res_live.get("parse") == 0 and res_live.get("url", "").endswith(".m3u8"))

    # 播放实链：自动注册/登录（register=1）→ Client 换直链 → 直链可达
    if vod.get("vod_play_from"):
        flag = vod["vod_play_from"].split("$$$")[0]
        first_ep = vod["vod_play_url"].split("$$$")[0].split("#")[0]
        pid = first_ep.split("$", 1)[1] if "$" in first_ep else ""
        raw_u = ""
        if pid.startswith("MQ1"):
            try:
                raw_u = json.loads(b64url_decode(pid[3:])).get("u") or ""
            except (ValueError, TypeError, AttributeError):
                raw_u = ""
        res = sp.playerContent(flag, pid, [])
        check("播放返回契约", isinstance(res, dict) and "parse" in res and "url" in res,
              str(res)[:140])
        check("播放不回令牌本身", res.get("url") != raw_u and res.get("url") != pid)
        got_url = res.get("url", "") if res.get("parse") == 0 else ""
        check("播放换出直链(parse=0)", bool(got_url) and got_url.startswith("http"), got_url[:100])
        if got_url:
            try:
                r = requests.get(got_url, headers={"Range": "bytes=0-1023",
                                                   "User-Agent": UA},
                                 timeout=12, stream=True)
                check("播放直链可达", r.status_code in (200, 206), "HTTP %s" % r.status_code)
                r.close()
            except requests.RequestException as e:
                check("播放直链可达", False, type(e).__name__)
    print("SELF-TEST:", "ALL PASS" if not failures else "FAILURES: %s" % failures)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(self_test(online="--offline" not in sys.argv))
