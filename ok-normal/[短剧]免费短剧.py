# -*- coding: utf-8 -*-
from base.spider import Spider
import re
import requests
from urllib.parse import quote
import time

# ==================== 播放顺序配置 ====================
# 可选值：
#   ['夸克', '百度']  - 夸克在前，百度在后
#   ['百度', '夸克']  - 百度在前，夸克在后
#   ['夸克']         - 只显示夸克
#   ['百度']         - 只显示百度
PLAY_ORDER = ['夸克', '百度']
# ====================================================

class Spider(Spider):
    def __init__(self):
        super().__init__()
        
    def getName(self):
        return "久久看剧"
        
    def init(self, extend):
        self.base_url = "https://sm3.cc"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Referer': 'https://sm3.cc/',
        })
        self.search_cache = {}

    def homeContent(self, filter):
        categories = [
            {"type_id": "2", "type_name": "更新短剧"},
            {"type_id": "1", "type_name": "短剧大全"},
            {"type_id": "5", "type_name": "Ai短剧"},
            {"type_id": "4", "type_name": "漫剧"},
            {"type_id": "3", "type_name": "短剧预告"},
        ]
        return {"class": categories, "filters": {}}

    def homeVideoContent(self):
        return self.categoryContent("2", "1", False, {})

    def categoryContent(self, tid, pg, filter, ext):
        try:
            if pg == "1":
                url = f"{self.base_url}/?cate={tid}"
            else:
                url = f"{self.base_url}/?cate={tid}&page={pg}"
            
            response = self.session.get(url, timeout=10)
            response.encoding = 'utf-8'
            videos = self.parse_video_list(response.text)
            
            return {
                'list': videos,
                'page': int(pg),
                'pagecount': 9999,
                'limit': 30,
                'total': 999999
            }
        except Exception as e:
            print(f"分类失败: {e}")
            return {'list': []}

    def parse_video_list(self, html):
        videos = []
        pattern = r'<li class="col-6 col-p-12 mb15">(.*?)</li>'
        items = re.findall(pattern, html, re.DOTALL)
        
        for item in items:
            try:
                href_match = re.search(r'href="([^"]+)"', item)
                if not href_match:
                    continue
                href = href_match.group(1)
                
                vod_id_match = re.search(r'[?&]id=(\d+)', href)
                if not vod_id_match:
                    continue
                vod_id = vod_id_match.group(1)
                
                title = ""
                title_match = re.search(r'title="([^"]+)"', item)
                if title_match:
                    title = title_match.group(1)
                    title = self.decode_html_entities(title)
                
                if not title:
                    h3_match = re.search(r'<h3[^>]*>(.*?)</h3>', item, re.DOTALL)
                    if h3_match:
                        title = re.sub(r'<[^>]+>', '', h3_match.group(1)).strip()
                        title = self.decode_html_entities(title)
                
                if not title:
                    continue
                
                title = self.clean_html_tags(title)
                
                cover = ""
                img_match = re.search(r'data-original="([^"]+)"', item)
                if img_match:
                    cover = img_match.group(1)
                    if cover and not cover.startswith('http'):
                        cover = self.base_url + cover if cover.startswith('/') else cover
                
                remarks = ""
                date_match = re.search(r'([0-9]{4}-[0-9]{2}-[0-9]{2})', item)
                if date_match:
                    remarks = date_match.group(1)
                else:
                    ep_match = re.search(r'\((\d+集)\)', title)
                    if ep_match:
                        remarks = ep_match.group(1)
                
                videos.append({
                    'vod_id': vod_id,
                    'vod_name': title,
                    'vod_pic': cover,
                    'vod_remarks': remarks
                })
            except:
                continue
        return videos

    def decode_html_entities(self, text):
        import html
        try:
            return html.unescape(text)
        except:
            return text

    def clean_html_tags(self, text):
        text = re.sub(r'<[^>]+>', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _build_play_order(self, pan_links):
        """根据配置的顺序构建播放列表"""
        play_from = []
        play_url = []
        
        # 按配置的顺序添加
        for pan_type in PLAY_ORDER:
            if pan_type in pan_links:
                pan_info = pan_links[pan_type]
                if isinstance(pan_info, dict):
                    # 分类页格式
                    play_from.append(f"{pan_type}网盘")
                    play_url.append(f"{pan_info['title']}${pan_info['url']}")
                else:
                    # 搜索结果格式
                    play_from.append(f"{pan_type}网盘")
                    play_url.append(f"{pan_type}网盘${pan_info}")
        
        # 添加其他未在配置中的网盘（如阿里、天翼等）
        for pan_type, pan_info in pan_links.items():
            if pan_type not in PLAY_ORDER:
                if isinstance(pan_info, dict):
                    play_from.append(f"{pan_type}网盘")
                    play_url.append(f"{pan_info['title']}${pan_info['url']}")
                else:
                    play_from.append(f"{pan_type}网盘")
                    play_url.append(f"{pan_type}网盘${pan_info}")
        
        return play_from, play_url

    def detailContent(self, ids):
        vod_id = ids[0]
        
        if vod_id.startswith('search_'):
            return self.get_search_result_detail(vod_id)
        
        try:
            url = f"{self.base_url}/?id={vod_id}"
            response = self.session.get(url, timeout=10)
            response.encoding = 'utf-8'
            html = response.text
            
            vod = {
                'vod_id': vod_id,
                'vod_name': self.extract_title(html),
                'vod_pic': self.extract_cover(html),
                'vod_remarks': self.extract_status(html),
                'vod_content': self.extract_desc(html),
            }
            
            pan_links = self.extract_pan_links(html)
            
            if pan_links:
                play_from, play_url = self._build_play_order(pan_links)
                vod['vod_play_from'] = '$$$'.join(play_from)
                vod['vod_play_url'] = '$$$'.join(play_url)
            
            return {'list': [vod]}
        except Exception as e:
            print(f"详情失败: {e}")
            return {'list': []}

    def get_search_result_detail(self, vod_id):
        try:
            if vod_id in self.search_cache:
                data = self.search_cache[vod_id]
                links = data.get('links', {})
                
                play_from = []
                play_url = []
                
                # 按配置的顺序添加
                for pan_type in PLAY_ORDER:
                    if pan_type in links:
                        pan_url = links[pan_type]
                        play_from.append(f"{pan_type}网盘")
                        play_url.append(f"{pan_type}网盘${pan_url}")
                
                # 添加其他未在配置中的网盘
                for pan_type, pan_url in links.items():
                    if pan_type not in PLAY_ORDER:
                        play_from.append(f"{pan_type}网盘")
                        play_url.append(f"{pan_type}网盘${pan_url}")
                
                if not play_from:
                    return {'list': []}
                
                vod = {
                    'vod_id': vod_id,
                    'vod_name': data.get('title', '搜索结果'),
                    'vod_pic': '',
                    'vod_remarks': '搜索结果',
                    'vod_content': '请选择网盘链接',
                    'vod_play_from': '$$$'.join(play_from),
                    'vod_play_url': '$$$'.join(play_url)
                }
                return {'list': [vod]}
        except:
            pass
        return {'list': []}

    def extract_title(self, html):
        try:
            h1_match = re.search(r'<h1[^>]*>(.*?)</h1>', html, re.DOTALL)
            if h1_match:
                title = re.sub(r'<[^>]+>', '', h1_match.group(1)).strip()
                if title:
                    return self.clean_html_tags(self.decode_html_entities(title))
            
            title_match = re.search(r'<title>(.*?)</title>', html)
            if title_match:
                title = title_match.group(1)
                if '久久看剧' in title:
                    title = title.split('-')[0].strip()
                return self.clean_html_tags(self.decode_html_entities(title))
        except:
            pass
        return ''

    def extract_cover(self, html):
        try:
            patterns = [r'data-original="([^"]*77souju[^"]*)"', r'data-original="([^"]*zb_users/upload[^"]*)"']
            for pattern in patterns:
                match = re.search(pattern, html)
                if match:
                    cover = match.group(1)
                    if cover and not cover.startswith('http'):
                        cover = self.base_url + cover if cover.startswith('/') else cover
                    return cover
        except:
            pass
        return ''

    def extract_status(self, html):
        try:
            title = self.extract_title(html)
            if title:
                ep_match = re.search(r'\((\d+集)\)', title)
                if ep_match:
                    return ep_match.group(1)
        except:
            pass
        return ''

    def extract_desc(self, html):
        try:
            desc_match = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', html)
            if desc_match:
                desc = desc_match.group(1)
                if desc and len(desc) > 10:
                    return self.decode_html_entities(desc)[:300]
        except:
            pass
        return '暂无简介'

    def extract_pan_links(self, html):
        """提取所有网盘链接 - 完整提取百度链接"""
        pan_links = {}
        try:
            # 夸克链接
            quark_matches = re.findall(r'https?://pan\.quark\.cn/s/\w+', html)
            if quark_matches:
                for link in quark_matches:
                    if len(link) > 30:
                        pan_links['夸克'] = {'title': '夸克网盘', 'url': link}
                        break
            
            # 百度链接 - 使用 href="..." 匹配完整链接（包括 ?pwd=6666）
            baidu_matches = re.findall(r'href="(https?://pan\.baidu\.com/s/[^"]+)"', html)
            if baidu_matches:
                for link in baidu_matches:
                    if len(link) > 30:
                        pan_links['百度'] = {'title': '百度网盘', 'url': link}
                        break
        except:
            pass
        return pan_links

    def searchContent(self, key, quick, pg="1"):
        try:
            page = int(pg)
            encoded_key = quote(key)
            url = f"{self.base_url}/so/search.php?q={encoded_key}&page={page}"
            
            print(f"搜索URL: {url}")
            response = self.session.get(url, timeout=10)
            response.encoding = 'utf-8'
            html = response.text
            
            if '找到以下相关短剧（共0条）' in html or '没有找到' in html:
                return {'list': [], 'page': str(page)}
            
            videos = self.parse_search_results(html, key, page)
            
            return {
                'list': videos,
                'page': str(page)
            }
        except Exception as e:
            print(f"搜索失败: {e}")
            return {'list': [], 'page': pg}

    def parse_search_results(self, html, keyword, page):
        """解析搜索结果 - 完整提取百度链接"""
        videos = []
        try:
            system_pattern = r'<div class="message system">.*?<div class="bubble">(.*?)</div>'
            system_match = re.search(system_pattern, html, re.DOTALL)
            
            if system_match:
                content = system_match.group(1)
                
                for match in re.finditer(r'(\d+)、', content):
                    num = int(match.group(1))
                    start_pos = match.start()
                    
                    next_match = re.search(r'\d+、', content[start_pos+3:])
                    if next_match:
                        end_pos = start_pos + 3 + next_match.start()
                    else:
                        end_pos = len(content)
                    
                    result_block = content[start_pos:end_pos]
                    
                    title_match = re.search(r'《(.*?)》', result_block)
                    if not title_match:
                        continue
                    title = title_match.group(1)
                    title = self.clean_html_tags(self.decode_html_entities(title))
                    
                    if keyword.lower() not in title.lower():
                        continue
                    
                    quark_match = re.search(r'https?://pan\.quark\.cn/s/[a-zA-Z0-9]+', result_block)
                    if not quark_match:
                        continue
                    quark_link = quark_match.group(0)
                    
                    # 百度链接 - 使用 href="..." 匹配完整链接
                    baidu_link = None
                    baidu_match = re.search(r'href="(https?://pan\.baidu\.com/s/[^"]+)"', result_block)
                    if baidu_match:
                        baidu_link = baidu_match.group(1)
                        print(f"✓ 结果{num} 有百度链接")
                    
                    result_id = f"search_{page}_{num}"
                    links = {'夸克': quark_link}
                    if baidu_link:
                        links['百度'] = baidu_link
                    
                    self.search_cache[result_id] = {'title': title, 'links': links}
                    
                    remarks = ""
                    ep_match = re.search(r'[（(](\d+集)[）)]', title)
                    if ep_match:
                        remarks = ep_match.group(1)
                    elif '共' in title:
                        ep_match2 = re.search(r'共(\d+集)', title)
                        if ep_match2:
                            remarks = ep_match2.group(1)
                    
                    videos.append({
                        'vod_id': result_id,
                        'vod_name': title,
                        'vod_pic': 'https://img0.baidu.com/it/u=3072334645,4241266266&fm=253&fmt=auto&app=138&f=JPEG?w=800&h=1067',
                        'vod_remarks': remarks or '搜索结果',
                    })
        except Exception as e:
            print(f"解析搜索失败: {e}")
        return videos

    def playerContent(self, flag, id, vipFlags):
        time.sleep(3)
        if not id.startswith("push://"):
            play_url = f"push://{id}"
        else:
            play_url = id
        return {"parse": 0, "playUrl": '', "url": play_url, "header": ''}

    def isVideoFormat(self, url):
        return True

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def localProxy(self, param):
        return []