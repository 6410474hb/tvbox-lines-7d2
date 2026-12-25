# AVJB FongMi 爬虫 v1.0.0（nl373，2026-12-01）
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

import gzip
import html
import json
import re
import urllib.parse
import zlib

_SITE_URL = "https://avjb.com"
_UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
_TIMEOUT_MS = 8000
_ASPECT = 1.65
_BRAND = "影视"
_GROUP = "TG群: @channel"
_DIRECTOR = "影视"
_LINE_MAIN = "默认线路"
_LINE_RELATED = "相关推荐"
_LIMIT = 20

_SORTS = [
    ("post_date", "最新"),
    ("video_viewed", "浏览量"),
    ("rating", "热门"),
    ("duration", "长视频"),
    ("most_commented", "最多评论"),
    ("most_favourited", "最多收藏"),
]
_CLASSES = [
    ("featured", "为你推荐"),
    ("new", "最新"),
    ("exclusive", "专享区"),
    ("07631e343f8ccb5db01d3cbf9190979c", "医疗护理场景"),
    ("09e2df807de96d1658ab404752a61f84", "陌生邂逅关系"),
    ("0ec0f1389f16fe8905d3a5136871db93", "专业摄影棚场景"),
    ("106d2424c60ca7d4cbe8f303ae25f753", "自慰与手部玩法"),
    ("18cc04036a8c240171e5c0b774d615d8", "服务业与制服角色"),
    ("192acf3c119033c5bd9c4c387228bd28", "情侣与婚姻关系"),
    ("1f2dd6d428fbb567b6330c5510e4a1ac", "邻里与租住关系"),
    ("21c031e02ee6ad29acda82b9625b28ef", "国产自拍"),
    ("249fed1b69ff6926239a4d04f0f405c3", "娇小纤细体型"),
    ("259237b594d4cec1672db89ce8ee45e0", "支配与束缚"),
    ("25a5caeaba2f6d8db74b4c57933a0cee", "户外自然场景"),
    ("2bca2cce8c3253e95af334ea840a1720", "校园教育场景"),
    ("2e99251dcc9e1f5f72fc6abb07b075f1", "臀腰特征"),
    ("3258931ccc53bcc937aaf9defeeb57ab", "喜剧轻松剧情"),
    ("34956d4102137d53d264404c4ab126fd", "口腔玩法"),
    ("352f9552400d6c65b5cb4cee23f6a063", "肤色与外观特征"),
    ("35afc155d527d5a892c7656fac3c5843", "肛门玩法"),
    ("3d4a6e58c1ecaa694e79df22ce6230a6", "校园剧情"),
    ("426d7277ef8a7a3941917b97a66dd5c5", "体位玩法"),
    ("4537a0086735dc1f14523f171b2900ba", "朋友与熟人关系"),
    ("49c045255a6dec7c0487aee43b68a514", "职场办公场景"),
    ("49f3b2bc1aec44b8a0fc03926ffe7499", "女主播"),
    ("54965eff48082b405d331e2c591e9ab7", "Cosplay与幻想角色"),
    ("55a11df96ab7d807b6fd477df9a63ab3", "婚姻与家庭剧情"),
    ("5c977f3f8c18750a85d37f8d301f4f51", "网红黑料"),
    ("633a4b6b7396b6f17f6bce784f2f98b4", "酒店与旅行住宿场景"),
    ("63cbb0b26b6f7ca4bd17265169418bea", "エロ動画"),
    ("672765d9e4ff08a0d1096ba97e091cb1", "多人组合关系"),
    ("69f0f187cf5451170be2d47792b0961a", "秘密禁忌与背叛剧情"),
    ("6c9e1c2ea70f32db5be0f615889ccb59", "娱乐社交场景"),
    ("6d09eabb325066957e2012825de866ae", "玩具与辅助玩法"),
    ("6eec9fd0dad785e04651354b8ddab749", "中文字幕"),
    ("6f0edd0cc332f3f61206b8461f249c16", "偶像与演艺角色"),
    ("791b7b749782acedd5941e58be8504c2", "交通工具场景"),
    ("7b43c401900fda19fd81d224ca4b50e2", "多人互动"),
    ("83277573d59f680b24b48eabbb9f6478", "执法与权力角色"),
    ("8ccdda36342dda37f37b8207d6b08f27", "恋爱与约会剧情"),
    ("90884db3ccf63485ae6bd49c0110269f", "主播福利"),
    ("9d325d3d9ed2cc431143e6c42814ff9b", "常规性交"),
    ("9da4ab1067c562949177a3c4ee51486a", "旅行剧情"),
    ("9e1f70dc69906a3341c6c8c18648d864", "素人投稿"),
    ("a0b14da040498ca8c3882059087b722c", "欧美风情"),
    ("a274e16e05e31abe2f5f774496f8b866", "校园与教育角色"),
    ("a32c7fc0e6e9352c0a8d6e1c59de8ed2", "高挑修长体型"),
    ("a3665c2f0a85fc128dcbb394a7a45bd3", "职场剧情"),
    ("a871da909755e69f0663fe2aa4e973c0", "家庭亲属关系"),
    ("ai", "Ai视频"),
    ("amateur", "Amateur"),
    ("b83d6021cfa5cc3a3feff746a6f72b12", "卡通动漫"),
    ("bab6e3a7439500fbf74b120f274734aa", "公共空间场景"),
    ("c216c7f1783dca2b878bd00bd68acec1", "射精与高潮"),
    ("ca7b4f3765581a3f878fec96ea8b4e46", "丰满曲线体型"),
    ("cba2b3bf1b2d7959c9defe5bf2ebd542", "东南亚"),
    ("cd7eb3fad5d61c25732b50e767182e31", "亲密与前戏"),
    ("cd80c93db2d41150d80f5668f6e20b7f", "高清无码"),
    ("cef1b78f39437e59468b08a2f76b5c9f", "モザイク破壊"),
    ("d0ce21aeed987ea1c8774689da6fd5d0", "单人表演"),
    ("d2cce57bdd9985032737271520039454", "医疗与护理角色"),
    ("d2d17b3e7f2a262554384e78439f4bae", "家庭与伴侣角色"),
    ("dc0a5ffbefc1d795a4f7f0f1ca714b47", "胸部特征"),
    ("ddc1aab6fe0d5609e60d6941280b7660", "高清有码"),
    ("ddda8f1092e0d92bd20053aea26da507", "师生与指导关系"),
    ("de066999b25410c9d86b27115428c83e", "成熟体态"),
    ("e4aa70f45594d062d8cf35da1f24bb69", "运动健美体型"),
    ("e6b5a0f44f82b3cffffbb25db285c912", "职场上下级关系"),
    ("e93b363376180bd0b49b90d343aa5cbc", "無修正動画"),
    ("ed14de6fbeb12755bbe4d300987bccca", "职场与商务角色"),
    ("f3011cfafaeea989da0b675d243860d3", "家庭室内场景"),
    ("f55db4f8f6c775f4c50770902206594e", "邻里生活剧情"),
    ("f770c0df1435be8aea4e2e2f4ad5d7f2", "传媒映画"),
    ("fa7224cfdf3ebea8b4da1083c0c407b8", "三级电影"),
    ("fc2", "FC2"),
    ("fd48c0b7690381b2febb475e8cef9a9b", "腿部特征"),
    ("fdc7ab2075e9f0e86d6f75525b707336", "邻里与生活关系"),
    ("humiliation", "Humiliation"),
    ("mgs", "MGS動画"),
    ("restraints", "Restraints"),
    ("sailor-suit", "Sailor Suit"),
    ("school-girls", "School Girls"),
    ("solowork", "Solowork"),
]


