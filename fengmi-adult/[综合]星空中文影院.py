# 星空中文影院 FongMi 爬虫 v1.0.0（Rio，2026-12-03）
import gzip
import json
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND = "影视"
TG = "TG群: @channel"
DIRECTOR = "影视"
PLAY_FROM = "默认线路"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
SITE = "https://wbpe0dni.tiankongxkxk1.sbs"
TIMEOUT_MS = 8000

CLASSES = [
    ("1", "国产"),
    ("6", "自拍"),
    ("7", "三观尽毁"),
    ("24", "无码"),
    ("60", "情色短剧"),
    ("50", "有码"),
    ("25", "中字"),
    ("26", "欧美"),
    ("27", "动漫"),
    ("28", "三级片"),
    ("10", "反差婊"),
    ("11", "网爆门"),
    ("29", "AV解说"),
    ("9", "传媒"),
    ("8", "迷奸强奸"),
    ("12", "偷拍"),
    ("30", "兄妹"),
    ("31", "母子"),
    ("32", "小姨"),
    ("33", "嫂子"),
    ("34", "野外"),
    ("35", "换妻"),
    ("36", "儿媳"),
    ("37", "下海"),
    ("2", "网红"),
    ("15", "学生妹"),
    ("3", "萝莉"),
    ("51", "黑料"),
    ("13", "福利姬"),
    ("14", "吃瓜"),
    ("16", "人兽"),
    ("5", "探花"),
    ("38", "瑜伽裤"),
    ("52", "技师"),
    ("53", "绿帽"),
    ("54", "丝足"),
    ("55", "偷情"),
    ("56", "校园"),
    ("57", "撸管"),
    ("4", "大秀"),
    ("58", "制服"),
    ("39", "兽耳系列"),
    ("20", "喷水"),
    ("40", "多人群P"),
    ("23", "AI换脸"),
    ("22", "性虐"),
    ("17", "人妖"),
    ("41", "Cosplay"),
    ("18", "OnlyFans"),
    ("59", "黑巨炮")
]

SORT_VALUES = [
    {
        "n": "最新",
        "v": "time"
    },
    {
        "n": "浏览",
        "v": "hits"
    },
    {
        "n": "评分",
        "v": "score"
    }
]


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


def clean_label(text):
    clean = re.sub(r"[\$#\r\n\t]+", "", str(text or "")).strip()
    return clean[:24] if len(clean) > 24 else clean


