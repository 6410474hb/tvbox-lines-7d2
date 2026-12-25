# coding=utf-8
"""
洛雪音乐服务器的 ys Type 3 单文件爬虫。
[play-fix-1222] 默认音质母带，线路顺序：母带 / 无损 / 高品 / 标准 / 下载；取流全档回落+地址探活+音源未就绪重试。
"""

import base64
import hashlib
import json
import os
import random
import re
import time
import html
import concurrent.futures
from copy import deepcopy
from urllib.parse import quote, urlparse

import requests
from requests import Session
from requests.exceptions import RequestException

from base.spider import Spider as BaseSpider


# ========== 自定义图标配置 ==========
ICON_REFRESH = "https://img.icons8.com/color/512/refresh.png"
ICON_SEARCH = "https://img.icons8.com/color/512/search--v1.png"
ICON_HOT_TITLE = "https://img.icons8.com/color/512/fire-element.png"
ICON_LOCAL_STATS = "https://img.icons8.com/color/512/folder-invoices.png"

SOURCE_NAMES = {
    "kw": "酷我音乐",
    "kg": "酷狗音乐",
    "tx": "QQ音乐",
    "wy": "网易云音乐",
    "mg": "咪咕音乐",
}

QUALITY_NAMES = {
    "master": "母带音质",
    "flac": "无损音质",
    "flac24bit": "Hi-Res",
    "320k": "高品音质",
    "128k": "标准音质",
}

# 线路固定排序：母带最前保证默认打开母带；Hi-Res 若在配置里，
# 排母带之后、无损之前，然后高品、标准。用户在设置页改了
# 默认音质时，详情构建会把其选择提到最前并默认选中。
QUALITY_ORDER = ["master", "flac24bit", "flac", "320k", "128k"]

SORT_IDS = {
    "kw": {"hot": "hot", "new": "new"},
    "kg": {"hot": "6", "new": "7", "recommend": "5"},
    "tx": {"hot": "5", "new": "2"},
    "wy": {"hot": "hot", "new": "hot"},
    "mg": {"hot": "15127315", "new": "15127315"},
}

DEFAULT_SOURCE_FOLDER = "/storage/emulated/0/VodPlus/lxmusic/"

_LX_LINE_TIME = re.compile(r'\[(\d+):(\d{2})(?:[.:](\d{1,3}))?\]')
_LX_WORD_TIME = re.compile(r'<(-?\d+),(-?\d+)(?:,-?\d+)?>')


def _lx_lyric_stamp(milliseconds):
    milliseconds = max(0, int(milliseconds))
    return '%02d:%02d.%03d' % (milliseconds // 60000, milliseconds // 1000 % 60, milliseconds % 1000)


def _lx_line_lyric(text):
    output = []
    for line in str(text or '').splitlines():
        first = _LX_LINE_TIME.match(line)
        if not first:
            output.append(line)
            continue
        end = first.end()
        while True:
            another = _LX_LINE_TIME.match(line, end)
            if not another:
                break
            end = another.end()
        if _LX_LINE_TIME.search(line[end:]):
            end = first.end()
        prefix, body = line[:end], line[end:]
        body = _LX_LINE_TIME.sub('', body)
        body = re.sub(r'<\d+:\d{2}(?:[.:]\d{1,3})?>', '', body)
        body = _LX_WORD_TIME.sub('', body)
        output.append(prefix + body)
    return '\n'.join(output)


def _lx_word_lyric(lx_text, original=''):
    offset_match = re.search(r'^\[offset:\s*([+-]?\d+)\s*\]', lx_text, re.M | re.I)
    offset = int(offset_match.group(1)) if offset_match else 0
    rendered, starts, has_words = [], set(), False
    for line in lx_text.replace('\r', '').split('\n'):
        stamp = _LX_LINE_TIME.match(line)
        if not stamp:
            continue
        start = int(stamp.group(1)) * 60000 + int(stamp.group(2)) * 1000 + int((stamp.group(3) or '').ljust(3, '0')) + offset
        if start < 0:
            continue
        body = line[stamp.end():]
        tags = list(_LX_WORD_TIME.finditer(body))
        if not tags:
            continue
        has_words = True
        result, last_end = '[' + _lx_lyric_stamp(start) + ']', start
        result += body[:tags[0].start()]
        for i, tag in enumerate(tags):
            word_start = max(start, start + int(tag.group(1)))
            word_end = word_start + max(0, int(tag.group(2)))
            if word_start != last_end:
                result += '[' + _lx_lyric_stamp(word_start) + ']'
            result += body[tag.end():tags[i + 1].start() if i + 1 < len(tags) else len(body)]
            result += '[' + _lx_lyric_stamp(word_end) + ']'
            last_end = word_end
        rendered.append((start, result))
        starts.add(start)
    if not has_words:
        return ''
    metadata = []
    original_offset_match = re.search(r'^\[offset:\s*([+-]?\d+)\s*\]', original, re.M | re.I)
    original_offset = int(original_offset_match.group(1)) if original_offset_match else 0
    for line in _lx_line_lyric(original).splitlines():
        stamps = list(_LX_LINE_TIME.finditer(line))
        if not stamps:
            if line and not re.match(r'^\[offset:', line, re.I):
                metadata.append(line)
            continue
        text = line[stamps[-1].end():]
        for stamp in stamps:
            start = int(stamp.group(1)) * 60000 + int(stamp.group(2)) * 1000 + int((stamp.group(3) or '').ljust(3, '0')) + original_offset
            if start >= 0 and start not in starts:
                rendered.append((start, '[' + _lx_lyric_stamp(start) + ']' + text))
    return '\n'.join(metadata + [text for _, text in sorted(rendered, key=lambda entry: entry[0])])


def _lx_normalize_lyric_payload(value):
    if isinstance(value, dict) and isinstance(value.get('data'), (dict, str)):
        value = value['data']
    if not isinstance(value, dict):
        return value
    result = dict(value)

    def text(raw):
        if isinstance(raw, dict):
            raw = raw.get('lyric') or raw.get('content') or ''
        return raw if isinstance(raw, str) else ''

    for key in ('lyric', 'lrc', 'rawLrc', 'lxlyric', 'klyric', 'tlyric', 'tLyric'):
        if key in result:
            result[key] = text(result[key])
    if not result.get('lyric'):
        result['lyric'] = result.get('lrc') or result.get('rawLrc') or ''
    if result.get('lxlyric') or result.get('klyric'):
        return result
    for key in ('yrc', 'qrc'):
        raw = text(value.get(key))
        if not raw or len(raw) > 1024 * 1024:
            continue
        if 'LyricContent=' in raw:
            match = re.search(r'LyricContent=(["\'])(.*?)\1', raw, re.S)
            raw = html.unescape(match.group(2)) if match else ''
        output = []
        for line in raw.replace('\r', '').splitlines():
            line = line.strip()
            row = re.match(r'^\[(\d+),(\d+)\](.*)', line)
            if not row:
                if line.startswith('[offset:'):
                    output.append(line)
                continue
            start, body = int(row.group(1)), row.group(3)
            pattern = r'\((\d+),(\d+),\d+\)' if key == 'yrc' else r'\((\d+),(\d+)\)'
            tags = list(re.finditer(pattern, body))
            if not tags:
                continue
            parts = []
            for index, tag in enumerate(tags):
                word = (body[tag.end():tags[index + 1].start() if index + 1 < len(tags) else len(body)]
                        if key == 'yrc' else body[tags[index - 1].end() if index else 0:tag.start()])
                parts.append('<%s,%s>%s' % (max(0, int(tag.group(1)) - start), tag.group(2), word))
            output.append('[' + _lx_lyric_stamp(start) + ']' + ''.join(parts))
        converted = '\n'.join(output)
        if _LX_WORD_TIME.search(converted):
            result['lxlyric'] = converted
            if not result['lyric']:
                result['lyric'] = _lx_line_lyric(converted)
            break
    return result


DEFAULT_CONFIG = {
    "base_url": "http://127.0.0.1:9527",
    "username": "admin",
    "password": "password",
    "api_token": "",
    "admin_password": "123456",
    "source": "kw",
    "playlist_source": "wy",
    "album_source": "wy",
    "sources": ["kw", "kg", "tx", "wy", "mg"],
    "quality": "master",
    "qualities": ["master", "flac", "320k", "128k"],
    # 新版默认无损的一次性迁移标记：旧版保存的配置没有此键，
    # init 时据此把旧默认 320k 迁到 flac；迁移后及之后手动保存的
    # 配置都带此键，不再重复迁移，用户在设置页改的默认音质正常生效。
    "quality_default_v2": True,
    # 母带档位一次性迁移标记：旧保存配置的 qualities 里没有 master，
    # init 时据此把母带加入线路；之后不再重复处理。
    "quality_master_v3": True,
    # 母带放最前/默认母带一次性迁移标记：旧保存配置没有此键，
    # init 时据此把默认音质迁到 master 并重排线路；迁移后及之后
    # 手动保存的配置都带此键，用户改回无损等选择正常保持。
    "quality_master_first_v4": True,
    "timeout": 12,
    "max_pages": 100,
    "max_songs": 5000,
    "home_ttl": 180,
    "download_folder": "",
    "download_quality": "320k",
    "download_type": "all",
    "auto_download": "否",
    "word_lyrics": True,
    "lyric_translation": False,
    "recommend_count": 24,
    "custom_categories": [],
    "source_folder": DEFAULT_SOURCE_FOLDER,
    "conflict_mode": "skip",
    "block_domains": "",
    "block_names": "",
}


class LxClientError(Exception):
    pass


class LxHttpClient:
    def __init__(self, config):
        self.config = config
        self.base_url = str(config.get("base_url") or DEFAULT_CONFIG["base_url"]).rstrip("/")
        self.timeout = self._positive_int(config.get("timeout"), 12, 3, 60)
        self.session = Session()
        self.session.headers.update({
            "User-Agent": "ys-LxClient/1.0",
            "Accept": "application/json, text/plain, */*",
        })
        self.token = str(config.get("api_token") or "")

    @staticmethod
    def _positive_int(value, fallback, minimum, maximum):
        try:
            return min(max(int(value), minimum), maximum)
        except (TypeError, ValueError):
            return fallback

    @property
    def username(self):
        return str(self.config.get("username") or "").strip()

    def _url(self, path):
        return self.base_url + "/" + str(path or "").lstrip("/")

    def _login(self, force=False):
        if self.token and not force:
            return self.token
        username = self.username
        password = str(self.config.get("password") or "")
        if not username or not password:
            raise LxClientError("收藏和私有音源需要配置 lxserver 用户名与密码")
        result = self._request(
            "POST", "/api/user/login",
            json_body={"username": username, "password": password}, use_auth=False,
        )
        if not isinstance(result, dict) or not result.get("success") or not result.get("token"):
            raise LxClientError("lxserver 用户登录失败")
        self.token = str(result["token"])
        return self.token

    def _headers(self, use_auth=False, use_admin=False):
        headers = {}
        if use_auth:
            headers["X-User-Token"] = self._login()
            headers["X-User-Name"] = self.username
        if use_admin:
            headers["X-Frontend-Auth"] = str(self.config.get("admin_password") or "")
        return headers

    def _request(self, method, path, params=None, json_body=None, use_auth=False, use_admin=False, retry_auth=True):
        try:
            response = self.session.request(
                method, self._url(path), params=params, json=json_body,
                headers=self._headers(use_auth, use_admin), timeout=self.timeout,
            )
        except RequestException as error:
            raise LxClientError("无法连接 lxserver: %s" % error)

        if response.status_code == 401 and use_auth and retry_auth:
            self.token = ""
            self._login(force=True)
            return self._request(method, path, params=params, json_body=json_body,
                                 use_auth=use_auth, use_admin=use_admin, retry_auth=False)

        if response.status_code >= 400:
            message = response.text.strip()
            try:
                data = response.json()
                message = data.get("error") or data.get("message") or message
            except (ValueError, AttributeError):
                pass
            raise LxClientError("lxserver 返回 %s: %s" % (response.status_code, message or "请求失败"))

        if not response.content:
            return None
        try:
            return response.json()
        except ValueError:
            return response.text

    def ping(self):
        return self._request("GET", "/api/music/config")

    def search(self, source, keyword, search_type="song", page=1, limit=20):
        data = self._request("GET", "/api/music/search", params={
            "source": source, "type": search_type, "name": keyword, "page": page, "limit": limit,
        })
        if isinstance(data, list): return data
        if isinstance(data, dict):
            for key in ("list", "data", "result"):
                if isinstance(data.get(key), list): return data[key]
        return []

    def hot_search(self, source):
        return self._request("GET", "/api/music/hotSearch", params={"source": source})

    def leaderboard_boards(self, source):
        return self._request("GET", "/api/music/leaderboard/boards", params={"source": source})

    def leaderboard_list(self, source, board_id, page=1):
        return self._request("GET", "/api/music/leaderboard/list", params={
            "source": source, "bangid": board_id, "page": page,
        })

    def playlist_list(self, source, sort_id="hot", tag_id="", page=1):
        return self._request("GET", "/api/music/songList/list", params={
            "source": source, "sortId": sort_id, "tagId": tag_id, "page": page,
        })

    def playlist_detail(self, source, playlist_id, page=1):
        return self._request("GET", "/api/music/songList/detail", params={
            "source": source, "id": playlist_id, "page": page,
        })

    def playlist_search(self, source, keyword, page=1):
        return self._request("GET", "/api/music/songList/search", params={
            "source": source, "text": keyword, "page": page,
        })

    def artist_detail(self, source, artist_id):
        return self._request("GET", "/api/music/artistDetail", params={"source": source, "id": artist_id})

    def artist_songs(self, source, artist_id, order="hot"):
        return self._request("GET", "/api/music/artistSongs", params={
            "source": source, "id": artist_id, "order": order,
        }) or []

    def artist_albums(self, source, artist_id, page=1):
        return self._request("GET", "/api/music/artistAlbums", params={
            "source": source, "id": artist_id, "page": page,
        })

    def album_songs(self, source, album_id):
        return self._request("GET", "/api/music/albumSongs", params={"source": source, "id": album_id})

    def music_url(self, song, quality):
        username = self.username
        use_auth = bool(username and username not in ("default", "open", "_open"))
        return self._request("POST", "/api/music/url", json_body={
            "songInfo": song, "quality": quality, "enableAutoSwitchApiSource": True,
        }, use_auth=use_auth)

    def lyric(self, song):
        song = dict(song)
        if song.get('source') == 'kg' and not song.get('hash'):
            mappings = song.get('_types') if isinstance(song.get('_types'), dict) else {}
            choices = list(mappings.values()) + (song.get('types') if isinstance(song.get('types'), list) else [])
            song['hash'] = next((x['hash'] for x in choices if isinstance(x, dict) and x.get('hash')), '')
            if not song['hash'] and re.fullmatch(r'[a-fA-F0-9]{32}', str(song.get('songmid') or '')):
                song['hash'] = song['songmid']
        params = {
            "source": song.get("source") or "", "songmid": song.get("songmid") or song.get("songId") or "",
            "songId": song.get("songId") or "", "name": song.get("name") or "", "singer": song.get("singer") or "",
            "hash": song.get("hash") or "", "interval": song.get("interval") or "", "copyrightId": song.get("copyrightId") or "",
            "albumId": song.get("albumId") or "", "lrcUrl": song.get("lrcUrl") or "", "mrcUrl": song.get("mrcUrl") or "",
            "trcUrl": song.get("trcUrl") or "",
        }
        if song.get('source') == 'wy' and self.config.get('word_lyrics', True):
            params['preferWord'] = '1'
        return self._request("GET", "/api/music/lyric", params=params, use_auth=bool(self.username))

    def user_data(self):
        data = self._request("GET", "/api/user/list", use_auth=True)
        return data if isinstance(data, dict) else {}

    def favorite_artists(self):
        data = self._request("GET", "/api/user/library/artists", use_auth=True)
        return data if isinstance(data, list) else []

    def favorite_albums(self):
        data = self._request("GET", "/api/user/library/albums", use_auth=True)
        return data if isinstance(data, list) else []

    def source_list(self):
        data = self._request("GET", "/api/custom-source/list", params={"username": self.username or "default"},
                             use_auth=bool(self.username), use_admin=True)
        return data if isinstance(data, list) else []

    def source_validate(self, content, allow_unsafe=False):
        return self._request("POST", "/api/custom-source/validate", json_body={
            "script": content, "username": self.username or "default", "allowUnsafeVM": bool(allow_unsafe),
        }, use_auth=bool(self.username), use_admin=True)

    def source_upload(self, filename, content, allow_unsafe=False):
        return self._request("POST", "/api/custom-source/upload", json_body={
            "filename": filename, "content": content, "username": self.username or "default",
            "allowUnsafeVM": bool(allow_unsafe),
        }, use_auth=bool(self.username), use_admin=True)

    def source_toggle(self, source_id, owner, enabled, allow_unsafe=False):
        username = "default" if owner == "open" else owner
        return self._request("POST", "/api/custom-source/toggle", json_body={
            "id": source_id, "username": username, "enabled": bool(enabled), "allowUnsafeVM": bool(allow_unsafe),
        }, use_auth=bool(self.username), use_admin=True)

    def source_delete(self, source_id, owner):
        username = "default" if owner == "open" else owner
        return self._request("POST", "/api/custom-source/delete", json_body={
            "id": source_id, "username": username
        }, use_auth=bool(self.username), use_admin=True)

    def source_reorder(self, source_ids):
        return self._request("POST", "/api/custom-source/reorder", json_body={
            "username": self.username or "default", "sourceIds": source_ids
        }, use_auth=bool(self.username), use_admin=True)

    def fetch_text(self, url):
        url = str(url or "").strip()
        if not url or not url.lower().startswith(("http://", "https://")):
            raise LxClientError("只支持 http/https URL：%s" % url)
        try:
            response = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            if response.status_code >= 400:
                raise LxClientError("下载返回 %s: %s" % (response.status_code, response.text[:200]))
            return response.text
        except RequestException as error:
            raise LxClientError("下载失败: %s" % error)


class LxMapper:
    ID_PREFIX = "lxclient"

    @classmethod
    def pack(cls, kind, payload=None):
        raw = json.dumps(payload or {}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        body = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        return "%s:%s:%s" % (cls.ID_PREFIX, kind, body)

    @classmethod
    def unpack(cls, value):
        text = str(value or "")
        parts = text.split(":", 2)
        if len(parts) != 3 or parts[0] != cls.ID_PREFIX: return None
        try:
            body = parts[2] + "=" * (-len(parts[2]) % 4)
            data = json.loads(base64.urlsafe_b64decode(body.encode("ascii")).decode("utf-8"))
            return {"kind": parts[1], "data": data if isinstance(data, dict) else {}}
        except (ValueError, TypeError, UnicodeError): return None

    @staticmethod
    def text(value, fallback=""):
        if value is None or value == "": return fallback
        if isinstance(value, list):
            names = [LxMapper.text(item) for item in value]
            return "、".join(item for item in names if item) or fallback
        if isinstance(value, dict):
            for key in ("name", "title", "nickname", "singerName", "artistName", "author"):
                if value.get(key) not in (None, ""): return LxMapper.text(value.get(key), fallback)
            return fallback
        return str(value)

    @staticmethod
    def first(item, keys, fallback=None):
        for key in keys:
            target = item
            for part in key.split("."):
                if not isinstance(target, dict):
                    target = None
                    break
                target = target.get(part)
            if target not in (None, ""): return target
        return fallback

    @classmethod
    def song(cls, raw, fallback_source="", config=None):
        item = dict(raw or {})
        meta = item.get("meta")
        if isinstance(meta, dict):
            for key, value in meta.items():
                if item.get(key) in (None, ""): item[key] = value
        source = cls.text(cls.first(item, ["source"], fallback_source))
        songmid = cls.text(cls.first(item, ["songmid", "songId", "id", "copyrightId", "hash"]))
        name = cls.text(cls.first(item, ["name", "songName", "title"]), "未知歌曲")

        # ==== 新增：歌曲名字过滤机制 ====
        if config:
            block_names = config.get("block_names", "")
            if block_names:
                block_list = [x.strip().lower() for x in block_names.replace("，", ",").split(",") if x.strip()]
                for kw in block_list:
                    if kw in name.lower():
                        return None  # 命中黑名单，直接拦截
        # ==============================

        result = {
            "source": source, "songmid": songmid, "songId": cls.first(item, ["songId", "id"]),
            "name": name,
            "singer": cls.text(cls.first(item, ["singer", "artist", "author"]), "未知歌手"),
            "albumName": cls.text(cls.first(item, ["albumName", "album.name", "album"])),
            "albumId": cls.first(item, ["albumId", "album.id"]), "albumMid": cls.first(item, ["albumMid", "album.mid"]),
            "interval": cls.text(cls.first(item, ["interval", "duration"])),
            "img": cls.text(cls.first(item, ["img", "pic", "picUrl", "cover", "coverUrl"])),
            "hash": cls.first(item, ["hash"]), "strMediaMid": cls.first(item, ["strMediaMid"]),
            "copyrightId": cls.first(item, ["copyrightId"]), "lrcUrl": cls.first(item, ["lrcUrl"]),
            "mrcUrl": cls.first(item, ["mrcUrl"]), "trcUrl": cls.first(item, ["trcUrl"]),
            "types": item.get("types") if isinstance(item.get("types"), list) else [],
            "_types": item.get("_types") if isinstance(item.get("_types"), dict) else {},
            "typeUrl": item.get("typeUrl") if isinstance(item.get("typeUrl"), dict) else {},
            "_context": item.get("_context") if isinstance(item.get("_context"), dict) else None,
        }
        if isinstance(meta, dict): result["meta"] = meta
        return result

    @classmethod
    def song_vod(cls, raw, fallback_source="", config=None):
        song = cls.song(raw, fallback_source, config)
        if not song: return None
        remarks = " · ".join(item for item in (song["singer"], song["albumName"], song["interval"]) if item)
        return {
            "vod_id": cls.pack("song", song), "vod_name": song["name"], "vod_pic": song["img"],
            "vod_remarks": remarks, "vod_actor": song["singer"], "vod_content": remarks,
            "vod_player": "music", "style": {"type": "rect", "ratio": 1.0},
        }

    @classmethod
    def playlist_vod(cls, raw, fallback_source=""):
        item = dict(raw or {})
        source = cls.text(item.get("source"), fallback_source)
        name = cls.text(cls.first(item, ["name", "title"]), "未命名歌单")
        pic = cls.text(cls.first(item, ["img", "pic", "picUrl", "cover", "coverUrl"]))
        author = cls.text(cls.first(item, ["author", "creator", "creator.nickname", "username", "userName"]))
        total = cls.first(item, ["total", "songCount", "trackCount", "count"], "")
        desc = cls.text(cls.first(item, ["desc", "description", "intro"]))
        payload = {"source": source, "id": cls.first(item, ["id", "sourceId", "playListId"]), "name": name, "pic": pic, "author": author, "desc": desc}
        return {
            "vod_id": cls.pack("playlist", payload), "vod_name": name, "vod_pic": pic,
            "vod_remarks": " · ".join(item for item in (author, ("%s 首" % total) if total else "") if item),
            "vod_actor": author, "vod_content": desc, "vod_player": "music", "style": {"type": "rect", "ratio": 1.0},
        }

    @classmethod
    def board_vod(cls, raw, fallback_source=""):
        item = dict(raw or {})
        source = cls.text(item.get("source"), fallback_source)
        board_id = cls.first(item, ["bangid", "id", "sourceId"])
        if isinstance(board_id, str) and board_id.startswith(source + "__"):
            board_id = board_id[len(source) + 2:]
        name = cls.text(cls.first(item, ["name", "title"]), "未命名榜单")
        pic = cls.text(cls.first(item, ["img", "pic", "picUrl", "cover", "coverUrl", "imgurl", "pic_url", "cover_url", "image", "imageUrl", "img_url"]))
        if pic:
            pic = str(pic).replace("http://", "https://").replace("{size}", "400")
            if pic.startswith("//"): pic = "https:" + pic
        return {
            "vod_id": cls.pack("chart", {"source": source, "id": board_id, "name": name, "pic": pic}),
            "vod_name": name, "vod_pic": pic, "vod_remarks": SOURCE_NAMES.get(source, source),
            "vod_tag": "folder", "cate": {"land": 1, "ratio": 1.0}, "style": {"type": "rect", "ratio": 1.0},
        }

    @classmethod
    def album_vod(cls, raw, fallback_source=""):
        item = dict(raw or {})
        source = cls.text(item.get("source"), fallback_source)
        album_id = cls.first(item, ["id", "mid", "albumId"])
        if source == "tx" and isinstance(album_id, str) and album_id.startswith("alb_tx_"): album_id = album_id[7:]
        name = cls.text(cls.first(item, ["name", "title", "album", "info.name"]), "未命名专辑")
        pic = cls.text(cls.first(item, ["img", "picUrl", "coverArt", "cover", "info.img"]))
        singer = cls.text(cls.first(item, ["singer", "artistName", "artist", "info.author"]))
        publish_time = cls.first(item, ["publishTime", "created", "info.publishTime"], "")
        year = ""
        try:
            if str(publish_time).isdigit() and len(str(publish_time)) >= 10:
                stamp = int(publish_time)
                if len(str(publish_time)) == 10: stamp *= 1000
                year = time.strftime("%Y", time.localtime(stamp / 1000))
            elif publish_time: year = str(publish_time)[:4]
        except (ValueError, OSError, OverflowError): year = ""
        return {
            "vod_id": cls.pack("album", {"source": source, "id": album_id, "name": name, "pic": pic, "singer": singer}),
            "vod_name": name, "vod_pic": pic, "vod_remarks": " · ".join(item for item in (singer, year) if item),
            "vod_actor": singer, "vod_year": year, "vod_player": "music", "style": {"type": "rect", "ratio": 1.0},
        }

    @classmethod
    def artist_vod(cls, raw, fallback_source=""):
        item = dict(raw or {})
        source = cls.text(item.get("source"), fallback_source)
        artist_id = cls.first(item, ["id", "mid", "artistId"])
        name = cls.text(cls.first(item, ["name", "artistName"]), "未知歌手")
        pic = cls.text(cls.first(item, ["picUrl", "img", "avatar", "pic"]))
        album_size = cls.first(item, ["albumSize", "albumNum"], "")
        remarks = ("%s 张专辑" % album_size) if album_size else SOURCE_NAMES.get(source, source)
        return cls.folder_vod("artist", {"source": source, "id": artist_id, "name": name, "pic": pic}, name, pic, remarks, circle=True)

    @classmethod
    def artist_from_song(cls, raw):
        song = cls.song(raw)
        return cls.folder_vod("artist_query", {"name": song["singer"], "source": "wy", "pic": song["img"]}, song["singer"], song["img"], "查看歌曲与专辑", circle=True)

    @classmethod
    def folder_vod(cls, kind, payload, name, pic="", remarks="", circle=False):
        return {
            "vod_id": cls.pack(kind, payload), "vod_name": name, "vod_pic": pic, "vod_remarks": remarks,
            "vod_tag": "folder", "cate": {"land": 0 if circle else 1, "circle": 1 if circle else 0, "ratio": 1.0 if circle else 1.78},
        }

    @classmethod
    def action_vod(cls, name, config, remarks="", pic=""):
        return {
            "vod_id": json.dumps(config, ensure_ascii=False, separators=(",", ":")),
            "vod_name": name, "vod_pic": pic, "vod_remarks": remarks, "vod_tag": "action",
        }

    @staticmethod
    def clean_episode_name(value):
        return " ".join(str(value or "未知歌曲").replace("#", " ").replace("$", " ").split())

    @classmethod
    def music_detail(cls, entity, raw_songs, config, start_index=None, max_seq=None):
        songs = []
        seen = set()
        for raw in raw_songs or []:
            song = cls.song(raw, entity.get("source", ""), config) # 传入 config 过滤
            if not song: continue
            key = "%s:%s" % (song.get("source"), song.get("songmid"))
            if not song.get("source") or not song.get("songmid") or key in seen:
                continue
            seen.add(key)
            songs.append(song)

        if start_index is not None:
            try:
                start_index = max(int(start_index), 0)
            except (TypeError, ValueError):
                start_index = 0
            if start_index < len(songs):
                songs = songs[start_index:]

        if max_seq:
            songs = songs[:int(max_seq)]

        qualities = config.get("qualities") if isinstance(config.get("qualities"), list) else []
        qualities = [item for item in qualities if item in QUALITY_NAMES]
        # 先按固定顺序排（母带 / Hi-Res / 无损 / 高品 / 标准），再把默认音质
        # 提到最前：默认母带时即 母带 / 无损 / 高品 / 标准；
        # 用户改了默认音质则其选择在最前并默认选中。
        qualities = [item for item in QUALITY_ORDER if item in qualities]
        preferred = str(config.get("quality") or "master")
        if preferred in QUALITY_NAMES:
            qualities = [preferred] + [item for item in qualities if item != preferred]
        if not qualities:
            qualities = [preferred if preferred in QUALITY_NAMES else "master"]

        play_from, play_url = [], []
        for quality in qualities:
            episodes = []
            for song in songs:
                token = cls.pack("play", {"quality": quality, "song": song})
                episodes.append("%s$%s" % (cls.clean_episode_name(song["name"]), token))
            if episodes:
                play_from.append(QUALITY_NAMES.get(quality, quality))
                play_url.append("#".join(episodes))

        # 下载线路恢复为原来的 play 方式，点击后走 _download_song
        if songs:
            download_episodes = []
            for song in songs:
                token = cls.pack("play", {"quality": "download", "song": song})
                download_episodes.append("%s$%s" % (cls.clean_episode_name(song["name"]), token))
            if download_episodes:
                play_from.append("📥 下载")
                play_url.append("#".join(download_episodes))

        return {
            "vod_id": entity.get("id", ""),
            "vod_name": entity.get("name") or (songs[0]["name"] if songs else "洛雪音乐"),
            "vod_pic": entity.get("pic") or (songs[0]["img"] if songs else ""),
            "vod_remarks": entity.get("remarks") or ("%s 首歌曲" % len(songs)),
            "vod_actor": entity.get("singer") or (songs[0]["singer"] if songs else ""),
            "vod_content": entity.get("content") or entity.get("remarks") or "",
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
            "vod_player": "music",
        }


class NativeBoardLoader:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
        })

    def get_boards(self, source="tx"):
        try:
            if source in ("tx", "qq"):
                return self._qq_boards()
            if source in ("wy", "netease"):
                return self._netease_boards()
            if source in ("kw", "kuwo"):
                return self._kuwo_boards()
            if source in ("kg", "kugou"):
                return self._kugou_boards()
        except Exception:
            pass
        return []

    def _qq_boards(self):
        body = {"comm": {"ct": 24, "cv": 0}, "req_0": {"module": "musicToplist.ToplistInfoServer", "method": "GetAll", "param": {}}}
        url = "https://u.y.qq.com/cgi-bin/musicu.fcg"
        params = {"data": json.dumps(body, separators=(",", ":")), "format": "json", "platform": "yqq.json", "needNewCode": 0}
        try:
            data = self.session.get(url, params=params, timeout=10).json()
        except:
            return []
        groups = ((data or {}).get("req_0") or {}).get("data", {}).get("group", []) or []
        out = []
        for g in groups:
            for t in g.get("toplist", []) or []:
                pic = t.get("headPicUrl") or t.get("frontPicUrl") or t.get("picUrl") or ""
                out.append({
                    "id": str(t.get("topId")),
                    "name": t.get("title", ""),
                    "pic": str(pic).replace("http://", "https://").replace("{size}", "400"),
                })
        return out

    def _netease_boards(self):
        url = "https://music.163.com/api/toplist"
        try:
            data = self.session.get(url, headers={"Referer": "https://music.163.com/"}, timeout=10).json()
        except:
            return []
        lst = (data or {}).get("list") or []
        return [{"id": str(t.get("id")), "name": t.get("name", ""), "pic": str(t.get("coverImgUrl") or "").replace("http://", "https://")} for t in lst if t.get("id")]

    def _kuwo_boards(self):
        url = "https://wapi.kuwo.cn/api/pc/bang/list"
        try:
            data = self.session.get(url, params={"pn": 1, "rn": 100, "httpsStatus": 1}, headers={"Referer": "https://www.kuwo.cn/"}, timeout=10).json()
        except:
            return []
        out = []
        def walk(node):
            if not node: return
            children = node.get("child") or []
            if children:
                for c in children: walk(c)
                return
            sid = node.get("sourceid") or node.get("SOURCEID")
            name = node.get("name") or node.get("NAME") or ""
            if sid and name:
                pic = node.get("pic5") or node.get("pic") or node.get("img") or ""
                out.append({"id": str(sid), "name": name, "pic": str(pic).replace("http://", "https://")})
        if isinstance(data, dict):
            walk(data.get("data") or data)
        return out

    def _kugou_boards(self):
        url = "https://mobileservice.kugou.com/api/v5/rank/list"
        params = {"version": 9108, "plat": 0, "showtype": 2, "parentid": 0, "apiver": 6, "area_code": 1, "withsong": 1}
        try:
            data = self.session.get(url, params=params, headers={"Referer": "https://www.kugou.com/"}, timeout=10).json()
        except:
            return []
        lst = ((data or {}).get("data") or {}).get("info") or []
        return [{"id": str(t.get("rankid", "")), "name": t.get("rankname", ""), "pic": str(t.get("imgurl") or "").replace("{size}", "400").replace("http://", "https://")} for t in lst if t.get("rankid")]


