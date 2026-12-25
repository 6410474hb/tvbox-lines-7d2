# 大哥导航 portal.txv593.com 全站 TVBox 爬虫 [v3-1222]（OK 规范）
# portal 是站点聚合导航：5 组 68 站（AI成人短剧9/吃瓜黑料7/
# 国产AV20/日本AV23/影视9）。运行时解门户目录（gateway-directory
# + portal-catalog，unseal 算法同 desk.js）发现站点/线路根域名/
# stamp，失败用内嵌清单。站点域名 {name}-{stamp}.{root}，线路
# 故障自动换 root。一级分类=站点，栏目走 filter（内嵌各站导航，
# 2026-12-22 逐站探测）。与 ow63.py 关系：夜场微影院不在
# portal 目录内（同后端家族），本源不重复其 29 分类；解壳/
# 封面/播放解析复用其已验证逻辑。
# 页面加密壳：?_sc=1 二进制或内联 data-site-html v2，内嵌解码。
# 封面默认套壳直链原样直连（同家族 ow63 真机有图，用户明确
# 不用代理），ext {"pic":"proxy"} 切 localProxy 回源。零配置。
# v3 播放：真机直连+旧代理双线失败（旧代理只改子 playlist，
# 分片/密钥仍直连 CDN，播放器连不上 CDN 即全灭）。默认线改
# 代理优先，localProxy 全改写（子列表/分片/密钥/init 全回源，
# 带浏览器 UA+Referer，转发 Range），直连保留第二线。
import base64
import html as htmlmod
import json
import re
import struct
import urllib.parse
import urllib.request
import zlib

try:
    import requests
    try:
        requests.packages.urllib3.disable_warnings()
    except Exception:
        pass
except Exception:
    requests = None

try:
    from base.spider import Spider as BaseSpider
except Exception:
    try:
        from base import Spider as BaseSpider
    except Exception:
        class BaseSpider(object):
            def getProxyUrl(self, *args, **kwargs):
                return ""