def _clean_text(s, limit=0):
    if s is None:
        return ""
    t = html.unescape(str(s))
    t = re.sub(r"[\s\u00a0]+", " ", t).strip()
    if limit > 0:
        t = t[:limit]
    return t


def _clean_name(name):
    n = _clean_text(name)
    for suf in (
        " -爱微社区",
        "-爱微社区",
        " -艾薇社区",
        "-艾薇社区"
    ):
        if n.endswith(suf):
            n = n[: -len(suf)].strip()
    for pre in (
        "热门",
        "无头像"
    ):
        if n.startswith(pre):
            n = n[len(pre):].strip()
    return n


def _abs_url(u, host):
    if not u:
        return ""
    if u.startswith("http://") or u.startswith("https://"):
        return u
    if u.startswith("//"):
        return "https:" + u
    if u.startswith("/"):
        return host + u
    return host + "/" + u


def _is_http_url(u):
    return isinstance(u, str) and (
        u.startswith("http://") or u.startswith("https://")
    )


def _parse_duration(iso):
    if not iso:
        return ""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return ""
    h = int(m.group(1) or 0)
    mi = int(m.group(2) or 0)
    s = int(m.group(3) or 0)
    if h > 0:
        return "%d:%02d:%02d" % (h, mi, s)
    return "%d:%02d" % (mi, s)


