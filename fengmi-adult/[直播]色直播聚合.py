# 色直播聚合 FongMi 蜘蛛 v1.0.0（Butterfly，2026-12-03）
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

TIMEOUT_MS = 8000

import re
import json


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "色播聚合"
        self.siteUrl = "http://api.hclyz.com:81/mf"
        self.tgGroup = "https://t.me/channel"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.feedLineName = "默认线路"
        self.cacheKeyPlatforms = "lytvs_sebo_platforms_py_v1"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        self.options = {}

        self.feedChannels = [
            {
                "id": "feed_hot",
                "name": "🔥 全网聚合·热门直播连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/ff0844/ffffff.png&text=HOT_LIVE_FEED"
            },
            {
                "id": "feed_top_platforms",
                "name": "✨ 精选大台·多平台全连刷",
                "fallbackPoster": "https://dummyimage.com/600x340/6a11cb/ffffff.png&text=TOP_PLATFORMS_FEED"
            }
        ]

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif isinstance(extend, str) and extend.strip():
            ext_str = extend.strip()
            if ext_str.startswith("http"):
                self.siteUrl = ext_str.rstrip("/")
            else:
                try:
                    self.options = json.loads(ext_str)
                except Exception:
                    self.options = {}
        host = self.options.get("host", "") if isinstance(self.options, dict) else ""
        if isinstance(host, str) and host.strip().startswith("http"):
            self.siteUrl = host.strip().rstrip("/")
        return None

    def isVideoFormat(self, url):
        if not url:
            return False
        low = str(url).lower()
        return any(ext in low for ext in (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}

    def _clean_text(self, val):
        if val is None:
            return ""
        s = re.sub(r"<[^>]+>", "", str(val))
        s = s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
        s = s.replace("&quot;", '"').replace("&#039;", "'").replace("&#39;", "'").replace("&nbsp;", " ")
        s = re.sub(r"[\$#\r\n\t]+", " ", s)
        return re.sub(r"\s+", " ", s).strip()

    def _abs_url(self, u):
        if not u:
            return ""
        s = str(u).strip().replace("\\/", "/")
        if s.startswith("http"):
            return s
        if s.startswith("//"):
            return "http:" + s
        if s.startswith("/"):
            return "%s%s" % (self.siteUrl, s)
        return "%s/%s" % (self.siteUrl, s)

    def _fetch_json(self, path):
        raw_p = str(path or "")
        if raw_p.startswith("http"):
            url = raw_p
        else:
            clean_p = raw_p if raw_p.startswith("/") else ("/%s" % raw_p)
            url = "%s%s" % (self.siteUrl, clean_p)

        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Accept": "application/json, text/plain, */*",
            "Connection": "keep-alive"
        }
        for attempt in range(2):
            try:
                data = self.net.json(
                    url,
                    {
                        "headers": headers,
                        "timeout": TIMEOUT_MS
                    }
                )
                if isinstance(data, dict):
                    return data
            except Exception:
                if attempt == 0:
                    continue
                break
        return {}

    def _platform_list(self):
        try:
            cached = self.local.get(self.cacheKeyPlatforms)
            if isinstance(cached, list) and cached:
                return cached
        except Exception:
            pass

        data = self._fetch_json("/json.txt")
        raw_list = data.get("pingtai", []) if isinstance(data, dict) else []
        plats = []
        seen = set()

        if isinstance(raw_list, list):
            for item in raw_list:
                if not isinstance(item, dict):
                    continue
                raw_addr = str(item.get("address") or "").strip().lstrip("/")
                title = self._clean_text(item.get("title"))
                if not raw_addr or not title:
                    continue
                addr = "/%s" % raw_addr
                if addr in seen:
                    continue
                seen.add(addr)
                num_str = str(item.get("Number") or "0")
                try:
                    num_val = int(re.sub(r"\D+", "", num_str) or "0")
                except Exception:
                    num_val = 0
                plats.append({
                    "addr": addr,
                    "title": title,
                    "img": self._abs_url(item.get("xinimg") or item.get("img") or ""),
                    "num": num_val
                })

        plats.sort(key=lambda x: x.get("num", 0), reverse=True)

        if plats:
            try:
                self.local.set(self.cacheKeyPlatforms, plats)
            except Exception:
                pass
        return plats

    def _fetch_anchor_rooms(self, path):
        data = self._fetch_json(path)
        zhubo = data.get("zhubo", []) if isinstance(data, dict) else []
        rooms = []
        if isinstance(zhubo, list):
            for idx, v in enumerate(zhubo):
                if not isinstance(v, dict):
                    continue
                play_url = str(v.get("address") or "").strip()
                if not play_url or "rtmp" in play_url.lower():
                    continue
                title = self._clean_text(v.get("title")) or ("主播 %d" % (idx + 1))
                poster = self._abs_url(v.get("img") or "")
                rooms.append({
                    "title": title,
                    "playUrl": play_url,
                    "poster": poster
                })
        return rooms

    def _build_feed_items(self):
        plats = self._platform_list()
        feed_items = []
        for idx, ch in enumerate(self.feedChannels):
            cover = ""
            if plats:
                target_pt = plats[0] if idx == 0 else (plats[1] if len(plats) > 1 else plats[0])
                sample_rooms = self._fetch_anchor_rooms(target_pt["addr"])
                if sample_rooms and sample_rooms[0].get("poster"):
                    cover = sample_rooms[0]["poster"]
            feed_items.append({
                "vod_id": ch["id"],
                "vod_name": ch["name"],
                "vod_pic": cover if cover else ch["fallbackPoster"],
                "vod_remarks": format_remarks(self.brandName, "自动切台"),
                "style": {"type": "rect", "ratio": 1.78}
            })
        return feed_items

    def homeContent(self, filter):
        categories = [{"type_id": "continuous_feed", "type_name": "📺 连刷模式"}]
        plats = self._platform_list()
        for pt in plats:
            if len(categories) >= 100:
                break
            categories.append({
                "type_id": pt["addr"],
                "type_name": pt["title"]
            })
        result = {"class": categories}
        if filter:
            result["filters"] = {}
        return result

    def homeVideoContent(self):
        items = self._build_feed_items()
        return {"list": items}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1

        cid = str(tid or "continuous_feed").strip()
        if page > 1:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

        if cid == "continuous_feed":
            feed_cards = self._build_feed_items()
            return {
                "list": feed_cards,
                "page": 1,
                "pagecount": 1,
                "limit": len(feed_cards),
                "total": len(feed_cards)
            }

        rooms = self._fetch_anchor_rooms(cid)
        if not rooms:
            return {"list": [], "page": 1, "pagecount": 1, "limit": 20, "total": 0}

        items = []
        for idx, rm in enumerate(rooms):
            raw_id = "%s#%d" % (cid, idx)
            items.append({
                "vod_id": raw_id,
                "vod_name": rm["title"],
                "vod_pic": rm["poster"],
                "vod_remarks": format_remarks(self.brandName, "直播中"),
                "style": {"type": "rect", "ratio": 1.78}
            })

        return {
            "list": items,
            "page": 1,
            "pagecount": 1,
            "limit": len(items),
            "total": len(items)
        }

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
        except Exception:
            page = 1
        keyword = self._clean_text(key).lower()
        if not keyword or page > 1:
            return {"list": [], "page": page, "pagecount": 1, "limit": 20, "total": 0}

        plats = self._platform_list()
        matched = []
        for pt in plats[:8]:
            rooms = self._fetch_anchor_rooms(pt["addr"])
            for idx, r in enumerate(rooms):
                if keyword in r["title"].lower():
                    matched.append({
                        "vod_id": "%s#%d" % (pt["addr"], idx),
                        "vod_name": r["title"],
                        "vod_pic": r["poster"],
                        "vod_remarks": format_remarks(self.brandName, pt["title"]),
                        "style": {"type": "rect", "ratio": 1.78}
                    })

        return {
            "list": matched,
            "page": 1,
            "pagecount": 1,
            "limit": len(matched) if matched else 20,
            "total": len(matched)
        }

    def _detail(self, video_id):
        item_id = str(video_id or "").strip()
        if not item_id:
            raise ValueError("缺少视频编号")

        brand_lines = [
            "影视官方交流群：@channel",
            "当前主站：" + self.siteUrl,
            "━" * 28,
            "━" * 7,
        ]

        if item_id.startswith("feed_"):
            ch = self.feedChannels[0]
            for c in self.feedChannels:
                if c["id"] == item_id:
                    ch = c
                    break

            plats = self._platform_list()
            target_pts = plats[:4] if item_id == "feed_hot" else plats[4:9]
            if not target_pts:
                target_pts = plats[:3]

            all_rooms = []
            for pt in target_pts:
                all_rooms.extend(self._fetch_anchor_rooms(pt["addr"]))

            episodes = []
            seen_urls = set()
            first_poster = ""
            idx = 1
            for room in all_rooms:
                p_url = room.get("playUrl", "")
                if not p_url or p_url in seen_urls:
                    continue
                seen_urls.add(p_url)
                if not first_poster and room.get("poster"):
                    first_poster = room["poster"]
                ep_name = ("%d. %s" % (idx, room["title"])).replace("$", "").replace("#", "")
                episodes.append("%s$%s" % (ep_name, p_url))
                idx += 1

            if not episodes:
                raise ValueError("未找到该影片")

            cover_img = first_poster if first_poster else ch["fallbackPoster"]
            vod_content = "\n".join(brand_lines) + "\n" + "\n".join(
                [
                    "标题：" + ch["name"],
                    "分类：色播聚合",
                    "片源：" + self.siteUrl,
                    "编号：" + item_id,
                ]
            )

            vod = {
                "vod_id": item_id,
                "vod_name": ch["name"],
                "vod_pic": cover_img,
                "vod_bg": cover_img,
                "vod_background": cover_img,
                "vod_banner": cover_img,
                "type_name": "色播聚合",
                "vod_actor": self.brandActor,
                "vod_director": self.brandDirector,
                "vod_remarks": format_remarks(self.brandName, "共%d位在线" % len(episodes)),
                "vod_content": vod_content,
                "vod_play_from": self.feedLineName,
                "vod_play_url": "#".join(episodes)
            }
            return {"list": [vod]}

        if "#" in item_id:
            apath, idx_str = item_id.split("#", 1)
            try:
                aidx = int(idx_str)
            except Exception:
                aidx = 0
        else:
            apath = item_id
            aidx = 0

        if not apath.startswith("/"):
            apath = "/%s" % apath

        rooms = self._fetch_anchor_rooms(apath)
        if not rooms:
            raise ValueError("未找到该影片")

        start = aidx if (0 <= aidx < len(rooms)) else 0
        cur_room = rooms[start]
        title = cur_room.get("title") or "色播聚合"
        poster = cur_room.get("poster") or ""

        episodes_out = []
        for j in range(start, len(rooms)):
            rm = rooms[j]
            ep_name = (rm.get("title") or ("直播 %d" % (j + 1))).replace("$", "").replace("#", "")
            episodes_out.append("%s$%s" % (ep_name, rm["playUrl"]))

        if not episodes_out:
            raise ValueError("未找到该影片")

        vod_content = "\n".join(brand_lines) + "\n" + "\n".join(
            [
                "标题：" + title,
                "分类：色播聚合",
                "片源：" + self.siteUrl,
                "编号：" + item_id,
            ]
        )

        vod = {
            "vod_id": item_id,
            "vod_name": title,
            "vod_pic": poster,
            "vod_bg": poster,
            "vod_background": poster,
            "vod_banner": poster,
            "type_name": "色播聚合",
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_remarks": format_remarks(self.brandName, "直播中"),
            "vod_content": vod_content,
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes_out)
        }
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        responses = []
        for video_id in ids:
            try:
                response = self._detail(video_id)
            except Exception as e:
                return {
                    "list": [],
                    "msg": str(e) or "未找到该影片"
                }
            if not response.get("list"):
                return {
                    "list": [],
                    "msg": response.get("msg") or "未找到该影片"
                }
            responses.append(response)
        merged = []
        for response in responses:
            for item in response["list"]:
                merged.append(item)
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = str(id or "").strip()
        if not play_url.startswith("http") and "#" in play_url:
            apath, idx_str = play_url.split("#", 1)
            try:
                aidx = int(idx_str)
            except Exception:
                aidx = 0
            rooms = self._fetch_anchor_rooms(apath)
            if 0 <= aidx < len(rooms):
                play_url = rooms[aidx].get("playUrl", "")

        if not play_url:
            return {
                "parse": 0,
                "msg": "未找到可播放地址"
            }

        headers = {
            "User-Agent": self._ua,
            "Referer": "%s/" % self.siteUrl,
            "Origin": self.siteUrl
        }
        result = {
            "parse": 0,
            "playUrl": "",
            "url": play_url,
            "header": headers
        }
        low = play_url.lower()
        known = (".m3u8", ".mp4", ".flv", ".mkv", ".ts", ".mpd")
        if not any(k in low for k in known):
            result["format"] = "hls"
        return result

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain", b"Proxy not configured"]

