import re, sys, json, base64
from Crypto.Cipher import AES
from urllib.parse import urljoin, quote
from Crypto.Util.Padding import unpad
from base.spider import Spider

sys.path.append('..')


class Spider(Spider):
    headers = {'User-Agent': 'okhttp/4.12.0'}
    # 解析接口请求头(与 PHP 端一致)
    parse_headers = {'User-Agent': 'okhttp-okgo/jeasonlzy'}
    # 播放器/探测用的浏览器 UA(部分 CDN 对 okhttp 直接 403/404)
    play_ua = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'

    FIXED_CONFIG = {
        'host': 'http://fkcms.lyyytv.cn',
        'cmskey': 'z0afJ8wfCMEuLwDMJCFHwFQmaxCzC5zM',
        'RawPlayUrl': 0,
        # ldmax 内置解析接口(可在源配置 extend 里用 parse_api 覆盖,支持数组)
        'parse_api': 'http://yjy.lyyytv.cn/api/index?parsesId=12&appid=10001&videoUrl='
    }

    # 明确的媒体直链
    MEDIA_RE = re.compile(r'\.(?:mp4|m3u8|flv|avi|mkv|ts|mov|wmv|webm|m4v)(?:[?#]|$)', re.I)
    # 各大站的在线播放页(非直链,需要解析)
    WEB_PAGE_RE = re.compile(
        r'(?:v\.qq\.com|iqiyi\.com|bilibili\.com|youku\.com|mgtv\.com|pptv\.com|sohu\.com|163\.com)', re.I)

    def init(self, extend=''):
        cfg = dict(self.FIXED_CONFIG)
        ext = {}
        if isinstance(extend, str) and extend.strip():
            try:
                ext = json.loads(extend)
            except Exception:
                ext = {}
        elif isinstance(extend, dict):
            ext = extend

        if ext.get('host'):
            cfg['host'] = str(ext['host']).strip()
        if ext.get('cmskey'):
            cfg['cmskey'] = str(ext['cmskey']).strip()
        if ext.get('RawPlayUrl') is not None:
            cfg['RawPlayUrl'] = ext['RawPlayUrl']

        self.host = str(cfg['host']).strip().rstrip('/')
        self.cmskey = str(cfg.get('cmskey', ''))
        self.raw_play_url = 1 if str(cfg.get('RawPlayUrl', 0)) == '1' else 0

        apis = ext.get('parse_api') or cfg.get('parse_api') or []
        if isinstance(apis, str):
            apis = [apis]
        self.parse_apis = [str(a).strip() for a in apis if str(a).strip()]
        # 分片代理默认关闭,避免在未支持该机制的壳上改变原有播放链路
        self.proxy_enable = bool(ext.get('localProxy') or ext.get('proxy'))

    # ------------------------------------------------------------------ 解密
    def ldmax_decrypt(self, encrypted_base64, depth=0):
        # 对应 PHP 的 LdmaxDecryptor::decrypt,递归解密 ldmax.cooom 加密链接
        if depth > 5:
            return None
        # 严格 base64 解码(对应 PHP base64_decode 第二参 true),
        # 非法 base64(如明文URL)直接原样返回
        cleaned = re.sub(r'\s+', '', str(encrypted_base64 or ''))
        try:
            decoded = base64.b64decode(cleaned, validate=True).decode('utf-8', errors='ignore')
        except Exception:
            return cleaned
        url = re.sub(r'\s+', '', decoded)
        if 'ldmax.cooom' not in url:
            return url
        path = re.sub(r'https?://ldmax\.cooom/', '', url)
        if len(path) < 16:
            return None
        key = path[:16][::-1].encode('utf-8')
        ciphertext_b64 = re.sub(r'\s+', '', path[16:])
        try:
            ciphertext = base64.b64decode(ciphertext_b64, validate=True)
        except Exception:
            return None
        try:
            cipher = AES.new(key, AES.MODE_CBC, key)
            decrypted = cipher.decrypt(ciphertext)
        except Exception:
            return None
        if decrypted:
            pad = decrypted[-1]
            if 0 < pad <= 16:
                decrypted = decrypted[:-pad]
        result = decrypted.decode('utf-8', errors='ignore').strip()
        if 'ldmax.cooom' in result:
            return self.ldmax_decrypt(base64.b64encode(result.encode('utf-8')).decode('utf-8'), depth + 1)
        return result

    def lvdou(self, text):
        # 详情接口里的 lvdou+ 密文,key/iv 均取自 cmskey
        text = str(text or '')
        url_prefix = 'lvdou+'
        if not text.startswith(url_prefix):
            return text
        try:
            key = self.cmskey[:16].encode('utf-8')
            iv = self.cmskey[-16:].encode('utf-8')
            cipher = AES.new(key, AES.MODE_CBC, iv)
            ct_bytes = base64.b64decode(text[len(url_prefix):])
            pt_bytes = cipher.decrypt(ct_bytes)
            return unpad(pt_bytes, AES.block_size).decode('utf-8')
        except Exception:
            return text

    # ------------------------------------------------------------- 播放相关
    def play_header(self, url=''):
        # 网盘/云厂商签名直链带 Referer 会返回 400,只能发 UA;本站 CDN 才需要 Referer
        if any(k in str(url) for k in ('pan.wo.cn', 'hydownload', 'cmecloud')):
            return {'User-Agent': self.play_ua}
        return {'User-Agent': self.play_ua, 'Referer': self.host + '/'}

    def is_direct_media(self, url):
        return bool(self.MEDIA_RE.search(str(url or '')))

    def probe_url(self, url, timeout=8):
        # 探测地址是否真的可播:True 可播 / False 不可播 / None 未知
        # 必须用流式请求且不读取响应体,避免探测一个 mp4 时把整个文件拉下来
        try:
            resp = self.fetch(url, headers=self.play_header(url), timeout=timeout, stream=True)
        except Exception:
            return None
        code = getattr(resp, 'status_code', None)
        if code is None:
            code = getattr(resp, 'code', None)
        ctype = ''
        try:
            hdrs = getattr(resp, 'headers', None) or {}
            ctype = str(hdrs.get('Content-Type', '') or hdrs.get('content-type', '')).lower()
        except Exception:
            ctype = ''
        if code is not None and code not in (200, 206):
            return False
        if any(k in ctype for k in ('video', 'mpegurl', 'octet-stream')):
            return True
        if 'html' in ctype:
            return False
        if self.MEDIA_RE.search(str(url)) and code in (200, 206):
            return True
        return None

    def decode_parse_url(self, url):
        # 解析接口返回的是伪装域名 + 密文(如 https://baidu.con/<盐><base64密文>),
        # 算法与 ldmax 同款:AES-CBC,key/iv 均取盐,盐可能正序也可能倒序
        u = str(url or '').strip()
        if not u:
            return None
        if 'ldmax.cooom' in u:
            return self.ldmax_decrypt(u)
        if not re.match(r'^https?://', u):
            return None
        m = re.match(r'^https?://[^/]+/(.+)$', u)
        if not m:
            return u
        path = m.group(1).strip()
        if len(path) < 24:
            return u
        for salt_len in (16, 8, 24, 32):
            salt = path[:salt_len]
            ct_s = path[salt_len:]
            if len(ct_s) < 16:
                continue
            try:
                ct = base64.b64decode(ct_s + '=' * ((4 - len(ct_s) % 4) % 4))
            except Exception:
                continue
            if not ct or len(ct) % 16:
                continue
            for key_s in (salt, salt[::-1]):
                kb = key_s.encode('utf-8')
                if len(kb) not in (16, 24, 32):
                    continue
                try:
                    out = AES.new(kb, AES.MODE_CBC, kb).decrypt(ct)
                except Exception:
                    continue
                txt = out.decode('utf-8', 'ignore')
                hit = re.match(r'(https?://[^\s\x00-\x1f]+)', txt)
                if hit:
                    return hit.group(1).rstrip('\\')
        return u

    def api_parse(self, video_url):
        # 依次尝试内置解析接口,拿到真实播放地址
        if not re.match(r'^https?://', str(video_url or '')):
            return None
        for api in self.parse_apis:
            try:
                target = api + quote(str(video_url), safe='')
                resp = self.fetch(target, headers=self.parse_headers, timeout=20)
                data = resp.json()
            except Exception:
                continue
            if not isinstance(data, dict):
                continue
            real = data.get('url')
            if not real:
                sub = data.get('data')
                if isinstance(sub, dict):
                    real = sub.get('url')
            if not real:
                continue
            real = self.decode_parse_url(str(real))
            if real and re.match(r'^https?://', str(real)):
                return str(real)
        return None

    def ldmax_parse(self, video_url):
        # 老接口保留:先解密再走解析接口(详情页/外部调用兼容)
        decrypted = self.ldmax_decrypt(video_url)
        if not decrypted or not re.match(r'^https?://', str(decrypted)):
            return None
        real = self.api_parse(decrypted)
        if real:
            return {'url': real, 'type': 'video'}
        return None

    def normalize_id(self, video_id):
        vid = str(video_id or '').strip()
        # 兼容壳把 "名称$地址" / 多集串一并传进来的情况
        if '$' in vid:
            vid = vid.rsplit('$', 1)[-1].strip()
        if '#' in vid:
            vid = vid.split('#', 1)[0].strip()
        # 注意:不要再删除 %XX。URL 里的中文文件名就是按 %XX 编码存放的,
        # 直接删掉会变成另一条不存在的路径(历史上就是这样导致全部 404)。
        if vid.startswith('lvdou+'):
            vid = self.lvdou(vid)
        if not re.match(r'^https?://', vid):
            dec = self.ldmax_decrypt(vid)
            if dec and re.match(r'^https?://', str(dec)):
                vid = str(dec)
        return vid

    def direct_result(self, url):
        return {'jx': 0, 'parse': 0, 'playUrl': '', 'url': url, 'header': self.play_header(url)}

    def parse_result(self, url):
        return {'jx': 1, 'parse': 1, 'playUrl': '', 'url': url, 'header': self.play_header(url)}

    def playerContent(self, flag, video_id, vipFlags):
        vid = self.normalize_id(video_id)
        if not vid:
            return self.parse_result(str(video_id or ''))

        # 1. 本站 CDN 地址(.mp4 是占位):解析接口优先,实测它能把伪直链换成
        #    网盘/云厂商签名直链;拿不到再退回探测直链
        if 'lyyytv.cn' in vid:
            real = self.api_parse(vid)
            if real:
                return self.direct_result(real)
            if self.probe_url(vid) is not False:
                return self.direct_result(vid)
            return self.parse_result(vid)

        # 2. 其他真正的媒体直链,直接交给播放器
        if self.is_direct_media(vid):
            return self.direct_result(vid)

        # 3. 伪直链密文 / 各站在线播放页:先走内置解析接口
        real = self.api_parse(vid)
        if real:
            return self.direct_result(real)

        # 4. 兜底:交壳的外置解析/嗅探
        return self.parse_result(vid)

    def raw_url(self, original_url):
        try:
            response = self.fetch(original_url, headers=self.play_header(original_url), timeout=20)
            code = getattr(response, 'status_code', None)
            if code is not None and 300 <= code < 400:
                redirect_location = (getattr(response, 'headers', None) or {}).get('Location')
                if redirect_location:
                    return urljoin(original_url, redirect_location)
            return original_url
        except Exception:
            return original_url

    def check_paly_url(self, content):
        pattern = r"https?://.*(?:\.(?:mp4|m3u8|flv|avi|mkv|ts|mov|wmv|webm)|lyyytv\.cn/)"
        return bool(re.search(pattern, str(content or ''), re.IGNORECASE))

    # ------------------------------------------------------------------ 接口
    def homeVideoContent(self):
        data = self.fetch(f"{self.host}/api.php/app/index_video?token=", headers=self.headers).json()
        videos = []
        for item in (data.get('list') or []):
            videos.extend(item.get('vlist') or [])
        return {'list': videos}

    def homeContent(self, filter):
        data = self.fetch(f"{self.host}/api.php/app/nav?token=", headers=self.headers).json()
        keys = ["class", "area", "lang", "year", "letter", "by", "sort"]
        filters = {}
        classes = []

        for item in (data.get('list') or []):
            jsontype_extend = item.get("type_extend") or {}
            classes.append({"type_name": item.get("type_name", ""), "type_id": item.get("type_id")})

            tid = str(item.get("type_id"))
            has_non_empty_field = False
            for key in keys:
                if key in jsontype_extend and str(jsontype_extend[key]).strip() != "":
                    has_non_empty_field = True
                    break

            if has_non_empty_field:
                filters[tid] = []

            for dkey in jsontype_extend:
                if dkey in keys and str(jsontype_extend[dkey]).strip() != "":
                    values = str(jsontype_extend[dkey]).split(",")
                    value_array = [{"n": v.strip(), "v": v.strip()} for v in values if v.strip() != ""]
                    filters.setdefault(tid, []).append({"key": dkey, "name": dkey, "value": value_array})

        return {"class": classes, "filters": filters}

    def categoryContent(self, tid, pg, filter, extend):
        extend = extend or {}
        query_params = [f"tid={tid}", f"pg={pg}", "limit=18"]
        for k in ('class', 'area', 'lang', 'year'):
            v = extend.get(k)
            if v:
                query_params.append(f"{k}={quote(str(v))}")

        url = f"{self.host}/api.php/app/video?" + "&".join(query_params)
        data = self.fetch(url, headers=self.headers).json()
        if not isinstance(data, dict) or 'list' not in data:
            return {'page': pg, 'pagecount': 1, 'limit': 18, 'total': 0, 'list': []}
        return data

    def searchContent(self, key, quick, pg="1"):
        data = self.fetch(f"{self.host}/api.php/app/search?text={quote(str(key))}&pg={pg}", headers=self.headers).json()
        videos = data.get('list') or []
        for item in videos:
            item.pop('type', None)
        return {'list': videos, 'page': data.get('page', pg)}

    def detailContent(self, ids):
        data = self.fetch(f"{self.host}/api.php/app/video_detail?id={ids[0]}", headers=self.headers).json()['data']
        show, paly_urls = [], []

        for i in (data.get('vod_url_with_player') or []):
            urls = str(i.get('url') or '').split('#')
            urls2 = []
            for j in urls:
                if not j:
                    continue
                parts = j.split('$', 1)
                if len(parts) > 1:
                    # 只解密,不做任何字符裁剪
                    urls2.append(parts[0] + '$' + self.lvdou(parts[1]))
                else:
                    urls2.append(j)
            paly_urls.append('#'.join(urls2))
            show.append(str(i.get('name') or '').strip())

        data.pop('vod_url_with_player', None)
        data['vod_play_from'] = '$$$'.join(show)
        data['vod_play_url'] = '$$$'.join(paly_urls)
        return {'list': [data]}

    def localProxy(self, param):
        # 保持空实现:分片代理依赖具体壳的 proxy 机制,未验证前不改变原有链路
        pass

    def getName(self):
        return '影探4K'

    def isVideoFormat(self, url):
        return self.is_direct_media(url)

    def manualVideoCheck(self):
        return False

    def destroy(self):
        pass