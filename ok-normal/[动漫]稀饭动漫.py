# 本资源来源于互联网公开渠道，仅可用于个人学习爬虫技术。
# 严禁将其用于任何商业用途，下载后请于 24 小时内删除，搜索结果均来自源站，本人不承担任何责任。
# junyouyun

import re
import json
from urllib.parse import quote, urljoin
import requests
from bs4 import BeautifulSoup
from base.spider import Spider

BASE = "https://next.xifanacg.com"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Referer": BASE,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

SORT_OPTIONS = [
    {"n": "最新", "v": "created_at"},
    {"n": "最热", "v": "view_count"},
    {"n": "评分", "v": "bangumi_score"},
]


# ------------------------------------------------------------------ 工具
def _js_unescape(s):
    """RSC payload 里的字符串是 JS 字符串转义过的一层，例如 \\" 需要还原为 \"。"""
    if not s:
        return s
    s = s.replace('\\"', '"')
    s = s.replace("\\'", "'")
    s = s.replace('\\/', '/')
    s = s.replace('\\n', '\n')
    s = s.replace('\\r', '\r')
    s = s.replace('\\t', '\t')
    return s


def _raw_json_after(text, prefix):
    """在 text 中找 `"key":` 后紧跟的 JSON 对象/数组并直接解码。"""
    idx = text.find(prefix)
    if idx < 0:
        return None
    start = idx + len(prefix)
    n = len(text)
    while start < n and text[start] in ' \t\r\n':
        start += 1
    if start >= n or text[start] not in '{[':
        return None
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except Exception:
        return None