def _mime_of(data):
    if not data:
        return ""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:4] == b"\x89PNG":
        return "image/png"
    if data[:4] == b"GIF8":
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return ""


def _parse_last_page(html_text, key):
    idx = html_text.find("pagination")
    if idx < 0:
        return 0
    end = html_text.find("</ul>", idx)
    if end > idx:
        seg = html_text[idx:end]
    else:
        seg = html_text[idx:idx + 16000]
    if key == "category":
        vals = [int(x) for x in re.findall(r"from:(\d+)", seg)]
    else:
        vals = [int(x) for x in re.findall(r"from_videos\+from_albums:(\d+)", seg)]
    vals = [v for v in vals if v > 0]
    return max(vals) if vals else 0


def _parse_detail(html_text, host, vid):
    d = {"vod_id": vid}
    jm = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        html_text,
        re.S
    )
    jld = {}
    if jm:
        try:
            jld = json.loads(jm.group(1))
        except Exception:
            jld = {}
    d["title"] = _clean_text(jld.get("name") or "", 240)
    if not d["title"]:
        om = re.search(
            r'<meta property="og:title" content="([^"]*)"',
            html_text
        )
        d["title"] = _clean_text(om.group(1), 240) if om else ""
    d["desc"] = _clean_text(jld.get("description") or "", 4000)
    thumb = ""
    tu = jld.get("thumbnailUrl")
    if isinstance(tu, list) and tu:
        thumb = tu[0]
    elif isinstance(tu, str):
        thumb = tu
    d["poster"] = thumb
    up = jld.get("uploadDate") or ""
    if len(up) >= 4 and up[:4].isdigit():
        d["year"] = up[:4]
    else:
        d["year"] = ""
    d["dur"] = _parse_duration(jld.get("duration") or "")
    d["views"] = ""
    stats = jld.get("interactionStatistic")
    if isinstance(stats, list):
        for st in stats:
            it = st.get("interactionType") or {}
            if it.get("@type") == "WatchAction":
                d["views"] = str(st.get("userInteractionCount") or "")
    d["genres"] = []
    for cm in re.finditer(
        r'href="[^"]*/zh/categories/([A-Za-z0-9_-]+)/"[^>]*>(.*?)</a>',
        html_text,
        re.S
    ):
        name = _clean_name(re.sub(r"<[^>]+>", "", cm.group(2)))
        if name and name not in d["genres"]:
            d["genres"].append(name)
    tm = re.search(
        r'<meta property="video:tag" content="([^"]*)"',
        html_text
    )
    if tm:
        d["tags"] = [t.strip() for t in tm.group(1).split(",") if t.strip()]
    else:
        d["tags"] = []
    um = re.search(
        r'<span class="creator-display-name">\s*([^<]+?)\s*</span>',
        html_text
    )
    d["uploader"] = _clean_text(um.group(1), 64) if um else ""
    cm2 = re.search(r'PLAYER_CSRF\s*=\s*"([^"]+)"', html_text)
    d["csrf"] = cm2.group(1) if cm2 else ""
    vm = re.search(r'currentVideoURL\s*=\s*"([^"]+)"', html_text)
    d["direct_url"] = vm.group(1) if vm else ""
    i = html_text.find("list_videos_related_videos_items")
    rel = []
    if i >= 0:
        seg = html_text[i:]
        rel = sorted(set(re.findall(r"/zh/video/(\d+)/", seg)))
    d["related_ids"] = rel
    return d


