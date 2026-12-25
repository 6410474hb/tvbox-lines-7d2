# -*- coding: utf-8 -*-
"""
源名称：AVHole
网站：https://avhug.com (备用域名 avkeng.com)
说明：
    Nuxt SPA 站点，数据全部走 /api JSON 接口。
    响应包装：{"code":200,"data":"<base64>"} -> base64解码 -> URL解码 -> JSON

    API：
        列表:   /api/movies?page_no={pg}&page_size=20&sort_by=updated_at&sort_order=desc
        筛选:   &tag_code={code} / &is_uncensored=1 / &subtitle_type=2(中文)/1(英文)
        热门:   sort_by=view_count
        搜索:   &keyword={关键词}
        详情:   /api/movies/{title_code}  -> videos[].value = m3u8直链
        分类集: /api/tags/collections      -> 7组tags

    分类 type_id 约定：
        recent:最近更新  hot:热门  uncensored:无码  csub:中文字幕  esub:英文字幕
        tag:{tag_code}:标签筛选（如 tag:massage-parlor）
"""

import sys
import re
import json
import base64
import urllib.parse
import ssl

sys.path.append('..')
try:
    from base.spider import Spider
except ImportError:
    class Spider:
        pass

try:
    import requests as rq
    requests.packages.urllib3.disable_warnings()
except Exception:
    pass

try:
    from requests.adapters import HTTPAdapter

    class _SSLAdapter(HTTPAdapter):
        def init_poolmanager(self, *args, **kwargs):
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            ctx.set_ciphers('DEFAULT:@SECLEVEL=1')
            kwargs['ssl_context'] = ctx
            return super().init_poolmanager(*args, **kwargs)

    _HAS_SSL = True
except Exception:
    _HAS_SSL = False


HOSTS = [
    "https://avhug.com",
    "https://avkeng.com",
]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
TIMEOUT = 20

# 固定分类（tag 分组在 homeContent 时动态拉取补充）
FIXED_CATS = [
    ("recent", "最近更新"),
    ("hot", "热门播放"),
    ("uncensored", "无码破解"),
    ("csub", "中文字幕"),
    ("esub", "英文字幕"),
]

PAGE_SIZE = 20


