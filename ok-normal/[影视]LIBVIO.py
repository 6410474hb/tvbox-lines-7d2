import base64
import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

try:
    from base.spider import Spider as _Base
except Exception:
    class _Base(object):
        pass


HOSTS = (
    'https://www.libvio.cam',
    'https://www.libvio.lat',
    'https://www.libvio.bid',
    'https://www.libvio.dev',
)
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36')
BRAND_ACTOR = '🦋 TG群: @tvshare23'
BRAND_DIRECTOR = '🦋 蝴蝶影视'
BRAND_NAME = '蝴蝶影视'
PLACEHOLDER = 'https://img.alicdn.com/tfs/TB1Z0mJmYP7gK4jSZFyXXb7apXa-200-300.png'

def _gmul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xff
        if hi:
            a ^= 0x1b
        b >>= 1
    return p

def _tables():
    sbox = [0] * 256
    p = q = 1
    while True:
        p = (p ^ (p << 1) ^ (0x1b if p & 0x80 else 0)) & 0xff
        q ^= q << 1
        q ^= q << 2
        q ^= q << 4
        q &= 0xff
        if q & 0x80:
            q ^= 0x09
        x = q ^ ((q << 1) | (q >> 7)) ^ ((q << 2) | (q >> 6)) ^ ((q << 3) | (q >> 5)) ^ ((q << 4) | (q >> 4))
        sbox[p] = (x ^ 0x63) & 0xff
        if p == 1:
            break
    sbox[0] = 0x63
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv

SBOX, INV_SBOX = _tables()
MUL = [[_gmul(a, b) for b in range(256)] for a in (9, 11, 13, 14)]

