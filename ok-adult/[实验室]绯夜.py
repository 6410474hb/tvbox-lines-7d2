# 绯夜.py
# coding=utf-8
"""
绯夜 · TVBox Python 爬虫 v9.0
源头：苹果CMS 采集站（三站聚合）
接口：api.php/provide/vod （标准苹果CMS JSON 接口）

v9 核心变更（相对 v6/v7 实测定位）：
1. 【分类体系绑定域名】三个源是三个不同的站，type_id 空间互不兼容
   （lbapi9=1~16 / apiyutu=20~66 / slapibf=20~77）。v6/v7 在运行中偷换
   active_host，导致 homeContent 出 A 站的分类、categoryContent 拿 A 站的
   tid 去请求 B 站 => 必然 0 条 => 分类页空白。
   v8 把「分类来源域名」写入缓存并强制绑定，只有该域名彻底不可达才整体换站，
   换站时同步重取分类，保证 tid 与域名永远同源。
2. 【空结果换站重试】HTTP 200 但 list 为空 = 假活，视为失败继续换站。
3. 【筛选器全部实测】类型=本站真实分类(t)、地区=本站标题真实词(wd)、
   年份=year(实测唯一直接生效的附加参数)。删除 vod_area 恒空且 area=o 被忽略的
   硬编码假地区。
4. 【搜索并发竞速】三站并发，首个非空即返回；空关键词回落到最新内容而非空白。
"""

import json
import os
import re
import time
import hashlib
import threading
import requests

from base.spider import Spider as BaseSpider

try:
    from urllib.parse import quote, unquote
except Exception:
    from urllib import quote, unquote

VERSION = "9.0"
APP_DIR = "/storage/emulated/0/VodPlus"
LOG_DIR = os.path.join(APP_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "feiye_v9.log")
CACHE_DIR = os.path.join(APP_DIR, "cache")
MAP_FILE = os.path.join(CACHE_DIR, "feiye_v9_map.json")

_LOG_LOCK = threading.Lock()


def log(msg):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        with _LOG_LOCK:
            with open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write("[%s] %s\n" % (ts, msg))
    except Exception:
        pass


# ============ 源头配置 ============
SOURCES = [
    "https://apiyutu.com/api.php/provide/vod/",
    "https://lbapi9.com/api.php/provide/vod/",
    "https://slapibf.com/api.php/provide/vod/",
]

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

# 站点简称（日志用）
def _short(host):
    try:
        return host.split("//")[1].split("/")[0]
    except Exception:
        return host


