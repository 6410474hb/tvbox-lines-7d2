# Jable FongMi 爬虫 v1.1.0（Kavi，2026-12-03）
import gzip
import html as html_lib
import json
import re
import time
import urllib.parse
import zlib
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urljoin
from urllib.parse import urlsplit

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

BRAND_ACTOR = "TG群: @channel"
BRAND_DIRECTOR = "影视"
PLAY_FROM = "默认线路"


class WafBlockedError(RuntimeError):
    pass


class _WafSignal(RuntimeError):
    pass


def _header(headers, name):
    if not isinstance(headers, dict):
        return ""
    wanted = str(name).lower()
    for key, value in headers.items():
        if str(key).lower() == wanted:
            if isinstance(value, list):
                return str(value[0]) if value else ""
            return str(value or "")
    return ""


def _sanitize_synopsis(text):
    lines = []
    for line in str(text or "").splitlines():
        value = line.strip()
        if not value:
            continue
        if "导演" in value:
            continue
        if "已为您解析汇聚" in value:
            continue
        if re.fullmatch(r"(?:共\s*)?\d+\s*(?:集|P|张图片|话)", value):
            continue
        lines.append(value)
    return "\n".join(lines)


class Spider(BaseSpider):
    name = "Jable直播放"
    host = "https://jable01.net"
    backend_parse = False
    category_mode = False
    categoryMode = False

    DEFAULT_HOSTS = (
        "https://jable01.net",
        "https://jable666.net",
        "https://jable.sbs",
        "https://91jable.sbs",
        "https://jable.tv",
    )

    PLAY_PREFIX = "jable-play:"
    ERROR_PREFIX = "jable-error:"
    CATEGORY_ERROR_PREFIX = "jable-category-error:"
    DEFAULT_PIC = "https://jable.sbs/favicon.ico"
    COOKIE_GATE = "x-index-auth=authed"

    CATEGORY_SPECS = (
        ("latest-updates", "最近更新", "/latest-updates/"),
        ("hot", "热门影片", "/hot/"),
        ("new-release", "最新上市", "/new-release/"),
        ("chinese-subtitle", "中文字幕", "/categories/chinese-subtitle/"),
        ("roleplay", "角色剧情", "/categories/roleplay/"),
        ("uniform", "制服诱惑", "/categories/uniform/"),
        ("pantyhose", "丝袜美腿", "/categories/pantyhose/"),
        ("sex-only", "直接开啪", "/categories/sex-only/"),
        ("bdsm", "主奴调教", "/categories/bdsm/"),
        ("groupsex", "多P群交", "/categories/groupsex/"),
        ("pov", "男友视角", "/categories/pov/"),
        ("insult", "凌辱快感", "/categories/insult/"),
        ("private-cam", "盗摄偷拍", "/categories/private-cam/"),
        ("uncensored", "无码解放", "/categories/uncensored/"),
        ("lesbian", "女同欢愉", "/categories/lesbian/"),
    )
    GLOBAL_CATEGORY_IDS = frozenset(
        {
            "latest-updates",
            "hot",
            "new-release",
        }
    )
    SORTS = (
        ("近期最佳", "post_date_and_popularity"),
        ("最近更新", "post_date"),
        ("最多观看", "video_viewed"),
        ("最高收藏", "most_favourited"),
    )
    SORT_VALUES = frozenset(value for _, value in SORTS)

    BLOCKED_HOSTS = frozenset(
        {
            "go.mayzaent.com",
            "go.mnaspm.com",
            "a.labadena.com",
            "ads.adxadserv.com",
            "static.adxadserv.com",
            "cdn.tapioni.com",
            "cdn2.tapioni.com",
            "t.fluxtrck.site",
            "s.zline0.com",
            "imasdk.googleapis.com",
            "www.googletagmanager.com",
            "a.magsrv.com",
            "syndication.exosrv.com",
            "go.stripchat.cam",
            "141jj.com",
            "theporndude.com",
            "fuu78.com",
            "fuu79.com",
        }
    )
    ASSET_HOSTS = frozenset(
        {
            "assets.jable.tv",
            "assets-cdn.jable.tv",
        }
    )
    IMAGE_HOST_SUFFIXES = (
        ".piccdn2.cfd",
        ".vcwinford.cc",
    )
    CHALLENGE_MARKERS = (
        "just a moment",
        "/cdn-cgi/challenge-platform",
        "_cf_chl_opt",
        "cf-turnstile",
        "turnstile",
        "attention required",
    )
    CONTENT_MARKERS = (
        'class="video-img-box',
        "class='video-img-box",
        "var hlsurl",
        'id="player"',
        "list_videos_common_videos_list",
    )

    VIDEO_LINK_RE = re.compile(r"/(?:s0/)?videos/([^/?#]+)/?", re.I)
    HLS_RE = re.compile(
        r"\b(?:var|let|const)\s+hlsUrl\s*=\s*(['\"])(https?://.+?)\1",
        re.I | re.S,
    )
    HLS_FALLBACK_RE = re.compile(
        r"(['\"])(https?://[^'\"]+?\.m3u8(?:\?[^'\"]*)?)\1",
        re.I,
    )
    PAGE_RE = re.compile(r"/(\d+)/?(?:[?#]|$)")
    DATE_RE = re.compile(r"上市於\s*(\d{4}-\d{2}-\d{2})")
    CODE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,79}$", re.I)
    VIDEO_URL_RE = re.compile(r"\.m3u8(?:$|[?#])", re.I)

    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.timeout = 5
        self.manifest_timeout = 8
        self.cache_ttl = 30
        self.verify_tls = True
        self.trust_env = True
        self.proxy = ""
        self.fallback_hosts = list(self.DEFAULT_HOSTS)
        self._active_host = self.host
        self.expose_stable_line = True
        self.diagnostic_card = False
        self.user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )

    def init(self, extend=""):
        config = self._parse_config(extend)
        configured_host = str(config.get("host") or self.host).strip().rstrip("/")
        if configured_host.startswith(("http://", "https://")):
            self.host = configured_host
        if "fallback_hosts" in config:
            self.fallback_hosts = self._parse_hosts(config.get("fallback_hosts"))
        else:
            self.fallback_hosts = list(self.DEFAULT_HOSTS)
        self._active_host = self.host
        self.timeout = self._bounded_int(config.get("timeout"), self.timeout, 5, 8)
        self.manifest_timeout = self._bounded_int(
            config.get("manifest_timeout"),
            self.manifest_timeout,
            3,
            8,
        )
        self.cache_ttl = self._bounded_int(
            config.get("cache_ttl"),
            self.cache_ttl,
            0,
            300,
        )
        self.verify_tls = self._bool_value(config.get("verify_tls"), self.verify_tls)
        self.trust_env = self._bool_value(config.get("trust_env"), self.trust_env)
        self.expose_stable_line = self._bool_value(
            config.get("expose_stable_line"),
            self.expose_stable_line,
        )
        self.diagnostic_card = self._bool_value(
            config.get("diagnostic_card"),
            self.diagnostic_card,
        )
        self.proxy = str(config.get("proxy") or "").strip()
        configured_ua = str(config.get("user_agent") or "").strip()
        if configured_ua:
            self.user_agent = configured_ua
        return None

    def destroy(self):
        try:
            self.net.clearCache()
        except Exception:
            pass
        return None

    def isVideoFormat(self, url):
        return bool(self.VIDEO_URL_RE.search(str(url or "")))

    def manualVideoCheck(self):
        return False

    def proxy(self, params):
        return [
            404,
            "text/plain; charset=utf-8",
            b"not found",
            {},
        ]

    def homeContent(self, filter):
        classes = []
        for type_id, type_name, _ in self.CATEGORY_SPECS:
            classes.append(
                {
                    "type_id": type_id,
                    "type_name": type_name,
                }
            )
        result = {"class": classes}
        if filter:
            filters = {}
            for type_id, _, _ in self.CATEGORY_SPECS:
                if type_id in self.GLOBAL_CATEGORY_IDS:
                    continue
                sort_values = []
                for label, value in self.SORTS:
                    sort_values.append(
                        {
                            "n": label,
                            "v": value,
                        }
                    )
                filters[type_id] = [
                    {
                        "key": "sort",
                        "name": "排序",
                        "init": "",
                        "value": sort_values,
                    }
                ]
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        result = self.categoryContent("latest-updates", "1", False, {})
        return {
            "list": result.get("list", []),
            "msg": result.get("msg", ""),
        }

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_number(pg)
        spec = self._category_spec(tid)
        if spec is None:
            return self._empty_page(page, "未知分类")
        type_id, _, base_path = spec
        path = self._paged_path(base_path, page)
        if type_id not in self.GLOBAL_CATEGORY_IDS:
            sort_value = self._selected_sort(extend)
            if sort_value:
                path += "?sort_by=" + quote(sort_value, safe="")
        try:
            source, page_url = self._request_text(path)
            result = self._parse_list_page(source, page, page_url)
            if self.diagnostic_card and not result.get("list"):
                return self._category_failure(
                    page,
                    "selector_mismatch: HTTP 页面未匹配到视频卡片",
                )
            return result
        except Exception as exc:
            return self._category_failure(page, "分类读取失败: %s" % exc)

    def searchContent(self, key, quick, pg="1"):
        keyword = self._clean_text(key)
        page = self._page_number(pg)
        if not keyword:
            return self._empty_page(page)
        segment = re.sub(r"[\\/\s]+", "-", keyword).strip("-").lower()
        segment = quote(segment, safe="-._~")
        path = "/search/%s/" % segment
        if page > 1:
            path += "%d/" % page
        try:
            source, page_url = self._request_text(path)
            return self._parse_list_page(source, page, page_url)
        except Exception as exc:
            return self._empty_page(page, "搜索失败: %s" % exc)

    def _detail(self, raw_id):
        if str(raw_id or "").startswith(self.CATEGORY_ERROR_PREFIX):
            message = unquote(str(raw_id)[len(self.CATEGORY_ERROR_PREFIX):])
            return {
                "list": [],
                "msg": message or "分类诊断",
            }
        code = self._normalize_code(raw_id)
        if not code:
            return {
                "list": [],
                "msg": "未找到该影片",
            }
        last_error = None
        for attempt in range(2):
            try:
                source, page_url = self._request_text(self._detail_path(code))
                vod, _ = self._parse_detail_page(source, code, page_url)
                return {"list": [vod]}
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    self.net.sleep(250)
                    continue
        return {
            "list": [],
            "msg": str(last_error) or "详情读取失败",
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as exc:
            return {
                "list": [],
                "msg": str(exc) or "详情读取失败",
            }
        for response in responses:
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片",
                }
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        return {"list": merged}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if value.startswith(self.ERROR_PREFIX):
            return self._player_error(
                "detail_error",
                unquote(value[len(self.ERROR_PREFIX):]),
            )
        if "@@@" in value:
            detail_url = value.split("@@@", 1)[0].strip()
            if not self._is_allowed_html_url(detail_url):
                return self._player_error("media_host_rejected", "播放地址不在媒体白名单")
            try:
                source, page_url = self._request_text(detail_url, fresh=True)
                code = self._code_from_url(detail_url)
                _, media = self._parse_detail_page(source, code, page_url)
                return self._player_result(media["url"], media["referer"])
            except WafBlockedError as exc:
                return self._player_error("blocked_by_waf", str(exc))
            except Exception as exc:
                return self._player_error(
                    "hls_resolve_failed",
                    "推荐视频播放地址解析失败: %s" % exc,
                )
        parsed = self._parse_play_id(value)
        if parsed is None:
            if value.startswith(("http://", "https://")):
                if not self._is_allowed_media_url(value):
                    return self._player_error("media_host_rejected", "播放地址不在媒体白名单")
                return self._player_result(value, "")
            return self._player_error("invalid_play_id", "无法识别播放 ID")
        mode, code = parsed
        last_error = None
        for attempt in range(2):
            try:
                source, page_url = self._request_text(
                    self._detail_path(code),
                    fresh=True,
                )
                _, media = self._parse_detail_page(source, code, page_url)
                media_url = media["url"]
                if self._signed_url_expired(media_url):
                    raise RuntimeError("signed_url_expired")
                if mode == "stable":
                    self._probe_manifest(media_url, media["referer"])
                return self._player_result(media_url, media["referer"])
            except WafBlockedError as exc:
                return self._player_error("blocked_by_waf", str(exc))
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    self.net.sleep(250)
                    continue
        code_name = self._player_error_code(last_error)
        if mode == "stable":
            mode_name = "稳定"
        else:
            mode_name = "快速"
        return self._player_error(
            code_name,
            "%s播放地址解析失败: %s" % (mode_name, last_error),
        )

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def _headers(self):
        return {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,zh-TW;q=0.8,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Cache-Control": "no-cache",
            "Cookie": self.COOKIE_GATE,
        }

    def _fetch_url(self, url):
        current = url
        for _ in range(6):
            response = self.net.req(
                current,
                {
                    "headers": self._headers(),
                    "timeout": self.timeout * 1000,
                    "buffer": 3,
                    "redirect": 0,
                },
            )
            if response.get("error"):
                raise RuntimeError(str(response.get("error")))
            code = int(response.get("code", 0))
            headers = response.get("headers") or {}
            raw = response.get("content", b"")
            if isinstance(raw, str):
                raw = raw.encode("utf-8")
            source = self._decode_body(bytes(raw), headers)
            if code in (301, 302, 303, 307, 308):
                location = _header(headers, "Location")
                if location:
                    nxt = urljoin(current, location)
                    if not self._is_allowed_html_url(nxt):
                        raise RuntimeError(
                            "已阻止外域跳转: %s" % (urlsplit(nxt).hostname or "")
                        )
                    current = nxt
                    continue
            return code, source, headers, current
        raise RuntimeError("重定向次数过多")

    def _fetch_and_validate(self, url):
        code, source, headers, final_url = self._fetch_url(url)
        if self._looks_like_challenge(code, source, headers):
            raise _WafSignal(urlsplit(final_url).hostname or "unknown")
        if not 200 <= code < 300:
            raise RuntimeError("HTTP %s" % code)
        return [source, final_url]

    def _request_text(self, path, fresh=False):
        urls = self._request_urls(path)
        if not urls:
            raise RuntimeError("已阻止非站点 HTML 请求")
        request_errors = []
        waf_hosts = []
        for url in urls:
            try:
                if not fresh and self.cache_ttl > 0:
                    cached = self.net.cached(
                        "jable:" + url,
                        {
                            "ttl": self.cache_ttl * 1000,
                            "stale": False,
                        },
                        lambda u=url: self._fetch_and_validate(u),
                    )
                    source, final_url = cached[0], cached[1]
                else:
                    source, final_url = self._fetch_and_validate(url)
                self._active_host = self._origin(final_url)
                return source, final_url
            except _WafSignal as exc:
                waf_hosts.append(str(exc) or "unknown")
                continue
            except Exception as exc:
                request_errors.append(
                    "%s: %s" % (urlsplit(url).hostname or "unknown", exc)
                )
        if waf_hosts:
            raise WafBlockedError(
                "blocked_by_waf: %s 挑战需要可见浏览器或站点授权接口"
                % ",".join(dict.fromkeys(waf_hosts))
            )
        raise RuntimeError("网络请求失败: %s" % "; ".join(request_errors))

    @staticmethod
    def _decode_body(raw, headers):
        data = bytes(raw or b"")
        encoding = _header(headers, "Content-Encoding")
        if data[:2] == b"\x1f\x8b" or "gzip" in encoding.lower():
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        elif "deflate" in encoding.lower():
            try:
                data = zlib.decompress(data)
            except Exception:
                try:
                    data = zlib.decompress(data, -zlib.MAX_WBITS)
                except Exception:
                    pass
        declared = ""
        content_type = _header(headers, "Content-Type")
        charset_match = re.search(r"charset=([a-z0-9_-]+)", content_type, re.I)
        if charset_match:
            declared = charset_match.group(1)
        if not declared:
            match = re.search(
                rb'<meta[^>]+charset=["\']?([a-z0-9_-]+)',
                data[:4096],
                re.I,
            )
            if match:
                declared = match.group(1).decode("ascii", "replace")
        normalized = (declared or "").strip().lower().replace("_", "-")
        if not normalized or normalized in {
            "iso-8859-1",
            "utf-32",
            "utf-32le",
            "utf-32be",
            "usc4 little endian",
            "usc4 big endian",
        }:
            chosen = "utf-8"
        else:
            chosen = declared
        try:
            return data.decode(chosen, errors="replace")
        except (LookupError, UnicodeError):
            return data.decode("utf-8", errors="replace")

    def _probe_manifest(self, media_url, referer):
        if not self._is_allowed_media_url(media_url):
            raise RuntimeError("media_host_rejected")
        current = media_url
        for _ in range(6):
            response = self.net.req(
                current,
                {
                    "headers": self._player_headers(referer, manifest=True),
                    "timeout": self.manifest_timeout * 1000,
                    "buffer": 3,
                    "redirect": 0,
                },
            )
            if response.get("error"):
                raise RuntimeError(str(response.get("error")))
            code = int(response.get("code", 0))
            headers = response.get("headers") or {}
            if code in (301, 302, 303, 307, 308):
                location = _header(headers, "Location")
                if location:
                    nxt = urljoin(current, location)
                    if not self._is_allowed_media_redirect(media_url, nxt):
                        raise RuntimeError("media_redirect_rejected")
                    current = nxt
                    continue
            if not self._is_allowed_media_redirect(media_url, current):
                raise RuntimeError("media_redirect_rejected")
            if not 200 <= code < 300:
                raise RuntimeError("manifest_http_%s" % code)
            raw = response.get("content", b"")
            if isinstance(raw, bytes):
                source = raw.decode("utf-8", errors="replace")
            else:
                source = str(raw or "")
            if "#EXTM3U" not in source[:262144]:
                raise RuntimeError("manifest_invalid")
            return True
        raise RuntimeError("media_redirect_rejected")

    def _parse_list_page(self, source, page, page_url):
        items = []
        seen = set()
        for part in str(source or "").split("video-img-box")[1:]:
            link = re.search(
                r'<a[^>]+href="([^"]*?/videos/([^/?#" ]+)/?)"',
                part,
            )
            if not link:
                continue
            code = self._normalize_code(link.group(2))
            if not code or code in seen:
                continue
            seen.add(code)
            title = ""
            title_match = re.search(
                r'<h6[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*>([\s\S]*?)</a>',
                part,
            )
            if title_match:
                title = self._clean_text(
                    re.sub(r"<[^>]+>", "", title_match.group(1))
                )
            if not title:
                alt_match = re.search(r'<img[^>]+alt="([^"]*)"', part)
                if alt_match:
                    title = self._clean_text(alt_match.group(1))
            title = title or code.upper()
            pic = ""
            img_tag = re.search(r"<img[^>]+>", part)
            if img_tag:
                tag = img_tag.group(0)
                for attr in (
                    "data-src",
                    "data-original",
                    "data-lazy-src",
                    "data-lazyload",
                    "src",
                ):
                    attr_match = re.search(attr + r'="([^"]+)"', tag)
                    if attr_match:
                        candidate = urljoin(
                            page_url,
                            html_lib.unescape(attr_match.group(1)),
                        )
                        if self._is_allowed_image_url(candidate):
                            pic = candidate
                        break
            duration = ""
            duration_match = re.search(
                r'<span[^>]+class="[^"]*label[^"]*"[^>]*>([^<]+)</span>',
                part,
            )
            if duration_match:
                duration = self._clean_text(duration_match.group(1))
            items.append(
                {
                    "vod_id": code,
                    "vod_name": title,
                    "vod_pic": pic or self.DEFAULT_PIC,
                    "vod_remarks": self._format_remarks(duration or "HLS"),
                    "style": {
                        "type": "rect",
                        "ratio": 1.78,
                    },
                }
            )
        pagecount = page
        for tag_match in re.finditer(r"<a\b[^>]*>", str(source or "")):
            tag = tag_match.group(0)
            if "pagination" not in tag:
                continue
            href_match = re.search(r'href="([^"]+)"', tag)
            if not href_match:
                continue
            num_match = self.PAGE_RE.search(href_match.group(1))
            if num_match:
                pagecount = max(pagecount, self._page_number(num_match.group(1)))
        limit = len(items) or 24
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": 0,
        }

    def _parse_detail_page(self, source, code, page_url):
        text = str(source or "")
        title = self._meta_content(text, "og:title")
        if not title:
            h4 = re.search(
                r"<section[^>]*video-info[^>]*>[\s\S]*?<h4[^>]*>([\s\S]*?)</h4>",
                text,
            )
            if h4:
                title = self._clean_text(re.sub(r"<[^>]+>", "", h4.group(1)))
        title = title or code.upper()
        pic = self._meta_content(text, "og:image")
        if not pic:
            poster = re.search(r'<video[^>]+poster="([^"]+)"', text)
            if poster:
                pic = poster.group(1)
        pic = urljoin(page_url, html_lib.unescape(pic)) if pic else ""
        if not self._is_allowed_image_url(pic):
            pic = self.DEFAULT_PIC
        description = self._meta_content(text, "description")
        if not description:
            description = self._meta_content(text, "og:description")
        keywords = self._meta_content(text, "keywords")
        keyword_list = []
        for part in re.split(r"[,，、]", keywords):
            cleaned = self._clean_text(part)
            if cleaned and cleaned not in keyword_list:
                keyword_list.append(cleaned)
        actors = []
        for block in re.finditer(
            r'<a\b[^>]*class="model"[^>]*>[\s\S]*?</a>',
            text,
        ):
            title_match = re.search(r'title="([^"]+)"', block.group(0))
            if title_match:
                name = self._clean_text(title_match.group(1))
                if name and name not in actors:
                    actors.append(name)
        theme_names = [
            type_name
            for type_id, type_name, _ in self.CATEGORY_SPECS
            if type_id not in self.GLOBAL_CATEGORY_IDS
        ]
        categories = [name for name in keyword_list if name in theme_names]
        tags = [
            name
            for name in keyword_list
            if name not in theme_names and name not in actors
        ]
        body_text = self._clean_text(
            re.sub(r"<[^>]+>", " ", self._section_text(text, "video-info"))
        )
        release_match = self.DATE_RE.search(body_text)
        release_date = release_match.group(1) if release_match else ""
        hls_url = self._extract_hls_url(text)
        if self._is_allowed_html_url(page_url):
            referer = str(page_url)
        else:
            referer = self._canonical_detail_url(code)
        related = self._related_cards(text, code)
        synopsis = _sanitize_synopsis(description)
        if synopsis:
            content = self._brand_block() + "\n" + synopsis
        else:
            lines = [
                "标题：" + title,
                "分类：" + ", ".join(categories),
                "片源：" + self._active_host,
                "编号：" + code,
            ]
            for related_code, related_title in related[:6]:
                lines.append("相关推荐：" + related_title)
            content = self._brand_block() + "\n" + "\n".join(lines)
        line1_parts = [
            "%s$%s"
            % (
                self._clean_episode_name("快速播放"),
                self.PLAY_PREFIX + "fast:" + code,
            )
        ]
        for related_code, related_title in related:
            clean_title = self._clean_episode_name(related_title)
            detail_url = self._absolute_url(self._detail_path(related_code))
            line1_parts.append(
                "%s$%s@@@%s" % (clean_title, detail_url, clean_title)
            )
        play_from = PLAY_FROM
        play_url = "#".join(line1_parts)
        if self.expose_stable_line:
            stable_part = "%s$%s" % (
                self._clean_episode_name("稳定校验"),
                self.PLAY_PREFIX + "stable:" + code,
            )
            play_from += "$$$默认线路·稳定"
            play_url += "$$$" + stable_part
        if actors:
            actor = ", ".join(actors + [BRAND_ACTOR])
        else:
            actor = BRAND_ACTOR
        vod = {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": self._format_remarks("签名HLS"),
            "vod_content": content,
            "vod_actor": actor,
            "vod_director": BRAND_DIRECTOR,
            "vod_class": ", ".join(categories + tags),
            "vod_year": release_date[:4] if release_date else "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
            "style": {
                "type": "rect",
                "ratio": 1.78,
            },
        }
        return vod, {
            "url": hls_url,
            "referer": referer,
        }

    def _extract_hls_url(self, source):
        match = self.HLS_RE.search(str(source or ""))
        candidates = [match.group(2)] if match else []
        candidates.extend(
            item.group(2)
            for item in self.HLS_FALLBACK_RE.finditer(str(source or ""))
        )
        for value in candidates:
            url = html_lib.unescape(value.strip())
            if self._is_allowed_media_url(url):
                return url
        if candidates:
            raise RuntimeError("media_host_rejected")
        raise RuntimeError("missing_hls_url")

    def _player_result(self, media_url, referer):
        result = {
            "parse": 0,
            "url": media_url,
            "header": self._player_headers(referer),
        }
        low = str(media_url or "").lower()
        if ".m3u8" not in low and ".mp4" not in low:
            result["format"] = "hls"
        return result

    def _player_headers(self, referer, manifest=False):
        referer = referer or self._active_host.rstrip("/") + "/"
        headers = {
            "User-Agent": self.user_agent,
            "Referer": referer,
            "Origin": self._origin(referer),
        }
        if manifest:
            headers["Accept"] = (
                "application/vnd.apple.mpegurl,application/x-mpegURL,*/*"
            )
        return headers

    def _player_error(self, code, message):
        text = self._clean_text(message) or "播放失败"
        return {
            "parse": 0,
            "header": {},
            "code": code,
            "msg": text,
        }

    def _category_spec(self, tid):
        value = str(tid or "latest-updates").strip()
        for spec in self.CATEGORY_SPECS:
            if spec[0] == value:
                return spec
        return None

    def _selected_sort(self, extend):
        data = self._parse_config(extend)
        value = str(data.get("sort") or data.get("sort_by") or "").strip()
        return value if value in self.SORT_VALUES else ""

    def _parse_play_id(self, value):
        if not value.startswith(self.PLAY_PREFIX):
            return None
        payload = value[len(self.PLAY_PREFIX):]
        if ":" not in payload:
            return None
        mode, raw_code = payload.split(":", 1)
        if mode not in ("fast", "stable"):
            return None
        code = self._normalize_code(raw_code)
        return (mode, code) if code else None

    def _normalize_code(self, value):
        text = str(value or "").strip()
        if text.startswith("atvp_detail:"):
            text = text[len("atvp_detail:"):].strip()
        if text.startswith(self.PLAY_PREFIX):
            parsed = self._parse_play_id(text)
            return parsed[1] if parsed else ""
        if text.startswith(("http://", "https://", "/")):
            code = self._code_from_url(text)
            return code
        text = unquote(text).strip().lower()
        return text if self.CODE_RE.fullmatch(text) else ""

    def _code_from_url(self, value):
        match = self.VIDEO_LINK_RE.search(str(value or ""))
        if not match:
            return ""
        code = unquote(match.group(1)).strip().lower()
        return code if self.CODE_RE.fullmatch(code) else ""

    def _signed_url_expired(self, url):
        parts = [part for part in urlsplit(str(url or "")).path.split("/") if part]
        for index, part in enumerate(parts):
            if part.lower() != "hls":
                continue
            for candidate in parts[index + 1:index + 4]:
                if candidate.isdigit() and len(candidate) >= 9:
                    return int(candidate) <= int(time.time()) + 5
        return False

    def _player_error_code(self, error):
        text = str(error or "").lower()
        if "signed_url_expired" in text:
            return "signed_url_expired"
        if "manifest_http_" in text or "manifest_invalid" in text:
            return "hls_manifest_failed"
        if "media_host" in text or "media_redirect" in text:
            return "media_host_unreachable"
        if "missing_hls_url" in text:
            return "hls_resolve_failed"
        return "hls_resolve_failed"

    def _paged_path(self, base_path, page):
        if page <= 1:
            return base_path
        return base_path.rstrip("/") + "/%d/" % page

    def _detail_path(self, code):
        return "/videos/%s/" % code

    def _canonical_detail_url(self, code):
        return self._absolute_url(self._detail_path(code))

    def _absolute_url(self, path):
        text = str(path or "").strip()
        if text.startswith(("http://", "https://")):
            return text
        return urljoin(self._active_host.rstrip("/") + "/", text.lstrip("/"))

    def _origin(self, url=""):
        parsed = urlsplit(str(url or self._active_host))
        return "%s://%s" % (parsed.scheme, parsed.netloc)

    def _request_urls(self, path):
        text = str(path or "").strip()
        parsed = urlsplit(text)
        if parsed.scheme and parsed.netloc:
            if not self._is_allowed_html_url(text):
                return []
            relative = parsed.path or "/"
            if parsed.query:
                relative += "?" + parsed.query
            origins = [self._origin(text)] + self._host_candidates()
        else:
            relative = "/" + text.lstrip("/")
            origins = self._host_candidates()
        output = []
        for origin in origins:
            url = urljoin(origin.rstrip("/") + "/", relative.lstrip("/"))
            if self._is_allowed_html_url(url) and url not in output:
                output.append(url)
        return output

    def _host_candidates(self):
        output = []
        for value in [self._active_host] + list(self.fallback_hosts) + [self.host]:
            text = str(value or "").strip().rstrip("/")
            parsed = urlsplit(text)
            if (
                parsed.scheme in ("http", "https")
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and text not in output
            ):
                output.append(text)
        return output

    def _html_hostnames(self):
        return {
            (urlsplit(value).hostname or "").lower()
            for value in self._host_candidates()
            if urlsplit(value).hostname
        }

    def _is_allowed_html_url(self, url):
        parsed = urlsplit(str(url or ""))
        host = (parsed.hostname or "").lower()
        return (
            parsed.scheme in ("http", "https")
            and bool(host)
            and not parsed.username
            and not parsed.password
            and host in self._html_hostnames()
            and host not in self.BLOCKED_HOSTS
        )

    def _is_allowed_image_url(self, url):
        parsed = urlsplit(str(url or ""))
        host = (parsed.hostname or "").lower()
        return (
            parsed.scheme in ("http", "https")
            and host not in self.BLOCKED_HOSTS
            and (
                host in self._html_hostnames()
                or host in self.ASSET_HOSTS
                or any(host.endswith(suffix) for suffix in self.IMAGE_HOST_SUFFIXES)
            )
        )

    def _is_allowed_media_url(self, url):
        parsed = urlsplit(str(url or ""))
        host = (parsed.hostname or "").lower()
        path = parsed.path or ""
        if (
            parsed.scheme != "https"
            or not host
            or parsed.username
            or parsed.password
            or host in self.BLOCKED_HOSTS
            or not path.lower().endswith(".m3u8")
        ):
            return False
        if host.endswith(".mushroomtrack.com") and path.startswith("/hls/"):
            return True
        return (
            host in self._html_hostnames()
            and path.startswith("/pumpres/")
            and "/hls/" in path
        )

    def _is_allowed_media_redirect(self, source_url, final_url):
        if self._is_allowed_media_url(final_url):
            return True
        if not self._is_allowed_media_url(source_url):
            return False
        source = urlsplit(str(source_url or ""))
        final = urlsplit(str(final_url or ""))
        return (
            (source.hostname or "").lower() in self._html_hostnames()
            and source.path.startswith("/pumpres/")
            and final.scheme == "https"
            and bool(final.hostname)
            and not final.username
            and not final.password
            and (final.hostname or "").lower() not in self.BLOCKED_HOSTS
            and final.path.lower().endswith(".m3u8")
        )

    def _looks_like_challenge(self, status_code, source, headers=None):
        sample = str(source or "")[:200000].lower()
        status = int(status_code or 0)
        if 200 <= status < 300 and any(
            marker in sample for marker in self.CONTENT_MARKERS
        ):
            return False
        if any(marker in sample for marker in self.CHALLENGE_MARKERS):
            return True
        server = _header(headers, "Server").lower()
        return status in (403, 503) and "cloudflare" in server

    @staticmethod
    def _meta_content(source, name):
        text = str(source or "")
        pattern = re.compile(
            r"<meta\b[^>]*(?:property|name)=[\"']"
            + re.escape(name)
            + r"[\"'][^>]*content=[\"']([^\"']*)[\"']",
            re.I,
        )
        match = pattern.search(text)
        if match:
            return html_lib.unescape(match.group(1)).strip()
        pattern2 = re.compile(
            r"<meta\b[^>]*content=[\"']([^\"']*)[\"'][^>]*(?:property|name)=[\"']"
            + re.escape(name)
            + r"[\"']",
            re.I,
        )
        match = pattern2.search(text)
        if match:
            return html_lib.unescape(match.group(1)).strip()
        return ""

    @staticmethod
    def _section_text(source, marker):
        match = re.search(
            r"<section[^>]*" + re.escape(marker) + r"[^>]*>([\s\S]*?)</section>",
            str(source or ""),
            re.I,
        )
        return match.group(1) if match else ""

    def _related_cards(self, source, code):
        text = str(source or "")
        index = text.find("猜你喜欢")
        if index < 0:
            return []
        section = text[index:]
        items = []
        seen = set([code])
        for part in section.split("video-img-box")[1:]:
            link = re.search(
                r'<a[^>]+href="([^"]*?/videos/([^/?#" ]+)/?)"',
                part,
            )
            if not link:
                continue
            related_code = self._normalize_code(link.group(2))
            if not related_code or related_code in seen:
                continue
            seen.add(related_code)
            title = ""
            title_match = re.search(
                r'<h6[^>]*class="[^"]*title[^"]*"[^>]*>\s*<a[^>]*>([\s\S]*?)</a>',
                part,
            )
            if title_match:
                title = self._clean_text(
                    re.sub(r"<[^>]+>", "", title_match.group(1))
                )
            title = title or related_code.upper()
            items.append((related_code, title))
        return items

    def _brand_block(self):
        lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self._active_host,
            "".join("━" for _ in range(28)),
            "".join("━" for _ in range(7)),
        ]
        return "\n".join(lines)

    @staticmethod
    def _format_remarks(meta=""):
        clean_meta = str(meta or "").strip()
        clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
        if clean_meta:
            return "%s | %s" % ("影视", clean_meta)
        return "影视"

    @staticmethod
    def _clean_episode_name(name):
        return str(name or "").replace("$", "＄").replace("#", "＃")

    @staticmethod
    def _parse_config(extend):
        if isinstance(extend, dict):
            return dict(extend)
        text = str(extend or "").strip()
        if not text:
            return {}
        if text.startswith(("http://", "https://")):
            return {"host": text}
        try:
            value = json.loads(text)
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _parse_hosts(value):
        if isinstance(value, (list, tuple, set)):
            values = value
        else:
            values = re.split(r"[,|\s]+", str(value or ""))
        output = []
        for item in values:
            text = str(item or "").strip().rstrip("/")
            parsed = urlsplit(text)
            if (
                parsed.scheme in ("http", "https")
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and text not in output
            ):
                output.append(text)
        return output

    @staticmethod
    def _bool_value(value, default=False):
        if isinstance(value, bool):
            return value
        if value is None:
            return bool(default)
        return str(value).strip().lower() in ("1", "true", "yes", "on")

    @staticmethod
    def _bounded_int(value, default, minimum=1, maximum=999999):
        try:
            number = int(value)
        except Exception:
            number = int(default)
        return max(minimum, min(maximum, number))

    def _page_number(self, value):
        return self._bounded_int(value, 1, 1, 999999)

    @staticmethod
    def _clean_text(value):
        text = html_lib.unescape(str(value or ""))
        return re.sub(r"\s+", " ", text).strip()

    @staticmethod
    def _empty_page(page, message=""):
        return {
            "list": [],
            "page": page,
            "pagecount": 1,
            "limit": 20,
            "total": 0,
            "msg": message,
        }

    def _category_failure(self, page, message):
        result = self._empty_page(page, message)
        if not self.diagnostic_card:
            return result
        text = self._clean_text(message) or "分类读取失败"
        result["list"] = [
            {
                "vod_id": self.CATEGORY_ERROR_PREFIX + quote(text, safe=""),
                "vod_name": "Jable 分类诊断",
                "vod_pic": self.DEFAULT_PIC,
                "vod_remarks": "诊断",
                "vod_content": text,
            }
        ]
        result["limit"] = 1
        result["total"] = 1
        return result

