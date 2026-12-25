# -*- coding: utf-8 -*-
"""
TVBox Python Spider - SM涩漫 (fygzcvhwqs1.com H5) · 全壳兼容版 v4

v4 (2026-10-15): v3 的大图回退走了壳 localProxy，但默影视壳代理半残，
大图依然无图。v4 加蜘蛛自建图片代理（127.0.0.1 随机端口，不依赖壳）：
datauri 超 100KB / HEAD 预检超 75KB 的图直接走自建代理 URL（复用
localProxy 的下载+解密），本 session 记大图不再重复下载。v3 的 binder
防崩上限与 v2 的 playerContent 加固保留。

基于 fygzcvhwqs_spider_fix.py，仅做兼容性加固（接口逻辑、API、解密均未动）：
  1. 基类 try/except 导入（无 base.spider 的壳也能跑；且不依赖基类任何工具方法）
  2. 补 getName / getDependence / destroy（OK影视/影视仓等壳需要）
  3. 所有列表接口（分类/搜索）的空/异常路径都返回完整分页形态
     {list,page,pagecount,limit,total}，且 pagecount>=1（TVBox type=3 否则无限翻页）
  4. playerContent parse:0 真直链门禁：先 Range 验货（m3u8 验 #EXTM3U），
     明确已死的才换/弃，连不上则不断言（以用户手机网络为准）
  5. detailContent 空 id 直接返回，不打无效请求
  6. datauri 封面磁盘缓存改用“脚本目录优先、tmp 兜底”的可写路径
  7. isVideoFormat 去掉 query/fragment 再判后缀

朋友源：只修复转交，不入库。

翻页预加载：返回第 N 页时，后台线程提前备好第 N+1 页（列表+封面），
壳滑到底请求下一页时直接命中缓存。预取只做 1 页，避免流量浪费。

站点: https://fygzcvhwqs1.com/h5/  (H5 前端, API: https://cof03.bahfn.cn/jbapi)
逆向方式: H5 JS 反混淆 (自定义 base64 字母表 + 运行期 shuffle 还原字符串表)

接口一览 (全部已从 JS 还原并实测):
  GET  /movie/fenglei/hjm.ojbk                      分类(21个, 免登录)
  GET  /movie/fenglei_aw/hjm.ojbk                   分类(5个, 免登录)
  GET  /movie/fengleidata/{catid}/hjm.ojbk          首页分类列表 (免登录)
  GET  /movie/fengleidataShow/{catid}/{pg}/15/zx/hjm.ojbk   分类分页列表 (免登录)
  POST /movie/searchv2/{pg}/{size}/time  body={"name": base64(关键词)}   搜索 (需 token)
  GET  /movie/data/v2/1/{videoid}/hjm.ojbk          详情 (免登录, 含 movieurl)

漫画接口 (2026-10-13 APK 逆向 + API 实测补全):
  GET  /manhua/fenglei/hjm.ojbk                     漫画分类(23个, 免登录)
  GET  /manhua/fengleidata/{catid}/hjm.ojbk         漫画列表(主题分组, 免登录)
  POST /manhua/searchv2/{pg}/{size}/time body={"name": base64(关键词)}  漫画搜索 (需 token)
  GET  /manhua/datav2/1/{manhuaid}/hjm.ojbk         漫画详情+章节 (免登录)
  ???  /manhua/datav2/2/hjm.ojbk                    章节图片 (存在但参数未明, 章节需付费, 待补)
  GET  /movie/data/v2/2/{videoid}/{movieUserId}/{type}      详情补充 (需 token)
  GET  /user/getuser                                用户信息 (需 token)

鉴权说明 (2026-10-12 实测修正): 之前误以为列表/详情要 token (302),
实为 URL 缺少 /hjm.ojbk 后缀所致。带后缀的分类/列表/详情/播放接口
无 token 直接返回 200 真实数据; 仅搜索与 v2/2 需要请求头 `token: <JWT>`。
H5 的自动注册接口 GET /user/autoUser/{pid}/{cid}/{client_id} 已下线(404),
如需搜索功能, token 需自行从 H5 抓包填入 Spider.TOKEN。

响应解密管线 (Tools 解密, 已实测):
  base64解码 -> 去掉 "==" -> 字符串反转 -> base64解码 -> JSON
"""

import base64
import json
import time
import urllib.request
import urllib.parse

try:
    from base.spider import Spider as BaseSpider
except Exception:
    BaseSpider = object