def _expand(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[i * 4:i * 4 + 4]) for i in range(nk)]
    rcon = 1
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [SBOX[b] for b in t]
            t[0] ^= rcon
            rcon = _gmul(rcon, 2)
        elif nk > 6 and i % nk == 4:
            t = [SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return [sum(w[r * 4:r * 4 + 4], []) for r in range(nr + 1)]

def _dec_block(block, rk):
    nr = len(rk) - 1
    s = [block[i] ^ rk[nr][i] for i in range(16)]
    for r in range(nr - 1, -1, -1):
        tmp = list(s)
        for c in range(4):
            for row in range(4):
                s[c * 4 + row] = tmp[((c - row) % 4) * 4 + row]
        for i in range(16):
            s[i] = INV_SBOX[s[i]] ^ rk[r][i]
        if r > 0:
            for c in range(4):
                a0, a1, a2, a3 = s[c * 4:c * 4 + 4]
                s[c * 4 + 0] = MUL[3][a0] ^ MUL[1][a1] ^ MUL[2][a2] ^ MUL[0][a3]
                s[c * 4 + 1] = MUL[0][a0] ^ MUL[3][a1] ^ MUL[1][a2] ^ MUL[2][a3]
                s[c * 4 + 2] = MUL[2][a0] ^ MUL[0][a1] ^ MUL[3][a2] ^ MUL[1][a3]
                s[c * 4 + 3] = MUL[1][a0] ^ MUL[2][a1] ^ MUL[0][a2] ^ MUL[3][a3]
    return s

def aes_cbc_decrypt(key, iv, data):
    rk = _expand(key)
    out = bytearray()
    prev = list(iv)
    for i in range(0, len(data), 16):
        blk = list(data[i:i + 16])
        dec = _dec_block(blk, rk)
        out.extend([dec[j] ^ prev[j] for j in range(16)])
        prev = blk
    return bytes(out)

def pkcs7_unpad(b):
    if not b:
        return b
    n = b[-1]
    return b[:-n] if 0 < n <= 16 and b[-n:] == bytes([n]) * n else b

SMART_API = 'https://hd.ticktockwow.com/smartplay-cache/api/webvideo_ty.php'
KEY_SEED = 'RY7e48naFXPsLJC'

CLASSES = [
    {'type_id': '1', 'type_name': '电影'},
    {'type_id': '2', 'type_name': '电视剧'},
    {'type_id': '3', 'type_name': '纪录片'},
    {'type_id': '4', 'type_name': '动漫'},
    {'type_id': '5', 'type_name': '综艺'},
    {'type_id': 'latest', 'type_name': '最近更新'},
]


FILTER_SRC = {
    '1': {'type': '动作=6 喜剧=7 爱情=8 科幻=9 恐怖=10 剧情=11 战争=12', 'class': '爱情 奇幻 喜剧 动作 科幻 武侠 冒险 惊悚 恐怖 犯罪 动画 剧情 悬疑 战争 家庭 运动 灾难 传记 历史 短片 西部 纪录片 歌舞 古装 音乐 剧情片 儿童 真人秀', 'area': '大陆 香港 台湾 日本 美国 英国 韩国 西班牙 泰国 法国 丹麦 智利 土耳其 德国 瑞典 印度 新西兰 爱尔兰 比利时 希腊 澳大利亚 芬兰 巴西 俄罗斯 加拿大 意大利 其它', 'year': '2026 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 2015 2014 2013 2012 2011', 'lang': '国语 粤语 日语 英语 韩语 夏威夷语 法语 德语 丹麦语 西班牙语 耳其语 印地语 芬兰语 四川乐山话 俄语 意大利语 汉语普通话 闽南语 其它', 'order': '时间=time 人气=hits 评分=score'},
    '2': {'type': '国产剧=13 港台剧=14 日韩剧=15 海外剧=16', 'class': '喜剧 科幻 悬疑 欧美 剧情 奇幻 古装 动作 犯罪 冒险 惊悚 恐怖 历史 爱情 音乐 家庭 国产 运动 动画 西部 战争 传记 灾难 纪录片 短片 海外 真人秀', 'area': '美国 韩国 英国 日本 大陆 台湾 德国 哥伦比亚 意大利 西班牙 丹麦 挪威 法国 香港 泰国 其它', 'year': '2026 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 2015 2014 2013 2012 2011', 'lang': '英语 韩语 日语 国语 德语 西班牙语 意大利语 那不勒 挪威语 其它', 'order': '时间=time 人气=hits 评分=score'},
    '3': {'class': '科幻 纪录片 欧美 犯罪 记录 喜剧 真人秀 音乐 歌舞 动画 历史 传记 悬疑 运动 短片 剧情 家庭 冒险 灾难', 'area': '大陆 英国 日本 韩国 美国 其它', 'year': '2026 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 2015 2014 2013 2012 2011 2010', 'lang': '国语 英语 粤语 闽南语 韩语 日语 其它', 'order': '时间=time 人气=hits 评分=score'},
    '4': {'type': '国产动漫=24 日韩动漫=25 港台动漫=26 欧美动漫=27', 'class': '动画 日韩动漫 喜剧 剧情 科幻 家庭 奇幻 冒险 欧美动漫 动作 悬疑 犯罪 爱情 惊悚 灾难 音乐 恐怖 战争 运动 歌舞 古装 历史 短片 国产动漫 战斗', 'area': '大陆 日本 美国 韩国 西班牙 其它', 'year': '2026 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 2015 2014 2013 2012 2011', 'lang': '日语 英语 国语 韩语 其它', 'order': '时间=time 人气=hits 评分=score'},
    '5': {'type': '大陆综艺=17 港台综艺=18 日韩综艺=20 欧美综艺=21', 'year': '2026 2025 2024 2023 2022 2021 2020 2019 2018 2017 2016 2015 2014 2013 2012 2011', 'order': '时间=time 人气=hits 评分=score'},
}

def _rows(tid):
    src = FILTER_SRC.get(str(tid)) or {}
    out = []
    for key, name in (('type', '类型'), ('class', '剧情'), ('area', '地区'),
                      ('year', '年份'), ('lang', '语言'), ('order', '排序')):
        raw = src.get(key)
        if not raw:
            continue
        vals = [{'n': '全部', 'v': ''}]
        for item in raw.split():
            n, _, v = item.partition('=')
            vals.append({'n': n, 'v': v if v or item.endswith('=') else n})
        out.append({'key': key, 'name': name, 'value': vals})
    return out

NETDISK = ('网盘', '下载', '夸克', '百度', 'UC', '迅雷')

RE_CARD = re.compile(
    r'<a[^>]*class="[^"]*stui-vodlist__thumb[^"]*"[^>]*href="(/detail/(\d+)\.html)"[^>]*title="([^"]*)"[^>]*>'
    r'|'
    r'<a[^>]*href="(/detail/(\d+)\.html)"[^>]*class="[^"]*stui-vodlist__thumb[^"]*"[^>]*title="([^"]*)"',
    re.S)
RE_PIC = re.compile(r'data-original="([^"]+)"')
RE_THUMB = re.compile(r'<a[^>]*class="[^"]*stui-content__thumb[^"]*"[^>]*data-original="([^"]+)"')
RE_REMARK = re.compile(r'<span class="pic-text[^"]*">\s*([^<]*?)\s*</span>', re.S)
RE_PAGECOUNT = re.compile(r'<a[^>]*>\s*\d+/(\d+)\s*</a>')
RE_TOTAL = re.compile(r'共检索到["“]?(\d+)["”]?条')
RE_SEC = re.compile(
    r'<div class="stui-vodlist__head">(.*?)</ul>', re.S)
RE_SEC_NAME = re.compile(r'<h3[^>]*>(.*?)</h3>', re.S)
RE_EP = re.compile(r'href="(/play/[^"]+)"[^>]*>\s*([^<]*?)\s*<', re.S)
RE_PLAYER = re.compile(r'player_aaaa\s*=\s*(\{.*?\})\s*</script>', re.S)
RE_META = re.compile(r'地区：\s*([^/<\s]+).*?年份：\s*(\d{4})', re.S)
RE_ACTOR = re.compile(r'主演：([^/<]*)', re.S)
RE_DIRECTOR = re.compile(r'导演：([^/<]*)', re.S)
RE_DESC = re.compile(r'<span class="detail-content"[^>]*>(.*?)</span>', re.S)


def _clean(s):
    s = re.sub(r'<[^>]+>', '', s or '')
    s = s.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&quot;', '"')
    s = s.replace('&#39;', "'").replace('&lt;', '<').replace('&gt;', '>')
    s = s.replace('\u3000', ' ')
    return re.sub(r'\s+', ' ', s).strip()


class Spider(_Base):

    def __init__(self):
        try:
            super(Spider, self).__init__()
        except Exception:
            pass
        self._hosts = list(HOSTS)
        self._host = self._hosts[0]
        self._last_err = ''
        self.brandActor = BRAND_ACTOR
        self.brandDirector = BRAND_DIRECTOR

    def getName(self):
        return BRAND_NAME

    def getDependence(self):
        return []

    def init(self, extend=''):
        self._last_err = ''
        try:
            if isinstance(extend, str) and extend.strip().startswith('{'):
                ext = json.loads(extend)
            elif isinstance(extend, dict):
                ext = extend
            else:
                ext = {}
        except Exception:
            ext = {}
        hosts = ext.get('host') or ext.get('hosts')
        if isinstance(hosts, str) and hosts:
            self._hosts = [h.strip().rstrip('/') for h in hosts.split(',') if h.strip()]
        elif isinstance(hosts, list) and hosts:
            self._hosts = [str(h).strip().rstrip('/') for h in hosts if str(h).strip()]
        self._host = self._hosts[0]
        self._parse_url = str(ext.get('parse_url') or '').strip()
        self._api_url = str(ext.get('smart_api') or SMART_API).strip()
        self._key_seed = str(ext.get('key_seed') or KEY_SEED).strip()
        self._cache = {}
        self._busy = {}
        self._why = ''

    def _http(self, url, data=None, headers=None, timeout=12):
        hh = {'User-Agent': UA, 'Accept-Encoding': 'identity',
              'Accept-Language': 'zh-CN,zh;q=0.9'}
        if headers:
            hh.update(headers)
        req = urllib.request.Request(url, data=data, headers=hh)
        import ssl
        ctx = ssl._create_unverified_context()
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                raw = r.read()
                code = r.getcode()
        except urllib.error.HTTPError as e:
            return e.code, b''
        except Exception as e:
            self._last_err = '%s: %s' % (type(e).__name__, e)
            return -1, b''
        for enc in ('utf-8', 'gbk'):
            try:
                return code, raw.decode(enc)
            except Exception:
                continue
        return code, raw.decode('utf-8', 'replace')

    def _get(self, path, data=None, timeout=12, referer=None):
        order = [self._host] + [h for h in self._hosts if h != self._host]
        for host in order:
            hd = {'Referer': referer or (host + '/')}
            code, txt = self._http(host + path, data, hd, timeout)
            if code == 200 and txt:
                self._host = host
                return code, txt
            self._last_err = 'HTTP %s @ %s' % (code, host)
        return 0, ''

    def _format_remarks(self, brand=BRAND_NAME, meta=''):
        clean = re.sub(r'[\r\n\t]+', ' ', str(meta or '')).strip()
        if clean:
            return '%s | %s' % (brand, clean)
        return brand

    def homeContent(self, filter):
        return {'class': [dict(c) for c in CLASSES],
                'filters': {c['type_id']: _rows(c['type_id']) for c in CLASSES if c['type_id'] != 'latest'}}

    def homeVideoContent(self):
        code, txt = self._get('/')
        return {'list': self._parse_list(txt)}

    def _show_path(self, tid, ext, page):
        ext = ext if isinstance(ext, dict) else {}
        area = str(ext.get('area') or '').strip()
        order = str(ext.get('order') or '').strip()
        cls = str(ext.get('class') or '').strip()
        lang = str(ext.get('lang') or '').strip()
        year = str(ext.get('year') or '').strip()
        pg = '' if page <= 1 else str(page)
        raw = '/show/' + '-'.join([tid, area, order, cls, lang, '', '', '', pg, '', '', year]) + '.html'
        return urllib.parse.quote(raw, safe='/-.')

    def _parse_list(self, txt):
        out = []
        if not txt:
            return out
        blocks = re.findall(r'<li[^>]*>(.*?)</li>', txt, re.S) or [txt]
        seen = set()
        for blk in blocks:
            m = re.search(r'href="(/detail/(\d+)\.html)"', blk)
            if not m:
                continue
            vid = m.group(2)
            if vid in seen:
                continue
            nm = re.search(r'title="([^"]*)"', blk)
            if not nm:
                nm = re.search(r'<h4[^>]*>\s*<a[^>]*>([^<]*)<', blk)
            name = _clean(nm.group(1)) if nm else ''
            if not name:
                continue
            pic = RE_PIC.search(blk)
            rk = RE_REMARK.search(blk)
            seen.add(vid)
            out.append({
                'vod_id': vid,
                'vod_name': name,
                'vod_pic': (pic.group(1).replace('&amp;', '&') if pic else '') or PLACEHOLDER,
                'vod_remarks': self._format_remarks(BRAND_NAME, _clean(rk.group(1)) if rk else ''),
            })
        return out

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid)
        ext = extend if isinstance(extend, dict) else {}
        try:
            page = max(1, int(pg or 1))
        except Exception:
            page = 1
        sub = str(ext.get('type') or '').strip()
        real = sub if sub.isdigit() else (tid if tid.isdigit() else '1')
        code, txt = self._get(self._show_path(real, ext, page))
        lst = self._parse_list(txt)
        if not lst:
            card = {
                'vod_id': 'diag',
                'vod_name': '⚠️ %s 第%s页为空' % (self._tid_name(tid), page),
                'vod_pic': PLACEHOLDER,
                'vod_remarks': self._format_remarks(BRAND_NAME, '点我重试'),
                'vod_content': '[诊断] %s' % (self._last_err or '无数据'),
                'vod_tag': 'folder',
            }
            return {'list': [card], 'page': page, 'pagecount': page, 'limit': 1, 'total': 1}
        pages = 0
        m = RE_PAGECOUNT.search(txt or '')
        if m:
            pages = int(m.group(1))
        total = 0
        mt = RE_TOTAL.search(txt or '')
        if mt:
            total = int(mt.group(1))
        if not pages:
            pages = page + 1 if len(lst) >= 12 else page
        return {'list': lst, 'page': page, 'pagecount': pages,
                'limit': len(lst), 'total': total or pages * 12}

    @staticmethod
    def _tid_name(tid):
        for c in CLASSES:
            if c['type_id'] == tid:
                return c['type_name']
        return tid

    def detailContent(self, ids):
        if not isinstance(ids, (list, tuple)):
            ids = [ids]
        lst = [self._detail(str(i)) for i in ids if str(i)]
        if lst:
            head = (lst[0].get('vod_play_url') or '').split('$$$')[0]
            paths = [it.split('$', 1)[-1] for it in head.split('#')[:2]]
            self._warm([p for p in paths if p.startswith('/play/')])
        return {'list': lst}

    def _detail(self, vid):
        out = {'vod_id': vid, 'vod_name': vid, 'vod_pic': PLACEHOLDER, 'vod_content': '',
               'vod_area': '', 'vod_year': '', 'vod_lang': '', 'vod_type': '',
               'vod_actor': self.brandActor, 'vod_director': self.brandDirector,
               'vod_remarks': ''}
        if not str(vid).isdigit():
            out['vod_play_from'] = BRAND_NAME
            out['vod_play_url'] = '暂无片源$diag'
            return out
        code, txt = self._get('/detail/%s.html' % vid)
        if not txt:
            out['vod_play_from'] = BRAND_NAME
            out['vod_play_url'] = '暂无片源$diag'
            out['vod_content'] = '[诊断] 详情页 %s' % (self._last_err or '空')
            return out
        t = re.search(r'<h1 class="title">([^<]*)</h1>', txt)
        if t and _clean(t.group(1)):
            out['vod_name'] = _clean(t.group(1))
        pic = RE_THUMB.search(txt) or RE_PIC.search(txt)
        if pic:
            out['vod_pic'] = pic.group(1).replace('&amp;', '&') or PLACEHOLDER
        m = re.search(r'类型：([^/<]*)', txt)
        if m:
            out['vod_type'] = _clean(m.group(1)).replace(',', ' / ')
        m = re.search(r'地区：([^/<]*)', txt)
        if m:
            out['vod_area'] = _clean(m.group(1))
        m = re.search(r'年份：\s*(\d{4})', txt)
        if m:
            out['vod_year'] = m.group(1)
        m = re.search(r'导演：([^/<]*)', txt)
        if m and _clean(m.group(1)):
            out['vod_director'] = _clean(m.group(1))
        intro = re.search(r'<span class="detail-content"[^>]*>(.*?)</span>', txt, re.S)
        if not intro:
            intro = re.search(r'<span class="detail-sketch">(.*?)</span>', txt, re.S)
        if intro:
            body = re.sub(r'<[^>]+>', '', intro.group(1))
            for a, b in (('&nbsp;', ' '), ('&amp;', '&'), ('&quot;', '"'),
                         ('&lt;', '<'), ('&gt;', '>'), ('&#39;', "'")):
                body = body.replace(a, b)
            out['vod_content'] = re.sub(r'[\s\u00a0]+', ' ', body).strip()
        lines = []
        lmap = {}
        for seg in RE_SEC.finditer(txt):
            block = seg.group(1)
            nm = RE_SEC_NAME.search(block)
            name = _clean(nm.group(1)) if nm else ''
            eps = RE_EP.findall(block)
            if not name or not eps:
                continue
            if name in lmap:
                continue
            items = []
            for href, title in eps:
                title = _clean(title) or '正片'
                mm = re.match(r'^第0*(\d{1,4})[集话期]', title)
                if mm:
                    title = mm.group(1)
                items.append('%s$%s' % (title, href))
            if items:
                lines.append(name)
                lmap[name] = items
        if lines:
            rank = {n: i for i, n in enumerate(lines)}
            lines.sort(key=lambda x: (1 if any(k in x for k in NETDISK) else 0, rank[x]))
            out['vod_play_from'] = '$$$'.join(lines)
            out['vod_play_url'] = '$$$'.join('#'.join(lmap[k]) for k in lines)
            first = next((k for k in lines if not any(x in k for x in NETDISK)), lines[0])
            out['vod_remarks'] = self._format_remarks(
                BRAND_NAME, '%d线·%d集' % (len(lines), len(lmap[first])))
        else:
            out['vod_play_from'] = BRAND_NAME
            out['vod_play_url'] = '暂无片源$diag'
            out['vod_content'] += '\n[诊断] 未解析到播放地址'
        return out

    def _warm(self, paths):
        now = time.time()
        todo = []
        for p in paths:
            if p in self._busy or p in todo:
                continue
            hit = self._cache.get(p)
            if hit and (now - hit[0]) < 1800:
                continue
            todo.append(p)
        for p in todo:
            def run(path=p):
                try:
                    self._resolve(path)
                except Exception:
                    pass
            try:
                th = threading.Thread(target=run)
                th.daemon = True
                th.start()
            except Exception:
                pass

    def _resolve(self, path):
        now = time.time()
        hit = self._cache.get(path)
        if hit and (now - hit[0]) < 1800:
            return hit[1], 'cache'
        ev = self._busy.get(path)
        if ev is not None:
            ev.wait(45)
            hit = self._cache.get(path)
            return (hit[1], 'warm') if hit else ('', 'warm-fail')
        ev = threading.Event()
        self._busy[path] = ev
        try:
            return self._resolve0(path)
        finally:
            self._busy.pop(path, None)
            ev.set()

    def _resolve0(self, path):
        now = time.time()
        self._why = ''
        code, html = self._get(path)
        if not html:
            self._why = 'play page %s' % (self._last_err or 'empty')
            return '', self._why
        m = RE_PLAYER.search(html)
        if not m:
            self._why = 'no player_aaaa'
            return '', self._why
        try:
            d = json.loads(m.group(1))
        except Exception:
            self._why = 'player json broken'
            return '', self._why
        enc = str(d.get('encrypt'))
        raw = d.get('url') or ''
        if enc in ('0', '1') and raw.startswith('http'):
            self._cache[path] = (now, raw)
            return raw, 'direct'
        if enc == '2' and raw:
            try:
                u2 = base64.b64decode(raw).decode('utf-8', 'replace')
                if u2.startswith('http'):
                    self._cache[path] = (now, u2)
                    return u2, 'b64'
            except Exception:
                pass
        if enc != '3' or not raw:
            self._why = 'encrypt=%s' % enc
            return '', self._why
        code2, art = self._get('/static/player/artplayer/?url=' + raw, referer=self._host + path)
        if not art:
            self._why = 'art page %s' % (self._last_err or 'empty')
            return '', self._why
        qm = re.search(r'qualities\s*=\s*(\[.*?\]);', art, re.S)
        if qm:
            try:
                arr = json.loads(qm.group(1))
                for it in arr:
                    uu = str(it.get('url') or '')
                    if uu.startswith('http'):
                        self._cache[path] = (now, uu)
                        return uu, 'plain'
            except Exception:
                pass
        pp = re.search(r'playPageUrl\s*=\s*"([^"]*)"', art)
        sd = re.search(r'secretKeySeed\s*=\s*"([^"]*)"', art)
        tsp = re.search(r'timestamp\s*=\s*"([^"]*)"', art)
        if not (pp and sd and tsp):
            self._why = 'art vars missing'
            return '', self._why
        t = int(time.time())
        body = json.dumps({'vkey': pp.group(1), 'code': sd.group(1), 't': t,
                           'signature': hashlib.md5(str(t).encode()).hexdigest()}).encode()
        rc, txt = self._http(self._api_url, body,
                             {'Content-Type': 'application/json', 'Origin': self._host,
                              'Referer': self._host + '/'}, timeout=30)
        if rc != 200 or not txt:
            self._why = 'smartplay %s %s' % (rc, self._last_err)
            return '', self._why
        try:
            resp = json.loads(txt)
        except Exception:
            self._why = 'smartplay json'
            return '', self._why
        if str(resp.get('code')) != '200' or not resp.get('url'):
            self._why = 'smartplay %s' % str(resp)[:60]
            return '', self._why
        try:
            kh = hashlib.md5((tsp.group(1) + self._key_seed).encode()).hexdigest()
            plain = pkcs7_unpad(aes_cbc_decrypt(kh[16:].encode(), kh[:16].encode(),
                                                base64.b64decode(resp['url'])))
            url = plain.decode('utf-8', 'replace').strip()
        except Exception as e:
            self._why = 'aes %s' % e
            return '', self._why
        if not url.startswith('http'):
            self._why = 'decrypt bad'
            return '', self._why
        self._cache[path] = (now, url)
        return url, 'smart'

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or '').strip()
        hdr = {'User-Agent': UA, 'Referer': self._host + '/'}
        if not pid or pid == 'diag':
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': hdr}
        if pid.startswith('http'):
            return {'parse': 0, 'playUrl': '', 'url': pid, 'header': hdr}
        path = pid if pid.startswith('/play/') else '/play/%s.html' % pid
        url, how = self._resolve(path)
        if url:
            return {'parse': 0, 'playUrl': '', 'url': url, 'header': hdr}
        page = self._host + path
        if self._parse_url:
            return {'parse': 0, 'playUrl': '', 'url': self._parse_url + urllib.parse.quote(page, safe=''), 'header': hdr}
        self._why = how
        return {'parse': 1, 'playUrl': '', 'url': page, 'header': hdr}

    def searchContent(self, key, quick=False, pg='1'):
        kw = str(key or '').strip()
        if not kw:
            return {'list': [], 'page': 1}
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        if page > 1:
            return {'list': [], 'page': page, 'pagecount': page, 'limit': 0, 'total': 0}
        found = self._scan_search(kw)
        if not found:
            return {'list': [{
                'vod_id': 'diag',
                'vod_name': '⚠️ 未搜到「%s」' % kw,
                'vod_pic': PLACEHOLDER,
                'vod_remarks': self._format_remarks(BRAND_NAME, '站点搜索接口已关闭'),
                'vod_content': '站点自带的搜索返回「请输入」占位页，'
                               '本源用最新 %d 条片库本地匹配。'
                               '可在配置里加 {"search_pages": 60} 扩大范围。' % self._search_pages,
                'vod_tag': 'folder',
            }], 'page': 1, 'pagecount': 1, 'limit': 1, 'total': 1}
        return {'list': found, 'page': 1, 'pagecount': 1,
                'limit': len(found), 'total': len(found)}

    def searchContent(self, key, quick=False, pg='1'):
        kw = str(key or '').strip()
        if not kw:
            return {'list': [], 'page': 1, 'pagecount': 1, 'limit': 0, 'total': 0}
        try:
            page = int(pg or 1)
        except Exception:
            page = 1
        path = '/search/-------------.html?mid=1&wd=%s&page=%d' % (urllib.parse.quote(kw), page)
        code, txt = self._get(path)
        lst = self._parse_list(txt)
        pages = 0
        m = RE_PAGECOUNT.search(txt or '')
        if m:
            pages = int(m.group(1))
        if not lst and page == 1:
            lst = [{
                'vod_id': 'diag',
                'vod_name': '⚠️ 未搜到「%s」' % kw,
                'vod_pic': PLACEHOLDER,
                'vod_remarks': self._format_remarks(BRAND_NAME, '换个关键词试试'),
                'vod_content': '[诊断] %s' % (self._last_err or '无结果'),
                'vod_tag': 'folder',
            }]
        return {'list': lst, 'page': page,
                'pagecount': pages or (page + 1 if len(lst) >= 20 else page),
                'limit': len(lst), 'total': (pages * 24) if pages else len(lst)}

    def isVideoFormat(self, url):
        try:
            return bool(re.search(r'(?i)\.(m3u8|mp4|flv|mkv|avi|ts|mov|mpd|m4a|wmv)', str(url)))
        except Exception:
            return False

    def isTextFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def action(self, action):
        return {'msg': 'ok'}

    def liveContent(self, url=''):
        return ''

    def destroy(self):
        pass


