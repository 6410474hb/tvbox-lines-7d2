# coding=utf-8
"""
koreanpornmovie.com —— TVBox / 影视壳 py 爬虫

链路说明（已实测）：
  1. 列表  : /、/page/{pg}/、/category/korean/page/{pg}/、/?s=kw&page={pg}
  2. 详情  : 文章页 <meta itemprop="contentUrl" content="https://koreanporn.stream/xxx.mp4">
  3. 播放  : 直链 mp4，parse=0 交给播放器直接硬解，带 Referer 防盗链头

文件放置：放到壳子的 py 目录，配置里 "spider" 填该文件地址即可。
"""

import re
import sys
import html as html_lib

try:
    sys.path.append('base')
    from base.spider import Spider as BaseSpider
except Exception:  # 本地脱离壳子跑测试时的兜底
    class BaseSpider(object):
        pass


BASE = 'https://koreanpornmovie.com'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

HEADERS = {
    'User-Agent': UA,
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.9,zh-CN;q=0.8',
    'Referer': BASE + '/',
    'Connection': 'keep-alive',
}

# 分类 -> 列表地址模板（{pg} 为页码）
CATS = {
    'latest': '{base}/page/{pg}/',
    'korean': '{base}/category/korean/page/{pg}/',
    'erotic': '{base}/category/erotic/page/{pg}/',
}

CLASSES = [
    {'type_id': 'latest', 'type_name': '最新更新'},
    {'type_id': 'korean', 'type_name': '韩国情色'},
    {'type_id': 'erotic', 'type_name': '情色电影'},
]

FILTERS = {
    'latest': [{'key': 'sort', 'name': '排序', 'value': [
        {'n': '最新', 'v': 'new'},
        {'n': '时长最长', 'v': 'longest'},
    ]}],
    'korean': [], 'erotic': [],
}

RE_ARTICLE = re.compile(r'<article\b[^>]*>.*?</article>', re.S)
RE_PID = re.compile(r'data-post-id="(\d+)"')
RE_THUMB = re.compile(r'data-main-thumb="([^"]+)"')
RE_HREF = re.compile(r'<a\s+[^>]*href="(https?://[^"]+)"', re.I)
RE_TITLE = re.compile(r'<a\s+[^>]*title="([^"]*)"', re.I)
RE_TITLE2 = re.compile(r'<header[^>]*>\s*<span>(.*?)</span>', re.S)
RE_DUR = re.compile(r'class="duration"[^>]*>.*?fa-clock-o"></i>\s*([0-9:]+)', re.S)
RE_PAGE = re.compile(r'href="[^"]*?/page/(\d+)/', re.I)
RE_TOTAL = re.compile(r'Page \d+ of (\d+)', re.I)


