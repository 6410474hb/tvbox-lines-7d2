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
import hashlib
import base64
import json
import time
import sys
import re
import os

sys.path.append('..')

xurl = "https://sportsapi.ydtseo.cn"

headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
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

    def extract_middle_text(self, text, start_str, end_str, pl, start_index1: str = '', end_index2: str = ''):
        if pl == 3:
            plx = []
            while True:
                start_index = text.find(start_str)
                if start_index == -1:
                    break
                end_index = text.find(end_str, start_index + len(start_str))
                if end_index == -1:
                    break
                middle_text = text[start_index + len(start_str):end_index]
                plx.append(middle_text)
                text = text.replace(start_str + middle_text + end_str, '')
            if len(plx) > 0:
                purl = ''
                for i in range(len(plx)):
                    matches = re.findall(start_index1, plx[i])
                    output = ""
                    for match in matches:
                        match3 = re.search(r'(?:^|[^0-9])(\d+)(?:[^0-9]|$)', match[1])
                        if match3:
                            number = match3.group(1)
                        else:
                            number = 0
                        if 'http' not in match[0]:
                            output += f"#{match[1]}${number}{xurl}{match[0]}"
                        else:
                            output += f"#{match[1]}${number}{match[0]}"
                    output = output[1:]
                    purl = purl + output + "$$$"
                purl = purl[:-3]
                return purl
            else:
                return ""
        else:
            start_index = text.find(start_str)
            if start_index == -1:
                return ""
            end_index = text.find(end_str, start_index + len(start_str))
            if end_index == -1:
                return ""

        if pl == 0:
            middle_text = text[start_index + len(start_str):end_index]
            return middle_text.replace("\\", "")

        if pl == 1:
            middle_text = text[start_index + len(start_str):end_index]
            matches = re.findall(start_index1, middle_text)
            if matches:
                jg = ' '.join(matches)
                return jg

        if pl == 2:
            middle_text = text[start_index + len(start_str):end_index]
            matches = re.findall(start_index1, middle_text)
            if matches:
                new_list = [f'{item}' for item in matches]
                jg = '$$$'.join(new_list)
                return jg

    def generate_jiemi(self, pull, starttime):
        KEY = "02019d98d6084be641cbf67ce3aa65fc"
        base_url_prefix = self._extract_base_url(pull)
        stream_name = self._extract_stream_name(pull)
        tx_time_hex = self._convert_time_to_hex(starttime)
        tx_secret = self._generate_tx_secret(KEY, stream_name, tx_time_hex)
        full_url = self._construct_full_url(base_url_prefix, stream_name, tx_secret, tx_time_hex)
        return full_url

    def _extract_base_url(self, pull):
        url_parts = pull.rsplit('/', 1)
        return url_parts[0] + '/'

    def _extract_stream_name(self, pull):
        url_parts = pull.rsplit('/', 1)
        stream_file_with_ext = url_parts[1]
        return stream_file_with_ext.rsplit('.', 1)[0]

    def _convert_time_to_hex(self, starttime):
        tx_time_ms = starttime * 1000
        return hex(tx_time_ms)[2:]

    def _generate_tx_secret(self, key, stream_name, tx_time_hex):
        sign_string = f"{key}{stream_name}{tx_time_hex}"
        return hashlib.md5(sign_string.encode('utf-8')).hexdigest()

    def _construct_full_url(self, base_url_prefix, stream_name, tx_secret, tx_time_hex):
        return f"{base_url_prefix}{stream_name}.flv?txSecret={tx_secret}&txTime={tx_time_hex}"

    def homeContent(self, filter):
        result = {}
        result["class"] = self._get_home_classes()
        return result

    def _get_home_classes(self):
        return [
            {"type_id": "2@直播", "type_name": "足球直播"},
            {"type_id": "1@直播", "type_name": "篮球直播"},
            {"type_id": "football@赛程", "type_name": "足球赛程"},
            {"type_id": "basketball@赛程", "type_name": "篮球赛程"}
               ]

    def homeVideoContent(self):
        pass

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        videos = []
        page = self._parse_page_number(pg)
        category_parts = self._split_category_id(cid)
        if '直播' in category_parts[1]:
            videos = self._get_live_videos(category_parts[0], page)
        else:
            videos = self._get_schedule_videos(category_parts[0], page)
        result = self._build_result(videos, pg)
        return result

    def _parse_page_number(self, pg):
        if pg:
            return int(pg)
        else:
            return 1

    def _split_category_id(self, cid):
        return cid.split("@")

    def _get_live_videos(self, class_id, page):
        videos = []
        url = f'{xurl}/api/v1/live/getPcLiveList?limit=50&class_id={class_id}&page={str(page)}'
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        data = detail.json()
        for vod in data['data']:
            video = self._build_live_video_item(vod)
            videos.append(video)
        return videos

    def _get_schedule_videos(self, sport_type, page):
        videos = []
        url = f'{xurl}/api/v3/{sport_type}/getMatchAllList?page={str(page)}'
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        data = detail.json()
        for vod in data['data'][0]['list']:
            video = self._build_schedule_video_item(vod)
            videos.append(video)
        return videos

    def _build_live_video_item(self, vod):
        return {
            "vod_id": f"{vod['starttime']}@{vod['pull']}",
            "vod_name": vod['title'],
            "vod_pic": vod['thumb'],
            "vod_remarks": f"主播{vod['user']['user_nicename']} 人气{vod['user']['viewnum']}"
               }

    def _build_schedule_video_item(self, vod):
        return {
            "vod_id": "https://service.easylink.cc/kodo/object/3f52882d-7f88-4585-b28e-31c099f005f2_1.mp4",
            "vod_name": f"{vod['home_team']['name_zh']}-{vod['away_team']['name_zh']}",
            "vod_pic": vod['home_team']['logo'],
            "vod_remarks": datetime.datetime.fromtimestamp(vod['match_time']).strftime('%Y-%m-%d %H:%M:%S')
               }

    def _build_result(self, videos, pg):
        result = {
            'list': videos,
            'page': pg,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
                 }
        return result

    def detailContent(self, ids):
        did = ids[0]
        result = {}
        videos = []
        xianlu = ''
        bofang = ''
        xianlu, bofang = self._process_content_detail(did)
        videos.append(self._build_video_item(did, xianlu, bofang))
        result['list'] = videos
        return result

    def _process_content_detail(self, did):
        if '@' in did:
            return self._process_live_content(did)
        else:
            return self._process_schedule_content(did)

    def _process_live_content(self, did):
        fenge = did.split("@")
        bofang = self.generate_jiemi(fenge[1], int(fenge[0]))
        xianlu = '直播'
        return xianlu, bofang

    def _process_schedule_content(self, did):
        detail = requests.get(url=did, headers=headerx)
        detail.encoding = "utf-8"
        data = detail.json()
        bofang = data.get('download_url', '')
        xianlu = '赛程'
        return xianlu, bofang

    def _build_video_item(self, did, xianlu, bofang):
        return {
            "vod_id": did,
            "vod_play_from": xianlu,
            "vod_play_url": bofang
               }

    def playerContent(self, flag, id, vipFlags):
        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = id
        result["header"] = headerx
        return result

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






