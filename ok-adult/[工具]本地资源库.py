# -*- coding: utf-8 -*-
# 本地资源库ArcaneV12 —— 神秘壳 Arcane 通用 .db 资源库源
# 以影视+「本地资源库」模块为基础移植：通用多 db、分组+主题/女优分类、封面、真翻页、缓存落盘。
# 用法：把 .db 放进 影视+/db/（或 Download/Documents/VodPlus/db），源自动扫描发现；
#       ext 可指定路径：单个 db 文件、目录，或 JSON {"paths":["/storage/emulated/0/影视+/db"],"page":60}
# V12（用户澄清要指向性选项选类型/女优/麻豆传媒/制服）：补厂牌维度——
# 上面一排分组→主题·场景/角色/装扮/类型/属性→女优→厂牌；「全部」筛选9行：
# 场景/角色/装扮/类型/属性5行主题词 + 女优三行 + 厂牌一行（麻豆传媒等预置
# 厂牌带条数降序封顶30，冷启动立刻可选）。选麻豆传媒只匹配全称，选麻豆
# 匹配含麻豆（含麻豆传媒）；英文厂牌大小写不敏感。厂牌计数需后台新扫一遍，
# 旧主题/女优计数先用、扫完厂牌带条数。排序全删（V11）保持不变。
# 旧 ext sort 参数兼容不报错但忽略；不再建/用年份标题排序索引（已有索引文件
# 不删，只是不再依赖），后台只扫主题/女优计数。默认列表最新在前不变。
# 进源就是全部、上面一排分类全显示、女优也叫分类（V10定版保留）：
# 点开「全部」开筛选，所有分类行直接显示，不用先点主题组入口再找二层；
# 点「女优」分类开筛选出名字三行，点主题组分类开筛选出该组词一行。
# 「推荐」页签是壳子给 home list 加的：homeContent 与 homeVideoContent
# 都不返回 list（空），让壳子直接落到第一个分类「全部」；大库（第一个库）
# 分类不带库名前缀缩短横向占用，其它库才带前缀，第一层全显示不截断。
# 筛选面板高度是神秘壳 UI 固定，源侧改不了；行多时面板内上下滑看全。
# V7 整理分类好找好搜：主题按场景/角色/装扮/类型/属性分组（分类名 主题·场景·温泉），
# 组内按真实条数降序——举例词不置前、条数少就靠后；主题/女优各封顶30，
# 维度来源名分类（全球丽影/综合合集那类）整组去掉。分类序：分组 → 主题 → 女优。
# 冷启动主题51词按分组词序立刻有（不带条数），计数/分段估算一到按条数重排砍到30。
# 已扫完的主题/女优计数直接复用，不重扫。
# V4 加去片头/拼接广告：m3u8 直链走本地代理 19439，播放列表层剥广告分片
# （开头异域名短块、周期重复块、DISCONTINUITY 分隔短块、异域名插入段，做法同魔都4K/量子）；
# 剥不出/无广告/非 m3u8 一律回退原直链，能播优先；ext JSON {"ad":0} 可关。烧进画面的水印去不掉。
# 坑：分类计数/维度首次后台单遍扫描落盘，之后秒开；空结果不缓存；公开方法永不抛给壳子。
# V2 修真机首页分类 timeout：831万行无索引时 V1 每分类 COUNT 全表+ORDER BY id 全扫排序，
# 9 分类并发全超时。V2：列表一律 ORDER BY rowid DESC 早停（rowid B 树倒扫，凑满一页即停），
# total 只用落盘缓存计数、未就绪用估值绝不现查 COUNT，前台重查询全局锁串行+2.5秒截止回部分结果，
# 后台计数分块让路前台，顺序翻页用 rowid 游标续查不重扫 OFFSET。
# 方案对比后定版（200万行无索引实测）：纯早停深翻页 pg500 倒扫 2.5s 截止回空；
# 故后台计数单遍顺带建每页末行 rowid 检查点落盘，深翻页直达检查点续扫；
# 首页后后台预热各分类第一页进内存，壳并发拉分类直接命中缓存不抢 IO。
# 多 db：同名不同目录分类名带父目录、缓存键=路径+mtime+size、vod_id 带库路径不串；
# 0字节/wal/shm/无效 db 不注册；后台计数全局串行且小库优先，大库不拖死小库。
import base64
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _Base
except Exception:
    try:
        from spider import Spider as _Base
    except Exception:
        class _Base(object):
            pass

PAGE = 60
UA = ("Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
SCAN_DIRS = [
    "/storage/emulated/0/VodPlus/Proxy",
    "/storage/emulated/0/VodPlus/php-scripts/LanMo/db/影视[瑟]",
]
GROUPS = [
    ("全部", []),
    ("无码", ["无码", "無碼", "uncensored"]),
    ("有码", ["有码", "有碼"]),
    ("中字", ["中字", "中文", "字幕"]),
    ("国产", ["国产", "國產", "大陆", "大陸"]),
    ("动漫", ["动漫", "動漫", "动画", "動畫", "anime"]),
    ("欧美", ["欧美", "歐美", "western"]),
    ("日韩", ["日韩", "日韓", "日本", "韩国", "韓國"]),
    ("其他", None),  # 不命中以上任何关键词
]
TITLE_C = ["vod_name", "title", "name", "视频名称", "名称", "标题", "filename"]
URL_C = ["m3u8_url", "vod_play_url", "play_url", "vod_url", "url", "link",
         "path", "src", "地址", "链接", "播放地址"]
PIC_C = ["vod_pic", "pic_url", "image_url", "cover_url", "pic", "cover",
         "image", "img", "poster", "thumb", "thumbnail", "photo", "avatar",
         "封面", "海报", "图片", "缩略图"]
ID_C = ["vod_id", "id", "vid", "key"]
REM_C = ["vod_remarks", "remarks", "remark", "note", "备注"]
YEAR_C = ["vod_year", "year", "年份"]
AREA_C = ["vod_area", "area", "region", "country", "地区"]
CONT_C = ["vod_content", "content", "description", "desc", "intro",
          "summary", "简介", "剧情"]
ACTOR_C = ["vod_actor", "actor", "actors", "演员", "主演"]
DIRECTOR_C = ["vod_director", "director", "导演"]
# 维度列：(显示前缀, 候选列名) —— 每列取 Top30 值作分类
DIM_C = [
    ("分类", ["vod_class", "type_name", "category", "class", "type", "分类", "类型"]),
    ("标签", ["vod_tag", "tag", "tags", "label", "标签"]),
    ("年份", YEAR_C),
    ("地区", AREA_C),
    ("演员", ACTOR_C),
    ("导演", DIRECTOR_C),
    ("语言", ["vod_lang", "lang", "language", "语言"]),
]
MEDIA_RE = re.compile(r"\.(m3u8|mp4|mkv|flv|ts|avi|mov|webm)(\?|#|$)", re.I)
IMG_RE = re.compile(r"\.(jpg|jpeg|png|webp|gif)(\?|#|$)", re.I)
TOK_SPLIT = re.compile(r"[,/|\u3001;；\s]+")

# V5 主题词：(规范名, [变体])，后台在标题+分类+标签+备注文本计数，只显示 count>0
THEMES = [
    ("偷拍", ["偷拍"]), ("温泉", ["温泉"]), ("按摩", ["按摩"]),
    ("制服", ["制服"]), ("丝袜", ["丝袜", "絲襪"]), ("黑丝", ["黑丝", "黑絲"]),
    ("白丝", ["白丝", "白絲"]), ("美腿", ["美腿"]), ("人妻", ["人妻"]),
    ("熟女", ["熟女"]), ("少妇", ["少妇", "少婦"]), ("御姐", ["御姐"]),
    ("巨乳", ["巨乳"]), ("自拍", ["自拍"]), ("流出", ["流出"]),
    ("合集", ["合集"]), ("中出", ["中出"]), ("颜射", ["颜射", "顏射"]),
    ("无码", ["无码", "無碼"]), ("有码", ["有码", "有碼"]),
    ("国产", ["国产", "國產"]), ("中字", ["中字"]),
    ("动漫", ["动漫", "動漫"]), ("欧美", ["欧美", "歐美"]),
    ("护士", ["护士", "護士"]), ("教师", ["教师", "教師"]),
    ("学生", ["学生", "學生"]), ("校服", ["校服"]),
    ("秘书", ["秘书", "秘書"]), ("空姐", ["空姐"]),
    ("女仆", ["女仆", "女僕"]), ("电车", ["电车", "電車"]),
    ("露出", ["露出"]), ("野外", ["野外"]), ("户外", ["户外", "戶外"]),
    ("浴室", ["浴室"]), ("泳装", ["泳装", "泳裝"]),
    ("比基尼", ["比基尼"]), ("内衣", ["内衣", "內衣"]),
    ("办公室", ["办公室", "辦公室"]), ("酒店", ["酒店"]),
    ("车震", ["车震", "車震"]), ("主播", ["主播"]),
    ("网红", ["网红", "網紅"]), ("探花", ["探花"]),
    ("约炮", ["约炮", "約炮"]), ("捆绑", ["捆绑", "捆綁"]),
    ("调教", ["调教", "調教"]), ("羞耻", ["羞耻", "羞恥"]),
    ("寝取", ["寝取"]), ("潮吹", ["潮吹"]),
]
# V7 主题分组：51 词全覆盖，组序固定方便扫读定位；冷启动按组序+组内词序，
# 举例词（偷拍/温泉）不置前。计数后组内按条数降序、全局封顶30。
THEME_GROUPS = [
    ("场景", ["酒店", "办公室", "电车", "野外", "户外", "浴室", "车震", "温泉"]),
    ("角色", ["人妻", "熟女", "少妇", "御姐", "护士", "教师", "学生", "秘书",
              "空姐", "女仆", "主播", "网红"]),
    ("装扮", ["制服", "校服", "丝袜", "黑丝", "白丝", "泳装", "比基尼", "内衣"]),
    ("类型", ["按摩", "自拍", "流出", "露出", "探花", "约炮", "合集", "捆绑",
              "调教", "羞耻", "寝取", "中出", "颜射", "潮吹", "偷拍"]),
    ("属性", ["无码", "有码", "国产", "中字", "动漫", "欧美", "巨乳", "美腿"]),
]
THEME_GROUP_OF = {}
THEME_COLD_ORDER = []
for _gname, _words in THEME_GROUPS:
    for _w in _words:
        THEME_GROUP_OF[_w] = _gname
        THEME_COLD_ORDER.append(_w)
THEME_GROUP_IDX = {g: i for i, (g, _w) in enumerate(THEME_GROUPS)}
THEME_COLD_IDX = {w: i for i, w in enumerate(THEME_COLD_ORDER)}
THEME_CAP = 30
ACTRESS_CAP = 30
THEME_VARIANTS = dict(THEMES)
THEME_MAP = {}
for _canon, _vars in THEMES:
    for _v in _vars:
        THEME_MAP[_v.lower()] = _canon
THEME_RE = re.compile("|".join(
    re.escape(v) for v in sorted(THEME_MAP, key=len, reverse=True)))
# V12 厂牌/传媒预置词：(规范名, [变体])，标题+分类+标签+备注计数，
# 带条数降序封顶30、门槛同主题、冷启动立刻可选；英文大小写不敏感。
# 麻豆与麻豆传媒重叠：选麻豆传媒只匹配全称，选麻豆匹配含麻豆（含全称行），
# 计数时麻豆传媒命中同时给麻豆计数，保证条数与筛选 total 一致。
BRANDS = [
    ("麻豆传媒", ["麻豆传媒"]), ("天美传媒", ["天美传媒"]),
    ("星空传媒", ["星空传媒"]), ("果冻传媒", ["果冻传媒"]),
    ("蜜桃传媒", ["蜜桃传媒"]), ("精东影业", ["精东影业"]),
    ("爱豆传媒", ["爱豆传媒"]), ("兔子先生", ["兔子先生"]),
    ("91制片厂", ["91制片厂"]), ("糖心Vlog", ["糖心Vlog", "糖心vlog"]),
    ("SWAG", ["SWAG", "swag"]), ("皇家华人", ["皇家华人"]),
    ("乐播传媒", ["乐播传媒"]), ("杏吧", ["杏吧"]),
    ("红斯灯", ["红斯灯"]), ("扣扣传媒", ["扣扣传媒"]),
    ("优娜传媒", ["优娜传媒"]), ("渡边传媒", ["渡边传媒"]),
    ("绝对领域", ["绝对领域"]), ("性视界", ["性视界"]),
    ("猫爪影像", ["猫爪影像"]), ("起点传媒", ["起点传媒"]),
    ("乐橙传媒", ["乐橙传媒"]), ("斑斑传媒", ["斑斑传媒"]),
    ("麻豆", ["麻豆"]), ("MD", ["MD", "md"]),
    ("Jelly", ["Jelly", "jelly"]), ("PornHub", ["PornHub", "pornhub"]),
    ("FC2", ["FC2", "fc2"]), ("Caribbean", ["Caribbean", "caribbean"]),
    ("HEYZO", ["HEYZO", "heyzo"]),
    ("TokyoHot", ["TokyoHot", "tokyohot", "Tokyo Hot", "tokyo-hot"]),
]
BRAND_CAP = 30
BRAND_VARIANTS = dict(BRANDS)
BRAND_COLD_ORDER = [w for w, _v in BRANDS]
BRAND_COLD_IDX = {w: i for i, w in enumerate(BRAND_COLD_ORDER)}
BRAND_MAP = {}
for _canon, _vars in BRANDS:
    for _v in _vars:
        BRAND_MAP[_v.lower()] = _canon
BRAND_RE = re.compile("|".join(
    re.escape(v) for v in sorted(BRAND_MAP, key=len, reverse=True)))
# 女优挖掘停用词：含任一子串的候选直接丢（主题词/来源名类/通用词防垃圾）
NAME_STOP = [
    "高清", "超清", "蓝光", "破解", "字幕", "中文", "日韩", "合辑", "全集",
    "作品", "精选", "推荐", "最新", "热门", "女友", "男友", "宝藏", "全球",
    "丽影", "东瀛", "综合", "视频", "电影", "写真", "专辑", "系列", "完整",
    "无删", "删减", "原版", "修复", "特辑", "总集", "総集", "合集", "无码",
    "有码", "無碼", "有碼", "中字", "国产", "國產", "动漫", "動漫", "欧美",
    "歐美", "偷拍", "温泉", "按摩", "制服", "丝袜", "絲襪", "人妻", "熟女",
    "巨乳", "自拍", "流出", "中出", "颜射", "顏射", "美腿", "黑丝", "黑絲",
    "白丝", "白絲", "少妇", "少婦", "御姐", "护士", "護士", "教师", "教師",
    "学生", "學生", "校服", "秘书", "秘書", "空姐", "女仆", "女僕", "电车",
    "電車", "露出", "野外", "户外", "戶外", "浴室", "泳装", "泳裝", "内衣",
    "內衣", "办公室", "辦公室", "酒店", "车震", "車震", "主播", "网红",
    "網紅", "探花", "约炮", "約炮", "捆绑", "捆綁", "调教", "調教", "羞耻",
    "羞恥", "寝取", "比基尼", "久久", "日本", "韩国", "韓國", "大陆", "大陸",
    "动画", "動畫", "美女", "少女", "姐姐", "妹妹", "妈妈", "爸爸", "老婆",
    "妻子", "丈夫", "情侣", "夫妻", "朋友", "同事", "邻居", "邻家", "真实",
    "原创", "独家", "首发", "资源", "下载", "在线", "观看", "播放", "地址",
    "链接", "番号", "女优", "演员", "主演", "导演", "分类", "标签", "类型",
    "地区", "年份", "语言", "备注", "标题", "名称", "封面", "海报", "图片",
    "日常", "生活", "旅行", "旅馆", "房间", "室内", "室外", "街头", "校园",
    "学校", "公司", "家庭", "新婚", "蜜月", "度假", "假期", "周末", "夜晚",
    "深夜", "早晨", "清晨", "午后", "傍晚", "夏天", "冬天", "春天", "秋天",
    "海边", "乡下", "农村", "城市", "东京", "大阪", "京都", "北海道", "ちゃん",
    "さん", "さま", "くん", "先生", "老师", "同学", "前辈", "后辈", "新作",
    "名作", "佳作", "续作", "前作", "旧作", "本番", "潮吹", "乳交", "足交",
    "口交", "肛交", "群交", "乱交", "手交",
    # V12 厂牌词不进女优挖掘结果
    "麻豆传媒", "天美传媒", "星空传媒", "果冻传媒", "蜜桃传媒", "精东影业",
    "爱豆传媒", "兔子先生", "制片厂", "糖心", "皇家华人", "乐播传媒", "杏吧",
    "红斯灯", "扣扣传媒", "优娜传媒", "渡边传媒", "绝对领域", "性视界",
    "猫爪影像", "起点传媒", "乐橙传媒", "斑斑传媒", "麻豆", "传媒", "影业",
]
NAME_VOID = set("的了是和与在被把让给对从到也都就还又很太最更没这那个们之")
CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff\u3040-\u30ffー・]+")
NAME_STOP_RE = re.compile("|".join(
    re.escape(w) for w in sorted(set(NAME_STOP), key=len, reverse=True)))