class LxHomeLayoutBuilder:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/") + "/"

    @staticmethod
    def _node(node_id, node_type, classes=None, source="", title="", subtitle="",
              items=None, attributes=None, slot="", action="", children=None, icon=None, states=None):
        node = {"id": node_id, "type": node_type}
        if classes: node["classes"] = classes
        if source: node["source"] = source
        if title: node["title"] = title
        if subtitle: node["subtitle"] = subtitle
        if items is not None: node["list"] = list(items)[:60]
        if attributes: node["attributes"] = {str(key): str(value) for key, value in attributes.items()}
        if slot: node["slot"] = slot
        if action: node["action"] = action
        if children is not None: node["children"] = children
        if icon is not None: node["icon"] = icon
        if states: node["states"] = states
        return node

    @staticmethod
    def _navigation_items(prefix=""):
        values = [
            ("vod", "点播", "music", "lx-vod", True),
            ("live", "直播", "live", "lx-live", False),
            ("setting", "设置", "settings", "lx-settings", False),
        ]
        result = []
        for key, title, icon, action, selected in values:
            result.append({
                "id": "%s-%s" % (prefix, key) if prefix else key,
                "type": "action_button",
                "classes": ["lx-tab"],
                "text": title,
                "icon": {"name": icon, "active_name": icon,
                         "tint": "#FF6B7280", "active_tint": "#FF059669"},
                "action": action,
                "attributes": {"role": "tab", "selected": "true" if selected else "false"},
                "states": {
                    "selected": {"color": "#FF059669", "icon-color": "#FF059669",
                                  "background": "#1910B981"},
                    "focused": {"color": "#FF059669", "icon-color": "#FF059669"},
                },
            })
        return result

    def _shortcuts(self, data):
        conflict_mode = str(data.get("conflict_mode") or "skip")
        web_action = LxMapper.action_vod("洛雪网页", {
            "actionId": "lx_open_web", "type": "webview", "title": "洛雪音乐",
            "url": self.base_url, "height": -80, "textZoom": 90,
        }, "打开本机 lxserver")
        import_action = LxMapper.action_vod("导入音源", {
            "actionId": "lx_import_source", "type": "multiInput", "title": "导入 JS 音源",
            "msg": "选择本地 JS 文件，校验后上传到 lxserver。",
            "input": [
                {"id": "file", "name": "JS 音源文件", "tip": "请选择 .js 文件", "value": "", "selectData": "[file]"},
                {"id": "unsafe", "name": "允许不安全 VM", "tip": "默认是", "value": "是", "selectData": "否:=否,是:=是"},
                {"id": "conflict", "name": "同名音源",
                 "value": "覆盖" if conflict_mode == "overwrite" else "跳过",
                 "selectData": "跳过:=skip,覆盖:=overwrite"},
            ],
        }, "选择本地 JS 文件")
        settings_action = LxMapper.action_vod("连接设置", {
            "actionId": "lx_connection_settings", "type": "multiInput", "title": "lxserver 连接设置",
            "msg": "设置会保存到当前站点，重新打开后仍然生效。",
            "input": data.get("settings_inputs") or [],
        }, "服务器地址、用户与默认平台")
        shortcuts = [
            web_action,
            LxMapper.folder_vod("shortcut", {"target": "charts"}, "排行榜", "", "多平台榜单"),
            LxMapper.folder_vod("shortcut", {"target": "playlists"}, "歌单广场", "", "发现新歌单"),
            LxMapper.folder_vod("shortcut", {"target": "recommend"}, "猜你喜欢", "", "根据收藏为你推荐"),
            LxMapper.folder_vod("shortcut", {"target": "local_songs"}, "本地歌曲", "", "已下载音乐"),
            LxMapper.folder_vod("shortcut", {"target": "favorites"}, "我的收藏", "", "歌曲、专辑、歌手"),
            LxMapper.folder_vod("shortcut", {"target": "account"}, "用户账号", "", "下载与登录"),
            LxMapper.folder_vod("shortcut", {"target": "sources"}, "音源管理", "", "自定义分类与 JS 音源"),
            import_action,
            settings_action,
        ]
        for index, category in enumerate(data.get("custom_categories") or []):
            name = str(category.get("name") or "").strip()
            if not name:
                continue
            shortcuts.insert(6 + index, LxMapper.folder_vod(
                "shortcut", {"target": "custom:%d" % index}, name, "",
                str(category.get("search") or name)))
        return shortcuts

    @staticmethod
    def _css():
        return """
:root{--accent:#FF10B981;--accent-strong:#FF047857;--page:#FFFCFDFC;--panel:#FFFFFFFF;--soft:#FFF1F9F6;--hover:#FFF5FAF8;--text:#FF173129;--muted:#FF64766E;--line:#FFE5EFEB}
page{display:flex;color:var(--text);background:transparent;font-family:sans;font-size:13sp}
.lx-header{color:var(--text);font-size:17sp;font-weight:700;background:transparent}
.lx-nav,.lx-player{background:#EFFFFFFF;background-blur:18dp;border-color:var(--line)}
.lx-feed{display:flex;flex-direction:column;padding:10dp 14dp 154dp}
.lx-status{margin-top:4dp;margin-bottom:6dp;padding-inline:18dp;padding-block:15dp;section-radius:22dp;section-background:linear-gradient(135deg,#FF10B981,#FF047857);section-border:0dp solid transparent;color:#FFFFFFFF;heading-color:#FFFFFFFF;heading-size:22sp;heading-weight:700;meta-color:#E6FFFFFF;meta-font-size:13sp;meta-weight:normal;box-shadow:0dp 12dp 30dp #2410B981;animation:lx-enter 420ms ease-out both}
.lx-section{margin-top:4dp;margin-bottom:4dp;padding-inline:0dp;padding-top:0dp;padding-bottom:0dp;section-background:transparent;section-border:0dp solid transparent;heading-color:var(--text);heading-size:18sp;heading-weight:700;color:var(--text);font-size:13sp;font-weight:600;meta-color:var(--muted);meta-font-size:11sp;meta-weight:normal;title-lines:1;meta-lines:1}
.lx-shortcuts{orientation:horizontal;viewport-count:2.65;gap:8dp;item-height:64dp;item-ratio:2.7;card-padding:7dp;card-radius:16dp;card-background:var(--panel);card-border:1dp solid var(--line);show-meta:false;font-size:12sp}
.lx-hero{item-ratio:1.78;card-radius:20dp;card-background:transparent;card-border:0dp solid transparent;color:#FFFFFFFF;heading-color:var(--text);font-size:14sp;meta-color:#E8FFFFFF;meta-font-size:11sp;background-dim:.76;box-shadow:0dp 12dp 28dp #2010B981}
.lx-hot{orientation:horizontal;viewport-count:3.05;gap:8dp;item-height:42dp;item-ratio:3.6;card-padding:9dp;card-radius:999dp;card-background:var(--soft);card-border:1dp solid #FFD5EEE5;color:#FF176B55;font-size:12sp;show-image:false;show-meta:false;title-lines:1}
.lx-hot:selected{color:#FFFFFFFF;card-background:var(--accent)}
.lx-albums{orientation:horizontal;viewport-count:2.75;gap:12dp;item-ratio:1;card-padding:0dp;card-radius:14dp;card-background:transparent;card-border:0dp solid transparent;font-size:12sp;meta-font-size:10sp}
.lx-songs{orientation:horizontal;rows:4;viewport-count:1;gap:7dp;item-height:66dp;item-ratio:5.2;card-padding:7dp;card-radius:14dp;card-background:var(--panel);card-border:1dp solid var(--line);font-size:13sp;meta-font-size:10sp}
.lx-artists{orientation:horizontal;viewport-count:4.15;gap:12dp;item-ratio:1;card-padding:0dp;card-radius:999dp;card-background:transparent;card-border:0dp solid transparent;clip-shape:circle;text-align:center;font-size:11sp;show-meta:false}
.lx-ranking{orientation:horizontal;rows:3;viewport-count:1;gap:7dp;item-height:66dp;item-ratio:5;card-padding:7dp;card-radius:14dp;card-background:var(--panel);card-border:1dp solid var(--line);rank-font-size:14sp;font-size:13sp;meta-font-size:10sp}
.lx-bento{display:grid;grid-columns:2;grid-rows:3;gap:12dp;item-ratio:1;card-radius:16dp;card-background:var(--panel);card-border:1dp solid var(--line);mosaic-spans:2x2,1x1,1x1,2x1}
.lx-tab{color:#FF6B7280;icon-color:#FF6B7280;font-size:11sp;border-radius:18dp;transition:background 180ms ease-out,color 180ms ease-out,scale 160ms ease-out}
.lx-tab:selected{color:var(--accent-strong);icon-color:var(--accent-strong);background:#1910B981;scale:1.03}
.lx-player{position:fixed;left:14dp;right:14dp;bottom:84dp;height:60dp;border-radius:18dp;color:var(--text);box-shadow:0dp 10dp 26dp #1F10B981;z-index:24}
.lx-player:playing{color:var(--accent);icon-color:var(--accent);animation:lx-breathe 1500ms ease-in-out infinite}
.card:pressed{scale:.97;opacity:.88}
@media (orientation:landscape) and (max-width:959dp){.lx-feed{padding-left:94dp;padding-right:22dp}.lx-nav{orientation:vertical;position:fixed;left:10dp;top:72dp;bottom:14dp;width:70dp;border-radius:22dp}.lx-player{left:94dp;bottom:16dp}.lx-shortcuts{viewport-count:4.2}.lx-albums{viewport-count:5.2}.lx-artists{viewport-count:7.2}}
@media (tv){.lx-feed{padding:34dp 68dp 118dp 180dp}.lx-section{heading-size:26sp;font-size:18sp;meta-font-size:14sp}.lx-nav{orientation:vertical;position:fixed;left:34dp;top:96dp;bottom:34dp;width:110dp;border-radius:28dp}.lx-hero{item-ratio:2.5}.lx-albums{viewport-count:6.2;gap:20dp}.lx-songs{rows:3;viewport-count:2;gap:12dp;item-height:88dp}.lx-ranking{rows:2;viewport-count:3;item-height:88dp}.lx-artists{viewport-count:8.2}.lx-bento{grid-columns:6;grid-rows:2;gap:20dp}.lx-player{left:180dp;right:68dp;bottom:28dp;height:76dp}.card:focused{scale:1.06;border:3dp solid var(--accent);elevation:14dp}}
@media (prefers-reduced-motion:reduce){.card,.lx-tab,.lx-status,.lx-player{animation:none;transition:none}}
""".strip()

    def build(self, data):
        songs = (data.get("songs") or [])[:24]
        playlists = (data.get("playlists") or [])[:18]
        albums = (data.get("albums") or [])[:16]
        artists = (data.get("artists") or [])[:16]
        boards = (data.get("boards") or [])[:14]
        hot = (data.get("hot") or [])[:18]
        favorite_songs = (data.get("favorite_songs") or [])[:18]
        favorite_albums = (data.get("favorite_albums") or [])[:14]
        favorite_artists = (data.get("favorite_artists") or [])[:14]
        shortcuts = self._shortcuts(data)
        server_text = "已连接 lxserver · 发现你的下一首歌" if data.get("server_ok") else "尚未连接 lxserver · 请检查连接设置"

        mobile_content = [
            self._node("lx-mobile-status", "headline", ["lx-status"], title="洛雪音乐", subtitle=server_text),
            self._node("lx-mobile-shortcuts", "shortcuts", ["lx-section", "lx-shortcuts"], source="inline",
                       title="音乐控制台", items=shortcuts, attributes={"limit": 14, "show-meta": "false"}),
            self._node("lx-mobile-hero", "spotlight", ["lx-section", "lx-hero"], source="inline",
                       title="现在流行", items=songs[:5],
                       attributes={"limit": 5, "autoplay-ms": 6500, "show-indicator": "true",
                                   "wallpaper-source": "selected-media"}),
            self._node("lx-mobile-hot", "chip_cloud", ["lx-section", "lx-hot"], source="inline",
                       title="大家都在搜", items=hot, attributes={"limit": 18, "show-meta": "false"}),
            self._node("lx-mobile-favorites", "song_list", ["lx-section", "lx-songs"], source="inline",
                       title="我喜欢的音乐", subtitle="直接读取 lxserver 收藏",
                       items=favorite_songs, attributes={"limit": 18, "empty-text": "收藏歌曲后会出现在这里"}),
            self._node("lx-mobile-playlists", "album_shelf", ["lx-section", "lx-albums"], source="inline",
                       title="精选歌单", items=playlists, attributes={"limit": 18, "show-meta": "true"}),
            self._node("lx-mobile-albums", "cover_flow", ["lx-section", "lx-albums"], source="inline",
                       title="专辑唱片架", items=favorite_albums + albums,
                       attributes={"limit": 18, "show-meta": "true"}),
            self._node("lx-mobile-artists", "artist_rail", ["lx-section", "lx-artists"], source="inline",
                       title="热门音乐人", items=favorite_artists + artists, attributes={"limit": 16}),
            self._node("lx-mobile-songs", "song_list", ["lx-section", "lx-songs"], source="inline",
                       title="热歌速递", items=songs[5:] or songs,
                       attributes={"limit": 18, "show-badge": "true"}),
            self._node("lx-mobile-ranking", "ranking", ["lx-section", "lx-ranking"], source="inline",
                       title="在线排行榜", items=boards, attributes={"limit": 14}),
        ]

        tv_content = [
            self._node("lx-tv-status", "headline", ["lx-status"], title="LX MUSIC SERVER", subtitle=server_text),
            self._node("lx-tv-hero", "hero", ["lx-hero"], source="inline", title="今晚播放",
                       items=songs[:6], attributes={"limit": 6, "wallpaper-source": "focused-media"}),
            self._node("lx-tv-bento", "bento_grid", ["lx-bento"], source="inline",
                       title="精选歌单", items=playlists[:10],
                       attributes={"limit": 10, "wallpaper-source": "focused-media"}),
            self._node("lx-tv-favorites", "song_list", ["lx-songs"], source="inline",
                       title="我喜欢的音乐", items=favorite_songs,
                       attributes={"limit": 18, "empty-text": "暂无收藏歌曲"}),
            self._node("lx-tv-albums", "album_shelf", ["lx-albums"], source="inline",
                       title="专辑唱片架", items=favorite_albums + albums, attributes={"limit": 18}),
            self._node("lx-tv-ranking", "ranking", ["lx-ranking"], source="inline",
                       title="多平台榜单", items=boards, attributes={"limit": 14}),
            self._node("lx-tv-artists", "artist_rail", ["lx-artists"], source="inline",
                       title="音乐人", items=favorite_artists + artists, attributes={"limit": 16}),
        ]

        actions = [
            {"id": "lx-vod", "command": "system.vod"},
            {"id": "lx-search", "command": "system.search"},
            {"id": "lx-settings", "command": "system.settings"},
            {"id": "lx-live", "command": "system.live"},
            {"id": "lx-site", "command": "system.site"},
            {"id": "lx-history", "command": "system.history"},
            {"id": "lx-favorite", "command": "system.favorite"},
            {"id": "lx-player-open", "command": "player.open"},
            {"id": "lx-player-toggle", "command": "player.play_pause"},
            {"id": "lx-player-prev", "command": "player.previous"},
            {"id": "lx-player-next", "command": "player.next"},
        ]

        theme = {
            "name": "lx-cloud-emerald", "mode": "light",
            "variables": {
                "--accent": "#FF10B981", "--accent-strong": "#FF059669",
                "--page": "#FFFCFDFC", "--panel": "#FFFFFFFF", "--mist": "#FFF1F9F6",
            },
            "properties": {"font-family": "rounded", "content-max-width": "1760dp"},
            "backgrounds": [
                {"type": "solid", "color": "#FFFCFDFC", "media": "light"},
                {"type": "gradient", "color": "#FFFFFFFF", "color_end": "#FFEEF7F4",
                 "angle": 145, "opacity": 0.48, "media": "light"},
                {"type": "gradient", "color": "#FFF4FBF9", "color_end": "#FFFFFFFF",
                 "angle": 28, "opacity": 0.38, "media": "light"},
                {"type": "gradient", "color": "#FFF3F6FC", "color_end": "#FFFFFFFF",
                 "angle": 315, "opacity": 0.28, "media": "light"},
            ],
        }

        return {
            "version": 4,
            "document": {
                "id": "lx-emerald-player",
                "default_profile": "mobile",
                "variables": {
                    "--accent": "#FF10B981", "--accent-strong": "#FF059669",
                    "--page": "#FFFCFDFC", "--panel": "#FFFFFFFF",
                    "--hover": "#FFF5FAF8", "--text": "#FF173129",
                    "--muted": "#FF64766E", "--line": "#FFE5EFEB",
                },
                "theme": theme,
                "shell": {
                    "edge_to_edge": True,
                    "status_bar": {"visible": True, "style": "auto", "color": "#00FFFFFF"},
                    "navigation_bar": {"visible": True, "style": "auto", "color": "#F8FFFFFF"},
                    "backgrounds": [],
                },
                "styles": {
                    "css": self._css(),
                    "keyframes": [
                        {"name": "lx-enter", "frames": [
                            {"offset": "from", "declarations": {"opacity": "0", "translate-y": "14dp", "scale": ".98"}},
                            {"offset": "to", "declarations": {"opacity": "1", "translate-y": "0dp", "scale": "1"}},
                        ]},
                        {"name": "lx-breathe", "frames": [
                            {"offset": "0%", "declarations": {"opacity": ".78", "scale": ".99"}},
                            {"offset": "50%", "declarations": {"opacity": "1", "scale": "1.03"}},
                            {"offset": "100%", "declarations": {"opacity": ".78", "scale": ".99"}},
                        ]},
                    ],
                },
                "motion": {
                    "enabled": True,
                    "transitions": [
                        {"selector": ".card", "property": "scale", "duration_ms": 180, "easing": "ease-out"},
                        {"selector": ".lx-player", "property": "background", "duration_ms": 420, "easing": "ease-in-out"},
                    ],
                },
                "actions": actions,
                "profiles": {
                    "mobile": {
                        "enabled": True,
                        "canvas": {"edge_to_edge": True, "clip_to_bounds": False,
                                   "safe_area": "system", "backgrounds": []},
                        "chrome": {
                            "top": {
                                "enabled": True, "height": 58, "position": "sticky",
                                "logo": {"name": "music", "tint": "#FF10B981", "active_tint": "#FF059669"},
                                "title": "洛雪音乐",
                                "items": [
                                    {"id": "lx-mobile-search-item", "title": "搜索",
                                     "icon": {"name": "search", "tint": "#FF4B5563"}, "action": "lx-search"},
                                    {"id": "lx-mobile-settings-item", "title": "设置",
                                     "icon": {"name": "settings", "tint": "#FF4B5563"}, "action": "lx-settings"},
                                ],
                                "backgrounds": [{"type": "solid", "color": "#EFFFFFFF", "opacity": 0.94}],
                            },
                            "bottom": {"enabled": True, "height": 72, "position": "fixed",
                                       "backgrounds": [{"type": "solid", "color": "#EFFFFFFF", "opacity": 0.94}]},
                            "floating": {"enabled": True, "height": 70, "position": "fixed", "backgrounds": []},
                        },
                        "nodes": [self._node("lx-mobile-page", "page", children=[
                            self._node("lx-mobile-header", "top_bar", ["lx-header"], slot="top"),
                            self._node("lx-mobile-feed", "container", ["lx-feed"], slot="content", children=mobile_content),
                            self._node("lx-mobile-player", "mini_player", ["lx-player"], slot="floating",
                                       action="lx-player-open",
                                       attributes={"wallpaper-source": "playing-media", "empty-text": "选择一首歌开始播放"}),
                            self._node("lx-mobile-nav", "bottom_tabs", ["lx-nav", "lx-tab"], slot="bottom",
                                       attributes={"role": "tablist"}, children=self._navigation_items()),
                        ])],
                    },
                    "tv": {
                        "enabled": True,
                        "canvas": {"edge_to_edge": True, "clip_to_bounds": False,
                                   "safe_area": "system", "backgrounds": []},
                        "chrome": {
                            "top": {
                                "enabled": True, "height": 76, "position": "sticky",
                                "logo": {"name": "music", "tint": "#FF10B981"},
                                "title": "洛雪音乐",
                                "items": [
                                    {"id": "lx-tv-search-item", "title": "搜索",
                                     "icon": {"name": "search", "tint": "#FF4B5563"}, "action": "lx-search"},
                                    {"id": "lx-tv-settings-item", "title": "设置",
                                     "icon": {"name": "settings", "tint": "#FF4B5563"}, "action": "lx-settings"},
                                ],
                                "backgrounds": [{"type": "solid", "color": "#EFFFFFFF", "opacity": 0.94}],
                            },
                            "bottom": {"enabled": False},
                            "floating": {"enabled": True, "height": 84, "position": "fixed", "backgrounds": []},
                        },
                        "nodes": [self._node("lx-tv-page", "page", children=[
                            self._node("lx-tv-header", "top_bar", ["lx-header"], slot="top"),
                            self._node("lx-tv-nav", "side_tabs", ["lx-nav", "lx-tab"], slot="bottom",
                                       attributes={"role": "tablist"}, children=self._navigation_items("lx-tv")),
                            self._node("lx-tv-feed", "container", ["lx-feed"], slot="content", children=tv_content),
                            self._node("lx-tv-player", "mini_player", ["lx-player"], slot="floating",
                                       action="lx-player-open",
                                       attributes={"wallpaper-source": "playing-media", "empty-text": "暂无播放"}),
                        ])],
                    },
                },
            },
        }


