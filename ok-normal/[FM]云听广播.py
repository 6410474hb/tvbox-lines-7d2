# coding=utf-8
# !/usr/bin/python

"""

作者 丢丢喵 内容均从互联网收集而来 仅供交流学习使用 严禁用于商业用途 请于24小时内删除
         ====================Diudiumiao====================

"""

from Crypto.Util.Padding import unpad
from Crypto.Util.Padding import pad
from urllib.parse import urlparse
from urllib.parse import unquote
from Crypto.Cipher import ARC4
from urllib.parse import quote
from base.spider import Spider
from Crypto.Cipher import AES
from datetime import datetime
from bs4 import BeautifulSoup
from base64 import b64decode
import concurrent.futures
import urllib.request
import urllib.parse
import datetime
import binascii
import requests
import hashlib
import base64
import json
import time
import sys
import re
import os

sys.path.append('..')

xurl = "https://ytmsout.radio.cn"   # https://www.radio.cn/pc-portal/home/index.html

app_key = "f0fc4c668392f9f9a447e48584c214ee"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
          }

class Spider(Spider):

    def getName(self):
        return "丢丢喵"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def searchContentPage(self, key, quick, pg):
        pass

    def homeVideoContent(self):
        pass

    def get_sign(self, timestamp, key):
        raw_str = self.build_sign_string(timestamp, key)
        sign = self.generate_md5_upper(raw_str)
        return sign

    def build_sign_string(self, timestamp, key):
        return f"timestamp={timestamp}&key={key}"

    def generate_md5_upper(self, raw_str):
        return hashlib.md5(raw_str.encode('utf-8')).hexdigest().upper()

    def homeContent(self, filter):
        result = {"class": []}
        url = self.build_home_url()
        timestamp = self.get_timestamp()
        sign = self.get_sign(timestamp, app_key)
        headers = self.build_headers(timestamp, sign)
        data = self.get_home_data(url, headers)
        self.process_home_data(data, result)
        return result

    def build_home_url(self):
        return f"{xurl}/web/appProvince/list/all"

    def get_timestamp(self):
        return str(int(time.time() * 1000))

    def build_headers(self, timestamp, sign):
        return {
            'accept': '*/*',
            'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
            'cache-control': 'no-cache',
            'content-type': 'application/json',
            'equipmentid': '0000',
            'origin': 'https://www.radio.cn',
            'platformcode': 'WEB',
            'pragma': 'no-cache',
            'priority': 'u=1, i',
            'referer': 'https://www.radio.cn/',
            'sec-ch-ua': '"Microsoft Edge";v="143", "Chromium";v="143", "Not A(Brand";v="24"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'sec-fetch-dest': 'empty',
            'sec-fetch-mode': 'cors',
            'sec-fetch-site': 'same-site',
            'sign': sign,
            'timestamp': timestamp,
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0',
               }

    def get_home_data(self, url, headers):
        detail = requests.get(url=url, headers=headers)
        detail.encoding = "utf-8"
        return detail.json()

    def process_home_data(self, data, result):
        for vod in data['data']:
            self.process_province_item(vod, result)

    def process_province_item(self, vod, result):
        name = vod['provinceName']
        skip_names = ["国家"]
        if name in skip_names:
            return
        id = vod['provinceCode']
        result["class"].append({"type_id": id, "type_name": name})

    def generate_headers(self, params, key):
        timestamp = self.get_timestamp_ms()
        param_str = self.build_param_string(params)
        sign_text = self.build_sign_text(param_str, timestamp, key)
        sign = self.generate_sign(sign_text)
        headers = self.build_header_dict(timestamp, sign)
        return headers

    def get_timestamp_ms(self):
        return str(int(time.time() * 1000))

    def build_param_string(self, params):
        sorted_keys = sorted(params.keys())
        return "&".join([f"{k}={params[k]}" for k in sorted_keys])

    def build_sign_text(self, param_str, timestamp, key):
        return f"{param_str}&timestamp={timestamp}&key={key}"

    def generate_sign(self, sign_text):
        return hashlib.md5(sign_text.encode('utf-8')).hexdigest().upper()

    def build_header_dict(self, timestamp, sign):
        return {
            'equipmentId': '0000',
            'platformCode': 'WEB',
            'content-type': 'application/json',
            'timestamp': timestamp,
            'sign': sign,
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
               }

    def categoryContent(self, cid, pg, filter, ext):
        url = self.build_category_url()
        params = self.build_category_params(cid)
        headers = self.generate_headers(params, app_key)
        data = self.get_category_data(url, params, headers)
        videos = self.process_category_data(data)
        result = self.build_category_result(videos, pg)
        return result

    def build_category_url(self):
        return f'{xurl}/web/appBroadcast/list'

    def build_category_params(self, cid):
        return {'categoryId': '0','provinceCode': cid}

    def get_category_data(self, url, params, headers):
        detail = requests.get(url, params=params, headers=headers)
        detail.encoding = "utf-8"
        return detail.json()

    def process_category_data(self, data):
        videos = []
        for vod in data['data']:
            video = self.extract_category_video_info(vod)
            videos.append(video)
        return videos

    def extract_category_video_info(self, vod):
        return {"vod_id": f"{vod['playUrlLow']}@@@{vod['mp3PlayUrlLow']}","vod_name": vod['title'],"vod_pic": vod['image']}

    def build_category_result(self, videos, pg):
        result = {'list': videos}
        result['page'] = pg
        result['pagecount'] = 1
        result['limit'] = 90
        result['total'] = 999999
        return result

    def detailContent(self, ids):
        did = self.get_first_id(ids)
        fenge = self.split_id(did)
        bofang = self.build_play_string(fenge)
        videos = self.build_video_info(did, bofang)
        result = self.build_detail_result(videos)
        return result

    def get_first_id(self, ids):
        return ids[0]

    def split_id(self, did):
        return did.split("@@@")

    def build_play_string(self, fenge):
        return "信号1" + '$' + fenge[1] + '#' + "信号2" + '$' + fenge[0]

    def build_video_info(self, did, bofang):
        return [{"vod_id": did,"vod_play_from": "广播专线","vod_play_url": bofang}]

    def build_detail_result(self, videos):
        result = {}
        result['list'] = videos
        return result

    def playerContent(self, flag, id, vipFlags):
        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = id
        result["header"] = headerx
        return result

    def searchContent(self, key, quick, pg="1"):
        return self.searchContentPage(key, quick, '1')

    def localProxy(self, params):
        if params['type'] == "m3u8":
            return self.proxyM3u8(params)
        elif params['type'] == "media":
            return self.proxyMedia(params)
        elif params['type'] == "ts":
            return self.proxyTs(params)
        return None









