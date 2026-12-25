#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# //@name:Jable直播放
# //@id:jable_direct
# //@version:3
#
# v3 修复要点（实测 jable666.net 真站取证）
# 1) 域名：jable 家族当前活域名是 https://jable666.net（91jable.sbs 会 301 过去，jable.my / jable.tv 已不可达）。
#    原脚本把跳转目标当外域直接拦掉，导致分类/详情/搜索全部失败；现改为「跟随 301 自动采纳同族新域名」。
# 2) 分页：真实标记是 data-container-id="list_videos_*_pagination"，原脚本写死 common 版本，pagecount 恒等于当前页。
# 3) 依赖：去掉 requests / lxml 硬依赖（多数电视端 Python 环境没有，会直接导致源加载不了），改为纯标准库。
# 4) 字段：演员取 a.model > span[title]；年份兼容简体「上市于」；分类改用 meta keywords（详情页无单片分类链接）。
# 5) 播放：直链形如 https://jable666.net/pumpres/xxxx/hls/<sig>/<ts>/...m3u8，需带 Referer/Origin 才能取，保持 parse 0 直连。

import gzip
import html as html_lib
import http.cookiejar
import json
import re
import ssl
import time
import urllib.error
import urllib.request
import zlib
from urllib.parse import quote, unquote, urljoin, urlsplit

try:
    from base.spider import Spider as SpiderBase
except ImportError:

    class SpiderBase(object):
        def getCache(self, key):
            return None

        def setCache(self, key, value):
            return "fail"

        def delCache(self, key):
            return "fail"


class WafBlockedError(RuntimeError):
    pass


