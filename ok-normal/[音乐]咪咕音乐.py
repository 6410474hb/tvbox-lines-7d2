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
import base64
import json
import time
import sys
import re
import os

sys.path.append('..')

xurl = "https://app.c.nf.migu.cn"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
          }

headers = {
   'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0',
   'channel': '014X031',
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

    def homeVideoContent(self):
        pass

    def homeContent(self, filter):
        result = {"class": []}
        url = self.build_home_url()
        data = self.fetch_home_data(url)
        classes = self.extract_home_classes(data)
        result["class"] = classes
        return result

    def build_home_url(self):
        return f'{xurl}/pc/bmw/rank/rank-index/v1.0'

    def fetch_home_data(self, url):
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def extract_home_classes(self, data):
        classes = []
        for vods in data['data']['contents']:
            for vod in vods['contents']:
                classes.append(self.parse_class_item(vod))
        return classes

    def parse_class_item(self, vod):
        name = vod['rankName']
        id = vod['rankId']
        return {"type_id": id, "type_name": name}

    def categoryContent(self, cid, pg, filter, ext):
        params = self.build_category_params(cid)
        data = self.fetch_category_data(params)
        videos = self.parse_category_videos(data)
        pagecount = self.calculate_pagecount(videos)
        return self.build_category_result(videos, pg, pagecount)

    def build_category_params(self, cid):
        return {'rankType': '','period': '','rankId': cid,}

    def fetch_category_data(self, params):
        url = f'{xurl}/pc/bmw/rank/rank-info/v1.0'
        detail = requests.get(url=url, params=params, headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def parse_category_videos(self, data):
        videos = []
        for vod in data['data']['contents']:
            if self.is_vip_video(vod):
                continue
            videos.append(self.parse_video_item(vod))
        return videos

    def is_vip_video(self, vod):
        return vod['vip'] == "1"

    def parse_video_item(self, vod):
        return {
            "vod_id": f"{vod['resId']}@{vod['copyrightId']}@{vod['resType']}",
            "vod_name": vod['txt'],
            "vod_pic": vod['img'],
            "vod_year": vod.get('txt3', '暂无备注'),
            "vod_remarks": vod.get('txt2', '暂无备注')
               }

    def calculate_pagecount(self, videos):
        return 1 if len(videos) <= 90 else 9999

    def build_category_result(self, videos, pg, pagecount):
        result = {'list': videos}
        result['page'] = pg
        result['pagecount'] = pagecount
        result['total'] = 90
        result['limit'] = len(videos)
        return result

    def detailContent(self, ids):
        did = ids[0]
        fenge = did.split("@")
        params = self.build_detail_params(fenge)
        url_value = self.fetch_play_url(params)
        videos = [self.build_video_data(did, url_value)]
        return self.build_result(videos)

    def build_detail_params(self, fenge):
        return {'scene': '','netType': '01','resourceType': fenge[2],'copyrightId': fenge[1],'contentId': fenge[0],'toneFlag': 'PQ',}

    def fetch_play_url(self, params):
        url = f'{xurl}/MIGUM3.0/strategy/pc/listen/v1.0'
        detail = requests.get(url=url, params=params, headers=headers)
        detail.encoding = "utf-8"
        data = detail.json()
        return data['data']['url']

    def build_video_data(self, did, url_value):
        return {"vod_id": did,"vod_play_from": "咪咕音乐","vod_play_url": url_value}

    def build_result(self, videos):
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

    def searchContentPage(self, key, quick, pg):
        page = self.get_page_number(pg)
        params = self.build_search_params(key, page)
        data = self.fetch_search_data(params)
        videos = self.parse_search_videos(data)
        return self.build_search_result(videos, pg)

    def get_page_number(self, pg):
        return int(pg) if pg else 1

    def build_search_params(self, key, page):
        return {'text': key,'pageNo': page,'pageSize': '30',}

    def fetch_search_data(self, params):
        url = f'https://app.u.nf.migu.cn/pc/resource/song/item/search/v1.0'
        detail = requests.get(url=url, params=params, headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def parse_search_videos(self, data):
        videos = []
        for vod in data:
            if self.is_download_only(vod):
                continue
            videos.append(self.parse_search_video(vod))
        return videos

    def is_download_only(self, vod):
        return 'downloadTags' in vod

    def parse_search_video(self, vod):
        return {
            "vod_id": f"{vod['contentId']}@{vod['copyrightId']}@{vod['resourceType']}",
            "vod_name": vod['songName'],
            "vod_pic": vod['img1'],
            "vod_remarks": vod.get('playNumDesc', '暂无备注')
               }

    def build_search_result(self, videos, pg):
        result = {'list': videos}
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = 90
        result['total'] = 999999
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






