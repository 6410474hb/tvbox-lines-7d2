# DJHOLE FongMi 爬虫 v1.1.0（Rocky，2026-12-02）
import re
import json
import base64
import gzip
import zlib
import urllib.parse
from urllib.parse import quote, unquote, urlsplit

from base.spider import Spider as BaseSpider

TIMEOUT_MS = 8000
PAGE_SIZE = 20


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteName = "DJHOLE"
        self.siteUrl = "https://avgc9.store"
        self.brandName = "影视"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self.lineName = "默认线路"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        self.options = {}
        self.classes = [
            {"type_id": "latest", "type_name": "最新视频"},
            {"type_id": "home", "type_name": "热门播放"},
            {"type_id": "nav_ai", "type_name": "人工智能"},
            {"type_id": "nav_media", "type_name": "传媒精选"},
            {"type_id": "nav_cloth", "type_name": "服装专区"},
            {"type_id": "nav_role", "type_name": "角色扮演"},
            {"type_id": "nav_actress", "type_name": "演员专区"}
        ]
        self.mediaOpts = [
            ("", "全部传媒"),
            ("麻豆传媒", "麻豆传媒"),
            ("天美传媒", "天美传媒"),
            ("大象传媒", "大象传媒"),
            ("糖心Vlog", "糖心Vlog"),
            ("果冻传媒", "果冻传媒"),
            ("星空传媒", "星空传媒"),
            ("香蕉秀", "香蕉秀"),
            ("爱豆传媒", "爱豆传媒"),
            ("SA国际传媒", "SA国际传媒"),
            ("蜜桃传媒", "蜜桃传媒"),
            ("渡边传媒", "渡边传媒"),
            ("爱神传媒", "爱神传媒"),
            ("SWAG", "SWAG"),
            ("精东影业", "精东影业"),
            ("乐播传媒", "乐播传媒"),
            ("扣扣传媒", "扣扣传媒"),
            ("91制片厂", "91制片厂"),
        ]
        self.clothOpts = [
            ("旗袍", "旗袍"),
            ("黑丝", "黑丝"),
            ("情趣衣", "情趣服"),
            ("和服", "和服"),
            ("白丝", "白丝"),
            ("牛仔裤", "牛仔裤"),
        ]
        self.roleOpts = [
            ("", "全部角色"),
            ("空姐", "空姐"),
            ("女仆", "女仆"),
            ("OL", "OL"),
            ("护士", "护士"),
            ("萝莉", "萝莉"),
            ("秘书", "秘书"),
            ("女大学生", "女大学生"),
            ("模特", "模特"),
            ("明星", "明星"),
            ("女主播", "女主播"),
            ("女上司", "女上司"),
        ]
        self.actressOpts = [
            ("ai短剧", "AI短剧(1130部)"),
            ("金钢狼", "金钢狼(236部)"),
            ("love姐", "love姐(162部)"),
            ("狂情哥哥", "狂情哥哥(158部)"),
            ("糖糖", "糖糖(150部)"),
            ("运动宅男", "运动宅男(142部)"),
            ("Emily", "Emily(139部)"),
            ("孟若羽", "孟若羽(131部)"),
            ("饼干姐姐", "饼干姐姐(130部)"),
            ("辛尤里", "辛尤里(126部)"),
            ("小水水", "小水水(125部)"),
            ("吴梦梦", "吴梦梦(125部)"),
            ("黑杰克", "黑杰克(122部)"),
            ("宽哥", "宽哥(122部)"),
            ("李蓉蓉", "李蓉蓉(120部)"),
            ("苏畅", "苏畅(116部)"),
            ("桥本香菜", "桥本香菜(114部)"),
            ("nana", "nana(114部)"),
            ("Fantasy", "Fantasy(107部)"),
            ("米菲兔", "米菲兔(106部)"),
            ("狐不妖", "狐不妖(98部)"),
            ("NicoLove", "NicoLove(98部)"),
            ("沈娜娜", "沈娜娜(96部)"),
            ("夏晴子", "夏晴子(95部)"),
            ("小Q", "小Q(92部)"),
            ("唐伯虎", "唐伯虎(92部)"),
            ("懒懒猪", "懒懒猪(91部)"),
            ("MISSCAT", "MISSCAT(86部)"),
            ("汉生", "汉生(85部)"),
            ("斑斑", "斑斑(85部)"),
            ("宇宙列车", "宇宙列车(84部)"),
            ("捅主任", "捅主任(84部)"),
            ("柚子猫", "柚子猫(84部)"),
            ("壹柒柒", "壹柒柒(77部)"),
            ("艾莉", "艾莉(76部)"),
            ("Miuzxc", "Miuzxc(72部)"),
            ("情深叉喔", "情深叉喔(71部)"),
            ("跳跳羊", "跳跳羊(69部)"),
            ("冰凌紫萱", "冰凌紫萱(68部)"),
            ("樱空桃桃", "樱空桃桃(68部)"),
            ("玩偶姐姐", "玩偶姐姐(68部)"),
            ("丝袜小淫妻", "丝袜小淫妻(67部)"),
            ("冉冉学姐", "冉冉学姐(67部)"),
            ("YoShiE", "YoShiE(64部)"),
            ("汐梦瑶", "汐梦瑶(64部)"),
            ("锅锅酱", "锅锅酱(63部)"),
            ("小敏儿", "小敏儿(62部)"),
            ("深海杀人鲸", "深海杀人鲸(61部)"),
            ("亦可姐姐", "亦可姐姐(61部)"),
            ("粉色情人", "粉色情人(61部)"),
            ("是小桃呢", "是小桃呢(56部)"),
            ("Xreindeers", "Xreindeers(56部)"),
            ("渣男", "渣男(56部)"),
            ("鸡教练", "鸡教练(56部)"),
            ("小蜜桃", "小蜜桃(55部)"),
            ("赤麟狂舞", "赤麟狂舞(55部)"),
            ("苏语棠", "苏语棠(54部)"),
            ("pupu", "pupu(53部)"),
            ("困困狗", "困困狗(52部)"),
            ("北野爱", "北野爱(51部)"),
            ("中英字幕", "中英字幕(50部)"),
            ("犬九", "犬九(50部)"),
            ("伊藤诚", "伊藤诚(50部)"),
            ("小欣奈", "小欣奈(50部)"),
            ("艾秋", "艾秋(50部)"),
            ("小桃", "小桃(49部)"),
            ("仔仔", "仔仔(47部)"),
            ("TWIN", "TWIN(47部)"),
            ("小樱", "小樱(47部)"),
            ("肥臀人妻", "肥臀人妻(46部)"),
            ("米胡桃", "米胡桃(46部)"),
            ("韩棠", "韩棠(46部)"),
            ("软软兔", "软软兔(45部)"),
            ("小巨", "小巨(45部)"),
            ("林思妤", "林思妤(45部)"),
            ("洁妮", "洁妮(44部)"),
            ("深情小K", "深情小K(44部)"),
            ("十三叔", "十三叔(43部)"),
            ("凌薇", "凌薇(43部)"),
            ("艾熙", "艾熙(42部)"),
            ("秦可欣", "秦可欣(42部)"),
            ("胖爷", "胖爷(41部)"),
            ("银丝雀", "银丝雀(39部)"),
            ("鱼哥", "鱼哥(39部)"),
            ("cola酱", "cola酱(39部)"),
            ("玥可岚", "玥可岚(39部)"),
            ("Gattouz", "Gattouz(38部)"),
            ("粉红兔", "粉红兔(38部)"),
            ("林千夜", "林千夜(37部)"),
            ("狮子座", "狮子座(37部)"),
            ("苏小涵", "苏小涵(37部)"),
            ("周宁", "周宁(37部)"),
            ("徐蕾", "徐蕾(37部)"),
            ("季妍希", "季妍希(37部)"),
            ("风流财子", "风流财子(36部)"),
            ("雪千夏", "雪千夏(36部)"),
            ("董庆良", "董庆良(35部)"),
            ("MaryBarrie", "MaryBarrie(35部)"),
            ("深入快热", "深入快热(35部)"),
            ("小林", "小林(35部)"),
            ("胖哥", "胖哥(35部)"),
            ("阿姨终结者", "阿姨终结者(35部)"),
            ("公鸡俱乐部", "公鸡俱乐部(35部)"),
            ("强推哥", "强推哥(35部)"),
            ("嫚嫚", "嫚嫚(35部)"),
            ("OOXXBLACK", "OOXXBLACK(34部)"),
            ("南橘", "南橘(34部)"),
            ("西门庆", "西门庆(34部)"),
            ("我的枪好长", "我的枪好长(33部)"),
            ("黑椒盖饭", "黑椒盖饭(33部)"),
            ("D先生", "D先生(33部)"),
            ("金先生", "金先生(33部)"),
            ("金宝娜", "金宝娜(33部)"),
            ("爱情鸟", "爱情鸟(32部)"),
            ("提拉米苏", "提拉米苏(32部)"),
            ("美缝有约", "美缝有约(32部)"),
            ("老虎菜", "老虎菜(32部)"),
            ("菠萝啤", "菠萝啤(32部)"),
            ("羞羞兔", "羞羞兔(32部)"),
            ("丝丝女神", "丝丝女神(32部)"),
            ("管明美", "管明美(32部)"),
            ("九九橙", "九九橙(31部)"),
            ("天生爱风流", "天生爱风流(31部)"),
            ("兔美酱", "兔美酱(31部)"),
            ("小巧芋艿", "小巧芋艿(31部)"),
            ("优咪", "优咪(31部)"),
            ("杰尼龟", "杰尼龟(31部)"),
            ("西野加奈", "西野加奈(31部)"),
            ("米欧", "米欧(31部)"),
            ("苏清歌", "苏清歌(31部)"),
            ("SuperS", "SuperS(30部)"),
            ("夫妻交换", "夫妻交换(30部)"),
            ("白菜妹妹", "白菜妹妹(30部)"),
            ("董洁", "董洁(30部)"),
            ("硬壳探花", "硬壳探花(30部)"),
            ("樱花小猫", "樱花小猫(30部)"),
            ("优米", "优米(30部)"),
            ("猫猫碎冰冰", "猫猫碎冰冰(29部)"),
            ("布丁", "布丁(29部)"),
            ("性幻想日记", "性幻想日记(29部)"),
            ("芒果", "芒果(29部)"),
            ("曹长卿", "曹长卿(29部)"),
            ("宋南伊", "宋南伊(29部)"),
            ("李娜娜", "李娜娜(29部)"),
            ("EJ小情侣", "EJ小情侣(28部)"),
            ("嘉洛", "嘉洛(28部)"),
            ("misav", "misav(28部)"),
            ("许木学长", "许木学长(28部)"),
            ("优娜", "优娜(28部)"),
            ("蜜苏", "蜜苏(28部)"),
            ("唐茜", "唐茜(28部)"),
            ("上湾晋紫宫", "上湾晋紫宫(27部)"),
            ("GummyPoppy", "GummyPoppy(27部)"),
            ("老司机", "老司机(27部)"),
            ("鱿鱼", "鱿鱼(27部)"),
            ("Looks", "Looks(27部)"),
            ("梁芸菲", "梁芸菲(27部)"),
            ("老污龟", "老污龟(27部)"),
            ("糖葫芦", "糖葫芦(26部)"),
            ("九烟桃桃", "九烟桃桃(26部)"),
            ("Ellie", "Ellie(26部)"),
            ("妹姬", "妹姬(26部)"),
            ("姨甥恋", "姨甥恋(26部)"),
            ("斯文禽兽", "斯文禽兽(26部)"),
            ("苡若", "苡若(26部)"),
            ("寻小小", "寻小小(26部)"),
            ("白晶晶", "白晶晶(26部)"),
            ("捏面人啾啾", "捏面人啾啾(25部)"),
            ("Eva", "Eva(25部)"),
            ("金童钟", "金童钟(25部)"),
            ("星野兔", "星野兔(25部)"),
            ("张芸熙", "张芸熙(25部)"),
            ("艾嫣", "艾嫣(24部)"),
            ("秋元今", "秋元今(24部)"),
            ("梁幂", "梁幂(24部)"),
            ("仙儿媛", "仙儿媛(24部)"),
            ("虚焦大王", "虚焦大王(23部)"),
            ("喵叽小糯", "喵叽小糯(23部)"),
            ("果儿", "果儿(23部)"),
            ("xx君", "xx君(23部)"),
            ("天堂", "天堂(23部)"),
            ("王安全", "王安全(23部)"),
            ("美酱", "美酱(23部)"),
            ("玖玖", "玖玖(23部)"),
            ("白靖寒", "白靖寒(23部)"),
            ("刘玥", "刘玥(23部)"),
            ("艾玛", "艾玛(23部)"),
            ("jklove", "jklove(22部)"),
            ("妳的教练", "妳的教练(22部)"),
            ("普朗克", "普朗克(22部)"),
            ("流泪番茄", "流泪番茄(22部)"),
            ("小二先生", "小二先生(22部)"),
            ("大汉刘备", "大汉刘备(22部)"),
            ("舒可芯", "舒可芯(22部)"),
            ("娃娃", "娃娃(22部)"),
            ("袁子仪", "袁子仪(22部)"),
            ("MacyChan", "MacyChan(21部)"),
            ("小羊爱吃草", "小羊爱吃草(21部)"),
            ("GrapeeSoda", "GrapeeSoda(21部)"),
            ("咪Show", "咪Show(21部)"),
            ("NTR重度控", "NTR重度控(21部)"),
            ("派崔克", "派崔克(21部)"),
            ("燕姐", "燕姐(21部)"),
            ("糯米宝宝", "糯米宝宝(21部)"),
            ("小艾", "小艾(21部)"),
            ("温芮欣", "温芮欣(21部)"),
            ("林嫣", "林嫣(21部)"),
            ("多乙", "多乙(21部)"),
            ("吴芳宜", "吴芳宜(21部)"),
            ("夜夜", "夜夜(21部)"),
            ("耶稣", "耶稣(20部)"),
            ("嫩小兔", "嫩小兔(20部)"),
            ("圣诞老人", "圣诞老人(20部)"),
            ("巨乳e嫂", "巨乳e嫂(20部)"),
            ("工藤静香", "工藤静香(20部)"),
            ("空虚猫", "空虚猫(20部)"),
            ("派大星", "派大星(20部)"),
            ("kitty", "kitty(20部)"),
            ("欧阳克", "欧阳克(20部)"),
            ("花花", "花花(20部)"),
            ("国大夫妇", "国大夫妇(20部)"),
            ("韩国骚妻", "韩国骚妻(20部)"),
        ]
        self.filterSpecs = {
            "nav_media": ("tag", "传媒", self.mediaOpts, ""),
            "nav_cloth": ("tag", "服装", self.clothOpts, "旗袍"),
            "nav_role": ("tag", "角色", self.roleOpts, ""),
            "nav_actress": ("actress", "演员", self.actressOpts, "ai短剧")
        }

    def init(self, extend=""):
        if isinstance(extend, dict):
            self.options = extend
        elif extend:
            text = str(extend).strip()
            if text.startswith("http"):
                self.options = {"host": text}
            else:
                try:
                    parsed = json.loads(text)
                    self.options = parsed if isinstance(parsed, dict) else {}
                except Exception:
                    self.options = {}
        host = str(self.options.get("host") or "").strip()
        if host.startswith("http"):
            self.siteUrl = host.rstrip("/")
        return None

    def isVideoFormat(self, url):
        path = urlsplit(str(url or "")).path.lower()
        return path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".mp3", ".m4a", ".aac"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _fetch_api(self, path):
        url = self.siteUrl + "/api" + path
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate"
        }
        for attempt in range(2):
            try:
                resp = self.net.req(url, {"headers": headers, "timeout": TIMEOUT_MS, "buffer": 3})
            except Exception:
                if attempt == 0:
                    continue
                return None
            if resp.get("error"):
                if attempt == 0:
                    continue
                return None
            if not 200 <= resp.get("code", 0) < 300:
                if attempt == 0:
                    continue
                return None
            raw = resp.get("content") or b""
            if isinstance(raw, str):
                raw = raw.encode("utf-8", "ignore")
            resp_headers = resp.get("headers") or {}
            enc = ""
            if isinstance(resp_headers, dict):
                enc = resp_headers.get("Content-Encoding") or resp_headers.get("content-encoding") or ""
            decode_failed = False
            if raw.startswith(b"\x1f\x8b") or enc == "gzip":
                try:
                    raw = gzip.decompress(raw)
                except Exception:
                    decode_failed = True
            elif enc == "deflate":
                try:
                    raw = zlib.decompress(raw)
                except Exception:
                    try:
                        raw = zlib.decompress(raw, -zlib.MAX_WBITS)
                    except Exception:
                        decode_failed = True
            if decode_failed:
                if attempt == 0:
                    continue
                return None
            try:
                text = raw.decode("utf-8")
            except Exception:
                text = raw.decode("utf-8", errors="ignore")
            return self._decode_envelope(text)
        return None

    def _decode_envelope(self, text):
        try:
            env = json.loads(text)
        except Exception:
            return None
        if not isinstance(env, dict):
            return None
        try:
            code = int(env.get("code"))
        except Exception:
            return None
        if code != 200:
            return None
        data = env.get("data")
        if not isinstance(data, str):
            return None
        try:
            decoded = base64.b64decode(data)
            unq = unquote(decoded.decode("utf-8", "replace"))
            parsed = json.loads(unq)
        except Exception:
            return None
        if isinstance(parsed, (dict, list)):
            return parsed
        return None

    def _fold(self, value):
        return re.sub(r"\s+", " ", str(value or "")).strip()

    def _clean(self, value):
        text = re.sub(r"<[^>]+>", "", str(value or ""))
        text = text.replace("&nbsp;", " ").replace("&#39;", "'").replace("&amp;", "&")
        text = text.replace("&quot;", '"').replace("&lt;", "<").replace("&gt;", ">")
        return re.sub(r"\s+", " ", text).strip()

    def _summary_banned(self, text):
        compact = re.sub(r"\s+", "", str(text or ""))
        if "导演" in compact:
            return True
        if "已为您解析汇聚" in compact:
            return True
        if "解析汇聚" in compact:
            return True
        if re.search(r"共\d+(集|首|部|个|条|片段)", compact):
            return True
        return False

    def _intro_body(self, desc):
        if desc is None:
            return ""
        raw = str(desc)
        raw = raw.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
        raw = re.sub(r"</p\s*>", "\n", raw, flags=re.I)
        kept = []
        for line in raw.split("\n"):
            cleaned = self._clean(line)
            if not cleaned:
                continue
            if re.fullmatch(r"[━\-_=~]+", cleaned):
                continue
            if self._summary_banned(cleaned):
                continue
            kept.append(cleaned)
        if not kept:
            return ""
        body = self._fold(" ".join(kept))
        if body in ("暂无剧情简介", "暂无简介，敬请期待", "暂无简介", "暂无介绍"):
            return ""
        if not body or self._summary_banned(body):
            return ""
        return body

    def _purify_field(self, value):
        text = self._clean(value)
        text = text.replace("导演", "")
        text = text.replace("已为您解析汇聚", "")
        text = text.replace("解析汇聚", "")
        text = self._fold(text)
        return text.strip(" ·、，,：:;；")

    def _structured_body(self, title, tag_names, code, related_names):
        parts = []
        title_value = self._purify_field(title)
        if title_value:
            parts.append("标题：%s" % title_value)
        cats = []
        for tag in tag_names:
            value = self._purify_field(tag)
            if value and value not in cats:
                cats.append(value)
        if cats:
            parts.append("分类：%s" % "、".join(cats))
        parts.append("片源：%s" % self.lineName)
        code_value = self._purify_field(code)
        if code_value:
            parts.append("编号：%s" % code_value)
        related = []
        for name in related_names[:6]:
            value = self._purify_field(name)
            if value:
                related.append(value)
        if related:
            parts.append("相关推荐：%s" % "、".join(related))
        if not parts:
            return ""
        body = self._fold(" · ".join(parts))
        if not body or self._summary_banned(body):
            return ""
        return body

    def _brand_block(self):
        rule = ""
        for _ in range(28):
            rule += "━"
        return [
            "影视交流群: @channel",
            "当前主站: %s" % self.siteUrl,
            rule
        ]

    def _is_ai_drama(self, item):
        tags = item.get("tags") if isinstance(item.get("tags"), list) else []
        for tag in tags:
            if isinstance(tag, dict) and (tag.get("name_code") == "ai-短剧" or tag.get("name") == "AI短剧"):
                return True
        return False

    def _format_cards(self, lst):
        items = []
        if not isinstance(lst, list):
            return items
        for entry in lst:
            if not isinstance(entry, dict):
                continue
            code = str(entry.get("title_code") or entry.get("id") or "").strip()
            title = self._clean(entry.get("title_zh") or entry.get("title") or "")
            if not title or not code:
                continue
            meta = "无码" if entry.get("is_uncensored") else "高清"
            ratio = 0.75 if self._is_ai_drama(entry) else 1.78
            items.append({
                "vod_id": code,
                "vod_name": title,
                "vod_pic": str(entry.get("cover") or "").strip(),
                "vod_remarks": format_remarks(self.brandName, meta),
                "style": {"type": "rect", "ratio": ratio}
            })
        return items

    def _category_path(self, tid, page, ext):
        if tid == "latest":
            return "/movies?page_no=%s&page_size=%s&sort_by=updated_at&sort_order=desc" % (page, PAGE_SIZE)
        if tid == "home":
            return "/movies?page_no=%s&page_size=%s&is_home=1" % (page, PAGE_SIZE)
        if tid == "nav_ai":
            return "/movies?page_no=%s&page_size=%s&tag_code=ai-%%E7%%9F%%AD%%E5%%89%%A7" % (page, PAGE_SIZE)
        if tid == "nav_actress":
            actress_val = str(ext.get("actress") or "").strip() or "ai短剧"
            return "/movies?page_no=%s&page_size=%s&actress_code=%s" % (page, PAGE_SIZE, quote(actress_val, safe="-_.!~*'()"))
        if tid in ("nav_media", "nav_cloth", "nav_role"):
            tag_val = str(ext.get("tag") or "").strip()
            if not tag_val and tid == "nav_cloth":
                tag_val = "旗袍"
            if tag_val:
                return "/movies?page_no=%s&page_size=%s&tag_code=%s" % (page, PAGE_SIZE, quote(tag_val, safe="-_.!~*'()"))
            return "/movies?page_no=%s&page_size=%s&sort_by=updated_at&sort_order=desc" % (page, PAGE_SIZE)
        return "/movies?page_no=%s&page_size=%s&sort_by=updated_at&sort_order=desc" % (page, PAGE_SIZE)

    def _page_num(self, pg):
        try:
            page = int(pg)
        except Exception:
            page = 1
        if page < 1:
            page = 1
        return page

    def _precise_int(self, value):
        if isinstance(value, bool):
            return 0
        try:
            return int(value)
        except Exception:
            return 0

    def _page_result(self, data, items, page):
        if not items:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        total = 0
        pagecount = 0
        if isinstance(data, dict):
            total = self._precise_int(data.get("total"))
            pagecount = self._precise_int(data.get("pagecount"))
            if pagecount <= 0:
                pagecount = self._precise_int(data.get("total_pages"))
        if total < 0:
            total = 0
        if pagecount <= 0 and total > 0:
            pagecount = (total + PAGE_SIZE - 1) // PAGE_SIZE
        if pagecount <= 0:
            pagecount = page + 1
        if pagecount < page:
            pagecount = page
        return {"list": items, "page": page, "pagecount": pagecount, "limit": PAGE_SIZE, "total": total}

    def homeContent(self, filter):
        result = {"class": [dict(item) for item in self.classes]}
        if filter:
            filters = {}
            for item in self.classes:
                spec = self.filterSpecs.get(item["type_id"])
                if not spec:
                    continue
                key, label, opts, init_value = spec
                rows = [{
                    "key": key,
                    "name": label,
                    "init": init_value,
                    "value": [{"n": name, "v": value} for value, name in opts]
                }]
                filters[item["type_id"]] = rows
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        data = self._fetch_api(self._category_path("latest", 1, {}))
        items = self._format_cards(data.get("list") if isinstance(data, dict) else None)
        return {"list": items[:18]}

    def categoryContent(self, tid, pg, filter, extend):
        page = self._page_num(pg)
        ext = extend if isinstance(extend, dict) else {}
        data = self._fetch_api(self._category_path(str(tid or "latest"), page, ext))
        items = self._format_cards(data.get("list") if isinstance(data, dict) else None)
        return self._page_result(data, items, page)

    def searchContent(self, key, quick, pg="1"):
        page = self._page_num(pg)
        keyword = str(key or "").strip()
        if not keyword:
            return {"list": [], "page": page, "pagecount": 1, "limit": PAGE_SIZE, "total": 0}
        path = "/movies/search?keyword=%s&page_no=%s&page_size=%s" % (quote(keyword, safe="-_.!~*'()"), page, PAGE_SIZE)
        data = self._fetch_api(path)
        items = self._format_cards(data.get("list") if isinstance(data, dict) else None)
        return self._page_result(data, items, page)

    def _detail(self, video_id):
        code = str(video_id or "").strip()
        if not code:
            raise ValueError("empty video id")
        data = self._fetch_api("/movies/" + quote(code, safe=""))
        if data is None:
            raise RuntimeError("详情请求失败")
        if not isinstance(data, dict) or not data.get("title"):
            raise ValueError("未找到该视频")
        title = self._clean(data.get("title_zh") or data.get("title") or "")
        if not title:
            raise ValueError("未找到该视频")
        cover = str(data.get("cover") or "").strip()
        episodes = []
        videos = data.get("videos") if isinstance(data.get("videos"), list) else []
        for index, entry in enumerate(videos):
            if not isinstance(entry, dict):
                continue
            play_value = str(entry.get("value") or "").strip()
            if not play_value:
                continue
            ep_name = self._fold(entry.get("label") or "")
            ep_name = ep_name.replace("$", "").replace("#", "").strip()
            if not ep_name:
                ep_name = "正片 %02d" % (index + 1)
            val = json.dumps({"playUrl": play_value}, ensure_ascii=False)
            episodes.append("%s$%s" % (ep_name, val))
        if not episodes:
            raise ValueError("该视频暂无可播放线路")
        tag_names = []
        tags = data.get("tags") if isinstance(data.get("tags"), list) else []
        for tag in tags:
            if isinstance(tag, dict) and tag.get("name_zh"):
                name = self._clean(tag.get("name_zh"))
                if name and name not in tag_names:
                    tag_names.append(name)
        body = self._intro_body(data.get("desc") or data.get("desc_zh") or data.get("intro") or "")
        if not body:
            body = self._structured_body(title, tag_names, code, [])
        lines = self._brand_block()
        if body:
            lines.append(body)
        meta = "无码" if data.get("is_uncensored") else "高清"
        ratio = 0.75 if self._is_ai_drama(data) else 1.78
        vod = {
            "vod_id": code,
            "vod_name": title,
            "vod_pic": cover,
            "vod_bg": cover,
            "vod_background": cover,
            "vod_banner": cover,
            "vod_remarks": format_remarks(self.brandName, meta),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": "\n".join(lines),
            "vod_play_from": self.lineName,
            "vod_play_url": "#".join(episodes),
            "style": {"type": "rect", "ratio": ratio}
        }
        if tag_names:
            joined = ",".join(tag_names)
            vod["vod_class"] = joined
            vod["vod_tag"] = joined
        return {"list": [vod]}

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        try:
            responses = [self._detail(video_id) for video_id in ids]
        except Exception as e:
            return {"list": [], "msg": str(e)}
        merged = []
        for response in responses:
            merged.extend(response.get("list", []))
        result = dict(responses[0])
        result["list"] = merged
        return result

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        play_url = ""
        raw_id = str(id or "").strip()
        try:
            parsed = json.loads(raw_id)
            if isinstance(parsed, dict):
                play_url = str(parsed.get("playUrl") or "").strip()
        except Exception:
            play_url = ""
        if not play_url and raw_id.startswith("http"):
            play_url = raw_id
        headers = {"User-Agent": self._ua}
        if play_url:
            host_part = re.sub(r"^https?://", "", self.siteUrl)
            if "avgc9.store" in play_url or (host_part and host_part in play_url):
                headers["Referer"] = self.siteUrl + "/"
        if play_url.startswith("http"):
            result = {"parse": 0, "url": play_url, "header": headers}
            path = urlsplit(play_url).path.lower()
            known = path.endswith((".m3u8", ".mpd", ".mp4", ".mkv", ".flv", ".ts", ".mp3", ".m4a", ".aac"))
            if not known:
                result["format"] = "hls"
            return result
        return {"parse": 0, "url": "", "header": headers, "msg": "播放参数无效"}

    def action(self, action):
        return {"msg": "ok"}

    def liveContent(self, url=""):
        return ""

    def proxy(self, params):
        return [404, "text/plain; charset=utf-8", "Proxy not configured"]