class Spider(SpiderBase):
    name = "Jable直播放"
    host = "https://jable666.net"
    backend_parse = False
    category_mode = False
    categoryMode = False

    # 活域名优先，旧域名与跳转域名兜底；实际以请求成功者为准
    DEFAULT_HOSTS = (
        "https://jable666.net",
        "https://jable666.com",
        "https://91jable.sbs",
        "https://jable.my",
        "https://jable.tv",
    )

    PLAY_PREFIX = "jable-play:"
    ERROR_PREFIX = "jable-error:"
    CATEGORY_ERROR_PREFIX = "jable-category-error:"
    DEFAULT_PIC = "https://jable666.net/assets/images/placeholder-md.jpg"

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
    GLOBAL_CATEGORY_IDS = frozenset({"latest-updates", "hot", "new-release"})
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
    ASSET_HOSTS = frozenset({"assets.jable.tv", "assets-cdn.jable.tv"})
    IMAGE_HOST_SUFFIXES = (".piccdn1.cfd",)
    # 图片代理 CDN 路径特征（如 spic1-66.vcwinford.cc/assets-cdn.jable.tv/...，域名常换，路径稳定）
    IMAGE_PATH_MARKERS = (
        "/assets-cdn.jable.tv/",
        "/assets.jable.tv/",
    )
    STATIC_SUFFIX_RE = re.compile(
        r"\.(?:jpe?g|png|gif|webp|bmp|svg|css|js|ico|mp4|m3u8|json)$", re.I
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
        "var hlsUrl",
        'id="player"',
        "video-info",
    )

    VIDEO_LINK_RE = re.compile(r"/(?:s0/)?videos/([^/?#]+)/?", re.I)
    VIDEO_ANCHOR_RE = re.compile(
        r'<a\b[^>]*href="([^"]*?/videos/[^"/?#]+/?)"', re.I
    )
    CARD_SPLIT_RE = re.compile(r'(?=<div[^>]+class="[^"]*video-img-box)', re.I)
    TITLE_BLOCK_RE = re.compile(
        r'<h6[^>]*class="[^"]*\btitle\b[^"]*"[^>]*>(.*?)</h6>', re.I | re.S
    )
    ANCHOR_INNER_RE = re.compile(r"<a\b[^>]*>(.*?)</a>", re.I | re.S)
    IMG_TAG_RE = re.compile(r"<img\b[^>]*>", re.I)
    DURATION_RE = re.compile(
        r'absolute-bottom-right.*?<span[^>]*class="[^"]*\blabel\b[^"]*"[^>]*>([^<]+)<',
        re.I | re.S,
    )
    PAGINATION_RE = re.compile(
        r'<ul[^>]*class="[^"]*pagination[^"]*"[^>]*>(.*?)</ul>', re.I | re.S
    )
    HREF_RE = re.compile(r'href="([^"]+)"', re.I)
    META_TAG_RE = re.compile(r"<meta\b[^>]*>", re.I)
    POSTER_RE = re.compile(r'<video\b[^>]*poster="([^"]*)"', re.I)
    MODELS_BLOCK_RE = re.compile(
        r'<div[^>]*class="[^"]*\bmodels\b[^"]*"[^>]*>(.*?)</div>', re.I | re.S
    )
    MODEL_ANCHOR_RE = re.compile(
        r'<a[^>]*class="[^"]*\bmodel\b[^"]*"[^>]*>(.*?)</a>', re.I | re.S
    )
    TITLE_ATTR_RE = re.compile(r'title="([^"]+)"', re.I)
    H4_BLOCK_RE = re.compile(
        r'<section[^>]*class="[^"]*video-info[^"]*"[^>]*>.*?<h4[^>]*>(.*?)</h4>',
        re.I | re.S,
    )
    HLS_RE = re.compile(
        r"\b(?:var|let|const)\s+hlsUrl\s*=\s*(['\"])(https?://.+?)\1", re.I | re.S
    )
    HLS_FALLBACK_RE = re.compile(
        r"(['\"])(https?://[^'\"]+?\.m3u8(?:\?[^'\"]*)?)\1", re.I
    )
    PAGE_RE = re.compile(r"/(\d+)/?(?:[?#]|$)")
    DATE_RE = re.compile(
        r"(?:上市于|上市於|發佈於|发布于|release[^\d]{0,8})\s*(\d{4}-\d{2}-\d{2})", re.I
    )
    CODE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{1,79}$", re.I)
    VIDEO_URL_RE = re.compile(r"\.m3u8(?:$|[?#])", re.I)

    def __init__(self):
        try:
            super().__init__()
        except Exception:
            pass
        self.timeout = 15
        self.manifest_timeout = 10
        self.cache_ttl = 30
        self.verify_tls = True
        self.trust_env = True
        self.proxy = ""
        self.fallback_hosts = list(self.DEFAULT_HOSTS)
        self._discovered_hosts = []
        self._active_host = self.host
        self.expose_stable_line = True
        self.diagnostic_card = False
        self.user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        )
        self._opener = None
        self._cache = {}
        self._reset_opener()

    # ------------------------------------------------------------------ 生命周期
    def getName(self):
        return self.name

    def init(self, extend=""):
        config = self._parse_config(extend)
        configured_host = str(config.get("host") or self.host).strip().rstrip("/")
        if configured_host.startswith(("http://", "https://")):
            self.host = configured_host
        if "fallback_hosts" in config:
            self.fallback_hosts = self._parse_hosts(config.get("fallback_hosts"))
        else:
            self.fallback_hosts = list(self.DEFAULT_HOSTS)
        self._discovered_hosts = []
        self._active_host = self.host
        self.timeout = self._bounded_int(config.get("timeout"), self.timeout, 5, 45)
        self.manifest_timeout = self._bounded_int(
            config.get("manifest_timeout"), self.manifest_timeout, 3, 20
        )
        self.cache_ttl = self._bounded_int(
            config.get("cache_ttl"), self.cache_ttl, 0, 300
        )
        self.verify_tls = self._bool_value(config.get("verify_tls"), self.verify_tls)
        self.trust_env = self._bool_value(config.get("trust_env"), self.trust_env)
        self.expose_stable_line = self._bool_value(
            config.get("expose_stable_line"), self.expose_stable_line
        )
        self.diagnostic_card = self._bool_value(
            config.get("diagnostic_card"), self.diagnostic_card
        )
        self.proxy = str(config.get("proxy") or "").strip()
        configured_ua = str(config.get("user_agent") or "").strip()
        if configured_ua:
            self.user_agent = configured_ua
        self._cache.clear()
        self._reset_opener()

    def destroy(self):
        self._opener = None
        self._cache.clear()

    def isVideoFormat(self, url):
        return bool(self.VIDEO_URL_RE.search(str(url or "")))

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return [404, "text/plain; charset=utf-8", b"not found"]

    # ------------------------------------------------------------------ 五个主接口
    def homeContent(self, filter):
        classes = [
            {"type_id": type_id, "type_name": type_name}
            for type_id, type_name, _ in self.CATEGORY_SPECS
        ]
        sort_filter = [
            {
                "key": "sort",
                "name": "排序",
                "value": [{"n": label, "v": value} for label, value in self.SORTS],
            }
        ]
        filters = {
            type_id: sort_filter
            for type_id, _, _ in self.CATEGORY_SPECS
            if type_id not in self.GLOBAL_CATEGORY_IDS
        }
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        result = self.categoryContent("latest-updates", "1", False, {})
        return {"list": result.get("list", []), "msg": result.get("msg", "")}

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
                    page, "selector_mismatch: HTTP 页面未匹配到视频卡片"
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

    def detailContent(self, ids):
        raw_id = ids[0] if isinstance(ids, (list, tuple)) and ids else ids
        if str(raw_id or "").startswith(self.CATEGORY_ERROR_PREFIX):
            message = unquote(str(raw_id)[len(self.CATEGORY_ERROR_PREFIX) :])
            return {"list": [self._detail_error("category-diagnostic", message)]}
        code = self._normalize_code(raw_id)
        if not code:
            return {"list": []}
        try:
            source, page_url = self._request_text(self._detail_path(code))
            vod, _ = self._parse_detail_page(source, code, page_url)
            return {"list": [vod]}
        except Exception as exc:
            return {"list": [self._detail_error(code, str(exc))]}

    def playerContent(self, flag, id, vipFlags):
        value = str(id or "").strip()
        if value.startswith(self.ERROR_PREFIX):
            return self._player_error(
                "detail_error", unquote(value[len(self.ERROR_PREFIX) :])
            )
        parsed = self._parse_play_id(value)
        if parsed is None:
            if value.startswith(("http://", "https://")):
                if not self._is_allowed_media_url(value):
                    return self._player_error(
                        "media_host_rejected", "播放地址不在媒体白名单"
                    )
                return self._player_result(value, "")
            return self._player_error("invalid_play_id", "无法识别播放 ID")

        mode, code = parsed
        last_error = None
        for attempt in range(2):
            try:
                source, page_url = self._request_text(
                    self._detail_path(code), fresh=True
                )
                _, media = self._parse_detail_page(source, code, page_url)
                media_url = media.get("url") or ""
                if not media_url:
                    raise RuntimeError("missing_hls_url")
                if self._signed_url_expired(media_url):
                    raise RuntimeError("signed_url_expired")
                if mode == "stable":
                    self._probe_manifest(media_url, media.get("referer") or "")
                return self._player_result(media_url, media.get("referer") or "")
            except WafBlockedError as exc:
                return self._player_error("blocked_by_waf", str(exc))
            except Exception as exc:
                last_error = exc
                if attempt == 0:
                    time.sleep(0.25)
                    continue
        code_name = self._player_error_code(last_error)
        return self._player_error(
            code_name,
            "%s播放地址解析失败: %s"
            % ("稳定" if mode == "stable" else "快速", last_error),
        )

    # ------------------------------------------------------------------ 网络层
    def _reset_opener(self):
        context = ssl.create_default_context()
        if not self.verify_tls:
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        handlers = [
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            urllib.request.HTTPSHandler(context=context),
        ]
        if self.proxy:
            handlers.append(
                urllib.request.ProxyHandler(
                    {"http": self.proxy, "https": self.proxy}
                )
            )
        elif not self.trust_env:
            handlers.append(urllib.request.ProxyHandler({}))
        self._opener = urllib.request.build_opener(*handlers)

    def _base_headers(self, extra=None):
        headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,zh-TW;q=0.8,en;q=0.5",
            "Cache-Control": "no-cache",
            "Accept-Encoding": "gzip, deflate",
        }
        if extra:
            headers.update(extra)
        return headers

    def _fetch(self, url, headers=None, timeout=None):
        request = urllib.request.Request(url, headers=self._base_headers(headers))
        opener = self._opener or urllib.request.build_opener()
        limit = timeout or self.timeout
        response = None
        try:
            response = opener.open(request, timeout=limit)
            status = int(getattr(response, "status", 0) or response.getcode() or 0)
            final_url = str(response.geturl() or url)
            raw = response.read()
        except urllib.error.HTTPError as exc:
            status = int(exc.code or 0)
            final_url = str(exc.geturl() or url)
            try:
                raw = exc.read()
            except Exception:
                raw = b""
        finally:
            try:
                response.close()
            except Exception:
                pass
        return status, final_url, self._decompress(bytes(raw or b""))

    def _decompress(self, raw):
        if not raw:
            return b""
        if raw[:2] == b"\x1f\x8b":
            try:
                return gzip.decompress(raw)
            except Exception:
                pass
        if raw[:2] == b"\x78\x9c" or raw[:1] == b"\x78":
            try:
                return zlib.decompress(raw)
            except Exception:
                pass
        return raw

    def _request_text(self, path, fresh=False):
        urls = self._request_urls(path)
        if not urls:
            raise RuntimeError("已阻止非站点 HTML 请求")
        now = time.time()
        if not fresh and self.cache_ttl > 0:
            for url in urls:
                cached = self._cache.get(url)
                if cached and now - cached[0] <= self.cache_ttl:
                    return cached[1], cached[2]

        errors = []
        waf_hosts = []
        for url in urls:
            host = urlsplit(url).hostname or "unknown"
            try:
                status, final_url, raw = self._fetch(url)
            except Exception as exc:
                errors.append("%s: %s" % (host, exc))
                continue
            final_host = urlsplit(final_url).hostname or "unknown"
            if not self._is_allowed_html_url(final_url):
                if self._is_trusted_redirect(url, final_url):
                    # 同族域名搬迁：采纳跳转目标并继续使用本次响应
                    self._adopt_host(final_url)
                else:
                    errors.append("已阻止外域跳转: %s" % final_host)
                    continue
            source = self._decode(raw)
            if self._looks_like_challenge(status, source):
                waf_hosts.append(final_host)
                continue
            if not 200 <= status < 300:
                errors.append("%s: HTTP %s" % (final_host, status))
                continue
            self._active_host = self._origin(final_url)
            if not fresh and self.cache_ttl > 0:
                self._cache[url] = (time.time(), source, final_url)
            return source, final_url

        if waf_hosts:
            raise WafBlockedError(
                "blocked_by_waf: %s 挑战需要可见浏览器或站点授权接口"
                % ",".join(dict.fromkeys(waf_hosts))
            )
        raise RuntimeError("网络请求失败: %s" % "; ".join(errors))

    def _probe_manifest(self, media_url, referer):
        if not self._is_allowed_media_url(media_url):
            raise RuntimeError("media_host_rejected")
        status, final_url, raw = self._fetch(
            media_url,
            headers=self._player_headers(referer, manifest=True),
            timeout=self.manifest_timeout,
        )
        if not self._is_allowed_media_redirect(media_url, final_url):
            raise RuntimeError("media_redirect_rejected")
        if not 200 <= status < 300:
            raise RuntimeError("manifest_http_%s" % status)
        if b"#EXTM3U" not in raw[:262144]:
            raise RuntimeError("manifest_invalid")
        return True

    def _adopt_host(self, url):
        origin = self._origin(url)
        if origin and origin not in self._discovered_hosts:
            self._discovered_hosts.insert(0, origin)
        self._active_host = origin or self._active_host

    def _is_trusted_redirect(self, source_url, final_url):
        if not self._is_allowed_html_url(source_url):
            return False
        final = urlsplit(str(final_url or ""))
        host = (final.hostname or "").lower()
        if final.scheme != "https" or not host:
            return False
        if final.username or final.password:
            return False
        if host in self.BLOCKED_HOSTS or host in self.ASSET_HOSTS:
            return False
        if any(host.endswith(suffix) for suffix in self.IMAGE_HOST_SUFFIXES):
            return False
        if self.STATIC_SUFFIX_RE.search(final.path or ""):
            return False
        return True

    # ------------------------------------------------------------------ 列表解析
    def _parse_list_page(self, source, page, page_url):
        items = []
        seen = set()
        for chunk in self.CARD_SPLIT_RE.split(str(source or ""))[1:]:
            anchor = self.VIDEO_ANCHOR_RE.search(chunk)
            if not anchor:
                continue
            href = anchor.group(1)
            code = self._code_from_url(href)
            if not code or code in seen:
                continue
            seen.add(code)

            title = ""
            block = self.TITLE_BLOCK_RE.search(chunk)
            if block:
                inner = self.ANCHOR_INNER_RE.search(block.group(1))
                title = self._clean_text(
                    self._strip_tags(inner.group(1) if inner else block.group(1))
                )
            if not title:
                title = self._attr(anchor.group(0), "title")
            image_tag = self.IMG_TAG_RE.search(chunk)
            if not title and image_tag:
                title = self._attr(image_tag.group(0), "alt")
            title = title or code.upper()

            pic = ""
            if image_tag:
                tag = image_tag.group(0)
                for name in (
                    "data-src",
                    "data-original",
                    "data-lazy-src",
                    "data-lazyload",
                    "src",
                ):
                    value = self._attr(tag, name)
                    if not value or "placeholder" in value.lower():
                        continue
                    candidate = urljoin(page_url, value)
                    if self._is_allowed_image_url(candidate):
                        pic = candidate
                        break

            duration = ""
            match = self.DURATION_RE.search(chunk)
            if match:
                duration = self._clean_text(match.group(1))

            items.append(
                {
                    "vod_id": code,
                    "vod_name": title,
                    "vod_pic": pic or self.DEFAULT_PIC,
                    "vod_remarks": duration or "HLS",
                }
            )

        pagecount = max(page, self._page_count(source, page))
        limit = len(items) or 24
        return {
            "list": items,
            "page": page,
            "pagecount": pagecount,
            "limit": limit,
            "total": pagecount * limit,
        }

    def _page_count(self, source, page):
        text = str(source or "")
        hrefs = []
        block = self.PAGINATION_RE.search(text)
        if block:
            hrefs = self.HREF_RE.findall(block.group(1))
        scoped = block.group(1) if block else ""
        if not hrefs:
            hrefs = re.findall(
                r'href="([^"]+)"[^>]*data-container-id="[^"]*pagination', text, re.I
            )
        if not hrefs:
            hrefs = re.findall(
                r'data-container-id="[^"]*pagination[^"]*"[^>]*href="([^"]+)"',
                text,
                re.I,
            )
        pagecount = page
        for href in hrefs:
            match = self.PAGE_RE.search(str(href or ""))
            if match:
                pagecount = max(pagecount, self._page_number(match.group(1)))
        for value in re.findall(r"from:(\d+)", scoped):
            pagecount = max(pagecount, self._page_number(value))
        return pagecount

    # ------------------------------------------------------------------ 详情解析
    def _parse_detail_page(self, source, code, page_url):
        text = str(source or "")
        title = self._meta(text, "property", "og:title")
        if not title:
            block = self.H4_BLOCK_RE.search(text)
            if block:
                title = self._clean_text(self._strip_tags(block.group(1)))
        title = title or code.upper()

        pic = self._meta(text, "property", "og:image")
        if not pic:
            poster = self.POSTER_RE.search(text)
            pic = poster.group(1) if poster else ""
        pic = urljoin(page_url, pic) if pic else ""
        if not self._is_allowed_image_url(pic):
            pic = self.DEFAULT_PIC

        description = self._meta(text, "name", "description")
        if not description:
            description = self._meta(text, "property", "og:description")

        actors = self._detail_actors(text)
        keywords = self._meta(text, "name", "keywords")
        tags = self._unique_texts(
            [
                self._clean_text(self._strip_tags(value))
                for value in re.findall(
                    r'<a[^>]*href="[^"]*/tags/[^"]*"[^>]*>(.*?)</a>', text, re.I | re.S
                )
            ]
        )
        categories = self._unique_texts(
            [
                self._clean_text(self._strip_tags(value))
                for value in re.findall(
                    r'<a[^>]*href="[^"]*/categories/[a-z0-9-]+/"[^>]*>(.*?)</a>',
                    text,
                    re.I | re.S,
                )
            ]
        )
        classes = self._unique_texts(
            [item.strip() for item in re.split(r"[,，]", keywords) if item.strip()]
            + categories
        )

        body_text = self._clean_text(self._strip_tags(text))
        release_match = self.DATE_RE.search(body_text)
        release_date = release_match.group(1) if release_match else ""

        try:
            hls_url = self._extract_hls_url(text)
        except Exception:
            # 站点偶有无源片；详情照常下发，播放时再报准确错误
            hls_url = ""
        referer = (
            str(page_url)
            if self._is_allowed_html_url(page_url)
            else self._canonical_detail_url(code)
        )
        content_parts = [description]
        if actors:
            content_parts.append("演员: " + ", ".join(actors))
        if classes:
            content_parts.append("分类: " + ", ".join(classes))
        if tags:
            content_parts.append("标签: " + ", ".join(tags))
        if release_date:
            content_parts.append("上市: " + release_date)
        content = "\n".join(part for part in content_parts if part)

        fast_id = self.PLAY_PREFIX + "fast:" + code
        play_from = "Jable快速"
        play_url = "快速播放$" + fast_id
        if self.expose_stable_line:
            stable_id = self.PLAY_PREFIX + "stable:" + code
            play_from += "$$$Jable稳定"
            play_url += "$$$稳定校验$" + stable_id
        vod = {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": "签名HLS" if hls_url else "待解析",
            "vod_content": content,
            "vod_actor": ", ".join(actors),
            "vod_class": ", ".join(classes),
            "vod_year": release_date[:4] if release_date else "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }
        return vod, {"url": hls_url, "referer": referer}

    def _detail_actors(self, text):
        blocks = [block.group(1) for block in self.MODELS_BLOCK_RE.finditer(text)]
        blocks += [
            block.group(1) for block in self.MODEL_ANCHOR_RE.finditer(text)
        ]
        names = []
        for block in blocks:
            names.extend(self.TITLE_ATTR_RE.findall(block))
            if not self.TITLE_ATTR_RE.search(block):
                names.append(self._strip_tags(block))
        return self._unique_texts(names)

    def _extract_hls_url(self, source):
        text = str(source or "")
        candidates = []
        match = self.HLS_RE.search(text)
        if match:
            candidates.append(match.group(2))
        candidates.extend(item.group(2) for item in self.HLS_FALLBACK_RE.finditer(text))
        for value in candidates:
            url = html_lib.unescape(value.strip())
            if self._is_allowed_media_url(url):
                return url
        if candidates:
            raise RuntimeError("media_host_rejected")
        raise RuntimeError("missing_hls_url")

    # ------------------------------------------------------------------ 播放结果
    def _player_result(self, media_url, referer):
        return {
            "parse": 0,
            "jx": 0,
            "playUrl": "",
            "url": media_url,
            "header": self._player_headers(referer),
            "type": "m3u8",
            "format": "application/x-mpegURL",
        }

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
            "jx": 0,
            "playUrl": "",
            "url": "",
            "header": {},
            "code": code,
            "msg": text,
            "content": text,
            "error": text,
        }

    def _detail_error(self, code, message):
        text = self._clean_text(message) or "详情读取失败"
        return {
            "vod_id": code or "error",
            "vod_name": "详情读取失败",
            "vod_pic": self.DEFAULT_PIC,
            "vod_content": text,
            "vod_play_from": "错误",
            "vod_play_url": "查看错误$%s%s"
            % (self.ERROR_PREFIX, quote(text, safe="")),
        }

    def _player_error_code(self, error):
        text = str(error or "").lower()
        if "signed_url_expired" in text:
            return "signed_url_expired"
        if "manifest_http_" in text or "manifest_invalid" in text:
            return "hls_manifest_failed"
        if "media_host" in text or "media_redirect" in text:
            return "media_host_unreachable"
        return "hls_resolve_failed"

    def _signed_url_expired(self, url):
        parts = [part for part in urlsplit(str(url or "")).path.split("/") if part]
        for index, part in enumerate(parts):
            if part.lower() != "hls":
                continue
            for candidate in parts[index + 1 : index + 4]:
                if candidate.isdigit() and len(candidate) >= 9:
                    return int(candidate) <= int(time.time()) + 5
        return False

    # ------------------------------------------------------------------ 分类与 id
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
        payload = value[len(self.PLAY_PREFIX) :]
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
            text = text[len("atvp_detail:") :].strip()
        if text.startswith(self.PLAY_PREFIX):
            parsed = self._parse_play_id(text)
            return parsed[1] if parsed else ""
        if text.startswith(("http://", "https://", "/")):
            return self._code_from_url(text)
        text = unquote(text).strip().lower()
        return text if self.CODE_RE.fullmatch(text) else ""

    def _code_from_url(self, value):
        match = self.VIDEO_LINK_RE.search(str(value or ""))
        if not match:
            return ""
        code = unquote(match.group(1)).strip().lower()
        return code if self.CODE_RE.fullmatch(code) else ""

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
        if not parsed.scheme or not parsed.netloc:
            parsed = urlsplit(self._active_host)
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
        values = [self._active_host]
        values.extend(self._discovered_hosts)
        values.extend(self.fallback_hosts)
        values.append(self.host)
        for value in values:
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
        path = parsed.path or ""
        if (
            parsed.scheme not in ("http", "https")
            or not host
            or parsed.username
            or parsed.password
            or host in self.BLOCKED_HOSTS
        ):
            return False
        if host in self._html_hostnames() or host in self.ASSET_HOSTS:
            return True
        if any(host.endswith(suffix) for suffix in self.IMAGE_HOST_SUFFIXES):
            return True
        return any(marker in path for marker in self.IMAGE_PATH_MARKERS)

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
        if host in self._html_hostnames():
            return path.startswith("/pumpres/") and "/hls/" in path
        return "/hls/" in path and self._same_site(host, self._active_host)

    def _is_allowed_media_redirect(self, source_url, final_url):
        if self._is_allowed_media_url(final_url):
            return True
        if not self._is_allowed_media_url(source_url):
            return False
        final = urlsplit(str(final_url or ""))
        host = (final.hostname or "").lower()
        return (
            final.scheme == "https"
            and bool(host)
            and not final.username
            and not final.password
            and host not in self.BLOCKED_HOSTS
            and (final.path or "").lower().endswith(".m3u8")
        )

    def _same_site(self, host, reference):
        left = self._registrable(host)
        right = self._registrable(urlsplit(str(reference or "")).hostname or "")
        return bool(left) and left == right

    @staticmethod
    def _registrable(host):
        parts = [part for part in str(host or "").lower().split(".") if part]
        if len(parts) < 2:
            return ""
        if len(parts) >= 3 and parts[-2] in ("com", "net", "org", "co", "gov", "edu"):
            return ".".join(parts[-3:])
        return ".".join(parts[-2:])

    def _looks_like_challenge(self, status_code, source):
        sample = str(source or "")[:200000].lower()
        status = int(status_code or 0)
        if 200 <= status < 300 and any(
            marker in sample for marker in self.CONTENT_MARKERS
        ):
            return False
        if any(marker in sample for marker in self.CHALLENGE_MARKERS):
            return True
        return status in (403, 503) and "cloudflare" in sample

    # ------------------------------------------------------------------ 小工具
    @staticmethod
    def _decode(raw):
        data = bytes(raw or b"")
        for encoding in ("utf-8", "gb18030"):
            try:
                return data.decode(encoding)
            except (LookupError, UnicodeError):
                continue
        return data.decode("utf-8", errors="replace")

    @staticmethod
    def _strip_tags(value):
        return re.sub(r"<[^>]+>", " ", str(value or ""))

    @staticmethod
    def _attr(tag, name):
        match = re.search(
            r'\b%s\s*=\s*"([^"]*)"' % re.escape(name), str(tag or ""), re.I
        )
        if not match:
            match = re.search(
                r"\b%s\s*=\s*'([^']*)'" % re.escape(name), str(tag or ""), re.I
            )
        return html_lib.unescape(match.group(1)).strip() if match else ""

    @classmethod
    def _meta(cls, source, attr_name, attr_value):
        wanted = str(attr_value or "").lower()
        for tag in cls.META_TAG_RE.finditer(str(source or "")):
            content = tag.group(0)
            if cls._attr(content, attr_name).lower() != wanted:
                continue
            value = cls._attr(content, "content")
            if value:
                return cls._clean_text(value)
        return ""

    @staticmethod
    def _clean_text(value):
        text = html_lib.unescape(str(value or ""))
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _unique_texts(cls, values):
        output = []
        seen = set()
        for value in values or []:
            text = cls._clean_text(value)
            if text and text not in seen:
                seen.add(text)
                output.append(text)
        return output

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
    def _empty_page(page, message=""):
        return {
            "list": [],
            "page": page,
            "pagecount": page,
            "limit": 0,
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