class Spider(BaseSpider):
    def __init__(self):
        super().__init__()
        self.config = deepcopy(DEFAULT_CONFIG)
        self.client = LxHttpClient(self.config)
        self.settings_path = ""
        self.home_cache = None
        self.home_cache_at = 0
        self.search_keyword = ""
        self.search_source = ""
        self._recommend_batch = None

    def getName(self):
        return "洛雪音乐"

    def init(self, extend=""):
        self.settings_path = self._settings_path()
        options = self._parse_options(extend)
        saved = self._load_settings()
        options.update(saved)
        # 一次性迁移：旧版保存的配置没有 quality_default_v2 标记，
        # 其中 quality=320k 是旧默认而非用户新选择，迁到无损并重排线路；
        # ext 里显式写的 quality 仍优先。迁移后写回配置，之后不再迁移，
        # 用户在设置页手动改的默认音质正常生效。
        migrate_quality = bool(saved) and not saved.get("quality_default_v2")
        migrate_master = bool(saved) and not saved.get("quality_master_v3")
        migrate_master_first = bool(saved) and not saved.get("quality_master_first_v4")
        if migrate_quality:
            if "quality" not in self._parse_options(extend):
                options["quality"] = "flac"
            existing = options.get("qualities")
            existing = existing if isinstance(existing, list) else []
            existing = [item for item in existing if item in QUALITY_NAMES]
            for item in ("flac", "320k", "128k"):
                if item not in existing:
                    existing.append(item)
            options["qualities"] = [item for item in QUALITY_ORDER if item in existing]
            options["quality_default_v2"] = True
        if migrate_master:
            # 母带档位加入线路：旧配置 qualities 没有 master 时补入
            # （ext 显式写了 qualities 则以 ext 为准，不强行加入）。
            if "qualities" not in self._parse_options(extend):
                existing = options.get("qualities")
                existing = existing if isinstance(existing, list) else []
                existing = [item for item in existing if item in QUALITY_NAMES]
                for item in ("flac", "master", "320k", "128k"):
                    if item not in existing:
                        existing.append(item)
                options["qualities"] = [item for item in QUALITY_ORDER if item in existing]
            options["quality_master_v3"] = True
        if migrate_master_first:
            # 母带放最前、默认打开母带：旧保存配置（默认无损或更早）
            # 一次性迁到 master 并按新顺序重排线路。ext 显式写了
            # quality / qualities 时以 ext 为准，不覆盖、不强行加入。
            # 迁移后写回标记，之后用户在设置页改默认音质正常保持。
            ext_options = self._parse_options(extend)
            if "quality" not in ext_options:
                options["quality"] = "master"
            if "qualities" not in ext_options:
                existing = options.get("qualities")
                existing = existing if isinstance(existing, list) else []
                existing = [item for item in existing if item in QUALITY_NAMES]
                for item in ("master", "flac", "320k", "128k"):
                    if item not in existing:
                        existing.append(item)
                options["qualities"] = [item for item in QUALITY_ORDER if item in existing]
            options["quality_master_first_v4"] = True
        # ext 显式写的 quality / qualities 以 ext 为准（覆盖保存配置，
        # 迁移也不改）；ext 没写时才用保存配置/迁移结果。
        ext_options = self._parse_options(extend)
        for key in ("quality", "qualities"):
            if key in ext_options:
                options[key] = ext_options[key]
        self._apply_options(options)
        if migrate_quality or migrate_master or migrate_master_first:
            self._save_settings()

    def _settings_path(self):
        site_key = str(getattr(self, "siteKey", "") or self.getName() or "lxclient")
        digest = hashlib.sha256(site_key.encode("utf-8")).hexdigest()[:20]
        root = os.environ.get("YS_LXCLIENT_CONFIG_DIR", "").strip()
        if not root:
            try:
                from com.chaquo.python import Python
                root = str(Python.getPlatform().getApplication().getFilesDir().getAbsolutePath())
            except Exception:
                root = os.path.join(os.path.expanduser("~"), ".ys")
        return os.path.join(root, "lxclient", "config-%s.json" % digest)

    def _load_settings(self):
        if not self.settings_path or not os.path.isfile(self.settings_path):
            return {}
        try:
            if os.path.getsize(self.settings_path) > 512 * 1024:
                return {}
            with open(self.settings_path, "r", encoding="utf-8") as settings_file:
                data = json.load(settings_file)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def _save_settings(self):
        if not self.settings_path:
            return False
        directory = os.path.dirname(self.settings_path)
        temporary = self.settings_path + ".tmp"
        try:
            os.makedirs(directory, exist_ok=True)
            with open(temporary, "w", encoding="utf-8") as settings_file:
                json.dump(self.config, settings_file, ensure_ascii=False, separators=(",", ":"))
                settings_file.flush()
                try:
                    os.fsync(settings_file.fileno())
                except OSError:
                    pass
            os.replace(temporary, self.settings_path)
            return True
        except (OSError, TypeError, ValueError):
            try:
                if os.path.exists(temporary):
                    os.remove(temporary)
            except OSError:
                pass
            return False

    @staticmethod
    def _parse_options(value):
        if isinstance(value, dict):
            return value
        if not value:
            return {}
        try:
            data = json.loads(str(value))
            return data if isinstance(data, dict) else {}
        except (ValueError, TypeError):
            return {"base_url": str(value)} if str(value).startswith("http") else {}

    @staticmethod
    def _list_value(value, fallback):
        if isinstance(value, list):
            return [str(item).strip() for item in value if str(item).strip()]
        if isinstance(value, str):
            result = [item.strip() for item in value.split(",") if item.strip()]
            return result or fallback
        return fallback

    @staticmethod
    def _config_bool(value):
        if isinstance(value, bool):
            return value
        if str(value).lower() in ('true', '1', 'yes', '是', '开启'):
            return True
        if str(value).lower() in ('false', '0', 'no', '否', '关闭'):
            return False
        raise ValueError('开关必须为 true 或 false')

    def _apply_options(self, options):
        aliases = {"server": "base_url", "url": "base_url", "user": "username", "token": "api_token"}
        normalized = dict(options or {})
        for source_key, target_key in aliases.items():
            if source_key in normalized and target_key not in normalized:
                normalized[target_key] = normalized[source_key]
        for bool_key in ("word_lyrics", "lyric_translation"):
            if bool_key in normalized and not isinstance(normalized[bool_key], bool):
                try:
                    normalized[bool_key] = self._config_bool(normalized[bool_key])
                except ValueError:
                    normalized.pop(bool_key, None)
        for key in DEFAULT_CONFIG:
            if key in normalized:
                self.config[key] = normalized[key]
        self.config["sources"] = self._list_value(self.config.get("sources"), DEFAULT_CONFIG["sources"])
        self.config["qualities"] = self._list_value(self.config.get("qualities"), DEFAULT_CONFIG["qualities"])
        self.config["base_url"] = str(self.config.get("base_url") or DEFAULT_CONFIG["base_url"]).rstrip("/")
        try:
            self.config["word_lyrics"] = self._config_bool(self.config.get("word_lyrics", True))
        except ValueError:
            self.config["word_lyrics"] = True
        try:
            self.config["lyric_translation"] = self._config_bool(self.config.get("lyric_translation", False))
        except ValueError:
            self.config["lyric_translation"] = False
        try:
            self.config["recommend_count"] = min(max(int(self.config.get("recommend_count") or 24), 10), 60)
        except (TypeError, ValueError):
            self.config["recommend_count"] = 24
        self.config["custom_categories"] = self._normalize_categories(self.config.get("custom_categories"))
        self.config["source_folder"] = str(self.config.get("source_folder") or DEFAULT_SOURCE_FOLDER).strip() or DEFAULT_SOURCE_FOLDER
        conflict = str(self.config.get("conflict_mode") or "skip").strip().lower()
        self.config["conflict_mode"] = "overwrite" if conflict in ("overwrite", "覆盖", "replace") else "skip"
        self.client = LxHttpClient(self.config)
        self.home_cache = None
        self.home_cache_at = 0
        self._recommend_batch = None

    @staticmethod
    def _normalize_categories(value):
        if not isinstance(value, list):
            return []
        cleaned = []
        seen = set()
        for item in value:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            cleaned.append({
                "name": name,
                "wy_tag": str(item.get("wy_tag") or "").strip(),
                "search": str(item.get("search") or name).strip() or name,
            })
        return cleaned

    def _settings_inputs(self):
        return [
            {"id": "base_url", "name": "服务器地址", "tip": "例如 http://127.0.0.1:9527", "value": self.config["base_url"]},
            {"id": "username", "name": "用户名", "tip": "用于收藏和私有音源", "value": str(self.config.get("username") or "")},
            {"id": "password", "name": "用户密码", "tip": "用于换取临时 Token", "value": str(self.config.get("password") or ""), "inputType": 129},
            {"id": "api_token", "name": "已有 Token", "tip": "可选，填写后优先使用；留空则自动登录", "value": str(self.config.get("api_token") or ""), "inputType": 129},
            {"id": "admin_password", "name": "管理密码", "tip": "管理公开音源或 unsafe VM", "value": str(self.config.get("admin_password") or ""), "inputType": 129},
            {"id": "source", "name": "默认歌曲平台", "value": str(self.config.get("source") or "kw"), "selectData": "酷我:=kw,酷狗:=kg,QQ:=tx,网易:=wy,咪咕:=mg"},
            {"id": "playlist_source", "name": "首页歌单平台", "value": str(self.config.get("playlist_source") or "wy"), "selectData": "网易:=wy,QQ:=tx,酷我:=kw,酷狗:=kg,咪咕:=mg"},
            {"id": "quality", "name": "默认音质", "value": str(self.config.get("quality") or "master"), "selectData": "母带:=master,无损:=flac,Hi-Res:=flac24bit,高品:=320k,标准:=128k"},
            {"id": "download_folder", "name": "下载文件夹", "tip": "选择歌曲下载保存位置", "value": str(self.config.get("download_folder") or ""), "selectData": "[folder]"},
            {"id": "download_quality", "name": "下载音质", "value": str(self.config.get("download_quality") or "320k"), "selectData": "母带:=master,无损:=flac,Hi-Res:=flac24bit,高品:=320k,标准:=128k"},
            {"id": "download_type", "name": "下载类型", "value": str(self.config.get("download_type") or "all"), "selectData": "单音乐:=music,单歌词:=lyric,单封面:=cover,音乐+歌词+封面:=all"},
            {"id": "word_lyrics", "name": "逐字歌词", "tip": "开启后优先显示逐字歌词；关闭后显示普通逐行歌词",
             "value": "true" if self.config.get("word_lyrics", True) else "false", "selectData": "开启:=true,关闭:=false"},
            {"id": "lyric_translation", "name": "歌词翻译",
             "tip": "开启后有翻译时按时间戳独立成行插入（逐字歌词保留）",
             "value": "true" if self.config.get("lyric_translation", False) else "false", "selectData": "开启:=true,关闭:=false"},
            {"id": "recommend_count", "name": "猜你喜欢数量", "tip": "每页推荐歌曲数量（10–60）", "value": str(self.config.get("recommend_count") or 24), "inputType": 2},
            {"id": "auto_download", "name": "自动下载", "value": str(self.config.get("auto_download") or "否"), "selectData": "否:=否,是:=是"},
        ]

    @staticmethod
    def _source_values():
        return [{"n": name, "v": source} for source, name in SOURCE_NAMES.items()]

    def _classes(self):
        result = [
            {"type_id": "song_search", "type_name": "搜索歌曲", "type_flag": "1", "land": 1, "ratio": 1.78},
            {"type_id": "charts", "type_name": "排行榜", "type_flag": "1", "land": 1, "ratio": 1.78},
            {"type_id": "playlists", "type_name": "歌单广场", "land": 1, "ratio": 1.0},
            {"type_id": "recommend", "type_name": "猜你喜欢", "land": 1, "ratio": 1.0},
            {"type_id": "local_songs", "type_name": "🎵 本地歌曲", "land": 1, "ratio": 1.0},
            {"type_id": "favorites", "type_name": "我的收藏", "type_flag": "1", "land": 1, "ratio": 1.0},
            {"type_id": "account", "type_name": "用户账号", "type_flag": "1", "land": 1, "ratio": 1.78},
            {"type_id": "sources", "type_name": "音源管理", "type_flag": "1", "land": 1, "ratio": 1.78},
        ]
        for index, category in enumerate(self.config.get("custom_categories") or []):
            name = str(category.get("name") or "").strip()
            if not name:
                continue
            result.append({
                "type_id": "custom:%d" % index,
                "type_name": name,
                "type_flag": "1",
                "land": 1,
                "ratio": 1.0,
            })
        return result

    def _filters(self):
        filters = {
            "charts": [{
                "key": "source", "name": "平台", "init": str(self.config.get("source") or "kw"),
                "value": self._source_values(),
            }],
            "playlists": [
                {"key": "source", "name": "平台", "init": str(self.config.get("source") or "kw"), "value": self._source_values()},
                {"key": "sort", "name": "排序", "init": "hot",
                 "value": [{"n": "最热", "v": "hot"}, {"n": "最新", "v": "new"}, {"n": "推荐", "v": "recommend"}]},
                {"key": "tag", "name": "标签", "init": "",
                 "value": [
                     {"n": "全部", "v": ""}, {"n": "华语", "v": "华语"}, {"n": "欧美", "v": "欧美"},
                     {"n": "流行", "v": "流行"}, {"n": "摇滚", "v": "摇滚"}, {"n": "民谣", "v": "民谣"},
                     {"n": "电子", "v": "电子"}, {"n": "轻音乐", "v": "轻音乐"}, {"n": "ACG", "v": "ACG"},
                 ]},
            ],
            "local_songs": [{
                "key": "delete_mode", "name": "删除模式", "init": "off",
                "value": [{"n": "🔒 关闭", "v": "off"}, {"n": "🗑️ 开启删除", "v": "on"}],
            }],
            "song_search": [{
                "key": "source", "name": "平台", "init": str(self.config.get("source") or "kw"),
                "value": self._source_values(),
            }],
        }
        for index, category in enumerate(self.config.get("custom_categories") or []):
            name = str(category.get("name") or "").strip()
            if not name:
                continue
            filters["custom:%d" % index] = [
                {"key": "source", "name": "平台", "init": str(self.config.get("playlist_source") or "wy"), "value": self._source_values()},
                {"key": "sort", "name": "排序", "init": "hot",
                 "value": [{"n": "最热", "v": "hot"}, {"n": "最新", "v": "new"}]},
            ]
        return filters

    @staticmethod
    def _extract_list(data):
        if isinstance(data, list):
            return data
        if isinstance(data, dict) and isinstance(data.get("list"), list):
            return data["list"]
        return []

    def _favorites(self):
        result = {"songs": [], "albums": [], "artists": [], "user_lists": [], "error": ""}
        try:
            user_data = self.client.user_data()
            result["songs"] = user_data.get("loveList") if isinstance(user_data.get("loveList"), list) else []
            result["user_lists"] = user_data.get("userList") if isinstance(user_data.get("userList"), list) else []
            result["albums"] = self.client.favorite_albums()
            result["artists"] = self.client.favorite_artists()
        except LxClientError as error:
            result["error"] = str(error)
        return result

    @staticmethod
    def _page_number(value):
        try:
            return max(int(value or 1), 1)
        except (TypeError, ValueError):
            return 1

    def _load_home(self, force=False):
        ttl = LxHttpClient._positive_int(self.config.get("home_ttl"), 180, 30, 3600)
        if not force and self.home_cache and time.time() - self.home_cache_at < ttl:
            return self.home_cache
        data = {
            "server_ok": False, "playlists": [], "songs": [], "albums": [], "artists": [],
            "boards": [], "hot": [], "favorite_songs": [], "favorite_albums": [],
            "favorite_artists": [], "favorite_user_lists": [],
            "settings_inputs": self._settings_inputs(),
            "custom_categories": list(self.config.get("custom_categories") or []),
            "conflict_mode": self.config.get("conflict_mode"),
            "error": "",
        }
        try:
            self.client.ping()
            data["server_ok"] = True
        except LxClientError as error:
            data["error"] = str(error)
            self.home_cache = data
            self.home_cache_at = time.time()
            return data

        errors = []
        playlist_source = str(self.config.get("playlist_source") or "wy")
        try:
            raw_playlists = self.client.playlist_list(
                playlist_source, SORT_IDS.get(playlist_source, {}).get("hot", "hot"), "", 1)
            data["playlists"] = [LxMapper.playlist_vod(item, playlist_source)
                                 for item in self._extract_list(raw_playlists)[:15]]
        except LxClientError as error:
            errors.append("歌单: %s" % error)

        board_source = str(self.config.get("source") or "kw")
        board_items = []
        try:
            raw_boards = self.client.leaderboard_boards(board_source)
            board_items = self._extract_list(raw_boards)
            data["boards"] = [LxMapper.board_vod(item, board_source) for item in board_items[:12]]
        except LxClientError as error:
            errors.append("榜单: %s" % error)

        if board_items:
            first_board = board_items[0]
            board_id = LxMapper.first(first_board, ["bangid", "id"])
            if isinstance(board_id, str) and board_id.startswith(board_source + "__"):
                board_id = board_id[len(board_source) + 2:]
            song_items = []
            chart_ctx = None
            if board_id:
                try:
                    raw_songs = self.client.leaderboard_list(board_source, board_id, 1)
                    song_items = self._extract_list(raw_songs)[:24]
                    chart_ctx = {
                        "source": board_source,
                        "id": board_id,
                        "name": LxMapper.text(LxMapper.first(first_board, ["name", "title"]), "榜单"),
                        "pic": LxMapper.text(LxMapper.first(first_board, ["img", "pic", "picUrl", "cover"])),
                    }
                except LxClientError as error:
                    errors.append("榜单歌曲: %s" % error)

            if chart_ctx:
                for idx, item in enumerate(song_items):
                    song = LxMapper.song(item, board_source, self.config)
                    if not song: continue
                    payload = {
                        "source": chart_ctx["source"],
                        "id": chart_ctx["id"],
                        "name": chart_ctx["name"],
                        "pic": chart_ctx["pic"],
                        "start_index": idx
                    }
                    data["songs"].append({
                        "vod_id": LxMapper.pack("chart_detail", payload),
                        "vod_name": song["name"],
                        "vod_pic": song["img"],
                        "vod_remarks": " · ".join(x for x in (song["singer"], song["albumName"]) if x),
                        "vod_actor": song["singer"],
                        "vod_content": "点此从这首开始连播",
                        "vod_player": "music",
                        "style": {"type": "rect", "ratio": 1.0},
                    })
            else:
                data["songs"] = [LxMapper.song_vod(item, board_source, self.config) for item in song_items if LxMapper.song_vod(item, board_source, self.config)]

            seen_artists, artists = set(), []
            for item in song_items:
                name = LxMapper.song(item, board_source, self.config).get("singer") if LxMapper.song(item, board_source, self.config) else None
                if not name or name in seen_artists:
                    continue
                seen_artists.add(name)
                artists.append(LxMapper.artist_from_song(item))
                if len(artists) >= 12:
                    break
            data["artists"] = artists

            album_keyword = LxMapper.song(song_items[0], board_source).get("singer") if song_items and LxMapper.song(song_items[0], board_source, self.config) else "周杰伦"
            album_source = str(self.config.get("album_source") or "wy")
            try:
                raw_albums = self.client.search(album_source, album_keyword, "album", 1, 12)
                data["albums"] = [LxMapper.album_vod(item, album_source) for item in raw_albums[:12]]
            except LxClientError as error:
                errors.append("专辑: %s" % error)

        try:
            raw_hot = self.client.hot_search(board_source)
            hot_items = raw_hot.get("list") if isinstance(raw_hot, dict) else raw_hot
            if isinstance(hot_items, list):
                for item in hot_items[:18]:
                    keyword = item if isinstance(item, str) else LxMapper.first(item, ["keyword", "searchWord", "word", "name"])
                    if keyword:
                        data["hot"].append(LxMapper.folder_vod(
                            "keyword", {"keyword": str(keyword)}, str(keyword), "", "热门搜索"))
        except LxClientError as error:
            errors.append("热搜: %s" % error)

        favorites = self._favorites()
        data["favorite_songs"] = [LxMapper.song_vod(item, str(self.config.get("source") or "kw"), self.config)
                                  for item in favorites["songs"][:15] if LxMapper.song_vod(item, str(self.config.get("source") or "kw"), self.config)]
        data["favorite_albums"] = [LxMapper.album_vod(item, str(self.config.get("album_source") or "wy"))
                                   for item in favorites["albums"][:12]]
        data["favorite_artists"] = [LxMapper.artist_vod(item, str(self.config.get("source") or "kw"))
                                    for item in favorites["artists"][:12]]
        data["favorite_user_lists"] = favorites["user_lists"]
        if favorites["error"]:
            errors.append("收藏: %s" % favorites["error"])
        data["error"] = "；".join(errors)
        self.home_cache = data
        self.home_cache_at = time.time()
        return data

    def homeContent(self, filter):
        return {"class": self._classes(), "filters": self._filters()}

    def homeLayout(self):
        data = self._load_home()
        return LxHomeLayoutBuilder(self.config["base_url"]).build(data)

    def homeVideoContent(self):
        data = self._load_home()
        result = []
        result.extend(data.get("songs", [])[:8])
        result.extend(data.get("playlists", [])[:8])
        return {"list": result}

    def _page_result(self, items, page, limit=30, total=None):
        try:
            total = len(items) if total is None else max(int(total), 0)
        except (TypeError, ValueError):
            total = len(items)
        try:
            limit = max(int(limit), 1)
        except (TypeError, ValueError):
            limit = max(len(items), 1)
        pagecount = max(page, (total + limit - 1) // limit) if total else page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": limit, "total": total}

    def _tag_category(self, category, page, options):
        source = str(options.get("source") or self.config.get("playlist_source") or "wy")
        sort_name = str(options.get("sort") or "hot")
        sort_id = SORT_IDS.get(source, {}).get(sort_name, SORT_IDS.get(source, {}).get("hot", "hot"))
        wy_tag = str(category.get("wy_tag") or "").strip()
        keyword = str(category.get("search") or category.get("name") or "").strip()
        if source == "wy" and wy_tag:
            data = self.client.playlist_list(source, sort_id, wy_tag, page)
        else:
            if not keyword:
                return self._page_result([], page)
            data = self.client.playlist_search(source, keyword, page)
        raw_items = self._extract_list(data)
        items = [LxMapper.playlist_vod(item, source) for item in raw_items]
        total = data.get("total", len(items)) if isinstance(data, dict) else len(items)
        limit = data.get("limit", max(len(items), 1)) if isinstance(data, dict) else max(len(items), 1)
        return self._page_result(items, page, limit, total)

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_number(pg)
        options = self._parse_options(extend)

        if tid == "song_search":
            source = str(options.get("source") or self.config.get("source") or "kw")
            self.search_source = source
            return self._search_root()

        if tid == "recommend":
            return self._recommendation_page(page)

        if tid == "local_songs":
            delete_mode = str(options.get("delete_mode") or "off") == "on"
            return self._local_songs_root(delete_mode=delete_mode)

        if tid.startswith("custom:"):
            try:
                index = int(tid.split(":", 1)[1])
            except (ValueError, IndexError):
                return self._page_result([], page)
            cats = self.config.get("custom_categories") or []
            if index < 0 or index >= len(cats):
                return self._page_result([], page)
            return self._tag_category(cats[index], page, options)

        ref = LxMapper.unpack(tid)
        if ref:
            return self._category_ref(ref["kind"], ref["data"], page)

        if tid == "charts":
            source = str(options.get("source") or self.config.get("source") or "kw")
            raw_list = []
            native_list = []

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                f_server = executor.submit(self.client.leaderboard_boards, source)
                f_native = executor.submit(NativeBoardLoader().get_boards, source)
                try:
                    raw_list = self._extract_list(f_server.result(timeout=5))
                except Exception:
                    pass
                try:
                    native_list = f_native.result(timeout=5)
                except Exception:
                    pass

            native_pic_map = {str(b.get("id")): b.get("pic") for b in native_list if b.get("pic")}

            items = []
            if raw_list:
                for item in raw_list:
                    b_id = str(LxMapper.first(item, ["bangid", "id", "sourceId"]))
                    if isinstance(b_id, str) and b_id.startswith(source + "__"):
                        b_id = b_id[len(source) + 2:]
                    if b_id in native_pic_map and not LxMapper.first(item, ["img", "pic", "picUrl"]):
                        item["img"] = native_pic_map[b_id]
                    items.append(LxMapper.board_vod(item, source))
            elif native_list:
                items = [LxMapper.board_vod(item, source) for item in native_list]

            return self._page_result(items, 1, max(len(items), 1), len(items))

        if tid == "playlists":
            source = str(options.get("source") or self.config.get("source") or "kw")
            sort_name = str(options.get("sort") or "hot")
            sort_id = SORT_IDS.get(source, {}).get(sort_name, SORT_IDS.get(source, {}).get("hot", "hot"))
            tag_id = str(options.get("tag") or "") if source == "wy" else ""
            data = self.client.playlist_list(source, sort_id, tag_id, page)
            raw_items = self._extract_list(data)
            items = [LxMapper.playlist_vod(item, source) for item in raw_items]
            total = data.get("total", len(items)) if isinstance(data, dict) else len(items)
            limit = data.get("limit", max(len(items), 1)) if isinstance(data, dict) else max(len(items), 1)
            return self._page_result(items, page, limit, total)
        if tid == "favorites":
            return self._favorite_root()
        if tid == "account":
            return self._account_root()
        if tid == "sources":
            return self._source_category()
        return self._page_result([], page)

    def _recommendation_page(self, page=1):
        count = LxHttpClient._positive_int(self.config.get("recommend_count"), 24, 10, 60)
        source = str(self.config.get("source") or "kw")

        if not self._recommend_batch:
            pool = []
            seeds = []
            try:
                favorites = self._favorites()
                seen_seed = set()
                for item in favorites.get("songs", [])[:20]:
                    singer = LxMapper.song(item, source).get("singer")
                    if not singer or singer == "未知歌手":
                        continue
                    for name in re.split(r'[、/&;,，]+', singer):
                        name = name.strip()
                        if name and name not in seen_seed:
                            seen_seed.add(name)
                            seeds.append(name)
            except LxClientError:
                pass

            for singer in seeds[:3]:
                try:
                    result = self.client.search(source, singer, "song", 1, 30)
                except LxClientError:
                    continue
                for raw in result or []:
                    if isinstance(raw, dict):
                        raw = dict(raw)
                        raw["source"] = source
                    pool.append(LxMapper.song(raw, source, self.config))
                if len(pool) >= count * 3:
                    break

            if len(pool) < count:
                try:
                    boards = self._extract_list(self.client.leaderboard_boards(source))
                    for board in boards[:3]:
                        board_id = LxMapper.first(board, ["bangid", "id"])
                        if isinstance(board_id, str) and board_id.startswith(source + "__"):
                            board_id = board_id[len(source) + 2:]
                        try:
                            songs = self._extract_list(self.client.leaderboard_list(source, board_id, 1))
                        except LxClientError:
                            continue
                        for raw in songs:
                            pool.append(LxMapper.song(raw, source, self.config))
                        if len(pool) >= count * 2:
                            break
                except LxClientError:
                    pass

            seen = set()
            unique = []
            for song in pool:
                if not song: continue
                key = (song.get("source"), song.get("songmid"))
                if not all(key) or key in seen:
                    continue
                seen.add(key)
                unique.append(song)
            random.shuffle(unique)
            self._recommend_batch = unique

        songs = self._recommend_batch[(page - 1) * count:page * count]
        items = []
        if page == 1 and self._recommend_batch:
            items.append(LxMapper.action_vod(
                "🔄 换一批",
                {"actionId": "lx_recommend_refresh"},
                "重新生成推荐",
                pic=ICON_REFRESH
            ))
        for song in songs:
            items.append(LxMapper.song_vod(song, song.get("source")))
        if not songs:
            items.append(LxMapper.action_vod(
                "暂无推荐",
                {"actionId": "lx_refresh"},
                "请先收藏歌曲或检查网络",
            ))
        return self._page_result(items, page, count, len(self._recommend_batch))

    def _category_ref(self, kind, data, page):
        if kind == "recommend":
            if data.get("refresh"):
                self._recommend_batch = None
            return self._recommendation_page(page)
        if kind == "shortcut":
            return self.categoryContent(data.get("target", ""), str(page), False, {})

        if kind == "chart":
            chart_source = data.get("source") or self.config.get("source") or "kw"
            board_id = data.get("id")
            chart_name = data.get("name") or "榜单"
            chart_pic = data.get("pic") or ""

            result = self.client.leaderboard_list(chart_source, board_id, page)
            raw_items = self._extract_list(result)
            items = []
            for idx, item in enumerate(raw_items):
                song = LxMapper.song(item, chart_source, self.config)
                if not song: continue
                payload = {
                    "source": chart_source,
                    "id": board_id,
                    "name": chart_name,
                    "pic": chart_pic,
                    "start_index": idx
                }
                items.append({
                    "vod_id": LxMapper.pack("chart_detail", payload),
                    "vod_name": song["name"],
                    "vod_pic": song["img"],
                    "vod_remarks": " · ".join(x for x in (song["singer"], song["albumName"]) if x),
                    "vod_actor": song["singer"],
                    "vod_content": "点此从这首开始，连播全榜单",
                    "vod_player": "music",
                    "style": {"type": "rect", "ratio": 1.0},
                })
            total = result.get("total", len(items)) if isinstance(result, dict) else len(items)
            lim = result.get("limit", max(len(raw_items), 1)) if isinstance(result, dict) else max(len(raw_items), 1)
            return self._page_result(items, page, lim, total)

        if kind == "chart_detail":
            chart_source = data.get("source") or self.config.get("source") or "kw"
            board_id = data.get("id")
            songs = self._collect_chart(chart_source, board_id)
            start_index = int(data.get("start_index") or 0)

            detail = LxMapper.music_detail({
                "id": LxMapper.pack("chart_detail", data),
                "name": data.get("name") or "榜单",
                "pic": data.get("pic"),
                "remarks": "%s 首歌曲" % len(songs),
                "source": chart_source,
            }, songs, self.config, start_index=start_index)
            return {"list": [detail]}

        if kind == "keyword":
            self.search_keyword = data.get("keyword", "")
            source = data.get("source") or self.config.get("source") or "kw"
            self.search_source = source
            return self._search_root()
        if kind == "artist_query":
            keyword = data.get("name", "")
            source = data.get("source") or "wy"
            singers = self.client.search(source, keyword, "singer", 1, 10)
            if singers:
                return self._artist_root(LxMapper.artist_vod(singers[0], source))
            songs = self.client.search(str(self.config.get("source") or "kw"), keyword, "song", page, 30)
            return self._page_result([LxMapper.song_vod(item) for item in songs], page, 30)
        if kind == "artist":
            return self._artist_root(LxMapper.artist_vod(data, data.get("source", "wy")))
        if kind == "artist_songs":
            songs = self.client.artist_songs(data.get("source"), data.get("id"), data.get("order", "hot"))
            return self._page_result([LxMapper.song_vod(item, data.get("source"), self.config) for item in songs if LxMapper.song_vod(item, data.get("source"), self.config)],
                                     1, max(len(songs), 1), len(songs))
        if kind == "artist_albums":
            result = self.client.artist_albums(data.get("source"), data.get("id"), page)
            items = [LxMapper.album_vod(item, data.get("source")) for item in self._extract_list(result)]
            total = result.get("total", len(items)) if isinstance(result, dict) else len(items)
            return self._page_result(items, page, 50, total)
        if kind == "favorite_songs":
            favorites = self._favorites()
            items = [LxMapper.song_vod(item) for item in favorites["songs"] if LxMapper.song_vod(item, self.config.get("source") or "kw", self.config)]
            return self._page_result(items, 1, max(len(items), 1), len(items))
        if kind == "favorite_albums":
            favorites = self._favorites()
            items = [LxMapper.album_vod(item) for item in favorites["albums"]]
            return self._page_result(items, 1, max(len(items), 1), len(items))
        if kind == "favorite_artists":
            favorites = self._favorites()
            items = [LxMapper.artist_vod(item) for item in favorites["artists"]]
            return self._page_result(items, 1, max(len(items), 1), len(items))
        if kind == "user_lists":
            favorites = self._favorites()
            items = []
            for playlist in favorites["user_lists"]:
                payload = {"id": playlist.get("id"), "name": playlist.get("name") or "自建歌单"}
                items.append({
                    "vod_id": LxMapper.pack("local_playlist", payload),
                    "vod_name": payload["name"],
                    "vod_pic": LxMapper.text(LxMapper.first(playlist, ["img", "pic", "cover"])),
                    "vod_remarks": "%s 首" % len(playlist.get("list") or []),
                    "vod_player": "music",
                })
            return self._page_result(items, 1, max(len(items), 1), len(items))
        return self._page_result([], page)

    def _favorite_root(self):
        favorites = self._favorites()
        items = [
            LxMapper.folder_vod("favorite_songs", {}, "收藏歌曲", "", "%s 首" % len(favorites["songs"])),
            LxMapper.folder_vod("favorite_albums", {}, "收藏专辑", "", "%s 张" % len(favorites["albums"])),
            LxMapper.folder_vod("favorite_artists", {}, "收藏歌手", "", "%s 位" % len(favorites["artists"]), circle=True),
            LxMapper.folder_vod("user_lists", {}, "自建歌单", "", "%s 个" % len(favorites["user_lists"])),
        ]
        if favorites["error"]:
            items.append(LxMapper.action_vod("收藏登录失败", {
                "actionId": "lx_connection_settings", "type": "multiInput",
                "title": "修正 lxserver 登录信息", "msg": favorites["error"],
                "input": self._settings_inputs(),
            }, "点击修改连接设置"))
        return self._page_result(items, 1, len(items), len(items))

    def _search_root(self):
        source = self.search_source or self.config.get("source") or "kw"
        source_name = SOURCE_NAMES.get(source, source)

        search_input = LxMapper.action_vod(
            f"🔍 输入关键词搜索 ({source_name})",
            {
                "actionId": "lx_song_search",
                "type": "multiInput",
                "title": "搜索歌曲",
                "msg": f"当前平台：{source_name}，输入关键词搜索",
                "input": [
                    {
                        "id": "keyword",
                        "name": "关键词",
                        "tip": "例如：周杰伦、晴天、七里香",
                        "value": self.search_keyword or "",
                    }
                ],
            },
            f"当前平台：{source_name}，点击输入搜索词",
            ICON_SEARCH
        )

        items = [search_input]

        if self.search_keyword:
            result_items = self._do_comprehensive_search(self.search_keyword, source)
            if result_items:
                items.extend(result_items)
            else:
                items.append({
                    "vod_id": "lx_no_result",
                    "vod_name": f"😅 在 {source_name} 未找到相关结果",
                    "vod_remarks": "提示：可以切换平台重新搜索",
                    "vod_tag": "action",
                })
            items.extend(self._get_hot_search_items(source))
        else:
            items.extend(self._get_hot_search_items(source))

        return self._page_result(items, 1, max(len(items), 1), len(items))

    def _do_comprehensive_search(self, keyword, source):
        items = []
        try:
            result = self.client.search(source, keyword, "song", 1, 15)
            if result and isinstance(result, list):
                for item in result[:15]:
                    if isinstance(item, dict):
                        item["source"] = source
                    vod = LxMapper.song_vod(item, source, self.config)
                    if vod: items.append(vod)
                if len(result) > 15:
                    items.append(LxMapper.folder_vod(
                        "keyword", {"keyword": keyword, "source": source, "type": "song"},
                        f"🎵 查看更多歌曲...", "", f"共 {len(result)} 首"
                    ))
        except LxClientError:
            pass

        try:
            result = self.client.playlist_search(source, keyword, 1)
            raw_items = self._extract_list(result)
            if raw_items:
                items.append({
                    "vod_id": "lx_playlist_sep",
                    "vod_name": "📋 相关歌单",
                    "vod_remarks": f"找到 {len(raw_items)} 个歌单",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in raw_items[:10]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.playlist_vod(item, source))
        except LxClientError:
            pass

        try:
            result = self.client.search(source, keyword, "album", 1, 8)
            if result and isinstance(result, list):
                items.append({
                    "vod_id": "lx_album_sep",
                    "vod_name": "💿 相关专辑",
                    "vod_remarks": f"找到 {len(result)} 张专辑",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in result[:8]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.album_vod(item, source))
        except LxClientError:
            pass

        try:
            result = self.client.search(source, keyword, "singer", 1, 8)
            if result and isinstance(result, list):
                items.append({
                    "vod_id": "lx_singer_sep",
                    "vod_name": "🎤 相关歌手",
                    "vod_remarks": f"找到 {len(result)} 位歌手",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in result[:8]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.artist_vod(item, source))
        except LxClientError:
            pass

        return items

    def _get_hot_search_items(self, source):
        items = []
        try:
            data = self.client.hot_search(source)
            hot_items = data.get("list") if isinstance(data, dict) else data
            if isinstance(hot_items, list):
                source_name = SOURCE_NAMES.get(source, source)
                items.append({
                    "vod_id": "lx_hot_title",
                    "vod_name": f"🔥 热门搜索 [{source_name}]",
                    "vod_remarks": "点击关键词快速搜索",
                    "vod_pic": ICON_HOT_TITLE,
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })

                for item in hot_items[:30]:
                    keyword = item if isinstance(item, str) else LxMapper.first(item, ["keyword", "searchWord", "word", "name"])
                    if not keyword:
                        continue

                    pic = ""
                    try:
                        songs = self.client.search(source, str(keyword), "song", 1, 1)
                        if songs and isinstance(songs, list):
                            raw_song = songs[0]
                            if isinstance(raw_song, dict):
                                raw_song["source"] = source
                                song = LxMapper.song(raw_song, source, self.config)
                                if song: pic = song.get("img") or ""
                    except Exception:
                        pass

                    items.append(LxMapper.folder_vod(
                        "keyword",
                        {"keyword": str(keyword), "source": source},
                        str(keyword),
                        pic,
                        f"在 {source_name} 搜索"
                    ))
        except LxClientError:
            pass
        return items

    def _account_root(self):
        username = self.client.username
        download_folder = str(self.config.get("download_folder") or "").strip()
        download_quality = str(self.config.get("download_quality") or "320k")
        quality_name = QUALITY_NAMES.get(download_quality, download_quality)

        download_type = str(self.config.get("download_type") or "all")
        download_type_names = {
            "music": "单音乐",
            "lyric": "单歌词",
            "cover": "单封面",
            "all": "音乐+歌词+封面",
        }
        download_type_name = download_type_names.get(download_type, "音乐+歌词+封面")

        word_lyrics_name = "开启" if self.config.get("word_lyrics", True) else "关闭"
        translation_name = "开启" if self.config.get("lyric_translation", False) else "关闭"

        items = [
            LxMapper.action_vod("当前用户：%s" % (username or "未登录"), {
                "actionId": "lx_account",
            }, "点击后可切换用户或退出当前用户"),
            LxMapper.action_vod("下载文件夹：%s" % (download_folder or "未设置"), {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "设置下载文件夹",
                "msg": "选择歌曲下载保存位置",
                "input": [
                    {"id": "download_folder", "name": "下载文件夹", "tip": "选择文件夹", "value": download_folder, "selectData": "[folder]"},
                ],
            }, "点击设置下载文件夹"),
            LxMapper.action_vod("下载音质：%s" % quality_name, {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "设置下载音质",
                "msg": "选择下载歌曲的音质",
                "input": [
                    {"id": "download_quality", "name": "下载音质", "value": download_quality, "selectData": "母带:=master,无损:=flac,Hi-Res:=flac24bit,高品:=320k,标准:=128k"},
                ],
            }, "点击设置下载音质"),
            LxMapper.action_vod("下载类型：%s" % download_type_name, {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "设置下载类型",
                "msg": "选择要下载的内容类型",
                "input": [
                    {"id": "download_type", "name": "下载类型", "value": download_type, "selectData": "单音乐:=music,单歌词:=lyric,单封面:=cover,音乐+歌词+封面:=all"},
                ],
            }, "点击设置下载类型"),
            LxMapper.action_vod("逐字歌词：%s" % word_lyrics_name, {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "设置逐字歌词",
                "msg": "开启后优先显示逐字歌词；关闭后显示普通逐行歌词",
                "input": [
                    {"id": "word_lyrics", "name": "逐字歌词", "value": "true" if self.config.get("word_lyrics", True) else "false", "selectData": "开启:=true,关闭:=false"},
                ],
            }, "点击设置逐字歌词开关"),
            LxMapper.action_vod("歌词翻译：%s" % translation_name, {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "设置歌词翻译",
                "msg": "开启后若有翻译，会按时间戳独立成行插入",
                "input": [
                    {"id": "lyric_translation", "name": "歌词翻译", "value": "true" if self.config.get("lyric_translation", False) else "false", "selectData": "开启:=true,关闭:=false"},
                ],
            }, "点击设置歌词翻译开关"),
        ]
        
        if username:
            items.append(LxMapper.action_vod("退出当前用户", {
                "actionId": "lx_account",
                "value": {"menu": LxMapper.pack("account_command", {"op": "logout"})},
            }, "仅清除本脚本保存的登录信息"))
        else:
            items.append(LxMapper.action_vod("登录用户", {
                "actionId": "lx_connection_settings",
                "type": "multiInput",
                "title": "登录 lxserver 用户",
                "msg": "填写用户名和密码后保存。",
                "input": self._settings_inputs(),
            }, "登录后可读取个人收藏"))
        return self._page_result(items, 1, len(items), len(items))

    def _artist_root(self, artist_vod):
        ref = LxMapper.unpack(artist_vod.get("vod_id")) or {"data": {}}
        data = ref.get("data") or {}
        items = [
            LxMapper.folder_vod("artist_songs", dict(data, order="hot"), "热门歌曲", data.get("pic", ""), data.get("name", "")),
            LxMapper.folder_vod("artist_albums", data, "歌手专辑", data.get("pic", ""), data.get("name", "")),
        ]
        return self._page_result(items, 1, len(items), len(items))

    def _custom_category_entries(self):
        entries = []
        for index, category in enumerate(self.config.get("custom_categories") or []):
            name = str(category.get("name") or "").strip()
            if not name:
                continue
            wy_tag = str(category.get("wy_tag") or "").strip()
            search = str(category.get("search") or "").strip()
            remarks = "网易标签: %s · 搜索: %s" % (wy_tag or "无", search or name)
            config = {
                "actionId": "lx_category_operation",
                "type": "menu",
                "title": name,
                "selectedIndex": 0,
                "option": [
                    {"name": "上移", "action": LxMapper.pack("category_command", {"op": "up", "index": index})},
                    {"name": "下移", "action": LxMapper.pack("category_command", {"op": "down", "index": index})},
                    {"name": "删除", "action": LxMapper.pack("category_command", {"op": "delete", "index": index})},
                ],
            }
            entries.append(LxMapper.action_vod(name, config, remarks))
        return entries

    def _source_category(self):
        sources = self.client.source_list()
        items = []
        items.append(LxMapper.action_vod("新增自定义分类", {
            "actionId": "lx_add_category",
            "type": "multiInput",
            "title": "新增自定义分类",
            "msg": "填写后点确定即可保存，分类会出现在分类页。网易标签可留空，留空则用搜索关键词。",
            "input": [
                {"id": "name", "name": "分类名称", "tip": "例如：张玮伽", "value": ""},
                {"id": "wy_tag", "name": "网易标签", "tip": "可留空；留空则用搜索关键词", "value": ""},
                {"id": "search", "name": "搜索关键词", "tip": "例如：张玮伽", "value": ""},
            ],
        }, "自定义歌手、国风、DJ 等分类"))
        items.extend(self._custom_category_entries())
        items.append(LxMapper.action_vod("批量导入音源文件夹", {
            "actionId": "lx_import_folder",
            "type": "multiInput",
            "title": "批量导入音源文件夹",
            "msg": "默认允许不安全 VM。同名音源按下方选择执行覆盖或跳过。上传成功后自动启用。",
            "input": [
                {"id": "folder", "name": "文件夹路径", "tip": "例如 " + DEFAULT_SOURCE_FOLDER,
                 "value": str(self.config.get("source_folder") or DEFAULT_SOURCE_FOLDER)},
                {"id": "unsafe", "name": "允许不安全 VM", "tip": "默认是", "value": "是", "selectData": "否:=否,是:=是"},
                {"id": "conflict", "name": "同名音源", "value": "覆盖" if self.config.get("conflict_mode") == "overwrite" else "跳过",
                 "selectData": "跳过:=skip,覆盖:=overwrite"},
            ],
        }, "自动递归扫描目录下的 .js"))
        items.append(LxMapper.action_vod("从 URL 导入音源", {
            "actionId": "lx_import_url",
            "type": "multiInput",
            "title": "从 URL 导入音源",
            "msg": "支持 http/https，多个 URL 换行分隔。默认允许不安全 VM，同名音源可选择覆盖或跳过，上传后自动启用。",
            "input": [
                {"id": "urls", "name": "音源 URL", "tip": "每行一个，支持 .js 链接", "value": ""},
                {"id": "unsafe", "name": "允许不安全 VM", "tip": "默认是", "value": "是", "selectData": "否:=否,是:=是"},
                {"id": "conflict", "name": "同名音源", "value": "覆盖" if self.config.get("conflict_mode") == "overwrite" else "跳过",
                 "selectData": "跳过:=skip,覆盖:=overwrite"},
            ],
        }, "支持远程 JS 音源链接"))
        items.append(LxMapper.action_vod("导入新的 JS 音源", {
            "actionId": "lx_import_source",
            "type": "multiInput",
            "title": "导入 JS 音源",
            "msg": "选择文件后先校验，再上传到当前用户空间。",
            "input": [
                {"id": "file", "name": "JS 音源文件", "tip": "请选择 .js 文件", "value": "", "selectData": "[file]"},
                {"id": "unsafe", "name": "允许不安全 VM", "value": "否", "selectData": "否:=否,是:=是"},
            ],
        }, "支持文件选择器"))
        
        # --- 新增：过滤设置 ---
        items.append(LxMapper.action_vod("屏蔽域名 (失效音源)", {
            "actionId": "lx_connection_settings",
            "type": "multiInput",
            "title": "设置屏蔽域名",
            "msg": "如果某些音源的播放域名失效或不想使用，可以填在这里，多个用英文逗号隔开。",
            "input": [
                {"id": "block_domains", "name": "域名列表", "tip": "例如: kuwo.cn,qq.com", "value": str(self.config.get("block_domains") or "")},
            ],
        }, "过滤掉不想使用的音频服务器域名"))
        items.append(LxMapper.action_vod("屏蔽歌曲名 (不爱听的歌)", {
            "actionId": "lx_connection_settings",
            "type": "multiInput",
            "title": "设置屏蔽歌曲名",
            "msg": "包含以下关键词的歌曲将被直接忽略，多个用英文逗号隔开。",
            "input": [
                {"id": "block_names", "name": "名字列表", "tip": "例如: 消愁,XXX", "value": str(self.config.get("block_names") or "")},
            ],
        }, "过滤掉不想听的歌"))

        for source in sources:
            source_id = str(source.get("id") or "")
            owner = str(source.get("owner") or self.client.username or "open")
            enabled = bool(source.get("enabled"))
            status = str(source.get("status") or ("success" if enabled else "disabled"))
            supported = source.get("supportedSources") if isinstance(source.get("supportedSources"), list) else []
            command = lambda op, sid=source_id, own=owner: LxMapper.pack("source_command", {"op": op, "id": sid, "owner": own})
            config = {
                "actionId": "lx_source_operation",
                "type": "menu",
                "title": str(source.get("name") or source_id),
                "selectedIndex": 0,
                "option": [
                    {"name": "停用" if enabled else "启用", "action": command("disable" if enabled else "enable")},
                    {"name": "上移", "action": command("up")},
                    {"name": "下移", "action": command("down")},
                    {"name": "删除（不可恢复）", "action": command("delete")},
                ],
            }
            remarks = "%s · %s · %s" % (
                "已启用" if enabled else "已停用",
                status,
                "/".join(supported) if supported else "未识别平台",
            )
            items.append(LxMapper.action_vod(str(source.get("name") or source_id), config, remarks))
        return self._page_result(items, 1, max(len(items), 1), len(items))

    def _local_songs_root(self, delete_mode=False):
        download_folder = str(self.config.get("download_folder") or "").strip()

        if not download_folder:
            return self._page_result([{
                "vod_id": "lx_no_folder",
                "vod_name": "📁 请先设置下载文件夹",
                "vod_remarks": "点击下方「设置下载文件夹」",
                "vod_tag": "action",
            }, {
                "vod_id": json.dumps({
                    "actionId": "lx_connection_settings",
                    "type": "multiInput",
                    "title": "设置下载文件夹",
                    "msg": "选择歌曲下载保存位置",
                    "input": [
                        {"id": "download_folder", "name": "下载文件夹", "tip": "选择文件夹", "value": "", "selectData": "[folder]"},
                    ],
                }, ensure_ascii=False),
                "vod_name": "⚙️ 设置下载文件夹",
                "vod_remarks": "点击选择文件夹",
                "vod_tag": "action",
            }], 1, 2, 2)

        if not os.path.exists(download_folder):
            return self._page_result([{
                "vod_id": "lx_folder_not_exist",
                "vod_name": "❌ 文件夹不存在",
                "vod_remarks": f"请检查路径: {download_folder}",
                "vod_tag": "action",
            }], 1, 1, 1)

        music_extensions = {'.mp3', '.flac', '.wav', '.m4a', '.aac', '.ogg', '.wma', '.ape'}
        image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
        lyric_extensions = {'.lrc', '.txt'}

        songs = []
        files_dict = {}

        try:
            for file in os.listdir(download_folder):
                file_path = os.path.join(download_folder, file)
                if os.path.isdir(file_path):
                    continue
                base_name = os.path.splitext(file)[0]
                ext = os.path.splitext(file)[1].lower()
                key = base_name

                if key not in files_dict:
                    files_dict[key] = {
                        "music": None,
                        "cover": None,
                        "lyric": None,
                        "base_name": base_name,
                        "file_name": file
                    }

                if ext in music_extensions:
                    files_dict[key]["music"] = file_path
                    files_dict[key]["ext"] = ext
                elif ext in image_extensions:
                    files_dict[key]["cover"] = file_path
                elif ext in lyric_extensions:
                    files_dict[key]["lyric"] = file_path

            for key, info in files_dict.items():
                if info["music"]:
                    file_path = info["music"]
                    ext = info.get("ext", os.path.splitext(file_path)[1].lower())
                    base_name = info.get("base_name", os.path.splitext(os.path.basename(file_path))[0])

                    name_parts = base_name.split(' - ')
                    if len(name_parts) >= 2:
                        song_name = name_parts[0].strip()
                        singer_name = name_parts[1].strip()
                    elif base_name.count(' - ') >= 1:
                        parts = base_name.split(' - ')
                        song_name = parts[0].strip()
                        singer_name = ' - '.join(parts[1:]).strip()
                    else:
                        song_name = base_name
                        singer_name = "本地歌曲"

                    lyric_text = ""
                    if info["lyric"]:
                        try:
                            with open(info["lyric"], "r", encoding="utf-8") as f:
                                lyric_text = f.read()
                        except:
                            pass

                    song = {
                        "source": "local",
                        "name": song_name,
                        "singer": singer_name,
                        "file_path": file_path,
                        "cover_path": info["cover"] or "",
                        "lyric_path": info["lyric"] or "",
                        "lyric_text": lyric_text,
                        "file_name": info.get("file_name", os.path.basename(file_path)),
                        "ext": ext,
                        "size": os.path.getsize(file_path),
                        "modified": os.path.getmtime(file_path),
                        "base_name": base_name,
                        "download_folder": download_folder,
                    }
                    songs.append(song)

        except Exception as e:
            return self._page_result([{
                "vod_id": "lx_scan_error",
                "vod_name": "❌ 扫描文件夹失败",
                "vod_remarks": str(e),
                "vod_tag": "action",
            }], 1, 1, 1)

        songs.sort(key=lambda x: x.get("modified", 0), reverse=True)

        items = []
        for song in songs[:500]:
            cover_pic = song.get("cover_path", "")
            if cover_pic and os.path.exists(cover_pic):
                cover_pic = "file://" + cover_pic

            remarks = f"{song['singer']} · {song['ext'].upper()} · {self._format_size(song['size'])}"

            if delete_mode:
                encoded_path = base64.urlsafe_b64encode(song["file_path"].encode()).decode().rstrip("=")
                item = {
                    "vod_id": f"lx_delete_song_{encoded_path}",
                    "vod_name": f"🗑️ {song['name']}",
                    "vod_pic": cover_pic,
                    "vod_remarks": f"点击删除 · {remarks}",
                    "vod_actor": song["singer"],
                    "vod_content": f"文件路径: {song['file_path']}",
                    "vod_tag": "action",
                    "style": {"type": "rect", "ratio": 1.0},
                }
            else:
                item = {
                    "vod_id": LxMapper.pack("local_song", song),
                    "vod_name": song["name"],
                    "vod_pic": cover_pic,
                    "vod_remarks": remarks,
                    "vod_actor": song["singer"],
                    "vod_content": f"文件路径: {song['file_path']}",
                    "vod_player": "music",
                    "style": {"type": "rect", "ratio": 1.0},
                }

            items.append(item)

        if items:
            mode_text = "🗑️ 删除模式 (点击歌曲直接删除)" if delete_mode else "🎵 浏览模式 (点击歌曲播放)"
            items.insert(0, {
                "vod_id": "lx_local_stats",
                "vod_name": f"📁 共 {len(items)-1} 首本地歌曲",
                "vod_remarks": f"{mode_text} · {download_folder}",
                "vod_pic": ICON_LOCAL_STATS,
                "vod_tag": "folder",
                "cate": {"land": 1, "ratio": 1.78},
            })

        return self._page_result(items, 1, max(len(items), 1), len(items))

    def _format_size(self, size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f}{unit}"
            size /= 1024.0
        return f"{size:.1f}TB"

    def _delete_local_song_by_path(self, file_path):
        if not file_path or not os.path.exists(file_path):
            return {
                "action": {"actionId": "__refresh_list__"},
                "toast": "❌ 文件不存在",
            }

        dir_path = os.path.dirname(file_path)
        base_name = os.path.splitext(os.path.basename(file_path))[0]

        deleted_files = []
        failed_files = []

        try:
            os.remove(file_path)
            deleted_files.append(os.path.basename(file_path))
        except Exception as e:
            failed_files.append(f"{os.path.basename(file_path)}: {str(e)}")

        cover_exts = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']
        for ext in cover_exts:
            cover_path = os.path.join(dir_path, base_name + ext)
            if os.path.exists(cover_path):
                try:
                    os.remove(cover_path)
                    deleted_files.append(os.path.basename(cover_path))
                except:
                    pass
            cover_path_upper = os.path.join(dir_path, base_name + ext.upper())
            if os.path.exists(cover_path_upper):
                try:
                    os.remove(cover_path_upper)
                    deleted_files.append(os.path.basename(cover_path_upper))
                except:
                    pass

        lyric_path = os.path.join(dir_path, base_name + '.lrc')
        if os.path.exists(lyric_path):
            try:
                os.remove(lyric_path)
                deleted_files.append(os.path.basename(lyric_path))
            except:
                pass
        lyric_path_upper = os.path.join(dir_path, base_name + '.LRC')
        if os.path.exists(lyric_path_upper):
            try:
                os.remove(lyric_path_upper)
                deleted_files.append(os.path.basename(lyric_path_upper))
            except:
                pass

        if deleted_files:
            msg = f"✅ 已删除: {', '.join(deleted_files)}"
        else:
            msg = f"❌ 删除失败: {', '.join(failed_files)}"

        return {
            "action": {"actionId": "__refresh_list__"},
            "toast": msg,
        }

    def detailContent(self, ids):
        if isinstance(ids, (list, tuple)):
            ids = ids[0] if ids else ""
        item_id = str(ids or "").split(",", 1)[0]

        if item_id.startswith("lx_delete_song_"):
            return self._action_delete_local_song(item_id)

        ref = LxMapper.unpack(item_id)
        if not ref:
            return {"list": []}
        # 宿主对 folder 型条目可能走 detailContent
        kind = ref["kind"]
        data = ref["data"]

        if kind == "local_song":
            song = data
            file_path = song.get("file_path", "")
            cover_path = song.get("cover_path", "")
            lyric_text = song.get("lyric_text", "")

            if not file_path or not os.path.exists(file_path):
                return {"list": [{
                    "vod_id": item_id,
                    "vod_name": "❌ 文件不存在",
                    "vod_remarks": "请检查文件是否已被删除或移动",
                    "vod_player": "music",
                }]}

            cover_pic = cover_path if cover_path else ""
            if cover_pic and os.path.exists(cover_pic):
                cover_pic = "file://" + cover_pic

            return {"list": [{
                "vod_id": item_id,
                "vod_name": song.get("name", "未知歌曲"),
                "vod_pic": cover_pic,
                "vod_remarks": f"{song.get('singer', '本地歌曲')} · {song.get('ext', '').upper()} · {self._format_size(song.get('size', 0))}",
                "vod_actor": song.get("singer", "本地歌曲"),
                "vod_content": f"文件路径: {file_path}",
                "vod_play_from": "本地播放",
                "vod_play_url": f"本地歌曲${item_id}",
                "vod_player": "music",
                "vod_lrc": self._format_lyrics(lyric_text),
            }]}

        if kind == "song":
            song = LxMapper.song(data, config=self.config)
            if not song: return {"list": []}
            songs = [song]
            context = song.get("_context")

            if context and context.get("kind") == "chart":
                try:
                    result = self.client.leaderboard_list(context.get("source"), context.get("id"), 1)
                    raw_list = self._extract_list(result)
                    if raw_list:
                        seen, ordered = set(), []
                        for raw in raw_list:
                            ctx_song = LxMapper.song(raw, context.get("source"), self.config)
                            if not ctx_song: continue
                            key = (ctx_song.get("source"), ctx_song.get("songmid"))
                            if not all(key) or key in seen:
                                continue
                            seen.add(key)
                            ordered.append(ctx_song)
                        cur_key = (song.get("source"), song.get("songmid"))
                        if ordered and cur_key in seen:
                            ordered.sort(key=lambda s: 0 if (s.get("source"), s.get("songmid")) == cur_key else 1)
                            songs = ordered
                        elif ordered:
                            songs = [song] + ordered
                except LxClientError:
                    pass

            detail = LxMapper.music_detail({
                "id": item_id,
                "name": song["name"],
                "pic": song["img"],
                "singer": song["singer"],
                "remarks": " · ".join(item for item in (song["singer"], song["albumName"]) if item),
                "source": song["source"],
            }, songs, self.config)
            return {"list": [detail]}

        if kind == "chart_detail":
            chart_source = data.get("source") or self.config.get("source") or "kw"
            songs = self._collect_chart(chart_source, data.get("id"))
            start_index = int(data.get("start_index") or 0)
            detail = LxMapper.music_detail({
                "id": item_id,
                "name": data.get("name") or "榜单",
                "pic": data.get("pic"),
                "remarks": "%s 首歌曲" % len(songs),
                "source": chart_source,
            }, songs, self.config, start_index=start_index)
            return {"list": [detail]}

        if kind == "playlist":
            songs = self._collect_playlist(data)
            detail = LxMapper.music_detail({
                "id": item_id,
                "name": data.get("name"),
                "pic": data.get("pic"),
                "singer": data.get("author"),
                "remarks": "%s 首歌曲" % len(songs),
                "content": data.get("desc"),
                "source": data.get("source"),
            }, songs, self.config)
            return {"list": [detail]}

        if kind == "album":
            songs = self._collect_album(data)
            detail = LxMapper.music_detail({
                "id": item_id,
                "name": data.get("name"),
                "pic": data.get("pic"),
                "singer": data.get("singer"),
                "remarks": "%s 首歌曲" % len(songs),
                "source": data.get("source"),
            }, songs, self.config)
            return {"list": [detail]}

        if kind == "local_playlist":
            favorites = self._favorites()
            playlist = next((item for item in favorites["user_lists"] if str(item.get("id")) == str(data.get("id"))), None)
            songs = []
            if isinstance(playlist, dict):
                for key in ("list", "songs", "songList", "tracks"):
                    if isinstance(playlist.get(key), list):
                        songs = playlist[key]
                        break
            detail = LxMapper.music_detail({
                "id": item_id,
                "name": data.get("name"),
                "remarks": "%s 首歌曲" % len(songs),
            }, songs, self.config)
            return {"list": [detail]}

    def _collect_playlist(self, data):
        songs = []
        max_pages = 100
        max_songs = 5000
        source = data.get("source")
        for page in range(1, max_pages + 1):
            result = self.client.playlist_detail(source, data.get("id"), page)
            page_items = self._extract_list(result)
            songs.extend(page_items)
            total = result.get("total", 0) if isinstance(result, dict) else 0
            limit = result.get("limit", len(page_items)) if isinstance(result, dict) else len(page_items)
            if source == "tx" or not page_items or len(songs) >= max_songs:
                break
            if total and len(songs) >= int(total):
                break
            if limit and len(page_items) < int(limit):
                break
        return songs[:max_songs]

    def _collect_chart(self, source, board_id, start=0, need=None):
        songs = []
        max_pages = 100
        target = need or 5000
        for page in range(1, max_pages + 1):
            result = self.client.leaderboard_list(source, board_id, page)
            page_items = self._extract_list(result)
            if not page_items:
                break
            songs.extend(page_items)
            total = result.get("total", 0) if isinstance(result, dict) else 0
            limit = result.get("limit", len(page_items)) if isinstance(result, dict) else len(page_items)
            if len(songs) >= start + target:
                break
            if total and len(songs) >= int(total):
                break
            if limit and len(page_items) < int(limit):
                break
        return songs[:max(start + target, target)]

    def _collect_album(self, data):
        try:
            result = self.client.album_songs(data.get("source"), data.get("id"))
            songs = self._extract_list(result)
            if songs:
                return songs[:5000]
        except LxClientError:
            pass
        keyword = " ".join(x for x in (str(data.get("name") or ""),
                                       str(data.get("singer") or "")) if x)
        fallback_source = data.get("source") if data.get("source") in SOURCE_NAMES else str(self.config.get("source") or "kw")
        songs = self.client.search(fallback_source, keyword, "song", 1, 20)
        album_name = str(data.get("name") or "")
        matched = [item for item in songs
                   if LxMapper.song(item, fallback_source).get("albumName") == album_name]
        return matched or songs

    def searchContent(self, key, quick, pg="1"):
        page = self._page_number(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return self._page_result([], page)

        search_type = "song"
        for prefix, target in (("歌曲:", "song"), ("歌曲：", "song"), ("歌手:", "singer"), ("歌手：", "singer"),
                               ("专辑:", "album"), ("专辑：", "album"), ("歌单:", "playlist"), ("歌单：", "playlist")):
            if keyword.startswith(prefix):
                keyword = keyword[len(prefix):].strip()
                search_type = target
                break

        quick_search = quick is True or str(quick).lower() in ("1", "true", "yes", "quick")
        search_source = self.search_source or self.config.get("source") or "kw"

        if not quick_search:
            return self._comprehensive_search_result(keyword, search_source, page)

        sources = [search_source]
        items = []

        if search_type == "singer":
            for source in sources:
                try:
                    result = self.client.search(source, keyword, "singer", page, 20)
                    if result:
                        for item in result:
                            if isinstance(item, dict):
                                item["source"] = source
                        items.extend(LxMapper.artist_vod(item, source) for item in result)
                except LxClientError:
                    continue
        elif search_type == "album":
            for source in sources:
                try:
                    result = self.client.search(source, keyword, "album", page, 20)
                    if result:
                        for item in result:
                            if isinstance(item, dict):
                                item["source"] = source
                        items.extend(LxMapper.album_vod(item, source) for item in result)
                except LxClientError:
                    continue
        elif search_type == "playlist":
            for source in sources:
                try:
                    result = self.client.playlist_search(source, keyword, page)
                    raw_items = self._extract_list(result)
                    if raw_items:
                        for item in raw_items:
                            if isinstance(item, dict):
                                item["source"] = source
                        items.extend(LxMapper.playlist_vod(item, source) for item in raw_items)
                except LxClientError:
                    continue
        else:
            for source in sources:
                try:
                    result = self.client.search(source, keyword, "song", page, 30)
                    if result and isinstance(result, list):
                        for item in result:
                            if isinstance(item, dict):
                                item["source"] = source
                        items.extend(LxMapper.song_vod(item, source, self.config) for item in result if LxMapper.song_vod(item, source, self.config))
                except LxClientError:
                    continue

        return {"list": items, "page": page, "pagecount": page + 1 if items else page, "limit": 30, "total": len(items)}

    def _comprehensive_search_result(self, keyword, source, page):
        items = []

        try:
            result = self.client.search(source, keyword, "song", page, 20)
            if result and isinstance(result, list):
                for item in result[:20]:
                    if isinstance(item, dict):
                        item["source"] = source
                    vod = LxMapper.song_vod(item, source, self.config)
                    if vod: items.append(vod)
        except LxClientError:
            pass

        try:
            result = self.client.playlist_search(source, keyword, page)
            raw_items = self._extract_list(result)
            if raw_items:
                items.append({
                    "vod_id": "lx_playlist_sep",
                    "vod_name": "📋 相关歌单",
                    "vod_remarks": f"找到 {len(raw_items)} 个歌单",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in raw_items[:10]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.playlist_vod(item, source))
        except LxClientError:
            pass

        try:
            result = self.client.search(source, keyword, "album", page, 8)
            if result and isinstance(result, list):
                items.append({
                    "vod_id": "lx_album_sep",
                    "vod_name": "💿 相关专辑",
                    "vod_remarks": f"找到 {len(result)} 张专辑",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in result[:8]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.album_vod(item, source))
        except LxClientError:
            pass

        try:
            result = self.client.search(source, keyword, "singer", page, 8)
            if result and isinstance(result, list):
                items.append({
                    "vod_id": "lx_singer_sep",
                    "vod_name": "🎤 相关歌手",
                    "vod_remarks": f"找到 {len(result)} 位歌手",
                    "vod_tag": "folder",
                    "cate": {"land": 1, "ratio": 1.78},
                })
                for item in result[:8]:
                    if isinstance(item, dict):
                        item["source"] = source
                    items.append(LxMapper.artist_vod(item, source))
        except LxClientError:
            pass

        if not items:
            items.append({
                "vod_id": "lx_no_result",
                "vod_name": f"😅 在 {SOURCE_NAMES.get(source, source)} 未找到相关结果",
                "vod_remarks": "提示：可以切换平台重新搜索",
                "vod_tag": "action",
            })

        return {"list": items, "page": page, "pagecount": page + 1 if items else page, "limit": 30, "total": len(items)}

    def _download_file(self, url, path, headers=None):
        try:
            download_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "*/*",
                "Accept-Encoding": "gzip, deflate, br",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Connection": "keep-alive",
                "Referer": "http://www.kuwo.cn/",
                "Origin": "http://www.kuwo.cn",
            }
            if headers and isinstance(headers, dict):
                download_headers.update(headers)

            response = requests.get(url, headers=download_headers, stream=True, timeout=60, verify=False)
            response.raise_for_status()

            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0

            with open(path, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)

            if total_size > 0 and downloaded < total_size:
                raise Exception("下载不完整")

            return True
        except Exception as e:
            raise Exception("下载失败: %s" % str(e))

    def _clean_filename(self, name):
        if not name:
            return "未知"
        return re.sub(r'[\\/*?:"<>|]', '', str(name).strip()) or "未知"

    def _download_song(self, song, quality=None):
        download_folder = str(self.config.get("download_folder") or "").strip()
        if not download_folder:
            return {"parse": 0, "url": "", "msg": "请先在「用户账号」中设置下载文件夹"}

        try:
            os.makedirs(download_folder, exist_ok=True)
        except Exception as e:
            return {"parse": 0, "url": "", "msg": "创建文件夹失败: %s" % str(e)}

        download_type = str(self.config.get("download_type") or "all")
        want_music = download_type in ("music", "all")
        want_lyric = download_type in ("lyric", "all")
        want_cover = download_type in ("cover", "all")

        singer_name = self._clean_filename(song.get("singer", "未知歌手"))
        song_name = self._clean_filename(song.get("name", "未知歌曲"))
        base_name = f"{song_name} - {singer_name}"

        downloaded = []
        errors = []

        audio_url = None

        if want_music:
            if not quality:
                quality = str(self.config.get("download_quality") or "320k")

            audio_ext = "mp3"
            audio_headers = {}

            # 下载音质取不到时逐档回落（母带 -> 无损 -> 高品），
            # 不直接失败；quality 变量同步为实际下载音质。
            for attempt_quality in [quality] + [item for item in ("flac", "320k") if item != quality]:
                try:
                    result = self.client.music_url(song, attempt_quality)
                except Exception:
                    continue
                if result and result.get("url"):
                    audio_url = result.get("url")
                    quality = attempt_quality
                    url_path = audio_url.split('?')[0]
                    if '.flac' in url_path.lower():
                        audio_ext = "flac"
                    elif '.mp3' in url_path.lower():
                        audio_ext = "mp3"
                    elif '.m4a' in url_path.lower():
                        audio_ext = "m4a"
                    elif '.wav' in url_path.lower():
                        audio_ext = "wav"
                    else:
                        audio_ext = "mp3"
                    if result.get("header"):
                        audio_headers = result.get("header")
                    break

            if audio_url:
                try:
                    audio_path = os.path.join(download_folder, f"{base_name}.{audio_ext}")
                    self._download_file(audio_url, audio_path, audio_headers)
                    downloaded.append("歌曲(%s)" % quality)
                except Exception as e:
                    errors.append("歌曲下载失败: %s" % str(e))
                    try:
                        audio_path = os.path.join(download_folder, f"{base_name}.{audio_ext}")
                        self._download_file(audio_url, audio_path, None)
                        downloaded.append("歌曲(%s)(重试成功)" % quality)
                    except Exception as e2:
                        errors.append("歌曲下载重试失败: %s" % str(e2))
            else:
                errors.append("未找到可用的歌曲播放地址")

        if want_cover:
            img_url = song.get("img") or song.get("picUrl") or ""
            if img_url:
                try:
                    img_path = os.path.join(download_folder, f"{base_name}.jpg")
                    self._download_file(img_url, img_path)
                    downloaded.append("封面")
                except Exception as e:
                    errors.append("封面下载失败: %s" % str(e))

        if want_lyric:
            try:
                lyric_data = self.client.lyric(song)
                lyric_text = self._format_lyrics(lyric_data)
                if lyric_text:
                    lrc_path = os.path.join(download_folder, f"{base_name}.lrc")
                    with open(lrc_path, "w", encoding="utf-8") as f:
                        f.write(lyric_text)
                    downloaded.append("歌词")
            except Exception as e:
                errors.append("歌词下载失败: %s" % str(e))

        if downloaded:
            msg = "✅ 下载完成: %s" % "、".join(downloaded)
            msg += " → %s" % download_folder
        else:
            msg = "❌ 下载失败"

        if errors:
            msg += "；%s" % "; ".join(errors)

        result = {
            "parse": 0,
            "url": audio_url or "",
            "msg": msg,
            "lrc": "下载完成" if downloaded else "下载失败",
            "artwork": song.get("img") or "",
            "flag": "📥 下载(%s)" % quality,
        }
        try:
            lyric_for_sub = self._format_lyrics(self.client.lyric(song))
            subs = self._build_subs(lyric_for_sub)
            if subs:
                result["subs"] = subs
        except Exception:
            pass
        return result

    @staticmethod
    def _quality_for_song(song, requested, fallback):
        available = set()
        for item in song.get("types") or []:
            if isinstance(item, dict) and item.get("type"):
                available.add(str(item["type"]))
        available.update(str(item) for item in (song.get("_types") or {}).keys())
        # 请求母带但歌曲无母带档时回落无损（不跳到 Hi-Res 冒充）；
        # 其余情况按请求 -> 默认 -> 母带 -> 无损 -> Hi-Res -> 高品 -> 标准。
        if requested == "master" and available and "master" not in available:
            preferred = ["flac", "320k", "128k", fallback]
        else:
            preferred = [requested, fallback, "master", "flac", "flac24bit", "320k", "128k"]
        if not available:
            return next((item for item in preferred if item), "master")
        return next((item for item in preferred if item in available), next(iter(available)))

    @staticmethod
    def _lyric_text(value):
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in ("lyric", "lrc", "rawLrc"):
                if isinstance(value.get(key), str):
                    return value[key]
        return ""

    def _line_lyrics(self, value):
        data = _lx_normalize_lyric_payload(value)
        if isinstance(data, dict):
            text = next((data[key] for key in ('lyric', 'lrc', 'rawLrc')
                         if isinstance(data.get(key), str) and data[key]), '')
            if not text:
                text = data.get('lxlyric') or data.get('klyric') or ''
        else:
            text = data if isinstance(data, str) else ''
        return _lx_line_lyric(text)

    def _format_lyrics_verified(self, value):
        if isinstance(value, dict) and isinstance(value.get('data'), (dict, str)):
            value = value['data']
        original = self._lyric_text(value)
        lx_text = ''
        if isinstance(value, dict):
            original = next((value[key] for key in ('lyric', 'lrc', 'rawLrc')
                             if isinstance(value.get(key), str) and value[key]), '')
            lx_text = next((value.get(key) for key in ('lxlyric', 'klyric')
                            if isinstance(value.get(key), str) and value[key]), '')
        if len(original) + len(lx_text) > 1024 * 1024:
            return original[:1024 * 1024]
        if self.config.get('word_lyrics', True) and lx_text:
            rendered = _lx_word_lyric(lx_text, original or _lx_line_lyric(lx_text))
            if rendered:
                return rendered
        text = original or _lx_line_lyric(lx_text)
        return text if self.config.get('word_lyrics', True) else _lx_line_lyric(text)

    def _extract_translation(self, value):
        data = value
        if isinstance(data, dict) and isinstance(data.get('data'), dict):
            data = data['data']
        if not isinstance(data, dict):
            return ''
        for key in ('tlyric', 'tLyric', 'trans', 'translation'):
            raw = data.get(key)
            if isinstance(raw, dict):
                raw = raw.get('lyric') or raw.get('content') or ''
            if isinstance(raw, str) and raw.strip():
                return raw
        return ''

    def _merge_translation(self, text, translation):
        if not text or not translation:
            return text
        trans_text = _lx_line_lyric(translation)
        if not trans_text.strip():
            return text
        merged = list(dict.fromkeys(text.splitlines() + trans_text.splitlines()))
        metadata, timed = [], []
        for line in merged:
            first = _LX_LINE_TIME.match(line)
            if first:
                ms = (int(first.group(1)) * 60000
                      + int(first.group(2)) * 1000
                      + int((first.group(3) or '').ljust(3, '0')))
                timed.append((ms, line))
            else:
                metadata.append(line)
        timed.sort(key=lambda pair: pair[0])
        return '\n'.join(metadata + [line for _, line in timed])

    def _format_lyrics(self, value):
        value = _lx_normalize_lyric_payload(value)
        if not self.config.get('word_lyrics', True):
            text = self._line_lyrics(value)
        else:
            text = self._format_lyrics_verified(value)

        if self.config.get('lyric_translation') and text:
            translation = self._extract_translation(value)
            if translation:
                text = self._merge_translation(text, translation)
        return text

    # ============ SSA 歌词（绝对坐标精准对齐，逐字覆盖，完美居中） ============

    @staticmethod
    def _ssa_format_time(seconds):
        h = int(seconds // 3600)
        m = int((seconds % 3600) // 60)
        s = int(seconds % 60)
        cs = int((seconds * 100) % 100)
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

    @staticmethod
    def _lrc_to_lines(lrc_text):
        lines = []
        line_pattern = re.compile(r'\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\](.*)')
        word_pattern = re.compile(r'\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]')

        for raw in str(lrc_text or '').split('\n'):
            raw = raw.strip()
            if not raw:
                continue
            m = line_pattern.match(raw)
            if not m:
                continue

            minutes = int(m.group(1))
            seconds = int(m.group(2))
            frac = m.group(3) or '0'
            frac_val = int(frac) / (10 ** len(frac))
            line_start = minutes * 60 + seconds + frac_val
            
            text_body = m.group(4) or ''
            words = []
            
            word_matches = list(word_pattern.finditer(text_body))
            if word_matches:
                # 修复：第一个行内时间戳之前的文字属于本行开头，不能丢
                head_text = text_body[:word_matches[0].start()] if word_matches[0].start() > 0 else ''
                for i, wm in enumerate(word_matches):
                    w_min = int(wm.group(1))
                    w_sec = int(wm.group(2))
                    w_frac = wm.group(3) or '0'
                    w_frac_val = int(w_frac) / (10 ** len(w_frac))
                    w_time = w_min * 60 + w_sec + w_frac_val
                    
                    start_pos = wm.end()
                    end_pos = word_matches[i+1].start() if i+1 < len(word_matches) else len(text_body)
                    word_text = text_body[start_pos:end_pos]
                    
                    if word_text:
                        words.append({'start': w_time, 'text': word_text})

                if head_text:
                    words.insert(0, {'start': line_start, 'text': head_text, 'duration': 5000})
                
                for i in range(len(words)):
                    next_time = words[i+1]['start'] if i+1 < len(words) else line_start + 5.0
                    words[i]['duration'] = max(10, int((next_time - words[i]['start']) * 1000))
            else:
                clean_text = re.sub(r'\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\]', '', text_body).strip()
                if clean_text:
                    words.append({'start': line_start, 'text': clean_text, 'duration': 5000})

            if words:
                lines.append({'start': line_start, 'words': words, 'text': "".join(w['text'] for w in words)})
                
        lines.sort(key=lambda x: x['start'])
        return lines

    def _create_ssa_subtitle(self, lrc_text):
        """使用绝对坐标 \\pos(640,340) 锁定每一层的居中位置，防止行高浮动"""
        lines = self._lrc_to_lines(lrc_text)
        if not lines:
            return ""

        ssa_header = """[Script Info]
ScriptType: v4.00+
Collisions: Normal
PlayResX: 1280
PlayResY: 720
Timer: 100.0000
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: WAITING_TOP2,Roboto,55,&H0000FFFF,&H00808080,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,1,1,2,0,0,180,1
Style: WAITING_TOP1,Roboto,55,&H0000FFFF,&H00808080,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,1,1,2,0,0,260,1
Style: PLAYING_CENTER_GRAY,Roboto,60,&H00808080,&H00808080,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,2,2,0,0,340,1
Style: PLAYING_CENTER_GREEN,Roboto,60,&H0000FF00,&H0000FF00,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,2,2,2,0,0,340,1
Style: PLAYED_BOTTOM1,Roboto,55,&H0000FFFF,&H00808080,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,1,1,2,0,0,420,1
Style: PLAYED_BOTTOM2,Roboto,55,&H0000FFFF,&H00808080,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,1,1,2,0,0,500,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

        events = []
        
        for i in range(len(lines)):
            current = lines[i]
            current_end_time = lines[i + 1]['start'] if i + 1 < len(lines) else current['start'] + 5.0

            wait2 = lines[i + 2] if i + 2 < len(lines) else None
            wait1 = lines[i + 1] if i + 1 < len(lines) else None
            played1 = lines[i - 1] if i - 1 >= 0 else None
            played2 = lines[i - 2] if i - 2 >= 0 else None

            start_str = self._ssa_format_time(current['start'])
            end_str = self._ssa_format_time(current_end_time)

            if wait2:
                events.append(f"Dialogue: 1,{start_str},{end_str},WAITING_TOP2,,0,0,0,,{wait2['text']}")
            if wait1:
                events.append(f"Dialogue: 2,{start_str},{end_str},WAITING_TOP1,,0,0,0,,{wait1['text']}")
            
            # 核心：使用绝对定位 \pos(640,y) 强制每一层锁定在同一中心点
            # 1. 完整行灰色打底（居中原位，作为绿色逐字高亮的底）
            events.append(f"Dialogue: 3,{start_str},{end_str},PLAYING_CENTER_GRAY,,0,0,0,,{{\\pos(640,340)}}{current['text']}")

            # 2. 复制一层灰色整行下移一行（字号 60，340 + 60 = 400）
            #    这一层固定不动、始终是完整当前词，方便照着这行跟唱
            events.append(f"Dialogue: 4,{start_str},{end_str},PLAYING_CENTER_GRAY,,0,0,0,,{{\\pos(640,400)}}{current['text']}")

            # 3. 绿色逐字覆盖（第一版逻辑）：每个事件只渲染「到当前词为止的前缀」，
            #    文本随唱词增长、跟着重新居中 —— 保留这个逐字跳动的感觉
            accumulated_text = ""
            for w in current['words']:
                accumulated_text += w['text']
                w_start_str = self._ssa_format_time(w['start'])
                events.append(f"Dialogue: 5,{w_start_str},{end_str},PLAYING_CENTER_GREEN,,0,0,0,,{{\\pos(640,340)}}{accumulated_text}")

            if played1:
                events.append(f"Dialogue: 6,{start_str},{end_str},PLAYED_BOTTOM1,,0,0,0,,{played1['text']}")
            if played2:
                events.append(f"Dialogue: 7,{start_str},{end_str},PLAYED_BOTTOM2,,0,0,0,,{played2['text']}")

        return ssa_header + "\n".join(events)

    def _build_subs(self, lrc_text):
        if not lrc_text:
            return None
        try:
            ssa = self._create_ssa_subtitle(lrc_text)
            if not ssa:
                return None
            ssa_b64 = base64.b64encode(ssa.encode('utf-8')).decode('utf-8')
            return [{
                "name": "卡拉OK逐字歌词",
                "url": "data:text/x-ssa;base64," + ssa_b64,
                "format": "text/x-ssa",
                "selected": True,
            }]
        except Exception:
            return None

    def playerContent(self, flag, id, vipFlags):
        if isinstance(id, (list, tuple)):
            id = id[0] if id else ""

        ref = LxMapper.unpack(id)
        if not ref:
            return {"parse": 0, "url": "", "msg": "无效的播放参数"}

        kind = ref["kind"]
        data = ref["data"]

        if kind == "local_song":
            file_path = data.get("file_path", "")
            lyric_text = data.get("lyric_text", "")
            cover_path = data.get("cover_path", "")

            if not file_path or not os.path.exists(file_path):
                return {"parse": 0, "url": "", "msg": "文件不存在: %s" % file_path}

            artwork = ""
            if cover_path and os.path.exists(cover_path):
                artwork = "file://" + cover_path

            lyric = self._format_lyrics(lyric_text)
            result = {
                "parse": 0,
                "url": "file://" + file_path,
                "msg": "播放本地歌曲",
                "flag": "🎵 本地",
                "lrc": lyric,
                "lyric": lyric,
                "lyric_offset": 0,
                "artwork": artwork,
            }
            subs = self._build_subs(lyric)
            if subs:
                result["subs"] = subs
            return result

        if ref["kind"] == "play":
            song = LxMapper.song(ref["data"].get("song") or {}, config=self.config)
            if not song: return {"parse": 0, "url": "", "msg": "歌曲已被过滤或失效"}
            requested = str(ref["data"].get("quality") or "")
        else:
            song = LxMapper.song(ref["data"], config=self.config)
            if not song: return {"parse": 0, "url": "", "msg": "歌曲已被过滤或失效"}
            requested = ""

        if requested == "download" or str(flag or "").lower() == "download":
            download_quality = str(self.config.get("download_quality") or "320k")
            return self._download_song(song, download_quality)

        for quality, name in QUALITY_NAMES.items():
            if str(flag or "").lower() in (quality.lower(), name.lower()):
                requested = quality
                break
        quality = self._quality_for_song(song, requested, str(self.config.get("quality") or "master"))
        # [play-fix-1222] 取流全档回落：任一档取不到/地址探活不过，
        # 依次降到标准档，不要只回落到高品就返回空地址（宿主音乐页
        # 拿到空地址只会卡 00:00 不报错）。flag/msg 标明实际音质。
        ladder = ["master", "flac24bit", "flac", "320k", "128k"]
        attempts = ladder[ladder.index(quality):] if quality in ladder else [quality, "320k", "128k"]
        result = None
        last_error = None
        fallback_candidate = None
        # 后端刚启动时音源逐个联网初始化，/api/music/url 会回
        # 500「暂无可用音源」：等一轮再重试整条回落链，而不是
        # 立刻判死。最多等两轮（约 12 秒）。
        for round_no in range(3):
            for attempt_quality in attempts:
                try:
                    candidate = self.client.music_url(song, attempt_quality)
                    if not isinstance(candidate, dict) or not candidate.get("url"):
                        raise LxClientError("自定义音源没有返回播放地址")
                    if fallback_candidate is None:
                        fallback_candidate = (attempt_quality, candidate)
                    if not self._probe_audio(candidate):
                        raise LxClientError("音源返回的播放地址不可达（%s）" % attempt_quality)
                    result = candidate
                    quality = attempt_quality
                    break
                except LxClientError as error:
                    last_error = error
            if result is not None:
                break
            if last_error is not None and "暂无可用音源" in str(last_error) and round_no < 2:
                time.sleep(6)
                continue
            break
        if result is None and fallback_candidate is not None:
            # 地址都探活不过（可能只是探活被 CDN 拦）：仍把第一个
            # 地址交给播放器试，不直接空地址卡死。
            quality, result = fallback_candidate
        try:
            if result is None:
                raise last_error or LxClientError("自定义音源没有返回播放地址")
            audio_url = result.get("url")
            
            # 检查域名屏蔽
            block_domains = str(self.config.get("block_domains") or "")
            if block_domains:
                block_list = [x.strip().lower() for x in block_domains.replace("，", ",").split(",") if x.strip()]
                for kw in block_list:
                    if kw in audio_url.lower():
                        raise LxClientError("该音源域名已被屏蔽: %s" % kw)

            lyric = ""
            try:
                lyric = self._format_lyrics(self.client.lyric(song))
            except LxClientError:
                pass
            
            # 完整还原请求头；音源没给时补浏览器 UA，部分 CDN 对
            # 播放器默认 UA 直接 403，表现为卡 00:00。
            headers = result.get("header") or result.get("headers") or {}
            if isinstance(headers, dict) and not any(k.lower() == "user-agent" for k in headers):
                headers = dict(headers)
                headers["User-Agent"] = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                                         "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
            
            player_result = {
                "parse": 0,
                "url": audio_url,
                "msg": ("母带不可用，已回落%s" % QUALITY_NAMES.get(quality, quality))
                       if attempts[0] == "master" and quality != "master" else "",
                "header": headers if isinstance(headers, dict) else {},
                "lrc": lyric,
                "lyric": lyric,
                "lyric_offset": 0,
                "artwork": song.get("img") or "",
                "flag": QUALITY_NAMES.get(quality, quality),
            }
            subs = self._build_subs(lyric)
            if subs:
                player_result["subs"] = subs
            return player_result
        except LxClientError as error:
            hint = ""
            if "暂无可用音源" in str(error):
                hint = "（lxserver 音源未加载完或未启用：等 1 分钟再播，或到 lxserver 模块诊断页看音源加载日志）"
            return {"parse": 0, "url": "", "msg": "取流失败：%s%s" % (error, hint)}

    @staticmethod
    def _probe_audio(candidate):
        """探活音源返回的播放地址：Range 拉首字节，200/206 才算通。
        地址本身 403/404/连不上时换下一档，避免宿主卡 00:00。"""
        url = str(candidate.get("url") or "")
        if not url.lower().startswith(("http://", "https://")):
            return bool(url)
        headers = candidate.get("header") or candidate.get("headers") or {}
        probe_headers = dict(headers) if isinstance(headers, dict) else {}
        if not any(k.lower() == "user-agent" for k in probe_headers):
            probe_headers["User-Agent"] = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
                                           "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
        probe_headers["Range"] = "bytes=0-1023"
        try:
            response = requests.get(url, headers=probe_headers, timeout=8,
                                    stream=True, verify=False)
            try:
                return response.status_code in (200, 206)
            finally:
                response.close()
        except RequestException:
            return False

    @staticmethod
    def _read_js_file(file_path):
        if not file_path:
            raise ValueError("请选择 JS 音源文件")
        if not file_path.lower().endswith(".js"):
            raise ValueError("音源文件必须以 .js 结尾")
        with open(file_path, "r", encoding="utf-8-sig") as source_file:
            content = source_file.read()
        if not content.strip():
            raise ValueError("选择的 JS 文件为空")
        if len(content.encode("utf-8")) > 5 * 1024 * 1024:
            raise ValueError("JS 音源文件不能超过 5 MB")
        return content

    @staticmethod
    def _scan_js_files(folder, recursive=True):
        if not folder or not os.path.isdir(folder):
            raise ValueError("文件夹不存在或不可访问：%s" % folder)
        result = []
        if recursive:
            for root, _dirs, files in os.walk(folder):
                for name in sorted(files):
                    if name.lower().endswith(".js"):
                        result.append(os.path.join(root, name))
        else:
            for name in sorted(os.listdir(folder)):
                path = os.path.join(folder, name)
                if os.path.isfile(path) and name.lower().endswith(".js"):
                    result.append(path)
        return result

    def _existing_sources(self):
        result = {}
        try:
            sources = self.client.source_list()
        except LxClientError:
            return result
        for source in sources:
            if not isinstance(source, dict):
                continue
            name = str(source.get("filename") or source.get("name") or "").strip()
            if not name:
                continue
            result[name.lower()] = source
        return result

    def _validate_upload_enable(self, filename, content, allow_unsafe, auto_enable, existing):
        key = filename.lower()
        conflict = self.config.get("conflict_mode") or "skip"
        action_type = "new"

        if key in existing:
            if conflict == "skip":
                return False, "%s（已存在，跳过）" % filename, None
            elif conflict == "overwrite":
                old_source = existing[key]
                old_id = str(old_source.get("id"))
                owner = str(old_source.get("owner") or self.client.username or "open")
                try:
                    self.client.source_delete(old_id, owner)
                    action_type = "overwrite"
                except LxClientError:
                    pass

        validation = self.client.source_validate(content, allow_unsafe)
        if not isinstance(validation, dict) or not validation.get("valid"):
            if isinstance(validation, dict) and validation.get("disabledVM"):
                return False, "%s（服务器禁用 unsafe VM）" % filename, None
            if isinstance(validation, dict) and validation.get("requireUnsafe") and not allow_unsafe:
                return False, "%s（需要 unsafe VM）" % filename, None
            reason = (validation or {}).get("error") if isinstance(validation, dict) else "校验失败"
            return False, "%s（%s）" % (filename, reason or "校验失败"), None

        try:
            upload = self.client.source_upload(filename, content, allow_unsafe)
        except LxClientError as e:
            err_msg = str(e)
            if "已存在" in err_msg and conflict == "overwrite":
                match = re.search(r'源\s*["\']([^"\']+)["\']\s*已存在', err_msg)
                if not match:
                    match = re.search(r'源\s*([^\s]+)\s*已存在', err_msg)

                if match:
                    conflict_name = match.group(1).strip()
                    try:
                        all_sources = self.client.source_list()
                        target_source = next((s for s in all_sources if str(s.get("name")) == conflict_name or str(s.get("filename")) == conflict_name), None)
                        if target_source:
                            old_id = str(target_source.get("id"))
                            owner = str(target_source.get("owner") or self.client.username or "open")
                            self.client.source_delete(old_id, owner)
                            upload = self.client.source_upload(filename, content, allow_unsafe)
                            action_type = "overwrite"
                        else:
                            return False, "%s（覆盖失败，找不到报错中提及的源：%s）" % (filename, conflict_name), None
                    except LxClientError as retry_err:
                        return False, "%s（删除冲突源失败：%s）" % (filename, retry_err), None
                else:
                    return False, "%s（%s）" % (filename, err_msg), None
            else:
                return False, "%s（%s）" % (filename, err_msg), None

        if not isinstance(upload, dict) or not upload.get("success"):
            message = "上传失败"
            if isinstance(upload, dict):
                message = upload.get("error") or upload.get("message") or message
            return False, "%s（%s）" % (filename, message), None

        source_id = str(upload.get("id") or (upload.get("source") or {}).get("id") or "")
        if auto_enable and source_id:
            owner = str(upload.get("owner") or self.client.username or "open")
            try:
                self.client.source_toggle(source_id, owner, True, allow_unsafe)
            except LxClientError as error:
                return True, "%s（上传成功但启用失败：%s）" % (filename, error), action_type
        return True, "%s（已上传%s）" % (filename, "并启用" if auto_enable else ""), action_type

    def action(self, action_str):
        try:
            payload = json.loads(action_str) if isinstance(action_str, str) else action_str
            action_id = (payload.get("action") or payload.get("actionId") or "") if isinstance(payload, dict) else str(action_str)
            value = payload.get("value", {}) if isinstance(payload, dict) else {}
        except (ValueError, TypeError):
            action_id = str(action_str or "")
            value = {}
        try:
            if action_id.startswith("lx_delete_song_"):
                return self._action_delete_local_song(action_id)
            if action_id == "lx_import_source":
                return self._action_import_source(value)
            if action_id == "lx_import_folder":
                return self._action_import_folder(value)
            if action_id == "lx_import_url":
                return self._action_import_url(value)
            if action_id == "lx_source_operation":
                return self._action_source_operation(value)
            if action_id == "lx_add_category":
                return self._action_add_category(value)
            if action_id == "lx_category_operation":
                return self._action_category_operation(value)
            if action_id == "lx_connection_settings":
                return self._action_connection_settings(value)
            if action_id == "lx_account":
                return self._action_account(value)
            if action_id == "lx_song_search":
                return self._action_song_search(value)
            if action_id == "lx_open_web":
                return {"action": {"actionId": "lx_open_web", "type": "webview",
                                   "title": "洛雪音乐",
                                   "url": self.config["base_url"].rstrip("/") + "/",
                                   "height": -80, "textZoom": 90}}
            if action_id == "lx_recommend_refresh":
                self._recommend_batch = None
                return {"action": {"actionId": "__refresh_list__"}, "toast": "已重新生成推荐"}
            if action_id == "lx_refresh":
                self.home_cache = None
                self._recommend_batch = None
                return {"action": {"actionId": "__refresh_list__"}, "toast": "已刷新洛雪数据"}
            return "未知的洛雪操作: %s" % action_id
        except (LxClientError, OSError, ValueError) as error:
            return {"action": {"actionId": "lx_error", "type": "msgbox",
                               "title": "操作失败", "htmlMsg": str(error)}}

    def _action_delete_local_song(self, action_id):
        encoded_path = action_id[len("lx_delete_song_"):]
        padding = 4 - len(encoded_path) % 4
        if padding != 4:
            encoded_path += "=" * padding
        try:
            file_path = base64.urlsafe_b64decode(encoded_path).decode()
        except Exception:
            return {"action": {"actionId": "__refresh_list__"}, "toast": "❌ 文件路径解析错误"}
        result = self._delete_local_song_by_path(file_path)
        return {"action": {"actionId": "__refresh_list__"}, "toast": result.get("toast", "删除完成")}

    def _action_import_source(self, value):
        values = value if isinstance(value, dict) else {}
        file_path = str(values.get("file") or "").strip()
        allow_unsafe = str(values.get("unsafe") or "否").strip() in ("是", "true", "1", "yes")
        conflict = str(values.get("conflict") or "").strip().lower()
        if conflict in ("覆盖", "overwrite", "replace"):
            self.config["conflict_mode"] = "overwrite"
        elif conflict:
            self.config["conflict_mode"] = "skip"
        self._save_settings()
        content = self._read_js_file(file_path)
        filename = os.path.basename(file_path)
        existing = self._existing_sources()
        handled, status, _ = self._validate_upload_enable(filename, content, allow_unsafe, True, existing)
        self.home_cache = None
        if not handled:
            return {"toast": status}
        return {"action": {"actionId": "__refresh_list__"}, "toast": "已导入 %s" % status}

    def _action_import_folder(self, value):
        values = value if isinstance(value, dict) else {}
        folder = str(values.get("folder") or self.config.get("source_folder") or DEFAULT_SOURCE_FOLDER).strip()
        allow_unsafe = str(values.get("unsafe") or "否").strip() in ("是", "true", "1", "yes")
        conflict = str(values.get("conflict") or "").strip().lower()
        if conflict in ("覆盖", "overwrite", "replace"):
            self.config["conflict_mode"] = "overwrite"
        elif conflict:
            self.config["conflict_mode"] = "skip"
        self.config["source_folder"] = folder
        self._save_settings()
        files = self._scan_js_files(folder, recursive=True)
        if not files:
            raise ValueError("目录下没有找到 .js 文件：%s" % folder)
        existing = self._existing_sources()
        uploaded = []
        skipped = []
        for file_path in files:
            name = os.path.basename(file_path)
            try:
                with open(file_path, "r", encoding="utf-8-sig") as source_file:
                    content = source_file.read()
                if not content.strip():
                    skipped.append("%s（空文件）" % name)
                    continue
                if len(content.encode("utf-8")) > 5 * 1024 * 1024:
                    skipped.append("%s（超过 5MB）" % name)
                    continue
                handled, status, _ = self._validate_upload_enable(name, content, allow_unsafe, True, existing)
                if handled:
                    uploaded.append(status)
                else:
                    skipped.append(status)
            except (OSError, UnicodeError) as error:
                skipped.append("%s（读取失败：%s）" % (name, error))
        self.home_cache = None
        if not uploaded:
            raise ValueError("没有成功导入任何音源。跳过：%s" % ("；".join(skipped) if skipped else "无"))
        summary = "已处理 %d 个" % len(uploaded)
        if skipped:
            summary += "；跳过 %d 个：%s" % (len(skipped), "、".join(skipped[:6]) + ("…" if len(skipped) > 6 else ""))
        return {"action": {"actionId": "__refresh_list__"}, "toast": summary}

    def _action_import_url(self, value):
        values = value if isinstance(value, dict) else {}
        raw_urls = str(values.get("urls") or "")
        allow_unsafe = str(values.get("unsafe") or "否").strip() in ("是", "true", "1", "yes")
        conflict = str(values.get("conflict") or "").strip().lower()
        if conflict in ("覆盖", "overwrite", "replace"):
            self.config["conflict_mode"] = "overwrite"
        elif conflict:
            self.config["conflict_mode"] = "skip"
        self._save_settings()
        urls = [line.strip() for line in raw_urls.replace("\r", "\n").split("\n") if line.strip()]
        if not urls:
            raise ValueError("请填写至少一个音源 URL")
        existing = self._existing_sources()
        uploaded = []
        skipped = []
        for url in urls:
            name = os.path.basename(urlparse(url).path or "") or "remote-%d.js" % (len(uploaded) + 1)
            if not name.lower().endswith(".js"):
                name += ".js"
            try:
                content = self.client.fetch_text(url)
            except LxClientError as error:
                skipped.append("%s（%s）" % (url, error))
                continue
            if not content.strip():
                skipped.append("%s（内容为空）" % url)
                continue
            if len(content.encode("utf-8")) > 5 * 1024 * 1024:
                skipped.append("%s（超过 5MB）" % url)
                continue
            handled, status, _ = self._validate_upload_enable(name, content, allow_unsafe, True, existing)
            if handled:
                uploaded.append(status)
            else:
                skipped.append("%s → %s" % (url, status))
        self.home_cache = None
        if not uploaded:
            raise ValueError("没有成功导入任何音源。跳过：%s" % ("；".join(skipped) if skipped else "无"))
        summary = "已处理 %d 个" % len(uploaded)
        if skipped:
            summary += "；跳过 %d 个：%s" % (len(skipped), "、".join(skipped[:6]) + ("…" if len(skipped) > 6 else ""))
        return {"action": {"actionId": "__refresh_list__"}, "toast": summary}

    def _action_add_category(self, value):
        values = value if isinstance(value, dict) else {}
        name = str(values.get("name") or "").strip()
        wy_tag = str(values.get("wy_tag") or "").strip()
        search = str(values.get("search") or "").strip() or name
        if not name:
            raise ValueError("分类名称不能为空")
        cats = list(self.config.get("custom_categories") or [])
        for item in cats:
            if str(item.get("name") or "").strip() == name:
                raise ValueError("已存在同名分类：%s" % name)
        cats.append({"name": name, "wy_tag": wy_tag, "search": search})
        self.config["custom_categories"] = cats
        saved = self._save_settings()
        self.home_cache = None
        return {"action": {"actionId": "__refresh_list__"},
                "toast": "已新增分类：%s%s" % (name, "" if saved else "（仅当前有效）")}

    def _action_category_operation(self, value):
        values = value if isinstance(value, dict) else {}
        ref = LxMapper.unpack(values.get("menu") or "")
        if not ref or ref["kind"] != "category_command":
            raise ValueError("无效的分类操作")
        command = ref["data"]
        op = command.get("op")
        try:
            index = int(command.get("index"))
        except (TypeError, ValueError):
            raise ValueError("分类索引无效")
        cats = list(self.config.get("custom_categories") or [])
        if index < 0 or index >= len(cats):
            raise ValueError("分类已不存在，请刷新")
        if op == "delete":
            name = str(cats[index].get("name") or "")
            del cats[index]
            self.config["custom_categories"] = cats
            self._save_settings()
            self.home_cache = None
            return {"action": {"actionId": "__refresh_list__"}, "toast": "已删除分类：%s" % name}
        if op in ("up", "down"):
            target = index - 1 if op == "up" else index + 1
            if target < 0 or target >= len(cats):
                return {"toast": "已经在最前" if op == "up" else "已经在最后"}
            cats[index], cats[target] = cats[target], cats[index]
            self.config["custom_categories"] = cats
            self._save_settings()
            self.home_cache = None
            return {"action": {"actionId": "__refresh_list__"}, "toast": "分类顺序已更新"}
        raise ValueError("不支持的分类操作")

    def _action_song_search(self, value):
        values = value if isinstance(value, dict) else {}
        keyword = ""
        input_list = values.get("input")
        if isinstance(input_list, list):
            for item in input_list:
                if item.get("id") == "keyword":
                    keyword = str(item.get("value") or "").strip()
        if not keyword:
            keyword = str(values.get("keyword") or "").strip()
        if not keyword:
            raise ValueError("请输入要搜索的歌名、歌手或专辑")
        self.search_keyword = keyword
        source = self.search_source or self.config.get("source") or "kw"
        source_name = SOURCE_NAMES.get(source, source)
        return {
            "action": {"actionId": "__refresh_list__"},
            "toast": f"🔍 搜索: {keyword} ({source_name})",
        }

    def _action_source_operation(self, value):
        values = value if isinstance(value, dict) else {}
        ref = LxMapper.unpack(values.get("menu") or "")
        if not ref or ref["kind"] != "source_command":
            raise ValueError("无效的音源操作")
        command = ref["data"]
        source_id = command.get("id")
        owner = command.get("owner") or self.client.username or "open"
        operation = command.get("op")
        if not source_id:
            raise ValueError("音源 ID 为空")
        sources = self.client.source_list()
        target = next((item for item in sources if str(item.get("id")) == str(source_id)), None)
        if target is None and operation != "delete_cancel":
            raise ValueError("音源已不存在，请刷新列表")
        if operation in ("enable", "disable"):
            allow_unsafe = bool(target and target.get("allowUnsafeVM"))
            result = self.client.source_toggle(source_id, owner, operation == "enable", allow_unsafe)
            if isinstance(result, dict) and result.get("success") is False:
                raise ValueError(result.get("message") or result.get("error") or "音源状态切换失败")
            message = "已启用" if operation == "enable" else "已停用"
        elif operation == "delete":
            name = str((target or {}).get("name") or source_id)
            return {"action": {"actionId": "lx_source_operation", "type": "menu",
                               "title": "确认删除音源", "msg": "删除后无法恢复：%s" % name,
                               "option": [
                                   {"name": "确认删除",
                                    "action": LxMapper.pack("source_command", {"op": "delete_confirm", "id": source_id, "owner": owner})},
                                   {"name": "取消",
                                    "action": LxMapper.pack("source_command", {"op": "delete_cancel", "id": source_id, "owner": owner})},
                               ]}}
        elif operation == "delete_confirm":
            self.client.source_delete(source_id, owner)
            message = "音源已删除"
        elif operation == "delete_cancel":
            return {"toast": "已取消删除"}
        elif operation in ("up", "down"):
            ids = [str(item.get("id")) for item in sources if item.get("id")]
            if source_id not in ids:
                raise ValueError("音源不在当前列表中")
            index = ids.index(source_id)
            target_index = index - 1 if operation == "up" else index + 1
            if target_index < 0 or target_index >= len(ids):
                message = "已经在最前" if operation == "up" else "已经在最后"
            else:
                ids[index], ids[target_index] = ids[target_index], ids[index]
                self.client.source_reorder(ids)
                message = "音源顺序已更新"
        else:
            raise ValueError("不支持的音源操作")
        self.home_cache = None
        return {"action": {"actionId": "__refresh_list__"}, "toast": message}

    def _action_connection_settings(self, value):
        values = value if isinstance(value, dict) else {}
        options = {}
        for key in ("base_url", "username", "password", "api_token", "admin_password",
                    "source", "playlist_source", "quality", "source_folder",
                    "download_folder", "download_quality",
                    "download_type", "word_lyrics", "lyric_translation",
                    "recommend_count", "conflict_mode", "block_domains", "block_names"):
            if key in values:
                options[key] = str(values[key]).strip()
        
        self._apply_options(options)
        warnings = []
        saved = self._save_settings()
        if not saved:
            warnings.append("配置文件保存失败")
        try:
            self.client.ping()
        except LxClientError as error:
            warnings.append("服务器连接失败: %s" % error)
        try:
            if self.client.username:
                self.client._login(force=True)
        except LxClientError as error:
            warnings.append("用户登录失败: %s" % error)
        message = "连接设置已保存" if saved else "连接设置仅当前有效"
        if warnings:
            message += "；" + "；".join(warnings)
        return {"action": {"actionId": "__refresh_list__"}, "toast": message}

    def _action_account(self, value):
        values = value if isinstance(value, dict) else {}
        ref = LxMapper.unpack(values.get("menu") or "")
        if not ref:
            return {"action": {"actionId": "lx_account", "type": "menu",
                               "title": "用户账号",
                               "msg": "当前用户：%s" % (self.client.username or "未登录"),
                               "option": [
                                   {"name": "切换用户",
                                    "action": LxMapper.pack("account_command", {"op": "switch"})},
                                   {"name": "退出当前用户",
                                    "action": LxMapper.pack("account_command", {"op": "logout"})},
                               ]}}
        if ref["kind"] != "account_command":
            raise ValueError("无效的账号操作")
        op = ref["data"].get("op")
        if op == "switch":
            return {"action": {"actionId": "lx_connection_settings",
                               "type": "multiInput", "title": "切换 lxserver 用户",
                               "msg": "填写新用户名和密码后保存即可切换。",
                               "input": self._settings_inputs()}}
        if op == "logout":
            return {"action": {"actionId": "lx_account", "type": "menu",
                               "title": "确认退出用户",
                               "msg": "退出后仅清除此脚本保存的用户名、密码和 Token，不会删除服务器数据。",
                               "option": [
                                   {"name": "确认退出",
                                    "action": LxMapper.pack("account_command", {"op": "logout_confirm"})},
                                   {"name": "取消",
                                    "action": LxMapper.pack("account_command", {"op": "logout_cancel"})},
                               ]}}
        if op == "logout_cancel":
            return {"toast": "已取消退出"}
        if op != "logout_confirm":
            raise ValueError("不支持的账号操作")
        self._apply_options({"username": "", "password": "", "api_token": ""})
        saved = self._save_settings()
        return {"action": {"actionId": "__refresh_list__"},
                "toast": "已退出当前用户" if saved else "已退出当前用户（配置仅当前有效）"}

    def destroy(self):
        try:
            self.client.session.close()
        except Exception:
            pass

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        return None