def _build_content(detail, host, rel_names=None):
    lines = []
    lines.append("影视官方交流群：@channel")
    lines.append("当前主站：" + host)
    lines.append("━" * 28)
    lines.append("━" * 7)
    desc = detail.get("desc") or ""
    if desc:
        lines.append(desc)
    else:
        lines.append("标题：" + detail.get("title", ""))
        if detail.get("genres"):
            lines.append("分类：" + "、".join(detail["genres"]))
        lines.append("片源：" + _LINE_MAIN)
        lines.append("编号：" + detail.get("vod_id", ""))
        rel_names = rel_names or []
        if rel_names:
            lines.append("相关推荐：")
            for i, t in enumerate(rel_names[:6]):
                lines.append("%d. %s" % (i + 1, t))
    if detail.get("locked"):
        lines.append("该视频需金币解锁，登录后观看")
    if detail.get("dur"):
        lines.append("时长：" + detail["dur"])
    if detail.get("views"):
        lines.append("播放：" + detail["views"])
    if detail.get("uploader"):
        lines.append("上传者：" + detail["uploader"])
    if detail.get("tags"):
        lines.append("标签：" + "、".join(detail["tags"]))
    lines.append("影视 | TG群: https://t.me/channel")
    return "\n".join(lines)


def _pick_line(sources, want, default_key):
    if not sources:
        return None
    if want:
        for s in sources:
            if s.get("key") == want:
                return s
    if default_key:
        for s in sources:
            if s.get("key") == default_key:
                return s
    return sources[0]


