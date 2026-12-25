#coding=utf-8
# !/usr/bin/python
"""
TVBox Python 爬虫：华谊（AppDrama 类源码同款后端，v6 接口）
==================================================================
由 csp_AppDrama.jar 逆向还原，协议与 jar 内 AppDrama 类完全一致。
这个源和普通网页爬虫完全不同：接口是 **protobuf 二进制 + RSA 签名 + AES 双层加密**。

一、请求体（SecureRequest.proto）
    aes_encrypt1 = (random8 + Base64(AES-256-ECB(qs + timestamp, dataKey)))[0:20]
    aes_encrypt2 = 上面那串的剩余部分
    aes_fakestr  = 20 位随机串（原 App 的填充字段，服务端不校验内容）
    timestamp    = 毫秒时间戳
    random_str   = 8 位随机串

二、请求头
    User-Agent: okhttp/3.12.1
    Accept / Content-Type: application/x-protobuf
    publicParams: {"paramsData": <设备信息 JSON 的 AES-128-CBC 小写 hex>}
        设备信息 JSON 里带 sig / sig2 / sig3 / timestamp / random_str：
        sig  = Base64(RSA_PKCS1( timestamp + random_str + vApp , 动态公钥 ))
        sig2 = Base64(AES-256-ECB(timestamp + random_str, dataIv))[0:8]
        sig3 = 上面那串的剩余部分
        AES 密钥 = IV = "ed5fdsgucxumegqa"（jar 内硬编码 this.c）

三、接口
    POST /api/v5/find/app/zone                              换动态公钥（init 时先调）
    GET  /api/v3/drama/getCategory?orderBy=type_id          分类 + 筛选项（v6 后端已恢复，失败走内置兜底）
    GET  /api/ex/v3/security/tag/list                       首页轮播（需 publicParams）
    POST /api/proto/v5/drama/category                       分类列表
    POST /api/proto/v5/drama/getDetail                      详情
    POST /api/proto/v5/drama/search                         搜索
    POST /api/proto/v5/videoUsableUrl                       取播放地址

四、说明
    * 全部用纯标准库实现（自带 AES / RSA / protobuf 编解码），TVBox 的 py 环境不需要装任何三方包。
    * ext 已按原配置内置，留空即可；填 JSON 可覆盖其中任意字段。
    * decrypt=1：首页轮播 tag/list 的 data 是 Base64 密文，要连做两次 AES-256-ECB 解密
      （先用 dataKey，再用 dataIv），decrypt=0 的服务端直接返回明文。
    * 业务接口必须用 zone 换回来的动态公钥签名，用 ext 里的 publicKey 会报 100002 RSA解密失败。
    * 本站 8 个分类由接口返回：21 电影 / 22 剧集 / 25 动漫 / 26 综艺 / 27 短剧 / 28 漫剧 / 29 直播 / 30 纪录片。
      注意 typeId 编号与 v3 后端（20 电影起）完全不同，兜底分类已按本站重写。
    * 配置示例：
        { "key": "HuaYi", "name": "华谊", "type": 3, "api": "py_HuaYi.py" }
==================================================================
"""

import base64
import json
import math
import os
import random
import re
import ssl
import time
import urllib.error
import urllib.request

try:
    from base.spider import Spider as BaseSpider
except Exception:                                   # noqa: BLE001
    BaseSpider = object

# ============================ 内置配置 ============================
# 与原 ext 完全一致；ext 传 JSON 时可逐项覆盖
DEFAULT_EXT = {
    "appName": "华谊",
    "publicKey": "MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCr8SzZhjYy+rsya1K09t8d2K50pWFoBkgUqMpKOiW+"
                 "3IEVKd4eTdvg9RSOjQ82kypL6R9BnsmrS1V8s4PVDwjQbUtYhTPPC9Hz16qY7rpD6m0d2vr09/UpW"
                 "Q5uOy9PR0QTrsioveZ+DIe9jc3C+zBCu/kZSY/R8stwJoiitki3gwIDAQAB",
    "dataKey": "V04XQZNYRWN6T0JODZFIAG5CTZB3PT0=",
    "dataIv": "OC1A06E197EF10CF3F6058CA7A803B5E",
    "pkg": "com.lxf.sncgtzxyx",
    "host": "",
    "site": "https://1851089669.cdn.123clouddisk.com/1851089669/44107727",
    "version": "6.0.0.1",
    "decrypt": "0",
}

AES_KEY = "ed5fdsgucxumegqa"                        # jar 内硬编码，AES-128 key=iv
UA_HTTP = "okhttp/3.12.1"
PAGE_SIZE = 21
FALLBACK_HOST = "http://43.240.158.154:18004"           # site 配置失效时的兜底域名（实测可用）
MEDIA_RE = re.compile(r"(?i).*\.(mp4|m3u8|flv|mkv|avi|ts|mov|mpd|m4a|wmv)(\?.*)?$")
_SSL = ssl._create_unverified_context()
_TIMEOUT = 20

# 分类筛选字段（jar 里的顺序，服务端按此顺序展示）
FILTER_KEYS = ("class", "lang", "area", "year", "extend_sort")

