# ASMR音声18 FongMi 爬虫 v1.0.0（Roman，2026-12-20）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import json
import re
from urllib.parse import quote
from urllib.parse import unquote

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


DEFAULT_HOST = ("http"+"s://www.asmrgay.com")
BRAND_NAME = "蝴蝶影视"
UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.0 Mobile/15E148 Safari/604.1"
)
PAGE_SIZE = 30
SEARCH_PAGE_SIZE = 1000
MAX_EPISODES = 0x2710
CATEGORIES = [
    {"type_id": "/asmr/中文音声", ('type_nam'+'e'): "中文音声"},
    {"type_id": "/asmr/亚太", ("type_na"+"me"): "亚太"},
    {"type_id": "/asmr/女性向", ('t'+'ype_name'): "女性向"},
    {"type_id": "/asmr/未分类", ('t'+'ype_name'): "未分类"},
    {"type_id": "/asmr/橙澄子汉化组", ('type_na'+'me'): "橙澄子汉化组"},
    {"type_id": "/asmr/清软喵", ("typ"+"e_name"): "清软喵"},
    {"type_id": "/asmr/英语音声", ('type_nam'+'e'): "英语音声"},
    {"type_id": "/asmr/音声汉化", ("type_"+"name"): "音声汉化"},
    {"type_id": "/asmr/风花雪月汉化组", ("type"+"_name"): "风花雪月汉化组"},
    {"type_id": "/asmr2", ("type_n"+"ame"): "同人音声"}
]


def _clean(value):
    text = str(value or "")
    text = text.replace("━", " ")
    return re.sub(r"\s+", " ", text).strip()


def _remarks(meta):
    text = _clean(meta)
    if text:
        return "%s | %s" % (BRAND_NAME, text)
    return BRAND_NAME


def _ep_name(value):
    text = _clean(value)
    text = text.replace("$", "_")
    text = text.replace("#", "_")
    return text


def _is_audio_name(name):
    lower = str(name or "").lower()
    if lower.endswith(".mp3"):
        return True
    if lower.endswith(".m4a"):
        return True
    if lower.endswith(".wav"):
        return True
    if lower.endswith(".flac"):
        return True
    if lower.endswith(".ogg"):
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        return True
    return False


def _strip_ext(name):
    return re.sub(r"\.[^.]+$", "", str(name or ""))


def _base_name(path):
    parts = str(path or "").split("/")
    for index in range(len(parts) - 1, -1, -1):
        if parts[index]:
            return parts[index]
    return ""


def _parent_name(path):
    parts = []
    for part in str(path or "").split("/"):
        if part:
            parts.append(part)
    if len(parts) > 1:
        return parts[len(parts) - 2]
    return ""


