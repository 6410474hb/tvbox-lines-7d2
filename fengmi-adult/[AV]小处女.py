# 小处女 FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import gzip
import re
import urllib.parse
import zlib

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

SITE_URL = "https://ukqfm.myacetweay.buzz/chu/"
HOST = "https://ukqfm.myacetweay.buzz"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
TIMEOUT_MS = 8000
PAGE_SIZE = 20
RECT = 1.49
MEDIA_EXTS = (
    ".m3u8",
    ".mp4",
    ".flv",
    ".mkv",
    ".webm",
    ".ts",
    ".mpd"
)

CLASSES = [
    {
        "type_id": "18",
        "type_name": "精品综合A"
    },
    {
        "type_id": "48",
        "type_name": "精品综合B"
    },
    {
        "type_id": "61",
        "type_name": "精品综合C"
    },
    {
        "type_id": "132",
        "type_name": "精品综合D"
    },
    {
        "type_id": "160",
        "type_name": "成人动漫"
    },
    {
        "type_id": "1",
        "type_name": "国产专区"
    },
    {
        "type_id": "2",
        "type_name": "日本专区"
    },
    {
        "type_id": "5",
        "type_name": "欧美专区"
    },
    {
        "type_id": "6",
        "type_name": "传媒自拍"
    }
]


def _sub_filter(pairs):
    values = [
        {
            "n": "全部",
            "v": ""
        }
    ]
    for name, value in pairs:
        values.append(
            {
                "n": name,
                "v": value
            }
        )
    return [
        {
            "key": "sub_id",
            "name": "细分子类",
            "init": "",
            "value": values
        }
    ]


FILTERS = {
    "18": _sub_filter(
        [
            ("日韩无码", "19"),
            ("强奸乱伦", "20"),
            ("欧美精品", "21"),
            ("人妻系列", "22"),
            ("中文字幕", "23"),
            ("动漫精品", "24"),
            ("日韩精品", "25"),
            ("伦理影片", "26"),
            ("制服诱惑", "27"),
            ("自拍偷拍", "28"),
            ("3P合辑", "29"),
            ("AV明星", "30"),
            ("巨乳系列", "31"),
            ("颜射系列", "32"),
            ("口交视频", "33"),
            ("自慰系列", "34"),
            ("国产精品", "35"),
            ("SM重味", "36"),
            ("教师学生", "37"),
            ("大秀视频", "38")
        ]
    ),
    "48": _sub_filter(
        [
            ("国产精品", "49"),
            ("华语AV", "50"),
            ("黑料吃瓜", "51"),
            ("欧美", "52"),
            ("禁漫", "53"),
            ("学生", "54"),
            ("乱伦", "55"),
            ("探花", "56"),
            ("日本有码", "57"),
            ("日本无码", "58"),
            ("主播网红", "59"),
            ("日本素人", "60")
        ]
    ),
    "61": _sub_filter(
        [
            ("精品推荐", "62"),
            ("国产色情", "63"),
            ("主播直播", "64"),
            ("亚洲无码", "65"),
            ("中文字幕", "66"),
            ("巨乳美乳", "67"),
            ("人妻熟女", "68"),
            ("欧美精品", "69"),
            ("强奸乱伦", "70"),
            ("萝莉少女", "71"),
            ("亚洲有码", "72"),
            ("伦理三级", "73"),
            ("成人动漫", "74"),
            ("自拍偷拍", "75"),
            ("制服丝袜", "76"),
            ("口交颜射", "77"),
            ("日本精品", "78"),
            ("Cosplay", "79"),
            ("素人自拍", "80"),
            ("台湾辣妹", "81")
        ]
    ),
    "132": _sub_filter(
        [
            ("日韩无码", "133"),
            ("国产精品", "134"),
            ("日韩精品", "135"),
            ("欧美精品", "136"),
            ("动漫精品", "137"),
            ("自拍偷拍", "138"),
            ("伦理影片", "139"),
            ("中文字幕", "140"),
            ("人妻系列", "141"),
            ("制服诱惑", "142"),
            ("强奸乱伦", "143"),
            ("AV明星", "144"),
            ("SM重味", "145"),
            ("巨乳系列", "146"),
            ("颜射系列", "147"),
            ("口交视频", "148"),
            ("自慰系列", "149"),
            ("教师学生", "150"),
            ("大秀视频", "151"),
            ("明星换脸", "152")
        ]
    ),
    "1": _sub_filter(
        [
            ("国产传媒", "1"),
            ("国产主播", "3"),
            ("91大神", "4"),
            ("日本有码", "7"),
            ("日本无码", "8"),
            ("动漫肉番", "10"),
            ("女同性恋", "11"),
            ("中文字幕", "12"),
            ("强奸乱伦", "13"),
            ("熟女人妻", "14"),
            ("制服诱惑", "15"),
            ("AV解说", "16"),
            ("女星换脸", "17"),
            ("欧美精品", "444")
        ]
    )
}


