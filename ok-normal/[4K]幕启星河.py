# 幕启星河 (zyapp) TVBox 爬虫 [v1-1224 合并版]
# 基：.py 版版本自适应协议层（APP_VERSIONS + 4011 自动升版）；
# 移植 .py2 版：磁盘缓存 SWR、直播分类、Crypto 可选导入+纯 Python 回退、基类兜底。
VERSION_MARK = '[v1-1224]'
APP_KEY = 'zy-e75233724e35'
APP_SIGNATURE = 'B07F1F20BE536E3E2B80311F6D18FDB15E03E980F9A6EB455831F871C60CD65A'
# 服务端已停用 0.1.0 及更早版本（统一返回 4011 当前版本过旧），旧列表会让首页、分类、筛选、图片全部变空。
# 这里以服务端当前允许的最低版本起步，遇到 4011 时沿列表向上自动换版本，避免一次性写死后再次失效。
APP_VERSIONS = ['0.1.1', '0.1.3', '0.1.6', '0.2.0', '0.2.5', '0.3.0', '0.4.0', '0.5.0', '0.6.0', '0.8.0', '1.0.0', '2.0.0']
_VERSION_STATE = {'index': 0}
APP_VERSION = APP_VERSIONS[0]
APP_BUILD = 1
BOOTSTRAP_URLS = ['http://43.226.59.92:1257/mqxh.txt', 'http://110.42.67.130:7410/mqxh.txt']
import base64
import hashlib
import hmac
import json
import secrets
import struct
from urllib.parse import quote
STD64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
ZY64 = 'ZYXWVUTSRQPONMLKJIHGFEDCBAzyxwvutsrqponmlkjihgfedcba9876543210-_'

def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')

def nonce_hex():
    return secrets.token_hex(8)

def b64decode(value):
    return base64.b64decode(value, validate=True)

def public_fingerprint(public_key):
    return hashlib.sha256(b64decode(public_key)).hexdigest()

def hkdf48(shared, device_id, fingerprint):
    prk = hmac.digest(b'zy-device-v3', shared, 'sha256')
    info = (device_id + '|' + fingerprint).encode('utf-8')
    first = hmac.digest(prk, info + b'\x01', 'sha256')
    second = hmac.digest(prk, first + info + b'\x02', 'sha256')
    return first + second[:16]

