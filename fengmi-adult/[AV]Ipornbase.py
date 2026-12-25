# AV空投軍團 FongMi 爬虫 v1.0.1（nl373，2026-12-01）
import re
import json
import gzip
import zlib
import urllib.parse
import html as html_mod


try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass


TIMEOUT_MS = 8000
_BRAND = "影视"
_LINE_MAIN = "默认线路"


def format_remarks(brand="影视", meta=""):
    clean_meta = str(meta or "").strip()
    clean_meta = re.sub(r"[\r\n\t]+", " ", clean_meta).strip()
    if clean_meta:
        return "%s | %s" % (brand, clean_meta)
    return brand


class Spider(BaseSpider):
    def __init__(self):
        super(Spider, self).__init__()
        self.siteUrl = "https://ipornbase.com"
        self.siteName = "AV空投軍團"
        self.tgGroup = "https://t.me/channel"
        self.brandActor = "TG群: @channel"
        self.brandDirector = "影视"
        self._ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        self.options = {}
        self.sections = [
            ("asian", "亞洲國產"),
            ("japanese", "日本AV"),
            ("uncensored-leak", "JAV無碼流出"),
            ("fc2", "FC2素人"),
            ("hentai", "裏番"),
            ("western", "歐美"),
            ("korean", "韓國直播"),
            ("ai", "AI短劇"),
        ]
        self.sorts = [
            ("new", "最近更新"),
            ("release", "最新發行"),
            ("today-hot", "今日熱門"),
            ("weekly-hot", "本週熱門"),
            ("monthly-hot", "本月熱門"),
            ("yearly-hot", "年度熱門"),
            ("hot", "總觀看數"),
        ]
        self.section_ids = []
        for tid, _name in self.sections:
            self.section_ids.append(tid)
        self.sort_values = []
        for value, _name in self.sorts:
            self.sort_values.append(value)
        self.makers_asian = [
            ("麻豆傳媒", "/film/name/%E9%BA%BB%E8%B1%86%E5%82%B3%E5%AA%92-%E9%BA%BB%E8%B1%86%E4%BC%A0%E5%AA%92"),
            ("糖心VLOG", "/film/name/%E7%B3%96%E5%BF%83vlog-%E7%B3%96%E5%BF%83vlog"),
            ("星空無限傳媒", "/film/name/%E6%98%9F%E7%A9%BA%E7%84%A1%E9%99%90%E5%82%B3%E5%AA%92-%E6%98%9F%E7%A9%BA%E6%97%A0%E9%99%90%E4%BC%A0%E5%AA%92"),
            ("蜜桃傳媒", "/film/name/%E8%9C%9C%E6%A1%83%E5%82%B3%E5%AA%92-%E8%9C%9C%E6%A1%83%E4%BC%A0%E5%AA%92"),
            ("香蕉視頻", "/film/name/%E9%A6%99%E8%95%89%E8%A6%96%E9%A0%BB-%E9%A6%99%E8%95%89%E8%A7%86%E9%A2%91"),
            ("天美傳媒", "/film/name/%E5%A4%A9%E7%BE%8E%E5%82%B3%E5%AA%92-%E5%A4%A9%E7%BE%8E%E4%BC%A0%E5%AA%92"),
            ("蕉點傳媒", "/film/name/%E8%95%89%E9%BB%9E%E5%82%B3%E5%AA%92-%E8%95%89%E7%82%B9%E4%BC%A0%E5%AA%92"),
            ("91制片廠", "/film/name/91%E5%88%B6%E7%89%87%E5%BB%A0-91%E5%88%B6%E7%89%87%E5%8E%82"),
            ("精東影業", "/film/name/%E7%B2%BE%E6%9D%B1%E5%BD%B1%E6%A5%AD"),
            ("愛豆傳媒", "/film/name/%E6%84%9B%E8%B1%86%E5%82%B3%E5%AA%92-%E7%88%B1%E8%B1%86%E4%BC%A0%E5%AA%92"),
            ("SWAG", "/film/name/swag"),
            ("皇家華人", "/film/name/%E7%9A%87%E5%AE%B6%E8%8F%AF%E4%BA%BA-%E7%9A%87%E5%AE%B6%E5%8D%8E%E4%BA%BA"),
            ("性視界傳媒", "/film/name/%E6%80%A7%E8%A6%96%E7%95%8C%E5%82%B3%E5%AA%92-%E6%80%A7%E8%A7%86%E7%95%8C%E4%BC%A0%E5%AA%92"),
            ("大象傳媒", "/film/name/%E5%A4%A7%E8%B1%A1%E5%82%B3%E5%AA%92-%E5%A4%A7%E8%B1%A1%E4%BC%A0%E5%AA%92"),
            ("兔子先生", "/film/name/%E5%85%94%E5%AD%90%E5%85%88%E7%94%9F"),
            ("SA國際傳媒", "/film/name/sa%E5%9C%8B%E9%9A%9B%E5%82%B3%E5%AA%92-sa%E5%9B%BD%E9%99%85%E4%BC%A0%E5%AA%92"),
            ("扣扣傳媒", "/film/name/%E6%89%A3%E6%89%A3%E5%82%B3%E5%AA%92-%E6%89%A3%E6%89%A3%E4%BC%A0%E5%AA%92"),
            ("91茄子", "/film/name/91%E8%8C%84%E5%AD%90"),
            ("PsychoPorn色控", "/film/name/psychoporn%E8%89%B2%E6%8E%A7"),
            ("FLICKO", "/film/name/flicko"),
            ("草莓視頻", "/film/name/%E8%8D%89%E8%8E%93%E8%A6%96%E9%A0%BB-%E8%8D%89%E8%8E%93%E8%A7%86%E9%A2%91"),
            ("愛神傳媒", "/film/name/%E6%84%9B%E7%A5%9E%E5%82%B3%E5%AA%92-%E7%88%B1%E7%A5%9E%E4%BC%A0%E5%AA%92"),
            ("果凍傳媒", "/film/name/%E6%9E%9C%E5%87%8D%E5%82%B3%E5%AA%92-%E6%9E%9C%E5%86%BB%E4%BC%A0%E5%AA%92"),
            ("烏托邦", "/film/name/%E7%83%8F%E6%89%98%E9%82%A6-%E4%B9%8C%E6%89%98%E9%82%A6"),
            ("絕對領域", "/film/name/%E7%B5%95%E5%B0%8D%E9%A0%98%E5%9F%9F"),
            ("杏吧原創", "/film/name/%E6%9D%8F%E5%90%A7%E5%8E%9F%E5%89%B5-%E6%9D%8F%E5%90%A7%E5%8E%9F%E5%88%9B"),
            ("渡邊傳媒", "/film/name/%E6%B8%A1%E9%82%8A%E5%82%B3%E5%AA%92-%E6%B8%A1%E8%BE%B9%E4%BC%A0%E5%AA%92"),
            ("貓爪影像", "/film/name/%E8%B2%93%E7%88%AA%E5%BD%B1%E5%83%8F"),
            ("起點傳媒", "/film/name/%E8%B5%B7%E9%BB%9E%E5%82%B3%E5%AA%92-%E8%B5%B7%E7%82%B9%E4%BC%A0%E5%AA%92"),
            ("抖陰影業", "/film/name/%E6%8A%96%E9%99%B0%E5%BD%B1%E6%A5%AD-%E6%8A%96%E9%98%B4%E5%BD%B1%E4%B8%9A"),
            ("HongKongDoll", "/film/name/hongkongdoll"),
            ("紅斯燈影像", "/film/name/%E7%B4%85%E6%96%AF%E7%87%88%E5%BD%B1%E5%83%8F"),
            ("69傳媒", "/film/name/69%E5%82%B3%E5%AA%92-69%E4%BC%A0%E5%AA%92"),
            ("猛料原創", "/film/name/%E7%8C%9B%E6%96%99%E5%8E%9F%E5%89%B5-%E7%8C%9B%E6%96%99%E5%8E%9F%E5%88%9B"),
            ("辣椒原創", "/film/name/%E8%BE%A3%E6%A4%92%E5%8E%9F%E5%89%B5"),
            ("Pussy Hunter", "/film/name/pussy-hunter"),
            ("三只狼", "/film/name/%E4%B8%89%E5%8F%AA%E7%8B%BC"),
            ("麻麻傳媒", "/film/name/%E9%BA%BB%E9%BA%BB%E5%82%B3%E5%AA%92-%E9%BA%BB%E9%BA%BB%E4%BC%A0%E5%AA%92"),
            ("樂播傳媒", "/film/name/%E6%A8%82%E6%92%AD%E5%82%B3%E5%AA%92-%E4%B9%90%E6%92%AD%E4%BC%A0%E5%AA%92"),
            ("葫蘆影業", "/film/name/%E8%91%AB%E8%98%86%E5%BD%B1%E6%A5%AD"),
            ("冠希傳媒", "/film/name/%E5%86%A0%E5%B8%8C%E5%82%B3%E5%AA%92-%E5%86%A0%E5%B8%8C%E4%BC%A0%E5%AA%92"),
            ("微密圈", "/film/name/%E5%BE%AE%E5%AF%86%E5%9C%88"),
            ("狂點映像", "/film/name/%E7%8B%82%E9%BB%9E%E6%98%A0%E5%83%8F-%E7%8B%82%E7%82%B9%E6%98%A0%E5%83%8F"),
            ("放浪傳媒", "/film/name/%E6%94%BE%E6%B5%AA%E5%82%B3%E5%AA%92-%E6%94%BE%E6%B5%AA%E4%BC%A0%E5%AA%92"),
            ("蝌蚪傳媒", "/film/name/%E8%9D%8C%E8%9A%AA%E5%82%B3%E5%AA%92-%E8%9D%8C%E8%9A%AA%E4%BC%A0%E5%AA%92"),
            ("愛妃傳媒", "/film/name/%E6%84%9B%E5%A6%83%E5%82%B3%E5%AA%92-%E7%88%B1%E5%A6%83%E4%BC%A0%E5%AA%92"),
            ("烏鴉傳媒", "/film/name/%E7%83%8F%E9%B4%89%E5%82%B3%E5%AA%92-%E4%B9%8C%E9%B8%A6%E4%BC%A0%E5%AA%92"),
            ("红斯灯影像", "/film/name/%E7%BA%A2%E6%96%AF%E7%81%AF%E5%BD%B1%E5%83%8F"),
            ("澀會傳媒", "/film/name/%E6%BE%80%E6%9C%83%E5%82%B3%E5%AA%92-%E6%B6%A9%E4%BC%9A%E4%BC%A0%E5%AA%92"),
            ("肉肉傳媒", "/film/name/%E8%82%89%E8%82%89%E5%82%B3%E5%AA%92-%E8%82%89%E8%82%89%E4%BC%A0%E5%AA%92"),
            ("維秘傳媒", "/film/name/%E7%B6%AD%E7%A7%98%E5%82%B3%E5%AA%92-%E7%BB%B4%E7%A7%98%E4%BC%A0%E5%AA%92"),
            ("千禧傳媒", "/film/name/%E5%8D%83%E7%A6%A7%E5%82%B3%E5%AA%92-%E5%8D%83%E7%A6%A7%E4%BC%A0%E5%AA%92"),
            ("維納斯", "/film/name/%E7%B6%AD%E7%B4%8D%E6%96%AF"),
            ("AV帝王", "/film/name/av%E5%B8%9D%E7%8E%8B"),
            ("長治傳媒", "/film/name/%E9%95%B7%E6%B2%BB%E5%82%B3%E5%AA%92-%E9%95%BF%E6%B2%BB%E4%BC%A0%E5%AA%92"),
            ("巨象娛樂", "/film/name/%E5%B7%A8%E8%B1%A1%E5%A8%9B%E6%A8%82"),
            ("Mini傳媒", "/film/name/mini%E5%82%B3%E5%AA%92-mini%E4%BC%A0%E5%AA%92"),
            ("猫爪影像", "/film/name/%E7%8C%AB%E7%88%AA%E5%BD%B1%E5%83%8F"),
            ("麥尼傳媒", "/film/name/%E9%BA%A5%E5%B0%BC%E5%82%B3%E5%AA%92-%E9%BA%A6%E5%B0%BC%E4%BC%A0%E5%AA%92"),
            ("叮叮映畫", "/film/name/%E5%8F%AE%E5%8F%AE%E6%98%A0%E7%95%AB"),
            ("巨鹿娛樂", "/film/name/%E5%B7%A8%E9%B9%BF%E5%A8%9B%E6%A8%82-%E5%B7%A8%E9%B9%BF%E5%A8%B1%E4%B9%90"),
            ("青銅映畫", "/film/name/%E9%9D%92%E9%8A%85%E6%98%A0%E7%95%AB"),
            ("桃花源", "/film/name/%E6%A1%83%E8%8A%B1%E6%BA%90"),
            ("開心鬼傳媒", "/film/name/%E9%96%8B%E5%BF%83%E9%AC%BC%E5%82%B3%E5%AA%92-%E5%BC%80%E5%BF%83%E9%AC%BC%E4%BC%A0%E5%AA%92"),
            ("葵心娛樂", "/film/name/%E8%91%B5%E5%BF%83%E5%A8%9B%E6%A8%82-%E8%91%B5%E5%BF%83%E5%A8%B1%E4%B9%90"),
            ("TWAV", "/film/name/twav"),
            ("偶蜜國際", "/film/name/%E5%81%B6%E8%9C%9C%E5%9C%8B%E9%9A%9B"),
            ("愛汙傳媒", "/film/name/%E6%84%9B%E6%B1%99%E5%82%B3%E5%AA%92-%E7%88%B1%E6%B1%A1%E4%BC%A0%E5%AA%92"),
            ("BilBli", "/film/name/bilbli"),
            ("紅感影像", "/film/name/%E7%B4%85%E6%84%9F%E5%BD%B1%E5%83%8F"),
            ("光頭傳媒", "/film/name/%E5%85%89%E9%A0%AD%E5%82%B3%E5%AA%92"),
            ("LMG影業", "/film/name/lmg%E5%BD%B1%E6%A5%AD-lmg%E5%BD%B1%E4%B8%9A"),
            ("愛醬視頻", "/film/name/%E6%84%9B%E9%86%AC%E8%A6%96%E9%A0%BB-%E7%88%B1%E9%85%B1%E8%A7%86%E9%A2%91"),
            ("O-STAR", "/film/name/o-star"),
            ("蘿莉社", "/film/name/%E8%98%BF%E8%8E%89%E7%A4%BE-%E8%90%9D%E8%8E%89%E7%A4%BE"),
        ]
        self.makers_japanese = [
            ("MOODYZ", "/film/name/moodyz"),
            ("S1 NO.1 STYLE", "/film/name/s1-no1-style"),
            ("マドンナ(Madonna)", "/film/name/%E3%83%9E%E3%83%89%E3%83%B3%E3%83%8Amadonna"),
            ("IDEA POCKET", "/film/name/idea-pocket"),
            ("SOD Create", "/film/name/sod-create"),
            ("Attackers", "/film/name/attackers"),
            ("PRESTIGE,プレステージ", "/film/name/prestige%E3%83%97%E3%83%AC%E3%82%B9%E3%83%86%E3%83%BC%E3%82%B8"),
            ("ダスッ！", "/film/name/%E3%83%80%E3%82%B9%E3%83%83%EF%BC%81"),
            ("本中", "/film/name/%E6%9C%AC%E4%B8%AD"),
            ("プレミアム", "/film/name/%E3%83%97%E3%83%AC%E3%83%9F%E3%82%A2%E3%83%A0"),
            ("FALENO", "/film/name/faleno"),
            ("kawaii", "/film/name/kawaii"),
            ("溜池ゴロー", "/film/name/%E6%BA%9C%E6%B1%A0%E3%82%B4%E3%83%AD%E3%83%BC"),
            ("Hunter", "/film/name/hunter"),
            ("Fitch", "/film/name/fitch"),
            ("ワンズファクトリー", "/film/name/%E3%83%AF%E3%83%B3%E3%82%BA%E3%83%95%E3%82%A1%E3%82%AF%E3%83%88%E3%83%AA%E3%83%BC"),
            ("OPPAI", "/film/name/oppai"),
            ("E-BODY", "/film/name/e-body"),
            ("ケイ・エム・プロデュース", "/film/name/%E3%82%B1%E3%82%A4%E3%83%BB%E3%82%A8%E3%83%A0%E3%83%BB%E3%83%97%E3%83%AD%E3%83%87%E3%83%A5%E3%83%BC%E3%82%B9"),
            ("SODクリエイト", "/film/name/sod%E3%82%AF%E3%83%AA%E3%82%A8%E3%82%A4%E3%83%88"),
            ("プラネットプラス", "/film/name/%E3%83%97%E3%83%A9%E3%83%8D%E3%83%83%E3%83%88%E3%83%97%E3%83%A9%E3%82%B9"),
            ("VENUS", "/film/name/venus"),
            ("無垢", "/film/name/%E7%84%A1%E5%9E%A2"),
            ("ディープス", "/film/name/%E3%83%87%E3%82%A3%E3%83%BC%E3%83%97%E3%82%B9"),
            ("Glory Quest", "/film/name/glory-quest"),
            ("DAHLIA", "/film/name/dahlia"),
            ("美", "/film/name/%E7%BE%8E"),
            ("ナチュラルハイ", "/film/name/%E3%83%8A%E3%83%81%E3%83%A5%E3%83%A9%E3%83%AB%E3%83%8F%E3%82%A4"),
            ("LUNATICS", "/film/name/lunatics"),
            ("タカラ映像", "/film/name/%E3%82%BF%E3%82%AB%E3%83%A9%E6%98%A0%E5%83%8F"),
            ("アリスJAPAN", "/film/name/%E3%82%A2%E3%83%AA%E3%82%B9japan"),
            ("センタービレッジ", "/film/name/%E3%82%BB%E3%83%B3%E3%82%BF%E3%83%BC%E3%83%93%E3%83%AC%E3%83%83%E3%82%B8"),
            ("ROYAL", "/film/name/royal"),
            ("First Star", "/film/name/first-star"),
            ("マキシング", "/film/name/%E3%83%9E%E3%82%AD%E3%82%B7%E3%83%B3%E3%82%B0"),
            ("S-Cute", "/film/name/s-cute"),
            ("エムズビデオグループ", "/film/name/%E3%82%A8%E3%83%A0%E3%82%BA%E3%83%93%E3%83%87%E3%82%AA%E3%82%B0%E3%83%AB%E3%83%BC%E3%83%97"),
            ("ABC", "/film/name/abc-%E5%A6%84%E6%83%B3%E6%97%8F"),
            ("JET映像", "/film/name/jet%E6%98%A0%E5%83%8F"),
            ("セレブの友", "/film/name/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B"),
            ("桃太郎映像出版", "/film/name/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88"),
            ("ながえスタイル", "/film/name/%E3%81%AA%E3%81%8C%E3%81%88%E3%82%B9%E3%82%BF%E3%82%A4%E3%83%AB"),
            ("ナンパJAPAN", "/film/name/%E3%83%8A%E3%83%B3%E3%83%91japan"),
            ("MERCURY（マーキュリー）", "/film/name/mercury%EF%BC%88%E3%83%9E%E3%83%BC%E3%82%AD%E3%83%A5%E3%83%AA%E3%83%BC%EF%BC%89"),
            ("FALENO TUBE", "/film/name/faleno-tube"),
            ("アイエナジー", "/film/name/%E3%82%A2%E3%82%A4%E3%82%A8%E3%83%8A%E3%82%B8%E3%83%BC"),
            ("Aurora Project Annex", "/film/name/aurora-project-annex"),
            ("赤面女子", "/film/name/%E8%B5%A4%E9%9D%A2%E5%A5%B3%E5%AD%90"),
            ("俺の素人Z", "/film/name/%E4%BF%BA%E3%81%AE%E7%B4%A0%E4%BA%BAz"),
            ("えむっ娘ラボ", "/film/name/%E3%81%88%E3%82%80%E3%81%A3%E5%A8%98%E3%83%A9%E3%83%9C"),
            ("AVS", "/film/name/avs"),
            ("FC2", "/film/name/fc2"),
            ("kira☆kira", "/film/name/kira%E2%98%86kira"),
            ("DOC", "/film/name/doc"),
            ("クリスタル映像", "/film/name/%E3%82%AF%E3%83%AA%E3%82%B9%E3%82%BF%E3%83%AB%E6%98%A0%E5%83%8F"),
            ("マックスエー", "/film/name/%E3%83%9E%E3%83%83%E3%82%AF%E3%82%B9%E3%82%A8%E3%83%BC"),
            ("FunCity", "/film/name/funcity-%E5%A6%84%E6%83%B3%E6%97%8F"),
            ("SWITCH", "/film/name/switch"),
            ("バルタン", "/film/name/%E3%83%90%E3%83%AB%E3%82%BF%E3%83%B3"),
            ("ROCKET", "/film/name/rocket"),
            ("かぐや姫Pt", "/film/name/%E3%81%8B%E3%81%90%E3%82%84%E5%A7%ABpt-%E5%A6%84%E6%83%B3%E6%97%8F"),
            ("山と空", "/film/name/%E5%B1%B1%E3%81%A8%E7%A9%BA"),
            ("パコパコ団とゆかいな仲間たち", "/film/name/%E3%83%91%E3%82%B3%E3%83%91%E3%82%B3%E5%9B%A3%E3%81%A8%E3%82%86%E3%81%8B%E3%81%84%E3%81%AA%E4%BB%B2%E9%96%93%E3%81%9F%E3%81%A1"),
            ("Dogma", "/film/name/dogma"),
            ("BeFree", "/film/name/befree"),
            ("ワープエンタテインメント", "/film/name/%E3%83%AF%E3%83%BC%E3%83%97%E3%82%A8%E3%83%B3%E3%82%BF%E3%83%86%E3%82%A4%E3%83%B3%E3%83%A1%E3%83%B3%E3%83%88"),
            ("Hsoda", "/film/name/hsoda"),
            ("ルビー", "/film/name/%E3%83%AB%E3%83%93%E3%83%BC"),
            ("h.m.p", "/film/name/hmp"),
            ("KSB企画", "/film/name/ksb%E4%BC%81%E7%94%BB-%E3%82%A8%E3%83%9E%E3%83%8B%E3%82%A8%E3%83%AB"),
            ("はじめ企画", "/film/name/%E3%81%AF%E3%81%98%E3%82%81%E4%BC%81%E7%94%BB"),
            ("ミセスの素顔", "/film/name/%E3%83%9F%E3%82%BB%E3%82%B9%E3%81%AE%E7%B4%A0%E9%A1%94-%E3%82%A8%E3%83%9E%E3%83%8B%E3%82%A8%E3%83%AB"),
            ("ビッグモーカル", "/film/name/%E3%83%93%E3%83%83%E3%82%B0%E3%83%A2%E3%83%BC%E3%82%AB%E3%83%AB"),
            ("マザー", "/film/name/%E3%83%9E%E3%82%B6%E3%83%BC"),
            ("魔人petit", "/film/name/%E9%AD%94%E4%BA%BApetit"),
            ("スカイハイ", "/film/name/%E3%82%B9%E3%82%AB%E3%82%A4%E3%83%8F%E3%82%A4"),
            ("MILK", "/film/name/milk"),
            ("Tokyo-Hot", "/film/name/tokyo-hot"),
            ("Queen Bee", "/film/name/queen-bee"),
            ("ひよこ", "/film/name/%E3%81%B2%E3%82%88%E3%81%93"),
            ("ホットエンターテイメント", "/film/name/%E3%83%9B%E3%83%83%E3%83%88%E3%82%A8%E3%83%B3%E3%82%BF%E3%83%BC%E3%83%86%E3%82%A4%E3%83%A1%E3%83%B3%E3%83%88"),
            ("サディスティックヴィレッジ", "/film/name/%E3%82%B5%E3%83%87%E3%82%A3%E3%82%B9%E3%83%86%E3%82%A3%E3%83%83%E3%82%AF%E3%83%B4%E3%82%A3%E3%83%AC%E3%83%83%E3%82%B8"),
            ("ヒビノ", "/film/name/%E3%83%92%E3%83%93%E3%83%8E"),
            ("ROOKIE", "/film/name/rookie"),
            ("カルマ", "/film/name/%E3%82%AB%E3%83%AB%E3%83%9E"),
            ("DANDY", "/film/name/dandy"),
            ("KANBi", "/film/name/kanbi"),
            ("ハラスメント", "/film/name/%E3%83%8F%E3%83%A9%E3%82%B9%E3%83%A1%E3%83%B3%E3%83%88"),
            ("グラッツコーポレーション", "/film/name/%E3%82%B0%E3%83%A9%E3%83%83%E3%83%84%E3%82%B3%E3%83%BC%E3%83%9D%E3%83%AC%E3%83%BC%E3%82%B7%E3%83%A7%E3%83%B3"),
            ("OFFICE K’S", "/film/name/office-k%E2%80%99s"),
            ("MBM", "/film/name/mbm"),
            ("MARRION", "/film/name/marrion"),
            ("ナンパTV", "/film/name/%E3%83%8A%E3%83%B3%E3%83%91tv"),
            ("ドリームチケット", "/film/name/%E3%83%89%E3%83%AA%E3%83%BC%E3%83%A0%E3%83%81%E3%82%B1%E3%83%83%E3%83%88"),
            ("ネクスト", "/film/name/%E3%83%8D%E3%82%AF%E3%82%B9%E3%83%88"),
            ("Materiall", "/film/name/materiall"),
        ]

    def init(self, extend=""):
        url = ""
        if isinstance(extend, dict):
            url = str(extend.get("url") or "").strip()
        elif isinstance(extend, str):
            try:
                obj = json.loads(extend)
                if isinstance(obj, dict):
                    url = str(obj.get("url") or "").strip()
                else:
                    url = extend.strip()
            except Exception:
                url = extend.strip()
        if url:
            url = url.rstrip("/")
            if url.startswith("http"):
                self.siteUrl = url

    def isVideoFormat(self, url):
        url = str(url or "")
        if url.endswith(".m3u8"):
            return True
        if ".m3u8?" in url:
            return True
        if url.endswith(".mp4"):
            return True
        if ".mp4?" in url:
            return True
        return False

    def manualVideoCheck(self):
        return False

    def destroy(self):
        self.options = {}
        return None

    def _to_int(self, value, default=0):
        try:
            return int(value)
        except Exception:
            try:
                return int(str(value).strip())
            except Exception:
                return default

    def _fetch(self, url, referer=None):
        headers = {
            "User-Agent": self._ua,
            "Referer": referer or self.siteUrl + "/",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
        }
        options = {
            "headers": headers,
            "timeout": TIMEOUT_MS,
            "buffer": 3,
        }
        for _attempt in range(2):
            try:
                resp = self.net.req(url, options)
            except Exception:
                resp = {}
            if resp and not resp.get("error"):
                code = resp.get("code", 0)
                if 200 <= code < 300:
                    raw = resp.get("content", b"")
                    if isinstance(raw, str):
                        raw = raw.encode("utf-8")
                    if raw[:2] == b"\x1f\x8b":
                        try:
                            return gzip.decompress(raw)
                        except Exception:
                            return raw
                    if raw[:2] == b"x\x9c" or raw[:2] == b"x\xda":
                        try:
                            return zlib.decompress(raw)
                        except Exception:
                            return raw
                    return raw
        return b""

    def _fetch_html(self, url, referer=None):
        raw = self._fetch(url, referer)
        if isinstance(raw, bytes):
            return raw.decode("utf-8", "ignore")
        if isinstance(raw, str):
            return raw
        return ""

    def _clean(self, text):
        if text is None:
            return ""
        out = str(text)
        out = re.sub(r"<[^>]+>", "", out)
        out = html_mod.unescape(out)
        out = re.sub(r"\s+", " ", out).strip()
        return out

    def _clean_ep_name(self, text):
        name = self._clean(text)
        for bad in ("$", "#", "@@@"):
            name = name.replace(bad, " ")
        name = re.sub(r"\s+", " ", name).strip()
        return name

    def _abs_url(self, url):
        url = str(url or "").strip()
        if not url:
            return ""
        if url.startswith("http"):
            return url
        if url.startswith("//"):
            return "https:" + url
        if url.startswith("/"):
            return self.siteUrl + url
        return self.siteUrl + "/" + url

    def _mime_of(self, raw):
        if not raw:
            return ""
        if raw[:3] == b"\xff\xd8\xff":
            return "image/jpeg"
        if raw[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if raw[:6] in (b"GIF87a", b"GIF89a"):
            return "image/gif"
        if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
            return "image/webp"
        return ""

    def _proxy_pic(self, url):
        url = self._abs_url(url)
        if not url:
            return ""
        try:
            return self.proxyUrl({
                "type": "img",
                "url": url
            })
        except Exception:
            return "%s@Referer=%s@User-Agent=%s" % (
                url,
                self.siteUrl + "/",
                urllib.parse.quote(self._ua, safe="")
            )

    def _brand_head(self):
        host = self.siteUrl.replace("https://", "").replace("http://", "")
        return [
            "影视官方交流群：@channel",
            "当前主站：" + host,
            "━" * 28,
            "━" * 7
        ]

    def _brand_content(self, title, type_name, vid, rec_names):
        lines = self._brand_head()
        lines.append("片名：" + title)
        if type_name:
            lines.append("分类：" + type_name)
        lines.append("片源：" + _BRAND)
        lines.append("编号：" + str(vid))
        if rec_names:
            lines.append("相关推荐：" + "、".join(rec_names[:6]))
        lines.append("━" * 7)
        lines.append("影视 | TG群: @channel")
        return "\n".join(lines)

    def _cards(self, html_data):
        cards = []
        if not html_data:
            return cards
        pics = {}
        for m in re.finditer(
            r'href="([^"]*/video/[^"]+)"[^>]*>\s*(?:<picture>.*?</picture>\s*)?<img[^>]+src="([^"]+)"',
            html_data,
            re.S
        ):
            vid = m.group(1).rsplit("/", 1)[-1]
            if vid and vid not in pics:
                pics[vid] = m.group(2)
        badges = {}
        for m in re.finditer(
            r'<a href="([^"]*/video/[^"]+)">\s*<img[^>]+>\s*</a>\s*<div class="video-badge">\s*<span class="count-number">([^<]*)</span>',
            html_data,
            re.S
        ):
            vid = m.group(1).rsplit("/", 1)[-1]
            if vid and vid not in badges:
                badges[vid] = self._clean(m.group(2))
        seen = set()
        for m in re.finditer(
            r'<div class="videotitle[^"]*"><a href="([^"]*/video/[^"]+)"[^>]*>([^<]+)</a>',
            html_data
        ):
            vid = m.group(1).rsplit("/", 1)[-1]
            title = self._clean(m.group(2))
            if not vid or not title or vid in seen:
                continue
            seen.add(vid)
            cards.append({
                "vod_id": "vod/" + vid,
                "vod_name": title,
                "vod_pic": self._proxy_pic(pics.get(vid, "")),
                "vod_remarks": format_remarks("影视", badges.get(vid, "")),
                "style": {
                    "type": "rect",
                    "ratio": 1.78
                }
            })
        return cards

    def _pager_last(self, html_data):
        if not html_data:
            return -1
        m = re.search(
            r'<ul class="pagination[^"]*">(.*?)</ul>',
            html_data,
            re.S
        )
        if not m:
            return -1
        nums = re.findall(r"[?&]page=(\d+)", m.group(1))
        if not nums:
            return -1
        return max(int(n) for n in nums)

    def _page(self, cards, pg, limit, last_idx, last_count):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not cards:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": limit,
                "total": 0
            }
        if last_idx < 0:
            return {
                "list": cards,
                "page": pg,
                "pagecount": 1,
                "limit": limit,
                "total": len(cards)
            }
        pagecount = last_idx + 1
        if pg - 1 >= last_idx:
            total = last_idx * limit + len(cards)
        elif last_count is None:
            total = len(cards)
        else:
            total = last_idx * limit + last_count
        return {
            "list": cards,
            "page": pg,
            "pagecount": pagecount,
            "limit": limit,
            "total": total
        }

    def _list_path(self, tid, idx, ext):
        if not isinstance(ext, dict):
            ext = {}
        maker = str(ext.get("maker") or "")
        sub = str(ext.get("sub") or "")
        sort = str(ext.get("sort") or "new")
        if sort not in self.sort_values:
            sort = "new"
        if maker.startswith("/film/name/"):
            return maker + "?page=" + str(idx)
        if tid in self.section_ids and sub == "1":
            return (
                "/" + tid
                + "/new?field_video_tags_target_id=1&sort_by=created&page="
                + str(idx)
            )
        if tid in self.section_ids:
            return "/" + tid + "/" + sort + "?page=" + str(idx)
        return "/" + tid + "?page=" + str(idx)

    def _page_param(self, base, idx):
        if "?" in base:
            return base + "&page=" + str(idx)
        return base + "?page=" + str(idx)

    def _search_bases(self, key):
        q = urllib.parse.quote(key)
        qs = urllib.parse.quote(key, safe="")
        return [
            "/search?fulltext=" + q,
            "/search?fulltext=" + q + "*",
            "/tags/" + qs
        ]

    def _srcs(self, html_data):
        eps = []
        if not html_data:
            return eps
        m = re.search(r"window\.m3u8List\s*=\s*(\[.*?\])", html_data, re.S)
        if m:
            try:
                parsed = json.loads(m.group(1))
                if isinstance(parsed, list):
                    eps = [x for x in parsed if x]
            except Exception:
                eps = re.findall(r'"(https?://[^"]+)"', m.group(1))
        if not eps:
            eps = re.findall(r'"contentUrl"\s*:\s*"(https?://[^"]+)"', html_data)
        out = []
        seen = set()
        for url in eps:
            if url and url not in seen:
                seen.add(url)
                out.append(url)
        return out

    def _related(self, html_data, self_vid):
        recs = []
        if not html_data:
            return recs
        seen = set()
        seen.add(self_vid)
        for m in re.finditer(
            r'<div class="videotitle[^"]*"><a href="([^"]*/video/[^"]+)"[^>]*>([^<]+)</a>',
            html_data
        ):
            vid = m.group(1).rsplit("/", 1)[-1]
            title = self._clean(m.group(2))
            if not vid or not title or vid in seen:
                continue
            seen.add(vid)
            recs.append((vid, title))
        return recs

    def _parse_detail(self, html_data, vid):
        det = {
            "title": vid,
            "pic": "",
            "desc": "",
            "year": "",
            "channel": "",
            "sn": "",
            "tags": [],
            "eps": [],
            "recs": []
        }
        if not html_data:
            return det
        tm = re.search(r'<h1 class="vdtitle">([^<]+)', html_data)
        if tm:
            title = self._clean(tm.group(1))
            if title:
                det["title"] = title
        pm = re.search(r'<meta property="og:image:url" content="([^"]+)"', html_data)
        if pm:
            det["pic"] = pm.group(1)
        if not det["pic"]:
            vm = re.search(r'<video[^>]+poster="([^"]+)"', html_data)
            if vm:
                det["pic"] = self._abs_url(vm.group(1))
        dm = re.search(r'<meta name="description" content="([^"]*)"', html_data)
        if dm:
            det["desc"] = self._clean(dm.group(1))
        ym = re.search(
            r'field--name-field-video-releasedate.*?<time[^>]*>(\d{4})',
            html_data,
            re.S
        )
        if ym:
            det["year"] = ym.group(1)
        cm = re.search(
            r'field--name-field-video-channel[^>]*>.*?<div class="field--item[^"]*">(.*?)</div>',
            html_data,
            re.S
        )
        if cm:
            det["channel"] = self._clean(cm.group(1))
        sm = re.search(
            r'field--name-field-video-sn[^>]*>.*?<div class="field--item[^"]*">([^<]*)</div>',
            html_data,
            re.S
        )
        if sm:
            det["sn"] = self._clean(sm.group(1))
        gm = re.search(
            r'標籤</div>\s*<div class="field__items">(.*?)</div>',
            html_data,
            re.S
        )
        if gm:
            tags = []
            for tag in re.findall(r'>([^<>]{1,30})</a>', gm.group(1)):
                tag = tag.strip().lstrip("#")
                if tag:
                    tags.append(tag)
            det["tags"] = tags
        det["eps"] = self._srcs(html_data)
        det["recs"] = self._related(html_data, vid)
        return det

    def _detail(self, video_id):
        vid = str(video_id or "").strip()
        if not vid:
            return {"list": [], "msg": "缺少影片 ID"}
        if vid.startswith("special/"):
            return self._special_detail(vid[8:])
        if vid.startswith("vod/"):
            vid = vid[4:]
        if not vid:
            return {"list": [], "msg": "缺少影片 ID"}
        html_data = self._fetch_html(self.siteUrl + "/video/" + vid, referer=self.siteUrl + "/")
        if not html_data:
            return {"list": [], "msg": "详情页拉取失败"}
        if not re.search(r'<h1 class="vdtitle">', html_data):
            return {"list": [], "msg": "影片不存在"}
        det = self._parse_detail(html_data, vid)
        title = det["title"]
        rec_names = []
        for _rec_vid, rec_title in det["recs"]:
            rec_names.append(rec_title)
        if det["desc"]:
            lines = self._brand_head()
            lines.append(det["desc"])
            lines.append("━" * 7)
            lines.append("影视 | TG群: @channel")
            content = "\n".join(lines)
        else:
            content = self._brand_content(
                title,
                det["channel"],
                det["sn"] or vid,
                rec_names
            )
        episodes = []
        for i in range(len(det["eps"])):
            episodes.append("線路" + str(i + 1) + "$vod/" + vid + "/" + str(i))
        for rec_vid, rec_title in det["recs"]:
            name = self._clean_ep_name(rec_title)
            if not name:
                continue
            value = "vod/" + rec_vid + "/0@@@" + name
            episodes.append(name + "$" + value)
        if not episodes:
            episodes.append("正片$vod/" + vid + "/0")
        remark = ""
        if len(det["eps"]) > 1:
            remark = str(len(det["eps"])) + "線"
        elif not det["eps"]:
            remark = "來源失效"
        vod = {
            "vod_id": video_id,
            "vod_name": title,
            "vod_pic": self._proxy_pic(det["pic"]),
            "vod_bg": det["pic"],
            "vod_background": det["pic"],
            "vod_banner": det["pic"],
            "vod_remarks": format_remarks("影视", remark),
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": content,
            "vod_play_from": _LINE_MAIN,
            "vod_play_url": "#".join(episodes),
        }
        if det["channel"]:
            vod["type_name"] = det["channel"]
        if det["year"]:
            vod["vod_year"] = det["year"]
        if det["tags"]:
            vod["vod_tag"] = "、".join(det["tags"][:12])
        return {"list": [vod]}

    def _special_detail(self, slug):
        slug = str(slug or "").strip().strip("/")
        if not slug:
            return {"list": [], "msg": "缺少合輯 ID"}
        title = ""
        all_cards = []
        for idx in range(10):
            if idx == 0:
                url = self.siteUrl + "/special/" + slug
            else:
                url = self.siteUrl + "/special/" + slug + "?page=" + str(idx)
            html_data = self._fetch_html(url, referer=self.siteUrl + "/")
            if not html_data:
                break
            if idx == 0:
                tm = re.search(r"<title>([^<]+)</title>", html_data, re.I)
                if tm:
                    title = self._clean(tm.group(1))
                    title = title.split(" | ")[0].strip()
            cards = self._cards(html_data)
            if not cards:
                break
            all_cards.extend(cards)
            last = self._pager_last(html_data)
            if last < 0 or idx >= last:
                break
        if not all_cards:
            return {"list": [], "msg": "合輯拉取失败"}
        if not title:
            title = slug
        episodes = []
        for card in all_cards:
            card_id = str(card.get("vod_id") or "")
            card_name = str(card.get("vod_name") or "")
            if not card_id.startswith("vod/") or not card_name:
                continue
            name = self._clean_ep_name(card_name)
            if not name:
                continue
            value = card_id + "/0@@@" + name
            episodes.append(name + "$" + value)
        if not episodes:
            return {"list": [], "msg": "合輯為空"}
        rec_names = []
        for card in all_cards[:6]:
            rec_names.append(str(card.get("vod_name") or ""))
        content = self._brand_content(title, "精選片單", slug, rec_names)
        first_pic = str(all_cards[0].get("vod_pic") or "")
        vod = {
            "vod_id": "special/" + slug,
            "vod_name": title,
            "vod_pic": first_pic,
            "vod_remarks": format_remarks("影视", str(len(all_cards)) + "部"),
            "style": {"type": "rect", "ratio": 1.78},
            "vod_actor": self.brandActor,
            "vod_director": self.brandDirector,
            "vod_content": content,
            "vod_play_from": _LINE_MAIN,
            "vod_play_url": "#".join(episodes),
        }
        return {"list": [vod]}

    def _special_category(self, pg):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if pg > 1:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": 14,
                "total": 0
            }
        html_data = self._fetch_html(self.siteUrl + "/special", referer=self.siteUrl + "/")
        cards = []
        if html_data:
            seen = set()
            for m in re.finditer(
                r'<a[^>]*href="(/special/([a-z0-9\-/]+))"[^>]*>([^<]{1,60})</a>',
                html_data
            ):
                slug = m.group(2)
                title = self._clean(m.group(3))
                if not slug or not title or slug in seen:
                    continue
                seen.add(slug)
                cards.append({
                    "vod_id": "special/" + slug,
                    "vod_name": title,
                    "vod_pic": "",
                    "vod_remarks": format_remarks("影视", "精選片單")
                })
        return {
            "list": cards,
            "page": pg,
            "pagecount": 1,
            "limit": 14,
            "total": len(cards)
        }

    def detailContent(self, ids):
        if not ids:
            return {"list": []}
        vods = []
        for video_id in ids:
            det = self._detail(video_id)
            items = det.get("list") or []
            if not items:
                return {
                    "list": [],
                    "msg": det.get("msg") or "详情拉取失败"
                }
            vods.extend(items)
        return {"list": vods}

    def playerContent(self, flag, id, vipFlags):
        if not isinstance(vipFlags, list):
            vipFlags = []
        raw_id = str(id or "").strip()
        if "@@@" in raw_id:
            raw_id = raw_id.split("@@@", 1)[0]
        headers = {
            "User-Agent": self._ua,
            "Referer": self.siteUrl + "/",
            "Origin": self.siteUrl
        }
        if raw_id.startswith("http") and self.isVideoFormat(raw_id):
            return {
                "parse": 0,
                "url": raw_id,
                "header": headers
            }
        vid = ""
        index = 0
        m = re.match(r"^vod/([^/]+)/(\d+)$", raw_id)
        if m:
            vid = m.group(1)
            index = int(m.group(2))
        elif re.match(r"^[^/]+$", raw_id):
            vid = raw_id
            index = 0
        else:
            return {"parse": 0, "msg": "无效的播放 ID"}
        html_data = self._fetch_html(self.siteUrl + "/video/" + vid, referer=self.siteUrl + "/")
        if not html_data:
            return {"parse": 0, "msg": "详情页拉取失败"}
        eps = self._srcs(html_data)
        if index < 0 or index >= len(eps):
            return {"parse": 0, "msg": "播放地址未返回"}
        url = eps[index]
        if url and self.isVideoFormat(url):
            return {
                "parse": 0,
                "url": url,
                "header": headers
            }
        return {"parse": 0, "msg": "播放地址未返回"}

    def homeContent(self, filter):
        classes = []
        for tid, name in self.sections:
            classes.append({
                "type_id": tid,
                "type_name": name
            })
        classes.append({
            "type_id": "chinese-subtitles",
            "type_name": "中文字幕"
        })
        classes.append({
            "type_id": "special",
            "type_name": "精選片單"
        })
        result = {"class": classes}
        if filter:
            filters = {}
            for tid, _name in self.sections:
                rows = []
                sort_row = {
                    "key": "sort",
                    "name": "排序",
                    "init": "new",
                    "value": []
                }
                for value, name in self.sorts:
                    sort_row["value"].append({
                        "n": name,
                        "v": value
                    })
                rows.append(sort_row)
                sub_value = [
                    {
                        "n": "全部",
                        "v": ""
                    },
                    {
                        "n": "中文字幕",
                        "v": "1"
                    }
                ]
                rows.append({
                    "key": "sub",
                    "name": "字幕",
                    "init": "",
                    "value": sub_value
                })
                if tid == "asian":
                    maker_row = {
                        "key": "maker",
                        "name": "發行商",
                        "init": "",
                        "value": [
                            {
                                "n": "全部",
                                "v": ""
                            }
                        ]
                    }
                    for name, path in self.makers_asian:
                        maker_row["value"].append({
                            "n": name,
                            "v": path
                        })
                    rows.append(maker_row)
                if tid == "japanese":
                    maker_row = {
                        "key": "maker",
                        "name": "發行商",
                        "init": "",
                        "value": [
                            {
                                "n": "全部",
                                "v": ""
                            }
                        ]
                    }
                    for name, path in self.makers_japanese:
                        maker_row["value"].append({
                            "n": name,
                            "v": path
                        })
                    rows.append(maker_row)
                filters[tid] = rows
            result["filters"] = filters
        return result

    def homeVideoContent(self):
        html_data = self._fetch_html(self.siteUrl + "/", referer=self.siteUrl + "/")
        cards = self._cards(html_data) if html_data else []
        return {"list": cards}

    def categoryContent(self, tid, pg, filter, extend):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        if not isinstance(extend, dict):
            extend = {}
        tid = str(tid or "").strip()
        if tid == "special":
            return self._special_category(pg)
        idx = pg - 1
        path = self._list_path(tid, idx, extend)
        html_data = self._fetch_html(self.siteUrl + path, referer=self.siteUrl + "/")
        cards = self._cards(html_data) if html_data else []
        limit = 14 if tid == "ai" else 12
        last_idx = self._pager_last(html_data) if html_data else -1
        last_count = None
        if last_idx >= 0 and idx < last_idx:
            last_path = self._list_path(tid, last_idx, extend)
            last_html = self._fetch_html(self.siteUrl + last_path, referer=self.siteUrl + "/")
            if last_html:
                last_count = len(self._cards(last_html))
        return self._page(cards, pg, limit, last_idx, last_count)

    def searchContent(self, key, quick, pg="1"):
        pg = self._to_int(pg, 1)
        if pg < 1:
            pg = 1
        key = str(key or "").strip()
        if not key:
            return {
                "list": [],
                "page": pg,
                "pagecount": 1,
                "limit": 12,
                "total": 0
            }
        idx = pg - 1
        bases = self._search_bases(key)
        for base in bases:
            path = self._page_param(base, idx)
            html_data = self._fetch_html(self.siteUrl + path, referer=self.siteUrl + "/")
            if not html_data:
                continue
            cards = self._cards(html_data)
            if not cards:
                continue
            last_idx = self._pager_last(html_data)
            last_count = None
            if last_idx >= 0 and idx < last_idx:
                last_path = self._page_param(base, last_idx)
                last_html = self._fetch_html(self.siteUrl + last_path, referer=self.siteUrl + "/")
                if last_html:
                    last_count = len(self._cards(last_html))
            return self._page(cards, pg, 12, last_idx, last_count)
        if pg == 1:
            cards = self._local(key)
            if cards:
                return {
                    "list": cards,
                    "page": pg,
                    "pagecount": 1,
                    "limit": 12,
                    "total": len(cards)
                }
        return {
            "list": [],
            "page": pg,
            "pagecount": 1,
            "limit": 12,
            "total": 0
        }

    def _local(self, key):
        jobs = []
        for path in ("asian/new", "uncensored-leak/new", "japanese/new"):
            for i in range(2):
                jobs.append((path, i))

        def _scan(job, _index):
            path, i = job
            html_data = self._fetch_html(
                self.siteUrl + "/" + path + "?page=" + str(i),
                referer=self.siteUrl + "/"
            )
            if not html_data:
                return []
            return self._cards(html_data)

        out = []
        seen = set()
        try:
            groups = self.net.map(jobs, _scan, 4)
        except Exception:
            groups = []
            for job in jobs:
                groups.append(_scan(job, 0))
        for cards in groups:
            for card in cards:
                card_id = str(card.get("vod_id") or "")
                card_name = str(card.get("vod_name") or "")
                if key in card_name and card_id and card_id not in seen:
                    seen.add(card_id)
                    out.append(card)
        return out

    def action(self, action):
        return {"msg": "不支持此操作"}

    def liveContent(self, url):
        return {"list": []}

    def proxy(self, params):
        if not isinstance(params, dict):
            params = {}
        url = str(params.get("url", "") or "").strip()
        if not url.startswith("http"):
            return [400, "text/plain", b"bad url"]
        try:
            resp = self.net.req(url, {
                "headers": {
                    "User-Agent": self._ua,
                    "Referer": self.siteUrl + "/",
                    "Accept": "*/*"
                },
                "timeout": TIMEOUT_MS,
                "buffer": 3
            })
        except Exception:
            return [502, "text/plain", b"proxy fetch failed"]
        if resp.get("error"):
            return [502, "text/plain", b"proxy fetch failed"]
        code = resp.get("code", 0)
        if not 200 <= code < 300:
            return [502, "text/plain", b"proxy upstream error"]
        raw = resp.get("content", b"")
        if isinstance(raw, str):
            raw = raw.encode("utf-8")
        if len(raw) > 20 * 1024 * 1024:
            return [502, "text/plain", b"body over 20MiB"]
        mime = self._mime_of(raw)
        if not mime:
            return [404, "text/plain", b"bad image data"]
        return [200, mime, raw]

