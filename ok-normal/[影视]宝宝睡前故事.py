# coding=utf-8
# !/usr/bin/python

"""

作者 丢丢喵 🚓 内容均从互联网收集而来 仅供交流学习使用 版权归原创者所有 如侵犯了您的权益 请通知作者 将及时删除侵权内容
                    ====================Diudiumiao====================

"""

from Crypto.Util.Padding import unpad
from Crypto.Util.Padding import pad
from urllib.parse import unquote
from Crypto.Cipher import ARC4
from urllib.parse import quote
from base.spider import Spider
from Crypto.Cipher import AES
from datetime import datetime
from bs4 import BeautifulSoup
from base64 import b64decode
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

xurl = "https://vyourtime.com"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
          }

headers = {
    'accept': 'application/json',
    'accept-language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
    'cache-control': 'no-cache',
    'content-type': 'application/json',
    'lang': 'zh',
    'origin': 'https://beddystories.com',
    'pragma': 'no-cache',
    'priority': 'u=1, i',
    'referer': 'https://beddystories.com/',
    'sec-ch-ua': '"Microsoft Edge";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-fetch-dest': 'empty',
    'sec-fetch-mode': 'cors',
    'sec-fetch-site': 'cross-site',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0',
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

    def homeContent(self, filter):
        result = {}
        result = {"class": self._get_home_categories()}
        return result

    def _get_home_categories(self):
        return [{"type_id": "fairy-tales", "type_name": "童话故事"},
                {"type_id": "fable", "type_name": "寓言故事"},
                {"type_id": "fantasy", "type_name": "奇幻冒险"},
                {"type_id": "bedtime", "type_name": "睡前短篇"},
                {"type_id": "folk", "type_name": "民间传说"},
                {"type_id": "education", "type_name": "成长教育"},
                {"type_id": "science", "type_name": "科普启蒙"}]

    def homeVideoContent(self):
        pass

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        videos = []
        page = self._parse_page(pg)
        json_data = self._build_category_request_data(page, cid)
        response_data = self._fetch_category_data(json_data)
        videos = self._process_category_videos(response_data)
        result = {'list': videos}
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = 90
        result['total'] = 999999
        return result

    def _parse_page(self, pg):
        return int(pg) if pg else 1

    def _build_category_request_data(self, page, cid):
        return {
            'page': str(page),
            'searchKey': 'type',
            'searchValue': cid,
               }

    def _fetch_category_data(self, json_data):
        urlz = f'{xurl}/api/story/category'
        response = requests.post(url=urlz, headers=headers, json=json_data)
        return response.json()

    def _process_category_videos(self, response_data):
        videos = []
        for vod in response_data['data']['list']:
            video = self._create_video_item(vod)
            if video:
                videos.append(video)
        return videos

    def _create_video_item(self, vod):
        id = vod['urlSlug']
        if not self._is_valid_id(id):
            return None
        name = vod['title']
        pic = vod['coverImage']
        remark = vod.get('createTime', '暂无备注')
        return {
            "vod_id": id,
            "vod_name": name,
            "vod_pic": pic,
            "vod_remarks": remark
               }

    def _is_valid_id(self, id):
        return len(id) >= 3 and id[-3:].isdigit()

    def detailContent(self, ids):
        did = ids[0]
        result = {}
        videos = []
        response_data = self._fetch_detail_data(did)
        video_info = self._extract_video_info(response_data, did)
        videos.append(video_info)
        result['list'] = videos
        return result

    def _fetch_detail_data(self, did):
        json_data = {}
        urlz = f'{xurl}/api/story/query/{did}'
        response = requests.post(url=urlz, headers=headers, json=json_data)
        return response.json()

    def _extract_video_info(self, response_data, did):
        content = self._process_content(response_data)
        director = self._extract_director(response_data)
        actor = self._extract_actor(response_data)
        remarks = self._extract_remarks(response_data)
        year = self._extract_year(response_data)
        area = self._extract_area(response_data)
        bofang = self._extract_play_url(response_data)
        return {
            "vod_id": did,
            "vod_director": director,
            "vod_actor": actor,
            "vod_remarks": remarks,
            "vod_year": year,
            "vod_area": area,
            "vod_content": content,
            "vod_play_from": "宝宝睡前专线",
            "vod_play_url": bofang
               }

    def _extract_director(self, response_data):
        return response_data.get('data', {}).get('title', '')

    def _extract_actor(self, response_data):
        return response_data.get('data', {}).get('storyTypeName', '')

    def _extract_remarks(self, response_data):
        return response_data.get('data', {}).get('ageRangeName', '')

    def _extract_year(self, response_data):
        return response_data.get('data', {}).get('createTime', '')

    def _extract_area(self, response_data):
        return response_data.get('data', {}).get('countryCodeName', '')

    def _extract_play_url(self, response_data):
        return response_data['data']['audio']

    def _process_content(self, response_data):
        content = '😸丢丢为您介绍剧情📢  ' + response_data.get('data', {}).get('content', '')
        content = re.sub(r'!\[.*?\]\(.*?\)', '', content)
        content = re.sub(r'\n\s*\n', '\n', content).strip().replace('\n', '')
        return content

    def playerContent(self, flag, id, vipFlags):
        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = id
        result["header"] = self._get_header()
        return result

    def _get_header(self):
        return headerx

    def searchContentPage(self, key, quick, pg):
        pass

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










