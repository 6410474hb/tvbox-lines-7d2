#!/usr/bin/env python
# -*- coding: utf-8 -*-
# Vidhub TVBox Python Spider
# 站点: vidhub.cc / vidhub.tv / vidhub1.cc / vidhub2.top (maccms 苹果CMS)
#
# 接口结构:
#   分类       /vodtype/{id}.html            1电影 2连续剧 3综艺 4动漫 (子: 6动作/7喜剧/8爱情/9科幻/10恐怖/11剧情/12战争/20犯罪/21惊悚/22冒险/23悬疑/25武侠/26奇幻/27动画电影/30纪录)
#   筛选+翻页  /vodshow/{cid}-----------.html?page=N   (10 段: cid-type-area-year-lang-starism-updater-tag-page)
#   详情       /voddetail/{vid}.html         SSR 多线路+集数
#   播放       /vodplay/{vid}-{line}-{ep}.html  -> iframe src=/player/?u={动态token}&i=&n=&s=&t=&l=&vn=&en=
#              -> 请求 iframe -> config.url = 真实 m3u8
#   搜索       /vodsearch/{关键词}-------------.html

import re
import urllib.parse

import requests
from base.spider import Spider

HOSTS = ["https://vidhub.tv", "https://vidhub1.cc", "https://vidhub2.top", "https://vidhub.cc"]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36")


