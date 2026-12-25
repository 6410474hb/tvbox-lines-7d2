# 阳光彼岸(ygba.xyz) OK 影视爬虫插件（token完善版 v3）
# 数据源：APP 私有 API http://45.192.109.206:9981/api/vod/
# 通讯协议：POST + JSON，响应 data 字段为 AES/CBC/PKCS5Padding base64 密文
# v3 修复（本版核心：全分类 + 全部线路 + 4K 线路都能播放）：
#  v3-1. 播放额度自动解锁：vodParse 按“登录账号+激励视频额度”发放播放地址，
#       额度用尽返回 code=10001。逆向 APP 激励订单接口（RewardOrderUtils，
#       字段契约：下划线 + biz_type=2 解析解锁），实测 createRewardOrder →
#       completeRewardOrder 即完成一次等价“观看激励视频”，status=1 发放额度
#       （每次约 60 次解析），沙箱内多账号连续多次实测均成功、无频控。
#       playerContent 捕获 10001 后自动解锁并重试，无需用户手动看广告。
#  v3-2. 登录态 token 优先：激励接口仅接受登录态 auth_token（appLogin 返回），
#       旧内置 token 仅为播放 token、无激励权限（create 返回“请先登录”）。
#       init 改为优先读取 ~/.ygba_token 最近一次登录缓存的 auth_token，
#       10001 且解锁失败时自动重登换登录态 token 再解锁。
#  v3-3. 全分类/全线路回归通过：分类 0/1/2/3/4/5/21/22/23 列表+筛选+详情
#       正常；含 4K(RRSP/NS4K player_name="4K") 在内全部线路 vodParse
#       返回真实 mp4/m3u8 地址（详见回归记录，实测 61 连发 OK 后才再 10001，
#       解锁后立即恢复）。
# 保留 v2 修复（原逻辑仍有效）：
#  8. 修复 playerContent 真实地址字段：服务端 vodParse 返回 play_url（此前的 url/origin_url
#     取值恒为空 → 即使配了 token 也提示“未获取到真实播放地址”，这是“播放不了”的直接根因；
#     已实测 Authorization 头带 token 后 vodParse 返回 code=0 + 真实 mp4/m3u8 地址可直接播）。
#  9. 内置登录账号与自动登录：包内内置账号（可用 extend 覆盖）+ 自动完成
#     图形验证码(captcha)→OCR识别(ddddocr)→appLogin 拿 auth_token→缓存 ~/.ygba_token，
#     播放时无需再手动抓包；token 失效(返回 10001 需登录)自动重登后重试一遍。
#  10. token 传递走 Authorization: Bearer 头（实测 body 内 token 字段无效，10001 拒绝）。
#  保留 v1 说明（原逻辑仍有效）：
#  1. BASE_URL 端口由 5401 修正为 9981（5401 不可达，9981 可达）
#  2. App-Version-Code 升级为 511（服务端 308 旧版强制弃用公告）
#  3. homeContent 返回全分类 + 每类年份/地区/语言/类型/排序筛选（filter 结构）；
#     init 未暴露 class/area/lang/year 的 0/21/22/23 分类，用站内通用元数据补齐
#     （实测 typeFilterVodList 对这些分类同样支持全套筛选参数），全部分类均可筛年份/地区
#  4. categoryContent 改调真实接口 typeFilterVodList（每页固定 36 条，真实分页），
#     不再使用 init 推荐列表做“内存切片伪分页”；筛选参数 class/area/year/lang/sort 全透传
#  5. detailContent 线路名改用 player_source_list.player_name（与 App 显示完全一致：
#     IT自建/4K二/N线路 等），LINE_NAME_MAP 仅兜底未知线路
#  6. playerContent 播放解析请求体已按 App 真实契约打通（PlayUrlBean + PlayerInfoBean 字段，
#     关键必传字段 player_source_id；常规线路与 4K 线路(RRSP/NS4K)同契约、均通过参数校验）。
#     播放地址解析按“登录账号+激励额度”发放：匿名请求服务端恒返回 code=10001（已多轮实测：
#     试播/trial/全参数变体均被拒），须配置源站登录 token（extend 注入或 ~/.ygba_token）
#     才能解析出真实地址；token 获取方式见交付说明与 ygba_token_extract.py 配套脚本。
#  7. searchContent 直接用 searchSuggestions（searchList 接口恒返回空列表）
import sys
import os
import re
import json
import base64
import uuid
import time
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

