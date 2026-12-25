# -*- coding: utf-8 -*-
# 17c TVBox Python spider（过滤版）
#
# 站点是 Vue 单页 + 加密接口：GET /v1/vod、/v1/vod/{id}，返回
# {data: AES密文, key: RSA加密的AES密钥}，密钥写死在前端 JS 里，
# 本脚本用纯 Python 实现 RSA(PKCS#1 v1.5) + AES-CBC 解密，无第三方依赖。
#
# 内容过滤（硬编码，不可通过配置打开）：
#   只放行商业制作类目：日韩(中文字幕/有码/无码)、传媒各厂牌、欧美。
#   「国产」整类（含偷拍自拍/重磅泄密/网红明星/热门校园/家庭乱伦等子类）
#   和「动漫」整类全部屏蔽；搜索和详情/播放时逐条校验 cate_id，
#   不在白名单的一律不返回播放地址。
#
# 主站域名天天换：HOST 是当前可用镜像，失效后把新镜像地址填到
# TVBox 配置的 ext 字段（或改下面 HOST 一行）即可，其余不用动。

import base64
import json
import re
from urllib.parse import quote

import requests

try:
    import urllib3
    urllib3.disable_warnings()
except Exception:
    pass

from base.spider import Spider

# ---------------- RSA 私钥（取自站点前端 JS，512 位） ----------------
_RSA_KEY_B64 = (
    "MIIBVAIBADANBgkqhkiG9w0BAQEFAASCAT4wggE6AgEAAkEA0E9Nsuz6jYF+JeLqKaL1LkZyg0Wl4xPIwEzlDrO4UOMYGX1WG+nqf9ovpplgThgLcyoRM1YFshGFOrkAiHEZqwIDAQABAkABvEdncDX+K9ADPMq6ohLs2cVmdpQVOjr37ywRXUnx0o6skjM3Yg45uw3lpobrkckep0NxqrINeSsrY29hA3ZBAiEA8rnQiqs6hXw8tLIBk0i2i7tqai9xew/lD/wDGQdtvdECIQDbs6kkuEs9us9avgF/JO7F13OmlDzR0lzrIzujxvLSuwIgW+BX/tVXnoVrWR50GDMS3gt/+VeiBen7U7SZ25SDRrECIBhIx41zgX2VRI43KlsvbeUYZ4QmJoLaycKD5ne36ec5AiEA44AwFDoD1qf1wIZ152QxrkZgGMyKG6c836lRB5VdiME="
)


def _read_len(d, i):
    l = d[i]
    i += 1
    if l & 0x80:
        n = l & 0x7F
        l = int.from_bytes(d[i:i + n], "big")
        i += n
    return l, i


def _read_tlv(d, i):
    tag = d[i]
    i += 1
    l, i = _read_len(d, i)
    return tag, d[i:i + l], i + l


def _der_ints(der):
    _, body, _ = _read_tlv(der, 0)
    out, i = [], 0
    while i < len(body):
        tag, val, i = _read_tlv(body, i)
        if tag == 0x02:
            out.append(int.from_bytes(val, "big"))
        elif tag == 0x04:  # PKCS8 octet string 包着 RSAPrivateKey
            out.extend(_der_ints(val))
    return out


_INTS = _der_ints(base64.b64decode(_RSA_KEY_B64))
_RSA_N = max(_INTS)
_RSA_D = _INTS[_INTS.index(_RSA_N) + 2]


