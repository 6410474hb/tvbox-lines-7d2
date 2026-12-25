# 午夜影视 FongMi 爬虫 v1.1.0（Rocky，2026-12-03）
import html as html_lib
import json
import re
from urllib.parse import quote, unquote, urlparse

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):
    SITE_NAME = "午夜影视"
    DEFAULT_HOST = "https://xn--5us888dtla.wuye.mom"
    PAGE_SIZE = 24
    PIC_RATIO = 0.67
    TIMEOUT_MS = 8000
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ACCEPT = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
    ACTOR_BRAND = "TG群: @channel"
    DIRECTOR_BRAND = "影视"
    PLAY_PREFIX = "默认线路"
    COUNT_RE = re.compile(r"共\s*[0-9０-９一二三四五六七八九十百千]+\s*(集|首|部|个|条|话|片段)")
    COUNT_TAIL_RE = re.compile(r"[0-9０-９]+\s*(集|首|部|个|条|话|片段)[^。；;]{0,24}(完结|更新至|连载|全集)")
    CATS = [
        ("4", "新电影", [
            ("78", "动漫电影"),
            ("38", "动作片"),
            ("39", "爱情片"),
            ("40", "喜剧片"),
            ("41", "科幻片"),
            ("42", "恐怖片"),
            ("43", "剧情片"),
            ("44", "战争片"),
            ("45", "惊悚片"),
            ("46", "纪录片"),
        ]),
        ("5", "电视剧", [
            ("47", "国产剧"),
            ("48", "香港剧"),
            ("49", "韩剧"),
            ("50", "欧美剧"),
            ("51", "日本剧"),
            ("52", "泰国剧"),
            ("53", "台湾剧"),
            ("54", "海外剧"),
        ]),
        ("9", "热短剧", [
            ("64", "重生民国"),
            ("65", "穿越现代"),
            ("66", "反转爽剧"),
            ("67", "言情总裁"),
            ("68", "现代都市"),
            ("69", "古装仙侠"),
            ("70", "悬疑烧脑"),
        ]),
        ("7", "火动漫", [
            ("60", "国产动漫"),
            ("61", "日本动漫"),
            ("62", "欧美动漫"),
            ("63", "海外动漫"),
        ]),
        ("6", "综艺片", [
            ("55", "大陆综艺"),
            ("56", "日韩综艺"),
            ("57", "港台综艺"),
            ("58", "欧美综艺"),
            ("59", "演唱会"),
        ]),
        ("1", "国产区", [
            ("11", "强奸迷奸"),
            ("12", "网曝黑料"),
            ("13", "国产厂牌"),
            ("14", "丝袜制服"),
            ("15", "主播网红"),
            ("16", "AI换脸"),
            ("17", "家庭乱伦"),
            ("18", "SM调教"),
            ("19", "群交多P"),
        ]),
        ("2", "日韩区", [
            ("20", "学生萝莉"),
            ("21", "自拍偷拍"),
            ("22", "口交自慰"),
            ("23", "国产三级"),
            ("24", "素人特摄"),
            ("25", "无码高清"),
            ("26", "经典有码"),
            ("27", "中文字幕"),
            ("28", "日韩三级"),
        ]),
        ("3", "精品区", [
            ("29", "日韩精选"),
            ("30", "国产精选"),
            ("31", "欧美精选"),
            ("32", "VR专区"),
            ("33", "厂牌经典"),
            ("34", "重口调教"),
            ("35", "人兽动物"),
            ("36", "激情H漫"),
            ("37", "异族风情"),
        ]),
        ("8", "伦理片", []),
        ("10", "体育赛事", [
            ("71", "篮球"),
            ("72", "足球"),
            ("73", "网球"),
            ("74", "斯诺克"),
            ("75", "LPL"),
        ]),
    ]
    LI_RE = re.compile(r'<li[^>]*class=["\'][^"\']*stui-vodlist__item[^"\']*["\'][^>]*>([\s\S]*?)</li>', re.I)
    A_RE = re.compile(r'<a[^>]*class=["\'][^"\']*stui-vodlist__thumb[^"\']*["\'][\s\S]*?</a>', re.I)

    def init(self, extend=""):
        self.host = self.DEFAULT_HOST
        ext = self._parse_ext(extend)
        host = str(ext.get("host") or "").strip().rstrip("/")
        if host:
            if not host.startswith(("http://", "https://")):
                host = "https://" + host
            self.host = host
        return None

    def _parse_ext(self, extend):
        if not extend:
            return {}
        if isinstance(extend, dict):
            return extend
        if isinstance(extend, str):
            text = extend.strip()
            if text.startswith("{"):
                try:
                    data = json.loads(text)
                    if isinstance(data, dict):
                        return data
                except Exception:
                    return {}
            if text.startswith(("http://", "https://")):
                return {"host": text}
        return {}

    def _headers(self):
        return {
            "User-Agent": self.USER_AGENT,
            "Accept": self.ACCEPT,
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Referer": self.host + "/",
        }

    def _req_once(self, url):
        try:
            resp = self.net.req(url, {
                "headers": self._headers(),
                "timeout": self.TIMEOUT_MS,
                "buffer": 3,
            })
        except Exception:
            return None, ""
        if not isinstance(resp, dict) or resp.get("error"):
            return None, ""
        code = resp.get("code")
        content = resp.get("content")
        if isinstance(content, bytes):
            text = content.decode("utf-8", "replace")
        else:
            text = str(content or "")
        return code, text

    def _fetch(self, url):
        code, text = self._req_once(url)
        if code is not None and 200 <= code < 300:
            return code, text
        if code is not None and 400 <= code < 500:
            return code, text
        if code is not None and code >= 500:
            code, text = self._req_once(url)
            if code is not None and 200 <= code < 300:
                return code, text
            if code is not None and 400 <= code < 500:
                return code, text
        if url.startswith("https://"):
            alt = "http://" + url[len("https://"):]
            code2, text2 = self._req_once(alt)
            if code2 is not None and 200 <= code2 < 300:
                return code2, text2
            if code is not None:
                return code, text
            return code2, text2
        return code, text

    def _clean(self, value):
        text = html_lib.unescape(str(value or ""))
        text = re.sub(r"<[^>]+>", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    def _strip(self, s):
        if not s:
            return ""
        return re.sub(r"<[^>]+>", "", str(s)).strip()

    def _is_banned(self, text):
        value = str(text or "")
        if "解析汇聚" in value:
            return True
        if self.COUNT_RE.search(value):
            return True
        if self.COUNT_TAIL_RE.search(value):
            return True
        if value and re.fullmatch(r"[\s━─=—\-·._*~]+", value):
            return True
        return False

    def _sanitize_element(self, value):
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        return text.replace("导演", "导·演")

    def _intro_body(self, raw):
        lines = []
        for line in str(raw or "").splitlines():
            text = self._clean(line)
            if not text:
                continue
            if "导演" in text or self._is_banned(text):
                continue
            lines.append(text)
        body = " ".join(lines).strip()
        if len(body) > 600:
            body = body[:600].rstrip()
        if body and self._is_banned(body):
            return ""
        return body

    def _structured_body(self, title, category, source_name, number, related_names):
        segments = []
        if title:
            segments.append("标题：" + self._sanitize_element(title))
        if category:
            segments.append("分类：" + self._sanitize_element(category))
        if source_name:
            segments.append("片源：" + self._sanitize_element(source_name))
        if number:
            segments.append("编号：" + self._sanitize_element(number))
        names = []
        for name in related_names or []:
            clean = self._sanitize_element(name)
            if clean and clean not in names:
                names.append(clean)
            if len(names) >= 6:
                break
        if names:
            segments.append("相关推荐：" + "、".join(names))
        while segments:
            body = " · ".join(segments)
            if not self._is_banned(body):
                return body
            segments.pop()
        return ""

    def _summary(self, raw_intro, title, category, source_name, number, related_names):
        block = "影视交流群: @channel\n当前主站: " + self.host + "\n" + "━" * 28
        body = self._intro_body(raw_intro)
        if not body:
            body = self._structured_body(title, category, source_name, number, related_names)
        if body:
            return block + "\n" + body
        return block

    def _remarks(self, meta):
        text = re.sub(r"\s+", " ", str(meta or "")).strip()
        if text:
            return "影视 | " + text
        return "影视"

    def _page_result(self, items, page):
        if items:
            return {
                "list": items,
                "page": page,
                "pagecount": page + 1,
                "limit": self.PAGE_SIZE,
                "total": 0,
            }
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": self.PAGE_SIZE,
            "total": 0,
        }

    def _fail_result(self, page, code):
        result = self._page_result([], page)
        if code is None:
            result["msg"] = "列表请求失败（网络异常）"
        else:
            result["msg"] = "列表请求失败（HTTP " + str(code) + "）"
        return result

    def _format_poster(self, raw):
        if not raw:
            return ""
        clean = str(raw).strip().replace("&amp;", "&")
        if clean.startswith("//"):
            return "https:" + clean
        if clean.startswith("/"):
            return self.host + clean
        if not clean.startswith("http"):
            return self.host + "/" + clean
        return clean

    def _parse_cards(self, html_text):
        text = str(html_text or "")
        blocks = self.LI_RE.findall(text)
        if not blocks:
            blocks = self.A_RE.findall(text)
        items = []
        seen = set()
        for block in blocks:
            idm = re.search(r'href=["\'][^"\']*?/voddetail/(\d+)\.html["\']', block, re.I)
            if not idm:
                continue
            vod_id = idm.group(1)
            if vod_id in seen:
                continue
            nm = re.search(r'title=["\']([^"\']+)["\']', block, re.I)
            title = nm.group(1).strip() if nm else ""
            pm = re.search(r'data-original=["\']([^"\']+)["\']', block, re.I) or re.search(r'src=["\']([^"\']+)["\']', block, re.I)
            poster = self._format_poster(pm.group(1).strip()) if pm else ""
            rm = re.search(r'<span[^>]*class=["\'][^"\']*pic-text[^"\']*["\'][^>]*>([\s\S]*?)</span>', block, re.I)
            raw_remarks = self._strip(rm.group(1)) if rm else ""
            seen.add(vod_id)
            items.append({
                "vod_id": vod_id,
                "vod_name": title if title else vod_id,
                "vod_pic": poster,
                "vod_remarks": self._remarks(raw_remarks),
                "style": {"type": "rect", "ratio": self.PIC_RATIO},
            })
        return items

    def _category_url(self, tid, page):
        if page > 1:
            return self.host + "/vodshow/" + tid + "--------" + str(page) + "---.html"
        return self.host + "/vodshow/" + tid + "-----------.html"

    def _search_url(self, keyword, page):
        enc = quote(keyword, safe="!~*'()")
        if page > 1:
            return self.host + "/vodsearch/" + enc + "----------" + str(page) + "---.html?wd=" + enc
        return self.host + "/vodsearch/-------------.html?wd=" + enc

    def homeContent(self, filter):
        classes = [{"type_id": cid, "type_name": name} for cid, name, _subs in self.CATS]
        result = {"class": classes}
        if filter:
            filters = {}
            for cid, _name, subs in self.CATS:
                if not subs:
                    continue
                opts = [{"n": "全部", "v": ""}] + [{"n": n, "v": v} for v, n in subs]
                filters[cid] = [{"key": "sub", "name": "子分类", "init": "", "value": opts}]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        code, text = self._fetch(self.host + "/vodshow/4-----------.html")
        if code is None:
            return {"list": [], "msg": "首页请求失败（网络异常）"}
        if code < 200 or code >= 300:
            return {"list": [], "msg": "首页请求失败（HTTP " + str(code) + "）"}
        return {"list": self._parse_cards(text)}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        ext = extend if isinstance(extend, dict) else {}
        sub = str(ext.get("sub") or "").strip()
        actual_tid = sub if sub else str(tid)
        code, text = self._fetch(self._category_url(actual_tid, page))
        if code is None or code < 200 or code >= 300:
            return self._fail_result(page, code)
        return self._page_result(self._parse_cards(text), page)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page)
        code, text = self._fetch(self._search_url(keyword, page))
        if code is None or code < 200 or code >= 300:
            return self._fail_result(page, code)
        return self._page_result(self._parse_cards(text), page)

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = []
            for vid in ids:
                responses.append(self._detail(vid))
            return {"list": responses}
        except Exception as exc:
            return {"list": [], "msg": str(exc)}

    def _detail(self, vid):
        item_id = str(vid or "").strip()
        if not item_id.isdigit():
            raise ValueError("未找到该视频")
        url = self.host + "/voddetail/" + item_id + ".html"
        code, text = self._fetch(url)
        if code is None:
            raise RuntimeError("详情请求失败（网络异常）")
        if code == 404:
            raise ValueError("未找到该视频")
        if code < 200 or code >= 300:
            raise RuntimeError("详情请求失败（HTTP " + str(code) + "）")
        if not text:
            raise RuntimeError("详情请求失败（响应为空）")
        vod_name = ""
        nm = re.search(r'<h1[^>]*class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</h1>', text, re.I)
        if not nm:
            nm = re.search(r"<title>(.*?)</title>", text, re.I)
        if nm:
            raw_name = self._strip(nm.group(1))
            vod_name = raw_name.split("-")[0].replace("剧情介绍", "").strip()
        vod_pic = ""
        pm = re.search(r'<div[^>]*class=["\'][^"\']*stui-content__thumb[^"\']*["\'][\s\S]*?<img[^>]*data-original=["\']([^"\']+)["\']', text, re.I) or re.search(r'<div[^>]*class=["\'][^"\']*stui-content__thumb[^"\']*["\'][\s\S]*?<img[^>]*src=["\']([^"\']+)["\']', text, re.I)
        if pm:
            vod_pic = self._format_poster(pm.group(1))
        real_desc = ""
        desc_patterns = [
            r'<span[^>]*class=["\'][^"\']*(?:detail-content|desc|data)[^"\']*["\'][^>]*>([\s\S]*?)</span>',
            r'<div[^>]*class=["\'][^"\']*stui-content__desc[^"\']*["\'][^>]*>([\s\S]*?)</div>',
            r'<p[^>]*class=["\'][^"\']*desc[^"\']*["\'][^>]*>([\s\S]*?)</p>',
        ]
        for pat in desc_patterns:
            dm = re.search(pat, text, re.I)
            if dm:
                candidate = self._strip(dm.group(1))
                if len(candidate) > len(real_desc):
                    real_desc = candidate
        playlist_blocks = re.findall(r'<ul[^>]*class=["\'][^"\']*(?:stui-content__playlist|playlist)[^"\']*["\'][^>]*>([\s\S]*?)</ul>', text, re.I)
        if not playlist_blocks:
            playlist_blocks = re.findall(r'<ul[^>]*class=["\'][^"\']*clearfix[^"\']*["\'][^>]*>([\s\S]*?)</ul>', text, re.I)
        froms = []
        play_urls = []
        for p, block in enumerate(playlist_blocks):
            episodes = []
            ep_index = 1
            for em in re.finditer(r'<a[^>]*href=["\']([^"\']*?/vodplay/([^"\']+)\.html)["\'][^>]*>([\s\S]*?)</a>', block, re.I):
                play_route = em.group(2)
                ep_name = self._strip(em.group(3)) or ("第" + str(ep_index) + "集")
                clean = ep_name.replace("$", "").replace("#", "").strip() or ("第" + str(ep_index) + "集")
                episodes.append(clean + "$" + play_route)
                ep_index += 1
            if episodes:
                froms.append(self.PLAY_PREFIX + " " + str(p + 1))
                play_urls.append("#".join(episodes))
        if not froms:
            raise RuntimeError("该视频暂无可播放线路")
        if not vod_name:
            vod_name = item_id
        related_names = []
        for card in self._parse_cards(text):
            if card["vod_id"] == item_id:
                continue
            name = card["vod_name"]
            if name and name not in related_names:
                related_names.append(name)
            if len(related_names) >= 6:
                break
        vod = {
            "vod_id": item_id,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_content": self._summary(real_desc, vod_name, "", self.SITE_NAME, item_id, related_names),
            "vod_actor": self.ACTOR_BRAND,
            "vod_director": self.DIRECTOR_BRAND,
            "vod_remarks": self._remarks(""),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(play_urls),
            "style": {"type": "rect", "ratio": self.PIC_RATIO},
        }
        return vod

    def _direct_result(self, url, header):
        result = {"parse": 0, "url": url, "header": header}
        path = (urlparse(url).path or "").lower()
        if not path.endswith((".m3u8", ".mp4", ".flv", ".ts")):
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        play_route = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_route = str(data.get("playRoute") or "").strip()
        except Exception:
            pass
        if not play_route:
            play_route = str(id or "").strip()
        play_url = self.host + "/vodplay/" + play_route + ".html"
        headers = {"User-Agent": self.USER_AGENT, "Referer": self.host + "/"}
        code, html_text = self._fetch(play_url)
        if code is None:
            return {"parse": 0, "msg": "播放页请求失败（网络异常）"}
        if code < 200 or code >= 300:
            return {"parse": 0, "msg": "播放页请求失败（HTTP " + str(code) + "）"}
        final_url = ""
        pm = re.search(r"player_aaaa\s*=\s*(\{[\s\S]*?\})\s*</script>", html_text, re.I)
        if pm:
            try:
                pobj = json.loads(pm.group(1))
                if pobj and pobj.get("url"):
                    raw_stream = str(pobj["url"]).strip()
                    if raw_stream.startswith("http"):
                        final_url = raw_stream
                    else:
                        final_url = unquote(raw_stream)
            except Exception:
                pass
        if not final_url:
            sm = re.search(r"['\"](https?://[^'\"\s]+\.(?:m3u8|mp4)[^'\"\s]*)['\"]", html_text, re.I)
            if sm:
                final_url = sm.group(1)
        if final_url and final_url.startswith("http"):
            return self._direct_result(final_url, headers)
        return {"parse": 1, "playUrl": "", "url": play_url, "header": headers}

    def liveContent(self, url=""):
        return {"list": []}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def destroy(self):
        return None