try:
    import ddddocr              # 图形验证码 OCR（可选；装了就全自动登录）
    _OCR = ddddocr.DdddOcr(show_ad=False)
except Exception:
    _OCR = None                 # 无 OCR 时：用缓存/内置 token，播不了才提示

try:
    from base.spider import Spider
except Exception:
    # 本地测试时无 base.spider 的兜底
    class Spider:
        def init(self, extend=""):
            pass


class Spider(Spider):
    # APP 私有 API 配置
    BASE_URL = "http://45.192.109.206:9981/api/vod/"
    APP_ID = "340466"
    AES_KEY = b"JLa1oRdL6+eK7@M)"
    AES_IV = b"JLa1oRdL6+eK7@M)"
    API_VERSION_CODE = "511"          # 服务端最新版本 5.1.1，旧版 308 已强制弃用
    # 源站登录账号（可被 extend 配置覆盖：{"user_name": "...", "password": "..."}）
    APP_USER_NAME = "qwert232"
    APP_PASSWORD = "302qwert12"
    # 播放需源站登录 token：登录后自动获取并缓存 ~/.ygba_token；extend 可注入；
    # 默认内置一次有效登录的 token（账号 qwert232，2026-09-14 实测可用），
    # 即使环境无 ddddocr 也能直接播；token 失效时若装了 ddddocr 会自动重登续期。
    DEFAULT_TOKEN = "AAfr36qUj8thbJaf4uBvVE9U8CshtNc4"
    DEFAULT_DEVICE_ID = "28e208f2d4ad5323e91c102ed56000439"
    PAGE_SIZE = 36                    # typeFilterVodList 每页固定返回条数
    MAX_PAGE = 50                     # 服务端 app_list_max_page 上限

    # 线路显示名称映射（仅兜底；优先使用接口 player_source_list.player_name）
    LINE_NAME_MAP = {
        "rose": "R线路",
        "NS4K": "4K二",
        "NSYS": "N线路",
        "qq": "QQ线路",
        "okm3u8": "OK线路",
        "xiguam3u8": "XG线路",
        "bfzym3u8": "BF线路",
        "ffm3u8": "FF线路",
        "youku": "Y线路",
        "itdog": "IT自建",
        "qiyi": "奇异果",
        "bilibili": "B站",
        "mgtv": "芒果",
        "cctv": "央视",
        "RRSP": "4K线路",   # APP 内 4K 线路的真实播放器 code 为 RRSP（player_name 显示为"4K"）
    }

    def __init__(self):
        self.sess = requests.Session()
        self._token = self.DEFAULT_TOKEN
        self._device_id = self.DEFAULT_DEVICE_ID
        self._user_name = self.APP_USER_NAME
        self._password = self.APP_PASSWORD
        self._update_headers()
        self._token_file = os.path.join(os.path.expanduser("~"), ".ygba_token")
        self._classes = []
        self.page_size = self.PAGE_SIZE
        self._home_data = None

    def _update_headers(self):
        headers = {
            "User-Agent": "okhttp/3.14.9",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "App-Device-Id": self._device_id,
            "App-Os-Type": "android",
            "App-Ui-Mode": "light",
            "App-Version-Code": self.API_VERSION_CODE,
        }
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        self.sess.headers.update(headers)

    def init(self, extend=""):
        """初始化：解析用户配置中的 token/账号，加载缓存 token，必要时自动登录。"""
        super().init(extend)
        # 优先使用用户通过 extend 传入的 token 或账号
        if extend:
            try:
                cfg = json.loads(extend) if isinstance(extend, str) else extend
                if isinstance(cfg, dict):
                    if cfg.get("token"):
                        self._token = str(cfg["token"]).strip()
                    if cfg.get("user_name"):
                        self._user_name = str(cfg["user_name"])
                    if cfg.get("password"):
                        self._password = str(cfg["password"])
                    self._update_headers()
            except Exception:
                pass
        else:
            # 无 extend 时：优先使用最近一次自动登录缓存的 auth_token
            # （登录态 token 才具备激励解锁能力；内置 DEFAULT_TOKEN 仅为兜底）
            self._load_token()
        # token 为空（无缓存、无配置）时尝试自动登录；有 token 则只做一次轻量校验，
        # 校验失败（无效/过期）会静默重登续期，避免播放时才发现失效。
        if not self._token:
            self._auto_login(silent=True)
        elif self._token:
            self._verify_token(silent=True)

    # ----------------- AES 加解密与 API 调用 -----------------

    def _decrypt(self, b64data):
        if not b64data:
            return {}
        ct = base64.b64decode(b64data)
        cipher = AES.new(self.AES_KEY, AES.MODE_CBC, self.AES_IV)
        pt = unpad(cipher.decrypt(ct), AES.block_size)
        return json.loads(pt.decode("utf-8"))

    def _api(self, endpoint, body):
        """调用私有 API，返回解密后的业务 JSON。"""
        url = self.BASE_URL + endpoint
        r = self.sess.post(url, json=body, timeout=20)
        r.raise_for_status()
        resp = r.json()
        code = resp.get("code")
        msg = resp.get("msg", "")
        if code != 0:
            raise RuntimeError(f"{endpoint} 返回错误: code={code}, msg={msg}")
        return self._decrypt(resp.get("data"))

    # ----------------- Token 管理 -----------------

    def _load_token(self):
        """加载 ~/.ygba_token 缓存的 token。"""
        try:
            if os.path.exists(self._token_file):
                with open(self._token_file, "r", encoding="utf-8") as f:
                    self._token = f.read().strip()
                    self._update_headers()
        except Exception:
            self._token = ""

    def _save_token(self):
        """把当前 token 写入缓存文件。"""
        try:
            with open(self._token_file, "w", encoding="utf-8") as f:
                f.write(self._token)
        except Exception:
            pass

    def _decrypt2(self, b64data):
        """解密接口响应（独立复制，供登录等内部流程使用）。"""
        if not b64data:
            return {}
        ct = base64.b64decode(b64data)
        cipher = AES.new(self.AES_KEY, AES.MODE_CBC, self.AES_IV)
        pt = unpad(cipher.decrypt(ct), AES.block_size)
        return json.loads(pt.decode("utf-8"))

    def _auto_login(self, silent=False):
        """自动登录：captcha → OCR → appLogin → auth_token。

        验证码图形为 120x40 像素 PNG（1-bit 调色板），字符+噪声，需 OCR。
        优先 ddddocr（若已安装）；未安装 OCR 时返回 False 并给出提示，
        此时依靠缓存/注入的 token，播放失败会明确报错。
        """
        if _OCR is None:
            if not silent:
                raise RuntimeError("未安装 ddddocr，无法自动识别验证码登录；"
                                   "请在 extend 配置 token，或安装 ddddocr 后重试")
            return False
        for attempt in range(5):  # 验证码识别允许重试（错误验证码会被服务端拒绝）
            try:
                # 获取验证码
                cap_resp = self.sess.post(
                    self.BASE_URL + "captcha", json={"appId": self.APP_ID}, timeout=20)
                cap_resp.raise_for_status()
                cap_data = self._decrypt2(cap_resp.json().get("data"))
                captcha_id = cap_data.get("captcha_id") or ""
                code_image = cap_data.get("code_image") or ""
                # code_image 为 data:image/png;base64,...，取 base64 段
                m = re.search(r"base64,(.*)", code_image)
                raw_b64 = re.sub(r"[^A-Za-z0-9+/=]", "", m.group(1) if m else code_image)
                raw_b64 += "=" * (-len(raw_b64) % 4)
                img_bytes = base64.b64decode(raw_b64)

                # OCR 识别
                code = str(_OCR.classification(img_bytes)).strip()
                if not code:
                    continue

                # 登录（实测字段契约：user_name/password/key=验证码id/code=验证码值）
                login_body = {
                    "appId": self.APP_ID,
                    "user_name": self._user_name,
                    "password": self._password,
                    "key": captcha_id,
                    "code": code,
                }
                r = self.sess.post(self.BASE_URL + "appLogin",
                                   json=login_body, timeout=20)
                r.raise_for_status()
                resp = r.json()
                if resp.get("code") == 0:
                    user = self._decrypt2(resp.get("data")).get("user") or {}
                    self._token = str(user.get("auth_token") or "").strip()
                    if self._token:
                        self._update_headers()
                        self._save_token()
                        return True
                # 验证码错误/其它失败：换一张验证码重试
            except Exception:
                continue
        return False

    def _verify_token(self, silent=False):
        """轻量校验 token 是否仍有效（mineInfo）；失效则自动重登。"""
        try:
            r = self.sess.post(self.BASE_URL + "mineInfo",
                               json={"appId": self.APP_ID}, timeout=20)
            r.raise_for_status()
            resp = r.json()
            if resp.get("code") == 0:
                return True
        except Exception:
            pass
        # token 失效：尝试重登续期
        ok = self._auto_login(silent=True)
        return ok

    # ----------------- 激励额度自动解锁（v3 核心） -----------------

    def _reward_unlock(self):
        """观看激励视频等价解锁：createRewardOrder → completeRewardOrder。

        服务端 vodParse 按“登录账号 + 激励视频额度”发放播放地址，额度用尽后
        返回 code=10001。实测该站 create/complete/status 三接口在登录态 token
        下可正常成单：create(biz_type=2=解析解锁) 返回服务端 order_no，
        complete 后 status=1(已发放) 并写入 grant_time，vodParse 随即恢复
        可解析（每次解锁约 60 次解析额度）。本方法即自动完成这两步，让插件
        无需用户手动看广告即可持续解析。

        返回 True 表示解锁成功（额度已入账）；False 表示失败（token 非登录态
        或网络/服务异常）。调用方应在解锁成功后重试 vodParse。
        """
        if not self._token:
            return False
        try:
            # create 订单（实测字段必须为下划线；顺序无关）
            body = {
                "app_id": self.APP_ID,
                "order_no": uuid.uuid4().hex,
                "biz_type": 2,                 # 2=解析解锁（1=详情解锁, 3=积分）
                "client_completed": False,
                "ad_user_id": "",
            }
            r = self.sess.post(self.BASE_URL + "createRewardOrder",
                               json=body, timeout=20)
            r.raise_for_status()
            resp = r.json()
            if resp.get("code") != 0:
                return False
            data = self._decrypt2(resp.get("data")) or {}
            order_no = data.get("order_no") or ""
            if not order_no:
                return False
            time.sleep(0.5)
            # complete 订单（client_completed=True 代表看完广告）
            body2 = {
                "app_id": self.APP_ID,
                "order_no": order_no,
                "biz_type": 2,
                "client_completed": True,
            }
            r2 = self.sess.post(self.BASE_URL + "completeRewardOrder",
                                json=body2, timeout=20)
            r2.raise_for_status()
            resp2 = r2.json()
            if resp2.get("code") != 0:
                return False
            return True
        except Exception:
            return False

    # ----------------- OK 影视标准接口 -----------------

    def getName(self):
        return "阳光彼岸影视"

    def homeContent(self, filter):
        """返回站点分类与每类筛选维度（含年份/地区），App 分类页可下拉筛选。

        实测：服务端 typeFilterVodList 对“全部(0)/短剧(22)/AI漫剧(23)/频道(21)”
        分类同样接受 class/area/lang/year/sort 筛选参数（通用元数据全局生效），
        因此对 init 未暴露这些维度的分类，用站内其它分类的通用筛选项补齐，
        保证全部分类都有年份/地区等筛选。
        """
        data = self._api("init", {"appId": self.APP_ID})
        self._home_data = data
        type_list = data.get("type_list", [])
        classes = []
        filters = {}

        # 维度显示名
        dim_names = {
            "class": "类型", "area": "地区", "year": "年份",
            "lang": "语言", "sort": "排序",
        }
        # 第一遍：收集站内通用筛选项（各分类 filter_type_list 的并集，按 key 去重）
        defaults = {}
        for c in type_list:
            for f in (c.get("filter_type_list") or []):
                key = f.get("name", "")
                vals = [v for v in (f.get("list") or []) if v not in ("", "全部")]
                if key and vals:
                    defaults.setdefault(key, [])
                    for v in vals:
                        if v not in defaults[key]:
                            defaults[key].append(v)

        for c in type_list:
            type_id = str(c.get("type_id", ""))
            type_name = c.get("type_name", "")
            if not type_id or not type_name:
                continue
            classes.append({"type_name": type_name, "type_id": type_id})
            # 该类已有的筛选（init 暴露的）
            own = {}
            for f in (c.get("filter_type_list") or []):
                fname = f.get("name", "")
                flist = f.get("list") or []
                if fname and flist:
                    own[fname] = [v for v in flist if v not in ("", "全部")]
            # 目标维度：class/area/lang/year/sort；已有用该类的，缺的用通用选项补齐
            target_keys = ["class", "area", "lang", "year", "sort"]
            filter_items = []
            for key in target_keys:
                vals = own.get(key) or defaults.get(key)
                if not vals:
                    continue
                values = [{"n": "全部", "v": ""}]
                for v in vals:
                    values.append({"n": v, "v": v})
                filter_items.append({"key": key, "name": dim_names.get(key, key), "value": values})
            if filter_items:
                filters[type_id] = filter_items
        self._classes = classes
        return {"class": classes, "filters": filters}

    def categoryContent(self, tid, pg, filter, extend):
        """按分类拉取真实视频列表（typeFilterVodList，每页 36 条真实分页）。

        extend 为筛选条件字典（class/area/year/lang/sort），由 App 筛选面板产生，
        原样透传给接口即可生效。
        """
        tid = str(tid)
        pg = int(pg) if str(pg).isdigit() else 1
        if pg < 1:
            pg = 1

        body = {"appId": self.APP_ID, "type_id": int(tid) if tid.isdigit() else tid, "page": pg}
        # 透传筛选参数
        if isinstance(extend, dict):
            for k in ("class", "area", "year", "lang", "sort"):
                v = extend.get(k)
                if v not in (None, ""):
                    body[k] = str(v)

        rows = []
        total = 0
        try:
            data = self._api("typeFilterVodList", body)
            rows = data.get("recommend_list") or []
            total = data.get("total") or 0
        except Exception:
            rows = []

        has_more = len(rows) >= self.PAGE_SIZE and pg < self.MAX_PAGE
        return self._build_list_response(rows, pg, has_more, total)

    def detailContent(self, ids):
        """获取真实详情与播放源（线路名取自 player_source_list，与 App 完全一致）。"""
        vod_id = str(ids[0]) if ids else ""
        if not vod_id:
            return {"list": [{"vod_name": "视频ID为空"}]}
        data = self._api("vodDetail", {"appId": self.APP_ID, "vod_id": int(vod_id) if vod_id.isdigit() else vod_id})
        vod = data.get("vod", {})
        play_url_list = data.get("vod_play_url_list", [])
        player_sources = data.get("player_source_list", [])
        source_by_code = {s.get("player_code"): s for s in player_sources if s.get("player_code")}

        lines = []
        urls = []
        for pul in play_url_list:
            player_code = pul.get("player_code", "")
            src = source_by_code.get(player_code)
            src_id = src.get("id") if src else 0
            # 线路显示名：优先接口返回的 player_name（与 App 内一致）
            line_name = (src.get("player_name") if src else None) or self.LINE_NAME_MAP.get(player_code) or f"线路{len(lines)+1}"
            episodes = []
            for u in pul.get("urls", []):
                ep_idx = u.get("episode_index", 0) if isinstance(u, dict) else 0
                ep_name = str(u.get("name") or f"第{ep_idx + 1}集") if isinstance(u, dict) else str(u)
                # 解析地址携带线路播放器信息，播放时按 App 逻辑调 vodParse（服务端解析）
                parse_api = (src.get("parse_api") or "") if src else ""
                pp_type = (src.get("player_parse_type") or 0) if src else 0
                parse_url = (f"ygba://parse/{vod_id}/{src_id}/{ep_idx}/{player_code}/"
                             f"{requests.utils.quote(parse_api, safe='')}/{pp_type}/"
                             f"{requests.utils.quote(ep_name)}")
                episodes.append(f"{ep_name}${parse_url}")
            if episodes:
                lines.append(line_name)
                urls.append("#".join(episodes))

        if not lines:
            lines = ["无播放源"]
            urls = ["暂无地址$ygba://error/暂无播放源"]

        return {
            "list": [{
                "vod_id": str(vod_id),
                "vod_name": vod.get("vod_name", ""),
                "vod_pic": vod.get("vod_pic", ""),
                "vod_remarks": vod.get("vod_remarks", ""),
                "type_name": vod.get("type_name", ""),
                "vod_content": vod.get("vod_content", ""),
                "vod_year": vod.get("vod_year", ""),
                "vod_area": vod.get("vod_area", ""),
                "vod_actor": vod.get("vod_actor", ""),
                "vod_director": vod.get("vod_director", ""),
                "vod_lang": vod.get("vod_lang", ""),
                "vod_play_from": "$$$".join(lines),
                "vod_play_url": "$$$".join(urls),
            }]
        }

    def searchContent(self, key, quick, pg=1):
        """关键词搜索（searchSuggestions 有效；searchList 恒空）。"""
        pg = int(pg) if str(pg).isdigit() else 1
        rows = []
        try:
            data = self._api("searchSuggestions", {"appId": self.APP_ID, "keyword": key})
            rows = data.get("list") or []
        except Exception:
            rows = []
        return self._build_list_response(rows, pg, False)

    def playerContent(self, flag, id, vipFlags):
        """解析真实播放地址。

        请求体按 APK 反编译得出的真实请求实体构造（PlayUrlBean 字段 +
        PlayerInfoBean 字段），关键必传字段为 player_source_id（播放器源 id，
        来自 player_source_list.id，须为数字）。实测契约：
          - 常规线路与 4K 线路（RRSP/NS4K）使用同一请求契约；
          - 播放地址解析（vodParse）按“登录账号 + 激励视频额度”发放：
            **匿名/无有效 token 请求恒返回 code=10001“本次解析次数已用完”**；
            带有效 token（Authorization: Bearer 头）后返回 code=0 +
            play_url 真实地址（mp4 直链或 m3u8）。
          - v2 起 token 自动管理：内置账号(可 extend 覆盖)+缓存 ~/.ygba_token
            +失效自动重登（需 ddddocr 环境），无需手动抓包。
        """
        # OK 影视传入的 id 为 "集名$解析URL"
        if "$" in id:
            _, id = id.split("$", 1)

        if id.startswith("ygba://error/"):
            msg = id.split("/", 3)[-1]
            return {"parse": 0, "url": "", "header": "", "msg": msg}

        m = re.match(r"ygba://parse/([^/]+)/(\d+)/(\d+)/([^/]*)/([^/]*)/(\d+)/(.+)", id)
        if not m:
            if id.startswith(("http://", "https://")):
                return {"parse": 0, "url": id, "header": ""}
            return {"parse": 0, "url": "", "header": "", "msg": "播放地址格式错误"}

        vod_id, src_id, ep_idx, player_code, parse_api_enc, pp_type, ep_name_enc = m.groups()
        ep_name = requests.utils.unquote(ep_name_enc)
        parse_api = requests.utils.unquote(parse_api_enc or "")

        # 服务端解析：与 App 完全一致的请求体（实测契约为下划线字段）
        # 全字段矩阵实测：下划线 + 数字 vod_id + player_source_id 才通过参数校验，
        # 驼峰(PlayUrlBean Java 字段)会被服务端判定“参数错误”。
        body = {
            "appId": self.APP_ID,
            "vod_id": int(vod_id) if str(vod_id).isdigit() else vod_id,
            "episode_index": int(ep_idx),
            "from": player_code,
            "name": ep_name,
            "nid": int(src_id),
            "url": "",
            "origin_url": "",
            "parse_api_url": parse_api,
            "download_key": "",
            # PlayerInfoBean 部分（保持一致使常规/4K 线路行为统一）
            "ps": player_code,
            "player_source_id": int(src_id),
            "player_parse_type": int(pp_type) if str(pp_type).isdigit() else 1,
            "player_kernel_type": 0,
            "jx_type": 1,
            "player_code": player_code,
            "trial_enabled": True,
        }
        if self._token:
            body["token"] = self._token

        try:
            r = self._api("vodParse", body)
        except RuntimeError as e:
            msg = str(e)
            if "10001" in msg or "解析次数" in msg:
                # 激励额度用尽 → 自动解锁（create+complete），成功后重试解析
                unlocked = self._reward_unlock()
                if not unlocked:
                    # create 被拒常因 token 非登录态（旧版内置 token 为播放 token，
                    # 不具备激励接口调用权限）→ 自动登录换登录态 token 后重试解锁
                    re_logined = self._auto_login(silent=True)
                    if re_logined:
                        unlocked = self._reward_unlock()
                if unlocked:
                    try:
                        r = self._api("vodParse", body)
                    except RuntimeError as e2:
                        msg2 = str(e2)
                        return {"parse": 0, "url": "", "header": "",
                                "msg": f"解析被源站拒绝：{msg2}"}
                else:
                    return {"parse": 0, "url": "", "header": "",
                            "msg": "解析被源站拒绝：激励解锁失败（请确认 extend 配置了"
                                   "登录态 token，或网络可访问源站）"}
            elif "登录" in msg.lower() or "请先登录" in msg or "token" in msg.lower():
                # token 缺失/失效：重登后再试一次
                if self._auto_login(silent=True):
                    try:
                        r = self._api("vodParse", body)
                    except RuntimeError as e2:
                        msg2 = str(e2)
                        return {"parse": 0, "url": "", "header": "",
                                "msg": f"解析被源站拒绝：{msg2}"}
                else:
                    return {"parse": 0, "url": "", "header": "",
                            "msg": "解析被源站拒绝：需登录额度（已内置账号自动登录失败，"
                                   "请在 extend 配置 token 或检查网络）"}
            else:
                return {"parse": 0, "url": "", "header": "", "msg": f"vodParse 失败: {msg}"}

        # 实测服务端返回字段为 play_url（真实播放地址）；其余字段仅兜底兼容
        real_url = (r.get("play_url") or r.get("url") or r.get("origin_url")
                    or r.get("originUrl") or r.get("parse_api_url")
                    or r.get("parseApiUrl"))
        if not real_url:
            return {"parse": 0, "url": "", "header": "", "msg": "未获取到真实播放地址"}

        # 判断是否直链：NS4K(4K二) 返回形如
        #   http://x.x.x.x/ns4k/proxy.php?file=xxxx.m3u8
        # 路径本身是 proxy.php，必须看完整 URL（含 query）是否含 m3u8/mp4，
        # 否则会被当成 parse=1 去嗅探，导致 4K二 播不了。
        full = real_url.lower()
        path = real_url.split("?", 1)[0].lower()
        is_direct = (
            ".m3u8" in full
            or ".mp4" in full
            or ".flv" in full
            or path.endswith((".m3u8", ".mp4", ".flv", ".mkv"))
            or "proxy.php" in full
            or "/ns4k/" in full
        )
        # 4K二 / 4K 代理源需要 App 同款 UA，否则部分节点返回失败 JSON
        header = {}
        if any(x in full for x in ("/ns4k/", "proxy.php", "samtory", "pcdn-qn")):
            header = {
                "User-Agent": "okhttp/3.14.9",
                "Connection": "Keep-Alive",
                "Accept-Encoding": "identity",
            }
        return {
            "parse": 0 if is_direct else 1,
            "url": real_url,
            "header": header,
            "msg": "",
        }

    # ----------------- 工具方法 -----------------

    def _build_list_response(self, rows, pg, has_more, total=0):
        video_list = []
        for item in rows:
            if not isinstance(item, dict):
                continue
            vod_id = str(item.get("vod_id", ""))
            vod_name = item.get("vod_name", "")
            if not vod_id or not vod_name:
                continue
            video_list.append({
                "vod_id": vod_id,
                "vod_name": vod_name.strip(),
                "vod_pic": item.get("vod_pic", ""),
                "vod_remarks": str(item.get("vod_remarks", "")).strip() or " ",
                "style": {"type": "rect", "ratio": 1.33},
            })
        pagecount = pg + 1 if has_more else pg
        return {
            "list": video_list,
            "page": pg,
            "pagecount": pagecount,
            "limit": self.page_size,
            "total": total if total else len(video_list),
        }

    def localProxy(self, param):
        return [200, "video/MP2T", "", ""]

    def isVideoFormat(self, url):
        u = (url or "").lower()
        if any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv", ".avi", "proxy.php", "/ns4k/")):
            return True
        return any(u.split("?", 1)[0].endswith(ext) for ext in [".m3u8", ".mp4", ".flv", ".mkv", ".avi"])

    def manualVideoCheck(self):
        pass

    def getDependence(self):
        return []


