# coding=utf-8
# !/usr/bin/python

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
import random
import base64
import html
import json
import time
import sys
import re
import os

sys.path.append('..')

xurl = "https://kafeizhibo.cc"
headerx1 = 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
headerx = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 6.1; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/50.0.2661.87 Safari/537.36'
          }
class Spider(Spider):
    global xurl
    global headerx

    def getName(self):
        return "首页"

    def init(self, extend):
        pass

    def isVideoFormat(self, url):
        pass

    def manualVideoCheck(self):
        pass

    def homeContent(self, filter):
        result = {}
        result = {"class": [{"type_id": "schedule", "type_name": "全部赛程"},
                            {"type_id": "archor", "type_name": "直播中"},
                            {"type_id": "recordings", "type_name": "全部回放"}],

                  "list": [],
                  "filters": {"schedule": [{"key": "球类","name": "球类",
                                     "value": [{"n": "全部", "v": "all"},
                                               {"n": "热门", "v": "hot"},
                                               {"n": "足球", "v": "1"},
                                               {"n": "篮球", "v": "2"},
                                               {"n": "网球", "v": "3"},
                                               {"n": "台球", "v": "19"}]}],
                              "archor": [{"key": "球类", "name": "球类",
                                            "value": [{"n": "全部", "v": "all"},
                                                      {"n": "热门", "v": "hot"},
                                                      {"n": "足球", "v": "1"},
                                                      {"n": "篮球", "v": "2"},
                                                      {"n": "网球", "v": "3"},
                                                      {"n": "台球", "v": "19"}]}],
                              "recordings": [{"key": "球类",
                                              "name": "球类",
                                              "value": [{"n": "全部", "v": "all"},
                                               {"n": "热门", "v": "hot"},
                                               {"n": "足球", "v": "1"},
                                               {"n": "篮球", "v": "2"},
                                               {"n": "网球", "v": "3"},
                                               {"n": "台球", "v": "19"}]},
                                             {"key": "球队",
                                              "name": "球队",
                                              "value": [{"n": "全部", "v": ""},
                                                        {"n": "世界杯", "v": "世界杯"},
                                                        {"n": "NBA", "v": "NBA"},
                                                        {"n": "WNBA", "v": "WNBA"},
                                                        {"n": "西甲", "v": "西甲"},
                                                        {"n": "欧青U19", "v": "欧青U19"},
                                                        {"n": "欧青u17", "v": "欧青u17"},
                                                        {"n": "韩K4联", "v": "韩K4联"},
                                                        {"n": "韩K3联", "v": "韩K3联"},
                                                        {"n": "韩K2联", "v": "韩K2联"},
                                                        {"n": "日篮B1", "v": "日篮B1"},
                                                        {"n": "欧青u17", "v": "欧青u17"},
                                                        {"n": "U17亚洲杯", "v": "U17亚洲杯"},
                                                        {"n": "中U21", "v": "中U21"},
                                                        {"n": "澳首U23", "v": "澳首U23"}]}
                                             ]}}

        return result

    def categoryContent(self, cid, pg, filter, ext):
        result = {}
        videos = []
        if pg:
            page = int(pg)
        else:
            page = 1
        if cid == 'schedule':
            QL = ext.get('球类', 'all')
            url = f'{xurl}/api/v1/{cid}?type={QL}&page={str(page)}&size=30&league=h5'
            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            data = json.loads(res)['data']
            for match in data:
                home_score  = match['home_score']
                away_score = match['away_score']
                league_name = match['league_name']
                home = match['home_team']
                away = match['away_team']
                name = (f"{home_score}：{away_score}  {home} vs {away}")
                pic = match['home_team_logo']
                remarks = match['start_time']
                remark = (f"{league_name}  {remarks}")
                archors = match['archors']
                ids = []
                for item in archors:
                    bf_name = item['name']
                    bf_url = item['stream_url']
                    ids.append(f"{bf_name}${bf_url}")
                id = '#'.join(ids)
                video = {
                    "vod_id": id,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remark
                }
                videos.append(video)
        elif cid == 'archor':
            timestamp = str(int(time.time() * 1000))
            QL = ext.get('球类', 'all')
            url = f'{xurl}/api/v1/{cid}?type={QL}&_t={timestamp}'
            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            data = json.loads(res)['data']
            for match in data:
                home_score  = match['home_score']
                away_score = match['away_score']
                league_name = match['league_name']
                names1 = match['home_team']
                names2 = match['away_team']
                name = (f"{home_score}：{away_score}  {names1} vs {names2}")
                match_info = match.get('match_info')
                if match_info and isinstance(match_info, dict):
                    pic = match_info.get('home_team_logo', '')
                else:
                    pic = ''
                remarks1 = match['league_name']
                remarks2 = match['name']
                remark = (f"{remarks1}  {remarks2}线路 {home_score}：{away_score}")
                ids = []
                bf_name = match['name']
                bf_url = match['stream_url']
                ids.append(f"{bf_name}${bf_url}")
                id = '#'.join(ids)
                video = {
                    "vod_id": id,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remark
                }
                videos.append(video)
        elif cid == 'recordings':
            QL = ext.get('球类', 'all')
            QD = ext.get('球队', '')
            url = f'{xurl}/api/v1/{cid}?page={str(page)}&size=20&type={QL}&league={QD}'
            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            data = json.loads(res)['data']
            for match in data:
                home_score  = match['home_score']
                away_score = match['away_score']
                league_name = match['league_name']
                home = match['home_team']
                away = match['away_team']
                name = (f"{home_score}：{away_score}  {home} vs {away}")
                pic = match['home_team_logo']
                remarks = match['start_time']
                remark = (f"{league_name}  {remarks}")
                archors = match['match_id']
                url_h = f'@@@{xurl}/api/v1/match/{archors}/{cid}'
                id = url_h
                video = {
                    "vod_id": id,
                    "vod_name": name,
                    "vod_pic": pic,
                    "vod_remarks": remark
                }
                videos.append(video)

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
        xianlu = '咖啡直播'
        if did.startswith('@@@'):
            fenge = did.split("@@@")
            url = f"{fenge[1]}"
            detail = requests.get(url=url, headers=headerx)
            detail.encoding = "utf-8"
            res = detail.text
            data = json.loads(res)['data']['replays']
            ids = []
            for item in data:
                bf_name = item['title']
                bf_url = item['video_url']
                ids.append(f"{bf_name}${bf_url}")
            bofang = '#'.join(ids)
        else:
            bofang = did
        videos.append({
            "vod_play_from": xianlu,
            "vod_play_url": bofang
                     })
        result['list'] = videos
        return result

    def playerContent(self, flag, id, vipFlags):
        fenge = id.split("http")
        id = f"http{fenge[1]}"
        url = id

        result = {}
        result["parse"] = 0
        result["playUrl"] = ''
        result["url"] = url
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