def _play_result(url, header):
    result = {
        "parse": 0,
        "url": url,
        "header": header
    }
    low = url.lower()
    suffixes = (
        ".m3u8",
        ".mp4",
        ".mkv",
        ".flv",
        ".mp3",
        ".m4a",
        ".aac",
        ".ts",
        ".mov",
        ".webm"
    )
    known = any(suf in low for suf in suffixes)
    if not known:
        result["format"] = "hls"
    return result


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.siteUrl = _SITE_URL
        self.hosts = [_SITE_URL]
        self._ua = _UA
        self.options = {}

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            try:
                self.options = json.loads(extend)
            except Exception:
                self.options = {}
        data = self.options
        if isinstance(data, dict):
            host = str(data.get("host") or "").strip().rstrip("/")
            if host.startswith("http://") or host.startswith("https://"):
                self.siteUrl = host
                self.hosts = [host]
        return None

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
            "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive"
        }
        last_err = ""
        for attempt in range(2):
            try:
                resp = self.net.req(target_url, {
                    "headers": headers,
                    "timeout": _TIMEOUT_MS,
                    "buffer": 3
                })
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
                    "final_url": target_url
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
                "final_url": target_url
            }
        return {
            "code": -1,
            "text": "",
            "bytes": b"",
            "err": last_err,
            "final_url": target_url
        }

    def _fetch_text(self, target_url, referer=""):
        res = self._fetch(target_url, referer)
        if res.get("err"):
            raise ValueError(res["err"])
        if not 200 <= res.get("code", 0) < 300:
            raise ValueError("HTTP %s" % res.get("code", 0))
        return res.get("text", "")

    def _fetch_json(self, target_url, referer=""):
        res = self._fetch(target_url, referer)
        code = res.get("code", 0)
        if code in (401, 403):
            raise ValueError("该视频为付费内容，需金币解锁，请登录后观看")
        if res.get("err"):
            raise ValueError(res["err"])
        if not 200 <= code < 300:
            raise ValueError("请求失败（%d）" % code)
        return json.loads(res.get("text", ""))

    def _fetch_or_none(self, target_url, referer=""):
        try:
            return self._fetch_text(target_url, referer)
        except Exception:
            return None

    def _feed_version(self):
        html_text = self._fetch_text(self.siteUrl + "/zh/")
        m = re.search(r"feed_version=([^\"&]+)", html_text)
        if not m:
            raise ValueError("未找到推荐流标识")
        return m.group(1)

    def _feed_version_or_none(self):
        try:
            return self._feed_version()
        except Exception:
            return None

    def _proxy_pic(self, url):
        url = _abs_url(url, self.siteUrl)
        if not url:
            return ""
        try:
            return self.proxyUrl({
                "type": "img",
                "url": url
            })
        except Exception:
            return (
                url
                + "@Referer="
                + self.siteUrl
                + "/"
                + "@User-Agent="
                + urllib.parse.quote(self._ua, safe="")
            )

    def _parse_cards(self, html_text, host):
        items = []
        seen = set()
        anchor_re = re.compile(r'<a[^>]*href="([^"]*/zh/video/(\d+)/([^"/]+)/)"[^>]*>', re.S)
        anchors = []
        m = anchor_re.search(html_text)
        while m is not None:
            anchors.append(
                (
                    m.group(1),
                    m.group(2),
                    m.group(3),
                    m.start(),
                    m.group(0)
                )
            )
            m = anchor_re.search(html_text, m.end())
        for i in range(len(anchors)):
            href, vid, slug, idx, tag = anchors[i]
            path = vid + "/" + slug
            if path in seen:
                continue
            seen.add(path)
            if i + 1 < len(anchors):
                end = anchors[i + 1][3]
            else:
                end = len(html_text)
            seg = html_text[idx:end]
            if len(seg) > 6000:
                seg = seg[:6000]
            tm = re.search(r'data-original="([^"]+)"', seg)
            thumb = tm.group(1) if tm else ""
            if not thumb:
                tm2 = re.search(r'data-webp="([^"]+)"', seg)
                thumb = tm2.group(1) if tm2 else ""
            if not _is_http_url(thumb):
                continue
            dm = re.search(r'<div class="duration">([^<]+)</div>', seg)
            dur = _clean_text(dm.group(1), 32) if dm else ""
            if "line-private" in seg:
                continue
            premium = "line-premium" in seg
            if dur:
                remarks = "%s | %s" % (_BRAND, dur)
            else:
                remarks = _BRAND
            if premium:
                remarks = remarks + " · VIP专享"
            card = {
                "vod_id": "vod/" + path,
                "vod_name": "",
                "vod_pic": self._proxy_pic(thumb),
                "vod_remarks": remarks,
                "style": {
                    "type": "rect",
                    "ratio": _ASPECT
                },
                "vod_tag": "video"
            }
            title_m = re.search(r'title="([^"]*)"', tag)
            if title_m:
                card["vod_name"] = _clean_text(title_m.group(1), 240)
            items.append(card)
        return items

    def _page(self, cards, page, pagecount):
        if not cards:
            return {
                "list": [],
                "page": page,
                "pagecount": 1,
                "limit": _LIMIT,
                "total": 0
            }
        if pagecount < 1:
            pagecount = 1
        return {
            "list": cards,
            "page": page,
            "pagecount": pagecount,
            "limit": _LIMIT,
            "total": len(cards)
        }

    def homeContent(self, filter):
        classes = []
        for tid, name in _CLASSES:
            classes.append({
                "type_id": tid,
                "type_name": name
            })
        out = {"class": classes}
        if filter:
            filters = {}
            for tid, _ in _CLASSES:
                if tid == "featured":
                    continue
                filters[tid] = [
                    {
                        "key": "sort",
                        "name": "排序",
                        "init": "post_date",
                        "value": [
                            {
                                "n": n,
                                "v": v
                            }
                            for v, n in _SORTS
                        ]
                    }
                ]
            out["filters"] = filters
        return out

    def homeVideoContent(self):
        html_text = self._fetch_or_none(self.siteUrl + "/zh/")
        if html_text is None:
            return {"list": []}
        j = html_text.find("home_feed_for_you_items")
        k = html_text.find("home_feed_for_you_pagination", j)
        if j >= 0 and k > j:
            seg = html_text[j:k]
        else:
            seg = html_text
        cards = self._parse_cards(seg, self.siteUrl)
        for c in cards:
            if not c["vod_name"]:
                c["vod_name"] = c["vod_id"]
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        sort = "post_date"
        if isinstance(extend, dict):
            sort = str(extend.get("sort") or "post_date")
        valid = [v for v, _ in _SORTS]
        if sort not in valid:
            sort = "post_date"
        return self._category_page(tid, page, sort)

    def _category_page(self, tid, page, sort):
        if tid == "featured":
            if page == 1:
                html_text = self._fetch_or_none(self.siteUrl + "/zh/")
                if html_text is None:
                    return self._page([], page, page)
                j = html_text.find("home_feed_for_you_items")
                k = html_text.find("home_feed_for_you_pagination", j)
                if j >= 0 and k > j:
                    seg = html_text[j:k]
                else:
                    seg = html_text
            else:
                token = self._feed_version_or_none()
                if token is None:
                    return self._page([], page, page)
                url = self.siteUrl + "/zh/?page=%d&feed_version=%s" % (
                    page,
                    urllib.parse.quote(token)
                )
                html_text = self._fetch_or_none(url)
                if html_text is None:
                    return self._page([], page, page)
                seg = html_text
            cards = self._parse_cards(seg, self.siteUrl)
            return self._page(cards, page, page)
        if tid == "new":
            if page == 1:
                url = self.siteUrl + "/zh/new/"
            else:
                url = self.siteUrl + "/zh/new/?sort_by=post_date&from=%d" % page
            html_text = self._fetch_or_none(url)
            if html_text is None:
                return self._page([], page, page)
            cards = self._parse_cards(html_text, self.siteUrl)
            pagecount = _parse_last_page(html_text, "category") or page
            return self._page(cards, page, pagecount)
        if tid == "exclusive":
            if page == 1:
                url = self.siteUrl + "/zh/exclusive/"
            else:
                url = self.siteUrl + "/zh/exclusive/?sort_by=post_date&from=%d" % page
            html_text = self._fetch_or_none(url)
            if html_text is None:
                return self._page([], page, page)
            cards = self._parse_cards(html_text, self.siteUrl)
            pagecount = _parse_last_page(html_text, "category") or page
            return self._page(cards, page, pagecount)
        if page == 1:
            if sort == "post_date":
                url = self.siteUrl + "/zh/categories/" + tid + "/"
            else:
                url = self.siteUrl + "/zh/categories/" + tid + "/?sort_by=" + sort
        else:
            url = (
                self.siteUrl
                + "/zh/categories/"
                + tid
                + "/?sort_by="
                + sort
                + "&from="
                + str(page)
            )
        html_text = self._fetch_or_none(url)
        if html_text is None:
            return self._page([], page, page)
        cards = self._parse_cards(html_text, self.siteUrl)
        pagecount = _parse_last_page(html_text, "category") or page
        return self._page(cards, page, pagecount)

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        q = _clean_text(key or "")
        if not q:
            return self._page([], page, page)
        eq = urllib.parse.quote(q)
        if page == 1:
            url = self.siteUrl + "/zh/search/" + eq + "/videos/"
        else:
            url = (
                self.siteUrl
                + "/zh/search/"
                + eq
                + "/videos/?mode=async&function=get_block&block_id=list_videos_videos_list_search_result&q="
                + eq
                + "&category_ids=&sort_by=&from_videos="
                + str(page)
                + "&from_albums="
                + str(page)
            )
        html_text = self._fetch_or_none(url)
        if html_text is None:
            return self._page([], page, page)
        cards = self._parse_cards(html_text, self.siteUrl)
        pagecount = _parse_last_page(html_text, "search") or page
        return self._page(cards, page, pagecount)

    def _detail(self, video_id):
        raw = str(video_id or "")
        path = raw[4:] if raw.startswith("vod/") else raw
        if not re.match(r"^\d+/[^/]+$", path):
            raise ValueError("缺少视频编号")
        url = self.siteUrl + "/zh/video/" + path + "/"
        try:
            html_text = self._fetch_text(url)
        except Exception:
            raise ValueError("请求失败，请检查网络后重试")
        if not html_text:
            raise ValueError("视频不存在或已删除")
        detail = _parse_detail(html_text, self.siteUrl, path)
        if not detail["title"]:
            raise ValueError("视频不存在或已删除")
        title = detail["title"]
        poster = detail["poster"]
        vod = {}
        vod["vod_id"] = "vod/" + path
        vod["vod_name"] = title
        vod["vod_pic"] = self._proxy_pic(poster)
        vod["vod_bg"] = poster
        vod["vod_background"] = poster
        vod["vod_banner"] = poster
        vod["vod_year"] = detail["year"]
        if detail["dur"]:
            vod["vod_remarks"] = "%s | %s" % (_BRAND, detail["dur"])
        else:
            vod["vod_remarks"] = _BRAND
        vod["vod_actor"] = _GROUP
        vod["vod_director"] = _DIRECTOR
        vod["vod_type"] = "、".join(detail["genres"])
        flags = []
        urls = []
        locked = not detail["csrf"]
        detail["locked"] = locked
        if not locked:
            spped_url = (
                self.siteUrl
                + "/player/spped.php?csrf="
                + urllib.parse.quote(detail["csrf"])
            )
            data = self._fetch_json(spped_url, url)
            sources = data.get("sources") or []
            default_key = data.get("defaultKey") or ""
            main = _pick_line(sources, default_key, default_key)
            ordered = []
            if main is not None:
                ordered.append(main)
            for s in sources:
                if s is not main:
                    ordered.append(s)
            for s in ordered:
                key = s.get("key") or ""
                name = s.get("name") or key
                if key == default_key:
                    name = _LINE_MAIN
                flags.append(name)
                ep_name = re.sub(r"[$#]", "", title)
                urls.append("%s$%s:%s" % (ep_name[:120], path, key))
            detail["direct"] = bool(data.get("direct"))
            if detail.get("direct"):
                detail["direct_url"] = detail["direct_url"]
            else:
                detail["direct_url"] = ""
        rel_cards = []
        if detail["related_ids"]:
            i = html_text.find("list_videos_related_videos_items")
            if i >= 0:
                seg = html_text[i:]
            else:
                seg = ""
            rel_cards = self._parse_cards(seg, self.siteUrl)
        if rel_cards:
            flags.append(_LINE_RELATED)
            eps = []
            for c in rel_cards:
                rid = c["vod_id"][4:] if c["vod_id"].startswith("vod/") else c["vod_id"]
                name = re.sub(r"[$#]", "", c["vod_name"] or rid)
                eps.append("%s$%s" % (name[:120], rid))
            urls.append("#".join(eps))
        rel_names = []
        for c in rel_cards[:6]:
            rel_names.append(re.sub(r"[$#]", "", c["vod_name"] or ""))
        vod["vod_content"] = _build_content(detail, self.siteUrl, rel_names)
        vod["vod_play_from"] = "$$$".join(flags)
        vod["vod_play_url"] = "$$$".join(urls)
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            items = []
            for video_id in ids:
                res = self._detail(video_id)
                items.extend(res["list"])
            return {"list": items}
        except Exception as e:
            return {
                "list": [],
                "msg": str(e)
            }

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        ep = str(id or "")
        want = None
        path = ep
        if ":" in ep:
            path, want = ep.rsplit(":", 1)
        if not re.match(r"^\d+/[^/]+$", path):
            return {
                "parse": 0,
                "msg": "缺少视频编号"
            }
        detail_url = self.siteUrl + "/zh/video/" + path + "/"
        try:
            html_text = self._fetch_text(detail_url)
        except Exception:
            return {
                "parse": 0,
                "msg": "请求失败"
            }
        detail = _parse_detail(html_text, self.siteUrl, path)
        if not detail["csrf"]:
            return {
                "parse": 0,
                "msg": "该视频为付费内容，需金币解锁，请登录后观看"
            }
        spped_url = (
            self.siteUrl
            + "/player/spped.php?csrf="
            + urllib.parse.quote(detail["csrf"])
        )
        try:
            data = self._fetch_json(spped_url, detail_url)
        except ValueError as e:
            return {
                "parse": 0,
                "msg": str(e)
            }
        except Exception:
            return {
                "parse": 0,
                "msg": "请求失败"
            }
        sources = data.get("sources") or []
        pick = _pick_line(sources, want, data.get("defaultKey") or "")
        header = {
            "Referer": detail_url,
            "User-Agent": self._ua,
            "Origin": self.siteUrl
        }
        if pick is not None and pick.get("url"):
            return _play_result(pick["url"], header)
        if data.get("direct") and detail["direct_url"]:
            return _play_result(detail["direct_url"], header)
        return {
            "parse": 0,
            "msg": "未找到可播放线路"
        }

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": _TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return [502, "text/plain", b"proxy fetch failed"]
        if resp.get("error"):
            return [502, "text/plain", b"proxy fetch failed"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, "text/plain", b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = _mime_of(raw)
        if not mime:
            return [404, "text/plain", b"bad image magic"]
        return [200, mime, raw]

    def liveContent(self, url=""):
        return ""

    def action(self, action):
        return {"msg": "ok"}

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(
            (
                ".m3u8",
                ".mp4",
                ".mkv",
                ".flv",
                ".mp3",
                ".m4a",
                ".aac"
            )
        )

    def destroy(self):
        self.options = {}

