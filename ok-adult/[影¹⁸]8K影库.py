# -*- coding: utf-8 -*-
# 8k影库 - TVBox / FongMi Python 爬虫
# 站点: https://8kyingku4472314.buzz/
import re
import time
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, unquote, urljoin

sys.path.append("..")
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider:
        def fetch(self, url, headers=None, timeout=15):
            import urllib.request
            class R:
                text = ""
                status_code = 0
                content = b""
            try:
                req = urllib.request.Request(url, headers=headers or {})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    data = resp.read()
                    r = R()
                    r.status_code = resp.status
                    r.content = data
                    r.text = data.decode("utf-8", "ignore")
                    return r
            except Exception:
                return R()


class Spider(BaseSpider):
    name = "8k影库"

    HOSTS = [
        "https://8kyingku4472314.buzz",
        "https://8kyingku.buzz",
    ]
    host = HOSTS[0]

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }

    CATE = [
        ("日韩系列", "952"),
        ("日本有码", "948"),
        ("日本无码", "947"),
        ("步兵无码", "954"),
        ("日本素人", "950"),
        ("日韩无码", "839"),
        ("日韩精品", "847"),
        ("无码专区", "925"),
        ("有码专区", "926"),
        ("日本-高清有码", "1082"),
        ("日本-无码流出", "1081"),
        ("日本-中文字幕", "1080"),
        ("番号大全", "911"),
        ("热门视频", "912"),
        ("欧美巨屌", "953"),
        ("欧美", "941"),
        ("国产精品", "938"),
        ("国产传媒", "956"),
        ("华语AV", "939"),
        ("91精选", "913"),
        ("91原创", "872"),
        ("精选传媒", "957"),
        ("杏吧资源", "1192"),
        ("大奶资源", "1257"),
        ("玉兔资源", "1220"),
        ("精品资源", "822"),
        ("大众精品", "910"),
        ("网曝黑料", "441"),
        ("黑料仓库", "963"),
        ("黑料吃瓜", "940"),
        ("热点专题", "955"),
        ("特殊资源", "1138"),
        ("少女仓库", "1052"),
        ("AI成人", "1262"),
        ("主播网红", "949"),
        ("探花", "946"),
        ("学生", "944"),
        ("禁漫", "942"),
        ("最近更新", "871"),
        ("本月最热", "870"),
        ("收藏最多", "869"),
        ("最近加精", "868"),
    ]

    # 分类备用 type_id（主 id 空数据/限流时切换）
    TYPE_FALLBACK = {
        "952": ["952", "847", "1158"],          # 日韩系列
        "948": ["948", "429", "1198", "926"],   # 日本有码
        "947": ["947", "430", "1199", "925"],   # 日本无码
        "954": ["954", "839", "1081", "925"],   # 步兵无码
        "911": ["911", "912"],
        "938": ["938", "922", "842"],
    }

    # 分类目录：站点全部分类（全部放在此文件夹下）
    CATALOG = [
        ("站内频道", [
            ("AI成人", "1262"),
            ("国产传媒", "956"),
            ("精品资源", "822"),
            ("大众精品", "910"),
            ("番号大全", "911"),
            ("热门视频", "912"),
            ("黑料仓库", "963"),
            ("玉兔资源", "1220"),
            ("91精选", "913"),
            ("精选传媒", "957"),
            ("杏吧资源", "1192"),
            ("大奶资源", "1257"),
            ("热点专题", "955"),
            ("特殊资源", "1138"),
            ("少女仓库", "1052"),
        ]),
        ("91视频", [
            ("最近加精", "868"),
            ("收藏最多", "869"),
            ("本月最热", "870"),
            ("最近更新", "871"),
            ("91原创", "872"),
        ]),
        ("精选传媒", [
            ("日韩系列", "952"),
            ("欧美巨屌", "953"),
            ("步兵无码", "954"),
        ]),
        ("热点专题", [
            ("国产精品", "938"),
            ("华语AV", "939"),
            ("黑料吃瓜", "940"),
            ("欧美", "941"),
            ("禁漫", "942"),
            ("学生", "944"),
            ("探花", "946"),
            ("日本无码", "947"),
            ("日本有码", "948"),
            ("主播网红", "949"),
            ("日本素人", "950"),
        ]),
        ("网曝黑料", [
            ("国产视频", "426"),
            ("中文字幕", "427"),
            ("国产传媒", "428"),
            ("日本有码", "429"),
            ("日本无码", "430"),
            ("欧美无码", "431"),
            ("制服诱惑", "433"),
            ("国产主播", "434"),
            ("激情动漫", "435"),
            ("明星换脸", "436"),
            ("抖阴视频", "437"),
            ("女优明星", "438"),
            ("网曝黑料", "441"),
            ("伦理三级", "443"),
            ("AV解说", "444"),
            ("SM调教", "445"),
            ("萝莉少女", "446"),
            ("极品媚黑", "447"),
            ("女同性恋", "448"),
            ("网红头条", "449"),
            ("人妖系列", "451"),
            ("韩国主播", "452"),
            ("VR视角", "453"),
        ]),
        ("少女资源", [
            ("网红主播", "919"),
            ("偷拍自拍", "920"),
            ("麻豆原创", "921"),
            ("国产精品", "922"),
            ("名人明星", "923"),
            ("网曝门事件", "924"),
            ("无码专区", "925"),
            ("有码专区", "926"),
            ("福利姬", "927"),
            ("娇妻素人", "928"),
            ("强奸乱伦", "929"),
            ("制服职场", "930"),
            ("国模私拍", "931"),
            ("抖阴视频", "932"),
            ("狼友探花", "933"),
            ("香港伦理", "934"),
            ("欧美其他", "935"),
            ("卡通动漫", "936"),
        ]),
        ("精品资源", [
            ("亚洲情色", "783"),
            ("国产主播", "784"),
            ("国产自拍", "785"),
            ("无码专区", "786"),
            ("欧美性爱", "787"),
            ("熟女人妻", "788"),
            ("强奸乱伦", "789"),
            ("巨乳美乳", "790"),
            ("中文字幕", "791"),
            ("制服诱惑", "792"),
            ("女同性恋", "793"),
            ("卡通动画", "794"),
            ("视频伦理", "795"),
            ("少女萝莉", "796"),
            ("重口色情", "797"),
            ("人兽性交", "798"),
            ("福利姬", "799"),
        ]),
        ("国产传媒", [
            ("国产传媒", "917"),
            ("国产视频", "918"),
        ]),
        ("特殊资源", [
            ("中文传媒", "1062"),
            ("国产", "1063"),
            ("欧美AV", "1064"),
            ("日本AV", "1065"),
            ("传媒-麻豆传媒", "1066"),
            ("传媒-精东影业", "1067"),
            ("传媒-蜜桃传媒", "1068"),
            ("传媒-果冻传媒", "1069"),
            ("传媒-星空无限传媒", "1070"),
            ("传媒-SA国际传媒", "1071"),
            ("传媒-性视界传媒", "1072"),
            ("国产-自拍", "1073"),
            ("国产-偷拍", "1074"),
            ("国产-探花", "1075"),
            ("国产-主播", "1076"),
            ("传媒-天美传媒", "1077"),
            ("欧美-高清无码", "1078"),
            ("欧美-高清有码", "1079"),
            ("日本-中文字幕", "1080"),
            ("日本-无码流出", "1081"),
            ("日本-高清有码", "1082"),
            ("传媒-皇家华人", "1083"),
            ("欧美-中文字幕", "1084"),
            ("明星网黄", "1085"),
            ("刘玥", "1086"),
            ("玩偶姐姐", "1087"),
            ("动漫", "1088"),
            ("台湾粉红兔", "1089"),
            ("吃瓜黑料", "1090"),
            ("变态暗网", "1091"),
            ("小众口味", "1092"),
            ("男同", "1093"),
            ("小众女同", "1094"),
            ("TS人妖", "1095"),
            ("传媒-扣扣传媒", "1096"),
            ("恐怖色情", "1097"),
            ("人兽杂交", "1098"),
            ("迷奸强奸", "1099"),
            ("重口味", "1100"),
            ("传媒-91传媒", "1101"),
            ("传媒-杏吧传媒", "1102"),
            ("传媒-起点传媒", "1103"),
            ("传媒-CCAV成人头条", "1104"),
            ("传媒-渡边传媒", "1105"),
            ("传媒-辣椒原创", "1106"),
            ("传媒-红斯灯影像", "1107"),
            ("传媒-情欲国潮", "1108"),
            ("传媒-糖心传媒", "1109"),
            ("传媒-乐播传媒", "1110"),
            ("传媒-葫芦影业", "1111"),
            ("传媒-其他传媒", "1112"),
            ("伦理道德", "1113"),
            ("热门大瓜", "1114"),
            ("学生校园", "1115"),
            ("裸贷黑料", "1117"),
            ("白虎萌妹", "1118"),
            ("国产-节目企划", "1119"),
            ("动漫-黄漫", "1120"),
            ("动漫-里番中字", "1121"),
            ("AV解说", "1122"),
            ("水果派", "1123"),
            ("短视频", "1124"),
            ("SM虐待", "1125"),
            ("NTR 绿帽", "1126"),
            ("国产-网红", "1127"),
            ("国产-户外", "1128"),
            ("国产-吃瓜", "1129"),
            ("AI换脸", "1130"),
            ("重口味", "1131"),
            ("日本-东京热", "1132"),
            ("日本-一本道", "1133"),
            ("国产-台湾JVID", "1134"),
            ("韩国AV", "1135"),
            ("韩国-主播", "1136"),
            ("日本-素人", "1137"),
        ]),
        ("番号大全", [
            ("制服丝袜", "823"),
            ("群交淫乱", "824"),
            ("无码专区", "825"),
            ("偷拍自拍", "826"),
            ("卡通动漫", "827"),
            ("中文字幕", "828"),
            ("欧美性爱", "829"),
            ("巨乳美乳", "830"),
            ("国产裸聊", "831"),
            ("国产自拍", "832"),
            ("国产盗摄", "833"),
            ("伦理三级", "834"),
            ("女同性恋", "835"),
            ("少女萝莉", "836"),
            ("人妖系列", "837"),
            ("虚拟VR", "838"),
        ]),
        ("大众精品", [
            ("国产情色", "800"),
            ("日本无码", "801"),
            ("AV明星", "802"),
            ("中文字幕", "803"),
            ("网红主播", "804"),
            ("成人动漫", "805"),
            ("欧美情色", "806"),
            ("国模私拍", "807"),
            ("长腿丝袜", "808"),
            ("邻家人妻", "809"),
            ("韩国伦理", "810"),
            ("香港伦理", "811"),
            ("精品推荐", "812"),
            ("原纱央莉", "813"),
            ("柚木TINA", "814"),
            ("大桥未久", "815"),
            ("AV明星1", "816"),
            ("仁科百华", "817"),
            ("天海翼", "818"),
            ("小川阿佐美", "819"),
            ("三上悠亚", "820"),
            ("长泽梓", "821"),
        ]),
        ("热门视频", [
            ("日韩无码", "839"),
            ("强奸乱伦", "840"),
            ("欧美精品", "841"),
            ("国产精品", "842"),
            ("人妻系列", "843"),
            ("中文字幕", "844"),
            ("动漫精品", "845"),
            ("伦理影片", "846"),
            ("日韩精品", "847"),
            ("制服诱惑", "848"),
            ("自拍偷拍", "849"),
            ("AV明星", "850"),
            ("3P合辑", "851"),
            ("巨乳系列", "852"),
            ("颜射系列", "853"),
            ("口交视频", "854"),
            ("自慰系列", "855"),
            ("SM重味", "856"),
            ("教师学生", "857"),
            ("大秀视频", "858"),
            ("柚木TINA", "859"),
            ("原纱央莉", "860"),
            ("大桥未久", "861"),
            ("AV明星1", "862"),
            ("仁科百华", "863"),
            ("天海翼", "864"),
            ("小川阿佐美", "865"),
            ("三上悠亚", "866"),
            ("长泽梓", "867"),
        ]),
        ("大奶资源", [
            ("精品推荐", "1225"),
            ("国产主播", "1226"),
            ("国产乱伦", "1227"),
            ("自拍偷拍", "1228"),
            ("制服丝袜", "1229"),
            ("网曝事件", "1230"),
            ("传媒探花", "1231"),
            ("清纯学生", "1232"),
            ("A V 解说", "1233"),
            ("淫妻作乐", "1234"),
            ("港台辣妹", "1235"),
            ("足浴撩妹", "1236"),
            ("反差母狗", "1237"),
            ("A I 换脸", "1238"),
            ("V R 视角", "1239"),
            ("重口性癖", "1240"),
            ("制服诱惑", "1241"),
            ("丝袜美腿", "1242"),
            ("中文字幕", "1243"),
            ("无码流出", "1244"),
            ("多人群交", "1245"),
            ("凌辱快感", "1246"),
            ("角色剧情", "1247"),
            ("韩国三级", "1249"),
            ("欧美激情", "1250"),
            ("人妻熟女", "1251"),
            ("主奴调教", "1252"),
            ("动漫卡通", "1253"),
            ("变性伪娘", "1254"),
            ("女同性恋", "1255"),
            ("野外露出", "1256"),
        ]),
        ("杏吧资源", [
            ("日韩无码", "1156"),
            ("国产主播", "1157"),
            ("日韩精品", "1158"),
            ("欧美劲爆", "1159"),
            ("成人动漫", "1160"),
            ("自拍偷拍", "1161"),
            ("伦理影片", "1162"),
            ("中文字幕", "1163"),
            ("人妻系列", "1164"),
            ("制服诱惑", "1165"),
            ("强奸乱伦", "1166"),
            ("AV明星", "1167"),
            ("SM重味", "1168"),
            ("巨乳尤物", "1169"),
            ("颜射系列", "1170"),
            ("口交视频", "1171"),
            ("自慰系列", "1172"),
            ("教师学生", "1173"),
            ("群P换妻", "1174"),
            ("AI换脸", "1175"),
            ("AV解说", "1176"),
            ("吃瓜黑料", "1177"),
            ("酒店探花", "1178"),
            ("直播裸聊", "1179"),
            ("反差母狗", "1180"),
            ("颜值正义", "1181"),
            ("熟女少妇", "1182"),
            ("人兽乱交", "1183"),
            ("国产传媒", "1184"),
            ("野战车震", "1185"),
            ("SM调教", "1186"),
            ("家庭乱伦", "1187"),
            ("百合女同", "1188"),
            ("学生空姐", "1189"),
            ("撸管必看", "1190"),
            ("偷情少妇", "1191"),
        ]),
        ("玉兔资源", [
            ("精品推荐", "1195"),
            ("国产精品", "1196"),
            ("主播秀色", "1197"),
            ("日本有码", "1198"),
            ("日本无码", "1199"),
            ("中文字幕", "1200"),
            ("童颜巨乳", "1201"),
            ("性感人妻", "1202"),
            ("欧美情色", "1204"),
            ("三级伦理", "1205"),
            ("卡通动漫", "1206"),
            ("丝袜OL", "1207"),
            ("自拍偷拍", "1208"),
            ("日本片商", "1209"),
            ("剧情介绍", "1210"),
            ("网曝系列", "1211"),
            ("麻豆传媒", "1212"),
            ("明星换脸", "1213"),
            ("国产乱伦", "1214"),
            ("国产丝袜", "1215"),
            ("国产SM", "1216"),
            ("国产人妻", "1217"),
            ("探花嫖娼", "1218"),
            ("同性恋", "1219"),
        ]),
    ]

    ACTRESS = [
        "波多野结衣", "三上悠亚", "桃乃木香奈", "桥本有菜", "深田咏美", "明日花绮罗",
        "佐山爱", "天海翼", "大槻响", "希岛爱理", "河北彩花", "美谷朱里", "神宫寺奈绪",
        "石川澪", "小花暖", "美园和花", "木下日葵", "松本一香", "沙月芽衣", "新村晶",
        "樱空桃", "森日向子", "浜崎真绪", "伊藤舞雪", "天使萌", "乙爱丽丝", "本庄铃",
        "加美杏奈", "水卜樱", "凉森玲梦", "七泽米亚", "白石茉莉奈", "相泽南", "山岸逢花",
        "君岛美绪", "友田彩也香", "橘玛丽", "美乃雀", "椿莉香", "八木奈奈", "宫下玲奈",
        "铃村爱里", "五日市芽依", "小野六花", "三宫椿", "安斋拉拉", "彩美旬果", "希崎杰西卡",
        "吉高宁宁", "唯井真寻", "枫凯伦", "架乃由罗", "梦乃爱华", "小宵虎南", "葵伊吹",
        "未步奈奈", "天马唯", "美之岛惠理", "清宫仁爱", "金松季步", "恋渊桃奈", "仲村美羽",
        "二叶艾玛", "宫西光", "夏川步美", "小仓由菜", "胡桃樱", "羽咲美晴", "水川蓳",
        "姬咲华", "神木丽", "藤森里穗", "柏木小夏", "东条夏", "初川南", "西宫梦",
        "美咲佳奈", "仓本堇", "白桃花", "通野未帆", "皆月光", "有坂深雪", "夏目彩春",
        "田中宁宁", "椎名空", "星宫一花", "小岛南", "白峰美羽", "花狩舞", "纱仓真菜",
        "友田真希", "岬奈奈美", "七森莉莉", "新井里真", "日下部加奈", "吉根柚莉爱",
        "小松杏", "水川润", "石原希望", "河合明日菜", "夕美紫苑", "由爱可奈", "miru",
        "大浦真奈美", "末广纯", "玉城夏帆", "佐佐木明希", "白木优子", "风间由美",
        "春阳萌花", "希咲那奈", "美丘里美", "水端麻美", "高濑里奈", "藤环奈", "小坂日葵",
        "上坂芽衣", "星乃夏月", "鹫尾芽衣", "山手梨爱", "三岳优奈", "双叶胡桃",
        "户田真琴", "妃光莉", "宫岛芽衣", "广濑里绪菜", "黑岛玲衣", "爱弓凉",
        "夕季千岁", "栗山莉绪", "中城葵", "乃木萤", "弓乃凛梦", "松本梨穗",
        "河北彩伽", "木下莉莉子", "佐仓若菜", "椎名心春", "滨边志穗", "酒井莉乃",
        "百田光希", "蓝芽瑞希", "八挂海", "日向真凛", "本乡爱", "初音实",
    ]

    DEFAULT_PIC = (
        "https://img02.sogoucdn.com/app/a/100520093/"
        "d71a6360ba8601ff-07d87d56d0ad1ec6-6260cb8e6440af8daf2d5af20186a757.jpg"
    )

    def init(self, extend=""):
        self.host = self.HOSTS[0]
        self._pick_host()

    def getName(self):
        return self.name

    def isVideoFormat(self, url):
        u = (url or "").lower()
        return any(x in u for x in (".m3u8", ".mp4", ".flv", ".mkv", ".ts"))

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass

    def homeContent(self, filter):
        # 首页只留两个目录：子分类都在「分类目录」文件夹里
        classes = [
            {"type_name": "分类目录", "type_id": "catalog"},
            {"type_name": "女优分类", "type_id": "actress"},
        ]
        return {"class": classes, "filters": {}}

    def homeVideoContent(self):
        try:
            html = self._get("/video/type/871.html")
            return {"list": self._parse_list(html)}
        except Exception:
            return {"list": []}

    def categoryContent(self, tid, pg, filter, extend):
        pg = str(pg or "1")
        page_num = int(pg) if pg.isdigit() else 1
        try:
            tid = str(tid).strip()

            # —— 分类目录：文件夹里放全部子分类（不出现在首页分类栏）——
            if tid == "catalog":
                folders = []
                seen = set()
                for gname, items in self.CATALOG:
                    for name, cid in items:
                        cid = str(cid)
                        if cid in seen:
                            continue
                        seen.add(cid)
                        folders.append({
                            "vod_id": cid,
                            "vod_name": name,
                            "vod_pic": self.DEFAULT_PIC,
                            "vod_remarks": gname,
                            "vod_tag": "folder",
                        })
                return {
                    "list": folders,
                    "page": 1,
                    "pagecount": 1,
                    "limit": len(folders),
                    "total": len(folders),
                }

            if tid == "actress":
                folders = []
                for name in self.ACTRESS:
                    folders.append({
                        "vod_id": "s:" + name,
                        "vod_name": name,
                        "vod_pic": self.DEFAULT_PIC,
                        "vod_remarks": "女优",
                        "vod_tag": "folder",
                    })
                return {
                    "list": folders,
                    "page": 1,
                    "pagecount": 1,
                    "limit": len(folders),
                    "total": len(folders),
                }

            if str(tid).startswith("s:"):
                key = str(tid)[2:]
                html = self._search_html(key, page_num)
                videos = self._parse_list(html)
                return {
                    "list": videos,
                    "page": page_num,
                    "pagecount": max(page_num, 50),
                    "limit": 24,
                    "total": 9999,
                }

            type_id = str(tid).strip()
            if type_id.startswith("type/"):
                type_id = type_id.split("/", 1)[1]
            # 去掉可能的后缀
            type_id = type_id.split(".")[0]

            candidates = self.TYPE_FALLBACK.get(type_id, [type_id])
            if type_id not in candidates:
                candidates = [type_id] + list(candidates)

            videos, pagecount, used = [], 1, type_id
            for cid in candidates:
                html = self._get_type_page(cid, page_num)
                videos = self._parse_list(html)
                if videos:
                    used = cid
                    pagecount = self._type_pagecount(html, cid)
                    break
                # 限流/空页：稍等再试下一个备用 id
                time.sleep(0.6)

            return {
                "list": videos,
                "page": page_num,
                "pagecount": max(pagecount, 1),
                "limit": 24,
                "total": max(pagecount, 1) * 24,
            }
        except Exception:
            return {"list": [], "page": page_num, "pagecount": 1, "limit": 24, "total": 0}

    def searchContent(self, key, quick, pg="1"):
        pg = str(pg or "1")
        page_num = int(pg) if pg.isdigit() else 1
        try:
            html = self._search_html(key, page_num)
            return {
                "list": self._parse_list(html),
                "page": page_num,
                "pagecount": 50,
                "limit": 24,
                "total": 9999,
            }
        except Exception:
            return {"list": []}

    def detailContent(self, ids):
        raw = (ids[0] if ids else "") or ""
        try:
            url, vid = self._normalize_info_url(raw)
            html = self._get(self._path(url))
            if len(html) < 800:
                html = self.fetch(url, headers={**self.headers, "Referer": self.host + "/"}).text

            title = self._re(r"<title>\s*([^｜|<]+)", html) or "未知"
            title = re.sub(r"\s*[-|].*8k.*$", "", title, flags=re.I).strip()
            pic = (
                self._re(r'<img[^>]+class="[^"]*lazy[^"]*"[^>]+src="([^"]+)"', html)
                or self._re(r'(https?://[^"\']+/vod\.jpg)', html)
                or ""
            )
            code = self._re(r"番号\s*([A-Z0-9][A-Z0-9-]+)", html) or ""
            if not vid:
                vid = self._re(r"/video/(?:info|play)/(\d+)", url) or self._re(
                    r"/video/(?:info|play)/(\d+)", html
                )

            lines, seen = [], set()
            for href, lab in re.findall(
                r"""href=['"](/video/play/\d+\.html)['"][^>]*>([^<]*)""", html, re.I
            ):
                lab = self._clean(lab)
                if not lab or lab in seen:
                    continue
                seen.add(lab)
                lines.append((lab, urljoin(self.host, href)))
            if not lines and vid:
                lines = [("高清播放", urljoin(self.host, f"/video/play/{vid}.html"))]
            if not lines:
                lines = [("在线", url)]

            play_from = "$$$".join(a for a, _ in lines)
            play_url = "$$$".join(f"{a}${b}" for a, b in lines)
            parts = [f"番号: {code}"] if code else []

            return {
                "list": [{
                    "vod_id": url,
                    "vod_name": title,
                    "vod_pic": pic,
                    "vod_content": " | ".join(parts) or title,
                    "vod_remarks": code,
                    "vod_play_from": play_from,
                    "vod_play_url": play_url,
                }]
            }
        except Exception:
            return {"list": []}

    def playerContent(self, flag, id, vipFlags):
        result = {
            "parse": 0,
            "jx": 0,
            "url": "",
            "header": {
                "User-Agent": self.headers["User-Agent"],
                "Referer": self.host + "/",
            },
        }
        try:
            play_page = id if str(id).startswith("http") else urljoin(self.host, str(id))
            if self.isVideoFormat(play_page):
                result["url"] = play_page
                return result

            html = self.fetch(
                play_page, headers={**self.headers, "Referer": self.host + "/"}
            ).text
            m3u8 = self._extract_m3u8(html)
            if m3u8:
                result["url"] = m3u8
                return result

            if "/video/info/" in play_page:
                vid = self._re(r"/video/info/(\d+)", play_page)
                if vid:
                    p2 = urljoin(self.host, f"/video/play/{vid}.html")
                    html2 = self.fetch(
                        p2, headers={**self.headers, "Referer": play_page}
                    ).text
                    m3u8 = self._extract_m3u8(html2)
                    if m3u8:
                        result["url"] = m3u8
                        return result

            result["parse"] = 1
            result["url"] = play_page
        except Exception:
            result["parse"] = 1
            result["url"] = id if str(id).startswith("http") else urljoin(self.host, str(id))
        return result

    def _search_html(self, key, page=1):
        kw = quote(str(key), safe="")
        if page <= 1:
            path = f"/video/search/{kw}.html"
        else:
            path = f"/video/search/{kw}/{page}.html"
        html = self._get(path)
        if len(html) < 1000:
            html = self._get(f"/video/tag/{kw}.html")
        return html

    def _parse_list(self, html):
        videos, seen = [], set()
        html = html or ""
        # 卡片：链接 + 标题 + 封面（间隔放宽，兼容不同 CDN 图）
        patterns = [
            r"""href=['"](/video/info/(\d+)\.html)['"][^>]*title=['"]([^'"]+)['"]"""
            r"""[\s\S]{0,1200}?<img[^>]+src=['"]([^'"]+)['"]""",
            r"""title=['"]([^'"]+)['"][^>]*href=['"](/video/info/(\d+)\.html)['"]"""
            r"""[\s\S]{0,1200}?<img[^>]+src=['"]([^'"]+)['"]""",
        ]
        for pat in patterns:
            for m in re.findall(pat, html, re.I):
                if len(m) == 4 and m[0].startswith("/video"):
                    href, _vid, title, pic = m
                elif len(m) == 4:
                    title, href, _vid, pic = m
                else:
                    continue
                full = urljoin(self.host, href)
                if full in seen:
                    continue
                seen.add(full)
                if not pic.startswith("http"):
                    pic = urljoin(self.host, pic)
                videos.append({
                    "vod_id": full,
                    "vod_name": self._clean(title),
                    "vod_pic": pic,
                    "vod_remarks": "",
                })
            if videos:
                return videos
        # 仅链接+标题
        for href, title in re.findall(
            r"""href=['"](/video/info/\d+\.html)['"][^>]*title=['"]([^'"]+)['"]""",
            html,
            re.I,
        ):
            full = urljoin(self.host, href)
            if full in seen:
                continue
            seen.add(full)
            videos.append({
                "vod_id": full,
                "vod_name": self._clean(title),
                "vod_pic": self.DEFAULT_PIC,
                "vod_remarks": "",
            })
        return videos

    def _type_pagecount(self, html, type_id):
        nums = re.findall(
            rf"/video/type/{re.escape(str(type_id))}/(\d+)\.html", html or ""
        )
        if nums:
            try:
                return max(int(x) for x in nums)
            except Exception:
                pass
        return 1

    def _extract_m3u8(self, html):
        html = html or ""
        m = re.search(r"playUrl=([^\"'\s&]+)", html, re.I)
        if m:
            u = unquote(m.group(1))
            if u.startswith("//"):
                u = "https:" + u
            if "m3u8" in u or self.isVideoFormat(u):
                return u
        m = re.search(r'"contentUrl"\s*:\s*"([^"]+)"', html)
        if m:
            u = unquote(m.group(1))
            if u.startswith("//"):
                u = "https:" + u
            if "m3u8" in u or self.isVideoFormat(u):
                return u
        m = re.search(r'(https?://[^"\'\s<>]+index\.m3u8[^"\'\s<>]*)', html, re.I)
        if m:
            return unquote(m.group(1))
        m = re.search(r'(https?://[^"\'\s<>]+\.m3u8[^"\'\s<>]*)', html, re.I)
        if m:
            return unquote(m.group(1))
        return ""

    def _normalize_info_url(self, raw):
        raw = str(raw).strip()
        if raw.startswith("http"):
            vid = self._re(r"/video/(?:info|play)/(\d+)", raw)
            if "/video/play/" in raw and vid:
                return urljoin(self.host, f"/video/info/{vid}.html"), vid
            return raw, vid
        if raw.startswith("/"):
            full = urljoin(self.host, raw)
            vid = self._re(r"/video/(?:info|play)/(\d+)", full)
            return full, vid
        vid = re.sub(r"\D", "", raw) or raw
        return urljoin(self.host, f"/video/info/{vid}.html"), vid

    def _pick_host(self):
        def check(h):
            try:
                r = self.fetch(h + "/", headers=self.headers, timeout=8)
                text = getattr(r, "text", "") or ""
                if getattr(r, "status_code", 0) == 200 and len(text) > 2000:
                    return h
            except Exception:
                pass
            return None

        with ThreadPoolExecutor(max_workers=len(self.HOSTS)) as ex:
            futs = [ex.submit(check, h) for h in self.HOSTS]
            for f in as_completed(futs):
                ok = f.result()
                if ok:
                    self.host = ok
                    return
        self.host = self.HOSTS[0]

    def _is_bad_html(self, text):
        if not text or len(text) < 800:
            return True
        head = text[:800].lower()
        if "<title>429" in head or "too many requests" in head:
            return True
        if "error 429" in head or "访问频率" in text[:2000]:
            return True
        return False

    def _get_type_page(self, type_id, page_num=1):
        type_id = str(type_id).strip()
        if page_num <= 1:
            path = f"/video/type/{type_id}.html"
        else:
            path = f"/video/type/{type_id}/{page_num}.html"
        return self._get(path, expect_list=True)

    def _get(self, path, expect_list=False):
        if path.startswith("http"):
            try:
                path_only = "/" + path.split("/", 3)[-1]
            except Exception:
                path_only = path
        else:
            path_only = path if path.startswith("/") else "/" + path

        tried = []
        hosts = [self.host] + [x for x in self.HOSTS if x != self.host]
        for attempt in range(3):
            for h in hosts:
                try:
                    if path.startswith("http") and any(path.startswith(x) for x in self.HOSTS):
                        u = h.rstrip("/") + path_only
                    elif path.startswith("http"):
                        u = path
                    else:
                        u = h.rstrip("/") + path_only
                    key = (u, attempt)
                    if key in tried:
                        continue
                    tried.append(key)
                    r = self.fetch(
                        u,
                        headers={
                            **self.headers,
                            "Referer": h + "/",
                            "Cache-Control": "no-cache",
                        },
                    )
                    text = getattr(r, "text", "") or ""
                    if self._is_bad_html(text):
                        continue
                    if expect_list and "/video/info/" not in text:
                        # 可能被限流返回了壳页面
                        continue
                    if len(text) > 500:
                        self.host = h
                        return text
                except Exception:
                    continue
            time.sleep(0.8 * (attempt + 1))
        return ""

    def _path(self, url):
        if not url:
            return "/"
        if url.startswith("http"):
            try:
                return "/" + url.split("/", 3)[-1]
            except Exception:
                return url
        return url if url.startswith("/") else "/" + url

    def _re(self, pattern, text, flags=re.S | re.I):
        m = re.search(pattern, text or "", flags)
        return m.group(1).strip() if m else ""

    def _clean(self, text):
        if not text:
            return ""
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()
