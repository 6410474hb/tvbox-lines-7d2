# -*- coding: utf-8 -*-
import sys
import json
import requests
from lxml import etree
import re
sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except:
    class BaseSpider:
        pass

class Spider(BaseSpider):
    def getName(self):
        return "久久小说网"

    def init(self, extend=""):
        self.vod = Vod()

    def homeContent(self, filter):
        classes = [
            {'type_id': 'xuanhuan', 'type_name': '玄幻小说'},
            {'type_id': 'dushi', 'type_name': '都市小说'},
            {'type_id': 'young', 'type_name': '现言小说'},
            {'type_id': 'qinggan', 'type_name': '总裁言情'},
            {'type_id': 'chuanyue', 'type_name': '穿越小说'},
            {'type_id': 'chongshengxiaoshuo', 'type_name': '重生小说'},
            {'type_id': 'lsjs', 'type_name': '架空历史'},
            {'type_id': 'wuxia', 'type_name': '仙侠武侠'},
            {'type_id': 'dmtr', 'type_name': '耽美纯美'},
            {'type_id': 'wuxianliu', 'type_name': '惊悚恐怖'},
            {'type_id': '', 'type_name': '全部小说'}
        ]
        
        filterObj = {
            "": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "xuanhuan": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "dushi": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "young": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "qinggan": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "chuanyue": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "chongshengxiaoshuo": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "lsjs": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "wuxia": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "dmtr": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ],
            "wuxianliu": [
                {"key": "orderby", "name": "排序", "value": [{"v": "1", "n": "时间先后"}, {"v": "2", "n": "人气高低"}, {"v": "3", "n": "收藏次数"}]},
                {"key": "qujian", "name": "大小", "value": [{"v": "", "n": "不限"}, {"v": "1", "n": "中短篇"}, {"v": "2", "n": "中长篇"}, {"v": "3", "n": "较长篇"}, {"v": "4", "n": "超长篇"}]},
                {"key": "lastday", "name": "更新", "value": [{"v": "", "n": "不限"}, {"v": "3", "n": "三天内"}, {"v": "7", "n": "一周内"}, {"v": "30", "n": "一月内"}, {"v": "180", "n": "半年内"}]}
            ]
        }
        return {'class': classes, 'filters': filterObj}

    def homeVideoContent(self):
        return self.categoryContent('', '1', None, {})

    def categoryContent(self, cid, page, filter, ext):
        return self.vod.categoryContent(cid, page, filter, ext)

    def detailContent(self, did):
        return self.vod.detailContent(did)

    def searchContent(self, key, quick, page='1'):
        return self.vod.searchContent(key, page)

    def playerContent(self, flag, pid, vipFlags=None):
        return self.vod.playerContent(flag, pid)

