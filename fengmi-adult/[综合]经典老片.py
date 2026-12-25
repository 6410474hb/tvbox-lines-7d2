# 经典老片18 Python蜘蛛 v1.1.0（未知，2026-12-03）
import re
import json
import html
import time
import urllib.parse
import gzip
import zlib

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


def _clean_ep_name(text):
    text = str(text or "").strip()
    text = re.sub(r"\s+", " ", text)
    text = text.replace("$", "＄").replace("#", "＃")
    return text


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://allclassic.porn"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}
        self.routeMap = {
            "home": "",
            "years_40s": "40s",
            "years_50s": "50s",
            "years_60s": "60s",
            "years_70s": "70s",
            "years_80s": "80s",
            "years_90s": "90s",
            "years_2000s": "2000s",
            "dir_categories": "categories",
            "dir_models": "models",
            "dir_tags": "tags",
            "dir_catalog": "catalog",
            "dir_studios": "studios",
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
        low = (url or "").lower()
        return any(
            k in low
            for k in (
                ".m3u8",
                ".mp4",
                ".flv",
                ".mkv",
                ".avi",
                ".ts",
                ".mpd",
                "index.png",
            )
        )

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
                "final_url": "",
            }
        if target_url.startswith("//"):
            target_url = "https:" + target_url
        elif target_url.startswith("/"):
            target_url = self.siteUrl + target_url
        headers = {
            "User-Agent": self._ua,
            "Referer": referer if referer else (self.siteUrl + "/"),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Connection": "keep-alive",
        }
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(
                    target_url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS,
                        "buffer": 3,
                    },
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
                    "final_url": target_url,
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
                    "final_url": target_url,
                }
            code = resp.get("code", 0)
            raw = resp.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            if not 200 <= code < 300:
                if code in (451, 403, 429) and attempt == 0:
                    continue
                try:
                    text = raw.decode("utf-8")
                except Exception:
                    text = raw.decode("latin1", errors="ignore")
                return {
                    "code": code,
                    "text": text,
                    "bytes": b"",
                    "err": "HTTP %s" % code,
                    "final_url": target_url,
                }
            headers_out = resp.get("headers") or {}
            enc = ""
            if isinstance(headers_out, dict):
                enc = headers_out.get("Content-Encoding", "") or ""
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
            return {
                "code": code,
                "text": text,
                "bytes": raw,
                "err": "",
                "final_url": target_url,
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": target_url,
        }

    def _page_no(self, pg):
        try:
            page = int(pg)
        except (TypeError, ValueError):
            page = 1
        if page < 1:
            page = 1
        return page

    def homeContent(self, filter):
        classes = [
            {"type_id": "home", "type_name": "推荐"},
            {"type_id": "years_40s", "type_name": "40年代及以前"},
            {"type_id": "years_50s", "type_name": "50年代"},
            {"type_id": "years_60s", "type_name": "60年代"},
            {"type_id": "years_70s", "type_name": "70年代"},
            {"type_id": "years_80s", "type_name": "80年代"},
            {"type_id": "years_90s", "type_name": "90年代"},
            {"type_id": "years_2000s", "type_name": "2000年代"},
            {"type_id": "dir_categories", "type_name": "全部分类"},
            {"type_id": "dir_models", "type_name": "老牌明星"},
            {"type_id": "dir_tags", "type_name": "热门标签"},
            {"type_id": "dir_catalog", "type_name": "聚合目录"},
            {"type_id": "dir_studios", "type_name": "制作片商"},
        ]
        result = {"class": classes}
        if filter:
            filters = {}
            home_filters = [
                {
                    "key": "sort",
                    "name": "排序",
                    "init": "latest-updates",
                    "value": [
                        {"n": "最新发布", "v": "latest-updates"},
                        {"n": "评分最高", "v": "top-rated"},
                        {"n": "最受欢迎", "v": "most-popular"},
                        {"n": "最多收藏", "v": "most-favourited"},
                        {"n": "评论最多", "v": "most-commented"},
                    ],
                }
            ]
            filters["home"] = home_filters
            years_filter = [
                {
                    "key": "sort_by",
                    "name": "排序",
                    "init": "post_date",
                    "value": [
                        {"n": "按日期", "v": "post_date"},
                        {"n": "按评分", "v": "rating"},
                    ],
                }
            ]
            for y_key in (
                "years_40s",
                "years_50s",
                "years_60s",
                "years_70s",
                "years_80s",
                "years_90s",
                "years_2000s",
            ):
                filters[y_key] = years_filter
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        return self.categoryContent("home", 1, None, {})

    def _get_kvs_thumb(self, vid):
        try:
            v_int = int(vid)
            folder_idx = v_int // 1000 * 1000
            return "%s/contents/videos_screenshots/%d/%s/preview.jpg" % (
                self.siteUrl,
                folder_idx,
                vid,
            )
        except Exception:
            return "https://dummyimage.com/400x600/1e293b/ffffff.png&text=VINTAGE"

    def _parse_videos(self, html_text):
        if not html_text:
            return []
        work_html = re.sub(
            r'id=["\']list_categories_top_categories_list_thumbs["\'][\s\S]*?</div>\s*</div>',
            '',
            html_text,
            flags=re.I
        )
        work_html = re.sub(
            r'<(?:header|footer)[^>]*>[\s\S]*?</(?:header|footer)>',
            '',
            work_html,
            flags=re.I
        )
        blocks = re.findall(
            r'<div[^>]+class=["\'][^"\']*\bitem\b[^"\']*["\'][^>]*>([\s\S]*?)</div>\s*</div>',
            work_html,
            re.I
        )
        if not blocks:
            blocks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*/videos/\d+/[^"\']*["\'][\s\S]*?)(?=<a[^>]+href=["\'][^"\']*/videos/\d+/|$)',
                work_html,
                re.I
            )
        vod_list = []
        seen = set()
        for chunk in blocks:
            link_m = re.search(
                r'href=["\']([^"\']*/videos/(\d+)/([^"\']*))["\']',
                chunk,
                re.I
            )
            if not link_m:
                continue
            full_href = link_m.group(1).strip()
            vid = link_m.group(2).strip()
            slug = link_m.group(3).strip()
            if vid in seen:
                continue
            seen.add(vid)
            full_url = full_href
            if not full_url.startswith("http"):
                full_url = urllib.parse.urljoin(self.siteUrl, full_href)
            title = ""
            title_m = re.search(r'title=["\']([^"\']+)["\']', chunk, re.I)
            if title_m and len(title_m.group(1).strip()) > 1:
                title = title_m.group(1).strip()
            if not title or title.lower() in ("video", "thumb", "play"):
                t_inner = re.search(
                    r'class=["\'][^"\']*title[^"\']*["\'][^>]*>([\s\S]*?)</',
                    chunk,
                    re.I
                )
                if t_inner:
                    title = re.sub(r'<[^>]+>', '', t_inner.group(1)).strip()
            if not title:
                title = re.sub(
                    r'^\d+-?',
                    '',
                    slug.strip("/")
                ).replace("-", " ").title()
            pic = ""
            img_m = re.search(
                r'(?:data-original|data-src|data-webp)=["\']([^"\']+)["\']',
                chunk,
                re.I
            )
            if img_m and "video-thumb-pending" not in img_m.group(1):
                raw_pic = img_m.group(1).strip()
                pic = raw_pic
                if not pic.startswith("http"):
                    pic = urllib.parse.urljoin(self.siteUrl, pic)
            if not pic:
                src_m = re.search(r'\ssrc=["\']([^"\']+)["\']', chunk, re.I)
                if src_m and "video-thumb-pending" not in src_m.group(1):
                    raw_pic = src_m.group(1).strip()
                    pic = raw_pic
                    if not pic.startswith("http"):
                        pic = urllib.parse.urljoin(self.siteUrl, pic)
            if not pic:
                pic = self._get_kvs_thumb(vid)
            duration = ""
            dur_m = re.search(
                r'class=["\'][^"\']*(?:duration|time)[^"\']*["\'][^>]*>([\s\S]*?)</(?:div|span)>',
                chunk,
                re.I
            )
            if dur_m:
                duration = re.sub(r'<[^>]+>', '', dur_m.group(1)).strip()
            remarks = format_remarks("影视", duration)
            vod_list.append({
                "vod_id": full_url,
                "vod_name": title or ("经典胶片 #%s" % vid),
                "vod_pic": pic,
                "vod_remarks": remarks,
                "style": {"type": "rect", "ratio": 1.33},
            })
        return vod_list

    def _parse_catalog_direct(self, html_text):
        if not html_text:
            return []
        matches = re.findall(
            r'<a[^>]+href=["\'](?:https?://[^"\']*)?/videos/(\d+)/([^"\']*)["\'][^>]*>([\s\S]*?)</a>',
            html_text,
            re.I
        )
        vod_list = []
        seen = set()
        for vid, slug, name_html in matches:
            if vid in seen:
                continue
            seen.add(vid)
            clean_title = ""
            alt_m = re.search(r'alt=["\']([^"\']+)["\']', name_html, re.I)
            if alt_m:
                clean_title = alt_m.group(1).strip()
            if not clean_title:
                clean_title = slug.strip("/").replace("-", " ").title()
            full_url = "%s/videos/%s/%s" % (self.siteUrl, vid, slug)
            pic = self._get_kvs_thumb(vid)
            vod_list.append({
                "vod_id": full_url,
                "vod_name": clean_title,
                "vod_pic": pic,
                "vod_remarks": format_remarks("影视", "完整长片"),
                "style": {"type": "rect", "ratio": 1.33},
            })
            if len(vod_list) >= 60:
                break
        return vod_list

    def _parse_folders(self, html_text, sub_type=""):
        if not html_text:
            return []
        work_html = re.sub(
            r'id=["\']list_categories_top_categories_list_thumbs["\'][\s\S]*?</div>\s*</div>',
            '',
            html_text,
            flags=re.I
        )
        work_html = re.sub(
            r'class=["\']dropdown-thumbs["\'][\s\S]*?</div>\s*</div>',
            '',
            work_html,
            flags=re.I
        )
        work_html = re.sub(
            r'<(?:header|footer)[^>]*>[\s\S]*?</(?:header|footer)>',
            '',
            work_html,
            flags=re.I
        )
        if "model" in sub_type:
            blocks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*/models/[^"\']+["\'][\s\S]*?</a>)',
                work_html,
                re.I
            )
        elif "tag" in sub_type:
            blocks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*/tags/[^"\']+["\'][\s\S]*?</a>)',
                work_html,
                re.I
            )
        elif "studio" in sub_type:
            blocks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*/studios/[^"\']+["\'][\s\S]*?</a>)',
                work_html,
                re.I
            )
        else:
            blocks = re.findall(
                r'(<a[^>]+class=["\'][^"\']*\bths\b[^"\']*["\'][^>]*>[\s\S]*?</a>)',
                work_html,
                re.I
            )
        if not blocks or len(blocks) < 20:
            blocks = re.findall(
                r'(<a[^>]+href=["\'][^"\']*/categories/[^"\']+["\'][\s\S]*?</a>)',
                work_html,
                re.I
            )
        grouped = {}
        order = []
        for chunk in blocks:
            link_m = re.search(r'href=["\']([^"\']+)["\']', chunk, re.I)
            if not link_m:
                continue
            href = link_m.group(1).strip()
            if href.startswith("javascript:") or href == "#" or not href:
                continue
            if href.rstrip("/") in (
                self.siteUrl,
                self.siteUrl + "/categories",
                self.siteUrl + "/models",
                self.siteUrl + "/tags",
                self.siteUrl + "/studios",
            ):
                continue
            full_url = href
            if not full_url.startswith("http"):
                full_url = urllib.parse.urljoin(self.siteUrl, href)
            last_seg = full_url.rstrip("/").split("/")[-1]
            if last_seg.isdigit():
                continue
            if full_url not in grouped:
                grouped[full_url] = []
                order.append(full_url)
            grouped[full_url].append(chunk)
        vod_list = []
        for full_url in order:
            chunks = grouped[full_url]
            picked = chunks[0]
            for chunk in chunks:
                img_m = re.search(
                    r'<img[^>]+(?:src|data-src|data-original)=["\']([^"\']+)["\']',
                    chunk,
                    re.I
                )
                if img_m and "pending" not in img_m.group(1):
                    picked = chunk
                    break
            chunk = picked
            title = ""
            title_m = re.search(
                r'alt=["\']([^"\']+)["\']|title=["\']([^"\']+)["\']',
                chunk,
                re.I
            )
            if title_m:
                title = title_m.group(1) or title_m.group(2)
            if not title:
                t_inner = re.search(
                    r'class=["\'][^"\']*(?:title|name)[^"\']*["\'][^>]*>([\s\S]*?)</',
                    chunk,
                    re.I
                )
                if t_inner:
                    title = re.sub(r'<[^>]+>', '', t_inner.group(1)).strip()
            if not title:
                title = full_url.rstrip("/").split("/")[-1].replace("-", " ").title()
            pic = ""
            img_m = re.search(
                r'<img[^>]+(?:src|data-src|data-original)=["\']([^"\']+)["\']',
                chunk,
                re.I
            )
            if img_m:
                raw_pic = img_m.group(1).strip()
                if "pending" not in raw_pic:
                    pic = raw_pic
                    if not pic.startswith("http"):
                        pic = urllib.parse.urljoin(self.siteUrl, pic)
            count_m = re.search(
                r'(\d+)\s*(?:videos|部|movies)',
                chunk,
                re.I
            )
            count_str = ""
            if count_m:
                count_str = "%s部" % count_m.group(1)
            remarks = format_remarks("影视", count_str)
            if "categories" in sub_type:
                style_type = {"type": "rect", "ratio": 1.33}
            elif "model" in sub_type:
                style_type = {"type": "rect", "ratio": 0.75}
            elif "studio" in sub_type:
                style_type = {"type": "rect", "ratio": 2.67}
            else:
                style_type = {"type": "rect", "ratio": 0.67}
            vod_list.append({
                "vod_id": "folder@@" + full_url,
                "vod_name": title,
                "vod_pic": pic or "https://dummyimage.com/400x600/1e293b/ffffff.png&text=DIR",
                "vod_remarks": remarks,
                "vod_tag": "folder",
                "style": style_type,
            })
        return vod_list

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_no(pg)
        raw_tid = str(tid).strip("/")
        ext = extend
        if isinstance(ext, str) and ext.strip():
            try:
                ext = json.loads(ext)
            except Exception:
                ext = {}
        if not isinstance(ext, dict):
            ext = {}
        if raw_tid.startswith("folder@@"):
            target_url = raw_tid.replace("folder@@", "")
            if page > 1:
                target_url = target_url.rstrip("/") + ("/%d/" % page)
            res = self._fetch(target_url)
            v_list = self._parse_videos(res.get("text", ""))
            pagecount = 1
            if v_list:
                pagecount = page + 1 if len(v_list) >= 20 else max(page, 1)
            return {
                "page": page,
                "pagecount": pagecount,
                "limit": 20,
                "total": 0,
                "list": v_list,
            }
        route_slug = self.routeMap.get(raw_tid, raw_tid)
        is_folder_dir = raw_tid in (
            "dir_categories",
            "dir_models",
            "dir_tags",
            "dir_studios",
        )
        if is_folder_dir:
            if page > 1:
                req_url = "%s/%s/%d/" % (self.siteUrl, route_slug, page)
            else:
                req_url = "%s/%s/" % (self.siteUrl, route_slug)
            res = self._fetch(req_url)
            v_list = self._parse_folders(res.get("text", ""), raw_tid)
        elif raw_tid == "dir_catalog":
            req_url = "%s/catalog/" % self.siteUrl
            res = self._fetch(req_url)
            v_list = self._parse_catalog_direct(res.get("text", ""))
        elif raw_tid == "home":
            sort_val = ext.get("sort", "latest-updates")
            if sort_val and sort_val != "latest-updates":
                if page > 1:
                    req_url = "%s/%s/%d/" % (self.siteUrl, sort_val, page)
                else:
                    req_url = "%s/%s/" % (self.siteUrl, sort_val)
            else:
                if page > 1:
                    req_url = "%s/page/%d/" % (self.siteUrl, page)
                else:
                    req_url = self.siteUrl + "/"
            res = self._fetch(req_url)
            v_list = self._parse_videos(res.get("text", ""))
        else:
            sort_by = ext.get("sort_by", "post_date")
            ts = int(time.time() * 1000)
            base_year_url = "%s/%s/" % (self.siteUrl, route_slug)
            if page > 1:
                base_year_url = "%s/%s/%d/" % (self.siteUrl, route_slug, page)
            req_url = "%s?mode=async&function=get_block&block_id=list_videos_years_videos_list&sort_by=%s&_=%s" % (
                base_year_url,
                sort_by,
                ts,
            )
            res = self._fetch(
                req_url,
                referer=self.siteUrl + "/" + route_slug + "/"
            )
            v_list = self._parse_videos(res.get("text", ""))
            if not v_list:
                res_fallback = self._fetch(base_year_url)
                v_list = self._parse_videos(res_fallback.get("text", ""))
        pagecount = 1
        if v_list:
            pagecount = page + 1 if len(v_list) >= 20 else max(page, 1)
        return {
            "page": page,
            "pagecount": pagecount,
            "limit": len(v_list) if v_list else 20,
            "total": 0,
            "list": v_list,
        }

    def _extract_play_url(self, page_html):
        if not page_html:
            return ""
        m = re.search(r"videoUrl:\s*'([^']+)'", page_html)
        if m:
            return m.group(1).strip()
        fv = re.search(r'flashvars\s*=\s*(\{[\s\S]*?\});', page_html)
        if fv:
            v = re.search(
                r'["\']?video_url["\']?\s*:\s*["\']([^"\']+)["\']',
                fv.group(1)
            )
            if v:
                return v.group(1).strip()
        return ""

    def _detail(self, video_id):
        target_url = str(video_id)
        if not target_url.startswith("http"):
            target_url = urllib.parse.urljoin(self.siteUrl, target_url)
        res = self._fetch(target_url)
        page_html = res.get("text", "")
        if res.get("code", 0) != 200 or not page_html:
            raise ValueError("详情加载失败")
        title_m = re.search(r'<title>([\s\S]*?)</title>', page_html, re.I)
        if not title_m:
            raise ValueError("详情解析失败")
        vod_name = title_m.group(1)
        vod_name = vod_name.replace(". Best vintage porn videos", "")
        vod_name = vod_name.replace(". Vintage Porn", "")
        vod_name = vod_name.strip()
        if not vod_name:
            vod_name = target_url.rstrip("/").split("/")[-1].replace("-", " ").title()
        vid_m = re.search(r'/videos/(\d+)/', target_url)
        if not vid_m:
            raise ValueError("影片编号无效")
        vid = vid_m.group(1)
        vod_pic = self._get_kvs_thumb(vid)
        real_play_url = self._extract_play_url(page_html)
        if not real_play_url:
            embed_url = "%s/embed/%s" % (self.siteUrl, vid)
            em_res = self._fetch(embed_url, referer=target_url)
            real_play_url = self._extract_play_url(em_res.get("text", ""))
        if not real_play_url:
            real_play_url = target_url
        desc_text = ""
        dm = re.search(r'description-container">([\s\S]*?)</div>', page_html)
        if dm:
            raw_desc = re.sub(r'<[^>]+>', ' ', dm.group(1))
            raw_desc = html.unescape(raw_desc)
            raw_desc = re.sub(r'\s+', ' ', raw_desc).strip()
            desc_text = raw_desc
        if len(desc_text) > 600:
            desc_text = desc_text[:600].strip()
        related = []
        rel_idx = page_html.find("list_videos_related_videos")
        if rel_idx >= 0:
            tail = page_html[rel_idx:]
            anchors = re.findall(
                r'<a[^>]+href=["\']([^"\']*/videos/(\d+)/[^"\']*)["\'][^>]*>([\s\S]*?)</a>',
                tail
            )
            seen_rel = set()
            for href, rvid, inner in anchors:
                if rvid == vid or rvid in seen_rel:
                    continue
                seen_rel.add(rvid)
                alt_m = re.search(r'alt=["\']([^"\']+)["\']', inner)
                if alt_m:
                    rname = alt_m.group(1).strip()
                else:
                    rname = re.sub(r'<[^>]+>', '', inner).strip()
                    rname = re.sub(r'\s+', ' ', rname)
                if not rname:
                    continue
                rurl = href
                if not rurl.startswith("http"):
                    rurl = urllib.parse.urljoin(self.siteUrl, href)
                related.append((rurl, rname))
        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]
        if desc_text:
            vod_content = "\n".join(brand_lines) + "\n" + desc_text
        else:
            fb = []
            fb.append("标题：" + vod_name)
            cat_slugs = []
            for slug in re.findall(r'/categories/([a-z0-9\-]+)/', page_html):
                if slug not in cat_slugs:
                    cat_slugs.append(slug)
            if cat_slugs:
                cat_names = "、".join(
                    [s.replace("-", " ").title() for s in cat_slugs[:8]]
                )
            else:
                cat_names = "经典老片"
            fb.append("分类：" + cat_names)
            fb.append("片源：" + self.siteUrl)
            fb.append("编号：" + vid)
            if related:
                fb.append("相关推荐：")
                for i, (_rurl, rname) in enumerate(related[:6]):
                    fb.append(str(i + 1) + ". " + rname)
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(fb)
        vod_content = vod_content.replace("&", "&amp;")
        vod_content = vod_content.replace("<", "&lt;")
        vod_content = vod_content.replace(">", "&gt;")
        froms = ["默认线路"]
        urls = ["超清正片$" + real_play_url]
        if related:
            froms.append("相关推荐")
            urls.append("#".join(
                [
                    _clean_ep_name(rname) + "$rel:" + rurl
                    for rurl, rname in related
                ]
            ))
        vod = {
            "vod_id": target_url,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_bg": vod_pic,
            "vod_background": vod_pic,
            "vod_banner": vod_pic,
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks("影视", "超清原片"),
            "vod_content": vod_content,
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(urls),
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        id_list = list(ids)
        if len(id_list) == 1:
            only = str(id_list[0])
            if only.startswith("folder@@"):
                return self.categoryContent(only, 1, None, {})
        try:
            responses = [self._detail(video_id) for video_id in id_list]
        except Exception as e:
            return {"list": [], "msg": str(e) or "详情加载失败"}
        merged = []
        for response in responses:
            merged.extend(response.get("list") or [])
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw = str(id or "").strip()
        if not raw:
            return {"parse": 0, "url": "", "msg": "缺少播放地址"}
        desc = ""
        value = raw
        if value.startswith("rel:"):
            rel_url = value[4:].strip()
            if not rel_url:
                return {"parse": 0, "url": "", "msg": "相关视频编号无效"}
            detail = self.detailContent([rel_url])
            vods = detail.get("list") or []
            if not vods:
                return {
                    "parse": 0,
                    "url": "",
                    "msg": detail.get("msg") or "相关视频详情加载失败",
                }
            play_url = vods[0].get("vod_play_url", "")
            if not play_url:
                return {"parse": 0, "url": "", "msg": "相关视频无播放源"}
            first_ep = play_url.split("$$$")[0].split("#")[0]
            if "$" not in first_ep:
                return {"parse": 0, "url": "", "msg": "相关视频播放源解析失败"}
            value = first_ep.split("$", 1)[1]
            if value.startswith("rel:"):
                return {"parse": 0, "url": "", "msg": "相关视频无播放源"}
            desc = vods[0].get("vod_name", "")
        play_url = value
        if "/videos/" in play_url and "get_file" not in play_url:
            res = self._fetch(play_url)
            cand = self._extract_play_url(res.get("text", ""))
            if cand:
                play_url = cand
        if not play_url.startswith("http"):
            return {"parse": 0, "url": "", "msg": "播放地址无效"}
        if "/videos/" in play_url:
            return {"parse": 0, "url": "", "msg": "播放解析失败"}
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl,
        }
        result = {
            "parse": 0,
            "url": play_url,
            "header": headers,
        }
        if desc:
            result["desc"] = desc
        if ".m3u8" not in play_url.lower():
            suffixes = (
                ".mp4",
                ".mkv",
                ".flv",
                ".ts",
                ".mpd",
                ".avi",
                ".mov",
                ".webm",
            )
            if not any(k in play_url.lower() for k in suffixes):
                result["format"] = "hls"
        return result

    def searchContent(self, key, quick, pg="1"):
        page = self._page_no(pg)
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0,
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

