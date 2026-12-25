# 快感研究所 FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import gzip
import html as html_lib
import json
import re
import urllib.parse
import zlib
from urllib.parse import quote, unquote

TIMEOUT_MS = 8000

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_label(name):
    if not name:
        return ""
    c = str(name).strip()
    c = c.replace("$", "").replace("#", "").replace("|", "-")
    c = re.sub(r"\s+", " ", c)
    return c[:16]


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://www.kuaigan47.top"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.catIdMap = {
            "chuanmei": "454"
        }

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = url.lower()
        bad_marks = (
            "preview.mp4",
            "sample.mp4",
            "trailer.mp4",
            "top_banner",
            "55287.mp4",
            "native-ad",
            "stat.php"
        )
        if any(bad in low for bad in bad_marks):
            return False
        good_marks = (
            ".m3u8",
            ".mp4",
            "streamhls",
            "master.m3u8",
            ".flv",
            ".ts"
        )
        return any(k in low for k in good_marks)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _fetch(self, target_url, referer=""):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "bytes": b"",
                "err": "",
                "final_url": ""
            }
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "application/json, text/html, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(
                    target_url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3
                    }
                )
            except Exception as e:
                last_err = str(e)
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": target_url
                }
            if resp.get("error"):
                last_err = str(resp.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "bytes": b"",
                    "err": last_err,
                    "final_url": target_url
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
                if not enc:
                    enc = headers_out.get("content-encoding", "") or ""
                if isinstance(enc, list):
                    enc = enc[0] if enc else ""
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
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            if code in (451, 403, 429) and attempt == 0:
                last_err = "HTTP %s" % code
                continue
            if not 200 <= code < 300:
                return {
                    "code": code,
                    "text": text,
                    "bytes": b"",
                    "err": "HTTP %s" % code,
                    "final_url": target_url
                }
            return {
                "code": code,
                "text": text,
                "bytes": raw,
                "err": "",
                "final_url": target_url
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": target_url
        }

    def _get_category_id(self, slug):
        if slug in self.catIdMap:
            return self.catIdMap[slug]
        cat_page_url = "%s/category/%s/" % (self.siteUrl, slug)
        res = self._fetch(cat_page_url)
        html = res.get("text", "")
        m = re.search(r'data-category-id=["\'](\d+)["\']', html)
        if m:
            cat_id = m.group(1).strip()
            self.catIdMap[slug] = cat_id
            return cat_id
        return ""

    def _build_filter_group(self, key_name, label_name, tags_list):
        opts = [
            {
                "n": "全部",
                "v": ""
            }
        ]
        for t in tags_list:
            opts.append(
                {
                    "n": t,
                    "v": t
                }
            )
        return {
            "key": key_name,
            "name": label_name,
            "init": "",
            "value": opts
        }

    def homeContent(self, filter):
        classes = [
            {
                "type_name": "国产传媒",
                "type_id": "chuanmei"
            },
            {
                "type_name": "探花交友",
                "type_id": "tanhua"
            },
            {
                "type_name": "网曝黑料",
                "type_id": "heiliao"
            },
            {
                "type_name": "绿帽出轨",
                "type_id": "lvmao"
            },
            {
                "type_name": "国产乱伦",
                "type_id": "gcluanlun"
            },
            {
                "type_name": "主播自拍",
                "type_id": "zhubo"
            },
            {
                "type_name": "户外露出",
                "type_id": "huwai"
            },
            {
                "type_name": "福利姬",
                "type_id": "fuliji"
            },
            {
                "type_name": "中文字幕",
                "type_id": "zhongwen"
            },
            {
                "type_name": "无码破解",
                "type_id": "wuma"
            },
            {
                "type_name": "熟女人妻",
                "type_id": "renqi"
            },
            {
                "type_name": "巨乳美乳",
                "type_id": "juru"
            },
            {
                "type_name": "少女萝莉",
                "type_id": "luoli"
            },
            {
                "type_name": "强奸乱伦",
                "type_id": "qiangjian"
            },
            {
                "type_name": "SM调教",
                "type_id": "smtiaojiao"
            },
            {
                "type_name": "VR视角",
                "type_id": "vr"
            },
            {
                "type_name": "剧情演绎",
                "type_id": "juqing"
            },
            {
                "type_name": "制服诱惑",
                "type_id": "zhifu"
            },
            {
                "type_name": "欧美视频",
                "type_id": "oumei"
            },
            {
                "type_name": "成人动漫",
                "type_id": "dongman"
            },
            {
                "type_name": "三级伦理",
                "type_id": "lunli"
            },
            {
                "type_name": "AI换脸",
                "type_id": "huanlian"
            },
            {
                "type_name": "AV解说",
                "type_id": "jieshuo"
            },
            {
                "type_name": "女同性恋",
                "type_id": "nvtong"
            }
        ]
        filters = {}
        if filter:
            role_tags = [
                "探花",
                "学生",
                "人妻",
                "老师",
                "少妇",
                "阿姨",
                "学妹",
                "护士",
                "空姐",
                "校花",
                "姐姐",
                "女友",
                "主播",
                "技师",
                "足浴店",
                "妈妈",
                "闺蜜",
                "老婆",
                "同事",
                "处女",
                "母子",
                "兄妹",
                "父女",
                "熟女",
                "萝莉",
                "少女",
                "妹妹",
                "女上司",
                "按摩师",
                "女神",
                "秘书",
                "美容师",
                "后妈",
                "丈母娘",
                "儿媳",
                "女仆",
                "兔女郎",
                "外围",
                "楼凤",
                "绿茶",
                "厂妹",
                "模特",
                "嫩模",
                "保姆",
                "辅导员",
                "伴娘"
            ]
            action_tags = [
                "乱伦",
                "调教",
                "绿帽",
                "偷情",
                "勾引",
                "乳交",
                "内射",
                "颜射",
                "口爆",
                "双飞",
                "强推",
                "吞精",
                "出轨",
                "多p",
                "深喉",
                "自慰",
                "打飞机",
                "嫖娼",
                "失禁",
                "足交",
                "露出",
                "户外",
                "偷拍",
                "野战",
                "约炮",
                "面试",
                "潜规则",
                "强制",
                "按摩",
                "骑乘",
                "3p",
                "口交",
                "淫语",
                "凌辱",
                "跳蛋",
                "轮奸",
                "潮吹",
                "羞耻",
                "迷奸",
                "下药",
                "灌醉",
                "仙人跳",
                "绿奴",
                "字母圈",
                "冰火",
                "毒龙",
                "门事件",
                "裸贷",
                "磕炮",
                "连麦"
            ]
            body_tags = [
                "巨乳",
                "长腿",
                "美乳",
                "丰满",
                "大奶",
                "大屁股",
                "蜜桃臀",
                "娇小",
                "翘臀",
                "苗条",
                "白嫩",
                "微胖",
                "高挑",
                "粉嫩",
                "肥臀",
                "紧致",
                "平乳",
                "爆乳",
                "e奶",
                "美臀",
                "巨臀",
                "孕妇",
                "无毛",
                "一线天",
                "名器",
                "极品",
                "骨感",
                "水多",
                "紧逼",
                "黑木耳",
                "蝴蝶唇",
                "白虎",
                "反差"
            ]
            cloth_tags = [
                "黑丝",
                "JK",
                "眼镜",
                "丝袜",
                "蕾丝",
                "女仆",
                "白丝",
                "双马尾",
                "肉丝",
                "高跟",
                "瑜伽裤",
                "短裙",
                "免脱",
                "兔女郎",
                "紧身裤",
                "包臀裙",
                "开档",
                "吊带袜",
                "丁字裤",
                "情趣内衣",
                "校服",
                "内裤",
                "紧身裙",
                "泳装",
                "迷你裙",
                "长靴",
                "制服",
                "旗袍",
                "运动服",
                "汉服",
                "厂服",
                "护士服",
                "空姐服",
                "吊带",
                "网袜",
                "渔网袜",
                "职业装",
                "睡衣",
                "肚兜"
            ]
            scene_tags = [
                "酒店",
                "浴室",
                "车载",
                "教室",
                "办公室",
                "厕所",
                "电梯",
                "公园",
                "电影院",
                "宿舍",
                "医院",
                "阳台",
                "公交车",
                "地铁",
                "更衣室",
                "出租屋",
                "宾馆",
                "民宿",
                "车震",
                "野外",
                "楼梯间",
                "KTV",
                "会所",
                "洗浴中心",
                "按摩店",
                "试衣间",
                "网吧",
                "厂房",
                "库房",
                "厨房"
            ]
            filter_template = [
                {
                    "key": "sort",
                    "name": "排序",
                    "init": "latest",
                    "value": [
                        {
                            "n": "最新",
                            "v": "latest"
                        },
                        {
                            "n": "热门",
                            "v": "daily"
                        }
                    ]
                },
                self._build_filter_group("role", "角色", role_tags),
                self._build_filter_group("action", "行为", action_tags),
                self._build_filter_group("body", "身材", body_tags),
                self._build_filter_group("cloth", "服饰", cloth_tags),
                self._build_filter_group("scene", "场景", scene_tags)
            ]
            for c in classes:
                filters[c["type_id"]] = filter_template
        result = {
            "class": classes
        }
        if filter:
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        return {
            "list": []
        }

    def _resolve_cover(self, cover):
        cover = str(cover or "").strip()
        if cover and cover.startswith("//"):
            cover = "https:" + cover
        elif cover and cover.startswith("/"):
            cover = self.siteUrl + cover
        return cover

    def _parse_cards(self, raw_list):
        cards = []
        for item in raw_list:
            raw_url = item.get("url", "")
            title = item.get("title", "")
            cover = self._resolve_cover(item.get("cover_image_url", ""))
            cards.append(
                {
                    "vod_id": raw_url,
                    "vod_name": html_lib.unescape(title),
                    "vod_pic": cover,
                    "vod_remarks": format_remarks("影视", "正片"),
                    "style": {
                        "type": "rect",
                        "ratio": 1.78
                    }
                }
            )
        return cards

    def categoryContent(self, tid, pg, filter, extend):
        del filter
        slug = str(tid).strip("/")
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        ext = extend or {}
        sort = ext.get("sort", "latest")
        if not sort:
            sort = "latest"
        active_tags = []
        for tag_key in ("role", "action", "body", "cloth", "scene"):
            v = str(ext.get(tag_key, "") or "").strip()
            if v:
                active_tags.append(v)
        cat_id = self._get_category_id(slug)
        if not cat_id:
            return {
                "page": page,
                "pagecount": 1,
                "limit": 20,
                "total": 0,
                "list": []
            }
        api_url = "%s/factory/api/category.php?id=%s&field=category_id&sort=%s&page=%s" % (
            self.siteUrl,
            cat_id,
            quote(sort),
            page
        )
        for t in active_tags:
            api_url += "&tags[]=" + quote(t)
        res = self._fetch(
            api_url,
            referer="%s/category/%s/" % (self.siteUrl, slug)
        )
        cards = []
        pagecount = 1
        total = 0
        limit = 20
        try:
            data_json = json.loads(res.get("text", ""))
            if data_json.get("status") == "success":
                raw_list = data_json.get("data", [])
                pagination = data_json.get("pagination", {})
                total = int(pagination.get("totalHits", 0))
                limit = int(pagination.get("limit", 20))
                if limit <= 0:
                    limit = 20
                pagecount = (total + limit - 1) // limit if total > 0 else 1
                cards = self._parse_cards(raw_list)
        except Exception:
            pass
        return {
            "page": page,
            "pagecount": max(1, pagecount),
            "limit": limit,
            "total": total,
            "list": cards
        }

    def _extract_play_stream(self, html, page_url):
        m3u8_links = re.findall(r'https?://(?:(?!localhost|127\.0\.0\.1)[^\s"\'\$<>])+\.m3u8[^\s"\'\$<>]*', html)
        if m3u8_links:
            return m3u8_links[0].replace("\\u002F", "/").replace("\\/", "")
        mp4_links = re.findall(r'https?://(?:(?!localhost|127\.0\.0\.1)[^\s"\'\$<>])+\.mp4[^\s"\'<>]*', html)
        if mp4_links:
            return mp4_links[0]
        iframe_m = re.search(r'<iframe[^>]+src=["\']([^"\']+)["\']', html, re.I)
        if iframe_m:
            cand = iframe_m.group(1).strip()
            if cand.startswith("//"):
                cand = "https:" + cand
            elif not cand.startswith("http"):
                cand = urllib.parse.urljoin(self.siteUrl, cand)
            return cand
        return page_url

    def _extract_poster(self, html):
        og_m = re.search(r'property="og:image"[^>]*content="([^"]+)"', html)
        if og_m:
            return self._resolve_cover(html_lib.unescape(og_m.group(1).strip()))
        video_m = re.search(r'<video[^>]*poster="([^"]+)"', html, re.I)
        if video_m:
            return self._resolve_cover(html_lib.unescape(video_m.group(1).strip()))
        cover_m = re.search(r'(/uploads/covers/[^\s"\'<>]+)', html)
        if cover_m:
            return self._resolve_cover(cover_m.group(1).strip())
        return ""

    def _extract_category_name(self, html):
        crumb_idx = html.find("breadcrumb")
        if crumb_idx < 0:
            return ""
        segment = html[crumb_idx:crumb_idx + 4000]
        links = re.findall(r'href="/category/[a-z]+/"[^>]*>([^<]{1,30})<', segment)
        names = []
        for name in links:
            cleaned = html_lib.unescape(name).strip()
            if cleaned:
                names.append(cleaned)
        if names:
            return names[-1]
        return ""

    def _detail(self, video_id):
        raw_id = str(video_id)
        detail_url = raw_id
        if not detail_url.startswith("http"):
            detail_url = self.siteUrl + ("" if detail_url.startswith("/") else "/") + detail_url
        res = self._fetch(detail_url)
        detail_html = res.get("text", "")
        if res.get("code") != 200 or not detail_html:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        t_m = re.search(r"<title>(.*?)</title>", detail_html, re.I | re.S)
        title = t_m.group(1).strip() if t_m else "超清正片"
        if " - 快感研究所" in title:
            title = title.replace(" - 快感研究所", "").strip()
        if " 91kuaigan - 中文成人综合站" in title:
            title = title.replace(" 91kuaigan - 中文成人综合站", "").strip()
        title = html_lib.unescape(title).strip()
        if not title:
            title = "超清正片"
        poster = self._extract_poster(detail_html)
        if not poster:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        main_stream = self._extract_play_stream(detail_html, detail_url)
        episodes = [
            "正片$%s@@@%s" % (main_stream, quote(title))
        ]
        seen_urls = set(
            [
                detail_url,
                raw_id
            ]
        )
        related_titles = []
        rec_index = 1
        matches = re.findall(r'<a[^>]+href=["\'](/videos/\d+/\d+\.html)["\'][^>]*>([\s\S]*?)</a>', detail_html, re.I)
        for href, inner in matches:
            full_rec_url = self.siteUrl + href
            if full_rec_url in seen_urls:
                continue
            rec_title = ""
            title_m = re.search(r'title=["\']([^"\']+)["\']', inner)
            if title_m:
                rec_title = title_m.group(1).strip()
            if not rec_title:
                alt_m = re.search(r'alt=["\']([^"\']+)["\']', inner)
                if alt_m:
                    rec_title = alt_m.group(1).strip()
            if not rec_title:
                text_clean = re.sub(r'<[^>]+>', '', inner).strip()
                if text_clean and len(text_clean) >= 2:
                    rec_title = text_clean
            if not rec_title:
                rec_title = "推荐%02d" % rec_index
            seen_urls.add(href)
            seen_urls.add(full_rec_url)
            clean_t = clean_label(html_lib.unescape(rec_title))
            ep_label = "%02d·%s" % (rec_index, clean_t)
            episodes.append("%s$%s@@@%s" % (ep_label, full_rec_url, quote(rec_title)))
            related_titles.append(html_lib.unescape(rec_title).strip())
            rec_index += 1
            if rec_index > 24:
                break
        if main_stream == detail_url and not related_titles:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        play_url_str = "#".join(episodes)
        category_name = self._extract_category_name(detail_html)
        vid_m = re.search(r"/videos/\d+/(\d+)\.html", detail_url)
        vid_text = vid_m.group(1) if vid_m else raw_id
        if related_titles:
            rel_names = "、".join(related_titles[:6])
        else:
            rel_names = ""
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ]
        body_lines = [
            "标题：" + title,
            "分类：" + category_name,
            "片源：" + self.siteUrl,
            "编号：" + vid_text,
            "相关推荐：" + rel_names
        ]
        vod_content = "\n".join(brand_lines) + "\n" + "\n".join(body_lines)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks("影视", "全%s部连播" % len(episodes)),
            "vod_content": vod_content,
            "vod_play_from": "默认线路",
            "vod_play_url": play_url_str
        }
        return {
            "list": [
                vod
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = [
                self._detail(video_id)
                for video_id in ids
            ]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": str(response.get("msg") or "找不到该影片")
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_val = str(id or "").strip()
        if not raw_val:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        desc_title = ""
        if "@@@" in raw_val:
            parts = raw_val.split("@@@", 1)
            target = parts[0].strip()
            try:
                desc_title = unquote(parts[1].strip())
            except Exception:
                desc_title = parts[1].strip()
        else:
            target = raw_val
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/"
        }
        real_stream = target
        direct_exts = (
            ".m3u8",
            ".mp4",
            ".flv",
            ".ts"
        )
        is_direct = any(
            target.lower().endswith(ext) or (ext + "?") in target.lower()
            for ext in direct_exts
        )
        if not is_direct:
            res = self._fetch(target)
            page_html = res.get("text", "")
            real_stream = self._extract_play_stream(page_html, target)
            is_direct = any(
                k in real_stream.lower()
                for k in direct_exts
            )
            if not desc_title:
                t_m = re.search(r"<title>(.*?)</title>", page_html, re.I | re.S)
                if t_m:
                    t = t_m.group(1).strip()
                    t = t.replace(" - 快感研究所", "").replace(" 91kuaigan - 中文成人综合站", "").strip()
                    desc_title = html_lib.unescape(t).strip()
        result = {
            "parse": 0 if is_direct else 1,
            "playUrl": "",
            "url": real_stream,
            "header": headers
        }
        if is_direct and ".m3u8" not in real_stream.lower():
            stream_path = urllib.parse.urlsplit(real_stream).path.lower()
            known_exts = (
                ".mp4",
                ".flv",
                ".ts",
                ".mkv",
                ".mpd",
                ".avi",
                ".mov"
            )
            if not any(stream_path.endswith(ext) for ext in known_exts):
                result["format"] = "hls"
        if desc_title:
            result["desc"] = desc_title
        return result

    def searchContent(self, key, quick, pg="1"):
        page = 1
        try:
            page = int(pg)
        except Exception:
            page = 1
        search_url = "%s/search.php?q=%s" % (self.siteUrl, quote(str(key or "")))
        res = self._fetch(search_url)
        html = res.get("text", "")
        cat_id_m = re.search(r'data-category-id=["\'](\d+)["\']', html)
        cat_id = cat_id_m.group(1).strip() if cat_id_m else "1"
        api_url = "%s/factory/api/category.php?id=%s&field=search&keyword=%s&page=%s" % (
            self.siteUrl,
            cat_id,
            quote(str(key or "")),
            page
        )
        api_res = self._fetch(api_url, referer=search_url)
        cards = []
        pagecount = 1
        total = 0
        limit = 20
        try:
            data_json = json.loads(api_res.get("text", ""))
            if data_json.get("status") == "success":
                cards = self._parse_cards(data_json.get("data", []))
                pagination = data_json.get("pagination", {})
                if pagination:
                    total = int(pagination.get("totalHits", 0))
                    limit = int(pagination.get("limit", 20))
                    if limit <= 0:
                        limit = 20
                    pagecount = (total + limit - 1) // limit if total > 0 else 1
                elif cards:
                    pagecount = page + 1
        except Exception:
            pass
        return {
            "page": page,
            "pagecount": max(1, pagecount),
            "limit": limit,
            "total": total,
            "list": cards
        }

    def action(self, action):
        return {
            "msg": "ok"
        }

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