def _clean_ep_name(name):
    return re.sub(r"[\$#]", "", str(name or "").strip())


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.site_url = SITE_URL
        self.siteUrl = SITE_URL
        self.headers = {
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
            "Referer": "https://ukqfm.myacetweay.buzz/chu/"
        }

    def init(self, extend=""):
        return None

    def homeContent(self, filter):
        result = {
            "class": CLASSES
        }
        if filter:
            result["filters"] = FILTERS
        return result

    def homeVideoContent(self):
        return {
            "list": []
        }

    def _fetch(self, url):
        try:
            resp = self.net.req(
                url,
                {
                    "headers": self.headers,
                    "timeout": TIMEOUT_MS,
                    "buffer": 3
                }
            )
        except Exception as e:
            return {
                "success": False,
                "status_code": 0,
                "real_url": "",
                "error": str(e),
                "html": ""
            }
        if resp.get("error"):
            return {
                "success": False,
                "status_code": 0,
                "real_url": "",
                "error": str(resp.get("error")),
                "html": ""
            }
        code = resp.get("code", 0)
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        headers_out = resp.get("headers") or {}
        enc = ""
        if isinstance(headers_out, dict):
            enc = headers_out.get("Content-Encoding", "") or headers_out.get("content-encoding", "") or ""
            if isinstance(enc, list):
                enc = enc[0] if enc else ""
        enc = str(enc).lower()
        if "gzip" in enc or raw.startswith(b"\x1f\x8b"):
            try:
                html_content = gzip.decompress(raw).decode("utf-8", "ignore")
            except Exception:
                html_content = raw.decode("utf-8", "ignore")
        elif "deflate" in enc:
            try:
                html_content = zlib.decompress(raw).decode("utf-8", "ignore")
            except Exception:
                html_content = raw.decode("utf-8", "ignore")
        else:
            html_content = raw.decode("utf-8", "ignore")
        return {
            "success": 200 <= code < 300,
            "status_code": code,
            "real_url": url,
            "html": html_content
        }

    def _parse_vod_list(self, html, base_url):
        vod_list = []
        item_blocks = re.findall(r'(<li[^>]*class=[\'"][^\'"]*(?:item|col)[^\'"]*[\'"][^>]*>[\s\S]*?</li>)', html, re.I)
        if not item_blocks:
            item_blocks = re.findall(r'(<div[^>]*class=[\'"][^\'"]*(?:item|col)[^\'"]*[\'"][^>]*>[\s\S]*?</div>)', html, re.I)
        for block in item_blocks:
            if "openPage(" in block or "heiliaomimi" in block or "javascript:void(0)" in block:
                continue
            detail_m = re.search(r'href=[\'"]([^\'"]*(?:/voddetail/|\.html\?id=)(\d+)[^\'"]*)[\'"]', block, re.I)
            if not detail_m:
                continue
            v_id = detail_m.group(2)
            raw_img_m = re.search(r'(<img[^>]+>)', block, re.I)
            raw_img_tag = raw_img_m.group(1) if raw_img_m else ""
            v_pic = ""
            attr_patterns = [
                r'data-original=[\'"]([^\'"]+)[\'"]',
                r'data-src=[\'"]([^\'"]+)[\'"]',
                r'data-echo=[\'"]([^\'"]+)[\'"]',
                r'data-bg=[\'"]([^\'"]+)[\'"]',
                r'data-url=[\'"]([^\'"]+)[\'"]',
                r'src=[\'"]([^\'"]+)[\'"]'
            ]
            if raw_img_tag:
                for pat in attr_patterns:
                    m = re.search(pat, raw_img_tag, re.I)
                    if m:
                        candidate_pic = m.group(1).strip()
                        if candidate_pic and not candidate_pic.endswith("favicon.ico") and not candidate_pic.startswith("data:image"):
                            v_pic = candidate_pic
                            break
                if not v_pic:
                    fallback_m = re.search(r'src=[\'"]([^\'"]+)[\'"]', raw_img_tag, re.I)
                    if fallback_m:
                        v_pic = fallback_m.group(1).strip()
            if v_pic:
                if v_pic.startswith("//"):
                    v_pic = "https:" + v_pic
                elif v_pic.startswith("/"):
                    v_pic = urllib.parse.urljoin(base_url, v_pic)
            title_m = re.search(r'alt=[\'"]([^\'"]+)[\'"]', block, re.I)
            if not title_m:
                title_m = re.search(r'title=[\'"]([^\'"]+)[\'"]', block, re.I)
            v_name = title_m.group(1).strip() if title_m else ""
            if not v_name:
                text_m = re.search(r'<a[^>]+href=[^>]+>([^<]+)</a>', block, re.I)
                v_name = text_m.group(1).strip() if text_m else "视频 %s" % v_id
            remarks_m = re.search(r'<small>([0-9]{2}:[0-9]{2}(?::[0-9]{2})?)</small>', block, re.I)
            if remarks_m:
                v_remarks = "影视 | %s" % remarks_m.group(1).strip()
            else:
                v_remarks = "影视 | 高清"
            vod_list.append(
                {
                    "vod_id": v_id,
                    "vod_name": v_name,
                    "vod_pic": v_pic,
                    "vod_remarks": v_remarks,
                    "style": {
                        "type": "rect",
                        "ratio": RECT
                    }
                }
            )
        return vod_list

    def _page_result(self, vod_list, page_num, html):
        if not vod_list:
            return {
                "page": page_num,
                "pagecount": 1,
                "limit": PAGE_SIZE,
                "total": 0,
                "list": []
            }
        total = 0
        total_m = re.search(r'共\s*(\d+)\s*条', html or "")
        if total_m:
            total = int(total_m.group(1))
        if total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pagecount < page_num:
                pagecount = page_num
        else:
            pagecount = page_num + 1 if len(vod_list) >= 12 else page_num
        return {
            "page": page_num,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total,
            "list": vod_list
        }

    def categoryContent(self, tid, pg, filter, extend):
        actual_tid = tid
        if extend and isinstance(extend, dict) and extend.get("sub_id"):
            actual_tid = extend.get("sub_id")
        page_num = int(pg) if str(pg).isdigit() else 1
        if page_num < 1:
            page_num = 1
        candidate_urls = []
        if page_num <= 1:
            candidate_urls.append("https://ukqfm.myacetweay.buzz/chu/vodtype/%s.html" % actual_tid)
            candidate_urls.append("https://ukqfm.myacetweay.buzz/vodtype/%s.html" % actual_tid)
            candidate_urls.append("https://ukqfm.myacetweay.buzz/vodtype/%s/" % actual_tid)
        else:
            candidate_urls.append("https://ukqfm.myacetweay.buzz/chu/vodtype/%s-%d.html" % (actual_tid, page_num))
            candidate_urls.append("https://ukqfm.myacetweay.buzz/vodtype/%s-%d.html" % (actual_tid, page_num))
            candidate_urls.append("https://ukqfm.myacetweay.buzz/vodtype/%s-%d/" % (actual_tid, page_num))
        html = ""
        success_url = ""
        for u in candidate_urls:
            res = self._fetch(u)
            if res.get("success") and len(res.get("html", "")) > 500:
                html = res.get("html", "")
                success_url = res.get("real_url", u)
                break
        vod_list = self._parse_vod_list(html, success_url if success_url else self.site_url) if html else []
        return self._page_result(vod_list, page_num, html)

    def _detail(self, video_id):
        vod_id = str(video_id or "")
        if not vod_id:
            raise ValueError("缺少影片 ID")
        detail_urls = [
            "https://ukqfm.myacetweay.buzz/voddetail/%s.html" % vod_id,
            "https://ukqfm.myacetweay.buzz/chu/voddetail/%s.html" % vod_id
        ]
        html = ""
        success_url = ""
        for u in detail_urls:
            res = self._fetch(u)
            if res.get("success") and len(res.get("html", "")) > 500:
                html = res.get("html", "")
                success_url = res.get("real_url", u)
                break
        if not html:
            raise ValueError("未找到该影片")
        play_anchors = re.findall(r'<a[^>]+href=[\'"]([^\'"]*vodplay/([^\'"]+)\.html[^\'"]*)[\'"][^>]*>([\s\S]*?)</a>', html, re.I)
        if not play_anchors:
            play_anchors = re.findall(r'<a[^>]+href=[\'"]([^\'"]*vodplay/([^\'"]+?)/?)[\'"][^>]*>([\s\S]*?)</a>', html, re.I)
        own_href = ""
        related = []
        seen_params = set()
        for full_href, play_param, ep_title in play_anchors:
            param = str(play_param).strip().strip("/")
            base_id = param.split("-")[0]
            text = re.sub(r'<[^>]+>', '', ep_title or "").strip()
            text = re.sub(r'\s+', ' ', text)
            if base_id == vod_id:
                if not own_href:
                    own_href = full_href
                continue
            if param in seen_params:
                continue
            if not text or text.startswith("添加时间"):
                continue
            seen_params.add(param)
            related.append(
                (
                    _clean_ep_name(text),
                    urllib.parse.urljoin(success_url, full_href)
                )
            )
        if not own_href:
            btn_m = re.search(r'<a[^>]+href=[\'"]([^\'"]*vodplay/[^\'"]*)[\'"]', html, re.I)
            if btn_m:
                own_href = btn_m.group(1)
        if not own_href:
            raise ValueError("未找到该影片")
        title_m = re.search(r'<h1[^>]*>([^<]+)</h1>', html, re.I)
        if title_m:
            title = title_m.group(1).strip()
        else:
            title_alt = re.search(r'<title>([^-<]+)', html, re.I)
            title = title_alt.group(1).strip() if title_alt else "正片 %s" % vod_id
        pic = ""
        img_m = re.search(r'<div[^>]*class=[\'"][^\'"]*detail-image-wrapper[^\'"]*[\'"][^>]*>[\s\S]*?<img[^>]+(?:data-original|data-src|src)=[\'"]([^\'"]+)[\'"]', html, re.I)
        if not img_m:
            img_m = re.search(r'<div[^>]*class=[\'"][^\'"]*poster[^\'"]*[\'"][^>]*>[\s\S]*?<img[^>]+(?:data-original|data-src|src)=[\'"]([^\'"]+)[\'"]', html, re.I)
        if not img_m:
            img_m = re.search(r'<img[^>]+class=[\'"][^\'"]*lazy[^\'"]*[\'"][^>]+(?:data-original|data-src|src)=[\'"]([^\'"]+)[\'"]', html, re.I)
        if img_m:
            pic = img_m.group(1).strip()
            if pic.startswith("//"):
                pic = "https:" + pic
            elif pic.startswith("/"):
                pic = urllib.parse.urljoin(success_url, pic)
        type_name = "专区"
        crumb_m = re.search(r'当前位置：[\s\S]{0,300}?<a[^>]+href=[\'"][^\'"]*vodtype/(\d+)[^\'"]*[\'"][^>]*>([^<]+)</a>', html, re.I)
        if crumb_m:
            type_name = crumb_m.group(2).strip()
        else:
            type_m = re.search(r'<a[^>]+href=[\'"][^\'"]*vodtype/(\d+)[^\'"]*[\'"][^>]*>([^<]+)</a>', html, re.I)
            if type_m:
                type_name = type_m.group(2).strip()
        desc_text = ""
        desc_m = re.search(r'<div[^>]*class=[\'"][^\'"]*(?:desc|content|detail-content)[^\'"]*[\'"][^>]*>([\s\S]*?)</div>', html, re.I)
        if desc_m:
            clean_desc = re.sub(r'<[^>]+>', '', desc_m.group(1)).strip()
            if clean_desc and clean_desc != title:
                desc_lines = []
                for line in clean_desc.splitlines():
                    if "导演" in line:
                        continue
                    desc_lines.append(line)
                desc_text = "\n".join(desc_lines).strip()
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.site_url,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7))
        ]
        if desc_text:
            content_desc = "\n".join(brand_lines) + "\n" + desc_text
        else:
            rel_names = "、".join([r[0].replace("导演", "") for r in related[:6]])
            body_lines = [
                "标题：" + title.replace("导演", ""),
                "分类：" + type_name,
                "片源：默认线路",
                "编号：" + vod_id
            ]
            if rel_names:
                body_lines.append("相关推荐：" + rel_names)
            content_desc = "\n".join(brand_lines) + "\n" + "\n".join(body_lines)
        episodes = [
            "正片$" + urllib.parse.urljoin(success_url, own_href)
        ]
        for rel_name, rel_url in related:
            episodes.append(rel_name + "$" + rel_url)
        vod_detail = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "type_name": type_name,
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": "影视 | 高清原画",
            "vod_actor": "TG群: @channel",
            "vod_director": "影视",
            "vod_content": content_desc,
            "vod_play_from": "默认线路",
            "vod_play_url": "#".join(episodes)
        }
        return {
            "list": [
                vod_detail
            ]
        }

    def detailContent(self, ids):
        if not ids:
            return {
                "list": []
            }
        try:
            responses = [
                self._detail(video_id) for video_id in ids
            ]
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {
            "list": merged
        }

    def playerContent(self, flag, id, vipFlags=None):
        play_url = str(id or "").strip()
        if not play_url:
            return {
                "parse": 0,
                "msg": "缺少播放标识"
            }
        headers = {
            "User-Agent": self.headers["User-Agent"],
            "Referer": play_url
        }
        path = urllib.parse.urlsplit(play_url).path.lower()
        if path.endswith(MEDIA_EXTS):
            return {
                "parse": 0,
                "url": play_url,
                "header": headers
            }
        res = self._fetch(play_url)
        play_html = res.get("html", "")
        target_m3u8 = ""
        if play_html:
            seg_m = re.search(r'player_(?:data|aaaa)\s*=\s*(\{[\s\S]*?\})\s*;?\s*</script>', play_html, re.I)
            if not seg_m:
                seg_m = re.search(r'var\s+player_(?:data|aaaa)\s*=\s*(\{[\s\S]*?\});', play_html, re.I)
            if seg_m:
                cfg_str = seg_m.group(1)
                url_m = re.search(r'[\'"]url[\'"]\s*:\s*[\'"]([^\'"]+)[\'"]', cfg_str)
                if url_m:
                    target_m3u8 = url_m.group(1).replace("\\/", "/")
            if not target_m3u8:
                unescaped = play_html.replace("\\/", "/")
                m3u8_matches = re.findall(r'[\'"](https?://[^\'"]+\.m3u8[^\'"]*)[\'"]', unescaped, re.I)
                if m3u8_matches:
                    target_m3u8 = m3u8_matches[0]
        if target_m3u8:
            result = {
                "parse": 0,
                "url": target_m3u8,
                "header": headers
            }
            target_path = urllib.parse.urlsplit(target_m3u8).path.lower()
            if not target_path.endswith(MEDIA_EXTS):
                result["format"] = "hls"
            return result
        return {
            "parse": 0,
            "msg": "未找到播放地址"
        }

    def searchContent(self, key, quick=False, pg="1"):
        page_num = int(pg) if str(pg).isdigit() else 1
        if page_num < 1:
            page_num = 1
        encoded_key = urllib.parse.quote(str(key or ""))
        search_urls = [
            "https://ukqfm.myacetweay.buzz/vodsearch/%s----------%d---.html" % (encoded_key, page_num),
            "https://ukqfm.myacetweay.buzz/chu/vodsearch/%s----------%d---.html" % (encoded_key, page_num)
        ]
        html = ""
        success_url = ""
        for u in search_urls:
            res = self._fetch(u)
            if res.get("success") and len(res.get("html", "")) > 500:
                html = res.get("html", "")
                success_url = res.get("real_url", u)
                break
        vod_list = self._parse_vod_list(html, success_url if success_url else self.site_url) if html else []
        return self._page_result(vod_list, page_num, html)

    def action(self, action):
        return {}

    def liveContent(self, url=""):
        return {}

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            "Proxy not configured",
            {}
        ]

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return False

    def destroy(self):
        return None

