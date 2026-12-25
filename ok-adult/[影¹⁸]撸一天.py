"""
@header({
  searchable: 1,
  filterable: 1,
  quickSearch: 1,
  title: '撸一天',
  lang: 'hipy',
})
"""

import re
import json
import base64
import requests
from bs4 import BeautifulSoup
from urllib.parse import unquote, urljoin

# 兼容不同环境的 base.spider 导入
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider:
        def fetch(self, url, headers=None, timeout=10):
            try:
                res = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
                res.encoding = 'utf-8'
                return res
            except Exception as e:
                print(f"fetch error: {e}")
                return None


class Spider(BaseSpider):
    def getName(self):
        return "撸一天"

    def init(self, extend=""):
        self.host = "https://luyitian.com"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
        })

    # ---------- 框架要求的辅助方法 ----------
    def homeVideoContent(self):
        return {"list": []}

    def localProxy(self, params):
        return [200, "video/MP2T", ""]

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def fetch(self, url, headers=None, timeout=8):
        try:
            req_headers = headers or self.session.headers
            res = self.session.get(url, headers=req_headers, timeout=timeout, allow_redirects=True)
            res.encoding = 'utf-8'
            return res
        except Exception as e:
            print(f"fetch error: {e}")
            return None

    # ---------- 核心数据接口 ----------
    def homeContent(self, filter):
        # 严格按照 34 个分类
        classes = [
            {"type_name": "国产精品", "type_id": "26"},
            {"type_name": "中文字幕", "type_id": "28"},
            {"type_name": "日本有码", "type_id": "11"},
            {"type_name": "日本无码", "type_id": "12"},
            {"type_name": "国产剧情", "type_id": "27"},
            {"type_name": "国产自拍", "type_id": "29"},
            {"type_name": "欧美精品", "type_id": "31"},
            {"type_name": "动漫视频", "type_id": "4"},
            {"type_name": "三级伦理", "type_id": "10"},
            {"type_name": "网友自拍", "type_id": "2"},
            {"type_name": "成人动漫", "type_id": "24"},
            {"type_name": "丝袜足交", "type_id": "23"},
            {"type_name": "乱伦熟女", "type_id": "21"},
            {"type_name": "制服诱惑", "type_id": "22"},
            {"type_name": "强奸乱伦", "type_id": "25"},
            {"type_name": "日本中字", "type_id": "51"},
            {"type_name": "欧美中字", "type_id": "52"},
            {"type_name": "网红明星", "type_id": "91"},
            {"type_name": "麻豆传媒", "type_id": "92"},
            {"type_name": "天美传媒", "type_id": "93"},
            {"type_name": "果冻传媒", "type_id": "94"},
            {"type_name": "星空无限", "type_id": "95"},
            {"type_name": "精东影业", "type_id": "96"},
            {"type_name": "蜜桃影像", "type_id": "97"},
            {"type_name": "九一视频", "type_id": "98"},
            {"type_name": "糖心视频", "type_id": "99"},
            {"type_name": "皇家华人", "type_id": "100"},
            {"type_name": "传媒汇总", "type_id": "101"},
            {"type_name": "偷拍自拍", "type_id": "102"},
            {"type_name": "推特网红", "type_id": "103"},
            {"type_name": "经典老片", "type_id": "81"},
            {"type_name": "国模私拍", "type_id": "85"},
            {"type_name": "国产主播", "type_id": "35"},
            {"type_name": "国产SM", "type_id": "105"},
        ]
        return {'class': classes}

    def categoryContent(self, tid, pg, filter, extend):
        result = {"list": [], "page": int(pg), "pagecount": 1, "limit": 20, "total": 0}
        real_tid = extend.get('tid', tid) if extend else tid

        # 构造分类页 URL，默认格式为 /vodtype/ID-页号/
        url = f"{self.host}/vodtype/{real_tid}-{pg}/"
        res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            # 尝试不带页号的格式
            url = f"{self.host}/vodtype/{real_tid}/"
            res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            return result

        soup = BeautifulSoup(res.text, 'html.parser')
        # 使用多种可能的选择器提取视频列表
        items = (
            soup.select('.video-film-list .video-item') or
            soup.select('.video-item') or
            soup.select('.stui-vodlist__item') or
            soup.select('.myui-vodlist__box') or
            soup.select('.item') or
            soup.select('.vodlist_item') or
            soup.select('.video-img-box')
        )
        result["list"] = self.parse_list(items)

        # 提取总页数
        page_links = soup.select('.pagination a')
        if page_links:
            max_pg = 1
            for a in page_links:
                m = re.search(r'-(\d+)/?$', a.get('href', ''))
                if m:
                    p = int(m.group(1))
                    if p > max_pg:
                        max_pg = p
            result["pagecount"] = max_pg
        return result

    def detailContent(self, ids):
        tid = ids[0]
        url = f"{self.host}/voddetail/{tid}/"
        result = {"list": []}
        res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            return result

        soup = BeautifulSoup(res.text, 'html.parser')
        # 标题
        name_tag = soup.select_one('.video-info-header h1') or soup.select_one('h1')
        name = name_tag.text.strip() if name_tag else "未知标题"
        # 封面
        pic_tag = soup.select_one('.video-pic img') or soup.select_one('img')
        pic = (pic_tag.get('data-src') or pic_tag.get('src')) if pic_tag else ""
        if pic and not pic.startswith('http'):
            pic = urljoin(self.host, pic)
        # 分类
        type_tag = soup.select_one('.video-info-main .tag-link') or soup.select_one('.tag')
        type_name = type_tag.text.strip() if type_tag else ""
        # 简介
        desc_tag = soup.select_one('.video-info-content') or soup.select_one('.content')
        desc = desc_tag.text.strip() if desc_tag else ""

        vod = {
            "vod_id": tid,
            "vod_name": name,
            "vod_pic": pic,
            "type_name": type_name,
            "vod_content": desc,
        }

        # 播放列表（支持多线路）
        play_from = []
        play_urls = []
        tab_blocks = soup.select('.play-list-content') or soup.select('.playlist')
        if not tab_blocks:
            tab_blocks = [soup]  # 兜底：整个页面当作一个线路

        for i, tab in enumerate(tab_blocks):
            links = tab.select('a')
            eps = []
            for a in links:
                href = a.get('href', '')
                if href:
                    eps.append(f"{a.text.strip()}${href}")
            if eps:
                play_from.append(f"线路{i+1}")
                play_urls.append("#".join(eps))

        vod["vod_play_from"] = "$$$".join(play_from) if play_from else "Luyitian"
        vod["vod_play_url"] = "$$$".join(play_urls) if play_urls else ""
        result["list"].append(vod)
        return result

    def searchContent(self, key, quick, pg=1):
        url = f"{self.host}/vodsearch/{key}----------{pg}---/"
        res = self.fetch(url, headers={'Referer': self.host})
        if not res:
            return {"list": []}

        soup = BeautifulSoup(res.text, 'html.parser')
        items = soup.select('.video-film-list .video-item') or soup.select('.video-item')
        return {"list": self.parse_list(items)}

    def playerContent(self, flag, id, vipFlags=None):
        play_url = f"{self.host}{id}" if id.startswith('/') else f"{self.host}/vodplay/{id}/"
        res = self.fetch(play_url, headers={'Referer': self.host}, timeout=5)
        if not res:
            return {"parse": 1, "url": play_url}

        html = res.text
        m3u8_url = None

        # 尝试 player_aaaa 配置对象
        match = re.search(r'var\s+player_aaaa\s*=\s*(\{.*?\});', html, re.DOTALL)
        if match:
            try:
                config = json.loads(match.group(1).rstrip(','))
                m3u8_url = config.get('url', '')
            except:
                pass

        # JS 中的 atob/unescape
        if not m3u8_url:
            m3u8_url = self._js_decode(html)

        # XHR 嗅探
        if not m3u8_url:
            m3u8_url = self._sniff_xhr(html, play_url)

        if not m3u8_url:
            return {"parse": 1, "url": play_url}

        # URL 清理
        m3u8_url = unquote(m3u8_url)
        if m3u8_url.startswith('//'):
            m3u8_url = 'https:' + m3u8_url
        elif not m3u8_url.startswith('http'):
            m3u8_url = urljoin(self.host, m3u8_url)

        return {
            "parse": 0,
            "playUrl": "",
            "url": m3u8_url,
            "header": {
                "User-Agent": self.session.headers['User-Agent'],
                "Referer": play_url,
                "Origin": self.host,
            }
        }

    # ---------- 辅助解析 ----------
    def parse_list(self, items):
        vod_list = []
        for item in items:
            a = item.select_one('a') or item.find('a')
            if not a:
                continue
            img = item.select_one('img')
            title_elem = item.select_one('.video-title') or item.select_one('.title') or item.select_one('.name')
            remarks_elem = item.select_one('.video-remarks') or item.select_one('.remarks') or item.select_one('.note')

            name = title_elem.text.strip() if title_elem else a.get('title', a.text.strip())
            href = a.get('href', '')
            vid_match = re.search(r'/voddetail/(\d+)', href) or re.search(r'/vodplay/(\d+)', href)
            vid = vid_match.group(1) if vid_match else href

            pic = (img.get('data-src') or img.get('src')) if img else ""
            if pic and not pic.startswith('http'):
                pic = urljoin(self.host, pic)

            vod_list.append({
                "vod_id": vid,
                "vod_name": name,
                "vod_pic": pic,
                "vod_remarks": remarks_elem.text.strip() if remarks_elem else "",
            })
        return vod_list

    def _js_decode(self, js_str):
        """尝试从 JavaScript 代码中提取 m3u8 地址"""
        b64_match = re.search(r'atob\s*\(\s*["\']([^"\']+)["\']\s*\)', js_str)
        if b64_match:
            try:
                return base64.b64decode(b64_match.group(1)).decode('utf-8')
            except:
                pass
        unescape_match = re.search(r'unescape\s*\(\s*["\']([^"\']+)["\']\s*\)', js_str)
        if unescape_match:
            try:
                return unquote(unescape_match.group(1))
            except:
                pass
        url_match = re.search(r'(https?://[^\s"\']+\.m3u8[^\s"\']*)', js_str, re.I)
        if url_match:
            return url_match.group(1)
        return None

    def _sniff_xhr(self, html, page_url):
        """从页面脚本中嗅探 XHR 加载的 m3u8"""
        patterns = [
            r'fetch\s*\(\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'XMLHttpRequest.*?\.open\s*\(\s*["\']GET["\']\s*,\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'\.get\s*\(\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'url\s*:\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
            r'src\s*=\s*["\']([^"\']+\.m3u8[^"\']*)["\']',
        ]
        for pat in patterns:
            match = re.search(pat, html, re.I)
            if match:
                url = match.group(1)
                return urljoin(page_url, url) if not url.startswith('http') else url

        # 遍历 <script> 块进行解码
        scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.I | re.S)
        for sc in scripts:
            found = self._js_decode(sc)
            if found and '.m3u8' in found:
                return found
        return None