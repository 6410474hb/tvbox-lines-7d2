# 抖音短剧 FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import re
import json
import gzip
import zlib
import urllib.parse
from urllib.parse import quote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 16


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class _TransportError(Exception):
    pass


class Spider(BaseSpider):
    DEFAULT_HOSTS = [
        "api5-normal-c-hl.amemv.com",
        "api5-normal-lf.amemv.com",
        "api5-normal-c-lf.amemv.com"
    ]
    SITE = "https://www.douyin.com"
    UA_API = "Mozilla/5.0"
    UA_PLAY = (
        "Mozilla/5.0 (Linux; Android 14; 23127PN0CC) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Mobile Safari/537.36"
    )
    CLIENT = [
        ('aid', 568863),
        ('app_name', 'douyin_select'),
        ('version_code', 400900),
        ('version_name', '40.9.0'),
        ('device_platform', 'android'),
        ('os', 'android'),
        ('resolution', '1080*2138'),
        ('dpi', 440),
        ('device_type', 'sdk_gphone64_arm64'),
        ('device_brand', 'google'),
        ('os_api', 33),
        ('os_version', '13'),
        ('cpu_support64', 'true'),
        ('host_abi', 'arm64-v8a'),
        ('update_version_code', 40909900),
        ('manifest_version_code', 400901),
        ('package', 'com.ss.android.yumme.video'),
    ]
    CLIENT_CATALOG = [
        ('aid', 1128),
        ('app_name', 'aweme'),
        ('version_code', 400900),
        ('version_name', '40.9.0'),
        ('device_platform', 'android'),
        ('os', 'android'),
        ('resolution', '1080*2138'),
        ('dpi', 440),
        ('device_type', 'sdk_gphone64_arm64'),
        ('device_brand', 'google'),
        ('os_api', 33),
        ('os_version', '13'),
        ('cpu_support64', 'true'),
        ('host_abi', 'arm64-v8a'),
        ('update_version_code', 40909900),
        ('manifest_version_code', 400901),
        ('package', 'com.ss.android.ugc.aweme'),
    ]
    LIST_CATS = [
        ["", "推荐"],
        ["1940", "爱情"],
        ["1957", "剧情"],
        ["1944", "逆袭"],
        ["2092", "反转"],
        ["1941", "亲情"],
        ["2091", "恩怨"],
        ["1946", "玄幻"],
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        ["1945", "奇幻"],
        ["1958", "古装"],
        ["1950", "悬疑"],
        ["1942", "友情"],
        ["1956", "喜剧"],
        ["2088", "犯罪"],
        ["1951", "惊悚"],
        ["1943", "青春"],
        ["1947", "科幻"],
        ["1948", "仙侠"],
        ["1959", "其他"],
    ]
    FILTER_DEFS = [
        [
            "form",
            "体裁",
            "form_type",
            "0",
            [
                ["0", "全部体裁"],
                ["601", "短剧"],
                ["602", "漫剧"],
            ]
        ],
        [
            "sort",
            "排序",
            "billboard_type",
            "1",
            [
                ["1", "全部热度"],
                ["2", "最新"],
            ]
        ],
        [
            "genre",
            "情节",
            "content_type",
            "0",
            [
                ["0", "全部情节"],
                ["101", "都市逆袭"],
                ["102", "神医传奇"],
                ["103", "战神回归"],
                ["104", "江湖武侠"],
                ["105", "历史古代"],
                ["106", "复仇"],
                ["107", "言情虐恋"],
                ["108", "萌宝助攻"],
                ["109", "女性传奇"],
                ["110", "男性传奇"],
                ["111", "科幻末世"],
                ["112", "种田经营"],
                ["113", "家长里短"],
                ["114", "赘婿"],
                ["115", "修真逆袭"],
                ["116", "古风爱情"],
                ["117", "宫斗宅斗"],
                ["118", "玄幻言情"],
                ["119", "奇幻脑洞"],
                ["120", "奇幻玄幻"],
                ["121", "仙侠情缘"],
                ["122", "都市日常"],
                ["123", "抗战谍战"],
                ["124", "民国传奇"],
                ["125", "豪门总裁"],
                ["126", "青春甜宠"],
                ["127", "现代爱情"],
                ["128", "民国言情"],
                ["129", "动漫改编"],
                ["130", "悬疑情感"],
                ["131", "历史推理"],
                ["132", "都市推理"],
                ["133", "离奇惊悚"],
                ["134", "冒险逃生"],
                ["135", "惊悚恐怖"],
                ["136", "犯罪"],
                ["137", "科幻末世"],
                ["138", "喜剧"],
                ["139", "主旋律"],
                ["140", "剧情"],
                ["141", "怀旧情感"],
                ["142", "反转打脸"],
                ["143", "高糖纯爱"],
                ["144", "女性成长"],
                ["145", "时空之旅"],
                ["146", "游戏体育"],
            ]
        ],
        [
            "theme",
            "主题",
            "story_setting",
            "0",
            [
                ["0", "全部主题"],
                ["201", "复仇"],
                ["202", "战神"],
                ["203", "娱乐圈"],
                ["204", "职场"],
                ["205", "校园"],
                ["206", "督军"],
                ["207", "重生"],
                ["208", "马甲"],
                ["209", "系统"],
                ["210", "穿越"],
                ["211", "闪婚"],
                ["212", "先婚后爱"],
                ["213", "反转"],
                ["214", "豪门"],
                ["215", "穿书"],
                ["216", "追妻"],
                ["217", "年上"],
                ["218", "年下"],
                ["219", "前世今生"],
                ["220", "替身"],
                ["221", "白月光"],
                ["222", "追妻火葬场"],
                ["223", "双向救赎"],
                ["224", "暗恋"],
                ["225", "强取豪夺"],
                ["226", "金手指"],
                ["227", "无限流"],
                ["228", "乡村"],
            ]
        ],
        [
            "era",
            "背景",
            "era_background",
            "0",
            [
                ["0", "全部背景"],
                ["301", "现代"],
                ["302", "古代"],
                ["303", "民国"],
                ["304", "年代"],
                ["305", "末世"],
                ["306", "未来"],
                ["307", "架空"],
                ["308", "平行世界"],
            ]
        ],
        [
            "audience",
            "受众",
            "target_audience",
            "0",
            [
                ["0", "全部受众"],
                ["401", "女频"],
                ["402", "男频"],
                ["403", "泛众"],
            ]
        ],
        [
            "character",
            "角色设定",
            "character_design",
            "0",
            [
                ["0", "全部设定"],
                ["501", "双女主"],
                ["502", "双男主"],
                ["503", "总裁"],
                ["504", "大男主"],
                ["505", "大女主"],
                ["506", "女强"],
                ["507", "萌宝"],
                ["508", "群像"],
                ["509", "神豪"],
                ["510", "小人物"],
                ["511", "医生"],
                ["512", "王爷"],
                ["513", "大小姐"],
                ["514", "王妃"],
                ["515", "皇帝"],
                ["516", "神医"],
                ["517", "女帝"],
                ["518", "福宝"],
                ["519", "精英"],
                ["520", "太子"],
                ["521", "龙王"],
                ["522", "反派"],
                ["523", "公主"],
                ["524", "皇后"],
                ["525", "律师"],
                ["526", "萌宠"],
                ["527", "天才"],
                ["528", "千金"],
                ["529", "姐弟恋"],
                ["530", "双强"],
            ]
        ],
    ]

    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "抖音短剧"
        self.brandName = "蝴蝶影视"
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self.options = {}
        self.host = ""
        self.catState = {}
        self.searchState = {}
        self.dirCache = {}

    def init(self, extend=""):
        text = str(extend or "").strip()
        if text.startswith("http"):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            cleaned = re.sub(r"^https?://", "", text).rstrip("/")
            if cleaned:
                self.host = cleaned
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _decode_body(self, content, headers):
        if isinstance(content, (bytes, bytearray)):
            raw = bytes(content)
        else:
            raw = str(content or "").encode("utf-8", "ignore")
        enc = ""
        for key, value in (headers or {}).items():
            if str(key).lower() == "content-encoding":
                enc = str(value).lower()
                break
        if raw.startswith(b"\x1f\x8b") or enc == "gzip":
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        elif enc == "deflate":
            try:
                raw = zlib.decompress(raw)
            except Exception:
                try:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                except Exception:
                    pass
        return raw.decode("utf-8", errors="ignore")

    def _build_url(self, host, path, params, catalog):
        client = self.CLIENT_CATALOG if catalog else self.CLIENT
        merged = dict(params)
        for k, v in client:
            if k not in merged:
                merged[k] = v
        pairs = []
        for k, v in merged.items():
            pairs.append(quote(str(k), safe="") + "=" + quote(str(v), safe=""))
        if path.startswith("/"):
            base = "https://" + host + path
        else:
            base = "https://" + host + "/aweme/v1/series/" + path
        return base + "?" + "&".join(pairs)

    def _raw_get(self, host, path, params, catalog):
        url = self._build_url(host, path, params, catalog)
        headers = {
            "User-Agent": self.UA_API,
            "Referer": self.SITE + "/",
            "X-Requested-With": "XMLHttpRequest",
            "Accept-Encoding": "gzip, deflate"
        }
        try:
            resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3, "cookie": True})
        except Exception:
            raise _TransportError("unreachable")
        if not isinstance(resp, dict) or resp.get("error"):
            raise _TransportError("unreachable")
        try:
            status = int(resp.get("code") or 0)
        except Exception:
            status = 0
        if status == 0:
            raise _TransportError("unreachable")
        if status < 200 or status >= 300:
            raise ValueError("douyin http %s" % status)
        text = self._decode_body(resp.get("content"), resp.get("headers"))
        try:
            data = json.loads(text)
        except Exception:
            raise ValueError("douyin bad json")
        if not isinstance(data, dict) or data.get("status_code") != 0:
            code = data.get("status_code") if isinstance(data, dict) else None
            raise ValueError("douyin status_code %s" % code)
        return data

    def _probe_host(self, host):
        try:
            self._raw_get(host, "billboard/", {"billboard_type": 1001, "count": 1, "offset": 0}, False)
            return True
        except Exception:
            return False

    def _race_hosts(self):
        for h in self.DEFAULT_HOSTS:
            if self._probe_host(h):
                self.host = h
                return h
        raise _TransportError("no host")

    def _get_host(self):
        if self.host:
            return self.host
        return self._race_hosts()

    def _api(self, path, params, catalog=False):
        host = self._get_host()
        try:
            return self._raw_get(host, path, params, catalog)
        except _TransportError:
            self.host = ""
            host = self._race_hosts()
            return self._raw_get(host, path, params, catalog)

    def _clean(self, value):
        return re.sub(r"<[^>]*>", "", str(value if value is not None else "")).strip()

    def _is_sid(self, v):
        return isinstance(v, str) and re.match(r"^\d{1,24}$", v) is not None

    def _first_url(self, img):
        lst = []
        if isinstance(img, dict) and isinstance(img.get("url_list"), list):
            lst = img["url_list"]
        for u in lst:
            if isinstance(u, str) and re.match(r"^https://[^\s]+$", u):
                return u
        return ""

    def _tidy_title(self, name):
        t = self._clean(name)
        t = re.sub(r"^(?:合集|短剧)\s*[·：:]\s*", "", t)
        m = re.match(r"^《(.*)》$", t)
        if m:
            t = m.group(1)
        return t

    def _stats(self, info):
        st = (info or {}).get("stats") or {}
        try:
            total = int(st.get("total_episode") or 0)
        except Exception:
            total = 0
        try:
            updated = int(st.get("updated_to_episode") or 0)
        except Exception:
            updated = 0
        return total, updated

    def _card_of(self, info):
        if not isinstance(info, dict):
            return None
        sid = info.get("series_id")
        sid = str(sid) if sid is not None else ""
        if not self._is_sid(sid) or not self._clean(info.get("series_name")):
            return None
        total, updated = self._stats(info)
        if total > 0 and updated >= total:
            ep_text = "全%s集" % total
        elif updated > 0:
            ep_text = "更新至%s集" % updated
        else:
            ep_text = ""
        return {
            "vod_id": sid,
            "vod_name": self._tidy_title(info.get("series_name")),
            "vod_pic": self._first_url(info.get("cover_url")),
            "vod_remarks": format_remarks(self.brandName, ep_text),
            "style": {"type": "rect", "ratio": 0.67}
        }

    def _cards_of(self, lst):
        out = []
        seen = set()
        for info in (lst if isinstance(lst, list) else []):
            card = self._card_of(info)
            if card and card["vod_id"] not in seen:
                seen.add(card["vod_id"])
                out.append(card)
        return out

    def _more_flag(self, v):
        if isinstance(v, bool):
            return v
        if v in (0, 1):
            return bool(v)
        return False

    def _walk_pages(self, page, fetch_page):
        offset = 0
        for cur in range(1, page + 1):
            items, more, next_offset = fetch_page(offset)
            if cur == page:
                return items
            if not more:
                return []
            if not isinstance(next_offset, int) or next_offset <= offset:
                return []
            offset = next_offset
        return []

    def _hot_fetch(self, offset):
        data = self._api("billboard/", {"billboard_type": 1001, "count": 15, "offset": offset})
        if not isinstance(data.get("series_infos"), list):
            raise ValueError("douyin billboard shape")
        return self._cards_of(data["series_infos"]), self._more_flag(data.get("has_more")), data.get("offset")

    def _feed_fetch(self, ctype, offset):
        params = {"offset": offset, "count": 16}
        if ctype:
            params["content_type"] = ctype
        data = self._api("card/feed/", params)
        if not isinstance(data.get("card_list"), list):
            raise ValueError("douyin feed shape")
        infos = []
        for row in data["card_list"]:
            if isinstance(row, dict) and row.get("series"):
                infos.append(row["series"])
        return self._cards_of(infos), self._more_flag(data.get("has_more")), data.get("offset")

    def _filter_rows(self):
        rows = []
        for key, name, param, default, options in self.FILTER_DEFS:
            values = []
            for v, n in options:
                values.append({"n": n, "v": v})
            rows.append({"key": key, "name": name, "init": default, "value": values})
        return rows

    def homeContent(self, filter):
        classes = [
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            {"type_id": "hot", "type_name": "官方热榜"},
            {"type_id": "manga", "type_name": "动漫漫剧"},
            {"type_id": "latest", "type_name": "最新上新"},
            {"type_id": "catalog", "type_name": "筛选剧库"},
            {"type_id": "discover", "type_name": "分类短剧"}
        ]
        result = {"class": classes}
        if filter:
            rows = self._filter_rows()
            result["filters"] = {
                "manga": rows,
                "latest": rows,
                "catalog": rows,
                "discover": [{
                    "key": "ctype", "name": "分类", "init": "",
                    "value": [{"n": n, "v": v} for v, n in self.LIST_CATS]
                }]
            }
        return result

    def homeVideoContent(self):
        try:
            items, _, _ = self._feed_fetch("", 0)
            return {"list": items}
        except Exception:
            return {"list": []}

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return min(page, 100)

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _listing(self, items, page):
        if not items:
            return self._empty(page)
        return {"list": items, "page": page, "pagecount": page + 1, "limit": PAGE_SIZE, "total": 0}

    def _build_conditions(self, tab_id, filters):
        cond = {"content_type": 0, "charge_type": 0}
        f = filters if isinstance(filters, dict) else {}
        for key, name, param, default, options in self.FILTER_DEFS:
            v = f.get(key)
            if v is None or v == "":
                if tab_id == "manga" and key == "form":
                    v = "602"
                elif tab_id == "latest" and key == "sort":
                    v = "2"
                else:
                    v = default
            v = str(v)
            valid = set(o[0] for o in options)
            if v not in valid:
                v = default
            cond[param] = int(v)
        return cond

    def _catalog_fetch_into(self, tab_id, filters, page):
        cond = self._build_conditions(tab_id, filters)
        cond_json = json.dumps(cond, separators=(",", ":"), ensure_ascii=False)
        state_key = tab_id + "_" + str(hash(cond_json) & 0xFFFFFFFF)
        st = self.catState.get(state_key)
        if not st:
            st = {"offset": 0, "seen": [], "pages": [], "ended": False}
            self.catState[state_key] = st
        while len(st["pages"]) < page and not st["ended"]:
            filled = False
            for scan in range(10):
                data = self._api("card/feed/", {
                    "offset": st["offset"], "count": 16, "content_type": cond["content_type"],
                    "conditions": cond_json, "scene": "use_mfs_data_scene",
                    "request_scene": 4, "request_type": 2
                }, catalog=True)
                if not isinstance(data.get("card_list"), list):
                    raise ValueError("douyin catalog shape")
                more = self._more_flag(data.get("has_more"))
                infos = []
                for row in data["card_list"]:
                    if isinstance(row, dict) and row.get("series"):
                        infos.append(row["series"])
                items = []
                for card in self._cards_of(infos):
                    if card["vod_id"] not in st["seen"]:
                        st["seen"].append(card["vod_id"])
                        items.append(card)
                st["offset"] = data.get("offset")
                if items or not more:
                    st["pages"].append(items)
                    st["ended"] = not more
                    filled = True
                    break
            if not filled:
                raise ValueError("douyin catalog no match in 10 scans")
            if len(st["seen"]) > 3000:
                st["seen"] = st["seen"][-3000:]
        if page - 1 < len(st["pages"]):
            return st["pages"][page - 1]
        return []

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cid = str(tid or "hot")
        f = extend if isinstance(extend, dict) else {}
        try:
            if cid == "hot":
                items = self._walk_pages(page, self._hot_fetch)
            elif cid == "discover":
                ctype = str(f.get("ctype") or "")
                valid = set(v for v, n in self.LIST_CATS)
                if ctype not in valid:
                    ctype = ""
                items = self._walk_pages(page, lambda off: self._feed_fetch(ctype, off))
            elif cid in ("manga", "latest", "catalog"):
                items = self._catalog_fetch_into(cid, f, page)
            else:
                return self._empty(page)
        except Exception:
            return self._empty(page)
        return self._listing(items, page)

    def _series_info(self, sid):
        data = self._api("detail/", {"series_id": sid, "source": "playlet"})
        info = data.get("series_info") if isinstance(data, dict) else None
        if not isinstance(info, dict) or str(info.get("series_id")) != sid or not self._clean(info.get("series_name")):
            raise ValueError("douyin series invalid")
        return info

    def _input_id(self, value):
        text = self._clean(value)
        if self._is_sid(text):
            return text
        m = re.match(r"^https://(?:www\.)?douyin\.com/series\?(?:[^#\s]*&)?series_id=(\d{1,24})(?:[&#]|$)", text)
        if not m:
            m = re.match(r"^https://www\.iesdouyin\.com/share/playlet/detail/(\d{1,24})/(\?(?:[^\s]*))?$", text)
        if m:
            return m.group(1)
        raise ValueError("douyin bad id input")

    def _search_chunk(self, keyword, offset):
        data = self._api("/web/api/medium/search/", {"keyword": keyword, "count": 10, "offset": offset})
        if not isinstance(data.get("search_list"), list):
            raise ValueError("douyin search shape")
        more = self._more_flag(data.get("has_more"))
        candidates = []
        seen_c = set()
        for row in data["search_list"]:
            if not isinstance(row, dict) or row.get("type") != 17:
                continue
            rid = str(row.get("id") or "")
            if not self._is_sid(rid) or not self._clean(row.get("name")):
                raise ValueError("douyin search row invalid")
            if rid in seen_c:
                continue
            seen_c.add(rid)
            candidates.append(row)
        items = []
        seen_s = set()
        for cand in candidates:
            reply = self._api("/aweme/v1/medium/get/united/anchor/info/", {
                "cid": cand["id"], "united_source": "true", "is_lite_request": "false"
            })
            medium = reply.get("medium") if isinstance(reply, dict) else None
            info = medium.get("medium_info") if isinstance(medium, dict) else None
            if not isinstance(info, dict) or str(info.get("id")) != str(cand["id"]) or info.get("type") != 17 or not self._clean(info.get("name")):
                raise ValueError("douyin anchor mismatch")
            sources = []
            psl = medium.get("play_source_list")
            if isinstance(psl, dict) and isinstance(psl.get("sources"), list):
                sources = psl["sources"]
            for src in sources:
                if not isinstance(src, dict) or src.get("source_id") != 7:
                    continue
                sid = str(src.get("playlet_id") or "")
                if not self._is_sid(sid):
                    raise ValueError("douyin playlet id invalid")
                eps = info.get("episodes")
                if isinstance(eps, int) and eps > 0:
                    ep_text = "共%s集" % eps
                else:
                    ep_text = "官方短剧"
                if sid in seen_s:
                    continue
                seen_s.add(sid)
                items.append({
                    "vod_id": sid,
                    "vod_name": self._tidy_title(info.get("name")),
                    "vod_pic": self._first_url(info.get("poster")) or self._first_url(cand.get("poster")),
                    "vod_remarks": format_remarks(self.brandName, ep_text),
                    "style": {"type": "rect", "ratio": 0.67}
                })
        return items, more, data.get("offset")

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = self._clean(key)
        if not keyword:
            return self._empty(page)
        if self._is_sid(keyword) or re.match(r"^https?://", keyword):
            if page > 1:
                return self._empty(page)
            try:
                info = self._series_info(self._input_id(keyword))
                card = self._card_of(info)
            except Exception:
                return self._empty(page)
            return self._listing([card] if card else [], page)
        if len(keyword) > 100:
            return self._empty(page)
        st = self.searchState.get(keyword)
        if not st:
            st = {"offset": 0, "pages": [], "ended": False}
            self.searchState[keyword] = st
        try:
            while len(st["pages"]) < page and not st["ended"]:
                filled = False
                for scan in range(5):
                    items, more, next_offset = self._search_chunk(keyword, st["offset"])
                    st["offset"] = next_offset
                    if items or not more:
                        st["pages"].append(items)
                        st["ended"] = not more
                        filled = True
                        break
                if not filled:
                    st["pages"].append([])
                    st["ended"] = True
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        except Exception:
            return self._empty(page)
        items = st["pages"][page - 1] if page - 1 < len(st["pages"]) else []
        return self._listing(items, page)

    def _is_encrypted(self, row):
        evd = (row or {}).get("ent_video_detail") or {}
        return evd.get("is_ent_encrypt_video") is True

    def _fetch_directory(self, sid):
        info = self._series_info(sid)
        total, updated = self._stats(info)
        eps_map = {}
        ids = set()
        cursor = 0
        for p in range(250):
            data = self._api("aweme/", {
                "series_id": sid, "cursor": cursor, "count": 100,
                "pull_type": 2, "scene": "default", "source": "playlet"
            })
            rows = data.get("aweme_list")
            if not isinstance(rows, list) or not rows:
                raise ValueError("douyin directory incomplete")
            more = self._more_flag(data.get("has_more"))
            for row in rows:
                basic = (row or {}).get("series_basic_info") or {}
                if basic.get("series_id") is not None and str(basic.get("series_id")) != sid:
                    raise ValueError("douyin episode series mismatch")
                spi = (row or {}).get("series_play_info") or {}
                ep = spi.get("series_aweme_index")
                if not isinstance(ep, int) or ep < 1 or (updated > 0 and ep > updated):
                    raise ValueError("douyin episode index invalid")
                aweme_id = str((row or {}).get("aweme_id") or "")
                if not self._is_sid(aweme_id):
                    raise ValueError("douyin aweme id invalid")
                if ep in eps_map or aweme_id in ids:
                    raise ValueError("douyin duplicate episode")
                ids.add(aweme_id)
                eps_map[ep] = {"ep": ep, "awemeId": aweme_id, "enc": 1 if self._is_encrypted(row) else 0}
            if not more:
                break
            nxt = data.get("max_cursor")
            if not isinstance(nxt, int) or nxt <= cursor:
                raise ValueError("douyin directory cursor stuck")
            cursor = nxt
        episodes = [eps_map[k] for k in sorted(eps_map.keys())]
        return {
            "sid": sid,
            "title": self._tidy_title(info.get("series_name")),
            "poster": self._first_url(info.get("cover_url")),
            "summary": self._clean(info.get("desc")),
            "total": total,
            "updated": updated,
            "episodes": episodes
        }

    def _get_directory(self, sid):
        if sid in self.dirCache:
            return self.dirCache[sid]
        d = self._fetch_directory(sid)
        self.dirCache[sid] = d
        return d

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        host = self.host or self.DEFAULT_HOSTS[0]
        return [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: https://%s" % host,
            rule
        ]

    def _summary_banned(self, text):
        t = str(text or "")
        if "导演" in t:
            return True
        if "解析汇聚" in t:
            return True
        if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", t):
            return True
        return False

    def _summary_field(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _build_content(self, desc, title, cat_name, source_name, vid, related_names):
        lines = self._brand_block()
        body = ""
        if desc:
            kept = []
            for raw_line in str(desc).splitlines():
                clean = re.sub(r"\s+", " ", str(raw_line or "")).strip()
                if clean and not self._summary_banned(clean):
                    kept.append(clean)
            body = re.sub(r"\s+", " ", " ".join(kept)).strip()
            if self._summary_banned(body):
                body = ""
        if not body:
            parts = []
            title_f = self._summary_field(title)
            if title_f:
                parts.append("标题：" + title_f)
            cat_f = self._summary_field(cat_name)
            if cat_f:
                parts.append("分类：" + cat_f)
            src_f = self._summary_field(source_name)
            if src_f:
                parts.append("片源：" + src_f)
            vid_f = self._summary_field(vid)
            if vid_f:
                parts.append("编号：" + vid_f)
            names = []
            for rn in (related_names or [])[:6]:
                nf = self._summary_field(rn)
                if nf:
                    names.append(nf)
            if names:
                parts.append("相关推荐：" + "、".join(names))
            while parts and self._summary_banned(" · ".join(parts)):
                parts.pop()
            body = " · ".join(parts)
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _detail(self, raw_id):
        sid = str(raw_id or "")
        if not self._is_sid(sid):
            raise ValueError("视频 ID 无效")
        d = self._get_directory(sid)
        playable = [e for e in d["episodes"] if not e["enc"]]
        if not playable:
            raise ValueError("暂无可播放集数")
        parts = []
        for e in playable:
            value = json.dumps({"sid": sid, "ep": e["ep"]}, separators=(",", ":"))
            ep_name = ("第%s集" % e["ep"]).replace("$", " ").replace("#", " ").strip()
            parts.append("%s$%s" % (ep_name, value))
        total, updated = d["total"], d["updated"]
        if total > 0 and updated >= total:
            ep_text = "全%s集" % total
        elif updated > 0:
            ep_text = "更新至%s集" % updated
        else:
            ep_text = ""
        notes = []
        if updated > 0 and len(d["episodes"]) < updated:
            notes.append("官方目录暂缺部分集数，已展示其余%s集并保留原集号" % len(d["episodes"]))
        if len(playable) < len(d["episodes"]):
            note = "官方已更新%s集，当前可播%s集（其余为加密集，需解密后端支持）"
            notes.append(note % (len(d["episodes"]), len(playable)))
        remark_meta = ep_text
        if notes:
            note_text = "；".join(notes)
            remark_meta = (ep_text + "；" + note_text) if ep_text else note_text
        vod = {
            "vod_id": sid,
            "vod_name": d["title"],
            "vod_pic": d["poster"],
            "vod_bg": d["poster"],
            "vod_background": d["poster"],
            "vod_banner": d["poster"],
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, remark_meta),
            "vod_content": self._build_content(d["summary"], d["title"], "短剧", "🦋 蝴蝶专线", sid, []),
            "vod_play_from": "🦋 蝴蝶专线",
            "vod_play_url": "#".join(parts),
            "type_name": "短剧"
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _scan_episode(self, sid, want_ep):
        cursor = 0
        for p in range(250):
            data = self._api("aweme/", {
                "series_id": sid, "cursor": cursor, "count": 100,
                "pull_type": 2, "scene": "default", "source": "playlet"
            })
            rows = data.get("aweme_list")
            if not isinstance(rows, list):
                raise ValueError("douyin directory shape")
            for row in rows:
                spi = (row or {}).get("series_play_info") or {}
                if spi.get("series_aweme_index") == want_ep:
                    basic = (row or {}).get("series_basic_info") or {}
                    if basic.get("series_id") is not None and str(basic.get("series_id")) != sid:
                        raise ValueError("douyin episode series mismatch")
                    return row
            if not self._more_flag(data.get("has_more")):
                return None
            nxt = data.get("max_cursor")
            if not isinstance(nxt, int) or nxt <= cursor:
                raise ValueError("douyin directory cursor stuck")
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            cursor = nxt
        raise ValueError("douyin directory too deep")

    def _pick_play_url(self, video):
        gears = []
        if isinstance(video, dict) and isinstance(video.get("bit_rate"), list):
            gears = video["bit_rate"]
        best = ""
        best_res = -1
        best_br = -1
        for g in gears:
            if not isinstance(g, dict):
                continue
            urls = []
            pa = g.get("play_addr")
            if isinstance(pa, dict) and isinstance(pa.get("url_list"), list):
                urls = pa["url_list"]
            u = ""
            for x in urls:
                if isinstance(x, str) and x.startswith("https://"):
                    u = x
                    break
            if not u:
                continue
            m = re.search(r"_(\d{3,4})_", str(g.get("gear_name") or ""))
            res = int(m.group(1)) if m else 0
            try:
                br = int(g.get("bit_rate") or 0)
            except Exception:
                br = 0
            if res > best_res or (res == best_res and br > best_br):
                best = u
                best_res = res
                best_br = br
        if best:
            return best
        if isinstance(video, dict):
            for key in ("play_addr", "play_addr_265", "play_addr_h264"):
                pa = video.get(key)
                lst = pa.get("url_list") if isinstance(pa, dict) else None
                for cu in (lst if isinstance(lst, list) else []):
                    if isinstance(cu, str) and cu.startswith("https://"):
                        return cu
        return ""

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        text = str(id or "")
        sid = ""
        ep = 0
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                sid = str(parsed.get("sid") or "")
                ep = int(parsed.get("ep") or 0)
        except Exception:
            pass
        if not self._is_sid(sid) or ep < 1:
            return {"parse": 0, "url": "", "msg": "播放参数无效"}
        try:
            row = self._scan_episode(sid, ep)
        except Exception:
            return {"parse": 0, "url": "", "msg": "播放地址获取失败"}
        if not row or self._is_encrypted(row):
            return {"parse": 0, "url": "", "msg": "该集暂不可播放"}
        url = self._pick_play_url(row.get("video") or {})
        if not url:
            return {"parse": 0, "url": "", "msg": "播放地址获取失败"}
        result = {"parse": 0, "url": url, "header": {"User-Agent": self.UA_PLAY, "Referer": self.SITE + "/"}}
        path = urlsplit(url).path.lower()
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