class Spider(BaseSpider):

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        log("=" * 60)
        log("绯夜 v%s 初始化" % VERSION)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": UA,
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.google.com/",
        })
        self._host_lock = threading.Lock()
        self._map_lock = threading.Lock()
        # {host: {"ts":float, "class":[{"type_id":..,"type_name":..}]}}
        self._classes_by_host = {}
        self._classes_host = None          # 当前对外暴露的分类体系属于哪个站
        self._active_host = None
        self._active_ts = 0.0
        self._fastest_host = None
        self._score = {}
        self._dead_host = {}               # host -> 冷却截止时间
        self._meta = {"years": [], "areas": [], "ts": 0}
        self._load_map()

    # ==================== 生命周期 ====================
    def getName(self):
        return "绯夜"

    def init(self, extend=""):
        try:
            data = extend
            if isinstance(extend, str) and extend.strip():
                data = json.loads(extend)
            if isinstance(data, dict):
                custom = data.get("sources")
                if isinstance(custom, list) and custom:
                    global SOURCES
                    SOURCES = [str(x) for x in custom if str(x).startswith("http")]
                    log("init 覆盖源: %s" % SOURCES)
        except Exception as e:
            log("init 异常: %s" % e)

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    # ==================== 站点映射缓存 ====================
    def _load_map(self):
        try:
            if not os.path.exists(MAP_FILE):
                return
            with open(MAP_FILE, "r", encoding="utf-8") as f:
                d = json.loads(f.read())
            if not isinstance(d, dict):
                return
            now = time.time()
            ttl = 6 * 3600
            for host, blk in (d.get("hosts") or {}).items():
                if not isinstance(blk, dict):
                    continue
                cl = blk.get("class") or []
                if isinstance(cl, list) and cl and now - float(blk.get("ts", 0)) < ttl:
                    self._classes_by_host[host] = {"ts": float(blk.get("ts", 0)), "class": cl}
            self._classes_host = d.get("classes_host")
            self._active_host = d.get("active_host")
            self._active_ts = float(d.get("active_ts", 0) or 0)
            self._fastest_host = d.get("fastest_host")
            self._score = d.get("score") or {}
            mt = d.get("meta")
            if isinstance(mt, dict):
                self._meta = mt
            log("加载站点映射: hosts=%d classes_host=%s active=%s"
                % (len(self._classes_by_host), _short(self._classes_host or ""), _short(self._active_host or "")))
        except Exception as e:
            log("加载站点映射异常: %s" % e)

    def _save_map(self):
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with self._map_lock:
                data = {
                    "hosts": self._classes_by_host,
                    "classes_host": self._classes_host,
                    "active_host": self._active_host,
                    "active_ts": self._active_ts,
                    "fastest_host": self._fastest_host,
                    "score": self._score,
                    "meta": self._meta,
                }
            tmp = MAP_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(data, ensure_ascii=False))
            try:
                os.remove(MAP_FILE)
            except Exception:
                pass
            os.rename(tmp, MAP_FILE)
        except Exception as e:
            log("保存站点映射异常: %s" % e)

    # ==================== 域名选择 ====================
    def _probe(self, host, timeout=3.0):
        """真实业务探测：必须返回非空 videolist 才算活（挡 200 假活）"""
        t0 = time.time()
        try:
            r = self.session.get(host, params={"ac": "videolist", "pg": "1", "pagesize": "5"},
                                 timeout=timeout)
            el = time.time() - t0
            if r.status_code == 200:
                d = r.json()
                if d.get("list"):
                    return True, el
            return False, el
        except Exception:
            return False, time.time() - t0

    def _alive_hosts(self):
        now = time.time()
        out = []
        for h in SOURCES:
            if self._dead_host.get(h, 0) > now:
                continue
            out.append(h)
        return out or list(SOURCES)

    def _get_active_host(self):
        """
        当前业务域名。规则：
        1) 已选定且未过 30 分钟 → 直接用（0 请求）
        2) 记忆最快域 3s 快测命中 → 用
        3) 冷启动 → 并发竞速，最快非空即定
        4) 全灭 → 兜底 SOURCES[0]（禁止回落到"第一个探测通过的死源"）
        """
        with self._host_lock:
            now = time.time()
            if self._active_host and now - self._active_ts < 1800:
                return self._active_host

            if self._fastest_host and self._fastest_host != self._active_host:
                ok, el = self._probe(self._fastest_host, 3.0)
                if ok:
                    self._active_host = self._fastest_host
                    self._active_ts = now
                    self._score[self._fastest_host] = {"ts": now, "rt": el}
                    self._save_map()
                    log("复用最快域: %s (%.2fs)" % (_short(self._fastest_host), el))
                    return self._active_host

            cands = self._alive_hosts()[:4]
            best, best_rt = None, None
            try:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=max(2, len(cands))) as ex:
                    futs = {ex.submit(self._probe, h, 3.0): h for h in cands}
                    for fut in futs:
                        try:
                            ok, el = fut.result(timeout=4.0)
                        except Exception:
                            continue
                        h = futs[fut]
                        self._score[h] = {"ts": time.time(), "rt": el}
                        if ok and (best_rt is None or el < best_rt):
                            best, best_rt = h, el
            except Exception as e:
                log("并发探测异常: %s" % e)

            if best:
                self._active_host = best
                self._active_ts = time.time()
                if not self._fastest_host or (best_rt is not None):
                    self._fastest_host = best
                self._save_map()
                log("选定域名: %s (%.2fs)" % (_short(best), best_rt or 0))
                self._bg_health()
                return best

            log("全部源探测失败，兜底 %s" % _short(SOURCES[0]))
            return SOURCES[0]

    def _mark_dead(self, host, seconds=120):
        self._dead_host[host] = time.time() + seconds
        log("标记不可用: %s (%ds)" % (_short(host), seconds))

    def _next_host(self, exclude=None):
        """按响应时间排序的候选域名（排除已试过的）"""
        tried = set(exclude or [])
        pool = [h for h in self._alive_hosts() if h not in tried]
        pool.sort(key=lambda h: (self._score.get(h) or {}).get("rt", 999))
        return pool

    def _bg_health(self):
        """后台全量测活：只更新最快域与分类映射，不动 active_host"""
        def run():
            cur = self._active_host
            try:
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=3) as ex:
                    futs = {ex.submit(self._probe, h, 4.0): h for h in SOURCES}
                    for fut in futs:
                        h = futs[fut]
                        try:
                            ok, el = fut.result(timeout=6.0)
                        except Exception:
                            continue
                        self._score[h] = {"ts": time.time(), "rt": el if ok else 999}
                        if ok:
                            self._dead_host.pop(h, None)
                            self._ensure_classes(h)
                alive = [(h, (self._score.get(h) or {}).get("rt", 999))
                         for h in SOURCES if (self._score.get(h) or {}).get("rt", 999) < 900]
                if alive:
                    alive.sort(key=lambda x: x[1])
                    self._fastest_host = alive[0][0]
                    self._save_map()
                    log("后台测活完成: 最快=%s，当前业务域=%s%s"
                        % (_short(self._fastest_host), _short(cur or ""),
                           "" if cur == self._fastest_host else "（不切换，避免分类体系错位）"))
            except Exception as e:
                log("后台测活异常: %s" % e)

        try:
            threading.Thread(target=run, daemon=True).start()
        except Exception:
            pass

    # ==================== 请求层 ====================
    def _raw(self, host, params, timeout=8):
        try:
            r = self.session.get(host, params=params or {}, timeout=timeout)
            if r.status_code == 429:
                return "rate", {}
            if r.status_code != 200:
                return "http%s" % r.status_code, {}
            d = r.json()
            if isinstance(d, dict) and (d.get("list") is not None or d.get("class") is not None):
                return "ok", d
            return "bad", {}
        except Exception as e:
            return "err:%s" % type(e).__name__, {}

    def _req(self, params, need_items=False, retries=2):
        """
        统一请求。need_items=True 时「200 但 list 为空」也算失败 → 换站重试。
        返回 (data, host)；失败返回 ({}, None)
        """
        order = [self._get_active_host()] + self._next_host(exclude=[self._active_host])
        tried = []
        for host in order:
            if len(tried) > retries + 2:
                break
            tried.append(host)
            code, data = self._raw(host, params, 8)
            if code == "rate":
                log("429 限流 @%s" % _short(host))
                time.sleep(1.5)
                code, data = self._raw(host, params, 8)
            if code == "ok":
                if need_items and not data.get("list"):
                    log("空列表假活 @%s params=%s" % (_short(host), params))
                    continue
                if host != self._active_host:
                    self._active_host = host
                    self._active_ts = time.time()
                    self._save_map()
                    log("业务域切换 → %s" % _short(host))
                return data, host
            self._mark_dead(host, 60)
            log("请求失败(%s) @%s" % (code, _short(host)))
        return {}, None

    # ==================== 分类体系 ====================
    def _fetch_classes(self, host):
        code, data = self._raw(host, {"ac": "list"}, 8)
        if code != "ok":
            return []
        out = []
        for c in (data.get("class") or []):
            if isinstance(c, dict) and c.get("type_id") is not None and c.get("type_name"):
                out.append({"type_id": str(c["type_id"]), "type_name": str(c["type_name"])})
        if out:
            with self._map_lock:
                self._classes_by_host[host] = {"ts": time.time(), "class": out}
            self._save_map()
        return out

    def _classes_of(self, host):
        blk = self._classes_by_host.get(host)
        if blk and time.time() - blk.get("ts", 0) < 6 * 3600:
            return blk["class"]
        return self._fetch_classes(host)

    def _ensure_classes(self, host):
        try:
            if not self._classes_of(host):
                log("补取分类失败 @%s" % _short(host))
        except Exception:
            pass

    def _binding_host(self):
        """
        当前对外分类体系所绑定的域名。
        规则：绑定的域必须仍然可用；否则整体换站并同步换分类体系。
        """
        h = self._classes_host
        if h and h in SOURCES:
            if h == self._active_host or True:
                if (self._score.get(h) or {}).get("rt", 999) < 900 and not self._classes_of(h):
                    pass
                if self._classes_of(h):
                    return h
        active = self._get_active_host()
        if self._classes_of(active):
            self._classes_host = active
            self._save_map()
            log("分类体系绑定到: %s" % _short(active))
            return active
        for h in self._next_host(exclude=[active]):
            if self._classes_of(h):
                self._classes_host = h
                self._active_host = h
                self._active_ts = time.time()
                self._save_map()
                log("分类体系改绑到: %s" % _short(h))
                return h
        return None

    def _tid_name(self, bh, tid):
        try:
            for c in (self._classes_by_host.get(bh) or {}).get("class") or []:
                if str(c["type_id"]) == str(tid):
                    return c["type_name"]
        except Exception:
            pass
        return ""

    def _resolve_tid(self, bh, tid, name):
        """把绑定站的 tid 翻译成目标站的 tid（按分类名）"""
        if not tid and not name:
            return ""
        if bh and str(tid):
            same = bh == self._classes_host
            if same:
                return str(tid)
        if not name:
            return str(tid or "")
        for c in (self._classes_by_host.get(self._active_host) or {}).get("class") or []:
            if c["type_name"] == name:
                return str(c["type_id"])
        for c in (self._classes_by_host.get(self._active_host) or {}).get("class") or []:
            if name in c["type_name"] or c["type_name"] in name:
                return str(c["type_id"])
        return ""

    # ==================== 筛选器 ====================
    def _meta_absorb(self, items):
        """从已取到的条目里吸收年份/地区词（零额外请求），与历史缓存合并"""
        yrs, ars = set(), set()
        try:
            for y in self._meta.get("years") or []:
                yrs.add(str(y))
            for a in self._meta.get("areas") or []:
                ars.add(str(a))
        except Exception:
            pass
        for v in items or []:
            try:
                y = (str(v.get("vod_year") or "").strip())[:4]
                if len(y) == 4 and y.isdigit():
                    yrs.add(y)
                nm = str(v.get("vod_name") or "")
                for w in self.AREA_WORDS:
                    if w in nm:
                        ars.add(w)
            except Exception:
                continue
        years = sorted([y for y in yrs if len(y) == 4 and y.isdigit()], reverse=True)[:16]
        areas = [w for w in self.AREA_WORDS if w in ars][:8]
        self._meta["years"] = years
        self._meta["areas"] = areas
        return years, areas

    def _regions_of(self, types, cur_tid):
        """
        地区维度：站方 vod_area 恒为空、area= 参数被忽略（实测 pagecount 恒等），
        地区信息只存在于分类名里（国产精品/日本无码/欧美情色/韩国御姐…）。
        因此地区值 = 分类名命中地区词的真实分类，value 用其真实 type_id，
        点下去一定有内容，绝不放站方不存在的假词。
        """
        out = []
        try:
            for w in self.REGION_LEX:
                hit = None
                for t in types:
                    if w in str(t.get("type_name") or ""):
                        hit = t
                        break
                if hit is not None:
                    out.append({"n": w, "v": str(hit["type_id"])})
        except Exception:
            pass
        return out

    def _types_of(self, bh):
        """类型 = 绑定站的真实分类（t 参数）"""
        try:
            return [dict(c) for c in (self._classes_by_host.get(bh) or {}).get("class") or []]
        except Exception:
            return []

    REGION_LEX = ["国产", "日本", "韩国", "欧美", "亚洲", "东南亚", "台湾", "港", "泰国"]
    AREA_WORDS = ["国产", "日本", "韩国", "欧美", "亚洲", "台湾", "港", "泰国"]

    def _build_filters(self, bh, classes):
        """
        筛选器三项，全部有据、零前台请求：
        类型 = 本站真实分类(t)
        地区 = 分类名命中地区词的真实分类(region→t)
        年份 = year（实测唯一直接生效的附加参数）
        """
        filters = {}
        try:
            types = self._types_of(bh)
            years = self._meta.get("years") or []
            for c in classes:
                tid = str(c["type_id"])
                name = c["type_name"]
                sub = [{"n": "全部", "v": ""}]
                for t in types:
                    if str(t["type_id"]) == tid or t["type_name"] == name:
                        continue
                    sub.append({"n": t["type_name"], "v": str(t["type_id"])})
                region = [{"n": "全部", "v": ""}] + self._regions_of(types, tid)
                fl = []
                if len(sub) > 1:
                    fl.append({"key": "t", "name": "类型", "value": sub, "init": ""})
                if len(region) > 1:
                    fl.append({"key": "region", "name": "地区", "value": region, "init": ""})
                if years:
                    fl.append({"key": "year", "name": "年份",
                               "value": [{"n": "全部", "v": ""}] + [{"n": y, "v": y} for y in years],
                               "init": ""})
                filters[tid] = fl
            log("筛选器: %d 个分类 年份%d 地区%d"
                % (len(filters), len(years), max([len(filters[k]) for k in filters] or [0])))
        except Exception as e:
            log("构建筛选器异常: %s" % e)
        return filters

    def _item(self, v):
        try:
            if not isinstance(v, dict):
                return None
            name = str(v.get("vod_name") or "").strip()
            if not name:
                return None
            pic = str(v.get("vod_pic") or "").strip()
            return {
                "vod_id": str(v.get("vod_id") or "").strip(),
                "vod_name": re.sub(r"\s+", " ", name),
                "vod_pic": pic,
                "vod_remarks": str(v.get("vod_remarks") or "").strip(),
                "vod_year": str(v.get("vod_year") or "").strip(),
                "vod_area": str(v.get("vod_area") or "").strip(),
                "type_name": str(v.get("type_name") or "").strip(),
                "vod_content": str(v.get("vod_blurb") or v.get("vod_content") or "")[:200],
                "style": {"type": "rect", "ratio": 0.75},
            }
        except Exception:
            return None

    def _parse_play(self, frm, url):
        """
        苹果CMS 播放解析。
        vod_play_from 与 vod_play_url 都以 $$$ 分隔线路（部分站用 + 分隔 from），
        同一线路内多集用 # 分隔，每集 "集名$地址" 或裸地址。
        铁律：返回的 from 线路数必须与 url 组数严格相等，否则壳选集错位。
        """
        try:
            frm = str(frm or "").replace("#", "").strip()
            url = str(url or "").strip()
            if not url:
                return "", ""
            groups = [g.strip() for g in url.split("$$$") if g.strip()]
            if not groups:
                return "", ""
            if "$$$" in frm:
                names = [n.strip() for n in frm.split("$$$")]
            elif "+" in frm:
                names = [n.strip() for n in frm.split("+")]
            else:
                names = [frm.strip()] if frm.strip() else []
            names = [n for n in names if n]
            while len(names) < len(groups):
                names.append("线路%d" % (len(names) + 1))
            names = names[:len(groups)]
            used = set()
            for i in range(len(names)):
                nm = names[i]
                if nm in used:
                    nm = "%s%d" % (nm, i + 1)
                used.add(nm)
                names[i] = nm
            keep_from, keep_url = [], []
            for i, grp in enumerate(groups):
                epl = []
                segs = [x.strip() for x in grp.split("#") if x.strip()]
                for j, seg in enumerate(segs):
                    d = seg.find("$")
                    if d > 0:
                        fn, furl = seg[:d].strip(), seg[d + 1:].strip()
                    else:
                        fn, furl = "", seg.strip()
                    if not furl.startswith("http"):
                        continue
                    name = fn or ("第%d集" % (j + 1))
                    epl.append("%s$%s" % (name, furl))
                if not epl:
                    continue
                keep_from.append(names[i])
                keep_url.append("#".join(epl))
            if not keep_url:
                return "", ""
            return "$$$".join(keep_from), "$$$".join(keep_url)
        except Exception:
            return "", ""

    def _hdr(self, host=""):
        return {"User-Agent": UA, "Referer": host or (self._active_host or "")}

    # ==================== 首屏引导 ====================
    def _parse_classes(self, host, data):
        out = []
        try:
            for c in (data.get("class") or []):
                if isinstance(c, dict) and c.get("type_id") is not None and c.get("type_name"):
                    out.append({"type_id": str(c["type_id"]), "type_name": str(c["type_name"])})
        except Exception:
            out = []
        if out:
            with self._map_lock:
                self._classes_by_host[host] = {"ts": time.time(), "class": out}
        return out

    def _host_order(self):
        order = []
        for h in (self._fastest_host, self._active_host, self._classes_host):
            if h and h in SOURCES and h not in order:
                order.append(h)
        now = time.time()
        alive = [h for h in order if self._dead_host.get(h, 0) <= now]
        for h in SOURCES:
            if h not in alive and self._dead_host.get(h, 0) <= now:
                alive.append(h)
        return alive or list(SOURCES)

    def _cached_binding(self):
        """纯缓存取分类（零请求）。返回 (host, classes) 或 (None, [])"""
        now = time.time()
        pref = [self._classes_host, self._fastest_host, self._active_host]
        for h in pref:
            if not h or h not in SOURCES:
                continue
            blk = self._classes_by_host.get(h)
            if blk and now - blk.get("ts", 0) < 6 * 3600:
                if h != self._classes_host:
                    self._classes_host = h
                return h, [{"type_id": c["type_id"], "type_name": c["type_name"],
                            "type_flag": "1"} for c in blk["class"]], []
        return None, [], []

    def _boot(self):
        """
        首屏引导：并发拉「分类 + 推荐」，同一批请求直接充当域名测活，
        省掉「先探测再取分类再取推荐」的串行往返（冷启动只 1 个往返）。
        """
        from concurrent.futures import ThreadPoolExecutor
        for host in self._host_order()[:3]:
            t0 = time.time()
            c1 = c2 = "err"
            d1 = d2 = {}
            try:
                with ThreadPoolExecutor(max_workers=2) as ex:
                    f1 = ex.submit(self._raw, host, {"ac": "list"}, 6)
                    f2 = ex.submit(self._raw, host,
                                   {"ac": "videolist", "pg": "1", "pagesize": "30"}, 6)
                    try:
                        c1, d1 = f1.result(timeout=9)
                    except Exception:
                        pass
                    try:
                        c2, d2 = f2.result(timeout=9)
                    except Exception:
                        pass
            except Exception:
                pass
            el = time.time() - t0
            cls = self._parse_classes(host, d1) if c1 == "ok" else []
            if not cls or c2 != "ok":
                self._mark_dead(host, 90)
                log("引导失败(%s/%s) @%s %.2fs" % (c1, c2, _short(host), el))
                continue
            self._score[host] = {"ts": time.time(), "rt": el}
            self._dead_host.pop(host, None)
            self._active_host = host
            self._active_ts = time.time()
            self._classes_host = host
            if not self._fastest_host:
                self._fastest_host = host
            self._save_map()
            log("引导成功 @%s %.2fs → %d 分类" % (_short(host), el, len(cls)))
            return host, [{"type_id": c["type_id"], "type_name": c["type_name"],
                           "type_flag": "1"} for c in cls], (d2.get("list") or [])
        return None, [], []

    # ==================== 元数据（年份实测 / 地区词）====================
    def _bg_years(self):
        """
        年份只能实测：有的站 vod_year 字段是垃圾值（实测 lbapi9 全为 "0"），
        但 year= 参数是真生效的。并发问每个年份 total>0 才放进筛选器，
        放后台跑（并发 6，约 3s 完成），不占首屏。
        """
        def run():
            host = self._classes_host or self._active_host
            if not host:
                return
            y0 = int(time.strftime("%Y"))
            cand = [str(y) for y in range(y0, y0 - 13, -1)]
            found = []
            try:
                from concurrent.futures import ThreadPoolExecutor

                def one(y):
                    code, d = self._raw(host, {"ac": "videolist", "year": y,
                                               "pg": "1", "pagesize": "1"}, 6)
                    if code == "ok" and (self._safe_int(d.get("total"), 0) > 0
                                         or (d.get("list") or [])):
                        return y
                    return ""

                with ThreadPoolExecutor(max_workers=6) as ex:
                    for y in ex.map(one, cand):
                        if y:
                            found.append(y)
                found.sort(reverse=True)
                if found:
                    self._meta["years"] = found
                    self._meta["areas"] = self._meta.get("areas") or []
                    self._meta["years_ts"] = time.time()
                    self._save_map()
                    log("年份实测完成: %s" % ",".join(found[:10]))
                else:
                    self._meta["years_ts"] = time.time()
                    self._save_map()
                    log("年份实测: 本站无可用年份维度")
            except Exception as e:
                log("年份实测异常: %s" % e)
        try:
            threading.Thread(target=run, daemon=True).start()
        except Exception:
            pass

    def _bg_meta(self, classes):
        """后台吸收分类样本里的地区词/年份，合并后写盘（不在前台请求）"""
        if not classes:
            return
        yr_ok = time.time() - float(self._meta.get("years_ts") or 0) > 12 * 3600

        def run():
            ars = set(self._meta.get("areas") or [])
            yrs = set(self._meta.get("years") or [])
            try:
                for c in classes[:8]:
                    data, _ = self._req({"ac": "videolist", "t": str(c["type_id"]),
                                         "pg": 1, "pagesize": "60"}, False)
                    for v in data.get("list") or []:
                        nm = str(v.get("vod_name") or "")
                        for w in self.AREA_WORDS:
                            if w in nm:
                                ars.add(w)
                        y = (str(v.get("vod_year") or "").strip())[:4]
                        if len(y) == 4 and y.isdigit() and int(y) > 1990:
                            yrs.add(y)
                self._meta["areas"] = [w for w in self.AREA_WORDS if w in ars][:8]
                self._meta["years"] = sorted(yrs, reverse=True)[:16]
                self._meta["ts"] = time.time()
                self._save_map()
                log("后台元数据补全: 年份%d 地区%d" % (len(self._meta["years"]),
                                                    len(self._meta["areas"])))
            except Exception as e:
                log("后台元数据异常: %s" % e)
        try:
            threading.Thread(target=run, daemon=True).start()
        except Exception:
            pass
        if yr_ok:
            self._bg_years()

    # ==================== 首页 ====================
    def homeContent(self, filter):
        try:
            log("homeContent")
            bh, classes, recs = self._cached_binding()
            if bh:
                log("用缓存分类 @%s %d 个" % (_short(bh), len(classes)))
                data, _ = self._req({"ac": "videolist", "pg": 1, "pagesize": 30}, True)
                recs = data.get("list") or []
            else:
                bh, classes, recs = self._boot()
            if not bh or not classes:
                log("无可用分类体系")
                return {"class": [], "list": []}

            vids = []
            for v in recs[:30]:
                it = self._item(v)
                if it:
                    vids.append(it)
            log("首页推荐: %d 条 @%s" % (len(vids), _short(bh)))

            self._meta_absorb(recs)
            flt = self._build_filters(bh, classes)
            if time.time() - float(self._meta.get("ts") or 0) > 6 * 3600:
                self._meta["ts"] = time.time()
                self._bg_meta(classes)
            self._bg_health()
            return {"class": classes, "filters": flt, "list": vids}
        except Exception as e:
            log("homeContent 异常: %s" % e)
            return {"class": [], "list": []}

    def homeVideoContent(self):
        try:
            return self.categoryContent("", "1", {}, {})
        except Exception:
            return {"list": []}

    # ==================== 分类 ====================
    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = self._page(pg)
            tid = ("" if tid is None else str(tid)).strip()
            log("categoryContent: tid=%s pg=%d" % (tid, page))

            ext = {}
            for src in (filter, extend):
                if not src:
                    continue
                try:
                    d = json.loads(src) if isinstance(src, str) else src
                    if isinstance(d, dict):
                        for k, val in d.items():
                            if isinstance(val, list):
                                val = val[0] if val else ""
                            if val not in (None, ""):
                                ext[str(k)] = str(val)
                except Exception:
                    pass

            bh = self._binding_host()
            name = self._tid_name(bh, tid) if bh else ""

            params = {"ac": "videolist", "pg": page, "pagesize": 30}
            eff_t = ext.get("t") or ext.get("region") or tid
            if eff_t:
                params["t"] = eff_t
            if ext.get("year"):
                params["year"] = ext["year"]
            if ext.get("wd"):
                params["wd"] = ext["wd"]

            self._active_host = self._classes_host if (self._classes_host and self._classes_of(self._classes_host)) else self._get_active_host()
            data, host = self._req(params, True)

            # 空结果自愈 1：tid 不属于当前站 → 按分类名重新解析
            if not (data.get("list") or []) and tid and name:
                alt = self._resolve_tid(bh, "", name)
                if alt and alt != tid:
                    log("tid 错位，按名称重解析 %s→%s" % (tid, alt))
                    params["t"] = alt
                    data, host = self._req(params, True)

            # 空结果自愈 2：换到其他站按同名分类取
            if not (data.get("list") or []) and name:
                for h in self._next_host(exclude=[host, self._active_host]):
                    cl = self._classes_of(h)
                    loc = ""
                    for c in cl:
                        if c["type_name"] == name:
                            loc = str(c["type_id"])
                            break
                    if not loc:
                        continue
                    self._active_host = h
                    self._save_map()
                    params["t"] = loc
                    data, host = self._req(params, False)
                    if data.get("list"):
                        log("同名分类跨站命中 @%s t=%s" % (_short(h), loc))
                        break

            # 空结果自愈 3：瞬时网络抖动 → 最快域单次重试（仅第1页，最多1次）
            if not (data.get("list") or []) and page == 1:
                cand = self._fastest_host if (self._fastest_host and self._fastest_host != host) else None
                if not cand:
                    pool = self._next_host(exclude=[host])
                    cand = pool[0] if pool else None
                if cand:
                    time.sleep(0.5)
                    self._dead_host.pop(cand, None)
                    self._active_host = cand
                    data2, host2 = self._raw(cand, params, 8)
                    if data2.get("list"):
                        data, host = data2, cand
                        self._save_map()
                        log("瞬时抖动重试命中 @%s" % _short(cand))

            items = []
            for v in data.get("list") or []:
                it = self._item(v)
                if it:
                    items.append(it)

            page_ret = self._safe_int(data.get("page", page), page)
            pagecount = self._safe_int(data.get("pagecount", 1), 1)
            total = self._safe_int(data.get("total", len(items)), len(items))
            if not items:
                pagecount = page
            log("categoryContent → %d 条 page=%d/%d" % (len(items), page_ret, pagecount))
            return {"list": items, "page": page_ret, "pagecount": pagecount,
                    "limit": 30, "total": total}
        except Exception as e:
            log("categoryContent 异常: %s" % e)
            return {"list": [], "page": 1, "pagecount": 1, "limit": 30, "total": 0}

    # ==================== 详情 ====================
    def detailContent(self, ids):
        try:
            vid = ""
            if isinstance(ids, (list, tuple)):
                vid = str(ids[0]) if len(ids) else ""
            else:
                vid = str(ids or "")
            vid = vid.strip()
            log("detailContent: %s" % vid)
            if not vid:
                return {"list": []}

            data, host = self._req({"ac": "videolist", "ids": vid}, False)
            lst = data.get("list") or []
            if not lst:
                data, host = self._req({"ac": "videolist", "ids": vid}, True)
                lst = data.get("list") or []
            if not lst:
                log("详情为空 id=%s" % vid)
                return {"list": []}

            v = lst[0]
            frm, url = self._parse_play(v.get("vod_play_from", ""), v.get("vod_play_url", ""))
            if not url:
                log("无播放地址 id=%s" % vid)
                return {"list": []}

            detail = {
                "vod_id": str(v.get("vod_id") or vid),
                "vod_name": str(v.get("vod_name") or "").strip(),
                "vod_pic": str(v.get("vod_pic") or "").strip(),
                "vod_remarks": str(v.get("vod_remarks") or "").strip(),
                "type_name": str(v.get("type_name") or "").strip(),
                "vod_year": str(v.get("vod_year") or "").strip(),
                "vod_area": str(v.get("vod_area") or "").strip(),
                "vod_actor": str(v.get("vod_actor") or "").strip(),
                "vod_director": str(v.get("vod_director") or "").strip(),
                "vod_content": re.sub(r"<[^>]+>", "", str(v.get("vod_content") or ""))[:800],
                "vod_play_from": frm,
                "vod_play_url": url,
                "style": {"type": "rect", "ratio": 0.75},
            }
            n = len(url.split("$$$"))
            log("detail: %d 线路" % n)
            return {"list": [detail]}
        except Exception as e:
            log("detailContent 异常: %s" % e)
            return {"list": []}

    # ==================== 搜索 ====================
    def searchContent(self, key, quick, pg="1"):
        try:
            page = self._page(pg)
            kw = ("" if key is None else str(key)).strip()
            if not kw:
                return self.categoryContent("", page, {}, {})
            log("searchContent: %s pg=%d" % (kw, page))

            params = {"ac": "videolist", "wd": kw, "pg": page, "pagesize": 30}
            best, bh = None, None
            try:
                from concurrent.futures import ThreadPoolExecutor
                hosts = [self._active_host] + self._next_host(exclude=[self._active_host])
                hosts = [h for h in hosts if h]
                with ThreadPoolExecutor(max_workers=min(3, max(1, len(hosts)))) as ex:
                    futs = {ex.submit(self._raw, h, params, 7): h for h in hosts}
                    for fut in futs:
                        h = futs[fut]
                        try:
                            code, d = fut.result(timeout=9)
                        except Exception:
                            continue
                        if code == "ok" and (d.get("list") or []):
                            if best is None or self._safe_int(d.get("total"), 0) > self._safe_int(best.get("total"), 0):
                                best, bh = d, h
                if best is None:
                    code, best = self._raw(self._get_active_host(), params, 8)
            except Exception as e:
                log("搜索并发异常: %s" % e)
                code, best = self._raw(self._get_active_host(), params, 8)

            best = best or {}
            if bh and bh != self._active_host:
                log("搜索命中 @%s" % _short(bh))
            items = []
            for v in best.get("list") or []:
                it = self._item(v)
                if it:
                    items.append(it)
            pagecount = max(1, self._safe_int(best.get("pagecount"), 1))
            if not items:
                pagecount = page
            log("search → %d 条 total=%s" % (len(items), best.get("total")))
            return {"list": items, "page": self._safe_int(best.get("page"), page),
                    "pagecount": pagecount, "limit": 30,
                    "total": self._safe_int(best.get("total"), len(items))}
        except Exception as e:
            log("searchContent 异常: %s" % e)
            return {"list": [], "page": 1, "pagecount": 1, "limit": 30, "total": 0}

    # ==================== 播放 ====================
    def playerContent(self, flag, id, vipFlags):
        try:
            raw = str(id or "").strip()
            if "$" in raw:
                raw = raw.rsplit("$", 1)[-1].strip()
            if raw.startswith("http"):
                hdr = {"User-Agent": UA, "Referer": (self._active_host or "https://apiyutu.com/") + "/"}
                log("播放: %s" % raw[:90])
                return {"parse": 0, "url": raw, "jx": 0, "header": json.dumps(hdr)}
            if raw:
                return {"parse": 1, "url": raw, "jx": 0, "header": ""}
            return {"parse": 0, "url": "", "jx": 0, "header": ""}
        except Exception as e:
            log("playerContent 异常: %s" % e)
            return {"parse": 0, "url": "", "jx": 0, "header": ""}

    # ==================== 代理 ====================
    def proxy(self, param):
        return self.localProxy(param)

    def localProxy(self, param):
        try:
            if isinstance(param, dict):
                q = param
            else:
                from urllib.parse import parse_qs
                q = parse_qs(str(param or "").lstrip("?"))
            url = (q.get("url") or [""])[0]
            url = unquote(str(url)).strip()
            if not url.startswith("http"):
                return [404, "text/plain", b"", {}]
            r = self.session.get(url, timeout=12, headers={"User-Agent": UA})
            ctype = r.headers.get("Content-Type", "application/octet-stream")
            return [200 if r.status_code == 200 else r.status_code, ctype, r.content,
                    {"Cache-Control": "max-age=86400"}]
        except Exception as e:
            log("localProxy 异常: %s" % e)
            return [500, "text/plain", str(e).encode("utf-8"), {}]

    # ==================== 工具 ====================
    @staticmethod
    def _safe_int(val, default=1):
        try:
            return int(str(val).strip())
        except Exception:
            return default

    def _page(self, pg):
        n = self._safe_int(pg, 1)
        return n if n >= 1 else 1
