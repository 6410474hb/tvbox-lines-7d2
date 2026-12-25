# coding=utf-8
import json, time, ssl, re, base64, random
from base.spider import Spider
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

class Spider(Spider):
    def getName(self):
        return "xp天堂"

    def init(self, extend=""):
        self.publish_urls = [
            "https://xptta8.com/",
            "https://xptta7.com/",
            "https://xptta6.com/",
            "https://xpxp618.com/",
        ]
        self.ua = "Mozilla/5.0 (Linux; Android 16; 2510DRK44C Build/BP2A.250605.031.A3) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/143.0.7499.192 Mobile Safari/537.36"
        self.headers = {
            "User-Agent": self.ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        self.session = requests.Session()
        try:
            ssl._create_default_https_context = ssl._create_unverified_context
        except:
            pass
        self.aes_key = b"f5d965df75336270"
        self.aes_iv = b"97b60394abc2fbe1"
        self._resolve_domain()

    def _resolve_domain(self):
        suffix = ""
        for pub_url in self.publish_urls:
            try:
                r = self.session.get(pub_url, headers=self.headers, timeout=10, verify=False)
                text = r.text
                # 新结构：从 btnLink 中提取域名后缀（兼容前导空格）
                m = re.search(r'<div class="btnLink">\s*([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})</div>', text)
                if m:
                    suffix = m.group(1).strip()
                    break
                # 保留旧逻辑作为 fallback
                m = re.search(r"words\.random\(\)\s*\+\s*\'\.\'\s*\+\s*\'([^']+)'", text)
                if m:
                    suffix = m.group(1)
                    break
                m2 = re.search(r'\.[a-z0-9]{5,}\.(?:cc|com|net|org|top|xyz)', text)
                if m2:
                    suffix = m2.group(0).lstrip('.')
                    break
            except Exception:
                continue
        prefix = "".join(random.choices("abcdefghijklmnopqrstuvwxyz", k=4))
        # 统一用 prefix.suffix 拼接
        self.host = f"https://{prefix}.{suffix}" if suffix else ""
        self.headers.update({"Referer": f"{self.host}/", "Origin": self.host})
    def _req(self, url, params=None):
        try:
            r = self.session.get(url, headers=self.headers, params=params, timeout=15, verify=False)
            if r.status_code == 200:
                return r.text
        except Exception as e:
            print(f"[xp天堂] req error: {e}")
        return ""

    def _img_proxy(self, img_url):
        if not img_url:
            return ""
        return f"{self.getProxyUrl()}&url={self.e64(img_url)}&type=img"

    def _extract(self, html, rule):
        if not html or not rule:
            return []
        parts = rule.split("&&")
        if len(parts) != 2:
            return []
        start, end = parts[0], parts[1]
        pattern = re.escape(start) + "(.*?)" + re.escape(end)
        return re.findall(pattern, html, re.DOTALL)

    def _extract_one(self, html, rule):
        vals = self._extract(html, rule)
        return vals[0].strip() if vals else ""

    def _extract_max_page(self, html):
        pagination = re.search(r'<ul[^>]*class="pagination"[^>]*>(.*?)</ul>', html, re.DOTALL)
        if pagination:
            pages = re.findall(r'href="[^"]*?(?:page/|/)(\d+)(?:/|"|>)', pagination.group(1))
            if pages:
                return max(int(p) for p in pages)
            last_match = re.search(r'href="([^"]*(?:last|末页)[^"]*)"', pagination.group(1))
            if last_match:
                m = re.search(r'/(\d+)(?:/|"|$)', last_match.group(1))
                if m:
                    return int(m.group(1))
        next_link = re.search(r'<link rel="next" href="([^"]+)"', html)
        last_link = re.search(r'<link rel="last" href="([^"]+)"', html)
        if last_link:
            m = re.search(r'/(\d+)/(?:"|$)', last_link.group(1))
            if m:
                return int(m.group(1))
        if next_link:
            m = re.search(r'/(\d+)/(?:"|$)', next_link.group(1))
            if m:
                return int(m.group(1)) + 5
        total_match = re.search(r'data-elements="[^"]*page_of_total_text[^"]*"[^>]*>.*?of\s*(\d+)', html, re.DOTALL)
        if total_match:
            return int(total_match.group(1))
        return 1

    def _vod_from_video_card(self, card_html):
        title = self._extract_one(card_html, 'alt="&&"')
        link = self._extract_one(card_html, '<a href="&&"')
        if not link:
            return None
        if not link.startswith("/") and "/videos/" not in link:
            return None
        m = re.search(r'/videos/([^/]+)', link)
        vid = m.group(1) if m else link.strip("/").split("/")[-1]
        img_url = self._extract_one(card_html, 'z-image-loader-url="&&"')
        img = self._img_proxy(img_url) if img_url else ""
        label = self._extract_one(card_html, '<span class="label">&&</span>')
        watch_m = re.search(r'<span class="interaction_watch_count_\d+">([^<]*)</span>', card_html)
        watch = watch_m.group(1).strip() if watch_m else ""
        remarks = f"{label} 👀{watch}" if label and watch else (label or watch)
        desc = self._extract_one(card_html, '"description":*"&&"')
        return {
            "vod_id": vid,
            "vod_name": title or vid,
            "vod_pic": img,
            "vod_remarks": remarks,
            "vod_content": desc or title,
        }

    def _parse_video_list(self, html):
        cards = re.findall(r'<div class="video-img-box mb-e-20">(.*?)<svg class="ml-3 mr-1"', html, re.DOTALL)
        result = []
        for card in cards:
            if '<span class="label">广告</span>' in card:
                continue
            vod = self._vod_from_video_card(card)
            if vod and vod.get("vod_id"):
                result.append(vod)
        return result

    def _parse_actress_list(self, html):
        cards = re.findall(r'<div class="col-6 col-sm-4 col-lg-3">(.*?)</a>', html, re.DOTALL)
        result = []
        for card in cards:
            if '<span class="label">广告</span>' in card:
                continue
            title = self._extract_one(card, '<h6 class="title">&&</h6>')
            if not title:
                title = self._extract_one(card, '<h3 class="title">&&</h3>')
            link = self._extract_one(card, '<a href="&&"')
            if not link or not link.startswith("/") or "/actress/detail/" not in link:
                continue
            remarks = self._extract_one(card, '<span>&&</span>')
            # 女优头像也是AES加密，走proxy
            img_url = self._extract_one(card, 'z-image-loader-url="&&"')
            if img_url:
                img_url = img_url.strip('`')  # 女优卡片图片URL被反引号包围
            img = self._img_proxy(img_url) if img_url else ""
            m = re.search(r'/actress/detail/(\d+)', link)
            actress_id = m.group(1) if m else ""
            if actress_id:
                result.append({
                    "vod_id": f"dir_actress_{actress_id}",
                    "vod_name": title or actress_id,
                    "vod_pic": img,
                    "vod_remarks": remarks,
                    "vod_content": "演员",
                    "vod_tag": "folder",
                })
        return result

    def homeContent(self, filter):
        # 按 xbpq 分类结构
        classes = [
            {"type_id": "new", "type_name": "最近更新"},
            {"type_id": "popular", "type_name": "热门影片"},
            {"type_id": "theme", "type_name": "影片主题"},
            {"type_id": "content", "type_name": "内容主题"},
            {"type_id": "scenario", "type_name": "情景剧情"},
            {"type_id": "actor_attr", "type_name": "演员属性"},
            {"type_id": "costume", "type_name": "服饰道具"},
            {"type_id": "action", "type_name": "行为细节"},
            {"type_id": "scene", "type_name": "场景"},
            {"type_id": "metadata", "type_name": "视频元数据"},
            {"type_id": "actress", "type_name": "女优"},
        ]
        html = self._req(self.host)
        vods = self._parse_video_list(html)
        sort_filters = [
            {"key": "sort", "name": "排序", "value": [
                {"n": "近期最佳", "v": "hot"},
                {"n": "最近更新", "v": "update"},
                {"n": "最多观看", "v": "watch"},
                {"n": "最高收藏", "v": "favorite"},
            ]}
        ]
        time_filters = [
            {"key": "time", "name": "时间", "value": [
                {"n": "所有时间", "v": "all"},
                {"n": "本月", "v": "month"},
                {"n": "本周", "v": "week"},
                {"n": "今日", "v": "today"},
            ]}
        ]
        theme_filters = [
            {"key": "theme", "name": "主题", "value": [
                {"n": "自拍投稿", "v": "70"},
                {"n": "网黄精选", "v": "64"},
                {"n": "国产探花", "v": "65"},
                {"n": "女性向", "v": "68"},
                {"n": "国产乱伦", "v": "66"},
                {"n": "91原创", "v": "73"},
                {"n": "中文字幕", "v": "3"},
                {"n": "动漫里番", "v": "63"},
                {"n": "人妻诱惑", "v": "61"},
                {"n": "女同性爱", "v": "13"},
                {"n": "乱伦伦理", "v": "57"},
                {"n": "萝莉少女", "v": "59"},
                {"n": "制服诱惑", "v": "4"},
                {"n": "SM调教", "v": "7"},
                {"n": "性爱课堂", "v": "77"},
                {"n": "短视频", "v": "69"},
                {"n": "短剧", "v": "71"},
                {"n": "电影", "v": "72"},
                {"n": "猎奇重口", "v": "74"},
                {"n": "FC2", "v": "76"},
                {"n": "角色剧情", "v": "2"},
                {"n": "非日本未分类", "v": "62"},
                {"n": "欧美激情", "v": "60"},
                {"n": "国产原创", "v": "58"},
                {"n": "AV解说", "v": "56"},
                {"n": "盗摄偷拍", "v": "12"},
                {"n": "高清无码", "v": "11"},
                {"n": "强暴强奸", "v": "10"},
                {"n": "男友视角", "v": "9"},
                {"n": "多P群交", "v": "8"},
                {"n": "丝袜美腿", "v": "6"},
                {"n": "直接开啪", "v": "5"},
            ]}
        ]
        content_filters = [
            {"key": "tags", "name": "内容主题", "value": [
                {"n": "自拍", "v": "3128"},
                {"n": "网黄", "v": "9766"},
                {"n": "韩国", "v": "3931"},
                {"n": "探花", "v": "9776"},
                {"n": "姐弟", "v": "9580"},
                {"n": "母子", "v": "9302"},
                {"n": "兄妹", "v": "9382"},
                {"n": "同学", "v": "5522"},
                {"n": "儿媳与公公", "v": "9579"},
                {"n": "双飞", "v": "9777"},
                {"n": "素人", "v": "3131"},
                {"n": "老师", "v": "222"},
                {"n": "台湾", "v": "9781"},
                {"n": "国产", "v": "9612"},
                {"n": "萝莉", "v": "163"},
                {"n": "媚黑", "v": "9930"},
                {"n": "JVID", "v": "9924"},
                {"n": "换脸", "v": "9830"},
                {"n": "意大利", "v": "9789"},
                {"n": "香港", "v": "9788"},
                {"n": "百合", "v": "9769"},
                {"n": "HMN本中", "v": "9710"},
                {"n": "欧美", "v": "9613"},
                {"n": "魅魔", "v": "9412"},
                {"n": "父女", "v": "9381"},
                {"n": "母女", "v": "9304"},
                {"n": "老师和学生", "v": "7358"},
                {"n": "情侣", "v": "227"},
                {"n": "空姐", "v": "223"},
            ]}
        ]
        scenario_filters = [
            {"key": "tags", "name": "情景剧情", "value": [
                {"n": "乱伦", "v": "673"},
                {"n": "处男", "v": "9575"},
                {"n": "处女", "v": "236"},
                {"n": "偷拍", "v": "214"},
                {"n": "童贞", "v": "205"},
                {"n": "媚药", "v": "210"},
                {"n": "强奸", "v": "196"},
                {"n": "迷奸", "v": "9725"},
                {"n": "绿帽", "v": "9758"},
                {"n": "破处", "v": "9574"},
                {"n": "NTR", "v": "217"},
                {"n": "催眠", "v": "213"},
                {"n": "诱惑", "v": "204"},
                {"n": "露出", "v": "183"},
            ]}
        ]
        actor_attr_filters = [
            {"key": "tags", "name": "演员属性", "value": [
                {"n": "巨乳", "v": "170"},
                {"n": "熟女", "v": "169"},
                {"n": "少妇", "v": "9713"},
                {"n": "白虎", "v": "168"},
                {"n": "高颜值", "v": "9780"},
                {"n": "粉嫩", "v": "9765"},
                {"n": "学生", "v": "5123"},
                {"n": "模特", "v": "9719"},
                {"n": "美腿", "v": "164"},
                {"n": "人妖", "v": "9764"},
                {"n": "女M", "v": "9603"},
                {"n": "男M", "v": "9602"},
                {"n": "小宝探花", "v": "9929"},
                {"n": "利哥探花", "v": "9928"},
                {"n": "沈先生探花", "v": "9927"},
                {"n": "李寻欢探花", "v": "9926"},
                {"n": "TS", "v": "9835"},
                {"n": "鲍鱼", "v": "9816"},
                {"n": "小姨子", "v": "9779"},
                {"n": "白浆", "v": "9767"},
                {"n": "堂表兄妹", "v": "9761"},
                {"n": "检察官", "v": "9715"},
                {"n": "男同", "v": "9614"},
                {"n": "痴女", "v": "9601"},
                {"n": "青少年年代", "v": "6928"},
                {"n": "腹肌", "v": "5919"},
                {"n": "女同性恋", "v": "3249"},
                {"n": "人妻", "v": "231"},
                {"n": "黑人", "v": "202"},
            ]}
        ]
        costume_filters = [
            {"key": "tags", "name": "服饰道具", "value": [
                {"n": "黑丝", "v": "142"},
                {"n": "情趣内衣", "v": "7155"},
                {"n": "丝袜", "v": "146"},
                {"n": "JK", "v": "7133"},
                {"n": "兔女郎", "v": "157"},
                {"n": "假阴茎", "v": "9427"},
                {"n": "皮鞭", "v": "9443"},
                {"n": "狗链", "v": "9590"},
                {"n": "校服", "v": "151"},
                {"n": "扩阴器", "v": "9760"},
                {"n": "护士制服", "v": "9712"},
                {"n": "瑜伽服", "v": "9711"},
                {"n": "运动服饰", "v": "9616"},
                {"n": "胸链", "v": "9447"},
                {"n": "乳夹", "v": "9446"},
                {"n": "捆绑胶带", "v": "9445"},
                {"n": "手脚铐", "v": "9442"},
                {"n": "震动棒", "v": "9424"},
                {"n": "渔网袜", "v": "9422"},
                {"n": "蕾丝", "v": "9404"},
                {"n": "泳衣", "v": "9403"},
                {"n": "婚紗", "v": "9373"},
                {"n": "女仆装", "v": "7324"},
                {"n": "护士装", "v": "6856"},
                {"n": "蜡烛", "v": "3284"},
                {"n": "制服", "v": "3143"},
                {"n": "过膝袜play", "v": "143"},
            ]}
        ]
        action_filters = [
            {"key": "tags", "name": "行为细节", "value": [
                {"n": "自慰", "v": "9768"},
                {"n": "潮吹", "v": "176"},
                {"n": "内射", "v": "3401"},
                {"n": "磨豆腐", "v": "9772"},
                {"n": "足交", "v": "9457"},
                {"n": "高潮", "v": "4795"},
                {"n": "舔阴", "v": "3154"},
                {"n": "肛交", "v": "174"},
                {"n": "女上位", "v": "3141"},
                {"n": "后入", "v": "3160"},
                {"n": "母乳吮吸", "v": "9615"},
                {"n": "捆绑", "v": "186"},
                {"n": "口交", "v": "180"},
                {"n": "乳交", "v": "181"},
                {"n": "口爆", "v": "179"},
                {"n": "调教", "v": "185"},
                {"n": "打屁股", "v": "3295"},
                {"n": "舔穴", "v": "9931"},
                {"n": "铁环", "v": "9829"},
                {"n": "针刺", "v": "9828"},
                {"n": "电击", "v": "9827"},
                {"n": "约炮", "v": "9815"},
                {"n": "抽搐", "v": "9773"},
                {"n": "茄子", "v": "9701"},
                {"n": "黄瓜", "v": "9700"},
                {"n": "舔屁眼", "v": "9589"},
                {"n": "69体位", "v": "9476"},
                {"n": "传教士", "v": "9474"},
                {"n": "拳交SM", "v": "9465"},
                {"n": "强制高潮", "v": "9463"},
                {"n": "虐胸", "v": "9461"},
                {"n": "滴蜡", "v": "9460"},
                {"n": "踩踏", "v": "9458"},
                {"n": "尿道", "v": "7004"},
                {"n": "失禁", "v": "6763"},
                {"n": "受虐", "v": "5766"},
                {"n": "舔脚", "v": "4128"},
                {"n": "骑乘", "v": "3149"},
                {"n": "中出", "v": "182"},
            ]}
        ]
        scene_filters = [
            {"key": "tags", "name": "场景", "value": [
                {"n": "浴室", "v": "3639"},
                {"n": "教室", "v": "9392"},
                {"n": "野外", "v": "3181"},
                {"n": "酒店", "v": "3121"},
                {"n": "卧室", "v": "7243"},
                {"n": "医院", "v": "9592"},
                {"n": "电影院", "v": "9607"},
                {"n": "海边", "v": "7845"},
                {"n": "电车", "v": "235"},
                {"n": "办公室", "v": "6960"},
                {"n": "公交车", "v": "9397"},
                {"n": "美容院场景", "v": "9606"},
                {"n": "公共厕所", "v": "6492"},
                {"n": "温泉", "v": "238"},
                {"n": "楼道", "v": "9778"},
                {"n": "户外", "v": "3501"},
            ]}
        ]
        metadata_filters = [
            {"key": "tags", "name": "视频元数据", "value": [
                {"n": "中文字幕", "v": "9541"},
                {"n": "无字幕", "v": "9542"},
                {"n": "有码", "v": "9543"},
                {"n": "4K", "v": "9540"},
                {"n": "720p", "v": "9538"},
                {"n": "无码", "v": "5187"},
                {"n": "1080p", "v": "6770"},
                {"n": "HMN系列作品", "v": "9726"},
                {"n": "捷克", "v": "7793"},
            ]}
        ]
        actress_filters = [
            {"key": "sort", "name": "排序", "value": [
                {"n": "名称顺序", "v": "name"},
                {"n": "热度优先", "v": "hot"},
                {"n": "最近更新", "v": "latest"},
                {"n": "最多影片", "v": "count"},
            ]}
        ]
        filters = {
            "new": sort_filters,
            "popular": time_filters,
            "theme": theme_filters + sort_filters,
            "content": content_filters + sort_filters,
            "scenario": scenario_filters + sort_filters,
            "actor_attr": actor_attr_filters + sort_filters,
            "costume": costume_filters + sort_filters,
            "action": action_filters + sort_filters,
            "scene": scene_filters + sort_filters,
            "metadata": metadata_filters + sort_filters,
            "actress": actress_filters,
        }
        return {"class": classes, "list": vods, "filters": filters}

    def homeVideoContent(self):
        html = self._req(self.host)
        return {"list": self._parse_video_list(html)}

    def categoryContent(self, cid, pg, filter, ext):
        pg = int(pg) if str(pg).isdigit() else 1
        ext = self._parse_ext(ext)
        url = ""
        is_actress_list = False
        if cid == "new":
            url = f"{self.host}/new/{pg}/"
        elif cid == "popular":
            url = f"{self.host}/popular/{ext.get('time', 'today')}/{pg}/"
        elif cid == "theme":
            url = f"{self.host}/theme/detail/{ext.get('theme', '3')}/{ext.get('sort', 'hot')}/{pg}/"
        elif cid in ("content", "scenario", "actor_attr", "costume", "action", "scene", "metadata"):
            url = f"{self.host}/tags/{ext.get('tags', '7793')}/{ext.get('sort', 'hot')}/{pg}/"
        elif cid == "actress":
            url = f"{self.host}/actress/{ext.get('sort', 'hot')}/{pg}/"
            is_actress_list = True
        elif cid.startswith("dir_actress_"):
            actress_id = cid.replace("dir_actress_", "")
            sort = ext.get("sort", "latest")
            url = f"{self.host}/actress/detail/{actress_id}/{sort}/{pg}/"
        if not url:
            return {"list": [], "page": pg, "pagecount": 0, "limit": 24, "total": 0}
        html = self._req(url)
        vods = self._parse_actress_list(html) if is_actress_list else self._parse_video_list(html)
        limit = 24
        pc = self._extract_max_page(html)
        total = pc * limit
        return {"list": vods, "page": pg, "pagecount": pc, "limit": limit, "total": total}

    def detailContent(self, ids):
        vid = ids[0]
        for url in [f"{self.host}/videos/{vid}/", f"{self.host}/detail/{vid}/", f"{self.host}/v/{vid}/"]:
            html = self._req(url)
            if html:
                break
        if not html:
            return {"list": []}
        title = ""
        m = re.search(r'"name"\s*:\s*"([^"]+)"', html)
        if m:
            title = m.group(1)
        if not title:
            title = self._extract_one(html, 'alt="&&"')
        if not title:
            title = self._extract_one(html, '<h1[^>]*>&&</h1>')
        if not title:
            title = self._extract_one(html, '<title>&&</title>')
        img = ""
        m = re.search(r'"thumbnailUrl"\s*:\s*"([^"]+)"', html)
        if m:
            img = self._img_proxy(m.group(1))
        if not img and title:
            keyword = re.escape(title[:20])
            m = re.search(r'<img[^>]*alt="[^"]*' + keyword + r'[^"]*"[^>]*z-image-loader-url="([^"]+)"', html)
            if m:
                img = self._img_proxy(m.group(1))
        if not img:
            for m in re.finditer(r'z-image-loader-url="([^"]+)"', html):
                url = m.group(1)
                if "/hc237/uploads/default/other/" not in url:
                    img = self._img_proxy(url)
                    break
        desc = self._extract_one(html, '"description":*"&&"')
        hls_url = ""
        m = re.search(r'var\s+hlsUrl\s*=\s*"([^"]+)"', html)
        if m:
            hls_url = m.group(1)
        play_from = []
        play_url = []
        if hls_url:
            play_from = ["m3u8"]
            play_url = [f"正片${hls_url}"]
        actors = ", ".join(self._extract(html, '<a[^>]*actress[^>]*>&&</a>'))
        genres = ", ".join(self._extract(html, '<a[^>]*theme[^>]*>&&</a>'))
        return {
            "list": [{
                "vod_id": vid,
                "vod_name": title or vid,
                "vod_pic": img,
                "type_name": genres,
                "vod_remarks": "",
                "vod_actor": actors,
                "vod_content": desc or title,
                "vod_play_from": "$$$".join(play_from) if play_from else "",
                "vod_play_url": "$$$".join(play_url) if play_url else "",
            }]
        }

    def playerContent(self, flag, id, vipFlags):
        if id.startswith("http"):
            return {"parse": 0, "url": id, "header": {"User-Agent": self.ua, "Referer": f"{self.host}/"}}
        return {"parse": 0, "url": "", "header": {}}

    def searchContentPage(self, key, quick, pg):
        pg = int(pg) if str(pg).isdigit() else 1
        url = f"{self.host}/search/{key}/{pg}/"
        html = self._req(url)
        vods = self._parse_video_list(html)
        limit = 24
        pc = self._extract_max_page(html)
        if pc <= 1 and len(vods) == 0:
            pc = pg - 1 if pg > 1 else 1
            total = (pg - 1) * limit
        else:
            total = pc * limit
        return {"list": vods, "page": pg, "pagecount": pc, "limit": limit, "total": total}

    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, pg)

    def localProxy(self, param):
        if param.get("type") == "img":
            try:
                url = self.d64(param.get("url", ""))
                if not url:
                    return [404, "text/plain", "", ""]
                res = requests.get(url, headers=self.headers, timeout=10, verify=False)
                if res.status_code == 200:
                    return [200, res.headers.get("Content-Type", "image/jpeg"), self.aesimg(res.content)]
            except Exception as e:
                print(f"[xp天堂] localProxy img error: {e}")
            return [404, "text/plain", "", ""]
        return [404, "text/plain", "", ""]

    def aesimg(self, word):
        cipher = AES.new(self.aes_key, AES.MODE_CBC, self.aes_iv)
        return unpad(cipher.decrypt(word), AES.block_size)

    def e64(self, text):
        try:
            return base64.b64encode(text.encode("utf-8")).decode("utf-8")
        except:
            return ""

    def d64(self, encoded_text):
        try:
            return base64.b64decode(encoded_text.encode("utf-8")).decode("utf-8")
        except:
            return ""

    def _parse_ext(self, ext):
        if not ext:
            return {}
        if isinstance(ext, dict):
            return ext
        if isinstance(ext, str):
            ext = ext.strip()
            if not ext or ext in ("{}", "null", "undefined"):
                return {}
            try:
                return json.loads(ext)
            except:
                result = {}
                for part in ext.split("&"):
                    if "=" in part:
                        k, v = part.split("=", 1)
                        result[k] = v
                return result
        return {}