class Spider(Spider):
    def init(self, extend=""):
        self.s = rq.Session()
        if _HAS_SSL:
            a = _SSLAdapter()
            self.s.mount('https://', a)
            self.s.mount('http://', a)
        self.s.verify = False
        self.s.headers.update({
            'User-Agent': UA,
            'Accept': 'application/json, */*',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': HOSTS[0] + '/zh',
            'Origin': HOSTS[0],
        })
        self._host = HOSTS[0]
        self._tags_loaded = False
        return ""

    # ---------- API 基础 ----------
    def _api(self, path):
        """请求 API 并解码: b64 -> unquote -> json"""
        for h in HOSTS:
            url = path if path.startswith('http') else h + path
            for _ in range(2):
                try:
                    r = self.s.get(url, timeout=TIMEOUT, verify=False)
                    if r.status_code == 200:
                        j = r.json()
                        if j.get('code') == 200 and j.get('data'):
                            raw = base64.b64decode(j['data']).decode('utf-8')
                            self._host = h
                            return json.loads(urllib.parse.unquote(raw))
                        return j
                except Exception:
                    pass
        return {}

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    # ---------- 首页 ----------
    def homeContent(self, filter=False):
        result = {"class": [], "list": []}
        # 固定分类
        for cid, cname in FIXED_CATS:
            result["class"].append({"type_id": cid, "type_name": cname})
        # 动态加载 tag 分组（每组取推荐 tags，避免分类过多）
        try:
            if not self._tags_loaded:
                self._tag_groups = self._load_tag_groups()
                self._tags_loaded = True
            for group_name, tags in self._tag_groups:
                for t in tags[:8]:
                    result["class"].append({
                        "type_id": f"tag:{t['code']}",
                        "type_name": f"{group_name}·{t['name']}",
                    })
        except Exception:
            pass
        # 首页列表 = 最近更新
        try:
            d = self._api(f"/api/movies?page_no=1&page_size={PAGE_SIZE}&sort_by=updated_at&sort_order=desc")
            result["list"] = self._parse_list(d)
        except Exception:
            pass
        return result

    def homeVideoContent(self):
        try:
            d = self._api(f"/api/movies?page_no=1&page_size={PAGE_SIZE}&sort_by=updated_at&sort_order=desc")
            return {"list": self._parse_list(d)}
        except Exception:
            return {"list": []}

    def _load_tag_groups(self):
        """拉取 tags/collections，返回 [(组名, [{code,name}...]), ...]"""
        groups = []
        c = self._api("/api/tags/collections")
        if isinstance(c, list):
            for item in c:
                gname = item.get('name_zh') or item.get('name') or ''
                tags = []
                for t in (item.get('tags') or []):
                    # 只取推荐 tag，数量太多会刷屏
                    if t.get('is_recommend'):
                        tags.append({
                            'code': t.get('name_code', ''),
                            'name': t.get('name_zh') or t.get('name', ''),
                        })
                if gname and tags:
                    groups.append((gname, tags))
        return groups

    # ---------- 分类 ----------
    def categoryContent(self, tid, pg=1, filter=False, extend=""):
        try:
            p = max(int(str(pg)), 1)
        except Exception:
            p = 1
        tid = str(tid or "").strip()

        q = f"page_no={p}&page_size={PAGE_SIZE}"
        if tid == "hot":
            q += "&sort_by=view_count&sort_order=desc"
        else:
            q += "&sort_by=updated_at&sort_order=desc"
        if tid == "uncensored":
            q += "&is_uncensored=1"
        elif tid == "csub":
            q += "&subtitle_type=2"
        elif tid == "esub":
            q += "&subtitle_type=1"
        elif tid.startswith("tag:"):
            q += "&tag_code=" + urllib.parse.quote(tid[4:])

        d = self._api(f"/api/movies?{q}")
        lst = self._parse_list(d)

        total = d.get('total', 0) or 0
        # total 字段在部分筛选下不准确，用列表长度推断
        pagecount = p + 1 if len(lst) >= PAGE_SIZE else p
        if total:
            pc = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if pc > pagecount:
                pagecount = pc
        return {
            "page": p,
            "pagecount": pagecount,
            "limit": PAGE_SIZE,
            "total": total or pagecount * PAGE_SIZE,
            "list": lst,
        }

    # ---------- 搜索 ----------
    def searchContent(self, key, quick=False, pg="1"):
        k = str(key or "").strip()
        if not k:
            return {"list": []}
        try:
            p = max(int(str(pg)), 1)
        except Exception:
            p = 1
        d = self._api(
            f"/api/movies?page_no={p}&page_size={PAGE_SIZE}"
            f"&sort_by=updated_at&sort_order=desc&keyword={urllib.parse.quote(k)}"
        )
        return {"list": self._parse_list(d)}

    # ---------- 详情 ----------
    def detailContent(self, ids):
        vid = str(ids[0] if isinstance(ids, list) else ids or "").strip("/")
        # vid 是 title_code（番号），可能带 /zh/movies/ 前缀
        if '/movies/' in vid:
            vid = vid.split('/movies/')[-1]
        if not vid:
            return {"list": []}

        d = self._api(f"/api/movies/{urllib.parse.quote(vid)}")
        if not d or not d.get('id'):
            return {"list": []}

        title = d.get('title_zh') or d.get('title') or d.get('title_jp') or vid
        pic = d.get('cover', '')

        # 简介：站点 API 的 desc 字段为空，用现有字段组装
        desc = self._build_desc(d)

        # 女优
        actors = []
        for a in (d.get('actresses') or []):
            nm = a.get('name_zh') or a.get('name') or ''
            if nm:
                actors.append(nm)

        # 标签作为类型
        classes = []
        for t in (d.get('tags') or []):
            nm = t.get('name_zh') or t.get('name') or ''
            if nm:
                classes.append(nm)

        # 播放地址: videos[].value (m3u8直链)
        play_urls = []
        for v in (d.get('videos') or []):
            u = (v.get('value') or '').strip()
            if u.startswith('http'):
                label = v.get('label') or ('高清' if v.get('type') == 'UrlHls' else '线路')
                play_urls.append((label, u))
        if not play_urls:
            play_urls.append(('播放', ''))

        remarks = []
        if d.get('is_uncensored'):
            remarks.append('无码')
        if d.get('is_hd'):
            remarks.append('高清')
        st = d.get('subtitle_type')
        if st == 2:
            remarks.append('中字')
        elif st == 1:
            remarks.append('英字')

        vod = {
            "vod_id": d.get('title_code') or vid,
            "vod_name": self._nice_name(d.get('title_code'), title),
            "vod_pic": pic,
            "vod_content": desc,
            "vod_year": (d.get('updated_at') or '')[:4],
            "vod_area": "日本",
            "vod_actor": ','.join(actors),
            "vod_director": "",
            "vod_class": ','.join(classes),
            "vod_remarks": ' '.join(remarks),
            "vod_play_from": "$$$".join(lb for lb, _ in play_urls),
            "vod_play_url": "$$$".join(f"播放${u}" for _, u in play_urls),
        }
        return {"list": [vod]}

    # ---------- 播放 ----------
    def playerContent(self, flag, id, vipFlags=None, vipIds=None):
        url = str(id or "").strip()
        if not url:
            return {"url": ""}
        if url.startswith('http'):
            return {
                "parse": 0,
                "url": url,
                "header": {
                    "User-Agent": UA,
                    "Referer": self._host + "/",
                },
            }
        return {"url": ""}

    def localProxy(self, param):
        return None

    # ---------- 列表解析 ----------
    def _parse_list(self, d):
        result = []
        if not isinstance(d, dict):
            return result
        for m in (d.get('list') or []):
            vid = m.get('title_code') or str(m.get('id') or '')
            if not vid:
                continue
            title = m.get('title_zh') or m.get('title') or m.get('title_jp') or vid
            # 备注：无码/高清/字幕/观看数
            rem = []
            if m.get('is_uncensored'):
                rem.append('无码')
            if m.get('is_hd'):
                rem.append('高清')
            st = m.get('subtitle_type')
            if st == 2:
                rem.append('中字')
            elif st == 1:
                rem.append('英字')
            vc = m.get('view_count')
            if isinstance(vc, int) and vc > 0:
                rem.append(f'{vc}次' if vc < 10000 else f'{vc/10000:.1f}万')
            result.append({
                "vod_id": vid,
                "vod_name": self._nice_name(m.get('title_code'), title),
                "vod_pic": m.get('cover', ''),
                "vod_remarks": ' '.join(rem),
            })
        return result

    @staticmethod
    def _nice_name(code, title):
        """标题拼接：番号 + 标题（标题已含番号则不重复）"""
        code = (code or '').strip()
        title = (title or '').strip()
        if not code:
            return title
        if title.upper().startswith(code.upper()):
            return title
        return f"{code} {title}"

    @staticmethod
    def _fmt_count(n):
        """数字格式化：12345 -> 1.2万"""
        try:
            n = int(n)
        except Exception:
            return ''
        if n >= 100000000:
            return f"{n/100000000:.1f}亿"
        if n >= 10000:
            return f"{n/10000:.1f}万"
        return str(n)

    def _build_desc(self, d):
        """站点无简介数据，用字段组装详情简介"""
        lines = []

        # 番号
        code = d.get('title_code') or ''
        if code:
            lines.append(f"番号：{code}")

        # 女优
        actresses = []
        for a in (d.get('actresses') or []):
            nm = a.get('name_zh') or a.get('name') or ''
            if nm:
                actresses.append(nm)
        if actresses:
            lines.append("女优：" + " / ".join(actresses))

        # 标签
        tags = []
        for t in (d.get('tags') or []):
            nm = t.get('name_zh') or t.get('name') or ''
            if nm:
                tags.append(nm)
        if tags:
            lines.append("标签：" + " / ".join(tags))

        # 属性
        attrs = []
        if d.get('is_uncensored'):
            attrs.append('无码破解')
        if d.get('is_hd'):
            attrs.append('高清')
        if d.get('is_updating'):
            attrs.append('连载中')
        st = d.get('subtitle_type')
        if st == 2:
            attrs.append('中文字幕')
        elif st == 1:
            attrs.append('英文字幕')
        if attrs:
            lines.append("属性：" + " / ".join(attrs))

        # 热度
        vc = self._fmt_count(d.get('view_count'))
        sc = self._fmt_count(d.get('saved_count'))
        if vc:
            heat = f"播放 {vc} 次"
            if sc:
                heat += f" · {sc} 人收藏"
            lines.append("热度：" + heat)

        # 更新时间
        ua = (d.get('updated_at') or '')
        if ua:
            lines.append("更新：" + ua[:10].replace('-', '/'))

        # 日文原名（与中文标题不同才显示）
        title_jp = (d.get('title_jp') or '').strip()
        title_zh = (d.get('title_zh') or '').strip()
        if title_jp and title_jp != title_zh:
            lines.append("")
            lines.append("日文原名：")
            lines.append(title_jp)

        return "\n".join(lines)
