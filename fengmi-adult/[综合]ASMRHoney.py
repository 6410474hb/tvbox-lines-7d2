# ASMRHoney FongMi 爬虫 v1.0.0（nl373，2026-12-22）
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
import gzip as gzip_lib
import html as html_lib
import json
import re
import time
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

_DEFAULT_HOST = ("http"+"s://asmrhoney.com")
_UA = ('Mo'+'zilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
_TIMEOUT_MS = 0x1f40
_BRAND = "蝴蝶影视"
_LINE_MAIN = "蝴蝶专线"
_LINE_RELATED = "相关推荐"
_DEFAULT_COVER = ("https://"+"asmrhoney.com/icons/icon-512.png")
_PAGE_SIZE = 30
_CACHE_TTL = 600.0

_TYPES = (
    ("latest", "最新音频"),
    ("albums", "专辑"),
    ("zh", "中文创作者"),
    ("ja", "日韩创作者")
)


def format_remarks(brand="蝴蝶影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._catalog = None
        self._catalog_at = 0.0
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        self._creators = None
        self._creators_at = 0.0

    def init(self, extend=""):
        self.siteUrl = _DEFAULT_HOST
        self._ua = _UA
        self.brandActor = "🦋 TG群: @tvshare23"
        self.brandDirector = "🦋 蝴蝶影视"
        self._catalog = None
        self._catalog_at = 0.0
        self._creators = None
        self._creators_at = 0.0
        self.extend = extend or ""
        options = {}
        if isinstance(extend, dict):
            options = extend
        elif extend:
            try:
                options = json.loads(extend)
            except Exception:
                options = {}
        if isinstance(options, dict):
            host = str(options.get("host") or "").strip()
            if host:
                host = host.rstrip("/")
                if host.startswith("http://") or host.startswith("https://"):
                    self.siteUrl = host
        if isinstance(extend, str):
            raw = extend.strip()
            if raw.startswith("http://") or raw.startswith("https://"):
                self.siteUrl = raw.rstrip("/")
        self.options = options
        return None

    def isVideoFormat(self, url):
        path = urllib.parse.urlsplit(str(url or "")).path.lower()
        return path.endswith(".mp3") or path.endswith(".m4a")

    def _to_int(self, value, default):
        try:
            return int(value)
        except Exception:
            return default

    def _clean(self, text):
        t = str(text or "")
        t = re.sub(r"<[^>]+>", " ", t)
        t = html_lib.unescape(t)
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _clean_ep_name(self, text):
        t = self._clean(text)
        t = t.replace("$", " ").replace("#", " ")
        t = re.sub(r"\s+", " ", t)
        return t.strip()

    def _absolute(self, url):
        text = str(url or "").strip()
        if not text:
            return ""
        if text.startswith("http://") or text.startswith("https://"):
            return text
        if text.startswith("//"):
            return "https:" + text
        if text.startswith("/"):
            return self.siteUrl + text
        return self.siteUrl + "/" + text

    def _maybe_gunzip(self, raw):
        if len(raw) >= 2 and raw[0] == 0x1F and raw[1] == 0x8B:
            try:
                return gzip_lib.decompress(raw)
            except Exception:
                return raw
        return raw

    def _remaining_ms(self, deadline):
        left = int((deadline - time.monotonic()) * 0X3E8)
        if left < 500:
            left = 500
        return min(_TIMEOUT_MS, left)

    def _fetch_json(self, path, deadline):
        timeout = self._remaining_ms(deadline)
        options = {
            "method": "GET",
            "headers": {
                ('U'+'ser-Agent'): self._ua,
                "Referer": self.siteUrl + "/audio/",
                "Accept": ('a'+'pplication/json'),
                ('Accept-'+'Encoding'): ("gzi"+"p, deflate")
            },
            "timeout": timeout,
            ('callTime'+'out'): timeout,
            "redirect": 1,
            "buffer": 3
        }
        resp = self.net.req(self.siteUrl + path, options)
        if resp.get("error"):
            raise RuntimeError(str(resp.get("error")))
        code = resp.get("code", 0)
        if code < 200 or code >= 300:
            raise RuntimeError("站方接口 HTTP %s" % code)
        content = resp.get("content", b"")
        raw = content if isinstance(content, bytes) else str(content).encode("utf-8", "replace")
        raw = self._maybe_gunzip(raw)
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            raise RuntimeError("站方接口返回非 JSON")
        if not isinstance(payload, dict):
            raise RuntimeError("站方接口返回非 JSON 对象")
        return payload

    def _load_catalog(self, deadline):
        now = time.monotonic()
        if self._catalog is not None and now - self._catalog_at < _CACHE_TTL:
            return self._catalog
        data = self._fetch_json(("/data"+"/audio.json"), deadline)
        if not isinstance(data.get("tracks"), list) or not isinstance(data.get("albums"), list):
            raise RuntimeError("音频目录字段缺失")
        tracks = []
        for track in data["tracks"]:
            if isinstance(track, dict) and track.get("slug") and track.get("title") and track.get("audioUrl"):
                if not track.get("status") or track.get("status") == ("publ"+"ished"):
                    tracks.append(track)
        albums = []
        for album in data["albums"]:
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            if isinstance(album, dict) and album.get("slug") and album.get("title"):
                if not album.get("status") or album.get("status") == ("publis"+"hed"):
                    albums.append(album)
        self._catalog = {"tracks": tracks, "albums": albums}
        self._catalog_at = now
        return self._catalog

    def _load_creators(self, deadline):
        now = time.monotonic()
        if self._creators is not None and now - self._creators_at < _CACHE_TTL:
            return self._creators
        data = self._fetch_json(("/data/"+"streamers.json"), deadline)
        if not isinstance(data.get(("st"+"reamers")), list):
            raise RuntimeError("创作者表字段缺失")
        by_slug = {}
        for creator in data[("strea"+"mers")]:
            if isinstance(creator, dict) and creator.get("slug"):
                by_slug[str(creator["slug"])] = creator
        self._creators = by_slug
        self._creators_at = now
        return self._creators

    def _creator_name(self, creators, slug):
        creator = creators.get(str(slug or ""))
        if creator:
            name = self._clean(creator.get(("disp"+"layName")) or creator.get("name"))
            if name:
                return name
        return str(slug or "")

    def _creator_cover(self, creators, slug):
        creator = creators.get(str(slug or ""))
        if not creator:
            return ""
        return self._absolute(creator.get(('a'+'vatarUrl')) or creator.get("coverUrl"))

    def _album_by_slug(self, catalog, slug):
        for album in catalog["albums"]:
            if album.get("slug") == slug:
                return album
        return None

    def _track_cover(self, track, catalog, creators):
        cover = self._absolute(track.get("coverUrl"))
        if not cover and track.get(("albumS"+"lug")):
            album = self._album_by_slug(catalog, track.get(("albu"+"mSlug")))
            if album:
                cover = self._absolute(album.get("coverUrl"))
        if not cover:
            cover = self._creator_cover(creators, track.get("creator"))
        return cover or _DEFAULT_COVER

    def _duration_text(self, seconds):
        total = self._to_int(seconds, 0)
        if total <= 0:
            return ""
        hours = total // 3600
        minutes = (total % 0xe10) // 60
        secs = total % 60
        if hours > 0:
            return ('%d:%02d:'+'%02d') % (hours, minutes, secs)
        return "%d:%02d" % (minutes, secs)

    def _track_card(self, track, catalog, creators):
        return {
            "vod_id": "track/" + str(track["slug"]),
            "vod_name": self._clean(track.get("title")),
            "vod_pic": self._track_cover(track, catalog, creators),
            ("vod_rem"+"arks"): format_remarks(_BRAND, self._duration_text(track.get("duration"))),
            "style": {"type": "rect", "ratio": 1.33}
        }

    def _album_card(self, album, catalog, creators):
        count = self._to_int(album.get(('t'+'rackCount')), 0)
        meta = ("%d首" % count) if count > 0 else ""
        remarks = format_remarks(_BRAND, meta)
        if meta:
            remarks = "%s · %s" % (_BRAND, meta)
        return {
            "vod_id": "album/" + str(album["slug"]),
            "vod_name": self._clean(album.get("title")),
            "vod_pic": self._absolute(album.get("coverUrl")) or _DEFAULT_COVER,
            ('v'+'od_remarks'): remarks,
            "style": {"type": "rect", "ratio": 1.33}
        }

    def _creator_slugs(self, catalog):
        seen = {}
        slugs = []
        for track in catalog["tracks"]:
            slug = str(track.get("creator") or "")
            if slug and slug not in seen:
                seen[slug] = True
                slugs.append(slug)
        return slugs

    def _creator_group(self, creators, slug):
        creator = creators.get(slug)
        languages = creator.get("language") if creator else None
        if isinstance(languages, list) and "zh" in languages:
            return "zh"
        return "ja"

    def _creator_card(self, slug, catalog, creators):
        count = 0
        cover = self._creator_cover(creators, slug)
        for track in catalog["tracks"]:
            if str(track.get("creator") or "") == slug:
                count += 1
                if not cover and track.get("coverUrl"):
                    cover = self._absolute(track.get("coverUrl"))
        return {
            "vod_id": "creator/" + slug,
            "vod_name": self._creator_name(creators, slug),
            "vod_pic": cover or _DEFAULT_COVER,
            ('vod_rem'+'arks'): "%s · %d首" % (_BRAND, count),
            "style": {"type": "rect", "ratio": 1.0}
        }

    def _page_result(self, cards, pg):
        total = len(cards)
        if total <= 0:
            return {"list": [], "page": pg, ("pag"+"ecount"): 1, "limit": _PAGE_SIZE, "total": 0}
        pagecount = (total + _PAGE_SIZE - 1) // _PAGE_SIZE
        start = (pg - 1) * _PAGE_SIZE
        page_cards = cards[start:start + _PAGE_SIZE]
        return {
            "list": page_cards,
            "page": pg,
            ('pagecoun'+'t'): pagecount,
            "limit": _PAGE_SIZE,
            "total": total
        }

    def homeContent(self, filter):
        classes = []
        for type_id, type_name in _TYPES:
            classes.append({"type_id": type_id, ("type_"+"name"): type_name})
        return {"class": classes}

    def homeVideoContent(self):
        deadline = time.monotonic() + 11.0
        catalog = self._load_catalog(deadline)
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        creators = self._load_creators(deadline)
        cards = []
        for track in catalog["tracks"][:20]:
            cards.append(self._track_card(track, catalog, creators))
        if not cards:
            raise RuntimeError("首页解析失败: 未取得卡片")
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        cat = str(tid or "")
        known = False
        for type_id, type_name in _TYPES:
            if type_id == cat:
                known = True
        if not known:
            raise RuntimeError("未知分类: " + cat)
        deadline = time.monotonic() + 11.0
        catalog = self._load_catalog(deadline)
        creators = self._load_creators(deadline)
        cards = []
        if cat == "latest":
            for track in catalog["tracks"]:
                cards.append(self._track_card(track, catalog, creators))
        elif cat == "albums":
            for album in catalog["albums"]:
                cards.append(self._album_card(album, catalog, creators))
        else:
            for slug in self._creator_slugs(catalog):
                if self._creator_group(creators, slug) == cat:
                    cards.append(self._creator_card(slug, catalog, creators))
        if not catalog["tracks"] and pg <= 1:
            raise RuntimeError("分类解析失败: 目录为空")
        return self._page_result(cards, pg)

    def _match_tokens(self, haystack, tokens):
        text = str(haystack or "").lower()
        for token in tokens:
            if token not in text:
                return False
        return True

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        keyword = self._clean(key).lower()
        if not keyword:
            return {"list": [], "page": pg, ("page"+"count"): 1, "limit": _PAGE_SIZE, "total": 0}
        tokens = keyword.split(" ")
        deadline = time.monotonic() + 11.0
        catalog = self._load_catalog(deadline)
        creators = self._load_creators(deadline)
        cards = []
        seen = {}
        for track in catalog["tracks"]:
            haystack = " ".join([
                str(track.get("title") or ""),
                str(track.get("title_en") or ""),
                str(track.get(("origin"+"alTitle")) or ""),
                str(track.get("slug") or ""),
                str(track.get("creator") or ""),
                self._creator_name(creators, track.get("creator"))
            ])
            if self._match_tokens(haystack, tokens):
                card = self._track_card(track, catalog, creators)
                if card["vod_id"] not in seen:
                    seen[card["vod_id"]] = True
                    cards.append(card)
        for album in catalog["albums"]:
            haystack = " ".join([
                str(album.get("title") or ""),
                str(album.get("title_en") or ""),
                str(album.get("slug") or ""),
                str(album.get("creator") or ""),
                self._creator_name(creators, album.get("creator"))
            ])
            if self._match_tokens(haystack, tokens):
                card = self._album_card(album, catalog, creators)
                if card["vod_id"] not in seen:
                    seen[card["vod_id"]] = True
                    cards.append(card)
        for slug in self._creator_slugs(catalog):
            haystack = slug + " " + self._creator_name(creators, slug)
            if self._match_tokens(haystack, tokens):
                card = self._creator_card(slug, catalog, creators)
                if card["vod_id"] not in seen:
                    seen[card["vod_id"]] = True
                    cards.append(card)
        return self._page_result(cards, pg)

    def _content_text(self, title, category, code, related_names):
        lines = [
            "🦋 蝴蝶影视交流群: @tvshare23",
            "当前主站: " + self.siteUrl,
            "━" * 28,
            "标题: " + title,
            "分类: " + category,
            "片源: " + _LINE_MAIN,
            "编号: " + code
        ]
        names = []
        for name in related_names[:6]:
            clean = self._clean(name)
            if clean:
                names.append(clean)
        if names:
            lines.append("相关推荐: " + "、".join(names))
        return "\n".join(lines)

    def _episodes(self, tracks):
        episodes = []
        for track in tracks:
            episodes.append(self._clean_ep_name(track.get("title")) + "$" + str(track["slug"]))
        return "#".join(episodes)

    def _related_tracks(self, catalog, creator, exclude_slugs):
        related = []
        for track in catalog["tracks"]:
            if str(track.get("creator") or "") != str(creator or ""):
                continue
            if str(track["slug"]) in exclude_slugs:
                continue
            related.append(track)
            if len(related) >= 24:
                break
        return related

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        merged = []
        msgs = []
        deadline = time.monotonic() + 11.0
        for video_id in ids:
            response = self._detail(video_id, deadline)
            if response.get("list"):
                merged.extend(response["list"])
            elif response.get("msg"):
                msgs.append(str(response["msg"]))
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
        if not merged:
            return {"list": [], "msg": msgs[0] if msgs else "详情解析失败"}
        result = {"list": merged}
        if msgs:
            result["msg"] = "；".join(msgs)
        return result

    def _detail(self, video_id, deadline):
        raw = str(video_id or "")
        parts = raw.split("/", 1)
        if len(parts) != 2 or not parts[1]:
            return {"list": [], "msg": "无效的内容 ID"}
        kind = parts[0]
        slug = parts[1]
        catalog = self._load_catalog(deadline)
        creators = self._load_creators(deadline)
        if kind == "track":
            return self._detail_track(slug, catalog, creators)
        if kind == "album":
            return self._detail_album(slug, catalog, creators)
        if kind == "creator":
            return self._detail_creator(slug, catalog, creators)
        return {"list": [], "msg": "无效的内容 ID"}

    def _detail_track(self, slug, catalog, creators):
        track = None
        for item in catalog["tracks"]:
            if str(item["slug"]) == slug:
                track = item
                break
        if track is None:
            return {"list": [], "msg": "未找到该影片"}
        related = self._related_tracks(catalog, track.get("creator"), {slug: True})
        play_from = _LINE_MAIN
        play_url = self._episodes([track])
        if related:
            play_from = _LINE_MAIN + "$$$" + _LINE_RELATED
            play_url = play_url + "$$$" + self._episodes(related)
        category = self._creator_name(creators, track.get("creator"))
        if track.get(("albumS"+"lug")):
            album = self._album_by_slug(catalog, track.get(("al"+"bumSlug")))
            if album:
                category = category + " · " + self._clean(album.get("title"))
        cover = self._track_cover(track, catalog, creators)
        vod = {
            "vod_id": "track/" + slug,
            "vod_name": self._clean(track.get("title")),
            "vod_pic": cover,
            "vod_bg": cover,
            ("vod_b"+"ackground"): cover,
            ("vod_"+"banner"): cover,
            ('v'+'od_remarks'): format_remarks(_BRAND, self._duration_text(track.get("duration"))),
            "vod_year": str(track.get(("publis"+"hedAt")) or "")[:4],
            "vod_area": "",
            ("vod_"+"actor"): self.brandActor,
            ('vo'+'d_director'): self.brandDirector,
            ('vod_cont'+'ent'): self._content_text(
                self._clean(track.get("title")),
                category,
                slug,
                [item.get("title") for item in related]
            ),
            ("vod_pla"+"y_from"): play_from,
            ('v'+'od_play_url'): play_url,
            "style": {"type": "rect", "ratio": 1.33}
        }
        return {"list": [vod]}

    def _detail_album(self, slug, catalog, creators):
        album = self._album_by_slug(catalog, slug)
        if album is None:
            return {"list": [], "msg": "未找到该影片"}
        tracks = []
        for track in catalog["tracks"]:
            if str(track.get(('a'+'lbumSlug')) or "") == slug:
                tracks.append(track)
        tracks.sort(key=lambda item: self._to_int(item.get("trackNo"), 0))
        if not tracks:
            return {"list": [], "msg": "未找到该影片"}
        exclude = {}
        for track in tracks:
            exclude[str(track["slug"])] = True
        related = self._related_tracks(catalog, album.get("creator"), exclude)
        play_from = _LINE_MAIN
        play_url = self._episodes(tracks)
        if related:
            play_from = _LINE_MAIN + "$$$" + _LINE_RELATED
            play_url = play_url + "$$$" + self._episodes(related)
        count = self._to_int(album.get(('trackCo'+'unt')), 0) or len(tracks)
        cover = self._absolute(album.get("coverUrl")) or _DEFAULT_COVER
        vod = {
            "vod_id": "album/" + slug,
            "vod_name": self._clean(album.get("title")),
            "vod_pic": cover,
            "vod_bg": cover,
            ("vod"+"_background"): cover,
            ('vod_bann'+'er'): cover,
            ("vod_r"+"emarks"): "%s · %d首" % (_BRAND, count),
            "vod_year": str(album.get(("publ"+"ishedAt")) or "")[:4],
            "vod_area": "",
            ("vod_ac"+"tor"): self.brandActor,
            ("vod_di"+"rector"): self.brandDirector,
            ("vo"+"d_content"): self._content_text(
                self._clean(album.get("title")),
                self._creator_name(creators, album.get("creator")),
                slug,
                [item.get("title") for item in related]
            ),
            ("vod_p"+"lay_from"): play_from,
            ("vod_"+"play_url"): play_url,
            "style": {"type": "rect", "ratio": 1.33}
        }
        return {"list": [vod]}

    def _detail_creator(self, slug, catalog, creators):
        tracks = []
        for track in catalog["tracks"]:
            if str(track.get("creator") or "") == slug:
                tracks.append(track)
        if not tracks:
            return {"list": [], "msg": "未找到该影片"}
        cover = self._creator_cover(creators, slug)
        if not cover:
            cover = self._track_cover(tracks[0], catalog, creators)
        vod = {
            "vod_id": "creator/" + slug,
            "vod_name": self._creator_name(creators, slug),
            "vod_pic": cover or _DEFAULT_COVER,
            "vod_bg": cover or _DEFAULT_COVER,
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
            ('v'+'od_background'): cover or _DEFAULT_COVER,
            ("vod_ba"+"nner"): cover or _DEFAULT_COVER,
            ("vod_"+"remarks"): "%s · %d首" % (_BRAND, len(tracks)),
            "vod_year": "",
            "vod_area": "",
            ('vo'+'d_actor'): self.brandActor,
            ('vod_dire'+'ctor'): self.brandDirector,
            ("vod_con"+"tent"): self._content_text(
                self._creator_name(creators, slug),
                "创作者",
                slug,
                [item.get("title") for item in tracks[1:]]
            ),
            ('v'+'od_play_from'): _LINE_MAIN,
            ('v'+'od_play_url'): self._episodes(tracks),
            "style": {"type": "rect", "ratio": 1.0}
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        slug = str(id or "").strip()
        if not slug or "/" in slug or "$" in slug or "#" in slug:
            return {"parse": 0, "msg": "无效的播放标识"}
        deadline = time.monotonic() + 11.0
        try:
            catalog = self._load_catalog(deadline)
        except Exception as err:
            return {"parse": 0, "msg": "取链失败: " + str(err)}
        track = None
        for item in catalog["tracks"]:
            if str(item["slug"]) == slug:
                track = item
                break
        if track is None:
            return {"parse": 0, "msg": "未找到该影片"}
        url = self._absolute(track.get("audioUrl"))
        if not url.startswith("http"):
            return {"parse": 0, "msg": "音频地址获取失败，站方可能已改版"}
        fmt = str(track.get("format") or "").lower()
        ext = ".m4a" if fmt == "m4a" else ".mp3"
        separator = "&" if "?" in url else "?"
        url = url + separator + "format=" + ext
        headers = {
            ('User-Ag'+'ent'): self._ua,
            "Referer": self.siteUrl + "/audio/",
            "Origin": self.siteUrl
        }
        return {"parse": 0, "url": url, "header": headers}

# --- System Signature ---
#‍​​‌‌​​​‌​​‌‌​‌‌‌​​‌‌‌​​​​​‌‌​‌‌​​​‌‌​‌​‌​​‌‌​‌​‌​​‌‌‌​​‌​​‌‌‌​​‌​​‌‌​‌‌​​​‌‌​​​‌‍