class Spider(BaseSpider):

    def getName(self):
        return 'KoreanPornMovie'

    def init(self, extend=''):
        self.extend = extend or ''

    def isVideo(self):
        return True

    def manualVideoCheck(self):
        return False

    # ------------------ HTTP ------------------
    def _get(self, url):
        """优先用壳子自带的 fetch，其次 requests，最后 urllib。"""
        try:
            if hasattr(self, 'fetch'):
                r = self.fetch(url, headers=HEADERS, timeout=15)
                txt = getattr(r, 'text', None)
                if callable(txt):
                    txt = txt()
                if txt:
                    return txt
        except Exception:
            pass
        try:
            import requests
            r = requests.get(url, headers=HEADERS, timeout=15)
            if not r.encoding or r.encoding.lower() == 'iso-8859-1':
                r.encoding = 'utf-8'
            if r.text:
                return r.text
        except Exception:
            pass
        try:
            import urllib.request
            req = urllib.request.Request(url, headers=HEADERS)
            return urllib.request.urlopen(req, timeout=15).read().decode('utf-8', 'ignore')
        except Exception:
            return ''

    @staticmethod
    def _clean(s):
        if not s:
            return ''
        s = html_lib.unescape(s)
        s = re.sub(r'<[^>]+>', ' ', s)
        s = s.replace('\u200b', '').replace('\xa0', ' ')
        return re.sub(r'\s+', ' ', s).strip()

    # ------------------ 列表解析 ------------------
    def _parse_list(self, html_text):
        videos, seen = [], set()
        for block in RE_ARTICLE.findall(html_text or ''):
            if 'loop-video' not in block:
                continue
            pid = RE_PID.search(block)
            href = RE_HREF.search(block)
            if not pid or not href:
                continue
            if pid.group(1) in seen:
                continue
            seen.add(pid.group(1))

            title = ''
            m = RE_TITLE.search(block)
            if m:
                title = self._clean(m.group(1))
            if not title:
                m = RE_TITLE2.search(block)
                if m:
                    title = self._clean(m.group(1))
            if not title:
                continue

            thumb = RE_THUMB.search(block)
            dur = RE_DUR.search(block)
            videos.append({
                'vod_id': href.group(1),
                'vod_name': title,
                'vod_pic': thumb.group(1) if thumb else '',
                'vod_remarks': dur.group(1) if dur else '',
            })
        return videos

    def _page_count(self, html_text):
        nums = [int(x) for x in RE_PAGE.findall(html_text or '')]
        m = RE_TOTAL.search(html_text or '')
        if m:
            nums.append(int(m.group(1)))
        return max(nums) if nums else 1

    # ------------------ 标准接口 ------------------
    def homeContent(self, filter):
        result = {'class': CLASSES, 'filters': FILTERS, 'list': []}
        try:
            result['list'] = self._parse_list(self._get(BASE + '/'))
        except Exception:
            pass
        return result

    def homeVideoContent(self):
        return {'list': self._parse_list(self._get(BASE + '/'))}

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        tid = tid or 'latest'
        tpl = CATS.get(tid, CATS['latest'])
        url = tpl.format(base=BASE, pg=pg)
        if tid == 'latest' and (extend or {}).get('sort') == 'longest':
            url = (BASE + '/?filter=longest') if pg == 1 else (BASE + '/page/%d/?filter=longest' % pg)

        text = self._get(url)
        videos = self._parse_list(text)
        return {
            'page': pg,
            'pagecount': self._page_count(text),
            'limit': len(videos) or 20,
            'total': len(videos),
            'list': videos,
        }

    def searchContent(self, key, quick, pg='1'):
        try:
            pg = int(pg)
        except Exception:
            pg = 1
        url = '%s/?s=%s' % (BASE, key) if pg == 1 else '%s/page/%d/?s=%s' % (BASE, pg, key)
        text = self._get(url)
        videos = self._parse_list(text)
        return {
            'page': pg,
            'pagecount': self._page_count(text),
            'limit': len(videos) or 20,
            'total': len(videos),
            'list': videos,
        }

    def detailContent(self, ids):
        if not ids:
            return {'list': []}
        url = ids[0] if ids[0].startswith('http') else BASE + '/' + ids[0].lstrip('/')
        text = self._get(url)

        play = ''
        for pat in (r'itemprop="contentUrl"\s+content="([^"]+)"',
                    r'<source[^>]+src="([^"]+\.mp4[^"]*)"',
                    r'(https?://[^"\'\s]+\.mp4)'):
            m = re.search(pat, text, re.I)
            if m:
                play = html_lib.unescape(m.group(1)).strip()
                break

        name = ''
        m = re.search(r'<h1 class="entry-title">(.*?)</h1>', text, re.S)
        if m:
            name = self._clean(m.group(1))
        if not name:
            m = re.search(r'<meta property="og:title" content="([^"]*)"', text)
            name = self._clean(m.group(1)) if m else '未知标题'

        pic = ''
        m = re.search(r'<meta property="og:image" content="([^"]+)"', text)
        if m:
            pic = html_lib.unescape(m.group(1))

        dur = ''
        m = re.search(r'itemprop="duration" content="P0DT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?"', text)
        if m:
            h, mi, se = (int(x) if x else 0 for x in m.groups())
            dur = ('%d:%02d:%02d' % (h, mi, se)) if h else ('%02d:%02d' % (mi, se))

        desc = ''
        m = re.search(r'<div class="desc\s*">(.*?)</div>', text, re.S)
        if m:
            desc = self._clean(m.group(1))

        actors = []
        m = re.search(r'<div id="video-actors">(.*?)</div>', text, re.S)
        if m:
            actors = [self._clean(x) for x in re.findall(r'<a[^>]*>(.*?)</a>', m.group(1), re.S)]

        year = ''
        m = re.search(r'\((\d{4})\)', name)
        if m:
            year = m.group(1)

        content = desc
        if actors:
            content = (content + '\n\n演员：' + ' / '.join(actors)).strip()

        vod = {
            'vod_id': url,
            'vod_name': name,
            'vod_pic': pic,
            'vod_year': year,
            'vod_remarks': dur,
            'vod_content': content or name,
            'vod_play_from': 'KoreanPorn',
            'vod_play_url': ('正片$' + play) if play else '',
        }
        return {'list': [vod]}

    def playerContent(self, flag, id, vipFlags):
        url = html_lib.unescape(id or '')
        return {
            'parse': 0,
            'playUrl': '',
            'url': url,
            'header': {
                'User-Agent': UA,
                'Referer': BASE + '/',
                'Origin': BASE,
            },
        }


# ---------------- 本地自测（壳子里不执行） ----------------
if __name__ == '__main__':
    s = Spider()
    s.init('')

    home = s.homeContent(False)
    print('分类:', [c['type_name'] for c in home['class']])
    print('首页数量:', len(home['list']))
    for v in home['list'][:3]:
        print('  ', v['vod_remarks'], v['vod_name'])

    cat = s.categoryContent('latest', 2, False, {'sort': 'longest'})
    print('分类页数量:', len(cat['list']), '总页:', cat['pagecount'])

    sr = s.searchContent('sister', False, '1')
    print('搜索数量:', len(sr['list']))

    if home['list']:
        d = s.detailContent([home['list'][0]['vod_id']])['list'][0]
        print('详情:', d['vod_name'])
        print('播放地址:', d['vod_play_url'])
        print('播放返回:', s.playerContent('', d['vod_play_url'].split('$', 1)[1], None))