VERSION = "v3-1222"
PORTAL = "https://portal.txv593.com"
UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36")
TIMEOUT = 15
# 内嵌清单 [组, 站点key, 站名, [[栏目path, 栏目名], ...]]
SITES = [["AI成人短剧", "ai01", "看剧AI", [["/aikanju", "AI短剧"], ["/zhenren", "真人短剧"], ["/aikanju/tags", "题材标签"], ["/aikanju/category/9c0e72a9ecce89c6a7afduanju", "AI成人短剧"], ["/aikanju/category/de25bfba4edd101cdcedmanju", "AI成人漫剧"], ["/aikanju/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/zhenren/list/88c511c0ee3a7b7f46dd590", "擦边短剧"], ["/zhenren/list/561287371dd5dda37f8c502", "年代穿越短剧"], ["/zhenren/list/ae52f5cfef31ba34fef5505", "女频恋爱短剧"], ["/zhenren/list/ec7cd8c0da65ac6d025c599", "其他短剧"], ["/zhenren/list/9c54985fe95271edde10503", "脑洞悬疑短剧"], ["/zhenren/list/e6636afeddd0bf3d1eb2506", "反转爽剧"]]], ["AI成人短剧", "ai02", "刷刷AI", [["/aichengrenduanshipin", "AI成人短视频"], ["/zhenrenduanshipin", "真人短视频"], ["/renqibang", "人气榜"], ["/zhenrenduanju", "真人短剧"], ["/huangguoaiduanju", "黄果AI短剧"], ["/sousuo", "站内搜索"], ["/zhenrenduanshipin/renqi", "完整榜单"], ["/zhenrenduanshipin/zuixin", "全部最新"], ["/aichengrenduanshipin/tags", "AI题材标签"], ["/aichengrenduanshipin/category/9c0e72a9ecce89c6a7afduanju", "AI成人短剧"], ["/aichengrenduanshipin/category/de25bfba4edd101cdcedmanju", "AI成人漫剧"], ["/aichengrenduanshipin/category/2a30c4d1e82b51370325shipin", "AI成人原创视频"], ["/zhenrenduanshipin/fenlei/f4bd1c32514abc697d565", "明星大瓜"], ["/zhenrenduanshipin/fenlei/d946ab7aa8be5deb79f46", "反差系列"], ["/zhenrenduanshipin/fenlei/ae70b1a5ae74a205a1df4", "素人自拍"], ["/zhenrenduanshipin/fenlei/781edda3ecb73918201c2", "高燃混剪"], ["/zhenrenduanshipin/fenlei/8ab584bf3cf2cdb7df4637638", "ai短视频"], ["/zhenrenduanshipin/fenlei/94829111da0c1c32dc313", "网红达人"], ["/zhenrenduanshipin/fenlei/897a238addf338bdf0717", "原创自拍"]]], ["AI成人短剧", "ai03", "黄果AI短剧", [["/aihuangguoduanju", "黄果AI短剧"], ["/shipin", "真人短视频"], ["/zhenrenju", "真人短剧"], ["/manju", "AI漫剧"], ["/sousuo", "站内检索"], ["/shipin/bang", "人气榜"], ["/aihuangguoduanju/tags", "题材索引"], ["/shipin/zuixin", "全部最新真人短视频 →"], ["/huanlian/lei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/aihuangguoduanju/category/9c0e72a9ecce89c6a7afduanju", "头条 · AI成人短剧"], ["/zhenrenju/ju/c268d2b60d984ce10c42650623285570044296", "其他短剧 同行相轻"], ["/shipin/fenlei/9044ef7a305c93d044333", "网红达人"], ["/shipin/fenlei/c97a534b3cb7cf8924344", "素人自拍"], ["/shipin/fenlei/55f649980f8f219902c52", "高燃混剪"], ["/shipin/fenlei/a511d7647f9ae4df724f37638", "ai短视频"], ["/shipin/fenlei/98c789ca55db0dfb480b5", "明星大瓜"], ["/shipin/fenlei/b7966b7252a723df62416", "反差系列"], ["/shipin/fenlei/f24eda92163398c097417", "原创自拍"], ["/zhenrenju/lei/ae52f5cfef31ba34fef5505", "女频恋爱短剧"], ["/zhenrenju/lei/88c511c0ee3a7b7f46dd590", "擦边短剧"], ["/zhenrenju/lei/e6636afeddd0bf3d1eb2506", "反转爽剧"], ["/zhenrenju/lei/9c54985fe95271edde10503", "脑洞悬疑短剧"], ["/zhenrenju/lei/ec7cd8c0da65ac6d025c599", "其他短剧"], ["/zhenrenju/lei/561287371dd5dda37f8c502", "年代穿越短剧"]]], ["AI成人短剧", "ai04", "橙果AI", [["/aichengguoduanju", "AI成人短剧"], ["/zhenren", "真人短剧"], ["/chigua", "吃瓜黑料"], ["/sousuo", "站内搜索"], ["/chigua/bang", "热门榜单"], ["/chigua/lanmu", "黑料栏目"], ["/aichengguoduanju/tags", "题材标签"], ["/aichengguoduanju/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/aichengguoduanju/category/de25bfba4edd101cdcedmanju", "AI成人漫剧"], ["/huanlian/lei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/aichengguoduanju/category/9c0e72a9ecce89c6a7afduanju", "AI成人短剧"], ["/chigua/lanmu/da971914ac7548742c2bjrrs", "今日热瓜"], ["/chigua/lanmu/39637dfdfb5b6b2c3744whhl", "网红黑料"], ["/chigua/lanmu/fc4f7ebbe7d05cbff85amxcw", "明星丑闻"], ["/chigua/lanmu/dd06d8a2f7c3d2689949xycg", "校园黑料"], ["/chigua/lanmu/2bdc534b4bcf7f298799fczq", "反差专区"], ["/chigua/lanmu/48a25afe3ba180bd5429djbl", "独家爆料"], ["/chigua/lanmu/53246e890971c128bde4zbjx", "周榜精选"], ["/chigua/lanmu/6e0a9bfba0619716981fybrg", "月榜热瓜"]]], ["AI成人短剧", "ai05", "野果AI", [["/aiyeguoduanju", "野果AI短剧"], ["/duanju", "真人短剧"], ["/guabao", "吃瓜爆料"], ["/sou", "站内搜索"], ["/aiyeguoduanju/tags", "AI题材标签"], ["/guabao/rebang", "爆料热榜"], ["/guabao/huati", "查看更多"], ["/huanlian/fenlei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/aiyeguoduanju/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/guabao/lanmu/fe7cc93eb1015907521224hcg", "今日看料"], ["/guabao/lanmu/30dc4afecc595f6887famrrg", "每日热瓜"], ["/guabao/lanmu/62616cce44653a25d37ergtj", "热门吃瓜"]]], ["AI成人短剧", "ai06", "追更AI", [["/aizhuigeng", "追更AI短剧"], ["/duanju", "真人短剧"], ["/chigua", "吃瓜爆料"], ["/sou", "站内搜索"], ["/aizhuigeng/tags", "AI专题标签"], ["/chigua/rebang", "爆料热榜"], ["/chigua/huati", "查看更多"], ["/huanlian/fenlei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/aizhuigeng/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/aizhuigeng/category/9c0e72a9ecce89c6a7afduanju", "全部排期 ›"], ["/chigua/lanmu/116d530949620ea4cbc8zxcghl", "今日吃瓜"], ["/chigua/lanmu/008be2ab859cfea47754zdtop", "吃瓜周榜"], ["/chigua/lanmu/d6697af270f336704b16ydtop", "吃瓜月榜"]]], ["AI成人短剧", "ai07", "昼夜AI", [["/aizhouye", "昼夜AI短剧"], ["/duanju", "真人短剧"], ["/heiliao", "吃瓜黑料"], ["/aizhouye/tags", "AI专题标签"], ["/heiliao/rebang", "黑料热榜"], ["/heiliao/lanmu", "栏目目录"], ["/huanlian/fenlei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/aizhouye/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/aizhouye/category/9c0e72a9ecce89c6a7afduanju", "全部AI短剧"], ["/heiliao/lanmu/67c99a324ac931b506f0rdsj", "热门大瓜"], ["/heiliao/lanmu/96bbd53da6d0b177b8f7bkdg", "必看大瓜"], ["/heiliao/lanmu/466f5149f3eee85c7fd9mrdg", "吃瓜榜单"]]], ["AI成人短剧", "ai08", "连更AI", [["/ailianxuju", "AI成人连续剧"], ["/duanju", "真人短剧"], ["/heiliao", "吃瓜黑料"], ["/ailianxuju/tags", "AI专题标签"], ["/heiliao/rebang", "黑料热榜"], ["/heiliao/lanmu", "栏目目录"], ["/ailianxuju/category/9c0e72a9ecce89c6a7afduanju", "AI成人短剧"], ["/ailianxuju/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/huanlian/fenlei/f041be4403110b625f16mingxing", "AI明星换脸"], ["/heiliao/lanmu/8673d479baeeab49f9d5cgbd", "吃瓜榜单"], ["/heiliao/lanmu/3322357312c8a77733adzzs", "每日精选"], ["/heiliao/lanmu/f845b36eb6f11a7e0b4bysdj", "AI成人短剧"]]], ["AI成人短剧", "dageai", "大哥AI", [["/aichengrenduanju", "AI短剧"], ["/ai-manju", "AI漫剧"], ["/zhenren", "真人短剧"], ["/aichengrenduanju/tags", "全部题材 →"], ["/aichengrenduanju/category/9c0e72a9ecce89c6a7afduanju", "AI成人短剧"], ["/aichengrenduanju/category/de25bfba4edd101cdcedmanju", "AI成人漫剧"], ["/aichengrenduanju/category/2a30c4d1e82b51370325shipin", "AI成人视频"], ["/zhenren/list/9c54985fe95271edde10503", "脑洞悬疑短剧"], ["/zhenren/list/ae52f5cfef31ba34fef5505", "女频恋爱短剧"], ["/zhenren/list/88c511c0ee3a7b7f46dd590", "擦边短剧"], ["/zhenren/list/ec7cd8c0da65ac6d025c599", "其他短剧"], ["/zhenren/list/561287371dd5dda37f8c502", "年代穿越短剧"], ["/zhenren/list/e6636afeddd0bf3d1eb2506", "反转爽剧"]]], ["吃瓜黑料", "budayang", "黑料不打烊", [["/category/6697d06af51dbac6359f24hcg/", "今日看料"], ["/category/fcbed4faf9b5bb2d038byouxuan/", "优选投放"], ["/category/a56c8478184fcd991afdmrds/", "每日大赛"], ["/category/d5ebe85efc765b1638b7swdj/", "AI短剧"], ["/category/8b446c6fcc21f0687e1dmrrg/", "每日热瓜"], ["/category/87b2b896cd8d1cafc65dhlda/", "黑料大事"], ["/category/c8d88d96599259b23323rgtj/", "热门吃瓜"], ["/category/2264bdc996ad307f6abbfcns/", "反差女神"], ["/category/7904cc0124c1d47fd445xyrg/", "学院热瓜"], ["/category/69a76be02b8d69cd25e3whhl/", "网红吃瓜"], ["/category/f2eebf37d9c6b1fece7dlydt/", "撸友看片"], ["/category/b91b84babbf06e51143fllsq/", "海角乱伦"], ["/category/29582e1b91dd18b12af4hlzt/", "黑料杂谈"], ["/category/bad63b16fa06061a5a1fthdq/", "探花大全"], ["/category/076970f678580c649a3dwhzj/", "网黄专辑"], ["/category/456926e3f125cae5015bmxbg/", "明星吃瓜"], ["/category/072c4bc187ef30dc5578avjs/", "av解说"], ["/category/4de90becdd163f6f218bqgzq/", "原创投稿"], ["/category/4e0ec49670642dd00cedwyxs/", "性爱技巧"], ["/category/7d9d98373a7b13972828chjlb/", "偷拍盗摄"], ["/category/39d8412c3206e58e8f4dgcmw/", "官场秘闻"], ["/category/9699d353820d2b86d3admrst/", "禁播动漫"], ["/category/2652fea64e26d0cfda02pmv/", "PMV混剪"], ["/page/2/", "下一页 ›"]]], ["吃瓜黑料", "cg51", "51吃瓜", [["/ai", "AI成人短剧"], ["/tags/", "吃瓜话题"], ["/category/93ed6b2f6bda3850d2abwhhl/", "网红黑料"], ["/category/c6805d54e09750659349rrcg/", "人人吃瓜"], ["/category/8488eae3f1aeb398efc7ysyl/", "成人视频"], ["/category/84e16d2c81ab070d4102snsn/", "骚男骚女"], ["/category/f1cca25549e04759b0b4xsxy/", "学生校园"], ["/category/54f82f73acc5633ac681qubk/", "吃瓜看戏"], ["/category/6a1d342f3ad4c6e396f5lldd/", "伦理道德"], ["/category/8cda43e35c9d0e164e47hwcg/", "海外吃瓜"], ["/category/e5b8ee869ae0bb37fd8ajpll/", "软萌甜妹"], ["/category/8619a87509603e047114cgxw/", "吃瓜新闻"], ["/category/a8c5d2427570f3ccee6byczq/", "原创博主"], ["/category/c867e4c304415cfc8ca7thjx/", "探花精选"], ["/category/b08690c9c3af98f15c39dcbq/", "擦边撩骚"], ["/category/c091c609b67f0fbe461frdsj/", "热门大瓜"], ["/category/a0de5ded72a2c361eb0dcbdj/", "AI短剧吃瓜"], ["/category/2069a36651acd00d5e11whmx/", "明星爆料"], ["/category/34b9d3d72a07369140a6gcjq/", "国产视频"], ["/category/0d81650a1c18dfb13984zzs/", "性爱技巧"], ["/category/c8617ccc658d04adae3fmrds/", "每日大赛"], ["/category/969331ddc47e6c221c96whhj/", "网黄合集"], ["/category/c6f3df1963205f79a7eamrdg/", "吃瓜榜单"], ["/category/267beecfad0e5748d673qghj/", "瓜友点播"]]], ["吃瓜黑料", "chigua", "杏仁话题榜", [["/category/df1b868e95ada3f7f360zxcghl/", "今日吃瓜"], ["/category/795fb3eff54793415920dydj/", "AI短剧"], ["/category/98f27694d2a080aa0d1astjx/", "ST精选"], ["/category/3f27c51b965929efbb61mrds/", "每日大赛"], ["/category/2d4dd924f269431d5708rsdg/", "最高点击"], ["/category/1793ee79ff155a03a78clpsd/", "深夜撸片"], ["/category/4de20bf4418265395dc6hjll/", "海角乱伦"], ["/category/93402d68c027d110cd1191th/", "91探花"], ["/category/28382e820b578344808bcrdm/", "成人动漫"], ["/category/5dd8eb49e90fe53139fdzdtop/", "91周榜"], ["/category/6600dd17b283d8c24a23ydtop/", "91月榜"], ["/category/6349b2ed751b3660debcbcdg/", "必吃大瓜"], ["/category/b7577ab3041a3e978cc0whhl/", "网红黑料"], ["/category/302209296b4d5202a9f6mxhl/", "明星黑料"], ["/category/c78dcc39bca6d2be2de6qwys/", "社会奇闻"], ["/category/c20e47c43e752b092207xyjj/", "校园禁忌"], ["/category/c0d39c50be16e780dabefclv/", "反差靓女"], ["/category/552147392881e58e67d6tgqg/", "投稿求瓜"], ["/category/95540b6d87949ee4375dgcwh/", "网黄合集"], ["/category/fd8ef7ee5f069f94b381aikj/", "明星AI"], ["/category/46de01309c932e6bd9a4zptp/", "自拍偷拍"], ["/category/e4f7c36f95ff36e0a1a8lqzk/", "猎奇重口"], ["/author/kiki%E5%B0%8F%E9%87%8E%E7%8C%AB/", "kiki小野猫"], ["/author/%E5%B0%8F%E5%B0%8F%E7%BB%98/", "小小绘"]]], ["吃瓜黑料", "heiliao", "黑料网", [["/ddab26168879ebfa3ac8hlcg/", "最新黑料"], ["/da971914ac7548742c2bjrrs/", "今日热瓜"], ["/1c81b2a351196b7aec68jqrm/", "热门黑料"], ["/e2d7af1c79f3a391c3e6lsdg/", "经典黑料"], ["/dd06d8a2f7c3d2689949xycg/", "校园黑料"], ["/61933b71e29086fceee7ysdj/", "成人短剧"], ["/2bdc534b4bcf7f298799fczq/", "反差专区"], ["/39637dfdfb5b6b2c3744whhl/", "网红黑料"], ["/fc4f7ebbe7d05cbff85amxcw/", "明星丑闻"], ["/ea000f0287a7327bca94mrds/", "每日大赛"], ["/58edc948219ed3fb4958ycsq/", "原创社区"], ["/48a25afe3ba180bd5429djbl/", "独家爆料"], ["/8417d14ea0344cdbcbe7yqby/", "有求必应"], ["/5263c888f8c76d3fdb0ettsq/", "推特社区"], ["/4a8e08619c0ca408e26fshxw/", "社会新闻"], ["/dd685d1465472ae7ddfdjqxs/", "黑料小说"], ["/5fc59cd5658c5a86a576thzq/", "探花专区"], ["/35dd8a69348c176f15cewhhj/", "网黄合集"], ["/9deff72db1209a47d88ccpcd/", "厕拍抄底"], ["/176ace910760667808c9gchl/", "官场爆料"], ["/049d5c62066dd4e873e6qqqw/", "全球奇闻"], ["/ee72d5bf5113826b2dc1ttzz/", "成人动漫"], ["/822b0fa1181fa14435cchlkt/", "黑料课堂"], ["/d93b343c6d64963f98d5hlbg/", "黑料爆改"]]], ["吃瓜黑料", "hl17", "一起吃瓜", [["/tags/", "黑料话题"], ["/category/2410d0d18956a3708248whhl/", "网红黑料"], ["/category/3c30cc2ecbc52536f227mxhl/", "明星黑料"], ["/category/ee38e3a03adf70385105xyhl/", "校园黑料"], ["/category/baa1d0ca90e13096805bcgbd/", "吃瓜榜单"], ["/category/386419aa3cfe00f54a53cgxw/", "吃瓜新闻"], ["/category/d1cdb0c839f25f5a6f3fwhhj/", "网黄合集"], ["/category/8e79a57279ce3007dcd3thyp/", "探花约炮"], ["/category/a6b07f6ad6878672cb93lldd/", "伦理道德"], ["/category/925a15be9e9053a429e5zzs/", "每日精选"], ["/category/05f466567e0cc952f6feysdj/", "AI成人短剧"], ["/category/58c3077fed5d4feaa88a17kp/", "精选看片"]]], ["吃瓜黑料", "haijiao", "海角秘闻", [["/new/", "最新爆料"], ["/rank/", "人气榜"], ["/topics/", "话题地图"], ["/zone/c0942dd74368b29e4b05chigua/", "吃瓜爆料"], ["/zone/7274de9482092e86eb41wanghuang/", "网黄合集"], ["/zone/e2e9c8f50381d6bd2caajinji/", "禁忌伦理"], ["/zone/68c3e83f1f8865025b2ctanhua/", "探花实录"], ["/zone/e96e0c8526080e847955yuanchuang/", "原创投稿"]]], ["吃瓜黑料", "baoliao", "热瓜快报", [["/latest/", "最新爆料 ›"], ["/hot/", "热度榜"], ["/labels/", "标签"], ["/find/", "搜索"], ["/channel/627cd2d3853d3f0d8d98fancha/", "反差网黄"], ["/channel/efce4c4280c5e27e11a5jinji/", "禁忌伦理"], ["/channel/de280bc00c75a8cbb195yazhou/", "亚洲精选"], ["/channel/c7a9d1a0fea915408267mingxing/", "明星网红"], ["/channel/1598251a984bef6d102bresou/", "热搜大瓜"], ["/channel/e5500fdc863850c7c636oumei/", "欧美精选"], ["/channel/d7328d8380c0ebe73ce9xiemi/", "私密泄露"], ["/channel/cd6ad30e21f6db12dc20xiaoyuan/", "校园秘闻"], ["/channel/19c06fa8d9ab07ce40ddaizhuanqu/", "AI 专区"]]], ["国产AV", "01", "星河片场", [["/guochan", "国产"], ["/japan", "日本首页"], ["/new-release", "新发布"], ["/main_ctg", "中文字幕"], ["/today-hot", "今日热门"], ["/hot", "本周热门"], ["/monthly-hot", "本月热门"], ["/all_models", "女优"], ["/themes", "主题"], ["/genres", "影片类型"], ["/tags", "标签"], ["/makers", "发行商"], ["/latest-updates", "最近更新"], ["/aiwangju", "AI 短剧"], ["/guochan/category/b191b63127ffc003f56d43993", "无码专区"], ["/guochan/category/26fad1931d02b5b6efc943994", "美女主播"], ["/guochan/category/428e56e0466511dffc6e43995", "欧美系列"], ["/guochan/category/7fe3f98ad4a65ad9a0bb43996", "国产自拍"], ["/guochan/category/2119b5ed36e40a9cf1a743997", "卡通动漫"], ["/guochan/category/2376ad96b0213e4755f743998", "女同性爱"], ["/guochan/category/60c42f24a45e5c2ffcce43999", "多人群交"], ["/guochan/category/e1c84e9f197ed43c5d2f44000", "美乳巨乳"], ["/guochan/category/ebbe63395590e0ef158f44001", "制服诱惑"], ["/guochan/category/708244a9bc2cfb9c312d44002", "中文字幕"]]], ["国产AV", "02", "胭脂随拍", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aiweiju", "AI短剧"], ["/jav", "日本"], ["/new", "新发布"], ["/hot", "热门"], ["/uncensored-leak", "无码流出 流出的无码版本"], ["/new-release", "最近更新"], ["/chinese-subtitle", "中文字幕"], ["/all_models", "全部女优"], ["/tags", "热门标签"], ["/themes", "主题"], ["/makers", "发行商"], ["/list/07de8f9bf15752aa949144010", "AV解说"], ["/list/a3ffad96d0f4e0334f4b44045", "明星换脸"], ["/list/308f91e06b490db7630c44015", "SM调教"], ["/list/778e05652db391579ea044041", "日本无码"], ["/list/cce7ef2cd442e9fb5ed144043", "激情动漫"], ["/list/aa9653ba06da08c42c2a44012", "韩国主播"], ["/aiweiju/tags", "题材标签"], ["/genres/%E9%A2%9C%E5%B0%84", "颜射"], ["/genres/%E5%8F%A3%E7%88%86", "口爆"], ["/genres/%E5%AD%A6%E6%A0%A1", "学校"], ["/genres/%E5%89%A7%E6%83%85", "剧情"]]], ["国产AV", "03", "萤火速览", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aishuangju", "AI短剧"], ["/jav", "日本"], ["/guochan/all", "更多 →"], ["/movie/new", "更多 →"], ["/menu/chinese-subtitle", "中文字幕"], ["/menu/english-subtitle", "英文字幕"], ["/menu/uncensored", "无码A片"], ["/menu/uncensored-leak", "无码流出"], ["/menu/madou", "麻豆传媒"], ["/actor/list", "女优"], ["/keywords/movie", "精选"], ["/duanshipin/category/0d2c13e30290b69255a34", "素人自拍"], ["/duanshipin/category/1c80126223e60320284a5", "明星大瓜"], ["/duanshipin/category/14ed627773fcf497b70437638", "ai短视频"], ["/duanshipin/category/44dec2f6be5efec9828a6", "反差系列"], ["/duanshipin/category/ee658b36f751633e6fd27", "原创自拍"], ["/duanshipin/category/aac32979c01649f148822", "高燃混剪"], ["/duanshipin/category/ab721c8721885fac31943", "网红达人"]]], ["国产AV", "04", "霓虹发现", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/jav", "日本首页"], ["/new", "最近更新"], ["/tags", "类型 / 标签"], ["/pornstars", "女优"], ["/category/4c1fec2015ddb931c02achinese-subtitle", "中文字幕"], ["/category/9e03352a465c7435819fenglish-subtitle", "英文字幕"], ["/category/ef704234cdb3496f818buncensored-leak", "无码流出"], ["/category/761b92ed5404efd20202fc2", "FC"], ["/category/0d33b28ab89139c38c27heyzo", "HEYZO"], ["/category/dd6c93e9c89db5063e0ctokyohot", "东京热"], ["/category/340464278591efd2bed01pondo", "1pondo"], ["/category/47db7aff1b92edd43e27caribbeancom", "Caribbeancom"], ["/category/41fb422877a63518d36010musume", "10musume"], ["/category/61c4d6232783c6e9415fpacopacomama", "pacopacomama"], ["/category/5e344249fa6ddd96422cgachinco", "Gachinco"], ["/category/feccde0f2778b52a7f7axxxav", "XXX-AV"], ["/category/d6e0b65e7e8c577a0ad0marriedslash", "marriedslash"], ["/category/c8d533116a9ca92ff5ednaughty4610", "顽皮"], ["/category/b523589d4eecde4b0f7fnaughty0930", "顽皮"], ["/category/bce6419746d79ce281f8siro", "SIRO"], ["/category/e2964d2d75821e40be86luxu", "LUXU"], ["/category/4b4e3548a18a024eb199gana", "GANA"]]], ["国产AV", "05", "晨报片讯", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aiyeju", "AI短剧"], ["/jav", "日本"], ["/all_models", "女优一览"], ["/new-release", "最近更新"], ["/chinese-subtitle", "中文字幕"], ["/trending", "本周热门"], ["/tags", "全部标签"], ["/themes", "主题"], ["/makers", "发行商"], ["/siro", "SIRO"], ["/luxu", "LUXU"], ["/gana", "GANA"], ["/maan", "PRESTIGE"], ["/scute", "S-CUTE"], ["/ara", "ARA"], ["/uncensored-leak", "无码流出"], ["/fc2", "FC"], ["/heyzo", "HEYZO"], ["/tokyohot", "Tokyo Hot"], ["/1pondo", "1Pondo"], ["/caribbeancom", "Caribbeancom"], ["/10musume", "10musume"]]], ["国产AV", "06", "明暗影院", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aiduju", "AI短剧"], ["/jav", "日本"], ["/all_models", "女优一览"], ["/new-release", "01 最近更新 ↗"], ["/chinese-subtitle", "02 中文字幕 ↗"], ["/trending", "03 本周热门 ↗"], ["/tags", "04 全部标签 ↗"], ["/makers", "05 发行商 ↗"], ["/siro", "01 SIRO ↗"], ["/luxu", "02 LUXU ↗"], ["/gana", "03 GANA ↗"], ["/scute", "05 S-CUTE ↗"], ["/ara", "06 ARA ↗"], ["/uncensored-leak", "01 无码流出 ↗"], ["/fc2", "02 FC2 ↗"], ["/heyzo", "03 HEYZO ↗"], ["/1pondo", "05 1Pondo ↗"], ["/madou", "01 Madou ↗"], ["/twav", "02 TWAV ↗"], ["/furuke", "03 Furuke ↗"], ["/klive", "04 K-Live ↗"], ["/clive", "05 C-Live ↗"]]], ["国产AV", "07", "三厅影城", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aimiju", "AI短剧"], ["/jav", "日本AV"], ["/latest-updates", "最近更新"], ["/all_models", "女优"], ["/overview", "总览"], ["/new-release", "新发布 ›"], ["/hot", "本周热门 ›"], ["/monthly-hot", "本月热门 ›"], ["/makers", "发行商 ›"], ["/tags", "全部标签 →"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕 ›"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO ›"], ["/source/a7b9ceeb153a20385414luxu", "LUXU ›"], ["/source/349b4156d8d57c7ffb35gana", "GANA ›"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE ›"], ["/source/fb80c2019b643977ec96ara", "ARA ›"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出 ›"], ["/source/0303e714182ab7b1a97efc2", "FC2 ›"], ["/source/b59b7d44af175b201211heyzo", "HEYZO ›"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "东京热 ›"], ["/source/0952fd7f6a8451f907811pondo", "一本道 ›"], ["/source/cee98b2f0f978d8389bfmadou", "麻豆传媒 ›"]]], ["国产AV", "08", "十佳热映", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aitianju", "AI短剧"], ["/jav", "日本AV"], ["/new-release", "✦ 新片"], ["/hot", "◉ 热门"], ["/overview", "总览"], ["/monthly-hot", "本月热门"], ["/latest-updates", "最近更新"], ["/makers", "发行商"], ["/all_models", "全部女优 →"], ["/tags", "全部标签 →"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/overview/amateur", "›"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/overview/uncensored", "›"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "东京热"]]], ["国产AV", "09", "墨韵片刊", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aijingju", "AI短剧"], ["/jav", "日本AV"], ["/new-release", "新发布"], ["/all_models", "女优一览"], ["/hot", "本周热门"], ["/latest-updates", "最近更新"], ["/makers", "发行商"], ["/tags", "全部标签"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码月度热播"], ["/overview/amateur", "›"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/overview/uncensored", "›"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "东京热"], ["/source/0952fd7f6a8451f907811pondo", "一本道"], ["/source/f3bd393697317da2dcd2caribbeancom", "Caribbeancom"]]], ["国产AV", "10", "金榜片库", [["/guochan", "国产AV"], ["/duanshipin", "短视频"], ["/aiyuanchuang", "AI短剧"], ["/jav", "日本AV"], ["/latest-updates", "最新上传"], ["/all_models", "女优一览"], ["/overview", "榜单与目录"], ["/new-release", "新发布"], ["/hot", "本周热门"], ["/makers", "发行商"], ["/tags", "全部标签"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/overview/amateur", "素人"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/overview/uncensored", "无码"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "东京热"], ["/source/0952fd7f6a8451f907811pondo", "一本道"]]], ["国产AV", "11", "夜场排片", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aimingju", "AI短剧"], ["/jav", "日本AV"], ["/all_models", "女优一览"], ["/latest-updates", "最近更新"], ["/new-release", "新发布"], ["/hot", "热门"], ["/makers", "发行商"], ["/tags", "全部标签"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/overview/amateur", "B 素人 AMATEUR"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "东京热"], ["/source/0952fd7f6a8451f907811pondo", "一本道"], ["/source/f3bd393697317da2dcd2caribbeancom", "Caribbeancom"], ["/source/cee98b2f0f978d8389bfmadou", "麻豆传媒"]]], ["国产AV", "12", "晨星看板", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aixiju", "AI短剧"], ["/jav", "日本AV"], ["/latest-updates", "最新上传"], ["/tags", "标签"], ["/overview", "栏目"], ["/new-release", "新发布"], ["/hot", "热门"], ["/makers", "发行商"], ["/categories", "全部分类"], ["/siro", "SIRO"], ["/luxu", "LUXU"], ["/gana", "GANA"], ["/maan", "PRESTIGE"], ["/scute", "S-CUTE"], ["/ara", "ARA"], ["/uncensored-leak", "无码流出"], ["/fc2", "FC"], ["/heyzo", "HEYZO"], ["/tokyohot", "Tokyo Hot"], ["/1pondo", "1Pondo"], ["/caribbeancom", "Caribbeancom"], ["/madou", "Madou"]]], ["国产AV", "13", "今日主推", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aimengju", "AI短剧"], ["/jav", "日本AV"], ["/new-release", "最新发行"], ["/all_models", "女优一览"], ["/categories", "类型一览"], ["/overview", "栏目 ›"], ["/latest-updates", "最近更新"], ["/hot", "热门"], ["/makers", "发行商"], ["/siro", "SIRO"], ["/luxu", "LUXU"], ["/gana", "GANA"], ["/maan", "PRESTIGE"], ["/scute", "S-CUTE"], ["/ara", "ARA"], ["/uncensored-leak", "无码流出"], ["/fc2", "FC"], ["/heyzo", "HEYZO"], ["/tokyohot", "Tokyo Hot"], ["/1pondo", "1Pondo"], ["/caribbeancom", "Caribbeancom"], ["/madou", "Madou"]]], ["国产AV", "14", "夜航节目", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aiyouju", "AI短剧"], ["/jav", "日本AV"], ["/hot", "热门"], ["/all_models", "女优一览"], ["/tags", "标签"], ["/overview", "栏目"], ["/latest-updates", "最近更新"], ["/new-release", "新发布"], ["/makers", "发行商"], ["/categories", "全部分类"], ["/siro", "SIRO"], ["/luxu", "LUXU"], ["/gana", "GANA"], ["/maan", "PRESTIGE"], ["/scute", "S-CUTE"], ["/ara", "ARA"], ["/uncensored-leak", "无码流出"], ["/fc2", "FC"], ["/heyzo", "HEYZO"], ["/tokyohot", "Tokyo Hot"], ["/1pondo", "1Pondo"], ["/caribbeancom", "Caribbeancom"]]], ["国产AV", "15", "拾光片单", [["/guochan", "国产"], ["/jav", "日本AV"], ["/aiqiju", "AI短剧"], ["/guochan/short", "短视频"], ["/new/", "最近更新"], ["/vodtype/3b3836d5bd000e80e6fachinese-subtitle/", "中文字幕"], ["/vodtype/d05670bd7bb9b7f79d99uncensored/", "无码"], ["/vodtype/88f95e4cf7fe7d7df994madou/", "麻豆传媒"], ["/vodtype/24603783b6c18b3d89eaamateur/", "素人"], ["/guochan/category/3bee10800c8f472d583f2633", "国产"], ["/guochan/category/839890aebbb84c8573a22634", "国产自拍"], ["/guochan/category/de11d60f570934f769982635", "吃瓜黑料"], ["/guochan/category/653049a1e6f57e3d862a2636", "探花现场"], ["/guochan/category/feaf2771b6b6e43314b42637", "乱伦系列"], ["/guochan/category/69cc87873969cf3c87932638", "国产av"], ["/guochan/category/e198ff416ea79e6194de2639", "福利姬"], ["/guochan/category/438e971c3c384bd0f5b32640", "成人主播"], ["/guochan/category/53e2035424294eadf0fa28410", "欧美"], ["/guochan/category/077b1d50fb5d066445e928411", "欧美大片"], ["/guochan/category/c964f34511e05558d23228412", "黑人专区"], ["/guochan/category/f58caeff54da08b4a60b28413", "留学生"], ["/guochan/category/81e0eb64007c10756e7f29038", "伦理"], ["/guochan/category/78e45e8f59593c0c1d2529039", "港台三级"], ["/guochan/category/d4c1f425cbf284586dd429040", "日韩三级"]]], ["国产AV", "16", "流云主题馆", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aishiju", "AI短剧"], ["/jav", "日本AV"], ["/all_models", "女优"], ["/tags", "标签"], ["/categories", "分类"], ["/new-release", "最新更新 ›"], ["/hot", "热门视频 ›"], ["/overview", "发行商 ›"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/categories/32901beee1224bb19d1funcensored", "无码解放"], ["/categories/4264f6aad1651527cd02uniform", "制服诱惑"], ["/categories/c96f19968843c9aa26dcroleplay", "角色剧情"], ["/categories/5f1c11b375cb17618d63pantyhose", "丝袜美腿"], ["/categories/2b871c1d62406b24f66fpov", "男友视角"], ["/categories/4aba2f1aec3a90470973sex-only", "直接开啪"], ["/categories/dd7d75c33c9686eed2e8groupsex", "多P群交"], ["/categories/dc8d25bf5136b1859c28lesbian", "女同性恋"], ["/categories/ed6731b1d3a349f07a1aprivate-cam", "盗摄偷拍"], ["/categories/9f94d7d6a5f30ff058a9bdsm", "主奴调教"], ["/categories/5c4584b0969e18fa3cf2insult", "凌辱快感"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO ›"], ["/source/a7b9ceeb153a20385414luxu", "LUXU ›"]]], ["国产AV", "17", "云签影库", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aiyunju", "AI短剧"], ["/jav", "日本AV"], ["/all_models", "女优"], ["/tags", "标签"], ["/categories", "分类"], ["/new-release", "最新更新"], ["/hot", "热门视频"], ["/overview", "发行商"], ["/model", "椎 椎名由奈 847 部"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/7344df9f49b115cd9321maan", "PRESTIGE"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "Tokyo Hot"], ["/source/0952fd7f6a8451f907811pondo", "1Pondo"], ["/source/f3bd393697317da2dcd2caribbeancom", "Caribbeancom"]]], ["国产AV", "18", "回声影评", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aixingju", "AI短剧"], ["/jav", "日本AV"], ["/all_models", "女优"], ["/tags", "标签"], ["/model", "佐藤遥希"], ["/new-release", "查看全部 →"], ["/categories", "分类"], ["/overview", "发行商"], ["/latest-updates/", "最新更新"], ["/most-popular/", "热门视频"], ["/top-rated/", "高分好评"], ["/most-commented/", "热议影片"], ["/longest/", "超长影片"], ["/top-country/", "中文字幕"], ["/categories/", "全部主题"], ["/models/", "女优"], ["/channels/", "发行商"], ["/tags/", "标签"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "查看全部 →"], ["/guochan/category/6bb73e47e9240c7127cf44016", "欧美无码"], ["/guochan/category/ae04e5c9f50262424b3444015", "SM调教"], ["/guochan/category/e1c84e9f197ed43c5d2f44000", "美乳巨乳"]]], ["国产AV", "19", "快门直达", [["/guochan", "国产"], ["/duanshipin", "短视频"], ["/aimeiju", "AI短剧"], ["/jav", "日本AV"], ["/all_models", "女优"], ["/tags", "标签"], ["/categories", "分类"], ["/new-release", "最新更新"], ["/hot", "热门视频"], ["/overview", "发行商"], ["/model", "新村晶"], ["/categories/5dc60ed2e007f972301achinese-subtitle", "中文字幕"], ["/source/49df4c6fe8d5fcaf54b3siro", "SIRO"], ["/source/a7b9ceeb153a20385414luxu", "LUXU"], ["/source/349b4156d8d57c7ffb35gana", "GANA"], ["/source/7344df9f49b115cd9321maan", "PRESTIGE"], ["/source/4a1cee21846be0d1e6d3scute", "S-CUTE"], ["/source/fb80c2019b643977ec96ara", "ARA"], ["/source/fd3f64edddf5be71b55duncensored-leak", "无码流出"], ["/source/0303e714182ab7b1a97efc2", "FC"], ["/source/b59b7d44af175b201211heyzo", "HEYZO"], ["/source/2753e4b0bd27d38fa0d8tokyohot", "Tokyo Hot"], ["/source/0952fd7f6a8451f907811pondo", "1Pondo"], ["/source/f3bd393697317da2dcd2caribbeancom", "Caribbeancom"]]], ["国产AV", "91porna", "91porn", [["/ai", "91AI短剧"], ["/melonshort", "91短视频"], ["/moviesets", "精选合集"], ["/novels", "色情小说"], ["/ai/763f21a7e3915215e50dchengren-duanju", "成人短剧"], ["/ai/76b9ea83b18ecaf11ab0chengren-manju", "成人漫剧"], ["/ai/76ef130147ac0cacce6dai-mogai", "AI魔改"], ["/melonshort/ac5887add5c8259ae8e0amateur", "素人自拍"], ["/melonshort/be13cce1f5e9742030a4hunjian", "高燃混剪"], ["/melonshort/10a9c082cac4bb5e7051fancha", "反差系列"], ["/melonshort/93f39711cd69d90a6c99wanghong", "网红达人"], ["/melonshort/69ecc59b80b325ab6484mingxing", "明星大瓜"], ["/melonshort/dc6d531a1719eb2f98bbzipai", "原创自拍"], ["/%E9%BB%91%E6%96%99%E5%90%83%E7%93%9C/%E6%8E%A8%E8%8D%90", "黑料吃瓜"], ["/moviesets/rank", "排行榜合集"], ["/moviesets/category", "分类合集"], ["/moviesets/people", "人物合集"], ["/moviesets/brand", "品牌合集"], ["/novels/new", "91小说"], ["/comic/index/video", "91视频"], ["/黑料吃瓜/今日吃瓜/最新", "今日吃瓜"], ["/黑料吃瓜/学生校园/推荐", "学生校园"], ["/黑料吃瓜/必看大瓜/推荐", "必看大瓜"], ["/黑料吃瓜/明星黑料/推荐", "明星黑料"]]], ["日本AV", "123av", "123AV", [["/chinese-subtitle", "中文字幕"], ["/recent-update", "最近更新"], ["/new-release", "新发布"], ["/uncensored", "未审查"], ["/uncensored-leaked", "泄露未审查"], ["/actresses", "热门女演员"], ["/trending", "热门"], ["/today-hot", "今天最多观看"], ["/weekly-hot", "本周最多观看"], ["/monthly-hot", "本月最多观看"], ["/genres", "类型"], ["/makers", "制作商"], ["/guochan", "国产自拍"], ["/aiyingyuan", "全部AI短剧"], ["/genres/vr", "VR"], ["/tags/siro", "SIRO"], ["/tags/luxu", "LUXU"], ["/tags/gana", "GANA"], ["/tags/maan", "MIUM"], ["/tags/scute", "SCUTE"], ["/tags/ara", "ARA"], ["/tags/fc2", "FC"], ["/tags/heyzo", "HEYZO"], ["/tags/tokyo-hot", "Tokyo-Hot"]]], ["日本AV", "jable", "JABLE", [["/guochan", "国产自拍"], ["/aipianku", "AI短剧"], ["/new-release/", "新发布"], ["/latest-updates/", "更多"], ["/categories/", "更多"], ["/hot/", "更多"], ["/models/", "👩 按女优"], ["/tags/black-pantyhose/", "黑丝"], ["/tags/knee-socks/", "过膝袜"], ["/tags/sportswear/", "运动装"], ["/tags/flesh-toned-pantyhose/", "肉丝"], ["/tags/pantyhose/", "丝袜"], ["/tags/glasses/", "眼镜娘"], ["/tags/kemonomimi/", "兽耳"], ["/tags/fishnets/", "渔网"], ["/tags/swimsuit/", "泳衣"], ["/tags/school-uniform/", "校服"], ["/tags/cheongsam/", "旗袍"], ["/tags/wedding-dress/", "婚纱"], ["/tags/maid/", "女仆"], ["/tags/kimono/", "和服"], ["/tags/stockings/", "吊带袜"], ["/tags/bunny-girl/", "兔女郎"], ["/tags/Cosplay/", "Cosplay"]]], ["日本AV", "javeve", "JAVEVE", [["/tag", "标签"]]], ["日本AV", "javsb", "JAVSB", [["/guochan", "国产自拍"], ["/aijuchang", "全部AI短剧"], ["/javtype/chinese-subtitle", "中文字幕"], ["/javtype/new", "最近更新"], ["/javtype/release", "新作上市"], ["/javtype/uncensored-leak", "无码流出"], ["/javtype/actresses", "女优一览"], ["/javtype/genres", "类型"], ["/javtype/makers", "发行商"], ["/javtype/VR", "VR"], ["/javtype/today-hot", "今日热门"], ["/javtype/weekly-hot", "本周热门"], ["/javtype/monthly-hot", "本月热门"], ["/javtype/english-subtitle", "英文字幕"], ["/javtype/siro", "SIRO"], ["/javtype/luxu", "LUXU"], ["/javtype/gana", "GANA"], ["/javtype/scute", "S-CUTE"], ["/javtype/ara", "ARA"], ["/javtype/fc2", "FC"], ["/javtype/heyzo", "HEYZO"], ["/javtype/tokyohot", "东京热"], ["/javtype/1pondo", "一本道"], ["/javtype/caribbeancom", "Caribbeancom"]]], ["日本AV", "missav", "MISSAV", [["/chinese-subtitle", "中文字幕"], ["/new", "最近更新"], ["/release", "新作上市"], ["/uncensored-leak", "无码影片"], ["/siro", "素人"], ["/today-hot", "今日热门"], ["/weekly-hot", "本周热门"], ["/monthly-hot", "本月热门"], ["/guochan", "国产"], ["/oumei", "欧美大片"], ["/ai", "AI短剧"], ["/actresses", "女优一览"], ["/genres", "类型"], ["/makers", "发行商"], ["/klive", "韩国直播"], ["/fc2", "FC"], ["/ff63b0f2582ab6edb53cnact-227", "01:58:"], ["/e81edf3a8cd62e8f41ffnact-228", "02:01:"], ["/ce2c4f081e5d2a44a62fnact-233", "02:01:"], ["/94fca67f06ffa1b5ecfenact-226", "02:02:"], ["/d5803524aa2d98c035b6fc2-ppv-5026198", "02:18:"], ["/2d900871ab89e62b2d5favsa-472", "02:00:"], ["/95c76fd8eed3fd62ae83cead-782", "03:38:"], ["/7c280a54869af5bb9abbaldn-635", "02:09:"]]], ["日本AV", "supjav", "SUPJAV", [["/chinese-subtitle", "中文字幕"], ["/recent-update", "最近更新"], ["/new-release", "新发布"], ["/uncensored-leaked", "泄露未审查"], ["/actresses", "热门女演员"], ["/trending", "热门"], ["/today-hot", "今日热门"], ["/weekly-hot", "本周热门"], ["/monthly-hot", "本月热门"], ["/genres", "类型"], ["/makers", "制作商"], ["/guochan", "国产自拍"], ["/aijuji", "全部AI短剧"], ["/genres/vr", "VR"], ["/tags/siro", "SIRO"], ["/tags/259luxu", "LUXU"], ["/tags/200gana", "200GANA"], ["/tags/s-cute", "S-CUTE"], ["/tags/261ara", "ARA"], ["/tags/fc2", "FC"], ["/tags/heyzo", "HEYZO"], ["/tags/tokyo-hot", "Tokyo-Hot"], ["/tags/1pondo", "1pondo"], ["/tags/caribbeancom", "Caribbeancom"]]], ["日本AV", "javhd", "JAVHD", [["/jav", "日本AV"], ["/chinese-subtitle", "中文字幕 中字"], ["/uncensored", "无码流出"], ["/guochan", "国产视频"], ["/duanshipin", "短视频 竖屏"], ["/aijavduanju", "AI成人短剧 AI"], ["/actresses", "女优"], ["/new", "新作上市"], ["/hot", "本周热播"], ["/makers", "发行商"], ["/genres", "全部题材"], ["/month", "本月榜单"], ["/actress/%E6%B3%A2%E5%A4%9A%E9%87%8E%E7%BB%93%E8%A1%A3", "波多野结衣"], ["/actress/%E5%A4%A7%E6%A7%BB%E5%93%8D", "大槻响"], ["/actress/%E9%A3%8E%E9%97%B4%E7%94%B1%E7%BE%8E", "风间由美"], ["/actress/%E7%AD%B1%E7%94%B0%E4%BC%98", "筱田优"], ["/actress/%E6%BB%A8%E5%B4%8E%E7%9C%9F%E7%BB%AA", "滨崎真绪"], ["/actress/baed7116e14fd0a67a3dJULIA", "JULIA"], ["/actress/%E8%95%BE", "蕾"], ["/actress/%E5%B0%8F%E6%97%A9%E5%B7%9D%E6%80%9C%E5%AD%90", "小早川怜子"], ["/actress/%E7%BF%94%E7%94%B0%E5%8D%83%E9%87%8C", "翔田千里"], ["/actress/%E8%8E%B2%E5%AE%9E%E5%85%8B%E8%95%BE%E9%9B%85", "莲实克蕾雅"], ["/maker/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88", "桃太郎映像出版"], ["/maker/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友"]]], ["日本AV", "avxtt", "AVXTT", [["/trending", "本周热播"], ["/stars", "女优名录"], ["/topics", "全部题材"], ["/library", "日本AV"], ["/subtitled", "中文字幕 中字"], ["/leaked", "无码流出"], ["/scoop", "黑料吃瓜 热瓜"], ["/aiavxduanju", "AI成人短剧 AI"], ["/fresh", "最新上架"], ["/monthly", "本月热映"], ["/studios", "发行商"], ["/find", "站内分类检索"], ["/scoop/rank", "吃瓜热榜"], ["/studio/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88", "桃太郎映像出版"], ["/studio/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友"], ["/studio/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ"], ["/studio/e114fdce83e7f9abfe72E-BODY", "E-BODY"], ["/studio/04052530fed65073bedbOPPAI", "OPPAI"], ["/studio/e4a4fc3cbba5baa41365kawaii", "kawaii"], ["/scoop/tags", "全部 ›"], ["/scoop/latest", "最新爆料速递"], ["/aiavxduanju/tags", "AI题材标签"], ["/scoop/col/d0b26daf87ff12c76acdjrrs", "今日热瓜"], ["/scoop/col/9f280cc163b590aa4cf1zbjx", "周榜精选"]]], ["日本AV", "av01", "赤影AV", [["/xinpian", "发行表"], ["/zhoubang", "日本AV周榜"], ["/yuebang", "日本AV月榜"], ["/ticai", "题材索引"], ["/latest", "日本AV"], ["/zimu", "中文字幕"], ["/wuma", "无码AV"], ["/nvyou", "女优"], ["/changshang", "厂商"], ["/heiliao", "黑料"], ["/aizhoubang", "AI短剧"], ["/heiliao/zuixin", "最新稿件"], ["/heiliao/bang", "爆料热榜"], ["/heiliao/lanmu", "栏目总览"], ["/ticai/%E4%BE%BF%E5%88%A9%E5%BA%97", "专栏 ›"], ["/ticai/%E8%8A%82%E6%97%A5%E4%B8%BB%E9%A2%98", "节日主题"], ["/ticai/%E7%BB%BC%E8%89%BA", "综艺"], ["/ticai/%E5%A4%84%E5%A5%B3%E4%BD%9C%2F%E5%BC%95%E9%80%80%E4%BD%9C", "处女作/引退作"], ["/ticai/%E5%BD%95%E5%83%8F", "录像"], ["/ticai/%E5%81%A5%E8%BA%AB%E6%88%BF", "健身房"], ["/ticai/%E5%9B%BE%E4%B9%A6%E9%A6%86", "图书馆"], ["/ticai/%E5%AD%A6%E6%A0%A1", "学校"], ["/ticai/%E5%8E%95%E6%89%80", "厕所"], ["/ticai/%E6%B1%BD%E8%BD%A6", "汽车"]]], ["日本AV", "av02", "晴番AV", [["/new", "新 日本AV新番"], ["/release", "历 发行表"], ["/hot-week", "热 本周热播"], ["/cn-sub", "字 JAV中文字幕"], ["/uncut", "无 无码AV"], ["/girls", "优 AV女优"], ["/genres", "题 题材"], ["/labels", "牌 厂牌"], ["/gua", "瓜 吃瓜"], ["/aizhuiju", "AI AI追剧"], ["/s", "搜番"], ["/genre/%E7%AB%A5%E8%B4%9E", "这个题材"], ["/genre/%E4%BE%BF%E5%88%A9%E5%BA%97", "这个题材"], ["/label/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88", "桃太郎映像出版"], ["/label/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友"], ["/label/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ"], ["/label/fe23324ad5d36e4bfe21E-BODY", "E-BODY"], ["/label/9869486c634dfbdb99eaOPPAI", "OPPAI"], ["/label/918e2544bdc9ec1fbb24kawaii", "kawaii"], ["/gua/tags", "吃瓜话题"], ["/aizhuiju/tags", "AI题材合集"], ["/gua/c/de2445e62ce23b5f98c7qwys", "社会奇闻"], ["/gua/c/95f000d955ec5a34976atgqg", "投稿求瓜"], ["/gua/c/1c488f117e83aef9de15whhl", "网红黑料"]]], ["日本AV", "av03", "橘夜AV", [["/new", "日本AV新片"], ["/zimu", "中文字幕AV"], ["/wuma", "无码流出"], ["/zhoubang", "本周播放榜"], ["/nvyou", "女优"], ["/fabu", "发行日历"], ["/ticai", "题 题材"], ["/changshang", "厂 厂商"], ["/aizhuanti", "AI AI短剧"], ["/baoliao", "瓜 吃瓜爆料"], ["/yuebang", "本月播放榜"], ["/aizhuanti/zhuanti", "AI题材墙"], ["/baoliao/lanmu", "爆料栏目"], ["/ticai/%E5%AE%B6%E6%94%BF%E5%A6%87", "更多家政妇 ›"], ["/ticai/%E5%87%BA%E8%BD%A8", "更多出轨 ›"], ["/changshang/I%20ENERGY", "I ENERGY"], ["/changshang/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88", "桃太郎映像出版"], ["/changshang/Alice%20Japan", "Alice Japan"], ["/changshang/KM%20Produce", "KM Produce"], ["/changshang/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友"], ["/changshang/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ"], ["/changshang/acc67943390ceadbff88E-BODY", "E-BODY"], ["/changshang/%E3%83%97%E3%83%A9%E3%83%8D%E3%83%83%E3%83%88%E3%83%97%E3%83%A9%E3%82%B9", "プラネットプラス"], ["/changshang/f9fd94b6362e64b495efOPPAI", "OPPAI"]]], ["日本AV", "av04", "青澜AV", [["/latest", "JAV新片"], ["/chs", "中文字幕"], ["/leak", "无码流出"], ["/hot7", "热播榜"], ["/premiere", "发行日历"], ["/actress", "女优"], ["/genre", "题材"], ["/label", "厂牌"], ["/aisudi", "AI新剧速递"], ["/gua", "吃瓜看料"], ["/hot30", "月度热播"], ["/gua/hot", "看料热榜"], ["/genre/%E6%B4%97%E6%B5%B4%E5%9C%BA", "看全部 →"], ["/genre/%E5%AD%A6%E6%A0%A1", "看全部 →"], ["/label/I%20ENERGY", "I ENERGY"], ["/label/%E6%A1%83%E5%A4%AA%E9%83%8E%E6%98%A0%E5%83%8F%E5%87%BA%E7%89%88", "桃太郎映像出版"], ["/label/Alice%20Japan", "Alice Japan"], ["/label/KM%20Produce", "KM Produce"], ["/label/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友"], ["/label/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ"], ["/label/493c24e3556c5e32971eE-BODY", "E-BODY"], ["/label/%E3%83%97%E3%83%A9%E3%83%8D%E3%83%83%E3%83%88%E3%83%97%E3%83%A9%E3%82%B9", "プラネットプラス"], ["/label/b3249ebd4431b37ec9deOPPAI", "OPPAI"], ["/label/430f7ae4fef6db5c05f7kawaii", "kawaii"]]], ["日本AV", "av05", "霓虹AV", [["/new", "新片"], ["/zimu", "中字 字"], ["/wuma", "无码"], ["/girls", "女优"], ["/genres", "题材"], ["/labels", "厂商"], ["/aibiaoqian", "AI短剧"], ["/gua", "吃瓜"], ["/release", "新作发行表"], ["/rank/week", "排行 榜"], ["/rank/month", "月榜"], ["/gua/hot", "吃瓜热榜"], ["/aibiaoqian/tags", "AI全部标签"], ["/genre/%E6%B1%BD%E8%BD%A6", "全部 →"], ["/genre/%E4%BA%B2%E5%B1%9E", "全部 →"], ["/girl/%E5%B0%8F%E6%97%A9%E5%B7%9D%E6%80%9C%E5%AD%90", "全部 →"], ["/genre/%E8%8A%82%E6%97%A5%E4%B8%BB%E9%A2%98", "节日主题 20 部"], ["/genre/%E7%BB%BC%E8%89%BA", "综艺 106 部"], ["/genre/%E5%BD%95%E5%83%8F", "录像 2212 部"], ["/genre/%E4%BE%BF%E5%88%A9%E5%BA%97", "便利店 212 部"], ["/genre/%E5%81%A5%E8%BA%AB%E6%88%BF", "健身房 155 部"], ["/genre/%E5%9B%BE%E4%B9%A6%E9%A6%86", "图书馆 364 部"], ["/genre/%E5%AD%A6%E6%A0%A1", "学校 1660 部"], ["/genre/%E5%8E%95%E6%89%80", "厕所 883 部"]]], ["日本AV", "av06", "岛国AV", [["/xinpian", "新片上架"], ["/wuma", "无码影片"], ["/zimu", "中文字幕"], ["/faxing", "发行表"], ["/nvyou", "女优"], ["/ticai", "题材"], ["/changshang", "厂商"], ["/aiseqingduanju", "短剧首页"], ["/oumei", "欧美首页"], ["/banfu/zhou", "人气番付"], ["/aiseqingduanju/tags", "全部题材"], ["/oumei/tags", "欧美标签"], ["/oumei/stars", "欧美演员"], ["/oumei/studios", "欧美片商"], ["/banfu/yue", "月榜 →"], ["/ticai/%E8%8A%82%E6%97%A5%E4%B8%BB%E9%A2%98", "节日主题 20 部"], ["/ticai/%E7%BB%BC%E8%89%BA", "综艺 106 部"], ["/ticai/%E5%BD%95%E5%83%8F", "录像 2212 部"], ["/ticai/%E4%BE%BF%E5%88%A9%E5%BA%97", "便利店 212 部"], ["/ticai/%E5%81%A5%E8%BA%AB%E6%88%BF", "健身房 155 部"], ["/ticai/%E5%9B%BE%E4%B9%A6%E9%A6%86", "图书馆 364 部"], ["/ticai/%E5%AD%A6%E6%A0%A1", "学校 1660 部"], ["/ticai/%E5%8E%95%E6%89%80", "厕所 883 部"], ["/ticai/%E6%B1%BD%E8%BD%A6", "汽车 694 部"]]], ["日本AV", "av07", "AV天堂", [["/xinzuo", "日本AV"], ["/zhongzi", "中文字幕 jav中文字幕"], ["/liuchu", "无码流出 无码版本"], ["/shangshi", "上市日历 按发行日"], ["/nvyou", "AV女优 按作品数"], ["/pianshang", "片商目录 厂牌与片商"], ["/leixing", "类型大全 剧情、制服等"], ["/duanshipin", "竖屏短视频 上下滑动"], ["/aitiantangju", "AI短剧 短剧与漫剧"], ["/oumei", "欧美频道 点击播放"], ["/tianti/zhou", "天梯周榜 本周播放"], ["/tianti/yue", "天梯月榜 本月播放"], ["/aitiantangju/tags", "短剧题材 按题材看"], ["/oumei/tags", "欧美标签 中文标签"], ["/leixing/%E7%AB%A5%E8%B4%9E", "童贞 741 部"], ["/leixing/%E5%B9%B4%E9%BE%84%E5%B7%AE", "年龄差 407 部"], ["/leixing/%E8%AF%B1%E6%83%91", "诱惑 2499 部"], ["/leixing/%E5%AE%B6%E6%94%BF%E5%A6%87", "家政妇 312 部"], ["/leixing/%E6%B1%BD%E8%BD%A6", "汽车 694 部"], ["/leixing/%E8%8A%82%E6%97%A5%E4%B8%BB%E9%A2%98", "节日主题 20 部"], ["/leixing/%E5%8E%95%E6%89%80", "厕所 883 部"], ["/leixing/%E5%87%BA%E8%BD%A8", "出轨 6752 部"], ["/leixing/%E5%9B%BE%E4%B9%A6%E9%A6%86", "图书馆 364 部"], ["/leixing/%E5%A4%AB%E7%9B%AE%E5%89%8D%E7%8A%AF", "夫目前犯 579 部"]]], ["日本AV", "av08", "番线AV", [["/xinpian", "新 新片"], ["/zimu", "字 中文字幕"], ["/wuma", "码 无码流出"], ["/faxing", "历 发行日历"], ["/nvyou", "优 AV女优"], ["/changshang", "商 片商"], ["/ticai", "题 题材"], ["/bang/zhou", "榜 周榜"], ["/bang/yue", "月榜 · 本月播放"], ["/ticai/%E5%B7%A8%E6%B1%89", "全部 ›"], ["/ticai/%E6%B3%B3%E6%B1%A0", "泳池 303 部"], ["/ticai/%E9%AD%94%E9%95%9C%E5%8F%B7", "魔镜号 136 部"], ["/ticai/%E5%A4%8D%E4%BB%87", "复仇 255 部"], ["/ticai/%E5%8E%95%E6%89%80", "厕所 883 部"], ["/ticai/%E5%AE%B6%E6%94%BF%E5%A6%87", "家政妇 312 部"], ["/ticai/%E7%BB%BC%E8%89%BA", "综艺 106 部"], ["/ticai/%E4%BE%BF%E5%88%A9%E5%BA%97", "便利店 212 部"], ["/ticai/%E7%AB%A5%E8%B4%9E", "童贞 741 部"], ["/ticai/%E5%88%91%E5%85%B7", "刑具 345 部"], ["/ticai/%E9%80%83%E7%8A%AF", "逃犯 33 部"], ["/ticai/%E6%B4%97%E6%B5%B4%E5%9C%BA", "洗浴场 402 部"], ["/changshang/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友 2850 部"], ["/changshang/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ 1825 部"], ["/changshang/e4552024d4df05063190OPPAI", "OPPAI 3182 部"]]], ["日本AV", "av09", "绯鉴AV", [["/mingjian", "女优名鉴"], ["/shangxin", "本日上新"], ["/zhongwen", "中文字幕"], ["/wumaban", "无码流出"], ["/fashou", "发售日程"], ["/zhizuo", "制作商"], ["/fengge", "风格"], ["/renqi/yue", "人气榜"], ["/renqi/zhou", "周人气榜 · 本周播放"], ["/fengge/%E6%B1%BD%E8%BD%A6", "汽车"], ["/fengge/%E6%B3%B3%E6%B1%A0", "泳池"], ["/zhizuo/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友 2850 部"], ["/zhizuo/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ 1825 部"], ["/zhizuo/2038eb37bf7c7ca6e5fdOPPAI", "OPPAI 3182 部"], ["/fengge/%E4%B8%91%E7%94%B7", "丑男 113 部"], ["/fengge/%E7%94%B5%E8%BD%A6", "电车 352 部"], ["/fengge/%E5%87%BA%E8%BD%A8", "出轨 6752 部"], ["/fengge/%E5%A4%AB%E7%9B%AE%E5%89%8D%E7%8A%AF", "夫目前犯 579 部"], ["/fengge/%E8%8A%82%E6%97%A5%E4%B8%BB%E9%A2%98", "节日主题 20 部"], ["/fengge/%E5%87%8C%E8%BE%B1", "凌辱 4691 部"], ["/fengge/%E5%A4%8D%E4%BB%87", "复仇 255 部"], ["/fengge/%E6%83%85%E4%BE%A3", "情侣 545 部"], ["/fengge/%E9%AD%94%E9%95%9C%E5%8F%B7", "魔镜号 136 部"], ["/fengge/%E7%AB%A5%E8%B4%9E", "童贞 741 部"]]], ["日本AV", "av10", "番廊AV", [["/zhuti", "题材分类"], ["/zuixin", "最新上架"], ["/zimuban", "中文字幕"], ["/wuxiu", "无修正"], ["/xinfa", "新片发售"], ["/pinpai", "片商"], ["/chuyan", "出演女优"], ["/bofang/zhou", "播放榜"], ["/bofang/yue", "本月播放榜"], ["/pinpai/%E3%83%97%E3%83%A9%E3%83%8D%E3%83%83%E3%83%88%E3%83%97%E3%83%A9%E3%82%B9", "プラネットプラス"], ["/pinpai/9bd700180a0eb81dca12kawaii", "kawaii"], ["/pinpai/7ec5f1a726c3a182b33cCrystal-Eizou", "更多 →"], ["/pinpai/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友 2850 部"], ["/pinpai/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ 1825 部"], ["/pinpai/e300847723b6507a4b21OPPAI", "OPPAI 3182 部"]]], ["日本AV", "av11", "绒幕AV", [["/zhongzi", "中文字幕"], ["/shangying", "最新上映"], ["/liuchu", "无码流出"], ["/shoufa", "发售首映"], ["/zhuanchang", "题材专场"], ["/chupin", "出品片商"], ["/dengtai", "登台女优"], ["/reying/zhou", "热映榜"], ["/zhuanchang/%E9%AD%94%E9%95%9C%E5%8F%B7", "魔镜号"], ["/zhuanchang/%E5%87%BA%E8%BD%A8", "出轨"], ["/zhuanchang/%E5%B9%B4%E9%BE%84%E5%B7%AE", "年龄差"], ["/zhuanchang/%E5%81%A5%E8%BA%AB%E6%88%BF", "健身房"], ["/zhuanchang/%E4%BE%BF%E5%88%A9%E5%BA%97", "便利店"], ["/zhuanchang/%E5%A4%9AP", "多P"], ["/zhuanchang/%E4%B8%91%E7%94%B7", "丑男"], ["/zhuanchang/%E5%AE%B6%E6%94%BF%E5%A6%87", "家政妇"], ["/reying/zhongzi", "全部场次 →"], ["/reying/yue", "本月热映榜"], ["/zhuanchang/%E5%AD%A6%E6%A0%A1", "学校 1660 部"], ["/zhuanchang/%E7%90%83%E9%98%9F%E7%BB%8F%E7%90%86", "球队经理 99 部"], ["/zhuanchang/%E7%9B%91%E7%8B%B1", "监狱 674 部"], ["/zhuanchang/%E7%94%B5%E8%BD%A6", "电车 352 部"], ["/zhuanchang/%E6%83%85%E4%BE%A3", "情侣 545 部"], ["/zhuanchang/%E7%BB%BC%E8%89%BA", "综艺 106 部"]]], ["日本AV", "av12", "番速AV", [["/xinfan", "新番上架"], ["/rili", "发售日历"], ["/zimupian", "中文字幕"], ["/wumapian", "无码流出"], ["/nvxing", "女优"], ["/changpai", "厂牌"], ["/pinlei", "类别"], ["/rebo/jinri", "热播榜"], ["/rebo/zhou", "本周热播榜"], ["/rebo/yue", "本月热播榜"], ["/changpai/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友 2850 部"], ["/changpai/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ 1825 部"], ["/changpai/2c1ed87e11c30895c3f1OPPAI", "OPPAI 3182 部"]]], ["日本AV", "av13", "素流AV", [["/liuchuku", "无码流出"], ["/suren", "素人AV"], ["/fc2pian", "FC"], ["/chouti", "片源抽屉"], ["/zimudang", "中文字幕"], ["/xinru", "新入库"], ["/renwu", "女优"], ["/suoyin", "题材"], ["/chupin", "全部 →"], ["/diaoyue/liuchu", "播放榜"], ["/chouti/f505e770fbf690cae54dnaughty4610", "顽皮 4610 无码"], ["/chouti/efdf21d4af0fb2bedffcara", "ARA 素人"], ["/chouti/29d04d691e7aa6421fd11pondo", "一本道 无码"], ["/chouti/3d72f4638e70b0878257heyzo", "HEYZO 无码"], ["/chouti/7694357f3a162db96f4fgana", "GANA 素人"], ["/diaoyue/suren", "素人AV本周播放榜"], ["/diaoyue/yue", "日本AV本月播放榜"], ["/chouti/5448e98a4ac205aa1ef7naughty0930", "顽皮"], ["/chouti/01dbb3603778eeec4f53siro", "SIRO"], ["/chouti/500e217a9210159c9d38xxxav", "XXX-AV"], ["/suoyin/%E9%BB%91%E4%BA%BA", "黑人 155 部"], ["/suoyin/%E6%90%9C%E6%9F%A5%E5%AE%98", "搜查官 211 部"], ["/suoyin/%E6%B3%B3%E6%B1%A0", "泳池 303 部"], ["/suoyin/%E7%9B%91%E7%8B%B1", "监狱 674 部"]]], ["日本AV", "av14", "旧番AV", [["/niandai", "年代长廊"], ["/shangjia", "最新上架"], ["/xinjuan", "新片发行"], ["/zimupian", "中文字幕"], ["/wumapian", "无修正"], ["/yanyuan", "女优"], ["/changpai", "厂牌"], ["/leibie", "类别"], ["/paihang/leiji", "播放榜"], ["/niandai/7e210d529d52249921322001", "'"], ["/niandai/447f3307d762126732d92002", "'"], ["/niandai/fc809f6d42bde91f953e2003", "'"], ["/niandai/f849ed17a731ef1bb9a12004", "'"], ["/niandai/f8cc34594044ccb082b62006", "'"], ["/niandai/482f97426c8d1ba1ae852007", "'"], ["/niandai/5c4eba80b66aa493b3f42008", "'"], ["/niandai/5f303796e50e9f5c48972009", "'"], ["/niandai/acca39bba2fdb5d6954d2011", "'"], ["/niandai/26aefa53c92efd554f902012", "'"], ["/niandai/b02836b9df1f73d160582013", "'"], ["/niandai/ede3be844911fa2fe3302014", "'"], ["/niandai/397a79940f028f020d152016", "'"], ["/niandai/febaf2f4866d41780a562017", "'"], ["/niandai/94c25cb2ae9f1608cbcd2018", "'"]]], ["日本AV", "av15", "热榜AV", [["/zimuqu", "中字热播"], ["/wumaqu", "无码热播"], ["/gengxin", "最新上架"], ["/shouqi", "手气发现"], ["/hongxing", "女优"], ["/pianshang", "片商"], ["/fenlei", "题材"], ["/rebang/benzhou", "本周榜"], ["/rebang/zuori", "昨日榜"], ["/rebang/benyue", "本月榜"], ["/rebang/leiji", "累计榜"], ["/pianshang/%E3%82%BB%E3%83%AC%E3%83%96%E3%81%AE%E5%8F%8B", "セレブの友 2850 部"], ["/pianshang/%E3%83%89%E3%82%B0%E3%83%9E", "ドグマ 1825 部"], ["/pianshang/c662bffce388d9fe74ccOPPAI", "OPPAI 3182 部"]]], ["影视", "dianying", "光影电影网", [["/dianying/", "电影"], ["/dianshiju/", "电视剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/duanju/", "短剧"], ["/paihang/", "排行榜"], ["/zuixin/", "最近更新"], ["/dianying/43f39d67b7c925cc232e106/", "更多剧情片"], ["/dianying/760678aa60e84fc70bc2115/", "更多纪录片"], ["/dianying/1c6c4c885418e23f6a84102/", "喜剧片"], ["/dianying/df471701e9f84626eea5101/", "动作片"], ["/dianying/1f16a9f7d1fd0df2da27105/", "恐怖片"], ["/dianying/32b6167ebef46d1df59f103/", "爱情片"], ["/dianying/19900fba1ecb77498489104/", "科幻片"], ["/dianying/ba1b14f727ee0d927fd0112/", "战争片"], ["/dianshiju/8b2b932699b7fa3ebbcd201/", "内地剧"], ["/dianshiju/56b197acf15f8d625acb206/", "欧美剧"], ["/dianshiju/631e35e4fb40da7c0305202/", "香港剧"], ["/dianshiju/f0ec618779eb7934610c205/", "日剧"], ["/dianshiju/c3ec06fef5adcef5892b204/", "韩剧"], ["/dianshiju/cb77f2de4dfc93193226208/", "纪录剧集"], ["/dianshiju/9b970f5333e5a6a36e24207/", "东南亚剧"], ["/dianshiju/91aea16baf8ff5893ba8203/", "台湾剧"], ["/dongman/9e57b1a8a99b7ff2a4ef302/", "日本动漫"]]], ["影视", "maotai", "胶片纪", [["/dianying/", "电影"], ["/lianxuju/", "连续剧"], ["/dongman/", "动漫"], ["/duanju/", "短剧"], ["/zongyi/", "综艺"], ["/tiyu/", "体育"], ["/paihang/", "排行榜"], ["/zuixin/", "最近更新"], ["/dianying/2c3b41e5cfe323889f2911/", "更多剧情片"], ["/dianying/f419c009db8236cbf9858/", "喜剧片"], ["/dianying/e277f1cefe19af5e0ca06/", "动作片"], ["/dianying/9cb680b1bfb8054c2ff55/", "纪录片"], ["/dianying/30019e5b5d41cc84513210/", "恐怖片"], ["/dianying/69c1a3bf00ee1d1f56187/", "爱情片"], ["/dianying/83805a641f88b8a503dd20/", "动漫电影"], ["/dianying/7a2bf1329664ff1a55e59/", "科幻片"], ["/lianxuju/ec41ee834314e6d775d213/", "国产剧"], ["/lianxuju/3bf9a6fef4e02862407715/", "欧美剧"], ["/lianxuju/f3d7e3ff3ba00c383fad22/", "日本剧"], ["/lianxuju/abfef5bb11eaf68f9cf416/", "韩剧"], ["/lianxuju/e4ddc6917c9f3ab3573714/", "香港剧"], ["/lianxuju/79c899669798ed6c301121/", "泰国剧"], ["/lianxuju/964d58241778794daab223/", "台湾剧"], ["/lianxuju/94bdf17c4fbe508e072924/", "海外剧"]]], ["影视", "ruyi", "影评公社", [["/dianying/", "电影"], ["/lianxuju/", "连续剧"], ["/jieshuo/", "电影解说"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/tiyu/", "体育"], ["/bangdan/", "新片榜"], ["/gengxin/", "最近更新"], ["/dianying/8032a0d6cdc5d1c1ef0447/", "全部动画电影"], ["/dianying/e83fbd2e61a11e2bae5d11/", "剧情片"], ["/dianying/6fea7eb9b8437e1d14df7/", "喜剧片"], ["/dianying/6b6971669834b087fe5a6/", "动作片"], ["/dianying/62ea754af7960dbbfd5a10/", "恐怖片"], ["/dianying/7828519b36a17422c43c8/", "爱情片"], ["/dianying/3c6f50a2ebe1d488193e20/", "记录片"], ["/dianying/6e8f8c28bee1f10ebbbd9/", "科幻片"], ["/lianxuju/3d53cec2463324799aa846/", "短剧"], ["/lianxuju/780f74f301202aba61de13/", "国产剧"], ["/lianxuju/622c37d4e8fcc651510c16/", "欧美剧"], ["/lianxuju/974bed541eac1b5b071e22/", "日本剧"], ["/lianxuju/357ad8b6604bcae2e05615/", "韩国剧"], ["/lianxuju/af8fc4f97237cf8dfc8a24/", "泰国剧"], ["/lianxuju/66bd3e872959478ad8d623/", "海外剧"], ["/lianxuju/113da67b59ca16ee630214/", "香港剧"]]], ["影视", "mangguotv", "极光片库", [["/dianying/", "电影"], ["/lianxuju/", "连续剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/top/", "排行榜"], ["/latest/", "最近更新"], ["/dianying/b549d966fcc761e9be5e30/", "更多剧情片"], ["/dianying/3f84978932aaa0ec949827/", "更多爱情片"], ["/dianying/0bb470b9d51964d237a829/", "更多恐怖片"], ["/dianying/dbed72abf47efbce9ef526/", "更多喜剧片"], ["/dianying/2e4e12b06c7f5ae8eeea25/", "动作片"], ["/dianying/0963f69010b449e5b84864/", "纪录片"], ["/dianying/22069063053dee54128928/", "科幻片"], ["/dianying/8036f3ac074703ad6e4d72/", "动画片"], ["/lianxuju/225b0cfcd1a4d8367a7733/", "国产剧"], ["/lianxuju/1fa56758e9e8bd80035538/", "日本剧"], ["/lianxuju/77abe7037f83fc520de234/", "香港剧"], ["/lianxuju/d5d86a61b13ec02e42e536/", "欧美剧"], ["/lianxuju/ba990d154a987f0a646940/", "泰国剧"], ["/lianxuju/12ce941b2bf559e69cf135/", "韩国剧"], ["/lianxuju/7f3c6084f12f53987b8037/", "台湾剧"], ["/lianxuju/a80b3f5c99a44f659ebb82/", "Netflix自制剧"], ["/duanju/f8de8932563f7f71aec555/", "古装仙侠"]]], ["影视", "hongniu", "红幕影院", [["/dianying/", "电影"], ["/lianxuju/", "连续剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/jilupian/", "纪录片"], ["/tiyu/", "体育"], ["/hot/", "排行榜"], ["/new/", "最近更新"], ["/dianying/9e1811bed3b04bd9376320/", "同类推荐"], ["/dianying/0681a4db18b00f950db910/", "同类推荐"], ["/hot/dianying/", "完整榜单 →"], ["/dianying/1009a8029ff4cd3c7f1c6/", "喜剧片"], ["/dianying/c000d4c38d0324a8a9f45/", "动作片"], ["/dianying/bab1852d0605a0c3b0409/", "恐怖片"], ["/dianying/07aa4fd3288537269cd77/", "爱情片"], ["/dianying/838d2c3864a14a917f7b8/", "科幻片"], ["/dianying/9f4f9435a875596c5d3911/", "战争片"], ["/lianxuju/6689c7f7c6b5d4dd311c12/", "国产剧"], ["/lianxuju/175e0247058b6b28d7b015/", "欧美剧"], ["/lianxuju/3343534902175d9884c014/", "日剧"], ["/lianxuju/1733ea8d42d10fa6fc7218/", "韩剧"], ["/lianxuju/d45bb882a36d93cc8f1c17/", "泰剧"], ["/lianxuju/0079aaccd9434564fef313/", "港澳剧"]]], ["影视", "guangsu", "晨光片场", [["/dianying/", "电影"], ["/dianshiju/", "电视剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/jilupian/", "纪录片"], ["/tiyu/", "体育"], ["/charts/", "排行榜"], ["/recent/", "最近更新"], ["/dianying/2e327b1c587a4c8629aa10/", "剧情片"], ["/dianying/fc5e55c4f78fb60b8eb56/", "动作片"], ["/dianying/d4c9754fe83f2bc6a15411/", "恐怖片"], ["/dianying/3c90472718eb378824018/", "爱情片"], ["/dianying/744341f1f6e501b4b08320/", "动漫电影"], ["/dianying/95d9190778493b74c3f07/", "喜剧片"], ["/dianying/411774076458103903809/", "科幻片"], ["/dianying/b9dcdab4daac58a8847712/", "战争片"], ["/dianshiju/89389cd8755d390a0b7413/", "大陆剧"], ["/dianshiju/602ef423fd0f0c74e95814/", "欧美剧"], ["/dianshiju/068763b865dc60c1d58f21/", "日剧"], ["/dianshiju/6c7a06f44866815286fe16/", "韩剧"], ["/dianshiju/16aa3b4b2b98fc7af79323/", "泰剧"], ["/dianshiju/a390d6284018f40c30aa15/", "港澳剧"], ["/dianshiju/8fb9d72b58dc49f47b5f22/", "台湾剧"]]], ["影视", "xinlang", "潮汐影社", [["/dianying/", "电影"], ["/dianshiju/", "电视剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/tiyu/", "体育"], ["/rank/", "排行榜"], ["/today/", "最近更新"], ["/dianying/eeb467b73c983629704917/", "更多动画片"], ["/dianying/1ed13fed68bd47edfb5410/", "更多剧情片"], ["/dianying/051f3c151d5c8526a56b12/", "喜剧片"], ["/dianying/879d9bee06c6b64e0d6e6/", "动作片"], ["/dianying/060b602e1dbc0d10cc1411/", "恐怖片"], ["/dianying/c591885bfaefaa5c703c7/", "爱情片"], ["/dianying/f6d93d41f0f2250d37735/", "纪录片"], ["/dianying/39791e2420e828ee72e58/", "科幻片"], ["/dianshiju/b8a9f7496064d568007613/", "大陆剧"], ["/dianshiju/464eb368d934ec2ab5e116/", "欧美剧"], ["/dianshiju/2d17454a9e0569d6dcaa20/", "日剧"], ["/dianshiju/0e6bf73d55c46e0d0cd218/", "韩剧"], ["/dianshiju/9d0d76e87f552e59591b21/", "泰剧"], ["/dianshiju/0243bbba83fc1dc5024714/", "港澳剧"], ["/dianshiju/2bfdfb4c86a49ed9849415/", "台湾剧"], ["/duanju/ffeda6f238c2e5488f0c50/", "现代都市"]]], ["影视", "jinying", "金穗放映厅", [["/dianying/", "电影"], ["/dianshiju/", "电视剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/tiyu/", "体育"], ["/score/", "排行榜"], ["/fresh/", "最近更新"], ["/dianying/019b9c4e93d401ad808d14/", "剧情片"], ["/dianying/070c8a17a2219087a08211/", "喜剧片"], ["/dianying/c905e462db5b04fd92b59/", "动作片"], ["/dianying/acd9463a9a7fd737ac0f13/", "恐怖片"], ["/dianying/20c57c9ae82507b9321f10/", "爱情片"], ["/dianying/fe95cf9bbf150da433ed16/", "记录片"], ["/dianying/8eccbf86bec1b4303f1b23/", "动画片"], ["/dianying/7e59d6c6326d77e8c09412/", "科幻片"], ["/dianshiju/0dfe80c21118d910db1620/", "内地剧"], ["/dianshiju/282e583ac7add9e7cabb3/", "欧美剧"], ["/dianshiju/ba294c6139ab9ca42b686/", "日剧"], ["/dianshiju/6b5ce7b2e1325cd43f465/", "韩剧"], ["/dianshiju/297fa8365b3ed722bc8b7/", "马泰剧"], ["/dianshiju/7f36253d2a0caf86b3f14/", "香港剧"], ["/dianshiju/3ee6673665fc1735033f28/", "台湾剧"], ["/duanju/2de399a0ffe27b0518bd41/", "现代都市"]]], ["影视", "subo", "墨影剧场", [["/dianying/", "电影"], ["/dianshiju/", "电视剧"], ["/duanju/", "短剧"], ["/dongman/", "动漫"], ["/zongyi/", "综艺"], ["/jilupian/", "纪录片"], ["/tiyu/", "体育"], ["/best/", "排行榜"], ["/daily/", "最近更新"], ["/dianying/b38104092db95b64ad0a12/", "喜剧片"], ["/dianying/b0a26bf6e1696157d22d10/", "剧情片"], ["/dianying/c3063b2ae25fd48c395a6/", "动作片"], ["/dianying/b67326807dfd2ef9d55011/", "恐怖片"], ["/dianying/039da85a3cbb2ed8823f7/", "爱情片"], ["/dianying/0a75a0fee18b0e44b1e413/", "动漫电影"], ["/dianying/ff8e34e8ea72691c02518/", "科幻片"], ["/dianying/f2a9895ebc8c8e18b2559/", "战争片"], ["/dianshiju/a61475fd1e11aef89e8f14/", "大陆剧"], ["/dianshiju/3299ef66db59f525627117/", "美剧"], ["/dianshiju/8e0f62b06060af28349620/", "日剧"], ["/dianshiju/be87406feb4543b7bf5e16/", "韩剧"], ["/dianshiju/5f5cc5896e83c1b12dd021/", "泰剧"], ["/dianshiju/9e1464b089af883f784b18/", "港澳剧"], ["/dianshiju/5936947f6b3d96e75d9015/", "台湾剧"]]]]
SEARCH_SITES = [  # 跨站搜索代表站 [key, action, 参数名]（逐站实测有结果）
    ("ai01", "/search", "q"), ("chigua", "/search-page.html", "s"),
    ("01", "/search", "text"), ("123av", "/search", "keyword"),
    ("dianying", "/search", "wd"),
]
GROUP_SHORT = {"AI成人短剧": "AI", "吃瓜黑料": "吃瓜", "国产AV": "国产",
               "日本AV": "日本", "影视": "影视"}


def _xor(b, k):
    b = bytearray(b)
    for i in range(len(b)):
        k ^= (k << 13) & 0xffffffff
        k &= 0xffffffff
        k ^= k >> 17
        k ^= (k << 5) & 0xffffffff
        k &= 0xffffffff
        b[i] ^= (k >> 16) & 255
    return bytes(b)


def _lz(b, n):
    o = bytearray(n)
    p = q = 0
    while p < len(b):
        f = b[p]
        p += 1
        for _ in range(8):
            if p >= len(b):
                break
            if f & 1:
                x, y = b[p], b[p + 1]
                p += 2
                d = ((x << 6) | (y >> 2)) + 1
                ln = (y & 3) + 3
                if ln == 6:
                    ln += b[p]
                    p += 1
                for r in range(q - d, q - d + ln):
                    o[q] = o[r]
                    q += 1
            else:
                o[q] = b[p]
                q += 1
                p += 1
            f >>= 1
    return bytes(o[:q])


def _unseal(body, packed=True):
    s = (struct.unpack(">I", body[:4])[0] ^ 0x5ca1ab1e) & 0xffffffff
    out = bytearray(body[4:])
    for i in range(len(out)):
        s = (s * 1103515245 + 12345) & 0xffffffff
        out[i] ^= (s >> 16) & 255
    if packed:
        out = zlib.decompress(bytes(out), -15)
    return json.loads(bytes(out).decode("utf-8"))


def _clean(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    return re.sub(r"\s+", " ", htmlmod.unescape(t)).strip()


class Spider(BaseSpider):
    def __init__(self):
        self.pic_mode = "direct"
        self.roots = ["txv593.com", "yunfuseqing.com", "yzsequ.com",
                      "ywd2.com", "yiyi223.com", "ywbobo.com"]
        self.stamp = "2026124"
        self.sites = None
        self._img_cache = {}
        self._variant_cache = {}
        self._pg1 = {}
        self._session = requests.Session() if requests is not None else None
        if self._session is not None:
            self._session.headers["User-Agent"] = UA

    def getName(self):
        return "大哥导航全站"

    def init(self, extend=""):
        try:
            ext = json.loads(extend) if isinstance(extend, str) and extend.strip().startswith("{") else {}
            if ext.get("pic") == "proxy":
                self.pic_mode = "proxy"
        except Exception:
            pass

    # ---------- 网络 ----------
    def _get(self, url, timeout=TIMEOUT, referer=""):
        headers = {"User-Agent": UA}
        if referer:
            headers["Referer"] = referer
        if self._session is not None:
            r = self._session.get(url, headers=headers, timeout=timeout,
                                  verify=False)
            return r.status_code, r.content, r.url
        import urllib.request
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(), resp.geturl()

    def _decode_shell(self, text):
        m = re.search(r'data-site-html="v2".*?\}\)\("([^"]+)",(\d+),(\d+),',
                      text, re.S)
        if not m:
            return text
        b = _xor(base64.b64decode(m.group(1)), int(m.group(3)))
        try:
            return _lz(b, int(m.group(2))).decode("utf-8", "ignore")
        except Exception:
            return zlib.decompress(b, -15).decode("utf-8", "ignore")

    def _host(self, site, root=None):
        return "https://%s-%s.%s" % (site, self.stamp, root or self.roots[0])

    def _page(self, site, path, timeout=12):
        """取站点真实 HTML：线路 root 逐个试，_sc 二进制优先。"""
        sep = "&" if "?" in path else "?"
        for root in self.roots:
            host = self._host(site, root)
            try:
                code, body, _ = self._get(host + path + sep + "_sc=1",
                                          timeout=timeout)
            except Exception:
                continue
            if code in (404, 410):
                return "", host  # 路径不存在，换线路也没用
            if code == 200 and len(body) > 11 and body[:1] not in (b"{", b"<"):
                try:
                    flag = body[0]
                    k, n = struct.unpack(">II", body[1:9])
                    tl = struct.unpack(">H", body[9:11])[0]
                    c = _xor(body[11 + tl:], k)
                    if flag == 76:
                        return _lz(c, n).decode("utf-8", "ignore"), host
                    return zlib.decompress(c, -15).decode("utf-8", "ignore"), host
                except Exception:
                    pass
            try:
                code, body, _ = self._get(host + path, timeout=timeout)
                if code in (404, 410):
                    return "", host
                if code == 200 and len(body) > 500:
                    return self._decode_shell(
                        body.decode("utf-8", "ignore")), host
            except Exception:
                continue
        return "", self._host(site)

    def _discover(self):
        """解门户目录更新站点/线路/stamp，失败用内嵌清单。"""
        if self.sites is not None:
            return self.sites
        sites = [list(s) for s in SITES]
        try:
            code, body, _ = self._get(PORTAL + "/", timeout=10)
            gate = self._decode_shell(body.decode("utf-8", "ignore"))
            hint = re.search(r"__portal=\{h:'([0-9a-f]{16})'\}", gate)
            code, body, _ = self._get(PORTAL + "/gateway-directory",
                                      timeout=10, referer=PORTAL + "/")
            d = _unseal(body)
            roots = []
            if d.get("current_root"):
                roots.append(d["current_root"])
            for r in d.get("roots") or []:
                if r not in roots:
                    roots.append(r)
            if roots:
                self.roots = roots
            if re.match(r"^\d{7}$", str(d.get("stamp", ""))):
                self.stamp = str(d["stamp"])
            catalog = d.get("catalog") or (hint.group(1) if hint else "")
            if catalog:
                code, body, _ = self._get(
                    PORTAL + "/portal-catalog/" + catalog + ".bin",
                    timeout=10, referer=PORTAL + "/")
                rows = _unseal(body)
                nav_map = {s[1]: s[3] for s in sites}
                fresh = []
                for gname, _gcode, projects in rows:
                    for p in projects:
                        fresh.append([gname, p[0], p[1],
                                      nav_map.get(p[0], [])])
                if fresh:
                    sites = fresh
        except Exception:
            pass
        self.sites = sites
        return sites

    # ---------- 封面 ----------
    @staticmethod
    def _orig_pic(pic):
        m = re.search(r"/base/([A-Za-z0-9+/=]+)\.cache", pic or "")
        if not m:
            return ""
        b = m.group(1)
        try:
            u = base64.b64decode(b + "=" * (-len(b) % 4)).decode()
            return u if u.startswith("http") else ""
        except Exception:
            return ""

    def _pic(self, pic, host):
        if not pic:
            return ""
        if pic.startswith("/"):
            pic = host + pic
        if self.pic_mode == "direct":
            return pic
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return pic
        sep = "&" if "?" in base else "?"
        return base + sep + "type=img&u=" + urllib.parse.quote(pic, safe="")

    # ---------- 卡片 ----------
    def _cards(self, site, page_html, host):
        # LD-JSON ItemList 标题映射（部分站卡片锚点内无标题）
        titles = {}
        for m in re.finditer(
                r'"name":"([^"]+)","position":\d+,"url":"https?://[^/"]+'
                r'(/[^"]+)"', page_html):
            titles[htmlmod.unescape(m.group(2))] = htmlmod.unescape(m.group(1))
        nav_paths = set()
        for s in self._discover():
            if s[1] == site:
                nav_paths = {p for p, _ in s[3]}
                break
        out, seen = [], set()
        for m in re.finditer(r'<a\b[^>]*href="(/[^"#]+)"[^>]*>(.*?)</a>',
                             page_html, re.S):
            href, inner = m.group(1), m.group(2)
            if href in seen or href in nav_paths or href == "/":
                continue
            img = re.search(r'<img[^>]+src="([^"]+)"', inner)
            if not img:
                continue
            pic = htmlmod.unescape(img.group(1))
            if any(x in pic for x in ("/flags/", ".svg", "logo", "icon-")):
                continue
            # 详情形态：/play/ /screen/ /v/ .html 或长 id 末段
            last = href.rstrip("/").rsplit("/", 1)[-1]
            if not ("/play/" in href or "/screen/" in href
                    or href.startswith("/v/") or href.endswith(".html")
                    or len(re.sub(r"[^A-Za-z0-9]", "", last)) >= 16):
                continue
            if any(x in href for x in ("/tag/", "/tags", "/genres",
                                       "/actresses", "/makers",
                                       "/category/", "/fenlei/", "/list/",
                                       "/lei/", "/playlists")):
                continue
            name = titles.get(href, "")
            if not name:
                for pat in (r'title="([^"]+)"', r'alt="([^"]*)"',
                            r"<strong[^>]*>(.*?)</strong>",
                            r"<h[234][^>]*>(.*?)</h[234]>"):
                    cand = re.search(pat, m.group(0)[:600] if pat.startswith("title") else inner, re.S)
                    if cand and _clean(cand.group(1)):
                        name = _clean(cand.group(1))
                        break
            if not name:
                name = _clean(inner)[:60]
            if not name:
                continue
            seen.add(href)
            text = _clean(inner)
            remark = ""
            upd = re.search(r"(更新至第\d+集|全\d+集|\d{1,2}:\d{2}(?::\d{2})?)", text)
            if upd:
                remark = upd.group(1)
            out.append({"vod_id": "%s|%s" % (site, href),
                        "vod_name": name,
                        "vod_pic": self._pic(pic, host),
                        "vod_remarks": remark})
        return out

    def _result(self, cards, pg):
        return {"list": cards, "page": pg,
                "pagecount": pg + 1 if cards else pg,
                "limit": max(len(cards), 1), "total": 999999}

    # ---------- 分类 ----------
    def homeContent(self, filter):
        sites = self._discover()
        classes, filters = [], {}
        for gname, name, sname, nav in sites:
            tid = "site:" + name
            classes.append({"type_id": tid, "type_name": "[%s]%s" % (
                GROUP_SHORT.get(gname, gname), sname)})
            values = [{"n": "首页", "v": "/"}]
            for path, label in nav:
                values.append({"n": label, "v": path})
            filters[tid] = [{"key": "sub", "name": "栏目", "value": values}]
        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        h, host = self._page("01", "/")
        return {"list": self._cards("01", h, host)[:30]}

    def categoryContent(self, tid, pg, filter, extend):
        pg = int(pg or 1)
        site = tid[5:] if tid.startswith("site:") else tid
        ext = extend if isinstance(extend, dict) else {}
        sub = ext.get("sub") or "/"
        if pg == 1:
            h, host = self._page(site, sub)
            cards = self._cards(site, h, host)
            self._pg1[(site, sub)] = {c["vod_id"] for c in cards}
            return self._result(cards, pg)
        pg1_ids = self._pg1.get((site, sub))
        if pg1_ids is None:
            h, host = self._page(site, sub)
            pg1_ids = {c["vod_id"] for c in self._cards(site, h, host)}
            self._pg1[(site, sub)] = pg1_ids
        # 分页形态各站不一：候选逐个试，卡片与首页不同才算数
        base = sub.rstrip("/")
        cands = ["%s/page/%d/" % (base, pg), "%s/page/%d" % (base, pg),
                 "%s?page=%d" % (sub, pg), "%s%spage=%d" % (
                     sub, "&" if "?" in sub else "?", pg),
                 "%s%sp=%d" % (sub, "&" if "?" in sub else "?", pg),
                 "/page/%d/" % pg]
        seen_cands = []
        for cand in cands:
            if cand in seen_cands:
                continue
            seen_cands.append(cand)
            h, host = self._page(site, cand)
            cards = self._cards(site, h, host)
            fresh = [c for c in cards if c["vod_id"] not in pg1_ids]
            if fresh and len(fresh) >= max(3, len(cards) // 3):
                return self._result(cards, pg)
        return self._result([], pg)

    def searchContent(self, key, quick, pg="1"):
        pg = int(pg or 1)
        if pg > 1:
            return self._result([], pg)
        from concurrent.futures import ThreadPoolExecutor

        def one(spec):
            site, action, param = spec
            path = "%s?%s=%s" % (action, param, urllib.parse.quote(key))
            try:
                h, host = self._page(site, path, timeout=7)
                cards = self._cards(site, h, host)
                sname = next((s[2] for s in self._discover()
                              if s[1] == site), site)
                for c in cards[:20]:
                    c["vod_remarks"] = (sname + " " + c["vod_remarks"]).strip()
                return cards[:20]
            except Exception:
                return []
        out, seen = [], set()
        try:
            with ThreadPoolExecutor(max_workers=9) as pool:
                for cards in pool.map(one, SEARCH_SITES, timeout=30):
                    for c in cards:
                        key_norm = re.sub(r"\W+", "", c["vod_name"].lower())
                        if key_norm in seen:
                            continue
                        seen.add(key_norm)
                        out.append(c)
        except Exception:
            pass
        return self._result(out[:60], pg)

    # ---------- 详情 ----------
    def detailContent(self, ids):
        vid = ids[0] if ids else ""
        site, _, path = vid.partition("|")
        if not path:
            return {"list": []}
        h, host = self._page(site, path)
        title = ""
        tm = re.search(r'property="og:title" content="([^"]+)"', h) or \
            re.search(r"<title>(.*?)</title>", h, re.S) or \
            re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
        if tm:
            title = _clean(tm.group(1)).split("｜")[0].split("—")[0].strip()
        pic_m = re.search(r'property="og:image" content="([^"]+)"', h) or \
            re.search(r'<img[^>]+src="(https://cache[^"]+)"', h)
        pic = self._pic(htmlmod.unescape(pic_m.group(1)), host) if pic_m else ""
        desc_m = re.search(r'name="description" content="([^"]+)"', h)
        content = _clean(desc_m.group(1)) if desc_m else ""
        eps = self._episodes(site, path, h)
        play = "#".join("%s$%s" % (label, eid) for label, eid in eps)
        return {"list": [{
            "vod_id": vid, "vod_name": title, "vod_pic": pic,
            "vod_remarks": "[%s] %s" % (VERSION, site),
            "vod_content": content,
            "vod_play_from": "代理$$$直连",
            "vod_play_url": play + "$$$" + play}]}

    def _episodes(self, site, path, h):
        # AI 短剧 episodes 数组
        jm = re.search(r'id="ai-playback-data">(.*?)</script>', h, re.S)
        if jm:
            try:
                eps = json.loads(jm.group(1)).get("episodes") or []
                if eps:
                    return [("第%d集" % (i + 1),
                             "%s|%s|ep=%d" % (site, path, i + 1))
                            for i in range(len(eps))]
            except Exception:
                pass
        # ?ep=N 选集
        ep_nums = sorted(set(int(x) for x in re.findall(r"\?ep=(\d+)", h)))
        if len(ep_nums) > 1:
            return [("第%d集" % e, "%s|%s|ep=%d" % (site, path, e))
                    for e in ep_nums]
        # 多个 playback endpoint（吃瓜文章多视频）
        endpoints = re.findall(
            r'data-playback(?:-endpoint)?="([^"]+)"', h)
        if len(endpoints) > 1:
            return [("视频%d" % (i + 1), "%s|%s|idx=%d" % (site, path, i))
                    for i in range(len(endpoints))]
        # 影视播放页 /<id>/N.html 选集
        base = re.sub(r"\.html$", "", path.rstrip("/"))
        play_links = sorted(set(re.findall(
            r'href="(' + re.escape(base) + r'/(\d+)\.html)"', h)),
            key=lambda x: int(x[1]))
        if play_links:
            return [("第%s集" % n, "%s|%s" % (site, p))
                    for p, n in play_links]
        return [("播放", "%s|%s" % (site, path))]

    # ---------- 播放 ----------
    def _stream(self, play_id):
        parts = play_id.split("|")
        if len(parts) < 2:
            return "", ""
        site, path = parts[0], parts[1]
        extra = parts[2] if len(parts) > 2 else ""
        h, host = self._page(site, path)
        text = htmlmod.unescape(h).replace("\\/", "/").replace("\\u0026", "&")
        # AI episodes 数组按集取
        if extra.startswith("ep="):
            jm = re.search(r'id="ai-playback-data">(.*?)</script>', text, re.S)
            if jm:
                try:
                    eps = json.loads(jm.group(1)).get("episodes") or []
                    idx = int(extra[3:]) - 1
                    if 0 <= idx < len(eps):
                        return eps[idx], host
                except Exception:
                    pass
        # playback endpoint
        endpoints = re.findall(
            r'data-playback(?:-endpoint)?="([^"]+)"', text)
        if endpoints:
            idx = int(extra[4:]) if extra.startswith("idx=") else 0
            if 0 <= idx < len(endpoints):
                try:
                    code, body, _ = self._get(
                        host + htmlmod.unescape(endpoints[idx]),
                        timeout=12, referer=host + path)
                    url = json.loads(body.decode("utf-8", "ignore")).get("url", "")
                    if url:
                        return url.replace("\\u0026", "&"), host
                except Exception:
                    pass
        # video-config url / playRef
        for m in re.finditer(r'id="[^"]*video-config">(\{.*?\})</script>',
                             text, re.S):
            try:
                cfg = json.loads(m.group(1))
            except Exception:
                continue
            if cfg.get("url"):
                return cfg["url"], host
            if cfg.get("playRef"):
                try:
                    code, body, _ = self._get(
                        host + "/api/play/source?ref=" +
                        urllib.parse.quote(cfg["playRef"]),
                        timeout=12, referer=host + path)
                    url = json.loads(body.decode("utf-8", "ignore")).get("url", "")
                    if url:
                        return url, host
                except Exception:
                    pass
        # data-play-url / data-play-ref 属性形态
        pu = re.search(r'data-play-url="([^"]+)"', text)
        if pu and pu.group(1):
            return htmlmod.unescape(pu.group(1)), host
        pr = re.search(r'data-play-ref="([^"]+)"', text)
        if pr and pr.group(1):
            try:
                code, body, _ = self._get(
                    host + "/api/play/source?ref=" +
                    urllib.parse.quote(htmlmod.unescape(pr.group(1))),
                    timeout=12, referer=host + path)
                url = json.loads(body.decode("utf-8", "ignore")).get("url", "")
                if url:
                    return url, host
            except Exception:
                pass
        # 直链 m3u8/mp4
        urls = re.findall(r'https?://[^\s"\'<>\\]+\.m3u8[^\s"\'<>\\]*', text)
        urls = [u for u in urls if "cache." not in u.split("/")[2]]
        if not urls:
            urls = re.findall(r'https?://[^\s"\'<>\\]+\.mp4[^\s"\'<>\\]*', text)
        if urls:
            return urls[0], host
        # 影视立即播放页
        base = re.sub(r"\.html$", "", path.rstrip("/"))
        pm = re.search(r'href="(' + re.escape(base) + r'/\d+\.html)"', text)
        if pm and pm.group(1) != path:
            return self._stream("%s|%s" % (site, pm.group(1)))
        return "", host

    def _proxy_url(self, target, referer=""):
        try:
            base = self.getProxyUrl()
        except Exception:
            base = ""
        if not base:
            return target
        sep = "&" if "?" in base else "?"
        url = base + sep + "url=" + urllib.parse.quote(target, safe="")
        if referer:
            url += "&ref=" + urllib.parse.quote(referer, safe="")
        return url

    def playerContent(self, flag, id, vipFlags):
        url, host = self._stream(id)
        header = {"User-Agent": UA, "Referer": host + "/"}
        if not url:
            return {"parse": 0, "url": "", "header": header,
                    "msg": "未取到播放地址（文章无视频或源站已下线）"}
        if flag != "直连":
            proxied = self._proxy_url(url, host + "/")
            if proxied != url:
                url = proxied
        return {"parse": 0, "url": url, "header": header}

    # ---------- localProxy ----------
    @staticmethod
    def _img_type(body):
        if body[:2] == b"\xff\xd8":
            return "image/jpeg"
        if body[:4] == b"RIFF" and body[8:12] == b"WEBP":
            return "image/webp"
        if body[:8] == b"\x89PNG\r\n\x1a\n":
            return "image/png"
        if body[:3] == b"GIF":
            return "image/gif"
        head = body[:256].lstrip()
        if head.startswith(b"<svg") or (head.startswith(b"<?xml")
                                         and b"<svg" in body[:1024]):
            return "image/svg+xml"
        return ""

    def _fetch_img(self, url):
        try:
            code, body, _ = self._get(url, timeout=8,
                                      referer=PORTAL + "/")
        except Exception:
            return None
        if code == 200 and self._img_type(body):
            return [200, self._img_type(body), body]
        return None

    def _proxy_img(self, target):
        target = urllib.parse.unquote(target or "")
        if not target.startswith("http"):
            return [404, "text/plain", "no img"]
        cached = self._img_cache.get(target)
        if cached:
            return cached
        cands = [target]
        orig = self._orig_pic(target)
        if orig and orig != target:
            cands.append(orig)
        from concurrent.futures import ThreadPoolExecutor, as_completed
        for _ in range(2):
            try:
                with ThreadPoolExecutor(max_workers=len(cands)) as pool:
                    futs = [pool.submit(self._fetch_img, u) for u in cands]
                    for fut in as_completed(futs, timeout=10):
                        res = fut.result()
                        if isinstance(res, list):
                            if len(self._img_cache) > 300:
                                self._img_cache.clear()
                            self._img_cache[target] = res
                            return res
            except Exception:
                pass
        return [502, "text/plain", "img upstream fail"]

    def _filter_dead_variants(self, text, target, referer):
        """master 子列表逐个探活，剔除死档（如 javeve 360p 403，
        播放器默认选最低档即全灭）。全死则原样返回。"""
        if "EXT-X-STREAM-INF" not in text:
            return text
        cached = self._variant_cache.get(target)
        if cached:
            return cached
        raw = text.splitlines()
        variants = []
        for i, line in enumerate(raw):
            st = line.strip()
            if st and not st.startswith("#") and ".m3u8" in st:
                variants.append((i, urllib.parse.urljoin(target, st)))
        if len(variants) < 2:
            return text

        def alive(item):
            i, u = item
            try:
                headers = {"User-Agent": UA}
                if referer:
                    headers["Referer"] = referer
                if self._session is not None:
                    r = self._session.get(u, headers=headers, timeout=8,
                                          verify=False)
                    body = r.content
                    return i, r.status_code == 200 and \
                        b"#EXTM3U" in body[:64] and len(body) > 200
                req = urllib.request.Request(u, headers=headers)
                with urllib.request.urlopen(req, timeout=8) as resp:
                    body = resp.read()
                    return i, resp.status == 200 and \
                        b"#EXTM3U" in body[:64] and len(body) > 200
            except Exception:
                return i, False
        from concurrent.futures import ThreadPoolExecutor
        try:
            with ThreadPoolExecutor(max_workers=len(variants)) as pool:
                results = dict(pool.map(alive, variants))
        except Exception:
            return text
        dead = {i for i, ok in results.items() if not ok}
        if not dead or len(dead) == len(variants):
            return text
        out = []
        for i, line in enumerate(raw):
            if i in dead:
                if out and "EXT-X-STREAM-INF" in out[-1]:
                    out.pop()
                continue
            out.append(line)
        result = "\n".join(out)
        if len(self._variant_cache) > 100:
            self._variant_cache.clear()
        self._variant_cache[target] = result
        return result

    def localProxy(self, param):
        if isinstance(param, str):
            try:
                param = json.loads(param)
            except Exception:
                param = dict(urllib.parse.parse_qsl(param))
        if not isinstance(param, dict):
            param = {}
        if param.get("type") == "img":
            return self._proxy_img(param.get("u", ""))
        target = urllib.parse.unquote(param.get("url", "") or "")
        if not target.startswith("http"):
            return [404, "text/plain", "no url"]
        referer = urllib.parse.unquote(param.get("ref", "") or "")
        # Range 转发（param.header 可能是 dict 或 JSON 字符串）
        range_hdr = ""
        hdr = param.get("header")
        if isinstance(hdr, str):
            try:
                hdr = json.loads(hdr)
            except Exception:
                hdr = {}
        if isinstance(hdr, dict):
            range_hdr = hdr.get("Range") or hdr.get("range") or ""
        body, code, ctype = None, 0, ""
        for _ in range(2):
            try:
                headers = {"User-Agent": UA}
                if referer:
                    headers["Referer"] = referer
                if range_hdr:
                    headers["Range"] = range_hdr
                if self._session is not None:
                    r = self._session.get(target, headers=headers,
                                          timeout=20, verify=False)
                    code, body = r.status_code, r.content
                    ctype = r.headers.get("Content-Type", "")
                else:
                    req = urllib.request.Request(target, headers=headers)
                    with urllib.request.urlopen(req, timeout=20) as resp:
                        code, body = resp.status, resp.read()
                        ctype = resp.headers.get("Content-Type", "")
                if code in (200, 206):
                    break
            except Exception:
                body, code = None, 0
        if body is None or code not in (200, 206):
            return [502, "text/plain", "upstream fail %s" % code]
        text = body.decode("utf-8", "ignore") if len(body) < 3000000 else ""
        if "#EXTM3U" in text[:64]:
            text = self._filter_dead_variants(text, target, referer)
            lines = []
            for line in text.splitlines():
                st = line.strip()
                if st and not st.startswith("#"):
                    abs_u = urllib.parse.urljoin(target, st)
                    line = self._proxy_url(abs_u, referer)
                elif 'URI="' in line:
                    line = re.sub(
                        r'URI="([^"]+)"',
                        lambda m: 'URI="%s"' % self._proxy_url(
                            urllib.parse.urljoin(target, m.group(1)),
                            referer), line)
                lines.append(line)
            return [200, "application/vnd.apple.mpegurl",
                    "\n".join(lines)]
        ext = target.split("?")[0].rsplit(".", 1)[-1].lower()
        ctype = {"ts": "video/mp2t", "m4s": "video/iso.segment",
                 "mp4": "video/mp4", "key": "application/octet-stream",
                 "aac": "audio/aac"}.get(ext, ctype or
                                         "application/octet-stream")
        return [code, ctype, body]
