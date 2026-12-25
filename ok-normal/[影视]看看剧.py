# -*- coding: utf-8 -*-
# 看看剧 kkju - TVBox 爬虫
# 站点: https://www.kkju.app (看看剧, Vue SPA)
# 数据: 站内 JSON API /api/app, 实测协议 (2026-10-27):
#   GET  /categories                 分类 (电影2/电视剧1/AI漫剧3/短剧4/动漫5/综艺6/体育赛事8/VIP专享7)
#   GET  /categories/{id}            该分类筛选 (filters: class/year/area/lang)
#   GET  /categories/{id}/videos     分类列表, 参数 page/page_size/class/year/area/lang, 返回 {list,total}
#   GET  /videos/search              搜索, 参数 keyword/page/page_size, 返回 {list,total}
#   GET  /videos/{id}                详情, playGroups[].playUrls[] 自带原始地址 (多为 m3u8 直链,
#                                    NBY 组为加密串 + parseApi)
#   POST /play/token                 {videoId,episode(0基),groupCode} -> data.playUrl 真实直链
#                                    (直链组秒回; NBY 组由服务端解析, 首次可能数十秒)
# 签名 (前端 request 层逆向, 实测通过):
#   deviceId = "web-"+uuid (实例内固定)
#   signKey  = hex(HMAC_SHA256(key="cms_device_salt_v1_2024cms_app_sign_key_v1_2024_secure", msg=deviceId))
#   payload  = method \n path \n sortedQuery(k=v&.., 未编码原值) \n timestamp \n nonce \n "web" [\n bodyHash]
#   X-Signature = hex(HMAC_SHA256(key=signKey字符串, msg=payload))
#   非 GET 时 X-Body-Hash = hex(SHA256(JSON紧凑串)), 请求头带 X-Device-ID/X-Platform/X-Timestamp/X-Nonce/X-App-Version
# 播放: playerContent 先走 /play/token 取直链 parse=0; 失败则回退详情原始 http 直链;
#       再失败且有 parseApi 时调 parseApi+原始串取其 url 字段。
# v2 (2026-10-27 真机日志定位): WebHTV 的 base.fetch 默认 read timeout 只有 5 秒, 用户手机上
#       /categories 请求 5.1 秒超时 -> home 返空。修法: 所有请求显式传 timeout (GET 20s /
#       play-token POST 90s, 带 TypeError 兜底), GET 失败重试, 分类拉不到时用内置兜底表,
#       首页筛选逐分类拉取时首个失败即熔断, 不拖垮首页。
# v3 (2026-10-28 真机日志定位): 用户手机 DNS 解析不了 www.kkju.app (NameResolutionError,
#       三家公共 DNS 实查域名本身正常, A 记录 216.236.61.33)。加 IP 直连兜底通道: 常规通道
#       失败后经 DoH (223.5.5.5 / 1.1.1.1, 皆 IP 直达不需 DNS) 查 A 记录 (查不到用内置 IP),
#       用 stdlib socket+ssl 以域名作 SNI 直连该 IP 发请求; 一旦直连成功, 本次会话后续请求
#       优先走直连, 不再每次等系统 DNS 超时。
# v4 (2026-10-28 真机日志定位): v3 真机打开后 39 秒首页仍未返回——常规通道重试太久才轮到
#       直连。改传输模式探测: 首次请求常规只试 1 次 (10 秒), 失败立即切直连, 哪条通了就把
#       本次会话锁定在哪条 (mode=normal/pin), 后续请求不再重复探测; 超时预算整体收紧,
#       保证坏网络下首页也能在十几秒内出结果 (至少先出兜底分类)。
# v5 (2026-10-28 探针+日志定案): 用户网络对 www.kkju.app 做 SNI 层干扰——系统 DNS 秒回、
#       DoH 正常, 但凡是以该域名为 SNI 的连接都被黑洞 (常规读超时、直连真 IP 握手超时、
#       连接中止), 浏览器是靠夸克云加速绕过的。解法: 多主机轮换。本站证书内的 6 个域名
#       (www/app.kkju.app、www/app/kankanju.app、kankanju.app、app.ppgtv.com) 实测同 IP
#       216.236.61.33 且都 serve 同一 API; 源逐个试 (常规+该域名 SNI 直连), 哪个通锁哪个,
#       后续请求全走锁定主机。海报在外部 CDN 域名上, 不受此干扰, 不做改写。
# v6 (2026-10-28 第五份日志): app.kkju.app 在用户网络同样被掐 (常规+直连双死), 且 v5 每台
#       主机要耗约 30 秒 (直连握手超时太久), 还没轮到 kankanju 用户就退出了。新发现:
#       API 在 www.kankanju.app 有明文 HTTP 服务; 但第六份日志显示用户网络连明文入口
#       也未能在扫描窗口内返回——手机直连这条路整体走不通。
# v7 (2026-10-28): 服务器中转方案被用户否掉——只要本地包, 不要部署。
# v8 (2026-10-28 现行): 纯本地包。签名照用户给的参考源 (POST 必须带 X-Body-Hash 头,
#       缺了服务端回 1021 签名验证失败——已实测定位)。传输改直连真实 IP 的 TLS 且
#       不发本站 SNI (干扰是按 SNI 掐的; 无 SNI 时源站按 Host 头照常路由到本站 API,
#       已实测带签名 GET/POST 均 200); 假 SNI (www.baidu.com 等) 作备选, 常规通道兜底;
#       哪种通了就锁定。首页列表用参考源的 /videos/recent 接口。
import re
import json
import time
import uuid
import hmac
import hashlib
import base64
import socket
import ssl
from urllib.parse import urlencode, quote