class Spider(Spider):

    def init(self, extend=""):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def _get(self, url):
        r = self.session.get(url, timeout=20)
        # 强制指定 utf-8 彻底解决页面乱码问题
        r.encoding = "utf-8"
        return r.text

    # ------------------------------------------------------------------ 通用卡片解析
    def _parse_cards(self, html):
        soup = BeautifulSoup(html, "html.parser")
        items, seen = [], set()
        for a in soup.select('a[href^="/anime/"]'):
            m = re.match(r"^/anime/(\d+)", a.get("href", ""))
            if not m:
                continue
            vid = m.group(1)
            if vid in seen:
                continue
            img = a.find("img")
            if not img:
                continue
            seen.add(vid)

            pic = img.get("src") or ""
            if not pic:
                srcset = img.get("srcset") or ""
                if srcset:
                    pic = srcset.split(",")[0].strip().split(" ")[0]

            title = ""
            pt = a.find("p", attrs={"title": True})
            if pt:
                title = pt.get("title", "") or ""
            if not title:
                title = a.get("aria-label", "") or ""
            if not title:
                p = a.find("p")
                title = p.get_text(strip=True) if p else ""

            remarks = ""
            for tag in a.find_all(["div", "span"]):
                txt = tag.get_text(strip=True)
                if txt and len(txt) <= 30 and re.search(r"(更新至|全\s*\d+\s*集|第\s*\d+\s*[集话])", txt):
                    remarks = txt
                    break

            items.append({
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": pic,
                "vod_remarks": remarks,
            })
        return items

    # ------------------------------------------------------------------ 首页
    def homeContent(self, filter):
        classes = [
            {"type_name": "连载新番", "type_id": "1"},
            {"type_name": "完结旧番", "type_id": "2"},
            {"type_name": "剧场版", "type_id": "3"},
            {"type_name": "美漫", "type_id": "4"},
        ]
        filters = {
            tid: [{"key": "sort", "name": "排序", "value": SORT_OPTIONS}]
            for tid in ["1", "2", "3", "4"]
        }
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        try:
            return {"list": self._parse_cards(self._get(f"{BASE}/recent"))}
        except Exception:
            return {"list": []}

    # ------------------------------------------------------------------ 分类
    def categoryContent(self, tid, pg, filter, extend):
        url = f"{BASE}/browse?type={tid}&page={pg}"
        sort = (extend or {}).get("sort", "")
        if sort:
            url += f"&sort={sort}"
        try:
            items = self._parse_cards(self._get(url))
        except Exception:
            items = []
        return {
            "list": items,
            "page": int(pg),
            "pagecount": 999 if items else 1,
            "limit": len(items) or 20,
            "total": 99999 if items else 0,
        }

    # ------------------------------------------------------------------ 详情
    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, list) else ids
        url = f"{BASE}/anime/{vid}"
        try:
            html = self._get(url)
        except Exception:
            return {"list": [{"vod_id": vid, "vod_name": "获取失败"}]}

        unescaped = _js_unescape(html)
        anime = _raw_json_after(unescaped, '"anime":') or {}
        sources = _raw_json_after(unescaped, '"sources":') or []

        soup = BeautifulSoup(html, "html.parser")
        name = anime.get("title") or ""
        if not name:
            h = soup.find("h1")
            if h:
                name = h.get_text(strip=True)

        pic = anime.get("cover_url") or ""
        if not pic:
            img = soup.select_one('img[src*="xfmanga"], img[src*="pic/cover"]')
            if img:
                pic = img.get("src", "")

        desc = anime.get("description") or ""
        year = str(anime.get("release_year") or "")
        director = anime.get("director") or ""
        region = anime.get("region") or ""
        remarks = anime.get("remarks") or ""
        score = str(anime.get("bangumi_score") or "")
        actors = anime.get("actors") or []
        actor = ",".join(actors) if isinstance(actors, list) else (actors or "")

        # ---- 选集提取 ----
        play_from, play_url = [], []
        for src in sources:
            src_name = src.get("name") or "默认"
            src_code = src.get("code") or ""
            eps = []
            for ep in src.get("episodes", []):
                ep_id = ep.get("id")
                if not ep_id:
                    continue
                ep_num = ep.get("episode_number") or 0
                ep_title = ep.get("title") or ""
                ep_url = f"{BASE}/anime/{vid}/play/{ep_id}"
                if src_code:
                    ep_url += f"?source={src_code}"
                if ep_num:
                    ep_name = f"第{int(ep_num):02d}集"
                else:
                    ep_name = f"EP{ep_id}"
                if ep_title:
                    ep_name += f" {ep_title}"
                eps.append(f"{ep_name}${ep_url}")
            if eps:
                play_from.append(src_name)
                play_url.append("#".join(eps))

        # 兜底
        if not play_url:
            eps, dom_seen = [], set()
            for a in soup.select('a[href*="/play/"]'):
                href = a.get("href", "")
                if not href:
                    continue
                full = urljoin(BASE, href)
                if full in dom_seen:
                    continue
                dom_seen.add(full)
                txt = a.get_text(strip=True) or "播放"
                eps.append(f"{txt}${full}")
            if eps:
                play_from.append("默认")
                play_url.append("#".join(eps))

        vod = {
            "vod_id": str(vid),
            "vod_name": name,
            "vod_pic": pic,
            "vod_content": desc,
            "vod_year": year,
            "vod_area": region,
            "vod_director": director,
            "vod_actor": actor,
            "vod_remarks": remarks,
            "vod_score": score,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        return {"list": [vod]}

    # ------------------------------------------------------------------ 搜索
    def searchContent(self, key, quick, pg="1"):
        url = f"{BASE}/search?q={quote(key)}"
        if str(pg) != "1":
            url += f"&page={pg}"
        try:
            return {"list": self._parse_cards(self._get(url)), "page": int(pg)}
        except Exception:
            return {"list": [], "page": int(pg)}

    # ------------------------------------------------------------------ 播放
    def playerContent(self, flag, video_id, vipFlags):
        if not video_id.startswith("http"):
            video_id = urljoin(BASE, video_id)
            
        try:
            html = self._get(video_id)
        except Exception:
            return {"parse": 1, "url": video_id}

        url = ""
        # 1. 优先从 <video> 标签提取真实直链
        m = re.search(r'<video[^>]+?src="([^"]+)"', html)
        if m:
            url = m.group(1)
        else:
            # 2. 从 RSC 数据中提取
            m = re.search(r'"url"\s*:\s*"(https?://[^"]+\.(?:m3u8|mp4)[^"]*)"', _js_unescape(html))
            if m:
                url = m.group(1).replace("\\/", "/")

        if url:
            url = url.replace("&amp;", "&")
            # 重点修复：返回 headers，带上 Referer 绕过 CDN 防盗链
            return {
                "parse": 0,
                "url": url,
                "header": {
                    "User-Agent": HEADERS["User-Agent"],
                    "Referer": BASE
                }
            }
        
        # 如果找不到直链，降级使用 Fongmi 的内置嗅探器解析原网页
        return {"parse": 1, "url": video_id}

    # ------------------------------------------------------------------ 其它
    def getName(self):
        return "xifanacg"

    def destroy(self):
        if hasattr(self, "session"):
            self.session.close()