BRACKET_RE = re.compile(r"[【\[（(《]([^】\]）)》]{2,12})[】\]）)》]")


def _name_ok(tok, minlen=3):
    """女优候选护栏：3-5 字纯 CJK/假名（括号内放宽到 2 字，如葵司），
    不含停用/主题/虚词，不以版集类结尾。"""
    if not (minlen <= len(tok) <= 5):
        return False
    if tok[0] in "ー・" or tok[-1] in "ー・版集编篇部话季期辑":
        return False
    if len(set(tok)) == 1:
        return False
    if any(c in NAME_VOID for c in tok):
        return False
    if NAME_STOP_RE.search(tok):
        return False
    return True


def _mine_names(text):
    """从标题/备注挖掘人名候选（每行去重）：CJK 连续串 3-5 字直接候选；
    更长的串先剥掉主题/停用词再看剩余片段。番号/数字/字母天然被切掉。"""
    out = set()
    # 括号内片段放宽 2 字名（【葵司】），频次门槛在后处理翻倍防垃圾
    for seg in BRACKET_RE.findall(text or ""):
        for run in CJK_RUN_RE.findall(seg):
            run = run.strip("ー・")
            if 2 <= len(run) <= 5 and _name_ok(run, minlen=2):
                out.add(run)
    for run in CJK_RUN_RE.findall(text or ""):
        if len(run) < 3:
            continue
        if len(run) <= 5:
            run = run.strip("ー・")
            if _name_ok(run):
                out.add(run)
            continue
        rest = NAME_STOP_RE.sub(" ", run)
        for piece in rest.split():
            piece = piece.strip("ー・")
            if 3 <= len(piece) <= 5 and _name_ok(piece):
                out.add(piece)
    return out



def _b64(s):
    return base64.urlsafe_b64encode(s.encode("utf-8")).decode("ascii").rstrip("=")


def _unb64(s):
    s += "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s.encode("ascii")).decode("utf-8")


def _qt(name):
    return '"' + str(name).replace('"', '""') + '"'


def _esc(s):
    return str(s).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _safe(fn, empty):
    try:
        return fn()
    except Exception:
        return empty


