# OK影视专用爬虫插件 - 追剧网 luwozhuji.com
# 特点：详情页只有简介+选集列表，播放页也是跳转列表，无明显播放器代码
# 策略：把 vodplay 页面直接当作可播放地址返回（parse=0）

import sys
import re
import json
import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry
requests.packages.urllib3.disable_warnings()

from base.spider import Spider

class Spider(Spider):

    def getName(self):
        return "追剧网"

    def init(self, extend=""):
        super().init(extend)
        self.site_url = "https://www.luwozhuji.com"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 10; Mobile) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36",
            "Referer": self.site_url + "/",
            "Accept-Language": "zh-CN,zh;q=0.9"
        }
        self.sess = requests.Session()
        retry = Retry(total=3, backoff_factor=1, status_forcelist=[500, 502, 503, 504])
        adapter = HTTPAdapter(max_retries=retry)
        self.sess.mount("http://", adapter)
        self.sess.mount("https://", adapter)

    def fetch(self, url, timeout=12):
        try:
            res = self.sess.get(url, headers=self.headers, timeout=timeout, verify=False)
            return res
        except:
            return None

    def homeContent(self, filter):
        cate_list = [
            {"type_name": "电影",      "type_id": "dianying"},
            {"type_name": "电视剧",    "type_id": "dianshiju"},
            {"type_name": "综艺",      "type_id": "zongyi"},
            {"type_name": "动漫",      "type_id": "donghuapian"},
            {"type_name": "国产动漫",  "type_id": "dongman"},
            {"type_name": "短剧",      "type_id": "duanju"},
        ]
        return {"class": cate_list}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg) if str(pg).isdigit() else 1
        
        # 站点列表页格式示例：/vodshow/分类--hits---------页码---.html
        # 但很多时候用 --hits- 排序最热门
        list_url = f"{self.site_url}/vodshow/{tid}--hits---------{pg}---.html"
        
        res = self.fetch(list_url)
        video_list = []
        
        if res and res.ok:
            html = res.text
            
            # 常见结构：可能是 <div class="module-item"> 或类似
            # 这里用比较宽松的正则，匹配大多数OK模板风格的列表页
            for match in re.finditer(r'<a[^>]+href="(/voddetail/[^"]+)"[^>]+title="([^"]+)"[^>]*>.*?<img[^>]+src="([^"]+)"', html, re.S | re.I):
                href, name, pic = match.groups()
                
                # 补全地址和图片
                if href.startswith("/"): 
                    href = self.site_url + href
                if pic.startswith("/"): 
                    pic = self.site_url + pic
                elif pic.startswith("//"): 
                    pic = "https:" + pic
                    
                remarks_match = re.search(r'<div class="module-item-text">(.*?)</div>', match.group(0), re.S)
                remarks = remarks_match.group(1).strip() if remarks_match else ""
                
                video_list.append({
                    "vod_id": href,
                    "vod_name": name.strip(),
                    "vod_pic": pic,
                    "vod_remarks": remarks,
                    "style": {"type": "rect", "ratio": 1.33}
                })

        pagecount = pg + 1 if len(video_list) >= 10 else pg  # 保守估计
        
        return {
            "list": video_list,
            "page": pg,
            "pagecount": pagecount,
            "limit": 10,           # 站点实际每页数量不定，此处保守
            "total": 9999
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": [{"vod_name": "ID为空"}]}
            
        vod_id = ids[0]
        res = self.fetch(vod_id)
        if not res or not res.ok:
            return {"list": [{"vod_id": vod_id, "vod_name": "详情页请求失败"}]}

        html = res.text
        
        # 标题（通常在 h1 或 .page-title）
        name_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.S) or \
                     re.search(r'<div class="page-title">.*?>(.*?)</', html, re.S)
        vod_name = name_match.group(1).strip() if name_match else "未知名称"
        
        # 封面（很多页面无图，尝试匹配）
        pic_match = re.search(r'<img[^>]+class="[^"]*lazy[^"]*"[^>]+src="([^"]+)"', html, re.S) or \
                    re.search(r'<img[^>]+src="([^"]+)"[^>]+alt="[^"]*封面"', html, re.S)
        vod_pic = pic_match.group(1) if pic_match else ""
        if vod_pic.startswith("/"): vod_pic = self.site_url + vod_pic
        elif vod_pic.startswith("//"): vod_pic = "https:" + vod_pic
        
        # 简介（常见在 .detail-content 或 .starring 等）
        content_match = re.search(r'(?:剧情介绍|简介|详情|介绍)[:：]?\s*(.*?)(?=<div|<p|<h|\Z)', html, re.S | re.I)
        vod_content = content_match.group(1).strip() if content_match else ""
        
        # ------------------ 核心：提取选集 ------------------
        play_from = "追剧网"
        play_url_parts = []
        
        # 匹配选集列表（常见三种写法）
        for m in re.finditer(r'<a[^>]+href="(/vodplay/[^"]+)"[^>]*>(第\d+集|[^<]+)</a>', html, re.S | re.I):
            url_part, ep_name = m.groups()
            full_url = self.site_url + url_part if url_part.startswith("/") else url_part
            play_url_parts.append(f"{ep_name.strip()}${full_url}")
        
        # 如果上面没匹配到，尝试更宽松匹配
        if not play_url_parts:
            for m in re.finditer(r'href="(/vodplay/[^"]+)"[^>]*>(第[\d零一二三四五六七八九十百]+集?|[^\s<]+)</', html, re.S):
                url_part, ep_name = m.groups()
                full_url = self.site_url + url_part if url_part.startswith("/") else url_part
                play_url_parts.append(f"{ep_name.strip()}${full_url}")
        
        vod_play_url = "#".join(play_url_parts) if play_url_parts else ""
        
        detail = {
            "vod_id": vod_id,
            "vod_name": vod_name,
            "vod_pic": vod_pic,
            "vod_remarks": "",
            "vod_content": vod_content[:300],
            "vod_play_from": play_from,
            "vod_play_url": vod_play_url
        }
        
        return {"list": [detail]}

    def searchContent(self, key, quick, pg=1):
        # 该站搜索URL不明确，暂用分类页模拟（实际效果差）
        # 建议后续抓包确认真实搜索接口
        pg = int(pg) if str(pg).isdigit() else 1
        return self.categoryContent("dianshiju", pg, {}, {})   # 临时用电视剧分类代替

    def playerContent(self, flag, id, vipFlags):
        # 策略：直接返回 vodplay 页面链接，让OK内置播放器尝试处理
        # 如果实际全部失效 → 改成 parse=1 + 提取真实播放地址
        play_url = id.split("\( ")[-1] if " \)" in id else id
        
        return {
            "parse": 0,               # 改成1需要你后续写解析逻辑
            "url": play_url,
            "header": self.headers
        }