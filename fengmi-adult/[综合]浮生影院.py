# 浮生影院 FongMi 爬虫 v1.1.0（Roman，2026-12-01）

import re
import json
from urllib.parse import quote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


class Spider(BaseSpider):
    DEFAULT_HOST = "https://tv.fushengr.cc"
    DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    BRAND = "影视"
    POSTER_RATIO = 1.78
    PAGE_SIZE = 20
    SEARCH_SIZE = 20
    TIMEOUT_MS = 8000
    MEDIA_SUFFIXES = (".m3u8", ".mp4", ".flv", ".ts", ".mkv", ".webm", ".mov")

    FALLBACK_LINES = [
        ("默认线路01", "https://d32bg2g0w9aqg4.cloudfront.net"),
        ("默认线路02", "https://vsdsq.tjacq.com"),
    ]

    CLASSES = [
        ("一手原创", "cate29"),
        ("独家热播", "cate37"),
        ("乱伦之爱", "cate17"),
        ("福利姬", "cate47"),
        ("优选UP", "cate65"),
        ("P站精选", "cate81"),
        ("国产传媒", "cate98"),
        ("日本AV", "cate113"),
        ("性癖", "cate129"),
        ("动漫", "cate138"),
        ("欧美", "cate148"),
        ("劲爆综艺", "cate162"),
    ]

    FILTER_OPTIONS = {
        "cate29": [
            ("全部", ""),
            ("御姐李老师", "cate31"),
            ("奶气草莓", "cate32"),
            ("会喷水的姐姐", "cate33"),
            ("伊藤诚", "cate34"),
            ("狠台北", "cate35"),
            ("公鸡俱乐部", "cate36"),
        ],
        "cate37": [
            ("全部", ""),
            ("颜值女神", "cate39"),
            ("探花嫖妓", "cate40"),
            ("绿帽淫妻", "cate41"),
            ("母狗性奴", "cate42"),
            ("针孔偷拍", "cate43"),
            ("野战户外", "cate44"),
            ("成人综艺", "cate45"),
            ("网红骚播", "cate46"),
        ],
        "cate17": [
            ("全部", ""),
            ("鬼父操女", "cate19"),
            ("淫母兽儿", "cate20"),
            ("嫂子诱惑", "cate21"),
            ("姐夫小姨子", "cate22"),
            ("爷孙禁忌", "cate26"),
        ],
        "cate65": [
            ("全部", ""),
            ("菠萝啤beer~", "cate67"),
            ("网红妹妹", "cate68"),
            ("香艳职场", "cate69"),
            ("捅主任", "cate70"),
            ("双生の恋", "cate71"),
            ("台湾臀后艾丽", "cate72"),
            ("粉红兔的诱惑", "cate73"),
            ("COS美少女", "cate74"),
            ("女王梨奈", "cate75"),
            ("性感小猫咪", "cate76"),
            ("宜家门", "cate77"),
            ("颜射少女", "cate78"),
            ("迷奸柚", "cate79"),
            ("拳交女皇", "cate80"),
        ],
        "cate81": [
            ("全部", ""),
            ("米胡桃", "cate83"),
            ("Andmlove", "cate84"),
            ("羞羞兔", "cate85"),
            ("Roko", "cate86"),
            ("Yominokuni", "cate87"),
            ("桃子派", "cate88"),
            ("下面有根棒棒糖", "cate89"),
            ("宝贝奶兽", "cate90"),
            ("BabyYurin", "cate91"),
            ("优咪Yumi", "cate92"),
            ("台湾兔兔", "cate93"),
            ("爱玩熊熊", "cate94"),
            ("鸡教练", "cate95"),
            ("樱桃空空", "cate96"),
            ("Miuzxc", "cate97"),
        ],
        "cate98": [
            ("全部", ""),
            ("精东影业", "cate108"),
        ],
        "cate113": [
            ("全部", ""),
            ("凌辱快感", "cate121"),
        ],
        "cate129": [
            ("全部", ""),
            ("SM调教", "cate131"),
            ("媚黑骚逼", "cate132"),
            ("强奸迷奸", "cate133"),
            ("人妖伪娘", "cate134"),
            ("百合女同", "cate135"),
            ("男男之恋", "cate136"),
            ("偷窥偷拍", "cate137"),
        ],
        "cate138": [
            ("全部", ""),
            ("王者荣耀", "cate140"),
            ("经典老片", "cate141"),
            ("禁漫里番", "cate142"),
            ("巨乳动漫", "cate143"),
            ("中文字幕", "cate144"),
            ("魔", "cate145"),
            ("原神", "cate146"),
            ("综合", "cate147"),
        ],
        "cate162": [
            ("全部", ""),
            ("性爱自修室", "cate164"),
            ("突袭女优家", "cate165"),
            ("淫娃培训营", "cate166"),
            ("淫欲游戏王", "cate167"),
            ("情趣K歌房", "cate168"),
            ("乱伦家庭", "cate169"),
        ],
    }

    def __init__(self):
        super(Spider, self).__init__()
        self.host = self.DEFAULT_HOST

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend:
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        custom = ""
        if isinstance(cfg, dict):
            custom = str(cfg.get("host", "") or "").strip()
        if custom and custom.startswith("http"):
            self.host = custom.rstrip("/")
        else:
            self.host = self.DEFAULT_HOST
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        return (".m3u8" in low) or (".mp4" in low) or (".flv" in low) or (".mpd" in low)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        return None

    def _fetch(self, url, referer=None):
        headers = {
            "User-Agent": self.DEFAULT_UA,
            "Referer": referer or (self.host + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        try:
            resp = self.net.req(url, {
                "headers": headers,
                "timeout": self.TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return -1, ""
        if not isinstance(resp, dict):
            return -1, ""
        if resp.get("error"):
            return -1, ""
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            text = raw
        elif isinstance(raw, (bytes, bytearray)):
            text = bytes(raw).decode("utf-8", "replace")
        else:
            text = ""
        code = resp.get("code", -1)
        try:
            code = int(code)
        except Exception:
            code = -1
        return code, text

    def _unescape_html(self, s):
        out = str(s or "")
        out = out.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        out = out.replace("&quot;", '"')
        out = re.sub(r"&#0?39;", "'", out)
        out = out.replace("&nbsp;", " ")
        out = re.sub(r"&#(\d+);", lambda m: chr(int(m.group(1))), out)
        return out

    def _clean_label(self, s):
        out = self._unescape_html(re.sub(r"<[^>]+>", "", str(s or "")))
        out = re.sub(r"[\r\n\t]+", " ", out)
        out = re.sub(r"\s+", " ", out)
        return out.strip()

    def _abs_url(self, u):
        u = str(u or "").strip()
        if not u:
            return ""
        if u.startswith("//"):
            return "https:" + u
        if u.startswith("/"):
            return self.host + u
        return u

    def _poster_url(self, raw_pic):
        if not raw_pic:
            return ""
        p = self._abs_url(raw_pic)
        p = re.sub(r"^(https?):/(?!/)", r"\1://", p, flags=re.I)
        return p

    def _format_poster(self, raw_pic):
        p = self._poster_url(raw_pic)
        if not p.startswith("http"):
            return p
        return p + "@" + "Referer=" + quote(self.host + "/", safe="!*'()") + "&" + "User-Agent=" + quote(self.DEFAULT_UA, safe="!*'()")

    def _format_remarks(self, meta):
        m = self._clean_label(meta or "").replace("$", "").replace("#", "")
        if not m:
            return self.BRAND
        return self.BRAND + " | " + m

    def _parse_cards(self, html):
        items = []
        if not html:
            return items
        seen = set()
        for m in re.finditer(r'(<a\b[^>]*href=["\'][^"\']*?/video/(\d+)/?["\'][^>]*>)([\s\S]*?)</a>', html, re.I):
            vod_id = m.group(2)
            if vod_id in seen:
                continue
            tag = m.group(1)
            inner = m.group(3)
            name = ""
            am = re.search(r'aria-label=["\']([^"\']+)["\']', tag, re.I)
            if am:
                name = am.group(1).strip()
            if not name:
                tm = re.search(r'title=["\']([^"\']+)["\']', tag, re.I)
                if tm:
                    name = tm.group(1).strip()
            if not name:
                gm = re.search(r'<(?:strong|em|h\d+)[^>]*>(.*?)</(?:strong|em|h\d+)>', inner, re.I | re.S)
                if gm:
                    name = gm.group(1).strip()
            if not name:
                alm = re.search(r'alt=["\']([^"\']+)["\']', inner, re.I)
                if alm:
                    name = alm.group(1).strip()
            if not name:
                continue
            name = self._clean_label(name)
            pic = ""
            dm = re.search(r'data-src=["\']([^"\']+)["\']', inner, re.I)
            if dm:
                pic = dm.group(1).strip()
            else:
                sm = re.search(r'src=["\']([^"\']+)["\']', inner, re.I)
                if sm and "loading.gif" not in sm.group(1):
                    pic = sm.group(1).strip()
            dur = ""
            durm = re.search(r'class=["\'][^"\']*duration[^"\']*["\'][^>]*>(.*?)</span>', inner, re.I | re.S)
            if durm:
                dur = self._clean_label(durm.group(1))
            seen.add(vod_id)
            items.append({
                "vod_id": vod_id,
                "vod_name": name,
                "vod_pic": self._format_poster(pic),
                "vod_remarks": self._format_remarks(dur),
                "style": {
                    "type": "rect",
                    "ratio": self.POSTER_RATIO,
                },
            })
        return items

    def homeContent(self, filter):
        classes = []
        for name, cid in self.CLASSES:
            classes.append({
                "type_id": cid,
                "type_name": name,
            })
        result = {
            "class": classes,
        }
        if filter:
            filters = {}
            for _name, cid in self.CLASSES:
                opts = self.FILTER_OPTIONS.get(cid) or []
                if not opts:
                    continue
                values = []
                for n, v in opts:
                    values.append({
                        "n": n,
                        "v": v,
                    })
                filters[cid] = [
                    {
                        "key": "sub_cat",
                        "name": "细分子频道",
                        "init": "",
                        "value": values,
                    },
                ]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        status, doc = self._fetch(self.host + "/group-category/" + self.CLASSES[0][1] + "/")
        if not doc:
            return {
                "list": [],
            }
        return {
            "list": self._parse_cards(doc),
        }

    def _page_result(self, page, items, size=None):
        n = len(items)
        if size is None:
            limit = n if n else self.PAGE_SIZE
        else:
            limit = size
        if n == 0:
            return {
                "page": page,
                "pagecount": 1,
                "limit": limit,
                "total": 0,
                "list": [],
            }
        if n >= limit:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": (page - 1) * limit + n,
            "list": items,
        }

    def _to_page(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def categoryContent(self, tid, pg, filter, extend):
        page = self._to_page(pg)
        category_id = str(tid or "").strip() or self.CLASSES[0][1]
        sub = ""
        if isinstance(extend, dict):
            sub = str(extend.get("sub_cat", "") or "").strip()
        if sub:
            if page <= 1:
                path = "/category/" + sub + "/"
            else:
                path = "/category/" + sub + "/" + str(page) + "/"
        else:
            if page <= 1:
                path = "/group-category/" + category_id + "/"
            else:
                path = "/group-category/" + category_id + "/page/" + str(page) + "/"
        status, doc = self._fetch(self.host + path)
        items = self._parse_cards(doc)
        return self._page_result(page, items)

    def searchContent(self, key, quick, pg="1"):
        page = self._to_page(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result(page, [], self.SEARCH_SIZE)
        kw = quote(keyword, safe="!*'()")
        if page <= 1:
            path = "/search/" + kw + "/"
        else:
            path = "/search/" + kw + "/" + str(page) + "/"
        status, doc = self._fetch(self.host + path)
        items = self._parse_cards(doc)
        return self._page_result(page, items, self.SEARCH_SIZE)

    def _brand_block(self):
        lines = [
            "影视交流群: @channel",
            "当前主站: " + self.host,
            "━" * 28,
        ]
        return "\n".join(lines)

    def _episode_name(self, name):
        return str(name).replace("$", "_").replace("#", "_")

    def _has_detail_evidence(self, doc):
        if "__ARCHIVE_PLAYER__" in doc:
            return True
        if "相关视频" in doc:
            return True
        return False

    def _fetch_detail(self, vid):
        status, doc = self._fetch(self.host + "/video/" + vid + "/")
        if status != 200 or not doc:
            raise ValueError("未找到该影片")
        if self._has_detail_evidence(doc):
            return doc
        status, doc = self._fetch(self.host + "/video/" + vid + "/")
        if status != 200 or not doc:
            raise ValueError("未找到该影片")
        if not self._has_detail_evidence(doc):
            raise ValueError("未找到该影片")
        return doc

    def _extract_detail(self, doc, vid):
        title = "超清视频"
        tm = re.search(r"<title>(.*?)</title>", doc, re.I | re.S)
        if tm:
            cand = self._unescape_html(tm.group(1).split("-")[0].strip())
            if cand:
                title = cand
        raw_path = ""
        vod_pic = ""
        pdm = re.search(r"window\.__ARCHIVE_PLAYER__\s*=\s*(\{[\s\S]*?\});", doc)
        if pdm:
            try:
                info = json.loads(pdm.group(1))
            except Exception:
                info = None
            if isinstance(info, dict):
                raw_path = str(info.get("rawPath") or "").replace("\\/", "/")
                vod_pic = str(info.get("posterImg") or "").replace("\\/", "/")
        if not raw_path:
            dm = re.search(r"""["'](/video/[^"']+?\.m3u8)["']""", doc)
            if dm:
                raw_path = dm.group(1)
        candidates = []
        clm = re.search(r"var\s+cdn_lines\s*=\s*(['\"][\s\S]*?['\"]);", doc)
        if clm:
            try:
                raw_json = clm.group(1).strip()
                if len(raw_json) >= 2 and raw_json[0] in "'\"" and raw_json[-1] == raw_json[0]:
                    raw_json = raw_json[1:-1]
                raw_json = raw_json.replace("\\/", "/").replace('\\"', '"').replace("\\'", "'")
                parsed = json.loads(raw_json)
                if isinstance(parsed, str):
                    parsed = json.loads(parsed)
                if isinstance(parsed, list):
                    for item in parsed:
                        if not isinstance(item, dict):
                            continue
                        line_url = str(item.get("cdnLine") or "").replace("\\/", "").rstrip("/")
                        line_name = str(item.get("lineName") or "专线")
                        if line_url and (line_name, line_url) not in candidates:
                            candidates.append((line_name, line_url))
            except Exception:
                candidates = candidates
        if not candidates:
            candidates = list(self.FALLBACK_LINES)
        clean_path = ("/" + raw_path.lstrip("/")) if raw_path else ""
        lines = []
        for line_name, cdn_base in candidates:
            if clean_path:
                full = cdn_base.rstrip("/") + clean_path
            else:
                full = self.host + "/video/" + vid + "/"
            full = re.sub(r"^(https?):/(?!/)", r"\1://", full, flags=re.I)
            if clean_path:
                env = {
                    "directUrl": full,
                }
            else:
                env = {
                    "pageUrl": full,
                }
            lines.append((line_name, env))
        related = []
        ridx = doc.find("相关视频")
        if ridx >= 0:
            region = doc[ridx:]
            end = region.find("</aside>")
            if end > 0:
                region = region[:end]
            for card in self._parse_cards(region):
                if card["vod_id"] != vid:
                    related.append(card)
        return title, vod_pic, lines, related

    def _detail(self, video_id):
        raw = str(video_id or "")
        idm = re.search(r"\d+", raw)
        if not idm:
            raise ValueError("未找到该影片")
        vid = idm.group(0)
        doc = self._fetch_detail(vid)
        title, vod_pic, lines, related = self._extract_detail(doc, vid)
        poster = self._format_poster(vod_pic)
        poster_url = self._poster_url(vod_pic)
        flags = []
        ep_lines = []
        for line_name, env in lines:
            flags.append(line_name)
            eps = []
            eps.append(self._episode_name(title) + "$" + json.dumps(env, ensure_ascii=False))
            for card in related:
                eps.append(self._episode_name(card["vod_name"]) + "$" + "rel:" + card["vod_id"])
            ep_lines.append("#".join(eps))
        vod = {
            "vod_id": raw,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster_url,
            "vod_background": poster_url,
            "vod_banner": poster_url,
            "vod_remarks": self.BRAND + " | 正片直链",
            "vod_actor": "",
            "vod_director": "",
            "vod_content": self._brand_block() + "\n" + "【影片标题】" + title,
            "vod_play_from": "$$$".join(flags),
            "vod_play_url": "$$$".join(ep_lines),
        }
        return {
            "list": [vod],
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": [],
            }
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        vods = []
        for video_id in ids:
            try:
                resp = self._detail(video_id)
            except ValueError as e:
                return {
                    "list": [],
                    "msg": str(e),
                }
            vods.extend(resp.get("list", []))
        return {
            "list": vods,
        }

    def _resolve_env(self, env):
        headers = {
            "User-Agent": self.DEFAULT_UA,
            "Referer": self.host + "/",
            "Accept": "*/*",
        }
        direct = str(env.get("directUrl") or "")
        if direct:
            result = {
                "parse": 0,
                "url": direct,
                "header": headers,
            }
            path = direct.split("?")[0].split("#")[0].lower()
            if not path.endswith(self.MEDIA_SUFFIXES):
                result["format"] = "hls"
            return result
        if env.get("pageUrl"):
            return {
                "parse": 0,
                "url": "",
                "msg": "No direct stream for this item",
            }
        return {
            "parse": 0,
            "url": "",
            "msg": "Nothing to resolve",
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if raw.startswith("rel:"):
            target = raw[4:].strip()
            idm = re.search(r"\d+", target)
            vid = idm.group(0) if idm else ""
            if not vid:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "未能提取到播放地址",
                }
            try:
                doc = self._fetch_detail(vid)
            except ValueError:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "未能提取到播放地址",
                }
            _title, _pic, lines, _related = self._extract_detail(doc, vid)
            if not lines:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "未能提取到播放地址",
                }
            return self._resolve_env(lines[0][1])
        if raw.startswith("{"):
            try:
                obj = json.loads(raw)
            except Exception:
                obj = None
            if isinstance(obj, dict):
                if obj.get("notice"):
                    return {
                        "parse": 0,
                        "msg": str(obj["notice"]),
                    }
                return self._resolve_env(obj)
        return {
            "parse": 0,
            "url": "",
            "msg": "Nothing to resolve",
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"Proxy not configured",
            {},
        ]