from base.spider import Spider as BaseSpider


class Spider(BaseSpider):

    HOST = 'www.kkju.app'
    BASE = 'https://www.kkju.app'
    PIN_IP = '216.236.61.33'
    FAKE_SNIS = ['www.baidu.com', 'www.qq.com']

    def init(self, extend=''):
        self.device_id = 'web-' + str(uuid.uuid4())
        self._key = None
        self.ua = 'Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Mobile Safari/537.36'
        self._mode = None
        self._pin_ip = None
        self._classes = None
        self._filters = {}
        self._filters_broken = False

    def getName(self):
        return '看看剧'

    # ---------- 签名 (与用户给的参考源一致, POST 带 X-Body-Hash) ----------
    def _sign_key(self):
        if self._key is None:
            self._key = hmac.new(b'cms_device_salt_v1_2024cms_app_sign_key_v1_2024_secure', self.device_id.encode('utf-8'), hashlib.sha256).hexdigest()
        return self._key

    def _headers(self, method, path, params=None, body_text=''):
        query = ''
        if params:
            items = sorted((str(k), str(v)) for k, v in params.items() if v not in (None, ''))
            query = '&'.join('%s=%s' % (k, v) for k, v in items)
        ts = str(int(time.time()))
        nonce = str(uuid.uuid4())
        parts = [method.upper(), path, query, ts, nonce, 'web']
        body_hash = ''
        if method.upper() != 'GET' and body_text:
            body_hash = hashlib.sha256(body_text.encode('utf-8')).hexdigest()
            parts.append(body_hash)
        sig = hmac.new(self._sign_key().encode('utf-8'), '\n'.join(parts).encode('utf-8'), hashlib.sha256).hexdigest()
        headers = {
            'User-Agent': self.ua,
            'Accept': 'application/json',
            'X-Device-ID': self.device_id,
            'X-Platform': 'web',
            'X-Timestamp': ts,
            'X-Nonce': nonce,
            'X-Signature': sig,
            'X-App-Version': 'web',
        }
        if body_hash:
            headers['X-Body-Hash'] = body_hash
        return headers

    # ---------- 传输: 直连 IP 的 TLS (无 SNI / 假 SNI), 常规通道兜底 ----------
    @staticmethod
    def _to_json(resp):
        if resp is None:
            return None
        if isinstance(resp, (bytes, bytearray)):
            try:
                return json.loads(bytes(resp).decode('utf-8', 'ignore'))
            except Exception:
                return None
        if isinstance(resp, str):
            try:
                return json.loads(resp)
            except Exception:
                return None
        try:
            data = resp.json()
            if isinstance(data, dict):
                return data
        except Exception:
            pass
        try:
            return json.loads(resp.text)
        except Exception:
            return None

    def _fetch_t(self, url, headers, timeout):
        try:
            return self.fetch(url, headers=headers, timeout=timeout)
        except TypeError:
            return self.fetch(url, headers=headers)

    def _post_t(self, url, headers, body, timeout):
        try:
            return self.post(url, headers=headers, data=body, timeout=timeout)
        except TypeError:
            return self.post(url, headers=headers, data=body)

    def _resolve_ip(self):
        if self._pin_ip:
            return self._pin_ip
        ip = None
        for tpl in ('https://223.5.5.5/resolve?name=%s&type=A', 'https://1.1.1.1/dns-query?name=%s&type=A'):
            try:
                resp = self._fetch_t(tpl % self.HOST, {'User-Agent': self.ua, 'Accept': 'application/dns-json'}, 8)
                data = self._to_json(resp)
                for ans in (data or {}).get('Answer') or []:
                    if ans.get('type') == 1 and ans.get('data'):
                        ip = str(ans['data']).strip()
                        break
                if ip:
                    break
            except Exception:
                continue
        self._pin_ip = ip or self.PIN_IP
        return self._pin_ip

    @staticmethod
    def _read_body(raw):
        head, _, rest = raw.partition(b'\r\n\r\n')
        status = 0
        try:
            status = int(head.split(b' ')[1])
        except Exception:
            pass
        if b'chunked' in head.lower():
            out = b''
            buf = rest
            while True:
                i = buf.find(b'\r\n')
                if i < 0:
                    break
                try:
                    n = int(buf[:i].strip(), 16)
                except Exception:
                    break
                if n == 0:
                    break
                out += buf[i + 2:i + 2 + n]
                buf = buf[i + 2 + n + 2:]
            return status, out
        return status, rest

    def _raw(self, sni, method, path_q, headers, body_bytes, timeout):
        ip = self._resolve_ip()
        sock = socket.create_connection((ip, 443), timeout=timeout)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        if sni:
            ss = ctx.wrap_socket(sock, server_hostname=sni)
        else:
            ss = ctx.wrap_socket(sock, server_hostname=None)
        ss.settimeout(timeout)
        lines = ['%s %s HTTP/1.1' % (method, path_q), 'Host: %s' % self.HOST]
        sent = {'host'}
        for k, v in headers.items():
            lines.append('%s: %s' % (k, v))
            sent.add(k.lower())
        if body_bytes is not None:
            if 'content-type' not in sent:
                lines.append('Content-Type: application/json')
            lines.append('Content-Length: %d' % len(body_bytes))
        lines.append('Accept-Encoding: identity')
        lines.append('Connection: close')
        payload = ('\r\n'.join(lines) + '\r\n\r\n').encode('utf-8')
        if body_bytes:
            payload += body_bytes
        ss.sendall(payload)
        chunks = []
        try:
            while True:
                chunk = ss.recv(65536)
                if not chunk:
                    break
                chunks.append(chunk)
        except Exception:
            pass
        try:
            ss.close()
        except Exception:
            pass
        if not chunks:
            return None
        status, body = self._read_body(b''.join(chunks))
        if status != 200:
            return None
        return self._to_json(body)

    def _modes(self):
        all_modes = ['nosni'] + ['fake:' + s for s in self.FAKE_SNIS] + ['normal']
        if self._mode in all_modes:
            return [self._mode] + [m for m in all_modes if m != self._mode]
        return all_modes

    def _try_mode(self, mode, method, suffix, params, body_text, timeout):
        path = '/api/app' + suffix
        headers = self._headers(method, path, params, body_text)
        if mode == 'normal':
            if method == 'GET':
                url = self.BASE + path
                clean = {k: v for k, v in (params or {}).items() if v not in (None, '')}
                if clean:
                    url += '?' + urlencode(clean)
                return self._to_json(self._fetch_t(url, headers, timeout))
            h = dict(headers)
            h['Content-Type'] = 'application/json'
            return self._to_json(self._post_t(self.BASE + path, h, body_text, timeout))
        path_q = path
        if method == 'GET':
            clean = {k: v for k, v in (params or {}).items() if v not in (None, '')}
            if clean:
                path_q += '?' + urlencode(clean)
            return self._raw(None if mode == 'nosni' else mode[5:], 'GET', path_q, headers, None, timeout)
        return self._raw(None if mode == 'nosni' else mode[5:], 'POST', path_q, headers, body_text.encode('utf-8'), timeout)

    def _get(self, suffix, params=None, attempts=2):
        last_err = None
        for _ in range(max(1, attempts)):
            for mode in self._modes():
                try:
                    data = self._try_mode(mode, 'GET', suffix, params, '', 12)
                    if isinstance(data, dict) and data.get('code') == 200:
                        if self._mode != mode:
                            self._mode = mode
                            print('[kkju] transport locked: %s' % mode)
                        return data.get('data')
                    if isinstance(data, dict):
                        last_err = 'code=%s' % data.get('code')
                except Exception as e:
                    last_err = e
        print('[kkju] GET %s err: %s' % (suffix, last_err))
        return None

    def _post(self, suffix, payload):
        body_text = json.dumps(payload, separators=(',', ':'))
        last_err = None
        for mode in self._modes():
            try:
                data = self._try_mode(mode, 'POST', suffix, None, body_text, 60)
                if isinstance(data, dict) and data.get('code') == 200:
                    if self._mode != mode:
                        self._mode = mode
                        print('[kkju] transport locked: %s' % mode)
                    return data.get('data')
                if isinstance(data, dict):
                    last_err = 'code=%s %s' % (data.get('code'), data.get('message'))
            except Exception as e:
                last_err = e
        print('[kkju] POST %s err: %s' % (suffix, last_err))
        return None

    # ---------- 数据整形 ----------
    @staticmethod
    def _clean(text):
        if not text:
            return ''
        s = re.sub(r'<[^>]+>', '', str(text))
        return s.replace('**', '').strip()

    def _vod(self, item):
        return {
            'vod_id': str(item.get('id')),
            'vod_name': item.get('name') or '',
            'vod_pic': item.get('pic') or '',
            'vod_remarks': item.get('remarks') or item.get('year') or '',
            'vod_year': str(item.get('year') or ''),
            'vod_area': item.get('area') or '',
            'vod_actor': item.get('actor') or '',
            'vod_director': item.get('director') or '',
            'vod_content': self._clean(item.get('content')),
            'type_name': item.get('categoryName') or '',
        }

    # /categories 拉不到时的兜底分类表 (2026-10-27 实测值, 按站方 sort 序)
    FALLBACK_CLASSES = [
        ('2', '电影'), ('1', '电视剧'), ('3', 'AI漫剧'), ('4', '短剧'),
        ('5', '动漫'), ('6', '综艺'), ('8', '体育赛事'), ('7', 'VIP专享'),
    ]

    def _classes_cached(self):
        if self._classes is None:
            data = self._get('/categories')
            classes = []
            if isinstance(data, list):
                for c in sorted(data, key=lambda x: x.get('sort', 0)):
                    if c.get('status', 1) == 1 and c.get('id'):
                        classes.append({'type_id': str(c['id']), 'type_name': c.get('name') or str(c['id'])})
            if not classes:
                classes = [{'type_id': tid, 'type_name': name} for tid, name in self.FALLBACK_CLASSES]
            self._classes = classes
        return self._classes

    def _filters_for(self, tid):
        if tid in self._filters:
            return self._filters[tid]
        result = []
        data = self._get('/categories/' + str(tid), attempts=1)
        if data is None:
            self._filters_broken = True
        filters = (data or {}).get('filters') if isinstance(data, dict) else None
        names = {'class': '类型', 'year': '年份', 'area': '地区', 'lang': '语言'}
        if isinstance(filters, dict):
            for key in ('class', 'year', 'area', 'lang'):
                values = filters.get(key)
                if isinstance(values, list) and values:
                    vals = [{'n': '全部', 'v': ''}]
                    vals += [{'n': str(v), 'v': str(v)} for v in values]
                    result.append({'key': key, 'name': names[key], 'value': vals})
        self._filters[tid] = result
        return result

    @staticmethod
    def _safe_url(url):
        # 播放地址路径里可能带中文 (如 /video/jianlai/第01集/index.m3u8), 编码后播放器更稳
        try:
            return quote(str(url), safe=":/?&=%#@!$'()*+,;[]-_.~")
        except Exception:
            return str(url)

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        result = {'class': self._classes_cached()}
        try:
            self._filters_broken = False
            filters = {}
            for c in result['class']:
                if self._filters_broken:
                    break
                f = self._filters_for(c['type_id'])
                if f:
                    filters[c['type_id']] = f
            if filters:
                result['filters'] = filters
        except Exception as e:
            print('[kkju] home filters err: %s' % e)
        result['list'] = self.homeVideoContent().get('list', [])
        return result

    def homeVideoContent(self):
        try:
            data = self._get('/videos/recent', {'limit': 28})
            items = (data or {}).get('list') if isinstance(data, dict) else None
            return {'list': [self._vod(x) for x in items] if isinstance(items, list) else []}
        except Exception as e:
            print('[kkju] homeVideo err: %s' % e)
            return {'list': []}

    @staticmethod
    def _match_local(item, cls, area, lang):
        # 服务端只认 year 参数; class/area/lang 直传会返 0, 须本地过滤 (照参考源做法)
        if area and str(item.get('area') or '') != area:
            return False
        if lang and str(item.get('lang') or '') != lang:
            return False
        if cls:
            ext = str(item.get('classExtend') or '')
            parts = [p.strip() for p in re.split(r'[,，/、]', ext) if p.strip()]
            if cls not in parts:
                return False
        return True

    def categoryContent(self, tid, pg, filter, extend):
        try:
            pg = int(pg) if str(pg).isdigit() else 1
            ext = extend or {}
            cls = str(ext.get('class') or '').strip()
            area = str(ext.get('area') or '').strip()
            year = str(ext.get('year') or '').strip()
            lang = str(ext.get('lang') or '').strip()
            page_size = 28
            if not (cls or area or lang):
                params = {'page': pg, 'page_size': page_size}
                if year:
                    params['year'] = year
                data = self._get('/categories/%s/videos' % tid, params)
                items = (data or {}).get('list') if isinstance(data, dict) else None
                total = int((data or {}).get('total') or 0) if isinstance(data, dict) else 0
                pagecount = (total + page_size - 1) // page_size if total else 1
                return {'page': pg, 'pagecount': pagecount, 'limit': page_size, 'total': total,
                        'list': [self._vod(x) for x in items] if isinstance(items, list) else []}
            base = {'page_size': page_size}
            if year:
                base['year'] = year
            need = pg * page_size
            matches = []
            server_total = 0
            exhausted = False
            for sp in range(1, 41):
                params = dict(base)
                params['page'] = sp
                data = self._get('/categories/%s/videos' % tid, params, attempts=1)
                if not isinstance(data, dict):
                    exhausted = True
                    break
                try:
                    server_total = int(data.get('total') or 0)
                except Exception:
                    pass
                lst = data.get('list') or []
                if not lst:
                    exhausted = True
                    break
                for item in lst:
                    if self._match_local(item, cls, area, lang):
                        matches.append(self._vod(item))
                if len(matches) >= need:
                    break
                if server_total and sp * page_size >= server_total:
                    exhausted = True
                    break
            start = (pg - 1) * page_size
            items = matches[start:start + page_size]
            if len(matches) >= need and not exhausted:
                pagecount = pg + 1
            else:
                pagecount = (len(matches) + page_size - 1) // page_size if matches else 1
            return {'page': pg, 'pagecount': pagecount, 'limit': page_size, 'total': len(matches), 'list': items}
        except Exception as e:
            print('[kkju] category err: %s' % e)
            return {'page': 1, 'pagecount': 1, 'limit': 28, 'total': 0, 'list': []}

    def detailContent(self, ids):
        try:
            if isinstance(ids, (list, tuple)):
                vid = str(ids[0]) if ids else ''
            else:
                vid = str(ids or '')
            if not vid:
                return {'list': []}
            data = self._get('/videos/' + vid)
            if not isinstance(data, dict):
                return {'list': []}
            vod = self._vod(data)
            vod['vod_class'] = data.get('classExtend') or ''
            vod['vod_lang'] = data.get('lang') or ''
            from_names = []
            from_urls = []
            groups = data.get('playGroups')
            if isinstance(groups, list):
                for g in groups:
                    urls = g.get('playUrls')
                    if not isinstance(urls, list) or not urls:
                        continue
                    eps = []
                    for idx, ep in enumerate(sorted(urls, key=lambda x: x.get('sort', 0))):
                        name = str(ep.get('name') or '').strip() or ('第%d集' % (idx + 1))
                        pack = {
                            'v': data.get('id'),
                            'g': g.get('code') or '',
                            'e': idx,
                            'u': ep.get('url') or '',
                            'p': g.get('parseApi') or '',
                        }
                        token = base64.urlsafe_b64encode(json.dumps(pack, separators=(',', ':')).encode()).decode()
                        eps.append('%s$%s' % (name, token))
                    if eps:
                        from_names.append(g.get('name') or g.get('code') or '线路')
                        from_urls.append('#'.join(eps))
            vod['vod_play_from'] = '$$$'.join(from_names)
            vod['vod_play_url'] = '$$$'.join(from_urls)
            return {'list': [vod]}
        except Exception as e:
            print('[kkju] detail err: %s' % e)
            return {'list': []}

    def playerContent(self, flag, id, vipFlags):
        result = {'parse': 0, 'playUrl': '', 'url': '', 'header': {'User-Agent': self.ua}}
        try:
            pack = {}
            try:
                pack = json.loads(base64.urlsafe_b64decode(str(id).encode()).decode())
            except Exception:
                pack = {}
            vid = pack.get('v')
            code = pack.get('g') or ''
            ep_idx = pack.get('e', 0)
            raw = pack.get('u') or ''
            parse_api = pack.get('p') or ''
            # 1) 官方 play/token 换直链
            if vid is not None and code:
                data = self._post('/play/token', {'videoId': vid, 'episode': ep_idx, 'groupCode': code})
                if isinstance(data, dict) and data.get('playUrl'):
                    headers = data.get('headers') if isinstance(data.get('headers'), dict) else {}
                    merged = {'User-Agent': self.ua}
                    merged.update({str(k): str(v) for k, v in headers.items()})
                    result['url'] = self._safe_url(data['playUrl'])
                    result['header'] = merged
                    return result
            # 2) 详情原始 http 直链回退
            if raw.startswith('http'):
                result['url'] = self._safe_url(raw)
                return result
            # 3) 线路 parseApi 回退 (如 NBY)
            if parse_api and raw:
                try:
                    data = self._to_json(self._fetch_t(parse_api + quote(raw, safe=''), {'User-Agent': self.ua}, 30))
                    if isinstance(data, dict) and data.get('url'):
                        result['url'] = self._safe_url(data['url'])
                        return result
                except Exception as e:
                    print('[kkju] parseApi err: %s' % e)
            if raw:
                result['parse'] = 1
                result['url'] = raw
            return result
        except Exception as e:
            print('[kkju] player err: %s' % e)
            return result

    def searchContent(self, key, quick, pg='1'):
        try:
            page = int(pg) if str(pg).isdigit() else 1
            data = self._get('/videos/search', {'keyword': key, 'page': page, 'page_size': 20})
            items = (data or {}).get('list') if isinstance(data, dict) else None
            total = int((data or {}).get('total') or 0) if isinstance(data, dict) else 0
            return {
                'page': page,
                'pagecount': (total + 19) // 20 if total else page,
                'limit': 20,
                'total': total,
                'list': [self._vod(x) for x in items] if isinstance(items, list) else [],
            }
        except Exception as e:
            print('[kkju] search err: %s' % e)
            return {'page': 1, 'pagecount': 1, 'limit': 20, 'total': 0, 'list': []}