class Spider(_Base):
    def getName(self):
        return "本地资源库ArcaneV12"

    # ---------- init / ext ----------
    def init(self, extend=""):
        self._paths = []
        self._page = PAGE
        self._dbs = None          # [(path, name)]
        self._scan_ts = 0
        self._models = {}         # path -> model dict or None
        self._cache = None        # 落盘缓存 dict
        self._cache_lock = threading.Lock()
        self._counting = set()    # 正在后台计数的 db 路径
        self._fg_lock = threading.Lock()   # 前台重查询串行，禁止并发全扫
        self._fg_active = 0
        self._cursor = {}         # (tid, pg) -> 该页末行 rowid，顺序翻页续查
        self._page1 = {}          # tid -> 第一页列表（预热缓存）
        self._prewarmed = set()
        self._count_queue = []
        self._count_worker_on = False
        self._partials = None     # db_key -> 分段发布的主题/女优计数
        self._partial_lock = threading.Lock()
        self._ad = True           # 去片头/拼接广告，ext {"ad":0} 关
        self._pl_cache = {}       # url -> (ts, bytes, ttl) 剥后播放列表
        self._pl_lock = threading.Lock()
        try:
            self._parse_ext(extend)
        except Exception:
            pass
        return None

    def _parse_ext(self, extend):
        if isinstance(extend, dict):
            cfg = extend
        elif extend and isinstance(extend, str) and extend.strip().startswith("{"):
            cfg = json.loads(extend)
        elif extend and isinstance(extend, str) and extend.strip():
            txt = extend.strip()
            m = re.search(r"(?:^|[;,\s])ad\s*=\s*([01])", txt)
            cfg = {"paths": [p.strip() for p in re.split(r"[;,\n]", txt)
                             if p.strip() and not re.fullmatch(r"ad\s*=\s*[01]", p.strip())]}
            if m:
                cfg["ad"] = int(m.group(1))
        else:
            cfg = {}
        ad = cfg.get("ad", cfg.get("adfilter", cfg.get("adstrip")))
        if ad is not None:
            self._ad = str(ad).strip().lower() not in ("0", "false", "off", "no")
        paths = cfg.get("paths") or cfg.get("path") or cfg.get("db") or []
        if isinstance(paths, str):
            paths = [paths]
        self._paths = [str(p) for p in paths if p]
        try:
            self._page = max(20, min(120, int(cfg.get("page") or PAGE)))
        except Exception:
            self._page = PAGE

    # ---------- db 发现 ----------
    def _find_dbs(self):
        now = time.time()
        if self._dbs is not None and now - self._scan_ts < 60:
            return self._dbs
        roots = self._paths or SCAN_DIRS
        found = {}
        for root in roots:
            try:
                if os.path.isfile(root):
                    if root.lower().endswith((".db", ".sqlite", ".sqlite3", ".db3")):
                        found[os.path.realpath(root)] = root
                    continue
                if not os.path.isdir(root):
                    continue
                base_depth = root.rstrip("/").count("/")
                for dirpath, dirnames, filenames in os.walk(root):
                    if dirpath.count("/") - base_depth >= 3:
                        dirnames[:] = []
                    dirnames[:] = [d for d in dirnames
                                   if not d.startswith(".") and d not in ("Android",)]
                    for fn in filenames:
                        if fn.lower().endswith((".db", ".sqlite", ".sqlite3", ".db3")):
                            p = os.path.join(dirpath, fn)
                            try:
                                if os.path.getsize(p) >= 4096:
                                    found[os.path.realpath(p)] = p
                            except Exception:
                                pass
            except Exception:
                continue
        dbs = []
        for real, p in found.items():
            name = os.path.splitext(os.path.basename(p))[0]
            dbs.append((p, name))
        # 大库在前，同名带父目录区分
        dbs.sort(key=lambda x: -_safe(lambda: os.path.getsize(x[0]), 0))
        seen = {}
        out = []
        for p, name in dbs[:50]:
            if name in seen:
                name = "%s(%s)" % (name, os.path.basename(os.path.dirname(p)))
            seen[name] = 1
            out.append((p, name))
        self._dbs = out
        self._scan_ts = now
        return out

    # ---------- 落盘缓存 ----------
    def _cache_file(self):
        for d in ("/storage/emulated/0/影视+", "/storage/emulated/0/Download"):
            try:
                if os.path.isdir(d):
                    return os.path.join(d, "localdb_arcane_cache.json")
            except Exception:
                pass
        import tempfile
        return os.path.join(tempfile.gettempdir(), "localdb_arcane_cache.json")

    def _load_cache(self):
        if self._cache is None:
            try:
                with open(self._cache_file(), "r", encoding="utf-8") as f:
                    self._cache = json.load(f)
                if not isinstance(self._cache, dict):
                    self._cache = {}
            except Exception:
                self._cache = {}
        return self._cache

    def _save_cache(self):
        try:
            with self._cache_lock:
                tmp = self._cache_file() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(self._cache or {}, f, ensure_ascii=False)
                os.replace(tmp, self._cache_file())
        except Exception:
            pass

    def _db_key(self, path):
        try:
            st = os.stat(path)
            return "%s|%d|%d" % (path, int(st.st_mtime), st.st_size)
        except Exception:
            return path

    # ---------- 分段发布（主题/女优扫一段出一段，独立小文件） ----------
    def _partial_file(self):
        d = os.path.dirname(self._cache_file()) or "."
        return os.path.join(d, "localdb_arcane_partial.json")

    def _load_partials(self):
        if self._partials is None:
            try:
                with open(self._partial_file(), "r", encoding="utf-8") as f:
                    data = json.load(f)
                self._partials = data if isinstance(data, dict) else {}
            except Exception:
                self._partials = {}
        return self._partials

    def _partial(self, path):
        return self._load_partials().get(self._db_key(path))

    def _save_partial(self, path, data):
        # data=None 表示扫完清除；只写小文件，不碰大缓存
        try:
            with self._partial_lock:
                allp = self._load_partials()
                key = self._db_key(path)
                if data is None:
                    if key not in allp:
                        return
                    allp.pop(key, None)
                else:
                    allp[key] = data
                tmp = self._partial_file() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(allp, f, ensure_ascii=False)
                os.replace(tmp, self._partial_file())
        except Exception:
            pass

    # ---------- 表结构识别 ----------
    def _conn(self, path):
        uri = "file:%s?mode=ro" % path.replace("?", "%3f").replace("#", "%23")
        try:
            conn = sqlite3.connect(uri, uri=True, timeout=8)
        except Exception:
            conn = sqlite3.connect(path, timeout=8)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA query_only=1")
            conn.execute("PRAGMA cache_size=-32768")
            conn.execute("PRAGMA busy_timeout=5000")
        except Exception:
            pass
        return conn

    @staticmethod
    def _pick(cols, cands):
        low = {c.lower(): c for c in cols}
        for c in cands:
            if c.lower() in low:
                return low[c.lower()]
        for c in cols:
            for cand in cands:
                if cand.lower() in c.lower():
                    return c
        return None

    def _model(self, path):
        key = self._db_key(path)
        if key in self._models:
            return self._models[key]
        cache = self._load_cache()
        ent = cache.get(key)
        if ent and ent.get("model"):
            self._models[key] = ent["model"]
            return ent["model"]
        try:
            model = self._detect(path)
        except Exception:
            model = None  # 无效/损坏 db 不注册，不拖垮整个首页
        self._models[key] = model
        if model:
            ent = cache.setdefault(self._db_key(path), {})
            ent["model"] = model
            self._save_cache()
        return model

    def _detect(self, path):
        conn = self._conn(path)
        try:
            cur = conn.cursor()
            tables = [r[0] for r in cur.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%'").fetchall()]
            best = None
            for t in tables:
                cols = []
                pk = []
                for r in cur.execute("PRAGMA table_info(%s)" % _qt(t)).fetchall():
                    cols.append(r[1])
                    if r[5]:
                        pk.append(r[1])
                if len(cols) < 2:
                    continue
                title = self._pick(cols, TITLE_C)
                url = self._pick(cols, URL_C)
                if not title or not url or title == url:
                    # 列名对不上时靠内容嗅探：找含媒体直链的列
                    rows = cur.execute(
                        "SELECT * FROM %s LIMIT 30" % _qt(t)).fetchall()
                    for c in cols:
                        vals = [str(r[c]) for r in rows if r[c]]
                        if vals and sum(1 for v in vals if MEDIA_RE.search(v)) >= 2:
                            url = c
                            break
                    if not title:
                        title = cols[0]
                    if not url or title == url:
                        continue
                rows = cur.execute(
                    "SELECT * FROM %s LIMIT 80" % _qt(t)).fetchall()
                ok = media = 0
                for r in rows:
                    v = r[url]
                    if isinstance(v, str) and "://" in v:
                        ok += 1
                        if MEDIA_RE.search(v) or "$$$" in v or "#" in v:
                            media += 1
                if ok < 1:
                    continue
                try:  # MAX(rowid) 走 B 树末端 O(1)，COUNT(*) 全表扫大库数秒
                    cnt = cur.execute(
                        "SELECT MAX(rowid) FROM %s" % _qt(t)).fetchone()[0] or 0
                except Exception:
                    cnt = 0
                score = cnt * (2.0 if media else 1.0)
                if best is None or score > best[0]:
                    best = (score, t, cols, pk, title, url, rows, cnt)
            if not best:
                return None
            _s, t, cols, pk, title, url, rows, cnt = best
            pic = self._pick(cols, PIC_C)
            if not pic:  # 封面列内容嗅探
                for c in cols:
                    if c in (title, url):
                        continue
                    vals = [str(r[c]) for r in rows if r[c]]
                    if vals and sum(1 for v in vals
                                    if IMG_RE.search(v) and "://" in v) >= 3:
                        pic = c
                        break
            idc = (pk[0] if pk else None) or self._pick(cols, ID_C)
            dims = []
            for label, cands in DIM_C:
                c = self._pick(cols, cands)
                if c and c not in (title, url, pic) and \
                        all(c != d[1] for d in dims):
                    dims.append([label, c])
            group_cols = []
            for cands in (DIM_C[0][1], DIM_C[1][1], TITLE_C, REM_C):
                c = self._pick(cols, cands)
                if c and c not in group_cols:
                    group_cols.append(c)
            return {
                "table": t, "title": title, "url": url, "pic": pic,
                "id": idc, "rem": self._pick(cols, REM_C),
                "year": self._pick(cols, YEAR_C),
                "area": self._pick(cols, AREA_C),
                "cont": self._pick(cols, CONT_C),
                "actor": self._pick(cols, ACTOR_C),
                "director": self._pick(cols, DIRECTOR_C),
                "dims": dims, "group_cols": group_cols, "total": cnt,
            }
        finally:
            conn.close()

    # ---------- 分组/维度计数（后台单遍扫描，落盘） ----------
    def _counts(self, path):
        """返回缓存的 {groups, dims, total, ckpt}，没有则入队后台算并返回 None。
        计数全局串行、小库优先：大库计数不拖死小库分类。"""
        cache = self._load_cache()
        ent = cache.get(self._db_key(path)) or {}
        if ent.get("counts") and "ckpt" in ent["counts"] and ent["counts"].get("v", 0) >= 9 and "themes" in ent["counts"] and "brands" in ent["counts"]:
            return ent["counts"]
        if ent.get("counts"):
            # 旧缓存无检查点/无主题女优/无厂牌计数：先用旧计数，后台重扫补齐
            if path not in self._counting:
                self._counting.add(path)
                self._count_queue.append(path)
                if not self._count_worker_on:
                    self._count_worker_on = True
                    threading.Thread(target=self._count_loop,
                                     daemon=True).start()
            return ent["counts"]
        if path not in self._counting:
            self._counting.add(path)
            self._count_queue.append(path)
            # 小库优先排队
            self._count_queue.sort(
                key=lambda x: _safe(lambda: os.path.getsize(x), 0))
            if not self._count_worker_on:
                self._count_worker_on = True
                threading.Thread(target=self._count_loop, daemon=True).start()
        return None

    def _count_loop(self):
        while True:
            if not self._count_queue:
                self._count_worker_on = False
                return
            path = self._count_queue.pop(0)
            self._count_worker(path)

    def _brand_list(self, bcount, scanned, est_total):
        """厂牌名单+条数：门槛同主题、条数降序、封顶30；
        分段发布时条数按已扫比例估算。"""
        scale = (float(est_total) / scanned
                 if est_total and scanned and est_total > scanned else 1.0)
        brand_min = max(5, min(1000, int(est_total or 0) // 10000))
        pool = [[v, m] for v, m in (
            (v, max(1, int(round(n * scale)))) for v, n in sorted(
                bcount.items(),
                key=lambda x: (-x[1], BRAND_COLD_IDX.get(x[0], 99)))
            if n > 0) if m >= brand_min]
        return pool[:BRAND_CAP]

    def _theme_actress(self, model, tcount, acount, dcount, scanned,
                       est_total, bcount=None):
        """主题/女优/厂牌名单+条数。scanned<est_total 时条数按比例估算，
        女优频次门槛按已扫行数同比例缩放（护栏不放松）。"""
        scale = (float(est_total) / scanned
                 if est_total and scanned and est_total > scanned else 1.0)
        # V7 门槛：条数太少的主题不占分类位（831万行门槛约831，小库最低5）
        theme_min = max(5, min(1000, int(est_total or 0) // 10000))
        themes = [[v, m] for v, m in (
            (v, max(1, int(round(n * scale)))) for v, n in sorted(
                tcount.items(), key=lambda x: -x[1]) if n > 0)
            if m >= theme_min][:THEME_CAP]
        actor_col = model.get("actor")
        if actor_col:
            actresses = [[v, max(1, int(round(n * scale)))]
                         for v, n in sorted(
                             dcount.get(actor_col, {}).items(),
                             key=lambda x: -x[1])[:ACTRESS_CAP] if n > 0]
            return themes, actresses, ("col" if actresses else ""), \
                self._brand_list(bcount or {}, scanned, est_total)
        class_col = self._dim_col(model, "分类")
        class_vals = set(dcount.get(class_col, {}).keys()) \
            if class_col else set()
        thresh = max(10, min(500, scanned // 5000))
        cand = [(v, n) for v, n in acount.items()
                if n >= (thresh * 2 if len(v) == 2 else thresh)
                and n <= max(10, scanned // 4)
                and v not in class_vals
                and not any(len(cv) >= 3 and (cv in v or v in cv)
                            for cv in class_vals)]
        cand.sort(key=lambda x: -x[1])
        kept = []
        for v, n in cand:
            # 短候选是长候选子串且量级相近：多半同一人名碎片，丢短的
            if any(v in kv and n <= kn * 1.2
                   for kv, kn in kept if len(kv) > len(v)):
                continue
            kept.append((v, n))
            if len(kept) >= ACTRESS_CAP:
                break
        actresses = [[v, max(1, int(round(n * scale)))] for v, n in kept]
        return themes, actresses, ("mine" if actresses else ""), \
            self._brand_list(bcount or {}, scanned, est_total)

    def _count_worker(self, path):
        try:
            model = self._model(path)
            if not model:
                return
            gcols = model["group_cols"]
            dcols = [d[1] for d in model["dims"]]
            theme_cols = self._text_cols(model, "theme")
            actor_col = model.get("actor")
            sel = list(dict.fromkeys(
                gcols + dcols + theme_cols + [model["title"]] +
                [c for c in (model.get("year"), model.get("rem"),
                             actor_col) if c]))
            if not sel:
                return
            conn = self._conn(path)
            try:
                # 顺扫建检查点：倒扫全表在真机/沙箱都慢数倍，绝不倒扫计数
                sql = "SELECT rowid AS __rid,%s FROM %s" % (
                    ",".join(_qt(c) for c in sel), _qt(model["table"]))
                gcount = {g[0]: 0 for g in GROUPS}
                ckpt = {g[0]: [] for g in GROUPS}  # 顺扫每60个匹配的 rowid
                dcount = {c: {} for c in dcols}
                tcount = {}   # 主题词 -> 行数
                bcount = {}   # 厂牌词 -> 行数
                acount = {}   # 挖掘女优候选 -> 行数（无演员列时）
                total = 0
                _old = (self._load_cache().get(
                    self._db_key(path)) or {}).get("counts") or {}
                est_total = int(model.get("total") or
                                _old.get("total") or 0)
                group_kws = [(g, [k.lower() for k in ks] if ks else ks)
                             for g, ks in GROUPS]
                last_pub = [0, time.time()]

                def publish_partial():
                    # 扫一段发布一段：主题/女优分类不用等全扫完
                    try:
                        th, ac, src, br = self._theme_actress(
                            model, tcount, acount, dcount, total,
                            est_total, bcount)
                        self._save_partial(path, {
                            "themes": th, "actresses": ac, "brands": br,
                            "actress_src": src, "scanned": total,
                            "est_total": est_total})
                        last_pub[0] = total
                        last_pub[1] = time.time()
                    except Exception:
                        pass
                for row in conn.execute(sql):
                    total += 1
                    if total % 20000 == 0:
                        # 前台查询优先：有人在查就让路，别抢 IO/CPU 拖超时
                        while self._fg_active > 0:
                            time.sleep(0.05)
                        time.sleep(0.01)
                        if last_pub[0] == 0 or total - last_pub[0] >= 100000 \
                                or time.time() - last_pub[1] >= 8:
                            publish_partial()
                    vals = {c: ("" if row[c] is None else str(row[c]))
                            for c in sel}
                    gtext = " ".join(vals[c] for c in gcols).lower()
                    hit_groups = []
                    for gname, kws in group_kws:
                        if kws and any(k in gtext for k in kws):
                            gcount[gname] += 1
                            hit_groups.append(gname)
                    hit_any = bool(hit_groups)
                    if not hit_any:
                        gcount["其他"] += 1
                    gcount["全部"] = total
                    # 检查点：顺扫每凑满60个匹配记 rowid，翻页时换算 seek
                    rid = row["__rid"]
                    if total % self._page == 0:
                        ckpt["全部"].append(rid)
                    for gname in hit_groups:
                        if gcount[gname] % self._page == 0:
                            ckpt[gname].append(rid)
                    if not hit_any and gcount["其他"] % self._page == 0:
                        ckpt["其他"].append(rid)
                    for c in dcols:
                        raw = vals[c].strip()
                        if not raw:
                            continue
                        if not any(sep in raw for sep in ",/|、;； \t\n\r"):
                            if len(raw) <= 30:
                                dcount[c][raw] = dcount[c].get(raw, 0) + 1
                            continue
                        for tok in TOK_SPLIT.split(raw):
                            tok = tok.strip()
                            if tok and len(tok) <= 30:
                                dcount[c][tok] = dcount[c].get(tok, 0) + 1
                    # V5 主题计数：标题+分类+标签+备注，行内去重
                    ttext = gtext if theme_cols == gcols else \
                        " ".join(vals[c] for c in theme_cols).lower()
                    if ttext.strip():
                        for canon in {THEME_MAP[m.group(0)] for m in
                                      THEME_RE.finditer(ttext)}:
                            tcount[canon] = tcount.get(canon, 0) + 1
                        # V12 厂牌计数：同文本列；麻豆传媒命中同时计麻豆，
                        # 与选「麻豆」含全称行的筛选口径一致
                        bhits = {BRAND_MAP[m.group(0)] for m in
                                 BRAND_RE.finditer(ttext)}
                        if "麻豆传媒" in bhits:
                            bhits.add("麻豆")
                        for canon in bhits:
                            bcount[canon] = bcount.get(canon, 0) + 1
                    # V5 女优挖掘：无演员列才从标题+备注挖，行内去重
                    if not actor_col:
                        mtext = vals[model["title"]]
                        if model.get("rem"):
                            mtext += " " + vals.get(model["rem"], "")
                        for nm in _mine_names(mtext):
                            acount[nm] = acount.get(nm, 0) + 1
                        if len(acount) > 150000 and total % 200000 == 0:
                            cut = max(3, total // 50000)
                            acount = {k: v for k, v in acount.items()
                                      if v >= cut}
                dims = {}
                dim_all = {}
                for c in dcols:
                    top = sorted(dcount[c].items(), key=lambda x: -x[1])[:30]
                    dims[c] = [[v, n] for v, n in top if n > 0]
                    # 年份/地区 distinct 少，存全量供旧 ext 维度筛选兼容
                    if len(dcount[c]) <= 500:
                        dim_all[c] = [[v, n] for v, n in
                                      sorted(dcount[c].items(),
                                             key=lambda x: -x[1])]
                themes, actresses, actress_src, brands = \
                    self._theme_actress(model, tcount, acount, dcount,
                                        total, total, bcount)
                counts = {"v": 9, "groups": gcount, "dims": dims,
                          "dim_all": dim_all,
                          "total": total, "ckpt": ckpt, "page": self._page,
                          "themes": themes, "actresses": actresses,
                          "brands": brands,
                          "actress_src": actress_src}
                cache = self._load_cache()
                ent = cache.setdefault(self._db_key(path), {})
                ent["counts"] = counts
                if model.get("total") != total:
                    model["total"] = total
                    ent["model"] = model
                self._save_cache()
                self._save_partial(path, None)  # 精确计数已落盘，清分段估算
            finally:
                conn.close()
        except Exception:
            pass  # 失败不缓存，下次进入重试
        finally:
            self._counting.discard(path)

    # ---------- 查询 ----------
    def _where_group(self, model, gname):
        kws_map = dict(GROUPS)
        kws = kws_map.get(gname)
        if gname == "全部" or kws is None and gname != "其他":
            return "", []
        cols = model["group_cols"]
        if not cols:
            return "", []
        # 多列拼一次再 instr 匹配，比每列每词一个 LIKE 少大量重复求值
        expr = "lower(%s)" % "||' '||".join(
            "COALESCE(%s,'')" % _qt(c) for c in cols)
        if gname == "其他":
            conds, args = [], []
            for _n, ks in GROUPS:
                if not ks:
                    continue
                for k in ks:
                    conds.append("instr(%s,?) = 0" % expr)
                    args.append(k.lower())
            return " WHERE " + " AND ".join(conds), args
        conds = ["instr(%s,?) > 0" % expr for _k in kws]
        return " WHERE (" + " OR ".join(conds) + ")", [k.lower() for k in kws]

    def _where_dim(self, col, val):
        # token 精确匹配：整值或分隔符成员，与计数口径一致（instr 比 LIKE 快）
        c = _qt(col)
        conds = ["%s = ?" % c]
        args = [val]
        for sep in (",", "/", "|", "、"):
            conds.append("instr(%s,?) > 0" % c)
            args.append(sep + val + sep)
            conds.append("instr(%s,?) = 1" % c)
            args.append(val + sep)
            conds.append("substr(%s,-%d) = ?" % (c, len(val) + 1))
            args.append(sep + val)
        return " WHERE (" + " OR ".join(conds) + ")", args

    def _text_cols(self, model, kind):
        """主题计数/过滤文本列：标题+分类+标签+备注；女优挖掘：标题+备注。"""
        cols = [model["title"]]
        if kind == "theme":
            for label in ("分类", "标签"):
                c = self._dim_col(model, label)
                if c and c not in cols:
                    cols.append(c)
        if model.get("rem") and model["rem"] not in cols:
            cols.append(model["rem"])
        return cols

    def _where_text(self, cols, words):
        expr = "lower(%s)" % "||' '||".join(
            "COALESCE(%s,'')" % _qt(c) for c in cols)
        conds = ["instr(%s,?) > 0" % expr for _w in words]
        return " WHERE (" + " OR ".join(conds) + ")", \
            [w.lower() for w in words]

    def _order(self, model):
        # 一律 rowid 倒序：B 树倒扫凑满 LIMIT 即停；ORDER BY 无索引 id 列
        # 会逼 SQLite 扫完全部匹配行排序，831万行必超时（V1 真机 timeout 根因）
        return " ORDER BY rowid DESC"

    def _row_item(self, path, model, row):
        title = str(row[model["title"]] or "").strip() or "未命名"
        pic = ""
        if model.get("pic"):
            v = row[model["pic"]]
            if isinstance(v, str) and v.startswith("http"):
                pic = v.strip()
        rem = ""
        for key in ("rem", "year", "area"):
            c = model.get(key)
            if c and row[c]:
                rem = str(row[c]).strip()
                break
        rid = row["__rid"]
        return {
            "vod_id": _b64(path) + "|" + str(rid),
            "vod_name": title,
            "vod_pic": pic,
            "vod_remarks": rem,
        }

    def _query_page(self, path, model, where, args, pg, tid=None,
                    allow_ckpt=True):
        conn = self._conn(path)
        try:
            cols = list(dict.fromkeys(
                [c for c in (model["title"], model.get("pic"),
                             model.get("rem"), model.get("year"),
                             model.get("area")) if c]))
            seek = self._cursor.get((tid, pg - 1)) if tid and pg > 1 else None
            seek_off = 0
            seek_incl = False
            if seek is None and allow_ckpt and tid and pg > 1 and "|g|" in tid:
                # 落盘检查点（顺扫每60匹配一个 rowid）换算深翻页 seek+offset：
                # 倒序第 pg 页 = 顺扫匹配区间 (M-pg*60, M-(pg-1)*60]
                counts = self._counts(path)
                if counts and counts.get("page") == self._page:
                    gname = tid.rsplit("|g|", 1)[1]
                    ck = (counts.get("ckpt") or {}).get(gname) or []
                    m = (counts.get("groups") or {}).get(gname) or 0
                    upper = m - (pg - 1) * self._page  # 本页首条顺扫序号
                    if ck and upper > 0:
                        j = upper // self._page  # ck[j]=顺扫第 (j+1)*60 个
                        if j < len(ck):
                            seek = ck[j]
                            seek_incl = True
                            seek_off = (j + 1) * self._page - upper
                            # seek 是匹配行本身，rowid<seek 会跳过它：
                            # 本页首条在 seek 之下第 seek_off+1 个匹配
                            seek_off = max(0, seek_off)
                        elif ck:
                            seek = ck[-1]
                            seek_incl = True
                            seek_off = 0
            if seek is not None:
                # 顺序翻页：从上一页末行 rowid 续扫，不重扫 OFFSET 前的匹配行
                op = "<=" if seek_incl else "<"
                w = (where + " AND rowid %s ?" % op) if where else \
                    " WHERE rowid %s ?" % op
                sql = "SELECT rowid AS __rid,%s FROM %s%s%s LIMIT ? OFFSET ?" % (
                    ",".join(_qt(c) for c in cols),
                    _qt(model["table"]), w, self._order(model))
                params = list(args) + [seek, self._page, seek_off]
            else:
                sql = "SELECT rowid AS __rid,%s FROM %s%s%s LIMIT ? OFFSET ?" % (
                    ",".join(_qt(c) for c in cols),
                    _qt(model["table"]), where, self._order(model))
                params = list(args) + [self._page, (pg - 1) * self._page]
            deadline = time.time() + 2.5
            conn.set_progress_handler(
                lambda: 1 if time.time() > deadline else 0, 2000)
            rows = []
            try:
                for r in conn.execute(sql, params):
                    rows.append(r)
            except sqlite3.OperationalError:
                pass  # 截止中断：回已凑到的部分结果，不让壳 timeout
            if tid and rows:
                self._cursor[(tid, pg)] = rows[-1]["__rid"]
                if len(self._cursor) > 500:
                    self._cursor.clear()
                    self._cursor[(tid, pg)] = rows[-1]["__rid"]
            return [self._row_item(path, model, r) for r in rows]
        finally:
            conn.close()

    # ---------- 筛选 ----------
    FILTER_DIMS = [("year", "年份"), ("area", "地区"), ("actor", "演员"),
                   ("tag", "标签"), ("type", "分类")]
    def _dim_col(self, model, label):
        for dlabel, dcol in model["dims"]:
            if dlabel == label:
                return dcol
        return None

    @staticmethod
    def _organize_themes(counted, est_total):
        """计数后整理：过门槛、全局按条数取前30，再按组序+组内条数降序展示。
        举例词不置前——条数少自然靠后或被封顶砍掉。"""
        theme_min = max(5, min(1000, int(est_total or 0) // 10000))
        pool = [(v, n) for v, n in counted if n and n >= theme_min
                and v in THEME_GROUP_OF]
        pool.sort(key=lambda x: (-x[1], THEME_COLD_IDX.get(x[0], 99)))
        pool = pool[:THEME_CAP]
        pool.sort(key=lambda x: (
            THEME_GROUP_IDX[THEME_GROUP_OF[x[0]]], -x[1],
            THEME_COLD_IDX.get(x[0], 99)))
        return pool

    @staticmethod
    def _organize_actresses(counted):
        pool = [(v, n) for v, n in counted if n and n > 0]
        pool.sort(key=lambda x: -x[1])
        return pool[:ACTRESS_CAP]

    def _theme_actress_lists(self, counts, partial):
        """返回 (themes, actresses)：themes=[(词,条数或None)]。
        精确计数/分段估算一到就按条数整理封顶30；都没扫到时
        51 预置词按分组词序冷启动全有（不带条数、不突出举例词）。"""
        if counts and counts.get("v", 0) >= 5 and "themes" in counts:
            return (self._organize_themes(
                        [(v, n) for v, n in counts["themes"]],
                        counts.get("total")),
                    self._organize_actresses(
                        [(v, n) for v, n in counts.get("actresses") or []]))
        if partial and (partial.get("themes") or partial.get("actresses")):
            return (self._organize_themes(
                        [(v, n) for v, n in partial.get("themes") or []],
                        partial.get("est_total")),
                    self._organize_actresses(
                        [(v, n) for v, n in partial.get("actresses") or []]))
        return ([(w, None) for w in THEME_COLD_ORDER], [])

    def _partial_if_needed(self, path, counts):
        if counts and counts.get("v", 0) >= 9 and "themes" in counts \
                and "brands" in counts:
            return None
        return self._partial(path)

    def _raw_counts(self, counts, partial):
        """(themes, actresses, brands dict, est_total, counted?) 原始计数。
        旧计数有主题无厂牌时主题用旧计数、厂牌用分段估算（重扫中）。"""
        tmap = amap = bmap = None
        est = None
        if counts and counts.get("v", 0) >= 5 and "themes" in counts:
            tmap = dict(counts.get("themes") or [])
            amap = dict(counts.get("actresses") or [])
            est = counts.get("total")
            if "brands" in counts:
                bmap = dict(counts.get("brands") or [])
        if partial and (partial.get("themes") or partial.get("actresses")
                        or partial.get("brands")):
            if tmap is None:
                tmap = dict(partial.get("themes") or [])
                amap = dict(partial.get("actresses") or [])
                est = partial.get("est_total")
            if bmap is None and partial.get("brands"):
                bmap = dict(partial.get("brands") or [])
        if tmap is None:
            return {}, {}, {}, None, False
        return tmap, amap or {}, bmap or {}, est, True

    def _theme_rows(self, counts, partial):
        """5 组主题行 [(组名, [(词,条数或None)])]：冷启动组内词序全有
        不带条数；计数后全局封顶30（V7口径）再按组分行，组内条数降序，
        例子词不置前。"""
        tmap, _amap, _bmap, est, counted = self._raw_counts(counts, partial)
        if not counted:
            return [(g, [(w, None) for w in words])
                    for g, words in THEME_GROUPS]
        pool = self._organize_themes(list(tmap.items()), est)
        rows = []
        for g, _words in THEME_GROUPS:
            rows.append((g, [(v, n) for v, n in pool
                             if THEME_GROUP_OF.get(v) == g]))
        return rows

    def _theme_group_values(self, counts, partial, group):
        for g, vals in self._theme_rows(counts, partial):
            if g == group:
                return vals
        return []

    def _actress_values(self, counts, partial):
        _tmap, amap, _bmap, _est, counted = self._raw_counts(counts, partial)
        if not counted:
            return []
        return self._organize_actresses(list(amap.items()))

    def _brand_values(self, counts, partial):
        """厂牌行值：计数后带条数降序封顶30；没扫到时预置词冷启动
        全有不带条数、立刻可选。"""
        _tmap, _amap, bmap, est, counted = self._raw_counts(counts, partial)
        if not counted or not bmap:
            return [(w, None) for w in BRAND_COLD_ORDER]
        brand_min = max(5, min(1000, int(est or 0) // 10000))
        pool = [(v, n) for v, n in bmap.items()
                if n and n >= brand_min and v in BRAND_VARIANTS]
        pool.sort(key=lambda x: (-x[1], BRAND_COLD_IDX.get(x[0], 99)))
        return pool[:BRAND_CAP]

    @staticmethod
    def _ext_actress(ext):
        for k in ("actress", "actress1", "actress2", "actress3"):
            if ext.get(k):
                return ext[k]
        return ""

    @staticmethod
    def _ext_themes(ext):
        """筛选面板主题词：legacy theme + 五组 theme_<组> 任选，保序去重。"""
        out = []
        for k in ["theme"] + ["theme_" + g for g, _w in THEME_GROUPS]:
            v = ext.get(k)
            if v and v in THEME_VARIANTS and v not in out:
                out.append(v)
        return out

    @staticmethod
    def _actress_row_defs(vals):
        """女优固定三行 1-10/11-20/21-30；没扫到/不够时占位行保三行。"""
        defs = []
        for i in range(3):
            chunk = vals[i * 10:(i + 1) * 10]
            if chunk:
                value = [{"n": "全部", "v": ""}] + [
                    {"n": "%s %s" % (v, _fmt_n(n)), "v": v}
                    for v, n in chunk]
            else:
                value = [{"n": "整理中…" if not vals else "暂无",
                          "v": ""}]
            defs.append({"key": "actress%d" % (i + 1),
                         "name": "女优%d-%d" % (i * 10 + 1, i * 10 + 10),
                         "value": value})
        return defs

    def _filter_defs(self, kind, counts, partial, group=None):
        """V12 筛选定义（排序已删）：
        - all（全部/普通分组）：所有分类行直接显示共9行
          场景/角色/装扮/类型/属性 + 女优三行 + 厂牌一行；
        - tg（主题组）：该组词一行；ae（女优）：名字三行；
        - br（厂牌分类）：厂牌一行。"""
        if kind == "tg":
            vals = self._theme_group_values(counts, partial, group)
            return [{"key": "theme_" + group, "name": "主题·" + group,
                     "value": [{"n": "全部", "v": ""}] +
                     [{"n": ("%s %s" % (v, _fmt_n(n))) if n else v,
                       "v": v} for v, n in vals]}]
        if kind == "ae":
            return self._actress_row_defs(
                self._actress_values(counts, partial))
        if kind == "br":
            vals = self._brand_values(counts, partial)
            return [{"key": "brand", "name": "厂牌",
                     "value": [{"n": "全部", "v": ""}] +
                     [{"n": ("%s %s" % (v, _fmt_n(n))) if n else v,
                       "v": v} for v, n in vals]}]
        defs = []
        for g, vals in self._theme_rows(counts, partial):
            defs.append({
                "key": "theme_" + g, "name": g,
                "value": [{"n": "全部", "v": ""}] +
                         [{"n": ("%s %s" % (v, _fmt_n(n))) if n else v,
                           "v": v} for v, n in vals]})
        defs += self._actress_row_defs(
            self._actress_values(counts, partial))
        defs += self._filter_defs("br", counts, partial)
        return defs

    @staticmethod
    def _parse_extend(extend):
        ext = {}
        if isinstance(extend, dict):
            ext = extend
        elif isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        return {str(k): str(v) for k, v in ext.items()
                if v is not None and str(v) != ""}

    def _build_conds(self, model, parts, ext):
        """返回 (where, args, applied[(col,val)])：分类本身+筛选组合 AND。"""
        conds, args, applied = [], [], []
        consumed_themes = set()
        consumed_actress = ""
        consumed_brand = ""
        if parts[1] == "tg":
            # 主题组分类：选词按词过滤，未选为该组任一词合集
            group = parts[2] if len(parts) > 2 else ""
            tval = ext.get("theme_" + group) or ext.get("theme")
            if tval and tval in THEME_VARIANTS and \
                    THEME_GROUP_OF.get(tval) == group:
                w, a = self._where_text(self._text_cols(model, "theme"),
                                        THEME_VARIANTS[tval])
                applied.append(("__theme__", tval))
                consumed_themes.add(tval)
            else:
                words = []
                for wd in dict(THEME_GROUPS).get(group, []):
                    words += THEME_VARIANTS.get(wd, [wd])
                w, a = self._where_text(self._text_cols(model, "theme"),
                                        words) if words else ("", [])
                applied.append(("__themegroup__", group))
        elif parts[1] == "ae":
            # 女优分类：三行任选一行，未选为全部
            aval = self._ext_actress(ext)
            consumed_actress = aval
            if aval:
                if model.get("actor"):
                    w, a = self._where_dim(model["actor"], aval)
                else:
                    w, a = self._where_text(
                        self._text_cols(model, "actress"), [aval])
                applied.append(("__actress__", aval))
            else:
                w, a = "", []
        elif parts[1] == "br":
            # 厂牌分类：一行任选，未选为全部
            bval = ext.get("brand")
            consumed_brand = bval or ""
            if bval and bval in BRAND_VARIANTS:
                w, a = self._where_text(self._text_cols(model, "theme"),
                                        BRAND_VARIANTS[bval])
                applied.append(("__brand__", bval))
            else:
                w, a = "", []
        elif parts[1] == "s":
            w, a = "", []  # 旧排序分类 tid 兼容：当全部列表，最新序
        elif parts[1] == "g":
            w, a = self._where_group(model, parts[2])
        elif parts[1] == "t":
            tval = "|".join(parts[2:])
            w, a = self._where_text(self._text_cols(model, "theme"),
                                    THEME_VARIANTS.get(tval, [tval]))
            applied.append(("__theme__", tval))
        elif parts[1] == "a":
            aval = "|".join(parts[2:])
            if model.get("actor"):
                w, a = self._where_dim(model["actor"], aval)
            else:
                w, a = self._where_text(
                    self._text_cols(model, "actress"), [aval])
            applied.append(("__actress__", aval))
        else:
            w, a = self._where_dim(parts[2], "|".join(parts[3:]))
            applied.append((parts[2], "|".join(parts[3:])))
        if w:
            conds.append(w[len(" WHERE "):])
            args += a
        for key, label in self.FILTER_DIMS:
            val = ext.get(key)
            if not val:
                continue
            col = self._dim_col(model, label)
            if not col:
                continue
            w, a = self._where_dim(col, val)
            conds.append(w[len(" WHERE "):])
            args += a
            applied.append((col, val))
        # 全部筛选8行：五组主题任选词 + 女优三行任选名，与分类叠加
        for tval in self._ext_themes(ext):
            if tval in consumed_themes:
                continue
            w, a = self._where_text(self._text_cols(model, "theme"),
                                    THEME_VARIANTS[tval])
            conds.append(w[len(" WHERE "):])
            args += a
            applied.append(("__theme__", tval))
        bval = ext.get("brand")
        if bval and bval in BRAND_VARIANTS and bval != consumed_brand:
            w, a = self._where_text(self._text_cols(model, "theme"),
                                    BRAND_VARIANTS[bval])
            conds.append(w[len(" WHERE "):])
            args += a
            applied.append(("__brand__", bval))
        aval = self._ext_actress(ext)
        if aval and aval != consumed_actress:
            if model.get("actor"):
                w, a = self._where_dim(model["actor"], aval)
            else:
                w, a = self._where_text(self._text_cols(model, "actress"),
                                        [aval])
            conds.append(w[len(" WHERE "):])
            args += a
            applied.append(("__actress__", aval))
        if ext.get("pic") == "1" and model.get("pic"):
            conds.append("COALESCE(%s,'') LIKE 'http%%'" % _qt(model["pic"]))
            applied.append(("__pic__", "1"))
        where = (" WHERE " + " AND ".join(conds)) if conds else ""
        return where, args, applied

    def _total_for(self, path, model, kind, key):
        """total 只用落盘缓存计数；未就绪用估值，绝不现查 COUNT 全表扫。"""
        counts = self._counts(path)
        if counts:
            if kind == "g":
                return counts["groups"].get(key, 0)
            if kind == "d":
                col, val = key
                for v, n in counts["dims"].get(col, []):
                    if v == val:
                        return n
            return counts.get("total") or model.get("total") or 0
        total = model.get("total") or 10000000
        if kind == "g" and key != "全部":
            return max(self._page * 100, total // 10)  # 分组估值，后台计数落盘后变准
        return total

    def _fg_guard(self):
        spider = self

        class _Guard(object):
            def __enter__(self):
                spider._fg_lock.acquire()
                spider._fg_active += 1
                return self

            def __exit__(self, *a):
                spider._fg_active -= 1
                spider._fg_lock.release()
                return False
        return _Guard()

    # ---------- 壳子接口 ----------
    def homeContent(self, filter=False):
        return _safe(lambda: self._home(), {"class": [], "list": []})

    def _home(self):
        dbs = self._find_dbs()
        classes = []
        filters = {}
        # V10：大库在前；第一个库分类不带库名前缀（全部/主题·场景/女优），
        # 其它库带前缀区分。上面一排全显示：分组+主题5组+女优+厂牌（排序已删）。
        for idx, (path, name) in enumerate(dbs):
            model = self._model(path)
            if not model:
                continue
            counts = self._counts(path)  # 触发后台计数，首进不带条数
            partial = self._partial_if_needed(path, counts)
            prefix = "" if idx == 0 else (name + "·")
            for gname, _k in GROUPS:
                label = prefix + gname
                if counts:
                    n = counts["groups"].get(gname, 0)
                    if gname != "全部" and n == 0:
                        continue
                    label += " %s" % _fmt_n(n)
                tid = _b64(path) + "|g|" + gname
                classes.append({"type_id": tid, "type_name": label})
                filters[tid] = self._filter_defs("all", counts, partial)
            # 主题5组 + 女优也叫分类，显示在上面一排
            for gname, _words in THEME_GROUPS:
                tid = _b64(path) + "|tg|" + gname
                classes.append({"type_id": tid,
                                "type_name": prefix + "主题·" + gname})
                filters[tid] = self._filter_defs("tg", counts, partial,
                                                 group=gname)
            tid = _b64(path) + "|ae|all"
            classes.append({"type_id": tid, "type_name": prefix + "女优"})
            filters[tid] = self._filter_defs("ae", counts, partial)
            tid = _b64(path) + "|br|all"
            classes.append({"type_id": tid, "type_name": prefix + "厂牌"})
            filters[tid] = self._filter_defs("br", counts, partial)
        if not classes:
            classes = [{"type_id": "none",
                        "type_name": "未找到db·放影视+/db后重进"}]
        self._prewarm(classes)
        # 不返回 home list，避开壳子「推荐」页签，进源直接落「全部」
        return {"class": classes, "filters": filters, "list": []}

    def _prewarm(self, classes):
        # 后台预热各分组第一页：壳并发拉分类时命中内存，不抢 IO 不排队
        todo = [c for c in classes
                if "|g|" in c["type_id"]
                and c["type_id"] not in self._prewarmed
                and c["type_id"] not in self._page1]
        if not todo:
            return
        for c in todo:
            self._prewarmed.add(c["type_id"])

        def work():
            for c in todo:
                while self._fg_active > 0:
                    time.sleep(0.05)
                try:
                    tid = c["type_id"]
                    path = _unb64(tid.split("|")[0])
                    model = self._model(path)
                    if not model:
                        continue
                    gname = tid.rsplit("|g|", 1)[1]
                    where, args = self._where_group(model, gname)
                    lst = self._query_page(path, model, where, args, 1,
                                           tid=tid)
                    if lst:
                        self._page1[tid] = lst
                except Exception:
                    pass
        threading.Thread(target=work, daemon=True).start()

    def homeVideoContent(self):
        # 不给推荐列表，进源直接落「全部」
        return {"list": []}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        empty = {"list": [], "page": 1, "pagecount": 1,
                 "limit": self._page, "total": 0}
        return _safe(lambda: self._category(tid, pg, extend), empty)

    def _category(self, tid, pg, extend=None):
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        parts = str(tid).split("|")
        if len(parts) < 3:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": self._page, "total": 0}
        path = _unb64(parts[0])
        model = self._model(path)
        if not model:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": self._page, "total": 0}
        ext = self._parse_extend(extend)
        ext.pop("sort", None)  # 旧 sort 参数兼容不报错，忽略（排序已删）
        where, args, applied = self._build_conds(model, parts, ext)
        counts = self._counts(path)
        # total 估算：单维度筛选取该维度计数，多条件取各计数最小值，不现查 COUNT
        if parts[1] == "s":  # 旧排序 tid 当全部
            total = (counts or {}).get("total") or model.get("total") or 0
        elif parts[1] == "g":
            total = self._total_for(path, model, "g", parts[2])
        elif parts[1] in ("tg", "ae", "br"):
            partial = self._partial_if_needed(path, counts)
            tmap, amap, bmap, _est, counted = self._raw_counts(
                counts, partial)
            if parts[1] == "tg":
                tval = ext.get("theme_" + parts[2]) or ext.get("theme")
                if tval and THEME_GROUP_OF.get(tval) == parts[2]:
                    total = tmap.get(tval) or int(model.get("total") or 0)
                elif counted:
                    # 未选词合集 total 估算：组内词条数和封顶总量（重叠多算）
                    total = min(int((counts or {}).get("total") or
                                    model.get("total") or 0),
                                sum(tmap.get(w, 0) for w in
                                    dict(THEME_GROUPS).get(parts[2], [])))
                    total = total or int(model.get("total") or 0)
                else:
                    total = int(model.get("total") or 0)
            elif parts[1] == "br":
                bval = ext.get("brand")
                if bval:
                    total = bmap.get(bval) or int(model.get("total") or 0)
                else:
                    total = (counts or {}).get("total") or \
                        model.get("total") or 0
            else:
                aval = self._ext_actress(ext)
                if aval:
                    total = amap.get(aval) or int(model.get("total") or 0)
                else:
                    total = (counts or {}).get("total") or \
                        model.get("total") or 0
            applied = applied[1:]  # 入口本身已计入 total
        elif parts[1] in ("t", "a"):
            partial = None if (counts and counts.get("v", 0) >= 5
                               and "themes" in counts) \
                else self._partial(path)
            themes, actresses = self._theme_actress_lists(counts, partial)
            vals = themes if parts[1] == "t" else actresses
            want = "|".join(parts[2:])
            total = next((n for v, n in vals if v == want and n), 0) or \
                int(model.get("total") or 0)
            # 分类本身已计入 total，applied 里只留 ext 追加条件估算
            applied = applied[1:]
        else:
            total = self._total_for(path, model, "d",
                                    (parts[2], "|".join(parts[3:])))
        if counts and applied:
            # 组合筛选 total 按各维度占比连乘估算（独立假设），不现查 COUNT
            base_total = counts.get("total") or total or 1
            est = float(total or base_total)
            seen = set()
            for col, val in applied:
                if (col, val) in seen:
                    continue
                seen.add((col, val))
                if col == "__pic__":
                    est *= 0.8
                    continue
                if col == "__theme__":
                    vals = list(counts.get("themes") or []) or list(
                        (self._partial(path) or {}).get("themes") or [])
                elif col == "__actress__":
                    vals = list(counts.get("actresses") or []) or list(
                        (self._partial(path) or {}).get("actresses") or [])
                elif col == "__brand__":
                    vals = list(counts.get("brands") or []) or list(
                        (self._partial(path) or {}).get("brands") or [])
                else:
                    vals = list(counts["dims"].get(col, [])) + \
                        list((counts.get("dim_all") or {}).get(col, []))
                for v, n in vals:
                    if v == val:
                        est *= float(n) / float(base_total)
                        break
            total = max(1, int(round(est)))
        sig = str(tid) + "|" + json.dumps(
            ext, sort_keys=True, ensure_ascii=False)
        default = not ext
        if default and pg == 1 and str(tid) in self._page1:
            lst = list(self._page1[str(tid)])
        else:
            with self._fg_guard():
                lst = self._query_page(
                    path, model, where, args, pg,
                    tid=sig if not default else str(tid),
                    allow_ckpt=default)
            if default and pg == 1 and lst:
                self._page1[str(tid)] = list(lst)
        if len(lst) < self._page:
            total = (pg - 1) * self._page + len(lst) if pg > 1 else len(lst)
        elif int(total or 0) < pg * self._page:
            total = pg * self._page  # 估算 total 不小于已出满的页数
        pagecount = max(1, -(-int(total) // self._page)) if total else pg
        return {"list": lst, "page": pg, "pagecount": pagecount,
                "limit": self._page, "total": int(total)}

    def searchContent(self, key, quick=False, pg="1"):
        return _safe(lambda: self._search(key, pg),
                     {"list": [], "page": 1, "pagecount": 1,
                      "limit": self._page, "total": 0})

    def _search(self, key, pg):
        try:
            pg = max(1, int(pg))
        except Exception:
            pg = 1
        key = str(key or "").strip()
        if not key:
            return {"list": [], "page": pg, "pagecount": 1,
                    "limit": self._page, "total": 0}
        out = []
        with self._fg_guard():
            return self._search_locked(key, pg)

    def _search_locked(self, key, pg):
        out = []
        for path, _name in self._find_dbs():
            model = self._model(path)
            if not model:
                continue
            # 容易搜索：主题词认繁简变体，女优名/主题词在标题+分类+标签+
            # 备注+演员列里找，不只搜标题
            canon = THEME_MAP.get(key.lower())
            bcanon = BRAND_MAP.get(key.lower())
            words = THEME_VARIANTS[canon] if canon else \
                BRAND_VARIANTS[bcanon] if bcanon else [key]
            scols = self._text_cols(model, "theme")
            if model.get("actor") and model["actor"] not in scols:
                scols.append(model["actor"])
            where, args = self._where_text(scols, words)
            conn = self._conn(path)
            try:
                cols = list(dict.fromkeys(
                    [c for c in (model["title"], model.get("pic"),
                                 model.get("rem"), model.get("year"),
                                 model.get("area")) if c]))
                sql = "SELECT rowid AS __rid,%s FROM %s%s%s LIMIT 300" % (
                    ",".join(_qt(c) for c in cols),
                    _qt(model["table"]), where, self._order(model))
                deadline = time.time() + 2.5
                conn.set_progress_handler(
                    lambda: 1 if time.time() > deadline else 0, 2000)
                try:
                    for r in conn.execute(sql, args):
                        out.append(self._row_item(path, model, r))
                except sqlite3.OperationalError:
                    pass
            finally:
                conn.close()
        total = len(out)
        lst = out[(pg - 1) * self._page: pg * self._page]
        return {"list": lst, "page": pg,
                "pagecount": max(1, -(-total // self._page)),
                "limit": self._page, "total": total}

    def detailContent(self, ids):
        return _safe(lambda: self._detail(ids), {"list": []})

    def _detail(self, ids):
        if isinstance(ids, (list, tuple)):
            vid = str(ids[0]) if ids else ""
        else:
            vid = str(ids or "")
        b64path, _, rid = vid.partition("|")
        path = _unb64(b64path)
        model = self._model(path)
        if not model:
            return {"list": []}
        conn = self._conn(path)
        try:
            row = None
            try:
                row = conn.execute(
                    "SELECT * FROM %s WHERE rowid = ? LIMIT 1" % _qt(
                        model["table"]), (int(rid),)).fetchone()
            except Exception:
                row = None
            if row is None and model.get("id"):
                row = conn.execute(
                    "SELECT * FROM %s WHERE %s = ? LIMIT 1" % (
                        _qt(model["table"]), _qt(model["id"])),
                    (rid,)).fetchone()
                if row is None:  # id 类型不一致时按文本再查
                    row = conn.execute(
                        "SELECT * FROM %s WHERE CAST(%s AS TEXT) = ? LIMIT 1" % (
                            _qt(model["table"]), _qt(model["id"])),
                        (rid,)).fetchone()
            elif row is None:
                row = None
        finally:
            conn.close()
        if row is None:
            return {"list": []}
        title = str(row[model["title"]] or "").strip() or "未命名"
        pic = ""
        if model.get("pic"):
            v = row[model["pic"]]
            if isinstance(v, str) and v.startswith("http"):
                pic = v.strip()
        froms, tos = _parse_play(str(row[model["url"]] or ""))
        if not tos:
            froms, tos = ["直连"], ["播放$"]
        vod = {
            "vod_id": vid,
            "vod_name": title,
            "vod_pic": pic,
            "type_name": os.path.splitext(os.path.basename(path))[0],
            "vod_year": _col(row, model.get("year")),
            "vod_area": _col(row, model.get("area")),
            "vod_remarks": _col(row, model.get("rem")),
            "vod_actor": _col(row, model.get("actor")),
            "vod_director": _col(row, model.get("director")),
            "vod_content": _col(row, model.get("cont")),
            "vod_play_from": "$$$".join(froms),
            "vod_play_url": "$$$".join(tos),
        }
        return {"list": [vod]}

    def playerContent(self, flag, id, vipFlags=None):
        return _safe(lambda: self._player(flag, id),
                     {"parse": 1, "url": str(id or ""), "header": {}})

    def _player(self, flag, id):
        url = str(id or "").strip()
        if url.startswith(("magnet:", "ed2k://", "thunder://")):
            return {"parse": 0, "url": url, "header": {}}
        if MEDIA_RE.search(url) or url.startswith("http") and \
                re.search(r"/(hls|live|stream|play)/", url):
            m = re.match(r"(https?://[^/]+)", url)
            header = {"User-Agent": UA}
            if m:
                header["Referer"] = m.group(1) + "/"
            # V4：m3u8 先验证能剥出广告，剥到了才走本地代理；
            # 无广告/剥不出/拉取失败一律原直链，能播优先不拦截正片
            if getattr(self, "_ad", True) and ".m3u8" in url.lower():
                try:
                    data = self._rewrite_m3u8(url, header.get("Referer", ""))
                    if data:
                        port = _ensure_ad_proxy(self)
                        if port:
                            proxy = ("http://127.0.0.1:%d/pl.m3u8?u=%s&r=%s" % (
                                port, urllib.parse.quote(url, safe=""),
                                urllib.parse.quote(header.get("Referer", ""), safe="")))
                            return {"parse": 0, "url": proxy, "header": header}
                except Exception:
                    pass
            return {"parse": 0, "url": url, "header": header}
        # 网页地址交壳嗅探，绝不把网页当直链
        return {"parse": 1, "url": url, "header": {"User-Agent": UA}}

    # ---------- V4 去片头/拼接广告（本地代理 19439） ----------
    def _fetch_text(self, url, referer="", timeout=8):
        req = urllib.request.Request(url, headers={
            "User-Agent": UA, "Referer": referer or url,
            "Accept-Encoding": "identity"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(8 * 1024 * 1024 + 1)
            final = r.geturl()
        if len(raw) > 8 * 1024 * 1024:
            return None, url
        return raw.decode("utf-8", "replace"), final

    def _rewrite_m3u8(self, url, referer=""):
        """拉列表剥广告块。剥到广告返回 bytes；无广告/失败返回 None（回退直链）。"""
        if not hasattr(self, "_pl_cache"):
            self._pl_cache, self._pl_lock = {}, threading.Lock()
        with self._pl_lock:
            hit = self._pl_cache.get(url)
            if hit and time.time() - hit[0] < hit[2]:
                return hit[1]
        try:
            txt, final = self._fetch_text(url, referer)
            if not txt or "#EXTM3U" not in txt:
                return None
            if "#EXT-X-STREAM-INF" in txt:  # master：取最高码率子列表再剥
                best, bw, pending = None, -1, None
                for line in txt.splitlines():
                    s = line.strip()
                    if s.startswith("#EXT-X-STREAM-INF"):
                        m = re.search(r"BANDWIDTH=(\d+)", s)
                        pending = int(m.group(1)) if m else 0
                    elif s and not s.startswith("#") and pending is not None:
                        if pending > bw:
                            bw, best = pending, s
                        pending = None
                if not best:
                    return None
                txt, final = self._fetch_text(
                    urllib.parse.urljoin(final, best), referer or url)
                if not txt or "#EXTINF" not in txt:
                    return None
            if "#EXTINF" not in txt:
                return None
            data, dropped = _strip_ads(txt, final)
            if not data or not dropped:
                return None
            ttl = 1800 if "#EXT-X-ENDLIST" in txt else 5  # 直播短缓存防冻住
            with self._pl_lock:
                if len(self._pl_cache) > 64:
                    self._pl_cache.clear()
                self._pl_cache[url] = (time.time(), data, ttl)
            return data
        except Exception:
            return None

    def localProxy(self, param, *a, **k):
        try:
            if isinstance(param, (list, tuple)):
                param = param[0] if param else {}
            if isinstance(param, str):
                try:
                    param = json.loads(param)
                except Exception:
                    param = dict(x.split("=", 1) for x in param.split("&")
                                 if "=" in x)
            url = urllib.parse.unquote((param or {}).get("url") or "")
            data = self._rewrite_m3u8(url) if url else None
            if data:
                return [200, "application/vnd.apple.mpegurl", data, {}]
        except Exception:
            pass
        return [404, "text/plain", b"", {}]

    def proxy(self, param, *a, **k):
        return self.localProxy(param, *a, **k)

    def isVideoFormat(self, url):
        return bool(MEDIA_RE.search(str(url or "")))

    def manualVideoCheck(self):
        return False


# ---------- V4 广告剥离：播放列表层（同魔都4K/量子做法，能播优先） ----------
AD_PORT = 19439  # 避开 19431-19438 已占用端口


def _seg_host(u):
    try:
        return urllib.parse.urlparse(u).netloc.lower()
    except Exception:
        return ""


def _abs_uri_tags(tags, base):
    out = []
    for t in tags:
        out.append(re.sub(r'URI="([^"]+)"',
                          lambda m: 'URI="%s"' % urllib.parse.urljoin(base, m.group(1)),
                          t))
    return out


def _strip_ads(text, base_url):
    """剥片头/周期拼接广告。返回 (bytes|None, 剥掉分片数)。
    判定（任一命中才剥，拿不准不剥）：
    1) DISCONTINUITY 分隔的短块在长正片块之间（魔都：<=20s 且两侧>120s）；
    2) 同一短块周期重复出现（首分片同名 >=2 次且 <=60s）；
    3) 开头短块异域名（<=30s、正片>=120s、与主体域名不同）；
    4) 无分隔时异域名连续插入段（片头/中间/片尾，<=60s，主体占时长大头）。
    护栏：剥掉时长超过总时长 40% 或分片过半 -> 整表放弃回退直链。"""
    head, blocks, cur, pending = [], [], [], []
    seen_seg = False
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if s.startswith("#EXT-X-DISCONTINUITY") and "SEQUENCE" not in s:
            blocks.append(cur)
            cur, pending = [], []
            continue
        if s.startswith("#"):
            if not seen_seg and not cur and not pending and \
                    not s.startswith("#EXTINF"):
                head.append(s)
            else:
                pending.append(s)
            continue
        seen_seg = True
        dur = 0.0
        for t in pending:
            m = re.match(r"#EXTINF:([\d.]+)", t)
            if m:
                dur = float(m.group(1))
        cur.append({"dur": dur, "url": urllib.parse.urljoin(base_url, s),
                    "tags": pending})
        pending = []
    blocks.append(cur)
    blocks = [b for b in blocks if b]
    if not blocks:
        return None, 0
    all_segs = [seg for b in blocks for seg in b]
    total_dur = sum(s["dur"] for s in all_segs)
    if total_dur <= 0 or len(all_segs) < 3:
        return None, 0
    # 主体域名：按时长占大头者
    host_dur = {}
    for s in all_segs:
        host_dur[_seg_host(s["url"])] = host_dur.get(_seg_host(s["url"]), 0) + s["dur"]
    main_host = max(host_dur, key=host_dur.get)
    main_share = host_dur[main_host] / total_dur
    dir_dur = {}
    for s in all_segs:
        d = s["url"].rsplit("/", 1)[0]
        dir_dur[d] = dir_dur.get(d, 0) + s["dur"]
    main_dir = max(dir_dur, key=dir_dur.get)
    main_dir_share = dir_dur[main_dir] / total_dur

    drop = set()  # (block_idx, seg_idx)
    bdur = [sum(s["dur"] for s in b) for b in blocks]
    # 规则 2：周期重复短块
    first_name = {}
    for i, b in enumerate(blocks):
        first_name.setdefault(b[0]["url"].split("/")[-1].split("?")[0], []).append(i)
    for i, b in enumerate(blocks):
        name = b[0]["url"].split("/")[-1].split("?")[0]
        if len(first_name.get(name, [])) >= 2 and bdur[i] <= 60 and len(blocks) > 2:
            drop.update((i, j) for j in range(len(b)))
    # 规则 1：长正片之间的短块
    for i in range(1, len(blocks) - 1):
        if bdur[i] <= 20 and bdur[i - 1] > 120 and bdur[i + 1] > 120:
            drop.update((i, j) for j in range(len(blocks[i])))
    # 规则 3：开头异域名短块
    if len(blocks) > 1 and bdur[0] <= 30 and sum(bdur[1:]) >= 120 \
            and main_share >= 0.6:
        head_hosts = set(_seg_host(s["url"]) for s in blocks[0])
        head_dirs = set(s["url"].rsplit("/", 1)[0] for s in blocks[0])
        if main_host not in head_hosts or \
                (main_dir_share >= 0.6 and main_dir not in head_dirs):
            drop.update((0, j) for j in range(len(blocks[0])))
    # 规则 4：异域名/异目录连续插入段（逐块内找插入 run，量子异路径做法）
    def _is_main(s):
        if _seg_host(s["url"]) != main_host:
            return False
        if main_dir_share >= 0.6 and s["url"].rsplit("/", 1)[0] != main_dir:
            return False
        return True
    if main_share >= 0.6 and total_dur - host_dur[main_host] >= 3 or \
            main_dir_share >= 0.6 and total_dur - dir_dur[main_dir] >= 3:
        for i, b in enumerate(blocks):
            j = 0
            while j < len(b):
                if _is_main(b[j]):
                    j += 1
                    continue
                k = j
                while k < len(b) and not _is_main(b[k]):
                    k += 1
                run_dur = sum(b[t]["dur"] for t in range(j, k))
                flanked = (j > 0 and k < len(b)) or i == 0 or i == len(blocks) - 1
                # 片头 run 须短；中间/片尾 run <=60s
                limit = 30 if (i == 0 and j == 0) else 60
                if flanked and run_dur <= limit and \
                        total_dur - run_dur >= 120:
                    drop.update((i, t) for t in range(j, k))
                j = k
    if not drop:
        return None, 0
    drop_dur = sum(blocks[i][j]["dur"] for i, j in drop)
    if drop_dur > total_dur * 0.4 or len(drop) > len(all_segs) * 0.5:
        return None, 0
    out = [l for l in _abs_uri_tags(head, base_url)
           if "DISCONTINUITY" not in l]
    if not any(l.startswith("#EXTM3U") for l in out):
        out.insert(0, "#EXTM3U")
    if not any(l.startswith("#EXT-X-TARGETDURATION") for l in out):
        td = int(max(s["dur"] for s in all_segs)) + 1
        out.append("#EXT-X-TARGETDURATION:%d" % td)
    emitted_block = False
    for i, b in enumerate(blocks):
        kept = [s for j, s in enumerate(b) if (i, j) not in drop]
        if not kept:
            continue
        if emitted_block:
            out.append("#EXT-X-DISCONTINUITY")
        for s in kept:
            out.extend(_abs_uri_tags(s["tags"], base_url))
            out.append(s["url"])
        emitted_block = True
    if "#EXT-X-ENDLIST" in text:
        out.append("#EXT-X-ENDLIST")
    return ("\n".join(out) + "\n").encode("utf-8"), len(drop)


_ad_srv = [None, None]  # [port, spider]
_ad_srv_lock = threading.Lock()


def _ensure_ad_proxy(spider):
    """固定端口 19439 本地代理；已被本源旧实例占用则复用，被别的占则退随机端口。"""
    with _ad_srv_lock:
        if _ad_srv[0]:
            _ad_srv[1] = spider
            return _ad_srv[0]
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                try:
                    parsed = urllib.parse.urlparse(self.path)
                    if parsed.path == "/ping":
                        body = b"localdb-ad-proxy"
                        self.send_response(200)
                        self.send_header("Content-Length", str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                        return
                    qs = urllib.parse.parse_qs(parsed.query)
                    url = (qs.get("u") or [""])[0]
                    ref = (qs.get("r") or [""])[0]
                    sp = _ad_srv[1] or spider
                    data = sp._rewrite_m3u8(url, ref) if url else None
                    if data:
                        self.send_response(200)
                        self.send_header("Content-Type",
                                         "application/vnd.apple.mpegurl")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                    elif url:  # 剥不出就跳回原直链，能播优先
                        self.send_response(302)
                        self.send_header("Location", url)
                        self.end_headers()
                    else:
                        self.send_response(404)
                        self.end_headers()
                except Exception:
                    try:
                        self.send_response(502)
                        self.end_headers()
                    except Exception:
                        pass

        for port in (AD_PORT, 0):
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", port), H)
                threading.Thread(target=srv.serve_forever, daemon=True).start()
                _ad_srv[0] = srv.server_address[1]
                _ad_srv[1] = spider
                return _ad_srv[0]
            except Exception:
                if port == AD_PORT:
                    # 可能旧实例还活着：探活标记，活着就复用 19439
                    try:
                        req = urllib.request.Request(
                            "http://127.0.0.1:%d/ping" % AD_PORT)
                        with urllib.request.urlopen(req, timeout=2) as r:
                            if b"localdb-ad-proxy" in r.read():
                                _ad_srv[0] = AD_PORT
                                _ad_srv[1] = spider
                                return AD_PORT
                    except Exception:
                        pass
                continue
        return None


def _fmt_n(n):
    n = int(n or 0)
    if n >= 10000:
        return "%.1f万" % (n / 10000.0)
    return str(n)


def _col(row, col):
    if not col:
        return ""
    try:
        v = row[col]
    except Exception:
        return ""
    return "" if v is None else str(v).strip()


def _parse_play(raw):
    """播放地址字段 -> (线路名列表, 集列表)。支持 $$$ 多线、# 分集、集名$url。"""
    raw = raw.strip()
    if not raw:
        return [], []
    froms, tos = [], []
    lines = [l for l in raw.split("$$$") if l.strip()]
    for i, line in enumerate(lines):
        eps = []
        for ep in line.split("#"):
            ep = ep.strip()
            if not ep:
                continue
            if "$" in ep:
                name, _, u = ep.partition("$")
                name, u = name.strip(), u.strip()
                if not u.startswith(("http", "magnet:", "ed2k:")):
                    # 集名里带 $ 的纯直链兜底
                    if ep.startswith("http"):
                        name, u = "播放", ep
                    else:
                        continue
            else:
                name, u = "播放", ep
            if u:
                eps.append("%s$%s" % (name or "播放", u))
        if eps:
            froms.append("直连" if len(lines) == 1 else "线路%d" % (i + 1))
            tos.append("#".join(eps))
    return froms, tos
