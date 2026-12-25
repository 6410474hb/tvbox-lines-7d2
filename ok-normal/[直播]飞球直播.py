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

xurl = "https://apc.j8w1d1r1p4g4q6t.cc"  # 首页 https://fqzb8.com/home

headerx = {
    'User-Agent': 'Mozilla/5.0 (Linux; U; Android 8.0.0; zh-cn; Mi Note 2 Build/OPR1.170623.032) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/61.0.3163.128 Mobile Safari/537.36 XiaoMi/MiuiBrowser/10.1.1'
          }

headerf = {
    'Host': 'apc.j8w1d1r1p4g4q6t.cc',
    'Connection': 'keep-alive',
    'sec-ch-ua-platform': '"Windows"',
    'sec-ch-ua': '"Microsoft Edge";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
    'api-version': '8',
    'sec-ch-ua-mobile': '?0',
    'device': '3',
    'imei': 'a76914bb415ac47db431be5febd6ab9d',
    'dun-imei': 'jtajSKVz675EIxBFRFKHjZGEaEhuBygM',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0',
    'Accept': 'application/json, text/plain, */*',
    'version': '1.0.0',
    'Origin': 'https://fqzb8.com',
    'Sec-Fetch-Site': 'cross-site',
    'Sec-Fetch-Mode': 'cors',
    'Sec-Fetch-Dest': 'empty',
    'Referer': 'https://fqzb8.com/',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6',
    'Accept-Encoding': 'gzip, deflate'
          }

class Spider(Spider):

    def getName(self):
        return "首页"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeContent(self, filter):
        result = {"class": []}
        channels = self._fetch_channels()
        result["class"] = self._process_channels(channels)
        return result

    def _fetch_channels(self):
        detail = requests.get(url=f"{xurl}/v14/channel/list", headers=headerx, verify=False)
        detail.encoding = "utf-8"
        data = detail.json()
        return data['data']

    def _process_channels(self, channels):
        result = []
        skip_names = ["推荐"]
        for vod in channels:
            name = vod['channel_name']
            if name in skip_names:
                continue
            id = vod['channel_id']
            result.append({"type_id": id, "type_name": name})
        return result

    def homeVideoContent(self):
        videos = []
        rooms = self._fetch_rooms()
        videos = self._process_rooms(rooms)
        result = {'list': videos}
        return result

    def _fetch_rooms(self):
        url = f"{xurl}/v14/live/getlist?channel_id=68&page=0&page_size=36"
        detail = requests.get(url=url, headers=headerx, verify=False)
        detail.encoding = "utf-8"
        data = detail.json()
        return data['data'][0]['rooms']

    def _process_rooms(self, rooms):
        videos = []
        for vod in rooms:
            name = vod['room_title']
            id = f"{vod.get('match_id')}@{vod.get('chatroom_id')}@{vod.get('sport_id')}"
            pic = vod['screenshot_url']
            video = {
                "vod_id": id,
                "vod_name": name,
                "vod_pic": pic
                    }
            videos.append(video)
        return videos

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        page = self._parse_page(pg)
        rooms = self._fetch_category_rooms(cid, page)
        videos = self._process_rooms(rooms)
        result = self._build_category_result(videos, pg)
        return result

    def _parse_page(self, pg):
        if pg:
            return int(pg) - 1
        else:
            return 0

    def _fetch_category_rooms(self, cid, page):
        url = f"{xurl}/v14/live/getlist?channel_id={cid}&page={str(page)}&page_size=36"
        detail = requests.get(url=url, headers=headerx, verify=False)
        detail.encoding = "utf-8"
        data = detail.json()
        return data['data'][0]['rooms']

    def _process_rooms(self, rooms):
        videos = []
        for vod in rooms:
            name = vod['room_title']
            id = f"{vod.get('match_id')}@{vod.get('chatroom_id')}@{vod.get('sport_id')}"
            pic = vod['screenshot_url']
            video = {
                "vod_id": id,
                "vod_name": name,
                "vod_pic": pic
                    }
            videos.append(video)
        return videos

    def _build_category_result(self, videos, pg):
        result = {'list': videos}
        result['page'] = pg
        result['pagecount'] = 9999
        result['limit'] = 90
        result['total'] = 999999
        return result

    def detailContent(self, ids):
        did = ids[0]
        result = {}
        videos = []
        fenge = did.split("@")
        if fenge[0] == '0':
            bofang = self._get_room_play_urls(fenge[1])
        else:
            bofang = self._get_match_play_urls(fenge)
        videos.append({
            "vod_id": did,
            "vod_play_from": "体育线路",
            "vod_play_url": bofang
                      })
        result['list'] = videos
        return result

    def _get_room_play_urls(self, room_id):
        url = f"{xurl}/v1/room?room_id={room_id}&sport_id=1"
        detail = requests.get(url=url, headers=headerx, verify=False)
        detail.encoding = "utf-8"
        data = detail.json()
        bofang = ''
        for sou in data['data']['play_flow']:
            id = f"{sou['play_url']}@0"
            name = sou['name']
            bofang = bofang + name + '$' + id + '#'
        return bofang[:-1]

    def _get_match_play_urls(self, fenge):
        url = f"{xurl}/v1/room?room_id={fenge[1]}&sport_id={fenge[2]}&match_id={fenge[0]}"
        detail = requests.get(url=url, headers=headerf, verify=False)
        detail.encoding = "utf-8"
        data = detail.json()
        id = f"{data['data']['pull_rtmp_url']}@1"
        id1 = f"{data['data']['pull_flv_url']}@1"
        name = "标清1"
        name1 = "标清2"
        return name + '$' + id1 + '#' + name1 + '$' + id

    def playerContent(self, flag, id, vipFlags):
        fenge = id.split("@")
        url, headerz = self._get_player_config(fenge)
        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = url
        result["header"] = headerz
        return result

    def _get_player_config(self, fenge):
        if fenge[1] == '0':
            return self._get_room_player_config(fenge[0])
        else:
            return self._get_match_player_config(fenge[0])

    def _get_room_player_config(self, url):
        headerz = {
            'User-Agent': 'Mozilla/5.0 (Linux; U; Android 8.0.0; zh-cn; Mi Note 2 Build/OPR1.170623.032) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/61.0.3163.128 Mobile Safari/537.36 XiaoMi/MiuiBrowser/10.1.1'
                  }
        return url, headerz

    def _get_match_player_config(self, url):
        headerz = {
            'Host': 'apc.j8w1d1r1p4g4q6t.cc',
            'sec-ch-ua-platform': '"Windows"',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0',
            'sec-ch-ua': '"Microsoft Edge";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
            'sec-ch-ua-mobile': '?0',
            'Accept': '*/*',
            'Origin': 'https://fqzb8.com',
            'Sec-Fetch-Site': 'cross-site',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Dest': 'empty',
            'Referer': 'https://fqzb8.com',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive'
                  }
        return url, headerz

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