class Spider(Spider):

    def init(self, extend="{}"):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": UA,
            "Accept-Language": "zh-CN,zh;q=0.9",
        })
        self.host = HOSTS[0]
        self._probe_host()

    def getName(self):
        return "Vidhub"

    # ------------------------------------------------ 基础

    def _probe_host(self):
        for h in HOSTS:
            try:
                r = self.session.get(h + "/", timeout=12)
                if r.status_code == 200 and "Vidhub" in r.text:
                    self.host = h
                    return
            except Exception:
                continue
        self.host = HOSTS[0]

    def get(self, path, params=None):
        url = self.host + path
        for attempt in range(3):
            try:
                r = self.session.get(url, params=params,
                                     headers={"Referer": self.host + "/"}, timeout=20)
                return r.text
            except Exception:
                idx = HOSTS.index(self.host) if self.host in HOSTS else 0
                self.host = HOSTS[(idx + 1) % len(HOSTS)]
                url = self.host + path
        return ""

    # ------------------------------------------------ 首页

    def homeContent(self, filter):
        classes = [
            {"type_name": "电影", "type_id": "1"},
            {"type_name": "连续剧", "type_id": "2"},
            {"type_name": "综艺", "type_id": "3"},
            {"type_name": "动漫", "type_id": "4"},
        ]
        sub = {"1": [("6", "动作片"), ("7", "喜剧片"), ("8", "爱情片"), ("9", "科幻片"),
                     ("10", "恐怖片"), ("11", "剧情片"), ("12", "战争片"), ("26", "奇幻片")],
               "2": [("13", "国产剧"), ("14", "港剧"), ("15", "日剧"), ("16", "韩剧"),
                     ("17", "美剧"), ("18", "泰剧"), ("19", "台剧"), ("24", "短剧")],
               "3": [("22", "冒险"), ("23", "悬疑"), ("28", "内地综艺"),
                     ("29", "港台综艺")],
               "4": [("27", "动画电影"), ("20", "犯罪"), ("21", "惊悚"),
                     ("25", "武侠")]}
        filters = {}
        for tid, subs in sub.items():
            filters[tid] = [
                {"key": "type", "name": "分类", "value": [{"n": n, "v": sid} for sid, n in subs]},
                {"key": "year", "name": "年份", "value": [
                    {"n": "2026", "v": "2026"}, {"n": "2025", "v": "2025"},
                    {"n": "2024", "v": "2024"}, {"n": "2023", "v": "2023"},
                    {"n": "2022", "v": "2022"}, {"n": "2021", "v": "2021"},
                    {"n": "2020", "v": "2020"}]},
                {"key": "area", "name": "地区", "value": [
                    {"n": "大陆", "v": "大陆"}, {"n": "香港", "v": "香港"},
                    {"n": "台湾", "v": "台湾"}, {"n": "美国", "v": "美国"},
                    {"n": "韩国", "v": "韩国"}, {"n": "日本", "v": "日本"}]},
            ]
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        html = self.get("/")
        videos = self._parse_cards(html)
        return {"list": videos[:24]} if videos else {"list": []}

    # ------------------------------------------------ 卡片解析

    def _parse_cards(self, html):
        result = []
        # 按 module-item"> 切块, 每块到下一个 module-item 或结尾
        parts = re.split(r'<div class="module-item">', html)[1:]
        for blk in parts:
            # 块内找第一个 voddetail 链接(带 title)
            vid_m = re.search(r'href="/voddetail/(\d+)\.html"[^>]*title="([^"]+)"', blk)
            if not vid_m:
                vid_m = re.search(r'href="/voddetail/(\d+)\.html"', blk)
                if not vid_m:
                    continue
                vid, name = vid_m.group(1), ""
                nm = re.search(r'title="([^"]+)"', blk)
                if nm:
                    name = nm.group(1)
            else:
                vid, name = vid_m.group(1), vid_m.group(2)
            pic_m = re.search(r'data-src="([^"]+)"', blk)
            pic = pic_m.group(1) if pic_m else ""
            note_m = re.search(r'module-item-text">([^<]+)</div>', blk)
            note = note_m.group(1).strip() if note_m else ""
            if name:
                result.append({"vod_id": vid, "vod_name": name,
                               "vod_pic": pic, "vod_remarks": note})
        return result

    # ------------------------------------------------ 分类

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend or {}
        ftype = extend.get("type", "")
        area = extend.get("area", "")
        year = extend.get("year", "")
        try:
            pg = int(pg)
        except (TypeError, ValueError):
            pg = 1
        # 该站 vodshow 只用第 1 段 (cid), 其他 11 段位忽略, 按 type 切换实际 cid
        # 子分类映射: 6动作 -> cid=6, 7喜剧 -> cid=7 等(子分类 id 直接当主分类 cid)
        real_tid = ftype if ftype else tid
        seg = "%s-----------" % real_tid
        path = "/vodshow/%s.html" % urllib.parse.quote(seg, safe="/-_.html:()")
        html = self.get(path, params={"page": pg})
        videos = self._parse_cards(html)
        pagecount = pg if len(videos) < 30 else pg + 1
        return {"list": videos, "page": pg, "pagecount": pagecount,
                "limit": "30", "total": pagecount * 30}

    # ------------------------------------------------ 详情

    def detailContent(self, ids):
        vid = str(ids[0])
        html = self.get("/voddetail/%s.html" % vid)
        if not html:
            return {"list": []}

        # 标题 + 副标题(又名)
        tm = re.search(r'<h1[^>]*>([\s\S]{0,200}?)</h1>', html)
        title = re.sub(r'<[^>]+>', '', tm.group(1)).strip() if tm else ""
        alt = ""
        sm = re.search(r'<h2[^>]*title="([^"]+)"[^>]*>([^<]+)</h2>', html)
        if sm:
            alt = sm.group(2).strip()

        # 类型: 第一个 /vodtype 链接
        vtype = ""
        tm2 = re.search(r'video-info-aux[\s\S]{0,1000}?</div>', html)
        if tm2:
            vm = re.search(r'href="/vodtype/\d+\.html"[^>]*title="([^"]+)"', tm2.group(0))
            if vm:
                vtype = vm.group(1).strip()

        # 标签(多个, 年份固定 4 位数字, 地区在末尾前一个非数字的)
        tags = re.findall(r'tag-link"[^>]*>([^<]+)</a>', html)
        year = ""
        area = ""
        for t in tags:
            t = t.strip()
            if not year and re.fullmatch(r"\d{4}", t):
                year = t
            elif not t.isdigit() and "综艺" not in t and "剧" not in t and "片" not in t and t != vtype:
                # 第一个看起来像地区的(不含类型/分类关键词)
                if not area:
                    area = t

        # 导演/主演: 标签后跟 <div class="video-info-item video-info-actor"> ... </div>
        director = actor = ""
        for rm in re.finditer(
                r'(导演|主演)[：:]\s*</span>\s*'
                r'<div class="video-info-item video-info-actor">([\s\S]{0,3000}?)</div>',
                html):
            names = [x.strip() for x in re.findall(r'<a[^>]*>([^<]+)</a>', rm.group(2)) if x.strip()]
            if rm.group(1) == "导演" and not director:
                director = "/".join(names)
            elif names and not actor:
                actor = "/".join(names)[:120]

        # 简介
        im = re.search(r'剧情介绍：\s*([^<"]+?)(?=["<])', html)
        content = im.group(1).strip() if im else ""

        # 线路名: module-tab-item 的 data-dropdown-value
        lines = re.findall(r'data-dropdown-value="([^"]+)"', html)
        if not lines:
            lines = re.findall(r'module-tab-item[^>]*>([\s\S]{0,60}?)</', html)
            lines = [re.sub(r'<[^>]+>', '', x).strip() for x in lines if x.strip()]

        # 集数块: 每个 module-player-list 块包含 vodplay 链接
        main_i = html.find("module-player-list")
        seg = html[main_i:] if main_i > 0 else html
        blocks = re.split(r'<div class="module-list module-player-list[^"]*"[^>]*>', seg)[1:]

        play_from = []
        play_list = []
        for idx in range(max(len(lines), len(blocks))):
            blk = blocks[idx] if idx < len(blocks) else ""
            # 集数: href="/vodplay/x-y-z.html" ... <span>集名</span> (跳过 title="立即播放")
            eps = re.findall(
                r'href="/vodplay/(\d+-\d+-\d+)\.html"[^>]*>[\s\S]{0,120}?<span[^>]*>([^<]+)</span>',
                blk)
            if not eps:
                eps = re.findall(
                    r'href="/vodplay/(\d+-\d+-\d+)\.html"[^>]*title="([^"]+)"', blk)
            # 去重保留顺序(同集 id 可能多次出现)
            seen = set()
            uniq = []
            for ep_id, ep_name in eps:
                if ep_id in seen:
                    continue
                seen.add(ep_id)
                uniq.append((ep_id, ep_name))
            if not uniq:
                continue
            name = lines[idx].strip() if idx < len(lines) and lines[idx].strip() else ("线路%d" % (idx + 1))
            play_from.append(name)
            play_list.append("#".join("%s$%s" % (n.strip(), eid) for eid, n in uniq))

        if not play_from:
            return {"list": []}

        return {"list": [{
            "vod_id": vid,
            "vod_name": title or vid,
            "vod_sub": alt,
            "type_name": vtype,
            "vod_year": year,
            "vod_area": area,
            "vod_actor": actor,
            "vod_director": director,
            "vod_content": content,
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_list),
        }]}

    # ------------------------------------------------ 搜索

    def searchContent(self, key, quick, pg="1"):
        # /vodsearch/{关键词}-------------.html
        # 该站搜索被 4 位数字图形验证码保护, 用 ddddocr 本地识别, 失败时返回空
        path = "/vodsearch/%s-------------.html" % urllib.parse.quote(key)
        try:
            import ddddocr
            ocr = getattr(self, "_ocr", None)
            if ocr is None:
                ocr = ddddocr.DdddOcr(show_ad=False, beta=True)
                self._ocr = ocr
            # 触发验证码 (必须先访问搜索页, 拿到当前 session 的 verify 绑定)
            self.session.headers["Referer"] = self.host + "/"
            self.session.get(self.host + path, timeout=12)
            html = ""
            for attempt in range(5):
                cap_bytes = self.session.get(self.host + "/verify/index.html", timeout=12).content
                raw = ocr.classification(cap_bytes)
                # 后处理: O/o→0, 剔除非数字
                code = "".join(c if c.isdigit() else "0" for c in raw[:8])
                code = (code + "0000")[:4]  # 不足 4 位补 0
                if not code.isdigit() or len(code) != 4:
                    continue
                r = self.session.post(self.host + path,
                                      data={"vod_search_verify_code": code},
                                      headers={"Referer": self.host + path},
                                      timeout=15)
                html = r.text
                if "module-item" in html and "请输入验证码" not in html:
                    break
                html = ""
            if not html:
                return {"list": [], "page": pg}
        except Exception:
            return {"list": [], "page": pg}
        videos = self._parse_cards(html)
        return {"list": videos[:20], "page": pg}

    # ------------------------------------------------ 播放

    def playerContent(self, flag, id, vipFlags):
        pid = str(id)
        if not re.fullmatch(r"\d+-\d+-\d+", pid):
            return {"parse": 1, "url": "", "header": ""}
        play_html = self.get("/vodplay/%s.html" % pid)
        # 提取 iframe src (含动态 token u 和其他参数)
        im = re.search(r'<iframe[^>]+src="(/player/\?[^"]+)"', play_html)
        if not im:
            return {"parse": 1, "url": "", "header": ""}
        iframe_url = im.group(1).replace("&amp;", "&")
        # 请求 iframe, 从 config 拿真实 url
        if_html = self.get(iframe_url)
        um = re.search(r'"url"\s*:\s*"([^"]+)"', if_html)
        if um and um.group(1):
            url = um.group(1).replace("\\/", "/")
            return {"parse": 0, "url": url, "header": {"User-Agent": UA, "Referer": self.host + "/"}}
        # 某些线路 url 为空(可能是外链/解析), 返回 parse 模式走 iframe
        return {"parse": 1, "url": self.host + iframe_url, "header": {"User-Agent": UA, "Referer": self.host + "/"}}

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoResolve(self, url):
        return url
