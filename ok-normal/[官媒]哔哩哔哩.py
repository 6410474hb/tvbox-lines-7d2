# coding = utf-8
#!/usr/bin/python

from Crypto.Util.Padding import unpad, pad
from urllib.parse import unquote, quote
from Crypto.Cipher import ARC4, AES
from base.spider import Spider
from bs4 import BeautifulSoup
import requests
import base64
import json
import time
import sys
import re

sys.path.append('..')

xurl = "https://api.bilibili.com"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36 Edg/134.0.0.0',
    'Referer': 'https://www.bilibili.com',
}

class Spider(Spider):
    def getName(self):
        return "首页"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeContent(self, filter):
        return {
            "class": [
                {"type_id": "1001", "type_name": "影视"},
                
                # 新增搜索分类
                  {"type_id": "search_热门", "type_name": "🔥热门"},
                  {"type_id": "search_4K", "type_name": "🔥4K资源"},
                  {"type_id": "search_8K", "type_name": "🔥8K资源"},
                   {"type_id": "search_抖音神曲超清", "type_name": "🔥抖音神曲"},
                   {"type_id": "search_演唱会", "type_name": "🔥TG-演唱会"},
                   {"type_id": "search_抖音音乐", "type_name": "🔥抖音音乐MV"},
                {"type_id": "search_沙雕动画", "type_name": "🔥沙雕动画"},
                {"type_id": "search_沙雕动漫", "type_name": "🔥沙雕动漫"}, 
                {"type_id": "search_搞笑", "type_name": "🔥搞笑"},
                {"type_id": "search_8k", "type_name": "🔥8k"},
                {"type_id": "search_8k演唱会", "type_name": "🔥8k演唱会"},
                {"type_id": "search_8k风景", "type_name": "🔥8k风景"},
                {"type_id": "search_12k", "type_name": "🔥12k"},
                {"type_id": "search_4k户外", "type_name": "🔥4k户外"},
                {"type_id": "search_MV", "type_name": "🔥MV"},
                
                {"type_id": "search_短剧", "type_name": "🔥短剧"},
                {"type_id": "search_演唱会", "type_name": "🔥演唱会"},
                {"type_id": "search_粤语", "type_name": "🔥粤语"},
                {"type_id": "search_美食", "type_name": "🍔美食推荐"},
                {"type_id": "1002", "type_name": "娱乐"},
                {"type_id": "1003", "type_name": "音乐"},
                {"type_id": "1004", "type_name": "舞蹈"},
                {"type_id": "1005", "type_name": "动画"},
                {"type_id": "1006", "type_name": "绘画"},
                {"type_id": "1007", "type_name": "鬼畜"},
                {"type_id": "1008", "type_name": "游戏"},
                {"type_id": "1009", "type_name": "资讯"},
                {"type_id": "1010", "type_name": "知识"},
                {"type_id": "1011", "type_name": "人工智能"},
                {"type_id": "1012", "type_name": "科技数码"},
                {"type_id": "1013", "type_name": "汽车"},
                {"type_id": "1014", "type_name": "时尚美妆"},
                {"type_id": "1015", "type_name": "家装房产"},
                {"type_id": "1016", "type_name": "户外潮流"},
                {"type_id": "1017", "type_name": "健身"},
                {"type_id": "1018", "type_name": "体育运动"},
                {"type_id": "1019", "type_name": "手工"},
                {"type_id": "1020", "type_name": "美食"},
                {"type_id": "1021", "type_name": "小剧场"},
                {"type_id": "1022", "type_name": "旅游出行"},
                {"type_id": "1023", "type_name": "三农"},
                {"type_id": "1024", "type_name": "动物"},
                {"type_id": "1025", "type_name": "亲子"},
                {"type_id": "1026", "type_name": "健康"},
                {"type_id": "1027", "type_name": "情感"},
                {"type_id": "1028", "type_name": "神秘学"},
                {"type_id": "1030", "type_name": "生活兴趣"},
                {"type_id": "1031", "type_name": "生活经验"}
            ]
        }

    def categoryContent(self, cid, pg, filter, ext):
        if cid.startswith("search_"):
            keyword = cid.split("_", 1)[1]
            return self.searchContentPage(keyword, False, pg)

        url = f"{xurl}/x/web-interface/region/feed/rcmd?display_id={pg}&request_cnt=15&from_region={cid}"
        res = requests.get(url=url, headers=headerx).json()
        videos = []
        for item in res["data"]["archives"]:
            video = {
                "vod_id": item["bvid"],
                "vod_name": item["title"],
                "vod_pic": item["cover"],
                "vod_remarks": f"播放量：{self.format_views(item['stat']['view'])}",
            }
            videos.append(video)
        return {
            "list": videos,
            "page": pg,
            "pagecount": 9999,
            "limit": 90,
            "total": 999999,
        }

    def format_views(self, num):
        return f"{num / 10000:.1f}万" if num >= 10000 else str(num)

    def detailContent(self, ids):
        result = {}
        videos = []
        did = ids[0]
        url = f"https://www.bilibili.com/video/{did}"
        res = requests.get(url=url, headers=headerx)
        res.encoding = "utf-8"
        res_text = res.text

        start_str, end_str = "window.__INITIAL_STATE__=", "}};"
        s_idx = res_text.find(start_str)
        if s_idx > -1:
            s_idx += len(start_str)
            e_idx = res_text.find(end_str, s_idx)
            if e_idx > -1:
                kjson_text = res_text[s_idx:e_idx] + "}}"
        kjson = json.loads(kjson_text)

        video_data = kjson.get("videoData", {})
        name = video_data.get("title", "未知标题")
        remarks = video_data.get("tname", "")
        director = video_data.get("owner", {}).get("name", "未知作者")
        content = video_data.get("desc", "")

        play_url = ""
        for i in kjson.get("availableVideoList", [{}])[0].get("list", []):
            title = i.get("title", "未知")
            p_num = i.get("p", 1)
            play_url += f"{title}${url}?p={p_num}#"
        play_url = play_url.rstrip("#")

        video = {
            "vod_id": did,
            "vod_name": name,
            "vod_actor": "",
            "vod_director": director,
            "vod_content": content,
            "vod_remarks": remarks,
            "vod_year": "",
            "vod_area": "",
            "vod_play_from": "B站",
            "vod_play_url": play_url,
        }
        videos.append(video)
        result["list"] = videos
        return result

    def playerContent(self, flag, id, vipFlags):
        try:
            params = dict(urllib.parse.parse_qsl(id))
            bvid = params.get("bvid")
            pn = params.get("pn", "1")
            api_url = f"https://api.bilibili.com/x/player/playurl?bvid={bvid}&pn={pn}"
            response = requests.get(api_url, headers=headerx)
            data = response.json()

            if data.get("code") == 0:
                video_url = data["data"]["durl"][0]["url"]
                return {
                    "parse": 0,
                    "url": video_url,
                    "header": headerx,
                }
        except Exception as e:
            pass

        return {
            "parse": 1,
            "jx": 1,
            "url": id,
            "header": headerx,
        }

    def searchContentPage(self, key, quick, page):
        url = f"https://search.bilibili.com/all?keyword={quote(key)}&page={page}"
        res = requests.get(url, headers=headerx)
        res.encoding = "utf-8"
        soup = BeautifulSoup(res.text, "lxml")
        videos = []

        for item in soup.find_all("div", class_="bili-video-card"):
            try:
                link_tag = item.find("a", href=re.compile(r"/video/(BV\w+)"))
                bvid = re.search(r"(BV\w+)", link_tag["href"]).group()

                play_tag = item.find("span", class_="bili-video-card__stats--item")
                play_count = re.search(r"\d+\.?\d*万?", play_tag.get_text()).group() if play_tag else "0"

                videos.append({
                    "vod_id": bvid,
                    "vod_name": item.find("h3").get_text(strip=True),
                    "vod_pic": self.processCover(item.find("img")),
                    "vod_remarks": f"播放：{play_count}"
                })
            except Exception as e:
                continue

        return {
            "list": videos,
            "page": int(page),
            "pagecount": 9999,
            "limit": 90,
            "total": 999999
        }

    def processCover(self, img_tag):
        cover = img_tag.get("src") or img_tag.get("data-src")
        if cover and cover.startswith("//"):
            return f"https:{cover}"
        return cover or ""

    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def localProxy(self, params):
        if params['type'] == "m3u8":
            return self.proxyM3u8(params)
        elif params['type'] == "media":
            return self.proxyMedia(params)
        elif params['type'] == "ts":
            return self.proxyTs(params)
        return None