# 原 jar safeCategoryResp()：分类接口没数据时用的内置兜底（顺序与 jar 一致）
FALLBACK_CLASSES = [
    {"id": 21, "name": "电影", "converUrl": "{\"class\":\"\\u559c\\u5267,\\u7231\\u60c5,\\u6050\\u6016,\\u52a8\\u4f5c,\\u79d1\\u5e7b,\\u5267\\u60c5,\\u6218\\u4e89,\\u8b66\\u532a,\\u72af\\u7f6a,\\u52a8\\u753b,\\u5947\\u5e7b,\\u6b66\\u4fa0,\\u5192\\u9669,\\u67aa\\u6218,\\u6050\\u6016,\\u60ac\\u7591,\\u60ca\\u609a,\\u7ecf\\u5178,\\u9752\\u6625,\\u6587\\u827a,\\u5fae\\u7535\\u5f71,\\u53e4\\u88c5,\\u5386\\u53f2,\\u8fd0\\u52a8,\\u519c\\u6751,\\u513f\\u7ae5,\\u7f51\\u7edc\\u7535\\u5f71\",\"area\":\"\\u5927\\u9646,\\u9999\\u6e2f,\\u53f0\\u6e7e,\\u7f8e\\u56fd,\\u6cd5\\u56fd,\\u82f1\\u56fd,\\u65e5\\u672c,\\u97e9\\u56fd,\\u5fb7\\u56fd,\\u6cf0\\u56fd,\\u5370\\u5ea6,\\u610f\\u5927\\u5229,\\u897f\\u73ed\\u7259,\\u52a0\\u62ff\\u5927,\\u5176\\u4ed6\",\"lang\":\"\\u56fd\\u8bed,\\u82f1\\u8bed,\\u7ca4\\u8bed,\\u95fd\\u5357\\u8bed,\\u97e9\\u8bed,\\u65e5\\u8bed,\\u6cd5\\u8bed,\\u5fb7\\u8bed,\\u5176\\u5b83\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\\u738b\\u5b9d\\u5f3a,\\u9ec4\\u6e24,\\u5468\\u8fc5,\\u5468\\u51ac\\u96e8,\\u8303\\u51b0\\u51b0,\\u9648\\u5b66\\u51ac,\\u9648\\u4f1f\\u9706,\\u90ed\\u91c7\\u6d01,\\u9093\\u8d85,\\u6210\\u9f99,\\u845b\\u4f18,\\u6797\\u6b63\\u82f1,\\u5f20\\u5bb6\\u8f89,\\u6881\\u671d\\u4f1f,\\u5f90\\u5ce5,\\u90d1\\u607a,\\u5434\\u5f66\\u7956,\\u5218\\u5fb7\\u534e,\\u5468\\u661f\\u9a70,\\u6797\\u9752\\u971e,\\u5468\\u6da6\\u53d1,\\u674e\\u8fde\\u6770,\\u7504\\u5b50\\u4e39,\\u53e4\\u5929\\u4e50,\\u6d2a\\u91d1\\u5b9d,\\u59da\\u6668,\\u502a\\u59ae,\\u9ec4\\u6653\\u660e,\\u5f6d\\u4e8e\\u664f,\\u6c64\\u552f,\\u9648\\u5c0f\\u6625\",\"director\":\"\\u51af\\u5c0f\\u521a,\\u5f20\\u827a\\u8c0b,\\u5434\\u5b87\\u68ee,\\u9648\\u51ef\\u6b4c,\\u5f90\\u514b,\\u738b\\u5bb6\\u536b,\\u59dc\\u6587,\\u5468\\u661f\\u9a70,\\u674e\\u5b89\",\"state\":\"\\u6b63\\u7247,\\u9884\\u544a\\u7247,\\u82b1\\u7d6e\",\"version\":\"\\u9ad8\\u6e05\\u7248,\\u5267\\u573a\\u7248,\\u62a2\\u5148\\u7248,OVA,TV,\\u5f71\\u9662\\u7248\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 22, "name": "剧集", "converUrl": "{\"class\":\"\\u53e4\\u88c5,\\u6218\\u4e89,\\u9752\\u6625\\u5076\\u50cf,\\u559c\\u5267,\\u5bb6\\u5ead,\\u72af\\u7f6a,\\u52a8\\u4f5c,\\u5947\\u5e7b,\\u5267\\u60c5,\\u5386\\u53f2,\\u7ecf\\u5178,\\u4e61\\u6751,\\u60c5\\u666f,\\u5546\\u6218,\\u7f51\\u5267,\\u5176\\u4ed6\",\"area\":\"\\u5185\\u5730,\\u97e9\\u56fd,\\u9999\\u6e2f,\\u53f0\\u6e7e,\\u65e5\\u672c,\\u7f8e\\u56fd,\\u6cf0\\u56fd,\\u82f1\\u56fd,\\u65b0\\u52a0\\u5761,\\u5176\\u4ed6\",\"lang\":\"\\u56fd\\u8bed,\\u82f1\\u8bed,\\u7ca4\\u8bed,\\u95fd\\u5357\\u8bed,\\u97e9\\u8bed,\\u65e5\\u8bed,\\u5176\\u5b83\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\\u738b\\u5b9d\\u5f3a,\\u80e1\\u6b4c,\\u970d\\u5efa\\u534e,\\u8d75\\u4e3d\\u9896,\\u5218\\u6d9b,\\u5218\\u8bd7\\u8bd7,\\u9648\\u4f1f\\u9706,\\u5434\\u5947\\u9686,\\u9646\\u6bc5,\\u5510\\u5ae3,\\u5173\\u6653\\u5f64,\\u5b59\\u4fea,\\u674e\\u6613\\u5cf0,\\u5f20\\u7ff0,\\u674e\\u6668,\\u8303\\u51b0\\u51b0,\\u6797\\u5fc3\\u5982,\\u6587\\u7ae0,\\u9a6c\\u4f0a\\u740d,\\u4f5f\\u5927\\u4e3a,\\u5b59\\u7ea2\\u96f7,\\u9648\\u5efa\\u658c,\\u674e\\u5c0f\\u7490\",\"director\":\"\\u5f20\\u7eaa\\u4e2d,\\u674e\\u5c11\\u7ea2,\\u5218\\u6c5f,\\u5b54\\u7b19,\\u5f20\\u9ece,\\u5eb7\\u6d2a\\u96f7,\\u9ad8\\u5e0c\\u5e0c,\\u80e1\\u73ab,\\u8d75\\u5b9d\\u521a,\\u90d1\\u6653\\u9f99\",\"state\":\"\\u6b63\\u7247,\\u9884\\u544a\\u7247,\\u82b1\\u7d6e\",\"version\":\"\\u9ad8\\u6e05\\u7248,\\u5267\\u573a\\u7248,\\u62a2\\u5148\\u7248,OVA,TV,\\u5f71\\u9662\\u7248\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 25, "name": "动漫", "converUrl": "{\"class\":\"\\u60c5\\u611f,\\u79d1\\u5e7b,\\u70ed\\u8840,\\u63a8\\u7406,\\u641e\\u7b11,\\u5192\\u9669,\\u841d\\u8389,\\u6821\\u56ed,\\u52a8\\u4f5c,\\u673a\\u6218,\\u8fd0\\u52a8,\\u6218\\u4e89,\\u5c11\\u5e74,\\u5c11\\u5973,\\u793e\\u4f1a,\\u539f\\u521b,\\u4eb2\\u5b50,\\u76ca\\u667a,\\u52b1\\u5fd7,\\u5176\\u4ed6\",\"area\":\"\\u56fd\\u4ea7,\\u65e5\\u672c,\\u6b27\\u7f8e,\\u5176\\u4ed6\",\"lang\":\"\\u56fd\\u8bed,\\u82f1\\u8bed,\\u7ca4\\u8bed,\\u95fd\\u5357\\u8bed,\\u97e9\\u8bed,\\u65e5\\u8bed,\\u5176\\u5b83\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\",\"director\":\"\",\"state\":\"\",\"version\":\"TV\\u7248,\\u7535\\u5f71\\u7248,OVA\\u7248,\\u771f\\u4eba\\u7248\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 26, "name": "综艺", "converUrl": "{\"class\":\"\\u9009\\u79c0,\\u60c5\\u611f,\\u8bbf\\u8c08,\\u64ad\\u62a5,\\u65c5\\u6e38,\\u97f3\\u4e50,\\u7f8e\\u98df,\\u7eaa\\u5b9e,\\u66f2\\u827a,\\u751f\\u6d3b,\\u6e38\\u620f\\u4e92\\u52a8,\\u8d22\\u7ecf,\\u6c42\\u804c\",\"area\":\"\\u5185\\u5730,\\u6e2f\\u53f0,\\u65e5\\u97e9,\\u6b27\\u7f8e\",\"lang\":\"\\u56fd\\u8bed,\\u82f1\\u8bed,\\u7ca4\\u8bed,\\u95fd\\u5357\\u8bed,\\u97e9\\u8bed,\\u65e5\\u8bed,\\u5176\\u5b83\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\\u4f55\\u7085,\\u6c6a\\u6db5,\\u8c22\\u5a1c,\\u5468\\u7acb\\u6ce2,\\u9648\\u9c81\\u8c6b,\\u5b5f\\u975e,\\u674e\\u9759,\\u6731\\u519b,\\u6731\\u4e39,\\u534e\\u5c11,\\u90ed\\u5fb7\\u7eb2,\\u6768\\u6f9c\",\"director\":\"\",\"state\":\"\",\"version\":\"\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 27, "name": "短剧", "converUrl": "{\"class\":\"\\u91cd\\u751f\\u6c11\\u56fd,\\u7a7f\\u8d8a\\u5e74\\u4ee3,\\u73b0\\u4ee3\\u8a00\\u60c5,\\u53cd\\u8f6c\\u723d\\u6587,\\u5973\\u604b\\u603b\\u88c1,\\u95ea\\u5a5a\\u79bb\\u5a5a,\\u90fd\\u5e02\\u8111\\u6d1e,\\u53e4\\u88c5\\u4ed9\\u4fa0,\\u5176\\u5b83\",\"area\":\"\",\"lang\":\"\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\",\"director\":\"\",\"state\":\"\",\"version\":\"\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 28, "name": "漫剧", "converUrl": "{\"class\":\"\",\"area\":\"\",\"lang\":\"\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\",\"director\":\"\",\"state\":\"\",\"version\":\"\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 29, "name": "直播", "converUrl": "{\"class\":\"\",\"area\":\"\",\"lang\":\"\",\"year\":\"\",\"star\":\"\",\"director\":\"\",\"state\":\"\",\"version\":\"\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
    {"id": 30, "name": "纪录片", "converUrl": "{\"class\":\"\",\"area\":\"\\u5927\\u9646,\\u9999\\u6e2f,\\u53f0\\u6e7e,\\u7f8e\\u56fd,\\u6cd5\\u56fd,\\u82f1\\u56fd,\\u65e5\\u672c,\\u97e9\\u56fd,\\u5fb7\\u56fd,\\u6cf0\\u56fd,\\u5370\\u5ea6,\\u610f\\u5927\\u5229,\\u897f\\u73ed\\u7259,\\u52a0\\u62ff\\u5927,\\u5176\\u4ed6\",\"lang\":\"\\u56fd\\u8bed,\\u82f1\\u8bed,\\u7ca4\\u8bed,\\u95fd\\u5357\\u8bed,\\u97e9\\u8bed,\\u65e5\\u8bed,\\u6cd5\\u8bed,\\u5fb7\\u8bed,\\u5176\\u5b83\",\"year\":\"2026,2025,2024,2023,2022,2021,2020,2019,2018,2017,2016,2015,2014,2013,2012,2011,2010,2009,2008,2007,2006,2005,2004,2003,2002,2001,2000\",\"star\":\"\",\"director\":\"\",\"state\":\"\",\"version\":\"\",\"extend_sort\":\"\\u6700\\u65b0,\\u6700\\u70ed,\\u597d\\u8bc4\"}"},
]


# ============================ 纯 Python AES ============================

_SBOX = [
    0x63, 0x7c, 0x77, 0x7b, 0xf2, 0x6b, 0x6f, 0xc5, 0x30, 0x01, 0x67, 0x2b, 0xfe, 0xd7, 0xab, 0x76,
    0xca, 0x82, 0xc9, 0x7d, 0xfa, 0x59, 0x47, 0xf0, 0xad, 0xd4, 0xa2, 0xaf, 0x9c, 0xa4, 0x72, 0xc0,
    0xb7, 0xfd, 0x93, 0x26, 0x36, 0x3f, 0xf7, 0xcc, 0x34, 0xa5, 0xe5, 0xf1, 0x71, 0xd8, 0x31, 0x15,
    0x04, 0xc7, 0x23, 0xc3, 0x18, 0x96, 0x05, 0x9a, 0x07, 0x12, 0x80, 0xe2, 0xeb, 0x27, 0xb2, 0x75,
    0x09, 0x83, 0x2c, 0x1a, 0x1b, 0x6e, 0x5a, 0xa0, 0x52, 0x3b, 0xd6, 0xb3, 0x29, 0xe3, 0x2f, 0x84,
    0x53, 0xd1, 0x00, 0xed, 0x20, 0xfc, 0xb1, 0x5b, 0x6a, 0xcb, 0xbe, 0x39, 0x4a, 0x4c, 0x58, 0xcf,
    0xd0, 0xef, 0xaa, 0xfb, 0x43, 0x4d, 0x33, 0x85, 0x45, 0xf9, 0x02, 0x7f, 0x50, 0x3c, 0x9f, 0xa8,
    0x51, 0xa3, 0x40, 0x8f, 0x92, 0x9d, 0x38, 0xf5, 0xbc, 0xb6, 0xda, 0x21, 0x10, 0xff, 0xf3, 0xd2,
    0xcd, 0x0c, 0x13, 0xec, 0x5f, 0x97, 0x44, 0x17, 0xc4, 0xa7, 0x7e, 0x3d, 0x64, 0x5d, 0x19, 0x73,
    0x60, 0x81, 0x4f, 0xdc, 0x22, 0x2a, 0x90, 0x88, 0x46, 0xee, 0xb8, 0x14, 0xde, 0x5e, 0x0b, 0xdb,
    0xe0, 0x32, 0x3a, 0x0a, 0x49, 0x06, 0x24, 0x5c, 0xc2, 0xd3, 0xac, 0x62, 0x91, 0x95, 0xe4, 0x79,
    0xe7, 0xc8, 0x37, 0x6d, 0x8d, 0xd5, 0x4e, 0xa9, 0x6c, 0x56, 0xf4, 0xea, 0x65, 0x7a, 0xae, 0x08,
    0xba, 0x78, 0x25, 0x2e, 0x1c, 0xa6, 0xb4, 0xc6, 0xe8, 0xdd, 0x74, 0x1f, 0x4b, 0xbd, 0x8b, 0x8a,
    0x70, 0x3e, 0xb5, 0x66, 0x48, 0x03, 0xf6, 0x0e, 0x61, 0x35, 0x57, 0xb9, 0x86, 0xc1, 0x1d, 0x9e,
    0xe1, 0xf8, 0x98, 0x11, 0x69, 0xd9, 0x8e, 0x94, 0x9b, 0x1e, 0x87, 0xe9, 0xce, 0x55, 0x28, 0xdf,
    0x8c, 0xa1, 0x89, 0x0d, 0xbf, 0xe6, 0x42, 0x68, 0x41, 0x99, 0x2d, 0x0f, 0xb0, 0x54, 0xbb, 0x16,
]
_INV_SBOX = [0] * 256
for _i, _v in enumerate(_SBOX):
    _INV_SBOX[_v] = _i
_RCON = [0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1b, 0x36]


def _xt(a):
    a <<= 1
    return (a ^ 0x1B) & 0xFF if a & 0x100 else a


def _gmul(a, b):
    r = 0
    while b:
        if b & 1:
            r ^= a
        a = _xt(a)
        b >>= 1
    return r


def _expand_key(key):
    nk = len(key) // 4
    nr = nk + 6
    w = [list(key[4 * i:4 * i + 4]) for i in range(nk)]
    for i in range(nk, 4 * (nr + 1)):
        t = list(w[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [_SBOX[b] for b in t]
            t[0] ^= _RCON[i // nk]
        elif nk > 6 and i % nk == 4:
            t = [_SBOX[b] for b in t]
        w.append([w[i - nk][j] ^ t[j] for j in range(4)])
    return w, nr


def _shift_rows(s):
    # state 扁平下标 i = r + 4c，第 r 行左移 r 位
    return [s[(i % 4) + 4 * (((i // 4) + (i % 4)) & 3)] for i in range(16)]


def _inv_shift_rows(s):
    return [s[(i % 4) + 4 * (((i // 4) - (i % 4)) & 3)] for i in range(16)]


def _mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a = s[4 * c:4 * c + 4]
        out[4 * c + 0] = _gmul(a[0], 2) ^ _gmul(a[1], 3) ^ a[2] ^ a[3]
        out[4 * c + 1] = a[0] ^ _gmul(a[1], 2) ^ _gmul(a[2], 3) ^ a[3]
        out[4 * c + 2] = a[0] ^ a[1] ^ _gmul(a[2], 2) ^ _gmul(a[3], 3)
        out[4 * c + 3] = _gmul(a[0], 3) ^ a[1] ^ a[2] ^ _gmul(a[3], 2)
    return out


def _inv_mix_columns(s):
    out = [0] * 16
    for c in range(4):
        a = s[4 * c:4 * c + 4]
        out[4 * c + 0] = _gmul(a[0], 14) ^ _gmul(a[1], 11) ^ _gmul(a[2], 13) ^ _gmul(a[3], 9)
        out[4 * c + 1] = _gmul(a[0], 9) ^ _gmul(a[1], 14) ^ _gmul(a[2], 11) ^ _gmul(a[3], 13)
        out[4 * c + 2] = _gmul(a[0], 13) ^ _gmul(a[1], 9) ^ _gmul(a[2], 14) ^ _gmul(a[3], 11)
        out[4 * c + 3] = _gmul(a[0], 11) ^ _gmul(a[1], 13) ^ _gmul(a[2], 9) ^ _gmul(a[3], 14)
    return out


class AES(object):
    """AES-128/192/256，ECB/CBC + PKCS7"""

    def __init__(self, key):
        if isinstance(key, str):
            key = key.encode("utf-8")
        self.w, self.nr = _expand_key(key)

    def enc_block(self, block):
        s = [block[i] ^ self.w[i >> 2][i & 3] for i in range(16)]
        for r in range(1, self.nr + 1):
            s = [_SBOX[b] for b in s]
            s = _shift_rows(s)
            if r != self.nr:
                s = _mix_columns(s)
            base = r * 4
            s = [s[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
        return bytes(s)

    def dec_block(self, block):
        base = self.nr * 4
        s = [block[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
        for r in range(self.nr - 1, -1, -1):
            s = _inv_shift_rows(s)
            s = [_INV_SBOX[b] for b in s]
            base = r * 4
            s = [s[i] ^ self.w[base + (i >> 2)][i & 3] for i in range(16)]
            if r:
                s = _inv_mix_columns(s)
        return bytes(s)


def _pad(data):
    n = 16 - len(data) % 16
    return data + bytes([n]) * n


def _unpad(data):
    if not data:
        return data
    n = data[-1]
    return data[:-n] if 0 < n <= 16 else data


def _ecb_encrypt(text, key):
    a, data = AES(key), _pad(text.encode("utf-8"))
    return b"".join(a.enc_block(data[i:i + 16]) for i in range(0, len(data), 16))


def _ecb_decrypt(raw, key):
    a = AES(key)
    out = b"".join(a.dec_block(raw[i:i + 16]) for i in range(0, len(raw), 16))
    return _unpad(out).decode("utf-8", "replace")


def _cbc_encrypt(text, key, iv):
    a, data = AES(key), _pad(text.encode("utf-8"))
    prev, out = iv.encode("utf-8"), []
    for i in range(0, len(data), 16):
        blk = bytes(x ^ y for x, y in zip(data[i:i + 16], prev))
        prev = a.enc_block(blk)
        out.append(prev)
    return b"".join(out)


def _cbc_decrypt(raw, key, iv):
    a = AES(key)
    prev, out = iv.encode("utf-8"), []
    for i in range(0, len(raw) - len(raw) % 16, 16):
        blk = raw[i:i + 16]
        out.append(bytes(x ^ y for x, y in zip(a.dec_block(blk), prev)))
        prev = blk
    return _unpad(b"".join(out)).decode("utf-8", "replace")


def aes_ecb_b64(text, key):
    """Java: b(text, key, "ECB", null) -> Base64.encodeToString(bytes, NO_WRAP)"""
    return base64.b64encode(_ecb_encrypt(text, key)).decode()


def aes_cbc_hex(text, key, iv):
    """Java: b(text, key, "CBC", iv) -> 小写 hex"""
    return _cbc_encrypt(text, key, iv).hex()


def aes_ecb_unb64(text, key):
    return _ecb_decrypt(base64.b64decode(text), key)


def aes_cbc_unhex(text, key, iv):
    return _cbc_decrypt(bytes.fromhex(text), key, iv)


# ============================ 纯 Python RSA ============================

def _der_tlv(buf, i=0):
    tag = buf[i]
    ln = buf[i + 1]
    i += 2
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(buf[i:i + n], "big")
        i += n
    return tag, buf[i:i + ln], i + ln


def parse_public_key(b64_key):
    """X509 SubjectPublicKeyInfo -> (n, e)"""
    der = base64.b64decode(b64_key)
    tag, body, _ = _der_tlv(der)
    if tag != 0x30:
        raise ValueError("不是 X509 公钥")
    i = 0
    _, _, i = _der_tlv(body, i)                      # AlgorithmIdentifier
    tag, bits, i = _der_tlv(body, i)                 # BIT STRING
    bits = bits[1:]                                  # 去掉 unused bits 标记
    tag, seq, _ = _der_tlv(bits)
    i = 0
    _, n, i = _der_tlv(seq, i)
    _, e, i = _der_tlv(seq, i)
    return int.from_bytes(n, "big"), int.from_bytes(e, "big")


def rsa_encrypt(text, b64_key, n_e=None):
    """等价于 JCE Cipher("RSA/ECB/PKCS1Padding").init(ENCRYPT_MODE, publicKey)
       -> PKCS#1 v1.5 type 2 填充：0x00 0x02 <随机非零> 0x00 <明文>"""
    n, e = n_e or parse_public_key(b64_key)
    k = (n.bit_length() + 7) // 8
    data = text.encode("utf-8")
    if len(data) > k - 11:
        raise ValueError("明文超出 RSA 长度限制")
    ps_len = k - len(data) - 3
    ps = bytearray()
    while len(ps) < ps_len:
        b = os.urandom(1)[0]
        if b:
            ps.append(b)
    m = int.from_bytes(b"\x00\x02" + bytes(ps) + b"\x00" + data, "big")
    return base64.b64encode(pow(m, e, n).to_bytes(k, "big")).decode()


# ============================ 纯 Python protobuf ============================

def _varint(n):
    if n < 0:
        n += 1 << 64
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def pb_str(num, val):
    raw = val.encode("utf-8") if isinstance(val, str) else val
    return _varint(num << 3 | 2) + _varint(len(raw)) + raw


def pb_int(num, val):
    return _varint(num << 3) + _varint(int(val))


def pb_parse(buf):
    """-> [(field, wire, value)]，wire=0 整数、2 bytes、5 int32、1 fixed64"""
    out, i, size = [], 0, len(buf)
    while i < size:
        key, shift = 0, 0
        while True:
            b = buf[i]
            i += 1
            key |= (b & 0x7F) << shift
            shift += 7
            if not b & 0x80:
                break
        num, wire = key >> 3, key & 7
        if wire == 0:
            val, shift = 0, 0
            while True:
                b = buf[i]
                i += 1
                val |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
            out.append((num, 0, val))
        elif wire == 1:
            out.append((num, 1, int.from_bytes(buf[i:i + 8], "little")))
            i += 8
        elif wire == 2:
            ln, shift = 0, 0
            while True:
                b = buf[i]
                i += 1
                ln |= (b & 0x7F) << shift
                shift += 7
                if not b & 0x80:
                    break
            out.append((num, 2, buf[i:i + ln]))
            i += ln
        elif wire == 5:
            out.append((num, 5, int.from_bytes(buf[i:i + 4], "little")))
            i += 4
        else:
            break
    return out


def pb_get(fields, num, default=None):
    for n, w, v in fields:
        if n == num:
            return v
    return default


def pb_getall(fields, num):
    return [v for n, w, v in fields if n == num]


def pb_text(fields, num, default=""):
    v = pb_get(fields, num)
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return default


def pb_headers(buf):
    """map<string,string> -> dict（每个 entry: key=1, value=2）"""
    out = {}
    for n, w, v in pb_parse(buf):
        if w != 2:
            continue
        entry = pb_parse(v)
        k, val = pb_text(entry, 1), pb_text(entry, 2)
        if k:
            out[k] = val
    return out


# ============================ 工具函数 ============================

_ALNUM = "1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def rand_str(n):
    """原 jar f(n)：n-1 位随机 + 结尾补一个 '='"""
    return "".join(random.choice(_ALNUM) for _ in range(n - 1)) + "="


def media_url(url):
    return bool(url) and bool(MEDIA_RE.match(url))


# ============================ Spider ============================

class Spider(BaseSpider):

    def __init__(self):
        self.ext = dict(DEFAULT_EXT)
        self.host = DEFAULT_EXT["host"]
        self.public_key = DEFAULT_EXT["publicKey"]
        self.data_key = DEFAULT_EXT["dataKey"]
        self.data_iv = DEFAULT_EXT["dataIv"]
        self.version = DEFAULT_EXT["version"]
        self.vapp = self.version.replace(".", "")
        self.decrypt = DEFAULT_EXT["decrypt"]
        self._rsa = None
        self.dynamic_key = ""                        # zone 换回来的动态公钥
        self._rsa_dyn = None

    # ------------------------ 生命周期 ------------------------

    def getName(self):
        return "HuaYi"

    def isVideoFormat(self, url):
        return False

    def manualVideoCheck(self):
        return False

    def init(self, extend=""):
        if extend:
            try:
                conf = json.loads(extend) if isinstance(extend, str) else dict(extend)
                if isinstance(conf, dict):
                    self.ext.update({k: v for k, v in conf.items() if v not in (None, "")})
            except Exception as err:                 # noqa: BLE001
                print("[HuaYi] ext 解析失败: {0}".format(err))

        self.host = str(self.ext.get("host") or "").rstrip("/")
        self.public_key = self.ext.get("publicKey") or DEFAULT_EXT["publicKey"]
        self.data_key = self.ext.get("dataKey") or DEFAULT_EXT["dataKey"]
        self.data_iv = self.ext.get("dataIv") or DEFAULT_EXT["dataIv"]
        self.version = str(self.ext.get("version") or DEFAULT_EXT["version"])
        self.vapp = self.version.replace(".", "")
        self.decrypt = str(self.ext.get("decrypt") or "0")

        # host 为空时按 jar 的做法去 site 里取 domain
        if not self.host:
            self.host = self._host_from_site(self.ext.get("site")) or FALLBACK_HOST
        if not self.host:
            print("[HuaYi] 未拿到 host，接口将全部失败")

        # 公钥解析结果缓存，省掉每次请求的 DER 解析
        try:
            self._rsa = parse_public_key(self.public_key)
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 公钥解析失败: {0}".format(err))
            self._rsa = None

        print("[HuaYi] host={0} version={1} decrypt={2}".format(
            self.host, self.version, self.decrypt))

        # 原 jar init() 末尾：先换动态公钥，业务接口必须用它签名
        self.dynamic_key, self._rsa_dyn = "", None
        if self.host:
            self._fetch_zone()

    @staticmethod
    def _host_from_site(site):
        if not site:
            return ""
        try:
            text = _http_get(site, {"User-Agent": UA_HTTP})
            domain = json.loads(text).get("domain") or ""
            return domain.rstrip("/")
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] site 配置读取失败: {0}".format(err))
            return ""

    def _fetch_zone(self):
        """原 jar init()：POST /api/v5/find/app/zone 换动态公钥（str2~str5 拼接）

        注意两处签名原文不同：
          * 请求头 publicParams 里的 sig  = RSA(ts + random + vApp)，用 ext 公钥
          * 请求体 RSARequest 里的 sign  = RSA(ts + random)，不带 vApp
        字段号：RSARequest{1 timestamp, 2 sign, 3 fake1, 4 random_str, 5 fake2}
        """
        try:
            headers = self._session()[2]             # 此时 dynamic_key 为空，用 ext 公钥
            ts = int(time.time() * 1000)
            rnd = rand_str(16)
            sign = rsa_encrypt("{0}{1}".format(ts, rnd), self.public_key, self._rsa)
            body = (pb_int(1, ts) + pb_str(2, sign) + pb_str(3, rand_str(16)) +
                    pb_str(4, rnd) + pb_str(5, rand_str(16)))
            fields = pb_parse(_http_post(self.host + "/api/v5/find/app/zone", body, headers))
            code, msg = pb_get(fields, 1, 0), pb_text(fields, 2)
            data = pb_get(fields, 3)
            if isinstance(data, bytes):
                parts = {n: v.decode("utf-8", "replace")
                         for n, w, v in pb_parse(data) if w == 2}
                key = "".join(parts.get(i, "") for i in (2, 3, 4, 5))
                if key:
                    self.dynamic_key = key
                    self._rsa_dyn = parse_public_key(key)
                    return True
            print("[HuaYi] 动态公钥不可用(code={0})，继续用内置公钥签名".format(code))
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] zone 请求失败: {0}".format(err))
        return False

    # ------------------------ 加密请求 ------------------------

    def _device(self, ts, rnd16):
        """原 jar d()：设备信息 JSON"""
        uid = self.ext.get("uuid") or "A1B2C3D4E5F60718293A4B5C6D7E8F90"
        return {
            "country": "CN",
            "vName": self.version,
            "cpuId": "MT6893Z%2FCZA",
            "young": 0,
            "facturer": "Xiaomi",
            "pkg": self.ext.get("pkg") or DEFAULT_EXT["pkg"],
            "uuid": uid,
            "resolution": "1080x2272",
            "mac": "02%3A00%3A00%3A00%3A00%3A00",
            "abid": "397",
            "model": "M2012K11AC",
            "plat": "android",
            "udid": uid,
            "dpi": "440",
            "net": "1",
            "lang": "zh",
            "brand": "Xiaomi",
            "density": "2.75",
            "appName": self.ext.get("appName") or DEFAULT_EXT["appName"],
            "cpu": "arm64-v8a",
            "chid": "10000",
            "carrier": "%E8%81%94%E9%80%9A",
            "_vOsCode": 30,
            "vOs": "11",
            "v": 1,
            "tenantId": "",
            "vApp": self.vapp,
            "device": 0,
            "androidID": "a1b2c3d4e5f60718",
        }

    def _headers(self, ts, rnd16, sig, accept="application/x-protobuf",
                 content_type="application/x-protobuf"):
        """原 jar c()：session 头（sig / sig2 / sig3 与 ts、random_str 必须同源）"""
        dev = self._device(ts, rnd16)
        sig2 = aes_ecb_b64("{0}{1}".format(ts, rnd16), self.data_iv)
        dev["sig"] = sig
        dev["random_str"] = rnd16
        dev["timestamp"] = ts
        dev["sig2"] = sig2[:8]
        dev["sig3"] = sig2[8:]
        params = aes_cbc_hex(json.dumps(dev, ensure_ascii=False, separators=(",", ":")),
                             AES_KEY, AES_KEY)
        return {
            "User-Agent": UA_HTTP,
            "Accept": accept,
            "Content-Type": content_type,
            "publicParams": json.dumps({"paramsData": params}, separators=(",", ":")),
        }

    def _session(self, accept="application/x-protobuf", content_type="application/x-protobuf"):
        ts = int(time.time() * 1000)
        rnd16 = rand_str(16)
        # 拿到动态公钥后一律用它，ext 公钥只在换公钥那一步用
        key = self.dynamic_key or self.public_key
        sig = rsa_encrypt("{0}{1}{2}".format(ts, rnd16, self.vapp), key,
                          self._rsa_dyn if self.dynamic_key else self._rsa)
        return ts, rnd16, self._headers(ts, rnd16, sig, accept, content_type)

    def _post(self, path, params):
        """原 jar g() + c()：SecureRequest -> ApiResult.data"""
        ts, _rnd16, headers = self._session()
        qs = "&".join("{0}={1}".format(k, v) for k, v in params.items()
                      if v not in (None, ""))
        # 原 jar：随机前缀是 f(8)，同时作为 random_str 字段回传
        prefix = rand_str(8)
        blob = prefix + aes_ecb_b64(qs + str(ts), self.data_key)
        body = (pb_str(1, blob[:20]) + pb_str(2, blob[20:]) +
                pb_str(3, rand_str(20)) + pb_int(4, ts) + pb_str(5, prefix))
        raw = _http_post(self.host + path, body, headers)
        return self._unwrap(raw)

    @staticmethod
    def _unwrap(raw):
        top = pb_parse(raw)
        code = pb_get(top, 1, 0)
        msg = pb_text(top, 2)
        if code not in (0, 200):
            print("[HuaYi] 接口返回 code={0} msg={1}".format(code, msg))
        data = pb_get(top, 3)
        return data if isinstance(data, bytes) else b""

    # ------------------------ 解析 ------------------------

    @staticmethod
    def _cover(bean_fields):
        cover = pb_get(bean_fields, 2)
        if not isinstance(cover, bytes):
            return ""
        sub = pb_parse(cover)
        return pb_text(sub, 2) or pb_text(sub, 1)          # thumbnail_path / path

    def _vod(self, bean_fields):
        return {
            "vod_id": str(pb_get(bean_fields, 3, "")),
            "vod_name": pb_text(bean_fields, 5),
            "vod_pic": self._cover(bean_fields),
            "vod_remarks": pb_text(bean_fields, 13),
        }

    def _page(self, data, page):
        """DramaBeanPage -> {list, page, pagecount, limit, total}"""
        fields = pb_parse(data) if data else []
        videos = [self._vod(pb_parse(v)) for v in pb_getall(fields, 1)]
        videos = [v for v in videos if v["vod_name"]]
        total = pb_get(fields, 16, 0) or 0
        limit = PAGE_SIZE
        if total:
            pagecount = max(1, int(math.ceil(total / float(limit))))
        else:
            pagecount = 9999 if videos else 0          # 有数据但没总数时才兜底
        return {
            "list": videos,
            "page": int(page) if str(page).isdigit() else 1,
            "pagecount": pagecount,
            "limit": limit,
            "total": total or 999999,
        }

    # ------------------------ 首页 ------------------------

    def _categories(self):
        """原 jar safeCategoryResp()：getCategory 没数据就用内置分类兜底"""
        try:
            text = _http_get(self.host + "/api/v3/drama/getCategory?orderBy=type_id",
                             {"User-Agent": UA_HTTP, "Accept": "application/json"})
            items = json.loads(text).get("data") or []
            if items:
                return items
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 分类接口不可用，改用内置分类: {0}".format(err))
        return FALLBACK_CLASSES

    def homeContent(self, filter_=True):
        classes, filters = [], {}
        items = self._categories()

        for item in items:
            name = item.get("name") or ""
            if name == "公告":                        # jar 里跳过公告
                continue
            tid = str(item.get("id") or "")
            classes.append({"type_id": tid, "type_name": name})

            conf = item.get("converUrl") or ""
            if not conf:
                continue
            try:
                conf = json.loads(conf)
            except Exception:                        # noqa: BLE001
                continue
            groups = []
            for key in FILTER_KEYS:
                vals = str(conf.get(key) or "").strip()
                if not vals:
                    continue
                values = [{"n": v, "v": v} for v in vals.split(",") if v]
                if values:
                    groups.append({"key": key, "name": key, "value": values})
            if groups:
                filters[tid] = groups

        return {"class": classes, "filters": filters}

    def homeVideoContent(self):
        """首页轮播：GET /api/ex/v3/security/tag/list（需要 publicParams 头）"""
        videos, seen = [], set()
        try:
            headers = self._session(accept="application/json",
                                    content_type="application/json; charset=utf-8")[2]
            text = _http_get(self.host + "/api/ex/v3/security/tag/list", headers)
            data = json.loads(text).get("data")
            if isinstance(data, str):
                if not data:
                    return {"list": []}
                data = self._maybe_decrypt(data)
                data = json.loads(data)
            for group in (data or []):
                for section in (group.get("sections") or []):
                    for item in (section.get("vodList") or []):
                        vid = str(item.get("id") or "")
                        name = item.get("name") or ""
                        if not vid or not name or vid in seen:
                            continue
                        seen.add(vid)
                        videos.append({
                            "vod_id": vid,
                            "vod_name": name,
                            "vod_pic": (item.get("coverImage") or {}).get("path") or "",
                            "vod_remarks": item.get("remark") or "",
                        })
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 轮播获取失败: {0}".format(err))
        return {"list": videos}

    def _maybe_decrypt(self, text):
        """decrypt != 0 时原 App 用 dataKey / dataIv 连续解两层"""
        if self.decrypt == "0":
            return text
        try:
            return aes_ecb_unb64(aes_ecb_unb64(text, self.data_key), self.data_iv)
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 轮播解密失败: {0}".format(err))
            return text

    # ------------------------ 分类 ------------------------

    def categoryContent(self, tid, pg, filter_, extend):
        params = {
            "pagesize": str(PAGE_SIZE),
            "typeId1": str(tid),
            "page": str(pg),
            "vodOrderBy": (extend or {}).get("extend_sort") or "最新",
            "vodArea": (extend or {}).get("area") or "",
            "vodLang": (extend or {}).get("lang") or "",
            "vodClass": (extend or {}).get("class") or "",
            "vodYear": (extend or {}).get("year") or "",
        }
        try:
            return self._page(self._post("/api/proto/v5/drama/category", params), pg)
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 分类请求失败: {0}".format(err))
            return {"list": [], "page": 1, "pagecount": 0, "limit": PAGE_SIZE, "total": 0}

    # ------------------------ 详情 ------------------------

    def detailContent(self, ids):
        vid = ids[0] if isinstance(ids, (list, tuple)) else ids
        try:
            data = self._post("/api/proto/v5/drama/getDetail", {"id": vid})
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 详情请求失败: {0}".format(err))
            return {"list": []}
        if not data:
            return {"list": []}

        f = pb_parse(data)
        play_from, play_url = [], []
        groups = {}
        for v in pb_getall(f, 29):
            vf = pb_parse(v)
            source = pb_text(vf, 10) or "华谊"
            title = pb_text(vf, 2)
            # 直播频道这类条目 title 只是序号，真名在 title_old(3) 里
            old = pb_text(vf, 3)
            if (not title or title.isdigit()) and old and not old.isdigit():
                title = old
            path = pb_text(vf, 4)
            if not path:
                continue
            # 非直链时，把播放参数打包成 base64 JSON，交给 playerContent 再换真实地址
            if not media_url(path):
                payload = {"vodPlayFrom": pb_text(vf, 9), "playUrl": path}
                path = base64.b64encode(
                    json.dumps(payload, separators=(",", ":")).encode()).decode()
            groups.setdefault(source, []).append("{0}${1}".format(title, path))

        # 原 App 用 LinkedHashMap，保持出现顺序
        order = []
        for v in pb_getall(f, 29):
            source = pb_text(pb_parse(v), 10) or "华谊"
            if source not in order:
                order.append(source)
        for source in order:
            if groups.get(source):
                play_from.append(source)
                play_url.append("#".join(groups[source]))

        vod = {
            "vod_id": str(vid),
            "vod_name": pb_text(f, 9),
            "vod_pic": self._cover(f),
            "vod_year": str(pb_get(f, 18, "") or ""),
            "vod_area": pb_text(f, 1),
            "vod_actor": pb_text(f, 25),
            "vod_director": pb_text(f, 12),
            "vod_remarks": pb_text(f, 26),
            "vod_class": pb_text(f, 13),
            "vod_tag": pb_text(f, 13),
            "vod_content": pb_text(f, 6),
            "vod_play_from": "$$$".join(play_from),
            "vod_play_url": "$$$".join(play_url),
        }
        return {"list": [vod]}

    # ------------------------ 搜索 ------------------------

    def searchContent(self, key, quick, pg="1"):
        params = {"searchKeys": key, "page": str(pg), "pagesize": str(PAGE_SIZE)}
        try:
            return self._page(self._post("/api/proto/v5/drama/search", params), pg)
        except Exception as err:                     # noqa: BLE001
            print("[HuaYi] 搜索失败: {0}".format(err))
            return {"list": [], "page": 1, "pagecount": 0, "limit": PAGE_SIZE, "total": 0}

    # ------------------------ 播放 ------------------------

    def playerContent(self, flag, pid, vip_flags):
        url = pid
        if not media_url(pid):
            try:
                payload = json.loads(base64.b64decode(pid).decode("utf-8"))
            except Exception as err:                 # noqa: BLE001
                print("[HuaYi] 播放参数解析失败: {0}".format(err))
                return {"parse": 0, "url": "", "header": ""}
            params = {
                "vodPlayFrom": str(payload.get("vodPlayFrom") or ""),
                "playUrl": str(payload.get("playUrl") or ""),
            }
            try:
                data = self._post("/api/proto/v5/videoUsableUrl", params)
            except Exception as err:                 # noqa: BLE001
                print("[HuaYi] 取播放地址失败: {0}".format(err))
                return {"parse": 0, "url": "", "header": ""}
            f = pb_parse(data) if data else []
            url = pb_text(f, 1)
            headers = pb_headers(pb_get(f, 6, b"")) if pb_get(f, 6) else {}
            return {"parse": 0, "url": url, "header": headers}

        return {"parse": 0, "url": url, "header": {"User-Agent": UA_HTTP}}


# ============================ HTTP ============================

def _http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=_TIMEOUT, context=_SSL) as resp:
        return resp.read().decode("utf-8", "replace")


def _http_post(url, data, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    req.get_method = lambda: "POST"
    with urllib.request.urlopen(req, timeout=_TIMEOUT, context=_SSL) as resp:
        return resp.read()


# ============================ 命令行自测 ============================

if __name__ == "__main__":
    import sys

    sp = Spider()
    action = sys.argv[1] if len(sys.argv) > 1 else "home"
    arg = sys.argv[2] if len(sys.argv) > 2 else ""
    sp.init(arg if action == "ext" else "")
    out = None

    if action == "home":
        out = sp.homeContent(True)
    elif action == "video":
        out = sp.homeVideoContent()
    elif action == "cate":
        out = sp.categoryContent(arg or "1", "1", True, {"area": "", "year": ""})
    elif action == "search":
        out = sp.searchContent(arg or "长津湖", False)
    elif action == "detail":
        out = sp.detailContent([arg or "198224"])
    elif action == "play":
        d = sp.detailContent([arg or "198224"])["list"][0]
        first = d["vod_play_url"].split("$$$")[0].split("#")[0].split("$", 1)[1]
        out = sp.playerContent("", first, None)

    if out is not None:
        print(json.dumps(out, ensure_ascii=False, indent=2)[:3000])