if __name__ == '__main__':
    import ssl
    import sys
    import urllib.request

    def _hr(t):
        print('\n' + '=' * 58 + '\n' + t + '\n' + '=' * 58)

    s = Spider()
    s.init('')

    _hr('homeContent')
    cls = s.homeContent(False)['class']
    print('%d 个分类: %s' % (len(cls), ' / '.join('%s(%s)' % (c['type_name'], c['type_id']) for c in cls)))

    _hr('homeVideoContent')
    hv = s.homeVideoContent()['list']
    print('首页 %d 条  首条: %s | %s' % (len(hv), hv[0]['vod_name'] if hv else '-',
                                     hv[0]['vod_remarks'] if hv else '-'))

    _hr('categoryContent + 分页')
    for tid in ('1', '2', '4', '5'):
        t = time.time()
        r = s.categoryContent(tid, 1, False, {})
        l = r['list']
        print('%-3s %-4s %2d 条 %.2fs pagecount=%-3s total=%-5s 首条: %s'
              % (tid, s._tid_name(tid), len(l), time.time() - t, r['pagecount'], r['total'],
                 l[0]['vod_name'] if l else '-'))
    seen = []
    bad = 0
    for p in (1, 2, 3, 5, 20, 84):
        r = s.categoryContent('1', p, False, {})
        l = r['list']
        fid = l[0]['vod_id'] if l and l[0].get('vod_id') != 'diag' else '-'
        if fid in seen:
            bad += 1
        seen.append(fid)
        print('  第%-3s页 %2d 条 pagecount=%-4s 首条=%s' % (p, len(l), r['pagecount'], fid))
    print('  重复页 %d 个 -> %s' % (bad, 'OK' if bad == 0 else 'FAIL'))

    _hr('筛选项')
    f = s.homeContent(False)['filters']
    for tid in sorted(f):
        rows = f[tid]
        print('  %-3s %-4s %d 组: %s' % (tid, s._tid_name(tid), len(rows),
              ' / '.join('%s(%d)' % (x['name'], len(x['value'])) for x in rows)))

    _hr('筛选组合')
    cases = [
        ('电影-日本', '1', 1, {'area': '日本'}),
        ('电影-2026', '1', 1, {'year': '2026'}),
        ('电影-日本2026', '1', 1, {'area': '日本', 'year': '2026'}),
        ('电影-日本2026-p2', '1', 2, {'area': '日本', 'year': '2026'}),
        ('电影-动作子类', '1', 1, {'type': '6'}),
        ('电影-动作子类2026', '1', 1, {'type': '6', 'year': '2026'}),
        ('电影-国语', '1', 1, {'lang': '国语'}),
        ('电影-人气排序', '1', 1, {'order': 'hits'}),
        ('剧集-韩国', '2', 1, {'area': '韩国'}),
        ('剧集-国产剧', '2', 1, {'type': '13'}),
        ('动漫-日本', '4', 1, {'area': '日本'}),
    ]
    for label, tid, pg, ext in cases:
        r = s.categoryContent(tid, pg, False, ext)
        l = r['list']
        ok = bool(l) and l[0].get('vod_id') != 'diag'
        print('  %-18s %2d 条 pagecount=%-3s total=%-5s %s %s'
              % (label, len(l), r['pagecount'], r['total'],
                 'OK ' if ok else 'FAIL', l[0]['vod_name'] if ok else ''))

    _hr('detailContent')
    a = s.categoryContent('1', 1, False, {})['list']
    ids = [x['vod_id'] for x in a[:2]]
    ds = s.detailContent(ids)['list']
    print('批量 %d 条  保序=%s' % (len(ds), [d['vod_id'] for d in ds] == ids))
    for d in ds:
        print('\n【%s】%s  %s %s' % (d['vod_id'], d['vod_name'], d.get('vod_area'), d.get('vod_year')))
        print('  演员: %s  导演: %s' % (d['vod_actor'], d['vod_director']))
        print('  备注: %s' % d['vod_remarks'])
        print('  封面: %s' % d['vod_pic'][:80])
        print('  简介: %s' % d['vod_content'].replace('\n', ' / ')[:80])
        if d.get('vod_play_from'):
            print('  线路: %s' % ' '.join(
                '%s(%d)' % (f, len(u.split('#')))
                for f, u in zip(d['vod_play_from'].split('$$$'), d['vod_play_url'].split('$$$'))))

    _hr('playerContent')
    d = ds[0]
    if d.get('vod_play_url'):
        for f, u in zip(d['vod_play_from'].split('$$$'), d['vod_play_url'].split('$$$')):
            if any(x in f for x in NETDISK):
                continue
            eps = u.split('#')
            for idx in (0, min(1, len(eps) - 1)):
                ep = eps[idx].split('$', 1)[-1]
                t = time.time()
                pc = s.playerContent(f, ep, [])
                print('%-10s 第%d集 parse=%s %.2fs %s' % (f, idx + 1, pc['parse'],
                      time.time() - t, (pc.get('url') or '(空)')[:96]))
                if pc.get('parse') == 0 and pc.get('url', '').startswith('http') and 'libvio' not in pc['url']:
                    try:
                        rq = urllib.request.Request(pc['url'], headers={'User-Agent': UA, 'Range': 'bytes=0-1023'})
                        rs = urllib.request.urlopen(rq, timeout=20, context=ssl._create_unverified_context())
                        body = rs.read()
                        print('           校验 HTTP=%s type=%s ftyp=%s 体积=%s' % (
                            rs.getcode(), rs.headers.get('Content-Type'), body[4:8] == b'ftyp',
                            rs.headers.get('Content-Range')))
                    except Exception as e:
                        print('           校验失败 %s: %s' % (type(e).__name__, e))
            break

    _hr('searchContent')
    for kw in ('末路兼职', '黑袍'):
        t = time.time()
        r = s.searchContent(kw, False, '1')
        print('搜「%s」%d 条 %.2fs  首条: %s'
              % (kw, len(r['list']), time.time() - t, r['list'][0]['vod_name'] if r['list'] else '-'))
    print('\ndone')
