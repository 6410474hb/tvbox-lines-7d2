
import json
import random
import re
import sys
import time
import html as _html
from base64 import b64decode, b64encode
from urllib.parse import quote

from requests import Session

sys.path.append('..')
from base.spider import Spider


class Spider(Spider):

    host = "https://noodlemagazine.com"
    nm = "https://nmcorp.video"
    img = "https://cdn2.pvvstream.pro"
    # 免盾镜像站: 主站有 Cloudflare 盾, 这个同源站不吃盾, 列表/搜索/详情/取流全走它
    tv = "https://noodlemagazine.tv"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    }

    play_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Origin": "https://nmcorp.video",
    }

    categories = [
        {"type_name": "推荐", "type_id": "home"},
        {"type_name": "今日", "type_id": "day"},
        {"type_name": "本周", "type_id": "week"},
        {"type_name": "本月", "type_id": "month"},
        {"type_name": "日本", "type_id": "tag:japanese"},
        {"type_name": "JAV", "type_id": "tag:jav"},
        {"type_name": "无码", "type_id": "tag:uncensored"},
        {"type_name": "有码", "type_id": "tag:censored"},
        {"type_name": "中文", "type_id": "tag:chinese"},
        {"type_name": "韩国", "type_id": "tag:korean"},
        {"type_name": "亚洲", "type_id": "tag:asian"},
        {"type_name": "印度", "type_id": "tag:indian"},
        {"type_name": "泰国", "type_id": "tag:thai"},
        {"type_name": "素人自拍", "type_id": "tag:amateur"},
        {"type_name": "巨乳", "type_id": "tag:big-tits"},
        {"type_name": "大屁股", "type_id": "tag:big-ass"},
        {"type_name": "熟女", "type_id": "tag:mature"},
        {"type_name": "人妻", "type_id": "tag:wife"},
        {"type_name": "学生", "type_id": "tag:teen"},
        {"type_name": "口交", "type_id": "tag:blowjob"},
        {"type_name": "肛交", "type_id": "tag:anal"},
        {"type_name": "内射", "type_id": "tag:creampie"},
        {"type_name": "女同", "type_id": "tag:lesbian"},
        {"type_name": "群交", "type_id": "tag:gangbang"},
        {"type_name": "3P", "type_id": "tag:threesome"},
        {"type_name": "调教", "type_id": "tag:bdsm"},
        {"type_name": "捆绑", "type_id": "tag:bondage"},
        {"type_name": "丝袜", "type_id": "tag:stockings"},
        {"type_name": "内衣", "type_id": "tag:lingerie"},
        {"type_name": "按摩", "type_id": "tag:massage"},
        {"type_name": "护士", "type_id": "tag:nurse"},
        {"type_name": "教师", "type_id": "tag:teacher"},
        {"type_name": "办公室", "type_id": "tag:office"},
        {"type_name": "泳装", "type_id": "tag:swimsuit"},
        {"type_name": "户外", "type_id": "tag:outdoor"},
        {"type_name": "公共", "type_id": "tag:public"},
        {"type_name": "健身", "type_id": "tag:gym"},
        {"type_name": "乱伦", "type_id": "tag:incest"},
        {"type_name": "潮吹", "type_id": "tag:squirt"},
        {"type_name": "Cosplay", "type_id": "tag:cosplay"},
        {"type_name": "恋物", "type_id": "tag:fetish"},
        {"type_name": "高清", "type_id": "hd"},
        {"type_name": "长片", "type_id": "long"},
        {"type_name": "短片", "type_id": "short"},
        {"type_name": "频道", "type_id": "owners"},
    ]

    # 免盾口滚雪球的种子(都是真实存在的 vid)
    seeds = [
        "-152022671_456244783", "-178157222_456239081", "-118334847_456239254",
        "-197424995_456239151", "-196964049_456239057", "-218868185_456239028",
        "-208884157_456239032", "-202231775_456243094",
    ]

    per = 24

    def getName(self):
        return "NoodleMagazine"

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    def init(self, extend=""):
        self.session = Session()
        self.session.headers.update(self.headers)
        self.proxies = {}
        self._csrf = ""
        self._site_dead_at = 0
        self._tv_dead_at = 0
        self._pool = []
        self._view = {}
        self._rel_cache = {}
        self._cookie = ""

        ext = str(extend or "").strip()
        if ext:
            self._parse_ext(ext)
        if self.proxies:
            self.session.proxies.update(self.proxies)
        if self._cookie:
            self.session.headers.update({"Cookie": self._cookie})

        try:
            self._load_pool()
        except Exception:
            self._pool = []

    # ==================== 配置 / 基础 ====================

    def _parse_ext(self, ext):
        try:
            cfg = json.loads(ext)
            if isinstance(cfg, dict):
                if cfg.get("cookie"):
                    self._cookie = str(cfg.get("cookie"))
                for k in ("http", "https"):
                    if cfg.get(k):
                        self.proxies[k] = str(cfg[k])
                        self.proxies["http"] = self.proxies.get("http") or str(cfg[k])
                        self.proxies["https"] = self.proxies.get("https") or str(cfg[k])
                return
        except Exception:
            pass
        m = re.search(r'https?://[^\s"\',}]+', ext)
        if m:
            p = m.group(0).rstrip("/")
            hostpart = p.split("//", 1)[-1]
            if (":" in hostpart
                    and not re.search(r'\.(py|json|js|txt|m3u8?|html?)$', hostpart, re.I)
                    and "noodlemagazine" not in p and "pvvstream" not in p and "nmcorp" not in p):
                self.proxies = {"http": p, "https": p}
        m = re.search(r'([A-Za-z0-9_\-]+=[^;\s]+(?:;\s*[A-Za-z0-9_\-]+=[^;\s]+)*)', ext)
        if m and ":" not in m.group(1).split("=")[0]:
            self._cookie = m.group(1)

    def _ua(self):
        return self.play_headers["User-Agent"]

    @staticmethod
    def _blocked(txt):
        head = txt[:4000]
        return ("Just a moment" in head
                or "Attention Required" in head
                or "cf-error-details" in head
                or "Enable JavaScript and cookies to continue" in head)

    def _get(self, url, referer=None, data=None, tries=2, timeout=15):
        """取文本; 被盾 / 失败返回 ''。"""
        h = {}
        if referer:
            h["Referer"] = referer
        for i in range(max(1, tries)):
            try:
                if data is None:
                    r = self.session.get(url, headers=h, timeout=timeout)
                else:
                    r = self.session.post(url, data=data, headers=h, timeout=timeout)
                if r.status_code == 200:
                    txt = r.content.decode("utf-8", "ignore")
                    if txt and not self._blocked(txt):
                        return txt
            except Exception:
                pass
        return ""

    def _get_json(self, url, referer=None):
        txt = self._get(url, referer=referer, tries=2)
        if not txt:
            return {}
        try:
            return json.loads(txt)
        except Exception:
            return {}

    # ==================== 封面 / 内容池 ====================

    def _pic(self, vid):
        try:
            a, b = str(vid).split("_", 1)
            return "%s/videos/%s/%s/preview_320.jpg" % (self.img, a, b)
        except Exception:
            return ""

    def _load_pool(self):
        self._pool = []
        seen = set()
        for line in POOL_DATA.strip().split("\n"):
            if not line:
                continue
            p = line.split("|", 4)
            if len(p) < 5:
                continue
            vid, views, dur, hd, title = p
            if vid in seen:
                continue
            seen.add(vid)
            try:
                vw = int(views)
            except Exception:
                vw = 0
            try:
                ds = int(dur)
            except Exception:
                ds = 0
            self._pool.append({
                "vod_id": vid,
                "vod_name": _html.unescape(title).strip(),
                "vod_pic": self._pic(vid),
                "views": vw,
                "dur": ds,
                "hd": hd == "1",
                "vod_remarks": self._remark(hd == "1", ds, vw),
            })

    def _remark(self, hd, dur, views):
        if not views and isinstance(dur, str):
            return dur
        parts = []
        if hd:
            parts.append("HD")
        if dur:
            if isinstance(dur, str):
                parts.append(dur)
            else:
                parts.append("%d:%02d:%02d" % (dur // 3600, (dur % 3600) // 60, dur % 60))
        if views:
            if views >= 1000000:
                parts.append("%.2fM次观看" % (views / 1000000.0))
            elif views >= 1000:
                parts.append("%.1fK次观看" % (views / 1000.0))
            else:
                parts.append("%d次观看" % views)
        return " ".join(parts)

    def _pool_items(self, tid):
        """内容池按栏目出片。"""
        tid = str(tid or "home")
        if tid in self._view:
            return self._view[tid]
        data = self._pool
        if tid.startswith("own:"):
            own = tid[4:]
            data = [x for x in data if x["vod_id"].startswith(own + "_")]
            data = sorted(data, key=lambda x: -x["views"])
        elif tid.startswith("tag:"):
            kw = tid[4:].replace("+", " ").strip().lower()
            words = set(w for w in re.split(r'\s+', kw) if w)
            for cn, en in self.CN_MAP.items():
                if cn in kw:
                    words |= set(w for w in str(en).split() if len(w) > 2)
            if words:
                data = [x for x in data if any(w in x["vod_name"].lower() for w in words)]
            data = sorted(data, key=lambda x: -x["views"])
        elif tid == "new":
            data = list(data)
        elif tid == "hd":
            data = sorted([x for x in data if x["hd"]], key=lambda x: -x["views"])
        elif tid == "long":
            data = sorted([x for x in data if x["dur"] >= 2400], key=lambda x: -x["dur"])
        elif tid == "short":
            data = sorted([x for x in data if 0 < x["dur"] <= 900], key=lambda x: -x["views"])
        elif tid in ("now", "week", "day", "month", "explore", "random"):
            data = list(data)
            random.Random(hash(tid) & 0xffff).shuffle(data)
        else:  # home / trending
            data = sorted(data, key=lambda x: -x["views"])
        self._view[tid] = data
        return data

    def _pool_page(self, tid, page):
        data = self._pool_items(tid)
        start = (page - 1) * self.per
        return [self._slim(x) for x in data[start:start + self.per]]

    @staticmethod
    def _slim(x):
        return {
            "vod_id": x["vod_id"],
            "vod_name": x["vod_name"],
            "vod_pic": x["vod_pic"],
            "vod_remarks": x["vod_remarks"],
        }

    def _owners(self):
        """把片库按来源频道聚合, 做成 folder 列表。"""
        cnt = {}
        first = {}
        for x in self._pool:
            own = x["vod_id"].split("_")[0]
            cnt[own] = cnt.get(own, 0) + 1
            if own not in first:
                first[own] = x
        out = []
        for own, n in sorted(cnt.items(), key=lambda kv: -kv[1])[:80]:
            if n < 3:
                continue
            out.append({
                "vod_id": "own:" + own,
                "vod_name": "%s 频道" % own,
                "vod_pic": first[own]["vod_pic"],
                "vod_tag": "folder",
                "vod_remarks": "%d 部" % n,
                "style": {"ratio": 1.33, "type": "rect"},
            })
        return out

    def _related(self, vid, cap=120):
        """免盾相关口: 用真实 vid 换 24 条完整条目, 用来扩充内容池 / 做相关推荐。"""
        vid = str(vid or "").strip()
        if not vid:
            return []
        if vid in self._rel_cache:
            return self._rel_cache[vid]
        data = self._get_json("%s/api/related/%s" % (self.nm, vid), referer=self.host + "/")
        out = []
        for it in (data.get("items") or []):
            if not isinstance(it, dict):
                continue
            v = str(it.get("video_id") or "").strip()
            if not v:
                continue
            own = it.get("image_base") or {}
            poc = self._pic(v)
            if isinstance(own, dict) and own.get("url"):
                poc = self.img + str(own["url"])
            out.append({
                "vod_id": v,
                "vod_name": _html.unescape(str(it.get("title") or v)).strip(),
                "vod_pic": poc,
                "views": int(it.get("views_our") or 0),
                "dur": int(it.get("duration") or 0),
                "hd": bool(it.get("is_hd")),
                "vod_remarks": self._remark(bool(it.get("is_hd")),
                                            str(it.get("format_duration") or ""),
                                            int(it.get("views_our") or 0)),
            })
        self._rel_cache[vid] = out[:cap]
        return self._rel_cache[vid]

    def _pool_grow(self, rounds=1):
        """运行期继续滚雪球, 扩充内容池。"""
        have = set(x["vod_id"] for x in self._pool)
        frontier = list(self.seeds)
        for _ in range(max(1, rounds)):
            nxt = []
            for seed in frontier[:12]:
                for x in self._related(seed):
                    if x["vod_id"] in have:
                        continue
                    have.add(x["vod_id"])
                    self._pool.append(x)
                    nxt.append(x["vod_id"])
            if not nxt:
                break
            frontier = nxt
        return len(self._pool)

    # ==================== 主站 ====================

    @staticmethod
    def _list_url(tid, page=1):
        tid = str(tid or "home")
        if tid.startswith("tag:"):
            return "%s/video/%s" % (Spider.host, quote(tid[4:].replace("+", " "), safe=""))
        if tid in ("recent", "day", "week", "month", "explore"):
            return "%s/new-video?range=%s" % (Spider.host, tid)
        if tid == "new":
            return Spider.host + "/new-video?range=recent"
        if tid == "trending":
            return Spider.host + "/popular/trending"
        if tid == "now":
            return Spider.host + "/now"
        if tid == "hd":
            return Spider.host + "/new-video?range=month&hd=1"
        if tid == "long":
            return Spider.host + "/new-video?range=month&len=long"
        if tid == "short":
            return Spider.host + "/new-video?range=month&len=short"
        return Spider.host + "/new-video"

    def _site_alive(self):
        """主站探测: 一旦被盾就歇 10 分钟再试, 免得每个栏目都干等。"""
        return not (self._site_dead_at and time.time() - self._site_dead_at < 600)

    def _site_list(self, url, page):
        """主站取列表。第 1 页 GET, 之后 POST 同一地址带 p=页码-1 + csrf。"""
        if not self._site_alive():
            return ""
        if page <= 1:
            txt = self._get(url, referer=self.host + "/", tries=1, timeout=8)
            if txt:
                self._site_dead_at = 0
                m = re.search(r'name="csrfmiddlewaretoken"\s+value="([^"]+)"', txt)
                if m:
                    self._csrf = m.group(1)
            else:
                self._site_dead_at = time.time()
            return txt
        if not self._csrf:
            txt = self._get(url, referer=self.host + "/", tries=1, timeout=8)
            m = re.search(r'name="csrfmiddlewaretoken"\s+value="([^"]+)"', txt or "")
            if m:
                self._csrf = m.group(1)
        if not self._csrf:
            return ""
        return self._get(url, referer=url,
                         data={"p": str(page - 1), "csrfmiddlewaretoken": self._csrf})

    def _parse_site(self, txt):
        """主站列表片段 -> 条目。"""
        out = []
        seen = set()
        if not txt:
            return out
        for href, body in re.findall(
                r'<div class="item"[^>]*>\s*<a[^>]*href="(/watch/[^"?]+)[^"]*"[^>]*>(.*?)</a>',
                txt, re.S):
            vid = href.split("/watch/")[-1].strip("/")
            if not vid or vid in seen:
                continue
            seen.add(vid)
            pic = ""
            m = re.search(r'(?:data-src|data-original|src)="(https?://[^"]+?\.(?:jpe?g|png|webp))"', body, re.I)
            if m:
                pic = re.sub(r'preview_\d+\.jpg', 'preview_800.jpg', m.group(1))
            if not pic:
                pic = self._pic(vid)
            title = ""
            m = re.search(r'<div class="title">\s*(.*?)\s*</div>', body, re.S)
            if m:
                title = _html.unescape(re.sub(r'<[^>]+>', '', m.group(1))).strip()
            if not title:
                m = re.search(r'alt="([^"]*)"', body)
                title = _html.unescape(m.group(1)).strip() if m else vid
            dur = ""
            m = re.search(r'class="m_time"[^>]*>.*?([0-9]{1,3}:[0-9]{2}(?::[0-9]{2})?)', body, re.S)
            if m:
                dur = m.group(1)
            views = ""
            m = re.search(r'class="m_views"[^>]*>.*?([0-9][0-9.,]*\s*[KMB]?)', body, re.S)
            if m:
                views = m.group(1).replace(",", "").replace(" ", "")
            hd = bool(re.search(r'class="hd_mark"[^>]*>\s*HD', body, re.I))
            remark = []
            if hd:
                remark.append("HD")
            if dur:
                remark.append(dur)
            if views:
                remark.append(views + "次观看")
            out.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": " ".join(remark),
                "style": {"ratio": 1.33, "type": "rect"},
            })
        return out

    # ==================== 免盾取流 ====================

    def _playlist(self, vid):
        """去免盾域拿 720/480/360/240 四档真地址。返回 [(清晰度, url)] 与封面。"""
        vid = str(vid or "").strip()
        if not vid:
            return [], ""
        page = self._get("%s/player/%s" % (self.nm, vid), referer=self.host + "/", tries=2)
        if not page:
            return [], ""
        m = re.search(r'window\.playlistUrl\s*=\s*"([^"]+)"', page)
        if not m:
            return [], ""
        purl = m.group(1)
        if purl.startswith("/"):
            purl = self.nm + purl
        else:
            purl = _html.unescape(purl)
        data = self._get_json(purl, referer="%s/player/%s" % (self.nm, vid))
        srcs, cover = [], ""
        if isinstance(data, dict):
            cover = str(data.get("image") or "")
            for s in (data.get("sources") or []):
                if not isinstance(s, dict):
                    continue
                f = _html.unescape(str(s.get("file") or "")).strip()
                if not f.startswith("http"):
                    continue
                try:
                    label = int(str(s.get("label") or "0"))
                except Exception:
                    label = 0
                srcs.append((label, f))
        srcs.sort(key=lambda x: -x[0])
        return srcs, cover

    # ==================== 免盾镜像通道 (noodlemagazine.tv) ====================
    # 主站的 HTML 路径全在盾后面(一律 403), 但同源镜像站 tv 不吃盾。
    # 而且它每页都内嵌一份服务端渲染的 JSON(标题/封面/时长/播放量/标签全在),
    # 不用抠 HTML 选择器, 解析最稳。列表 / 搜索 / 详情全走它。
    # 取流: 详情页给出播放器地址, 那页里直接有 PLAYER_CONFIG, 里面就是真 m3u8。

    # 中文关键词映射(站内是英文/日文库, 中文搜过去要翻一下)
    CN_MAP = {
        "日本": "japanese", "日本人": "japanese", "无码": "uncensored", "有码": "censored",
        "中文": "chinese", "韩国": "korean", "亚洲": "asian", "泰国": "thai", "印度": "indian",
        "自拍": "amateur", "业余": "amateur", "素人": "amateur", "女优": "jav", "番号": "jav",
        "口交": "blowjob", "口活": "blowjob", "大奶": "big tits", "巨乳": "big tits",
        "爆乳": "big tits", "美乳": "big tits", "胸部": "tits", "奶子": "tits",
        "熟女": "mature", "少妇": "mature", "人妻": "wife", "妻子": "wife",
        "乱伦": "incest", "姐妹": "sister", "姐姐": "sister", "父女": "dad daughter",
        "兄妹": "brother sister", "继母": "stepmom", "继父": "stepdad",
        "学生": "teen", "少女": "teen", "校园": "school", "校服": "school uniform",
        "教师": "teacher", "老师": "teacher", "护士": "nurse", "空姐": "stewardess",
        "秘书": "secretary", "女仆": "maid", "制服": "uniform", "丝袜": "stockings",
        "内衣": "lingerie", "内射": "creampie", "中出": "creampie", "口爆": "cumshot",
        "颜射": "facial", "射精": "cumshot", "肛交": "anal", "走后门": "anal",
        "双飞": "threesome", "3p": "threesome", "群交": "gangbang", "强暴": "rape",
        "强奸": "rape", "调教": "bdsm", "捆绑": "bondage", "紧缚": "bondage",
        "按摩": "massage", "偷拍": "hidden cam", "偷窥": "voyeur", "户外": "outdoor",
        "野战": "public", "车震": "car", "办公室": "office", "酒店": "hotel",
        "浴室": "bathroom", "厨房": "kitchen", "教室": "classroom", "沙滩": "beach",
        "温泉": "onsen", "和服": "kimono", "旗袍": "qipao", "校花": "school girl",
        "黑人": "black", "欧美": "european", "俄罗斯": "russian", "拉丁": "latina",
        "潮吹": "squirt", "喷水": "squirt", "孕妇": "pregnant", "大屁股": "big ass",
        "美腿": "legs", "足交": "footjob", "恋足": "feet", "接吻": "kissing",
        "舔阴": "licking pussy", "主妇": "housewife", "荡妇": "slut",
        "巨根": "big cock", "长片": "full movie", "合集": "compilation",
        "女友": "girlfriend", "邻居": "neighbor", "同事": "colleague",
        "医生": "doctor", "警察": "police", "司机": "driver", "家庭": "family",
        "泳装": "swimsuit", "健身": "gym", "瑜伽": "yoga", "偶像": "idol",
    }

    def _tv_alive(self):
        return not (self._tv_dead_at and time.time() - self._tv_dead_at < 300)

    def _tv_props(self, url):
        """取页面内嵌的 JSON props; 不通返回 {}。"""
        if not self._tv_alive():
            return {}
        txt = ""
        try:
            r = self.session.get(url, headers={"Referer": self.tv + "/"}, timeout=15)
            if r.status_code == 200:
                txt = r.content.decode("utf-8", "ignore")
            elif r.status_code in (403, 429, 503):
                # 被盾 / 被限流才算不通; 404 只是这个路径没有, 不能一棒子打死
                self._tv_dead_at = time.time()
        except Exception:
            self._tv_err = getattr(self, "_tv_err", 0) + 1
            if self._tv_err >= 3:
                self._tv_dead_at = time.time()
        if not txt or self._blocked(txt):
            return {}
        self._tv_err = 0
        m = re.search(r'<script data-page="app" type="application/json">(.*?)</script>', txt, re.S)
        if not m:
            return {}
        try:
            data = json.loads(m.group(1))
        except Exception:
            return {}
        return (data or {}).get("props") or {}

    def _tv_items(self, props):
        """props.videos -> 壳条目。"""
        out = []
        seen = set()
        for v in (props.get("videos") or []):
            if not isinstance(v, dict):
                continue
            slug = str(v.get("slug") or "").strip()
            if not slug or slug in seen:
                continue
            seen.add(slug)
            thumb = str(v.get("thumb") or "").strip().replace("http://", "https://")
            out.append({
                "vod_id": "tv|" + slug,
                "vod_name": _html.unescape(str(v.get("title") or slug)).strip(),
                "vod_pic": self.getProxy(thumb, "img"),
                "vod_remarks": self._remark(bool(v.get("is_hd")),
                                            str(v.get("duration") or ""),
                                            v.get("views") or 0),
            })
        return out

    def _tv_url(self, tid="", page=1, key=""):
        """栏目 / 搜索词 -> 镜像站地址。"""
        params = []
        if key:
            path = "/video/" + quote(str(key).replace("+", " "), safe="")
        else:
            tid = str(tid or "home")
            if tid.startswith("tag:"):
                path = "/video/" + quote(tid[4:].replace("+", " "), safe="")
            elif tid in ("day", "week", "month"):
                path = "/"
                params.append("range=" + tid)
            else:
                path = "/"
        if page and page > 1:
            params.append("page=%d" % page)
        return self.tv + path + ("?" + "&".join(params) if params else "")

    def _tv_list(self, tid, page=1):
        return self._tv_items(self._tv_props(self._tv_url(tid, page)))

    def _tv_search(self, key, page=1):
        return self._tv_items(self._tv_props(self._tv_url("", page, key=key)))

    def _search_words(self, q):
        """关键词候选: 中文先翻成站内能认的英文标签, 最后再退原串。"""
        q = str(q or "").strip()
        if not q:
            return []
        cand = []
        low = q.lower()
        if re.search(r'[\u4e00-\u9fff]', q):
            if low in self.CN_MAP:
                cand.append(self.CN_MAP[low])
            else:
                for cn, en in self.CN_MAP.items():
                    if cn in low:
                        cand.append(en)
            cand.extend(re.findall(r'[A-Za-z0-9][A-Za-z0-9 \-]{1,20}', q))
        cand.append(q)
        out, seen = [], set()
        for w in cand:
            w = str(w or "").strip()
            if w and w.lower() not in seen:
                seen.add(w.lower())
                out.append(w)
        return out

    def _pool_search(self, q, page=None):
        """本地片库宽松匹配: 分词任一命中即可(旧的 all() 太严, 中文基本搜不出东西)。"""
        q = str(q or "").strip().lower()
        if not q:
            return []
        keys = set(w for w in re.split(r'[\s,，。、/|+]+', q) if w)
        for cn, en in self.CN_MAP.items():
            if cn in q:
                keys |= set(w for w in str(en).split() if len(w) > 2)
        if not keys:
            return []
        data = [x for x in self._pool if any(k in x["vod_name"].lower() for k in keys)]
        data = sorted(data, key=lambda x: -x["views"])
        if page is None:
            return data
        start = (page - 1) * self.per
        return [self._slim(x) for x in data[start:start + self.per]]

    def _tv_watch(self, slug):
        """详情页 -> (video dict, 相关条目)。"""
        slug = str(slug or "").strip()
        if not slug:
            return {}, []
        props = self._tv_props("%s/watch/%s" % (self.tv, slug))
        if not props:
            return {}, []
        v = props.get("video") or {}
        return (v if isinstance(v, dict) else {}), self._tv_items(props)

    def _tv_detail(self, slug):
        v, rel = self._tv_watch(slug)
        if not v:
            return None
        title = _html.unescape(str(v.get("title") or slug)).strip()
        thumb = str(v.get("thumb") or "").strip().replace("http://", "https://")
        embed = str(v.get("embed") or "").strip()
        desc = _html.unescape(str(v.get("description") or "")).strip()
        tags = [str(x.get("name") or "") for x in (v.get("tags") or []) if isinstance(x, dict)]
        cats = [str(x.get("name") or "") for x in (v.get("categories") or []) if isinstance(x, dict)]
        vid = "tv|" + slug
        lines = []
        if embed:
            lines.append("高清$%s|%s" % (vid, self.e64(embed)))
            lines.append("解析$tve|%s" % self.e64(embed))
        else:
            lines.append("播放$%s|" % vid)
        detail = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": self.getProxy(thumb, "img"),
            "vod_content": desc or " / ".join(cats),
            "vod_remarks": self._remark(bool(v.get("is_hd")),
                                       str(v.get("duration") or ""),
                                       v.get("views") or 0),
            "vod_year": str(v.get("published_at") or "")[:4],
            "vod_tag": " ".join(tags[:6]),
            "vod_play_from": "NoodleMagazine",
            "vod_play_url": "#".join(lines),
        }
        others = [x for x in rel if x.get("vod_id") != vid][:10]
        return {"list": [detail] + others}

    def _tv_embed(self, slug):
        """拿播放器地址(详情页里带的那个)。"""
        v, _ = self._tv_watch(slug)
        return str(v.get("embed") or "").strip()

    def _tv_stream(self, embed):
        """播放器页 -> (真 m3u8, 备用地址列表)。"""
        embed = str(embed or "").strip()
        if not embed.startswith("http"):
            return "", []
        page = self._get(embed, referer=self.tv + "/", tries=2, timeout=15)
        if not page:
            return "", []
        m = re.search(r'window\.PLAYER_CONFIG\s*=\s*(\{.*?\})\s*;', page, re.S)
        if not m:
            return "", []
        try:
            cfg = json.loads(m.group(1))
        except Exception:
            return "", []
        main = _html.unescape(str(cfg.get("m3u8") or "")).strip()
        alts = []
        for k in ("alternate720", "alternate", "mp4", "hls"):
            u = _html.unescape(str(cfg.get(k) or "")).strip()
            if u.startswith("http") and u != main:
                alts.append(u)
        return main, alts

    def _stream_ok(self, url, referer):
        """这条 CDN 挑客户端: 必须是浏览器标识, 而且不能带 HTML 导航头(带 text/html 那套会被当页面请求拒掉)。
        所以用干净会话, 只带 UA + Referer 探一次。"""
        clean = None
        try:
            clean = Session()
            clean.headers.clear()
            r = clean.get(url,
                          headers={"User-Agent": self.play_headers["User-Agent"],
                                   "Referer": referer or (self.tv + "/")},
                          timeout=12, stream=True)
            ok = r.status_code < 400
            r.close()
            return ok
        except Exception:
            return False
        finally:
            try:
                if clean is not None:
                    clean.close()
            except Exception:
                pass

    # ==================== 壳接口 ====================

    def homeContent(self, filter):
        result = {
            "class": [{"type_name": c["type_name"], "type_id": c["type_id"]} for c in self.categories],
            "filters": {},
            "list": [],
        }
        try:
            items = self._tv_list("home", 1)
            if not items:
                items = self._parse_site(self._site_list(self.host + "/new-video", 1))
            if not items:
                items = self._parse_site(self._site_list(self.host + "/popular/trending", 1))
            if not items:
                items = self._pool_page("home", 1)
            result["list"] = items
        except Exception:
            result["list"] = self._pool_page("home", 1)
        return result

    def homeVideoContent(self):
        try:
            items = self._tv_list("home", 1)
            if not items:
                items = self._parse_site(self._site_list(self.host + "/new-video", 1))
            if not items:
                items = self._pool_page("home", 1)
            return {"list": items}
        except Exception:
            return {"list": self._pool_page("home", 1)}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        tid = str(tid or "home")
        result = {"list": [], "page": page, "pagecount": page + 1,
                  "limit": self.per, "total": page * self.per}

        if tid == "owners":
            if page == 1:
                result["list"] = self._owners()
                result["total"] = len(result["list"])
                result["pagecount"] = 1
            return result

        if not tid.startswith("own:"):
            items = []
            if tid not in ("hd", "long", "short"):
                try:
                    items = self._tv_list(tid, page)
                except Exception:
                    items = []
            if not items:
                try:
                    url = self._list_url(tid, page)
                    items = self._parse_site(self._site_list(url, page))
                except Exception:
                    items = []
            if items:
                result["list"] = items
                result["total"] = (page - 1) * self.per + len(items)
                result["pagecount"] = page + 1 if len(items) >= 12 else page
                return result

        result["list"] = self._pool_page(tid, page)
        total = len(self._pool_items(tid))
        result["total"] = total
        result["pagecount"] = max(page, min(total // self.per + 1, page + 1)) if result["list"] else page
        return result

    def detailContent(self, ids):
        result = {"list": []}
        try:
            arr = ids if isinstance(ids, list) else [ids]
            raw = str(arr[0]) if arr else ""
            if raw.startswith("tv|"):
                got = self._tv_detail(raw[3:].split("|")[0])
                return got if got else result
            m = re.search(r'/watch/([^/?"\s]+)', raw)
            vid = m.group(1) if m else raw.strip().strip("/").split("/")[-1].split("?")[0].split("$")[0]
            if not vid:
                return result

            seed = None
            for x in self._pool:
                if x["vod_id"] == vid:
                    seed = x
                    break

            srcs, cover = self._playlist(vid)
            name, remark, year, desc, tag = "", "", "", "", ""
            pic = cover or (seed or {}).get("vod_pic") or self._pic(vid)

            page = ""
            if self._site_alive():
                page = self._get("%s/watch/%s" % (self.host, vid), referer=self.host + "/", tries=1, timeout=8)
                if not page:
                    self._site_dead_at = time.time()
            if page:
                ld = {}
                for blob in re.findall(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', page, re.S):
                    try:
                        obj = json.loads(blob)
                    except Exception:
                        continue
                    if isinstance(obj, dict) and str(obj.get("@type")) == "VideoObject":
                        ld = obj
                        break
                name = str(ld.get("name") or "")
                desc = str(ld.get("description") or "")

                def og(p):
                    mm = re.search(r'<meta\s+(?:property|name)="%s"\s+content="([^"]*)"' % re.escape(p), page, re.I)
                    return _html.unescape(mm.group(1)) if mm else ""

                if not name:
                    name = og("og:title")
                if not pic:
                    pic = og("og:image")
                quality = og("ya:ovs:quality")
                views = og("ya:ovs:views_total")
                year = og("ya:ovs:upload_date")[:4]
                actor = og("ya:ovs:person")
                dur = self._pt(ld.get("duration"))
                if not dur:
                    mm = re.search(r'"duration"\s*:\s*"([^"]+)"', page)
                    dur = self._pt(mm.group(1)) if mm else ""
                remark = " ".join([x for x in [quality, dur,
                                               (views + "次观看") if views else ""] if x]).strip()
                if actor:
                    tag = actor
                related = self._parse_site(page)
            else:
                related = self._related(vid)

            if not name:
                name = (seed or {}).get("vod_name") or vid
            if not remark:
                remark = (seed or {}).get("vod_remarks") or ""

            plist = ["%sP$%s" % (label, self.e64("0@@@@nm|%s|%s" % (vid, label))) for label, _ in srcs]
            if not plist:
                plist = ["自动$%s" % self.e64("0@@@@nm|%s|" % vid)]

            detail = {
                "vod_id": vid,
                "vod_name": _html.unescape(name).strip(),
                "vod_pic": pic,
                "vod_content": _html.unescape(desc).strip(),
                "vod_remarks": remark,
                "vod_year": year,
                "vod_tag": tag,
                "vod_play_from": "NoodleMagazine",
                "vod_play_url": "#".join(plist),
            }
            others = [x for x in (related or []) if x.get("vod_id") != vid][:10]
            if not others:
                others = [self._slim(x) for x in self._related(vid) if x["vod_id"] != vid][:10]
            return {"list": [detail] + others}
        except Exception:
            return result

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        result = {"list": [], "page": page, "pagecount": page, "limit": self.per, "total": 0}
        q = str(key or "").strip()
        if not q:
            return result
        # 1) 免盾镜像站(主力: 不吃盾, 不会因为盾而空)
        items = []
        for w in self._search_words(q):
            try:
                items = self._tv_search(w, page)
            except Exception:
                items = []
            if items:
                break
        if items:
            result["list"] = items
            result["total"] = (page - 1) * self.per + len(items)
            result["pagecount"] = page + 1 if len(items) >= 20 else page
            return result

        # 2) 主站搜索(被盾时自动跳过, 不干等)
        try:
            items = self._parse_site(self._site_list("%s/video/%s" % (self.host, quote(q, safe="")), page))
        except Exception:
            items = []
        if items:
            result["list"] = items
            result["total"] = (page - 1) * self.per + len(items)
            result["pagecount"] = page + 1 if len(items) >= 12 else page
            return result

        # 3) 本地片库(宽松匹配: 分词任一命中)
        items = self._pool_search(q, page)
        result["list"] = items
        result["total"] = (page - 1) * self.per + len(items) if len(items) >= self.per \
            else len(self._pool_search(q))
        result["pagecount"] = page + 1 if len(items) >= self.per else page
        return result

    def playerContent(self, flag, id, vipFlags):
        headers = dict(self.play_headers)
        headers["Referer"] = self.host + "/"
        result = {"parse": 0, "url": "", "header": headers}
        try:
            raw = str(id or "").strip()
            if raw.startswith("tve|"):
                # 备用线路: 把播放器地址交回壳自己解析(壳用浏览器内核, 不存在标识问题)
                emb = ""
                try:
                    emb = self.d64(raw[4:])
                except Exception:
                    emb = ""
                if emb.startswith("http"):
                    result["parse"] = 1
                    result["url"] = emb
                    result["header"] = {"User-Agent": self.play_headers["User-Agent"],
                                        "Referer": self.tv + "/"}
                return result
            if raw.startswith("tv|"):
                # 镜像站条目: 现取播放器页里的真 m3u8(带时效签名, 所以点播这一刻才取)
                parts = raw.split("|")
                slug = parts[1] if len(parts) > 1 else ""
                embed = ""
                if len(parts) > 2 and parts[2]:
                    try:
                        embed = self.d64(parts[2])
                    except Exception:
                        embed = ""
                if not embed and slug:
                    embed = self._tv_embed(slug)
                main, alts = self._tv_stream(embed)
                if main and self._stream_ok(main, embed):
                    result["url"] = main
                    result["header"] = {"User-Agent": self.play_headers["User-Agent"],
                                        "Referer": embed or (self.tv + "/")}
                    return result
                if embed:
                    # 直链不通就把播放器地址交回壳, 让它自己解析
                    result["parse"] = 1
                    result["url"] = embed
                    result["header"] = {"User-Agent": self.play_headers["User-Agent"],
                                        "Referer": self.tv + "/"}
                return result
            if raw.startswith("http"):
                result["url"] = raw
                return result
            want = ""
            vid = raw
            try:
                dec = self.d64(raw)
            except Exception:
                dec = ""
            if dec and ("@@@@" in dec or dec.startswith("nm|")):
                raw = dec
            if "@@@@" in raw:
                raw = raw.split("@@@@", 1)[-1]
            if raw.startswith("nm|"):
                p = raw.split("|")
                vid = p[1] if len(p) > 1 else ""
                want = p[2] if len(p) > 2 else ""
            srcs, _ = self._playlist(vid)
            if srcs:
                if want:
                    w = str(want).replace("P", "").replace("p", "").strip()
                    for label, url in srcs:
                        if str(label) == w:
                            result["url"] = url
                            return result
                result["url"] = srcs[0][1]
                return result
            # 兜底: 直接放着让播放器自己再试一次免盾口
            page = self._get("%s/watch/%s" % (self.host, vid), referer=self.host + "/", tries=1)
            m = re.search(r'property="og:video"\s+content="([^"]+)"', page or "", re.I)
            if m and str(m.group(1)).startswith("http"):
                body = self._get(_html.unescape(m.group(1)), referer=self.host + "/", tries=1)
                m2 = re.search(r'window\.playlistUrl\s*=\s*"([^"]+)"', body or "")
                if m2:
                    u = m2.group(1)
                    if u.startswith("/"):
                        u = self.nm + u
                    data = self._get_json(u, referer=self.host + "/")
                    if isinstance(data, dict):
                        for s in (data.get("sources") or []):
                            f = str((s or {}).get("file") or "")
                            if f.startswith("http"):
                                result["url"] = f
                                return result
            return result
        except Exception:
            return result

    def localProxy(self, param):
        try:
            url = ""
            kind = "img"
            if isinstance(param, dict):
                url = param.get("url") or ""
                kind = param.get("type") or "img"
            else:
                url = str(param or "")
            if url and not str(url).startswith("http"):
                url = self.d64(url)
            if not url or not str(url).startswith("http"):
                return [500, "text/plain", ""]
            r = self.session.get(url, headers={"Referer": self.host + "/"}, timeout=20)
            if r.status_code != 200:
                return [r.status_code, "text/plain", b""]
            ct = r.headers.get("Content-Type") or ("application/vnd.apple.mpegurl" if kind == "m3u8" else "image/jpeg")
            return [200, ct, r.content]
        except Exception:
            return [500, "text/plain", b""]

    def getProxy(self, data, type="img"):
        """配了代理才把图片/播放走壳的本地代理, 否则直连。"""
        try:
            if data and len(self.proxies):
                return "%s&url=%s&type=%s" % (self.getProxyUrl(), self.e64(data), type)
        except Exception:
            pass
        return data

    # ==================== 小工具 ====================

    @staticmethod
    def _pt(iso):
        m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', str(iso or ""))
        if not m:
            return ""
        h, mi, s = (int(x) if x else 0 for x in m.groups())
        return ("%d:%02d:%02d" % (h, mi, s)) if h else ("%d:%02d" % (mi, s))

    def e64(self, text):
        try:
            return b64encode(str(text).encode("utf-8")).decode("utf-8")
        except Exception:
            return ""

    def d64(self, text):
        try:
            return b64decode(str(text).encode("utf-8")).decode("utf-8")
        except Exception:
            return ""
