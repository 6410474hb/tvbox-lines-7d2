from base.spider import Spider
import requests
import json
import re
from bs4 import BeautifulSoup
import sys
import urllib.parse

sys.path.append('..')


class Spider(Spider):
    def getName(self):
        return "短剧库"

    def init(self, extend):
        self.base_url = "https://so.duanjuku.top"
        # 固定封面图
        self.default_poster = "https://img0.baidu.com/it/u=3072334645,4241266266&fm=253&fmt=auto&app=138&f=JPEG?w=800&h=1067"
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": self.base_url
        }

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def homeContent(self, filter):
        classes = [
            {"type_id": "1", "type_name": "📺 短剧"},
            {"type_id": "day", "type_name": "🔥 24h热门"},
            {"type_id": "week", "type_name": "📈 本站热榜"}
        ]
        
        hot_words = ['娇妻', '阿姨', '夫人', '女友', '老婆', '前妻', '千金', '公主', '宠妻', '女王', 
                     '女神', '甜妻', '都市', '穿越', '隐龙', '绝世', '战神', '归来', '至尊', '神医', 
                     '总裁', '首富', '亿万', '少爷', '王爷', '大佬', '神豪', '天尊', '狂少', '老公', 
                     '逆袭', '保安', '赘婿', '离婚', '闪婚', '爱恨', '老师', '前夫', '龙帅', '萌宝', 
                     '婿', '丐', '虐', '傻', '龙', '总', '婚', '兵', '医']
        
        for word in hot_words:
            classes.append({
                "type_id": f"s_{word}",
                "type_name": f"🔍 {word}"
            })
        
        return {"class": classes}

    def homeVideoContent(self):
        return self.categoryContent("1", "1", None, None)

    def categoryContent(self, tid, pg, filter, ext):
        page = int(pg) if pg else 1
        
        if tid.startswith("s_"):
            keyword = tid.replace("s_", "")
            return self._do_search(keyword, page)
        
        if tid == "1":
            if page == 1:
                url = self.base_url + "/"
            else:
                url = f"{self.base_url}/page_{page}.html"
        elif tid == "day":
            if page == 1:
                url = self.base_url + "/home-day-hot.html"
            else:
                url = f"{self.base_url}/home-day-hot-{page}.html"
        elif tid == "week":
            if page == 1:
                url = self.base_url + "/home-week-hot.html"
            else:
                url = f"{self.base_url}/home-week-hot-{page}.html"
        else:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}
        
        return self._parse_page(url, page)

    def searchContent(self, key, quick, pg="1"):
        page = int(pg) if pg else 1
        search_key = self._extract_title(key)
        print(f"原始输入: {key}")
        print(f"提取关键词: {search_key}")
        return self._do_search(search_key, page)
    
    def searchContentPage(self, key, quick, pg):
        return self.searchContent(key, quick, pg)

    def _extract_title(self, raw):
        """
        万能剧名提取 - 处理所有情况
        
        规则：提取从第一个中文字符开始，到第一个分隔符结束
        分隔符包括：（ ( ， , ： : ＆ & 等
        """
        if not raw:
            return raw
        
        text = raw.strip()
        
        # 1. 移除开头的数字序号和标点（30. / 12- / 84、）
        text = re.sub(r'^\d+[\.\-\、\s]+', '', text)
        
        # 2. 查找第一个分隔符的位置
        separators = ['（', '(', '，', ',', '：', ':', '＆', '&', '、', '。', '；', ';']
        
        first_sep_index = len(text)
        for sep in separators:
            idx = text.find(sep)
            if idx != -1 and idx < first_sep_index:
                first_sep_index = idx
        
        # 3. 截取分隔符之前的内容
        if first_sep_index < len(text):
            text = text[:first_sep_index]
        
        # 4. 清理首尾空格
        text = text.strip()
        
        # 5. 如果结果为空，返回原标题的前10个字符
        if len(text) < 2:
            temp = re.sub(r'^\d+[\.\-\、\s]+', '', raw)
            text = temp[:10] if len(temp) > 10 else temp
        
        return text

    def _do_search(self, keyword, page):
        encoded = urllib.parse.quote(keyword)
        if page == 1:
            url = f"{self.base_url}/search.php?q={encoded}"
        else:
            url = f"{self.base_url}/search.php?q={encoded}&page={page}"
        print(f"搜索URL: {url}")
        return self._parse_page(url, page)

    def _parse_page(self, url, current_page):
        """解析列表页 - 过滤置顶项和广告"""
        try:
            response = requests.get(url, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, 'html.parser')

            videos = []
            items = soup.select("ul.erx-list > li.item")

            for item in items:
                # 1. 跳过置顶项（class 包含 istop）
                if "istop" in item.get("class", []):
                    continue
                
                link_elem = item.select_one("div.a > a.main")
                if not link_elem:
                    continue
                
                href = link_elem.get("href", "")
                if not href:
                    continue
                
                # 2. 跳过夸克群链接和资源库链接
                if "pan.quark.cn" in href or "jihepan.top" in href:
                    continue
                
                title = link_elem.get_text(strip=True)
                if not title:
                    title = "未知"
                
                # 3. 跳过标题中含有广告关键词的项
                skip_keywords = ["置顶", "加群", "资源库", "夸克", "鸡盒", "完整资源库"]
                should_skip = False
                for kw in skip_keywords:
                    if kw in title:
                        should_skip = True
                        break
                if should_skip:
                    continue
                
                if href.startswith("/"):
                    vod_id = self.base_url + href
                else:
                    vod_id = href
                
                remark = ""
                ep_match = re.search(r'（(\d+)集）', title)
                if ep_match:
                    remark = f"{ep_match.group(1)}集"
                
                videos.append({
                    "vod_id": vod_id,
                    "vod_name": title,
                    "vod_pic": self.default_poster,
                    "vod_remarks": remark
                })
            
            total_pages = self._get_total_pages(soup, url)
            
            return {
                'list': videos,
                'page': current_page,
                'pagecount': total_pages,
                'limit': 20,
                'total': len(videos)
            }
        except Exception as e:
            print(f"解析错误: {e}")
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0}

    def _get_total_pages(self, soup, url):
        try:
            pagebar = soup.select_one(".erx-pagebar")
            if pagebar:
                max_page = 1
                for link in pagebar.select("a"):
                    href = link.get("href", "")
                    match = re.search(r'[?&]page=(\d+)|/page[_-]?(\d+)\.html', href)
                    if match:
                        page_num = int(match.group(1) or match.group(2))
                        if page_num > max_page:
                            max_page = page_num
                if max_page > 1:
                    return max_page
            
            if "home-day-hot" in url:
                return 10
            elif "home-week-hot" in url:
                return 50
            else:
                return 2309
        except:
            return 1

    def detailContent(self, ids):
        try:
            vod_id = ids[0]
            print(f"详情页: {vod_id}")
            
            response = requests.get(vod_id, headers=self.headers, timeout=10)
            response.encoding = 'utf-8'
            html = response.text

            title_match = re.search(r'<h1>(.*?)</h1>', html)
            title = title_match.group(1) if title_match else ""

            desc_match = re.search(r'<meta name="description" content="(.*?)"', html)
            desc = desc_match.group(1) if desc_match else ""

            pan_urls = []
            quark_matches = re.findall(r'https?://pan\.quark\.cn/s/[a-zA-Z0-9]+', html)
            for url in quark_matches:
                if url and len(url) > 10:
                    pan_urls.append(("夸克网盘", url))
                    break

            if not pan_urls:
                print(f"未找到网盘链接")
                return {'list': []}

            drive_type, drive_url = pan_urls[0]
            push_url = f"push://{drive_url}"

            return {
                'list': [{
                    "vod_id": push_url,
                    "vod_name": title,
                    "vod_pic": self.default_poster,
                    "vod_content": desc,
                    "vod_play_from": drive_type,
                    "vod_play_url": f"全集${push_url}"
                }]
            }
        except Exception as e:
            print(f"详情错误: {e}")
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        play_url = f"push://{id}" if not id.startswith("push://") else id
        return {
            "parse": 0,
            "playUrl": '',
            "url": play_url,
            "header": self.headers
        }

    def localProxy(self, params):
        return None