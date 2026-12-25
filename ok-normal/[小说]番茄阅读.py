# -*- coding: utf-8 -*-
"""
番茄TV —— 番茄系内容聚合（ch6vip/fqapp 上游链路）TVBox/OK影视 点播源
覆盖 App 全部内容频道：小说 / 经典 / 知识 / 听书 / 看剧 / 漫剧 / 短篇 / 漫画 / 新书

  * 上游为字节番茄系 API，请求需字节 v2 签名（x-khronos / x-ladon /
    x-argus 等），纯 Python 复刻并与 fqapp 金向量对齐；设备自动注册带缓存。
  * 短剧/漫剧取流走 2026-11 上游新链路：匿名播放设备注册（log5-applog
    device_register）+ v5 播放签名（x-khronos / x-helios / x-medusa），
    gzip JSON POST /novel/player/multi_video_model/player/v1。
    旧的 x-argus/x-ladon 取流自 2026-11-16 起被上游软拦截（HTTP 200 空包），
    仅作兜底保留；签名与 Node 参考实现逐字节对齐（medusa/helios/url 金向量）。
  * 视频/听书为 CENC(AES-CTR) 加密 mp4/m4a，由内置本地代理流式解密
    供播放器拉取；小说正文走 novel:// 协议。
  * 2026-11-24 修复：v5 x-medusa 的 wire field21 由 377 改为上游 0.16.14 实测值
    312（377 一律 HTTP200 空 body）；POST 空包时补 video_tab 签名 GET 恢复、
    换新匿名身份重试；取流串行节流 1.2s + 连续空包 60s 熔断；线路档位按
    quality_desc/像素排序并剔除 ByteVC2（壳解不了），上游有 2160/4K 会直接出线。
  * 2026-11-25 修复（筛选映射 / 真 4K / 全线路）：
    1) 筛选表不再追加运行中学到的标签（上游普通标签 宠妻/无脑爽/发家致富…
       会把下拉框撑成 App 里没有的分类），只保留 App 分类数据里的名字+顺序。
    2) 分类命中改为**只认 App category_id**（同名同义），去掉子串包含匹配
       ——以前「都市」会把都市爱情/都市脑洞/都市种田混进来，「悬疑」会混入
       悬疑灵异/悬疑脑洞，与 App 分类页不一致。
    3) 非命中项不再进分页缓冲，只在该分类一条都凑不出时垫首屏，页与页之间
       不再出现别类内容。
    4) 4K 选档按短边像素比较（4K=2160、2K=1440）：旧实现取档位名首个数字，
       "4K"→4 导致点 4K 线路回落到 1080P（假 4K）。
    5) 线路表探档不再「首集满 4 档就收工」，没见到 2160 就一直探到最后一集，
       避免漏掉后面几集才有的 4K 档；空档位只缓存 20 秒，不再让详情页空 5 分钟。
    6) 取流入口整体换成「全空就换设备再取一次」，避免同一身份被判重后
       所有线路连续点不动。
  * 小说/经典/知识/短篇/新书 每个频道都给两条线路：正文（novel://）与
    「朗读」（官方 TTS m4a，经本地代理）。部分壳不认 novel://，正文页点了
    没反应，至少还能听。正文通道单独用一个设备池：上游对同一台设备的正文
    请求有隐性配额（实测 100 次），超了回 HTTP 200 空包且这台设备会一直空，
    旧实现只重试同一台设备，于是「看几章之后整本书都打不开」。现在空包
    /解不开始密钥就立刻换设备，并按 10 章/次批量取（配额 ×10）+ 正文落盘
    缓存，顺序阅读基本不会再撞限流。
  * 短剧/漫剧详情提供 1080P~360P 五档清晰度多线路（红果式 $$$ 分组），
    线路表按「该剧支持的档位」合并多集取流结果（不是某一集的档位），
    按档位名选流；本集缺该档时回退到最近档，不会出现点了没反应的空线路。
  * 漫画图片 AES-256-GCM 经同代理 /img 解密，整话后台预加载 + 两级缓存。
  * 分页：短剧/漫剧只认 crt=1 且并发互踩游标，视频类走「串行 walk 缓冲」
    顺序拉取去重累积，对壳统一 20 条/页；深翻页同步补拉限 15s 预算，
    超时先出短页后台补足；短剧枯竭自动切 selector 内容源扩展深度。
    书籍类 crt=2 步长 20 直取；首页五类并发 + 3 分钟缓存。
  * 分类/筛选与 App 对齐：底部频道名与顺序取 App 原样（小说·经典·知识·
    听书·看剧·漫剧·短篇·漫画·新书）；每个频道的「分类」筛选词全部取自
    App 自己的分类数据（分类页 category tile 与列表项 category_schema 的
    name + category_id），与 App 同名同义同顺序。选中后按分类名检索
    （App 分类 tile 点进去就是检索），先按 category_id 精确归位命中项，
    检索相关项只用来补足同一页，绝不整页替换成「未筛选内容」。
    同一分类只扫一次上游并缓存，页间按追加顺序切分，重复率为 0。
  * 2026-11-26 修复（全线路可播 / 真 4K / 分类一致）：
    1) 上游当天起旧 v5 packet（v04.06.04 字段集 + 自造 hashF13）全面失效，
       任何播放接口一律 HTTP 200 + 0 字节，表现就是「所有线路都点不动」。
       现将末尾的 v5 段整体换成客户端 v04.10.03 的 packet 逐字节复刻：
       SM3(query) -> selector（取到 ==12 的 SHA 分支，抖动 _rticket） ->
       PublicSha 摘要 -> profile proto(pi/pb) -> zi 流种子 + xmxor 逆序异或
       -> 4 组私有分组 cipher（按 khronos&3 选，S 盒/置换取自客户端查表）
       -> 8 位平面 extract/embed -> base64。x-helios 同链路按 34 轮分组 Feistel。
       与 Node 参考实现同 query/body/ts/身份的输出逐字节一致。
    2) 取流三通道按可用性排序，全部走同一套 v5 签名：单集 video_model
       （reading.snssdk.com，2026-11 主通道）-> video_tab 签名 GET ->
       player/v1 批量 gzip；三通道全空就换一台匿名设备再来一次。
    3) 档位一律按 video_meta.vwidth/vheight 的**短边像素**命名（2160->4K、
       1440->2K、其余 <短边>P），不再拿 definition 文本猜；上游没下发 2160
       就不出「4K」线路，杜绝把 1080P 标成 4K 的假 4K。
    4) ByteVC2 档位任何壳都解不了，直接从线路表剔除（以前留着点了黑屏）；
       H.264/HEVC 正常出线，详情页线路表与播放页共用同一份 variants，
       所以「列出来的线路」必然「点得动」。
    5) 分类筛选名与顺序仍只取 App 分类数据（category_id 精确归位），
       分类页内容按 category_id 命中，不混入同名近似分类。

  * 2026-11-26 二次加固（真机「全都播放不了」）：
    1) 全局关闭 HTTPS 证书校验：TV 盒子/精简 Python 没有 CA 证书包，否则
       所有请求 CERTIFICATE_VERIFY_FAILED —— 典型症状就是「列表有内容、
       点任何线路都是空的」。
    2) 用上游 Date 头校准时间：x-khronos 偏差超过 5 分钟，签名一律被判无效。
       盒子时钟常年不准，这是「所有线路都没画面」最常见的原因；自检里能
       看到实时偏差值。
    3) 连续空包的熔断由「60 秒硬禁」改为「8 秒软冷却」：以前网络抖一下就被
       锁死一分钟，用户看到的是怎么点都没反应。
    4) 章节名里的 # 与 $ 强制清洗：听书第一章标题是 "00#片花"，# 是 TVBox
       的集数分隔符，会把一章劈成两章，第一集 id 变成 "00"，点了必失败。
    5) 播放前先预热一次取流（最多 3.5 秒）：拿不到就直接返回可读原因，
       不再丢一个注定 404 的地址让播放器静默黑屏。
    6) 首页最后一条「★ 播放自检」：一键显示 代理状态 / 设备注册 / 服务器
       时间差 / 真实取流档位，排查时照抄那几行即可。

接口：homeContent / categoryContent / detailContent / searchContent /
playerContent。单文件、零第三方依赖。
"""

# -*- coding: utf-8 -*-
"""
fqbox —— 把开源项目 ch6vip/fqapp（番茄系内容聚合 App）的上游链路移植成的
TVBox/OK影视 点播源。覆盖：短剧 / 小说 / 漫画 / 漫剧 / 听书。

原理（源自对 com.dragon.read 即"番茄"上游的逆向，参考 ch6vip/fqapp 源码）：
  * 上游 = 字节番茄系 API（fqnovel.com / fanqiesdk.com），请求需字节 v2 签名：
      x-khronos / x-ss-req-ticket / x-ladon / x-argus / x-ss-stub(MD5)
  * 本文件用纯 Python 复刻这些签名原语（SM3 / Simon / ProtoBuf / Ladon / Argus），
    并与 fqapp 的 rust/testdata/vectors.json 金向量逐字节对齐。
  * 视频/短剧直链为 spade 密文，用 key_seed 经 SHA512+AES-CBC 解出。
  * 小说正文、漫画图片等亦有其解密契约，见对应函数。

单文件、零第三方依赖（AES-128 自实现，MD5/SHA 用标准库）。
"""

import base64
import hashlib
import html as _html_mod
import re as _re
import struct

# ---------------------------------------------------------------------------
# 真机网络兜底：TV 盒子 / 精简 Python 常没有 CA 证书包，HTTPS 一律
# CERTIFICATE_VERIFY_FAILED，表现就是「列表能出来、点任何线路都空」。
# 上游本来就是明文接口，这里统一关掉证书校验（urllib 与 http.client 共用
# 同一个钩子；同时留一个显式 context 给需要传参的连接）。
try:
    import ssl as _ssl_mod
    try:
        _SSL_CTX = _ssl_mod._create_unverified_context()
    except Exception:
        _SSL_CTX = _ssl_mod.create_default_context()
        _SSL_CTX.check_hostname = False
        _SSL_CTX.verify_mode = _ssl_mod.CERT_NONE
    _ssl_mod._create_default_https_context = _ssl_mod._create_unverified_context
except Exception:
    _SSL_CTX = None

MASK64 = (1 << 64) - 1
MASK32 = 0xFFFFFFFF


# ===========================================================================
# 纯 Python AES-128（ECB 单块 + CBC 模式），零依赖
# ===========================================================================
_AES_SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16")

_AES_INV_SBOX = [0] * 256
for _i, _v in enumerate(_AES_SBOX):
    _AES_INV_SBOX[_v] = _i
_AES_INV_SBOX = bytes(_AES_INV_SBOX)

_AES_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _aes_xtime(a):
    a <<= 1
    if a & 0x100:
        a = (a ^ 0x1b) & 0xff
    return a


def _aes_mul(a, b):
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        b >>= 1
        a = _aes_xtime(a)
    return p & 0xff


def _aes_expand(key16):
    # 11 组轮密钥，每组 16 字节
    w = [list(key16[i * 4:i * 4 + 4]) for i in range(4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_AES_SBOX[b] for b in t]
            t[0] ^= _AES_RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    rk = []
    for r in range(11):
        rk.append(bytes(b for word in w[r * 4:r * 4 + 4] for b in word))
    return rk


def _aes_encrypt_block(block, rk):
    s = [block[i] ^ rk[0][i] for i in range(16)]

    def add_round_key(state, r):
        return [state[i] ^ r[i] for i in range(16)]

    def sub_shift(state):
        out = [0] * 16
        for c in range(4):
            for r in range(4):
                out[c * 4 + r] = _AES_SBOX[state[((c + r) % 4) * 4 + r]]
        return out

    def mix(state):
        out = [0] * 16
        for c in range(4):
            col = state[c * 4:c * 4 + 4]
            out[c * 4 + 0] = _aes_mul(col[0], 2) ^ _aes_mul(col[1], 3) ^ col[2] ^ col[3]
            out[c * 4 + 1] = col[0] ^ _aes_mul(col[1], 2) ^ _aes_mul(col[2], 3) ^ col[3]
            out[c * 4 + 2] = col[0] ^ col[1] ^ _aes_mul(col[2], 2) ^ _aes_mul(col[3], 3)
            out[c * 4 + 3] = _aes_mul(col[0], 3) ^ col[1] ^ col[2] ^ _aes_mul(col[3], 2)
        return out

    for rnd in range(1, 10):
        s = sub_shift(s)
        s = mix(s)
        s = add_round_key(s, rk[rnd])
    s = sub_shift(s)
    s = add_round_key(s, rk[10])
    return bytes(s)


def _aes_decrypt_block(block, rk):
    def add_round_key(state, r):
        return [state[i] ^ r[i] for i in range(16)]

    def inv_sub_shift(state):
        out = [0] * 16
        for c in range(4):
            for r in range(4):
                out[((c + r) % 4) * 4 + r] = _AES_INV_SBOX[state[c * 4 + r]]
        return out

    def inv_mix(state):
        out = [0] * 16
        for c in range(4):
            col = state[c * 4:c * 4 + 4]
            out[c * 4 + 0] = _aes_mul(col[0], 14) ^ _aes_mul(col[1], 11) ^ _aes_mul(col[2], 13) ^ _aes_mul(col[3], 9)
            out[c * 4 + 1] = _aes_mul(col[0], 9) ^ _aes_mul(col[1], 14) ^ _aes_mul(col[2], 11) ^ _aes_mul(col[3], 13)
            out[c * 4 + 2] = _aes_mul(col[0], 13) ^ _aes_mul(col[1], 9) ^ _aes_mul(col[2], 14) ^ _aes_mul(col[3], 11)
            out[c * 4 + 3] = _aes_mul(col[0], 11) ^ _aes_mul(col[1], 13) ^ _aes_mul(col[2], 9) ^ _aes_mul(col[3], 14)
        return out

    s = add_round_key(list(block), rk[10])
    s = inv_sub_shift(s)
    for rnd in range(9, 0, -1):
        s = add_round_key(s, rk[rnd])
        s = inv_mix(s)
        s = inv_sub_shift(s)
    s = add_round_key(s, rk[0])
    return bytes(s)


def aes_cbc_encrypt(data, key, iv):
    assert len(key) in (16, 32) and len(data) % 16 == 0
    rk = _aes_expand(key)
    prev = iv
    out = bytearray()
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        enc = _aes_encrypt_block(blk, rk)
        out.extend(enc)
        prev = enc
    return bytes(out)


def aes_cbc_decrypt(data, key, iv):
    assert len(key) in (16, 32) and len(data) % 16 == 0
    rk = _aes_expand(key)
    prev = iv
    out = bytearray()
    for i in range(0, len(data), 16):
        blk = data[i:i + 16]
        dec = _aes_decrypt_block(blk, rk)
        out.extend(bytes(a ^ b for a, b in zip(dec, prev)))
        prev = blk
    return bytes(out)


def pkcs7_pad(data, block=16):
    pad = block - (len(data) % block)
    return data + bytes([pad]) * pad


def pkcs7_unpad(data, block=16):
    if not data:
        return data
    pad = data[-1]
    if 0 < pad <= block and pad <= len(data):
        return data[:-pad]
    return data


# ===========================================================================
# SM3 国密哈希（翻译自 sign/sm3.rs）
# ===========================================================================
_SM3_IV = [0x7380166f, 0x4914b2b9, 0x172442d7, 0xda8a0600,
           0xa96f30bc, 0x163138aa, 0xe38dee4d, 0xb0fb0e4e]


def _sm3_rotl(a, k):
    k %= 32
    if k == 0:
        return a & MASK32
    return ((a << k) | (a >> (32 - k))) & MASK32


def _sm3_ff(x, y, z, j):
    return (x ^ y ^ z) if j < 16 else ((x & y) | (x & z) | (y & z))


def _sm3_gg(x, y, z, j):
    return (x ^ y ^ z) if j < 16 else ((x & y) | ((~x) & z))


def _sm3_p0(x):
    return (x ^ _sm3_rotl(x, 9) ^ _sm3_rotl(x, 17)) & MASK32


def _sm3_p1(x):
    return (x ^ _sm3_rotl(x, 15) ^ _sm3_rotl(x, 23)) & MASK32


def _sm3_cf(v, block):
    w = [0] * 68
    for i in range(16):
        w[i] = struct.unpack(">I", block[i * 4:i * 4 + 4])[0]
    for j in range(16, 68):
        w[j] = (_sm3_p1(w[j - 16] ^ w[j - 9] ^ _sm3_rotl(w[j - 3], 15))
                ^ _sm3_rotl(w[j - 13], 7) ^ w[j - 6]) & MASK32
    w1 = [w[j] ^ w[j + 4] for j in range(64)]
    a, b, c, d, e, f, g, h = v
    for j in range(64):
        tj = 0x79cc4519 if j < 16 else 0x7a879d8a
        ss1 = _sm3_rotl((_sm3_rotl(a, 12) + e + _sm3_rotl(tj, j)) & MASK32, 7)
        ss2 = ss1 ^ _sm3_rotl(a, 12)
        tt1 = (_sm3_ff(a, b, c, j) + d + ss2 + w1[j]) & MASK32
        tt2 = (_sm3_gg(e, f, g, j) + h + ss1 + w[j]) & MASK32
        d = c
        c = _sm3_rotl(b, 9)
        b = a
        a = tt1
        h = g
        g = _sm3_rotl(f, 19)
        f = e
        e = _sm3_p0(tt2)
    return [(a ^ v[0]) & MASK32, (b ^ v[1]) & MASK32, (c ^ v[2]) & MASK32, (d ^ v[3]) & MASK32,
            (e ^ v[4]) & MASK32, (f ^ v[5]) & MASK32, (g ^ v[6]) & MASK32, (h ^ v[7]) & MASK32]


def sm3_hash(msg):
    orig = len(msg)
    padded = bytearray(msg)
    padded.append(0x80)
    reserve = (orig % 64) + 1
    range_end = 56
    if range_end < reserve:
        range_end += 64
    padded.extend(b"\x00" * (range_end - reserve))
    padded.extend(struct.pack(">Q", (orig * 8) & MASK64))
    v = list(_SM3_IV)
    for i in range(len(padded) // 64):
        v = _sm3_cf(v, bytes(padded[i * 64:i * 64 + 64]))
    out = bytearray()
    for x in v:
        out.extend(struct.pack(">I", x))
    return bytes(out)


# ===========================================================================
# Simon 分组密码（128-bit key, 64-bit block, 72 rounds，翻译自 sign/simon.rs）
# ===========================================================================
_SIMON_Z = 0x3DC94C3A046D678B


def _rotl64(v, n):
    n &= 63
    return ((v << n) | (v >> (64 - n))) & MASK64 if n else v & MASK64


def _rotr64(v, n):
    n &= 63
    return ((v >> n) | (v << (64 - n))) & MASK64 if n else v & MASK64


def _simon_key_expansion(key4):
    k = [key4[0], key4[1], key4[2], key4[3]] + [0] * 68
    for i in range(4, 72):
        tmp = _rotr64(k[i - 1], 3) ^ k[i - 3]
        tmp ^= _rotr64(tmp, 1)
        not_val = (~k[i - 4]) & MASK64
        bit_val = (_SIMON_Z >> ((i - 4) % 62)) & 1
        k[i] = (not_val ^ tmp ^ bit_val ^ 3) & MASK64
    return k


def simon_enc(pt, key4):
    k = _simon_key_expansion(key4)
    xi, xi1 = pt[0] & MASK64, pt[1] & MASK64
    for rk in k:
        tmp = xi1
        f = _rotl64(xi1, 1) & _rotl64(xi1, 8)
        xi1 = (xi ^ f ^ _rotl64(xi1, 2) ^ rk) & MASK64
        xi = tmp
    return [xi, xi1]


# ===========================================================================
# ProtoBuf 编码器（翻译自 sign/protobuf.rs，write_varint 掩码到 32 位）
# ===========================================================================
class ProtoBuf:
    def __init__(self):
        self.fields = []   # (idx, typ, v_uint, blob_index)
        self.blobs = []

    def put_varint(self, idx, v):
        self.fields.append((idx, 0, v & MASK64, 0))

    def _put_blob(self, idx, data):
        self.blobs.append(bytes(data))
        self.fields.append((idx, 2, 0, len(self.blobs) - 1))

    def put_utf8(self, idx, s):
        self._put_blob(idx, s.encode("utf-8"))

    def put_bytes(self, idx, data):
        self._put_blob(idx, data)

    def put_protobuf(self, idx, nested):
        self._put_blob(idx, nested.to_buf())

    def to_buf(self):
        out = bytearray()
        for idx, typ, v_uint, bidx in self.fields:
            key = ((idx << 3) | (typ & 7)) & MASK64
            _write_varint(out, key)
            if typ == 5:
                out.extend(struct.pack("<I", v_uint & MASK32))
            elif typ == 1:
                out.extend(struct.pack("<Q", v_uint & MASK64))
            elif typ == 0:
                _write_varint(out, v_uint)
            elif typ == 2:
                blob = self.blobs[bidx]
                _write_varint(out, len(blob) & MASK64)
                out.extend(blob)
        return bytes(out)


def _write_varint(dst, v):
    v &= 0xFFFFFFFF
    while v >= 128:
        dst.append(((v & 127) | 128) & 0xff)
        v >>= 7
    dst.append(v & 0x7f)


# ===========================================================================
# X-Ladon（翻译自 sign/ladon.rs）：34 轮 ARX 分组密码 + MD5 密钥派生
# ===========================================================================
def ladon_expand_hash_table(md5_hex):
    ht = bytearray(288)
    mb = md5_hex.encode("utf-8")[:32]
    ht[:len(mb)] = mb

    def load(off):
        v = 0
        for j in range(8):
            v |= ht[off + j] << (j * 8)
        return v

    temp = [load(0), load(8), load(16), load(24)]
    buf_b0, buf_b8 = temp[0], temp[1]
    temp = temp[2:]
    for i in range(34):
        x9 = buf_b0
        x8 = _rotr64(buf_b8, 8)
        x8 = (x8 + x9) & MASK64
        x8 ^= i
        temp.append(x8)
        x8 ^= _rotl64(x9, 3)
        for j in range(8):
            ht[(i + 1) * 8 + j] = (x8 >> (j * 8)) & 255
        buf_b0 = x8
        buf_b8 = temp[0]
        temp.pop(0)
    return bytes(ht)


def ladon_encrypt_block(ht, block):
    data0 = 0
    data1 = 0
    for i in range(8):
        data0 |= block[i] << (i * 8)
        data1 |= block[8 + i] << (i * 8)
    for i in range(34):
        h = 0
        for j in range(8):
            h |= ht[i * 8 + j] << (j * 8)
        rotated = _rotr64(data1, 8)
        s = (data0 + rotated) & MASK64
        data1 = h ^ s
        rotated = _rotl64(data0, 3)
        data0 = data1 ^ rotated
    out = bytearray(16)
    for i in range(8):
        out[i] = (data0 >> (i * 8)) & 255
        out[8 + i] = (data1 >> (i * 8)) & 255
    return bytes(out)


def ladon_encrypt_raw(md5_hex, data):
    ht = ladon_expand_hash_table(md5_hex)
    size = len(data)
    pad_val = 16 - (size % 16)
    new_size = size + pad_val
    inp = bytes(data) + bytes([pad_val]) * pad_val
    out = bytearray()
    for i in range(new_size // 16):
        out.extend(ladon_encrypt_block(ht, inp[i * 16:i * 16 + 16]))
    return bytes(out)


def ladon_encrypt(khronos, lc_id, aid, random_bytes):
    data = "%d-%d-%d" % (khronos, lc_id, aid)
    keygen = bytes(random_bytes) + str(aid).encode("utf-8")
    md5_hex = hashlib.md5(keygen).hexdigest()
    enc = ladon_encrypt_raw(md5_hex, data.encode("utf-8"))
    return base64.b64encode(bytes(random_bytes) + enc).decode("ascii")


# ===========================================================================
# X-Argus（翻译自 sign/argus.rs）：ProtoBuf bean -> PKCS7 -> Simon -> AES-CBC
# ===========================================================================
_ARGUS_SIGN_KEY = bytes.fromhex("fc78e0a9657a0c748ce51559903ccf03510e51d3cff232d71343e88a321c5304")
_ARGUS_AES_KEY = bytes.fromhex("d31e3718288a1027baab59f146a09a9c")
_ARGUS_AES_IV = bytes.fromhex("ea180a0336ed352fcd24e4d50018ae54")
_ARGUS_MAGIC8 = bytes([0xf2, 0xf7, 0xfc, 0xff, 0xf2, 0xf7, 0xfc, 0xff])
_ARGUS_TAIL9 = bytes([0xea, 0xfb, 0x2c, 0xfe, 0x85, 0x68, 0x51, 0x91, 0x54])
_ARGUS_PREFIX = bytes([0xf2, 0x81])


def _sm3_prefix6(msg):
    return sm3_hash(msg)[:6]


def argus_body_hash(stub_hex):
    if not stub_hex:
        return _sm3_prefix6(bytes(16))
    return _sm3_prefix6(bytes.fromhex(stub_hex))


def argus_query_hash(query):
    if not query:
        return _sm3_prefix6(bytes(16))
    return _sm3_prefix6(query.encode("utf-8"))


def argus_encrypt_enc_pb(data, length):
    buf = bytearray(length)
    n = min(len(data), length)
    buf[:n] = data[:n]
    xk = data[:8]
    for i in range(8, length):
        src = data[i] if i < len(data) else 0
        buf[i] = src ^ xk[i % 8]
    buf.reverse()
    return bytes(buf)


def _simon_key_list():
    key = _ARGUS_SIGN_KEY
    return [struct.unpack("<Q", key[i * 8:i * 8 + 8])[0] for i in range(4)]


def _simon_encrypt_padded(protobuf):
    key = _simon_key_list()
    enc = bytearray(len(protobuf))
    for i in range(len(protobuf) // 16):
        blk = protobuf[i * 16:i * 16 + 16]
        a = struct.unpack("<Q", blk[:8])[0]
        b = struct.unpack("<Q", blk[8:])[0]
        ct = simon_enc([a, b], key)
        enc[i * 16:i * 16 + 8] = struct.pack("<Q", ct[0])
        enc[i * 16 + 8:i * 16 + 16] = struct.pack("<Q", ct[1])
    return bytes(enc)


def _pkcs7_align(data):
    pad = 16 - (len(data) % 16)
    return bytes(data) + bytes([pad]) * pad


def argus_encrypt(bean):
    protobuf = _pkcs7_align(bean.to_buf())
    new_len = len(protobuf)
    enc_pb = _simon_encrypt_padded(protobuf)
    b_buffer = bytearray(argus_encrypt_enc_pb(enc_pb, new_len + 8))
    b_buffer += b"ao"
    b_buffer = bytearray(_pkcs7_align(bytes(b_buffer)))
    out = aes_cbc_encrypt(bytes(b_buffer), _ARGUS_AES_KEY, _ARGUS_AES_IV)
    return base64.b64encode(out).decode("ascii")


def argus_encrypt_551(bean):
    protobuf = _pkcs7_align(bean.to_buf())
    enc_pb = _simon_encrypt_padded(protobuf)
    un = bytes(_ARGUS_MAGIC8) + enc_pb + bytes(_ARGUS_TAIL9)
    buf = bytearray(len(un))
    buf[:8] = _ARGUS_MAGIC8
    for i in range(8, len(un)):
        buf[i] = un[i] ^ _ARGUS_MAGIC8[i % 8]
    buf.reverse()
    buf += b"ao"
    buf = bytearray(_pkcs7_align(bytes(buf)))
    out = aes_cbc_encrypt(bytes(buf), _ARGUS_AES_KEY, _ARGUS_AES_IV)
    raw = bytes(_ARGUS_PREFIX) + out
    return base64.b64encode(raw).decode("ascii")


def argus_get_sign(query_string, stub_hex, timestamp, aid, license_id,
                   device_id, install_id, rand_field, style551=True):
    if aid == 0:
        aid = 1967
    if license_id == 0:
        license_id = 1611921764
    bean = ProtoBuf()
    bean.put_varint(1, 1077940818)
    bean.put_varint(2, 2)
    bean.put_varint(3, rand_field)
    bean.put_utf8(4, str(aid))
    bean.put_utf8(5, device_id)
    bean.put_utf8(6, str(license_id))
    bean.put_utf8(7, _query_param(query_string, "version_name") or "")
    if style551:
        bean.put_utf8(8, "v04.04.05-ov-android")
        bean.put_varint(9, 134744640)
        bean.put_bytes(10, bytes(8))
        bean.put_varint(11, 0)
    else:
        bean.put_utf8(8, "")
        bean.put_varint(9, 0)
        bean.put_utf8(10, "")
        bean.put_utf8(11, "")
    bean.put_varint(12, (timestamp << 1) & MASK64)
    bean.put_bytes(13, argus_body_hash(stub_hex))
    bean.put_bytes(14, argus_query_hash(query_string))
    sub15 = ProtoBuf()
    sub15.put_varint(1, 1)
    sub15.put_varint(2, 1)
    sub15.put_varint(3, 1)
    sub15.put_varint(7, 0xC792ECCC)
    bean.put_protobuf(15, sub15)
    bean.put_utf8(16, install_id)
    bean.put_utf8(20, "none")
    bean.put_varint(21, 738)
    sub23 = ProtoBuf()
    sub23.put_utf8(1, "NX551J")
    sub23.put_varint(2, 8196)
    sub23.put_varint(4, 0x80E0D800)
    bean.put_protobuf(23, sub23)
    bean.put_varint(25, 2)
    if style551:
        return argus_encrypt_551(bean)
    return argus_encrypt(bean)


def _query_param(query_string, name):
    from urllib.parse import parse_qs
    try:
        d = parse_qs(query_string, keep_blank_values=True)
        v = d.get(name)
        return v[0] if v else None
    except Exception:
        return None


# ===========================================================================
# 哈希 / 压缩 / 随机 辅助（注册与请求 stub 用）
# ===========================================================================
import os as _os
import sys as _sys
import time as _time
import json as _json
import zlib as _zlib
import random as _random
import uuid as _uuid_mod
import http.client as _httpclient
import urllib.parse as _urlparse
import threading as _threading_module

try:
    import gzip as _gzip_mod
except Exception:
    _gzip_mod = None

# ---- MD5（hashlib 优先，FIPS 环境退化为纯 Python 实现）----
_MD5_K = (
    0xd76aa478, 0xe8c7b756, 0x242070db, 0xc1bdceee, 0xf57c0faf, 0x4787c62a,
    0xa8304613, 0xfd469501, 0x698098d8, 0x8b44f7af, 0xffff5bb1, 0x895cd7be,
    0x6b901122, 0xfd987193, 0xa679438e, 0x49b40821, 0xf61e2562, 0xc040b340,
    0x265e5a51, 0xe9b6c7aa, 0xd62f105d, 0x02441453, 0xd8a1e681, 0xe7d3fbc8,
    0x21e1cde6, 0xc33707d6, 0xf4d50d87, 0x455a14ed, 0xa9e3e905, 0xfcefa3f8,
    0x676f02d9, 0x8d2a4c8a, 0xfffa3942, 0x8771f681, 0x6d9d6122, 0xfde5380c,
    0xa4beea44, 0x4bdecfa9, 0xf6bb4b60, 0xbebfbc70, 0x289b7ec6, 0xeaa127fa,
    0xd4ef3085, 0x04881d05, 0xd9d4d039, 0xe6db99e5, 0x1fa27cf8, 0xc4ac5665,
    0xf4292244, 0x432aff97, 0xab9423a7, 0xfc93a039, 0x655b59c3, 0x8f0ccc92,
    0xffeff47d, 0x85845dd1, 0x6fa87e4f, 0xfe2ce6e0, 0xa3014314, 0x4e0811a1,
    0xf7537e82, 0xbd3af235, 0x2ad7d2bb, 0xeb86d391,
)
_MD5_S = (
    7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
    5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
    4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
    6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
)


def _md5_pure(msg):
    a0, b0, c0, d0 = 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476
    msg = bytearray(msg)
    bit_len = (8 * len(msg)) & 0xFFFFFFFFFFFFFFFF
    msg.append(0x80)
    while len(msg) % 64 != 56:
        msg.append(0)
    msg += bit_len.to_bytes(8, "little")

    def _rotl(x, c):
        return ((x << c) | (x >> (32 - c))) & 0xFFFFFFFF

    for off in range(0, len(msg), 64):
        chunk = msg[off:off + 64]
        m = [int.from_bytes(chunk[i * 4:i * 4 + 4], "little") for i in range(16)]
        a, b, c, d = a0, b0, c0, d0
        for i in range(64):
            if i < 16:
                f = (b & c) | (~b & d) & 0xFFFFFFFF
                g = i
            elif i < 32:
                f = (d & b) | (~d & c) & 0xFFFFFFFF
                g = (5 * i + 1) % 16
            elif i < 48:
                f = b ^ c ^ d
                g = (3 * i + 5) % 16
            else:
                f = c ^ (b | (~d & 0xFFFFFFFF))
                g = (7 * i) % 16
            f = (f + a + _MD5_K[i] + m[g]) & 0xFFFFFFFF
            a, d, c = d, c, b
            b = (b + _rotl(f, _MD5_S[i])) & 0xFFFFFFFF
        a0 = (a0 + a) & 0xFFFFFFFF
        b0 = (b0 + b) & 0xFFFFFFFF
        c0 = (c0 + c) & 0xFFFFFFFF
        d0 = (d0 + d) & 0xFFFFFFFF
    return (a0.to_bytes(4, "little") + b0.to_bytes(4, "little") +
            c0.to_bytes(4, "little") + d0.to_bytes(4, "little"))


def md5_digest(data):
    """MD5(bytes) -> bytes；hashlib 不可用时退化纯 Python。"""
    data = bytes(data)
    try:
        return hashlib.md5(data).digest()
    except Exception:
        return _md5_pure(data)


def md5_hex(data):
    return md5_digest(data).hex()


def sha512(data):
    return hashlib.sha512(bytes(data)).digest()


def gzip_compress(data):
    """gzip deflate（mtime=0，兼容 Go/Flate2 的 gzip 容器）。"""
    co = _zlib.compressobj(6, _zlib.DEFLATED, 31)
    return co.compress(bytes(data)) + co.flush()


def gunzip_bytes(data):
    try:
        return _zlib.decompress(bytes(data), 31)
    except Exception:
        pass
    if _gzip_mod is not None:
        try:
            return _gzip_mod.decompress(bytes(data))
        except Exception:
            pass
    return None


def maybe_gunzip(data, resp_headers):
    ce = ""
    for k, v in (resp_headers or []):
        if k.lower() == "content-encoding":
            ce = (v or "").lower()
            break
    if "gzip" in ce or bytes(data[:2]) == b"\x1f\x8b":
        out = gunzip_bytes(data)
        if out is not None:
            return out
    return bytes(data)


def now_secs():
    return int(_time.time())


def now_millis():
    return int(_time.time() * 1000)


def uuid_v4():
    return str(_uuid_mod.uuid4())


def random_hex_lower(n):
    return _os.urandom(n).hex()


def random_alnum(n):
    chars = b"0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    rb = _os.urandom(n)
    return bytes(chars[b % len(chars)] for b in rb).decode("ascii")


def rand_mac():
    return ":".join("%02X" % b for b in _os.urandom(6))


# ---- Go 的 url.Values 编码（注册用，无占位符还原）----
def go_query_escape(s):
    out = []
    for b in s.encode("utf-8"):
        if (0x41 <= b <= 0x5A or 0x61 <= b <= 0x7A or 0x30 <= b <= 0x39
                or b in (0x2D, 0x5F, 0x2E, 0x7E)):
            out.append(chr(b))
        elif b == 0x20:
            out.append("+")
        else:
            out.append("%%%02X" % b)
    return "".join(out)


def sorted_query(params):
    """Go 的 url.Values.Encode()：按 key 排序、转义、& 连接。"""
    v = sorted(params, key=lambda kv: kv[0])
    return "&".join("%s=%s" % (go_query_escape(k), go_query_escape(val)) for k, val in v)


def restore_placeholders(q):
    return (q.replace("%7Bdevice_id%7D", "{device_id}")
             .replace("%7Binstall_id%7D", "{install_id}")
             .replace("%7Bsecret_key%7D", "{secret_key}"))


def encode_query(items):
    """Go 的 encodeQuery：排序 + 转义 + 设备占位符还原。"""
    return restore_placeholders(sorted_query(items))


def build_upstream_url(host, path, params):
    base = host.rstrip("/") + "/" + path.lstrip("/")
    if not params:
        return base
    return base + "?" + encode_query(params)


# ===========================================================================
# X-Gorgon（8404 方案；上游已废弃，仅注册链路仍携带）
# ===========================================================================
def generate_x_gorgon(param, ts=None, rnd=None):
    if ts is None:
        ts = now_secs()
    if rnd is None:
        rnd = _os.urandom(2)
    time_bytes = (ts & 0xFFFFFFFF).to_bytes(4, "big")
    md5_prefix = md5_digest(param.encode("utf-8"))[:4]
    data = bytearray(md5_prefix + bytes([0, 0, 0, 0, 0, 1, 7, 4]) + time_bytes)
    r1, r2 = rnd[0], rnd[1]
    key = [74, 0, 22, r2, 71, 108, 0, r1]
    table = list(range(256))
    j = 0
    for i in range(256):
        j = (j + table[i] + key[i & 7]) & 0xFFFFFFFF
        j &= 255
        table[i] = table[j]
    dlen = len(data)
    k = 0
    for i in range(1, dlen + 1):
        idx = ((((i - 1) ^ 1) + ((i - 1) & 1)) << 1) & 255
        table_val = table[idx]
        xor_val = k ^ table_val
        k = (((k | table_val) << 1) - xor_val) & 0xFFFFFFFF
        idx2 = k & 255
        table_val2 = table[idx2]
        table[idx] = table_val2
        table[idx2] = table_val2
        enc_idx = ((table_val2 | table_val2) + (table_val2 & table_val2)) & 255
        data[i - 1] = (data[i - 1] ^ table[enc_idx]) & 0xFF
    w2, w3, w4 = 0xFFFFFFAA, 85, 51
    len_inv = (~dlen) & 0xFFFFFFFF
    for i in range(1, dlen + 1):
        val = data[i - 1]
        val = ((val >> 4) & 15) | ((val & 15) << 4)
        data[i - 1] = val & 0xFF
        if i == dlen:
            data[i - 1] = (val ^ data[0]) & 0xFF
        else:
            nxt = data[i]
            data[i - 1] = ((val | nxt) - (val & nxt)) & 0xFF
        val = data[i - 1]
        t1 = w2 & (val << 1)
        t2 = w3 & (val >> 1)
        val = t1 | t2
        t3 = val << 2
        t4 = w4 & (val >> 2)
        mix = (t3 & 0xFFFFFFCF) | t4
        high = (mix >> 4) & 15
        low = mix & 0x0FFFFFFF
        mix = (low << 4) | high
        val = mix ^ len_inv
        data[i - 1] = val & 0xFF
    out = bytes([132, 4, rnd[0], rnd[1], 0, 0]) + bytes(data)
    return out.hex()


# ===========================================================================
# 设备注册加密原语（device/crypto.rs）
# ===========================================================================
TT_FIXED_STRING_B64 = "TdTC5rgxYgkOUrPHpnM7pByyRiuCmrWKGWs521cXdST0m69/COjWjSanLjfBqVovHwWlGJKu8pSXMrYqOKrdWA=="
TT_MAGIC = bytes([0x74, 0x63, 0x05, 0x10, 0x00, 0x00])
REGISTER_KEY_MASTER_HEX = "ac25c67ddd8f38c1b37a2348828e222e"
REGISTER_KEY_REQ_KEY_B64 = "rCXGfd2POMGzeiNIgo4iLg=="


def tt_encrypt(data, random_bytes32=None):
    """magic + random32 + AES-128-CBC(PKCS7(SHA512(data)+data))。
    key/iv = SHA512(SHA512(random32)+fixed)[0:16]/[16:32]。"""
    if random_bytes32 is None:
        random_bytes32 = _os.urandom(32)
    fixed = base64.b64decode(TT_FIXED_STRING_B64)
    inner = sha512(random_bytes32)
    hv = sha512(inner + fixed)
    aes_key, aes_iv = hv[0:16], hv[16:32]
    hashed_data = sha512(data) + bytes(data)
    padded = pkcs7_pad(hashed_data, 16)
    return TT_MAGIC + bytes(random_bytes32) + aes_cbc_encrypt(padded, aes_key, aes_iv)


def decrypt_register_key(encrypted_key_b64):
    """registerkey 响应 data.key -> 16 字节 secret_key 原文。"""
    data = base64.b64decode(encrypted_key_b64)
    if len(data) < 16:
        raise ValueError("registerkey data too short")
    key = bytes.fromhex(REGISTER_KEY_MASTER_HEX)
    iv, ct = data[:16], data[16:]
    if not ct or len(ct) % 16 != 0:
        raise ValueError("registerkey ciphertext invalid")
    pt = aes_cbc_decrypt(ct, key, iv)
    pad = pt[-1]
    if not (1 <= pad <= 16) or pt[-pad:] != bytes([pad]) * pad:
        raise ValueError("registerkey padding invalid")
    return pt[:-pad]


def reverse_hex(device_id):
    """十进制 id 左补零到 32 位十六进制后按字节对反转。"""
    s = str(device_id)
    if not s.isdigit():
        raise ValueError("device_id is not numeric: %r" % s)
    h = ("%032x" % int(s)).encode("ascii")
    out = bytearray()
    i = len(h)
    while i >= 2:
        out.append(h[i - 2])
        out.append(h[i - 1])
        i -= 2
    return out.decode("ascii")


def encrypt_register_key_request(device_id, iv=None):
    """base64(iv + AES-128-CBC-PKCS7(hex2bin(reverseHex(deviceId))))."""
    key = base64.b64decode(REGISTER_KEY_REQ_KEY_B64)
    if len(key) != 16:
        raise ValueError("registerkey req key len")
    if iv is None:
        iv = _os.urandom(16)
    raw = bytes.fromhex(reverse_hex(device_id))
    padded = pkcs7_pad(raw, 16)
    enc = aes_cbc_encrypt(padded, key, bytes(iv))
    return base64.b64encode(bytes(iv) + enc).decode("ascii")


# ===========================================================================
# 设备身份 DevInfo 与注册流程（device/register.rs）
# ===========================================================================
PKG_NAME = "com.dragon.read"
SDK_VERSION = "v04.04.05-ov-android"
TT_NET = "TTNetVersion:9ac8d95c 2024-11-25 QuicVersion:3f326df4 2024-11-14"


class DevInfo(object):
    def __init__(self):
        self.device_type = "MI 12"
        self.os_api = "29"
        self.os_version = "10"
        self.openudid = random_hex_lower(16)
        self.resolution = "1440*2392"
        self.dpi = "560"
        self.cdid = uuid_v4()
        self.uuid = uuid_v4()
        self.clientudid = uuid_v4()
        self.rom = "EMUI-" + random_alnum(13)
        self.rom_version = random_alnum(2)
        self.device_brand = "Xiaomi"
        self.channel = "xiaomi_1967_64"
        self.version_code = "65132"
        self.version_name = "6.5.1.32"
        self.manifest_version_code = "65132"
        self.update_version_code = "65132"
        self.user_agent = ("com.dragon.read/%s (Linux; U; Android %s; zh_CN; %s; "
                           "Build/MMB29M; Cronet/%s)" %
                           (self.manifest_version_code, self.os_version,
                            self.device_type, TT_NET))

    def url_params(self, extra=None):
        p = [
            ("tt_data", "a"),
            ("os_api", self.os_api),
            ("device_type", self.device_type),
            ("ssmix", "a"),
            ("manifest_version_code", self.manifest_version_code),
            ("dpi", self.dpi),
            ("version_name", self.version_name),
            ("ts", str(now_secs())),
            ("cpu_support64", "true"),
            ("app_type", "normal"),
            ("appTheme", "light"),
            ("ac", "wifi"),
            ("host_abi", "arm64-v8a"),
            ("update_version_code", self.update_version_code),
            ("channel", self.channel),
            ("_rticket", str(now_millis())),
            ("device_platform", "android"),
            ("version_code", self.version_code),
            ("cdid", self.cdid),
            ("os", "android"),
            ("is_android_pad", "0"),
            ("openudid", self.openudid),
            ("package", PKG_NAME),
            ("resolution", self.resolution),
            ("os_version", self.os_version),
            ("language", "zh"),
            ("device_brand", self.device_brand),
            ("need_personal_recommend", "1"),
            ("aid", "1967"),
            ("minor_status", "0"),
            ("app_name", "novel"),
            ("mcc_mnc", "46007"),
        ]
        for k, v in (extra or []):
            p = [(pk, pv) for pk, pv in p if pk != k]
            p.append((k, v))
        return p


class Device(object):
    def __init__(self, device_id="", install_id="", secret_key="", cdid="", openudid=""):
        self.device_id = device_id
        self.install_id = install_id
        self.secret_key = secret_key
        self.cdid = cdid
        self.openudid = openudid

    def to_dict(self):
        return {
            "device_id": self.device_id,
            "install_id": self.install_id,
            "secret_key": self.secret_key,
            "cdid": self.cdid,
            "openudid": self.openudid,
        }

    @classmethod
    def from_dict(cls, d):
        return cls(
            device_id=str(d.get("device_id") or ""),
            install_id=str(d.get("install_id") or ""),
            secret_key=str(d.get("secret_key") or ""),
            cdid=str(d.get("cdid") or ""),
            openudid=str(d.get("openudid") or ""),
        )


# ===========================================================================
# 签名管理（sign/mod.rs Manager）
# ===========================================================================
class SignManager(object):
    def __init__(self):
        self.aid = 1967
        self.license_id = 1611921764
        self.enable_gorgon = False

    def aid_from_query(self, query_string):
        if query_string:
            v = _query_param(query_string, "aid")
            if v is not None and v != "":
                try:
                    return int(v)
                except Exception:
                    pass
        return self.aid

    def generate_headers(self, query_string, post_data=None, opts=None):
        opts = opts or {}
        ts = now_secs()
        ladon_random = _os.urandom(4)
        argus_rand = opts.get("argus_rand")
        if argus_rand is None:
            argus_rand = _random.randint(-(2 ** 31), 2 ** 31 - 1)
        aid = self.aid_from_query(query_string)

        stub_hex = ""
        if not opts.get("skip_stub"):
            src = opts.get("stub_body", post_data)
            if src:
                stub_hex = md5_hex(bytes(src))

        headers = []
        headers.append(("x-ss-req-ticket", str(ts * 1000)))
        headers.append(("x-khronos", str(ts)))
        if not opts.get("skip_ladon"):
            headers.append(("x-ladon", ladon_encrypt(ts, self.license_id, aid, ladon_random)))
        if not opts.get("skip_argus"):
            headers.append(("x-argus", argus_get_sign(
                query_string, stub_hex, ts, aid, self.license_id,
                _query_param(query_string, "device_id") or "",
                opts.get("install_id_field16") or "",
                argus_rand)))
        if stub_hex:
            headers.append(("x-ss-stub", stub_hex))
        if self.enable_gorgon:
            headers.append(("x-gorgon", generate_x_gorgon(query_string)))
        return headers


# ===========================================================================
# 上游 HTTP 客户端（upstream/client.rs）
# ===========================================================================
DEFAULT_USER_AGENT = ("com.dragon.read/66732 (Linux; U; Android 10; zh_CN; Pixel 4 XL; "
                      "Build/QD1A.190821.007;tt-ok/3.12.13.4-tiktok)")


class DeviceFailed(Exception):
    pass


class HttpError(Exception):
    pass


def substitute_device(raw_url, dev):
    openudid = dev.openudid if dev.openudid else dev.device_id
    return (raw_url
            .replace("{device_id}", dev.device_id)
            .replace("{install_id}", dev.install_id)
            .replace("{secret_key}", dev.secret_key)
            .replace("{cdid}", dev.cdid)
            .replace("{openudid}", openudid))


class UpstreamClient(object):
    def __init__(self, store, sign):
        self.store = store
        self.sign = sign
        self.max_retries = 3

    # ---- 底层发送：精确控制头部，不引入额外默认头 ----
    def _send(self, method, url, body, headers, timeout):
        parts = _urlparse.urlsplit(url)
        try:
            conn = _httpclient.HTTPSConnection(parts.hostname, parts.port or 443,
                                               timeout=timeout, context=_SSL_CTX)
        except TypeError:
            conn = _httpclient.HTTPSConnection(parts.hostname, parts.port or 443,
                                               timeout=timeout)
        try:
            path = parts.path or "/"
            if parts.query:
                path += "?" + parts.query
            conn.request(method, path, body=body, headers=dict(headers or {}))
            resp = conn.getresponse()
            data = resp.read()
            rh = [(k.lower(), v) for k, v in resp.getheaders()]
            return resp.status, rh, data
        finally:
            try:
                conn.close()
            except Exception:
                pass

    def do_resp(self, method, url, body, headers, no_sign, timeout=15, sign_opts=None):
        parts = _urlparse.urlsplit(url)
        hdrs = [("User-Agent", DEFAULT_USER_AGENT)]
        for k, v in (headers or []):
            hdrs = [(hk, hv) for hk, hv in hdrs if hk.lower() != k.lower()]
            hdrs.append((k, v))
        if not no_sign:
            sig = self.sign.generate_headers(parts.query or "", body, sign_opts)
            for k, v in sig:
                hdrs = [(hk, hv) for hk, hv in hdrs if hk.lower() != k.lower()]
                hdrs.append((k, v))
        try:
            status, rh, data = self._send(method, url, body, hdrs, timeout)
        except Exception as e:
            raise DeviceFailed("network: %s" % e)
        data = maybe_gunzip(data, rh)
        if status != 200:
            if status in (401, 403):
                raise DeviceFailed("HTTP %d" % status)
            raise HttpError("HTTP %d" % status)
        return data, rh

    def do_with_device(self, method, url, body=None, headers=None, timeout=15):
        """DeviceSigned：取设备 -> 替换占位符 -> 签名 -> 发送；设备类失败换设备重试。"""
        last = None
        for _attempt in range(self.max_retries):
            dev = self.store.get()
            target = substitute_device(url, dev)
            try:
                data, _ = self.do_resp(method, target, body, headers, False, timeout)
                return data
            except DeviceFailed as e:
                last = e
                self.store.invalidate()
                _time.sleep(0.1)
                continue
        raise last if last else RuntimeError("device request failed")

    def do_request(self, method, url, body=None, headers=None, timeout=15):
        """Signed/NoSign：不取设备、不替换占位符。"""
        data, _ = self.do_resp(method, url, body, headers, False, timeout)
        return data

    def do_playback(self, method, url, body, headers, install_id, timeout=12):
        """播放类请求：URL 已替换占位符，签名用「播放签名」——
        x-argus 的 bean field16 填本次请求的 iid。缺这个字段时取流网关
        会回 200 空包（不是报错），是老版本只出一档/点开 502 的根因。"""
        data, _ = self.do_resp(method, url, body, headers, False, timeout,
                               {"install_id_field16": install_id or ""})
        return data


# ===========================================================================
# 设备存储：配置直填 > 文件缓存 > 在线注册
# ===========================================================================
def _device_cache_path():
    """设备缓存路径：环境变量 > 源文件同目录 > cwd > 临时目录（逐个探测可写）。"""
    env = _os.environ.get("FQBOX_DEVICE")
    if env:
        return env
    candidates = []
    try:
        base = _os.path.dirname(_os.path.abspath(__file__))
        candidates.append(_os.path.join(base, "fqbox_device.json"))
    except NameError:
        pass
    try:
        candidates.append(_os.path.join(_os.getcwd(), "fqbox_device.json"))
    except Exception:
        pass
    try:
        import tempfile as _tf
        candidates.append(_os.path.join(_tf.gettempdir(), "fqbox_device.json"))
    except Exception:
        pass
    for p in candidates:
        try:
            if _os.path.exists(p):
                return p
            with open(p, "a"):
                pass
            return p
        except Exception:
            continue
    return candidates[0] if candidates else "fqbox_device.json"


_REGISTER_COOLDOWN = 30        # 注册失败后的重试冷却（秒）
_REGISTER_WAIT_TIMEOUT = 45    # 等待他人注册完成的上限（注册链路约 2~5s）


def _device_usable(dev):
    """设备是否可用来解密正文：缺 secret_key 的设备等于废设备。
    旧实现会把「register_key 失败、secret_key 为空」的设备缓存下来，
    之后每次取正文都在解密处失败 → 用户侧表现为「小说全都看不了」，
    而且重启也不会好（缓存一直命中）。这里必须判掉。"""
    try:
        if not dev or not getattr(dev, "device_id", "") or not getattr(dev, "install_id", ""):
            return False
        k = getattr(dev, "secret_key", "") or ""
        return len(k.strip()) == 32
    except Exception:
        return False


class DeviceStore(object):
    def __init__(self):
        self._dev = None
        self._custom = None
        self._last_attempt = 0.0
        self.cache_path = _device_cache_path()
        # 并发保护：清缓存/首次安装时多个请求线程会同时触发注册，
        # 旧实现会让其余线程撞 30s cooldown 直接失败（表现为「分类一片空白」）。
        # 现在：注册进行中的线程会等待同一结果，而不是抛错。
        self._lock = _threading_module.RLock()
        self._new_lock = _threading_module.Lock()
        self._registering = False
        self._reg_done = _threading_module.Event()

    def set_custom(self, d):
        self._custom = d

    def get(self):
        if self._dev is not None:
            return self._dev
        if self._custom:
            self._dev = Device.from_dict(self._custom)
            return self._dev
        d = self._load_cache()
        if d is not None and _device_usable(d):
            self._dev = d
            return self._dev
        with self._lock:
            if self._dev is not None:          # 双检：别的线程可能刚好注册完
                return self._dev
            if self._registering:              # 注册进行中：等它的结果
                wait = True
            else:
                self._registering = True
                self._reg_done.clear()
                wait = False
        if wait:
            self._reg_done.wait(_REGISTER_WAIT_TIMEOUT)
            if self._dev is not None:
                return self._dev
            raise RuntimeError("device register timeout")
        try:
            now = _time.time()
            left = _REGISTER_COOLDOWN - (now - self._last_attempt)
            if left > 0:
                # 冷却期不再直接抛错（旧行为会让整页/整本书连片空白），
                # 短暂等一下照试，失败顶多再退避一次。
                _time.sleep(min(left, 6.0))
            self._last_attempt = _time.time()
            dev = Registrar().register()
            if not _device_usable(dev):
                try:
                    dev2 = Registrar().register()
                    if _device_usable(dev2):
                        dev = dev2
                except Exception:
                    pass
            self._dev = dev
            if _device_usable(dev):
                self._save_cache(dev)
            return dev
        finally:
            with self._lock:
                self._registering = False
            self._reg_done.set()

    def invalidate(self):
        self._dev = None
        self._last_attempt = 0.0
        try:
            _os.remove(self.cache_path)
        except Exception:
            pass

    def new_device(self):
        """强制注册一台全新设备（用于正文设备池轮换，绕过冷却）。
        用独立锁串行，别碰 get() 的注册状态机，避免把首页/分类请求一起卡住。"""
        with self._new_lock:
            dev = Registrar().register()
            if not _device_usable(dev):
                try:
                    dev2 = Registrar().register()
                    if _device_usable(dev2):
                        dev = dev2
                except Exception:
                    pass
            return dev

    def _load_cache(self):
        try:
            with open(self.cache_path, "r", encoding="utf-8") as f:
                d = _json.load(f)
            dev = Device.from_dict(d)
            if dev.device_id and dev.install_id:
                return dev
        except Exception:
            pass
        return None

    def _save_cache(self, dev):
        try:
            with open(self.cache_path, "w", encoding="utf-8") as f:
                _json.dump(dev.to_dict(), f)
        except Exception:
            pass


# ===========================================================================
# 注册流程（device/register.rs Registrar）
# ===========================================================================
class Registrar(object):
    def __init__(self):
        self.sign = SignManager()
        # registerKey 签名带 x-gorgon
        self.sign.enable_gorgon = True

    def register(self):
        di = DevInfo()
        device_id, install_id = self.device_register(di)
        try:
            self.app_alert_check(di, device_id, install_id)
        except Exception:
            pass
        _time.sleep(2)
        try:
            self.activate_premium(device_id, install_id, di.device_type)
        except Exception:
            pass
        try:
            secret_key = self.register_key(device_id, install_id)
        except Exception:
            secret_key = ""
        return Device(device_id, install_id, secret_key, di.cdid, di.openudid)

    def _post(self, url, headers, body, timeout=30):
        return UpstreamClient(None, self.sign).do_resp(
            "POST", url, body, headers, True, timeout)[0]

    def _get(self, url, headers, timeout=30):
        return UpstreamClient(None, self.sign).do_resp(
            "GET", url, None, headers, True, timeout)[0]

    def device_register(self, di):
        gtime = now_millis()
        header = {
            "display_name": "番茄小说",
            "update_version_code": di.update_version_code,
            "manifest_version_code": di.manifest_version_code,
            "aid": 1967,
            "channel": di.channel,
            "package": PKG_NAME,
            "app_version": di.version_name,
            "version_code": di.version_code,
            "sdk_version": SDK_VERSION,
            "sdk_target_version": 29,
            "os": "Android",
            "os_version": di.os_version,
            "os_api": di.os_api,
            "device_model": di.device_type,
            "device_brand": di.device_brand,
            "device_manufacturer": "Google",
            "device_category": "phone",
            "cpu_abi": "arm64-v8a",
            "release_build": uuid_v4(),
            "density_dpi": di.dpi,
            "display_density": "mdpi",
            "resolution": di.resolution.replace("*", "x"),
            "language": "zh",
            "mac": rand_mac(),
            "timezone": 8,
            "access": "wifi",
            "not_request_sender": 0,
            "carrier": "CHINA MOBILE",
            "mcc_mnc": "46007",
            "rom": di.rom,
            "rom_version": di.rom_version,
            "sig_hash": md5_hex(uuid_v4().encode("utf-8")),
            "openudid": di.openudid,
            "clientudid": di.clientudid,
            "sim_serial_number": [],
            "region": "CN",
            "tz_name": "Asia/Shanghai",
            "tz_offset": 28800,
            "sim_region": "cn",
        }
        body = {"magic_tag": "ss_app_log", "header": header, "_gen_time": gtime}
        json_data = _json.dumps(body, separators=(",", ":")).encode("utf-8")
        post_data = tt_encrypt(gzip_compress(json_data))

        params = di.url_params([])
        req_url = "https://log.snssdk.com/service/2/device_register/?" + sorted_query(params)
        headers = [
            ("content-type", "application/octet-stream;tt-data=a"),
            ("accept-encoding", "gzip"),
            ("user-agent", di.user_agent),
            ("host", "log.snssdk.com"),
            ("connection", "Keep-Alive"),
        ]
        raw = self._post(req_url, headers, post_data)
        rd = _json.loads(raw.decode("utf-8", "replace"))
        device_id = _pick_str(rd, ["device_id_str", "device_id"])
        install_id = _pick_str(rd, ["install_id_str", "install_id"])
        if not device_id or not install_id:
            raise RuntimeError("bad device_register response: %r" % raw[:200])
        return device_id, install_id

    def app_alert_check(self, di, device_id, install_id):
        params = di.url_params([
            ("device_id", device_id),
            ("iid", install_id),
        ])
        query = sorted_query(params)
        req_url = "https://ichannel.snssdk.com/service/2/app_alert_check/?" + query
        headers = [
            ("content-type", "application/octet-stream;tt-data=a"),
            ("accept-encoding", "gzip"),
            ("log-encode-type", "gzip"),
            ("x-tt-request-tag", "t=0;n=1"),
            ("x-ss-req-ticket", str(now_millis())),
            ("sdk-version", "2"),
            ("passport-sdk-version", di.version_code),
            ("x-vc-bdturing-sdk-version", "3.7.4.cn"),
            ("user-agent", di.user_agent),
            ("host", "ichannel.snssdk.com"),
            ("connection", "Keep-Alive"),
        ]
        for k, v in self.sign.generate_headers(query, None):
            headers = [(hk, hv) for hk, hv in headers if hk.lower() != k.lower()]
            headers.append((k, v))
        try:
            self._get(req_url, headers)
        except Exception:
            pass

    def activate_premium(self, device_id, install_id, device_type):
        parts = sorted([
            "aid=1967",
            "app_name=novelapp",
            "channel=0",
            "device_id=%s" % device_id,
            "device_platform=android",
            "device_type=%s" % device_type,
            "iid=%s" % install_id,
            "os_version=0",
            "version_code=61532",
            "version_name=6.1.5.32",
            "manifest_version_code=61532",
            "update_version_code=61532",
        ])
        req_url = ("https://api5-normal-sinfonlinea.fqnovel.com/reading/user/privilege/add/v/?"
                   + "&".join(parts))
        body = _json.dumps({
            "add_count_daily": 0,
            "amount": 2592000,
            "privilege_id": 7210376203117531962,
            "from": 8,
            "unique_key": str(now_millis()),
        }, separators=(",", ":")).encode("utf-8")
        try:
            self._post(req_url, [], body)
        except Exception:
            pass

    def register_key(self, device_id, install_id):
        content = encrypt_register_key_request(device_id)
        parts = sorted([
            "aid=1967",
            "app_name=novelapp",
            "channel=0",
            "device_id=%s" % device_id,
            "device_platform=android",
            "iid=%s" % install_id,
            "os_version=0",
            "version_code=6.1.5.32",
            "version_name=6.1.5.32",
        ])
        param_string = "&".join(parts)
        req_url = "https://reading.snssdk.com/reading/crypt/registerkey?" + param_string
        post_json = _json.dumps({"content": content}, separators=(",", ":")).encode("utf-8")
        compressed = gzip_compress(post_json)
        sig_headers = self.sign.generate_headers(param_string, compressed)

        last_err = ""
        for _attempt in range(3):
            headers = [("User-Agent", "com.dragon.read"), ("Content-Encoding", "gzip")]
            for k, v in sig_headers:
                headers = [(hk, hv) for hk, hv in headers if hk.lower() != k.lower()]
                headers.append((k, v))
            try:
                raw = self._post(req_url, headers, compressed)
            except Exception as e:
                last_err = str(e)
                _time.sleep(1)
                continue
            try:
                rd = _json.loads(raw.decode("utf-8", "replace"))
            except Exception as e:
                last_err = "json: %s" % e
                _time.sleep(1)
                continue
            key = ""
            try:
                key = rd["data"]["key"] or ""
            except Exception:
                key = ""
            if not key:
                last_err = "missing key field"
                _time.sleep(1)
                continue
            dec = decrypt_register_key(key)
            if dec:
                return dec.hex().upper()
            last_err = "decrypt key: empty"
            _time.sleep(1)
        raise RuntimeError("register_key failed: %s" % last_err)


def _pick_str(v, keys):
    for k in keys:
        val = v.get(k) if isinstance(v, dict) else None
        if isinstance(val, str) and val:
            return val
        if val is not None and not isinstance(val, (dict, list, bool)):
            s = str(val)
            if s:
                return s
    return ""


# ===========================================================================
# 上游常量（endpoints/base.rs）
# ===========================================================================
HOST_FQNOVEL = "https://api5-normal-sinfonlineb.fqnovel.com"
HOST_FQNOVELA = "https://api5-normal-sinfonlinea.fqnovel.com"
HOST_NOVEL_SNSSDK = "https://novel.snssdk.com"
HOST_READING_SNSSDK = "https://reading.snssdk.com"
HOST_FANQIENOVEL = "https://fanqienovel.com"
UA_DRAGON = "com.dragon.read"
CONTENT_TYPE_JSON = "application/json; charset=utf-8"


def dragon_read_headers():
    return [("User-Agent", UA_DRAGON)]


def dragon_read_json_headers():
    return [
        ("User-Agent", UA_DRAGON),
        ("Content-Type", CONTENT_TYPE_JSON),
    ]


def phoenix_player_headers():
    return [
        ("User-Agent",
         "com.phoenix.read/71332 (Linux; U; Android 16; zh_CN; 25053RT47C; "
         "Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 "
         "QuicVersion:c67e9834 2025-09-08)"),
        ("Accept", "application/json; charset=utf-8,application/x-protobuf"),
        ("Content-Type", "application/json"),
        ("x-xs-from-web", "0"),
        ("sdk-version", "2"),
    ]


def phoenix_player_url():
    return ("%s/novel/player/multi_video_model/v1/?iid={install_id}"
            "&device_id={device_id}&ac=wifi&channel=update_64&aid=8662"
            "&app_name=novelread&version_code=71332&version_name=7.1.3.32"
            "&device_platform=android&os=android&ssmix=a&device_type=25053RT47C"
            "&device_brand=Redmi&language=zh&os_api=36&os_version=16"
            "&manifest_version_code=71332&resolution=1280*2772&dpi=520"
            "&update_version_code=71332&host_abi=arm64-v8a&dragon_device_type=phone"
            "&pv_player=71332&compliance_status=0&need_personal_recommend=1"
            "&player_so_load=1&is_android_pad_screen=0" % HOST_FQNOVEL)


SHORTPLAY_VIDEO_MODEL_URL = ("https://api3-normal-sinfonlinea.fqnovel.com/novel/player/video_model/v1/"
                             "?iid={install_id}&device_id={device_id}&aid=1967&app_name=novelapp"
                             "&version_code=72132&version_name=7.2.1.32&device_platform=android"
                             "&device_brand=Xiaomi&os_version=13&cdid={cdid}")
VIDEO_DETAIL_PATH = "/novel/player/video_detail/v1/"

# 2026-11 官方 7.0.9.32 抓包里的取流主入口：aid=1967/novelapp 批量
# multi_video_model（c 域）。请求必须走「播放签名」：x-argus 的 bean
# field16 填本次请求的 iid，否则网关回 200 空包（旧实现正是踩这个坑，
# 表现为详情里只有一条线路、点开 502）。
HOST_FQNOVELC = "https://api5-normal-sinfonlinec.fqnovel.com"
UA_DRAGON_PLAYER = ("com.dragon.read/70932 (Linux; U; Android 16; zh_CN; 23078RKD5C; "
                    "Build/BP2A.250605.031.A3; Cronet/TTNetVersion:b9c3e521 2025-09-09 "
                    "QuicVersion:c67e9834 2025-09-08)")


def dragon_batch_player_headers():
    return [
        ("User-Agent", UA_DRAGON_PLAYER),
        ("Accept", "application/json; charset=utf-8,application/x-protobuf"),
        ("Content-Type", "application/json; charset=utf-8"),
        ("x-xs-from-web", "0"),
        ("sdk-version", "2"),
        ("x-vc-bdturing-sdk-version", "4.0.3.cn"),
        ("passport-sdk-version", "5051451"),
    ]


def dragon_batch_player_url():
    return ("%s/novel/player/multi_video_model/v1/?iid={install_id}&device_id={device_id}"
            "&ac=wifi&channel=vivo_1967_64&aid=1967&app_name=novelapp"
            "&version_code=70932&version_name=7.0.9.32&device_platform=android&os=android"
            "&ssmix=a&device_type=23078RKD5C&device_brand=Redmi&language=zh&os_api=36"
            "&os_version=16&manifest_version_code=70932&resolution=1220*2547&dpi=480"
            "&update_version_code=70932&host_abi=arm64-v8a&dragon_device_type=phone"
            "&pv_player=70932&compliance_status=0&need_personal_recommend=1&player_so_load=1"
            "&is_android_pad_screen=0&rom_version=miui_V816_OS3.0.305.0.WMLCNXM"
            "&cdid={cdid}" % HOST_FQNOVELC)


def multi_video_model_body(video_id):
    """批量取流请求体（aid=1967 与 phoenix 同构：mixed_video_id_map["1004"]）。"""
    return _json.dumps({
        "biz_param": {
            "detail_page_version": 0,
            "device_level": 3,
            "disable_digg_stat": False,
            "need_all_video_definition": True,
            "need_mp4_align": False,
            "use_os_player": False,
            "use_server_dns": False,
            "video_platform": 1024,
        },
        "mixed_video_id_map": {"1004": [video_id]},
    }, separators=(",", ":")).encode("utf-8")


def shortplay_video_model_body(video_id):
    return _json.dumps({
        "video_id": video_id,
        "content_type": 1004,
        "biz_param": {
            "detail_page_version": 0,
            "device_level": 3,
            "disable_digg_stat": False,
            "disable_video_relate_book": False,
            "from_video_id": "",
            "need_all_video_definition": True,
            "need_mp4_align": False,
            "source": 4,
            "use_os_player": False,
            "use_server_dns": False,
            "video_platform": 3,
        },
    }, separators=(",", ":")).encode("utf-8")
UA_WINDOWS_BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
FALLBACK_USER_AGENT = ("com.xs.fm/632 (Linux; U; Android 15; zh_CN; 23049RAD8C; "
                       "Build/AQ3A.250226.002; Cronet/TTNetVersion:fc4cebd3 2024-12-10 "
                       "QuicVersion:d9628e3d 2024-10-11)")


def video_detail_url():
    return phoenix_player_url().replace("/novel/player/multi_video_model/v1/", VIDEO_DETAIL_PATH, 1)


# ===========================================================================
# spade 直链解密（endpoints/video.rs）
# ===========================================================================
SPADE_CONSTANTS = bytes([
    77, 212, 194, 230, 184, 49, 98, 9, 14, 82, 179, 199, 166, 115, 59, 164,
    28, 178, 70, 43, 130, 154, 181, 138, 25, 107, 57, 219, 87, 23, 117, 36,
    244, 155, 175, 127, 8, 232, 214, 141, 38, 167, 46, 55, 193, 169, 90, 47,
    31, 5, 165, 24, 146, 174, 242, 148, 151, 50, 182, 42, 56, 170, 221, 88,
])


def audio_b64_decode(s):
    """容忍缺 padding 的 base64 解码。"""
    trimmed = str(s or "").strip()
    pad = (4 - len(trimmed) % 4) % 4
    padded = trimmed + "=" * pad
    cleaned = "".join(c for c in padded if c != "\r" and c != "\n")
    try:
        return base64.b64decode(cleaned)
    except Exception:
        return b""


def bit_count(n):
    return bin(n).count("1")


def decrypt_spade_url(value, key_seed):
    if not value:
        return ""
    raw = audio_b64_decode(value)
    if len(raw) < 5 or raw[0] != 168 or raw[2] != 1 or raw[3] != 0:
        return value
    cipher_data = raw[4:]
    cipher_len = len(cipher_data) // 16 * 16
    cipher_data = cipher_data[:cipher_len]
    if not cipher_data:
        return value
    h1 = sha512(bytes(key_seed))
    seed = h1 + SPADE_CONSTANTS
    h2 = sha512(seed)
    out = aes_cbc_decrypt(cipher_data, h2[0:16], h2[16:32])
    try:
        out = pkcs7_unpad(out, 16)
    except Exception:
        pass
    return out.decode("utf-8", "replace").rstrip("\x00")


def derive_spade_content_key(value):
    """spade_a -> 16 字节内容密钥（hex 字符串形式藏在变体里）。"""
    if not value:
        return b""
    raw = audio_b64_decode(value)
    if len(raw) < 3:
        return b""
    out_len = len(raw) - (raw[0] ^ raw[1] ^ raw[2]) + 0x2F
    if out_len < 33 or out_len + 1 > len(raw):
        return b""
    buf = bytearray(raw[1:1 + out_len])
    src = bytes(buf)
    prev_a = 0x55
    prev_b = 0xF6
    for i, cur in enumerate(src):
        if i & 1 == 1:
            keep = cur
        else:
            keep = prev_a
            prev_a = prev_b
            prev_b = cur
        buf[i] = (((prev_a ^ cur) - bit_count(i) - 0x15) & 0xFF)
        prev_a = keep
    key_hex = buf[1:33].decode("utf-8", "replace")
    try:
        key = bytes.fromhex(key_hex)
    except Exception:
        return b""
    return key if len(key) == 16 else b""


# ---- 响应解析工具 ----
def strip_control_chars(b):
    out = bytearray()
    for c in bytes(b):
        if c <= 0x08 or c == 0x0B or c == 0x0C or (0x0E <= c <= 0x1F) or c == 0x7F:
            continue
        out.append(c)
    return bytes(out)


def _as_map(v):
    return v if isinstance(v, dict) else None


def _int64_from_any(v):
    if isinstance(v, bool):
        return 0
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return int(v)
    if isinstance(v, str):
        return _scan_i64(v)
    return 0


def _scan_i64(s):
    t = s.strip()
    sign = 1
    i = 0
    if t and t[0] in "+-":
        if t[0] == "-":
            sign = -1
        i = 1
    digits = []
    while i < len(t) and t[i].isdigit():
        digits.append(t[i])
        i += 1
    if not digits:
        return 0
    return sign * int("".join(digits))


def variant_display_name(height):
    if height <= 0:
        return ""
    if height <= 360:
        return "360P"
    if height <= 480:
        return "480P"
    if height <= 540:
        return "540P"
    if height <= 720:
        return "720P"
    if height <= 1080:
        return "1080P"
    if height <= 1440:
        return "2K"
    return "4K"


def video_quality_score(info):
    codec = ""
    v = info.get("codec_type")
    if isinstance(v, str):
        codec += v.lower()
    meta = _as_map(info.get("video_meta"))
    if meta:
        v = meta.get("codec_type")
        if isinstance(v, str):
            codec += " " + v.lower()
    v = info.get("gear_des_key")
    if isinstance(v, str):
        codec += " " + v.lower()
    if "bytevc2" in codec:
        return None
    w = _int64_from_any(info.get("vwidth"))
    h = _int64_from_any(info.get("vheight"))
    b = _int64_from_any(info.get("bitrate"))
    if b == 0:
        b = _int64_from_any(info.get("real_bitrate"))
    bonus = 1 if ("h264" in codec or "avc1" in codec) else 0
    return w * 1000000000 + h * 1000000 + b + bonus


def _decode_video_model(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        try:
            j = _json.loads(v)
            if isinstance(j, dict):
                return j
        except Exception:
            return None
    return None


def video_models(data):
    """data.video_model（对象或 JSON 字符串）优先，其次各子项的 video_model。"""
    out = []
    top = data.get("video_model")
    if top is not None:
        m = _decode_video_model(top)
        if m is not None:
            out.append(m)
    for item in data.values():
        if isinstance(item, dict):
            m = _decode_video_model(item.get("video_model"))
            if m is not None:
                out.append(m)
    return out


def decrypt_variant_entry(info, key_seed):
    """一条 video_list 档位 -> (可播放 URL, 内容密钥)。"""
    if not key_seed:
        return None
    raw_url = info.get("main_url") if isinstance(info.get("main_url"), str) else ""
    if not raw_url:
        raw_url = info.get("backup_url_1") if isinstance(info.get("backup_url_1"), str) else ""
    if raw_url and not raw_url.startswith("http"):
        dec = audio_b64_decode(raw_url)
        if dec.startswith(b"http"):
            raw_url = dec.decode("utf-8", "replace")
    u = decrypt_spade_url(raw_url, key_seed)
    if not u:
        return None
    spade_a = info.get("spade_a") if isinstance(info.get("spade_a"), str) else ""
    return u, derive_spade_content_key(spade_a)


def select_video_source(variants, resolve):
    """按画质打分降序选第一个能解出 URL 的档；全被编码门拒 -> CodecRejected。"""
    unresolved = "notfound"
    infos = []
    for v in variants:
        info = _as_map(v)
        if info is None:
            continue
        score = video_quality_score(info)
        if score is None:
            unresolved = "codec"
            continue
        infos.append((score, info))
    infos.sort(key=lambda t: t[0], reverse=True)
    for _score, info in infos:
        r = resolve(info)
        if r is not None:
            return "found", r
    return unresolved, None


def fallback_api_url(model):
    u = ""
    f = model.get("fallback_api")
    if isinstance(f, dict):
        u = f.get("fallback_api") if isinstance(f.get("fallback_api"), str) else ""
    elif isinstance(f, str):
        try:
            m = _json.loads(f)
            if isinstance(m, dict) and isinstance(m.get("fallback_api"), str):
                u = m["fallback_api"]
        except Exception:
            pass
        if not u:
            u = f
    u = u.replace("&stream_type=audio_encrypt", "")
    u = u.replace("?stream_type=audio_encrypt&", "?")
    return u


_FPLAY_CODEC_TYPE_RE = _re.compile(r"([?&])codec_type=\d+")


def prefer_h265_fallback_url(url):
    """fplay URL 的 codec_type：3/4=bytevc1，0/1/2=h265。改成 1 优先拿 h265 档。"""
    if not url or "codec_type=" not in url:
        return url
    return _FPLAY_CODEC_TYPE_RE.sub(r"\1codec_type=1", url, count=1)


def extract_video_list_source(video_list):
    """旧式明文 video_list（play_url/main_url，无 spade）。"""
    return select_video_source(list(reversed(video_list)), lambda info: (
        next((u for u in (info.get("play_url"), info.get("main_url"))
              if isinstance(u, str) and u), None), b""))


def video_model_encrypted(model):
    vl = model.get("video_list")
    if not isinstance(vl, list):
        return False
    for item in vl:
        info = _as_map(item)
        if info is None:
            continue
        ei = _as_map(info.get("encrypt_info"))
        if ei and ei.get("encrypt") is True:
            return True
    return False


def extract_video_model_url(model):
    vl = model.get("video_list")
    if not isinstance(vl, list):
        return "notfound", None
    return extract_video_list_source(vl)


def extract_video_info_list_map_url(data):
    vm = _as_map(data.get("video_info_list_map"))
    if vm is None:
        return "notfound", None
    video_list = None
    for v in vm.values():
        if isinstance(v, list) and v:
            video_list = v
            break
    if video_list is None:
        return "notfound", None
    info = _as_map(video_list[0])
    if info is None:
        return "notfound", None
    pil = info.get("play_info_list")
    if not isinstance(pil, list):
        return "notfound", None
    return extract_video_list_source(pil)


def extract_shortplay_video_model_source(model):
    video_list = _as_map(model.get("video_list"))
    if video_list is None:
        return "notfound", None
    ks = model.get("key_seed")
    key_seed = None
    if isinstance(ks, str) and ks:
        key_seed = audio_b64_decode(ks)
    return select_video_source(list(video_list.values()),
                               lambda info: decrypt_variant_entry(info, key_seed))


def variant_rows_scored(video_list, key_seed):
    rows = []
    if not isinstance(video_list, dict):
        return rows
    for slot, value in video_list.items():
        info = _as_map(value)
        if info is None:
            continue
        w = _int64_from_any(info.get("vwidth"))
        h = _int64_from_any(info.get("vheight"))
        short_edge = min(w, h) if (w > 0 and h > 0) else max(w, h)
        name = variant_display_name(short_edge)
        score = video_quality_score(info)
        if score is None:
            continue
        r = decrypt_variant_entry(info, key_seed)
        if r is None:
            continue
        url, key = r
        rows.append((score, {
            "name": name, "width": w, "height": h,
            "url": url, "key_hex": key.hex(),
        }))
    rows.sort(key=lambda t: t[0], reverse=True)
    return rows


def merge_variant_rows(scored):
    """按 name 去重（先到先得），再按画质分降序。"""
    seen = set()
    out = []
    for score, row in scored:
        name = row.get("name") or ""
        if not name or name in seen:
            continue
        seen.add(name)
        out.append((score, row))
    out.sort(key=lambda t: t[0], reverse=True)
    return [row for _score, row in out]

# ===========================================================================
# FqBox 客户端：所有上游端点
# ===========================================================================
def _reading724_params():
    return [
        ("iid", "{install_id}"),
        ("device_id", "{device_id}"),
        ("ac", "wifi"),
        ("channel", "xiaomi_1967_64"),
        ("aid", "1967"),
        ("app_name", "novelapp"),
        ("version_code", "72432"),
        ("version_name", "7.2.4.32"),
        ("device_platform", "android"),
        ("os", "android"),
        ("ssmix", "a"),
        ("device_type", "25053RT47C"),
        ("device_brand", "Redmi"),
        ("language", "zh"),
        ("os_api", "36"),
        ("os_version", "16"),
        ("manifest_version_code", "72432"),
        ("resolution", "1280*2620"),
        ("dpi", "520"),
        ("update_version_code", "72432"),
        ("host_abi", "arm64-v8a"),
        ("dragon_device_type", "phone"),
        ("pv_player", "72432"),
        ("compliance_status", "0"),
        ("need_personal_recommend", "1"),
        ("player_so_load", "1"),
        ("is_android_pad_screen", "0"),
        ("rom_version", "miui_V816_OS3.0.9.0.WOLCNXM"),
    ]


# ===========================================================================
# 正文解密（crypto.rs decrypt_upstream）：b64 -> [iv16][ct] -> AES-CBC -> unpad
# ===========================================================================
def decrypt_upstream(encrypted_b64, secret_key_hex):
    """reading.snssdk.com 正文/漫画内容解密。松散 unpad + gzip 自动解压。"""
    try:
        raw = base64.b64decode(encrypted_b64)
    except Exception as e:
        raise ValueError("base64: %s" % e)
    if len(raw) < 16:
        raise ValueError("ciphertext too short: %d" % len(raw))
    try:
        key = bytes.fromhex(secret_key_hex.strip())
    except Exception:
        raise ValueError("bad secret key")
    if len(key) != 16:
        raise ValueError("bad secret key")
    iv, ct = raw[:16], raw[16:]
    if len(ct) % 16 != 0:
        raise ValueError("ciphertext not block-aligned: %d" % len(ct))
    pt = aes_cbc_decrypt(ct, key, iv)
    if pt:
        pad = pt[-1]
        if 0 < pad <= 16 and pad <= len(pt):
            pt = pt[:len(pt) - pad]
    if len(pt) >= 2 and pt[0] == 0x1f and pt[1] == 0x8b:
        pt = gunzip_bytes(pt)
    return pt


# ===========================================================================
# AES-256-GCM（漫画图片解密，manga.rs decryptMangaImage）
# ===========================================================================
def _aes_key_schedule(key):
    """通用 AES 密钥扩展（128/192/256 位）-> (round_keys, rounds)。"""
    nk = len(key) // 4
    if nk not in (4, 6, 8):
        raise ValueError("bad aes key length")
    nr = {4: 10, 6: 12, 8: 14}[nk]
    w = [list(key[i * 4:i * 4 + 4]) for i in range(nk)]
    total = 4 * (nr + 1)
    rcon = 1
    for i in range(nk, total):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_AES_SBOX[b] for b in t]
            t[0] ^= rcon
            rcon = _aes_xtime(rcon)
        elif nk > 6 and i % nk == 4:
            t = [_AES_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    rk = []
    for r in range(nr + 1):
        rk.append(bytes(b for word in w[r * 4:r * 4 + 4] for b in word))
    return rk, nr


def _aes_encrypt_block_generic(block, rk, nr):
    def add_round_key(state, r):
        return [state[i] ^ r[i] for i in range(16)]

    def sub_shift(state):
        out = [0] * 16
        for c in range(4):
            for r in range(4):
                out[c * 4 + r] = _AES_SBOX[state[((c + r) % 4) * 4 + r]]
        return out

    def mix(state):
        out = [0] * 16
        for c in range(4):
            col = state[c * 4:c * 4 + 4]
            out[c * 4 + 0] = _aes_mul(col[0], 2) ^ _aes_mul(col[1], 3) ^ col[2] ^ col[3]
            out[c * 4 + 1] = col[0] ^ _aes_mul(col[1], 2) ^ _aes_mul(col[2], 3) ^ col[3]
            out[c * 4 + 2] = col[0] ^ col[1] ^ _aes_mul(col[2], 2) ^ _aes_mul(col[3], 3)
            out[c * 4 + 3] = _aes_mul(col[0], 3) ^ col[1] ^ col[2] ^ _aes_mul(col[3], 2)
        return out

    s = add_round_key(list(block), rk[0])
    for rnd in range(1, nr):
        s = sub_shift(s)
        s = mix(s)
        s = add_round_key(s, rk[rnd])
    s = sub_shift(s)
    s = add_round_key(s, rk[nr])
    return bytes(s)


def _gf_mul_128(x, y):
    """GF(2^128) 乘法（GCM 规约多项式，位反射约定）。"""
    z = bytearray(16)
    v = bytearray(y)
    for i in range(128):
        if (x[i // 8] >> (7 - (i % 8))) & 1 == 1:
            for j in range(16):
                z[j] ^= v[j]
        lsb = v[15] & 1
        for j in range(15, 0, -1):
            v[j] = (v[j] >> 1) | ((v[j - 1] & 1) << 7)
        v[0] >>= 1
        if lsb == 1:
            v[0] ^= 0xe1
    return bytes(z)


def _ghash_128(h, data):
    y = bytearray(16)
    for i in range(0, len(data), 16):
        block = data[i:i + 16]
        for j in range(min(16, len(block))):
            y[j] ^= block[j]
        y = bytearray(_gf_mul_128(bytes(y), h))
    return bytes(y)


def _inc32(block):
    b = bytearray(block)
    for i in range(15, 11, -1):
        b[i] = (b[i] + 1) & 0xff
        if b[i] != 0:
            break
    return bytes(b)


_GHASH_TBLS = {}   # H(16 bytes) -> (16 个 256 项 int 表)，小容量缓存


def _ghash_table_ints(h16):
    """GHASH 乘法表：tbl[i][b] = 第 i 字节为 b 的单位块经 GF(2^128) 乘 H。
    利用乘法对 XOR 的双线性，只用 16×8 次 _gf_mul_128 建基，再按位组合。"""
    t = _GHASH_TBLS.get(h16)
    if t is not None:
        return t
    tbl = []
    for i in range(16):
        base = []
        for bit in range(8):
            unit = bytearray(16)
            unit[i] = 1 << bit
            base.append(int.from_bytes(_gf_mul_128(bytes(unit), h16), "big"))
        row = [0] * 256
        for b in range(1, 256):
            acc = 0
            bb = b
            bit = 0
            while bb:
                if bb & 1:
                    acc ^= base[bit]
                bb >>= 1
                bit += 1
            row[b] = acc
        tbl.append(row)
    if len(_GHASH_TBLS) >= 4:
        _GHASH_TBLS.clear()
    _GHASH_TBLS[h16] = tbl
    return tbl


def _ghash_fast(h16, data):
    """表驱动 GHASH，与 _ghash_128 输出逐字节一致。"""
    if not data:
        return b"\x00" * 16
    tbl = _ghash_table_ints(h16)
    y = 0
    n = len(data)
    off = 0
    while off < n:
        blk = data[off:off + 16]
        if len(blk) < 16:
            blk = blk + b"\x00" * (16 - len(blk))
        zb = (int.from_bytes(blk, "big") ^ y).to_bytes(16, "big")
        acc = 0
        for i in range(16):
            acc ^= tbl[i][zb[i]]
        y = acc
        off += 16
    return y.to_bytes(16, "big")


def aes256_gcm_decrypt(data, key):
    """AES-256-GCM：12 字节 nonce 前缀 + 16 字节 tag 后缀，无 AAD。
    后端：pycryptodome -> cryptography -> 纯 Python（T-table 密钥流 + 表驱动 GHASH）。"""
    if len(data) < 28:
        raise ValueError("image too short")
    if len(key) != 32:
        raise ValueError("bad key length")
    iv, tag, ct = data[:12], data[-16:], data[12:-16]
    if _PCD_AES is not None:
        try:
            c = _PCD_AES.new(key, _PCD_AES.MODE_GCM, nonce=iv)
            return c.decrypt_and_verify(ct, tag)
        except ValueError:
            raise ValueError("gcm: authentication failed")
        except Exception:
            pass
    if _CRY_Cipher is not None:
        try:
            from cryptography.exceptions import InvalidTag as _InvTag
            dec = _CRY_Cipher(_CRY_ALG.AES(key),
                              _CRY_MODES.GCM(iv, tag)).decryptor()
            try:
                return dec.update(ct) + dec.finalize()
            except _InvTag:
                raise ValueError("gcm: authentication failed")
        except ValueError:
            raise
        except Exception:
            pass
    # 纯 Python：T-table 连续块加密 + 表驱动 GHASH
    j0 = bytearray(16)
    j0[:12] = iv
    j0[15] = 1
    j0_int = int.from_bytes(bytes(j0), "big")
    h = _aes_encrypt_blocks_fast(bytes(key), 0, 1)
    ghash_in = bytes(ct) + b"\x00" * ((16 - len(ct) % 16) % 16)
    ghash_in += b"\x00" * 8 + (len(ct) * 8).to_bytes(8, "big")
    s = _ghash_fast(h, ghash_in)
    ek = _aes_encrypt_blocks_fast(bytes(key), j0_int, 1)
    expected = bytes(a ^ b for a, b in zip(ek, s))
    if expected != tag:
        raise ValueError("gcm: authentication failed")
    n = len(ct)
    if n == 0:
        return b""
    ks = _aes_encrypt_blocks_fast(bytes(key), (j0_int + 1) & _CTR_MASK128,
                                  (n + 15) // 16)
    return (int.from_bytes(ct, "big") ^
            int.from_bytes(ks[:n], "big")).to_bytes(n, "big")


# ===========================================================================
# CENC / AES-CTR 解密（视频轨、音频轨、流式代理共用）
# 参考 byte-dance fqapp muxer：encv/enca + sinf(tenc) + senc + saiz + saio
# ===========================================================================
_CTR_MASK128 = (1 << 128) - 1

# ---- AES-CTR 后端：pycryptodome / cryptography / 纯 Python T-table ----
try:
    from Crypto.Cipher import AES as _PCD_AES
except Exception:
    _PCD_AES = None
try:
    from cryptography.hazmat.primitives.ciphers import (
        Cipher as _CRY_Cipher, algorithms as _CRY_ALG, modes as _CRY_MODES)
except Exception:
    _CRY_Cipher = None

# T-table（Te0~Te3 + S盒直查），供纯 Python 快速块加密
_TE = None


def _build_te_tables():
    global _TE
    if _TE is not None:
        return _TE
    te0 = [0] * 256
    for x in range(256):
        s = _AES_SBOX[x]
        te0[x] = ((_aes_mul(s, 2) << 24) | (s << 16) | (s << 8) | _aes_mul(s, 3))
    te1 = [((v >> 8) | (v << 24)) & 0xffffffff for v in te0]
    te2 = [((v >> 16) | (v << 16)) & 0xffffffff for v in te0]
    te3 = [((v >> 24) | (v << 8)) & 0xffffffff for v in te0]
    _TE = (te0, te1, te2, te3)
    return _TE


def _aes_encrypt_blocks_fast(key, counter_int, nblocks):
    """连续 nblocks 个 AES 块加密，返回 bytes（16*nblocks）。
    counter_int 为第一个块的 128-bit 计数器值（大端）。"""
    if nblocks <= 0:
        return b""
    total = 16 * nblocks
    if _PCD_AES is not None:
        c = _PCD_AES.new(key, _PCD_AES.MODE_CTR, nonce=b"",
                         initial_value=counter_int.to_bytes(16, "big"))
        return c.encrypt(b"\x00" * total)
    if _CRY_Cipher is not None:
        enc = _CRY_Cipher(_CRY_ALG.AES(key),
                          _CRY_MODES.CTR(counter_int.to_bytes(16, "big"))).encryptor()
        return enc.update(b"\x00" * total) + enc.finalize()
    # 纯 Python T-table
    te0, te1, te2, te3 = _build_te_tables()
    sb = _AES_SBOX
    rk, nr = _aes_key_schedule(key)
    rkw = []
    for r in range(nr + 1):
        b = rk[r]
        rkw.append((int.from_bytes(b[0:4], "big"), int.from_bytes(b[4:8], "big"),
                    int.from_bytes(b[8:12], "big"), int.from_bytes(b[12:16], "big")))
    out = bytearray(total)
    ctr = counter_int & _CTR_MASK128
    # 计数器按 4 个字递进（低位进位；等价对 128-bit 整数递增）
    c0 = (ctr >> 96) & 0xffffffff
    c1 = (ctr >> 64) & 0xffffffff
    c2 = (ctr >> 32) & 0xffffffff
    c3 = ctr & 0xffffffff
    k0 = rkw[0]
    last = nr - 1
    for i in range(nblocks):
        s0 = c0 ^ k0[0]
        s1 = c1 ^ k0[1]
        s2 = c2 ^ k0[2]
        s3 = c3 ^ k0[3]
        for rnd in range(1, nr):
            r0, r1, r2, r3 = rkw[rnd]
            t0 = te0[s0 >> 24] ^ te1[(s1 >> 16) & 0xff] ^ te2[(s2 >> 8) & 0xff] ^ te3[s3 & 0xff] ^ r0
            t1 = te0[s1 >> 24] ^ te1[(s2 >> 16) & 0xff] ^ te2[(s3 >> 8) & 0xff] ^ te3[s0 & 0xff] ^ r1
            t2 = te0[s2 >> 24] ^ te1[(s3 >> 16) & 0xff] ^ te2[(s0 >> 8) & 0xff] ^ te3[s1 & 0xff] ^ r2
            t3 = te0[s3 >> 24] ^ te1[(s0 >> 16) & 0xff] ^ te2[(s1 >> 8) & 0xff] ^ te3[s2 & 0xff] ^ r3
            s0, s1, s2, s3 = t0, t1, t2, t3
        r0, r1, r2, r3 = rkw[last + 1]
        o0 = ((sb[t0 >> 24] << 24) | (sb[(t1 >> 16) & 0xff] << 16) |
              (sb[(t2 >> 8) & 0xff] << 8) | sb[t3 & 0xff]) ^ r0
        o1 = ((sb[t1 >> 24] << 24) | (sb[(t2 >> 16) & 0xff] << 16) |
              (sb[(t3 >> 8) & 0xff] << 8) | sb[t0 & 0xff]) ^ r1
        o2 = ((sb[t2 >> 24] << 24) | (sb[(t3 >> 16) & 0xff] << 16) |
              (sb[(t0 >> 8) & 0xff] << 8) | sb[t1 & 0xff]) ^ r2
        o3 = ((sb[t3 >> 24] << 24) | (sb[(t0 >> 16) & 0xff] << 16) |
              (sb[(t1 >> 8) & 0xff] << 8) | sb[t2 & 0xff]) ^ r3
        p = i * 16
        out[p:p + 4] = o0.to_bytes(4, "big")
        out[p + 4:p + 8] = o1.to_bytes(4, "big")
        out[p + 8:p + 12] = o2.to_bytes(4, "big")
        out[p + 12:p + 16] = o3.to_bytes(4, "big")
        # 先用后递增：第 i 块用 ctr+i
        c3 += 1
        if c3 > 0xffffffff:
            c3 = 0
            c2 += 1
            if c2 > 0xffffffff:
                c2 = 0
                c1 += 1
                if c1 > 0xffffffff:
                    c1 = 0
                    c0 = (c0 + 1) & 0xffffffff
    return bytes(out)


def _ctr_keystream_int(nbytes, key, ctr_int):
    """生成 nbytes 字节 AES-CTR 密钥流，返回一个大整数（高位对齐）。"""
    if nbytes <= 0:
        return 0
    ks = _aes_encrypt_blocks_fast(bytes(key), ctr_int, (nbytes + 15) // 16)
    return int.from_bytes(ks, "big")


def aes_ctr_xor(seg, key, ctr_int):
    """整段 AES-CTR（加解密同式）。ctr_int 为 128-bit 大端计数器初值。"""
    if not seg:
        return b""
    n = len(seg)
    ks = _aes_encrypt_blocks_fast(bytes(key), ctr_int, (n + 15) // 16)
    return (int.from_bytes(seg, "big") ^
            int.from_bytes(ks[:n], "big")).to_bytes(n, "big")


def _ctr_decrypt_region(data, file_off, length, key, base_ctr, region_start):
    """解密 data[file_off:file_off+length]。
    region_start 为区段相对样本起始的偏移（CENC 块计数按整样本连续计，
    含明文区段也占块）。key 为 16/24/32 字节 AES 密钥。"""
    if length <= 0:
        return
    start_block = region_start // 16
    block_off = region_start % 16
    total = block_off + length
    ks = _aes_encrypt_blocks_fast(bytes(key),
                                  (base_ctr + start_block) & _CTR_MASK128,
                                  (total + 15) // 16)
    ks = ks[block_off:block_off + length]
    seg = bytes(data[file_off:file_off + length])
    data[file_off:file_off + length] = (int.from_bytes(seg, "big") ^
                                        int.from_bytes(ks, "big")).to_bytes(length, "big")


def _find_box(data, fourcc, start):
    """从 start 起扫描首个 fourcc 盒子，返回 (offset, size)。"""
    b = fourcc.encode("ascii") if isinstance(fourcc, str) else fourcc
    for i in range(max(start, 4), len(data) - 8):
        if data[i:i + 4] == b:
            sz = int.from_bytes(data[i - 4:i], "big")
            if 0 < sz < 5000000:
                return i - 4, sz
    return -1, 0


def _get_box(data, fourcc, stbl_off):
    o, sz = _find_box(data, fourcc, stbl_off)
    if o >= 0:
        return bytes(data[o + 8:o + sz])
    return None


def _iv_to_ctr(iv, iv_len, constant_iv=b""):
    """CENC 样本 IV -> 128-bit CTR 初值。8 字节 IV 高位对齐补零。"""
    v = iv if iv_len != 0 else (constant_iv or iv)
    if len(v) >= 16:
        return int.from_bytes(bytes(v[:16]), "big")
    if len(v) <= 0:
        return 0
    return int.from_bytes(bytes(v) + b"\x00" * (16 - len(v)), "big")


def _enc_regions(subsamples, sample_sz):
    """需要解密的区间 [(start_in_sample, end_in_sample)]；空 -> 整段加密。"""
    if not subsamples:
        return [(0, sample_sz)]
    regions = []
    pos = 0
    for clear, enc in subsamples:
        pos += clear
        if enc > 0:
            regions.append((pos, pos + enc))
        pos += enc
    return regions


def _parse_track(moov, t_off):
    """解析 trak -> (sizes, offsets, cns, aux_off, aux_sz, ns) 或 None。"""
    stbl_off, _ = _find_box(moov, "stbl", t_off + 8)

    stsz = _get_box(moov, "stsz", stbl_off)
    if stsz is None or len(stsz) < 12:
        return None
    ds = int.from_bytes(stsz[4:8], "big")
    ns = int.from_bytes(stsz[8:12], "big")
    sizes = []
    if ds == 0:
        for i in range(ns):
            if 16 + i * 4 > len(stsz):
                break
            sizes.append(int.from_bytes(stsz[12 + i * 4:16 + i * 4], "big"))
    else:
        sizes = [ds] * ns

    stco = _get_box(moov, "stco", stbl_off)
    if stco is None or len(stco) < 8:
        return None
    nc = int.from_bytes(stco[4:8], "big")
    offsets = []
    for i in range(nc):
        if 12 + i * 4 > len(stco):
            break
        offsets.append(int.from_bytes(stco[8 + i * 4:12 + i * 4], "big"))

    stsc = _get_box(moov, "stsc", stbl_off)
    if stsc is None or len(stsc) < 8:
        return None
    nsc = int.from_bytes(stsc[4:8], "big")
    entries = []
    for i in range(nsc):
        base = 8 + i * 12
        if base + 12 > len(stsc):
            break
        entries.append((int.from_bytes(stsc[base:base + 4], "big"),
                        int.from_bytes(stsc[base + 4:base + 8], "big"),
                        int.from_bytes(stsc[base + 8:base + 12], "big")))

    cns = [0] * nc
    for i in range(nsc):
        fc, spc = entries[i][0], entries[i][1]
        end = nc
        if i + 1 < nsc:
            end = entries[i + 1][0] - 1
        for c in range(fc - 1, min(end, nc)):
            cns[c] = spc

    saiz = _get_box(moov, "saiz", stbl_off)
    if saiz is None or len(saiz) < 9:
        return None
    da = saiz[4]
    na = int.from_bytes(saiz[5:9], "big")

    saio = _get_box(moov, "saio", stbl_off)
    if saio is None or len(saio) < 12:
        return None
    aux_off = int.from_bytes(saio[8:12], "big")
    # senc 盒实际大小优先（na*max(da,8) 只是兜底估算）
    senc_o, senc_sz = _find_box(moov, "senc", stbl_off)
    if senc_o >= 0 and senc_sz > 8:
        aux_sz = senc_sz - 8
    else:
        aux_sz = na * max(da, 8)

    return sizes, offsets, cns, aux_off, aux_sz, ns


def _iter_trak_offsets(moov):
    start = 0
    while True:
        off, sz = _find_box(moov, "trak", start)
        if off < 0:
            return
        yield off, sz
        start = off + sz


def _trak_handler(moov, t_off):
    """mdia->hdlr 的 handler_type（vide / soun / 其它）。"""
    h_off, _ = _find_box(moov, "hdlr", t_off)
    if h_off < 0:
        return b""
    if h_off + 20 <= len(moov):
        return bytes(moov[h_off + 16:h_off + 20])
    return b""


def _track_enc_config(moov, t_off, t_sz):
    """读取 trak 加密配置 -> (iv_len, constant_iv, use_subsample, entry_size)。"""
    iv_len, constant_iv, use_subsample, entry_size = 8, b"", False, 6
    o, _s = _find_box(moov, "tenc", t_off)
    if o >= 0 and o + 30 <= len(moov):
        version = moov[o + 8]
        flags = int.from_bytes(moov[o + 9:o + 12], "big")
        iv_len = moov[o + 13]
        if version >= 1:
            civ_len = moov[o + 30]
            if civ_len:
                constant_iv = bytes(moov[o + 31:o + 31 + civ_len])
        use_subsample = bool(flags & 0x01)
        if flags & 0x02:
            entry_size = 8
    if iv_len not in (0, 8, 16):
        iv_len = 8
    return iv_len, constant_iv, use_subsample, entry_size


def _track_saiz_da(moov, t_off, iv_len):
    o, _s = _find_box(moov, "saiz", t_off)
    if o >= 0 and o + 17 <= len(moov):
        return moov[o + 12]
    return iv_len


def _parse_sample_infos(aux_data, na, iv_len, constant_iv, use_subsample,
                        entry_size, da):
    """按 CENC 规范解析 senc 每样本辅助信息 -> [(iv, subsamples_or_None)]。
    该站 muxer 的 tenc 把 default_IV_size 写成 0，但 saiz(da>0) 实际每样本
    存了 IV，此时按 da 取 IV 宽度。"""
    if iv_len == 0 and da and da > 0:
        iv_len = da if not use_subsample else 8
    infos = []
    p = 0
    n = len(aux_data)
    sub_bytes = (da - iv_len) if (use_subsample and da and da > iv_len) else 0
    for _ in range(na):
        if iv_len == 0:
            iv = constant_iv
        else:
            iv = bytes(aux_data[p:p + iv_len])
            p += iv_len
        subs = None
        if sub_bytes and sub_bytes % entry_size == 0:
            cnt = sub_bytes // entry_size
            subs = []
            for _e in range(cnt):
                if p + entry_size > n:
                    break
                if entry_size == 6:
                    clear = int.from_bytes(aux_data[p:p + 2], "big")
                    enc = int.from_bytes(aux_data[p + 2:p + 6], "big")
                else:
                    clear = int.from_bytes(aux_data[p:p + 4], "big")
                    enc = int.from_bytes(aux_data[p + 4:p + 8], "big")
                subs.append((clear, enc))
                p += entry_size
        infos.append((iv, subs))
    return infos


def build_decrypt_map(data, total_size=None):
    """遍历所有 trak，生成 {sample_file_off: (size, iv, subsamples)}。
    data 只需包含完整 moov（流式代理可只传文件头）；total_size 为上游
    文件总长度（不传则取 len(data)）。整片解密时传完整文件即可。"""
    data = bytearray(data)
    if total_size is None:
        total_size = len(data)
    ftyp_end = int.from_bytes(data[0:4], "big")
    if ftyp_end + 8 >= len(data):
        raise ValueError("invalid MP4: ftyp too large")
    moov_size = int.from_bytes(data[ftyp_end:ftyp_end + 4], "big")
    if ftyp_end + 8 + moov_size > len(data):
        raise ValueError("invalid MP4: moov out of range")
    moov = data[ftyp_end + 8:ftyp_end + moov_size]
    moov_start = ftyp_end + 8

    dmap = {}
    stats = []
    for t_off, t_sz in _iter_trak_offsets(moov):
        handler = _trak_handler(moov, t_off)
        result = _parse_track(moov, t_off)
        if result is None:
            continue
        sizes, offsets, cns, aux_off, aux_sz, ns = result
        if ns == 0:
            continue
        # saio 偏移：优先按绝对文件偏移；越界时按 moov 内相对偏移兜底
        if aux_off + aux_sz <= len(data):
            aux_off_abs = aux_off
        elif moov_start + aux_off + aux_sz <= len(data):
            aux_off_abs = moov_start + aux_off
        else:
            continue
        if aux_off_abs + aux_sz > len(data):
            continue
        aux = bytes(data[aux_off_abs:aux_off_abs + aux_sz])

        iv_len, constant_iv, use_subsample, entry_size = _track_enc_config(moov, t_off, t_sz)
        da = _track_saiz_da(moov, t_off, iv_len)
        infos = _parse_sample_infos(aux, ns, iv_len, constant_iv,
                                    use_subsample, entry_size, da)
        si = 0
        for ci, off in enumerate(offsets):
            for _ in range(cns[ci]):
                if si >= ns:
                    break
                sz = sizes[si]
                if off + sz > total_size:
                    break
                iv, subs = infos[si] if si < len(infos) else (b"", None)
                dmap[off] = (sz, iv, subs)
                off += sz
                si += 1
        stats.append((handler, ns, iv_len, use_subsample))
    return dmap, stats


def _cenc_decrypt_with_map(data, dmap, content_key):
    """按 build_decrypt_map 的结果原地解密 data。"""
    for off in sorted(dmap.keys()):
        sz, iv, subs = dmap[off]
        base_ctr = _iv_to_ctr(iv, len(iv))
        for r0, r1 in _enc_regions(subs, sz):
            _ctr_decrypt_region(data, off + r0, r1 - r0, content_key, base_ctr, r0)


def _replace_sinf(data):
    """sinf -> free + 零填充（播放器不再尝试解密封装）。"""
    i = 0
    while i < len(data) - 4:
        if data[i:i + 4] == b"sinf":
            if i >= 4:
                sz = int.from_bytes(data[i - 4:i], "big")
                if 0 < sz < 50000:
                    data[i:i + 4] = b"free"
                    end = min(i - 4 + sz, len(data))
                    for j in range(i + 4, end):
                        data[j] = 0
                    i = end
                    continue
        i += 1


def _frma_of_entry(moov, box_start, box_end):
    """样本条目盒（enca/encv）内 sinf->frma 声明的原始格式 4CC；无则 None。"""
    seg = bytes(moov[box_start:box_end])
    si = seg.find(b"sinf")
    if si < 0:
        return None
    fi = seg.find(b"frma", si)
    if fi < 0 or fi + 8 > len(seg):
        return None
    return seg[fi + 4:fi + 8]


def _patch_moov_boxes(moov):
    """moov(bytearray) 原地改写：
    1) enca/encv 样本条目四俗称 -> 该条目 sinf/frma 声明的原始格式
       （mp4a / Opus / ec-3 / ac-3 / fLaC / avc1 / hvc1 / av01 ...）；
    2) sinf 盒 -> free + 零填充。
    frma 缺失时按盒内 config 盒回退：avcC->avc1 / hvcC->hvc1 / av1C->av01 /
    enca(含 esds)->mp4a；仍无法判定则保持 enca/encv 原样。
    注意：盒位置并非 4 对齐（样本条目大小任意），必须逐字节扫描，
    并以「盒大小合理 + 盒内含 frma/config 证据」排除密文里的随机命中。
    """
    n = len(moov)
    i = 0
    while i < n - 8:
        if moov[i:i + 4] in (b"enca", b"encv") and i >= 4:
            box_size = int.from_bytes(moov[i - 4:i], "big")
            if 8 <= box_size <= 10 * 1024 * 1024 and i - 4 + box_size <= n:
                box_start, box_end = i - 4, i - 4 + box_size
                seg = bytes(moov[box_start:box_end])
                fmt = _frma_of_entry(moov, box_start, box_end)
                if fmt is None:
                    if b"avcC" in seg:
                        fmt = b"avc1"
                    elif b"hvcC" in seg:
                        fmt = b"hvc1"
                    elif b"av1C" in seg:
                        fmt = b"av01"
                    elif moov[i:i + 4] == b"enca" and b"esds" in seg:
                        fmt = b"mp4a"
                if fmt and len(fmt) == 4 and fmt not in (b"enca", b"encv"):
                    moov[i:i + 4] = fmt
        i += 1
    _replace_sinf(moov)


def _detect_video_codec(buf):
    """仅按盒内 codec config 推断视频 fourcc（avcC/hvcC/av1C）。"""
    if b"avcC" in buf:
        return b"avc1"
    if b"hvcC" in buf:
        return b"hvc1"
    if b"av1C" in buf:
        return b"av01"
    return b"hvc1"


def decrypt_mp4_cenc(data, content_key):
    """整片 CENC 解密 + fourcc/sinf 改写，返回 bytes。"""
    data = bytearray(data)
    ftyp_end = int.from_bytes(data[0:4], "big")
    if ftyp_end + 8 >= len(data):
        raise ValueError("invalid MP4: ftyp too large")
    moov_size = int.from_bytes(data[ftyp_end:ftyp_end + 4], "big")
    if ftyp_end + 8 + moov_size > len(data):
        raise ValueError("invalid MP4: moov out of range")
    moov_start = ftyp_end + 8
    moov_end = ftyp_end + moov_size
    moov = data[moov_start:moov_end]

    dmap, stats = build_decrypt_map(data)
    _cenc_decrypt_with_map(data, dmap, content_key)

    # fourcc / sinf 改写只作用于 moov，避免误伤 mdat 密文
    _patch_moov_boxes(moov)
    data[moov_start:moov_end] = moov
    return bytes(data)


def stream_cenc_decrypt_chunk(chunk, chunk_start, decrypt_map, content_key):
    """流式分片解密：只处理与本分片重叠的样本区段。
    decrypt_map: {sample_off: (size, iv, subsamples)}。"""
    chunk = bytearray(chunk)
    chunk_end = chunk_start + len(chunk)

    for sample_off in list(decrypt_map.keys()):
        entry = decrypt_map[sample_off]
        sample_sz = entry[0]
        iv = entry[1]
        subsamples = entry[2] if len(entry) > 2 else None
        sample_end = sample_off + sample_sz

        if sample_off >= chunk_end or sample_end <= chunk_start:
            continue

        base_ctr = _iv_to_ctr(iv, len(iv))
        for r0, r1 in _enc_regions(subsamples, sample_sz):
            reg_start = sample_off + r0
            reg_end = sample_off + r1
            overlap_start = max(reg_start, chunk_start)
            overlap_end = min(reg_end, chunk_end)
            if overlap_start >= overlap_end:
                continue
            offset_in_sample = overlap_start - sample_off
            _ctr_decrypt_region(chunk, overlap_start - chunk_start,
                                overlap_end - overlap_start, content_key,
                                base_ctr, offset_in_sample)
    return bytes(chunk)


# ===========================================================================
# 小说/漫画内容 URL 与正文清洗（content.rs / content_util.rs / manga.rs）
# ===========================================================================
CONTENT_FULL_URL = "https://reading.snssdk.com/reading/reader/full/v/"
CONTENT_BATCH_URL = "https://api5-normal-sinfonlineb.fqnovel.com/reading/reader/batch_full/v"

_CONTENT_STRIP_RES = [
    _re.compile(r'<p class="pictureDesc" group-id="\d+" idx="\d+">'),
    _re.compile(r"</body>|</html>|</div>"),
    _re.compile(r'<p class="picture" group-id="\d+">'),
    _re.compile(r'<div data-fanqie-type="image" source="user">'),
    _re.compile(r"(?s)<head>.*</h1>"),
    _re.compile(r"(?s)<!DOCTYPE.*<html>"),
    _re.compile(r"(?s)<\?xml.*\?>"),
    _re.compile(r'<p idx="\d+">'),
    _re.compile(r"(?s)<header>.*</header>"),
    _re.compile(r"<article>|</article>"),
    _re.compile(r"<footer>|</footer>"),
    _re.compile(r"(?s)<tt_keyword.*keyword_ad>"),
    _re.compile(r"<p>"),
]


def build_content_url(item_id, api_type="full"):
    esc = go_query_escape(item_id)
    if api_type == "full":
        return ("%s?aid=1967&app_name=novelapp&channel=0&device_platform=android"
                "&device_id={device_id}&device_type=Honor10&item_id=%s"
                "&os_version=0&version_code=66.9" % (CONTENT_FULL_URL, esc))
    return ("%s?aid=1967&app_name=novelapp&channel=0&device_platform=android"
            "&device_id={device_id}&device_type=Honor10&os_version=0"
            "&version_code=66.9&book_id=0&item_ids=%s&novel_text_type=1"
            "&req_type=1" % (CONTENT_BATCH_URL, esc))


def process_full_content(content):
    """br/p -> 换行、去标签、去广告壳、合并空行（content_util.rs）。
    出版书（经典/知识）正文是 XHTML（<p class="body">、<h1 class="chapterTitle">、
    插图 <img>），这里要把首尾空行/行首缩进一起清掉，否则阅读器里一片空白。"""
    has_img = "<img" in content
    c = _re.sub(r"(?is)<!--.*?-->", "", content)
    c = _re.sub(r"(?is)<(head|script|style)\b.*?</\1>", "", c)
    c = _re.sub(r"(?i)<\s*br\s*/?>", "\n", c)
    c = _re.sub(r"(?i)<\s*p[^>]*>", "\n", c)
    c = _re.sub(r"(?i)</\s*p\s*>", "\n", c)
    c = _re.sub(r"(?i)<\s*h[1-6][^>]*>", "\n", c)
    c = _re.sub(r"(?i)</\s*h[1-6]\s*>", "\n", c)
    c = _re.sub(r"(?i)<\s*div[^>]*>", "\n", c)
    c = _re.sub(r"<[^>]*>", "", c)
    for rx in _CONTENT_STRIP_RES:
        c = rx.sub("", c)
    c = _html_mod.unescape(c)
    c = c.replace("&amp;x", "&x")
    c = c.replace("\u3000", " ").replace("\xa0", " ")
    c = _re.sub(r"[ \t]+", " ", c)
    c = _re.sub(r"(?m)^\s+", "", c)
    lines = [ln.strip() for ln in c.split("\n")]
    c = "\n".join([ln for ln in lines if ln])
    if has_img and len(c) <= 60:
        note = "（本章正文是图片，阅读器内暂不显示）"
        c = (c + "\n" + note) if c else note
    return c


def manga_origin_image_url(uri):
    if not uri:
        return ""
    if uri.startswith("http://") or uri.startswith("https://"):
        return uri
    return "https://p3-novel.byteimg.com/origin/%s" % uri.lstrip("/")


def _html_unescape(s):
    """Go html.UnescapeString 的常用子集（命名 + 十进制 + 十六进制实体）。"""
    if "&" not in s:
        return s
    return _html_mod.unescape(s)


def extract_manga_material_urls(content):
    """新版漫画内容：materials(type=img) + skeleton.data[].elementInfo 定序。"""
    raw = _html_unescape(content)
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return []
    try:
        payload = _json.loads(raw[start:end + 1])
    except Exception:
        return []
    materials = payload.get("materials") if isinstance(payload, dict) else None
    if not isinstance(materials, dict) or not materials:
        return []
    seen = set()
    urls = []

    def add(key):
        if not isinstance(key, str):
            return
        m = materials.get(key)
        if not isinstance(m, dict) or m.get("type") != "img":
            return
        data = m.get("data") if isinstance(m.get("data"), dict) else {}
        uri = data.get("web_uri") or data.get("encrypt_web_uri") or ""
        u = manga_origin_image_url(uri if isinstance(uri, str) else "")
        if not u or u in seen:
            return
        seen.add(u)
        urls.append(u)

    skeleton = payload.get("skeleton")
    items = skeleton.get("data") if isinstance(skeleton, dict) else None
    if isinstance(items, list):
        for it in items:
            if isinstance(it, dict):
                add(it.get("elementInfo"))
    if urls:
        return urls
    for key in sorted(materials.keys()):
        add(key)
    return urls


def parse_manga_pic_infos(content):
    """旧版漫画内容：{encrypt_key: hex32, picInfos: [{picUrl}]}。"""
    start = content.find("{")
    end = content.rfind("}")
    if start < 0 or end <= start:
        return "", []
    try:
        payload = _json.loads(content[start:end + 1])
    except Exception:
        return "", []
    if not isinstance(payload, dict):
        return "", []
    key = payload.get("encrypt_key")
    key = key if isinstance(key, str) else ""
    pics = payload.get("picInfos")
    out = []
    if isinstance(pics, list):
        for p in pics:
            if isinstance(p, dict) and isinstance(p.get("picUrl"), str) and p["picUrl"]:
                out.append(p["picUrl"])
    return key, out


def detect_image_format(data, url):
    path = _urlparse.urlsplit(url).path
    ext = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    if ext in ("jpg", "jpeg"):
        return "jpg"
    if ext in ("png", "gif", "webp"):
        return ext
    if len(data) >= 3 and data[0] == 0xff and data[1] == 0xd8 and data[2] == 0xff:
        return "jpg"
    if len(data) >= 4 and data[0] == 0x89 and data[1:4] == b"PNG":
        return "png"
    if len(data) >= 4 and data[:4] == b"GIF8":
        return "gif"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "png"


class FqBox(object):
    """番茄系上游客户端（DeviceSigned 全链路）。"""

    def __init__(self, custom_device=None):
        self.store = DeviceStore()
        if custom_device:
            self.store.set_custom(custom_device)
        self.sign = SignManager()
        self.up = UpstreamClient(self.store, self.sign)
        # 正文专用设备池（见 _cdev_get 注释）：与主设备分开，轮换不影响首页/分类
        self._cdevs = []
        self._cdev_loaded = False
        self._cdev_lock = _threading_module.Lock()
        self._cdev_warm_ts = 0.0

    # ---- 通用 ----
    def api_json(self, method, url, body=None, headers=None, timeout=15):
        raw = self.up.do_with_device(method, url, body, headers, timeout)
        return _json.loads(raw.decode("utf-8", "replace"))

    def unsigned_get(self, url, user_agent=FALLBACK_USER_AGENT, timeout=15):
        try:
            data, _ = self.up.do_resp("GET", url, None,
                                      [("User-Agent", user_agent)], True, timeout)
            return _json.loads(data.decode("utf-8", "replace"))
        except Exception:
            return None

    def unsigned_get_bytes(self, url, user_agent=UA_WINDOWS_BROWSER, timeout=20):
        try:
            data, _ = self.up.do_resp("GET", url, None,
                                      [("User-Agent", user_agent)], True, timeout)
            return data
        except Exception:
            return None

    # ---- 搜索（endpoints/search.rs）----
    READING_SEARCH_URL = ("https://api5-normal-sinfonlineb.fqnovel.com"
                          "/reading/bookapi/search/tab/v?")
    READING_SEARCH_SUFFIX = ("&tab_name=store&pad_column_cover=0&is_first_enter_search=false"
                             "&iid={install_id}&device_id={device_id}&ac=wifi"
                             "&channel=xiaomi_1967_64&aid=1967&app_name=novelapp"
                             "&version_code=65132&version_name=6.5.1.32&device_platform=android"
                             "&os=android&ssmix=a&device_type=FRD-AL10&device_brand=honor"
                             "&language=zh&os_api=28&os_version=9&manifest_version_code=65132"
                             "&resolution=1080%2A1920&dpi=480&update_version_code=65132"
                             "&pv_player=65132&gender=2&need_personal_recommend=1"
                             "&player_so_load=1&is_android_pad_screen=0&host_abi=arm64-v8a"
                             "&dragon_device_type=phone&rom_version=FRD-AL10%2B8.0.0.556%28C00%29"
                             "&compliance_status=0")
    FANQIE_SEARCH_URL = ("https://api.fanqiesdk.com/api/novel/channel/homepage/search/search/v1/?")
    FANQIE_SEARCH_SUFFIX = ("&enterfrom_aid=&enter_from=inner_search&app_name=news_article"
                            "&version_name=7.0.8&app_version=7.0.8&channel=tt_huawei2019_yz"
                            "&version_code=708&device_platform=android&parent_enterfrom=novel_list"
                            "&novel_host=&aid=13&scm_version=1.0.0.4112&device_type=25053RT47C"
                            "&device_brand=Redmi&language=zh&os_api=35&os_version=15"
                            "&openudid={openudid}&update_version_code=70899&plugin=0"
                            "&tma_jssdk_version=1.10.0.0&rom_version=miui__os2.0.209.0.volcnxm")

    def search_reading(self, query, offset="0", count="0", tab_type="1", passback=None):
        """搜索。同一设备高频检索会被上游限流：表现为 200 空包（不是报错），
        此时换一台设备（重新注册）重试一次——否则整批分类会连片空白，
        正是「某些分类点进去什么都没有」的根因。"""
        esc = go_query_escape
        if passback is None:
            passback = offset
        u = ("%sbookshelf_search_plan=4&offset=%s&user_is_login=1&bookstore_tab=2"
             "&passback=%s&query=%s&count=%s&search_source=1&clicked_content=search_history"
             "&use_lynx=false&use_correct=true&tab_type=%s%s" % (
                 self.READING_SEARCH_URL, esc(offset), esc(passback), esc(query),
                 esc(count), esc(tab_type), self.READING_SEARCH_SUFFIX))
        last = None
        for attempt in range(2):
            try:
                return self.api_json("GET", u, None, dragon_read_headers())
            except ValueError as e:      # JSONDecodeError：200 空包/非 JSON
                last = e
            except HttpError as e:
                last = e
            if attempt == 0:
                try:
                    self.store.invalidate()
                except Exception:
                    pass
                _time.sleep(0.2)
        if last is not None:
            raise last
        return {}

    def search_fanqie(self, query, offset="0"):
        u = "%sq=%s&offset=%s%s" % (self.FANQIE_SEARCH_URL,
                                    go_query_escape(query), go_query_escape(offset),
                                    self.FANQIE_SEARCH_SUFFIX)
        raw = self.up.do_with_device("GET", u, None,
                                     [("User-Agent", "com.ss.android.article.news/13400")])
        return _json.loads(strip_control_chars(raw).decode("utf-8", "replace"))

    # ---- 视频/短剧（endpoints/video.rs）----
    def _playback_json(self, raw_url, body, headers, timeout=12):
        """播放签名请求：替换占位符 -> 追加 _rticket -> field16=iid 签名。
        返回解析后的 JSON；空包/非 JSON 一律当失败抛异常（由上层换通道）。"""
        dev = self.store.get()
        url = substitute_device(raw_url, dev)
        url += ("&" if "?" in url else "?") + "_rticket=%d" % now_millis()
        raw = self.up.do_playback("POST", url, body, headers, dev.install_id, timeout)
        if not raw:
            raise HttpError("empty playback response")
        return _json.loads(raw.decode("utf-8", "replace"))

    def fetch_dragon_batch_video_model(self, video_id, timeout=12):
        """aid=1967/novelapp 批量取流（c 域，官方 7.0.9.32 抓包主通道）。"""
        try:
            return self._playback_json(dragon_batch_player_url(),
                                       multi_video_model_body(video_id),
                                       dragon_batch_player_headers(), timeout)
        except Exception:
            return None

    def fetch_shortplay_video_model(self, video_id, timeout=12):
        try:
            return self._playback_json(SHORTPLAY_VIDEO_MODEL_URL,
                                       shortplay_video_model_body(video_id),
                                       dragon_read_json_headers(), timeout)
        except Exception:
            return None

    def fetch_phoenix_video_model(self, video_id, timeout=12):
        try:
            return self._playback_json(phoenix_player_url(),
                                       multi_video_model_body(video_id),
                                       phoenix_player_headers(), timeout)
        except Exception:
            return None

    def video_detail(self, series_id, video_id_type=1, source=5, video_platform=None):
        biz_param = {
            "device_level": 3,
            "need_all_video_definition": True,
            "need_mp4_align": False,
            "source": source,
            "use_os_player": False,
            "video_id_type": video_id_type,
        }
        if video_platform is not None:
            biz_param["video_platform"] = video_platform
        body = _json.dumps({"series_id": series_id, "biz_param": biz_param},
                           separators=(",", ":")).encode("utf-8")
        return self.api_json("POST", video_detail_url(), body, phoenix_player_headers())

    def pseries(self, pseries_id, offset="1", count="30", total="80", pseries_type="5"):
        body = _json.dumps({
            "biz_param": {
                "detail_page_version": 0,
                "device_level": 3,
                "disable_digg_stat": False,
                "need_all_video_definition": True,
                "need_mp4_align": False,
                "use_os_player": False,
                "use_server_dns": False,
                "video_platform": 1024,
                "pseries_type": pseries_type,
                "offset": offset,
                "count": count,
                "total": total,
                "from_category": "search",
                "category_name": "related",
                "mode": "range",
                "continue_play": 0,
            },
            "mixed_video_id_map": {"1004": [pseries_id]},
        }, separators=(",", ":")).encode("utf-8")
        return self.api_json("POST", phoenix_player_url(), body, phoenix_player_headers())

    def directory_reading(self, book_id):
        u = ("https://api5-normal-sinfonlineb.fqnovel.com/reading/bookapi/directory/all_items/v?"
             "book_type=0&item_data_list_md5=&catalog_data_md5=&book_id=%s"
             "&book_info_md5=&need_version=true&device_id={device_id}&ac=wifi"
             "&channel=xiaomi_1967_64&aid=1967&app_name=novelapp&version_code=65132"
             "&version_name=6.5.1.32&device_platform=android&os=android&ssmix=a"
             "&device_type=FRD-AL10&device_brand=honor&language=zh&os_api=28&os_version=9"
             "&manifest_version_code=65132&resolution=1080*1920&dpi=480"
             "&update_version_code=65132&pv_player=65132&=&need_personal_recommend=1"
             "&player_so_load=1&is_android_pad_screen=0&host_abi=arm64-v8a"
             "&dragon_device_type=phone&rom_version=FRD-AL10+8.0.0.556%%28C00%%29"
             "&compliance_status=0" % go_query_escape(book_id))
        return self.api_json("GET", u, None,
                             [("User-Agent", "Mozilla/5.0 (Linux; Android 13)")])

    # ---- 书城频道/推荐（endpoints/home.rs）----
    def bookmall_tab(self, tab_type="16", bottom_tab_type="7", client_req_type="3"):
        p = _reading724_params()
        p += [
            ("last_search_query_from_rec", "false"),
            ("ClickedContent", ""),
            ("client_template", "0"),
            ("last_tab_index", "0"),
            ("screen_width_px", "1281"),
            ("classic_tab_style", "v3"),
            ("tab_type", tab_type),
            ("first_use_category_select", "false"),
            ("last_session_video_tab_type", "0"),
            ("current_name", ""),
            ("disable_digg_stat", "false"),
            ("ecom_refresh_type", "0"),
            ("pad_column_cover", "0"),
            ("last_tab_type", "-1"),
            ("req_rank_category_id", "0"),
            ("video_tab_cold_start", "0"),
            ("offset", "0"),
            ("video_type_preferences_str", "[]"),
            ("auth_aweme", "false"),
            ("cold_start_is_double_gd", "false"),
            ("page_entry_time", "0"),
            ("cold_start_session", "1"),
            ("tab_index", "0"),
            ("lore_tab_style", "v5"),
            ("device_level", "3"),
            ("unlimited_short_series_change_type", "0"),
            ("book_id", "0"),
            ("ecom_impression_start_time", "0"),
            ("enable_search_box_collapse", "false"),
            ("landing_bottom_tab_type", "0"),
            ("bottom_tab_type", bottom_tab_type),
            ("top_tab_extra", ""),
            ("migration_top_tab_enable", "false"),
            ("auth_backward", "true"),
            ("pad_column_detail", "0"),
            ("after_genre_preference_popup", "0"),
            ("client_req_type", client_req_type),
            ("req_rank_algo", "101"),
            ("unlimited_short_series_next_offset", "0"),
            ("normal_session_cnt_in_day", "6"),
            ("cold_start_session_cnt_in_day", "2"),
            ("sys_mini_window", "1"),
            ("app_mini_window", "0"),
            ("har_status", "0"),
            ("cold_start_session_cnt_in_life", "2"),
            ("charging", "0"),
            ("normal_session_cnt_in_life", "6"),
            ("is_power_save_mode", "0"),
            ("app_dark_mode", "0"),
            ("screen_brightness", "36"),
            ("battery_pct", "10"),
            ("down_speed", "51430"),
            ("sys_dark_mode", "0"),
            ("font_scale", "100"),
            ("network_type", "4"),
            ("current_volume", "0"),
        ]
        url = build_upstream_url(HOST_FQNOVEL, "/reading/bookapi/bookmall/tab/v", p)
        return self.api_json("GET", url, None, dragon_read_headers())

    def series_feed(self, cell_id, tab_type="16", offset="0", timeout=None, **extra):
        p = _reading724_params()
        p += [
            ("cell_id", cell_id),
            ("last_search_query_from_rec", "false"),
            ("ClickedContent", ""),
            ("client_template", "2"),
            ("last_tab_index", "0"),
            ("screen_width_px", "1281"),
            ("classic_tab_style", "v3"),
            ("tab_type", tab_type),
            ("first_use_category_select", "false"),
            ("last_session_video_tab_type", "0"),
            ("current_name", ""),
            ("disable_digg_stat", "false"),
            ("ecom_refresh_type", "0"),
            ("pad_column_cover", "0"),
            ("last_tab_type", "0"),
            ("req_rank_category_id", "0"),
            ("video_tab_cold_start", "0"),
            ("offset", offset),
            ("video_type_preferences_str", "[]"),
            ("auth_aweme", "false"),
            ("cold_start_is_double_gd", "false"),
            ("page_entry_time", "0"),
            ("cold_start_session", "1"),
            ("tab_index", "0"),
            ("lore_tab_style", "v5"),
            ("device_level", "3"),
            ("unlimited_short_series_change_type", "0"),
            ("unlimited_selector_change_type", "2"),
            ("book_id", "0"),
            ("ecom_impression_start_time", "0"),
            ("enable_search_box_collapse", "false"),
            ("landing_bottom_tab_type", "0"),
            ("bottom_tab_type", "0"),
            ("top_tab_extra", ""),
            ("migration_top_tab_enable", "false"),
            ("auth_backward", "true"),
            ("pad_column_detail", "0"),
            ("after_genre_preference_popup", "0"),
            ("client_req_type", "2"),
            ("req_rank_algo", "101"),
            ("unlimited_short_series_next_offset", "0"),
            ("normal_session_cnt_in_day", "6"),
            ("cold_start_session_cnt_in_day", "2"),
            ("sys_mini_window", "1"),
            ("app_mini_window", "0"),
            ("har_status", "0"),
            ("cold_start_session_cnt_in_life", "2"),
            ("charging", "0"),
            ("normal_session_cnt_in_life", "6"),
            ("is_power_save_mode", "0"),
            ("app_dark_mode", "0"),
            ("screen_brightness", "36"),
            ("battery_pct", "10"),
            ("down_speed", "51430"),
            ("sys_dark_mode", "0"),
            ("font_scale", "100"),
            ("network_type", "4"),
            ("current_volume", "0"),
        ]
        for k, v in extra.items():
            if v is None:
                continue
            p = [(pk, pv) for pk, pv in p if pk != k]
            p.append((k, str(v)))
        url = build_upstream_url(HOST_FQNOVEL, "/reading/bookapi/bookmall/cell/change/v", p)
        if timeout is None:
            return self.api_json("GET", url, None, dragon_read_headers())
        return self.api_json("GET", url, None, dragon_read_headers(), timeout=timeout)

    # ---- 选流：短剧一集的全部清晰度 ----
    # ---------------- v5 播放签名取流（2026-11 上游唯一可用通道） ----------------
    def _v5_variants(self, video_id, deadline=None):
        """匿名设备注册 + Medusa/Helios/Khronos 签名取流 -> variants 行列表。

        线路 = 上游真实存在的清晰度档位（App 详情页同名同序），规则与
        hongguo-web app-source 一致：
          * ByteVC2 / 未知编码任何壳都解不了，不能算「线路」，直接剔除；
          * 档位名取 quality_desc > definition > height > vheight；
          * 同名档位只留像素/体积最大的那条；
          * 按像素（短边）降序 —— 上游有 2160（4K）就必须排在 1080P 前面。"""
        try:
            model, _ident = _v5_fetch_video_model(video_id)
        except Exception:
            return []
        best = {}
        for r in _v5_rows_of(model) or []:
            name = (r.get("name") or "").strip()
            url = r.get("url") or ""
            if not name or not url:
                continue
            if int(r.get("codec_rank") or 0) >= 2:
                continue
            key_hex = ""
            sa = r.get("spade_a") or ""
            if sa:
                try:
                    key_hex = derive_spade_content_key(sa).hex()
                except Exception:
                    key_hex = ""
            h = int(r.get("height") or 0) or int(r.get("short") or 0)
            row = {"name": name, "url": url, "key_hex": key_hex,
                   "width": int(r.get("width") or 0), "height": h,
                   "pixels": int(r.get("pixels") or 0) or h,
                   "codec": r.get("codec") or ""}
            score = (row["pixels"], int(r.get("size") or 0))
            prev = best.get(name)
            if prev is None or score > prev[0]:
                best[name] = (score, row)
        rows = [v[1] for v in best.values()]
        rows.sort(key=lambda v: (v.get("pixels") or 0, v.get("height") or 0),
                  reverse=True)
        return rows

    def resolve_video(self, video_id, stream=False, prefer_h265=True, timeout=10,
                      deadline=None):
        """取流入口：先按当前身份取一次，全空（200 空包/限流/身份被判重）
        就换一台设备再来一次 —— 上游空包时最有效的恢复手段是换身份，
        只重试同一身份等于原地打转，用户侧表现就是「所有线路都点不动」。"""
        url, key, vs = self._resolve_video_once(video_id, stream, prefer_h265,
                                               timeout, deadline)
        if (not vs) and not url:
            try:
                self.store.invalidate()
            except Exception:
                pass
            _time.sleep(0.4)
            try:
                u2, k2, v2 = self._resolve_video_once(video_id, stream, prefer_h265,
                                                      timeout, deadline)
            except Exception:
                u2, k2, v2 = None, None, []
            if v2 or u2:
                return u2, k2, v2
        return url, key, vs

    def _resolve_video_once(self, video_id, stream=False, prefer_h265=True, timeout=10,
                            deadline=None):
        """-> (url, key_hex, variants)。三条取流通道依次补齐：
          1) aid=1967 批量 multi_video_model（c 域，官方 7.0.9.32 主通道）
          2) 短剧专用 video_model（a 域，720P 及以下）
          3) phoenix multi_video_model（aid=8662，顶档 1080P 多在它的
             fallback_api 列表里）
        三条都走「播放签名」（x-argus field16=iid）；任何一条失败只跳过，
        不影响其余通道已拿到的档位。stream=True 时才补 2)/3)，详情页与
        播放页共用同一份 variants，保证线路列表和实际选流一致。
        deadline（绝对时间戳）用于详情页：超预算就不再发新请求，避免
        上游卡住把详情页拖到壳的超时。"""
        # 1) v5 播放签名（2026-11 上游唯一有效通道）：一次拿到全部档位
        vs = self._v5_variants(video_id)
        if vs:
            top = vs[0]
            return top.get("url"), top.get("key_hex") or "", vs

        bodies = []
        for fn in ((self.fetch_dragon_batch_video_model,
                    self.fetch_shortplay_video_model) if not stream
                   else (self.fetch_dragon_batch_video_model,
                         self.fetch_shortplay_video_model,
                         self.fetch_phoenix_video_model)):
            t = timeout
            if deadline is not None:
                left = deadline - _time.time()
                if left <= 0.5:
                    break
                t = max(2.0, min(t, left))
            try:
                body = fn(video_id, timeout=t)
            except Exception:
                body = None
            if body:
                bodies.append(body)
        if not bodies:
            return None, None, []

        scored = []
        best = ("notfound", None)
        fb_cache = {}

        def _fb(url):
            u = prefer_h265_fallback_url(url) if prefer_h265 else url
            if u not in fb_cache:
                fb_cache[u] = self.unsigned_get(u)
            return fb_cache[u]

        for body in bodies:
            resp = body if isinstance(body, dict) else None
            if resp is None:
                try:
                    resp = _json.loads(bytes(body).decode("utf-8", "replace"))
                except Exception:
                    continue
            data = _as_map(resp.get("data")) or {}
            for model in video_models(data):
                # 选流（resolve_video_source 语义）
                st, r = extract_shortplay_video_model_source(model)
                if best[0] == "notfound" and st != "notfound":
                    best = (st, r)
                if best[0] != "found" and video_model_encrypted(model):
                    fu = fallback_api_url(model)
                    if fu:
                        fb = _fb(fu)
                        if fb:
                            vi = _as_map(fb.get("video_info"))
                            dd = _as_map(vi.get("data")) if vi else None
                            if dd:
                                ks2 = dd.get("key_seed")
                                ks2b = audio_b64_decode(ks2) if isinstance(ks2, str) and ks2 else None
                                st2, r2 = extract_fallback_video_source(dd, ks2b)
                                if best[0] == "notfound" and st2 != "notfound":
                                    best = (st2, r2)
                # 清晰度列表（extract_stream_variants 语义：不做 encrypted 前置门）
                ks = model.get("key_seed")
                ks_b = audio_b64_decode(ks) if isinstance(ks, str) and ks else None
                scored.extend(variant_rows_scored(_as_map(model.get("video_list")), ks_b))
                fu = fallback_api_url(model)
                if fu:
                    fb = _fb(fu)
                    if fb:
                        vi = _as_map(fb.get("video_info"))
                        dd = _as_map(vi.get("data")) if vi else None
                        if dd:
                            ks2 = dd.get("key_seed")
                            ks2b = audio_b64_decode(ks2) if isinstance(ks2, str) and ks2 else None
                            scored.extend(variant_rows_scored(_as_map(dd.get("video_list")), ks2b))

        if best[0] == "notfound":
            for body in bodies:
                st2, r2 = extract_video_url(body)
                if st2 != "notfound":
                    best = (st2, r2)
                    break
        variants = merge_variant_rows(scored)
        st, r = best
        if r is None and variants:
            r = (variants[0].get("url"),
                 bytes.fromhex(variants[0].get("key_hex") or ("00" * 16)))
        if r is None:
            return None, None, variants
        return r[0], r[1].hex(), variants

    # ---- 带设备的 JSON 请求（解密正文需要 secret_key）----
    def api_json_with_device(self, method, url, body=None, headers=None, timeout=15):
        last = None
        for _attempt in range(self.up.max_retries):
            dev = self.store.get()
            target = substitute_device(url, dev)
            try:
                raw = self.up.do_resp(method, target, body, headers, False, timeout)[0]
                return _json.loads(raw.decode("utf-8", "replace")), dev
            except DeviceFailed as e:
                last = e
                self.store.invalidate()
                _time.sleep(0.1)
                continue
        raise last if last else RuntimeError("device request failed")

    def api_json_signed(self, method, url, body=None, headers=None, timeout=15):
        raw = self.up.do_request(method, url, body, headers, timeout)
        return _json.loads(raw.decode("utf-8", "replace"))

    # ---- 小说/漫画正文（endpoints/content.rs）----
    # 上游对「同一台设备的正文请求」有隐性配额：读几十章后就开始回 HTTP 200
    # 空包（content-length: 0，不是报错也不是 IP 封禁），而且这台设备会一直空
    # 下去。旧实现遇到空包只拿同一台设备再试一次，于是「看几章之后所有书都
    # 打不开」，正好是用户反馈的「小说全都看不了」。现在正文单独走一个设备池：
    # 空包 / 解不开密钥 = 这台设备已被限，立刻换一台（新注册的设备实测 0.1s
    # 就能正常返回正文），并把成功正文按 item_id 落盘缓存，减少重复请求。
    _CDEV_POOL_MAX = 3

    def _content_base_dir(self):
        try:
            return _os.path.dirname(_os.path.abspath(_device_cache_path()))
        except Exception:
            return ""

    def _cdev_path(self):
        return _os.path.join(self._content_base_dir() or ".", "fqbox_cdevs.json")

    def _cdev_load(self):
        try:
            with open(self._cdev_path(), "r", encoding="utf-8") as f:
                arr = _json.load(f)
            out = []
            for d in (arr if isinstance(arr, list) else []):
                try:
                    dev = Device.from_dict(d)
                    if _device_usable(dev):
                        out.append(dev)
                except Exception:
                    pass
            return out[:self._CDEV_POOL_MAX]
        except Exception:
            return []

    def _cdev_save(self):
        try:
            arr = [d.to_dict() for d in self._cdevs[:self._CDEV_POOL_MAX]
                   if _device_usable(d)]
            with open(self._cdev_path(), "w", encoding="utf-8") as f:
                _json.dump(arr, f)
        except Exception:
            pass

    def _cdev_get(self):
        """取一台可用的正文设备：池里优先，池空就注册一台新的。"""
        with self._cdev_lock:
            if not self._cdev_loaded:
                self._cdevs = self._cdev_load()
                self._cdev_loaded = True
            if self._cdevs:
                return self._cdevs[0]
        return self._cdev_new()

    def _cdev_new(self):
        dev = None
        try:
            dev = self.store.new_device()
        except Exception:
            dev = None
        if dev is not None and _device_usable(dev):
            with self._cdev_lock:
                ids = [d.device_id for d in self._cdevs]
                if dev.device_id not in ids:
                    self._cdevs.insert(0, dev)
                    del self._cdevs[self._CDEV_POOL_MAX:]
                    self._cdev_save()
            return dev
        if dev is not None:
            return dev
        return self.store.get()      # 注册链路彻底不通时退回主设备

    def _cdev_drop(self, dev):
        """这台设备已被限：从池里踢掉，返回下一台。"""
        did = getattr(dev, "device_id", None)
        with self._cdev_lock:
            self._cdevs = [d for d in self._cdevs if d.device_id != did]
            self._cdev_save()
        return self._cdev_get()

    def _cdev_warm(self):
        """后台预注册一台备用设备，下次被限时能立刻切换（注册约 2~4s）。"""
        try:
            with self._cdev_lock:
                if len(self._cdevs) >= self._CDEV_POOL_MAX:
                    return
                now = _time.time()
                if now - self._cdev_warm_ts < 90:
                    return
                self._cdev_warm_ts = now
        except Exception:
            return
        try:
            t = _threading_module.Thread(target=self._cdev_new)
            t.daemon = True
            t.start()
        except Exception:
            pass

    # -- 正文缓存（章节正文是静态的，重复读同一章没必要再打上游）--
    def _text_dir(self):
        base = self._content_base_dir() or "."
        d = _os.path.join(base, "fqbox_text")
        try:
            _os.makedirs(d, exist_ok=True)
        except Exception:
            pass
        return d

    def _text_key(self, item_id, api_type):
        return "%s_%s.json" % (_re.sub(r"[^0-9A-Za-z_.-]", "_", str(item_id)),
                               "b" if api_type != "full" else "f")

    # 预取下来的密文（还没解密）：批量取流只把密文落盘，真点开这一章才解，
    # 这样首章不用等 10 章的解密时间（纯 Python AES，电视盒子 CPU 慢）。
    def _raw_path(self, item_id, api_type):
        return _os.path.join(self._text_dir(),
                             self._text_key(item_id, api_type).replace(".json", ".raw"))

    def _raw_put(self, item_id, api_type, b64, key_hex, book_id):
        try:
            with open(self._raw_path(item_id, api_type), "w", encoding="utf-8") as f:
                _json.dump({"b": b64, "k": key_hex, "bid": book_id or "",
                            "t": int(_time.time())}, f)
        except Exception:
            pass

    def _raw_take(self, item_id, api_type):
        """取预取密文并解密，成功返回 (plain, book_id)。"""
        p = self._raw_path(item_id, api_type)
        try:
            st = _os.stat(p)
            if _time.time() - st.st_mtime > 7 * 86400:
                _os.remove(p)
                return None
            with open(p, "r", encoding="utf-8") as f:
                obj = _json.load(f)
        except Exception:
            return None
        try:
            plain = decrypt_upstream(obj.get("b") or "", obj.get("k") or "")
        except Exception:
            plain = None
        try:
            _os.remove(p)
        except Exception:
            pass
        if not plain:
            return None
        bid = obj.get("bid") or ""
        self._text_put(item_id, api_type, plain, bid)
        return plain, bid

    def _text_get(self, item_id, api_type):
        p = _os.path.join(self._text_dir(), self._text_key(item_id, api_type))
        try:
            st = _os.stat(p)
            if _time.time() - st.st_mtime > 7 * 86400:
                return None
            with open(p, "r", encoding="utf-8") as f:
                obj = _json.load(f)
            text = obj.get("text") or ""
            if text:
                return text.encode("utf-8"), obj.get("bid") or ""
        except Exception:
            pass
        return None

    def _text_put(self, item_id, api_type, plain, book_id):
        p = _os.path.join(self._text_dir(), self._text_key(item_id, api_type))
        try:
            with open(p, "w", encoding="utf-8") as f:
                _json.dump({"bid": book_id or "",
                            "t": int(_time.time()),
                            "text": plain.decode("utf-8", "replace")}, f)
        except Exception:
            pass
        # 长篇动辄上万章，全放盘上会很占空间：偶尔把旧缓存裁到 1200 个
        try:
            if _time.time() - getattr(self, "_text_prune_ts", 0) > 1800:
                self._text_prune_ts = _time.time()
                d = self._text_dir()
                files = []
                for fn in _os.listdir(d):
                    if not fn.endswith(".json"):
                        continue
                    fp = _os.path.join(d, fn)
                    try:
                        files.append((_os.path.getmtime(fp), fp))
                    except Exception:
                        pass
                if len(files) > 1600:
                    files.sort()
                    for _mt, fp in files[:len(files) - 1200]:
                        try:
                            _os.remove(fp)
                        except Exception:
                            pass
        except Exception:
            pass

    def content_raw(self, item_id, api_type="full"):
        """-> (响应 JSON, 设备)。正文在 data.content（批量时 data[id].content）。"""
        u = build_content_url(item_id, api_type)
        return self.api_json_with_device("GET", u, None, dragon_read_headers())

    # ---- 批量正文：一次请求多章 ----
    _BATCH_MAX = 10

    def _batch_url(self, ids, dev):
        enc = ",".join(go_query_escape(str(i)) for i in ids)
        return ("https://api5-normal-sinfonlineb.fqnovel.com/reading/reader/batch_full/v?"
                "aid=1967&app_name=novelapp&channel=0&device_platform=android"
                "&device_id=%s&device_type=Honor10&os_version=0&version_code=66.9"
                "&book_id=0&item_ids=%s&novel_text_type=1&req_type=1"
                % (getattr(dev, "device_id", ""), enc))

    def content_batch(self, ids, api_type="full"):
        """-> 成功取到的 item_id 集合（密文先落盘，点开该章再解密）。
        上游正文配额是「每设备 100 次请求」，一次带 10 章等于把可读章节数
        放大 10 倍；只存密文是为了不让首章等 10 章的解密时间。"""
        out = set()
        ids = [str(i) for i in (ids or []) if i]
        if not ids:
            return out
        ids = ids[:self._BATCH_MAX]
        dev = self._cdev_get()
        key_hex = getattr(dev, "secret_key", "") or ""
        for attempt in range(3):
            raw = b""
            try:
                raw = self.up.do_resp("GET", self._batch_url(ids, dev), None,
                                      dragon_read_headers(), False, 20)[0]
            except Exception:
                raw = b""
            resp = None
            if raw:
                try:
                    resp = _json.loads(raw.decode("utf-8", "replace"))
                except Exception:
                    resp = None
            if not resp or resp.get("code") not in (0, None):
                if attempt == 2:
                    break
                dev = self._cdev_drop(dev)      # 空包 = 这台设备配额用完
                key_hex = getattr(dev, "secret_key", "") or ""
                _time.sleep(0.15)
                continue
            data = _as_map(resp.get("data")) or {}
            for iid in ids:
                cell = _as_map(data.get(iid))
                if not cell:
                    continue
                content = cell.get("content")
                if not isinstance(content, str) or not content:
                    continue
                bid = ""
                nd = _as_map(cell.get("novel_data"))
                if nd and isinstance(nd.get("book_id"), str):
                    bid = nd["book_id"]
                self._raw_put(iid, api_type, content, key_hex, bid)
                out.add(iid)
            if out:
                self._cdev_warm()
                return out
            if attempt == 2:
                break
            dev = self._cdev_drop(dev)
            key_hex = getattr(dev, "secret_key", "") or ""
            _time.sleep(0.15)
        return out

    def _content_once(self, item_id, api_type, dev):
        """单次正文请求 -> (status, plain, book_id, msg)。
        status: ok / locked（付费锁章）/ empty（确实没正文）/ block（设备被限）
                / key（设备密钥对不上）/ error（其它）"""
        u = substitute_device(build_content_url(item_id, api_type), dev)
        try:
            raw = self.up.do_resp("GET", u, None, dragon_read_headers(), False, 15)[0]
        except Exception:
            return ("block", None, "", "net")
        if not raw:
            return ("block", None, "", "empty-body")     # 200 空包 = 设备被限
        try:
            resp = _json.loads(raw.decode("utf-8", "replace"))
        except Exception:
            return ("block", None, "", "bad-json")
        data = _as_map(resp.get("data")) or {}
        book_id = ""
        nd = _as_map(data.get("novel_data"))
        if nd and isinstance(nd.get("book_id"), str):
            book_id = nd["book_id"]
        code = resp.get("code")
        if code not in (0, None):
            msg = str(resp.get("message") or "")
            try:
                if int(code) == 101045 or "LOCK" in msg.upper():
                    return ("locked", None, book_id, msg)
            except Exception:
                pass
            return ("error", None, book_id, msg)
        content = data.get("content")
        if not isinstance(content, str) or not content:
            cell = _as_map(data.get(str(item_id)))
            if cell:
                c2 = cell.get("content")
                if isinstance(c2, str) and c2:
                    content = c2
                elif cell.get("code_i32") and int(cell.get("code_i32")) == 101045:
                    return ("locked", None, book_id, "LOCK")
            if not isinstance(content, str) or not content:
                return ("empty", None, book_id, "no-content")
        try:
            plain = decrypt_upstream(content, getattr(dev, "secret_key", "") or "")
        except Exception:
            return ("key", None, book_id, "decrypt")
        if not plain:
            return ("key", None, book_id, "decrypt")
        return ("ok", plain, book_id, "")

    def content_ex(self, item_id, api_type="full", extra_ids=None):
        """-> (明文正文 bytes, book_id, reason)。失败会自动换设备重试。
        extra_ids：同书的后续章节，走批量接口一次取回（上游配额按请求数算，
        单设备 100 次；10 章/次 能把「一台设备能读多少章」放大 10 倍）。"""
        cached = self._text_get(item_id, api_type)
        if cached:
            return cached[0], cached[1], "ok"
        # 之前批量预取过这一章：只解密这一章即可（比再打一次上游快得多）
        pre = self._raw_take(item_id, api_type)
        if pre:
            return pre[0], pre[1], "ok"
        if extra_ids:
            ids = [str(item_id)]
            for x in extra_ids:
                if x and str(x) not in ids:
                    ids.append(str(x))
                if len(ids) >= self._BATCH_MAX:
                    break
            got = self.content_batch(ids, api_type)
            if str(item_id) in got:
                pre = self._raw_take(item_id, api_type)
                if pre:
                    return pre[0], pre[1], "ok"
        dev = self._cdev_get()
        reason = "block"
        for attempt in range(3):
            status, plain, book_id, _msg = self._content_once(item_id, api_type, dev)
            if status == "ok":
                self._text_put(item_id, api_type, plain, book_id)
                self._cdev_warm()
                return plain, book_id, "ok"
            if status in ("locked", "empty"):
                return b"", book_id, status
            reason = status
            if attempt == 2:
                break
            dev = self._cdev_drop(dev)
            _time.sleep(0.15)
        return b"", "", reason

    def content_full(self, item_id, api_type="full"):
        """-> (明文正文 bytes, book_id)。"""
        plain, book_id, _reason = self.content_ex(item_id, api_type)
        return plain, book_id

    def book_detail_legacy(self, book_id):
        u = ("https://api5-normal-sinfonlineb.fqnovel.com/reading/bookapi/detail/v?"
             "book_id=%s&aid=1967&app_name=novelapp&channel=xiaomi_1967_64"
             "&version_code=65132&version_name=6.5.1.32&device_platform=android"
             "&os=android&device_id={device_id}&iid={install_id}&ssmix=a"
             "&device_type=FRD-AL10&device_brand=honor&language=zh&os_api=28"
             "&os_version=9&manifest_version_code=65132&resolution=1080*1920"
             "&dpi=480&update_version_code=65132&pv_player=65132&ac=wifi"
             "&host_abi=arm64-v8a&dragon_device_type=phone"
             "&rom_version=FRD-AL10%%2B8.0.0.556%%28C00%%29&compliance_status=0"
             % go_query_escape(book_id))
        return self.api_json("GET", u, None, dragon_read_headers())

    def novel_chapter(self, book_id, item_id):
        """-> 清洗后的章节正文文本。"""
        return self.novel_chapter_ex(book_id, item_id)[0]

    def novel_chapter_ex(self, book_id, item_id, extra_ids=None):
        """-> (清洗后正文, reason)。reason 供播放页给出可读的失败原因。"""
        plain, _bid, reason = self.content_ex(item_id, "full", extra_ids=extra_ids)
        if plain:
            text = plain.decode("utf-8", "replace")
            return process_full_content(text), "ok"
        return "", reason

    # ---- 漫画（endpoints/manga.rs）----
    def manga_chapter(self, item_id, api_type="full", extra_ids=None):
        """-> {"images": [...], "encrypt_key": hex|"", "pic_urls": [...], "content": str, "reason": str}"""
        out = {"images": [], "encrypt_key": "", "pic_urls": [], "content": "", "reason": "ok"}
        plain, _bid, reason = self.content_ex(item_id, api_type, extra_ids=extra_ids)
        if not plain:
            out["reason"] = reason
            return out
        text = plain.decode("utf-8", "replace")
        out["content"] = text
        key, pics = parse_manga_pic_infos(text)
        if key and pics:
            out["encrypt_key"] = key
            out["pic_urls"] = pics
            return out
        urls = extract_manga_material_urls(text)
        if urls:
            out["images"] = urls
            return out
        out["reason"] = "empty"
        return out

    def manga_image(self, url, key_hex):
        """下载并 AES-256-GCM 解密漫画图片 -> bytes。"""
        raw = self.unsigned_get_bytes(url, UA_WINDOWS_BROWSER)
        if raw is None or len(raw) <= 100:
            return None
        if key_hex:
            key = bytes.fromhex(key_hex)
            raw = aes256_gcm_decrypt(raw, key)
        return raw

    # ---- 听书（endpoints/audio.rs）----
    def audio_book_detail(self, book_id):
        p = _reading724_params()
        p.append(("version", "v3"))
        p.append(("book_id", book_id))
        url = build_upstream_url(HOST_FQNOVEL, "/reading/bookapi/audio/detail/", p)
        return self.api_json("GET", url, None, dragon_read_headers())

    def audio_chapter_info(self, book_id, chapter_id, tone_id="0"):
        p = _reading724_params()
        p.append(("book_id", book_id))
        p.append(("item_ids", chapter_id))
        p.append(("tone_id", tone_id))
        p.append(("req_type", "0"))
        p.append(("is_local_book", "false"))
        url = build_upstream_url(HOST_FQNOVEL, "/reading/reader/audio/playinfo/", p)
        return self.api_json("GET", url, None, dragon_read_headers())

    def audio_default_tone(self, book_id):
        """-> 默认 tone_id（data.tones 首个），取不到返回 "4"。"""
        try:
            d = self.audio_book_detail(book_id)
            data = _as_map(d.get("data")) or {}
            tones = data.get("tones")
            if isinstance(tones, str) and tones.strip():
                return tones.split(",")[0].strip() or "4"
            if isinstance(tones, list) and tones:
                return str(tones[0])
        except Exception:
            pass
        return "4"

    def audio_chapter_stream(self, book_id, chapter_id, tone_id=None):
        """-> (url, key_hex)。playinfo 的 main_url 已是明文直链。"""
        if not tone_id:
            tone_id = self.audio_default_tone(book_id)
        info = self.audio_chapter_info(book_id, chapter_id, tone_id)
        data = info.get("data")
        if not isinstance(data, list) or not data:
            return None, None
        row = _as_map(data[0]) or {}
        u = row.get("main_url") if isinstance(row.get("main_url"), str) else ""
        spade_a = row.get("encryption_key") if isinstance(row.get("encryption_key"), str) else ""
        if not spade_a:
            vm = _decode_video_model(row.get("video_model")) or {}
            vl = vm.get("video_list")
            entry = None
            if isinstance(vl, list) and vl:
                entry = _as_map(vl[0])
            elif isinstance(vl, dict) and vl:
                entry = _as_map(list(vl.values())[0])
            if entry:
                ei = _as_map(entry.get("encrypt_info")) or {}
                if not u:
                    u = entry.get("main_url") if isinstance(entry.get("main_url"), str) else ""
                if not spade_a:
                    spade_a = ei.get("spade_a") if isinstance(ei.get("spade_a"), str) else ""
        if not u or not spade_a:
            return None, None
        return u, derive_spade_content_key(spade_a).hex()

    def audio_play(self, book_id, item_ids, tone_id=0):
        p = [
            ("os", "android"), ("aid", "3040"), ("ssmix", "a"),
            ("manifest_version_code", "632"), ("dpi", "440"),
            ("device_brand", "Redmi"), ("language", "zh"), ("os_api", "35"),
            ("comment_tag_c", "5"), ("vip_state", "0"),
            ("host_abi", "arm64-v8a"), ("category_style", "1"),
            ("need_personal_recommend", "1"),
            ("rom_version", "miui_V816_OS3.0.1.0.VMRCNXM"),
        ]
        ids = [s.strip() for s in item_ids.split(",") if s.strip()]
        body = _json.dumps({
            "audio_type": 0, "bgm_used": 0, "book_id": book_id,
            "device_score": 0, "item_ids": ids, "multi_shift": False,
            "source": "default", "tone_id": int(tone_id),
            "user_select_start_para": 0, "user_select_start_para_off": 0,
        }, separators=(",", ":")).encode("utf-8")
        url = build_upstream_url("https://api5-sinfonlineb.novelfm.com",
                                 "/novelfm/playerapi/video_model/mget/v1", p)
        return self.api_json_signed("POST", url, body, dragon_read_json_headers())

    def audio_streams(self, book_id, item_ids, tone_id=0):
        """-> [(url, key_hex, display)]：audio_play 的 video_model 选流。"""
        v = self.audio_play(book_id, item_ids, tone_id)
        data = _as_map(v.get("data")) or {}
        rows = []
        for row in (data.get("video_model_datas") or []):
            if not isinstance(row, dict):
                continue
            model = _decode_video_model(row.get("video_model"))
            if model is None:
                continue
            ks = model.get("key_seed")
            ks_b = audio_b64_decode(ks) if isinstance(ks, str) and ks else None
            vl = _as_map(model.get("video_list")) or {}
            for info in vl.values():
                info = _as_map(info)
                if info is None:
                    continue
                r = decrypt_variant_entry(info, ks_b)
                if r is None:
                    continue
                rows.append({"url": r[0], "key_hex": r[1].hex(),
                             "encrypt": bool(_as_map(info.get("encrypt_info")))})
        seen = set()
        out = []
        for r in rows:
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            out.append(r)
        return out


def extract_video_url(raw):
    """整棵响应的兜底：video_info_list_map / 明文 video_model。"""
    try:
        resp = _json.loads(raw.decode("utf-8", "replace")) if isinstance(raw, (bytes, bytearray)) else raw
    except Exception:
        return "notfound", None
    data = _as_map(resp.get("data")) or {}
    st, r = extract_video_info_list_map_url(data)
    if st != "notfound":
        return st, r
    for model in video_models(data):
        st, r = extract_video_model_url(model)
        if st != "notfound":
            return st, r
    return "notfound", None


def extract_fallback_video_source(data_root, key_seed):
    """fallback_api 响应里的 video_info.data.video_list 选流。"""
    video_list = _as_map(data_root.get("video_list"))
    if video_list is None:
        return "notfound", None
    return select_video_source(list(video_list.values()),
                               lambda info: decrypt_variant_entry(info, key_seed))


# ===========================================================================
# 以下为 TVBox Spider 层（本地解密代理 + 五类内容路由）
# ===========================================================================

# ===========================================================================
# Part 2 — 本地解密代理（ThreadingHTTPServer）
#   /stream?url=&key=  CENC 流式解密（整片下载解密缓存 + Range 快通道）
#   /play?vid=         解析 vid 后内联服务（带 5 分钟解析缓存）
#   /img?url=&key=     AES-256-GCM 图片解密（漫画/漫剧）
#   /health            健康检查
# ===========================================================================
import threading as _threading
from http.server import BaseHTTPRequestHandler as _BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer as _ThreadingHTTPServer
import urllib.request as _urllib_request

_PROXY_CHUNK = 1024 * 1024          # 流式分块 1MB
_PROXY_HEAD_MIN = 1024 * 1024       # moov 探测起始 1MB
_PROXY_HEAD_MAX = 48 * 1024 * 1024  # moov 探测上限
_PROXY_MAP_TTL = 900                # decrypt_map 缓存 15 分钟
_PROXY_RESOLVE_TTL = 300            # vid 解析缓存 5 分钟
_PROXY_IMG_TTL = 3600               # 图片内存缓存 1 小时
_PROXY_IMG_MAX = 600                # 图片内存缓存条目上限
_PROXY_IMG_DISK_TTL = 24 * 3600     # 图片磁盘缓存 24 小时
_PROXY_IMG_PRELOAD = 4              # 图片预加载并发数
_PROXY_IMG_PRELOAD_MAX = 120        # 单话预加载张数上限
_CACHE_MAX_FILES = 40               # 视频磁盘缓存文件数上限
_CACHE_TTL = 6 * 3600               # 视频磁盘缓存 6 小时
_CACHE_IMG_MAX_FILES = 600          # 图片磁盘缓存文件数上限

# feed 分页：client_req_type 与步长（实测：短剧/漫剧只有 crt=1 才认 offset）
_FQ_FEED = {
    "short": {"crt": "1", "step": 6},
    "mdr":   {"crt": "1", "step": 12},
    "novel": {"crt": "2", "step": 20},
    "classic": {"crt": "2", "step": 20},
    "knowledge": {"crt": "2", "step": 20},
    "shortbook": {"crt": "2", "step": 20},
    "newbook": {"crt": "2", "step": 20},
    "manga": {"crt": "2", "step": 20},
    "audio": {"crt": "2", "step": 20},
}
_FEED_TTL = 120                      # feed 原始项缓存 2 分钟（首页/分类页1 共用）
_HOME_TTL = 180                      # 首页缓存 3 分钟
_VAR_TTL = 300                       # 清晰度列表缓存 5 分钟
_SEARCH_PER_KIND = 15                # 搜索每类配额（防一类暴涨挤掉其他类）
_FEED_PAGE = 20                      # 对壳呈现的每页条数（兼容按 20/页 渲染的壳）
_FEED_BUF_MAX = 400                  # 视频类顺序缓冲上限（= 20 壳页），达到即停 walk
_FEED_STALE_MAX = 2                  # 连续几页零新增视为当前 selector 枯竭
_FEED_SEL_MIN_OFF = 120              # offset 走到该深度仍无新增才切 selector（兜底）
_FEED_SEL_MAX_SWITCH = 12            # 最多切换次数（防无效源刷屏）
_FEED_ENSURE_BUDGET = 15.0           # 深翻页同步补拉预算（秒）；deadline 下沉到
                                     # _feed_raw，单次请求超时随剩余预算收缩，
                                     # 最坏页等待 ≈ 预算+3s（旧行为 3 设备重试×15s）
_FEED_ENSURE_FIRST_BUDGET = 8.0      # 首屏预算（秒）：干净网络下足够凑满 20 条；
                                     # 慢/限流时按实际条数先出货（宁可短页不空白），
                                     # 余量由 walker 后台补满，下拉刷新即满页
_TABCELL_TTL = 6 * 3600              # tab cell_id 磁盘缓存 6 小时（跨进程复用）
# 短剧 feed 的内容源（selector）；漫剧上游不提供 selector，深度即推荐池大小
_FQ_SELECTORS = ["videoseries_hot_v2", "firstonlinetime_new", "cate_757",
                 "cate_1051", "cate_1", "cate_739", "cate_29", "cate_1207",
                 "cate_760", "cate_1021"]


def _proxy_cache_dir():
    try:
        import tempfile as _tf
        d = _os.path.join(_tf.gettempdir(), "fqtv_cache")
        try:
            _os.makedirs(d, exist_ok=True)
        except Exception:
            pass
        if _os.path.isdir(d):
            return d
    except Exception:
        pass
    return ""


_tabcell_lock = _threading.Lock()


def _tabcell_cache_path():
    """tab cell_id 磁盘缓存路径（与设备缓存同目录，跨进程复用）。"""
    base = ""
    try:
        base = _os.path.dirname(_os.path.abspath(_device_cache_path()))
    except Exception:
        base = ""
    if not base:
        try:
            import tempfile as _tf
            base = _tf.gettempdir()
        except Exception:
            base = "."
    return _os.path.join(base, "fqtv_tabcells.json")


def _genres_cache_path():
    """分类学习缓存路径（与设备缓存同目录，跨进程复用）。"""
    base = ""
    try:
        base = _os.path.dirname(_os.path.abspath(_device_cache_path()))
    except Exception:
        base = ""
    if not base:
        try:
            import tempfile as _tf
            base = _tf.gettempdir()
        except Exception:
            base = "."
    return _os.path.join(base, "fqtv_genres.json")


def _tabcell_save(kind, cid):
    """落盘一个 kind 的 cell_id（读-改-写 + 原子替换，5 类并行首页安全）。"""
    try:
        with _tabcell_lock:
            p = _tabcell_cache_path()
            data = {}
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = _json.load(f)
                if not isinstance(data, dict):
                    data = {}
            except Exception:
                data = {}
            data[kind] = [cid, _time.time()]
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                _json.dump(data, f)
            _os.replace(tmp, p)
    except Exception:
        pass


def _http_range(url, start, end, headers=None, timeout=30):
    """Range GET -> (status, data, total_or_None)。上游忽略 Range 时 status=200。"""
    h = {"Range": "bytes=%d-%d" % (start, end), "User-Agent": UA_WINDOWS_BROWSER}
    if headers:
        h.update(headers)
    req = _urllib_request.Request(url, headers=h)
    with _urllib_request.urlopen(req, timeout=timeout) as resp:
        status = resp.status if hasattr(resp, "status") else resp.getcode()
        data = resp.read()
        total = None
        cr = resp.headers.get("Content-Range")
        if cr and "/" in cr:
            tail = cr.rsplit("/", 1)[1].strip()
            if tail.isdigit():
                total = int(tail)
        if total is None:
            cl = resp.headers.get("Content-Length")
            if cl and cl.isdigit():
                total = int(cl)
        return status, data, total


def _http_get_full(url, headers=None, timeout=60):
    h = {"User-Agent": UA_WINDOWS_BROWSER}
    if headers:
        h.update(headers)
    req = _urllib_request.Request(url, headers=h)
    with _urllib_request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _moov_range(head):
    """-> (moov_start, moov_end)；解析失败返回 None。"""
    try:
        if len(head) < 16:
            return None
        ftyp_end = int.from_bytes(head[0:4], "big")
        if ftyp_end + 8 > len(head):
            return None
        moov_size = int.from_bytes(head[ftyp_end:ftyp_end + 4], "big")
        if ftyp_end + 8 + moov_size > len(head):
            return None
        return (ftyp_end + 8, ftyp_end + moov_size)
    except Exception:
        return None


def _patch_moov_bytes(buf, moov_start, moov_end):
    """把缓冲区里 [moov_start, moov_end) 的 enca/encv/sinf 改写成明文四俗称。"""
    if moov_start is None:
        return buf
    buf = bytearray(buf)
    ms = max(0, moov_start)
    me = min(len(buf), moov_end)
    if me - ms < 16:
        return bytes(buf)
    moov = bytearray(buf[ms:me])
    _patch_moov_boxes(moov)
    buf[ms:me] = moov
    return bytes(buf)


def _patch_moov_in_file(path, moov_start, moov_end):
    if moov_start is None or not path:
        return
    try:
        with open(path, "r+b") as f:
            f.seek(moov_start)
            moov = bytearray(f.read(moov_end - moov_start))
            if len(moov) < 16:
                return
            _patch_moov_boxes(moov)
            f.seek(moov_start)
            f.write(moov)
    except Exception:
        pass


_PROXY_IMG_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                   "gif": "image/gif", "webp": "image/webp", "bmp": "image/bmp"}


def _img_mime(ctype):
    return _PROXY_IMG_MIME.get(str(ctype or "").lower(), "image/jpeg")


class _FqProxy(object):
    """本地解密代理。box（FqBox 实例）由 Spider.init 注入，供 /play 解析用。"""

    def __init__(self):
        self.server = None
        self.port = 0
        self.box = None
        self._started = False
        self._lock = _threading.Lock()
        self._maps = {}      # url -> (dmap, moov_range, ts)
        self._resolves = {}  # vid -> (url, key_hex, variants, ts)
        self._imgs = {}      # (url, key) -> (bytes, ctype, ts)
        # 漫画短链：/i/<n> -> (url, key)。一章 50+ 张图，原始 ?url=...&key=...
        # 每条约 300~400 字节，pics:// 总长会超过 18KB；
        # 部分壳会把超长播放地址截断/解析错，导致整章黑屏。
        self._img_alias = {}
        self._img_alias_seq = 0
        self._img_sem = _threading.Semaphore(6)   # 同时最多拉 6 张原图
        # 漫画网页模式：/comic/<n>。部分手机壳没有图片播放器（pics:// 直接黑屏），
        # 用本地 HTML 画廊兜底，壳只要有 WebView 就能滚动看整章。
        self._comic_pages = {}
        self._comic_seq = 0
        self._img_locks = {}
        self._preload_seen = set()
        self._dl_locks = {}
        self._var_locks = {}

    # ---------------- 生命周期 ----------------
    def start(self):
        if self._started:
            return True
        proxy = self

        class _Handler(_BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt, *args):
                pass

            def _send(self, code, body=b"", ctype="application/octet-stream", extra=None):
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    if extra:
                        for k, v in extra.items():
                            self.send_header(k, v)
                    self.end_headers()
                    if self.command != "HEAD" and body:
                        self.wfile.write(body)
                except Exception:
                    pass

            def _json(self, code, obj):
                self._send(code, _json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                           "application/json")

            def do_GET(self):
                try:
                    parsed = _urlparse.urlparse(self.path)
                    params = {}
                    for k, v in _urlparse.parse_qs(parsed.query).items():
                        params[k] = v[0] if v else ""
                    path = parsed.path
                    if path == "/health":
                        self._json(200, {"ok": True, "port": proxy.port})
                    elif path == "/stream":
                        proxy.serve_stream(self, params.get("url", ""), params.get("key", ""))
                    elif path == "/play":
                        proxy.serve_play(self, params.get("vid", ""),
                                         params.get("q", ""))
                    elif path == "/img":
                        proxy.serve_image(self, params.get("url", ""), params.get("key", ""))
                    elif path.startswith("/i/"):
                        proxy.serve_image_alias(self, path[3:])
                    elif path.startswith("/comic/"):
                        proxy.serve_comic_page(self, path[7:])
                    else:
                        self._send(404, b"not found", "text/plain")
                except Exception as e:
                    try:
                        self._json(500, {"error": "%s" % e})
                    except Exception:
                        pass

            def do_HEAD(self):
                self.do_GET()

        try:
            self.server = _ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
            self.server.daemon_threads = True
            t = _threading.Thread(target=self.server.serve_forever,
                                  kwargs={"poll_interval": 0.5})
            t.daemon = True
            t.start()
            self.port = self.server.server_address[1]
            self._started = True
            return True
        except Exception:
            self._started = False
            return False

    def base(self):
        return "http://127.0.0.1:%d" % self.port

    def stream_url(self, url, key_hex=""):
        return "%s/stream?url=%s&key=%s" % (
            self.base(), _urlparse.quote(url, safe=""), key_hex or "")

    def play_url(self, vid, q=""):
        q = _urlparse.quote(str(q or ""), safe="")
        if q:
            return "%s/play?vid=%s&q=%s" % (
                self.base(), _urlparse.quote(str(vid), safe=""), q)
        return "%s/play?vid=%s" % (self.base(), _urlparse.quote(str(vid), safe=""))

    def img_url(self, url, key_hex):
        """漫画图片短链：/i/<n>。地址里不带任何 & 参数，pics:// 拼接更稳。"""
        key_hex = key_hex or ""
        with self._lock:
            self._img_alias_seq = (self._img_alias_seq + 1) % 100000000
            n = str(self._img_alias_seq)
            self._img_alias[n] = (url, key_hex)
            if len(self._img_alias) > 6000:
                # 只保留最近 3000 条（一章最多百来张，够翻好几本）
                keys = list(self._img_alias.keys())
                for k in keys[:-3000]:
                    self._img_alias.pop(k, None)
        return "%s/i/%s.jpg" % (self.base(), n)

    def serve_image_alias(self, handler, alias):
        alias = str(alias or "").split("?", 1)[0]
        if alias.lower().endswith(".jpg"):
            alias = alias[:-4]
        with self._lock:
            ent = self._img_alias.get(alias)
        if not ent:
            handler._send(404, b"unknown image", "text/plain")
            return
        self.serve_image(handler, ent[0], ent[1])

    # ---------------- 漫画网页模式 ----------------
    def comic_url(self, title, imgs):
        """注册一个漫画阅读页，返回本地地址（壳用 WebView 打开即可滚动看）。"""
        with self._lock:
            self._comic_seq = (self._comic_seq + 1) % 1000000
            n = str(self._comic_seq)
            self._comic_pages[n] = (str(title or "漫画"), list(imgs or []))
            if len(self._comic_pages) > 200:
                keys = list(self._comic_pages.keys())
                for k in keys[:-100]:
                    self._comic_pages.pop(k, None)
        return "%s/comic/%s" % (self.base(), n)

    def serve_comic_page(self, handler, pid):
        with self._lock:
            ent = self._comic_pages.get(str(pid or "").split("?", 1)[0])
        if not ent:
            handler._send(404, "页面已过期，请返回选集重新打开本章。".encode("utf-8"),
                          "text/html; charset=utf-8")
            return
        title, imgs = ent
        try:
            title = _html_mod.escape(title)
        except Exception:
            pass
        body = "".join('<img src="%s" loading="lazy" alt="">' % u for u in imgs)
        html = (
            '<!DOCTYPE html><html><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=3">'
            '<title>%s</title><style>'
            'html,body{margin:0;padding:0;background:#111;}'
            '.t{position:sticky;top:0;z-index:9;background:rgba(0,0,0,.72);color:#ddd;'
            'font:14px/2.2 sans-serif;padding:0 12px;}'
            'img{display:block;width:100%%;height:auto;margin:0;}'
            '</style></head><body><div class="t">%s　共 %d 页</div>%s</body></html>'
            % (title, title, len(imgs), body)
        )
        handler._send(200, html.encode("utf-8"), "text/html; charset=utf-8")

    # ---------------- decrypt_map ----------------
    def get_map(self, url):
        """-> (dmap, moov_range)。带 TTL 缓存。"""
        with self._lock:
            ent = self._maps.get(url)
            if ent and _time.time() - ent[2] < _PROXY_MAP_TTL:
                return ent[0], ent[1]
        dmap, moov = {}, None
        size = _PROXY_HEAD_MIN
        while size <= _PROXY_HEAD_MAX:
            try:
                _st, head, total = _http_range(url, 0, size - 1)
            except Exception:
                break
            if _st == 200:
                head, total = head, len(head)
            if len(head) < 16:
                break
            moov = _moov_range(head)
            try:
                dmap, _stats = build_decrypt_map(head, total or len(head))
            except Exception:
                dmap = {}
            if dmap:
                break
            if moov is not None and b"senc" not in head:
                break  # moov 完整且无 senc -> 明文文件
            if len(head) < size:
                break  # 上游已给全部
            size *= 2
        with self._lock:
            self._maps[url] = (dmap, moov, _time.time())
        return dmap, moov

    # ---------------- /stream ----------------
    def serve_stream(self, handler, url, key_hex):
        if not url:
            handler._send(400, b"missing url", "text/plain")
            return
        key = b""
        if key_hex:
            try:
                key = bytes.fromhex(key_hex)
            except Exception:
                key = b""

        dmap, moov = ({}, None)
        if key:
            try:
                dmap, moov = self.get_map(url)
            except Exception:
                dmap, moov = {}, None

        rng = handler.headers.get("Range") or ""
        m = _re.match(r"bytes=(\d*)-(\d*)", rng.strip())
        is_full = (not m) or (m.group(1) in ("", "0") and not m.group(2))

        if not key:
            # 明文：直接透传（带 Range）
            self._serve_plain(handler, url, rng)
            return

        # 密文：整片请求 -> 下载解密缓存后按 Range 服务；部分 Range -> CDN 快通道
        cache_path = self._cache_path(url)
        if is_full and cache_path and _os.path.isfile(cache_path):
            self._serve_file(handler, cache_path, rng)
            return

        if is_full:
            try:
                st, _d, total = _http_range(url, 0, 0)
            except Exception:
                st, total = 0, 0
            if total and cache_path:
                lock = self._dl_lock(url)
                if lock.acquire(blocking=False):
                    try:
                        if _os.path.isfile(cache_path):
                            self._serve_file(handler, cache_path, rng)
                            return
                        self._download_decrypt(handler, url, key, dmap, moov,
                                               cache_path, total, rng)
                        return
                    finally:
                        lock.release()
                else:
                    with lock:
                        pass
                    if _os.path.isfile(cache_path):
                        self._serve_file(handler, cache_path, rng)
                        return
            # 拿不到总长或不允许落盘：退化成快通道
            self._serve_range_fast(handler, url, key, dmap, rng)
            return

        self._serve_range_fast(handler, url, key, dmap, rng)

    def _serve_plain(self, handler, url, rng):
        try:
            st, _d, total = _http_range(url, 0, 0)
        except Exception:
            st, total = 0, 0
        start, end = 0, (total - 1) if total else 0
        m = _re.match(r"bytes=(\d*)-(\d*)", (rng or "").strip())
        partial = bool(m)
        if m:
            if m.group(1):
                start = int(m.group(1))
            if m.group(2):
                end = int(m.group(2))
            elif m.group(1):
                end = (total - 1) if total else start
        if total:
            end = min(end, total - 1)
            if start > end:
                handler._send(416, b"range not satisfiable", "text/plain")
                return
        length = end - start + 1
        extra = {}
        if partial:
            extra["Content-Range"] = "bytes %d-%d/%s" % (start, end, total or "*")
        handler.send_response(206 if partial else 200)
        handler.send_header("Content-Type", "video/mp4")
        handler.send_header("Content-Length", str(length))
        handler.send_header("Accept-Ranges", "bytes")
        for k, v in extra.items():
            handler.send_header(k, v)
        handler.end_headers()
        pos = start
        while pos <= end:
            n = min(_PROXY_CHUNK, end - pos + 1)
            try:
                st, raw, _t = _http_range(url, pos, pos + n - 1)
            except Exception:
                break
            if st == 200 and pos == 0 and not partial:
                raw = raw[:length]
            if not raw:
                break
            try:
                handler.wfile.write(raw)
            except Exception:
                break
            pos += len(raw)

    def _serve_range_fast(self, handler, url, key, dmap, rng):
        """部分 Range 快通道：只取请求区间解密，moov 保持原样（探测/拖动用）。"""
        try:
            st, _d, total = _http_range(url, 0, 0)
        except Exception:
            st, total = 0, 0
        start, end = 0, (total - 1) if total else 0
        m = _re.match(r"bytes=(\d*)-(\d*)", (rng or "").strip())
        partial = bool(m)
        if m:
            if m.group(1):
                start = int(m.group(1))
            if m.group(2):
                end = int(m.group(2))
            elif m.group(1):
                end = (total - 1) if total else start
        if total:
            end = min(end, total - 1)
            if start > end:
                handler._send(416, b"range not satisfiable", "text/plain")
                return
        length = end - start + 1
        extra = {}
        if partial:
            extra["Content-Range"] = "bytes %d-%d/%s" % (start, end, total or "*")
        handler.send_response(206 if partial else 200)
        handler.send_header("Content-Type", "video/mp4")
        handler.send_header("Content-Length", str(length))
        handler.send_header("Accept-Ranges", "bytes")
        for k, v in extra.items():
            handler.send_header(k, v)
        handler.end_headers()
        pos = start
        while pos <= end:
            n = min(_PROXY_CHUNK, end - pos + 1)
            try:
                st, raw, _t = _http_range(url, pos, pos + n - 1)
            except Exception:
                break
            if st == 200:
                seg = raw[pos:pos + n]
                if key and dmap and seg:
                    seg = stream_cenc_decrypt_chunk(seg, pos, dmap, key)
                if seg:
                    try:
                        handler.wfile.write(seg)
                    except Exception:
                        break
                pos += n
                continue
            if key and dmap and raw:
                raw = stream_cenc_decrypt_chunk(raw, pos, dmap, key)
            if not raw:
                break
            try:
                handler.wfile.write(raw)
            except Exception:
                break
            pos += len(raw)

    def _download_decrypt(self, handler, url, key, dmap, moov, path, total, rng):
        """整片下载+流式解密，边写缓存边响应；moov 在首块内打好补丁。"""
        handler.send_response(206 if rng else 200)
        handler.send_header("Content-Type", "video/mp4")
        handler.send_header("Content-Length", str(total))
        handler.send_header("Accept-Ranges", "bytes")
        if rng:
            handler.send_header("Content-Range", "bytes 0-%d/%d" % (total - 1, total))
        handler.end_headers()
        try:
            f = open(path, "wb")
        except Exception:
            f = None
        pos = 0
        first = True
        try:
            while pos < total:
                n = min(_PROXY_CHUNK, total - pos)
                try:
                    st, raw, _t = _http_range(url, pos, pos + n - 1)
                except Exception:
                    break
                if st == 200 and pos > 0:
                    break
                if not raw:
                    break
                if key and dmap:
                    raw = stream_cenc_decrypt_chunk(raw, pos, dmap, key)
                if first and key and dmap and moov:
                    raw = _patch_moov_bytes(raw, moov[0] - pos, moov[1] - pos)
                    first = False
                if f:
                    f.write(raw)
                handler.wfile.write(raw)
                pos += len(raw)
        except Exception:
            pass
        finally:
            if f:
                try:
                    f.close()
                except Exception:
                    pass
        if f and moov and _os.path.isfile(path) and _os.path.getsize(path) >= total:
            _patch_moov_in_file(path, moov[0], moov[1])
        self._cleanup_cache()

    def _serve_file(self, handler, path, rng):
        try:
            size = _os.path.getsize(path)
        except Exception:
            handler._send(404, b"cache miss", "text/plain")
            return
        start, end = 0, size - 1
        m = _re.match(r"bytes=(\d*)-(\d*)", (rng or "").strip())
        partial = bool(m)
        if m:
            if m.group(1):
                start = int(m.group(1))
            if m.group(2):
                end = int(m.group(2))
            elif m.group(1):
                end = size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            handler._send(416, b"range not satisfiable", "text/plain")
            return
        length = end - start + 1
        extra = {}
        if partial:
            extra["Content-Range"] = "bytes %d-%d/%d" % (start, end, size)
        handler.send_response(206 if partial else 200)
        handler.send_header("Content-Type", "video/mp4")
        handler.send_header("Content-Length", str(length))
        handler.send_header("Accept-Ranges", "bytes")
        for k, v in extra.items():
            handler.send_header(k, v)
        handler.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(65536, remaining))
                    if not chunk:
                        break
                    handler.wfile.write(chunk)
                    remaining -= len(chunk)
        except Exception:
            pass

    # ---------------- /play ----------------
    def serve_play(self, handler, vid, q=""):
        vid = str(vid or "").strip()
        if not vid:
            handler._send(400, b"missing vid", "text/plain")
            return
        url, key_hex = self._resolve(vid, q)
        if not url:
            # 播放器对 502 只会静默失败；回一段说明，用户能看懂发生了什么
            msg = ("该集取流失败（上游取流通道暂不可用）。\n"
                   "可稍后重试，或换其它清晰度线路。\n"
                   "vid=%s q=%s" % (vid, q or "-"))
            handler._send(200, msg.encode("utf-8"), "text/plain; charset=utf-8")
            return
        self.serve_stream(handler, url, key_hex or "")

    @staticmethod
    def _pick_quality(variants, q):
        """按档位名取流：精确命中 -> 同档位近似 -> 不高于该档的最高档 -> 最高档。

        档位高低一律按**短边像素**比（4K=2160、2K=1440、1080P=1080…）。
        旧实现按「档位名里第一个数字」比较，"4K"→4、"2K"→2，于是点 4K
        线路时判定 1080P(1080) 比 4K(4) 更合适，回落到 1080P —— 用户看到
        的就是「4K 线路放出来是 1080P」，假 4K。"""
        if not variants:
            return None
        if q:
            for v in variants:
                if v.get("name") == q and v.get("url"):
                    return v
            want = _v5_px(q)
            if not want:
                m = _re.search(r"(\d+)", str(q))
                want = int(m.group(1)) if m else 0
            if want:
                # 先找「最接近且不高于」目标档的，找不到就取比目标更高的最低档
                cand = []
                for v in variants:
                    if not v.get("url"):
                        continue
                    px = int(v.get("pixels") or 0) or _v5_px(v.get("name") or "")
                    if not px:
                        px = int(v.get("height") or 0)
                    if px:
                        cand.append((px, v))
                if cand:
                    cand.sort(key=lambda t: t[0], reverse=True)
                    for px, v in cand:
                        if px <= want:
                            return v
                    return cand[-1][1]        # 没有更低的档：给不低于目标的档
        return variants[0]

    def warm(self, vid, q="", timeout=6.0):
        """-> (ok, err)。同步预热一次取流，让 playerContent 能立刻判断
        「这一集到底能不能播」，而不是给壳一个稍后注定 404 的地址。"""
        with self._lock:
            ent = self._resolves.get(vid)
            if ent and _time.time() - ent[3] < _PROXY_RESOLVE_TTL:
                url, _k, variants, _ts = ent
                if variants or url:
                    return True, ""
        box = {}

        def _run():
            try:
                u, _k = self._resolve(vid, q)
                box["ok"] = bool(u)
                box["url"] = u or ""
            except Exception as e:
                box["ok"] = False
                box["err"] = "%s: %s" % (type(e).__name__, e)

        t = _threading.Thread(target=_run)
        t.daemon = True
        t.start()
        t.join(max(1.0, timeout))
        if box.get("ok"):
            return True, ""
        if t.is_alive():
            return True, ""          # 还在取：交给代理异步完成，不误报失败
        reason = box.get("err") or _v5_guard.get("last") or "上游没有返回可播放地址"
        return False, ("%s\n\n换其它线路试试；若所有线路都一样，"
                       "点首页最后一条「播放自检」看诊断。\nvid=%s q=%s"
                       % (reason, vid, q or "-"))

    def _resolve(self, vid, q=""):
        """-> (url, key_hex)。q 为 App 档位名（如 1080P/720P）；空或本集没有
        该档时按最接近档回退，绝不返回空（空 = 播放器黑屏）。"""
        with self._lock:
            ent = self._resolves.get(vid)
            if ent and _time.time() - ent[3] < _PROXY_RESOLVE_TTL:
                url, key_hex, variants, _ts = ent
                v = self._pick_quality(variants, q)
                if v is not None:
                    return v["url"], v.get("key_hex") or ""
                if url:
                    return url, key_hex
        url, key_hex, variants = "", "", []
        try:
            if self.box is not None:
                url, key_hex, variants = self.box.resolve_video(vid, stream=True)
        except Exception:
            url, key_hex, variants = "", "", []
        variants = [v for v in (variants or []) if isinstance(v, dict) and v.get("url")]
        if not url and variants:
            v0 = variants[0]
            url, key_hex = v0["url"], v0.get("key_hex") or ""
        # 只有成功才缓存：旧实现把失败（空 url/空档位）缓存 5 分钟，
        # 上游一次抖动会让整集 5 分钟内怎么点都放不出来
        if url or variants:
            with self._lock:
                self._resolves[vid] = (url or "", key_hex or "", variants, _time.time())
        v = self._pick_quality(variants, q)
        if v is not None:
            return v["url"], v.get("key_hex") or ""
        return url or "", key_hex or ""

    # ---------------- /img ----------------
    def _img_disk_path(self, url, key_hex):
        d = _proxy_cache_dir()
        if not d:
            return ""
        try:
            h = hashlib.sha1((url + "|" + (key_hex or "")).encode("utf-8")).hexdigest()
            return _os.path.join(d, "img_%s.bin" % h[:24])
        except Exception:
            return ""

    def _img_lock(self, ck):
        with self._lock:
            lk = self._img_locks.get(ck)
            if lk is None:
                lk = _threading.Lock()
                if len(self._img_locks) > 600:
                    self._img_locks.clear()
                self._img_locks[ck] = lk
            return lk

    def _img_fetch_decrypt(self, url, key_hex):
        """下载 + 解密 -> (bytes|None, ctype)。失败返回 (None, ctype)。
        限制并发：一章 50+ 张图同时拉会被上游限速，壳端表现为整章转圈/超时。"""
        with self._img_sem:
            raw = None
            try:
                raw = _http_get_full(url)
            except Exception:
                return None, "image/jpeg"
        if not raw:
            return None, "image/jpeg"
        if key_hex:
            try:
                raw = aes256_gcm_decrypt(raw, bytes.fromhex(key_hex))
            except Exception:
                return None, "image/jpeg"
        try:
            ctype = _img_mime(detect_image_format(raw, url))
        except Exception:
            ctype = "image/jpeg"
        return raw, ctype

    def _img_store(self, ck, data, ctype, disk_path=""):
        with self._lock:
            if len(self._imgs) >= _PROXY_IMG_MAX:
                self._imgs.clear()
            self._imgs[ck] = (data, ctype, _time.time())
        if disk_path:
            try:
                tmp = disk_path + ".%d.tmp" % _threading.get_ident()
                with open(tmp, "wb") as f:
                    f.write(data)
                _os.replace(tmp, disk_path)
            except Exception:
                pass

    def serve_image(self, handler, url, key_hex):
        if not url:
            handler._send(400, b"missing url", "text/plain")
            return
        key_hex = key_hex or ""
        ck = (url, key_hex)
        data, ctype = None, "image/jpeg"
        with self._lock:
            ent = self._imgs.get(ck)
            if ent and _time.time() - ent[2] < _PROXY_IMG_TTL:
                data, ctype = ent[0], ent[1]
        if data is not None:
            handler._send(200, data, ctype)
            return
        # 磁盘缓存
        disk_path = self._img_disk_path(url, key_hex)
        if disk_path:
            try:
                if _os.path.isfile(disk_path):
                    with open(disk_path, "rb") as f:
                        data = f.read()
                    try:
                        ctype = _img_mime(detect_image_format(data, url))
                    except Exception:
                        ctype = "image/jpeg"
                    self._img_store(ck, data, ctype)
                    handler._send(200, data, ctype)
                    return
            except Exception:
                data = None
        # 上游：加锁防同图并发重复下载解密
        lk = self._img_lock(ck)
        with lk:
            with self._lock:
                ent = self._imgs.get(ck)
                if ent and _time.time() - ent[2] < _PROXY_IMG_TTL:
                    data, ctype = ent[0], ent[1]
            if data is None:
                data, ctype = self._img_fetch_decrypt(url, key_hex)
                if data is None:
                    handler._send(502, b"upstream fetch failed", "text/plain")
                    return
                self._img_store(ck, data, ctype, disk_path)
        handler._send(200, data, ctype)

    def preload_images(self, pairs):
        """后台预加载漫画图片（pairs: [(url, key_hex)]）。守护线程 + 小并发池。"""
        if not pairs:
            return
        todo = []
        with self._lock:
            seen = self._preload_seen
            for u, k in pairs:
                if not u:
                    continue
                ck = (u, k or "")
                if ck in seen:
                    continue
                ent = self._imgs.get(ck)
                if ent and _time.time() - ent[2] < _PROXY_IMG_TTL:
                    seen.add(ck)
                    continue
                if self._img_disk_path(u, k or "") and _os.path.isfile(
                        self._img_disk_path(u, k or "")):
                    seen.add(ck)
                    continue
                seen.add(ck)
                todo.append(ck)
            if len(seen) > 4000:
                self._preload_seen = set(list(seen)[-2000:])
        if not todo:
            return
        todo = todo[:_PROXY_IMG_PRELOAD_MAX]

        def _work(ck):
            u, k = ck
            try:
                disk_path = self._img_disk_path(u, k)
                if disk_path and _os.path.isfile(disk_path):
                    return
                data, ctype = self._img_fetch_decrypt(u, k)
                if data:
                    self._img_store(ck, data, ctype, disk_path)
            except Exception:
                pass

        def _run():
            try:
                from concurrent.futures import ThreadPoolExecutor as _TPE
                with _TPE(max_workers=_PROXY_IMG_PRELOAD) as ex:
                    list(ex.map(_work, todo))
            except Exception:
                for ck in todo:
                    _work(ck)

        t = _threading.Thread(target=_run)
        t.daemon = True
        t.start()

    # ---------------- 缓存管理 ----------------
    def _cache_path(self, url):
        d = _proxy_cache_dir()
        if not d:
            return ""
        try:
            name = "v_%s.mp4" % hashlib.md5(url.encode("utf-8")).hexdigest()[:20]
            return _os.path.join(d, name)
        except Exception:
            return ""

    def _dl_lock(self, url):
        with self._lock:
            lk = self._dl_locks.get(url)
            if lk is None:
                lk = _threading.Lock()
                if len(self._dl_locks) > 200:
                    self._dl_locks.clear()
                self._dl_locks[url] = lk
            return lk

    def _cleanup_cache(self):
        d = _proxy_cache_dir()
        if not d:
            return
        try:
            now = _time.time()
            vids, imgs = [], []
            for name in _os.listdir(d):
                p = _os.path.join(d, name)
                try:
                    st = _os.stat(p)
                except Exception:
                    continue
                if name.startswith("img_") and name.endswith(".bin"):
                    if now - st.st_mtime > _PROXY_IMG_DISK_TTL:
                        try:
                            _os.remove(p)
                        except Exception:
                            pass
                        continue
                    imgs.append((st.st_mtime, p))
                elif name.startswith("v_") and name.endswith(".mp4"):
                    if now - st.st_mtime > _CACHE_TTL:
                        try:
                            _os.remove(p)
                        except Exception:
                            pass
                        continue
                    vids.append((st.st_mtime, p))
            for lst, cap in ((vids, _CACHE_MAX_FILES), (imgs, _CACHE_IMG_MAX_FILES)):
                lst.sort()
                while len(lst) > cap:
                    try:
                        _os.remove(lst.pop(0)[1])
                    except Exception:
                        lst.pop(0)
        except Exception:
            pass


# ===========================================================================
# Part 3 — TVBox Spider：App 全频道内容路由
# ===========================================================================
try:
    from base.spider import Spider as _BaseSpider
except Exception:  # 脱离 TVBox 环境时提供最小桩，保证本文件可独立 import
    class _BaseSpider(object):
        def init(self, extend=""):
            pass

# 类型注册表：tab_type/bottom_tab_type 来自 bookmall；search_tab 来自搜索
# label / 顺序均取 App 底部频道原样：推荐·小说·经典·知识·听书·看剧·视频·短篇·漫画·新书
# （推荐=个性化混排、视频=短视频流、商城非内容，故不单独成类；看剧=App「看剧」，
#   漫剧为看剧底栏子频道，仍单列成类以对齐 App）
_FQ_TYPES = {
    "novel": {"label": "小说", "tab": "25", "bottom": "1", "search": "3", "from": "番茄小说"},
    "classic": {"label": "经典", "tab": "11", "bottom": "1", "search": "3", "from": "番茄经典"},
    "knowledge": {"label": "知识", "tab": "12", "bottom": "1", "search": "3", "from": "番茄知识"},
    "audio": {"label": "听书", "tab": "5", "bottom": "1", "search": "2", "from": "番茄听书"},
    "short": {"label": "看剧", "tab": "8", "bottom": "7", "search": "11", "from": "番茄看剧"},
    "mdr": {"label": "漫剧", "tab": "24", "bottom": "7", "search": None, "from": "番茄漫剧"},
    "shortbook": {"label": "短篇", "tab": "103", "bottom": "1", "search": "3", "from": "番茄短篇"},
    "manga": {"label": "漫画", "tab": "9", "bottom": "1", "search": "8", "from": "番茄漫画"},
    "newbook": {"label": "新书", "tab": "31", "bottom": "1", "search": "3", "from": "番茄新书"},
}

# 与 App 底部 rail 同序：小说·经典·知识·听书·看剧·（漫剧）·短篇·漫画·新书
_FQ_HOME_ORDER = ["novel", "classic", "knowledge", "audio", "short", "mdr",
                  "shortbook", "manga", "newbook"]

# 内容形态：书籍类走 novel/manga/audio 的正文链路，视频类走剧集链路
_FQ_BOOK_KINDS = ("novel", "classic", "knowledge", "audio", "shortbook",
                  "manga", "newbook")
_FQ_VIDEO_KINDS = ("short", "mdr")

# 分类（筛选）标签表：名称与顺序全部取自番茄 App 自己的分类数据
# （分类页 category tile 的 category_id/name 与列表项 category_schema 的
#  name），按该频道真实内容量排序，保证与 App 展示的分类同名同义。
# 每个名称都能在 _FQ_GENRE_IDS 里查到 App 原始 category_id，用于精确校验
# 「这条内容是不是这个分类」，避免按名字模糊匹配把别类内容混进来。
_FQ_GENRES = {
    "novel": ["都市日常", "都市", "穿越", "种田", "年代", "现代言情",
              "都市修真", "古代言情", "仕途", "传统玄幻", "战神赘婿", "打脸",
              "空间", "神医", "多女主", "豪门总裁", "都市种田", "宫斗宅斗",
              "玄幻", "重生", "乡村", "架空", "都市脑洞", "甜宠"],
    "audio": ["都市日常", "都市", "都市修真", "仕途", "多女主", "神医",
              "战神赘婿", "打脸", "东方仙侠", "乡村", "现代言情", "玄幻",
              "年代", "抗战谍战", "空间", "职场婚恋", "无敌", "架空",
              "豪门总裁", "种田", "穿越", "甜宠", "古代言情", "历史古代"],
    "short": ["逆袭", "剧情", "种田", "反转", "古风", "都市日常",
              "快穿", "历史古代", "年代", "家庭", "古风世情", "玄幻脑洞",
              "乡村", "玄幻仙侠", "历史脑洞", "都市脑洞", "奇幻脑洞",
              "宫斗宅斗", "女频衍生", "喜剧", "东方仙侠", "重生",
              "种田经营", "古言脑洞"],
    "mdr": ["逆袭", "剧情", "奇幻脑洞", "反转", "历史古代", "都市日常",
            "古风", "玄幻脑洞", "快穿", "种田", "都市脑洞", "历史脑洞",
            "年代", "玄幻仙侠", "种田经营", "重生", "乡村", "男频衍生",
            "武侠", "家庭", "东方仙侠", "传统玄幻", "喜剧", "古言脑洞"],
    "manga": ["小说漫改", "恋爱", "现言", "总裁", "玄幻", "古风",
              "都市脑洞", "穿越", "都市", "热血", "武侠仙侠", "男神",
              "大女主", "逆袭", "宫斗宅斗", "妖怪", "校园", "甜宠",
              "异能", "青春", "萌宝", "职场", "复仇", "西幻"],
    "classic": ["文学经典", "历史", "影视小说", "历史小说", "现实小说",
                "武侠小说", "人物传记", "中国文学", "中国历史", "国学",
                "悬疑推理", "世界名著", "诗歌散文", "文学理论"],
    "knowledge": ["文学经典", "个人成长", "经济管理", "国学", "历史",
                  "哲学宗教", "生活百科", "养生健康", "励志提升", "情商口才",
                  "心理", "文学理论", "思维智商", "教育学习", "语言学习",
                  "理财", "商业", "管理"],
    "shortbook": ["都市", "穿越", "架空", "玄幻", "东方玄幻", "传统玄幻",
                  "都市高武", "打脸", "重生", "空间", "都市日常", "无敌",
                  "都市异能", "系统", "都市修真", "神医", "多女主",
                  "东方仙侠", "奇幻仙侠", "仙侠", "都市生活", "悬疑脑洞",
                  "灵异", "历史"],
    "newbook": ["穿越", "系统", "多女主", "魂穿", "空间", "开局", "重生",
                "架空", "无敌", "玄幻脑洞", "都市种田", "四合院", "乡村",
                "神医", "都市日常", "都市修真", "东方玄幻", "都市",
                "都市脑洞", "打脸", "都市高武", "诸天万界", "抗战谍战",
                "仕途"],
}

# App 分类 id（来自分类页 category_data.category_id / 列表项 category_schema）
_FQ_GENRE_IDS = {
    "都市日常": 261, "都市": 1, "穿越": 37, "种田": 23, "年代": 79,
    "现代言情": 3, "都市修真": 124, "古代言情": 5, "仕途": 558,
    "传统玄幻": 258, "战神赘婿": 27, "打脸": 522, "空间": 44, "神医": 26,
    "多女主": 91, "豪门总裁": 748, "都市种田": 263, "宫斗宅斗": 246,
    "玄幻": 7, "重生": 36, "乡村": 11, "架空": 452, "都市脑洞": 262,
    "甜宠": 96, "宠妻": 30, "无脑爽": 850, "发家致富": 840, "魂穿": 852,
    "无敌": 384, "都市高武": 1014, "都市异能": 516, "系统": 19,
    "东方玄幻": 511, "东方仙侠": 1140, "奇幻仙侠": 259, "仙侠": 9,
    "都市生活": 2, "悬疑脑洞": 539, "灵异": 100, "历史": 12,
    "开局": 453, "历史古代": 273, "风水秘术": 1455, "逆袭": 739,
    "剧情": 316, "反转": 756, "古风": 182, "快穿": 24, "家庭": 125,
    "古风世情": 1139, "玄幻脑洞": 257, "玄幻仙侠": 1013, "历史脑洞": 272,
    "奇幻脑洞": 1041, "女频衍生": 1015, "喜剧": 303, "种田经营": 1180,
    "古风权谋": 1047, "玄幻言情": 248, "古言脑洞": 253, "职场婚恋": 750,
    "科幻末世": 8, "都市玄幻": 1019, "末世": 68, "武侠": 16,
    "男频衍生": 1016, "校园": 4, "亲情": 1040, "冒险": 1182,
    "悬疑": 10, "恋爱": 527, "现言": 773, "总裁": 29, "热血": 530,
    "武侠仙侠": 775, "男神": 785, "大女主": 760, "妖怪": 784,
    "异能": 598, "青春": 297, "萌宝": 28, "职场": 127, "复仇": 776,
    "搞笑": 425, "西幻": 772, "医术": 247, "娱乐圈": 43, "星际": 77,
    "恐怖": 314, "双男主": 275, "悬疑灵异": 751, "文学经典": 941,
    "历史小说": 988, "影视小说": 45, "现实小说": 400, "武侠小说": 993,
    "人物传记": 409, "中国文学": 990, "中国历史": 402, "国学": 116,
    "中国名著": 98, "悬疑推理": 165, "文学理论": 401, "诗歌散文": 46,
    "世界名著": 989, "精品小说": 970, "个人成长": 410, "经济管理": 53,
    "哲学宗教": 406, "生活百科": 960, "养生健康": 947, "励志提升": 995,
    "情商口才": 942, "心理": 146, "思维智商": 411, "理财": 998,
    "教育学习": 978, "商业": 944, "语言学习": 949, "管理": 997,
    "抗战谍战": 504, "四合院": 495, "诸天万界": 71, "小说漫改": 769,
}

# 标签过滤扫描参数：单页最多扫描 12 秒（含限流换设备重试），结果缓存 5 分钟
_GENRE_SCAN_BUDGET = 12.0
_GENRE_TTL = 300


def _fq_filters(extra=None):
    """App 分类页同款「分类」筛选（值 = App 标签名，全部 + 各分类）。

    筛选表只认 App 自己的分类数据（_FQ_GENRES，名称/顺序取自 App 分类页
    category tile 与列表项 category_schema），**不再把运行中学到的标签追加
    到下拉框**：上游列表项的 category/tags 里有大量普通标签（宠妻、无脑爽、
    发家致富…），追加进去会让下拉框出现 App 里没有的分类，与 App 不一致。
    extra 只用于把「App 真分类（带 category_id）」并进 _FQ_GENRE_IDS 做匹配，
    不进入筛选展示。"""
    out = {}
    for kind in _FQ_HOME_ORDER:
        vals = [{"n": "全部", "v": ""}]
        seen = set()
        for g in _FQ_GENRES.get(kind, []):
            if g and g not in seen:
                vals.append({"n": g, "v": g})
                seen.add(g)
        if len(vals) > 1:
            out[kind] = [{"key": "genre", "name": "分类", "value": vals}]
    return out


def _fq_item_cat_pairs(it):
    """列表项 -> [(分类名, App category_id|None)]（category_schema 优先）。"""
    pairs = []
    v = it.get("category_schema")
    items = None
    if isinstance(v, str) and v.strip():
        try:
            items = _json.loads(v)
        except Exception:
            items = None
    elif isinstance(v, list):
        items = v
    if isinstance(items, list):
        for x in items:
            if isinstance(x, dict):
                n = x.get("name")
                cid = x.get("category_id")
                try:
                    cid = int(cid) if cid is not None else None
                except Exception:
                    cid = None
                if isinstance(n, str) and n.strip():
                    pairs.append((n.strip(), cid))
            elif isinstance(x, str) and x.strip():
                pairs.append((x.strip(), None))
    v = it.get("category")
    if isinstance(v, str):
        for t in _re.split(r"[,，/|;；\s]+", v):
            if t.strip():
                pairs.append((t.strip(), None))
    return pairs


def _fq_item_tags(it):
    """列表项 -> 标签集合（category / tags / category_schema 里的 name）。"""
    tags = set()
    v = it.get("category")
    if isinstance(v, str) and v.strip():
        tags.add(v.strip())
    for key in ("tags", "tag_list", "category_list"):
        v = it.get(key)
        if isinstance(v, str):
            for t in _re.split(r"[,，/|;；\s]+", v):
                if t.strip():
                    tags.add(t.strip())
        elif isinstance(v, list):
            for t in v:
                if isinstance(t, str) and t.strip():
                    tags.add(t.strip())
    v = it.get("category_schema")
    items = None
    if isinstance(v, str) and v.strip():
        try:
            items = _json.loads(v)
        except Exception:
            items = None
    elif isinstance(v, list):
        items = v
    if isinstance(items, list):
        for x in items:
            if isinstance(x, dict):
                n = x.get("name")
                if isinstance(n, str) and n.strip():
                    tags.add(n.strip())
            elif isinstance(x, str) and x.strip():
                tags.add(x.strip())
    return tags


def _fq_item_cat_ids(it):
    """列表项 -> App 分类 id 集合（category_schema 里的 category_id）。"""
    out = set()
    v = it.get("category_schema")
    items = None
    if isinstance(v, str) and v.strip():
        try:
            items = _json.loads(v)
        except Exception:
            items = None
    elif isinstance(v, list):
        items = v
    if isinstance(items, list):
        for x in items:
            if isinstance(x, dict):
                cid = x.get("category_id")
                try:
                    if cid is not None:
                        out.add(int(cid))
                except Exception:
                    pass
    return out


def _fq_match_genre(tags, genre, ids=None):
    """命中判定：先按 App 分类 id 精确判定，再退回标签全等。
    ids 为该条内容的 category_id 集合；genre 在 _FQ_GENRE_IDS 里有对应
    id 时**只认 id**（同名不同义、近似名都能分清），不再做子串包含：
    以前「都市」会把「都市爱情/都市脑洞/都市种田」都算命中，「悬疑」会
    命中「悬疑灵异/悬疑脑洞」，筛出来的内容与 App 分类页不一致。
    没有 App id 的分类（App 新增、本地还没学到）才按标签全等兜底。"""
    if not genre:
        return True
    want = _FQ_GENRE_IDS.get(genre)
    if want is not None:
        if ids and want in ids:
            return True
        # id 已知但这条内容没带 category_schema：只认同名标签，不做模糊包含
        return genre in tags
    if genre in tags:
        return True
    return False


def _fq_first_str(d, keys):
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _fq_pic(d, keys):
    u = _fq_first_str(d, keys)
    if not u:
        return ""
    if u.startswith("http"):
        return u
    if u.startswith("//"):
        return "https:" + u
    return "https://p3-reading-sign.fqnovelpic.com/" + u.lstrip("/")


def _fq_walk_items(node, kind, out, depth=0):
    """递归收集书籍项（book_id+book_name）或视频项（vid+title）。"""
    if depth > 6:
        return
    if isinstance(node, dict):
        if kind == "book":
            bid = node.get("book_id")
            name = node.get("book_name") or node.get("title")
            if bid and name and isinstance(name, str):
                out.append(node)
                return
        else:
            vid = node.get("vid") or node.get("video_id")
            title = node.get("title")
            if vid and title and isinstance(title, str):
                out.append(node)
                return
        for k in ("book_data", "video_data", "cell_data", "data", "items"):
            v = node.get(k)
            if isinstance(v, list):
                for it in v:
                    _fq_walk_items(it, kind, out, depth + 1)
    elif isinstance(node, list):
        for it in node:
            _fq_walk_items(it, kind, out, depth + 1)


def _fq_vod_from_book(it, kind):
    bid = str(it.get("book_id") or "")
    name = str(it.get("book_name") or it.get("title") or "")
    return {
        "vod_id": "%s:%s" % (kind, bid),
        "vod_name": name,
        "vod_pic": _fq_pic(it, ("thumb_url", "cover", "detail_page_thumb_url",
                                "expand_thumb_url", "audio_thumb_url_hd")),
        "vod_remarks": str(it.get("author") or it.get("category") or ""),
        "vod_content": str(it.get("abstract") or it.get("book_abstract_v2") or "")[:200],
    }


def _fq_vod_from_video(it, kind):
    sid = str(it.get("series_id") or it.get("vid") or "")
    return {
        "vod_id": "%s:%s" % (kind, sid),
        "vod_name": str(it.get("title") or ""),
        "vod_pic": _fq_pic(it, ("cover", "horiz_cover", "episode_cover", "series_cover")),
        "vod_remarks": ("%s集" % it.get("episode_cnt")) if it.get("episode_cnt") else "",
        "vod_content": "",
    }


def _fq_vod_list(items, kind):
    out = []
    seen = set()
    for it in items:
        if kind in _FQ_BOOK_KINDS:
            v = _fq_vod_from_book(it, kind)
        else:
            v = _fq_vod_from_video(it, kind)
        if not v["vod_id"] or v["vod_id"] in seen or not v["vod_name"]:
            continue
        seen.add(v["vod_id"])
        out.append(v)
    return out


def _fq_item_key(it, kind):
    """feed 项稳定 key（跨页去重用）。"""
    if kind in _FQ_VIDEO_KINDS:
        return "v:%s" % (it.get("series_id") or it.get("vid") or
                         it.get("video_id") or id(it))
    return "b:%s" % (it.get("book_id") or id(it))


class Spider(_BaseSpider):

    def __init__(self):
        self.box = None
        self.proxy = None
        self._tab_cells = {}   # kind -> (cell_id, ts)
        self._cell_lock = _threading.Lock()
        self._home_cache = None  # (list, ts)
        self._feed_cache = {}    # (kind, offset, sel) -> (items, has_more, next_offset, ts, ttl)
        self._feed_lock = _threading.Lock()
        self._cat_seen = {}      # kind -> set(已展示 vod_id)
        self._var_cache = {}     # sid -> (variants, ts)
        self._search_seen = {}   # (关键词, kind) -> set(已返回 vod_id)
        self._search_lock = _threading.Lock()
        # 书籍章节 id 顺序（book_id -> [item_id]），供播放页批量预取后续章节：
        # 上游正文配额按「设备·请求数」算（实测正好 100 次/设备），一次取 10 章
        # 才能让一台设备撑住 1000 章的顺序阅读。
        self._chap_ids = {}
        self._chap_lock = _threading.Lock()
        # 视频类（short/mdr）crt=1 顺序 walk 缓冲：并发请求会互相踩服务端
        # 会话游标，必须串行；缓冲累积后对壳按 20 条/页切片，支持跳页。
        self._feed_buf = {}      # kind -> [item...]（顺序累积）
        self._feed_buf_ids = {}  # kind -> set(key) 已入缓冲
        self._feed_buf_off = {}  # kind -> 下一个要 walk 的 offset
        self._feed_buf_hm = {}   # kind -> has_more
        self._feed_buf_ts = {}   # kind -> 最近 walk 时间
        self._feed_buf_sel = {}  # kind -> 当前 selector_item_id
        self._feed_buf_sels = {} # kind -> [待切换 selector 队列]
        self._feed_buf_stale = {}  # kind -> 当前 selector 内连续零新增页数
        self._feed_buf_swcnt = {}  # kind -> 已切换 selector 次数
        self._feed_served = {}     # kind -> 已服务到的缓冲索引（短页接续用）
        self._walk_locks = {}    # kind -> Lock（保证同类串行）
        self._walk_started = set()  # 已启动后台 walker 的 kind
        self._walk_threads = {}  # kind -> Thread（存活判断用）
        # 分类筛选（标签过滤）：(kind, genre) -> {items, ids, off, done, ts}
        self._genre_cache = {}
        self._genre_lock = _threading.RLock()
        # App 分类学习：kind -> [分类名]（按上游出现顺序），分类名 -> category_id
        self._learned_genres = {}
        self._learned_ids = {}
        self._learn_lock = _threading.Lock()
        self._learn_save_ts = 0.0
        self._learn_load()

    # ---------------- 基础 ----------------
    def getName(self):
        return "番茄TV"

    def init(self, extend=""):
        try:
            super().init(extend)
        except Exception:
            pass
        try:
            if self.box is None:
                self.box = FqBox()
        except Exception:
            self.box = None
        if self.proxy is None:
            self.proxy = _FqProxy()
            self.proxy.box = self.box
            self.proxy.start()
        # 预热设备注册：壳清缓存后设备须重新注册（约 2~5s），这里后台先起步，
        # 让首屏并发请求与注册并行，避免每个请求各自排队等注册
        try:
            box = self.box
            if box is not None:
                def _warm():
                    try:
                        box.up.store.get()
                    except Exception:
                        pass
                    # 正文设备池也先备好一台，否则用户点开第一章要等注册 3~4s
                    try:
                        box._cdev_get()
                    except Exception:
                        pass
                t = _threading.Thread(target=_warm)
                t.daemon = True
                t.start()
        except Exception:
            pass

    def destroy(self):
        try:
            if self.proxy and self.proxy.server:
                self.proxy.server.shutdown()
        except Exception:
            pass

    def _box(self):
        if self.box is None:
            self.init()
        return self.box

    # ---------------- 首页 ----------------
    def homeContent(self, filter):
        classes = []
        for kind in _FQ_HOME_ORDER:
            classes.append({"type_id": kind, "type_name": _FQ_TYPES[kind]["label"]})
        lst = []
        try:
            lst = self._home_list()
        except Exception:
            lst = []
        try:
            lst.append({"vod_id": "diag:self",
                        "vod_name": "★ 播放自检（播不了就点这里）",
                        "vod_pic": "", "vod_remarks": "诊断",
                        "vod_content": "点开看取流诊断：代理/设备/签名/档位逐项结论"})
        except Exception:
            pass
        return {"class": classes, "list": lst,
                "filters": _fq_filters(self._filters_extra())}

    def _feed_raw(self, kind, offset="0", sel="", deadline=None):
        """feed 原始项（带 2 分钟缓存，首页与分类页共用）。
        -> (items, has_more, next_offset)；has_more=None 表示瞬时失败（未缓存）。
        sel 为 selector_item_id（短剧切换内容源用）。
        deadline：绝对时间戳；深翻页等有预算的场景按剩余时间动态压缩
        单次请求超时，避免 3×设备重试×15s 拖穿整个页等待预算。"""
        cfg = _FQ_TYPES.get(kind)
        if not cfg:
            return [], False, ""
        fcfg = _FQ_FEED.get(kind) or {"crt": "2", "step": 20}
        ck = (kind, str(offset), sel or "")
        with self._feed_lock:
            ent = self._feed_cache.get(ck)
            if ent and _time.time() - ent[3] < ent[4]:
                return ent[0], ent[1], ent[2]
        box = self._box()
        items, has_more, next_off = [], None, ""
        if box is not None:
            cid = self._tab_cell(kind)
            if cid:
                for attempt in range(3):
                    now = _time.time()
                    if deadline is not None and now > deadline:
                        break
                    # 有预算时单次请求超时随剩余预算收缩（下限 3s），
                    # 最坏页等待压在 budget+3s，而非 3 设备重试×15s
                    kw = {}
                    if deadline is not None:
                        kw["timeout"] = max(3.0, min(15.0, deadline - now))
                    try:
                        if sel:
                            r = box.series_feed(cid, tab_type=cfg["tab"],
                                                offset=str(offset),
                                                client_req_type=fcfg["crt"],
                                                selector_item_id=sel, **kw)
                        else:
                            r = box.series_feed(cid, tab_type=cfg["tab"],
                                                offset=str(offset),
                                                client_req_type=fcfg["crt"], **kw)
                        d = r.get("data") or {}
                        found = []
                        _fq_walk_items(d.get("cell_view"),
                                       "video" if kind in _FQ_VIDEO_KINDS else "book",
                                       found)
                        items = found
                        self._learn_kind(kind, items)
                        hm = d.get("has_more")
                        if isinstance(hm, bool):
                            has_more = hm
                        no = d.get("next_offset")
                        if isinstance(no, int):
                            next_off = str(no)
                        self._collect_selectors(kind, d)
                    except Exception:
                        items = []
                    if items:
                        break               # 成功
                    if attempt < 2:
                        if deadline is not None and _time.time() + 0.8 > deadline:
                            break
                        _time.sleep(0.8)    # 空结果（含服务端误报末尾）退避重试
                # 失败/空结果不写缓存（可能是上游限流），允许后续重试；
                # 仅「服务端明确告知没有更多」时才缓存空结果，且短 TTL 自愈
                # （上游偶发误报 has_more=False，30 秒后自动恢复）。
                if not items and has_more is not False:
                    return [], None, ""
        with self._feed_lock:
            if len(self._feed_cache) > 60:
                self._feed_cache.clear()
            ttl = _FEED_TTL if items else 30
            self._feed_cache[ck] = (items, has_more if has_more is not None else False,
                                    next_off, _time.time(), ttl)
        return items, (has_more if has_more is not None else False), next_off

    def _collect_selectors(self, kind, data):
        """从 feed 响应里收集 selector_item_id，并入该 kind 的待切换队列。"""
        with self._feed_lock:
            q = self._feed_buf_sels.get(kind)
            if q is not None and len(q) >= 24:
                return
        try:
            txt = _json.dumps(data)
        except Exception:
            return
        vals = _re.findall(r'"selector_item_id"\s*:\s*"([^"]+)"', txt)
        if not vals:
            return
        with self._feed_lock:
            q = self._feed_buf_sels.setdefault(kind, [])
            have = set(q) | {self._feed_buf_sel.get(kind) or ""}
            for v in vals:
                if v and v not in have and len(q) < 24:
                    q.append(v)
                    have.add(v)

    # ---------------- 视频类顺序 walk 缓冲 ----------------
    def _walk_lock(self, kind):
        with self._feed_lock:
            lk = self._walk_locks.get(kind)
            if lk is None:
                lk = _threading.Lock()
                self._walk_locks[kind] = lk
            return lk

    def _feed_walk_one(self, kind, deadline=None):
        """串行拉取下一个上游页并追加进缓冲（锁内完成，防并发互踩游标）。
        当前 selector 连续零新增时自动切换到下一个内容源（offset 归零重走）。
        deadline：有预算的同步补拉时传入，超预算即放弃本次（返回短页，
        由后台 walker 继续补足）。"""
        fcfg = _FQ_FEED.get(kind) or {"crt": "2", "step": 20}
        step = int(fcfg.get("step") or 20)
        with self._walk_lock(kind):
            with self._feed_lock:
                off = self._feed_buf_off.get(kind, 0)
                sel = self._feed_buf_sel.get(kind, "")
                stale = self._feed_buf_stale.get(kind, 0)
            items, has_more, _no = self._feed_raw(kind, str(off), sel,
                                                  deadline=deadline)
            added = 0
            with self._feed_lock:
                buf = self._feed_buf.setdefault(kind, [])
                seen = self._feed_buf_ids.setdefault(kind, set())
                for it in items:
                    k = _fq_item_key(it, kind)
                    if k in seen:
                        continue
                    seen.add(k)
                    buf.append(it)
                    added += 1
                self._feed_buf_ts[kind] = _time.time()
                # 枯竭判定：同一 selector 探够深度且连续零新增、服务端仍称
                # 有更多 -> 换下一个内容源（off 归零重走）
                stale = 0 if added else stale + 1
                switched = False
                if (stale >= _FEED_STALE_MAX and has_more is not False
                        and off >= _FEED_SEL_MIN_OFF
                        and self._feed_buf_swcnt.get(kind, 0) < _FEED_SEL_MAX_SWITCH):
                    q = self._feed_buf_sels.get(kind) or []
                    while q:
                        nxt = q.pop(0)
                        # 跳过等价于当前默认源的项（初始 sel="" 即 hot 源）
                        if not nxt or nxt == sel:
                            continue
                        if not sel and nxt == "videoseries_hot_v2":
                            continue
                        self._feed_buf_sel[kind] = nxt
                        self._feed_buf_swcnt[kind] = \
                            self._feed_buf_swcnt.get(kind, 0) + 1
                        off = 0
                        switched = True
                        break
                    if switched:
                        stale = 0
                if not switched:
                    # 连续零新增时加速跨过重复区（服务端补批有固定 offset 边界）
                    off = off + (step * 3 if stale >= _FEED_STALE_MAX else step)
                self._feed_buf_off[kind] = off
                self._feed_buf_stale[kind] = stale
                self._feed_buf_hm[kind] = has_more
        return added, has_more

    def _feed_walk_ensure(self, kind, need, budget=_FEED_ENSURE_BUDGET):
        """确保缓冲至少 need 条。
        walker 存活时只等待让权（单管道全速，避免两方抢锁互相稀释）；
        walker 未运行/已退出时当前线程自己串行补拉（deadline 下沉到
        _feed_raw，单次请求超时随剩余预算收缩，最坏等待≈budget+3s）。
        has_more=None（瞬时失败/限流）退避重试；超预算返回短页，
        由 walker 后台补足（壳回翻该页即完整）。"""
        deadline = _time.time() + budget
        while True:
            with self._feed_lock:
                have = len(self._feed_buf.get(kind) or [])
                hm = self._feed_buf_hm.get(kind)
                off = self._feed_buf_off.get(kind, 0)
                wt = self._walk_threads.get(kind)
                walker_alive = bool(wt is not None and wt.is_alive())
            if have >= need or hm is False or off > 6000:
                return
            if _time.time() > deadline:
                return
            if walker_alive:
                _time.sleep(0.15)
                continue
            added, hm2 = self._feed_walk_one(kind, deadline=deadline)
            if hm2 is None and not added:
                if _time.time() > deadline:
                    return
                _time.sleep(1.0)   # 限流退避后由外层循环重试
                continue

    def _feed_walk_start(self, kind):
        """启动后台 walk 守护线程（一次性；填满 _FEED_BUF_MAX 或 has_more=False）。"""
        with self._feed_lock:
            if kind in self._walk_started:
                return
            self._walk_started.add(kind)
            # 短剧有 selector 内容源；枯竭切换用。兜底列表置顶，响应里
            # 收集到的值去重后追加（收集值可能含无效源，故排在兜底之后）。
            if kind == "short":
                q = self._feed_buf_sels.setdefault(kind, [])
                for v in reversed(_FQ_SELECTORS):
                    if v not in q:
                        q.insert(0, v)

        def _run():
            fails = 0
            try:
                while True:
                    with self._feed_lock:
                        have = len(self._feed_buf.get(kind) or [])
                        hm = self._feed_buf_hm.get(kind)
                        off = self._feed_buf_off.get(kind, 0)
                    if have >= _FEED_BUF_MAX or hm is False or off > 6000:
                        return
                    added, hm2 = self._feed_walk_one(kind)
                    if hm2 is None and not added:
                        fails += 1
                        if fails >= 10:
                            return
                        _time.sleep(1.0)   # 限流退避
                        continue
                    fails = 0
                    _time.sleep(0.15)   # 温和限速：别把上游配额全吃光
            except Exception:
                pass

        t = _threading.Thread(target=_run)
        t.daemon = True
        with self._feed_lock:
            self._walk_threads[kind] = t
        t.start()

    def _feed_page(self, kind, pg, need=None, start_walker=True, fast_first=True):
        """壳页 -> (vod_list, has_more)。
        视频类（crt=1）走顺序 walk 缓冲切 _FEED_PAGE 条；书籍类（crt=2）offset 页直取。
        need 可覆盖所需条数（首页只取少量，避免无谓串行等待）。
        start_walker=False 时只同步补拉不起后台线程（首页用：避免首页
        返回后 walker 持续吃上游配额，把用户随后的分类页请求挤到短页）。
        fast_first：分类首屏保底出货（不憋满 20 条），首页传 False 按 need 取满。"""
        fcfg = _FQ_FEED.get(kind) or {"crt": "2", "step": 20}
        step = int(fcfg.get("step") or 20)
        pg = pg if pg and pg > 0 else 1
        if fcfg.get("crt") != "1":
            items, has_more, _no = self._feed_raw(kind, str((pg - 1) * step))
            return _fq_vod_list(items, kind), (True if has_more is None else has_more)
        if need is None:
            need = pg * _FEED_PAGE
        if pg == 1 and fast_first:
            # 首屏：同样凑满 20 条，但等待上限 8s（旧 15s），超时按实际出货
            self._feed_walk_ensure(kind, need, budget=_FEED_ENSURE_FIRST_BUDGET)
        else:
            self._feed_walk_ensure(kind, need)
        if start_walker:
            self._feed_walk_start(kind)
        with self._feed_lock:
            buf = list(self._feed_buf.get(kind) or [])
            hm = self._feed_buf_hm.get(kind, True)
            served = self._feed_served.get(kind, 0)
        # 前进时若前几页是短页（walker 未补够），从已服务索引接续，
        # 避免短页边界把缓冲中间的条目永久跳过；回翻则按 pg 对齐。
        start = (pg - 1) * _FEED_PAGE
        if start > served:
            start = max(start, served)
        chunk = buf[start:start + _FEED_PAGE]
        if chunk:
            with self._feed_lock:
                self._feed_served[kind] = start + len(chunk)
        return _fq_vod_list(chunk, kind), hm

    def _home_list(self):
        if self._home_cache and _time.time() - self._home_cache[1] < _HOME_TTL:
            return self._home_cache[0]
        box = self._box()
        if box is None:
            return []
        plans = [("short", 12), ("novel", 10), ("manga", 10),
                 ("mdr", 8), ("audio", 8)]
        out = []

        def _fetch(plan):
            kind, n = plan
            try:
                lst, _hm = self._feed_page(kind, 1, need=n, start_walker=False,
                                           fast_first=False)
                return lst[:n]
            except Exception:
                return []

        try:
            from concurrent.futures import ThreadPoolExecutor as _TPE
            with _TPE(max_workers=len(plans)) as ex:
                results = list(ex.map(_fetch, plans))
        except Exception:
            results = [_fetch(p) for p in plans]
        for r in results:
            out.extend(r)
        self._home_cache = (out, _time.time())
        return out

    def homeVodContent(self, filter):
        try:
            return {"list": self._home_list(), "page": 1, "pagecount": 1,
                    "limit": 30, "total": 30}
        except Exception:
            return {"list": []}

    def _tab_cell(self, kind):
        """取该类型的首个 cell_id（内存 10 分钟 + 磁盘 6 小时缓存）。
        失败绝不写缓存：冷启动瞬措/限流时若把空 cid 缓存起来，分类会
        连续空 10 分钟（旧 bug：用户“第一次没内容、清后台重进几次才有”
        正是空 cid 被缓存，重进=新进程=缓存清空后才好）。"""
        cfg = _FQ_TYPES.get(kind)
        if not cfg:
            return ""
        with self._cell_lock:
            ent = self._tab_cells.get(kind)
            if ent and _time.time() - ent[1] < 600:
                return ent[0]
        now = _time.time()
        # 磁盘缓存（与设备缓存同目录）：清后台重进不再重拉 tab，
        # 首页/分类冷启动省去每类 1~2s 的 tab 请求
        cid = ""
        try:
            with open(_tabcell_cache_path(), "r", encoding="utf-8") as f:
                disk = _json.load(f)
            ent = disk.get(kind) if isinstance(disk, dict) else None
            if (isinstance(ent, list) and len(ent) == 2 and ent[0]
                    and now - float(ent[1]) < _TABCELL_TTL):
                cid = str(ent[0])
        except Exception:
            pass
        if cid:
            with self._cell_lock:
                self._tab_cells[kind] = (cid, now)
            return cid
        try:
            box = self._box()
            if box is not None:
                r = box.bookmall_tab(tab_type=cfg["tab"], bottom_tab_type=cfg["bottom"],
                                     client_req_type="3")
                for it in ((r.get("data") or {}).get("tab_item") or []):
                    if str(it.get("tab_type")) == cfg["tab"]:
                        cd = it.get("cell_data")
                        if isinstance(cd, list) and cd and isinstance(cd[0], dict):
                            v = cd[0].get("cell_id")
                            if v:
                                cid = str(v)
                        break
        except Exception:
            cid = ""
        if cid:                       # 仅成功才写缓存（内存+磁盘）
            with self._cell_lock:
                self._tab_cells[kind] = (cid, _time.time())
            _tabcell_save(kind, cid)
        return cid

    # ---------------- 分类 ----------------
    def categoryContent(self, tid, pg, filter, extend):
        try:
            pgn = int(pg) if pg else 1
        except Exception:
            pgn = 1
        if pgn < 1:
            pgn = 1
        kind = str(tid or "")
        if kind not in _FQ_TYPES:
            kind = "novel"
        genre = ""
        if isinstance(extend, dict):
            genre = str(extend.get("genre") or "").strip()
        elif isinstance(filter, dict):
            genre = str(filter.get("genre") or "").strip()
        lst, has_more = [], True
        if genre:
            try:
                lst, has_more = self._feed_page_genre(kind, pgn, genre)
            except Exception:
                lst, has_more = [], False
        else:
            try:
                lst, has_more = self._feed_page(kind, pgn)
            except Exception:
                lst = []
        pagecount = 999 if has_more is not False else pgn
        return {"list": lst, "page": pgn, "pagecount": pagecount,
                "limit": _FEED_PAGE, "total": 9999 if has_more is not False else (pgn - 1) * _FEED_PAGE + len(lst)}

    # ---------------- 分类筛选（与 App 分类对齐） ----------------
    def _learn_load(self):
        """启动时载入上次学到的 App 分类（磁盘缓存，失败忽略）。"""
        try:
            with open(_genres_cache_path(), "r", encoding="utf-8") as f:
                d = _json.load(f)
            if not isinstance(d, dict):
                return
            gen = d.get("genres") or {}
            ids = d.get("ids") or {}
            if isinstance(gen, dict):
                for k, v in gen.items():
                    if isinstance(v, list):
                        self._learned_genres[k] = [str(x) for x in v if x]
            if isinstance(ids, dict):
                for k, v in ids.items():
                    try:
                        self._learned_ids[str(k)] = int(v)
                    except Exception:
                        pass
                # 学到的 id 并入全局映射，_fq_match_genre 直接按 id 精确判定
                for k, v in self._learned_ids.items():
                    if k not in _FQ_GENRE_IDS:
                        _FQ_GENRE_IDS[k] = v
        except Exception:
            pass

    def _learn_save(self):
        try:
            with self._learn_lock:
                if _time.time() - self._learn_save_ts < 30:
                    return
                self._learn_save_ts = _time.time()
                payload = {"genres": self._learned_genres,
                           "ids": self._learned_ids}
            p = _genres_cache_path()
            tmp = p + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                _json.dump(payload, f, ensure_ascii=False)
            _os.replace(tmp, p)
        except Exception:
            pass

    def _learn_kind(self, kind, items):
        """把上游列表项的 category_schema（App 分类名 + category_id）学下来。"""
        if kind not in _FQ_TYPES or not items:
            return
        changed = False
        with self._learn_lock:
            have = self._learned_genres.setdefault(kind, [])
            for it in items:
                if not isinstance(it, dict):
                    continue
                for name, cid in _fq_item_cat_pairs(it):
                    # 只收 App 真分类（带 category_id），不把普通标签混进筛选表
                    if not name or not cid:
                        continue
                    if name not in have and len(have) < 80:
                        have.append(name)
                        changed = True
                    if cid:
                        if self._learned_ids.get(name) != cid:
                            self._learned_ids[name] = cid
                            changed = True
                        if name not in _FQ_GENRE_IDS:
                            _FQ_GENRE_IDS[name] = cid
        if changed:
            self._learn_save()

    def _filters_extra(self):
        try:
            with self._learn_lock:
                return {k: list(v) for k, v in self._learned_genres.items()}
        except Exception:
            return {}

    def _genre_state(self, kind, genre):
        key = (kind, genre)
        with self._feed_lock:
            st = self._genre_cache.get(key)
            if st is None or _time.time() - st["ts"] > _GENRE_TTL:
                st = {"items": [], "hit_keys": set(), "ids": set(),
                      "soff": "0", "s_done": False,   # 分类名搜索通道（App 分类页同款）
                      "foff": "0", "f_done": False,   # 推荐流补量通道（只收同分类）
                      "s_stale": 0, "f_stale": 0,
                      "ts": _time.time()}
                if len(self._genre_cache) > 48:
                    self._genre_cache.clear()
                self._genre_cache[key] = st
            return st

    def _genre_take(self, st, kind, genre, items, allow_loose=True):
        """把一批上游项并入缓冲，返回新增条数。

        分页缓冲 st["items"] 只收**真命中**（App category_id 命中，或没有
        App id 时同名标签）；非命中项单独进 st["loose"]（上限 80），只有该
        分类一条都凑不出时才拿来垫首屏。以前非命中项直接进分页缓冲，于是
        「都市」页里混着都市爱情/都市脑洞、「悬疑」页里混着悬疑灵异，与
        App 分类页对不上。"""
        added = 0
        self._learn_kind(kind, items)
        loose = st.setdefault("loose", [])
        for it in items or []:
            if not isinstance(it, dict):
                continue
            k = _fq_item_key(it, kind)
            if k in st["ids"]:
                continue
            tags = _fq_item_tags(it)
            ids = _fq_item_cat_ids(it)
            if not _fq_match_genre(tags, genre, ids):
                if allow_loose and len(loose) < 80:
                    st["ids"].add(k)
                    loose.append(it)
                continue
            st["ids"].add(k)
            st["items"].append(it)
            st["hit_keys"].add(k)
            added += 1
        return added

    def _genre_search_page(self, st, kind, genre, deadline):
        """通道一：按 App 分类名走上游搜索（App 分类 tile 点进去就是分类检索）。"""
        tab = _FQ_TYPES[kind].get("search")
        # 漫剧没有独立搜索 tab，App 里落在短剧搜索（11），与详情/播放同链路
        tab = str(tab or "11")
        is_video = kind in _FQ_VIDEO_KINDS
        box = self._box()
        if box is None:
            st["s_done"] = True
            return 0
        if deadline is not None and _time.time() > deadline:
            return 0
        try:
            r = box.search_reading(genre, offset=st["soff"], tab_type=tab)
        except Exception:
            st["s_done"] = True
            return 0
        items = []
        for t in (r.get("search_tabs") or []):
            data = t.get("data")
            if not isinstance(data, list):
                continue
            for cell in data:
                found = []
                _fq_walk_items(cell, "video" if is_video else "book", found, 0)
                items.extend(found)
        added = self._genre_take(st, kind, genre, items)
        try:
            st["soff"] = str(int(st["soff"]) + 10)
        except Exception:
            st["s_done"] = True
        # 检索是按关键词相关度排队，前几页常常没有该分类的内容；
        # 连续 3 页零新增才算检索到头，别刚翻一页就把分类判死。
        if not items or (not added and st["s_stale"] >= 2):
            st["s_done"] = True
        else:
            st["s_stale"] = 0 if added else st["s_stale"] + 1
        return added

    def _genre_feed_page(self, st, kind, genre, deadline):
        """通道二：推荐流顺扫，只收**同分类**的项（推荐流本身不分分类，
        这里只用来补真正的分类命中，不拿无关内容充数）。"""
        fcfg = _FQ_FEED.get(kind) or {"crt": "2", "step": 20}
        step = int(fcfg.get("step") or 20)
        is_video = fcfg.get("crt") == "1"
        off = st["foff"]
        try:
            if is_video:
                # 视频类 crt=1 的游标会被并发请求踩坏：与顺序 walk 共用锁
                with self._walk_lock(kind):
                    items, has_more, next_off = self._feed_raw(kind, off, "", deadline=deadline)
            else:
                items, has_more, next_off = self._feed_raw(kind, off, "", deadline=deadline)
        except Exception:
            st["f_done"] = True
            return 0
        if not items and has_more is None:
            st["f_done"] = True          # 瞬时失败/限流：本轮到此为止
            return 0
        added = self._genre_take(st, kind, genre, items, allow_loose=False)
        nxt = next_off or ""
        if not nxt:
            try:
                nxt = str(int(off) + step)
            except Exception:
                nxt = ""
        if not nxt or nxt == off:
            st["f_done"] = True
        else:
            st["foff"] = nxt
        if has_more is False:
            st["f_done"] = True
        # 整页零新增（推荐流被打散到重复区）：两页后收手
        st["f_stale"] = 0 if added else st["f_stale"] + 1
        if st["f_stale"] >= 2:
            st["f_done"] = True
        return added

    def _genre_scan(self, kind, genre, need, budget=_GENRE_SCAN_BUDGET):
        """按 App 分类凑页：先搜索通道，再推荐流补量；同 (分类, 频道) 只扫一次。"""
        st = self._genre_state(kind, genre)
        deadline = _time.time() + budget
        while len(st["items"]) < need:
            if _time.time() > deadline:
                break
            if not st["s_done"]:
                self._genre_search_page(st, kind, genre, deadline)
                continue
            if not st["f_done"]:
                self._genre_feed_page(st, kind, genre, deadline)
                continue
            break
        st["ts"] = _time.time()
        return st

    def _feed_page_genre(self, kind, pg, genre):
        """壳页 -> (vod_list, has_more)。
        缓冲只追加，按追加顺序分页（页间零重复）；首屏把同分类命中提到前面，
        保证第一眼看到的都是该分类的内容。"""
        need = pg * _FEED_PAGE
        with self._genre_lock:
            st = self._genre_scan(kind, genre, need)
            items = list(st["items"])
            hit_keys = set(st["hit_keys"])
            loose = list(st.get("loose") or [])
            done = bool(st["s_done"] and st["f_done"])
        start = (pg - 1) * _FEED_PAGE
        chunk = items[start:start + _FEED_PAGE]
        if not chunk and pg == 1 and loose:
            # 该分类一条都没命中：用同频道推荐流里没命中的项垫首屏，
            # 只垫第 1 页、只垫一次，避免壳出现白页（后面页不再混入）
            chunk = loose[:_FEED_PAGE]
        if not chunk:
            # 该分类还没扫出内容：让壳保留「还有下一页」，后台继续补
            return [], (not done)
        lst = _fq_vod_list(chunk, kind)
        has_more = (not done) or len(items) > start + len(chunk)
        return lst, has_more

    # ---------------- 详情 ----------------
    # ---------------- 取流自检（首页最后一条） ----------------
    def _diag_item(self):
        return {"list": [{
            "vod_id": "diag:self",
            "vod_name": "★ 播放自检",
            "vod_pic": "",
            "vod_content": self._diag_text(),
            "vod_play_from": "自检",
            "vod_play_url": "查看完整诊断$diagplay:self",
        }]}

    def _diag_pick_vid(self, box):
        """找一集可用于测试的短剧 vid（feed 里优先，其次详情第一集）。"""
        vid = ""
        try:
            items, _hm, _no = self._feed_raw("short", "0")
            for it in items or []:
                if not isinstance(it, dict):
                    continue
                for k in ("vid", "video_id", "item_id"):
                    v = it.get(k)
                    if v:
                        vid = str(v)
                        break
                if vid:
                    break
        except Exception:
            vid = ""
        if vid or box is None:
            return vid
        try:
            items, _hm, _no = self._feed_raw("short", "0")
            sid = ""
            for it in items or []:
                sid = str(it.get("series_id") or it.get("book_id") or "")
                if sid:
                    break
            if sid:
                d = box.video_detail(sid)
                vd = ((d.get("data") or {}).get("video_data")) or {}
                vl = vd.get("video_list") or []
                if isinstance(vl, dict):
                    vl = list(vl.values())
                if vl and isinstance(vl[0], dict):
                    vid = str(vl[0].get("vid") or vl[0].get("video_id") or "")
        except Exception:
            vid = ""
        return vid

    def _diag_text(self):
        """把「为什么播放不了」逐项写明白，用户截图就能定位。"""
        out = ["番茄阅读 · 取流自检（构建 2026-11-26）",
               "Python %s" % _sys.version.split()[0]]
        proxy = None
        try:
            proxy = self._proxy()
        except Exception as e:
            out.append("解密代理：启动异常 %s" % e)
        if proxy is not None:
            if proxy._started:
                out.append("解密代理：已启动 127.0.0.1:%s" % proxy.port)
            else:
                out.append("解密代理：未启动 —— 视频会全部黑屏")
        ident = None
        t0 = _time.time()
        try:
            ident = _v5_identity_get()
            out.append("匿名设备：注册成功（%.1fs）" % (_time.time() - t0))
        except Exception as e:
            out.append("匿名设备：注册失败 %s" % e)
        out.append("系统时间：%s" % _time.strftime("%Y-%m-%d %H:%M:%S"))
        try:
            off = _v5_sync_clock()
            out.append("服务器时间差：%+.1f 秒%s" % (
                off, "（已自动校准签名时间）" if abs(off) > 30 else ""))
        except Exception:
            pass
        if ident is not None:
            box = self._box()
            vid = self._diag_pick_vid(box)
            if not vid:
                out.append("取流测试：没找到测试剧集（首页 feed 为空）")
            else:
                t0 = _time.time()
                try:
                    model, _i = _v5_fetch_video_model(vid, ident, timeout=10)
                    rows = _v5_rows_of(model)
                    out.append("取流测试：成功（%.1fs，%d 条源）"
                               % (_time.time() - t0, len(rows)))
                    seen = []
                    for r in rows:
                        tag = "%s/%s" % (r.get("name") or "?", r.get("codec") or "?")
                        if tag not in seen:
                            seen.append(tag)
                    out.append("   档位：" + "  ".join(seen))
                    if not any(int(r.get("pixels") or 0) >= 2160 for r in rows):
                        out.append("   （该剧上游未下发 2160，所以没有 4K 线路）")
                except Exception as e:
                    out.append("取流测试：失败 %s" % e)
                    out.append("   上游最近返回：%s"
                               % (_v5_guard.get("last") or "无"))
        out += ["",
                "取流失败时的排查顺序：",
                "1) 系统时间与北京时间差 > 5 分钟，签名会被上游拒绝；",
                "2) 网络要能直连 fqnovel.com / snssdk.com（部分宽带 DNS 污染）；",
                "3) 「解密代理未启动」= 端口被占，重启壳再试。"]
        return "\n".join(out)

    def detailContent(self, ids):
        try:
            return self._detail(ids)
        except Exception as e:
            vid = str(ids[0]) if isinstance(ids, list) and ids else str(ids or "")
            return {"list": [{
                "vod_id": vid, "vod_name": "【解析异常】", "vod_pic": "",
                "vod_content": ("%s" % e)[:300],
                "vod_play_from": "番茄TV", "vod_play_url": "异常",
            }]}

    def _detail(self, ids):
        if isinstance(ids, list):
            ids = ids[0] if ids else ""
        raw = str(ids or "")
        if raw.startswith("diag:"):
            return self._diag_item()
        if ":" in raw:
            kind, bid = raw.split(":", 1)
        else:
            kind, bid = "short", raw
        kind = kind if kind in _FQ_TYPES else "short"
        bid = (bid or "").strip()
        if not bid:
            return {"list": [{
                "vod_id": raw, "vod_name": "【参数错误】", "vod_pic": "",
                "vod_content": "id 不能为空", "vod_play_from": "番茄TV",
                "vod_play_url": "无",
            }]}
        box = self._box()
        if box is None:
            return {"list": []}
        cfg = _FQ_TYPES[kind]

        if kind in _FQ_VIDEO_KINDS:
            return self._detail_video(box, bid, kind, cfg)
        return self._detail_book(box, bid, kind, cfg)

    def _detail_book(self, box, bid, kind, cfg):
        info = {}
        try:
            d = box.book_detail_legacy(bid)
            info = (d.get("data") or {}) if isinstance(d, dict) else {}
        except Exception:
            info = {}
        name = str(info.get("book_name") or "")
        if not name:
            name = bid
        cover = _fq_pic(info, ("thumb_url", "cover", "detail_page_thumb_url"))
        abstract = str(info.get("abstract") or "")
        author = str(info.get("author") or "")
        category = str(info.get("category") or info.get("tags") or "")
        remarks = str(info.get("score") or "")
        status = str(info.get("creation_status") or "")
        if status == "0":
            remarks = (remarks + " 连载中").strip()
        elif status == "1":
            remarks = (remarks + " 已完结").strip()

        # 章节目录
        chapters = []
        try:
            d = box.directory_reading(bid)
            data = (d.get("data") or {}) if isinstance(d, dict) else {}
            for key in ("item_data_list", "item_list"):
                v = data.get(key)
                if isinstance(v, list) and v:
                    chapters = v
                    break
        except Exception:
            chapters = []

        urls = []
        read_urls = []
        web_urls = []
        chap_ids = []
        # 版权页/扉页/封面/目录这类“章节”只有十几字，点开等于空白，
        # 直接不进选集（正文页本来也没法读）。漫画/听书不动。
        _skip_titles = ("封面", "扉页", "版权信息", "版权信息页", "版权页", "目录", "书名页")
        for ch in chapters:
            if not isinstance(ch, dict):
                continue
            item_id = ch.get("item_id")
            if not item_id:
                continue
            # 上游章节名里会出现 "00#片花" 这种带 # 的标题（听书第一章常见），
            # 而 # 是 TVBox 的「集数分隔符」、$ 是「标题/地址分隔符」：
            # 不洗掉会把一章劈成两章，第一集变成 "00" 直接播放失败。
            title = _re.sub(r"[#$]", " ", str(ch.get("title") or "")).strip()
            if kind not in ("manga", "audio") and title.strip() in _skip_titles:
                continue
            chap_ids.append(str(item_id))
            if kind == "manga":
                # 带上书号 + 章节序号：播放时用批量接口顺带预取后续几章，
                # 漫画一章一次请求，单设备 100 次的配额靠预取放大 8~10 倍。
                pid = "manga:%s@@full@@%s@@%d" % (item_id, bid, len(urls))
                # 第二条线路：本地网页画廊。部分手机壳没有图片播放器，
                # pics:// 会黑屏，这条用 WebView 打开就能上下滚动看。
                web_urls.append("%s$mangaw:%s@@full@@%s@@%d"
                                % (title or "章节", item_id, bid, len(urls)))
            elif kind == "audio":
                pid = "audio:%s@@%s" % (bid, item_id)
            else:
                pid = "novel:%s@@%s@@%s" % (bid, item_id, title)
                # 第二条线路：同一章的官方 TTS 朗读（m4a，走本地代理）。
                # 部分壳（影视仓/TVBox 原版）不认 novel://，正文页点了没反应，
                # 但一定能播音频——给个“听这本书”的兜底，不至于整本书都打不开。
                read_urls.append("%s$read:%s@@%s" % (title or "章节", bid, item_id))
            urls.append("%s$%s" % (title or "章节", pid))

        if read_urls and kind not in ("manga", "audio"):
            play_from = "%s$$$%s·朗读" % (cfg["from"], cfg["label"])
            play_url = "#".join(urls) + "$$$" + "#".join(read_urls)
        elif web_urls and kind == "manga":
            play_from = "%s$$$%s·网页" % (cfg["from"], cfg["label"])
            play_url = "#".join(urls) + "$$$" + "#".join(web_urls)
        else:
            play_from = cfg["from"]
            play_url = "#".join(urls)

        if chap_ids:
            try:
                with self._chap_lock:
                    self._chap_ids[bid] = (chap_ids, _time.time())
                    if len(self._chap_ids) > 40:      # 只留最近 40 本
                        old = sorted(self._chap_ids.items(), key=lambda kv: kv[1][1])
                        for k, _v in old[:len(self._chap_ids) - 40]:
                            self._chap_ids.pop(k, None)
            except Exception:
                pass

        if not urls:
            return {"list": [{
                "vod_id": "%s:%s" % (kind, bid), "vod_name": name,
                "vod_pic": cover, "vod_content": abstract[:300],
                "vod_play_from": cfg["from"], "vod_play_url": "暂无章节",
            }]}

        return {"list": [{
            "vod_id": "%s:%s" % (kind, bid),
            "vod_name": name,
            "vod_pic": cover,
            "type_name": cfg["label"],
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": remarks,
            "vod_actor": author,
            "vod_director": author,
            "vod_content": abstract[:500],
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }]}

    @staticmethod
    def _quality_rank(v):
        """档位名 -> 短边像素（4K=2160、2K=1440，其它取第一组数字）。"""
        n = str(v.get("name") or "").upper()
        px = _v5_px(n)
        if px:
            return px
        m = _re.search(r"(\d+)", n)
        return int(m.group(1)) if m else 0

    def _video_variants(self, vids):
        """剧集清晰度阶梯（5 分钟缓存）-> [{"name","width","height","url","key_hex"}]
        按 App 档位名（4K/1080P/720P/540P/480P/360P）去重、画质降序。
        App 的线路列表是「该剧支持的档位」，不是「某一集碰巧有的档位」，
        所以首集档位不全时补采第 2 集/中间集/最后一集，保证线路表与 App 一致；
        只要还没见到 4K（2160），就一直探到最后一集，不能「首集满 4 档就收工」
        ——那样会把后面几集拥有的 4K 档整条漏掉。"""
        if isinstance(vids, str):
            vids = [vids]
        vids = [str(v) for v in (vids or []) if v]
        if not vids:
            return []
        ck = vids[0]
        with self._feed_lock:
            ent = self._var_cache.get(ck)
            if ent:
                ttl = ent[2] if len(ent) > 2 else _VAR_TTL
                if _time.time() - ent[1] < ttl:
                    return ent[0]
        box = self._box()
        rows = {}
        probes = []
        mid = vids[len(vids) // 2] if vids else ""
        q1 = vids[len(vids) // 4] if len(vids) > 3 else ""
        for v in (vids[0], vids[1] if len(vids) > 1 else "", mid, q1, vids[-1]):
            if v and v not in probes:
                probes.append(v)
        deadline = _time.time() + 15.0     # 详情页不能被取流拖死
        has4k = False
        for i, vid in enumerate(probes[:5]):
            if box is None or _time.time() > deadline:
                break
            try:
                _u, _k, vs = box.resolve_video(vid, stream=True, timeout=8,
                                               deadline=deadline)
            except Exception:
                vs = []
            for v in vs or []:
                if not isinstance(v, dict) or not v.get("url") or not v.get("name"):
                    continue
                name = str(v["name"]).strip()
                if int(v.get("pixels") or 0) >= 2160 or _v5_px(name) >= 2160:
                    has4k = True
                if name and name not in rows:
                    rows[name] = v
            if has4k:
                break                     # 已经有 4K 档，够 App 全档位了
            if len(rows) >= 6:
                break
            if i >= 1 and not rows:
                break             # 两集都拿不到流：上游取流通道不通，别再等
        variants = sorted(rows.values(),
                          key=lambda v: (int(v.get("pixels") or 0),
                                         self._quality_rank(v)), reverse=True)
        with self._feed_lock:
            if len(self._var_cache) > 60:
                self._var_cache.clear()
            # 空结果只缓存 20 秒：一次上游空包不能让详情页 5 分钟内都只剩
            # 一条「番茄看剧」，那样用户点开就是「没有清晰度线路」
            ttl = _VAR_TTL if variants else 20
            self._var_cache[ck] = (variants, _time.time(), ttl)
        return variants

    def _detail_video(self, box, sid, kind, cfg):
        info = {}
        episodes = []
        try:
            d = box.video_detail(sid)
            vd = ((d.get("data") or {}).get("video_data")) or {}
            info = vd if isinstance(vd, dict) else {}
            vl = info.get("video_list")
            if isinstance(vl, list):
                episodes = vl
            elif isinstance(vl, dict):
                episodes = [v for v in vl.values() if isinstance(v, dict)]
        except Exception:
            episodes = []
        name = str(info.get("series_title") or info.get("title") or sid)
        cover = _fq_pic(info, ("series_cover", "cover"))
        abstract = str(info.get("abstract") or "")
        cnt = info.get("episode_cnt") or len(episodes)
        remarks = ("%s集" % cnt) if cnt else ""

        vids = []
        for ep in episodes:
            if not isinstance(ep, dict):
                continue
            vid = ep.get("vid") or ep.get("video_id")
            if not vid:
                continue
            idx = ep.get("vid_index")
            try:
                idx = int(idx)
            except Exception:
                idx = len(vids) + 1
            vids.append((idx, str(vid)))
        if not vids:
            return {"list": [{
                "vod_id": "%s:%s" % (kind, sid), "vod_name": name,
                "vod_pic": cover, "vod_content": abstract[:300],
                "vod_play_from": cfg["from"],
                "vod_play_url": "暂无剧集（上游未返回剧集信息，稍后重试）",
            }]}

        # 清晰度多线路（红果/App 同款）：线路名 = App 档位名，集 id 带 |档位名
        try:
            variants = self._video_variants([vid for _idx, vid in vids])
        except Exception:
            variants = []
        sources = []
        if variants:
            for v in variants:
                qname = v.get("name") or ""
                if not qname:
                    continue
                eps = ["第%s集$video:%s|%s" % (idx, vid, qname)
                       for idx, vid in vids]
                sources.append({"name": qname, "episodes": "#".join(eps)})
        if not sources:
            eps = ["第%s集$video:%s" % (idx, vid) for idx, vid in vids]
            sources = [{"name": cfg["from"], "episodes": "#".join(eps)}]
        return {"list": [{
            "vod_id": "%s:%s" % (kind, sid),
            "vod_name": name,
            "vod_pic": cover,
            "type_name": cfg["label"],
            "vod_year": "",
            "vod_area": "",
            "vod_remarks": remarks,
            "vod_actor": "",
            "vod_director": "",
            "vod_content": abstract[:500],
            "vod_play_from": "$$$".join(s["name"] for s in sources),
            "vod_play_url": "$$$".join(s["episodes"] for s in sources),
        }]}

    # ---------------- 搜索 ----------------
    def _search_seen_set(self, ck):
        with self._search_lock:
            s = self._search_seen.get(ck)
            if s is None:
                if len(self._search_seen) > 24:
                    self._search_seen.clear()
                s = set()
                self._search_seen[ck] = s
            return s

    def searchContent(self, key, quick, pg="1"):
        try:
            pgn = int(pg) if pg else 1
        except Exception:
            pgn = 1
        wd = str(key or "").strip()
        if not wd:
            return {"list": [], "page": pgn, "pagecount": 0, "limit": 20, "total": 0}
        box = self._box()
        out = []
        if box is not None:
            # 漫剧无独立搜索 tab（上游 9 个 tab 里没有 24），但 tab=11 的视频搜索
            # 能搜到漫剧，且与短剧共用详情/播放链路，故统一按 short 处理。
            plans = [("3", "novel"), ("11", "short"), ("8", "manga"), ("2", "audio")]
            for tab, kind in plans:
                try:
                    r = box.search_reading(wd, offset=str((pgn - 1) * 10),
                                           tab_type=tab)
                    items = []
                    for t in (r.get("search_tabs") or []):
                        data = t.get("data")
                        if not isinstance(data, list):
                            continue
                        for cell in data:
                            found = []
                            _fq_walk_items(cell, "book" if kind != "short" else "video",
                                           found, 0)
                            if found:
                                items.append(found[0])
                    # 页间去重（服务端游标跨页偶发 1 条重复）+ 每类配额
                    seen = self._search_seen_set((wd, kind))
                    if pgn <= 1:
                        seen.clear()
                    kept = []
                    for v in _fq_vod_list(items, kind):
                        if v["vod_id"] in seen:
                            continue
                        seen.add(v["vod_id"])
                        kept.append(v)
                        if len(kept) >= _SEARCH_PER_KIND:
                            break
                    out.extend(kept)
                except Exception:
                    continue
        return {"list": out[:60], "page": pgn,
                "pagecount": 999 if out else 0, "limit": 20,
                "total": 9999 if out else 0}

    def searchContentPage(self, key, quick, pg="1"):
        return self.searchContent(key, quick, pg)

    # ---------------- 播放 ----------------
    def playerContent(self, flag, id, vipFlags):
        try:
            return self._player(flag, id, vipFlags)
        except Exception as e:
            import traceback
            tb = traceback.format_exc().strip().split("\n")
            msg = "【异常】%s: %s\n%s" % (type(e).__name__, str(e)[:100],
                                         "\n".join(tb[-3:]))
            payload = _json.dumps({"title": "错误", "content": msg}, ensure_ascii=False)
            return {"parse": 0, "url": "novel://" + payload, "header": "", "jx": 0}

    def _proxy(self):
        if self.proxy is None:
            self.init()
        if self.proxy is not None and not self.proxy._started:
            # 端口偶尔绑定失败（壳重启/端口未释放），这里重试一次，
            # 否则漫画会一直提示「解密代理未启动」。
            try:
                self.proxy.box = self.box
                self.proxy.start()
            except Exception:
                pass
        return self.proxy

    def _player(self, flag, id, vipFlags):
        raw = str(id or "")
        # 兼容两种调用：TVBox 传 "video:xxx|q"，部分壳传整条 "第1集$video:xxx|q"
        if "$" in raw:
            _head, tail = raw.rsplit("$", 1)
            if tail.startswith(("video:", "novel:", "mangaw:", "manga:", "audio:")):
                raw = tail
        if raw.startswith("diagplay:"):
            return self._fail_screen("取流自检", self._diag_text())
        if raw.startswith("novel:"):
            return self._play_novel(raw[6:])
        if raw.startswith("read:"):
            return self._play_read(raw[5:])
        if raw.startswith("mangaw:"):
            return self._play_manga_web(raw[7:])
        if raw.startswith("manga:"):
            return self._play_manga(raw[6:])
        if raw.startswith("audio:"):
            return self._play_audio(raw[6:])
        if raw.startswith("video:"):
            return self._play_video(raw[6:])
        # 兜底：按 flag 猜
        f = str(flag or "")
        if "小说" in f:
            return self._play_novel(raw)
        if "漫画" in f or "漫剧" in f:
            return self._play_manga(raw)
        if "听书" in f:
            return self._play_audio(raw)
        return self._play_video(raw)

    def _chapter_neighbors(self, book_id, item_id, n=9):
        """同书本章之后的 n 章 id（批量预取用）；不知道顺序就返回空。"""
        try:
            with self._chap_lock:
                ent = self._chap_ids.get(str(book_id))
            if not ent:
                return []
            ids = ent[0]
            iid = str(item_id)
            if iid not in ids:
                return []
            i = ids.index(iid)
            return ids[i + 1:i + 1 + n]
        except Exception:
            return []

    def _play_novel(self, payload):
        parts = payload.split("@@")
        book_id = parts[0] if parts else ""
        item_id = parts[1] if len(parts) > 1 else ""
        title = parts[2] if len(parts) > 2 else ""
        if not book_id or not item_id:
            return {"parse": 0, "url": "novel://" + _json.dumps(
                {"title": "错误", "content": "参数不完整"}, ensure_ascii=False)}
        box = self._box()
        text = ""
        reason = ""
        if box is not None:
            try:
                extra = self._chapter_neighbors(book_id, item_id)
                text, reason = box.novel_chapter_ex(book_id, item_id, extra_ids=extra)
            except Exception:
                text, reason = "", "error"
        if not text:
            text = {
                "locked": "本章为会员/付费章节，无法免费阅读，请选择前面的免费章节。",
                "empty": "上游没有返回这一章的正文（可能是版权页/目录页），请换一章。",
                "key": "解密失败，已自动更换设备重试，请再点一次本章。",
                "block": "上游限流，请稍后重试（已自动切换设备）。",
                "error": "正文获取失败，请重试。",
            }.get(reason, "正文获取失败，请重试。")
        body = _json.dumps({"title": title or "章节", "content": text}, ensure_ascii=False)
        return {"parse": 0, "url": "novel://" + body, "header": "", "jx": 0}

    @staticmethod
    def _manga_args(payload):
        """manga/mangaw 的 payload：item@@api@@bid@@idx"""
        parts = str(payload or "").split("@@")
        item_id = parts[0] if parts else ""
        api_type = parts[1] if len(parts) > 1 and parts[1] else "full"
        bid = parts[2] if len(parts) > 2 else ""
        idx = -1
        if len(parts) > 3:
            try:
                idx = int(parts[3])
            except Exception:
                idx = -1
        return item_id, api_type, bid, idx

    def _manga_prefetch_ids(self, bid, idx):
        """同一本书后续 8 章的 item_id（批量预取用）。"""
        if not bid or idx < 0:
            return []
        try:
            with self._chap_lock:
                ent = self._chap_ids.get(bid)
            ids = ent[0] if ent else []
            if ids and idx + 1 < len(ids):
                return ids[idx + 1:idx + 1 + 8]
        except Exception:
            pass
        return []

    def _play_manga(self, payload):
        item_id, api_type, bid, idx = self._manga_args(payload)
        box = self._box()
        proxy = self._proxy()
        if not box or not item_id:
            return self._play_empty()
        # 顺带用批量接口把后面 8 章正文一起取回来（只落密文，不占额外请求），
        # 漫画一章一次请求，单设备 100 次配额因此能看上百章。
        extra = self._manga_prefetch_ids(bid, idx)
        try:
            ch = box.manga_chapter(item_id, api_type, extra_ids=extra)
        except Exception:
            return self._play_empty()
        pic_urls = ch.get("pic_urls") or []
        key_hex = ch.get("encrypt_key") or ""
        if not pic_urls:
            reason = str(ch.get("reason") or "")
            if reason in ("locked", "empty", "block"):
                msg = {
                    "locked": "本章为会员/付费章节，暂无法阅读。",
                    "empty": "本章暂无图片（可能已下架或需要登录）。",
                    "block": "上游限流，请稍后重试（已自动切换设备）。",
                }.get(reason, "本章内容获取失败，请重试。")
                return {"parse": 0, "url": "novel://" + _json.dumps(
                    {"title": "漫画", "content": msg}, ensure_ascii=False),
                    "header": "", "jx": 0}
            return self._play_empty()
        if proxy and proxy._started and key_hex:
            imgs = [proxy.img_url(u, key_hex) for u in pic_urls]
            try:
                proxy.preload_images([(u, key_hex) for u in pic_urls])
            except Exception:
                pass
        elif key_hex:
            # 图片是 AES-GCM 密文，没有本地代理就解不出来：直接给原始 URL
            # 只会得到一堆乱码/黑图，改成明确提示
            return {"parse": 0, "url": "novel://" + _json.dumps(
                {"title": "漫画", "content": "本地解密代理未启动，暂时无法显示图片，请重启应用。"},
                ensure_ascii=False), "header": "", "jx": 0}
        else:
            imgs = pic_urls
        return {
            "parse": 0, "playUrl": "", "url": "pics://" + "&&".join(imgs),
            "header": _json.dumps({"User-Agent": UA_WINDOWS_BROWSER}), "jx": 0,
        }

    def _play_manga_web(self, payload):
        """漫画网页模式：本地 HTML 画廊，壳用 WebView 打开即可上下滚动看整章。
        给没有图片播放器的手机壳兜底（它们遇到 pics:// 直接黑屏/超时）。"""
        item_id, api_type, bid, idx = self._manga_args(payload)
        box = self._box()
        proxy = self._proxy()
        if not box or not item_id or proxy is None or not proxy._started:
            return self._play_empty()
        extra = self._manga_prefetch_ids(bid, idx)
        try:
            ch = box.manga_chapter(item_id, api_type, extra_ids=extra)
        except Exception:
            return self._play_empty()
        pic_urls = ch.get("pic_urls") or []
        key_hex = ch.get("encrypt_key") or ""
        if not pic_urls:
            return self._play_empty()
        imgs = [proxy.img_url(u, key_hex) for u in pic_urls] if key_hex else list(pic_urls)
        title = ("第 %d 话" % (idx + 1)) if idx >= 0 else "漫画"
        return {"parse": 1, "playUrl": "", "url": proxy.comic_url(title, imgs),
                "header": "", "jx": 1}

    def _play_read(self, payload):
        """小说章节的官方 TTS 朗读线路（m4a，经本地代理解密/转发）。
        给不支持 novel:// 的壳兜底：至少能把整本书听下去。"""
        parts = payload.split("@@")
        book_id = parts[0] if parts else ""
        item_id = parts[1] if len(parts) > 1 else ""
        box = self._box()
        proxy = self._proxy()
        if not box or not item_id or not proxy or not proxy._started:
            return self._play_empty()
        url = key_hex = None
        for tone in ("1", "2", "4"):
            try:
                url, key_hex = box.audio_chapter_stream(book_id, item_id, tone)
            except Exception:
                url, key_hex = None, None
            if url:
                break
        if not url:
            if book_id:
                try:
                    url, key_hex = box.audio_chapter_stream(book_id, item_id)
                except Exception:
                    url, key_hex = None, None
        if not url:
            return self._play_empty()
        return {"parse": 0, "playUrl": "", "url": proxy.stream_url(url, key_hex or ""),
                "header": _json.dumps({"User-Agent": UA_WINDOWS_BROWSER}), "jx": 0}

    def _play_audio(self, payload):
        parts = payload.split("@@")
        book_id = parts[0] if parts else ""
        item_id = parts[1] if len(parts) > 1 else ""
        box = self._box()
        proxy = self._proxy()
        if not box or not book_id or not item_id or not proxy or not proxy._started:
            return self._play_empty()
        url, key_hex = "", ""
        # 上游 playinfo 偶发 HTTP 200 空包（限流/瞬时抖动）：换设备重试两次。
        # 旧实现拿一次不到就返回空 url，壳里表现就是「这本书点了没反应」。
        for attempt in range(3):
            try:
                url, key_hex = box.audio_chapter_stream(book_id, item_id)
            except Exception:
                url, key_hex = "", ""
            if url:
                break
            if attempt < 2:
                try:
                    box.store.invalidate()
                except Exception:
                    pass
                _time.sleep(0.4)
        if not url:
            return self._play_empty()
        return {"parse": 0, "playUrl": "", "url": proxy.stream_url(url, key_hex or ""),
                "header": _json.dumps({"User-Agent": UA_WINDOWS_BROWSER}), "jx": 0}

    def _play_video(self, vid):
        proxy = self._proxy()
        if not vid:
            return self._play_empty()
        if not proxy or not proxy._started:
            return self._fail_screen(
                "本地解密代理没有启动（端口被占用或线程未起来）。",
                "视频走 127.0.0.1 代理取流解密，代理起不来会整片黑屏。")
        q = ""
        if "|" in vid:
            vid, q = vid.split("|", 1)
            vid = vid.strip()
            q = q.strip()
        # 先同步预热一次：取不到就明确告诉用户原因，而不是给一个必然 404
        # 的地址让播放器静默黑屏（这正是「全都播放不了」时最难查的地方）。
        ok, err = proxy.warm(vid, q, timeout=3.5)
        if not ok:
            return self._fail_screen("该集取流失败。", err)
        return {"parse": 0, "playUrl": "", "url": proxy.play_url(vid, q),
                "header": _json.dumps({"User-Agent": UA_WINDOWS_BROWSER}), "jx": 0}

    @staticmethod
    def _fail_screen(title, detail):
        body = _json.dumps({"title": title, "content": detail or ""},
                           ensure_ascii=False)
        return {"parse": 0, "playUrl": "", "url": "novel://" + body,
                "header": "", "jx": 0}

    @staticmethod
    def _play_empty():
        return {"parse": 1, "playUrl": "", "url": "", "header": "", "jx": 0}

    def localProxy(self, params):
        return {"url": ""}


# ===========================================================================
# Part 4 — v5 取流：客户端 v04.10.03 packet 签名（x-khronos / x-helios / x-medusa）
# ===========================================================================
# 2026-11-26 起上游只认这一套：query/body/身份三元组绑定的 medusa packet。
# 旧的手工移植（v04.06.04 字段集 + 自造 hashF13）一律 HTTP 200 空包，表现就是
# 「所有线路都点不动、只有一条番茄看剧」。本段按客户端 packet 逐字节复刻：
#   SM3(query) -> selector(=12 的 SHA 分支) -> profile proto -> zi/xi 流封包
#   -> extract -> 私有 cipher(4 组 S 盒/profile) -> embed
# 与参考实现的 x-medusa 输出逐字节一致（同 query/body/ts/身份）。
import base64
import gzip
import hashlib
import json
import os
import struct
import threading
import time
import uuid
import zlib

V5_M32 = 0xFFFFFFFF
V5_MASK64 = 0xFFFFFFFFFFFFFFFF

V5_MAGIC16 = bytes.fromhex("2d4b4fca49750d433fb5ae2c226dcc56")
V5_PROFILE_ID = b"646637794"
V5_SDK_VERSION = "v04.10.03-ml-android"
V5_MATERIAL = base64.b64decode("sjwqRwog0QXcP4xEOPgnLtRtbIn/3N7dUQhpjSbpSJ0=")
V5_KDF_SEED = 539167016

# x-medusa 的私有分组加密 profile（客户端 4 组 S 盒 / 置换，按 khronos&3 选）
# 数据取自客户端 .so 的 4 个查表（256 字节全排列）+ 原始写状态推导出的置换向量。
_V5_CIPHER_PROFILES = [
    # profile 0  entry=0x2b2b7c  scalar=0xbbb5de72
    {"box": bytes.fromhex(
        "53290fe9e51f316f90f74a7e034d367784ab49237cd0135cdc632c322fd3be0e"
        "2624a417ecd9151a7ff64f60730a87f9445ec6ada2f865d22b696c4188f24c0d"
        "f37b75510b939f6bc2fe6883e68bc8c722181ba0bdb08c9871b50c9a16b46eea"
        "8eed20ba4b8a14e0fcf1468dbbef05a93e5a9d7dcf06898635c1fd99f5de287a"
        "80c594daaab19b6279fbd75070cb52eb2555c456e39e7839853874e2f0013ac0"
        "b64742d8ca10e4b79c955de8b843ce4ed464a6a72ed508091c92e7b3eedd1e1d"
        "d12afac321618fa3d65f9167c982f43d66a53c6a1997585b346dbf9672ff37cd"
        "bc073b2dae11453304df00815476b2a13fccdb30b957a8acafe1274002485912"),
     "scalar": 0xbbb5de72, "perm": [2, 0, 3, 1],
     "shift": [8, 13, 6, 7, 0, 5, 10, 3, 12, 9, 2, 11, 4, 1, 14, 15],
     "mid": [2, 0, 3, 1]},
    # profile 1  entry=0x2b2c28  scalar=0xd4638d5b
    {"box": bytes.fromhex(
        "38922563e36406d37a24100b7902a028044e218453c2a399199c9d13dc40c55b"
        "a67e502273850ebdc1a2e2188b8f2d9e3cb909b8c46a2a9f4a6dd93007eafa65"
        "b7b3a881aa908cc74f0ad76bbbb58617c37012ca05a469fd44e62eecf1e4272c"
        "e860c0ae5eadf99b20d8f0234174006f3f110d7657d01645d4eff8f71471cbfe"
        "1cb2f52648727bf3c9de55153e031b4d61757db63dbf7782eeafe9018a889136"
        "2fb14759ac32bab03b349aeb5a377c5156be4c8dfbe13a684bda39cf836697c8"
        "94545fe0f2491acea9fc6252f4ff1e0fe72bd2df6e67a7f635e5bcc6d1a5dd95"
        "1d89960887a18eb40c785cdb1f80ed42299333ab98cdd67f316cd54346585dcc"),
     "scalar": 0xd4638d5b, "perm": [1, 3, 2, 0],
     "shift": [4, 9, 2, 11, 12, 1, 6, 7, 8, 5, 14, 3, 0, 13, 10, 15],
     "mid": [1, 3, 2, 0]},
    # profile 2  entry=0x2b2cb0  scalar=0x92a5f73b
    {"box": bytes.fromhex(
        "d759fb722789b08807cc0fda293f7e5e1819bb0353517020b31d3d00374952be"
        "a2c421e862040a9ec892a05b266b7a0d0cc316f483b81af39715657ffe32ad8d"
        "e0c13077646035236ee5363e5f900e9a7cf850a81cd9960b6df73317226f99ea"
        "a6fff15cec34acb98246639b918ab2851466a7cdfc4ad1b52c2ae95a58d3734e"
        "47ddd5b7560193f644ef9c408b7dee39b4d6aabf4de761e3252d4c7ba3843187"
        "745d55e6a5db05d42b45caed43c0c5d0b64bfa9d94a4a9d8f2f0e1a108dcfd28"
        "8fd2bc1fc7bd675412138169cb09249875ba3b68cfb11180afae104fc9789571"
        "c6dfce02413886796ae21e3c488cc21b9f423a066c2eabf98e2fdeeb5776e4f5"),
     "scalar": 0x92a5f73b, "perm": [3, 2, 1, 0],
     "shift": [12, 5, 2, 15, 8, 1, 14, 3, 4, 13, 10, 7, 0, 9, 6, 11],
     "mid": [3, 2, 1, 0]},
    # profile 3  entry=0x2b2d38  scalar=0x89f8a1c9
    {"box": bytes.fromhex(
        "d09a515ba58cbbab3e37b09fd4f6d9244df80512e84cd7956be301cf64f1429d"
        "58577cc241f3a2c655144f81aaf95a4e108da894b38970561ae9002619fbbac9"
        "1fa922ed202bfc62cb08e0de2a7f3631435f8b47c8a3c563b4db4071ce74c46d"
        "a6fa696a9e282d1e825d663b93bfd56c48dce1884bb10fccea063929f746443f"
        "d830a4232e53da21a1f2d1bdfebc3a02c10a1b8ad31d04fd616590d272ac737e"
        "98eb33af60528716bee78ec0ee8699031177277d9cff32542c67caf5f4459168"
        "1335ae0e178f3409a7803db83892dde5b9b7f0c750e24aef077badd678a09b85"
        "0b84ec1597e4963cb5e675df1c0d6fb618496ecd76c35c798325590c2fb27a5e"),
     "scalar": 0x89f8a1c9, "perm": [2, 3, 1, 0],
     "shift": [8, 5, 2, 3, 12, 1, 10, 11, 4, 9, 14, 7, 0, 13, 6, 15],
     "mid": [2, 3, 1, 0]},
]


# extract / embed 用的 8 个位平面：outputBitToSourceBit 表示「第 dst 位取自源第 src 位」
_V5_PLANES = [
    [(0, 47), (1, 6), (2, 34), (3, 19), (4, 49), (5, 56), (6, 28), (7, 13)],
    [(0, 40), (1, 7), (2, 35), (3, 20), (4, 50), (5, 57), (6, 29), (7, 14)],
    [(0, 41), (1, 0), (2, 36), (3, 21), (4, 51), (5, 58), (6, 30), (7, 15)],
    [(0, 42), (1, 1), (2, 37), (3, 22), (4, 52), (5, 59), (6, 31), (7, 8)],
    [(0, 43), (1, 2), (2, 38), (3, 23), (4, 53), (5, 60), (6, 24), (7, 9)],
    [(0, 44), (1, 3), (2, 39), (3, 16), (4, 54), (5, 61), (6, 25), (7, 10)],
    [(0, 45), (1, 4), (2, 32), (3, 17), (4, 55), (5, 62), (6, 26), (7, 11)],
    [(0, 46), (1, 5), (2, 33), (3, 18), (4, 48), (5, 63), (6, 27), (7, 12)],
]

# ---------------------------------------------------------------- 32 位工具
def _v5_u32(x):
    return x & V5_M32


def _v5_i32(x):
    x &= V5_M32
    return x - 0x100000000 if x & 0x80000000 else x


def _v5_rotl(x, n):
    n &= 31
    x = _v5_u32(x)
    return x if not n else ((x << n) | (x >> (32 - n))) & V5_M32


def _v5_rotr(x, n):
    n &= 31
    x = _v5_u32(x)
    return x if not n else ((x >> n) | (x << (32 - n))) & V5_M32


def _v5_le32(v):
    return struct.pack("<I", _v5_u32(v))


def _v5_be32(v):
    return struct.pack(">I", _v5_u32(v))


def _v5_read_be32(b, off):
    return struct.unpack(">I", b[off:off + 4])[0]


def _v5_read_le32(b, off):
    return struct.unpack("<I", b[off:off + 4])[0]


def _v5_md5(data):
    return hashlib.md5(bytes(data)).digest()


# ---------------------------------------------------------------- SM3
_V5_SM3_IV = [0x7380166F, 0x4914B2B9, 0x172442D7, 0xDA8A0600,
              0xA96F30BC, 0x163138AA, 0xE38DEE4D, 0xB0FB0E4E]


def _v5_sm3(data):
    data = bytes(data)
    buf = bytearray(data)
    buf.append(0x80)
    while len(buf) % 64 != 56:
        buf.append(0)
    buf += struct.pack(">Q", len(data) * 8)
    v = list(_V5_SM3_IV)
    for off in range(0, len(buf), 64):
        w = list(struct.unpack(">16I", buf[off:off + 64]))
        for j in range(16, 68):
            x = w[j - 16] ^ w[j - 9] ^ _v5_rotl(w[j - 3], 15)
            w.append(x ^ _v5_rotl(x, 15) ^ _v5_rotl(x, 23)
                     ^ _v5_rotl(w[j - 13], 7) ^ w[j - 6])
        a, b, c, d, e, f, g, h = v
        for j in range(64):
            t = 0x79CC4519 if j < 16 else 0x7A879D8A
            ss1 = _v5_rotl((_v5_rotl(a, 12) + e + _v5_rotl(t, j)) & V5_M32, 7)
            ss2 = ss1 ^ _v5_rotl(a, 12)
            if j < 16:
                ff = a ^ b ^ c
                gg = e ^ f ^ g
            else:
                ff = (a & b) | (a & c) | (b & c)
                gg = (e & f) | (~e & g & V5_M32)
            tt1 = (ff + d + ss2 + (w[j] ^ w[j + 4])) & V5_M32
            tt2 = (gg + h + ss1 + w[j]) & V5_M32
            d, c, b, a = c, _v5_rotl(b, 9), a, tt1
            h, g, f, e = g, _v5_rotl(f, 19), e, tt2 ^ _v5_rotl(tt2, 9) ^ _v5_rotl(tt2, 17)
        v = [x ^ y for x, y in zip(v, [a, b, c, d, e, f, g, h])]
    return struct.pack(">8I", *v)


# ---------------------------------------------------------------- 摘要原语
def _v5_get_iv(iv, data):
    v = _v5_i32(iv)
    for idx, byte in enumerate(bytes(data)):
        d = byte & 255
        if (idx & 1) == 0:
            v = _v5_i32((_v5_u32(v) >> 4) ^ v ^ (v << 6) ^ d)
        else:
            v = _v5_i32(~((_v5_u32(v) >> 7) ^ v ^ (d | (v << 12))))
    return v


def _v5_raw_checksum(data, seed=0, count=None):
    count = len(data) if count is None else count
    e = _v5_u32(seed)
    for i in range(count):
        n = (_v5_u32(e) >> 5) ^ e if (i & 1) else (_v5_u32(e) >> 3) ^ e
        if i & 1:
            v = ~((data[i] & 255) | (e << 11))
        else:
            v = (data[i] & 255) ^ (e << 7)
        e = _v5_u32(v ^ n)
    return e


def _v5_sum_md5(data):
    chk = 0x20220420
    for idx in range(12):
        tmp = (_v5_u32(chk) >> 3) ^ chk if (idx & 1) == 0 else (_v5_u32(chk) >> 5) ^ chk
        if (idx & 1) == 0:
            chk = _v5_i32((data[idx] & 255) ^ (chk << 7))
        else:
            chk = _v5_i32((data[idx] & 255) | (chk << 11))
        if (idx & 1) != 0:
            chk = _v5_i32(~chk)
        chk = _v5_i32(chk ^ tmp)
    return _v5_i32((chk | 4) ^ 0x1000000)


def _v5_xmxor(data, key):
    n = len(data)
    enc = bytearray(n)
    for a in range(n):
        at = (a * 4) & 28
        s = key[at] & 255
        u = key[at + 1] & 255
        v = data[a] & 255
        f = ((v << 4 | v >> 4) & 255) + s
        f = (~f) ^ u
        f = (((f & 255) << 3) | ((f & 255) >> 5)) & 255
        f = (f + u) & 255
        f = (f ^ s) & 255
        enc[n - a - 1] = (~f) & 255
    last = enc[n - 1] ^ enc[n - 2]
    first = enc[0]
    enc[0] = ((~last) + first) & 255
    enc[1] = ((enc[0] ^ enc[n - 1] ^ 254) + enc[1]) & 255
    enc[2] = (enc[2] + ((last - first)
                        ^ (((enc[1] << 3) | (enc[1] >> 5)) & 255) ^ 2)) & 255
    for a in range(n - 4):
        tmp = (((enc[a + 2] << 3) | (enc[a + 2] >> 5)) & 255) ^ enc[a + 1] ^ (a + 3)
        enc[a + 3] = ((~tmp) + enc[a + 3]) & 255
    enc[n - 1] = (enc[n - 1] ^ enc[n - 2]) & 255
    total = 0
    for a in range(n - 1):
        total += enc[a + 1] & 255
    enc[0] = ((enc[0] ^ enc[1]) + total) & 255
    return bytes(enc)


def _v5_zi(material, nonce):
    """material 作密钥的流种子（SM3 双拼 + 位混淆）。"""
    h = _v5_sm3(material + _v5_le32(nonce) + material)
    r = _v5_i32(nonce)
    d1 = (r >> 16) & 255
    d2 = ((d1 << 11) | (_v5_u32(nonce) >> 24)) ^ (d1 >> 5) ^ d1
    return h, _v5_le32(_v5_u32(~d2))


# ---------------------------------------------------------------- SHA 分支摘要
_V5_SHA_U = [3997655695, 4272070413, 3565944766, 3294847055, 2638911426, 3879464831]
_V5_SHA_INIT = [2059030472, 1729520903, 1677982208, 873419055,
                984304912, 3005047866, 2874125293, 2152413264]
_V5_SHA_SCHED = [
    [100, 4, 0, 2, 5, 6, 1, 3, 0, 7, 7],
    [96, 0, 5, 7, 2, 1, 3, 6, 5, 4, 2],
    [94, 3, 7, 0, 1, 2, 5, 6, 5, 4, 3],
    [97, 2, 6, 1, 5, 3, 4, 7, 1, 0, 4],
    [96, 1, 3, 4, 0, 6, 2, 5, 0, 7, 7],
    [99, 1, 6, 0, 3, 5, 2, 7, 5, 4, 6],
]
_V5_SHA_TABLE = [
    3954593711, 128638146, 3476129727, 3759225087, 1829502207, 1513137086,
    3021657656, 873991864, 4063488879, 2980414668, 3435335111, 1204935505,
    3579204574, 1890078625, 1464286226, 4151247496, 738688778, 3658336976,
    4223168364, 4257533696, 1753874957, 3866543782, 2362848139, 440175886,
    3437801579, 1792077067, 2689738519, 3698437251, 579197809, 3585400230,
    1936688720, 1700802668, 1635574438, 3827515774, 172024131, 1414414386,
    2296380202, 1902910176, 1279687304, 95566771, 3788552294, 3131301048,
    2922607827, 3275233872, 386070363, 4268598120, 4038381384, 1309670328,
    1923797261, 650459709, 4072464630, 3025499521, 1243971549, 2352054946,
    2869640070, 1029569300, 1326462516, 3548074711, 1146027798, 3943314385,
    1822977902, 2640807, 137919738, 1605596550,
]


def _v5_public_sha(q, body_md5, ts_bytes, ts, selector):
    """selector%3==0 分支的摘要（App 内 SHA 变体）-> 20 字节。"""
    a = selector // 3
    seed = _V5_SHA_U[a]
    f = (seed + ts + 1) & 255
    h = _v5_u32(seed + ts)
    table = [_v5_rotr(k, f) for k in _V5_SHA_TABLE]
    y = (h + 2) & 7
    pad = bytes((((k | (k << 8)) >> y) & 255) for k in (250, 69, 97, 215))
    data = q + body_md5 + ts_bytes + pad + bytes.fromhex("00000000000001a0")
    p = [_v5_read_be32(data, k) for k in range(0, len(data), 4)]
    g = p[0]
    for k in range(112):
        t1 = p[k + 1]
        t14 = p[k + 14]
        r1 = _v5_rotl(t1, 14) ^ _v5_rotl(t1, 25) ^ (_v5_u32(t1) >> 3)
        r2 = _v5_rotl(t14, 13) ^ _v5_rotl(t14, 15) ^ (_v5_u32(t14) >> 10)
        p.append(_v5_i32(g + p[k + 9] + r1 + r2))
        g = t1
    init = [_v5_rotr(k, h & 31) for k in _V5_SHA_INIT]
    sched = _V5_SHA_SCHED[a]
    st = list(init)
    for k in range(sched[0]):
        t = seed + k
        b0 = p[t & 127]
        n1 = ((st[sched[3]] ^ st[sched[4]]) & st[sched[1]]) ^ st[sched[3]]
        n2 = (_v5_rotl(st[sched[1]], 26) ^ _v5_rotl(st[sched[1]], 21)
              ^ _v5_rotl(st[sched[1]], 7))
        n4 = _v5_i32(b0 + n1 + n2 + table[t & 63] + st[sched[5]])
        n5 = (_v5_rotl(st[sched[2]], 30) ^ _v5_rotl(st[sched[2]], 19)
              ^ _v5_rotl(st[sched[2]], 10))
        n6 = (st[sched[2]] & st[sched[6]]) | ((st[sched[2]] | st[sched[6]]) & st[sched[7]])
        n7 = _v5_i32(n5 + n6)
        old = st[sched[9]]
        st.insert(0, st.pop())
        st[sched[10]] = _v5_i32(n7 + n4)
        st[sched[8]] = _v5_i32(old + n4)
    out = bytearray(32)
    for k in range(8):
        out[k * 4:k * 4 + 4] = _v5_be32(_v5_i32(st[k] + init[k]))
    head = bytes(x ^ y for x, y in zip(out[:16], out[16:]))
    return head + _v5_le32(_v5_sum_md5(head))


# ---------------------------------------------------------------- packet 加密
def _v5_expand_key(key, box, scalar):
    out = bytearray(48)
    for i in range(16):
        out[i] = (key[i] ^ ((scalar >> ((i % 4) * 8)) & 255)) & 255
    counter = 8
    for word in range(4, 12):
        prev = 4 * (word - 1)
        a, b, c, d = out[prev], out[prev + 1], out[prev + 2], out[prev + 3]
        if word % 4 == 0:
            a, b, c, d = ((scalar >> (counter & 24)) ^ box[b]) & 255, box[c], box[d], box[a]
        counter += 2
        for i, v in enumerate((a, b, c, d)):
            out[prev + 4 + i] = (v ^ out[prev - 12 + i]) & 255
    return out


def _v5_xtime(v):
    return ((v << 1) ^ (27 if v & 128 else 0)) & 255


def _v5_profile_block(data, key, prof):
    box = prof["box"]
    keys = _v5_expand_key(key, box, prof["scalar"])
    perm, shift, middle = prof["perm"], prof["shift"], prof["mid"]
    state = list(data)

    def add(start):
        for r in range(4):
            for c in range(4):
                state[r * 4 + c] ^= keys[(start + r) * 4 + perm[c]]

    add(0)
    for rnd in (1, 2):
        state = [box[state[shift[i]]] for i in range(16)]
        if rnd == 1:
            state = [state[(i // 4) * 4 + middle[i % 4]] for i in range(16)]
            for c in range(4):
                total = state[c] ^ state[4 + c] ^ state[8 + c] ^ state[12 + c]
                first = state[c]
                for r in range(3):
                    state[r * 4 + c] ^= total ^ _v5_xtime(
                        state[r * 4 + c] ^ state[(r + 1) * 4 + c])
                state[12 + c] ^= total ^ _v5_xtime(state[12 + c] ^ first)
        add(rnd * 4)
    for r in range(4):
        for c in range(4):
            state[r * 4 + c] ^= keys[(4 + r) * 4 + c]
    return bytes(state)


def _v5_profile_cipher(data, key, iv, prof):
    pad = 16 - len(data) % 16
    buf = bytes(data) + bytes([pad]) * pad
    out = bytearray()
    prev = bytes(iv)
    for i in range(0, len(buf), 16):
        blk = bytes(x ^ y for x, y in zip(buf[i:i + 16], prev))
        prev = _v5_profile_block(blk, key, prof)
        out += prev
    return bytes(out)


def _v5_extract(data):
    out = bytearray()
    words = len(data) // 8
    for plane in _V5_PLANES:
        for word in range(words):
            value = 0
            for dst, src in plane:
                value |= ((data[word * 8 + src // 8] >> (src % 8)) & 1) << dst
            out.append(value & 255)
            if len(out) == 31:
                return bytes(out)
    return bytes(out)


def _v5_embed(data, coded):
    out = bytearray(data)
    words = len(data) // 8
    index = 0
    for plane in _V5_PLANES:
        for word in range(words):
            for dst, src in plane:
                at = word * 8 + src // 8
                mask = 1 << (src % 8)
                out[at] = (out[at] & (~mask & 255)) | (((coded[index] >> dst) & 1) * mask)
            index += 1
            if index == 31:
                return bytes(out)
    return bytes(out)


# ---------------------------------------------------------------- proto
def _v5_varint(value):
    n = value & V5_MASK64
    out = bytearray()
    while n > 127:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def _v5_pi(field, value):
    v = int(value)
    return _v5_varint(field * 8) + _v5_varint(((-v) * 2 - 1) if v < 0 else v * 2)


def _v5_pb(field, value):
    data = value.encode("utf-8") if isinstance(value, str) else bytes(value)
    return _v5_varint(field * 8 + 2) + _v5_varint(len(data)) + data


# ---------------------------------------------------------------- 签名入口
_v5_counter = [0]
_v5_pace_lock = threading.Lock()
_v5_pace_next = [0.0]
_v5_guard = {"empty": 0, "open_until": 0.0, "last": ""}
_v5_identity = [None]
_v5_identity_lock = threading.Lock()


_v5_clock = {"off": 0.0, "ts": 0.0, "src": ""}


def _v5_sync_clock(force=False, timeout=4):
    """用上游服务器 Date 头校准时间差（TV 盒子时钟常差几分钟）。

    x-khronos 是签名的一部分，系统时间偏差超过 5 分钟上游一律判签名无效，
    表现就是「所有线路 HTTP 200 空包」。这里不信任本机时钟，改按服务器
    时间算 ts；网络不通时退回本机时间，不影响正常环境。"""
    now = time.time()
    if not force and _v5_clock["ts"] and now - _v5_clock["ts"] < 600:
        return _v5_clock["off"]
    try:
        import http.client as _hc
        host = "api5-normal-sinfonlineb.fqnovel.com"
        try:
            conn = _hc.HTTPSConnection(host, 443, timeout=timeout, context=_SSL_CTX)
        except TypeError:
            conn = _hc.HTTPSConnection(host, 443, timeout=timeout)
        try:
            conn.request("HEAD", "/", headers={"User-Agent": "okhttp/3.12.13"})
            resp = conn.getresponse()
            date = resp.getheader("Date") or ""
            try:
                resp.read()
            except Exception:
                pass
        finally:
            try:
                conn.close()
            except Exception:
                pass
        if date:
            try:
                import calendar as _cal
                import email.utils as _eu
                t = _eu.parsedate_tz(date)
                if t:
                    srv = _cal.timegm(t[:9]) - (t[9] or 0)
                    off = srv - time.time()
                    _v5_clock["off"] = off
                    _v5_clock["src"] = date
            except Exception:
                pass
    except Exception:
        pass
    _v5_clock["ts"] = time.time()
    return _v5_clock["off"]


def _v5_now_ms():
    return int((time.time() + _v5_clock["off"]) * 1000)


def _v5_pace(min_interval=0.6):
    with _v5_pace_lock:
        wait = _v5_pace_next[0] - time.time()
        if wait > 0:
            time.sleep(min(wait, 2.0))
        _v5_pace_next[0] = time.time() + min_interval


def _v5_select(query, body_md5, ts):
    q = _v5_sm3(query.encode("utf-8") if isinstance(query, str) else query)
    return _v5_get_iv(_v5_get_iv(_v5_get_iv(V5_KDF_SEED, q), body_md5),
                      _v5_le32(ts)) & 15


def _v5_sign_packet(query, body_md5, ts, randoms, nonce, device_id):
    first_q = _v5_sm3(query.encode("utf-8"))
    selector = _v5_get_iv(_v5_get_iv(_v5_get_iv(V5_KDF_SEED, first_q), body_md5),
                          _v5_le32(ts)) & 15
    head = _v5_public_sha(first_q, body_md5, _v5_le32(ts), ts, selector)[:16]
    chk = _v5_raw_checksum(head, 539100192, 8)
    digest = head + _v5_le32(_v5_u32((chk & ~4 & ~32) ^ 16777216))
    _v5_counter[0] += 1
    counter = _v5_counter[0]
    state = (_v5_pi(1, counter) + _v5_pi(2, 694367) + _v5_pi(3, 694367)
             + _v5_pi(5, 694367))
    proto = (_v5_pb(1, V5_MAGIC16) + _v5_pi(2, 5) + _v5_pi(3, randoms[0])
             + _v5_pb(4, "8662") + _v5_pb(5, device_id) + _v5_pb(6, V5_PROFILE_ID)
             + _v5_pb(8, V5_SDK_VERSION) + _v5_pi(9, 67764992)
             + _v5_pb(10, bytes(8)) + _v5_pi(12, ts) + _v5_pb(13, digest)
             + _v5_pb(14, first_q[:6]) + _v5_pb(15, state) + _v5_pi(17, ts))
    seed_hash, seed_key = _v5_zi(V5_MATERIAL, nonce)
    prefix_flag = _v5_raw_checksum(V5_MATERIAL) & 255
    body = bytearray((bytes(8) + _v5_xmxor(proto, seed_hash))[::-1])
    for i in range(len(body)):
        body[i] = (body[i] ^ seed_key[(~i) & 3]) & 255
    flags = ((first_q[0] & 63) << 14) | 402653185 | ((digest[0] & 63) << 8)
    data = (bytes([prefix_flag]) + _v5_le32(randoms[2]) + _v5_le32(flags)
            + bytes(body) + _v5_le32(nonce)[2:])
    coded = _v5_profile_cipher(_v5_extract(data), _v5_md5(V5_MATERIAL[:16]),
                               _v5_md5(V5_MATERIAL[16:32]),
                               _V5_CIPHER_PROFILES[ts & 3])
    header = bytearray(b"\x05\x00\x00\x00" + V5_MAGIC16)
    for i in range(0, 20, 4):
        header[i:i + 4] = _v5_le32(_v5_read_le32(header, i) ^ ts)
    meta = bytearray(4)
    meta[0:2] = struct.pack("<H", nonce & 0xFFFF)
    meta[3] = len(coded) - 31
    return base64.b64encode(bytes(header) + bytes(meta) + coded[31:]
                            + _v5_embed(data, coded)).decode("ascii")


def _v5_rand31():
    return struct.unpack("<I", os.urandom(4))[0] & 0x7FFFFFFF


def _v5_encode_query(values):
    from urllib.parse import quote
    parts = []
    for k, v in values:
        parts.append(quote(str(k), safe="-_.~").replace("!", "%21").replace(
            "'", "%27").replace("(", "%28").replace(")", "%29") + "="
            + quote(str(v), safe="-_.~").replace("!", "%21").replace(
                "'", "%27").replace("(", "%28").replace(")", "%29"))
    return "&".join(parts)


def _v5_sign(base, values, body, now_ms=None):
    """-> (url, headers)。抖动 _rticket 让 selector 落在 SHA 分支（=12）。"""
    now_ms = _v5_now_ms() if now_ms is None else int(now_ms)
    ts = now_ms // 1000
    body_md5 = _v5_md5(body) if body else bytes(16)
    device_id = ""
    for k, v in values:
        if k == "device_id":
            device_id = str(v)
            break
    for off in range(1024):
        query = _v5_encode_query(list(values) + [("_rticket", str(now_ms + off))])
        if _v5_select(query, body_md5, ts) != 12:
            continue
        randoms = [_v5_rand31() for _ in range(3)]
        headers = {
            "x-khronos": str(ts),
            "x-helios": _v5_helios(ts),
            "x-medusa": _v5_sign_packet(query, body_md5, ts, randoms,
                                        randoms[1], device_id),
        }
        if body:
            headers["Content-Type"] = "application/json; charset=utf-8"
            headers["x-ss-stub"] = _v5_md5(body).hex().upper()
        return base + "?" + query, headers
    raise RuntimeError("v5 sign failed")


def _v5_helios(ts, random=None):
    random = _v5_rand31() if random is None else random
    digest = _v5_md5(_v5_le32(random) + b"8662")
    ascii_hex = digest.hex().encode("ascii")
    words = [struct.unpack("<Q", ascii_hex[i * 8:i * 8 + 8])[0] for i in range(4)]
    queue = [words[2], words[3]]
    b0, b8 = words[0], words[1]
    table = [words[0]]
    for i in range(34):
        x8 = (((b8 >> 8) | (b8 << 56)) & V5_MASK64)
        x8 = (x8 + b0) & V5_MASK64
        x8 ^= i
        queue.append(x8)
        x8 ^= (((b0 >> 61) | (b0 << 3)) & V5_MASK64)
        table.append(x8)
        b0 = x8
        b8 = queue.pop(0)
    text = ("%d-%s-8662" % (ts, V5_PROFILE_ID.decode("ascii"))).encode("utf-8")
    pad_len = ((len(text) + 1 + 15) // 16) * 16
    pad = bytearray([(16 - (len(text) % 16)) & 0xFF] * pad_len)
    pad[0:len(text)] = text
    out = [_v5_le32(random)]
    for at in range(0, len(pad), 16):
        a = struct.unpack("<Q", bytes(pad[at:at + 8]))[0]
        b = struct.unpack("<Q", bytes(pad[at + 8:at + 16]))[0]
        for i in range(34):
            b = (table[i] ^ ((a + (((b >> 8) | (b << 56)) & V5_MASK64))
                             & V5_MASK64)) & V5_MASK64
            a = (b ^ (((a >> 61) | (a << 3)) & V5_MASK64)) & V5_MASK64
        out.append(struct.pack("<QQ", a, b))
    return base64.b64encode(b"".join(out)).decode("ascii")


# ---------------------------------------------------------------- AES-128-CBC
_v5__AES_SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16")
_v5__AES_RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]


def _v5__xtime(a):
    a &= 255
    return ((a << 1) ^ 0x1B) & 255 if a & 0x80 else (a << 1) & 255


def _v5__aes_key_schedule(key):
    w = [list(key[i * 4:i * 4 + 4]) for i in range(4)]
    for i in range(4, 44):
        t = list(w[i - 1])
        if i % 4 == 0:
            t = t[1:] + t[:1]
            t = [_v5__AES_SBOX[b] for b in t]
            t[0] ^= _v5__AES_RCON[i // 4 - 1]
        w.append([w[i - 4][j] ^ t[j] for j in range(4)])
    return w


def _v5__aes_encrypt_block(block, w):
    s = [b ^ k for b, k in zip(block, [x for word in w[0:4] for x in word])]
    for rnd in range(1, 11):
        s = [_v5__AES_SBOX[b] for b in s]
        s = [s[(i + 4 * (i % 4)) % 16] for i in range(16)]
        if rnd != 10:
            out = []
            for c in range(4):
                col = s[c * 4:c * 4 + 4]
                out += [
                    _v5__xtime(col[0]) ^ (_v5__xtime(col[1]) ^ col[1]) ^ col[2] ^ col[3],
                    col[0] ^ _v5__xtime(col[1]) ^ (_v5__xtime(col[2]) ^ col[2]) ^ col[3],
                    col[0] ^ col[1] ^ _v5__xtime(col[2]) ^ (_v5__xtime(col[3]) ^ col[3]),
                    (_v5__xtime(col[0]) ^ col[0]) ^ col[1] ^ col[2] ^ _v5__xtime(col[3]),
                ]
            s = out
        s = [b ^ k for b, k in zip(s, [x for word in w[rnd * 4:rnd * 4 + 4] for x in word])]
    return bytes(s)


# ---------------------------------------------------------------- 设备注册
_V5_REGISTER_URL = ("https://log5-applog-lf.fqnovel.com/service/2/device_register/"
                    "?tt_data=a&cronet_version=8d40f833_2026-03-03"
                    "&ttnet_version=4.2.243.31-douyin&use_store_region_cookie=1")
_V5_KDF_SALT = bytes.fromhex(
    "4dd4c2e6b83162090e52b3c7a6733ba41cb2462b829ab58a196b39db57177524"
    "f49baf7f08e8d68d26a72e37c1a95a2f1f05a51892aef2949732b62a38aadd58")
_V5_REGISTER_UA = ("com.phoenix.read/72232 (Linux; U; Android 16; zh_CN; 25053RT47C; "
                   "Build/BP2A.250605.031.A3)")
_V5_JSON_UA = ("com.phoenix.read/71332 (Linux; U; Android 16; zh_CN; 25053RT47C; "
               "Build/BP2A.250605.031.A3; Cronet/TTNetVersion:04657795 2026-01-23 "
               "QuicVersion:c67e9834 2025-09-08)")

_V5_SINGLE_API = "https://reading.snssdk.com/novel/player/video_model/v1/"
_V5_VIDEO_TAB_API = ("https://api5-normal-sinfonlineb.fqnovel.com"
                     "/reading/bookapi/video_tab/multi_video_model/v1/")
_V5_PLAYER_API = ("https://api5-normal-sinfonlinea.fqnovel.com"
                  "/novel/player/multi_video_model/player/v1")

# 设备参数（顺序固定：签名按 query 原文逐字节计算）
_V5_DEVICE_BASE = [
    ("ac", "wifi"), ("channel", "update_64"), ("aid", "8662"),
    ("app_name", "novelread"), ("version_code", "71332"),
    ("version_name", "7.1.3.32"), ("device_platform", "android"),
    ("os", "android"), ("ssmix", "a"), ("device_type", "25053RT47C"),
    ("device_brand", "Redmi"), ("language", "zh"), ("os_api", "36"),
    ("os_version", "16"), ("manifest_version_code", "71332"),
    ("resolution", "1280*2772"), ("dpi", "520"),
    ("update_version_code", "71332"), ("host_abi", "arm64-v8a"),
    ("dragon_device_type", "phone"), ("pv_player", "71332"),
    ("compliance_status", "0"), ("need_personal_recommend", "1"),
    ("player_so_load", "1"), ("is_android_pad_screen", "0"),
]


def _v5_device_params(version="73932", name="7.3.9.32", extra=None):
    """设备参数 + 版本族；iid/cdid/device_id 由注册身份注入。"""
    ver = {"version_code": version, "version_name": name,
           "manifest_version_code": version, "update_version_code": version,
           "pv_player": version}
    out = [(k, ver.get(k, v)) for k, v in _V5_DEVICE_BASE]
    out += list(extra or [])
    return out


def _v5_gzip(data):
    co = zlib.compressobj(6, zlib.DEFLATED, -15)
    raw = co.compress(data) + co.flush()
    return (b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03" + raw
            + struct.pack("<II", zlib.crc32(data) & 0xFFFFFFFF, len(data) & 0xFFFFFFFF))


def _v5_uuid4():
    b = bytearray(os.urandom(16))
    b[6] = (b[6] & 0x0F) | 0x40
    b[8] = (b[8] & 0x3F) | 0x80
    h = b.hex()
    return "%s-%s-%s-%s-%s" % (h[0:8], h[8:12], h[12:16], h[16:20], h[20:32])


def _v5_aes_cbc(data, key, iv):
    w = _v5__aes_key_schedule(bytes(key))
    out = bytearray()
    prev = bytes(iv)
    for i in range(0, len(data), 16):
        blk = bytes(a ^ b for a, b in zip(data[i:i + 16], prev))
        enc = _v5__aes_encrypt_block(blk, w)
        out += enc
        prev = enc
    return bytes(out)


def _v5_build_register_body(now_ms, cdid):
    header = {
        "display_name": "红果免费短剧", "update_version_code": 73932,
        "manifest_version_code": 73932, "app_version_minor": "7.3.9.32",
        "aid": 8662, "channel": "update_64", "package": "com.phoenix.read",
        "app_version": "7.3.9.32", "version_code": 73932,
        "sdk_version": "3.7.0-rc.34-fanqie-xiaoshuo", "sdk_target_version": 29,
        "git_hash": "3a88f4e", "os": "Android", "os_version": "16", "os_api": 36,
        "device_model": "25053RT47C", "device_brand": "Redmi",
        "device_manufacturer": "Redmi", "cpu_abi": "arm64-v8a",
        "release_build": "b5e187f", "density_dpi": 520,
        "display_density": "mdpi", "resolution": "1280x2772", "language": "zh",
        "timezone": 8, "access": "wifi", "not_request_sender": 0,
        "carrier": "CHINA MOBILE", "mcc_mnc": "46000",
        "rom": "eng.root.20231116.160340", "rom_version": "W528JS release-keys",
        "cdid": cdid, "sig_hash": "56a962410c494bbaf0b58dba20cae56f",
        "openudid": os.urandom(8).hex(), "clientudid": _v5_uuid4(),
        "ipv6_list": [], "region": "CN", "tz_name": "Asia/Shanghai",
        "tz_offset": 28800, "sim_region": "cn", "sim_serial_number": [],
        "oaid_may_support": False, "req_id": _v5_uuid4(),
        "device_platform": "android",
        "custom": {"account_region_src": "fallback", "account_region": "cn",
                   "host_bit": 64, "dragon_device_type": "phone"},
        "pre_installed_channel": "", "apk_first_install_time": now_ms,
        "is_system_app": 0, "sdk_flavor": "china", "guest_mode": 0,
    }
    payload = json.dumps({"magic_tag": "ss_app_log", "header": header,
                          "_gen_time": now_ms}, separators=(",", ":"),
                         ensure_ascii=False).encode("utf-8")
    compressed = _v5_gzip(payload)
    random32 = os.urandom(32)
    derived = hashlib.sha512(hashlib.sha512(random32).digest() + _V5_KDF_SALT).digest()
    plain = hashlib.sha512(compressed).digest() + compressed
    pad = 16 - (len(plain) % 16)
    plain += bytes([pad]) * pad
    return (bytes.fromhex("746305100000") + random32
            + _v5_aes_cbc(plain, derived[:16], derived[16:32]))


def _v5_register_device(timeout=10):
    """匿名播放设备注册 -> {device_id, iid, cdid}（进程内复用）。"""
    now = int(time.time() * 1000)
    cdid = _v5_uuid4()
    body = _v5_build_register_body(now, cdid)
    headers = {
        "User-Agent": _V5_REGISTER_UA, "Accept": "application/json",
        "Content-Type": "application/octet-stream;tt-data=a",
        "log-encode-type": "gzip", "x-ss-dp": "8662",
        "x-ss-req-ticket": str(now), "x-vc-bdturing-sdk-version": "4.0.3.cn",
        "lc": "101", "sdk-version": "2", "passport-sdk-version": "5051452",
        "x-neptune": "-8|50:51:59:30:40:47:49:39",
        "x-ss-stub": _v5_md5(body).hex().upper(),
    }
    status, raw = _v5_http(_V5_REGISTER_URL, body, headers, timeout, "POST")
    if status != 200 or not raw:
        raise RuntimeError("register HTTP %s" % status)
    j = json.loads(raw.decode("utf-8", "replace"))
    if int(j.get("code", j.get("Code", 0)) or 0) != 0:
        raise RuntimeError("register code=%s" % j.get("code"))
    did = _v5_resp_id(j, "device_id")
    iid = _v5_resp_id(j, "install_id")
    if not did or not iid:
        raise RuntimeError("register invalid")
    return {"device_id": did, "iid": iid, "cdid": cdid}


def _v5_resp_id(j, name):
    v = j.get(name + "_str")
    if v in (None, ""):
        v = j.get(name)
    if isinstance(v, int):
        return str(v) if v > 0 else ""
    if isinstance(v, str) and v.isdigit() and int(v) > 0:
        return v
    return ""


def _v5_identity_get():
    """取播放身份（首个成功注册的身份在进程内复用，节省一次 0.3s 注册）。"""
    with _v5_identity_lock:
        if _v5_identity[0]:
            return _v5_identity[0]
    ident = _v5_register_device()
    with _v5_identity_lock:
        _v5_identity[0] = ident
    return ident


def _v5_identity_reset():
    with _v5_identity_lock:
        _v5_identity[0] = None


def _v5_http(url, body, headers, timeout=15, method="POST"):
    import http.client as _hc
    import urllib.parse as _up
    parts = _up.urlsplit(url)
    try:
        conn = _hc.HTTPSConnection(parts.hostname, parts.port or 443,
                                   timeout=timeout, context=_SSL_CTX)
    except TypeError:
        conn = _hc.HTTPSConnection(parts.hostname, parts.port or 443, timeout=timeout)
    try:
        path = parts.path or "/"
        if parts.query:
            path += "?" + parts.query
        conn.request(method, path, body=body, headers=headers or {})
        resp = conn.getresponse()
        raw = resp.read()
        enc = (resp.getheader("Content-Encoding") or "").lower()
        if "gzip" in enc and raw:
            try:
                raw = gzip.decompress(raw)
            except Exception:
                pass
        return resp.status, raw
    finally:
        try:
            conn.close()
        except Exception:
            pass


def _v5_guard_ready():
    """永不硬禁：以前连续 4 次空包就锁 60 秒，真机上网络抖一下（或换设备
    注册慢）会被锁死，用户侧看到的就是「全都播放不了」。现在熔断只用来
    抑制「换设备重试」这一次无谓的放大，不影响正常请求。"""
    return True


def _v5_guard_cooling():
    return _v5_guard["open_until"] - time.time() > 0


def _v5_guard_empty(reason=""):
    if reason:
        _v5_guard["last"] = reason
    _v5_guard["empty"] += 1
    if _v5_guard["empty"] >= 3:
        # 冷却 8 秒（原来 60 秒）：期间不再叠加"换设备重试"，
        # 但用户点线路仍会照常试一次，不会整段时间全黑。
        _v5_guard["open_until"] = time.time() + 8.0
        _v5_guard["empty"] = 0


def _v5_guard_ok():
    _v5_guard["empty"] = 0
    _v5_guard["open_until"] = 0.0
    _v5_guard["last"] = ""


# ---------------------------------------------------------------- 取流
def _v5_payload_single(vid):
    return {
        "video_id": str(vid),
        "content_type": 1,
        "biz_param": {
            "detail_page_version": 0, "device_level": 3,
            "disable_digg_stat": False, "disable_video_relate_book": False,
            "need_all_video_definition": True, "need_mp4_align": False,
            "use_os_player": False, "use_server_dns": False,
            "video_platform": 1024,
        },
    }


def _v5_payload_batch(vid):
    return {
        "biz_param": {
            "detail_page_version": 0, "device_level": 1,
            "disable_digg_stat": False, "disable_video_relate_book": False,
            "need_all_video_definition": True, "need_mp4_align": False,
            "use_os_player": False, "use_server_dns": False,
            "video_platform": 1024,
        },
        "mixed_video_id_map": {"1004": [str(vid)]},
        "dr_scene": "player",
    }


def _v5_model_of(data, vid):
    """从响应 data 里取本集 video_model（兼容单集/批量两种外层）。"""
    if not isinstance(data, dict) or not data:
        return {}
    group = data.get("1004") if isinstance(data.get("1004"), dict) else None
    candidates = []
    if group is not None:
        candidates.append(group.get(str(vid)))
    rows = data.get("video_model_data")
    if isinstance(rows, dict):
        candidates.append(rows.get(str(vid)))
    candidates.append(data)
    for c in candidates:
        if not isinstance(c, dict) or not c:
            continue
        m = c.get("video_model") if "video_model" in c else c
        if isinstance(m, str):
            try:
                m = json.loads(m)
            except Exception:
                m = None
        if isinstance(m, dict) and (m.get("video_list") or m.get("video_info")):
            return m
    return {}


def _v5_fetch_video_model(vid, identity=None, timeout=15):
    """取一集片源模型 -> (model, identity)。

    三条通道按「当前可用性」排序，签名同为 v5 packet：
      1) 单集接口（reading.snssdk.com，明文 JSON）—— 2026-11 主通道；
      2) video_tab 签名 GET（b 域名，同一身份，只认本集）；
      3) 批量 player/v1（a 域名，gzip）—— 旧通道兜底。
    """
    _v5_sync_clock()
    ident = identity or _v5_identity_get()
    body = json.dumps(_v5_payload_single(vid), separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")
    now = _v5_now_ms()
    values = _v5_device_params("73932", "7.3.9.32", [
        ("iid", ident["iid"]), ("cdid", ident["cdid"]),
        ("device_id", ident["device_id"]), ("ts", str(now // 1000))])
    _v5_pace()
    try:
        url, sig = _v5_sign(_V5_SINGLE_API, values, body, now)
        headers = {
            "User-Agent": _V5_JSON_UA,
            "Accept": "application/json; charset=utf-8,application/x-protobuf",
            "Content-Type": "application/json; charset=UTF-8",
            "x-xs-from-web": "0", "x-ss-req-ticket": str(now),
            "x-tt-request-tag": "t=0;n=0", "sdk-version": "2",
            "passport-sdk-version": "50561",
            "x-vc-bdturing-sdk-version": "3.7.2.cn", "x-tt-dt": "",
        }
        headers.update(sig)
        status, raw = _v5_http(url, body, headers, timeout, "POST")
        if status == 200 and raw:
            j = json.loads(raw.decode("utf-8", "replace"))
            if int(j.get("Code", j.get("code", 0)) or 0) == 0:
                model = _v5_model_of(j.get("data") or {}, vid)
                if model:
                    _v5_guard_ok()
                    return model, ident
    except Exception:
        pass

    # 通道二：video_tab（同身份签名 GET）
    try:
        time.sleep(0.2)
        tab_values = _v5_device_params("73932", "7.3.9.32", [
            ("iid", ident["iid"]), ("cdid", ident["cdid"]),
            ("device_id", ident["device_id"]), ("video_id", str(vid)),
            ("video_id_type", "0"), ("device_level", "1"),
            ("need_all_video_definition", "1"), ("need_mp4_align", "0"),
            ("use_os_player", "0"), ("video_platform", "1024"),
            ("source", "0"), ("from_video_id", "")])
        url, sig = _v5_sign(_V5_VIDEO_TAB_API, tab_values, None)
        headers = {"User-Agent": _V5_JSON_UA, "Accept": "application/json"}
        headers.update(sig)
        status, raw = _v5_http(url, None, headers, timeout, "GET")
        if status == 200 and raw:
            j = json.loads(raw.decode("utf-8", "replace"))
            if int(j.get("Code", j.get("code", 0)) or 0) == 0:
                model = _v5_model_of(j.get("data") or {}, vid)
                if model:
                    _v5_guard_ok()
                    return model, ident
    except Exception:
        pass

    # 通道三：批量 player/v1（gzip）
    try:
        _v5_pace()
        batch = _v5_gzip(json.dumps(_v5_payload_batch(vid), separators=(",", ":"),
                                    ensure_ascii=False).encode("utf-8"))
        now = _v5_now_ms()
        values = [("aid", "8662"), ("app_name", "novelread"),
                  ("version_code", "74332"), ("version_name", "7.4.3.32"),
                  ("channel", "vivo_8662_64"), ("device_platform", "android"),
                  ("device_type", "PGT-AN10"), ("os_version", "12"),
                  ("update_version_code", "74332"),
                  ("iid", ident["iid"]), ("cdid", ident["cdid"]),
                  ("device_id", ident["device_id"])]
        url, sig = _v5_sign(_V5_PLAYER_API, values, batch, now)
        headers = {
            "User-Agent": ("com.phoenix.read/73932 (Linux; U; Android 12; zh_CN_#Hans; "
                           "PGT-AN10; Build/V417IR;tt-ok/3.12.13.20)"),
            "Accept": "application/json", "Content-Encoding": "gzip",
        }
        headers.update(sig)
        status, raw = _v5_http(url, batch, headers, timeout, "POST")
        if status == 200 and raw:
            j = json.loads(raw.decode("utf-8", "replace"))
            if int(j.get("Code", j.get("code", 0)) or 0) == 0:
                model = _v5_model_of(j.get("data") or {}, vid)
                if model:
                    _v5_guard_ok()
                    return model, ident
    except Exception:
        pass

    _v5_guard_empty("三通道全空")
    # 身份被判重/限流：换一台匿名设备再试一次（冷却期内不放大）
    if identity is None and not _v5_guard_cooling():
        try:
            ident2 = _v5_register_device()
            with _v5_identity_lock:
                _v5_identity[0] = ident2
            return _v5_fetch_video_model(vid, ident2, timeout)
        except Exception:
            pass
    raise RuntimeError("playback empty")


# ---------------------------------------------------------------- 档位解析
_BUILTIN_Q = {"2160P": "4K", "2160": "4K", "4K": "4K",
              "1440P": "2K", "1440": "2K", "2K": "2K"}


def _v5_px(name):
    """档位名 -> 短边像素（4K=2160、2K=1440，其余取第一组数字）。"""
    m = _re.search(r"(\d+)", str(name or ""))
    if not m:
        return 0
    n = int(m.group(1))
    if n == 4:
        return 2160
    if n == 2:
        return 1440
    return n


def _v5_codec_rank(codec):
    """0=H.264，1=HEVC/ByteVC1（壳可解），2=ByteVC2/未知（壳解不了）。"""
    c = str(codec or "").strip().lower()
    if c in ("h264", "avc", "avc1"):
        return 0
    if c in ("hevc", "h265", "hvc1", "hev1", "bytevc1"):
        return 1
    return 2


def _v5_display_name(definition, short):
    """App 档位名：2160->4K、1440->2K，其余 <短边>P。"""
    d = str(definition or "").strip().lower()
    px = short or _v5_px(d)
    name = "%dP" % px if px else ""
    if px >= 2160:
        name = "4K"
    elif px >= 1440:
        name = "2K"
    return name or "?"


def _v5_rows_of(model):
    """video_model -> 片源行（像素降序，含 codec_rank 供可播性筛选）。"""
    vl = (model or {}).get("video_list")
    items = []
    if isinstance(vl, dict):
        items = [v for v in vl.values() if isinstance(v, dict)]
    elif isinstance(vl, list):
        items = [v for v in vl if isinstance(v, dict)]
    out = []
    for it in items:
        meta = it.get("video_meta") if isinstance(it.get("video_meta"), dict) else {}
        enc = it.get("encrypt_info") if isinstance(it.get("encrypt_info"), dict) else {}
        urls = []
        for key in ("main_url", "backup_url"):
            v = it.get(key)
            if isinstance(v, str) and v:
                urls.append(v)
        bl = it.get("backup_url_list")
        if isinstance(bl, list):
            urls += [x for x in bl if isinstance(x, str) and x]
        if not urls:
            continue
        definition = meta.get("definition") or it.get("definition") or ""
        try:
            w = int(meta.get("vwidth") or it.get("vwidth") or 0)
            h = int(meta.get("vheight") or it.get("vheight") or 0)
        except Exception:
            w = h = 0
        short = min(w, h) if (w and h) else 0
        if not short:
            short = _v5_px(definition)
        name = _v5_display_name(definition, short)
        codec = str(meta.get("codec_type") or it.get("codec_type") or "")
        try:
            size = int(meta.get("size") or it.get("size") or 0)
        except Exception:
            size = 0
        spade = it.get("spade_a") or enc.get("spade_a") or ""
        for u in urls:
            out.append({
                "url": u.replace("\\/", "/").replace("\\u0026", "&").replace("&amp;", "&"),
                "name": name, "spade_a": spade, "size": size, "codec": codec,
                "codec_rank": _v5_codec_rank(codec), "pixels": short,
                "width": w, "height": h,
            })
    out.sort(key=lambda r: (r.get("pixels") or 0, r.get("size") or 0), reverse=True)
    return out
