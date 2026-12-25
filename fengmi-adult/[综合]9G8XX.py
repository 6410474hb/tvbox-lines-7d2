# 9G8XX FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import html as html_lib
import json
import re
import time

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 30


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "9G8XX"
        self.siteUrl = "https://www.9g88x.com"
        self.dataApi = "https://data.7wzx9.com/forward"
        self.cdnApi = "https://data.7wzx9.com/getDataInit"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self.posterRatio = 1.78
        self._ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
        self.options = {}
        self._cdn = None
        self._cdn_ts = 0.0
        self._img_re = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
        self._banned = ("导演", "已为您解析汇聚", "━")
        self.classes = [
            {"type_id": "6", "type_name": "91传媒"},
            {"type_id": "7", "type_name": "精东传媒"},
            {"type_id": "8", "type_name": "麻豆传媒"},
            {"type_id": "9", "type_name": "麻豆映画"},
            {"type_id": "10", "type_name": "麻豆猫爪"},
            {"type_id": "11", "type_name": "蜜桃传媒"},
            {"type_id": "12", "type_name": "天美传媒"},
            {"type_id": "13", "type_name": "星空传媒"},
            {"type_id": "14", "type_name": "偷拍自拍"},
            {"type_id": "15", "type_name": "日韩视频"},
            {"type_id": "16", "type_name": "欧美性爱"},
            {"type_id": "17", "type_name": "智能换脸"},
            {"type_id": "18", "type_name": "经典三级"},
            {"type_id": "19", "type_name": "网红主播"},
            {"type_id": "20", "type_name": "台湾辣妹"},
            {"type_id": "21", "type_name": "onlyfans"},
            {"type_id": "22", "type_name": "中文字幕"},
            {"type_id": "23", "type_name": "经典素人"},
            {"type_id": "24", "type_name": "高清无码"},
            {"type_id": "25", "type_name": "美颜巨乳"},
            {"type_id": "26", "type_name": "丝袜制服"},
            {"type_id": "27", "type_name": "SM系列"},
            {"type_id": "28", "type_name": "欧美系列"},
            {"type_id": "29", "type_name": "H動畫"}
        ]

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
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        self._cdn = None
        self._cdn_ts = 0.0
        return None

    def _post_json(self, url, body):
        headers = {
            "Content-Type": "application/json",
            "User-Agent": self._ua,
            "Origin": self.siteUrl,
            "Referer": self.siteUrl + "/"
        }
        options = {
            "method": "POST",
            "postType": "json",
            "data": body,
            "headers": headers,
            "timeout": TIMEOUT_MS
        }
        for attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception:
                if attempt == 0:
                    self.net.sleep(500)
                    continue
                return {}
            if resp.get("error"):
                if attempt == 0:
                    self.net.sleep(500)
                    continue
                return {}
            code = resp.get("code", 0)
            if not 200 <= code < 400:
                return {}
            raw = resp.get("content") or ""
            if not raw:
                return {}
            if isinstance(raw, bytes):
                raw = raw.decode("utf-8", "replace")
            try:
                parsed = json.loads(raw)
            except Exception:
                if attempt == 0:
                    self.net.sleep(500)
                    continue
                return {}
            return parsed if isinstance(parsed, dict) else {}
        return {}

    def _cdn_map(self, force=False):
        now = time.time()
        if not force and self._cdn and (now - self._cdn_ts) < 3600:
            return self._cdn
        cmap = {}
        for _ in range(2):
            if cmap:
                break
            res = self._post_json(self.cdnApi, {"name": "John", "age": 31, "city": "New York"})
            data = res.get("data") if isinstance(res.get("data"), dict) else {}
            cmap = data.get("macVodLinkMap") if isinstance(data.get("macVodLinkMap"), dict) else {}
        if cmap:
            self._cdn = cmap
            self._cdn_ts = now
            return cmap
        return self._cdn or {}

    def _api_info(self, type_id, type_mid, page, records, content, search_type=None):
        body = {
            "command": "WEB_GET_INFO",
            "pageNumber": page,
            "RecordsPage": records or PAGE_SIZE,
            "typeId": type_id,
            "typeMid": type_mid,
            "languageType": "CN",
            "content": content or ""
        }
        if search_type:
            body["type"] = search_type
        return self._post_json(self.dataApi, body)

    def _api_detail(self, item_id, type_mid):
        return self._post_json(self.dataApi, {
            "command": "WEB_GET_INFO_DETAIL",
            "languageType": "CN",
            "content": "",
            "id": item_id,
            "type_Mid": type_mid
        })

    def _clean(self, value):
        if value is None:
            return ""
        text = re.sub(r"<[^>]+>", "", str(value))
        text = html_lib.unescape(text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _safe_field(self, value):
        text = self._clean(value)
        for bad in self._banned:
            text = text.replace(bad, "")
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _summary(self, intro, field_pairs):
        lines = self._brand_block()
        body = ""
        if intro:
            kept = []
            for raw_line in str(intro).splitlines():
                line = self._clean(raw_line)
                if not line:
                    continue
                banned_hit = False
                for bad in self._banned:
                    if bad in line:
                        banned_hit = True
                        break
                if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", line):
                    banned_hit = True
                if banned_hit:
                    continue
                kept.append(line)
            body = re.sub(r"\s+", " ", " ".join(kept)).strip()
            for bad in self._banned:
                if bad in body:
                    body = ""
                    break
            if body and re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", body):
                body = ""
        if not body:
            parts = []
            for label, value in field_pairs:
                safe = self._safe_field(value)
                if safe:
                    parts.append("%s：%s" % (label, safe))
            while parts:
                joined = " · ".join(parts)
                hit = False
                for bad in self._banned:
                    if bad in joined:
                        hit = True
                        break
                if re.search(r"共\s*\d+\s*(集|首|部|个|条|话|片段)", joined):
                    hit = True
                if not hit:
                    break
                parts = parts[:-1]
            else:
                joined = ""
            body = re.sub(r"\s+", " ", joined).strip()
        if body:
            lines.append(body)
        return "\n".join(lines)

    def _build_pic(self, vod_pic, server_id, cdn):
        if not vod_pic:
            return ""
        raw = str(vod_pic).strip()
        if raw.startswith("http"):
            return raw
        srv = cdn.get(str(server_id)) if isinstance(cdn.get(str(server_id)), dict) else {}
        pre = (srv or {}).get("PIC_LINK_1") or ""
        return (pre + raw) if pre else raw

    def _build_play(self, vod_url, server_id, cdn):
        if not vod_url:
            return ""
        raw = str(vod_url).strip()
        if raw.startswith("http"):
            return raw
        srv = cdn.get(str(server_id)) if isinstance(cdn.get(str(server_id)), dict) else {}
        pre = (srv or {}).get("LINK_1") or ""
        return (pre + raw) if pre else raw

    def _card(self, item, cdn):
        if not isinstance(item, dict):
            return None
        vid = str(item.get("id") or "")
        if not vid:
            return None
        sid = item.get("vod_server_id") or ""
        pic = item.get("vod_pic") or item.get("art_pic") or ""
        name = self._clean(item.get("vod_name") or item.get("art_name") or "视频")
        meta = item.get("vod_class") or item.get("art_class") or item.get("vod_remarks") or "高清"
        return {
            "vod_id": vid,
            "vod_name": name,
            "vod_pic": self._build_pic(pic, sid, cdn),
            "vod_remarks": format_remarks(self.brandName, self._clean(meta)),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }

    def _result_list(self, res):
        data = res.get("data") if isinstance(res.get("data"), dict) else {}
        lst = data.get("resultList")
        return lst if isinstance(lst, list) else []

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _empty(self, page):
        return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}

    def _page_result(self, res, page, cdn):
        items = []
        for it in self._result_list(res):
            card = self._card(it, cdn)
            if card:
                items.append(card)
        if not items:
            return self._empty(page)
        data = res.get("data") if isinstance(res.get("data"), dict) else {}
        try:
            pagecount = int(data.get("pageAllNumber") or 0)
        except Exception:
            pagecount = 0
        try:
            total = int(data.get("count") or 0)
        except Exception:
            total = 0
        if pagecount < 1:
            pagecount = page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def homeContent(self, filter):
        return {"class": [dict(item) for item in self.classes]}

    def homeVideoContent(self):
        cdn = self._cdn_map()
        items = []
        for cls in self.classes[:6]:
            res = self._api_info(cls["type_id"], "1", 1, 5, "")
            for item in self._result_list(res):
                card = self._card(item, cdn)
                if card:
                    items.append(card)
            if len(items) >= PAGE_SIZE:
                break
        return {"list": items[:PAGE_SIZE]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        cdn = self._cdn_map()
        res = self._api_info(str(tid or "6"), "1", page, PAGE_SIZE, "")
        return self._page_result(res, page, cdn)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        kw = str(key or "").strip()
        if not kw:
            return self._empty(page)
        cdn = self._cdn_map()
        res = self._api_info("0", "1", page, PAGE_SIZE, kw, "1")
        return self._page_result(res, page, cdn)

    def _related(self, res, vid):
        out = []
        data = res.get("data") if isinstance(res.get("data"), dict) else {}
        lst = data.get("resultLoveList")
        if not isinstance(lst, list):
            return out
        seen = {}
        for item in lst:
            if not isinstance(item, dict):
                continue
            rid = str(item.get("id") or "")
            if not rid or rid == vid or rid in seen:
                continue
            seen[rid] = True
            rname = self._clean(item.get("vod_name") or "")
            out.append((rid, rname if rname else ("视频 " + rid)))
        return out

    def _video_detail(self, vid, det, res, cdn):
        play = self._build_play(det.get("vod_url") or "", det.get("vod_server_id") or "", cdn)
        pic = self._build_pic(det.get("vod_pic") or "", det.get("vod_server_id") or "", cdn)
        title = self._clean(det.get("vod_name") or ("视频 " + vid))
        cat_name = self._clean(det.get("typeName") or det.get("vod_class") or "")
        related = self._related(res, vid)
        field_pairs = [("标题", title)]
        if cat_name:
            field_pairs.append(("分类", cat_name))
        field_pairs.append(("片源", self.lineName))
        field_pairs.append(("编号", vid))
        if related:
            names = []
            for _, rname in related[:6]:
                safe_name = self._safe_field(rname)
                if safe_name:
                    names.append(safe_name)
            if names:
                field_pairs.append(("相关推荐", "、".join(names)))
        intro = det.get("vod_content") or ""
        content = self._summary(intro, field_pairs)
        val = json.dumps({"playUrl": play, "vid": vid}, ensure_ascii=False)
        play_from = [self.lineName]
        play_url = ["超清正片$" + val]
        if related:
            rel_eps = []
            for rid, rname in related:
                ep_name = rname.replace("$", "").replace("#", "").strip()
                if not ep_name:
                    ep_name = "视频 " + rid
                rel_val = json.dumps({"vid": rid}, ensure_ascii=False)
                rel_eps.append(ep_name + "$" + rel_val)
            play_from.append("相关推荐")
            play_url.append("#".join(rel_eps))
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": format_remarks(self.brandName, self._clean(det.get("vod_remarks") or det.get("vod_class") or "正片")),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": content,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }
        if det.get("vod_year"):
            vod["vod_year"] = str(det.get("vod_year"))
        if det.get("vod_class"):
            vod["vod_class"] = self._clean(det.get("vod_class"))
        if det.get("typeName"):
            vod["type_name"] = self._clean(det.get("typeName"))
        return {"list": [vod]}

    def _article_detail(self, vid, det, cdn):
        title = self._clean(det.get("art_name") or ("写真 " + vid))
        cat_name = self._clean(det.get("art_class") or "")
        field_pairs = [("标题", title)]
        if cat_name:
            field_pairs.append(("分类", cat_name))
        field_pairs.append(("片源", self.lineName))
        field_pairs.append(("编号", vid))
        intro = det.get("art_content") or ""
        content = self._summary(intro, field_pairs)
        eps = []
        for idx, m in enumerate(self._img_re.finditer(str(det.get("art_url") or "")), 1):
            val = json.dumps({"playUrl": m.group(1), "vid": vid}, ensure_ascii=False)
            eps.append("图片 " + str(idx) + "$" + val)
        if not eps:
            val = json.dumps({"vid": vid}, ensure_ascii=False)
            eps.append("正片$" + val)
        pic = str(det.get("art_pic") or "")
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "vod_bg": pic,
            "vod_background": pic,
            "vod_banner": pic,
            "vod_remarks": format_remarks(self.brandName, "图片写真"),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": content,
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(eps),
            "style": {"type": "rect", "ratio": self.posterRatio}
        }
        return {"list": [vod]}

    def _detail(self, video_id):
        vid = str(video_id or "")
        if not vid:
            raise ValueError("empty video id")
        cdn = self._cdn_map()
        r1 = self._api_detail(vid, "1")
        d1 = (r1.get("data") or {}).get("result") if isinstance(r1.get("data"), dict) else {}
        if isinstance(d1, dict) and (d1.get("vod_name") or d1.get("vod_url")):
            return self._video_detail(vid, d1, r1, cdn)
        r2 = self._api_detail(vid, "2")
        d2 = (r2.get("data") or {}).get("result") if isinstance(r2.get("data"), dict) else {}
        if isinstance(d2, dict) and (d2.get("art_name") or d2.get("art_url") or d2.get("art_pic")):
            return self._article_detail(vid, d2, cdn)
        raise ValueError("未找到该视频")

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def _play_result(self, play_url, headers):
        result = {"parse": 0, "playUrl": "", "url": play_url, "header": headers}
        low = play_url.lower()
        path = low.split("?")[0].split("#")[0]
        known = path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".ts", ".mp3", ".m4a", ".aac", ".jpg", ".jpeg", ".png", ".gif", ".webp"))
        if not known:
            result["format"] = "hls"
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        headers = {"User-Agent": self._ua, "Referer": self.siteUrl + "/"}
        play_url = ""
        vid = ""
        try:
            data = json.loads(id)
            if isinstance(data, dict):
                play_url = str(data.get("playUrl") or "").strip()
                vid = str(data.get("vid") or "")
        except Exception:
            pass
        if not play_url and str(id or "").strip().startswith("http"):
            play_url = str(id).strip()
        if play_url.startswith("http"):
            return self._play_result(play_url, headers)
        if vid:
            cdn = self._cdn_map()
            r1 = self._api_detail(vid, "1")
            d1 = (r1.get("data") or {}).get("result") if isinstance(r1.get("data"), dict) else {}
            if isinstance(d1, dict):
                play = self._build_play(d1.get("vod_url") or "", d1.get("vod_server_id") or "", cdn)
                if not play and d1.get("vod_url") and not str(d1.get("vod_url")).startswith("http"):
                    cdn2 = self._cdn_map(force=True)
                    play = self._build_play(d1.get("vod_url") or "", d1.get("vod_server_id") or "", cdn2)
                if play:
                    return self._play_result(play, headers)
        return {"parse": 0, "playUrl": "", "url": "", "header": headers, "msg": "播放地址解析失败"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