class Vod:
    def __init__(self):
        self.home_url = 'https://m.ijjxsxzw.com'
        self.session = requests.Session()
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
            "Referer": self.home_url + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
        }

    def categoryContent(self, cid, page, filter, ext):
        page_num = int(page) if page and page.isdigit() else 1
        
        # 构建筛选参数
        last = '0'    # 更新筛选：0不限 3三天 7一周 30一月 180半年
        qujian = '0'  # 篇幅筛选：0不限 1中短篇 2中长篇 3较长篇 4超长篇
        orderby = '1' # 排序：1最新 2人气 3收藏
        
        if ext and isinstance(ext, dict):
            if ext.get('lastday'):
                last = ext['lastday']
            if ext.get('qujian'):
                qujian = ext['qujian']
            if ext.get('orderby'):
                orderby = ext['orderby']
        
        # 如果没有分类ID（全部小说），直接使用listinfo
        if not cid:
            url = f"{self.home_url}/txt/listinfo-p_{page_num - 1}-c_0-last_{last}-q_{qujian}-r_{orderby}.html"
            return self._fetch_category(url)
        
        # 动态获取分类ID：从分类页URL中提取
        # 先访问分类目录页，获取真实跳转后的listinfo链接
        try:
            # 先访问分类目录页
            dir_url = f"{self.home_url}/txt/{cid}/"
            r = self.session.get(dir_url, headers=self.headers, timeout=10, allow_redirects=True)
            r.encoding = 'utf-8'
            
            # 从页面中查找listinfo链接
            # 方法1: 从"排序"链接中提取
            sort_links = re.findall(r'/txt/listinfo-p_\d+-c_(\d+)-', r.text)
            if sort_links:
                class_id = sort_links[0]
                print(f"从页面动态获取分类ID: {cid} -> {class_id}")
            else:
                # 方法2: 从分页链接中提取
                page_links = re.findall(r'/txt/listinfo-p_\d+-c_(\d+)-', r.text)
                if page_links:
                    class_id = page_links[0]
                    print(f"从分页链接获取分类ID: {cid} -> {class_id}")
                else:
                    # 方法3: 从JavaScript或脚本中提取
                    script_text = ''.join(root.xpath('//script/text()'))
                    match = re.search(r'classid["\']?\s*[:=]\s*["\']?(\d+)', script_text)
                    if match:
                        class_id = match.group(1)
                    else:
                        # 如果都提取不到，使用默认映射表作为后备
                        fallback_map = {
                            'chuanyue': '47', 'chongshengxiaoshuo': '28', 'lsjs': '26',
                            'qinggan': '22', 'young': '14', 'wuxia': '18',
                            'wuxianliu': '77', 'dmtr': '29', 'xuanhuan': '2',
                            'dushi': '1', 'kongbu': '21'
                        }
                        class_id = fallback_map.get(cid, '0')
                        print(f"使用后备映射表: {cid} -> {class_id}")
            
            # 构造listinfo URL（页码从0开始）
            url = f"{self.home_url}/txt/listinfo-p_{page_num - 1}-c_{class_id}-last_{last}-q_{qujian}-r_{orderby}.html"
            return self._fetch_category(url)
            
        except Exception as e:
            print(f"动态获取分类ID失败: {e}")
            # 降级方案：使用硬编码映射表
            fallback_map = {
                'chuanyue': '47', 'chongshengxiaoshuo': '28', 'lsjs': '26',
                'qinggan': '22', 'young': '14', 'wuxia': '18',
                'wuxianliu': '77', 'dmtr': '29', 'xuanhuan': '2',
                'dushi': '1', 'kongbu': '21'
            }
            class_id = fallback_map.get(cid, '0')
            url = f"{self.home_url}/txt/listinfo-p_{page_num - 1}-c_{class_id}-last_{last}-q_{qujian}-r_{orderby}.html"
            return self._fetch_category(url)
    
    def _fetch_category(self, url):
        """抽取公共的请求和解析逻辑"""
        try:
            print(f"筛选请求URL: {url}")
            r = self.session.get(url, headers=self.headers, timeout=15)
            r.encoding = 'utf-8'
            
            if r.status_code != 200:
                print(f"分类页请求失败，状态码: {r.status_code}, URL: {url}")
                return {'list': []}
            
            vod_list = self.parse_common(r.text)
            total_pages = self.extract_total_pages(r.text)
            
            return {
                'list': vod_list,
                'pagecount': total_pages or 200
            }
        except Exception as e:
            print(f"分类请求失败: {url} → {e}")
            return {'list': []}

    def searchContent(self, key, page='1'):
        key = key.strip()
        if not key:
            return {'list': [], 'page': 1, 'pagecount': 0, 'limit': 20, 'total': 0}
        
        page_num = int(page) if page and page.isdigit() else 1
        
        try:
            # 第一步：提交搜索表单
            search_url = f"{self.home_url}/e/search/index.php"
            post_data = {
                "keyboard": key,
                "show": "writer,title",
                "Submit22": "搜索",
                "tempid": "3"
            }
            
            self.session.get(self.home_url, headers=self.headers, timeout=8)
            r = self.session.post(
                search_url,
                data=post_data,
                headers=self.headers,
                timeout=15,
                allow_redirects=True
            )
            r.encoding = 'utf-8'
            
            # 从跳转后的URL中提取搜索ID
            match = re.search(r'/search/result-(\d+)-\d+\.html', r.url)
            if match:
                search_id = match.group(1)
                # 构造搜索结果页URL，页码从0开始
                result_url = f"{self.home_url}/search/result-{search_id}-{page_num-1}.html"
                
                r2 = self.session.get(result_url, headers=self.headers, timeout=15)
                r2.encoding = 'utf-8'
                
                search_list = self.parse_search_result(r2.text)
                total = self.extract_total_count(r2.text)
                pagecount = (total + 19) // 20
                
                return {
                    'list': search_list,
                    'page': page_num,
                    'pagecount': pagecount if pagecount > 0 else 1,
                    'limit': 20,
                    'total': total
                }
            else:
                # 如果没有跳转到搜索结果页，尝试解析当前页面
                search_list = self.parse_search_result(r.text)
                total = self.extract_total_count(r.text)
                pagecount = (total + 19) // 20
                
                return {
                    'list': search_list,
                    'page': page_num,
                    'pagecount': pagecount if pagecount > 0 else 1,
                    'limit': 20,
                    'total': total
                }
        except Exception as e:
            print(f"搜索异常: {e}")
            return {'list': [], 'page': 1, 'pagecount': 0, 'limit': 20, 'total': 0}

    def parse_search_result(self, html):
        root = etree.HTML(html)
        vods = []
        items = root.xpath('//div[@class="booklist_a"]/ul/li/div[@class="list_a"]')
        
        for item in items:
            try:
                # 解析标题（搜索结果中可能有<mark>标签高亮）
                title_parts = item.xpath('.//div[@class="main"]/a//text()')
                title = ''.join(title_parts).strip()
                if not title:
                    continue
                
                link = ''.join(item.xpath('.//div[@class="main"]/a/@href')).strip()
                if not link:
                    continue
                
                # 补全链接
                if link.startswith('//'):
                    link = 'https:' + link
                elif link.startswith('/'):
                    link = self.home_url + link
                elif not link.startswith('http'):
                    link = self.home_url + '/' + link.lstrip('/')
                
                # 图片
                pic = ''.join(item.xpath('.//div[@class="img"]/a/img/@src')).strip()
                if pic:
                    if pic.startswith('//'):
                        pic = 'https:' + pic
                    elif not pic.startswith('http'):
                        pic = self.home_url + '/' + pic.lstrip('/')
                else:
                    pic = 'https://image.ijjxsxzw.com/skin/images/nopic.jpg'
                
                # 作者（搜索页格式：<span>作者: xxx</span>）
                author = ''.join(item.xpath('.//span[contains(text(),"作者:")]/text()')).replace('作者:', '').strip()
                
                # 分类和大小（搜索页格式：[<a href="/txt/xxx/">分类</a>] 大小:xxx）
                category = ''.join(item.xpath('.//span/a[contains(@href,"/txt/")]/text()')).strip()
                size = ''.join(item.xpath('.//span[contains(text(),"大小:")]/text()')).replace('大小:', '').strip()
                
                remarks = f"{author} | [{category}] {size}" if author or category else "TXT小说"
                
                vods.append({
                    "vod_id": link,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks
                })
            except Exception as e:
                print(f"解析搜索结果异常: {e}")
                continue
        
        return vods

    def extract_total_count(self, html):
        root = etree.HTML(html)
        total_text = ''.join(root.xpath('//div[@class="header"]/div[@class="left"]/text()')).strip()
        match = re.search(r'有(\d+)条记录', total_text)
        if match:
            return int(match.group(1))
        # 如果匹配不到，尝试从分页栏提取
        page_text = ''.join(root.xpath('//span[@class="main"]/text()')).strip()
        match = re.search(r'/(\d+)', page_text)
        if match:
            return int(match.group(1)) * 20
        return 0

    def extract_total_pages(self, html):
        root = etree.HTML(html)
        page_text = ''.join(root.xpath('//span[@class="main"]/text()')).strip()
        match = re.search(r'/(\d+)', page_text)
        if match:
            return int(match.group(1))
        return 1

    def parse_common(self, html):
        root = etree.HTML(html)
        vods = []
        items = root.xpath('//div[@class="booklist_a"]/ul/li/div[@class="list_a"]')
        
        for item in items:
            try:
                title = ''.join(item.xpath('.//div[@class="main"]/a/strong//text()')).strip()
                if not title:
                    title = ''.join(item.xpath('.//div[@class="main"]/a//text()')).strip()
                link = ''.join(item.xpath('.//div[@class="main"]/a/@href')).strip()
                if not title or not link: continue
                pic = ''.join(item.xpath('.//div[@class="img"]/a/img/@src')).strip()
                if pic:
                    if pic.startswith('//'):
                        pic = 'https:' + pic
                    elif not pic.startswith('http'):
                        pic = self.home_url + '/' + pic.lstrip('/')
                else:
                    pic = 'https://image.ijjxsxzw.com/skin/images/nopic.jpg'
                author = ''.join(item.xpath('.//span[contains(text(),"作者:")]/following-sibling::text() | .//span[contains(text(),"作者:")]/a/text()')).replace('作者:', '').strip()
                meta = ' '.join(item.xpath('.//span[contains(@class,"oldDate") or contains(text(),"大小:")]/text()')).strip()
                remarks = f"{author} | {meta}" if author or meta else "TXT小说"
                vods.append({
                    "vod_id": link,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_remarks": remarks
                })
            except Exception as e:
                print(f"解析分类数据异常: {e}")
                continue
        return vods

    def detailContent(self, did):
        url = did if isinstance(did, str) else did[0]
        if not url.startswith('http'):
            if url.startswith('//'):
                url = 'https:' + url
            elif url.startswith('/'):
                url = self.home_url + url
            else:
                url = self.home_url + '/' + url.lstrip('/')
        
        try:
            r = self.session.get(url, headers=self.headers, timeout=15)
            r.encoding = 'utf-8'
            root = etree.HTML(r.text)
            name = ''.join(root.xpath('//h1/text() | //div[@class="jie"]/h1/text()')).strip() or "未知书名"
            pic = ''.join(root.xpath('//div[@class="pic"]/img/@src')).strip()
            if pic:
                if pic.startswith('//'):
                    pic = 'https:' + pic
                elif not pic.startswith('http'):
                    pic = self.home_url + '/' + pic.lstrip('/')
            else:
                pic = 'https://image.ijjxsxzw.com/skin/images/nopic.jpg'
            
            intro = ''.join(root.xpath('//div[@class="novelinfo"]//text()')).strip().replace('\xa0', ' ')
            
            script_text = ''.join(root.xpath('//script[contains(text(),"bookinfo")]/text()'))
            cid = re.search(r'"cid":(\d+)', script_text)
            aid = re.search(r'"aid":(\d+)', script_text)
            cid = cid.group(1) if cid else '11'
            aid = aid.group(1) if aid else url.split('/')[-1].replace('.html', '')
            
            catalog_url = f"{self.home_url}/read/{cid}/{aid}/"
            r_cat = self.session.get(catalog_url, headers=self.headers, timeout=15)
            r_cat.encoding = 'utf-8'
            root_cat = etree.HTML(r_cat.text)
            
            chapters = root_cat.xpath('//a[contains(@href,"/read/") and contains(@href,".html")]')
            play_urls = []
            seen = set()
            for c in chapters:
                cname = ''.join(c.xpath('.//text()')).strip()
                if not cname or cname in seen or len(cname) < 2 or any(x in cname for x in ['上一页','下一页','目录','返回']):
                    continue
                seen.add(cname)
                curl = c.xpath('./@href')[0].strip()
                if not curl.startswith('http'):
                    if curl.startswith('//'):
                        curl = 'https:' + curl
                    elif curl.startswith('/'):
                        curl = self.home_url + curl
                    else:
                        curl = self.home_url + '/' + curl.lstrip('/')
                play_urls.append(f"{cname}${curl}")
            
            vod_play_url = "#".join(play_urls) if play_urls else "暂无章节$javascript:;"
            
            return {
                "list": [{
                    "vod_id": url,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_content": intro or "暂无简介",
                    "vod_play_from": "久久小说",
                    "vod_play_url": vod_play_url
                }]
            }
        except Exception as e:
            print(f"详情解析异常: {e}")
            return {'list': []}

    def playerContent(self, flag, pid):
        try:
            url = pid if pid.startswith('http') else self.home_url + (pid if pid.startswith('/') else '/' + pid)
            r = self.session.get(url, headers=self.headers, timeout=15)
            r.encoding = 'utf-8'
            root = etree.HTML(r.text)
            title = ''.join(root.xpath('//h1[@id="BookName"]/text() | //h1/text()')).strip() or "正文"
            content_nodes = root.xpath('//span[@id="Content"]//text() | //div[@class="chapter_content"]//text() | //div[@id="content"]//text()')
            lines = []
            junk = ['上一页', '下一页', '回顶部', '报错', '久久小说网', 'TXT下载', '白天', '黑夜', '护眼', '第\\d+页']
            for text in content_nodes:
                line = text.strip().replace('\xa0', ' ').replace('&nbsp;', ' ')
                if not line: continue
                if any(re.search(p, line, re.I) for p in junk): continue
                if re.match(r'^第\d+章', line) and len(line) < 40: continue
                lines.append(line)
            content = '\n\n'.join(lines).strip() or "正文提取失败"
            data = {"title": title, "content": content}
            return {
                "parse": 0,
                "playUrl": "",
                "url": "novel://" + json.dumps(data, ensure_ascii=False),
                "header": ""
            }
        except Exception as e:
            return {
                "parse": 0,
                "playUrl": "",
                "url": "novel://" + json.dumps({"title": "读取失败", "content": str(e)}, ensure_ascii=False),
                "header": ""
            }