class Spider(BaseSpider):
    # 注：仅为接口兼容而继承，不依赖基类任何工具方法
    # （部分壳没有 base.spider，硬导入会直接崩源）
    # ====== 可配置项 ======
    API = 'https://cof03.bahfn.cn/jbapi'
    IMG_CDN = 'https://cdnr2.bahfn.cn'
    # 2026-10-12 实测修正: 只要 URL 带 /hjm.ojbk 后缀, 分类/列表/详情/播放
    # 全部无需 token 直接返回 200 真实数据 (之前 302 是因为 URL 少了后缀)。
    # 仅搜索接口 (/movie/searchv2) 真的需要 token。如需搜索, 在此填入
    # 从 H5 (fygzcvhwqs1.com) 抓到的 JWT, 会放在请求头 `token` 中。
    TOKEN = ''
    # 图片解密代理: 封面图是 XOR 加密存储的 (见 _decrypt_img),
    # vod_pic 指向 TVBox 本地代理, 由 localProxy() 实时解密返回。
    # 代理端口默认 9978 (TVBox 默认值), 如修改过可在 extend 里加 proxyPort=xxxx。
    PROXY_HOST = '127.0.0.1'
    PROXY_PORT = 9978
    # 封面模式: auto = 自动优选（默认）
    #   有 PIL → datauri 内嵌（320px/质量60，约15-20KB，轻量跟手）；
    #   无 PIL → 先 ping 壳 localProxy，通则走 proxy（Glide 原生加载、下采样，
    #            滑动最跟手），不通则回退 datauri（重但一定能出图）。
    #   datauri = 强制内嵌；proxy = 强制走 localProxy。
    # 可在 extend 里加 picMode=datauri 或 picMode=proxy 手动指定。
    PIC_MODE = 'auto'
    # =====================

    UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) '
          'AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 '
          'Mobile/15E148 Safari/604.1')
    PAGE_SIZE = 15

    def getName(self):
        return 'SM涩漫'

    def getDependence(self):
        return []

    def destroy(self):
        return {}

    def _page_shape(self, vods=None, pg=1, pagecount=1, total=0, limit=None):
        """全壳列表契约：任何路径都返回完整分页形态；
        无数据时 pagecount 仍为 1（TVBox type=3 否则无限翻页）。"""
        return {'list': vods or [], 'page': max(1, int(pg or 1)),
                'pagecount': max(1, int(pagecount or 1)),
                'limit': limit or self.PAGE_SIZE, 'total': int(total or 0)}

    def init(self, extend=''):
        # 允许通过 extend 覆盖配置: token=xxx / proxyPort=xxxx (分号或换行分隔)
        if extend:
            for part in str(extend).replace('\n', ';').split(';'):
                part = part.strip()
                if part.startswith('token='):
                    self.TOKEN = part[6:]
                elif part.startswith('proxyPort='):
                    try:
                        self.PROXY_PORT = int(part[10:])
                    except ValueError:
                        pass
                elif part.startswith('picMode='):
                    self.PIC_MODE = part[8:].strip()
                elif len(part) > 20 and '.' in part and '=' not in part:
                    self.TOKEN = part
        self._cat_meta = {}  # catid -> {isFirst, showCm}
        self._token_ts = 0
        self._page_cache = {}    # (tid, pg) -> (ts, 结果dict)，翻页预加载用
        self._isfirst_cache = {}  # tid -> (ts, 全量vods)，首页式分类翻页只切片
        self._pic_mode_cache = None  # auto 模式解析结果 memoize
        # 后台自动注册拿搜索 token（接口实测可用，之前误判404）
        try:
            import threading as _th
            _th.Thread(target=self._auto_token, daemon=True).start()
        except Exception:
            pass
        return {}

    def _auto_token(self):
        """自动注册拿 JWT（搜索用）。token 有效期长，拿一次即可。"""
        if self.TOKEN:
            return
        try:
            import random, string, urllib.request
            cid = ''.join(random.choices(string.ascii_lowercase + string.digits, k=16))
            url = self.API + '/user/autoUser/1/1/' + cid
            req = urllib.request.Request(url, headers={'User-Agent': self.UA,
                'Referer': 'https://fygzcvhwqs1.com/h5/'})
            with urllib.request.urlopen(req, timeout=15) as r:
                obj = json.loads(r.read().decode('utf-8', 'ignore'))
            if obj.get('code') == 200 and obj.get('data'):
                d = self.hjm_decrypt(obj['data'])
                tok = d.get('token') if isinstance(d, dict) else ''
                if tok:
                    self.TOKEN = tok
                    self._token_ts = __import__('time').time()
        except Exception:
            pass

    # ---------- 底层 ----------
    @staticmethod
    def hjm_decrypt(s):
        """H5 响应 data 字段解密: b64 -> strip '==' -> reverse -> b64 -> JSON"""
        b = base64.b64decode(s).decode('utf-8', 'ignore')
        b = b.replace('==', '')
        b = b[::-1]
        b += '=' * (-len(b) % 4)
        return json.loads(base64.b64decode(b).decode('utf-8', 'ignore'))

    def _req(self, method, path, data=None, need_token=True):
        url = self.API + path
        headers = {'User-Agent': self.UA, 'Referer': 'https://fygzcvhwqs1.com/h5/'}
        if need_token and self.TOKEN:
            headers['token'] = self.TOKEN
        body = None
        if data is not None:
            body = json.dumps(data).encode('utf-8')
            headers['Content-Type'] = 'application/json'
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                raw = r.read().decode('utf-8', 'ignore')
        except Exception as e:
            return {'code': -1, 'msg': 'network error: %s' % e, 'data': None}
        try:
            obj = json.loads(raw)
        except Exception:
            return {'code': -1, 'msg': 'bad json', 'data': None}
        if obj.get('code') == 200 and isinstance(obj.get('data'), str):
            try:
                obj['data'] = self.hjm_decrypt(obj['data'])
            except Exception as e:
                obj['code'] = -1
                obj['msg'] = 'decrypt fail: %s' % e
        return obj

    def _get(self, path, need_token=True):
        return self._req('GET', path, None, need_token)

    def _post(self, path, data, need_token=True):
        return self._req('POST', path, data, need_token)

    @staticmethod
    def _has_pil():
        try:
            import PIL.Image  # noqa
            return True
        except Exception:
            return False

    def _proxy_alive(self):
        """ping 一下壳的 localProxy（走真实本地 HTTP 回环），通才用 proxy 模式。
        超时 1.5s，结果 memoize，全程无感。"""
        try:
            url = 'http://%s:%d/proxy?do=ping' % (self.PROXY_HOST, self.PROXY_PORT)
            req = urllib.request.Request(url, headers={'User-Agent': self.UA})
            with urllib.request.urlopen(req, timeout=1.5) as r:
                return r.status == 200
        except Exception:
            return False

    def _pic_mode(self):
        """解析最终封面模式并缓存。extend 手动指定优先；
        auto 则按环境选最跟手的：有 PIL→轻量 datauri；无 PIL→proxy 可用就用。"""
        if self._pic_mode_cache:
            return self._pic_mode_cache
        m = (self.PIC_MODE or 'auto').strip().lower()
        if m in ('datauri', 'proxy'):
            self._pic_mode_cache = m
        elif self._has_pil():
            self._pic_mode_cache = 'datauri'
        else:
            self._pic_mode_cache = 'proxy' if self._proxy_alive() else 'datauri'
        return self._pic_mode_cache

    def _img(self, item):
        """封面图经 TVBox 本地代理解密 (localProxy), 否则显示为乱码/无图。
        H5 逻辑 (js/other/image-load.js): imgurlType {0:1, 1:0, 2:3} 映射为
        解密模式; 模式 3 (imgurlType=2, 影片封面) = 前100字节循环异或解密。"""
        url = item.get('imgurl') or item.get('cover') or ''
        if not url:
            return ''
        if not url.startswith('http'):
            url = self.IMG_CDN + '/' + url.lstrip('/')
        t = item.get('imgurlType')
        if t is None:
            t = item.get('imgurltype', 0)
        if self._pic_mode() == 'datauri':
            return self._img_datauri(url, t)
        q = urllib.parse.quote(url, safe='')
        return ('http://%s:%d/proxy?do=img&url=%s&t=%s'
                % (self.PROXY_HOST, self.PROXY_PORT, q, t))

    def _cache_dir(self):
        """封面磁盘缓存目录：脚本目录优先，tmp 兜底。
        部分壳 CWD 不可写，写前先做可写测试，结果 memoize。"""
        if getattr(self, '_cdir', None):
            return self._cdir
        import os as _os
        cands = []
        try:
            f = globals().get('__file__', '') or ''
            if f:
                cands.append(_os.path.dirname(_os.path.abspath(f)))
        except Exception:
            pass
        cands += ['/storage/emulated/0', '/tmp', '.']
        self._cdir = ''
        for d in cands:
            try:
                if d and _os.path.isdir(d):
                    t = _os.path.join(d, '.sm_w')
                    with open(t, 'w') as fh:
                        fh.write('1')
                    _os.remove(t)
                    self._cdir = d
                    break
            except Exception:
                continue
        return self._cdir

    def _img_datauri(self, url, t):
        """下载+解密+base64 内嵌，不依赖壳代理。
        有 PIL 则压到 320px/质量60（约12-20KB，滑动跟手），仍超 48KB
        则再压一档（240px/质量45）；无 PIL 用原图。
        结果落磁盘缓存，翻页/回看秒开。
        v4: datauri 硬上限 100KB（binder 防崩）；超限/预检大图走蜘蛛
        自建图片代理（不依赖壳代理），本 session 内记大图不再重复下载。"""
        try:
            import hashlib as _hl, os as _os, time as _tm
            ck = _hl.md5(url.encode()).hexdigest()
            cp = _os.path.join(self._cache_dir() or '.', '.sm_pic2_%s.cache' % ck)
            big = getattr(self, '_big_pics', None)
            if big is None:
                big = self._big_pics = set()
            if ck in big:
                # 本 session 已知大图：直接走自建代理，不重复下载
                return self._self_img_url(url, t) or ''
            if _os.path.exists(cp) and _tm.time() - _os.path.getmtime(cp) < 86400:
                # v3: 缓存里也可能是旧版写入的超大 datauri，同样限 100KB
                try:
                    cached = open(cp, 'r').read()
                except Exception:
                    cached = ''
                if cached and len(cached) <= 102400:
                    # v4: v3 写入的壳代理回退 URL（do=img），在壳代理半残
                    # （如默影视）时无图，转走蜘蛛自建代理
                    if 'do=img' in cached and '/proxy?' in cached:
                        big.add(ck)
                        return self._self_img_url(url, t) or ''
                    return cached
                # 超限：删掉旧缓存，走下面的回退
                try:
                    _os.remove(cp)
                except Exception:
                    pass
            hdrs = {'User-Agent': self.UA,
                    'Referer': 'https://fygzcvhwqs1.com/h5/'}
            # v4: HEAD 预检大小，大图直接走自建代理，省一次下载
            try:
                hreq = urllib.request.Request(url, headers=hdrs, method='HEAD')
                with urllib.request.urlopen(hreq, timeout=10) as hr:
                    cl = hr.headers.get('Content-Length')
                if cl and int(cl) > 75000:
                    big.add(ck)
                    return self._self_img_url(url, t) or ''
            except Exception:
                pass
            mode = {0: 1, 1: 0, 2: 3}.get(t, t)
            req = urllib.request.Request(url, headers=hdrs)
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read()
            if mode == 3:
                data = self._decrypt_img(data)
            data = self._shrink_img(data, 320, 60)
            if len(data) > 49152:
                # 还是太大（多为无 PIL 的原图或复杂画面），再压一档
                data2 = self._shrink_img(data, 240, 45)
                if len(data2) < len(data):
                    data = data2
            # v4: 解密后仍超 75KB（datauri 必超 100KB）→ 记大图走自建代理
            if len(data) > 75000:
                big.add(ck)
                return self._self_img_url(url, t) or ''
            import base64 as _b64
            uri = 'data:%s;base64,%s' % (
                self._img_mime(data), _b64.b64encode(data).decode())
            # v3 修复默影视点播崩溃：datauri 超过 100KB 会撑爆 binder（打开详情页
            # 传 Vod 经 Intent，Android binder 上限约 1MB），FongMi 系壳直接
            # RuntimeException: Failure from system。双保险。
            if len(uri) > 102400:
                big.add(ck)
                return self._self_img_url(url, t) or ''
            try:
                open(cp, 'w').write(uri)
            except Exception:
                pass
            return uri
        except Exception:
            return ''

    @staticmethod
    def _shrink_img(data, max_w=320, quality=60):
        """有 PIL 就按 max_w/quality 压缩，没有就原样返回。"""
        try:
            from PIL import Image as _PI
            import io as _io
            im = _PI.open(_io.BytesIO(data))
            if im.width > max_w:
                h = int(im.height * max_w / im.width)
                im = im.resize((max_w, h), _PI.LANCZOS)
            if im.mode in ('RGBA', 'P'):
                im = im.convert('RGB')
            buf = _io.BytesIO()
            im.save(buf, 'JPEG', quality=quality)
            return buf.getvalue()
        except Exception:
            return data

    @staticmethod
    def _decrypt_img(data):
        """还原 js/other/image-load.js 中 _0x920d9a (模式3) 的解密。
        纯 Python, 无第三方依赖 (TVBox 安卓端可用)。"""
        data = bytearray(data)
        if not data:
            return bytes(data)
        HEAD = bytes([0x88, 0xa8, 0x30, 0xcb, 0x10, 0x76])
        XORKEY = b'2019ysapp7527'
        MAGICS = (bytes([0xff, 0xd8, 0xff]),
                  bytes([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
                  bytes([0x47, 0x49, 0x46]))
        if any(HEAD[i] == data[i] for i in range(min(6, len(data)))):
            for i, b in enumerate(data):
                data[i] = 0x00 if (i < 6 and b == HEAD[i]) else (b ^ 0xa3)
        elif not any(data[:len(m)] == m for m in MAGICS):
            n = min(100, len(data))
            kl = len(XORKEY)
            for i in range(0, n, kl):
                for j in range(kl):
                    if i + j < n:
                        data[i + j] ^= XORKEY[j]
        return bytes(data)

    @staticmethod
    def _img_mime(data):
        if data[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if data[:8] == b'\x89PNG\r\n\x1a\n':
            return 'image/png'
        if data[:3] == b'GIF':
            return 'image/gif'
        if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return 'image/webp'
        return 'image/jpeg'

    def _vod(self, item):
        url = item.get('imgurl') or item.get('cover') or ''
        if url and not url.startswith('http'):
            url = self.IMG_CDN + '/' + url.lstrip('/')
        t = item.get('imgurlType')
        if t is None:
            t = item.get('imgurltype', 0)
        v = {
            'vod_id': str(item.get('id', '')),
            'vod_name': item.get('title') or item.get('name') or '',
            'vod_pic': '',
            'vod_remarks': str(item.get('type') or ''),
        }
        if self._pic_mode() == 'datauri' and url:
            v['_raw_img'] = (url, t)  # 批量并发时填充 vod_pic
        else:
            v['vod_pic'] = self._img(item)
        return v

    def localProxy(self, params):
        """TVBox 本地代理: 解密图片后返回真实图片字节。
        返回 [code, mime, bytes] 标准三元组。
        do=ping：给 auto 模式自检壳代理是否通畅用，不经过图片逻辑。
        v4: 也被蜘蛛自建图片代理复用（不依赖壳代理是否存活）。"""
        if params.get('do') == 'ping':
            return [200, 'text/plain', b'ok']
        if params.get('do') == 'img':
            # 各壳对 query 的 unquote 行为不一，这里统一解一次；
            # 已解过的 URL 无 % 可解，是安全的 no-op
            url = urllib.parse.unquote(params.get('url', '') or '')
            try:
                t = int(params.get('t', 0) or 0)
            except (ValueError, TypeError):
                t = 0
            mode = {0: 1, 1: 0, 2: 3}.get(t, t)
            try:
                req = urllib.request.Request(
                    url, headers={'User-Agent': self.UA,
                                  'Referer': 'https://fygzcvhwqs1.com/h5/'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    data = r.read()
            except Exception:
                return [404, 'text/plain', b'']
            if mode == 3:
                data = self._decrypt_img(data)
            return [200, self._img_mime(data), bytes(data)]
        return None

    # ============ v4: 蜘蛛自建图片代理（不依赖壳 localProxy） ============
    # 背景：默影视壳代理半残（ping 不通），手机又无 PIL，datauri 大图
    # 会撑爆 binder 崩壳。自建 localhost HTTP 服务供图，任何壳都可用。
    _img_port = 0
    _img_started = False

    def _self_img_url(self, url, t):
        """蜘蛛自建图片代理 URL；服务起不来则返回 ''（无图但不崩）。"""
        try:
            self._start_img_server()
            if not getattr(self, '_img_port', 0):
                return ''
            import base64 as _b64, urllib.parse as _up
            tok = _up.quote(_b64.b64encode(str(url).encode('utf-8')).decode())
            return 'http://127.0.0.1:%d/pic?u=%s&t=%s' % (self._img_port, tok, t)
        except Exception:
            return ''

    def _start_img_server(self):
        if getattr(self, '_img_started', False):
            return
        self._img_started = True
        try:
            import socket, threading
            import http.server as _hs
            import socketserver as _ss
            sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sk.bind(('127.0.0.1', 0))
            self._img_port = sk.getsockname()[1]
            sk.close()
            spider = self

            class _H(_hs.BaseHTTPRequestHandler):
                def _send(self, code, ctype, body):
                    try:
                        self.send_response(code)
                        self.send_header('Content-Type', ctype)
                        self.send_header('Content-Length', str(len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                    except Exception:
                        pass

                def do_GET(self):
                    try:
                        import urllib.parse as _up, base64 as _b64
                        path, _, qs = self.path.partition('?')
                        if path.strip('/').split('/')[0] != 'pic':
                            self._send(404, 'text/plain', b'')
                            return
                        q = _up.parse_qs(qs)
                        u64 = q.get('u', [''])[0]
                        t = q.get('t', ['0'])[0]
                        if not u64:
                            self._send(404, 'text/plain', b'')
                            return
                        real = _b64.b64decode(u64.encode()).decode('utf-8')
                        # 复用 localProxy 的下载+解密逻辑
                        res = spider.localProxy({'do': 'img', 'url': real, 't': t})
                        if not res or res[0] != 200 or not res[2]:
                            self._send(404, 'text/plain', b'')
                        else:
                            self._send(200, res[1], res[2])
                    except Exception:
                        try:
                            self._send(404, 'text/plain', b'')
                        except Exception:
                            pass

                def log_message(self, *a):
                    pass

            srv = _ss.ThreadingTCPServer(('127.0.0.1', self._img_port), _H)
            srv.daemon_threads = True
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        except Exception:
            self._img_port = 0

    def _need_token(self):
        d = self._page_shape()
        d['msg'] = '搜索需要 token：等后台自动注册，或在 Spider.TOKEN 填入从 H5 抓到的 JWT'
        return d

    # 纯漫画分类（服务端无视频，只有 cmList）：视频源里剔除，留着也是空
    # 142乱伦 143黑料热点 144福利姬 145猎奇 146国产传媒 147P站 148彩虹
    COMIC_ONLY_CATS = {'142', '143', '144', '145', '146', '147', '148'}

    # ---------- 漫画 (manhua) 接口 (2026-10-13 逆向补全) ----------
    # 分类 id 前缀 "mh" 以区分视频分类；漫画 id 前缀 "mh"；章节 id 格式 "mhzj_<zjid>_<cid>"
    MH_FENGLEI = '/manhua/fenglei/hjm.ojbk'
    MH_PAGE_SIZE = 30
    _mh_cats_cache = None
    _mh_cats_ts = 0

    def _mh_cats(self):
        """漫画分类列表 (免登录)，缓存 30 分钟。"""
        import time as _t
        now = _t.time()
        if self._mh_cats_cache and now - self._mh_cats_ts < 1800:
            return self._mh_cats_cache
        r = self._get(self.MH_FENGLEI, need_token=False)
        cats = []
        if r.get('code') == 200 and isinstance(r.get('data'), list):
            for c in r['data']:
                cats.append({'id': str(c.get('id')),
                             'name': c.get('name', '')})
        self._mh_cats_cache = cats
        self._mh_cats_ts = now
        return cats

    def _mh_vod(self, item):
        """漫画条目 -> TVBox vod。"""
        url = item.get('imgurl') or ''
        t = item.get('imgurltype', 3)
        v = {
            'vod_id': 'mh' + str(item.get('id', '')),
            'vod_name': '[漫] ' + (item.get('title') or item.get('name') or ''),
            'vod_pic': '',
            'vod_remarks': '共%s话' % (item.get('zhangjieNum') or '?'),
        }
        if self._pic_mode() == 'datauri' and url:
            v['_raw_img'] = (url, t)
        else:
            v['vod_pic'] = self._img({'imgurl': url, 'imgurltype': t})
        return v

    def _mh_list_all(self, tid):
        """漫画分类列表：/manhua/fengleidata/{tid} 返回主题分组，拍平。"""
        r = self._get('/manhua/fengleidata/%s/hjm.ojbk' % tid,
                      need_token=False)
        if r.get('code') != 200 or not isinstance(r.get('data'), list):
            return None
        vods = []
        for theme in r['data']:
            for it in theme.get('list') or []:
                if it.get('id'):
                    vods.append(self._mh_vod(it))
        return vods

    def _mh_detail(self, cid):
        """漫画详情：/manhua/datav2/1/{cid}，含章节列表。"""
        r = self._get('/manhua/datav2/1/%s/hjm.ojbk' % cid, need_token=False)
        if r.get('code') != 200:
            return None
        d = r.get('data') or {}
        mh = d.get('manhua') or {}
        zjs = d.get('zhangjie') or []
        # 章节列在 vod_content；阅读页接口待补（datav2/2 参数未明且章节付费）
        zline = ' / '.join('%s%s' % (z.get('name', ''),
                                     '(￥%s)' % z.get('price') if z.get('price') else '')
                            for z in zjs[:50])
        marks = mh.get('marks') or ''
        content = (mh.get('miaoshu') or '').strip()
        if marks:
            content = ('标签: %s\n' % marks) + content
        if zline:
            content += '\n\n章节(%d): %s' % (len(zjs), zline)
        vod = {
            'vod_id': 'mh' + str(mh.get('id') or cid),
            'vod_name': '[漫] ' + (mh.get('title') or ''),
            'vod_pic': self._img({'imgurl': mh.get('imgurl') or '',
                                  'imgurltype': mh.get('imgurltype', 3)}),
            'vod_content': content.strip(),
            'vod_remarks': '共%s话 | 阅读%s次' % (mh.get('zhangjieNum') or len(zjs),
                                                 mh.get('looknumV') or mh.get('looknum') or 0),
            'vod_play_from': '',
            'vod_play_url': '',
        }
        return {'list': [vod]}

    def _mh_search(self, key, pg):
        """漫画搜索 (需 token)。"""
        import base64 as _b64
        name_b64 = _b64.b64encode(key.encode('utf-8')).decode()
        r = self._post('/manhua/searchv2/%d/%d/time' % (pg, self.MH_PAGE_SIZE),
                       {'name': name_b64})
        if r.get('code') != 200:
            return None
        data = r.get('data') or {}
        items = data.get('records') or []
        total = data.get('total') or len(items)
        vods = [self._mh_vod(x) for x in items if x.get('id')]
        pagecount = max(1, (int(total) + self.MH_PAGE_SIZE - 1) // self.MH_PAGE_SIZE) if total else 1
        self._warm_pics(vods)
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': self.MH_PAGE_SIZE, 'total': int(total or 0)}

    # ---------- TVBox 标准接口 ----------
    def homeContent(self, filter):
        classes = []
        # 两个分类接口都不需要 token
        for path in ['/movie/fenglei/hjm.ojbk', '/movie/fenglei_aw/hjm.ojbk']:
            r = self._get(path, need_token=False)
            if r.get('code') == 200 and isinstance(r.get('data'), list):
                for c in r['data']:
                    cid = str(c.get('id'))
                    if cid in self.COMIC_ONLY_CATS:
                        continue
                    self._cat_meta[cid] = {
                        'isFirst': c.get('isFirst', 0),
                        'showCm': c.get('showCm', 0),
                    }
                    classes.append({'type_id': cid, 'type_name': c.get('name', '')})
        # 漫画分类 (逆向补全)：type_id 加 "mh" 前缀
        for c in self._mh_cats():
            classes.append({'type_id': 'mh' + c['id'],
                            'type_name': '[漫]' + c['name']})
        return {'class': classes, 'filters': {}}

    def homeVideoContent(self):
        return {'list': []}

    def _ensure_meta(self, tid):
        if tid not in self._cat_meta:
            self.homeContent(None)
        return self._cat_meta.get(tid, {})

    @staticmethod
    def _movie_of(item):
        """列表项可能是 {movie:{...}} 嵌套, 也可能是裸 movie"""
        if not isinstance(item, dict):
            return None
        m = item.get('movie') if isinstance(item.get('movie'), dict) else item
        return m if m.get('id') else None

    # ---------- 翻页预加载 ----------
    def _spawn(self, fn, *args):
        try:
            import threading as _th
            _th.Thread(target=fn, args=args, daemon=True).start()
        except Exception:
            pass

    def _page_cache_get(self, tid, pg, ttl=300):
        try:
            ts, res = self._page_cache.get((tid, pg), (0, None))
            if res and time.time() - ts < ttl:
                return res
            if res:
                self._page_cache.pop((tid, pg), None)
        except Exception:
            pass
        return None

    def _page_cache_put(self, tid, pg, res):
        try:
            self._page_cache[(tid, pg)] = (time.time(), res)
            if len(self._page_cache) > 16:
                old = sorted(self._page_cache.items(),
                             key=lambda kv: kv[1][0])[:6]
                for k, _ in old:
                    self._page_cache.pop(k, None)
        except Exception:
            pass

    def _isfirst_list(self, tid):
        """首页式分类全量列表缓存 10 分钟：翻页只切片，不再重复请求。"""
        try:
            ts, vods = self._isfirst_cache.get(tid, (0, None))
            if vods and time.time() - ts < 600:
                return vods
        except Exception:
            pass
        r = self._get('/movie/fengleidata/%s/hjm.ojbk' % tid, need_token=False)
        if r.get('code') != 200:
            return None
        data = r.get('data') or {}
        vods = []
        for sec in data.get('movieList') or []:
            for it in sec.get('list') or []:
                m = self._movie_of(it)
                if m:
                    v = self._vod(m)
                    v['vod_remarks'] = (sec.get('zhuti') or {}).get('name', '')
                    vods.append(v)
        self._isfirst_cache[tid] = (time.time(), vods)
        return vods

    def _normal_page(self, tid, pg):
        """普通分类取一页（含封面预热），返回结果 dict，失败返回 None。"""
        r = self._get('/movie/fengleidataShow/%s/%d/%d/zx/hjm.ojbk'
                      % (tid, pg, self.PAGE_SIZE), need_token=False)
        if r.get('code') != 200:
            return None
        data = r.get('data') or {}
        items = data.get('movieList') or []
        vods = []
        for it in items:
            m = self._movie_of(it)
            if m:
                vods.append(self._vod(m))
        # 注: cmList 是漫画条目，视频详情接口明确返回"没有该漫画数据"，
        # 漫画阅读器是独立接口（待逆向），此处不混入视频列表避免死链。
        page = data.get('moviePage') or {}
        total = page.get('total') or len(vods)
        pagecount = max(1, int(page.get('pages') or 1))
        self._warm_pics(vods)
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': self.PAGE_SIZE, 'total': int(total)}

    def _prefetch_next(self, tid, pg, pagecount, kind, extra=None):
        """后台预取第 pg+1 页：只做 1 页。kind='normal' 拉接口；
        kind='isfirst' 列表已在缓存，只需预热下一页封面。"""
        nxt = pg + 1
        if nxt > pagecount or self._page_cache_get(tid, nxt):
            return

        def _run():
            try:
                if kind == 'normal':
                    res = self._normal_page(tid, nxt)
                    if res and res.get('list'):
                        self._page_cache_put(tid, nxt, res)
                else:
                    vods_all, per = extra
                    sl = vods_all[(nxt - 1) * per:nxt * per]
                    if not sl:
                        return
                    self._warm_pics(sl)
                    self._page_cache_put(tid, nxt, {
                        'list': sl, 'page': nxt, 'pagecount': pagecount,
                        'limit': per, 'total': len(vods_all)})
            except Exception:
                pass
        self._spawn(_run)

    def categoryContent(self, tid, pg, filter, extend):
        tid = str(tid)
        pg = int(pg) if str(pg).isdigit() else 1
        if tid.startswith('mh'):
            # 漫画分类：一次拉全量主题分组，本地分页
            vods_all = self._mh_list_all(tid[2:])
            if vods_all is None:
                return self._page_shape(pg=pg)
            _per = self.MH_PAGE_SIZE
            _total = len(vods_all)
            _pgcount = max(1, (_total + _per - 1) // _per)
            _pg = max(1, min(pg, _pgcount))
            vods = vods_all[(_pg - 1) * _per:_pg * _per]
            self._warm_pics(vods)
            return {'list': vods, 'page': _pg, 'pagecount': _pgcount,
                    'limit': _per, 'total': _total}
        meta = self._ensure_meta(tid)
        # 预取命中：直接返回，零等待
        hit = self._page_cache_get(tid, pg)
        if hit:
            return hit
        if meta.get('isFirst') == 1 and meta.get('showCm') == 1:
            # 首页式分类: data.movieList = [{zhuti:{...}, list:[{movie:{...}}]}]
            # 全量一次拉取后缓存，翻页只切片（原来每翻一页都重拉几百条）
            vods_all = self._isfirst_list(tid)
            if vods_all is None:
                return self._page_shape(pg=pg)
            # 首页式一次吐几百条，手动分页（每页30），避免封面并发爆炸
            _per = 30
            _total = len(vods_all)
            _pgcount = max(1, (_total + _per - 1) // _per)
            _pg = max(1, min(pg, _pgcount))
            vods = vods_all[(_pg - 1) * _per:_pg * _per]
            self._warm_pics(vods)
            res = {'list': vods, 'page': _pg, 'pagecount': _pgcount,
                   'limit': _per, 'total': _total}
            self._page_cache_put(tid, _pg, res)
            self._prefetch_next(tid, _pg, _pgcount, 'isfirst',
                                (vods_all, _per))
            return res
        # 普通分类: data.movieList=[{movie:{...}}], data.moviePage={total,pages}
        # 部分分类返回 cmList（漫画条目，无 movie 嵌套）
        res = self._normal_page(tid, pg)
        if res is None:
            return self._page_shape(pg=pg)
        self._page_cache_put(tid, res['page'], res)
        self._prefetch_next(tid, res['page'], res['pagecount'], 'normal')
        return res

    def _warm_pics(self, vods):
        """datauri 模式：8 线程并发下载解密封面。"""
        if self._pic_mode() != 'datauri' or not vods:
            return
        jobs = [(v, v.pop('_raw_img', None)) for v in vods]
        jobs = [(v, ri) for v, ri in jobs if ri]
        if not jobs:
            return
        import threading as _th

        def _one(v, ri):
            url, t = ri
            v['vod_pic'] = self._img_datauri(url, t)

        ths = []
        for v, ri in jobs:
            th = _th.Thread(target=_one, args=(v, ri), daemon=True)
            th.start()
            ths.append(th)
            if len(ths) >= 8:
                ths[0].join(); ths = ths[1:]
        for th in ths:
            th.join(timeout=10)

    def _detail_data(self, vid):
        """详情: /movie/data/v2/1/{vid}/hjm.ojbk 已包含 movieurl, 免 token。
        v2/2 需要 token, 仅在有 token 时合并补充字段。
        v2 修复: API 形状异常（WAF/网络中间设备/接口变更导致 movie 非 dict）
        时直接返回 None，不让 AttributeError 逃出 playerContent 崩壳。"""
        try:
            r1 = self._get('/movie/data/v2/1/%s/hjm.ojbk' % vid, need_token=False)
            if r1.get('code') != 200:
                return None
            d1 = r1.get('data') or {}
            if not isinstance(d1, dict):
                return None
            movie = d1.get('movie') or {}
            if not isinstance(movie, dict):
                return None
            if self.TOKEN and movie:
                try:
                    muser = d1.get('movieUser') or {}
                    if not isinstance(muser, dict):
                        muser = {}
                    r2 = self._get('/movie/data/v2/2/%s/%s/%s'
                                   % (vid, muser.get('id', ''), movie.get('type', '')))
                    if r2.get('code') == 200:
                        extra = (r2.get('data') or {}).get('movie') or {}
                        if isinstance(extra, dict):
                            movie.update(extra)
                except Exception:
                    pass
            return movie
        except Exception:
            return None

    def detailContent(self, ids):
        vid = ids[0] if ids else ''
        if not vid:
            return {'list': []}
        if vid.startswith('mh'):
            return self._mh_detail(vid[2:])
        movie = self._detail_data(vid)
        if not movie:
            return {'list': []}
        vod = {
            'vod_id': str(movie.get('id') or vid),
            'vod_name': movie.get('title') or movie.get('name') or '',
            'vod_pic': self._img(movie),
            'vod_content': (movie.get('miaoshu') or movie.get('desc')
                            or movie.get('content') or '').strip(),
            'vod_remarks': '%s | 播放%s次' % (movie.get('duration') or '',
                                              movie.get('looknumV') or movie.get('looknum') or 0),
            'vod_play_from': '默认',
            # 播放地址在 playerContent 里用 videoid 重新拉取, 保证新鲜
            'vod_play_url': '正片$%s' % vid,
        }
        return {'list': [vod]}

    def searchContent(self, key, quick, pg='1'):
        if not self.TOKEN:
            # 等后台自动注册（最多3秒）
            import time as _t
            for _ in range(30):
                if self.TOKEN:
                    break
                _t.sleep(0.1)
        if not self.TOKEN:
            return self._need_token()
        pg = int(pg) if str(pg).isdigit() else 1
        name_b64 = base64.b64encode(key.encode('utf-8')).decode()
        r = self._post('/movie/searchv2/%d/%d/time' % (pg, self.PAGE_SIZE),
                       {'name': name_b64})
        if r.get('code') != 200:
            return self._need_token() if r.get('code') in (302, -1) else self._page_shape(pg=pg)
        data = r.get('data') or {}
        items = data.get('records') or data.get('list') or []
        total = data.get('total') or len(items)
        vods = []
        for x in items:
            m = self._movie_of(x)
            if m:
                vods.append(self._vod(m))
        pagecount = max(1, (int(total) + self.PAGE_SIZE - 1) // self.PAGE_SIZE) if total else 1
        self._warm_pics(vods)
        # 漫画搜索结果追加在视频之后 (逆向补全)
        mh_res = self._mh_search(key, pg)
        if mh_res and mh_res.get('list'):
            vods.extend(mh_res['list'])
            total = int(total or 0) + mh_res.get('total', 0)
        return {'list': vods, 'page': pg, 'pagecount': pagecount,
                'limit': self.PAGE_SIZE, 'total': int(total or 0)}

    def _verify_play_url(self, url):
        """parse:0 真直链门禁：Range 取前 16 字节验货。
        True=明确可播；False=明确已死（服务端 4xx/5xx 或 m3u8 头不对）；
        None=无法判断（超时/连不上 — 以用户手机网络为准，不断言）。"""
        try:
            u = (url or '').strip()
            if not u.startswith(('http://', 'https://')):
                return False
            req = urllib.request.Request(u, headers={
                'User-Agent': self.UA,
                'Referer': 'https://fygzcvhwqs1.com/h5/',
                'Range': 'bytes=0-15', 'Accept-Encoding': 'identity'})
            with urllib.request.urlopen(req, timeout=8) as r:
                if r.status not in (200, 206):
                    return False
                head = r.read(16)
            path = u.split('?')[0].split('#')[0].lower()
            if path.endswith('.m3u8') and not head.startswith(b'#EXTM3U'):
                return False
            return True
        except Exception as e:
            # HTTPError 带 .code（服务端明确拒绝）→ 死链；
            # 其它异常（超时/DNS/断网）→ 不断言，用户手机可能照样能播
            return False if getattr(e, 'code', 0) else None

    def playerContent(self, flag, id, vipFlags):
        """v2 修复默影视点播崩溃：
        1. 全函数 try/except —— 任何异常都不逃出（API 形状异常曾抛
           AttributeError 直接崩壳，已实证）。
        2. 永不返回裸 {'url': ''} —— 部分壳（默影视）拿到空 URL 直接崩溃；
           有 URL 时即使验货全挂也交给播放器，由播放器报具体错误；
           实在无 URL 才回 {'parse': 1, 'url': ''} 的失败形态。
        """
        header = {'User-Agent': self.UA,
                  'Referer': 'https://fygzcvhwqs1.com/h5/'}
        try:
            movie = self._detail_data(id)
            urls = []
            if isinstance(movie, dict):
                # movieurl = 完整版, movieurlSk = 试看版(仅1~2个分片约17秒)。
                # H5 未购买时播试看版; spider 直接取完整版 (服务端未做鉴权)。
                for k in ('movieurl', 'movieurlSk'):
                    try:
                        u = (movie.get(k) or '').strip()
                    except Exception:
                        u = ''
                    if u and u not in urls:
                        urls.append(u)
            # 验货只做优选：明确可播/无法判断的先给，明确已死的跳过
            for url in urls:
                try:
                    v = self._verify_play_url(url)
                except Exception:
                    v = None
                if v is False:
                    continue  # 明确已死，换下一个
                # True（验过可播）或 None（连不上，不断言）都交给播放器
                return {'parse': 0, 'url': url, 'header': dict(header)}
            # 验货全挂：也别回空 URL（崩壳），把第一个交给播放器报具体错
            if urls:
                return {'parse': 0, 'url': urls[0], 'header': dict(header)}
        except Exception:
            pass
        return {'parse': 1, 'url': ''}

    def isVideoFormat(self, url):
        u = (url or '').split('?')[0].split('#')[0].lower()
        return u.endswith('.m3u8') or u.endswith('.mp4')

    def manualVideoCheck(self):
        return None
