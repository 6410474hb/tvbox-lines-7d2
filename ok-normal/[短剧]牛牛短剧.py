# -*- coding: utf-8 -*-
# 本资源来源于互联网公开渠道，仅可用于个人学习爬虫技术。
# 严禁将其用于任何商业用途，下载后请于 24 小时内删除，搜索结果均来自源站，本人不承担任何责任。

from base.spider import Spider
from Crypto.Cipher import AES, DES3
from Crypto.Util.Padding import unpad
from urllib.parse import quote, unquote, urljoin, urlparse, urlsplit
import re, sys, os, time, json, random, base64, hashlib, urllib3, uuid, tempfile, concurrent.futures, threading
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
sys.path.append('..')

try:
    import requests as _hg_requests
except Exception:
    _hg_requests = None

# 黄果原站（参考 Web 源）：部分网络可直连 huangguoai.com，用 videoInitialData 取真实播放地址
_HG_HOSTS = ('https://huangguoai.com', 'https://thu.agdkczeyx.cc')
APP_PLAYERS = {
    'bfzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 10, 'rule': '.mp4,.m3u8'},
    'bl': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ouligei.php?z=bl&id=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'cm': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ouligei.php?z=cm&id=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'djzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/dj.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'douban': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/db.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'ffzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'hema': {'url': 'http://ccs.js.tt.didian.site/jx/xc.php?url=%s', 'ua': 'Mozi', 'prio': 0, 'rule': '.mp4,.m3u8'},
    'hm3u8': {'url': 'http://82.156.24.206:12345/jx/jx.php?url=%s', 'ua': 'ttplayer(version:2.10.106.204-tob-lls-share-vc2,appId:497623,os:Android,traceId:', 'prio': 6, 'rule': '.mp4,.m3u8'},
    'hmjc': {'url': 'http://101.42.92.211:5560/jx/dj.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'huagu': {'url': 'http://152.136.196.209:12345/jx/jxh.php?url=%s', 'ua': '', 'prio': 15, 'rule': '.mp4,.m3u8'},
    'jm3u8': {'url': 'http://82.156.24.206:12345/jx/jx.php?url=%s', 'ua': 'ttplayer(version:2.10.106.204-tob-lls-share-vc2,appId:497623,os:Android,traceId:', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'jszy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/jss.php?url=%s', 'ua': '', 'prio': 4, 'rule': '.mp4'},
    'juzi': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/db.php?url=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'jyzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/js.php?url=%s', 'ua': '', 'prio': 3, 'rule': '.mp4'},
    'jzzy': {'url': 'http://101.42.92.211:5560/jx/ht.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'kkzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 4, 'rule': '.mp4'},
    'lzzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 6, 'rule': '.mp4,.m3u8'},
    'madou': {'url': 'http://101.42.92.211:5200/jx/jx.php?id=%s', 'ua': 'm3u8', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'meiju': {'url': 'http://82.156.24.206:12345/jx/jxm.php?url=%s', 'ua': '', 'prio': 12, 'rule': '.mp4,.m3u8'},
    'pp': {'url': 'http://ccs.js.yy.gzbaoxian.com/jx/ss.php?id=%s', 'ua': 'nnsp', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'qyzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/qy.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4,.m3u8'},
    'sdzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 14, 'rule': '.mp4,.m3u8'},
    'sg': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ouligei.php?z=sg&id=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'snzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 15, 'rule': '.mp4,.m3u8'},
    'thzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 1, 'rule': '.mp4'},
    'tkzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 14, 'rule': '.mp4,.m3u8'},
    'wjzy': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ff.php?url=%s', 'ua': '', 'prio': 13, 'rule': '.mp4,.m3u8'},
    'xhs': {'url': 'http://152.136.181.200:5500/jx/xhs.php?id=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'xiaocao': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/xc1.php?url=%s', 'ua': 'Mozi', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'xj': {'url': 'http://82.156.24.206:12345/jx/xj22.php?id=%s', 'ua': '', 'prio': 14, 'rule': '.mp4,.m3u8'},
    'xm': {'url': 'http://152.136.196.209:12345/jx/xm.php?url=%s', 'ua': '', 'prio': 5, 'rule': '.mp4,.m3u8'},
    'xm3u8': {'url': 'http://ccs.js.tt.didian.site/jx/xc.php?url=%s', 'ua': 'Mozi', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'xrk': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/ouligei.php?z=xrk&id=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
    'yunbo': {'url': 'http://ccs.js.hh.gzbaoxian.com/jx/app.php?url=%s', 'ua': '', 'prio': 99, 'rule': '.mp4,.m3u8'},
}

# 新版 App 里内置的解析主机池（实测 82.156.24.206 可用，其余在用户网络里通常更快）
APP_HOST_POOL = (
    'http://82.156.24.206:12345',
    'http://152.136.196.209:12345',
    'http://101.42.92.211:5200',
    'http://101.42.92.211:5560',
    'http://152.136.181.200:5500',
)

_HG_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

class Spider(Spider):
    # 【可选】想拿真实封面就把 App 里登录后的 token 填进来。
    # 源站对游客只返回 aigc_biz_no_login.png（阿里云"未登录"占位图），
    # 福利/吃瓜/午夜/AI短剧/滴滴 这 6 个分类 12 部片共用同一张，就是没图的原因。
    USER_TOKEN = ''
    # 【账号登录】抓包确认：GET /login?u=<手机号>&p=<MD5(密码)大写>
    # 响应 data.token 是 32 位串；但后续 /list /detail 都不带它，
    # 服务器认的是 d(设备ID)+IP+t(签名)，填上只是备用。
    USER_PHONE = ''
    # 这里直接填明文密码，脚本自己算 md5(...).upper()
    USER_PASS = ''
    # 也可以只填算好的 md5 大写，留空则用上面的明文现算
    USER_PASS_MD5 = ''

    headers, player_src, host, proxyurl, parser, src, device_ids = {
        'User-Agent': 'Dart/3.9 (dart:io)',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip',
        'p': 'android',
        # 【封面修复的关键】服务器按客户端版本下发数据：
        # v=1.5.8 时 /list 的 vod_pic 全是 aigc_biz_no_login.png 占位图；
        # v=1.7.0（当前 App）返回 www.xjimg.com 的真封面（实测 12/12 都不同）。
        'product': 'NOH-AN00',
        'content-type': 'application/json',
        't': '',
        'd': 'c804d515-76a5-58b3-a5f9-4658558dd34c',
        'os': '12',
        'v': '1.7.0',
        'y': '1',  # 0=关闭青少年模式(对应App密码123456解锁), 1=青少年模式后面分类无数据
        'pkg': 'com.tencent.tmgp.cn.jj.chess2.hd.sh'
    }, {'src2': {'map_list': {}}, 'src1': {'vod_collection': {}}, 'src7': {'vod_collection': {}}}, '', '', [], {}, {}
    play_headers = {'User-Agent': 'Mozi', 'Connection': 'Keep-Alive', 'Accept-Encoding': 'gzip'}

    def init(self, extend=''):
        try:
            if isinstance(extend, dict):
                host = extend.get('host') or extend.get('url') or ''
            else:
                host = (extend or '').strip()
                try:
                    if host.startswith('{'):
                        host = json.loads(host).get('host') or json.loads(host).get('url') or ''
                except Exception:
                    pass
            if not host.startswith('http'):
                # 【封面修复】旧入口(xg.php/nn.php 下发的 host)对游客返回
                # aigc_biz_no_login.png 占位图；新域名 ccc...:35620 直接返回
                # www.xjimg.com 的真封面（实测 type_id=6 十二条十二条不同图）。
                host = 'https://ccc.chaojichaojichanga.com:35620'

            host_list = []
            self.init_error = '' # 初始化错误收集器

            # 加入时间戳，防止某些接口需要动态校验
            self.headers['t'] = str(int(time.time() * 1000))
            # 有 token 就带上，服务器才会给真实封面/完整数据
            if self.USER_TOKEN:
                self.headers['token'] = str(self.USER_TOKEN)
                self.headers['Authorization'] = str(self.USER_TOKEN)
            # 配了手机号就登一次，拿 token 与 user 快照（失败不影响后续）
            try:
                if getattr(self, 'USER_PHONE', ''):
                    self._login()
            except Exception:
                pass

            if not re.match(r'^https?://[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*(:\d+)?/?$', host):
                try:
                    response = self.fetch(host, headers=self.headers, verify=False).text
                    if response:
                        host_data = self.decrypt(response.strip(), '@@bull!!!video$$')
                        addresses = host_data.split('\n')
                        host_list = [addr.strip() for addr in addresses if addr.strip()]
                    else:
                        self.init_error = 'xg.php returned empty'
                except Exception as e:
                    self.init_error = f'xg_err: {str(e)[:25]}'
            else:
                host_list = [host]

            if not host_list:
                return None
            self._host_list = list(host_list)
            self._host_idx = 0

            self.proxyurl = f'{self.getProxyUrl(True)}&type=niuniusp'
            self.device_ids['hema'] = '1a9591d8d9ba8feb'
            self.device_ids['xm3u8'] = 'nocache'
            self.device_ids['xiaocao'] = '57a94504c76d7143'

            path = '/config'
            config_success = False

            for current_host in host_list:
                try:
                    self.host = current_host.rstrip('/')
                    response = self.fetch(self.host + path, headers=self.headers, verify=False).text
                    if not response:
                        self.init_error = 'config returned empty'
                        continue
                    data_ = self.decrypt(response.strip(), path)
                    data = json.loads(data_)['data']
                    self.parser = data['parser']
                    self.src['src1'] = data['src1']
                    self.src['src2'] = data['src2']
                    self.src['src7'] = data['src7']
                    for _s in (f'src{i}' for i in range(3, 13)):
                        self.src[_s] = data.get(_s, {})
                    # 再探测一次 /types：有的节点 /config 能通，内容接口却挂掉，
                    # 只验 /config 会在首页直接吃一个 Incorrect padding。
                    _probe = self.fetch(self.host + '/types', headers=self.headers, verify=False).text
                    self.decrypt(_probe.strip(), '/types')
                    self._host_idx = host_list.index(current_host) if current_host in host_list else 0
                    config_success = True
                    self.init_error = ''
                    break
                except Exception as e:
                    self.init_error = f'cfg_err: {str(e)[:25]}'
                    continue

            if not config_success:
                self.host = '' # 失败清空 host
            return None
        except Exception as e:
            self.init_error = f'init_fatal: {str(e)[:25]}'
            return None

    # ==================== 筛选逻辑已完全套用牛牛视频 ====================

    @staticmethod
    def _api_path(url):
        """取请求的 path+query，作为解密 key（服务端规则：key = 请求路径）。"""
        try:
            sp = urlsplit(str(url))
            q = ('?' + sp.query) if sp.query else ''
            return (sp.path or '/') + q
        except Exception:
            return ''

    def _login(self):
        """账号登录：GET /login?u=&p=<md5(password).upper()>，key=完整路径前16字节。"""
        phone = getattr(self, 'USER_PHONE', '') or ''
        pmd5 = getattr(self, 'USER_PASS_MD5', '') or ''
        if not pmd5:
            # 明文密码现算 md5 大写，用户不用自己开工具
            pw = getattr(self, 'USER_PASS', '') or ''
            if pw:
                try:
                    pmd5 = hashlib.md5(str(pw).encode('utf-8')).hexdigest().upper()
                except Exception:
                    pmd5 = ''
        if not phone or not pmd5:
            return ''
        path = '/login?u=%s&p=%s' % (phone, pmd5)
        try:
            hdr = dict(self.headers)
            hdr['t'] = ''
            # init 早期 self.host 可能还没赋值，先用默认入口
            base = getattr(self, 'host', '') or 'https://ccc.chaojichaojichanga.com:35620'
            txt = self.fetch(base + path, headers=hdr, verify=False).text
            j = self._load_api_json(txt, path)
            if not isinstance(j, dict) or str(j.get('status')) != '0':
                return ''
            data = j.get('data') or {}
            tok = str(data.get('token') or '')
            if tok:
                self.user_token = tok
                self.headers['token'] = tok
            self.user_profile = data.get('user') or {}
            return tok
        except Exception:
            return ''

    def _player_candidates(self, pid, limit=6):
        """同一条线路的多个候选入口：App 原域名优先，再换 IP 直连碰运气。"""
        out = []
        info = APP_PLAYERS.get(pid) or {}
        url = info.get('url') or ''
        if url:
            try:
                sp = urlsplit(url)
                path_q = (sp.path or '') + (('?' + sp.query) if sp.query else '')
                # 先放实测直连可用的 IP（82.156.24.206 一直活着），再放 App 原域名
                for host in APP_HOST_POOL:
                    cand = host.rstrip('/') + path_q
                    if cand not in out:
                        out.append(cand)
                if url not in out:
                    out.append(url)
            except Exception:
                out.append(url)
        return out[:limit]

    def _load_api_json(self, text, url):
        """短剧/解析接口统一的响应解析。

        实测 dj.php 返回的是 AES-ECB 密文，key 就是请求路径（截前 16 字节），
        和 /types、/config 完全同一套规则。原来直接 .json() 必然失败，
        四条短剧线因此全部返回空地址。
        """
        txt = str(text or '').strip()
        if not txt:
            raise Exception('响应为空')
        if txt[:1] in ('{', '['):
            return json.loads(txt)
        path = self._api_path(url)
        for key in (path, path.split('?')[0]):
            try:
                out = self.decrypt(txt, key)
                return json.loads(out)
            except Exception:
                continue
        raise Exception('响应解析失败')

    def _rotate_host(self):
        """当前节点内容接口失效时，切到列表里的下一个可用节点。"""
        lst = list(getattr(self, '_host_list', []) or [])
        if len(lst) < 2:
            return False
        start = int(getattr(self, '_host_idx', 0))
        for step in range(1, len(lst)):
            idx = (start + step) % len(lst)
            cand = lst[idx].rstrip('/')
            if cand == getattr(self, 'host', ''):
                continue
            try:
                rsp = self.fetch(cand + '/config', headers=self.headers, verify=False).text
                data = json.loads(self.decrypt(rsp.strip(), '/config'))['data']
                self.fetch(cand + '/types', headers=self.headers, verify=False)
                self.host = cand
                self._host_idx = idx
                if data.get('parser'):
                    self.parser = data['parser']
                for _s in ('src%d' % i for i in range(1, 13)):
                    if data.get(_s):
                        self.src[_s] = data[_s]
                return True
            except Exception:
                continue
        return False

    def homeContent(self, filter):
        # 青少年模式只看请求头 'y'（1=开，0=关），与 headers 是同一份数据，不另设变量
        youth = str(self.headers.get('y', '0')) == '1'
        # 错误可视化拦截
        if not getattr(self, 'host', ''):
            err = getattr(self, 'init_error', 'Host Empty')
            return {'class': [{'type_id': 'err', 'type_name': f'InitErr: {err}'}]}

        try:
            path = '/types'
            response = self.fetch(self.host + path, headers=self.headers, verify=False).text
            data_ = self.decrypt(response.strip(), path)
            data = json.loads(data_)['data']
            classes = []
            exclude_names = []
            seen_ids = set()
            for i in data:
                if isinstance(i, dict):
                    type_name = i.get('type_name', '')
                    type_id = i.get('type_id')
                    if type_name not in exclude_names and type_id is not None:
                        tid = str(type_id)
                        classes.append({'type_id': tid, 'type_name': type_name})
                        seen_ids.add(tid)
            api_count = len(classes)  # /types 实际返回的分类数（兜底项之前）
            # /types 未返回的分类（接口有数据，需补筛选）
            extra_types = [
                {'type_id': '5', 'type_name': '短剧'},
                {'type_id': '12', 'type_name': 'AI短剧'},
                {'type_id': '13', 'type_name': '滴滴'},
            ]
            for et in extra_types:
                if et['type_id'] not in seen_ids:
                    classes.append(et)
                    seen_ids.add(et['type_id'])

            if not classes:
                return {'class': [{'type_id': 'err', 'type_name': 'Api returned no classes'}]}

            if youth:
                # 青少年模式：分类只保留 电影/剧集/综艺/动漫/直播/短剧（精确匹配，AI短剧/滴滴 等不保留）
                keep = ('电影', '电视剧', '剧集', '综艺', '动漫', '直播', '短剧')
                kept = [c for c in classes if str(c.get('type_name', '')).strip() in keep]
                if api_count == 0:
                    # /types 整个没返回分类时用固定六项，避免只剩兜底那一个短剧
                    classes = [
                        {'type_id': '1', 'type_name': '电影'},
                        {'type_id': '2', 'type_name': '电视剧'},
                        {'type_id': '3', 'type_name': '综艺'},
                        {'type_id': '4', 'type_name': '动漫'},
                        {'type_id': '5', 'type_name': '短剧'},
                        {'type_id': '6', 'type_name': '直播'},
                    ]
                else:
                    classes = kept or classes

            # 从 /types 的 type_extend 生成真实筛选；额外分类用手写兜底
            def _vals(csv, all_label='全部'):
                items = [{"n": all_label, "v": ""}]
                for x in (csv or '').split(','):
                    x = x.strip()
                    if x:
                        items.append({"n": x, "v": x})
                return items

            def _from_extend(te):
                te = te or {}
                fl = []
                if te.get('class'):
                    fl.append({"key": "class", "name": "类型", "value": _vals(te.get('class'))})
                if te.get('area'):
                    fl.append({"key": "area", "name": "地区", "value": _vals(te.get('area'))})
                if te.get('year'):
                    fl.append({"key": "year", "name": "年份", "value": _vals(te.get('year'))})
                fl.append({"key": "order", "name": "排序", "value": [
                    {"n": "最新", "v": "最新"}, {"n": "最热", "v": "最热"}, {"n": "评分", "v": "评分"},
                ]})
                return fl

            extend_map = {}
            for i in data:
                if isinstance(i, dict) and i.get('type_id') is not None:
                    extend_map[str(i['type_id'])] = i.get('type_extend') or {}

            # 短剧 / AI短剧 / 滴滴（/types 未返回）兜底筛选
            extra_filter = {
                '5': [  # 短剧
                    {"key": "class", "name": "类型", "value": _vals('逆袭,重生,甜宠,虐恋,古装,都市,战神,神医,豪门,穿越,复仇,剧情,爱情,喜剧,玄幻,武侠,现代,年代,乡村,悬疑,科幻')},
                    {"key": "year", "name": "年份", "value": _vals('2026,2025,2024,2023,2022')},
                    {"key": "order", "name": "排序", "value": [
                        {"n": "最新", "v": "最新"}, {"n": "最热", "v": "最热"}, {"n": "评分", "v": "评分"}, {"n": "热播", "v": "热播"},
                    ]},
                ],
                '12': [  # AI短剧
                    {"key": "class", "name": "类型", "value": _vals('AI短剧,AI漫剧,AI换脸,AI魔改')},
                    {"key": "order", "name": "排序", "value": [
                        {"n": "最新", "v": "最新"}, {"n": "最热", "v": "最热"}, {"n": "评分", "v": "评分"},
                    ]},
                ],
                '13': [  # 滴滴
                    {"key": "class", "name": "类型", "value": _vals('欧美,网黄,动漫,国产,华人AV,日韩AV')},
                    {"key": "order", "name": "排序", "value": [
                        {"n": "最新", "v": "最新"}, {"n": "最热", "v": "最热"}, {"n": "评分", "v": "评分"},
                    ]},
                ],
            }

            filter_dict = {}
            for cls in classes:
                tid = str(cls['type_id'])
                cls['type_id'] = tid
                if tid in extend_map and (extend_map[tid].get('class') or extend_map[tid].get('area') or extend_map[tid].get('year')):
                    filter_dict[tid] = _from_extend(extend_map[tid])
                elif tid in extra_filter:
                    filter_dict[tid] = extra_filter[tid]
                else:
                    # 无 type_extend 的分类（如热舞）仅保留排序
                    filter_dict[tid] = [{
                        "key": "order", "name": "排序", "value": [
                            {"n": "最新", "v": "最新"}, {"n": "最热", "v": "最热"}, {"n": "评分", "v": "评分"},
                        ]
                    }]

            return {'class': classes, 'filters': filter_dict}
        except Exception as e:
            if not getattr(self, '_home_retried', False) and self._rotate_host():
                self._home_retried = True
                try:
                    return self.homeContent(filter)
                except Exception:
                    pass
                finally:
                    self._home_retried = False
            return {'class': [{'type_id': 'err', 'type_name': f'HomeErr: {str(e)[:25]}'}]}
    # ==================== 筛选逻辑套用结束 ====================

    def homeVideoContent(self):
        if not getattr(self, 'host', ''): return {'list': []}
        try:
            path = '/main'
            response = self.fetch(self.host + path, headers=self.headers, verify=False).text
            data_ = self.decrypt(response.strip(), path)
            data = json.loads(data_)['data']
            videos = []
            for i in data:
                for j in i.get('list', []):
                    # 首页推荐同样要过一遍封面修复，否则首页也是同一张占位图/白图
                    try:
                        _pic = self._pick_cover(j)
                    except Exception:
                        _pic = j.get('vod_pic', '')
                    videos.append({
                        'vod_id': j.get('vod_id', ''),
                        'vod_name': j.get('vod_name', ''),
                        'vod_pic': _pic,
                        'vod_remarks': j.get('vod_remarks', ''),
                        'vod_year': j.get('vod_year', '')
                    })
            return {'list': videos}
        except Exception:
            return {'list': []}

    def categoryContent(self, tid, pg, filter, extend):
        if not getattr(self, 'host', ''): return None
        # 如果是点击了报错信息的分类，拦截防止闪退
        if tid == 'err': return {'list': [], 'page': pg}

        # 提取筛选器传入的多选参数
        extend = extend or {}
        cls = extend.get('class', '')
        order = extend.get('order', '最新')
        area = extend.get('area', '')
        year = extend.get('year', '')
        state = extend.get('state', '')

        path = f'/list?class={quote(cls)}&order={quote(order)}&type_id={tid}&area={quote(area)}&year={quote(year)}&state={quote(state)}&wd=&page={pg}'
        try:
            response = self.fetch(self.host + path, headers=self.headers, verify=False).text
            data_ = self.decrypt(response.strip(), path)
            data = json.loads(data_)['data']
            if not data:
                return {'list': [], 'page': pg, 'pagecount': pg}
            for i in data:
                i['vod_pic'] = self._pick_cover(i)
            return {'list': data, 'page': pg, 'pagecount': int(pg) + 1, 'limit': len(data), 'total': len(data) * int(pg)}
        except Exception:
            return {'list': [], 'page': pg, 'pagecount': pg}

    def searchContent(self, key, quick, pg='1'):
        if not getattr(self, 'host', ''): return None
        path = f'/list?class=&order=&type_id=&area=&year=&state=&wd={quote(key)}&page={pg}'
        try:
            response = self.fetch(self.host + path, headers=self.headers, verify=False).text
            data_ = self.decrypt(response.strip(), path)
            data = json.loads(data_)['data']
            for i in data:
                vod_content = i.get('vod_content')
                vod_blurb = i.get('vod_blurb')
                if not vod_content and vod_blurb:
                    i['vod_content'] = vod_blurb
                i['vod_pic'] = self._pick_cover(i)
            return {'list': data, 'page': pg}
        except Exception:
            return {'list': [], 'page': pg}

    def detailContent(self, ids):
        if not getattr(self, 'host', ''): return None
        path = f'/detail?vod_id={ids[0]}'
        try:
            response = self.fetch(self.host + path, headers=self.headers, verify=False).text
            data_ = self.decrypt(response.strip(), path)
            data = json.loads(data_)['data']
        except Exception:
            return {'list': []}

        play_from, play_urls = [], []
        ep_map = {}
        for i in data['sources']:
            player_id = i['player_id']
            # 【修复】跳过没有任何有效剧集的线路：原来会生成一条空选集，
            # TVBox 里就表现为「这条线路点进去没有播放地址」。
            eps = [j for j in (i.get('episodes') or []) if str(j.get('url') or '').strip()]
            if not eps:
                continue
            ep_map[player_id] = [j.get('url', '') for j in eps]
            # hema/xiaocao/xm3u8 在 playerContent 中有专用 src 处理，
            # shizi 无专用处理但走通用解析也能播放。
            found = False
            for i2 in self.parser:
                if i2['player_id'] == player_id:
                    if i2['player_name'].endswith('）'):
                        show = f"{i2['player_name']}({player_id})"
                    else:
                        show = f"{i2['player_name']}\u2005({player_id})"
                    play_from.append(show)
                    found = True
                    break
            if not found:
                play_from.append(player_id)
            play_url = []
            for j in eps:
                url = str(j.get('url') or '').strip()
                if not url:
                    continue
                play_url.append(f"{j.get('name') or '正片'}${player_id},{url}")
            play_urls.append('#'.join(play_url))

        # 黄果(nnzy9)/禁果(nnzy8)/瓜田(nnzy10) 上游普遍返回“视频不存在或未转码”，
        # 这里按同一集的索引预存同剧其它可用线路，播放失败时兜底，避免整条线路黑屏。
        nnzy_eps_list = [(p, ep_map.get(p) or []) for p in ep_map if p.startswith('nnzy')]
        if nnzy_eps_list:
            alt_map = getattr(self, '_alt_play', None)
            if not isinstance(alt_map, dict):
                alt_map = {}
                self._alt_play = alt_map
            for src_pid, nnzy_eps in nnzy_eps_list:
                for idx, vid in enumerate(nnzy_eps):
                    if not vid or vid in alt_map:
                        continue
                    for pid in ('paopao', 'djzy', 'madou', 'newxc', 'xm3u8', 'xiaocao', 'leidian'):
                        eps = ep_map.get(pid) or []
                        if pid != src_pid and idx < len(eps) and eps[idx]:
                            alt_map[vid] = f"{pid},{eps[idx]}"
                            break
            if len(alt_map) > 4000:
                for k in list(alt_map)[:1000]:
                    alt_map.pop(k, None)

        _pic = self._pick_cover(data)
        video = {
            'vod_id': data['vod_id'],
            'vod_name': data['vod_name'],
            'vod_pic': _pic,
            'vod_remarks': data['vod_remarks'],
            'vod_year': data['vod_year'],
            'vod_area': data['vod_area'],
            'vod_actor': data['vod_actor'],
            'vod_director': data['vod_director'],
            'vod_content': data['vod_content'],
            'vod_play_from': '$$$'.join(play_from),
            'vod_play_url': '$$$'.join(play_urls)
        }
        return {'list': [video]}

    def _hg_try(self, host, did, ep):
        if _hg_requests is None:
            return ''
        host = host.rstrip('/')
        try:
            r = _hg_requests.get(host + f'/video/{did}/', headers={
                'User-Agent': _HG_UA,
                'Referer': host + '/',
            }, timeout=3, verify=False)
            if r.status_code != 200 or 'videoInitialData' not in r.text:
                return ''
            m = re.search(r'<script id="videoInitialData" type="application/json">(.*?)</script>', r.text, re.S)
            if not m:
                return ''
            data = json.loads(m.group(1))
            url = str(data.get('videoSrc') or '')
            eps = data.get('epPlaySrcs') or {}
            if not url and isinstance(eps, dict):
                url = str(eps.get(str(ep)) or eps.get(str(data.get('ep'))) or next((v for v in eps.values() if v), ''))
            url = url.replace('\\u0026', '&').replace('&amp;', '&').strip()
            if url.startswith('//'):
                url = 'https:' + url
            if url.startswith('http') and re.search(r'\.(m3u8|mp4)', url):
                return url
        except Exception:
            pass
        return ''

    def _resolve_huangguo_web(self, vid):
        """参考 Web 源：从 videoInitialData / epPlaySrcs 取黄果原站真实播放地址。"""
        m = re.match(r'^(\d+)(?:@(\d+))?$', str(vid or '').strip())
        if not m or _hg_requests is None:
            return ''
        did, ep = m.group(1), int(m.group(2) or 1)
        now = time.time()
        cache = getattr(self, '_hg_url_cache', None)
        if not isinstance(cache, dict):
            cache = {}
            self._hg_url_cache = cache
        if vid in cache:
            return cache[vid]
        # 原站整体不可用时，5 分钟内不再重复探测，避免每次播放都等待超时
        if now < getattr(self, '_hg_skip_until', 0):
            return ''
        try:
            ex = concurrent.futures.ThreadPoolExecutor(max_workers=len(_HG_HOSTS))
            futs = [ex.submit(self._hg_try, h, did, ep) for h in _HG_HOSTS]
            try:
                for f in concurrent.futures.as_completed(futs, timeout=5):
                    try:
                        u = f.result()
                    except Exception:
                        u = ''
                    if u:
                        if len(cache) > 200:
                            cache.clear()
                        cache[vid] = u
                        return u
            finally:
                ex.shutdown(wait=False)
        except Exception:
            pass
        self._hg_skip_until = now + 300
        return ''

    def playerContent(self, flag, id, vipflags):
        play_from, raw_url = id.split(',', 1)
        url, headers, jx_type, jx_key = '', {}, '', ''

        # 处理 MacCMS 常见的 url 编码或 Base64 加密
        try:
            if '%' in raw_url and not raw_url.startswith('http'):
                raw_url = unquote(raw_url)
            if not raw_url.startswith('http') and re.match(r'^[A-Za-z0-9+/=]+$', raw_url):
                decoded = base64.b64decode(raw_url).decode('utf-8')
                raw_url = unquote(decoded)
        except Exception:
            pass

        # 黄果原站优先：部分网络可直连 huangguoai.com，直接取 videoInitialData 里的地址；
        # 原站不可用时才走后面的同剧兜底。
        if play_from in ('nnzy9', 'nnzy8', 'nnzy10'):
            try:
                hg_url = self._resolve_huangguo_web(raw_url)
                if hg_url:
                    return {'jx': '0', 'parse': '0', 'url': hg_url,
                            'header': {'User-Agent': _HG_UA}}
            except Exception:
                pass

        # 黄果/禁果原站不可用：有同剧备选集就直接切，没有则返回空，
        # 不再落到 src12 把同一个 file 当成别的集/别的剧。
        if play_from in ('nnzy9', 'nnzy8'):
            alt = (getattr(self, '_alt_play', None) or {}).get(str(raw_url).strip())
            if alt and not alt.startswith(play_from + ','):
                return self.playerContent(flag, alt, vipflags)
            return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}

        # ========== 专用线路：短剧 / 滴滴 / 吃瓜 ==========
        if play_from in ('djzy', 'bddj', 'qmdj', 'hmjc'):
            try:
                # dj.php 只回加密串，但 key 就是请求路径，解密后能直接拿到 keymp4 地址。
                # 先把 dj.php 候选跑一遍（通常 1 秒内命中），再退回到悟空系/短ID 兜底。
                apis = []
                parser = next((p for p in (self.parser or []) if p.get('player_id') == play_from), None)
                if parser and parser.get('url') and '154.8.141.13' not in parser['url']:
                    apis.append(parser['url'])
                # 新版 App 内置的入口 + 同路径换主机，一路试过去
                for cand in self._player_candidates(play_from):
                    if cand not in apis:
                        apis.append(cand)
                fallback_api = 'http://82.156.24.206:12345/jx/dj.php?url=%s'
                if fallback_api not in apis:
                    apis.append(fallback_api)
                for api in apis:
                    try:
                        api_url = api.replace('%s', raw_url)
                        _txt = self.fetch(api_url, headers={'User-Agent': 'Mozi', 'Accept': '*/*'}, verify=False).text
                        response = self._load_api_json(_txt, api_url)
                    except Exception:
                        continue
                    if not isinstance(response, dict):
                        continue
                    url = (response.get('url') or '').replace('\\/', '/')
                    jx_type = str(response.get('type') or '')
                    jx_key = str(response.get('key') or '')
                    if not url:
                        continue
                    if jx_type.lower() == 'keymp4':
                        proxy_url = self._km_proxy_url(url, jx_key)
                        if proxy_url:
                            return {
                                'jx': '0', 'parse': '0', 'url': proxy_url,
                                'header': {
                                    'User-Agent': 'Mozi',
                                    'accept-encoding': 'identity',
                                    'Connection': 'Keep-Alive',
                                },
                            }
                        return {
                            'jx': '0', 'parse': '0', 'url': url,
                            'header': {'User-Agent': 'Mozi', 'accept-encoding': 'identity'},
                        }
                    # 非 keymp4 直链：合并服务端返回的 headers
                    dj_hdrs = self.play_headers.copy()
                    for line in (response.get('headers') or '').splitlines():
                        if ':' in line:
                            k, v = line.split(':', 1)
                            dj_hdrs[k.strip()] = v.strip()
                    return {'jx': '0', 'parse': '0', 'url': url, 'header': dj_hdrs}
                # dj.php 全部候选都没命中：再试短ID/悟空系
                hit = self._resolve_short_by_id(raw_url)
                if hit:
                    return {'jx': '0', 'parse': '0', 'url': hit['url'], 'header': hit['headers']}
                # 循环外再兜一次悟空系（parser 里没配 madou/pp/dle/thzy 时也能尝试）
                wk = self._resolve_wukong_id(raw_url)
                if wk:
                    return {'jx': '0', 'parse': '0', 'url': wk, 'header': self.play_headers}
                # 这里不 return：继续往下走通用解析链（parser/src*/qlplayer），
                # 避免一次没命中就把后面所有兜底都掐断。
            except Exception:
                pass

        if play_from == 'leidian':
            try:
                y = (self.src.get('src12') or {}).get('yUrl') or 'http://116.211.150.40:856/mg/jx.php?id='
                _r = self.fetch(y + raw_url, headers={'User-Agent': 'okhttp/4.9.0', 'Connection': 'Keep-Alive'}, verify=False)
                j = self._load_api_json(_r.text, y + raw_url)
                u = (j.get('url') or '').replace('\\/', '/')
                if u.startswith('http'):
                    # 解析服务端返回的 headers（如 referer:http://www.m3u8.com）
                    resp_headers = {}
                    for line in (j.get('headers') or '').splitlines():
                        if ':' in line:
                            k, v = line.split(':', 1)
                            resp_headers[k.strip()] = v.strip()
                    # 滴滴 m3u8 服务器校验 referer，必须用服务端返回的 referer
                    play_hdr = {
                        'User-Agent': resp_headers.get('User-Agent', 'Mozilla/5.0 (Linux; Android 12) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36'),
                        'Connection': 'Keep-Alive',
                        'Accept': '*/*',
                    }
                    if resp_headers.get('referer'):
                        play_hdr['Referer'] = resp_headers['referer']
                    elif resp_headers.get('Referer'):
                        play_hdr['Referer'] = resp_headers['Referer']
                    # 多线程预热：后台拉 KEY + 前几个 TS，减少起播等待
                    try:
                        self._didi_warm(u)
                    except Exception:
                        pass
                    # 直出 m3u8（少一跳代理，PeekPro 起播更快）
                    return {
                        'jx': '0',
                        'parse': '0',
                        'url': u,
                        'header': play_hdr,
                    }
            except Exception:
                pass

        # madou(悟空视频) 与吃瓜(cg/_51cg) 都走 _resolve_chigua：
        # 51cg ID 由吃瓜接口解析；纯数字 ID 时再走 _resolve_wukong_id 的悟空备选解析。
        is_chigua = bool(re.search(r'51cg|/cg/|cg\.php', str(raw_url)))
        if play_from == 'madou' or is_chigua:
            u = ''
            try:
                u = self._resolve_chigua(raw_url)
            except Exception:
                u = ''
            if not u and play_from == 'madou':
                try:
                    u = self._resolve_wukong_id(raw_url)
                except Exception:
                    u = ''
            if u and self._is_real_play_url(u):
                # madou/吃瓜的 m3u8 可能引用已下线的 CDN 节点(tp1/tp9/tp10)，
                # 改写为可用节点后以 data URI 返回
                u = self._fix_m3u8_dead_cdn(u)
                return {
                    'jx': '0',
                    'parse': '0',
                    'url': u,
                    'header': {
                        'User-Agent': 'Mozi',
                        'Connection': 'Keep-Alive',
                        'Referer': 'http://116.211.150.40/',
                    },
                }
            # 纯吃瓜：不再回落，避免返回 yhanwnftm 中间页
            if is_chigua and play_from != 'madou':
                return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}
            # madou：解析失败时回落到下方通用解析器链（不 return）

        # 线路专用解析：解析失败时宁可返回空，也不能落到通用链串到别的剧
        # 壳传给 playerContent 的是线路显示名（臻享线路），player_id 是 shizi，两种都要认
        if play_from in ('shizi', '臻享线路') or str(play_from).startswith('臻享'):
            res = self._resolve_shizi(raw_url)
            if res.get('url'):
                u = res['url']
                # 分片带 #media.ts 伪后缀、或 EXT-X-MAP 为相对地址时，改走本地代理重写清单
                pu = self._shizi_m3u8_proxy_url(u) if self._shizi_need_proxy(u) else ''
                return {'jx': '0', 'parse': '0', 'url': pu or u,
                        'header': res.get('headers') or self.play_headers}
            return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}

        if play_from == 'newxc':
            try:
                res = self.src1('xm3u8', raw_url)
            except Exception:
                res = {}
            if isinstance(res, dict) and res.get('url'):
                return {'jx': '0', 'parse': '0', 'url': res['url'],
                        'header': res.get('headers') or self.play_headers}
            return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}

        if play_from == 'hema':
            res = self.src2(raw_url)
            if not isinstance(res, dict):
                return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}
            url, headers = res['url'], res.get('headers', {})
            if not url or url == 'check_page':
                res2 = self.src3_parse(raw_url)
                if isinstance(res2, dict) and res2.get('url'):
                    url = res2['url']
                    merged = self.play_headers.copy()
                    merged.update(res2.get('headers') or {})
                    headers = merged
        elif play_from in ('xm3u8', 'xiaocao'):
            res = self.src1(play_from, raw_url)
            if not isinstance(res, dict):
                return {'jx': '0', 'parse': '0', 'url': '', 'header': self.play_headers}
            url, headers = res['url'], res.get('headers', {})
            # 专用 App 接口失效（空地址 / 需验证页）时，走通用短剧解析兜底
            if not url or url == 'check_page':
                res2 = self.src3_parse(raw_url)
                if isinstance(res2, dict) and res2.get('url'):
                    url = res2['url']
                    merged = self.play_headers.copy()
                    merged.update(res2.get('headers') or {})
                    headers = merged
        else:
            is_direct_video = re.search(r'\.(m3u8|mp4|mkv|flv|avi|mov|wmv|webm)(\?.*)?$', raw_url, re.I)

            if is_direct_video:
                url = raw_url
                headers = self.play_headers
            else:
                parser = next((p for p in self.parser if p['player_id'] == play_from), None)
                if parser and parser.get('url'):
                    try:
                        headers = {item["key"]: item["value"] for item in parser.get('headers', [])}
                        no_parse_rule = parser.get('no_parse_rule')
                        # 已下线的解析主机直接跳过，避免播放器长时间等待超时
                        dead_parser_host = any(h in parser['url'] for h in ('154.8.141.13',))
                        if not dead_parser_host and not (no_parse_rule and any(rule in raw_url for rule in no_parse_rule.split(','))):
                            if 'jz2' in parser['url'] or 'jz3' in parser['url'] or '高端' in parser.get('player_name', '') or play_from == 'yynb':
                                api_url = parser['url'].split('?')[0]
                                payload = {"nndata": raw_url}
                                b64_data = base64.b64encode(json.dumps(payload).encode('utf-8')).decode('utf-8')
                                post_headers = self.headers.copy()
                                post_headers['Content-Type'] = 'application/json; charset=UTF-8'
                                response = self.post(api_url, data=b64_data, headers=post_headers, verify=False).json()
                                url = (response.get('url') or '').replace('\\/', '/')
                                jx_headers = response.get('headers', '')
                                jx_type = str(response.get('type') or '')
                                jx_key = str(response.get('key') or '')
                            else:
                                api_url = parser['url'].replace('%s', raw_url)
                                _r = self.fetch(api_url, headers={'User-Agent': 'Mozi', 'Accept': '*/*'}, verify=False)
                                response = self._load_api_json(_r.text, api_url)
                                url = (response.get('url') or '').replace('\\/', '/')
                                jx_headers = response.get('headers', '')
                                jx_type = str(response.get('type') or '')
                                jx_key = str(response.get('key') or '')

                            if jx_headers and isinstance(jx_headers, str):
                                merged = self.play_headers.copy()
                                for line in jx_headers.splitlines():
                                    if ':' in line:
                                        key, val = line.split(':', 1)
                                        merged[key.strip()] = val.strip()
                                headers = merged
                    except Exception:
                        url = ''

                # parser.url 为空（如 paopao/leidian）或解析失败：走 src* 解析链
                if not url:
                    res = self.src3_parse(raw_url)
                    if isinstance(res, dict) and res.get('url'):
                        url = res['url']
                        merged = self.play_headers.copy()
                        merged.update(res.get('headers') or {})
                        headers = merged

                if not url and raw_url.startswith('http'):
                    try:
                        parser_url = f"https://svip.qlplayer.cyou/?url={quote(raw_url)}"
                        parser_res = self.fetch(parser_url, headers=self.headers, verify=False).text
                        token_match = re.search(r'apiToken:\s*"([^"]+)"', parser_res)
                        if token_match:
                            api_token = token_match.group(1)
                            resolve_url = f"https://svip.qlplayer.cyou/api/resolve.php?token={quote(api_token)}"
                            _r = self.fetch(resolve_url, headers=self.headers, verify=False)
                            resolve_res = self._load_api_json(_r.text, resolve_url)
                            if resolve_res.get('code') == 200 and resolve_res.get('url'):
                                url = resolve_res.get('url').replace('\\/', '/')
                                headers = self.play_headers
                    except Exception:
                        pass

                if not url:
                    res = self.src3_parse(raw_url)
                    if isinstance(res, dict) and res.get('url'):
                        url = res['url']
                        merged = self.play_headers.copy()
                        merged.update(res.get('headers') or {})
                        headers = merged

                if not url:
                    url = self.parse_any_parser(raw_url)
                    if url:
                        headers = self.play_headers

        # keymp4：CENC / XOR 加密，必须走本地代理解密
        if str(jx_type).lower() == 'keymp4' and url:
            url = url.replace('\\/', '/')
            proxy_url = self._km_proxy_url(url, jx_key)
            if proxy_url:
                return {
                    'jx': '0',
                    'parse': '0',
                    'url': proxy_url,
                    'header': {
                        'User-Agent': 'Mozi',
                        'Connection': 'Keep-Alive',
                        'accept-encoding': 'identity',
                    },
                }
            return {
                'jx': '0',
                'parse': '0',
                'url': url,
                'header': {'User-Agent': 'Mozi', 'accept-encoding': 'identity'},
            }

        # 最终校验：禁止中间页进入播放器
        if url and not self._is_real_play_url(url):
            # 再给吃瓜一次机会
            if '_51cg' in str(id) or (play_from != 'madou' and 'cg' in str(play_from)):
                try:
                    url = self._resolve_chigua(raw_url) or ''
                except Exception:
                    url = ''
            if url and not self._is_real_play_url(url):
                url = ''

        # 黄果/禁果/瓜田(nnzy*) 上游失效时，改用同一剧集里可用的其它线路同集地址
        if not url and play_from.startswith('nnzy'):
            alt = (getattr(self, '_alt_play', None) or {}).get(str(raw_url).strip())
            if alt and not alt.startswith(play_from + ','):
                return self.playerContent(flag, alt, vipflags)

        # 部分源站直链 URL 不带扩展名，TVBox isVideoFormat 校验会拒绝，
        # 补 .mp4 查询后缀以通过校验（源站忽略未知 query 参数）。
        # 【修复】通用兜底：`数字@集号` 这种短剧 ID 不管线路名是什么，
        # 都再走一次悟空系解析（thz/dlejx），避免线路名不在 djzy/bddj/qmdj/hmjc 里就全空。
        if not url and re.match(r'^\d{4,}@\d+$', str(raw_url or '').strip()):
            hit = self._resolve_short_by_id(raw_url)
            if hit:
                return {'jx': '0', 'parse': '0', 'url': hit['url'], 'header': hit['headers']}

        if url and not re.search(r'\.(m3u8|mp4|flv|mkv|avi|mov|wmv|webm)', url, re.I):
            url += ('&' if '?' in url else '?') + '.mp4'

        return {'jx': '0', 'parse': '0', 'url': url, 'header': headers or self.play_headers}

    # ==================== 占位封面（源站 aigc_biz_no_login 占位图） ====================
    # 传媒/吃瓜/福利/午夜/AI短剧/滴滴 这些分类，源站统一返回
    # img.alicdn.com/.../aigc_biz_no_login.png，12 部片同一张"未登录"图，
    # 看起来就是"没图"。这里按片名哈希生成不同颜色的纯色封面，走本地代理输出。
    # 源站会把占位图、甚至播放地址塞进 vod_pic（吃瓜分类就是：
    # vod_pic 直接是 .../video/m3u8/xxx.m3u8），这些都不能当封面。
    # 只认“占位图标记”，不要按路径猜：传媒分类的真封面是
    # https://www.hsck.com/video/m3u8/2026/12/08/xxx.jpg —— 路径里带 m3u8 但它是 .jpg 真图，
    # 之前用 '/video/m3u8' 当关键字把它整片误伤成了本地渐变图。
    # 注意：img.alicdn.com 的路径里带 aigc_biz_no_login 不是占位图！
    # 实测 8 条全部是 540x800 上下的真海报，MD5 各异、尺寸各异，
    # 那个片段只是阿里图床的业务标记。之前把它当占位图过滤，整套真封面被误伤成色块。
    _COVER_BAD = ('placeholder.com', 'default.jpg', '/no_pic.', 'nopic.')

    # ==================== 封面域名修复（抓包逐字符比对 + 逆向 App 确认） ====================
    # 源站 /list 下发的 vod_pic 用的是"逻辑域名"，App 内部再换成真实 CDN 并（部分）解密。
    # 逻辑域名在普通网络里都不可用，直接交给 TVBox 就是白块：
    #   www.xjimg.com  NXDOMAIN          www.mgsp.com  NXDOMAIN
    #   www.dle.com    ConnectionError   www.hgai.com  返回停放页 HTML
    #   www.hsck.com   HTTP 200 但内容是 HTML，HTTPS 连不上
    #   www.ppcg.com   404                www.91gc.com  返回 HTML，路径还是 post.jpg.js
    # 具体怎么换、要不要解密，见下面的 _PIMG_RULES。
    _COVER_DEAD_HOSTS = ('www.hsck.com', 'www.ppcg.com', 'www.91gc.com')

    # 已经确认可直连、且是真图的图床：不要动它们。
    _COVER_LIVE_HOSTS = ('p3-novel.byteimg.com', 'v-huya-img2.msstatic.com',
                         'yanxuan.nosdn.127.net', 'p15.xjqxw.com', 'p16.xjqxw.com',
                         'p1.xjqxw.com')

    # ==================== 加密封面规则（逆向 App 得到，实测全部可解） ====================
    # 来源：APK com.qingbian.jz v1.7.0 中
    #   n4.e.h(byte[], path, rule)                —— 解密实现
    #   a5.a.n0() -> @f9.f("images/poster-rules") —— 规则下发接口
    # 规则由 GET /images/poster-rules?version=xx 下发（version 为 64 位 SHA-256），
    # data = {version, changed, rules:[{marker, origin, mode, key, iv, user_agent}]}，
    # marker 就是 /list 里 vod_pic 的"逻辑域名"，origin 是真实取图域名。
    # 五种 mode 与 App 内实现一一对应：
    #   rewrite_only     : 只把域名换成 origin，内容本来就是明文图
    #   xor_100          : 前 100 字节与 key 循环异或
    #   aes_raw          : AES/CBC/PKCS5Padding 解密，key/iv 为 UTF-8 字符串
    #   aes_base64       : AES/CBC 解密后再 Base64 解码
    #   aes_filename_md5 : key = iv = md5(文件名去掉扩展名)
    _PIMG_RULES = {
        'www.xjimg.com': {'origin': 'https://p15.xjqxw.com', 'mode': 'rewrite_only', 'ua': '',
                         'direct': True},
        'www.ppcg.com': {'origin': 'https://pic.ollkqg.cn', 'mode': 'aes_raw',
                         'key': 'f5d965df75336270', 'iv': '97b60394abc2fbe1',
                         'ua': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                               '(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'},
        'www.91gc.com': {'origin': 'https://txyxxj1.nbzkyi.com', 'mode': 'aes_base64',
                         'key': 'gFzviOY0zOxVq1cu', 'iv': 'ZmA0Osl677UdSrl0', 'ua': ''},
        'www.hgai.com': {'origin': 'https://pic.gwvoos.com', 'mode': 'aes_raw',
                         'key': 'f5d965df75336270', 'iv': '97b60394abc2fbe1',
                         'ua': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                               '(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'},
        'www.mgsp.com': {'origin': 'https://biii.winitss.cn', 'mode': 'aes_filename_md5',
                         'ua': 'Dalvik/2.1.0'},
        'www.dle.com': {'origin': 'https://fwtnvtxbqkcr.asigoo.com', 'mode': 'xor_100',
                        'key': '2020-zq3-888',
                        'ua': 'Dalvik/2.1.0 (Linux; U; Android 10; NX659J Build/QKQ1.200405.002)'},
        'www.hsck.com': {'origin': 'https://23.225.11.173:8443', 'mode': 'rewrite_only',
                         'ua': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                               '(KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36 Edg/142.0.0.0'},
    }

    # 规则会随服务端版本变化，可选从 /images/poster-rules 刷新（失败就用内置表）
    PIMG_REFRESH = True
    _pimg_cache = {}
    _pimg_rule_ts = 0

    # 逐条网络校验：默认关闭，列表页 12 条逐条探测会拖慢 TVBox。
    # 需要"宁可无图也不要 404 图"时打开。
    COVER_PROBE = False
    _cover_probe_cache = {}

    @staticmethod
    def _solid_png(w=200, h=300, rgb=(80, 80, 80)):
        import zlib, struct
        raw = b''.join(b'\x00' + bytes(rgb) * w for _ in range(h))

        def chunk(t, d):
            c = struct.pack('>I', len(d)) + t + d
            return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
                + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

    def _gradient_png(self, name, w=180, h=240):
        """海报感封面：斜向渐变 + 左上光斑 + 暗角 + 底部色带 + 顶部亮条。

        纯标准库（zlib+struct）手工拼 PNG，不依赖 Pillow，
        因为 TVBox 里的 Python 环境通常只有标准库和 requests。
        """
        import zlib, struct
        r, g, b = self._cover_rgb(name)
        h2, w2 = float(h), float(w)
        band_y = h * 0.74
        glow_x, glow_y = w * 0.28, h * 0.22
        rows = []
        for y in range(h):
            fy = y / h2
            row = bytearray()
            for x in range(w):
                fx = x / w2
                # 对角线主渐变：左上亮 -> 右下暗
                k = 1.05 - 0.75 * (0.5 * fx + 0.5 * fy)
                # 左上光斑
                dx = (x - glow_x) / (w * 0.55)
                dy = (y - glow_y) / (h * 0.45)
                d = dx * dx + dy * dy
                if d < 1.0:
                    k += 0.30 * (1.0 - d)
                # 暗角
                if fx > 0.85 or fy > 0.85:
                    k -= 0.18 * max(fx - 0.85, fy - 0.85) * 3.0
                # 顶部亮条 / 底部色带
                if y < h * 0.05:
                    k += 0.18
                elif y > band_y:
                    k *= 0.42
                # 斜向细条纹 + 确定性噪点：打散大色块感，列表里更像一张图
                if ((x + y) // 9) % 2 == 0:
                    k *= 1.05
                nz = ((x * 1315423911) ^ (y * 2654435761)) & 0xFF
                k += (nz - 128) / 128.0 * 0.035
                if k < 0.05:
                    k = 0.05
                elif k > 1.35:
                    k = 1.35
                row.append(min(255, int(r * k)))
                row.append(min(255, int(g * k)))
                row.append(min(255, int(b * k)))
            rows.append(b'\x00' + bytes(row))
        raw = b''.join(rows)

        def chunk(t, d):
            c = struct.pack('>I', len(d)) + t + d
            return c + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
        ihdr = struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)
        return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', ihdr)
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))

    def _cover_rgb(self, name):
        h = hashlib.md5(str(name or 'x').encode('utf-8')).hexdigest()
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        # 提高亮度与饱和度，避免出现近黑块
        r, g, b = (r + 160) // 2, (g + 160) // 2, (b + 160) // 2
        return r, g, b

    def _need_fake_cover(self, pic):
        u = str(pic or '').strip()
        if not u:
            return True
        if any(x in u for x in self._COVER_BAD):
            return True
        # 只有真正的播放地址才判无效（按最后一段后缀，不看中间路径）
        # 注意 .js 不在这里判：91gc 的真图路径就是 xxx/post.jpg.js，解密后是正常 jpg，
        # 那条由 _cover_fix_url 里"无规则才拦"的逻辑处理。
        try:
            tail = u.lower().split('?')[0].split('#')[0]
            if tail.endswith(('.m3u8', '.mp4', '.flv', '.ts')):
                return True
        except Exception:
            pass
        return False

    @staticmethod
    def _cover_split(url):
        """把 URL 拆成 (scheme, host, path+query)，解析失败返回 None。"""
        try:
            m = re.match(r'^(https?)://([^/]+)(/.*)?$', str(url or '').strip(), re.I)
            if not m:
                return None
            host = m.group(2).split(':')[0].lower()
            rest = m.group(3) or '/'
            if not rest.startswith('/'):
                rest = '/' + rest
            return m.group(1).lower(), host, rest
        except Exception:
            return None

    def _cover_fix_url(self, pic, name=''):
        """把源站"逻辑域名"换成能出图的地址；修不出来返回 None（走本地封面）。

        xjimg/hsck 是 rewrite_only：只换域名，内容本身就是明文图。
        其余五个域名是加密图，必须交给本地代理就地解密，直接把 URL 丢给
        TVBox 只会白块（App 里是靠 n4.e.h 解密后才喂给 Glide 的）。
        """
        u = str(pic or '').strip()
        if not u or self._need_fake_cover(u):
            return None
        sp = self._cover_split(u)
        if not sp:
            return None
        scheme, host, rest = sp

        rule = self._PIMG_RULES.get(host)
        if rule:
            if rule.get('mode') == 'rewrite_only' and rule.get('direct'):
                return rule['origin'].rstrip('/') + rest
            return self._pimg_url(u, host, name)

        if any(h in host for h in self._COVER_DEAD_HOSTS):
            return None
        # 没命中解密规则时，xxx.jpg.js 这类包装路径拿不到真图，直接本地封面
        if u.lower().split('?')[0].split('#')[0].endswith('.js'):
            return None
        # 源站直接下发加密 CDN 的地址时，没有 marker 就无法确定用哪套密钥，
        # 直连只会白块，这里直接放弃改用本地封面。
        for r in self._PIMG_RULES.values():
            if host == self._cover_split(r['origin'] + '/')[1]:
                return None
        if any(host == h or host.endswith('.' + h) for h in self._COVER_LIVE_HOSTS):
            return u
        if self.COVER_PROBE:
            return u if self._cover_probe(u) else None
        return u

    def _pimg_url(self, raw_url, marker, name=''):
        """生成"本地代理解密图"地址：TVBox 请求它，代理取图解密后回图。"""
        try:
            base = self.getProxyUrl(True)
        except Exception:
            base = ''
        if not base:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        joiner = '?' if '?' not in base else ('', '&')[not base.endswith(('?', '&'))]
        return '%s%stype=pimg&m=%s&u=%s&n=%s&v=1' % (
            base, joiner, quote(str(marker or ''), safe=''),
            quote(str(raw_url or ''), safe=''), quote(str(name or '')[:24], safe=''))

    # ---------------- 加密封面：下载 + 解密 ----------------

    _PIMG_MAX = 8 * 1024 * 1024     # App 自身的上限就是 8 MiB

    @staticmethod
    def _img_magic(b):
        if not b:
            return ''
        if b[:3] == b'\xff\xd8\xff':
            return 'image/jpeg'
        if b[:4] == b'\x89PNG':
            return 'image/png'
        if b[:4] in (b'GIF8',):
            return 'image/gif'
        if b[:4] == b'RIFF' and b[8:12] == b'WEBP':
            return 'image/webp'
        if b[:2] == b'BM':
            return 'image/bmp'
        if b[4:8] == b'ftyp' and b[8:12] in (b'avif', b'avis'):
            return 'image/avif'
        return ''

    def _pimg_decode(self, raw, path, rule):
        """按规则解密，等价于 App 里的 n4.e.h()。"""
        if self._img_magic(raw):
            return raw                       # 本来就是明文图
        mode = rule.get('mode') or ''
        key = str(rule.get('key') or '').encode('utf-8')
        if mode == 'rewrite_only':
            return raw
        if mode == 'xor_100':
            if not key:
                raise ValueError('empty xor key')
            b = bytearray(raw)
            for i in range(min(100, len(b))):
                b[i] ^= key[i % len(key)]
            return bytes(b)
        if mode == 'aes_filename_md5':
            fn = path.rsplit('/', 1)[-1]
            if '.' in fn:
                fn = fn[:fn.rfind('.')]
            if not fn:
                raise ValueError('empty filename')
            key = iv = hashlib.md5(fn.encode('utf-8')).digest()
        else:
            iv = str(rule.get('iv') or '').encode('utf-8')
        if not key or len(key) not in (16, 24, 32):
            raise ValueError('bad aes key len')
        if len(iv) != 16:
            raise ValueError('bad iv len')
        out = AES.new(key, AES.MODE_CBC, iv).decrypt(raw)
        try:
            out = unpad(out, 16)
        except Exception:
            pass
        if mode == 'aes_base64':
            out = base64.b64decode(out)
        return out

    def _pimg_refresh_rules(self):
        """从 /images/poster-rules 拉最新规则（1 小时一次，失败就用内置表）。"""
        if not self.PIMG_REFRESH:
            return
        now = time.time()
        if now - self._pimg_rule_ts < 3600:
            return
        self._pimg_rule_ts = now
        try:
            path = '/images/poster-rules'
            r = self._safe_fetch(self.host + path, headers=self.headers, timeout=8)
            data = json.loads(self.decrypt(getattr(r, 'text', '') or '', path)).get('data') or {}
            rules = data.get('rules') or []
            got = 0
            for it in rules:
                if not isinstance(it, dict):
                    continue
                marker = str(it.get('marker') or '').strip().lower()
                origin = str(it.get('origin') or '').strip()
                mode = str(it.get('mode') or '').strip()
                if not marker or not origin or not mode:
                    continue
                self._PIMG_RULES[marker] = {
                    'origin': origin, 'mode': mode,
                    'key': str(it.get('key') or ''), 'iv': str(it.get('iv') or ''),
                    'ua': str(it.get('user_agent') or ''),
                }
                got += 1
            if got:
                self._pimg_cache.clear()
        except Exception:
            pass

    def _pimg_proxy(self, params):
        """本地代理：取加密图 -> 按规则解密 -> 直接吐图片字节。"""
        raw_url = unquote(params.get('u') or '')
        marker = unquote(params.get('m') or '')
        name = unquote(params.get('n') or '')
        hit = self._pimg_cache.get(raw_url)
        if hit:
            return [200, hit[0], hit[1]]

        self._pimg_refresh_rules()
        rule = self._PIMG_RULES.get(marker) or self._PIMG_RULES.get(marker.lower())
        if not rule:
            return [200, 'image/png', self._gradient_png(name)]

        sp = self._cover_split(raw_url)
        if not sp:
            return [200, 'image/png', self._gradient_png(name)]
        path = sp[2]
        url = rule['origin'].rstrip('/') + path
        headers = {'User-Agent': rule.get('ua') or 'Mozilla/5.0',
                   'Accept': 'image/*,*/*'}
        try:
            r = self._safe_fetch(url, headers=headers, timeout=15)
            raw = getattr(r, 'content', b'') or b''
            if len(raw) > self._PIMG_MAX:
                raise ValueError('too large')
            img = self._pimg_decode(raw, path, rule)
            mime = self._img_magic(img)
            if not mime:
                raise ValueError('not an image')
        except Exception:
            # 解密失败也要有图可看，退回本地渐变封面（按片名取色）
            return [200, 'image/png', self._gradient_png(name or raw_url[-16:])]

        if len(self._pimg_cache) > 60:
            self._pimg_cache.clear()
        self._pimg_cache[raw_url] = (mime, img)
        return [200, mime, img]

    def _cover_probe(self, url, timeout=2.0):
        """轻量校验图片是否真能取到（带进程内缓存），COVER_PROBE=True 时才用。"""
        cache = self._cover_probe_cache
        hit = cache.get(url)
        if hit is not None and time.time() - hit[1] < 900:
            return hit[0]
        ok = False
        try:
            r = self._safe_fetch(url, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'image/*,*/*'},
                                 timeout=timeout)
            code = getattr(r, 'status_code', 0) or 0
            ok = code == 200
            if ok:
                buf = getattr(r, 'content', b'') or b''
                ok = buf[:3] == b'\xff\xd8\xff' or buf[:4] == b'\x89PNG' or buf[:4] == b'GIF8' \
                    or buf[8:12] == b'WEBP'
        except Exception:
            ok = False
        if len(cache) > 800:
            cache.clear()
        cache[url] = (ok, time.time())
        return ok

    def _pick_cover(self, item):
        """封面优先级：解密代理 / 换域名后的 vod_pic → slide → thumb → 豆瓣海报 → 本地渐变。

        改动要点（修复"分类无封面图"）：
          * www.xjimg.com / www.hsck.com 是 rewrite_only，换域名后就是明文图；
          * www.hgai.com / www.ppcg.com / www.91gc.com / www.mgsp.com / www.dle.com
            的 CDN 上存的是加密字节，统一走本地代理 type=pimg 就地解密；
          * 电影/剧集/综艺/动漫这四类源站只给 img.alicdn.com 占位图，
            源站和 App 都没有真封面，改用豆瓣海报补（本地代理带 Referer 取图）；
          * 兜底仍是本地渐变封面，保证列表不白图。
        """
        name = item.get('vod_name') or ''
        for key in ('vod_pic', 'vod_pic_slide', 'vod_pic_thumb'):
            v = str(item.get(key) or '').strip()
            if not v or self._need_fake_cover(v):
                continue
            fixed = self._cover_fix_url(v, name)
            if fixed:
                return fixed
        return self._cover_url(name)

    # ---------------- 豆瓣海报补图（电影/剧集/综艺/动漫） ----------------

    POSTER_SEARCH = False   # 阿里图床本身就是真海报，默认不用豆瓣
    _poster_cache = {}

    # 豆瓣检索吃"干净片名"，带"第二季/Part2"这类后缀基本搜不到
    _SEASON_RE = re.compile(
        r'(\s*第\s*[0-9一二三四五六七八九十百]+\s*[季部集期]'
        r'|\s*season\s*\d+|\s*part\s*\d+|\s*[（(]\s*\d+\s*[)）]'
        r'|\s*[0-9]+\s*[季部]\s*$|\s*[IVX]{1,4}\s*$)', re.I)

    @classmethod
    def _poster_clean(cls, name):
        s = str(name or '').strip()
        s = s.replace('·', ' ').replace('：', ' ').replace(':', ' ')
        for _ in range(3):
            s2 = cls._SEASON_RE.sub('', s).strip()
            if s2 == s:
                break
            s = s2
        return re.sub(r'\s{2,}', ' ', s).strip()

    def _poster_one(self, name, year=''):
        """按片名取豆瓣海报，返回本地代理地址（带 Referer 才能过 418）。"""
        if not self.POSTER_SEARCH or not name:
            return ''
        raw = str(name).strip()
        key = raw.lower()
        hit = self._poster_cache.get(key)
        if hit is not None:
            return hit or ''

        cands = []
        clean = self._poster_clean(raw)
        for q in (raw, clean, clean + ' 电视剧', clean + ' 电影'):
            q = str(q).strip()
            if q and q not in cands:
                cands.append(q)

        found = ''
        for q in cands:
            try:
                r = self._safe_fetch(
                    'https://movie.douban.com/j/subject_suggest?q=' + quote(q, safe=''),
                    headers={'User-Agent': self._POSTER_UA,
                             'Referer': 'https://movie.douban.com/'},
                    timeout=4)
                arr = json.loads(getattr(r, 'text', '') or '[]')
                if not isinstance(arr, list) or not arr:
                    continue
                for it in arr[:3]:
                    img = str(it.get('img') or '').strip()
                    title = self._poster_clean(it.get('title') or '')
                    if not img or 'doubanio.com' not in img:
                        continue
                    # 片名必须对得上，宁可没图也不上错海报
                    if clean and title and title != clean:
                        if clean not in title and title not in clean:
                            continue
                    found = img
                    break
                if found:
                    break
            except Exception:
                continue
        if len(self._poster_cache) > 600:
            self._poster_cache.clear()
        self._poster_cache[key] = found
        return found

    def _poster_many(self, items):
        """列表页并发补图：一次并发查完，避免拖慢 categoryContent。"""
        if not self.POSTER_SEARCH or not items:
            return
        try:
            import concurrent.futures as _cf
        except Exception:
            return
        names = []
        for it in items:
            n = it.get('vod_name') or ''
            if n and str(n).lower() not in self._poster_cache:
                names.append(n)
        if not names:
            return
        try:
            with _cf.ThreadPoolExecutor(max_workers=6) as ex:
                list(ex.map(lambda n: self._poster_one(n), names[:24]))
        except Exception:
            pass

    _POSTER_UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36')

    def _poster_url(self, name):
        """占位图/无图条目的封面地址：取图时才去查豆瓣，列表接口零等待。"""
        try:
            base = self.getProxyUrl(True)
        except Exception:
            base = ''
        if not base:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        joiner = '?' if '?' not in base else ('', '&')[not base.endswith(('?', '&'))]
        return '%s%stype=poster&n=%s' % (base, joiner, quote(str(name or ''), safe=''))

    def _poster_proxy(self, params):
        """懒加载封面：查豆瓣海报 -> 带 Referer 取图；查不到就本地渐变。"""
        name = unquote(params.get('n') or '')
        ck = 'p:' + name
        hit = self._poster_img_cache.get(ck)
        if hit:
            return [200, hit[0], hit[1]]
        img = ''
        try:
            img = self._poster_one(name)
        except Exception:
            img = ''
        if img and img.startswith('http'):
            try:
                r = self._safe_fetch(img, headers={'User-Agent': self._POSTER_UA,
                                                   'Referer': 'https://movie.douban.com/',
                                                   'Accept': 'image/*,*/*'}, timeout=8)
                body = getattr(r, 'content', b'') or b''
                mime = self._img_magic(body)
                if mime:
                    if len(self._poster_img_cache) > 80:
                        self._poster_img_cache.clear()
                    self._poster_img_cache[ck] = (mime, body)
                    return [200, mime, body]
            except Exception:
                pass
        png = self._gradient_png(name)
        if len(self._poster_img_cache) > 80:
            self._poster_img_cache.clear()
        self._poster_img_cache[ck] = ('image/png', png)
        return [200, 'image/png', png]

    def _dbimg_url(self, img, name=''):
        try:
            base = self.getProxyUrl(True)
        except Exception:
            base = ''
        if not base:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        joiner = '?' if '?' not in base else ('', '&')[not base.endswith(('?', '&'))]
        return '%s%stype=dbimg&u=%s&n=%s' % (
            base, joiner, quote(str(img), safe=''), quote(str(name or '')[:24], safe=''))

    _poster_img_cache = {}

    def _dbimg_proxy(self, params):
        """本地代理：豆瓣图床必须带 Referer，否则 418。"""
        raw_url = unquote(params.get('u') or '')
        name = unquote(params.get('n') or '')
        hit = self._poster_img_cache.get(raw_url)
        if hit:
            return [200, hit[0], hit[1]]
        if not raw_url.startswith('http'):
            return [200, 'image/png', self._gradient_png(name)]
        try:
            r = self._safe_fetch(raw_url, headers={'User-Agent': self._POSTER_UA,
                                                   'Referer': 'https://movie.douban.com/',
                                                   'Accept': 'image/*,*/*'}, timeout=10)
            img = getattr(r, 'content', b'') or b''
            mime = self._img_magic(img)
            if not mime:
                raise ValueError('not an image')
        except Exception:
            return [200, 'image/png', self._gradient_png(name)]
        if len(self._poster_img_cache) > 60:
            self._poster_img_cache.clear()
        self._poster_img_cache[raw_url] = (mime, img)
        return [200, mime, img]

    def _cover_url(self, name):
        try:
            base = self.getProxyUrl(True)
        except Exception:
            base = ''
        if not base:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        joiner = '?' if '?' not in base else ('', '&')[not base.endswith(('?', '&'))]
        return '%s%stype=cover&v=6&n=%s' % (base, joiner, quote(str(name or ''), safe=''))

    _cover_cache = {}

    def _cover_png(self, params):
        name = unquote(params.get('n') or '')
        hit = self._cover_cache.get(name)
        if hit:
            return [200, 'image/png', hit]
        try:
            png = self._gradient_png(name)
        except Exception:
            png = self._solid_png(200, 300, self._cover_rgb(name))
        if len(self._cover_cache) > 400:
            self._cover_cache.clear()
        self._cover_cache[name] = png
        return [200, 'image/png', png]

    def _safe_fetch(self, url, headers=None, timeout=None):
        """兼容不支持 timeout 关键字的 TVBox 壳：TypeError 时退回两参数调用。

        壳层的 fetch 签名各不相同，上版直接在短剧链里带 timeout，
        遇到不支持参数的壳会抛 TypeError，被 except 吞掉后整条链全灭（表现为没有播放地址）。
        """
        headers = headers or {'User-Agent': 'okhttp/4.9.0', 'Accept': '*/*'}
        if timeout:
            try:
                return self.fetch(url, headers=headers, verify=False, timeout=timeout)
            except TypeError:
                pass
        return self.fetch(url, headers=headers, verify=False)

    def _resolve_short_by_id(self, raw_url):
        """【修复】短剧兜底：从原始地址里取数字ID，走仍可用的悟空系解析。

        实测 2026-12（本机直连）：
          thz.php?id=<id>    -> 明文 m3u8（t2x.cdn2020.com，索引 200/51776B，首片 200/836KB TS 正常）
          dlejx.php?id=<id>  -> 缓存 m3u8（AES-128，带 EXT-X-KEY）
        而原来排在第一位的 dj.php 已改版：任何参数都返回一段 base64 密文而不是 JSON，
        .json() 必然抛异常，导致 djzy/bddj/qmdj/hmjc 四条短剧线全部黑屏。
        """
        raw_url = str(raw_url or '')
        ids = re.findall(r'\d{4,}', raw_url)
        if not ids:
            return None
        vid = max(ids, key=len)
        # 两个 thz 入口（91.110.167.179 / 198.16.61.170）互为备份，
        # 均取自 APK 内置 default_config.json 的 parser 列表。
        for api in ('http://91.110.167.179:856/jx/thz.php?id=%s',
                    'http://198.16.61.170:856/jx/thz.php?id=%s',
                    'http://91.110.167.179:856/jx/dlejx.php?id=%s'):
            try:
                j = self._safe_fetch(api % vid).json()
            except Exception:
                continue
            if not isinstance(j, dict):
                continue
            u = (j.get('url') or '').replace('\\/', '/')
            if not u.startswith('http'):
                continue
            # 校验这条 m3u8 真能拉到，避免解析站返回「看起来像地址」的死链导致黑屏
            try:
                probe = self._safe_fetch(u, timeout=12)
                code = getattr(probe, 'status_code', 200)
                body = getattr(probe, 'content', b'') or b''
                if code not in (200, 206) or len(body) == 0:
                    continue
            except Exception:
                continue
            return {'url': u, 'headers': {'User-Agent': 'okhttp/4.9.0', 'Accept': '*/*'}}
        return None

    def _km_proxy_url(self, media_url, key=''):
        """生成 keymp4 本地代理地址（携带接口返回的 CENC/XOR 密钥）。"""
        media_url = (media_url or '').replace('\\/', '/')
        if not media_url:
            return ''
        base = ''
        for getter in (
            lambda: self.getProxyUrl(True),
            lambda: self.getProxyUrl(),
            lambda: getattr(self, 'proxyurl', '') or '',
        ):
            try:
                base = getter() or ''
            except Exception:
                base = ''
            if base:
                break
        if not base:
            # 最后兜底：壳常见本地代理端口
            base = 'http://127.0.0.1:9978/proxy?do=py'
        if 'type=niuniukm' in base:
            proxy = base
        else:
            if '?' not in base:
                joiner = '?'
            elif base.endswith('?') or base.endswith('&'):
                joiner = ''
            else:
                joiner = '&'
            proxy = f'{base}{joiner}type=niuniukm&url={quote(media_url, safe="")}'
        if key:
            proxy += '&key=' + quote(str(key), safe='')
        return proxy

    def _didi_proxy_url(self, m3u8_url):
        base = ''
        for getter in (
            lambda: self.getProxyUrl(True),
            lambda: self.getProxyUrl(),
        ):
            try:
                base = getter() or ''
            except Exception:
                base = ''
            if base:
                break
        if not base:
            base = 'http://127.0.0.1:9978/proxy?do=py'
        if '?' not in base:
            joiner = '?'
        elif base.endswith('?') or base.endswith('&'):
            joiner = ''
        else:
            joiner = '&'
        return f'{base}{joiner}type=niuniudidi&url={quote(m3u8_url, safe="")}'

    def niuniu_didi_m3u8_proxy(self, params):
        """滴滴 m3u8 优化：KEY 改绝对路径，减少起播失败重试。"""
        try:
            url = unquote(params.get('url') or '')
            if not url:
                return [400, 'text/plain', b'missing url']
            rsp = self.fetch(url, headers={
                'User-Agent': 'Mozi',
                'Accept': '*/*',
                'Connection': 'Keep-Alive',
            }, verify=False)
            text = getattr(rsp, 'text', None) or ''
            if not text and getattr(rsp, 'content', None):
                text = rsp.content.decode('utf-8', 'ignore')
            if not text:
                return [502, 'text/plain', b'empty m3u8']
            base = url.rsplit('/', 1)[0] + '/'
            try:
                from urllib.parse import urlparse as _urlparse
                pu = _urlparse(url)
                origin = f'{pu.scheme}://{pu.netloc}'
            except Exception:
                origin = base.rstrip('/')
            out = []
            for line in text.splitlines():
                s = line.strip()
                if not s:
                    continue
                if s.startswith('#EXT-X-KEY:'):
                    def _abs(m, _origin=origin, _base=base):
                        uri = m.group(1)
                        if uri.startswith('http'):
                            return 'URI="%s"' % uri
                        if uri.startswith('/'):
                            return 'URI="%s%s"' % (_origin, uri)
                        return 'URI="%s%s"' % (_base, uri)
                    s = re.sub(r'URI="([^"]+)"', _abs, s)
                    out.append(s)
                elif s.startswith('#'):
                    out.append(s)
                else:
                    if not s.startswith('http'):
                        s = base + s
                    out.append(s)
            body = (chr(10).join(out) + chr(10)).encode('utf-8')
            return [200, 'application/vnd.apple.mpegurl', body]
        except Exception as e:
            return [500, 'text/plain', str(e).encode('utf-8', 'ignore')]

    def _didi_warm(self, m3u8_url):
        """后台多线程预热 KEY 与前几个 TS，缩短 PeekPro 起播时间。"""
        if not m3u8_url:
            return
        if not hasattr(self, '_didi_warm_set'):
            self._didi_warm_set = set()
            self._didi_warm_lock = threading.Lock()
        with self._didi_warm_lock:
            if m3u8_url in self._didi_warm_set:
                return
            self._didi_warm_set.add(m3u8_url)

        def _job():
            try:
                rsp = self.fetch(m3u8_url, headers={
                    'User-Agent': 'Mozi',
                    'Accept': '*/*',
                    'Connection': 'Keep-Alive',
                }, verify=False)
                text = getattr(rsp, 'text', None) or ''
                if not text and getattr(rsp, 'content', None):
                    text = rsp.content.decode('utf-8', 'ignore')
                if not text:
                    return
                try:
                    from urllib.parse import urlparse as _urlparse
                    pu = _urlparse(m3u8_url)
                    origin = '%s://%s' % (pu.scheme, pu.netloc)
                except Exception:
                    origin = m3u8_url.rsplit('/', 1)[0]
                urls = []
                for line in text.splitlines():
                    s = line.strip()
                    if 'URI="' in s and 'EXT-X-KEY' in s:
                        m = re.search(r'URI="([^"]+)"', s)
                        if m:
                            uri = m.group(1)
                            if uri.startswith('/'):
                                urls.append(origin + uri)
                            elif uri.startswith('http'):
                                urls.append(uri)
                    elif s.startswith('http') and ('.ts' in s or '.m4s' in s):
                        urls.append(s)
                    if len(urls) >= 6:  # KEY + 前 5 个分片
                        break

                def _pull(u):
                    try:
                        self.fetch(u, headers={
                            'User-Agent': 'Mozi',
                            'Connection': 'Keep-Alive',
                            'Accept': '*/*',
                        }, verify=False)
                    except Exception:
                        pass
                if urls:
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(urls))) as ex:
                        list(ex.map(_pull, urls))
            except Exception:
                pass

        threading.Thread(target=_job, name='didi-warm', daemon=True).start()

    def _resolve_chigua(self, raw_url):
        """吃瓜专用：只走 src4，禁止返回 yhanwnftm 中间页。"""
        raw_url = str(raw_url or '').strip()
        if not raw_url:
            return ''
        cfg4 = self.src.get('src4') or {}
        y = cfg4.get('yUrl') or 'http://116.211.150.40:5231/cg/jx.php?id='
        e_url = cfg4.get('eUrl') or 'http://116.211.150.40:5231/cg/jx2.php'
        s_url = cfg4.get('sUrl') or 'http://116.211.150.40:5231/cg/jx3.php'

        def _norm(u):
            if not u:
                return ''
            return str(u).replace(chr(92) + '/', '/').strip()

        def _clean(u):
            u = _norm(u)
            if not u.startswith('http'):
                return ''
            if 'yhanwnftm.cc' in u or '/api/videos/' in u or 'play?ep=' in u or 'douban.com' in u:
                return ''
            if '.m3u8' in u or '.mp4' in u or '/cg/m3u8/' in u or '/m3u8/' in u:
                return u
            if '116.211.150' in u and 'jx.php' not in u:
                return u
            return ''

        try:
            _r = self.fetch(y + raw_url, headers={'User-Agent': 'okhttp/4.9.0'}, verify=False)
            j = self._load_api_json(_r.text, y + raw_url)
        except Exception:
            j = None
        if not isinstance(j, dict):
            return ''

        u = _clean(j.get('url') or '')
        if u:
            return u

        body = j.get('body') or ''
        api_raw = _norm(j.get('url') or '')
        if body and api_raw.startswith('http') and str(j.get('get')) == '0':
            try:
                resp = self.post(api_raw, data=body, headers={
                    'User-Agent': 'okhttp/4.9.0',
                    'Content-Type': 'application/x-www-form-urlencoded',
                }, verify=False)
                text = getattr(resp, 'text', None) or ''
                text_n = _norm(text)
                m = re.search(r'https?://[^\s"]+\.m3u8[^\s"]*', text_n)
                if m:
                    return m.group(0)
                try:
                    dj = json.loads(text)
                except Exception:
                    dj = None
                if isinstance(dj, dict):
                    for k in ('url', 'm3u8', 'play_url', 'playUrl', 'video_url'):
                        cu = _clean(str(dj.get(k) or ''))
                        if cu:
                            return cu
                    data = dj.get('data')
                    if isinstance(data, str):
                        m = re.search(r'https?://[^\s"]+\.m3u8[^\s"]*', _norm(data))
                        if m:
                            return m.group(0)
                    if isinstance(data, dict):
                        for k in ('url', 'm3u8', 'play_url', 'video_url'):
                            cu = _clean(str(data.get(k) or ''))
                            if cu:
                                return cu
                try:
                    nndata = dj.get('data', '') if isinstance(dj, dict) else text
                    r2 = self.post(e_url, json={'nndata': nndata, 'nnid': raw_url}, headers={
                        'User-Agent': 'okhttp/4.9.0',
                        'Content-Type': 'application/json',
                    }, verify=False)
                    t2 = _norm(getattr(r2, 'text', None) or '')
                    m = re.search(r'https?://[^\s"]+\.m3u8[^\s"]*', t2)
                    if m:
                        return m.group(0)
                    try:
                        j3 = json.loads(t2)
                        cu = _clean(str(j3.get('url') or ''))
                        if cu:
                            return cu
                    except Exception:
                        pass
                except Exception:
                    pass
                try:
                    r3 = self.post(s_url, json={'nndata': nndata, 'nnid': raw_url}, headers={
                        'User-Agent': 'okhttp/4.9.0',
                        'Content-Type': 'application/json',
                    }, verify=False)
                    t3 = _norm(getattr(r3, 'text', None) or '')
                    m = re.search(r'https?://[^\s"]+\.m3u8[^\s"]*', t3)
                    if m:
                        return m.group(0)
                    try:
                        j4 = json.loads(t3)
                        cu = _clean(str(j4.get('url') or ''))
                        if cu:
                            return cu
                    except Exception:
                        pass
                except Exception:
                    pass
            except Exception:
                pass
        return ''

    def _resolve_wukong_id(self, raw_url):
        """悟空视频的数字 ID 兜底解析：遍历仍可用的悟空系解析地址。"""
        raw_url = str(raw_url or '').strip()
        if not raw_url:
            return ''
        candidates = []
        for pid in ('madou', 'pp', 'dle', 'thzy'):
            p = next((x for x in (self.parser or []) if x.get('player_id') == pid), None)
            if p and p.get('url'):
                candidates.append(p['url'])
            # 服务器下发的 parser 列表里没有它时，用新版 App 内置的入口顶上
            for cand in self._player_candidates(pid, limit=2):
                if cand not in candidates:
                    candidates.append(cand)
        candidates += [
            'http://91.110.167.179:856/jx/dlejx.php?id=%s',
            'http://91.110.167.179:856/jx/thz.php?id=%s',
        ]
        seen = set()
        for api in candidates:
            if api in seen:
                continue
            seen.add(api)
            if '154.8.141.13' in api:
                continue
            try:
                _u = api.replace('%s', raw_url)
                _r = self.fetch(_u, headers={'User-Agent': 'okhttp/4.9.0', 'Accept': '*/*'}, verify=False)
                j = self._load_api_json(_r.text, _u)
            except Exception:
                continue
            if not isinstance(j, dict):
                continue
            u = (j.get('url') or '').replace('\\/', '/')
            body = j.get('body') or ''
            if body and u.startswith('http') and str(j.get('get')) == '0':
                try:
                    r = self.post(u, data=body, headers={'User-Agent': 'okhttp/4.9.0'}, verify=False)
                    t = (getattr(r, 'text', None) or '').replace('\\/', '/')
                    m = re.search(r'https?://[^\s"]+\.(?:m3u8|mp4)[^\s"]*', t)
                    if m:
                        return m.group(0)
                    try:
                        dj = json.loads(t)
                        u = (dj.get('url') or '').replace('\\/', '/')
                    except Exception:
                        pass
                except Exception:
                    pass
            if u.startswith('http') and self._is_real_play_url(u):
                return u
        return ''

    # wvxrrip.cn 部分 CDN 节点(tp1/tp9/tp10)已下线无法解析，
    # 但 tp2~tp8 均指向同一后端且内容互通。若 m3u8 引用了失效节点，
    # 拉取 m3u8 内容改写主机名后以 data URI 返回，保证可播放。
    _DEAD_CDN = ('tp1.wvxrrip.cn', 'tp9.wvxrrip.cn', 'tp10.wvxrrip.cn')
    _LIVE_CDN = 'tp2.wvxrrip.cn'

    def _fix_m3u8_dead_cdn(self, m3u8_url):
        try:
            r = self.fetch(m3u8_url, headers={
                'User-Agent': 'Mozi',
                'Referer': 'http://116.211.150.40/',
            }, verify=False)
            text = getattr(r, 'text', None) or ''
        except Exception:
            return m3u8_url
        if not text:
            return m3u8_url
        dead = any(d in text for d in self._DEAD_CDN)
        if not dead:
            return m3u8_url
        for d in self._DEAD_CDN:
            text = text.replace(d, self._LIVE_CDN)
        b64 = base64.b64encode(text.encode('utf-8')).decode('ascii')
        return 'data:application/vnd.apple.mpegurl;base64,' + b64

    def _is_real_play_url(self, u):
        u = str(u or '')
        if not u.startswith('http'):
            return False
        # 本地代理地址本身即最终播放地址（hema/xm3u8/xiaocao 会返回 proxy?do=py）
        if 'do=py' in u or '127.0.0.1' in u or 'localhost' in u:
            return True
        if any(x in u for x in ('yhanwnftm.cc', '/api/videos/', 'play?ep=', 'douban.com')):
            return False
        if re.search(r'\.(m3u8|mp4|flv|mkv)', u, re.I):
            return True
        if '/cg/m3u8/' in u or '/m3u8/' in u:
            return True
        return False

    def localProxy(self, params):
        params = params or {}
        t = (self._km_param(params, 'type') or self._km_param(params, 'from') or self._km_param(params, 't'))
        if t == 'niuniusp':
            return self.niuniu_m3u8_proxy(params)
        if t == 'cover':
            return self._cover_png(params)
        if t == 'pimg':
            return self._pimg_proxy(params)
        if t == 'dbimg':
            return self._dbimg_proxy(params)
        if t == 'poster':
            return self._poster_proxy(params)
        if t in ('niuniukm', 'keymp4', 'km'):
            return self.niuniu_keymp4_proxy(params)
        if t in ('niuniudidi', 'didi'):
            return self.niuniu_didi_m3u8_proxy(params)
        if t == 'shizisp':
            return self.shizi_m3u8_proxy(params)
        # 有的壳只把 url 传来，根据扩展判断
        u = unquote(str(params.get('url') or ''))
        if 'qznovelvod.com' in u or 'reading-video' in u:
            return self.niuniu_keymp4_proxy(params)
        return None

    def _resolve_shizi(self, raw_url):
        """臻享线路固定走 src10(zhenxiang)，格式 sid@jiIndex@ji，避免被短剧源串剧。"""
        y = (self.src.get('src10') or {}).get('yUrl') or 'http://116.211.150.40:856/zhenxiang/jx.php?id='
        try:
            _r = self.fetch(y + raw_url, headers={'User-Agent': 'okhttp/4.9.0'}, verify=False)
            j = self._load_api_json(_r.text, y + raw_url)
            if not isinstance(j, dict):
                return {}
            u = (j.get('url') or '').replace('\\/', '/')
            hdrs = {}
            for line in (j.get('headers') or '').splitlines():
                if ':' in line:
                    k, v = line.split(':', 1)
                    hdrs[k.strip()] = v.strip()
            if u.startswith('http') and re.search(r'\.(m3u8|mp4|flv)', u, re.I):
                return {'url': u, 'headers': hdrs or {'User-Agent': 'Mozi'}}
        except Exception:
            pass
        return {}

    def _shizi_m3u8_proxy_url(self, m3u8_url):
        """臻享 m3u8 走本地代理的地址（壳通过 do=py 拉重写后的清单）。"""
        try:
            base = self.getProxyUrl(True) or ''
            if not base:
                return ''
            sep = '&' if '?' in base else '?'
            return f'{base}{sep}type=shizisp&url=' + quote(m3u8_url, safe='')
        except Exception:
            return ''

    def _shizi_need_proxy(self, m3u8_url):
        """清单里出现 #media.ts 伪后缀或相对 EXT-X-MAP 时才走代理，直链本来能播就不折腾。"""
        try:
            rsp = self.fetch(m3u8_url, headers={'User-Agent': 'QingmanLslandApp/1.0'}, verify=False)
            text = getattr(rsp, 'text', None) or ''
            if not text:
                return False
            if '#media.ts' in text or '#media.m4s' in text:
                return True
            for line in text.splitlines():
                s2 = line.strip()
                if s2.startswith('#EXT-X-MAP') and 'URI="' in s2:
                    uri = s2.split('URI="', 1)[1].split('"', 1)[0]
                    return not uri.startswith('http')
            return False
        except Exception:
            return False

    def shizi_m3u8_proxy(self, params):
        """重写臻享 m3u8：去掉分片行尾 #media.ts 伪后缀，URI 绝对化，返回标准 HLS MIME。"""
        try:
            url = unquote(params.get('url') or '')
            if not url.startswith('http'):
                return [400, 'text/plain', b'missing url']
            rsp = self.fetch(url, headers={'User-Agent': 'QingmanLslandApp/1.0'}, verify=False)
            text = getattr(rsp, 'text', None) or ''
            if not text and getattr(rsp, 'content', None):
                text = rsp.content.decode('utf-8', 'ignore')
            if not text:
                return [502, 'text/plain', b'empty m3u8']
            base = url.rsplit('/', 1)[0] + '/'
            out = []
            for line in text.splitlines():
                s2 = line.strip()
                if not s2:
                    continue
                if s2.startswith('#'):
                    if 'URI="' in s2:
                        def _abs(m, _base=base):
                            uri = m.group(1)
                            if uri.startswith('http'):
                                return 'URI="%s"' % uri
                            return 'URI="%s%s"' % (_base, uri.lstrip('/'))
                        s2 = re.sub(r'URI="([^"]+)"', _abs, s2)
                    out.append(s2)
                else:
                    s2 = s2.split('#', 1)[0]
                    if not s2.startswith('http'):
                        s2 = base + s2
                    out.append(s2)
            return [200, 'application/vnd.apple.mpegurl', (chr(10).join(out) + chr(10)).encode('utf-8')]
        except Exception as e:
            return [500, 'text/plain', str(e).encode('utf-8', 'ignore')]

    def _pick_signed_m3u8(self, result, headers):
        """优先使用接口下发的预签名 m3u8（带 wsSecret），避免本地签名算法失效。"""
        try:
            mj = result.get('m3u8_json')
            if isinstance(mj, str):
                try:
                    mj = json.loads(mj)
                except Exception:
                    mj = []
            if not isinstance(mj, list):
                return ''
            for item in mj:
                if not isinstance(item, dict):
                    continue
                u = str(item.get('url') or '').replace('\\/', '/')
                if not (u.startswith('http') and '.m3u8' in u):
                    continue
                try:
                    r = self.fetch(u, headers=headers or self.play_headers, verify=False)
                    text = getattr(r, 'text', None) or ''
                    if '#EXTM3U' in text:
                        return u
                except Exception:
                    continue
        except Exception:
            pass
        return ''

    def src1(self, play_from, video_url):
        video_id, collection = video_url.split('@', 1)
        device_id = ''
        if play_from == 'xm3u8':
            src_type = 'src1'
            device_id = self.device_ids.get(play_from)
        elif play_from == 'xiaocao':
            src_type = 'src7'
            device_id = self.device_ids.get(play_from)
        nocache = 1 if device_id == 'nocache' else 0
        if not(bool(device_id) and len(device_id) == 16):
            device_id = self.random_device_id()
        tokenUrl = self.src[src_type]['tokenUrl']
        listUrl = self.src[src_type]['listUrl']
        detailUrl = self.src[src_type]['detailUrl']
        playerHeaders = {item["key"]: item["value"] for item in self.src[src_type]['playerHeaders']}
        main_header = {item["key"]: item["value"] for item in self.src[src_type]['headers']}
        headers2 = main_header.copy()
        cur_time = str(int(time.time() * 1000))
        sign = self.md5(f"{self.src[src_type]['salt']}{device_id}{cur_time}").upper()
        headers2.update({
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip",
            'sys_platform': "2",
            'device_id': device_id,
            'sign': sign,
            'cur_time': cur_time,
            'mobmodel': "xiaomi",
            'token': "",
            'log-header': "I am the log request header.",
            'mob_mfr': "xiaomi",
        })
        token = self.player_src.get(src_type, {}).get('token')
        if not token or nocache:
            response = self.post(tokenUrl, data='invited_by=&is_install=1', headers=headers2, verify=False).text
            data_ = self.aes_cbc_decrypt(response.strip(), self.src[src_type]['key'], self.src[src_type]['iv'])
            data = json.loads(data_).get('result', {})
            if src_type not in self.player_src:
                self.player_src[src_type] = {}
            token = data.get('user_info', {}).get('token', '')
            if not nocache and token: self.player_src[src_type]['token'] = token
        list_header = headers2.copy()
        cur_time = str(int(time.time() * 1000))
        sign = self.md5(f"{self.src[src_type]['salt']}{device_id}{cur_time}").upper()
        list_header.update({
            'sign': sign,
            'cur_time': cur_time,
            'token': token,
        })
        vod_collection = self.player_src[src_type]['vod_collection'].get(video_id)
        if not vod_collection or nocache:
            payload = {
                'sig': "",
                'nc_token': "",
                'code': "",
                'phone': "",
                'vod_id': video_id,
                'session_id': "",
                'cur_time': str(int(time.time() * 1000))
            }
            response = self.post(listUrl, data=payload, headers=list_header, verify=False).text
            data_ = self.aes_cbc_decrypt(response.strip(), self.src[src_type]['key'], self.src[src_type]['iv'])
            vod_collection = json.loads(data_).get('result', {}).get('vod_collection', [])
            if not nocache: self.player_src[src_type]['vod_collection'][video_id] = vod_collection
        collection_id, vod_token, collection_cur_time = None, None, None
        for i in vod_collection:
            if str(i['collection']) == collection:
                collection_id = i['id']
                vod_token = i['vod_token']
                collection_cur_time = i['cur_time']
                break
        if not (collection_id and vod_token and collection_cur_time):
            return {'url': '', 'headers': playerHeaders}
        payload = {
            'collection_id': collection_id,
            'sig': "",
            'nc_token': "",
            'code': "",
            'phone': "",
            'vod_id': video_id,
            'session_id': "",
            'vod_token': vod_token,
            'cur_time': collection_cur_time
        }
        header3 = list_header.copy()
        cur_time = str(int(time.time() * 1000))
        sign = self.md5(f"{self.src[src_type]['salt']}{device_id}{cur_time}").upper()
        header3.update({
            'sign': sign,
            'cur_time': cur_time,
            'token': token,
        })
        response = self.post(detailUrl, data=payload, headers=header3, verify=False).text
        data = self.aes_cbc_decrypt(response.strip(), self.src[src_type]['key'], self.src[src_type]['iv'])
        result = json.loads(data).get('result', {})
        if not isinstance(result, dict) or bool(result.get('check_page_url')):
            return {'url': 'check_page', 'headers': playerHeaders}
        # 接口下发的 m3u8_json 自带 wsSecret，直接使用可绕开失效的本地签名
        signed = self._pick_signed_m3u8(result, playerHeaders)
        if signed:
            return {'url': signed, 'headers': playerHeaders}
        vod_url = result.get('vod_url', '')
        ck_raw = result.get('ck', '')
        if ck_raw:
            try:
                ck = self.base64_decode(ck_raw)
            except Exception:
                ck = ck_raw
        else:
            ck = ''
        m3u8_url = self.proxyurl + f'&line={play_from}&url=' + quote(f"{vod_url}?{ck}", safe='')
        return {'url': m3u8_url, 'headers': playerHeaders}

    def src2(self, video_url):
        video_id, collection = video_url.split('@', 1)
        adUrl = self.src['src2']['adUrl']
        listUrl = self.src['src2']['listUrl']
        detailUrl = self.src['src2']['detailUrl']
        adBody = self.src['src2']['adBody']
        playerHeaders = {item["key"]: item["value"] for item in self.src['src2']['playerHeaders']}
        main_header = {item["key"]: item["value"] for item in self.src['src2']['headers']}
        headers2 = main_header.copy()
        headers2.update({
            'Connection': "Keep-Alive",
            'Accept-Encoding': "gzip",
            'Content-Type': "text/plain; charset=UTF-8",
            'Device-Id': self.device_ids['hema'],
            'Cur-Time': self.timestamp(),
            'Mob-Mfr': "xiaomi",
            'Mob-Model': "xiaomi",
            'token': "",
            'timestamp': self.timestamp()
        })
        token = self.player_src.get('src2', {}).get('token')
        if not token:
            response = self.post(adUrl, data=adBody, headers=headers2, verify=False).json()
            data_ = self.des3(response['data'].strip(), self.src['src2']['key'], self.src['src2']['iv'])
            if not data_:
                return {'url': '', 'headers': playerHeaders}
            result = json.loads(data_).get('result', {})
            if 'src2' not in self.player_src:
                self.player_src['src2'] = {}
            token = result.get('user_info', {}).get('token', '')
            if token:
                self.player_src['src2']['token'] = token
            if 'sys_conf' in result:
                self.player_src['src2']['play_domain'] = result['sys_conf'].get('play_domain', '')
        list_header = main_header.copy()
        list_header.update({
            'Connection': 'Keep-Alive',
            'Accept-Encoding': 'gzip',
            'Device-Id': self.device_ids['hema'],
            'Cur-Time': self.timestamp(),
            'Mob-Mfr': 'xiaomi',
            'Mob-Model': 'xiaomi',
            'token': '',
            'timestamp': self.timestamp(),
        })
        map_list = self.player_src['src2']['map_list'].get(video_id)
        if not map_list:
            list_header['token'] = token
            response = self.post(listUrl, data={'vod_id': video_id}, headers=list_header, verify=False).json()
            data_ = self.des3(response['data'].strip(), self.src['src2']['key'], self.src['src2']['iv'])
            if not data_:
                return {'url': '', 'headers': playerHeaders}
            map_list = json.loads(data_).get('result', {}).get('map_list', [])
            self.player_src['src2']['map_list'][video_id] = map_list
        vod_map_id = None
        for i in map_list:
            if str(i['collection']) == collection:
                vod_map_id = i['id']
                break
        if not vod_map_id:  return {'url': '', 'headers': playerHeaders}
        payload = {
            'xz': "0",
            'vod_map_id': vod_map_id,
            'vod_id': video_id,
            'collection': collection
        }
        detail_header = list_header.copy()
        detail_header['token'] = token
        detail_header['timestamp'] = self.timestamp()
        response = self.post(detailUrl, data=payload, headers=detail_header, verify=False).json()
        data = self.des3(response['data'].strip(), self.src['src2']['key'], self.src['src2']['iv'])
        if not data:
            return {'url': '', 'headers': playerHeaders}
        result = json.loads(data).get('result', {})

        # 移植机制1：移植 check_url 拦截拦截逻辑
        if result.get('check_url'):
            return {'url': result['check_url'], 'headers': playerHeaders}

        signed = self._pick_signed_m3u8(result, playerHeaders)
        if signed:
            return {'url': signed, 'headers': playerHeaders}

        vod_url = result['vod_url']
        try:
            ck = self.base64_decode(result['ck'])
        except Exception:
            ck = result['ck']

        # 移植机制2：对 .m3u8 与直链进行分离，精确进入本地 HLS 代理
        if vod_url and '.m3u8' in vod_url:
            m3u8_url = self.proxyurl + '&line=hema&url=' + quote(f"{vod_url}?{ck}", safe='')
            return {'url': m3u8_url, 'headers': playerHeaders}
        else:
            return {'url': vod_url, 'headers': playerHeaders}

    def decrypt(self, ciphertext_base64, key):
        """AES-ECB 解密。

        加固点：
          1. base64 先去掉空白再补足 '='；原来 strict 解码遇到尾部缺 padding 直接
             抛 "Incorrect padding"，整页就只剩这一句报错。
          2. 服务端风控/降级时会直接下发明文 JSON，这时原样返回，不再硬解。
          3. 密文长度、PKCS7 填充值都做校验，失败给出可读原因。
        """
        txt = str(ciphertext_base64 or '').strip()
        if not txt:
            raise Exception('响应为空')
        if txt[:1] in ('{', '['):
            return txt
        try:
            b64 = re.sub(r'\s+', '', txt)
            b64 += '=' * (-len(b64) % 4)
            ciphertext = base64.b64decode(b64, validate=False)
        except Exception as e:
            raise Exception('base64 ' + str(e)[:16])
        if not ciphertext or len(ciphertext) % 16:
            raise Exception('密文长度 %d' % len(ciphertext))
        key = str(key or '')[:16].ljust(16, '0')
        plaintext = AES.new(key.encode('utf-8'), AES.MODE_ECB).decrypt(ciphertext)
        pad = plaintext[-1]
        if not 1 <= pad <= 16:
            raise Exception('padding %d' % pad)
        try:
            return plaintext[:-pad].decode('utf-8')
        except UnicodeDecodeError:
            raise Exception('utf8 解码失败')

    def des3(self, base64_ciphertext, key, iv):
        try:
            ciphertext = base64.b64decode(base64_ciphertext)
            key_bytes = key.encode('utf-8')
            iv_bytes = iv.encode('utf-8')
            cipher = DES3.new(key_bytes, DES3.MODE_CBC, iv_bytes)
            plaintext_bytes = unpad(cipher.decrypt(ciphertext), DES3.block_size)
            return plaintext_bytes.decode('utf-8')
        except Exception:
            return None

    def aes_cbc_decrypt(self, base64_ciphertext, key, iv):
        try:
            ciphertext = base64.b64decode(base64_ciphertext)
            cipher = AES.new(key.encode('utf-8'), AES.MODE_CBC, iv.encode('utf-8'))
            plaintext_bytes = cipher.decrypt(ciphertext)
            padding_len = plaintext_bytes[-1]
            plaintext_bytes = plaintext_bytes[:-padding_len]
            return plaintext_bytes.decode('utf-8')
        except Exception as e:
            raise Exception(f"解密失败: {str(e)}")

    def random_device_id(self):
        hex_chars = '0123456789abcdef'
        android_id = ''.join(random.choice(hex_chars) for _ in range(16))
        return android_id

    # ==================== keymp4 本地代理解密 ====================
    # 短剧「悟空」等线路返回 keymp4，实际文件为 CENC(cenc/AES-CTR) 加密的 MP4，
    # 接口同时下发 16 字节密钥。旧实现按 H.264 起始码反推 mdat XOR 密钥，
    # 对 HEVC + CENC 文件必然解出乱码，这里改为按 senc 中的逐样本 IV 做 AES-CTR 解密。

    def _km_cache_dir(self):
        if getattr(self, '_km_dir_checked', False):
            return getattr(self, '_km_dir', '')
        self._km_dir_checked = True
        candidates = [
            os.path.join(tempfile.gettempdir(), 'niuniu_km_cache'),
            os.path.join(os.path.expanduser('~'), '.niuniu_km_cache'),
            '/sdcard/.niuniu_km_cache',
            '/data/local/tmp/niuniu_km_cache',
        ]
        for d in candidates:
            try:
                os.makedirs(d, exist_ok=True)
                probe = os.path.join(d, '.w')
                with open(probe, 'wb') as f:
                    f.write(b'1')
                os.remove(probe)
                self._km_dir = d
                return d
            except Exception:
                continue
        self._km_dir = ''
        return ''

    def _km_cache_path(self, url, key):
        d = self._km_cache_dir()
        if not d:
            return ''
        tag = hashlib.md5((url + '|' + str(key or '')).encode('utf-8')).hexdigest()
        return os.path.join(d, tag + '.mp4')

    def _km_cache_tag(self, url, key):
        return hashlib.md5((url + '|' + str(key or '')).encode('utf-8')).hexdigest()

    def _km_lock(self, path):
        if not hasattr(self, '_km_locks'):
            self._km_locks = {}
        lk = self._km_locks.get(path)
        if lk is None:
            lk = threading.Lock()
            self._km_locks[path] = lk
        return lk

    def _km_cleanup(self):
        try:
            d = self._km_cache_dir()
            files = [os.path.join(d, f) for f in os.listdir(d) if f.endswith('.mp4')]
            files.sort(key=os.path.getmtime, reverse=True)
            for f in files[4:]:
                try:
                    os.remove(f)
                except Exception:
                    pass
        except Exception:
            pass

    def _km_param(self, params, name):
        v = params.get(name)
        if isinstance(v, (list, tuple)):
            v = v[0] if v else ''
        return str(v or '')

    def _km_range(self, params):
        range_header = (self._km_param(params, 'range') or self._km_param(params, 'Range')
                        or self._km_param(params, 'http_range'))
        if not range_header:
            hdrs = params.get('headers')
            if isinstance(hdrs, str):
                try:
                    hdrs = json.loads(hdrs)
                except Exception:
                    hdrs = {}
            if isinstance(hdrs, dict):
                range_header = str(hdrs.get('Range') or hdrs.get('range') or '')
        m = re.search(r'bytes=(\d+)-(\d*)', range_header or '')
        if not m:
            return None
        return int(m.group(1)), (int(m.group(2)) if m.group(2) else None)

    def niuniu_keymp4_proxy(self, params):
        try:
            url = unquote(self._km_param(params, 'url'))
            if not url:
                return [400, 'text/plain', b'missing url']
            key = self._km_param(params, 'key').strip()
            cache_path = self._km_cache_path(url, key)

            # 【秒开】整片已缓存过：直接按 Range 从磁盘切，第二次播放/切回本集零等待
            if cache_path and os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
                total = os.path.getsize(cache_path)
                rng_c = self._km_range(params)
                if rng_c:
                    st_c, en_c = rng_c
                    if st_c < 0:
                        st_c = 0
                    if en_c is None or en_c >= total:
                        en_c = total - 1
                    if st_c > en_c:
                        return [416, 'text/plain', b'invalid range']
                else:
                    st_c, en_c = 0, total - 1
                with open(cache_path, 'rb') as f:
                    f.seek(st_c)
                    body_c = f.read(en_c - st_c + 1)
                hdrs_c = {
                    'Content-Type': 'video/mp4',
                    'Accept-Ranges': 'bytes',
                    'Content-Length': str(len(body_c)),
                    'Content-Range': 'bytes %d-%d/%d' % (st_c, st_c + len(body_c) - 1, total),
                }
                return [206 if rng_c else 200, 'video/mp4', body_c, hdrs_c]

            # 【起播加速】优先只下当前 Range 覆盖的样本：
            # 原来必须整片 24MB 下完 + 解完才回第一字节，TVBox 就一直转圈。
            try:
                rng0 = self._km_range(params)
                if rng0:
                    st0, en0 = rng0
                    if st0 < 0:
                        st0 = 0
                    if en0 is None:
                        en0 = st0 + (self._KM_FIRST_CHUNK if st0 == 0 else self._KM_LATER_CHUNK) - 1
                else:
                    st0, en0 = 0, self._KM_FIRST_CHUNK - 1
                part = self._km_build_partial(url, key, st0, en0)
                if part:
                    body, ttl = part
                    e2 = st0 + len(body) - 1
                    self._km_prefetch(url, key, cache_path)
                    return [206, 'video/mp4', body, {
                        'Content-Type': 'video/mp4',
                        'Accept-Ranges': 'bytes',
                        'Content-Length': str(len(body)),
                        'Content-Range': 'bytes %d-%d/%d' % (st0, e2, ttl),
                    }]
            except Exception:
                pass

            path = self._km_cache_path(url, key)
            cached = b''
            if path:
                if not (os.path.exists(path) and os.path.getsize(path) > 0):
                    with self._km_lock(path):
                        if not (os.path.exists(path) and os.path.getsize(path) > 0):
                            data = self._km_build(url, key)
                            if not data:
                                return [502, 'text/plain', b'empty or undecryptable media']
                            tmp = path + '.part'
                            with open(tmp, 'wb') as f:
                                f.write(data)
                            os.replace(tmp, path)
                            self._km_cleanup()
                total = os.path.getsize(path)
            else:
                # 临时目录不可写时退回内存缓存（仅保留最近 2 个）
                tag = self._km_cache_tag(url, key)
                if not hasattr(self, '_km_mem'):
                    self._km_mem = {}
                    self._km_mem_order = []
                cached = self._km_mem.get(tag, b'')
                if not cached:
                    with self._km_lock(tag):
                        cached = self._km_mem.get(tag, b'')
                        if not cached:
                            cached = self._km_build(url, key)
                            if not cached:
                                return [502, 'text/plain', b'empty or undecryptable media']
                            self._km_mem[tag] = cached
                            self._km_mem_order.append(tag)
                            while len(self._km_mem_order) > 2:
                                old = self._km_mem_order.pop(0)
                                self._km_mem.pop(old, None)
                total = len(cached)

            rng = self._km_range(params)
            if rng:
                start, end = rng
                if end is None or end >= total:
                    end = total - 1
                if start < 0 or start > end:
                    return [416, 'text/plain', b'invalid range']
            else:
                start, end = 0, total - 1

            if path:
                with open(path, 'rb') as f:
                    f.seek(start)
                    body = f.read(end - start + 1)
            else:
                body = cached[start:end + 1]

            headers = {
                'Content-Type': 'video/mp4',
                'Accept-Ranges': 'bytes',
                'Content-Length': str(len(body)),
            }
            if rng:
                headers['Content-Range'] = 'bytes %d-%d/%d' % (start, end, total)
                return [206, 'video/mp4', body, headers]
            return [200, 'video/mp4', body, headers]
        except Exception as e:
            return [500, 'text/plain', str(e).encode('utf-8', 'ignore')]

    def _km_boxes(self, buf, start, end):
        """解析指定区间内的 MP4 box，返回 (type, box_start, payload_start, box_end)。"""
        out = []
        p = start
        while p + 8 <= end:
            size = int.from_bytes(buf[p:p + 4], 'big')
            typ = bytes(buf[p + 4:p + 8])
            hdr = 8
            if size == 1:
                if p + 16 > end:
                    break
                size = int.from_bytes(buf[p + 8:p + 16], 'big')
                hdr = 16
            elif size == 0:
                size = end - p
            if size < hdr or p + size > end:
                break
            out.append((typ, p, p + hdr, p + size))
            p += size
        return out

    def _km_walk(self, buf, start, end, path):
        for typ, bs, ps, be in self._km_boxes(buf, start, end):
            if typ == path[0]:
                if len(path) == 1:
                    return bs, ps, be
                r = self._km_walk(buf, ps, be, path[1:])
                if r:
                    return r
        return None

    def _km_parse_track(self, raw, stbl, trak_start, trak_end, codec):
        """解析单条轨道的样本表、senc IV 与 CENC 参数。"""
        stsz = self._km_walk(raw, stbl[1], stbl[2], (b'stsz',))
        stco = self._km_walk(raw, stbl[1], stbl[2], (b'stco',))
        co64 = self._km_walk(raw, stbl[1], stbl[2], (b'co64',))
        stsc = self._km_walk(raw, stbl[1], stbl[2], (b'stsc',))
        senc = self._km_walk(raw, stbl[1], stbl[2], (b'senc',))
        if not stsz or not (stco or co64) or not stsc:
            return None

        i = stsz[0]
        sample_size = int.from_bytes(raw[i + 12:i + 16], 'big')
        count = int.from_bytes(raw[i + 16:i + 20], 'big')
        if count <= 0:
            return None
        if sample_size:
            sizes = [sample_size] * count
        else:
            sizes = [int.from_bytes(raw[i + 20 + 4 * k:i + 24 + 4 * k], 'big') for k in range(count)]

        if stco:
            j = stco[0]
            cn = int.from_bytes(raw[j + 12:j + 16], 'big')
            offsets = [int.from_bytes(raw[j + 16 + 4 * k:j + 20 + 4 * k], 'big') for k in range(cn)]
        else:
            j = co64[0]
            cn = int.from_bytes(raw[j + 12:j + 16], 'big')
            offsets = [int.from_bytes(raw[j + 16 + 8 * k:j + 24 + 8 * k], 'big') for k in range(cn)]

        k0 = stsc[0]
        sn = int.from_bytes(raw[k0 + 12:k0 + 16], 'big')
        stsc_entries = []
        for k in range(sn):
            base = k0 + 16 + 12 * k
            first_chunk = int.from_bytes(raw[base:base + 4], 'big')
            spc = int.from_bytes(raw[base + 4:base + 8], 'big')
            stsc_entries.append((first_chunk, spc))

        sample_offsets = []
        si = 0
        for ci, co in enumerate(offsets):
            spc = stsc_entries[0][1] if stsc_entries else 1
            for idx, (fc, sp) in enumerate(stsc_entries):
                if ci + 1 >= fc and (idx + 1 == len(stsc_entries) or ci + 1 < stsc_entries[idx + 1][0]):
                    spc = sp
                    break
            off = co
            for _ in range(spc):
                if si >= count:
                    break
                sample_offsets.append(off)
                off += sizes[si]
                si += 1
            if si >= count:
                break

        tenc_pos = raw.find(b'tenc', stbl[1], trak_end)
        schm_pos = raw.find(b'schm', stbl[1], trak_end)
        iv_size = 0
        if tenc_pos >= 0 and tenc_pos + 11 < len(raw):
            iv_size = raw[tenc_pos + 10]
        scheme = ''
        if schm_pos >= 0:
            scheme = bytes(raw[schm_pos + 8:schm_pos + 12]).decode('ascii', 'ignore')

        ivs = []
        subs = []
        if senc:
            s = senc[0]
            senc_count = int.from_bytes(raw[s + 12:s + 16], 'big')
            entry = s + 16
            need_iv = iv_size if iv_size in (8, 16) else 8
            total = min(senc_count, count)
            available = senc[2] - entry
            simple = available == total * need_iv
            for n in range(total):
                iv = bytes(raw[entry:entry + need_iv])
                if len(iv) < need_iv:
                    break
                ivs.append(iv)
                entry += need_iv
                if simple:
                    continue
                # 含 subsample 的 senc 条目：u16 数量 + 每段(u16 clear, u32 encrypted)
                if entry + 2 > len(raw):
                    subs.append(None)
                    break
                sc = int.from_bytes(raw[entry:entry + 2], 'big')
                entry += 2
                pairs = []
                ok = True
                for _ in range(sc):
                    if entry + 6 > len(raw):
                        ok = False
                        break
                    clear = int.from_bytes(raw[entry:entry + 2], 'big')
                    enc = int.from_bytes(raw[entry + 2:entry + 6], 'big')
                    entry += 6
                    pairs.append((clear, enc))
                subs.append(pairs if ok else None)

        return {
            'codec': codec,
            'sizes': sizes,
            'offsets': sample_offsets,
            'ivs': ivs,
            'subs': subs,
            'iv_size': iv_size if iv_size in (8, 16) else 8,
            'scheme': scheme,
        }

    def _km_parse(self, raw):
        """解析 MP4：定位视频/音频轨道的样本表、senc IV 与 CENC 参数。"""
        size = len(raw)
        moov = None
        mdat_start = None
        for typ, bs, ps, be in self._km_boxes(raw, 0, size):
            if typ == b'moov':
                moov = (bs, ps, be)
            elif typ == b'mdat':
                mdat_start = ps
        if not moov:
            return None

        tracks = []
        codec = b''
        for typ, bs, ps, be in self._km_boxes(raw, moov[1], moov[2]):
            if typ != b'trak':
                continue
            stbl = self._km_walk(raw, ps, be, (b'mdia', b'minf', b'stbl'))
            if not stbl:
                continue
            stsd = self._km_walk(raw, stbl[1], stbl[2], (b'stsd',))
            if not stsd:
                continue
            body = raw[stsd[1]:stsd[2]]
            if b'encv' in body or b'avc1' in body or b'hvc1' in body or b'hev1' in body:
                track_codec = b'hevc' if (b'hvc1' in body or b'hev1' in body) else b'h264'
                if not codec:
                    codec = track_codec
            elif b'enca' in body or b'mp4a' in body:
                track_codec = b'aac'
            else:
                continue
            t = self._km_parse_track(raw, stbl, ps, be, track_codec)
            if t and t['offsets']:
                tracks.append(t)

        if not tracks:
            return None

        video = next((t for t in tracks if t['codec'] in (b'h264', b'hevc')), tracks[0])
        cenc = bool(video['ivs']) and ('cenc' in video['scheme'] or 'cens' in video['scheme'])
        return {
            'codec': codec or video['codec'],
            'size': size,
            'size_list': video['sizes'],
            'offsets': video['offsets'],
            'ivs': video['ivs'],
            'iv_size': video['iv_size'],
            'scheme': video['scheme'],
            'cenc': cenc,
            'tracks': tracks,
            'mdat_start': mdat_start,
            'moov_start': moov[0],
            'moov_end': moov[2],
        }

    def _km_key_bytes(self, key):
        key = (key or '').strip()
        try:
            if re.match(r'^[0-9a-fA-F]+$', key):
                h = key if len(key) % 2 == 0 else key + '0'
                if len(h) in (32, 48, 64):
                    return bytes.fromhex(h)
        except Exception:
            pass
        return key.encode('utf-8') if key else b''

    def _km_decrypt_cenc(self, raw, meta, key):
        k = self._km_key_bytes(key)
        if len(k) not in (16, 24, 32):
            return b''
        out = bytearray(raw)
        for track in (meta.get('tracks') or []):
            iv_size = track.get('iv_size') or 8
            sizes = track.get('sizes') or []
            ivs = track.get('ivs') or []
            for idx, off in enumerate(track.get('offsets') or []):
                if idx >= len(sizes) or idx >= len(ivs):
                    break
                n = sizes[idx]
                if n <= 0 or off + n > len(raw):
                    continue
                iv = ivs[idx]
                ct = raw[off:off + n]
                pairs = track.get('subs')[idx] if idx < len(track.get('subs') or []) else None
                try:
                    if iv_size == 16 and len(iv) >= 16:
                        # PyCryptodome 的 nonce 最长为 15 字节，16 字节 IV 拆成 8+8 计数器
                        cipher = AES.new(k, AES.MODE_CTR, nonce=iv[:8], initial_value=int.from_bytes(iv[8:16], 'big'))
                    else:
                        cipher = AES.new(k, AES.MODE_CTR, nonce=(iv[:8] if len(iv) >= 8 else iv.ljust(8, b'\0')), initial_value=0)
                    if pairs:
                        # 子样本加密：clear 段保持明文，encrypted 段共用同一 CTR 密钥流
                        total_enc = sum(e for _, e in pairs)
                        ks = cipher.encrypt(b'\0' * total_enc)
                        plain = bytearray(ct)
                        pos = 0
                        so = 0
                        for clear, enc in pairs:
                            so += clear
                            if enc:
                                plain[so:so + enc] = bytes(a ^ b for a, b in zip(ct[so:so + enc], ks[pos:pos + enc]))
                                pos += enc
                                so += enc
                        out[off:off + n] = bytes(plain)
                    else:
                        out[off:off + n] = cipher.decrypt(ct)
                except Exception:
                    continue
        return bytes(out)

    def _km_decrypt_legacy_xor(self, raw, meta):
        """兼容旧的 mdat XOR 文件：按编码类型校验反推的 5 字节密钥。"""
        ms = meta.get('mdat_start')
        if not ms or ms + 5 > len(raw):
            return b''
        prefixes = [bytes([0, 0, 0, 1, 0x67])]
        if meta.get('codec') == b'hevc':
            prefixes = [bytes([0, 0, 0, 1, t]) for t in (0x40, 0x42, 0x44, 0x46, 0x26, 0x02)]
        for prefix in prefixes:
            k = bytes(a ^ b for a, b in zip(raw[ms:ms + 5], prefix))
            sample = bytes(raw[ms + i] ^ k[i % 5] for i in range(min(200000, len(raw) - ms)))
            # 解密正确时会出现大量 Annex-B 起始码或长度前缀，错误密钥几乎为 0
            score = sample.count(b'\x00\x00\x00\x01') + sample.count(b'\x00\x00\x01')
            if score >= 8:
                out = bytearray(raw)
                for i in range(ms, len(raw)):
                    out[i] = raw[i] ^ k[(i - ms) % 5]
                return bytes(out)
        return b''

    def _km_fix_moov(self, data, meta):
        """把解密后的 moov 从 CENC 标记还原为普通 MP4。

        与 PHP 版 restoreCencCodecs/stripSinf 等价：encv/enca 换成 frma 中的原始格式，
        sinf 原地替换为等长 free。只做等长替换，不改变任何样本偏移。
        """
        ms = meta.get('moov_start')
        me = meta.get('moov_end')
        if ms is None or me is None or ms < 0 or me <= ms or me > len(data):
            return data
        try:
            buf = bytearray(data)
            for enc, default in ((b'encv', b'avc1'), (b'enca', b'mp4a')):
                pos = ms
                while True:
                    p = buf.find(enc, pos, me)
                    if p < 0:
                        break
                    fmt = default
                    q = buf.find(b'frma', p, min(me, p + 800))
                    if q >= 0 and q + 8 <= me:
                        cand = bytes(buf[q + 4:q + 8])
                        if cand not in (b'\0\0\0\0', b'encv', b'enca') and all(32 <= c < 127 for c in cand):
                            fmt = cand
                    buf[p:p + 4] = fmt
                    pos = p + 4
            pos = ms
            while True:
                p = buf.find(b'sinf', pos, me)
                if p < 0:
                    break
                if p >= 4:
                    size = int.from_bytes(buf[p - 4:p], 'big')
                    end = p - 4 + size
                    if size >= 8 and end <= me:
                        buf[p:p + 4] = b'free'
                        if end > p + 4:
                            buf[p + 4:end] = b'\0' * (end - p - 4)
                        pos = end
                        continue
                pos = p + 4
            return bytes(buf)
        except Exception:
            return data

    # ==================== 分段解密（起播加速） ====================
    # 原来每集都要先把整片（实测 24MB）全量下载再全量解密，TVBox 必须等完才起播，
    # 就是"转圈半天"。CENC 每个样本独立 IV、moov 只做等长替换，
    # 所以可以只下载"当前 Range 覆盖到的样本"，解密后直接回 206。
    _HOST_SEEDS = (
        'https://ccc.chaojichaojichanga.com:35620',
        'https://nnal.oss-cn-beijing.aliyuncs.com/nn.php',
    )

    _KM_HEAD_BYTES = 256 * 1024       # moov 实测结束在 132444，256KB 刚好覆盖
    _KM_FIRST_CHUNK = 256 * 1024      # 首块 256KB（约 1 秒画面），首包最小
    _KM_LATER_CHUNK = 4 << 20         # 后续每块 4MB，减少请求次数

    def _km_fetch_range(self, url, start, end, timeout=60):
        headers = {
            'User-Agent': 'Mozi',
            'Accept': '*/*',
            'accept-encoding': 'identity',
            'Connection': 'Keep-Alive',
            'Range': 'bytes=%d-%d' % (start, end),
        }
        try:
            rsp = self.fetch(url, headers=headers, verify=False, timeout=timeout)
        except TypeError:
            rsp = self.fetch(url, headers=headers, verify=False)
        data = getattr(rsp, 'content', None)
        if data is None:
            data = getattr(rsp, 'text', b'') or b''
            data = data.encode('utf-8', 'ignore') if isinstance(data, str) else data
        data = bytes(data or b'')
        total = None
        try:
            hd = getattr(rsp, 'headers', None) or {}
            cr = hd.get('Content-Range') or hd.get('content-range') or ''
            if '/' in str(cr):
                total = int(str(cr).rsplit('/', 1)[-1])
            elif hd.get('Content-Length') or hd.get('content-length'):
                total = int(hd.get('Content-Length') or hd.get('content-length'))
        except Exception:
            total = None
        # 服务器忽略 Range 直接吐整片时，截出需要的一段
        if len(data) > end - start + 1:
            data = data[:end - start + 1]
        return data, total

    def _km_head_info(self, url, key):
        """缓存 (头部字节, meta, 总长)，同一个视频只解析一次 moov。"""
        tag = self._km_cache_tag(url, key)
        store = getattr(self, '_km_head', None)
        if store is None:
            self._km_head = {}
            store = self._km_head
        if tag in store:
            return store[tag]
        head, total = self._km_fetch_range(url, 0, self._KM_HEAD_BYTES - 1)
        if not head:
            return None
        if total is None:
            total = len(head) if len(head) < self._KM_HEAD_BYTES else None
        meta = self._km_parse(head)
        if not meta and total:
            # moov 在尾部：补拉尾部再解析（偏移不一致，仅用于拿样本表）
            tail, _ = self._km_fetch_range(url, max(0, total - self._KM_HEAD_BYTES), total - 1)
            if tail:
                meta = self._km_parse(tail)
        if not meta:
            return None
        if len(store) > 4:
            store.clear()
        store[tag] = (head, meta, total)
        return store[tag]

    def _km_decrypt_range(self, raw, meta, key, lo, hi):
        """只解密落在 [lo,hi) 的样本，其它字节原样保留。"""
        k = self._km_key_bytes(key)
        if len(k) not in (16, 24, 32):
            return b''
        out = bytearray(raw)
        for track in (meta.get('tracks') or []):
            iv_size = track.get('iv_size') or 8
            sizes = track.get('sizes') or []
            ivs = track.get('ivs') or []
            subs = track.get('subs') or []
            for idx, off in enumerate(track.get('offsets') or []):
                if idx >= len(sizes) or idx >= len(ivs):
                    break
                n = sizes[idx]
                if n <= 0 or off + n <= lo or off >= hi:
                    continue
                if off < 0 or off + n > len(raw):
                    continue
                iv = ivs[idx]
                ct = raw[off:off + n]
                pairs = subs[idx] if idx < len(subs) else None
                try:
                    if iv_size == 16 and len(iv) >= 16:
                        cipher = AES.new(k, AES.MODE_CTR, nonce=iv[:8],
                                         initial_value=int.from_bytes(iv[8:16], 'big'))
                    else:
                        cipher = AES.new(k, AES.MODE_CTR,
                                         nonce=(iv[:8] if len(iv) >= 8 else iv.ljust(8, b'\0')),
                                         initial_value=0)
                    if pairs:
                        total_enc = sum(e for _, e in pairs)
                        ks = cipher.encrypt(b'\0' * total_enc)
                        plain = bytearray(ct)
                        pos = 0
                        so = 0
                        for clear, enc in pairs:
                            so += clear
                            if enc:
                                plain[so:so + enc] = bytes(a ^ b for a, b in zip(ct[so:so + enc], ks[pos:pos + enc]))
                                pos += enc
                                so += enc
                        out[off:off + n] = bytes(plain)
                    else:
                        out[off:off + n] = cipher.decrypt(ct)
                except Exception:
                    continue
        return bytes(out)

    def _km_span_for_range(self, meta, start, end):
        """求 [start,end] 覆盖到的样本在文件里的最小/最大偏移。"""
        lo, hi = None, None
        for track in (meta.get('tracks') or []):
            sizes = track.get('sizes') or []
            for idx, off in enumerate(track.get('offsets') or []):
                if idx >= len(sizes):
                    break
                n = sizes[idx]
                if n <= 0 or off + n <= start or off > end:
                    continue
                lo = off if lo is None or off < lo else lo
                hi = off + n if hi is None or off + n > hi else hi
        if lo is None:
            return None
        return lo, hi

    def _km_looks_plain(self, plain, meta, lo=0, hi=None):
        """解密后首个视频样本应出现 NAL 起始码，否则视为 key 不对。

        避免把 CTR 用错 key 解出来的垃圾字节当视频吐给播放器（表现为花屏）。
        没有视频样本信息时不做判断，保持宽松。
        """
        for track in (meta.get('tracks') or []):
            if track.get('codec') not in (b'h264', b'hevc'):
                continue
            sizes = track.get('sizes') or []
            offs = track.get('offsets') or []
            if not offs or not sizes:
                continue
            off, n = offs[0], min(sizes[0], 512)
            if off < lo or (hi is not None and off >= hi):
                continue
            if off < 0 or off + n > len(plain):
                continue
            chunk = plain[off:off + n]
            if b'\x00\x00\x00\x01' in chunk or b'\x00\x00\x01' in chunk:
                return True
            # MP4 里的 HEVC/H.264 是长度前缀（00 00 0X XX），不是 Annex-B 起始码
            if len(chunk) >= 4:
                nalu = int.from_bytes(chunk[:4], 'big')
                if 0 < nalu <= sizes[0]:
                    return True
            return False
        return True

    def _km_prefetch(self, url, key, cache_path):
        """首块返回后，后台把整片下完并缓存，供后续 Range / 重播秒开。"""
        if not cache_path:
            return
        try:
            if os.path.exists(cache_path) and os.path.getsize(cache_path) > 0:
                return
            running = getattr(self, '_km_prefetching', None)
            if running is None:
                self._km_prefetching = set()
                running = self._km_prefetching
            if cache_path in running:
                return
            running.add(cache_path)
        except Exception:
            return

        def _worker():
            try:
                data = self._km_build(url, key)
                if data:
                    tmp = cache_path + '.part'
                    with open(tmp, 'wb') as f:
                        f.write(data)
                    os.replace(tmp, cache_path)
                    self._km_cleanup()
            except Exception:
                pass
            finally:
                try:
                    self._km_prefetching.discard(cache_path)
                except Exception:
                    pass

        try:
            threading.Thread(target=_worker, daemon=True).start()
        except Exception:
            try:
                self._km_prefetching.discard(cache_path)
            except Exception:
                pass

    def _km_build_partial(self, url, key, start, end):
        """分段构造：只下载 + 解密 [start,end] 覆盖的样本。失败返回 None 交给全量兜底。"""
        info = self._km_head_info(url, key)
        if not info:
            return None
        head, meta, total = info
        if not total or total <= 0:
            return None
        span = self._km_span_for_range(meta, start, end)
        if not span:
            return None
        lo, hi = span
        hlen = len(head)
        if hi <= hlen:
            buf = bytearray(head)
            work_lo, work_hi = lo, hi
        else:
            seg_lo = lo
            seg, _ = self._km_fetch_range(url, seg_lo, hi - 1)
            if not seg or len(seg) < hi - seg_lo:
                return None
            buf = bytearray(max(hlen, hi))
            buf[0:hlen] = head
            buf[seg_lo:seg_lo + len(seg)] = seg
            work_lo, work_hi = lo, hi
        if meta.get('moov_end') is not None and meta['moov_end'] <= len(buf):
            fixed = self._km_fix_moov(bytes(buf), meta)
            if fixed and len(fixed) == len(buf):
                buf = bytearray(fixed)
        plain = self._km_decrypt_range(bytes(buf), meta, key, work_lo, work_hi)
        if not plain:
            return None
        if not self._km_looks_plain(plain, meta, work_lo, work_hi):
            return None
        if end >= len(plain):
            end = len(plain) - 1
        if start > end:
            return None
        return plain[start:end + 1], total

    def _km_build(self, url, key):
        headers = {
            'User-Agent': 'Mozi',
            'Accept': '*/*',
            'accept-encoding': 'identity',
            'Connection': 'Keep-Alive',
        }
        try:
            rsp = self.fetch(url, headers=headers, verify=False, timeout=120)
        except TypeError:
            # 部分壳的 fetch 不接受 timeout 关键字
            rsp = self.fetch(url, headers=headers, verify=False)
        raw = getattr(rsp, 'content', None) or b''
        if not raw:
            return b''
        # 【修复】超大文件不做整段解密：keymp4 是「先全量下载再全量解密」，
        # 500MB+ 的文件会把进程内存和起播时间一起拖死，直接原样返回更安全。
        if len(raw) > 300 * 1024 * 1024:
            return raw
        meta = self._km_parse(raw)
        if meta and meta.get('cenc'):
            data = self._km_decrypt_cenc(raw, meta, key)
            if data:
                return self._km_fix_moov(data, meta)
            return b''
        if meta and meta.get('mdat_start'):
            data = self._km_decrypt_legacy_xor(raw, meta)
            if data:
                return data
        return raw

    def niuniu_m3u8_proxy(self, params):
        url = unquote(self._km_param(params, 'url'))
        line = self._km_param(params, 'line')
        if line == "xm3u8":
            src_type = 'src1'
        elif line == "hema":
            src_type = 'src2'
        elif line == "xiaocao":
            src_type = 'src7'
        else:
            return '未知line'
        if params.get('format') == "ts":
            # 完美重写 TS 分片文件的加密校验重定向
            signed_url = self.hls_sign(src_type, url)
            data = {"Location": signed_url, "Content-Length": "0"}
            return [302, "text/html; charset=utf-8", None, data]
        else:
            try:
                data = self.hema_modify_m3u8(line, url)
            except Exception as e:
                return [502, "text/plain", str(e).encode('utf-8', 'ignore')]
            return [200, "application/vnd.apple.mpegurl", data]

    def hema_modify_m3u8(self, niuniu_line, raw_url):
        if niuniu_line == "xm3u8":
            src_type = 'src1'
        elif niuniu_line == "hema":
            src_type = 'src2'
        elif niuniu_line == "xiaocao":
            src_type = 'src7'
        else:
            return '未知line'
        ck = raw_url.split('?')[1] if '?' in raw_url else ''

        # 使用全量带有校验参数的 m3u8_url 发起请求
        m3u8_url = self.hls_sign(src_type, raw_url)
        m3u8_content = self.fetch(m3u8_url, headers=self.play_headers, verify=False).text
        if not m3u8_content:
            raise ValueError("M3U8为空")
        content = m3u8_content
        parsed = urlparse(raw_url)
        base = f"{parsed.scheme}://{parsed.netloc}{parsed.path.rsplit('/', 1)[0]}/"
        output_lines = []
        for line in content.splitlines():
            stripped_line = line.strip()
            if stripped_line and not stripped_line.startswith('#'):
                if not stripped_line.startswith(('http://', 'https://')):
                    full_url = urljoin(base, stripped_line)
                else:
                    full_url = stripped_line

                # 为每一个切片行（TS）注入原生的 ck 与代理标记
                signed_url = self.proxyurl + f'&line={niuniu_line}&format=ts&url=' + quote(full_url + ('&' + ck if ck else ''), safe='')
                output_lines.append(signed_url)
            else:
                output_lines.append(line)
        return '\n'.join(output_lines)

    def hls_sign(self, src, url):
        replaceEncryptDomain = self.src[src].get('replaceEncryptDomain', 'vT1RQRz8YzlzTgN26pIXNJ7Mi65juwSP')

        # 如果为河马线路且已经成功捕获到动态 play_domain，则强制覆盖原有的 replaceDomain 配置
        if src == 'src2' and self.player_src.get('src2', {}).get('play_domain'):
            replaceDomain = self.player_src['src2']['play_domain']
        else:
            replaceDomain = self.src[src].get('replaceDomain', '')

        hex_time = self.hex_time()
        signUrl = url.split('?')[0]

        if replaceDomain:
            data = signUrl.replace(replaceDomain, replaceEncryptDomain) + hex_time
        else:
            data = signUrl + hex_time

        wsSecret = self.md5(data)
        separator = '&' if '?' in url else '?'
        return f"{url}{separator}wsSecret={wsSecret}&wsTime={hex_time}"

    def md5(self, str):
        md5_hash = hashlib.md5()
        md5_hash.update(str.encode('utf-8'))
        return md5_hash.hexdigest()

    def base64_decode(self, data):
        return base64.b64decode(data).decode('utf-8')

    def src3_parse(self, raw_url):
        """返回 {'url': 视频直链, 'headers': 请求头}；失败返回 {'url': '', 'headers': {}}。"""
        def _pick_url(s):
            s = s.replace(chr(92)+'/', '/') if isinstance(s, str) else ''
            if not (isinstance(s, str) and s.startswith('http')):
                return ''
            if 'yhanwnftm.cc' in s or '/api/videos/' in s or 'play?ep=' in s:
                return ''
            # 兼容 file=xxx.m3u8&sign=... 这类把扩展名放在 query 里的直链
            return s if re.search(r'\.(m3u8|mp4|flv)', s, re.I) else ''

        def _deep_find(o):
            if isinstance(o, str):
                return _pick_url(o)
            if isinstance(o, dict):
                for k in ('url', 'm3u8', 'play_url', 'playUrl', 'video_url', 'src', 'data'):
                    if o.get(k):
                        v = _deep_find(o[k])
                        if v:
                            return v
                for v in o.values():
                    r = _deep_find(v)
                    if r:
                        return r
            elif isinstance(o, list):
                for v in o:
                    r = _deep_find(v)
                    if r:
                        return r
            return ''

        def _parse_headers(hdr_str):
            hdrs = {}
            for line in (hdr_str or '').splitlines():
                if ':' in line:
                    k, v = line.split(':', 1)
                    hdrs[k.strip()] = v.strip()
            return hdrs

        try:
            # 按 ID 形态选择解析链：三段的 shizi 走 src10；数字@集号先用 src11(duanju)，
            # 它按集返回不同地址；src12(mg) 常把同一 ID 的所有集返回成同一个 file，放后面兜底。
            if re.match(r'^\d+@\d+@\d+$', raw_url):
                order = ('src10', 'src4', 'src11', 'src3', 'src6', 'src8', 'src9', 'src5')
            elif re.match(r'^\d+@\d+$', raw_url):
                order = ('src11', 'src12', 'src4', 'src3', 'src6', 'src8', 'src9', 'src5')
            else:
                order = ('src4', 'src11', 'src3', 'src6', 'src8', 'src9', 'src10', 'src5')
            for src_key in order:
                cfg = self.src.get(src_key) or {}
                y = cfg.get('yUrl', '')
                if not y or not raw_url:
                    continue
                if src_key == 'src10' and '_51cg' in raw_url:
                    continue
                try:
                    _r = self.fetch(y + raw_url, headers={'User-Agent': 'okhttp/4.9.0'}, verify=False)
                    j = self._load_api_json(_r.text, y + raw_url)
                except Exception:
                    continue
                if not isinstance(j, dict):
                    continue
                u = (j.get('url') or '').replace('\\/', '/')
                resp_hdrs = _parse_headers(j.get('headers') or '')
                # 1) 直链视频：直接返回，并带上服务端要求的 headers
                if u.startswith('http') and re.search(r'\.(m3u8|mp4|flv)', u, re.I):
                    return {'url': u, 'headers': resp_hdrs}
                # 2) get=1：需要再请求一次 url 字段拿真实播放地址
                if str(j.get('get')) == '1' and u.startswith('http'):
                    try:
                        g_hdrs = dict(resp_hdrs)
                        g_hdrs.setdefault('User-Agent', self.play_headers.get('User-Agent', 'Mozilla/5.0'))
                        g_hdrs.setdefault('Referer', u.rsplit('/', 1)[0] + '/')
                        resp = self.fetch(u, headers=g_hdrs, verify=False).text
                        found = _pick_url(resp)
                        if not found:
                            m = re.search(r'https?://[^\s"\']+', resp)
                            found = _pick_url(m.group(0)) if m else ''
                        if not found:
                            try:
                                dj = json.loads(resp)
                                found = _deep_find(dj)
                            except Exception:
                                pass
                        if found:
                            return {'url': found, 'headers': resp_hdrs}
                    except Exception:
                        pass
                    safe = _pick_url(u)
                    if safe:
                        return {'url': safe, 'headers': resp_hdrs}
                # 3) POST 模式：url + body
                body = j.get('body', '') or ''
                if not (u and body):
                    continue
                headers = dict(resp_hdrs)
                headers.setdefault('Referer', u.rsplit('/', 1)[0] + '/')
                headers.setdefault('User-Agent', self.play_headers.get('User-Agent', 'Mozilla/5.0'))
                try:
                    resp = self.post(u, data=body, headers=headers, verify=False).text
                except Exception:
                    continue
                try:
                    dec = base64.b64decode(resp[::-1].replace('-', '+').replace('_', '/')).decode('utf-8')
                except Exception:
                    dec = resp
                try:
                    dj = json.loads(dec)
                except Exception:
                    dj = None
                found = _deep_find(dj)
                if not found:
                    found = _pick_url(dec)
                if found:
                    return {'url': found, 'headers': resp_hdrs}
            return {'url': '', 'headers': {}}
        except Exception:
            return {'url': '', 'headers': {}}

    def parse_any_parser(self, raw_url):
        # 备用解析器兜底：按优先度遍历所有带解析地址的解析器逐个解析 raw_url，
        # 返回第一个真实可播的 m3u8/mp4/flv 直链；
        # 自动过滤"把 id 原样回显 / 豆瓣降级(null)"的伪解析器。
        try:
            black = ('hema', 'xm3u8', 'xiaocao', 'jzzy', 'leidian', 'paopao')
            tried = 0
            for p in sorted(self.parser, key=lambda x: int(x.get('prio') or 999)):
                pid = p.get('player_id', '')
                u = (p.get('url') or '').strip()
                if not u or pid in black:
                    continue
                if '154.8.141.13' in u:
                    continue
                tried += 1
                if tried > 6:
                    break
                try:
                    _u = u.replace('%s', raw_url)
                    _r = self.fetch(_u, headers={'User-Agent': 'Mozi'}, verify=False)
                    j = self._load_api_json(_r.text, _u)
                except Exception:
                    continue
                if not isinstance(j, dict):
                    continue
                uu = (j.get('url') or '').replace('\\/', '/')
                if uu.startswith('http') and re.search(r'\.(m3u8|mp4|flv)', uu, re.I):
                    return uu
            return ''
        except Exception:
            return ''

    def timestamp(self):
        return str(int(time.time() * 1000))

    def hex_time(self):
        return hex(int(time.time()))[2:]

    def getName(self):
        return '牛牛'

    def isVideoFormat(self, url):
        return any(x in url for x in ['.m3u8', '.mp4', '.flv', '.mkv', '.avi', '.mov', '.wmv', '.webm'])

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass