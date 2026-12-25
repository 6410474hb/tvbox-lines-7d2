# coding=utf-8
"""
雪落影视 - v.xl.in.ua
自定义CMS + CryptoJS AES-ECB加密 + MP4/HLS播放
完整可用版 - 支持分类/详情/搜索/播放直链解析
"""
import sys
import os
import re
import json
import time
import base64
import hashlib
import urllib.parse
import urllib.request
from base.spider import Spider


# ==================== 纯Python AES-128-ECB 实现 (无第三方依赖) ====================
class _AES:
    """最小化 AES-128 ECB 实现，兼容 CryptoJS AES.encrypt ECB/PKCS7"""
    SBOX = [
        0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
        0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
        0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
        0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
        0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
        0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
        0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
        0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
        0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
        0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
        0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
        0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
        0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
        0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
        0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
        0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16,
    ]
    RCON = [0x01,0x02,0x04,0x08,0x10,0x20,0x40,0x80,0x1b,0x36]

    @staticmethod
    def _xtime(a):
        return ((a << 1) ^ 0x1b) & 0xff if (a & 0x80) else (a << 1) & 0xff

    @classmethod
    def _mul(cls, a, b):
        r = 0
        for _ in range(8):
            if b & 1:
                r ^= a
            a = cls._xtime(a)
            b >>= 1
        return r

    @classmethod
    def _key_expansion(cls, key):
        w = [list(key[i:i+4]) for i in range(0, 16, 4)]
        for i in range(4, 44):
            temp = list(w[i-1])
            if i % 4 == 0:
                temp = temp[1:] + temp[:1]
                temp = [cls.SBOX[b] for b in temp]
                temp[0] ^= cls.RCON[i//4 - 1]
            w.append([w[i-4][j] ^ temp[j] for j in range(4)])
        return w

    @classmethod
    def _encrypt_block(cls, block, w):
        # state as 4x4 matrix, column-major
        s = [[block[r + 4*c] for r in range(4)] for c in range(4)]
        # AddRoundKey 0
        for c in range(4):
            for r in range(4):
                s[c][r] ^= w[c][r]
        for rnd in range(1, 11):
            # SubBytes
            for c in range(4):
                for r in range(4):
                    s[c][r] = cls.SBOX[s[c][r]]
            # ShiftRows
            for r in range(1, 4):
                s[0][r], s[1][r], s[2][r], s[3][r] = \
                    s[r][r], s[(r+1)%4][r], s[(r+2)%4][r], s[(r+3)%4][r]
            # MixColumns (except last round)
            if rnd < 10:
                for c in range(4):
                    a = s[c]
                    s[c] = [
                        cls._mul(a[0],2) ^ cls._mul(a[1],3) ^ a[2] ^ a[3],
                        a[0] ^ cls._mul(a[1],2) ^ cls._mul(a[2],3) ^ a[3],
                        a[0] ^ a[1] ^ cls._mul(a[2],2) ^ cls._mul(a[3],3),
                        cls._mul(a[0],3) ^ a[1] ^ a[2] ^ cls._mul(a[3],2),
                    ]
            # AddRoundKey
            for c in range(4):
                for r in range(4):
                    s[c][r] ^= w[rnd*4 + c][r]
        # flatten column-major
        return bytes(s[c][r] for c in range(4) for r in range(4))

    @classmethod
    def encrypt_ecb(cls, plaintext, key):
        """AES-128-ECB encrypt, PKCS7 padding"""
        w = cls._key_expansion(key)
        # PKCS7 pad
        pad_len = 16 - (len(plaintext) % 16)
        plaintext = plaintext + bytes([pad_len] * pad_len)
        result = b''
        for i in range(0, len(plaintext), 16):
            result += cls._encrypt_block(plaintext[i:i+16], w)
        return result


def _make_sg(pid, timestamp):
    """
    构造雪落影视 sg 参数:
    key = md5(pid + '-' + timestamp).hexdigest()[:16]  (UTF-8 bytes)
    plaintext = pid + '-' + timestamp  (UTF-8 bytes)
    AES-128-ECB + PKCS7 -> base64 -> hex(uppercase)
    等价于 CryptoJS.AES.encrypt(..., mode=ECB, padding=Pkcs7).toString() 再 base64ToHex
    """
    text = f"{pid}-{timestamp}".encode('utf-8')
    key = hashlib.md5(text).hexdigest()[:16].encode('utf-8')
    encrypted = _AES.encrypt_ecb(text, key)
    return ''.join(f'{b:02X}' for b in encrypted)


class Spider(Spider):
    """雪落影视"""

    def getName(self):
        return "雪落影视"

    def init(self, extend=""):
        self.host = "https://v.xl.in.ua"
        self.ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/126.0.0.0 Safari/537.36")
        print(f"Initialized: {self.host}")

    def getDependence(self):
        return []

    def header(self, referer=None):
        return {
            'User-Agent': self.ua,
            'Referer': referer or self.host + "/",
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9',
        }

    def build_full_url(self, url):
        if not url or not isinstance(url, str):
            return ''
        url = url.strip()
        if url.startswith('http://') or url.startswith('https://'):
            return url
        if url.startswith('//'):
            return 'https:' + url
        if url.startswith('/'):
            return self.host + url
        return self.host + '/' + url

    # ==================== 分类配置 (仅包含站点实际可用的分类) ====================
    CATEGORIES = [
        {"type_id": "all0", "type_name": "全部电影"},
        {"type_id": "all1", "type_name": "全部剧集"},
        {"type_id": "dongzuo", "type_name": "动作片"},
        {"type_id": "xiju", "type_name": "喜剧片"},
        {"type_id": "aiqing", "type_name": "爱情片"},
        {"type_id": "kehuan", "type_name": "科幻片"},
        {"type_id": "kongbu", "type_name": "恐怖片"},
        {"type_id": "juqing", "type_name": "剧情片"},
        {"type_id": "zhanzheng", "type_name": "战争片"},
        {"type_id": "fanzui", "type_name": "犯罪片"},
        {"type_id": "xuanyi", "type_name": "悬疑片"},
        {"type_id": "jingsong", "type_name": "惊悚片"},
        {"type_id": "wuxia", "type_name": "武侠片"},
        {"type_id": "guzhuang", "type_name": "古装片"},
        {"type_id": "donghua", "type_name": "动漫"},
        {"type_id": "zongyi", "type_name": "综艺"},
        {"type_id": "duanju", "type_name": "短剧"},
        {"type_id": "jilu", "type_name": "纪录片"},
    ]

    def _build_category_url(self, tid, page):
        """构造分类页URL"""
        if tid == "all0":
            return f"{self.host}/s/all/{page}?type=0"
        elif tid == "all1":
            return f"{self.host}/s/all/{page}?type=1"
        else:
            return f"{self.host}/s/{tid}/{page}"

    def homeContent(self, filter):
        return {"class": self.CATEGORIES, "list": [], "filters": {}}

    def homeVideoContent(self):
        return {"list": []}

    # ==================== 通用卡片解析 ====================
    def _parse_cards(self, html):
        """从HTML中解析 movie-card 列表"""
        videos = []
        seen = set()
        # 匹配完整的 <a class="card-img" ... title="..." href="...">...</a>
        # 需捕获整个a标签(含属性)以便提取title
        pattern = r'(<a[^>]*class="card-img"[^>]*href="(/[^"]+\.htm)"[^>]*>)(.*?)</a>'
        cards = re.findall(pattern, html, re.S)
        for full_a, href, inner in cards:
            if href in seen:
                continue
            seen.add(href)
            # 标题: 优先用 a 标签的 title 属性(在opening tag中)，其次 img alt，其次 h4
            title_m = re.search(r'title="([^"]+)"', full_a)
            if not title_m:
                title_m = re.search(r'alt="([^"]+)"', inner)
            title = title_m.group(1).strip() if title_m else ""
            # 图片: data-src 优先
            img_m = re.search(r'data-src="([^"]+)"', inner) or re.search(r'src="([^"]+)"', inner)
            pic = img_m.group(1) if img_m else ""
            if pic.startswith('data:'):
                pic = ""
            # 备注: episode-badge
            remark_m = re.search(r'class="episode-badge"[^>]*>([^<]+)', inner)
            remark = remark_m.group(1).strip() if remark_m else ""
            # 标题清洗: 去掉年份前缀等，保留原名
            # title 可能是 "2023日漫《xxx》13集全.BD1080P.日语中字" 格式
            clean_title = re.sub(r'^\d{4}[^《]*《([^》]+)》.*', r'\1', title) if '《' in title else title
            if not clean_title:
                clean_title = title
            # 兜底: 从 card-info 的 h4 取标题
            if not clean_title:
                # 在完整卡片上下文中找 h4
                card_start = html.find(full_a)
                card_ctx = html[card_start:card_start + 500]
                h4_m = re.search(r'<h4[^>]*>([^<]+)</h4>', card_ctx)
                if h4_m:
                    clean_title = h4_m.group(1).strip()

            vid = self.build_full_url(href)
            videos.append({
                "vod_id": vid,
                "vod_name": clean_title,
                "vod_pic": self.build_full_url(pic),
                "vod_remarks": remark,
            })
        return videos

    def _parse_pagecount(self, html, tid):
        """从分页HTML中提取最大页码"""
        # 匹配 /s/xxx/数字 或 /s/all/数字?type=数字
        if tid.startswith("all"):
            pages = re.findall(r'/s/all/(\d+)\?type=', html)
        else:
            pages = re.findall(r'/s/' + re.escape(tid) + r'/(\d+)', html)
        if pages:
            return max(int(p) for p in pages)
        return 1

    def categoryContent(self, tid, pg, filter, extend):
        result = {"list": [], "page": int(pg), "pagecount": 1, "limit": 24, "total": 0}
        try:
            page = int(pg) if pg else 1
            url = self._build_category_url(tid, page)
            print(f"Fetching category: {url}")
            rsp = self.fetch(url, headers=self.header(referer=self.host))
            if not rsp.text:
                return result
            html = rsp.text
            videos = self._parse_cards(html)
            pagecount = self._parse_pagecount(html, tid)
            result["list"] = videos
            result["pagecount"] = pagecount
            result["total"] = pagecount * 24
        except Exception as e:
            print(f"categoryContent error: {e}")
        return result

    def detailContent(self, ids):
        result = {"list": []}
        try:
            vid = ids[0] if isinstance(ids, list) else ids
            print(f"Fetching detail: {vid}")
            rsp = self.fetch(vid, headers=self.header(referer=self.host))
            if not rsp.text:
                return result
            html = rsp.text

            # 标题
            title_m = re.search(r'<h1[^>]*class="movie-title"[^>]*>([^<]+)</h1>', html)
            if not title_m:
                title_m = re.search(r'<h1[^>]*>([^<]+)</h1>', html)
            title = title_m.group(1).strip() if title_m else ""
            # 从标题中提取年份并去掉年份括号
            year_m = re.search(r'\((\d{4})\)', title)
            year = year_m.group(1) if year_m else ""
            title = re.sub(r'\s*\(\d{4}\)\s*$', '', title)

            # 封面
            pic_m = re.search(r'<img[^>]*class="[^"]*poster[^"]*"[^>]*src="([^"]+)"', html, re.I)
            if not pic_m:
                pic_m = re.search(r'<div[^>]*class="movie-poster"[^>]*>\s*<img[^>]*src="([^"]+)"', html, re.S)
            if not pic_m:
                pic_m = re.search(r'<meta[^>]*property="og:image"[^>]*content="([^"]+)"', html, re.I)
            pic = pic_m.group(1) if pic_m else ""

            # 简介
            desc_m = re.search(r'<div[^>]*class="desc"[^>]*>(.*?)</div>', html, re.S)
            desc = re.sub(r'<[^>]+>', '', desc_m.group(1)).strip() if desc_m else ""
            # 解码HTML实体
            try:
                import html as _html
                desc = _html.unescape(desc)
            except:
                pass

            # 年份/地区/类型等信息
            area = ""
            vod_type = ""
            actor = ""
            director = ""
            info_items = re.findall(r'<div[^>]*class="info-item"[^>]*>.*?<span[^>]*class="info-label"[^>]*>([^<]+)</span>(.*?)</div>', html, re.S)
            for label, value in info_items:
                label = label.strip()
                # 提取所有链接文本，用逗号分隔（演员/导演等多值字段）
                link_texts = re.findall(r'<a[^>]*>([^<]+)</a>', value)
                if link_texts:
                    value_text = ','.join(t.strip() for t in link_texts if t.strip())
                else:
                    value_text = re.sub(r'<[^>]+>', '', value).strip()
                if '年' in label and not year:
                    year = value_text
                elif '国家' in label or '地区' in label:
                    area = value_text
                elif '类型' in label:
                    vod_type = value_text
                elif '主演' in label or '演员' in label:
                    actor = value_text
                elif '导演' in label:
                    director = value_text

            # 播放列表
            play_froms = []
            play_urls = []
            # 匹配所有 play-list 区块
            play_lists = re.findall(r'<div[^>]*class="play-list"[^>]*>(.*?)</div>', html, re.S)
            source_idx = 0
            for pl_html in play_lists:
                play_items = re.findall(r'<a[^>]*class="play-item"[^>]*href="(/[^"]+)"[^>]*>([^<]*)</a>', pl_html)
                if not play_items:
                    play_items = re.findall(r'<a[^>]*href="(/play/[^"]+)"[^>]*>([^<]*)</a>', pl_html)
                episodes = []
                for href, text in play_items:
                    text = text.strip()
                    href = self.build_full_url(href)
                    if text and href:
                        episodes.append(f"{text}${href}")
                if episodes:
                    source_idx += 1
                    play_froms.append(f"雪落线路{source_idx}")
                    play_urls.append("#".join(episodes))

            # 兜底: 全局匹配 play-item
            if not play_urls:
                play_items = re.findall(r'<a[^>]*class="play-item"[^>]*href="(/[^"]+)"[^>]*>([^<]*)</a>', html)
                if play_items:
                    episodes = []
                    for href, text in play_items:
                        text = text.strip()
                        href = self.build_full_url(href)
                        if text and href:
                            episodes.append(f"{text}${href}")
                    if episodes:
                        play_froms.append("雪落线路")
                        play_urls.append("#".join(episodes))

            vod = {
                "vod_id": vid,
                "vod_name": title,
                "vod_pic": self.build_full_url(pic),
                "vod_content": desc,
                "vod_year": year,
                "vod_area": area,
                "vod_type": vod_type,
                "vod_actor": actor,
                "vod_director": director,
                "vod_play_from": "$$$".join(play_froms) if play_froms else "雪落线路",
                "vod_play_url": "$$$".join(play_urls) if play_urls else "",
            }
            result["list"] = [vod]
        except Exception as e:
            print(f"detailContent error: {e}")
        return result

    def searchContent(self, key, quick, pg=1):
        result = {"list": [], "pagecount": 1, "page": int(pg), "limit": 0, "total": 0}
        try:
            page = int(pg) if pg else 1
            url = f"{self.host}/search/{urllib.parse.quote(key)}"
            print(f"搜索URL: {url}")
            rsp = self.fetch(url, headers=self.header(referer=self.host))
            if not rsp.text:
                return result
            html = rsp.text
            # 检查是否需要验证码
            if 'verifyCode' in html or '验证码' in html:
                print("搜索需要验证码，跳过")
                return result
            videos = self._parse_cards(html)
            result["list"] = videos
            result["total"] = len(videos)
        except Exception as e:
            print(f"searchContent error: {e}")
        return result

    # ==================== 播放解析核心 ====================
    def _http_get(self, url, params=None, headers=None, timeout=15):
        """统一HTTP GET（urllib，避免依赖requests）"""
        if params:
            url = url + '?' + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=headers or self.header())
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            return resp.read().decode('utf-8', errors='replace')
        except Exception as e:
            print(f"_http_get error: {e}")
            return None

    def _http_post(self, url, data, headers=None, timeout=15):
        """统一HTTP POST"""
        data_bytes = urllib.parse.urlencode(data).encode('utf-8')
        req = urllib.request.Request(url, data=data_bytes, headers=headers or self.header())
        try:
            resp = urllib.request.urlopen(req, timeout=timeout)
            return resp.read().decode('utf-8', errors='replace')
        except Exception as e:
            print(f"_http_post error: {e}")
            return None

    def _extract_pid(self, play_url):
        """从播放页提取 pid"""
        try:
            rsp = self.fetch(play_url, headers=self.header(referer=play_url))
            if not rsp.text:
                return None
            pid_m = re.search(r'var\s+pid\s*=\s*(\d+)', rsp.text)
            return pid_m.group(1) if pid_m else None
        except Exception as e:
            print(f"_extract_pid error: {e}")
            return None

    def _get_lines(self, pid, referer):
        """调用 /lines API 获取播放线路数据"""
        ts = int(time.time() * 1000)
        sg = _make_sg(pid, ts)
        headers = {
            'User-Agent': self.ua,
            'Referer': referer,
            'X-Requested-With': 'XMLHttpRequest',
            'Accept': 'application/json, text/javascript, */*; q=0.01',
        }
        body = self._http_get(f"{self.host}/lines",
                              params={'t': ts, 'sg': sg, 'pid': pid},
                              headers=headers)
        if not body:
            return None
        try:
            data = json.loads(body)
            if data.get('code') == 0:
                return data.get('data', {})
        except Exception as e:
            print(f"_get_lines parse error: {e}")
        return None

    def _get_god_url(self, pid, referer):
        """调用 /god/{pid}?type=1 获取直链（无需真实验证码）"""
        ts = int(time.time() * 1000)
        sg = _make_sg(pid, ts)
        headers = {
            'User-Agent': self.ua,
            'Referer': referer,
            'X-Requested-With': 'XMLHttpRequest',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json, text/javascript, */*; q=0.01',
        }
        body = self._http_post(f"{self.host}/god/{pid}?type=1",
                               data={'t': ts, 'sg': sg, 'verifyCode': '200'},
                               headers=headers)
        if not body:
            return None
        try:
            data = json.loads(body)
            url = data.get('url', '')
            if url and url.startswith('http'):
                return url
        except Exception as e:
            print(f"_get_god_url parse error: {e}")
        return None

    def _pick_best_url(self, lines_data, pid, referer):
        """
        从 /lines 返回数据中挑选最佳可播放URL
        优先级: url3 MP4直链 > god?type=1 > m3u8 > 兜底嗅探
        注意: /god?type=1 返回的URL常有域名限制(403), url3直链最稳定
        """
        # 1. url3 直链 (MP4, 经测试可直接播放)
        if lines_data and lines_data.get('url3'):
            urls = [u.strip() for u in lines_data['url3'].split(',') if u.strip()]
            for u in urls:
                if u.startswith('http'):
                    print(f"[url3] 使用直链: {u[:80]}...")
                    return u

        # 2. 尝试 /god?type=1 直链 (可能403, 作为备选)
        god_url = self._get_god_url(pid, referer)
        if god_url:
            print(f"[god] 获取直链: {god_url[:80]}...")
            return god_url

        # 3. m3u8 (可能需要解压，先返回让TVBox尝试)
        if lines_data and lines_data.get('m3u8'):
            m3u8 = lines_data['m3u8'].split('#')[0].strip()
            if m3u8.startswith('http'):
                print(f"[m3u8] 使用: {m3u8[:80]}...")
                return m3u8

        # 4. m3u8_2
        if lines_data and lines_data.get('m3u8_2'):
            for item in lines_data['m3u8_2'].split(','):
                m3u8 = item.split('#')[0].strip()
                if m3u8.startswith('http'):
                    print(f"[m3u8_2] 使用: {m3u8[:80]}...")
                    return m3u8

        return None

    def playerContent(self, flag, id, vipFlags):
        """
        播放解析:
        1. 从播放页提取 pid
        2. 调用 /lines API (AES-ECB加密sg) 获取线路数据
        3. 优先使用 url3 MP4直链 (最稳定, 经测试全部可播放)
        4. 备选 /god?type=1 / m3u8
        5. 最终兜底: 嗅探模式
        """
        result = {}
        try:
            play_url = id
            print(f"播放请求 - ID: {play_url}, Flag: {flag}")

            if not play_url:
                return {"parse": 1, "url": "", "header": ""}

            # 已经是直链
            if self._is_video_url(play_url):
                return {
                    "parse": 0,
                    "url": play_url,
                    "header": json.dumps(self.header(referer=play_url))
                }

            # 提取 pid
            pid = self._extract_pid(play_url)
            if not pid:
                print("无法提取pid，返回嗅探模式")
                return {
                    "parse": 1,
                    "url": play_url,
                    "header": json.dumps(self.header(referer=play_url))
                }

            print(f"提取到 pid={pid}")

            # 获取播放线路
            lines_data = self._get_lines(pid, play_url)
            if lines_data:
                print(f"/lines 返回: {json.dumps(lines_data, ensure_ascii=False)[:200]}")

            # 挑选最佳URL
            best_url = self._pick_best_url(lines_data, pid, play_url)
            if best_url:
                return {
                    "parse": 0,
                    "url": best_url,
                    "header": json.dumps(self.header(referer=play_url))
                }

            # 兜底: 嗅探模式
            print("所有解析方式失败，返回嗅探模式")
            return {
                "parse": 1,
                "url": play_url,
                "header": json.dumps(self.header(referer=play_url))
            }

        except Exception as e:
            print(f"playerContent error: {e}")
            return {"parse": 1, "url": id if id else "", "header": ""}

    def _is_video_url(self, url):
        if not url:
            return False
        exts = ['.m3u8', '.mp4', '.flv', '.avi', '.mkv', '.ts']
        return any(url.lower().endswith(ext) for ext in exts) or 'm3u8' in url.lower()

    def isVideoFormat(self, url):
        return self._is_video_url(url)

    def manualVideoCheck(self):
        pass

    def localProxy(self, param):
        return None

    def destroy(self):
        pass