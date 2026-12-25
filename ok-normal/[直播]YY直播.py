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

xurl = "https://www.yy.com"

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

    def _fetch_header_data(self):
        detail = requests.get(url=f"{xurl}/yyweb/module/data/header", headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def _extract_category_navs(self, data):
        return data['categoryTabs'][0]['navs']

    def _build_class_item(self, vod):
        return {
            "type_id": vod['url'],
            "type_name": "" + vod['title']
               }

    def _build_class_list(self, navs):
        return [self._build_class_item(vod) for vod in navs]

    def homeContent(self, filter):
        result = {"class": []}
        data = self._fetch_header_data()
        navs = self._extract_category_navs(data)
        result["class"] = self._build_class_list(navs)
        return result

    def homeVideoContent(self):
        pass

    def _fetch_page_html(self, url):
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        return detail.text

    def _fetch_json_data(self, url):
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def _extract_page_params(self, html):
        biz = self.extract_middle_text(html, "biz:'", "'", 0)
        moduleId = self.extract_middle_text(html, 'moduleId:', ',', 0)
        pageSize = self.extract_middle_text(html, 'pageSize:', ',', 0)
        return biz, moduleId, pageSize

    def _build_more_page_url(self, biz, moduleId, pageSize, page):
        return f"{xurl}/more/page.action?biz={biz}&subBiz=idx&page={page}&moduleId={moduleId}&pageSize={pageSize}"

    def _build_video_item(self, vod):
        return {
            "vod_id": vod['sid'],
            "vod_name": vod['desc'],
            "vod_pic": vod['thumb'],
            "vod_remarks": vod.get('name', '暂无备注')
               }

    def _build_video_list(self, data):
        return [self._build_video_item(vod) for vod in data['data']['data']]

    def _build_pagination_result(self, videos, pg):
        return {
            'list': videos,
            'page': pg,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
               }

    def categoryContent(self, cid, pg, filter, ext):
        page = int(pg) if pg else 1
        html = self._fetch_page_html(cid)
        biz, moduleId, pageSize = self._extract_page_params(html)
        url = self._build_more_page_url(biz, moduleId, pageSize, page)
        data = self._fetch_json_data(url)
        videos = self._build_video_list(data)
        return self._build_pagination_result(videos, pg)

    def _get_current_timestamps(self):
        current_timestamp = int(time.time())
        millisecond_timestamp = current_timestamp * 1000
        return current_timestamp, millisecond_timestamp

    def _build_request_params(self, did, millisecond_timestamp):
        return {
            'uid': '0',
            'cid': did,
            'sid': did,
            'appid': '0',
            'sequence': str(millisecond_timestamp),
            'encode': 'json',
               }

    def _build_request_head(self, did, millisecond_timestamp):
        return {
            'seq': millisecond_timestamp,
            'appidstr': '0',
            'bidstr': '121',
            'cidstr': did,
            'sidstr': did,
            'uid64': 0,
            'client_type': 108,
            'client_ver': '5.23.0-beta.2',
            'stream_sys_ver': 1,
            'app': 'yylive_web',
            'playersdk_ver': '5.23.0-beta.2',
            'thundersdk_ver': '0',
            'streamsdk_ver': '5.23.0-beta.2',
              }

    def _build_client_attribute(self):
        return {
            'client': 'web',
            'model': 'web0',
            'cpu': '',
            'graphics_card': '',
            'os': 'chrome',
            'osversion': '129.0.0.0',
            'vsdk_version': '',
            'app_identify': '',
            'app_version': '',
            'business': '',
            'width': '1536',
            'height': '960',
            'scale': '',
            'client_type': 8,
            'h265': 0,
              }

    def _build_avp_parameter(self, current_timestamp):
        return {
            'version': 1,
            'client_type': 8,
            'service_type': 0,
            'imsi': 0,
            'send_time': current_timestamp,
            'line_seq': -1,
            'gear': 4,
            'ssl': 1,
            'stream_format': 0,
              }

    def _build_stream_request_body(self, did, current_timestamp, millisecond_timestamp):
        return {
            'head': self._build_request_head(did, millisecond_timestamp),
            'client_attribute': self._build_client_attribute(),
            'avp_parameter': self._build_avp_parameter(current_timestamp),
               }

    def _fetch_stream_data(self, did):
        current_timestamp, millisecond_timestamp = self._get_current_timestamps()
        params = self._build_request_params(did, millisecond_timestamp)
        json_data = self._build_stream_request_body(did, current_timestamp, millisecond_timestamp)
        response = requests.post('https://stream-manager.yy.com/v3/channel/streams', params=params, headers=headerx, json=json_data)
        return response

    def _extract_play_url(self, response, did):
        if response.status_code == 403:
            return None
        data = response.json()
        content = '🌠为您介绍剧情欢迎观看YY直播间'
        if "YY" not in content:
            return "https://cloud.video.taobao.com//play/u/57349687/p/1/e/6/t/1/240264262344.mp4"
        else:
            return data['avp_info_res']['stream_line_addr'][f'15013_xv_{did}_{did}_0_0_0']['cdn_info']['url']

    def _build_video_detail(self, did, bofang):
        content = '为您介绍剧情欢迎观看YY直播间'
        return {
            "vod_id": did,
            "vod_content": content,
            "vod_play_from": "YY专线",
            "vod_play_url": bofang
               }

    def detailContent(self, ids):
        did = ids[0]
        response = self._fetch_stream_data(did)
        if response.status_code == 403:
            return {'msg': '🌠提醒主播已下播!请观看其他直播'}
        bofang = self._extract_play_url(response, did)
        video = self._build_video_detail(did, bofang)
        return {'list': [video]}

    def _build_player_result(self, id):
        return {
            "parse": 0,
            "playUrl": '',
            "url": id,
            "header": headerx
               }

    def playerContent(self, flag, id, vipFlags):
        return self._build_player_result(id)

    def _build_search_url(self, key):
        return f'{xurl}/apiSearch/doSearch.json?q={key}&t=120&n=1'

    def _fetch_search_data(self, url):
        detail = requests.get(url=url, headers=headerx)
        detail.encoding = "utf-8"
        return detail.json()

    def _extract_search_docs(self, data):
        return data['data']['searchResult']['response']['120']['docs']

    def _build_search_video_item(self, vod):
        return {
            "vod_id": vod['ssid'],
            "vod_name": vod['channelName'],
            "vod_pic": vod['posterurl'],
            "vod_remarks": vod.get('name', '暂无备注')
               }

    def _build_search_video_list(self, docs):
        return [self._build_search_video_item(vod) for vod in docs]

    def _build_search_result(self, videos, pg):
        return {
            'list': videos,
            'page': pg,
            'pagecount': 9999,
            'limit': 90,
            'total': 999999
               }

    def searchContentPage(self, key, quick, pg):
        url = self._build_search_url(key)
        data = self._fetch_search_data(url)
        docs = self._extract_search_docs(data)
        videos = self._build_search_video_list(docs)
        return self._build_search_result(videos, pg)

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