def authenticated_device_envelope(envelope, shared, device_id, fingerprint):
    if not envelope.startswith('ZDV1.') or not shared:
        raise ValueError('invalid device envelope/shared secret')
    value = envelope[5:].replace('-', '+').replace('_', '/')
    raw = b64decode(value + '=' * (-len(value) % 4))
    if len(raw) < 48 or (len(raw) - 32) % 16:
        raise ValueError('invalid CBC envelope length')
    iv, ciphertext, tag = (raw[:16], raw[16:-16], raw[-16:])
    material = hkdf48(shared, device_id, fingerprint)
    associated = ('zy-device-key-wrap-v1|' + device_id + '|' + fingerprint).encode('utf-8')
    expected = hmac.digest(material[16:], associated + iv + ciphertext, 'sha256')[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError('device envelope authentication failed')
    return (material[:16], iv, ciphertext)

def pkcs7_unpad(value):
    if not value or len(value) % 16:
        raise ValueError('invalid padded length')
    count = value[-1]
    if not 1 <= count <= 16 or value[-count:] != bytes([count]) * count:
        raise ValueError('invalid PKCS7 padding')
    return value[:-count]

def finish_device_enrollment(response, *, public_key, device_id, ecdh, aes_cbc_decrypt):
    if response.get('code') != 0:
        raise ValueError('device enrollment rejected')
    data = response['data']
    if not all((data.get(k) for k in ('token', 'server_pub', 'env'))):
        raise ValueError('incomplete enrollment response')
    shared = ecdh(data['server_pub'])
    fingerprint = public_fingerprint(public_key)
    key, iv, ciphertext = authenticated_device_envelope(data['env'], shared, device_id, fingerprint)
    meta = json.loads(pkcs7_unpad(aes_cbc_decrypt(key, iv, ciphertext)).decode('utf-8'))
    root = bytes.fromhex(meta['key'].strip())
    if len(root) != 32:
        raise ValueError('device session root must be 32 bytes')
    return {'root': root, 'token': str(data['token']), 'exp': int(data.get('exp') or 0), 'alias': str(meta.get('alias') or ''), 'mode': str(meta.get('mode') or 'aes'), 'req': meta.get('req') is True, 'crypto_on': data.get('crypto_on') is True, 'kdf': data.get('kdf'), 'krot': int(meta.get('krot', data.get('key_rot', 0))), 'kid': str(meta.get('kid', meta.get('alias', ''))), 'kexp': int(meta.get('kexp', data.get('key_exp', 0))), 'metadata': meta}

def purpose_key(root, purpose, version, kid=''):
    if len(root) != 32:
        raise ValueError('session root must be 32 bytes')
    if version == 0:
        return root
    if version == 1:
        msg = 'zy-kdf-v1|' + purpose
    elif version == 2 and kid:
        msg = 'zy-kdf-v2|' + kid + '|' + purpose
    else:
        raise ValueError('unsupported KDF version or missing kid')
    return hmac.digest(root, msg.encode('utf-8'), 'sha256')

def v3_message(*, method, path, ts, nonce, body, app_key, device_id, platform, app_version, device_env, device_fp, authorization, device_token):
    values = ('v3', method, path, str(ts), nonce, hashlib.sha256(body).hexdigest(), app_key, device_id, platform, app_version, device_env, device_fp, authorization, hashlib.sha256(device_token.encode('utf-8')).hexdigest())
    return '\n'.join(values)

def v3_headers(*, signature, device_token, ts, nonce):
    return {'X-Sign-V': '3', 'X-Device-Token': device_token, 'X-Device-Ts': str(ts), 'X-Device-Nonce': nonce, 'X-Device-Sig': signature}

def tunnel_payload(method, path, query=None, body=None, bearer_token=None):
    query_text = '&'.join((k + '=' + quote(v, safe="-_.!~*'()") for k, v in (query or {}).items() if v != ''))
    payload = {'m': method, 'p': path, 'q': query_text}
    if body is not None:
        payload['b'] = body
    if bearer_token is not None:
        payload['h'] = {'Authorization': 'Bearer ' + bearer_token}
    return payload

def _rol32(value, count):
    return (value << count | value >> 32 - count) & 4294967295

def zy_digest(data):
    state = [1779022910, 3144152284, 1013885227, 2773462883, 1359874086, 2600809173, 528712690, 1541445440]
    original_length = len(data)
    padded = data + b'\x80'
    padded += b'\x00' * ((24 - len(padded)) % 32)
    padded += struct.pack('<Q', original_length * 8)
    for offset in range(0, len(padded), 32):
        words = struct.unpack('<8I', padded[offset:offset + 32])
        for _ in range(10):
            for i in range(8):
                value = state[i] + state[i + 1 & 7] & 4294967295
                state[i] = (_rol32(value, 5) ^ words[i]) * 2246822507 & 4294967295
                state[i] ^= _rol32(state[i + 3 & 7], 13)
    return struct.pack('<8I', *state)

def zy_app_header(*, session_key, alias, device_id, method, path, ts, nonce, body):
    mixed = zy_digest(session_key + zy_digest(('zy-mx2|' + device_id).encode('utf-8')))
    message = '\n'.join((method, path, str(ts), nonce, hashlib.sha256(body).hexdigest()))
    signature = zy_digest(mixed + message.encode('utf-8')).hex()
    return 'v1.' + alias + '.' + str(ts) + '.' + nonce + '.' + signature

def zy64encode(value):
    return base64.b64encode(value).decode('ascii').rstrip('=').translate(str.maketrans(STD64, ZY64))

def zy64decode(value):
    if any((c not in ZY64 for c in value)) or len(value) % 4 == 1:
        raise ValueError('invalid ZY base64')
    text = value.translate(str.maketrans(ZY64, STD64))
    return b64decode(text + '=' * (-len(text) % 4))

def layer_key(key, label):
    return hmac.digest(key, ('zy-mx1|' + label).encode('utf-8'), 'sha256')

def hmac_stream(key, seed, size):
    return b''.join((hmac.digest(key, seed + struct.pack('<Q', i), 'sha256') for i in range((size + 31) // 32)))[:size]

def block_permutation(key):
    stream = hmac_stream(key, b'pm', 64)
    perm = list(range(16))
    cursor = 0
    for i in range(15, 0, -1):
        j = (stream[cursor] | stream[cursor + 1] << 8) % (i + 1)
        perm[i], perm[j] = (perm[j], perm[i])
        cursor += 2
    return perm

def permute_blocks(data, permutation):
    out = bytearray(data)
    for offset in range(0, len(data) - 15, 16):
        out[offset:offset + 16] = bytes((data[offset + i] for i in permutation))
    return bytes(out)

def aes_frame_encrypt(plain, key, alias, aes_cbc_encrypt, iv=None):
    iv = secrets.token_bytes(16) if iv is None else iv
    if len(iv) != 16 or not alias or '.' in alias:
        raise ValueError('invalid AES frame IV/alias')
    mask = hmac_stream(layer_key(key, 'L1'), iv[:8], len(plain))
    first = bytes((a ^ b for a, b in zip(plain, mask)))
    second = permute_blocks(first, block_permutation(layer_key(key, 'L2')))
    count = 16 - len(second) % 16
    ciphertext = aes_cbc_encrypt(layer_key(key, 'L3')[:16], iv, second + bytes([count]) * count)
    tag = hmac.digest(layer_key(key, 'L4'), b'zy-a' + iv + ciphertext + alias.encode(), 'sha256')[:16]
    return ('ZK1.' + zy64encode(iv) + '.' + zy64encode(ciphertext) + '.' + zy64encode(tag) + '.' + alias).encode('utf-8')

def aes_frame_decrypt(frame, key, aes_cbc_decrypt, expected_alias=None):
    parts = frame.decode('utf-8').strip().split('.')
    if len(parts) != 5 or parts[0] != 'ZK1':
        raise ValueError('invalid ZK1 frame')
    iv, ciphertext, tag = map(zy64decode, parts[1:4])
    alias = parts[4]
    if len(iv) != 16 or len(tag) != 16 or (not ciphertext) or len(ciphertext) % 16:
        raise ValueError('invalid ZK1 fields')
    if expected_alias is not None and alias != expected_alias:
        raise ValueError('unexpected key alias')
    expected = hmac.digest(layer_key(key, 'L4'), b'zy-a' + iv + ciphertext + alias.encode(), 'sha256')[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError('ZK1 authentication failed')
    second = pkcs7_unpad(aes_cbc_decrypt(layer_key(key, 'L3')[:16], iv, ciphertext))
    permutation = block_permutation(layer_key(key, 'L2'))
    inverse = [0] * 16
    for i, value in enumerate(permutation):
        inverse[value] = i
    first = permute_blocks(second, inverse)
    mask = hmac_stream(layer_key(key, 'L1'), iv[:8], len(first))
    return bytes((a ^ b for a, b in zip(first, mask)))

def negotiated_kdf(session):
    if session.get('kdf') != 1:
        return 0
    return 2 if session.get('krot', 0) >= 2 and session.get('kid') else 1

def signed_transport_headers(*, session, method, path, body, basic_headers, sign_message, ts, device_nonce, app_nonce, platform='android', device_env='', device_fp='', authorization=''):
    headers = dict(basic_headers)
    canonical = v3_message(method=method, path=path, ts=ts, nonce=device_nonce, body=body, app_key=headers['X-App-Key'], device_id=headers['X-Device-Id'], platform=platform, app_version=headers['X-App-Version'], device_env=device_env, device_fp=device_fp, authorization=authorization, device_token=session['token'])
    signature = sign_message(canonical)
    headers.update(v3_headers(signature=signature, device_token=session['token'], ts=ts, nonce=device_nonce))
    if device_env:
        headers['X-Device-Env'] = device_env
    if device_fp:
        headers['X-Device-Fp'] = device_fp
        headers['X-Device-Fp-Ver'] = '2'
    if authorization:
        headers['Authorization'] = authorization
    version = negotiated_kdf(session)
    if version:
        headers['X-Zy-Kdf'] = str(version)
    if session.get('crypto_on'):
        key = purpose_key(session['root'], 'hdr', version, session.get('kid', ''))
        headers['X-Zy-App'] = zy_app_header(session_key=key, alias=session['alias'], device_id=headers['X-Device-Id'], method=method, path=path, ts=ts, nonce=app_nonce, body=body)
    if session.get('crypto_on') and session.get('req'):
        headers['Content-Type'] = 'application/octet-stream'
        headers['X-Zy-Enc'] = session['mode']
    return headers
from pathlib import Path

def aes_ctr(data, key, iv, aes_ecb_encrypt):
    if len(key) != 16 or len(iv) != 16:
        raise ValueError('AES128 CTR key/IV must have 16 bytes')
    counter = int.from_bytes(iv, 'big')
    out = bytearray()
    for offset in range(0, len(data), 16):
        stream = aes_ecb_encrypt(key, counter.to_bytes(16, 'big'))
        if len(stream) != 16:
            raise ValueError('AES callback must return 16 bytes')
        out.extend((a ^ b for a, b in zip(data[offset:offset + 16], stream)))
        counter = counter + 1 & (1 << 128) - 1
    return bytes(out)

def parse_bin_frame(frame):
    frame = bytes(frame)
    if len(frame) < 34 or frame[:4] != b'ZYB1' or frame[4] != 1:
        raise ValueError('invalid ZYB1 prefix/version')
    alias_len = frame[5]
    nonce_at = 6 + alias_len
    ciphertext_at = nonce_at + 12
    if len(frame) < ciphertext_at + 16:
        raise ValueError('truncated ZYB1 frame')
    alias_bytes = frame[6:nonce_at]
    nonce = frame[nonce_at:nonce_at + 8]
    declared_len = struct.unpack('>I', frame[nonce_at + 8:ciphertext_at])[0]
    ciphertext, tag = (frame[ciphertext_at:-16], frame[-16:])
    if len(ciphertext) != declared_len:
        raise ValueError('ZYB1 ciphertext length mismatch')
    return (alias_bytes.decode('utf-8'), nonce, ciphertext, tag)

def bin_frame_decrypt(frame, key, aes_ecb_encrypt, expected_alias=None):
    frame = bytes(frame)
    alias, nonce, ciphertext, tag = parse_bin_frame(frame)
    if expected_alias is not None and alias != expected_alias:
        raise ValueError('unexpected key alias')
    expected = hmac.digest(layer_key(key, 'B3'), b'zy-b' + frame[:-16], 'sha256')[:16]
    if not hmac.compare_digest(tag, expected):
        raise ValueError('ZYB1 authentication failed')
    shifted = aes_ctr(ciphertext, layer_key(key, 'B2')[:16], nonce + bytes(8), aes_ecb_encrypt)
    first = bytes((value - (131 * i + nonce[1] & 255) & 255 for i, value in enumerate(shifted)))
    mask = hmac_stream(layer_key(key, 'B1'), nonce, len(first))
    return bytes((a ^ b for a, b in zip(first, mask)))
import html
import re
from urllib.parse import urljoin

def text(value):
    return '' if value is None else str(value)

def number(value, default=0):
    try:
        return int(value)
    except (ValueError, TypeError, OverflowError):
        return default

def label(value):
    return text(value).replace('$', '＄').replace('#', '＃')

def badge_text(value):
    badge = text(value.get('badge')).strip()
    if not badge:
        return ''
    return badge.upper() if badge.lower() == '4k' else badge

def remark_text(value):
    badge = badge_text(value)
    remark = text(value.get('remarks')).strip()
    total = number(value.get('total') or value.get('serial')) if isinstance(value, dict) else 0
    if not remark and total > 0:
        remark = ('全' if number(value.get('is_end')) else '更新至') + str(total) + '集'
    if badge and remark:
        return badge + '·' + remark
    return badge or remark

def type_label(value):
    raw = value.get('class') if isinstance(value, dict) else None
    if isinstance(raw, list):
        names = [text(v) for v in raw if isinstance(v, (str, int))]
        for name in names:
            if name in ('电影', '剧集', '电视剧', '综艺', '动漫', '短剧', '纪录片'):
                return name
        return names[-1] if names else ''
    return text(raw)

def year_label(value):
    year = text(value.get('year')).strip()
    if re.fullmatch('(19|20)\\d{2}', year):
        return year
    match = re.search('(19|20)\\d{2}', text(value.get('pubdate')))
    return match.group(0) if match else ''

def picture_url(value, base=''):
    raw = text(value).strip()
    if not raw:
        return ''
    if raw.startswith('//'):
        raw = 'http:' + raw
    # 接口 JSON 里部分签名参数中的 '+' 被还原成了空格（如 Signature=SUj MVNQ...），
    # 直接请求会被 CDN 判为 403 导致封面空白，这里把它还原成 '+'。
    head, separator, tail = raw.partition('?')
    if separator:
        raw = head.replace(' ', '%20') + separator + tail.replace(' ', '+')
    else:
        raw = head.replace(' ', '%20')
    if raw.startswith(('http://', 'https://')):
        return raw
    return urljoin(base, raw) if base else raw

def item(value, base=''):
    if not isinstance(value, dict) or not value.get('id'):
        return None
    return {'vod_id': text(value['id']), 'vod_name': text(value.get('name')), 'vod_pic': picture_url(value.get('pic'), base), 'vod_remarks': remark_text(value), 'vod_year': year_label(value), 'vod_area': text(value.get('area')), 'vod_lang': text(value.get('lang')), 'vod_serial': text(value.get('serial') or value.get('total')), 'vod_score': text(value.get('score') or value.get('douban_score')), 'type_name': type_label(value)}

def items(values, base=''):
    return [entry for entry in (item(v, base) for v in (values if isinstance(values, list) else [])) if entry]

def categories(values):
    result = []
    seen = set()

    def visit(rows):
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict):
                continue
            key = text(row.get('id'))
            if key and key not in seen:
                result.append({'type_id': key, 'type_name': text(row.get('name'))})
                seen.add(key)
            visit(row.get('children'))
    visit(values)
    return result

APP_TAB_ORDER = ['2', '1', '4', '3', '5']
# 分类接口异常时的兜底分类，保证 App 顶部“电影/剧集/综艺/动漫/短剧”标签始终存在
DEFAULT_TYPES = [{'type_id': '2', 'type_name': '剧集'}, {'type_id': '1', 'type_name': '电影'}, {'type_id': '4', 'type_name': '动漫'}, {'type_id': '3', 'type_name': '综艺'}, {'type_id': '5', 'type_name': '短剧'}]
ORDER_FILTER = {'key': 'order', 'name': '排序', 'value': [{'n': '综合', 'v': ''}, {'n': '最新', 'v': 'time'}, {'n': '最热', 'v': 'hits'}, {'n': '评分', 'v': 'score'}]}

def order_categories(rows, tabs=None):
    order = []
    for tab in tabs if isinstance(tabs, list) else []:
        code = text(tab.get('cms_type'))
        if code and code not in order:
            order.append(code)
    if not order:
        order = list(APP_TAB_ORDER)
    rank = {}
    for index, code in enumerate(order):
        rank[code] = index
    return sorted(rows, key=lambda row: rank.get(text(row.get('type_id')), 99))

def home_items(data, base=''):
    out = []
    seen = set()
    for section in data.get('sections', []) if isinstance(data, dict) else []:
        if not isinstance(section, dict):
            continue
        for entry in items(section.get('items'), base):
            if entry['vod_id'] not in seen:
                out.append(entry)
                seen.add(entry['vod_id'])
    return out

def pack_episode(vod_id, group, episode):
    data = json.dumps([number(vod_id), number(group), number(episode)], separators=(',', ':')).encode()
    return 'nmys:' + base64.urlsafe_b64encode(data).decode().rstrip('=')

def unpack_episode(value):
    if not isinstance(value, str) or not value.startswith('nmys:') or len(value) > 256:
        raise ValueError('invalid episode reference')
    raw = value[5:]
    decoded = json.loads(base64.urlsafe_b64decode(raw + '=' * (-len(raw) % 4)).decode())
    if not isinstance(decoded, list) or len(decoded) != 3 or any((type(v) is not int for v in decoded)):
        raise ValueError('invalid episode reference')
    if decoded[0] <= 0 or min(decoded[1:]) < 0:
        raise ValueError('invalid episode index')
    return decoded

def detail(data, base=''):
    if not isinstance(data, dict):
        return None
    raw = data.get('item')
    vod = item(raw, base)
    if not vod:
        return None
    vod.update({'vod_actor': text(raw.get('actor')), 'vod_director': text(raw.get('director')), 'vod_content': html.unescape(re.sub('<[^>]*>', '', text(raw.get('content_html') or raw.get('blurb'))))})
    lines = []
    playlists = []
    seen = {}
    for group_index, group in enumerate(data.get('play_groups') or []):
        if not isinstance(group, dict):
            continue
        title = label(group.get('name') or group.get('from') or '线路' + str(group_index + 1))
        seen[title] = seen.get(title, 0) + 1
        if seen[title] > 1:
            title += '·' + str(seen[title])
        episodes = []
        for index, ep in enumerate(group.get('episodes') or []):
            if isinstance(ep, dict):
                episodes.append(label(ep.get('name') or str(index + 1)) + '$' + pack_episode(vod['vod_id'], group_index, index))
        if episodes:
            lines.append(title)
            playlists.append('#'.join(episodes))
    vod['vod_play_from'] = '$$$'.join(lines)
    vod['vod_play_url'] = '$$$'.join(playlists)
    return vod

def media_headers(value):
    if isinstance(value, str):
        result = {}
        for line in value.splitlines():
            if ':' in line:
                k, v = line.split(':', 1)
                result[k.strip()] = v.strip()
        value = result
    if not isinstance(value, dict):
        return {}
    result = {}
    for key, item_value in value.items():
        key = str(key)
        if not isinstance(item_value, (str, int, float)) or any((c in key + str(item_value) for c in '\r\n')) or (not re.fullmatch("[!#$%&'*+.^_`|~0-9A-Za-z-]+", key)):
            continue
        for old_key in list(result):
            if old_key.lower() == key.lower():
                del result[old_key]
        result[key] = str(item_value)
    return result
PLAYER_UA = 'Mozilla/5.0 (Linux; Android 12; M2012K11AC) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36'
RESOLUTION_RE = re.compile('RESOLUTION=(\\d+)x(\\d+)', re.I)

def origin_of(url):
    try:
        parts = urlsplit(url)
    except ValueError:
        return ''
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        return ''
    return parts.scheme + '://' + parts.netloc + '/'

def play_headers(from_code, url, base_headers=None):
    result = dict(base_headers or {})
    lowered = set(key.lower() for key in result)
    origin = origin_of(url)
    if 'user-agent' not in lowered:
        result['User-Agent'] = PLAYER_UA
    if origin and 'referer' not in lowered:
        result['Referer'] = origin
    return result

def best_variant(playlist, playlist_url):
    lines = [line.strip() for line in playlist.splitlines()]
    best_bandwidth = -1
    best_height = -1
    best_uri = ''
    for position, line in enumerate(lines):
        if not line.startswith('#EXT-X-STREAM-INF'):
            continue
        band_match = re.search('BANDWIDTH=(\\d+)', line, re.I)
        band = number(band_match.group(1)) if band_match else -1
        res_match = RESOLUTION_RE.search(line)
        height = number(res_match.group(2)) if res_match else -1
        target = ''
        for follower in lines[position + 1:]:
            if follower and not follower.startswith('#'):
                target = follower
                break
        if not target:
            continue
        if (height, band) > (best_height, best_bandwidth):
            best_height, best_bandwidth, best_uri = height, band, target
    if not best_uri:
        return ''
    return urljoin(playlist_url, best_uri)

def segment_url(playlist):
    for line in playlist.splitlines():
        line = line.strip()
        if line and not line.startswith('#'):
            return line
    return ''

def segment_ok(http, playlist, playlist_url, headers=None, timeout=6):
    target = segment_url(playlist)
    if not target:
        return True
    try:
        response = http.get(urljoin(playlist_url, target), headers=headers or {}, timeout=timeout, stream=True, allow_redirects=True)
        ok = response.status_code in (200, 206)
        chunk = response.raw.read(512, decode_content=True) if ok else b''
        response.close()
        return bool(ok and chunk)
    except requests.RequestException:
        return False

class BitReader:

    def __init__(self, data):
        self.data = data
        self.pos = 0

    def u(self, bits):
        value = 0
        for _ in range(bits):
            index = self.pos >> 3
            if index >= len(self.data):
                raise ValueError('sps truncated')
            value = value << 1 | (self.data[index] >> (7 - (self.pos & 7)) & 1)
            self.pos += 1
        return value

    def ue(self):
        zeros = 0
        while self.u(1) == 0:
            zeros += 1
            if zeros > 31:
                raise ValueError('bad ue')
        return (1 << zeros) - 1 + (self.u(zeros) if zeros else 0)

    def se(self):
        value = self.ue()
        return (value + 1) // 2 if value & 1 else -(value // 2)

def unescape(data):
    out = bytearray()
    index = 0
    while index < len(data):
        if data[index:index + 3] == b'\x00\x00\x03':
            out += b'\x00\x00'
            index += 3
        else:
            out.append(data[index])
            index += 1
    return bytes(out)

def sps_bytes(stream):
    found = -1
    for code in (b'\x00\x00\x01', b'\x00\x00\x00\x01'):
        position = stream.find(code + b'\x67')
        if position >= 0 and (found < 0 or position + len(code) < found):
            found = position + len(code)
    if found < 0:
        return None
    end = len(stream)
    for code in (b'\x00\x00\x01', b'\x00\x00\x00\x01'):
        position = stream.find(code, found)
        if 0 < position < end:
            end = position
    if end - found < 4:
        return None
    return unescape(stream[found + 1:end])

def sps_resolution(sps):
    reader = BitReader(sps)
    profile = reader.u(8)
    reader.u(8)
    reader.u(8)
    reader.ue()
    chroma = 1
    if profile in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
        chroma = reader.ue()
        if chroma == 3:
            reader.u(1)
        reader.ue()
        reader.ue()
        reader.u(1)
        if reader.u(1):
            for index in range(12 if chroma == 3 else 8):
                if reader.u(1):
                    last = 8
                    for _ in range(16 if index < 6 else 64):
                        last = (last + reader.se() + 256) % 256
    reader.ue()
    poc = reader.ue()
    if poc == 0:
        reader.ue()
    elif poc == 1:
        reader.u(1)
        reader.se()
        reader.se()
        for _ in range(reader.ue()):
            reader.se()
    reader.ue()
    reader.u(1)
    width = (reader.ue() + 1) * 16
    height = (reader.ue() + 1) * 16
    frame_only = reader.u(1)
    if not frame_only:
        reader.u(1)
        height *= 2
    reader.u(1)
    if reader.u(1):
        left, right, top, bottom = reader.ue(), reader.ue(), reader.ue(), reader.ue()
        sub_w = 2 if chroma in (1, 2) else 1
        sub_h = 2 if chroma == 1 else 1
        width -= (left + right) * sub_w
        height -= (top + bottom) * sub_h * (2 - frame_only)
    return (width, height) if width > 0 and height > 0 else None

def hevc_sps_bytes(stream):
    found = -1
    for code in (b'\x00\x00\x01', b'\x00\x00\x00\x01'):
        position = stream.find(code + b'\x42\x01')
        if position >= 0 and (found < 0 or position + len(code) < found):
            found = position + len(code)
    if found < 0:
        return None
    end = len(stream)
    for code in (b'\x00\x00\x01', b'\x00\x00\x00\x01'):
        position = stream.find(code, found)
        if 0 < position < end:
            end = position
    if end - found < 8:
        return None
    return unescape(stream[found + 2:end])

def hevc_resolution(sps):
    reader = BitReader(sps)
    reader.u(4)
    sub_layers = reader.u(3)
    reader.u(1)
    reader.u(2)
    reader.u(1)
    reader.u(5)
    reader.u(32)
    reader.u(4)
    reader.u(43)
    reader.u(1)
    reader.u(8)
    flags = []
    for _ in range(sub_layers):
        flags.append((reader.u(1), reader.u(1)))
    if sub_layers > 0:
        for _ in range(sub_layers, 8):
            reader.u(2)
    for profile_present, level_present in flags:
        if profile_present:
            reader.u(2)
            reader.u(1)
            reader.u(5)
            reader.u(32)
            reader.u(44)
        if level_present:
            reader.u(8)
    reader.ue()
    chroma = reader.ue()
    if chroma == 3:
        reader.u(1)
    width = reader.ue()
    height = reader.ue()
    if reader.u(1):
        left, right, top, bottom = reader.ue(), reader.ue(), reader.ue(), reader.ue()
        sub_w = 2 if chroma in (1, 2) else 1
        sub_h = 2 if chroma == 1 else 1
        width -= (left + right) * sub_w
        height -= (top + bottom) * sub_h
    return (width, height) if width > 0 and height > 0 else None

def ts_resolution(data):
    if not data:
        return None
    if data[0] != 0x47:
        offset = data.find(b'\x47')
        if offset < 0:
            return None
        data = data[offset:]
    raw = sps_bytes(data)
    if raw:
        try:
            found = sps_resolution(raw)
            if found:
                return found
        except (ValueError, IndexError):
            pass
    raw = hevc_sps_bytes(data)
    if raw:
        try:
            return hevc_resolution(raw)
        except (ValueError, IndexError):
            return None
    return None

def mp4_resolution(data):
    position = data.find(b'tkhd')
    while position >= 4:
        start = position - 4
        size = struct.unpack('>I', data[start:start + 4])[0]
        if 8 <= size <= 4096 and start + size <= len(data):
            width = struct.unpack('>I', data[start + size - 8:start + size - 4])[0] >> 16
            height = struct.unpack('>I', data[start + size - 4:start + size])[0] >> 16
            if width > 0 and height > 0:
                return (width, height)
        position = data.find(b'tkhd', position + 4)
    return None

def fetch_head(http, url, headers, size, timeout=8, extra=None):
    merged = dict(headers or {})
    merged.update(extra or {})
    try:
        response = http.get(url, headers=merged, timeout=timeout, stream=True, allow_redirects=True)
        body = response.raw.read(size, decode_content=True) or b''
        status = response.status_code
        response.close()
    except requests.RequestException:
        return None
    return body if status in (200, 206) and body else None

def hls_resolution(http, playlist, playlist_url, headers=None, timeout=8, depth=0):
    if depth > 2:
        return None
    if '#EXT-X-STREAM-INF' in playlist:
        variant = best_variant(playlist, playlist_url)
        if not variant:
            return None
        text_body = fetch_head(http, variant, headers, 131072, timeout)
        if not text_body:
            return None
        return hls_resolution(http, text_body.decode('utf-8', 'ignore'), variant, headers, timeout, depth + 1)
    key = None
    iv = None
    target = ''
    for line in playlist.splitlines():
        line = line.strip()
        if line.startswith('#EXT-X-KEY') and 'AES-128' in line:
            uri = re.search('URI="([^"]+)"', line)
            ivm = re.search('IV=0x([0-9A-Fa-f]{32})', line)
            if uri:
                body = fetch_head(http, urljoin(playlist_url, uri.group(1)), headers, 64, timeout)
                if body and len(body) == 16:
                    key = body
                    iv = bytes.fromhex(ivm.group(1)) if ivm else bytes(16)
        elif line and not line.startswith('#'):
            target = line
            break
    if not target:
        return None
    body = fetch_head(http, urljoin(playlist_url, target), headers, 262144, timeout, {'Range': 'bytes=0-262143'})
    if not body:
        return None
    if key:
        body = _aes_cbc_decrypt(key, iv, body[:len(body) // 16 * 16])
    return ts_resolution(body)

def content_range_total(value):
    if not value or '/' not in value:
        return 0
    try:
        return int(value.rsplit('/', 1)[1])
    except ValueError:
        return 0

def mp4_http_resolution(http, url, headers, timeout=8):
    merged = dict(headers or {})
    merged['Range'] = 'bytes=0-1048575'
    total = 0
    body = b''
    try:
        response = http.get(url, headers=merged, timeout=timeout, stream=True, allow_redirects=True)
        body = response.raw.read(1048576, decode_content=True) or b''
        total = content_range_total(response.headers.get('Content-Range')) or int(response.headers.get('Content-Length') or 0)
        status = response.status_code
        response.close()
    except (requests.RequestException, ValueError):
        return None
    if status in (200, 206) and body:
        found = mp4_resolution(body)
        if found:
            return found
    if total > 1048576:
        start = max(0, total - 2097152)
        tail = fetch_head(http, url, headers, 2097152, timeout, {'Range': 'bytes=%d-%d' % (start, total - 1)})
        if tail:
            found = mp4_resolution(tail)
            if found:
                return found
    return None

def media_resolution(http, url, headers=None, kind='', timeout=8, head=None):
    if kind == 'mp4' or urlsplit(url).path.lower().endswith(('.mp4', '.m4v', '.mov')):
        if head:
            found = mp4_resolution(head)
            if found:
                return found
        return mp4_http_resolution(http, url, headers, timeout)
    if head and b'#EXTM3U' in head:
        return hls_resolution(http, head.decode('utf-8', 'ignore'), url, headers, timeout)
    if kind == 'raw':
        if head:
            return ts_resolution(head)
        body = fetch_head(http, url, headers, 262144, timeout, {'Range': 'bytes=0-262143'})
        return ts_resolution(body) if body else None
    playlist = fetch_head(http, url, headers, 131072, timeout)
    if not playlist or b'#EXTM3U' not in playlist:
        return ts_resolution(playlist) if playlist else None
    return hls_resolution(http, playlist.decode('utf-8', 'ignore'), url, headers, timeout)

def stream_probe(http, url, headers=None, timeout=6, deep=False):
    try:
        response = http.get(url, headers=headers or {}, timeout=timeout, stream=True, allow_redirects=True)
        body = response.raw.read(65536 if deep else 8192, decode_content=True) or b''
        status = response.status_code
        response.close()
    except requests.RequestException:
        return None
    if status >= 400 or not body:
        return None
    if b'#EXTM3U' in body:
        text_body = body.decode('utf-8', 'ignore')
        if '#EXT-X-STREAM-INF' in text_body:
            variant = best_variant(text_body, url)
            if variant:
                if deep and not stream_probe(http, variant, headers, timeout, True):
                    return None
                return {'kind': 'hls-master', 'url': variant, 'head': body}
        if deep and not segment_ok(http, text_body, url, headers, timeout):
            return None
        return {'kind': 'hls', 'url': url, 'head': body}
    if b'ftyp' in body[:64]:
        return {'kind': 'mp4', 'url': url, 'head': body}
    head = body[:600].lower()
    if b'<html' in head or b'<!doctype' in head or b'<head' in head:
        return None
    if body[:3] == b'FLV' or body[:1] == b'\x47':
        return {'kind': 'raw', 'url': url, 'head': body}
    path = urlsplit(url).path.lower() if url else ''
    if path.endswith(('.flv', '.ts', '.mkv', '.mp4', '.m3u8', '.mpd')):
        return {'kind': 'raw', 'url': url, 'head': body}
    return None

import os
import tempfile
import threading
import time
import uuid
from urllib.parse import urlsplit
try:
    import requests
except Exception:
    requests = None
try:
    from Crypto.Cipher import AES
    from Crypto.Hash import SHA256
    from Crypto.PublicKey import ECC
    from Crypto.Signature import DSS
except Exception:
    AES = SHA256 = ECC = DSS = None

# ---------- 纯 Python Crypto 回退（无 PyCryptodome 时启用） ----------
def _gf_mul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = ((a << 1) ^ 0x1B) & 0xFF if a & 0x80 else a << 1
        b >>= 1
    return r

def _build_sbox():
    sbox, inv = [], []
    for i in range(256):
        x = 0 if i == 0 else pow(i, 254, 0x11B) if False else None
        # GF(2^8) inverse by brute force (build once, 256*255)
        if i:
            for j in range(1, 256):
                if _gf_mul(i, j) == 1:
                    x = j
                    break
        y = x
        for shift in (1, 2, 3, 4):
            y ^= ((x << shift) | (x >> (8 - shift))) & 0xFF
        sbox.append((y ^ 0x63) & 0xFF)
    inv = [0] * 256
    for i, v in enumerate(sbox):
        inv[v] = i
    return sbox, inv

_SBOX, _INV_SBOX = _build_sbox()
_RCON = [1, 2, 4, 8, 16, 32, 64, 128, 27, 54]

def _aes_expand(key):
    words = [list(key[i:i + 4]) for i in range(0, len(key), 4)]
    nk = len(words)
    for i in range(nk, 4 * (nk + 7)):
        temp = list(words[i - 1])
        if i % nk == 0:
            temp = [_SBOX[temp[1]] ^ _RCON[i // nk - 1], _SBOX[temp[2]], _SBOX[temp[3]], _SBOX[temp[0]]]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        words.append([words[i - nk][j] ^ temp[j] for j in range(4)])
    return words

def _aes_block(block, words, decrypt=False):
    nr = len(words) // 4 - 1
    state = [block[i] ^ words[i // 4][i % 4] if not decrypt else block[i] ^ words[nr * 4 + i // 4][i % 4] for i in range(16)]
    # state index = col*4+row (AES column-major, same as input order)
    def sub(inv=False):
        table = _INV_SBOX if inv else _SBOX
        for i in range(16):
            state[i] = table[state[i]]
    def shift(inv=False):
        old = list(state)
        for row in range(4):
            for col in range(4):
                src = (col - row) % 4 if inv else (col + row) % 4
                state[col * 4 + row] = old[src * 4 + row]
    def mix(inv=False):
        for col in range(4):
            a = state[col * 4:col * 4 + 4]
            if inv:
                state[col * 4:col * 4 + 4] = [
                    _gf_mul(a[0], 14) ^ _gf_mul(a[1], 11) ^ _gf_mul(a[2], 13) ^ _gf_mul(a[3], 9),
                    _gf_mul(a[0], 9) ^ _gf_mul(a[1], 14) ^ _gf_mul(a[2], 11) ^ _gf_mul(a[3], 13),
                    _gf_mul(a[0], 13) ^ _gf_mul(a[1], 9) ^ _gf_mul(a[2], 14) ^ _gf_mul(a[3], 11),
                    _gf_mul(a[0], 11) ^ _gf_mul(a[1], 13) ^ _gf_mul(a[2], 9) ^ _gf_mul(a[3], 14)]
            else:
                state[col * 4:col * 4 + 4] = [
                    _gf_mul(a[0], 2) ^ _gf_mul(a[1], 3) ^ a[2] ^ a[3],
                    a[0] ^ _gf_mul(a[1], 2) ^ _gf_mul(a[2], 3) ^ a[3],
                    a[0] ^ a[1] ^ _gf_mul(a[2], 2) ^ _gf_mul(a[3], 3),
                    _gf_mul(a[0], 3) ^ a[1] ^ a[2] ^ _gf_mul(a[3], 2)]
    def add_rk(rnd):
        for i in range(16):
            state[i] ^= words[rnd * 4 + i // 4][i % 4]
    if not decrypt:
        for rnd in range(1, nr):
            sub(); shift(); mix(); add_rk(rnd)
        sub(); shift(); add_rk(nr)
    else:
        for rnd in range(nr - 1, 0, -1):
            shift(True); sub(True); add_rk(rnd); mix(True)
        shift(True); sub(True); add_rk(0)
    return bytes(state)

def _aes_ecb_encrypt(key, data):
    if AES is not None:
        return AES.new(key, AES.MODE_ECB).encrypt(data)
    words = _aes_expand(key)
    return b''.join(_aes_block(data[i:i + 16], words) for i in range(0, len(data), 16))

def _aes_cbc_encrypt(key, iv, data):
    if AES is not None:
        return AES.new(key, AES.MODE_CBC, iv).encrypt(data)
    words = _aes_expand(key)
    out, prev = [], iv
    for i in range(0, len(data), 16):
        prev = _aes_block(bytes(a ^ b for a, b in zip(data[i:i + 16], prev)), words)
        out.append(prev)
    return b''.join(out)

def _aes_cbc_decrypt(key, iv, data):
    if AES is not None:
        return AES.new(key, AES.MODE_CBC, iv).decrypt(data)
    words = _aes_expand(key)
    out, prev = [], iv
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        out.append(bytes(a ^ b for a, b in zip(_aes_block(block, words, True), prev)))
        prev = block
    return b''.join(out)

# P-256 纯 Python（ECDSA 签名 / ECDH / SEC1 PEM / SPKI DER）
_P256_P = 0xFFFFFFFF00000001000000000000000000000000FFFFFFFFFFFFFFFFFFFFFFFF
_P256_A = _P256_P - 3
_P256_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_P256_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
           0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_P256_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551

def _p256_add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1, z1 = p1
    x2, y2, z2 = p2
    z1z1, z2z2 = z1 * z1 % _P256_P, z2 * z2 % _P256_P
    u1, u2 = x1 * z2z2 % _P256_P, x2 * z1z1 % _P256_P
    s1 = y1 * z2 % _P256_P * z2z2 % _P256_P
    s2 = y2 * z1 % _P256_P * z1z1 % _P256_P
    if u1 == u2:
        if s1 != s2:
            return None
        return _p256_double(p1)
    h = (u2 - u1) % _P256_P
    r = (s2 - s1) % _P256_P
    h2, h3 = h * h % _P256_P, h * h % _P256_P * h % _P256_P
    x3 = (r * r - h3 - 2 * u1 * h2) % _P256_P
    y3 = (r * (u1 * h2 - x3) - s1 * h3) % _P256_P
    return x3, y3, h * z1 % _P256_P * z2 % _P256_P

def _p256_double(p1):
    x, y, z = p1
    if y == 0:
        return None
    yy = y * y % _P256_P
    s = 4 * x % _P256_P * yy % _P256_P
    zz = z * z % _P256_P
    m = (3 * x * x + _P256_A * zz % _P256_P * zz) % _P256_P
    x3 = (m * m - 2 * s) % _P256_P
    y3 = (m * (s - x3) - 8 * yy % _P256_P * yy) % _P256_P
    return x3, y3, 2 * y % _P256_P * z % _P256_P

def _p256_mul(k, point=_P256_G):
    result, addend = None, (point[0], point[1], 1)
    while k:
        if k & 1:
            result = _p256_add(result, addend)
        addend = _p256_double(addend)
        k >>= 1
    if result is None:
        return None
    x, y, z = result
    zi = pow(z, _P256_P - 2, _P256_P)
    zi2 = zi * zi % _P256_P
    return x * zi2 % _P256_P, y * zi2 % _P256_P * zi % _P256_P

def _der_len(n):
    return bytes([n]) if n < 128 else bytes([0x81, n])

def _der_int(v):
    raw = v.to_bytes(max(1, (v.bit_length() + 7) // 8), 'big')
    if raw[0] & 0x80:
        raw = b'\x00' + raw
    return b'\x02' + _der_len(len(raw)) + raw

def _p256_sign(d, message):
    z = int.from_bytes(hashlib.sha256(message).digest(), 'big')
    while True:
        k = secrets.randbelow(_P256_N - 1) + 1
        r = _p256_mul(k)[0] % _P256_N
        if not r:
            continue
        sig_s = pow(k, _P256_N - 2, _P256_N) * (z + r * d) % _P256_N
        if sig_s:
            body = _der_int(r) + _der_int(sig_s)
            return b'\x30' + _der_len(len(body)) + body

def _p256_public_der(d):
    x, y = _p256_mul(d)
    prefix = bytes.fromhex('3059301306072a8648ce3d020106082a8648ce3d030107034200')
    return prefix + b'\x04' + x.to_bytes(32, 'big') + y.to_bytes(32, 'big')

def _p256_export_pem(d):
    x, y = _p256_mul(d)
    pub = b'\x04' + x.to_bytes(32, 'big') + y.to_bytes(32, 'big')
    body = (_der_int(1) + b'\x04\x20' + d.to_bytes(32, 'big')
            + bytes.fromhex('a00a06082a8648ce3d030107')
            + b'\xa1\x44\x03\x42\x00' + pub)
    der = b'\x30' + _der_len(len(body)) + body
    b64 = base64.b64encode(der).decode()
    lines = '\n'.join(b64[i:i + 64] for i in range(0, len(b64), 64))
    return '-----BEGIN EC PRIVATE KEY-----\n' + lines + '\n-----END EC PRIVATE KEY-----\n'

def _p256_parse_pem(pem):
    raw = base64.b64decode(''.join(line.strip() for line in str(pem).splitlines()
                                    if line.strip() and '-----' not in line))
    # SEC1: SEQ { INT 1, OCTET STRING priv, ... }，亦兼容 PKCS8 内嵌 SEC1
    idx = raw.find(b'\x04\x20')
    while idx >= 0:
        cand = int.from_bytes(raw[idx + 2:idx + 34], 'big')
        if 0 < cand < _P256_N:
            return cand
        idx = raw.find(b'\x04\x20', idx + 1)
    raise ValueError('bad EC private key pem')

def _p256_peer_point(der):
    if len(der) < 65 or der[-65] != 4:
        raise ValueError('bad peer public key')
    return (int.from_bytes(der[-64:-32], 'big'),
            int.from_bytes(der[-32:], 'big'))

class ProtocolError(RuntimeError):

    def __init__(self, message, code=0):
        self.code = code
        super().__init__(str(message))

class StateLock:

    def __init__(self, path):
        self.path = path
        self.thread_lock = threading.RLock()
        self.depth = 0
        self.file = None

    def __enter__(self):
        import fcntl
        self.thread_lock.acquire()
        try:
            if self.depth == 0:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.file = os.open(str(self.path) + '.lock', os.O_CREAT | os.O_RDWR, 384)
                fcntl.flock(self.file, fcntl.LOCK_EX)
            self.depth += 1
        except Exception:
            if self.file is not None:
                os.close(self.file)
                self.file = None
            self.thread_lock.release()
            raise
        return self

    def __exit__(self, exc_type, exc, traceback):
        import fcntl
        try:
            self.depth -= 1
            if self.depth == 0 and self.file is not None:
                try:
                    fcntl.flock(self.file, fcntl.LOCK_UN)
                finally:
                    os.close(self.file)
                    self.file = None
        finally:
            self.thread_lock.release()

class Client:
    import builtins as _builtins
    _locks = vars(_builtins).setdefault('_nmys_state_locks_v1', {})
    _locks_guard = vars(_builtins).setdefault('_nmys_state_guard_v1', threading.Lock())

    @staticmethod
    def _default_state_path():
        try:
            from java import jclass
            context = jclass('com.chaquo.python.Python').getPlatform().getApplication()
            directory = str(context.getFilesDir())
        except Exception:
            directory = os.path.join(os.path.expanduser('~'), '.config')
        return os.path.join(directory, 'muqixinghe', 'device-state-v1.json')

    def __init__(self, app_key, signature, bootstrap_urls, state_path=None):
        self.app_key = app_key
        self.signature = signature
        self.bootstrap_urls = list(bootstrap_urls)
        self.state_path = Path(state_path or self._default_state_path()).expanduser().resolve()
        if requests is None:
            raise ProtocolError('运行环境缺少 requests 库')
        self.http = requests.Session()
        self.http.trust_env = False
        with self._locks_guard:
            self.lock = self._locks.setdefault(str(self.state_path), StateLock(self.state_path))
        self.base = ''
        self.state = {}
        self.last_error = ''
        self.commit_failed = False
        self.discovery_checked_at = 0
        with self.lock:
            self._load_state()

    def _load_state(self):
        value = None
        if self.state_path.exists():
            try:
                value = json.loads(self.state_path.read_text('utf-8'))
            except (ValueError, OSError):
                value = None
            if not isinstance(value, dict) or not value.get('device_id') or (not value.get('private_pem')):
                value = None
                try:
                    self.state_path.replace(self.state_path.with_name(self.state_path.name + '.broken'))
                except OSError:
                    pass
        if value is None:
            if ECC is not None:
                pem = ECC.generate(curve='P-256').export_key(format='PEM')
            else:
                pem = _p256_export_pem(secrets.randbelow(_P256_N - 1) + 1)
            self.state = {'device_id': str(uuid.uuid4()), 'private_pem': pem}
            self._save()
        else:
            self.state = value
        self.key = ECC.import_key(self.state['private_pem']) if ECC is not None else None
        self.key_d = int(self.key.d) if self.key is not None else _p256_parse_pem(self.state['private_pem'])
        if self.key is not None:
            der = self.key.public_key().export_key(format='DER')
        else:
            der = _p256_public_der(self.key_d)
        self.public = base64.b64encode(der).decode()
        self.fingerprint = public_fingerprint(self.public)
        self.base = str(self.state.get('base') or '')

    def _save(self):
        with self.lock:
            self.state_path.parent.mkdir(parents=True, exist_ok=True)
            descriptor, temporary = tempfile.mkstemp(prefix='.nmys-', suffix='.tmp', dir=str(self.state_path.parent))
            try:
                with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
                    json.dump(self.state, stream, ensure_ascii=False, separators=(',', ':'))
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, str(self.state_path))
                directory = os.open(str(self.state_path.parent), os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            finally:
                if os.path.exists(temporary):
                    os.unlink(temporary)

    def _sign(self, message):
        if DSS is not None and self.key is not None:
            signature = DSS.new(self.key, 'fips-186-3', encoding='der').sign(SHA256.new(message.encode()))
        else:
            signature = _p256_sign(self.key_d, message.encode())
        return base64.b64encode(signature).decode()

    def _ecdh(self, peer):
        der = base64.b64decode(peer, validate=True)
        if ECC is not None and self.key is not None:
            point = ECC.import_key(der).pointQ * self.key.d
            return int(point.x).to_bytes(32, 'big')
        shared = _p256_mul(self.key_d, _p256_peer_point(der))
        return shared[0].to_bytes(32, 'big')

    def _headers(self):
        return {'User-Agent': 'Dart/3.13 (dart:io)', 'Accept': 'application/json', 'X-App-Key': self.app_key, 'X-App-Version': APP_VERSION, 'X-App-Sign': self.signature, 'X-Platform': 'android', 'X-Device-Id': self.state['device_id'], 'X-Device-Fp': self.fingerprint, 'X-Device-Fp-Ver': '2'}

    def _raw(self, method, path, body=None, params=None, headers=None):
        response = self.http.request(method, self.base + path, data=body, params=params, headers=dict(self._headers(), **headers or {}), timeout=(10, 25), allow_redirects=False)
        if response.status_code != 200:
            raise ProtocolError('HTTP ' + str(response.status_code), response.status_code)
        return response

    def discover(self):
        now = int(time.time())
        if self.base and now - self.discovery_checked_at < 21600:
            return
        previous = self.base
        for url in self.bootstrap_urls:
            try:
                response = self.http.get(url, timeout=(8, 15))
                response.raise_for_status()
                value = response.text.strip()
                parsed = urlsplit(value)
                if len(value) > 2048 or parsed.scheme not in ('https', 'http') or not parsed.hostname or parsed.query or parsed.fragment or parsed.username or parsed.password:
                    continue
                self.base = value.rstrip('/')
                self.discovery_checked_at = now
                self.state['base'] = self.base
                self.state['base_checked_at'] = now
                self._save()
                return
            except (requests.RequestException, ValueError):
                continue
        if previous:
            parsed = urlsplit(previous)
            if parsed.scheme in ('http', 'https') and parsed.hostname and not parsed.query and not parsed.fragment and not parsed.username:
                self.discovery_checked_at = now
                return
        raise ProtocolError('引导服务器暂时不可达')

    def ensure_session(self):
        with self.lock:
            self._load_state()
            pending = number(self.state.get('renewal_pending'), 0)
            if pending and time.time() - pending > 120:
                # 上一次会话提交结果长期得不到确认（网络中断/进程被杀），必须放弃等待重新协商，
                # 否则设备状态会永久卡在“待确认”，表现为首页、分类、筛选全是空的。
                self.state.pop('renewal_pending', None)
                self.commit_failed = False
                self._save()
            elif self.commit_failed or pending:
                raise ProtocolError('设备会话提交结果待确认')
            self.discover()
            previous = self.state.get('session') or {}
            binding = {'app_key': self.app_key, 'app_version': APP_VERSION, 'app_signature': self.signature, 'base': self.base}
            saved_binding = self.state.get('session_binding')
            if isinstance(saved_binding, dict) and saved_binding.get('app_key') != self.app_key:
                raise ProtocolError('设备会话所属应用不匹配')
            reusable = saved_binding == binding
            if reusable and previous.get('token') and min(int(previous.get('kexp', 0)), int(previous.get('exp', 0))) > int(time.time()) + 30:
                return previous
            challenge = self._raw('GET', '/api/v1/security/attest').json()
            if challenge.get('code') != 0:
                raise ProtocolError(challenge.get('msg') or '设备挑战失败', challenge.get('code'))
            challenge = challenge.get('data') or {}
            if challenge.get('required') and challenge.get('mode') != 'soft':
                raise ProtocolError('服务器要求原 APP 的设备证明')
            timestamp = int(time.time())
            nonce = nonce_hex()
            message = '\n'.join(('zy-device-reg-v1', self.state['device_id'], 'android', APP_VERSION, self.public, str(timestamp), nonce))
            payload = {'device_id': self.state['device_id'], 'platform': 'android', 'app_version': APP_VERSION, 'public_key': self.public, 'proof': self._sign(message), 'ts': timestamp, 'nonce': nonce, 'krot': 2}
            if previous.get('token'):
                payload['renew_token'] = previous['token']
                if previous.get('root'):
                    payload['rot_proof'] = hmac.new(bytes.fromhex(previous['root']), b'zy-rot-v1', hashlib.sha256).hexdigest()
            self.state['renewal_pending'] = timestamp
            self._save()
            try:
                response = self._raw('POST', '/api/v1/security/device', body=json_bytes(payload), headers={'Content-Type': 'application/json'}).json()
                if response.get('code') != 0:
                    raise ProtocolError(response.get('msg') or '设备会话建立失败', response.get('code'))
                session = finish_device_enrollment(response, public_key=self.public, device_id=self.state['device_id'], ecdh=self._ecdh, aes_cbc_decrypt=_aes_cbc_decrypt)
                session['root'] = session['root'].hex()
                session['attested'] = response.get('data', {}).get('attested') is True
                self.state['session'] = session
                self.state['session_binding'] = binding
                self.state.pop('renewal_pending', None)
                self._save()
            except Exception:
                self.commit_failed = True
                self.state['session'] = previous
                self.state['renewal_pending'] = timestamp
                raise
            return session

    def request(self, path, query=None, bearer_token=None):
        with self.lock:
            stored = self.ensure_session()
            session = dict(stored, root=bytes.fromhex(stored['root']))
            version = negotiated_kdf(session)
            if session['mode'] != 'aes' or not session.get('crypto_on') or (not session.get('req')):
                raise ProtocolError('服务器加密模式不受支持')
            payload = tunnel_payload('GET', path, query=query, bearer_token=bearer_token)
            body = aes_frame_encrypt(json_bytes(payload), purpose_key(session['root'], 'req', version, session['kid']), session['alias'], _aes_cbc_encrypt)
            headers = signed_transport_headers(session=session, method='POST', path='/api/v1/zy', body=body, basic_headers=self._headers(), sign_message=self._sign, ts=int(time.time()), device_nonce=nonce_hex(), app_nonce=nonce_hex(), device_fp=self.fingerprint)
            response = self._raw('POST', '/api/v1/zy', body=body, headers=headers)
            encoding = response.headers.get('X-Zy-Enc', '').lower()
            key = purpose_key(session['root'], 'resp', version, session['kid'])
            if response.content.startswith(b'ZYB1'):
                plain = bin_frame_decrypt(response.content, key, _aes_ecb_encrypt, session['alias'])
            elif response.content.startswith(b'ZK1.'):
                plain = aes_frame_decrypt(response.content, key, _aes_cbc_decrypt, session['alias'])
            elif encoding:
                raise ProtocolError('无法识别服务器加密响应')
            else:
                plain = response.content
            result = json.loads(plain)
            self._check(result)
            envelope = result.get('data')
            if not isinstance(envelope, dict) or not all((k in envelope for k in ['s', 'b'])):
                raise ProtocolError('接口信封格式错误')
            status = int(envelope['s'])
            if status != 200:
                raise ProtocolError('接口 HTTP ' + str(status), status)
            result = json.loads(base64.b64decode(envelope['b'], validate=True))
            self._check(result)
            return result.get('data')

    @staticmethod
    def _check(result):
        if not isinstance(result, dict) or result.get('code') != 0:
            raise ProtocolError(result.get('msg') or '服务器返回错误' if isinstance(result, dict) else '接口格式错误', result.get('code', 0) if isinstance(result, dict) else 0)

    def close(self):
        self.http.close()
# ---------- 直播分类（移植 .py2 版） ----------
LIVE_NAME = '直播'
LIVE_TAG = 'live'
LIVE_TTL = 300
LIVE_BUCKETS = (('__lv_cctv__', '央视', 'cctv'),
                ('__lv_sat__', '卫视', 'sat'),
                ('__lv_local__', '地方台', 'local'))
TYPES_TTL = 21600
HOME_TTL = 60

def live_bucket(name):
    value = text(name)
    upper = value.upper()
    if upper.startswith('CCTV') or upper.startswith('CGTN') or '央视' in value:
        return 'cctv'
    if '卫视' in value:
        return 'sat'
    return 'local'

def with_live(rows):
    rows = list(rows or [])
    have = set(text(r.get('type_id')) for r in rows if isinstance(r, dict))
    for tid, tname, _bucket in LIVE_BUCKETS:
        if tid not in have:
            rows.append({'type_id': tid, 'type_name': tname})
    return rows

def is_live_id(value):
    value = text(value)
    return value.startswith(LIVE_TAG) and value[len(LIVE_TAG):].isdigit()

def atomic_write_json(path, value):
    directory = os.path.dirname(path)
    if directory:
        os.makedirs(directory, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.mq-', suffix='.tmp', dir=directory or '.')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, ensure_ascii=False, separators=(',', ':'))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            try:
                os.unlink(temporary)
            except OSError:
                pass

# Fixed for CatVod / FongMi Pyramid: inherit base.spider.Spider when available
try:
    from base.spider import Spider as _BaseSpider
except Exception:
    class _BaseSpider:
        def getName(self):
            return getattr(self, "name", "Spider")
        def init(self, extend=""):
            pass
        def homeContent(self, filter):
            return {}
        def homeVideoContent(self):
            return {}
        def categoryContent(self, tid, pg, filter, extend):
            return {}
        def detailContent(self, ids):
            return {}
        def searchContent(self, key, quick, pg="1"):
            return {}
        def playerContent(self, flag, id, vipFlags):
            return {"parse": 0, "url": "", "header": {}}
        def isVideoFormat(self, url):
            return False
        def manualVideoCheck(self):
            return False
        def getDependence(self):
            return []
        def localProxy(self, params):
            return {}

class Spider(_BaseSpider):

    def __init__(self, query_params=None, t4_api=False):
        try:
            super().__init__()
        except Exception:
            pass
        self.query_params = query_params if isinstance(query_params, dict) else {}
        self.t4_api = bool(t4_api)
        self.resolved_urls = set()
        self.client = None
        self.options = {}
        self.cache = {}
        self.details = {}
        self.resolutions = {}
        self.http = requests.Session() if requests is not None else None
        self._disk = None
        self._refreshing = False
        self._live_cache = None
        self.cache_lock = threading.RLock()
        self.last_error = ''

    def getName(self):
        return '幕启星河'

    def getDependence(self):
        return []

    def init(self, extend=''):
        if isinstance(extend, str) and extend.strip():
            try:
                self.options = json.loads(extend)
            except (ValueError, TypeError):
                self.options = {}
        elif isinstance(extend, dict):
            self.options = dict(extend)
        if not isinstance(self.options, dict):
            self.options = {}
        self._client()

    def _client(self):
        if self.client is None:
            state_path = self.options.get('state_path')
            self.client = Client(APP_KEY, APP_SIGNATURE, BOOTSTRAP_URLS, state_path)
        return self.client

    def _base(self):
        # 图片、详情等需要把相对地址补全为完整 URL，base 为空时会退化为相对路径导致封面空白
        try:
            return self._client().base
        except Exception:
            return ''

    def _bump_version(self):
        global APP_VERSION
        index = _VERSION_STATE.get('index', 0) + 1
        if index >= len(APP_VERSIONS):
            return False
        _VERSION_STATE['index'] = index
        APP_VERSION = APP_VERSIONS[index]
        self.client = None
        with self.cache_lock:
            self.cache.clear()
            self.details.clear()
            self._disk = {}
            self._live_cache = None
        try:
            self._save_disk()
        except Exception:
            pass
        return True

    def _request(self, path, query=None, retries=2):
        last = None
        for attempt in range(retries + 1):
            try:
                return self._client().request(path, query, self.options.get('token') or None)
            except ProtocolError as error:
                last = error
                code = getattr(error, 'code', 0)
                if code == 4011 and self._bump_version():
                    continue
                if code in (401, 403, 1003, 2002, 2003, 9001):
                    raise
                time.sleep(0.2 + attempt * 0.3)
            except Exception as error:
                last = error
                if requests is not None and isinstance(error, requests.RequestException):
                    # 网络层失败通常是引导地址/入口 IP 变了，强制下一次重新拉取引导信息
                    self._reset_discovery()
                time.sleep(0.2 + attempt * 0.3)
        if last is None:
            raise ProtocolError('服务器请求失败')
        raise last

    def _reset_discovery(self):
        client = self.client
        if client is not None:
            client.discovery_checked_at = 0

    def _fetch(self, key, path, query=None, ttl=60, retries=2):
        with self.cache_lock:
            old = self.cache.get(key)
            if old and old[0] > time.time():
                return old[1]
        value = self._request(path, query, retries)
        with self.cache_lock:
            self.cache[key] = (time.time() + ttl, value)
        self.last_error = ''
        return value

    # ---------- 首页磁盘缓存 + stale-while-revalidate（移植 .py2 版） ----------
    def _cache_path(self):
        try:
            directory = os.path.dirname(str(self._client().state_path))
        except Exception:
            directory = os.path.dirname(Client._default_state_path())
        return os.path.join(directory, 'home-cache-v1.json')

    def _load_disk(self):
        if self._disk is not None:
            return self._disk
        cache = {}
        try:
            with open(self._cache_path(), 'r', encoding='utf-8') as stream:
                value = json.load(stream)
            if isinstance(value, dict):
                cache = value
        except Exception:
            cache = {}
        self._disk = cache
        return cache

    def _save_disk(self):
        try:
            atomic_write_json(self._cache_path(), self._disk or {})
        except Exception:
            pass

    def _disk_home(self, want_filters):
        """磁盘缓存命中时直接组装首页（热开 0 请求），未命中返回 None。"""
        cache = self._load_disk()
        if cache.get('types') is None and cache.get('home') is None:
            return None
        data = cache.get('home') if isinstance(cache.get('home'), dict) else {}
        rows = order_categories(categories(cache.get('types')),
                                data.get('tabs') if isinstance(data, dict) else None)
        if not rows:
            rows = [dict(row) for row in DEFAULT_TYPES]
        rows = with_live(rows)
        result = {'class': rows, 'filters': {},
                  'list': home_items(data, self._base())}
        if want_filters:
            stored = cache.get('filters') or {}
            for row in rows:
                value = stored.get(row['type_id'])
                if isinstance(value, list) and value:
                    result['filters'][row['type_id']] = value
                elif text(row['type_id']).isdigit():
                    result['filters'][row['type_id']] = [
                        dict(ORDER_FILTER, value=[dict(o) for o in ORDER_FILTER['value']])]
        stale = (time.time() - number(cache.get('types_at')) > TYPES_TTL
                 or time.time() - number(cache.get('home_at')) > HOME_TTL)
        if stale:
            self._kick_refresh()
        return result

    def _store_disk_home(self, types, data, filters=None):
        try:
            cache = self._load_disk()
            if types:
                cache['types'] = types
                cache['types_at'] = int(time.time())
            if isinstance(data, dict) and data:
                cache['home'] = data
                cache['home_at'] = int(time.time())
            if filters:
                stored = cache.setdefault('filters', {})
                stored.update(filters)
            self._save_disk()
        except Exception:
            pass

    def _kick_refresh(self):
        with self.cache_lock:
            if self._refreshing:
                return
            self._refreshing = True
        thread = threading.Thread(target=self._refresh_worker,
                                  name='muqixinghe-refresh')
        thread.daemon = True
        thread.start()

    def _refresh_worker(self):
        try:
            types = self._request('/api/v1/types', retries=1)
            data = self._request('/api/v1/home', retries=1)
            filters = {}
            for row in categories(types)[:30]:
                if not text(row['type_id']).isdigit():
                    continue
                try:
                    filters[row['type_id']] = self._filters(row['type_id'])
                except Exception:
                    continue
            self._store_disk_home(types, data, filters)
            with self.cache_lock:
                self.cache.pop('types', None)
                self.cache.pop('home', None)
        except Exception:
            pass
        finally:
            with self.cache_lock:
                self._refreshing = False

    # ---------- 直播（移植 .py2 版） ----------
    def _live_channels(self):
        with self.cache_lock:
            entry = self._live_cache
            if entry and entry[0] > time.time():
                return entry[1]
        data = self._request('/api/v1/live/channels')
        rows = []
        for group in (data if isinstance(data, list) else []):
            if not isinstance(group, dict):
                continue
            for chan in (group.get('channels') if isinstance(group.get('channels'), list) else []):
                if not isinstance(chan, dict) or not text(chan.get('id')):
                    continue
                rows.append({'group': text(group.get('name')),
                             'id': text(chan.get('id')),
                             'name': text(chan.get('name')),
                             'url': text(chan.get('url')),
                             'logo': picture_url(chan.get('logo'), self._base())})
        with self.cache_lock:
            self._live_cache = (time.time() + LIVE_TTL, rows)
        return rows

    @staticmethod
    def _live_bucket_of_tid(tid):
        for tid_, _name, bucket in LIVE_BUCKETS:
            if text(tid) == tid_:
                return bucket
        return ''

    def _live_category(self, bucket, page):
        size = 20
        try:
            rows = [c for c in self._live_channels()
                    if live_bucket(c['name']) == bucket]
        except Exception as error:
            return {'list': [], 'page': page, 'pagecount': 1,
                    'limit': size, 'total': 0, 'msg': self._fail(error)}
        start = (page - 1) * size
        return {'list': [{'vod_id': LIVE_TAG + c['id'],
                          'vod_name': c['name'] or c['id'],
                          'vod_pic': c['logo'],
                          'vod_remarks': c['group']}
                         for c in rows[start:start + size]],
                'page': page,
                'pagecount': max(1, (len(rows) + size - 1) // size),
                'limit': size, 'total': len(rows)}

    def _live_detail(self, live_id):
        cid = text(live_id)[len(LIVE_TAG):]
        name, logo, group = cid, '', ''
        for chan in self._live_channels():
            if chan['id'] == cid:
                name, logo, group = chan['name'] or cid, chan['logo'], chan['group']
                break
        return {'vod_id': LIVE_TAG + cid, 'vod_name': name,
                'vod_pic': logo, 'vod_remarks': group or LIVE_NAME,
                'type_name': LIVE_NAME, 'vod_play_from': LIVE_NAME,
                'vod_play_url': LIVE_NAME + '$' + LIVE_TAG + cid,
                'vod_content': '实时直播频道'}

    def _live_play(self, live_id):
        try:
            cid = text(live_id)[len(LIVE_TAG):]
            chan = None
            for entry in self._live_channels():
                if entry['id'] == cid:
                    chan = entry
                    break
            if chan is None:
                raise ProtocolError('直播频道不存在')
            url = chan['url'].strip()
            if urlsplit(url).scheme not in ('http', 'https'):
                data = self._request('/api/v1/live/resolve',
                                     {'id': cid, 'url': url})
                url = text(data.get('url')).strip() if isinstance(data, dict) else ''
            if urlsplit(url).scheme not in ('http', 'https'):
                raise ProtocolError('直播地址解析失败')
            self._remember(url)
            return {'parse': 0, 'playUrl': '', 'url': url,
                    'header': {'User-Agent': 'okhttp/3.12'}}
        except Exception as error:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {},
                    'msg': self._fail(error)}

    def _detail(self, vid):
        with self.cache_lock:
            old = self.details.get(vid)
            if old and old[0] > time.time():
                return old[1]
        data = self._request('/api/v1/vod/detail/' + str(vid))
        with self.cache_lock:
            if len(self.details) >= 32:
                for stale in list(self.details)[:16]:
                    self.details.pop(stale, None)
            self.details[vid] = (time.time() + 180, data)
        return data

    def _fail(self, error):
        code = getattr(error, 'code', 0)
        if type(code) is not int or not 0 < code < 1000000:
            code = 0
        messages = {1003: '当前账号无播放权限', 2002: '当前线路解析失败，请切换其他线路', 401: '登录状态已失效', 403: '服务器拒绝请求', 429: '请求过于频繁，请稍后重试'}
        if isinstance(error, ProtocolError):
            self.last_error = messages.get(code, '服务器请求失败') + ('（' + str(code) + '）' if code else '')
        else:
            self.last_error = '请求失败，请稍后重试'
        return self.last_error

    def _filters(self, tid):
        data = self._fetch('filters:' + str(tid), '/api/v1/vod/filters', {'type_id': str(tid)}, 21600, retries=3)
        # 与 App 分类页保持一致：类型、地区、年份、语言、排序（App 配置 ext_year_first=0）
        result = []
        for key, title in [('class', '类型'), ('area', '地区'), ('year', '年份'), ('lang', '语言')]:
            values = data.get(key) if isinstance(data, dict) else None
            if not isinstance(values, list) or not values:
                continue
            items_list = []
            for v in values:
                if not isinstance(v, (str, int)):
                    continue
                name = text(v).strip()
                if not name or any(entry['v'] == name for entry in items_list):
                    continue
                items_list.append({'n': name, 'v': name})
            if items_list:
                result.append({'key': key, 'name': title, 'value': [{'n': '全部', 'v': ''}] + items_list})
        result.append(dict(ORDER_FILTER, value=[dict(option) for option in ORDER_FILTER['value']]))
        return result

    def homeContent(self, filter=False):
        try:
            cached = self._disk_home(bool(filter))
            if cached is not None and cached['list']:
                return cached
        except Exception:
            cached = None
        result = {'class': [], 'filters': {}, 'list': []}
        errors = []
        try:
            try:
                types = self._fetch('types', '/api/v1/types', ttl=21600)
            except Exception as error:
                errors.append(self._fail(error))
                types = []
            # 首次请求才会完成入口发现，base 必须在请求之后再取，否则图片会被拼成相对地址而无法显示
            base = self._base()
            try:
                data = self._fetch('home', '/api/v1/home', ttl=60)
            except Exception as error:
                errors.append(self._fail(error))
                data = {}
            rows = order_categories(categories(types), data.get('tabs') if isinstance(data, dict) else None)
            if not rows:
                rows = [dict(row) for row in DEFAULT_TYPES]
            rows = with_live(rows)
            result['class'] = rows
            self._store_disk_home(types, data)
            result['list'] = home_items(data, base)
            if not result['list']:
                # 首页推荐接口异常时的兜底：用第一个分类的列表填满首页，避免出现“只有标签没有内容”
                try:
                    fallback = self._request('/api/v1/vod/list', {'type_id': rows[0]['type_id'], 'page': '1', 'size': '30'}, retries=1)
                    result['list'] = items(fallback.get('list'), self._base())
                except Exception:
                    pass
            if filter:
                def load_filters(row):
                    try:
                        return self._filters(row['type_id'])
                    except Exception:
                        # 筛选接口失败时至少保留“排序”，否则 App 分类页不会显示筛选栏
                        return [dict(ORDER_FILTER, value=[dict(option) for option in ORDER_FILTER['value']])]

                vod_rows = [row for row in rows if text(row['type_id']).isdigit()]
                try:
                    from concurrent.futures import ThreadPoolExecutor
                    with ThreadPoolExecutor(max_workers=4) as pool:
                        values = list(pool.map(load_filters, vod_rows))
                except Exception:
                    values = [load_filters(row) for row in vod_rows]
                for row, value in zip(vod_rows, values):
                    result['filters'][row['type_id']] = value
                self._store_disk_home(None, None, dict(result['filters']))
        except Exception as error:
            errors.append(self._fail(error))
        if errors and not result['list'] and cached is not None:
            return cached
        if errors and not result['list']:
            result['msg'] = errors[-1]
        return result

    def homeVideoContent(self):
        try:
            cached = self._disk_home(False)
            if cached is not None and cached['list']:
                return {'list': cached['list']}
        except Exception:
            pass
        try:
            data = self._fetch('home', '/api/v1/home', ttl=60)
            base = self._base()
            rows = home_items(data, base)
            if not rows:
                fallback = self._request('/api/v1/vod/list', {'type_id': '2', 'page': '1', 'size': '30'}, retries=1)
                rows = items(fallback.get('list'), self._base())
            return {'list': rows}
        except Exception as error:
            return {'list': [], 'msg': self._fail(error)}

    @staticmethod
    def _page(data, page, base, limit=20):
        rows = items(data.get('list'), base) if isinstance(data, dict) else []
        total = max(0, number(data.get('total'))) if isinstance(data, dict) else 0
        size = max(1, number(data.get('size'), limit)) if isinstance(data, dict) else limit
        return {'list': rows, 'page': page, 'pagecount': max(1, (total + size - 1) // size), 'limit': size, 'total': total}

    def categoryContent(self, tid, pg, filter=False, extend=None):
        page = max(1, number(pg, 1))
        bucket = self._live_bucket_of_tid(tid)
        if bucket:
            return self._live_category(bucket, page)
        query = {'type_id': text(tid), 'page': str(page), 'size': '20'}
        if isinstance(extend, str):
            try:
                extend = json.loads(extend)
            except (ValueError, TypeError):
                extend = {}
        for key in ['class', 'area', 'year', 'lang', 'order']:
            value = (extend or {}).get(key) if isinstance(extend, dict) else None
            if isinstance(value, (str, int)) and str(value):
                query[key] = str(value)
        try:
            data = self._request('/api/v1/vod/list', query, retries=2)
            return self._page(data, page, self._base())
        except Exception as error:
            return {'list': [], 'page': page, 'pagecount': page, 'limit': 20, 'total': 0, 'msg': self._fail(error)}

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        result = []
        try:
            if isinstance(ids, (str, int)):
                ids = [ids]
            for value in (ids or [])[:5]:
                if is_live_id(value):
                    result.append(self._live_detail(value))
                    continue
                vid = number(value)
                if vid <= 0:
                    continue
                data = self._detail(vid)
                row = detail(data, self._base())
                if row:
                    result.append(row)
            return {'list': result}
        except Exception as error:
            return {'list': result, 'msg': self._fail(error)}

    def searchContent(self, key, quick=False, pg='1'):
        page = max(1, number(pg, 1))
        try:
            data = self._request('/api/v1/search', {'kw': text(key), 'page': str(page)}, retries=2)
            return self._page(data, page, self._base())
        except Exception as error:
            return {'list': [], 'page': page, 'pagecount': page, 'limit': 20, 'total': 0, 'msg': self._fail(error)}

    def searchContentPage(self, key, quick=False, pg='1'):
        return self.searchContent(key, quick, pg)

    def _remember(self, url):
        if not url:
            return
        with self.cache_lock:
            if len(self.resolved_urls) >= 256:
                self.resolved_urls.pop()
            self.resolved_urls.add(url)

    def _play_url(self, vid, group, episode):
        data = self._request('/api/v1/vod/play/' + str(vid) + '/' + str(group + 1) + '/' + str(episode + 1), None, retries=2)
        value = data.get('episode') if isinstance(data, dict) else None
        if not isinstance(value, dict):
            raise ProtocolError('服务器未返回播放信息')
        url = text(value.get('url')).strip()
        if value.get('encrypted') or value.get('drm'):
            raise ProtocolError('此线路需要原 APP 的专用解码器', 9001)
        if urlsplit(url).scheme not in ('http', 'https'):
            raise ProtocolError('播放地址为空或无效')
        headers = media_headers(data.get('headers'))
        for key, item_value in media_headers(value.get('headers')).items():
            for old_key in list(headers):
                if old_key.lower() == key.lower():
                    del headers[old_key]
            headers[key] = item_value
        return url, headers, text(data.get('group'))

    def _line_candidates(self, vid, group, episode):
        data = self._detail(vid)
        groups = [g for g in (data.get('play_groups') or []) if isinstance(g, dict)] if isinstance(data, dict) else []
        active = [group] if 0 <= group < len(groups) else []
        code = text(groups[group].get('from')) if active else ''
        others = []
        for index, entry in enumerate(groups):
            if index in active or not (entry.get('episodes') or []):
                continue
            others.append(index)
        others.sort(key=lambda index: (0 if text(groups[index].get('from')) == code else 1, 0 if '4k' in (text(groups[index].get('name')) + text(groups[index].get('from'))).lower() else 1, index))
        result = []
        for index in active + others:
            episodes = groups[index].get('episodes') or []
            if not episodes:
                continue
            cursor = episode if 0 <= episode < len(episodes) else len(episodes) - 1
            result.append((index, max(0, cursor)))
        return result, groups

    def _resolution(self, url, headers, kind, head=None):
        key = url[:96]
        with self.cache_lock:
            cached = self.resolutions.get(key)
            if cached and cached[0] > time.time():
                return cached[1]
        try:
            found = media_resolution(self.http, url, headers, kind, 8, head)
        except Exception:
            found = None
        with self.cache_lock:
            if len(self.resolutions) >= 96:
                for stale in list(self.resolutions)[:48]:
                    self.resolutions.pop(stale, None)
            self.resolutions[key] = (time.time() + 600, found)
        return found

    def playerContent(self, flag, id, vipFlags=None):
        if is_live_id(id):
            return self._live_play(id)
        try:
            vid, group, episode = unpack_episode(id)
            try:
                candidates, _ = self._line_candidates(vid, group, episode)
            except Exception:
                candidates = [(group, episode)]
            if not candidates:
                candidates = [(group, episode)]
            want4k = '4K' in text(flag).upper()
            first_url = ''
            first_headers = {}
            best = None
            last_error = None
            for order, (index, cursor) in enumerate(candidates[:4 if want4k else 5]):
                try:
                    url, headers, _ = self._play_url(vid, index, cursor)
                except Exception as error:
                    last_error = error
                    continue
                headers = play_headers(text(flag), url, headers)
                probe = stream_probe(self.http, url, headers, 6 if order == 0 else 5, order == 0)
                if not probe:
                    last_error = ProtocolError('线路响应异常，已切换备用线路')
                    if not first_url:
                        first_url, first_headers = url, headers
                    continue
                final = probe.get('url') or url
                if not want4k:
                    self._remember(url)
                    self._remember(final)
                    return {'parse': 0, 'playUrl': '', 'url': final, 'header': headers}
                if not first_url:
                    first_url, first_headers = final, headers
                found = self._resolution(final, headers, probe.get('kind'), probe.get('head'))
                width = found[0] if found else 0
                if width >= 3400:
                    self._remember(url)
                    self._remember(final)
                    return {'parse': 0, 'playUrl': '', 'url': final, 'header': headers}
                if width and (best is None or width > best[0]):
                    best = (width, found[1], url, final, headers)
            if best:
                self._remember(best[2])
                self._remember(best[3])
                result = {'parse': 0, 'playUrl': '', 'url': best[3], 'header': best[4], 'msg': '该片暂无真 4K 源，已选择最高画质 ' + str(best[1]) + 'P'}
                return result
            if first_url:
                self._remember(first_url)
                return {'parse': 0, 'playUrl': '', 'url': first_url, 'header': first_headers}
            if last_error is None:
                last_error = ProtocolError('没有可用的播放线路')
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {}, 'msg': self._fail(last_error)}
        except Exception as error:
            return {'parse': 0, 'playUrl': '', 'url': '', 'header': {}, 'msg': self._fail(error)}

    def isVideoFormat(self, url):
        if not isinstance(url, str):
            return False
        with self.cache_lock:
            if url in self.resolved_urls:
                return True
        try:
            return bool(re.search('\\.(m3u8|mp4|mpd|flv|mkv|ts)$', urlsplit(url).path, re.I))
        except ValueError:
            return False

    def manualVideoCheck(self):
        return False

    def action(self, action):
        if action == 'version':
            return '幕启星河 ' + VERSION_MARK + ' ' + APP_VERSION + ' / build ' + str(APP_BUILD) + ' / mapping-1'
        return self.last_error if action == 'status' else ''

    def localProxy(self, params):
        return {}

    def destroy(self):
        if self.client is not None:
            self.client.close()
        try:
            if self.http is not None:
                self.http.close()
        except Exception:
            pass
        with self.cache_lock:
            self.cache.clear()
            self.resolved_urls.clear()
        self.details.clear()