def clean_stream_url(raw_str):
    if not raw_str:
        return ""
    clean = str(raw_str).replace("\\u002F", "/").replace("\\/", "/").strip()
    m = re.search(r'(https?://[^\s"\'\$<>]+\.m3u8[^\s"\'\$<>]*)', clean)
    if m:
        return m.group(1).strip()
    m_mp4 = re.search(r'(https?://[^\s"\'\$<>]+\.mp4[^\s"\'\$<>]*)', clean)
    if m_mp4:
        return m_mp4.group(1).strip()
    return clean


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = SITE
        self.tgGroup = "https://t.me/channel"
        self.options = {}
        self.gate_token = ""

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
        bad = (
            "preview.mp4",
            "sample.mp4",
            "trailer.mp4",
            "native-ad",
            "stat.php"
        )
        if any(b in low for b in bad):
            return False
        keys = (
            ".m3u8",
            ".mp4",
            "streamhls",
            "master.m3u8",
            ".flv",
            ".ts"
        )
        return any(k in low for k in keys)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self.gate_token = ""

    def _ensure_gate(self):
        if self.gate_token:
            return True
        res = self._raw_fetch(self.siteUrl)
        html = res.get("text", "")
        token_m = re.search(r"var\s+token\s*=\s*['\"]([^'\"]+)['\"]", html)
        if token_m:
            self.gate_token = token_m.group(1).strip()
            return True
        return False

    def _raw_fetch(self, target_url, referer=""):
        if not target_url:
            return {
                "code": 0,
                "text": "",
                "err": ""
            }
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": UA,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        if self.gate_token:
            headers["Cookie"] = "xk_gate=" + urllib.parse.quote(self.gate_token)
        last_err = ""
        for attempt in range(2):
            try:
                response = self.net.req(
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
                    "err": last_err
                }
            if response.get("error"):
                last_err = str(response.get("error"))
                if attempt == 0:
                    continue
                return {
                    "code": -1,
                    "text": "",
                    "err": last_err
                }
            code = response.get("code", 0)
            raw = response.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            headers_out = response.get("headers") or {}
            enc = headers_out.get("Content-Encoding", "")
            if not enc:
                enc = headers_out.get("content-encoding", "")
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                raw = gzip.decompress(raw)
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("latin1", errors="ignore")
            return {
                "code": code,
                "text": text,
                "err": ""
            }
        return {
            "code": -1,
            "text": "",
            "err": last_err
        }

    def _fetch(self, target_url, referer=""):
        self._ensure_gate()
        return self._raw_fetch(target_url, referer=referer)

    def _abs_pic(self, pic):
        pic = str(pic or "").strip()
        if pic.startswith("//"):
            return "https:" + pic
        if pic.startswith("/"):
            return self.siteUrl + pic
        return pic

    def homeContent(self, filter):
        classes = []
        for tid, name in CLASSES:
            classes.append({
                "type_id": tid,
                "type_name": name
            })
        filters = {}
        for c in classes:
            filters[c["type_id"]] = [
                {
                    "key": "by",
                    "name": "排序",
                    "value": SORT_VALUES
                }
            ]
        return {
            "class": classes,
            "filters": filters
        }

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        sort_by = ""
        if isinstance(extend, dict):
            sort_by = str(extend.get("by", "")).strip()
        if sort_by in ("hits", "score", "time"):
            if page <= 1:
                target_url = "%s/show/%s-/by/%s.html" % (self.siteUrl, tid, sort_by)
            else:
                target_url = "%s/show/%s-%d/by/%s.html" % (self.siteUrl, tid, page, sort_by)
        else:
            if page <= 1:
                target_url = "%s/t/%s.html" % (self.siteUrl, tid)
            else:
                target_url = "%s/t/%s-%d.html" % (self.siteUrl, tid, page)
        res = self._fetch(target_url)
        html = res.get("text", "") if res.get("code") == 200 else ""
        vod_list = []
        seen_ids = set()
        card_blocks = re.findall(r'<div[^>]+class=["\'][^"\']*card[^"\']*["\'][\s\S]*?</div>\s*</div>', html, re.I)
        if not card_blocks:
            card_blocks = re.findall(r'<div[^>]+class=["\'][^"\']*card[^"\']*["\'][\s\S]*?</div>', html, re.I)
        for blk in card_blocks:
            href_m = re.search(r'href=["\'](/s/\d+\.html|/[^"\']*/\d+\.html)["\']', blk)
            if not href_m:
                continue
            vod_id = href_m.group(1).strip()
            if vod_id in seen_ids or vod_id.startswith("/t/") or vod_id.startswith("/tag/"):
                continue
            seen_ids.add(vod_id)
            pic = ""
            pic_m = re.search(r'background-image:\s*url\(([^)]+)\)', blk, re.I)
            if pic_m:
                pic = pic_m.group(1).strip('\'"')
            else:
                img_m = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', blk)
                if img_m:
                    pic = img_m.group(1).strip()
            pic = self._abs_pic(pic)
            title = ""
            title_m = re.search(r'<a[^>]+class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</a>', blk, re.I)
            if title_m:
                title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip()
            else:
                t_alt = re.search(r'title=["\']([^"\']+)["\']', blk)
                title = t_alt.group(1).strip() if t_alt else "精彩视频"
            score_m = re.search(r'<span[^>]+class=["\'][^"\']*badge-score[^"\']*["\'][^>]*>([\s\S]*?)</span>', blk)
            badge_m = re.search(r'<span[^>]+class=["\'][^"\']*badge[^"\']*["\'][^>]*>([\s\S]*?)</span>', blk)
            rem_parts = []
            if badge_m:
                rem_parts.append(re.sub(r'<[^>]+>', '', badge_m.group(1)).strip())
            if score_m:
                rem_parts.append(re.sub(r'<[^>]+>', '', score_m.group(1)).strip() + "分")
            remarks = " ".join(rem_parts) if rem_parts else "高清"
            vod_list.append({
                "vod_id": vod_id,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": format_remarks(BRAND, remarks),
                "style": {
                    "type": "rect",
                    "ratio": 1.78
                }
            })
        if not vod_list:
            grid_m = re.search(r'<div[^>]+class=["\'][^"\']*grid[^"\']*["\'][\s\S]*?</main>', html, re.I)
            cand_html = grid_m.group(0) if grid_m else html
            link_matches = re.findall(r'<a[^>]+href=["\'](/s/\d+\.html|/[^"\']*/\d+\.html)["\'][\s\S]*?</a>', cand_html, re.I)
            for raw_a in link_matches:
                href_sub = re.search(r'href=["\']([^"\']+)["\']', raw_a)
                if not href_sub:
                    continue
                cand_id = href_sub.group(1).strip()
                if cand_id in seen_ids or cand_id.startswith("/t/"):
                    continue
                seen_ids.add(cand_id)
                pic_b = ""
                bg_b = re.search(r'background-image:\s*url\(([^)]+)\)', raw_a, re.I)
                if bg_b:
                    pic_b = bg_b.group(1).strip('\'"')
                else:
                    src_b = re.search(r'(?:data-original|data-src|src)=["\']([^"\']+)["\']', raw_a)
                    if src_b:
                        pic_b = src_b.group(1).strip()
                pic_b = self._abs_pic(pic_b)
                t_b = re.search(r'title=["\']([^"\']+)["\']', raw_a)
                title_b = t_b.group(1).strip() if t_b else re.sub(r'<[^>]+>', '', raw_a).strip()
                if not title_b:
                    title_b = "精彩短剧"
                vod_list.append({
                    "vod_id": cand_id,
                    "vod_name": title_b,
                    "vod_pic": pic_b,
                    "vod_remarks": format_remarks(BRAND, "短剧"),
                    "style": {
                        "type": "rect",
                        "ratio": 1.78
                    }
                })
        pagecount = page + 1
        total_m = re.search(r'data-total=["\'](\d+)["\']', html)
        if total_m:
            try:
                pagecount = int(total_m.group(1))
            except Exception:
                pass
        if not vod_list:
            pagecount = 1
        if pagecount < 1:
            pagecount = 1
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 0,
            "list": vod_list
        }

    def _detail(self, video_id):
        raw_id = str(video_id or "").strip()
        if not raw_id:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        target_url = self.siteUrl + raw_id if raw_id.startswith("/") else raw_id
        res = self._fetch(target_url)
        html = res.get("text", "") if res.get("code") == 200 else ""
        if not html:
            return {
                "list": [],
                "msg": "找不到该影片"
            }
        title_m = re.search(r'<title>([\s\S]*?)</title>', html, re.I)
        title = title_m.group(1).replace("-星空中文影院", "").replace("_星空中文影院", "").strip() if title_m else "超清正片"
        pic_m = re.search(r'class=["\']poster["\'][^>]*>\s*<img[^>]+src=["\']([^"\']+)["\']', html, re.I)
        pic = ""
        if pic_m:
            pic = pic_m.group(1).strip()
        if not pic:
            og_m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', html, re.I)
            if og_m:
                pic = og_m.group(1).strip()
        if not pic:
            bg_m = re.search(r'background-image:\s*url\(([^)]+)\)', html, re.I)
            if bg_m:
                pic = bg_m.group(1).strip('\'"')
        pic = self._abs_pic(pic)
        main_play_url = ""
        play_matches = re.findall(r'<a[^>]+href=["\'](/s-p/\d+-\d+-\d+\.html)["\'][^>]*>', html, re.I)
        if play_matches:
            main_play_url = play_matches[0]
        else:
            num_match = re.search(r'\d+', raw_id)
            if num_match:
                main_play_url = "/s-p/%s-1-1.html" % num_match.group(0)
        episodes = ["正片$%s@@@%s" % (main_play_url, urllib.parse.quote(title))]
        related_titles = []
        if main_play_url:
            p_res = self._fetch(self.siteUrl + main_play_url)
            p_html = p_res.get("text", "") if p_res.get("code") == 200 else ""
            side_matches = re.findall(r'<a[^>]+class=["\']play-side-item["\'][^>]+href=["\'](/s-p/\d+-\d+-\d+\.html)["\'][^>]+title=["\']([^"\']+)["\']', p_html, re.I)
            if not side_matches:
                side_matches = re.findall(r'<a[^>]+href=["\'](/s-p/\d+-\d+-\d+\.html)["\'][^>]+class=["\']play-side-item["\'][^>]+title=["\']([^"\']+)["\']', p_html, re.I)
            seen_p_urls = set([main_play_url])
            r_idx = 1
            for p_href, p_title in side_matches:
                if p_href in seen_p_urls:
                    continue
                seen_p_urls.add(p_href)
                cl_t = clean_label(p_title)
                if not cl_t:
                    continue
                episodes.append("%02d·%s$%s@@@%s" % (r_idx, cl_t, p_href, urllib.parse.quote(p_title)))
                related_titles.append(cl_t)
                r_idx += 1
                if r_idx > 24:
                    break
        desc_m = re.search(r'<div[^>]+class=["\']article-content["\'][^>]*>([\s\S]*?)</div>', html, re.I)
        raw_desc = ""
        if desc_m:
            raw_desc = re.sub(r'<[^>]+>', '', desc_m.group(1)).strip()
        brand_block = "\n".join([
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7
        ])
        if raw_desc:
            content_desc = brand_block + "\n" + raw_desc
        else:
            num_match = re.search(r'\d+', raw_id)
            vid_num = num_match.group(0) if num_match else raw_id
            rel_names = "、".join(related_titles[:6])
            fallback_lines = [
                "标题：" + title,
                "分类：",
                "片源：" + PLAY_FROM,
                "编号：" + vid_num,
                "相关推荐：" + rel_names if rel_names else "相关推荐："
            ]
            content_desc = brand_block + "\n" + "\n".join(fallback_lines)
        vod = {
            "vod_id": raw_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_actor": TG,
            "vod_director": DIRECTOR,
            "vod_remarks": format_remarks(BRAND, "全%d部连播" % len(episodes)),
            "vod_content": content_desc,
            "vod_play_from": PLAY_FROM,
            "vod_play_url": "#".join(episodes)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "找不到该影片"
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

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
            target_entry, raw_title = raw_val.split("@@@", 1)
            try:
                desc_title = urllib.parse.unquote(raw_title)
            except Exception:
                desc_title = raw_title
        else:
            target_entry = raw_val
        play_url_to_fetch = self.siteUrl + target_entry if target_entry.startswith("/") else target_entry
        res = self._fetch(play_url_to_fetch)
        html = res.get("text", "") if res.get("code") == 200 else ""
        real_url = ""
        p_match = re.search(r'player_data\s*=\s*({[\s\S]*?});', html)
        if not p_match:
            p_match = re.search(r'player_aaaa\s*=\s*({[\s\S]*?});', html)
        if p_match:
            try:
                p_obj = json.loads(p_match.group(1))
                real_url = clean_stream_url(p_obj.get("url", ""))
            except Exception:
                u_m = re.search(r'["\']url["\']\s*:\s*["\']([^"\']+)["\']', p_match.group(1))
                if u_m:
                    real_url = clean_stream_url(u_m.group(1))
        if not real_url:
            m_url = re.search(r'https?://[^\s"\'<>]+\.m3u8[^\s"\'<>]*', html)
            if m_url:
                real_url = clean_stream_url(m_url.group(0))
        if not real_url or real_url == play_url_to_fetch:
            return {
                "parse": 0,
                "msg": "未找到播放地址"
            }
        stream_headers = {
            "User-Agent": UA,
            "Origin": self.siteUrl,
            "Referer": self.siteUrl + "/"
        }
        result = {
            "parse": 0,
            "playUrl": "",
            "url": real_url,
            "header": stream_headers
        }
        low_url = real_url.lower()
        if ".m3u8" not in low_url and ".mp4" not in low_url:
            result["format"] = "hls"
        if desc_title:
            result["desc"] = desc_title
        return result

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        search_url = "%s/sou/%s-%d.html" % (self.siteUrl, urllib.parse.quote(str(key or "")), page)
        res = self._fetch(search_url)
        html = res.get("text", "") if res.get("code") == 200 else ""
        vod_list = []
        card_blocks = re.findall(r'<div[^>]+class=["\']card["\'][\s\S]*?</div>\s*</div>', html, re.I)
        if not card_blocks:
            card_blocks = re.findall(r'<div[^>]+class=["\']card["\'][\s\S]*?</div>', html, re.I)
        seen_ids = set()
        for blk in card_blocks:
            href_m = re.search(r'href=["\'](/s/\d+\.html)["\']', blk)
            if not href_m:
                continue
            vod_id = href_m.group(1).strip()
            if vod_id in seen_ids:
                continue
            seen_ids.add(vod_id)
            pic = ""
            pic_m = re.search(r'background-image:\s*url\(([^)]+)\)', blk, re.I)
            if pic_m:
                pic = pic_m.group(1).strip('\'"')
            pic = self._abs_pic(pic)
            title = ""
            title_m = re.search(r'<a[^>]+class=["\']title["\'][^>]*>([\s\S]*?)</a>', blk, re.I)
            if title_m:
                title = re.sub(r'<[^>]+>', '', title_m.group(1)).strip()
            vod_list.append({
                "vod_id": vod_id,
                "vod_name": title if title else key,
                "vod_pic": pic,
                "vod_remarks": format_remarks(BRAND, "搜索结果"),
                "style": {
                    "type": "rect",
                    "ratio": 1.78
                }
            })
        if not vod_list:
            pagecount = 1
        elif len(vod_list) >= 12:
            pagecount = page + 1
        else:
            pagecount = page
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": 20,
            "total": 0,
            "list": vod_list
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