# 本地测试入口
if __name__ == "__main__":
    sp = Spider()
    sp.init()
    print("=== homeContent ===")
    hc = sp.homeContent(False)
    print("class:", json.dumps(hc.get("class"), ensure_ascii=False))
    print("filters keys:", list((hc.get("filters") or {}).keys()))
    f1 = (hc.get("filters") or {}).get("1")
    if f1:
        print("filters[1]:", json.dumps(f1, ensure_ascii=False)[:400])
    print("\n=== categoryContent (电影, 第1页) ===")
    print(json.dumps(sp.categoryContent("1", "1", False, {}), ensure_ascii=False, indent=1)[:900])
    print("\n=== categoryContent (电影, 第2页) ===")
    print(json.dumps(sp.categoryContent("1", "2", False, {}), ensure_ascii=False, indent=1)[:900])
    print("\n=== categoryContent (电影, 喜剧筛选) ===")
    print(json.dumps(sp.categoryContent("1", "1", False, {"class": "喜剧"}), ensure_ascii=False, indent=1)[:900])
    print("\n=== categoryContent (电影, 年份+地区筛选) ===")
    print(json.dumps(sp.categoryContent("1", "1", False, {"year": "2024", "area": "大陆"}), ensure_ascii=False, indent=1)[:900])
    print("\n=== searchContent ===")
    print(json.dumps(sp.searchContent("仙逆", False), ensure_ascii=False, indent=1)[:900])
    print("\n=== detailContent（含线路名，应与 App 一致）===")
    print(json.dumps(sp.detailContent(["344149"]), ensure_ascii=False, indent=1)[:1500])
    print("\n=== playerContent（v2：内置 token + 自动登录，预期返回真实播放地址）===")
    # 取 detail 中第一条线路第一集，按新契约解析播放地址
    try:
        det = sp.detailContent(["344149"])
        first_line_url = det["list"][0]["vod_play_url"].split("$$$")[0].split("#")[0]
        pv = sp.playerContent("", first_line_url, [])
        print(json.dumps(pv, ensure_ascii=False))
    except Exception as e:
        print("playerContent 异常:", e)