def _natural_key(text):
    parts = re.split(r"(\d+)", str(text or ""))
    key = []
    for part in parts:
        if part.isdigit():
            key.append((1, int(part), ""))
        else:
            key.append((0, 0, part))
    return key


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = DEFAULT_HOST
        self.options = {}
        self._detail_cache = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {}
                if isinstance(parsed, dict):
                    self.options = parsed
                else:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        self._detail_cache = {}
        return None

    def isVideoFormat(self, url):
        low = str(url or "").lower()
        path = low.split("?")[0]
        if path.endswith(".mp3"):
            return True
        if path.endswith(".m4a"):
            return True
        if path.endswith(".wav"):
            return True
        if path.endswith(".flac"):
            return True
        if path.endswith(".ogg"):
            return True
        if ("format"+"=.mp3") in low:
            return True
        if ("fo"+"rmat=.m4a") in low:
            return True
        if ("forma"+"t=.wav") in low:
            return True
        if ("form"+"at=.flac") in low:
            return True
        if ('f'+'ormat=.ogg') in low:
            return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self._detail_cache = {}
        return None

    def _headers(self):
        return {
            ("User-A"+"gent"): UA,
            ("Cont"+"ent-Type"): ('ap'+'plication/json'),
            "Referer": self.siteUrl + "/"
        }

    def _api_options(self, body):
        return {
            "method": "POST",
            "postType": "json",
            "data": body,
            "headers": self._headers(),
            "timeout": 0x1f40
        }

    def _parse_api_resp(self, resp, path):
        if resp is None:
            raise RuntimeError("站方请求无响应: " + path)
        if resp.get("error"):
            raise RuntimeError(
                "站方请求失败: %s (%s)"
                % (path, resp.get("error"))
            )
        code = resp.get("code") or 0
        content = resp.get("content") or ""
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        data = None
        try:
            data = json.loads(content) if content else None
        except Exception:
            data = None
        if 200 <= code < 300 and isinstance(data, dict):
            if data.get("code") == 200:
                inner = data.get("data")
                if isinstance(inner, dict):
                    return inner
                return {}
            message = _clean(data.get("message"))
            error = RuntimeError(
                "站方接口失败 code=%s %s"
                % (data.get("code"), message)
            )
            error.api_code = data.get("code")
            error.not_found = ("object n"+"ot found") in message
            raise error
        error = RuntimeError(
            "站方请求失败 HTTP %s: %s" % (code, path)
        )
        error.status = code
        raise error

    def _api_post(self, path, body):
        url = self.siteUrl + path
        last_error = None
        for _attempt in range(2):
            try:
                resp = self.net.req(
                    url,
                    self._api_options(body)
                )
                return self._parse_api_resp(resp, path)
            except RuntimeError as error:
                last_error = error
                if getattr(error, ("n"+"ot_found"), False):
                    raise
                if getattr(error, "api_code", None) is not None:
                    raise
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                status = getattr(error, "status", 0)
                if 400 <= status < 500:
                    raise
            except Exception as error:
                last_error = error
        raise RuntimeError(
            "站方请求失败: %s (%s)" % (path, last_error)
        )

    def _api_batch(self, calls):
        requests = []
        for path, body in calls:
            requests.append({
                "url": self.siteUrl + path,
                "options": self._api_options(body)
            })
        responses = self.net.batch(requests, 8)
        results = []
        for index in range(len(calls)):
            resp = None
            if index < len(responses):
                resp = responses[index]
            results.append(
                self._parse_api_resp(resp, calls[index][0])
            )
        return results

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _page_result(self, items, page, raw_count):
        if raw_count <= 0:
            return {
                "list": items,
                "page": page,
                ('p'+'agecount'): 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        if raw_count >= PAGE_SIZE:
            return {
                "list": items,
                "page": page,
                ('pa'+'gecount'): page + 1,
                "limit": PAGE_SIZE,
                "total": page * PAGE_SIZE
            }
        return {
            "list": items,
            "page": page,
            ("pag"+"ecount"): page,
            "limit": PAGE_SIZE,
            "total": (page - 1) * PAGE_SIZE + len(items)
        }

    def _card(self, path, title, note):
        return {
            "vod_id": quote(path, safe="/"),
            "vod_name": title,
            "vod_pic": "",
            ("vo"+"d_remarks"): _remarks(note),
            "style": {
                "type": "rect",
                "ratio": 1.0
            }
        }

    def _list_page(self, path, page):
        data = self._api_post(
            ("/api/fs/"+"list"),
            {
                "path": path,
                "page": page,
                "per_page": PAGE_SIZE,
                "refresh": False
            }
        )
        content = data.get("content")
        if not isinstance(content, list):
            content = []
        items = []
        for entry in content:
            if not isinstance(entry, dict):
                continue
            name = _clean(entry.get("name"))
            if not name:
                continue
            if entry.get("is_dir"):
                items.append(
                    self._card(path + "/" + name, name, "")
                )
            elif _is_audio_name(name):
                items.append(
                    self._card(
                        path + "/" + name,
                        _strip_ext(name),
                        "单曲"
                    )
                )
        return items, len(content)

    def homeContent(self, filter):
        classes = []
        for category in CATEGORIES:
            classes.append({
                "type_id": category["type_id"],
                ('typ'+'e_name'): category[("type_nam"+"e")]
            })
        return {"class": classes}

    def homeVideoContent(self):
        items, _raw_count = self._list_page(
            CATEGORIES[0]["type_id"],
            1
        )
        if not items:
            raise RuntimeError("首页未解析到推荐作品")
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        category_id = str(tid or "").strip()
        known = False
        for category in CATEGORIES:
            if category["type_id"] == category_id:
                known = True
        if not known:
            raise RuntimeError("分类编号无效: " + category_id)
        items, raw_count = self._list_page(category_id, page)
        return self._page_result(items, page, raw_count)

    def _search_branch(self, parent, keyword, page, seen, items):
        data = self._api_post(
            ('/api/fs/'+'search'),
            {
                "parent": parent,
                "keywords": keyword,
                "scope": 0,
                "page": page,
                "per_page": PAGE_SIZE
            }
        )
        content = data.get("content")
        if not isinstance(content, list):
            content = []
        for entry in content:
            if not isinstance(entry, dict):
                continue
            name = _clean(entry.get("name"))
            entry_parent = _clean(entry.get("parent"))
            if not name or not entry_parent:
                continue
            if entry.get("is_dir"):
                dir_path = entry_parent + "/" + name
                if dir_path not in seen:
                    seen.add(dir_path)
                    items.append(
                        self._card(
                            dir_path,
                            name,
                            _parent_name(dir_path)
                        )
                    )
            elif _is_audio_name(name):
                if entry_parent not in seen:
                    seen.add(entry_parent)
                    items.append(
                        self._card(
                            entry_parent,
                            _base_name(entry_parent),
                            _strip_ext(name)
                        )
                    )
        return len(content)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return {
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
                "list": [],
                "page": page,
                ('pagecou'+'nt'): 1,
                "limit": PAGE_SIZE,
                "total": 0
            }
        items = []
        seen = set()
        raw_count = self._search_branch(
            "/asmr",
            keyword,
            page,
            seen,
            items
        )
        if page == 1 and len(items) < PAGE_SIZE:
            self._search_branch(
                "/asmr2",
                keyword,
                1,
                seen,
                items
            )
            if raw_count >= PAGE_SIZE:
                return {
                    "list": items,
                    "page": page,
                    ('pagecoun'+'t'): page + 1,
                    "limit": PAGE_SIZE,
                    "total": page * PAGE_SIZE
                }
            if not items:
                return {
                    "list": [],
                    "page": page,
                    ('pag'+'ecount'): 1,
                    "limit": PAGE_SIZE,
                    "total": 0
                }
            return {
                "list": items,
                "page": page,
                ("pagec"+"ount"): 1,
                "limit": PAGE_SIZE,
                "total": len(items)
            }
        return self._page_result(items, page, raw_count)

    def _summary_element(self, value):
        return _clean(value).replace("导演", "导·演").strip()

    def _summary_banned(self, body):
        if re.search(
            r"已为您解析汇聚|专线直连"
            r"|共\s*\d+\s*(集|部|首|期|个片段)|已解析汇聚",
            body
        ):
            return True
        if re.match(r"^导演[:：]", body):
            return True
        if "━" in body:
            return True
        return False

    def _build_summary(self, structured):
        elements = []
        for part in structured:
            element = self._summary_element(part)
            if element:
                elements.append(element)
        body = ""
        while elements:
            joined = " · ".join(elements)
            if not self._summary_banned(joined):
                body = joined
                break
            elements.pop()
        separator = ""
        for _index in range(28):
            separator += "━"
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            separator
        ]
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _collect_files(self, path):
        cached = self._detail_cache.get(path)
        if cached is not None:
            return cached
        exts = [".mp3", ".m4a", ".wav", ".flac", ".ogg"]
        calls = []
        for ext in exts:
            calls.append((
                ('/api'+'/fs/search'),
                {
                    "parent": path,
                    "keywords": ext,
                    "scope": 0,
                    "page": 1,
                    "per_page": SEARCH_PAGE_SIZE
                }
            ))
        batches = self._api_batch(calls)
        totals = []
        files = []
        seen = set()
        truncated = False
        for index in range(len(exts)):
            data = batches[index]
            content = data.get("content")
            if not isinstance(content, list):
                content = []
            total = data.get("total")
            if not isinstance(total, int):
                total = len(content)
            totals.append(total)
            self._absorb_search_files(
                content,
                exts[index],
                seen,
                files
            )
        extra_plan = []
        for index in range(len(exts)):
            total = totals[index]
            page_count = (
                (total + SEARCH_PAGE_SIZE - 1)
                // SEARCH_PAGE_SIZE
            )
            if page_count > 1 and len(files) < MAX_EPISODES:
                for page in range(2, page_count + 1):
                    extra_plan.append((page, index))
        extra_plan.sort()
        remaining = MAX_EPISODES - len(files)
        if remaining < 0:
            remaining = 0
        extra_cap = (
            (remaining + SEARCH_PAGE_SIZE - 1)
            // SEARCH_PAGE_SIZE
        ) + 5
        if len(extra_plan) > extra_cap:
            truncated = True
            extra_plan = extra_plan[:extra_cap]
        extra_calls = []
        extra_exts = []
        for page, index in extra_plan:
            extra_calls.append((
                ('/api/fs'+'/search'),
                {
                    "parent": path,
                    "keywords": exts[index],
                    "scope": 0,
                    "page": page,
                    "per_page": SEARCH_PAGE_SIZE
                }
            ))
            extra_exts.append(exts[index])
        if extra_calls:
            extra_batches = self._api_batch(extra_calls)
            for index in range(len(extra_calls)):
                content = extra_batches[index].get("content")
                if not isinstance(content, list):
                    content = []
                self._absorb_search_files(
                    content,
                    extra_exts[index],
                    seen,
                    files
                )
        total_sum = 0
        for total in totals:
            total_sum += total
        if total_sum > len(files) and len(files) >= MAX_EPISODES:
            truncated = True
        files.sort(
            key=lambda item: _natural_key(
                item["parent"] + "/" + item["name"]
            )
        )
        if len(files) > MAX_EPISODES:
            truncated = True
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            files = files[:MAX_EPISODES]
        result = {
            "files": files,
            ("trunc"+"ated"): truncated
        }
        if len(self._detail_cache) >= 20:
            self._detail_cache = {}
        self._detail_cache[path] = result
        return result

    def _absorb_search_files(self, content, ext, seen, files):
        for entry in content:
            if not isinstance(entry, dict):
                continue
            if entry.get("is_dir"):
                continue
            name = _clean(entry.get("name"))
            parent = _clean(entry.get("parent"))
            if not name or not parent:
                continue
            if not name.lower().endswith(ext):
                continue
            file_path = parent + "/" + name
            if file_path in seen:
                continue
            seen.add(file_path)
            files.append({
                "path": file_path,
                "name": name,
                "parent": parent
            })

    def _notice_vod(self, vod_id, title, body, note):
        return {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": "",
            "vod_bg": "",
            ('vod_ba'+'ckground'): "",
            ("vod_bann"+"er"): "",
            ("v"+"od_remarks"): _remarks(note),
            ('v'+'od_actor'): "",
            ('vo'+'d_director'): "",
            ("vod"+"_content"): self._build_summary([body]),
            ("vo"+"d_play_from"): "正片",
            ("vod_play"+"_url"): ('%s$'+'notice_%s') % (
                _ep_name(title),
                quote(vod_id, safe="")
            )
        }

    def _detail(self, video_id):
        vod_id = str(video_id or "").strip()
        path = unquote(vod_id).strip()
        if not path or not path.startswith("/"):
            raise ValueError(
                "detail 缺少有效 vod_id: " + vod_id
            )
        title = _strip_ext(_base_name(path))
        if not title:
            title = "未命名作品"
        episodes = []
        truncated = False
        if _is_audio_name(path):
            episodes.append({
                "name": _ep_name(title),
                "value": quote(path, safe="/")
            })
        else:
            try:
                self._api_post(
                    ("/api/fs/"+"list"),
                    {
                        "path": path,
                        "page": 1,
                        "per_page": 1,
                        "refresh": False
                    }
                )
            except RuntimeError as error:
                if getattr(error, ('not_foun'+'d'), False):
                    vod = self._notice_vod(
                        vod_id,
                        title,
                        "站方目录不存在",
                        "目录不存在"
                    )
                    return {"list": [vod]}
                raise
            collected = self._collect_files(path)
            truncated = collected[('truncat'+'ed')]
            for file_item in collected["files"]:
                episodes.append({
                    "name": _ep_name(
                        _strip_ext(file_item["name"])
                    ),
                    "value": quote(
                        file_item["path"],
                        safe="/"
                    )
                })
        if episodes:
            parts = []
            for episode in episodes:
                parts.append(
                    "%s$%s"
                    % (episode["name"], episode["value"])
                )
            play_from = "正片"
            play_url = "#".join(parts)
        else:
            play_from = "正片"
            play_url = ('%s$notic'+'e_%s') % (
                _ep_name(title),
                quote(vod_id, safe="")
            )
        structured = []
        parent = _parent_name(path)
        if parent:
            structured.append(parent)
        structured.append(title)
        if truncated:
            structured.append("选集过多已截断")
        if not episodes:
            structured.append("暂无可播音频")
        vod = {
            "vod_id": vod_id,
            "vod_name": title,
            "vod_pic": "",
            "vod_bg": "",
            ('vod'+'_background'): "",
            ("vod_b"+"anner"): "",
            ('vod_'+'remarks'): _remarks(""),
            ('vod_act'+'or'): "",
            ("vod_d"+"irector"): "",
            ('vod_co'+'ntent'): self._build_summary(structured),
            ("vod_play"+"_from"): play_from,
            ("v"+"od_play_url"): play_url
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [
                self._detail(video_id) for video_id in ids
            ]
        except Exception as error:
            return {"list": [], "msg": str(error)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        value = str(id or "").strip()
        if value.startswith("notice_"):
            return {
                "parse": 0,
                "url": "",
                "msg": "站方暂无可播音频，请稍后再试"
            }
        path = unquote(value).strip()
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if not path.startswith("/") or not _is_audio_name(path):
            raise ValueError(
                "playerContent 缺少有效播放值: " + value
            )
        try:
            data = self._api_post(
                ('/'+'api/fs/get'),
                {"path": path}
            )
        except RuntimeError as error:
            if getattr(error, ('no'+'t_found'), False):
                return {
                    "parse": 0,
                    "url": "",
                    "msg": "站方文件不存在，无法播放"
                }
            raise
        raw_url = _clean(data.get("raw_url"))
        if not raw_url.startswith("http"):
            raise RuntimeError(
                "站方未返回音频直链: " + path
            )
        path_part = raw_url.split("?")[0].lower()
        has_suffix = False
        if path_part.endswith(".mp3"):
            has_suffix = True
        if path_part.endswith(".m4a"):
            has_suffix = True
        if path_part.endswith(".wav"):
            has_suffix = True
        if path_part.endswith(".flac"):
            has_suffix = True
        if path_part.endswith(".ogg"):
            has_suffix = True
        if not has_suffix:
            ext = ""
            lower_path = path.lower()
            dot_index = lower_path.rfind(".")
            if dot_index >= 0:
                ext = lower_path[dot_index:]
            if ext:
                separator = "&" if "?" in raw_url else "?"
                raw_url = (
                    raw_url + separator + "format=" + ext
                )
        return {
            "parse": 0,
            "url": raw_url,
            "header": {
                ("Use"+"r-Agent"): UA,
                "Referer": self.siteUrl + "/"
            }
        }

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [
            404,
            ("te"+"xt/plain; charset=utf-8"),
            ("Proxy no"+"t configured")
        ]

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