def _rsa_decrypt(b64):
    c = int.from_bytes(base64.b64decode(b64), "big")
    em = pow(c, _RSA_D, _RSA_N).to_bytes((_RSA_N.bit_length() + 7) // 8, "big")
    return em[em.find(b"\x00", 2) + 1:].decode()


# ---------------- AES-CBC 解密（纯 Python） ----------------
def _gf_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


def _gf_pow(a, e):
    r = 1
    while e:
        if e & 1:
            r = _gf_mul(r, a)
        a = _gf_mul(a, a)
        e >>= 1
    return r


_SBOX, _INV_SBOX = [], [0] * 256
for _i in range(256):
    _inv = 0 if _i == 0 else _gf_pow(_i, 254)
    _s = _inv
    for _rot in (1, 2, 3, 4):
        _s ^= ((_inv << _rot) | (_inv >> (8 - _rot))) & 0xFF
    _s ^= 0x63
    _SBOX.append(_s)
    _INV_SBOX[_s] = _i
_RCON = [1]
for _ in range(14):
    _RCON.append(_gf_mul(_RCON[-1], 2))


def _aes_cbc_decrypt(data, key, iv):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[i * 4:(i + 1) * 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        temp = list(w[i - 1])
        if i % nk == 0:
            temp = [_SBOX[b] for b in temp[1:] + temp[:1]]
            temp[0] ^= _RCON[i // nk - 1]
        elif nk > 6 and i % nk == 4:
            temp = [_SBOX[b] for b in temp]
        w.append([w[i - nk][j] ^ temp[j] for j in range(4)])

    def inv_mix(col):
        return [
            _gf_mul(col[0], 14) ^ _gf_mul(col[1], 11) ^ _gf_mul(col[2], 13) ^ _gf_mul(col[3], 9),
            _gf_mul(col[0], 9) ^ _gf_mul(col[1], 14) ^ _gf_mul(col[2], 11) ^ _gf_mul(col[3], 13),
            _gf_mul(col[0], 13) ^ _gf_mul(col[1], 9) ^ _gf_mul(col[2], 14) ^ _gf_mul(col[3], 11),
            _gf_mul(col[0], 11) ^ _gf_mul(col[1], 13) ^ _gf_mul(col[2], 9) ^ _gf_mul(col[3], 14),
        ]

    out, prev = b"", iv
    for off in range(0, len(data), 16):
        block = data[off:off + 16]
        state = [[block[r + 4 * c] for c in range(4)] for r in range(4)]

        def add_rk(rnd):
            for c in range(4):
                for r in range(4):
                    state[r][c] ^= w[rnd * 4 + c][r]

        def inv_shift_sub():
            for r in range(4):
                if r:
                    state[r] = state[r][-r:] + state[r][:-r]
                for c in range(4):
                    state[r][c] = _INV_SBOX[state[r][c]]

        add_rk(nr)
        for rnd in range(nr - 1, 0, -1):
            inv_shift_sub()
            add_rk(rnd)
            for c in range(4):
                col = inv_mix([state[r][c] for r in range(4)])
                for r in range(4):
                    state[r][c] = col[r]
        inv_shift_sub()
        add_rk(0)
        plain = bytes(state[r][c] for c in range(4) for r in range(4))
        out += bytes(a ^ b for a, b in zip(plain, prev))
        prev = block
    pad = out[-1]
    return out[:-pad] if 0 < pad <= 16 else out


def _decrypt_payload(payload):
    aes_key = _rsa_decrypt(payload["key"])
    iv = aes_key[::-1][:16].encode()
    plain = _aes_cbc_decrypt(base64.b64decode(payload["data"]),
                             aes_key.encode(), iv)
    return json.loads(plain.decode())


# ---------------- Spider ----------------
class Spider(Spider):
    HOST = "https://www.hpvgauz.app:2087"  # 当前镜像，失效换新地址
    UA = ("Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
    # 白名单类目：id -> 名称（国产整类、动漫整类不在内）
    CATES = [
        (3, "日韩"), (51, "中文字幕"), (35, "有码"), (34, "无码"),
        (2, "传媒"), (19, "麻豆"), (46, "天美"), (47, "Love6"),
        (43, "爱豆"), (49, "蜜桃"), (45, "七度空间"), (50, "星空传媒"),
        (52, "大象传媒"), (18, "传媒国产"), (4, "欧美"),
    ]
    ALLOWED = {cid for cid, _ in CATES}
    LIMIT = 26  # 接口实际返回 limit+4 条，26 -> 每页 30 条

    def getName(self):
        return "17c"

    def init(self, extend=""):
        # ext 里填新镜像地址即可换域名，如 https://www.xxx.app:2087
        if extend and isinstance(extend, str) and extend.startswith("http"):
            self.HOST = extend.rstrip("/")

    def destroy(self):
        pass

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def localProxy(self, param):
        # 封面图 enc_img 是整文件 XOR 0x88 加密的 JPEG，且校验 Referer，
        # TVBox 直接加载会 403/乱码，必须经本地代理取回解密再喂给界面。
        url = (param or {}).get("url", "")
        if not url:
            return [404, "text/plain", b""]
        try:
            r = requests.get(
                url,
                headers={"User-Agent": self.UA, "Referer": self.HOST + "/"},
                timeout=15, verify=False)
            data = r.content
            if data[:2] != b"\xff\xd8":  # 不是明文 JPEG 就 XOR 解密
                data = bytes(b ^ 0x88 for b in data)
            return [200, "image/jpeg", data]
        except Exception:
            return [502, "text/plain", b""]

    def _pic(self, url):
        if not url:
            return ""
        try:
            return f"{self.getProxyUrl()}&url={quote(url, safe='')}"
        except Exception:
            return url

    # ---------- 接口 ----------
    def _api(self, path, **params):
        params.setdefault("c", "0")
        for _ in range(3):
            try:
                r = requests.get(
                    self.HOST + path, params=params,
                    headers={"User-Agent": self.UA,
                             "Referer": self.HOST + "/",
                             "Accept": "application/json"},
                    timeout=15, verify=False)
                payload = r.json()
                if payload.get("data") and payload.get("key"):
                    data = _decrypt_payload(payload)
                    if data.get("code") == 1:
                        return data.get("data") or {}
                    return {}
                return {}
            except Exception:
                continue
        return {}

    def _to_vod(self, v):
        return {
            "vod_id": str(v.get("id")),
            "vod_name": v.get("name", ""),
            "vod_pic": self._pic(v.get("enc_img", "")),
            "vod_remarks": v.get("time", ""),
            "vod_year": (v.get("create_time") or "")[:4],
        }

    def _detail_video(self, vid):
        """取详情并校验类目白名单，不在白名单返回 None"""
        data = self._api(f"/v1/vod/{vid}")
        video = data.get("video") or {}
        if int(video.get("cate_id") or 0) not in self.ALLOWED:
            return None
        return video

    # ---------- TVBox 接口 ----------
    def homeContent(self, filter):
        return {"class": [{"type_id": str(cid), "type_name": name}
                          for cid, name in self.CATES]}

    def homeVideoContent(self):
        data = self._api("/v1/vod", cate_id=3, page=1, limit=self.LIMIT)
        return {"list": [self._to_vod(v) for v in data.get("videos", [])]}

    def categoryContent(self, tid, pg, filter, extend):
        if int(tid) not in self.ALLOWED:
            return {"page": int(pg), "pagecount": 1, "limit": 30,
                    "total": 0, "list": []}
        data = self._api("/v1/vod", cate_id=int(tid), page=int(pg),
                         limit=self.LIMIT)
        return {
            "page": int(data.get("current_page") or pg),
            "pagecount": int(data.get("last_page") or 1),
            "limit": 30,
            "total": int(data.get("total") or 0),
            "list": [self._to_vod(v) for v in data.get("videos", [])],
        }

    def detailContent(self, ids):
        video = self._detail_video(ids[0])
        if not video:
            return {"list": []}
        name = re.sub(r"[$#]", " ", video.get("name", ""))
        vod = {
            "vod_id": str(video.get("id")),
            "vod_name": video.get("name", ""),
            "vod_pic": self._pic(video.get("enc_img", "")),
            "vod_remarks": "",
            "vod_content": "",
            "vod_play_from": "17c",
            "vod_play_url": f"播放${video.get('id')}",
        }
        return {"list": [vod]}

    def searchContent(self, key, quick, pg="1"):
        data = self._api("/v1/vod", name=key, page=int(pg), limit=self.LIMIT)
        result = []
        # 搜索结果不带 cate_id，逐条查详情校验白名单（最多查 30 条）
        for v in data.get("videos", [])[:30]:
            if self._detail_video(v.get("id")):
                result.append(self._to_vod(v))
        return {"list": result, "page": int(pg),
                "pagecount": int(data.get("last_page") or 1),
                "total": int(data.get("total") or 0)}

    def playerContent(self, flag, id, vipFlags):
        video = self._detail_video(id)
        if not video or not video.get("url"):
            return {"parse": 0, "playUrl": "", "url": "", "header": {}}
        return {
            "parse": 0,
            "playUrl": "",
            "url": video["url"],  # m3u8 直链，auth_key 有时效，现取现播
            "header": {"User-Agent": self.UA, "Referer": self.HOST + "/"},
        }
