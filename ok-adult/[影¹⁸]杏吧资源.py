# -*- coding: utf-8 -*-
import sys, re, json, time
import requests, urllib3
from urllib.parse import quote

urllib3.disable_warnings()
sys.path.append('..')
try:
    from base.spider import Spider as BaseSpider
except ImportError:
    class BaseSpider: pass

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36"
TAG = "杏吧资源🌐"

SITES = [
    "https://xingba111.com",
    "https://api.xgbbk8.com",
    "https://sex8zy1.com",
    "https://sex8zy2.com",
    "https://sex8zy3.com",
    "https://sex8zy4.com",
    "https://sex8zy5.com",
    "https://sex8zy6.com",
    "https://sex8zy7.com",
    "https://sex8zy8.com",
    "https://sex8zy9.com",
]

HDR = {
    "User-Agent": UA,
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def _j(v):
    return json.dumps(v, ensure_ascii=False)


def _parse(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return v
    return v


def formatCodeAndNamefromName(vod_nameText):
    raw = (vod_nameText or "").strip()
    vod_remarks = ""
    vod_name = raw
    m = re.match(r"^([A-Z0-9]+(?:[-–—\s]+[A-Z0-9]+)*)(?:[-–—\s]+)(.*)$", raw, re.I)
    if m:
        code = (m.group(1) or "").strip()
        rest = (m.group(2) or "").strip()
        if code:
            vod_remarks = code
        if rest:
            vod_name = rest
    return vod_remarks, vod_name


class Spider(BaseSpider):
    def __init__(self):
        self.host = SITES[1]
        self.timeout = 15
        self.session = requests.Session()
        self.session.verify = False
        self.session.trust_env = False
        self._err = ""

    def getName(self):
        return "杏吧资源"

    def isVideoFormat(self, url):
        return ".m3u8" in url or ".mp4" in url

    def manualVideoCheck(self):
        return False

    def destroy(self):
        try:
            self.session.close()
        except Exception:
            pass

    def init(self, extend=""):
        cfg = {}
        if isinstance(extend, dict):
            cfg = extend
        elif isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                cfg = json.loads(extend)
            except Exception:
                cfg = {}
        if cfg.get("host"):
            self.host = str(cfg["host"]).strip().rstrip("/")
        if cfg.get("timeout"):
            try:
                self.timeout = max(5, int(cfg["timeout"]))
            except Exception:
                pass
        self.session.verify = False

    def _req(self, url, method="get", headers=None, data=None):
        h = dict(HDR)
        if headers:
            h.update(headers)
        try:
            if method.lower() == "post":
                r = self.session.post(url, headers=h, data=data, timeout=self.timeout, verify=False)
            else:
                r = self.session.get(url, headers=h, timeout=self.timeout, verify=False)
        except Exception as e:
            self._err = "请求异常：%s" % e
            return None
        if r.status_code >= 400:
            self._err = "HTTP %s" % r.status_code
            return None
        try:
            return r.json()
        except Exception:
            return r.text

    def _mk(self, url):
        if url.startswith("http"):
            return url
        return self.host + url

    def _abs(self, p):
        if not p:
            return ""
        if p.startswith("//"):
            return "https:" + p
        if p.startswith("/"):
            return self.host + p
        if not p.startswith("http"):
            return self.host + "/" + p.lstrip("/")
        return p

    def _diag(self, msg, extra=""):
        return {
            "vod_id": "diag",
            "vod_name": "【诊断】" + str(msg)[:58],
            "vod_pic": "",
            "vod_remarks": ("点开看原因：" + str(extra)[:60]) if extra else "点开看完整原因",
        }

    def homeContent(self, filter=False):
        api = "%s/api.php/provide/vod/?ac=list" % self.host
        data = self._req(api)
        classes = []
        if isinstance(data, dict):
            raw = data.get("class") or []
            for it in raw:
                try:
                    pid = int(it.get("type_pid", 0))
                except Exception:
                    pid = 0
                if pid == 0 or pid == 98:
                    continue
                tid = it.get("type_id")
                nm = it.get("type_name") or str(tid)
                if tid is None:
                    continue
                classes.append({"type_id": str(tid), "type_name": nm})
        if not classes:
            return {
                "class": [{"type_id": "1", "type_name": "全部"}],
                "filters": {},
                "list": [self._diag(self._err or "分类获取失败", api)],
            }
        return {"class": classes, "filters": {}, "list": []}

    def homeVideoContent(self):
        return {"list": []}

    def categoryContent(self, tid, pg="1", filter=None, extend=None, **kwargs):
        page = int(pg) if str(pg).isdigit() else 1
        api = "%s/index.php/ajax/data?mid=1&tid=%s&page=%d&limit=30" % (self.host, tid, page)
        data = self._req(api)
        if not isinstance(data, dict):
            return {"list": [self._diag(self._err or "分类接口无响应", api)],
                    "page": page, "pagecount": page, "limit": 20, "total": 0}
        items = []
        for it in data.get("list") or []:
            vid = it.get("vod_id")
            if vid is None:
                continue
            remarks, name = formatCodeAndNamefromName(it.get("vod_name") or "")
            items.append({
                "vod_id": str(vid),
                "vod_name": name,
                "vod_pic": self._abs(it.get("vod_pic") or ""),
                "vod_remarks": remarks,
                "vod_year": str(it.get("vod_pubdate") or it.get("vod_year") or ""),
                "vod_area": it.get("vod_area") or "",
                "vod_lang": it.get("vod_lang") or "",
                "vod_actor": "",
                "vod_director": "",
                "land": 1,
                "ratio": 4 / 3,
            })
        try:
            pc = int(data.get("pagecount") or page)
        except Exception:
            pc = page
        total = data.get("total") or len(items)
        return {"list": items, "page": page, "pagecount": max(pc, page),
                "limit": len(items) or 20, "total": total}

    def detailContent(self, ids):
        vid = str(ids[0] if isinstance(ids, list) else ids).strip()
        api = "%s/api.php/provide/vod/?ac=detail&ids=%s" % (self.host, quote(vid))
        data = self._req(api)
        if not isinstance(data, dict):
            return {"list": [{
                "vod_id": vid, "vod_name": "详情取回失败", "vod_pic": "",
                "vod_year": "", "vod_area": "", "vod_lang": "",
                "vod_actor": "", "vod_director": "", "vod_remarks": "详情失败",
                "vod_content": "【诊断】%s\n【接口】%s" % (self._err, api),
                "vod_play_from": "杏吧线路", "vod_play_url": "正片$",
            }]}
        src = (data.get("list") or [None])[0]
        if not src:
            return {"list": [{
                "vod_id": vid, "vod_name": "详情为空", "vod_pic": "",
                "vod_year": "", "vod_area": "", "vod_lang": "",
                "vod_actor": "", "vod_director": "", "vod_remarks": "无详情数据",
                "vod_content": "【诊断】接口未返回 list",
                "vod_play_from": "杏吧线路", "vod_play_url": "正片$",
            }]}
        remarks, name = formatCodeAndNamefromName(src.get("vod_name") or vid)
        play_from = src.get("vod_play_from") or "杏吧线路"
        play_url = src.get("vod_play_url") or ""
        if not play_url:
            play_url = "正片$"
            play_from = "杏吧线路"
        return {"list": [{
            "vod_id": str(src.get("vod_id") or vid),
            "vod_name": name or str(src.get("vod_name") or vid),
            "vod_pic": self._abs(src.get("vod_pic") or ""),
            "vod_year": str(src.get("vod_pubdate") or src.get("vod_year") or ""),
            "vod_area": src.get("vod_area") or "",
            "vod_lang": src.get("vod_lang") or "",
            "vod_actor": src.get("vod_actor") or "",
            "vod_director": src.get("vod_director") or "",
            "vod_remarks": remarks,
            "vod_content": src.get("vod_content") or "",
            "vod_play_from": play_from,
            "vod_play_url": play_url,
        }]}

    def searchContent(self, key, quick=False, pg="1", **kwargs):
        page = int(pg) if str(pg).isdigit() else 1
        kw = quote(str(key), safe="")
        api = "%s/index.php/ajax/suggest?mid=1&wd=%s&limit=30" % (self.host, kw)
        data = self._req(api)
        if not isinstance(data, dict):
            return {"list": [self._diag(self._err or "搜索无响应", api)],
                    "page": page, "pagecount": page, "limit": 20, "total": 0}
        items = []
        for it in data.get("list") or []:
            sid = it.get("id")
            if sid is None:
                continue
            items.append({
                "vod_id": str(sid),
                "vod_name": it.get("name") or str(sid),
                "vod_pic": self._abs(it.get("pic") or ""),
                "vod_remarks": "",
            })
        try:
            pc = int(data.get("pagecount") or page)
        except Exception:
            pc = page
        return {"list": items, "page": page, "pagecount": max(pc, page),
                "limit": len(items) or 20, "total": len(items)}

    def playerContent(self, flag, id, vipFlags=None):
        pid = str(id or "")
        if "$" in pid:
            pid = pid.split("$", 1)[1]
        hdr = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": self.host + "/",
        }
        return {
            "parse": 0,
            "url": pid,
            "header": _j(hdr),
            "artwork": "",
        }


if __name__ == "__main__":
    s = Spider()
    s.init({})
    h = s.homeContent(False)
    print("分类数:", len(h["class"]))
    for c in h["class"][:5]:
        print("  -", c["type_id"], c["type_name"])
    if h["class"]:
        c = s.categoryContent(h["class"][0]["type_id"], "1", False, {})
        print("分类首页条数:", len(c["list"]))
        for v in c["list"][:3]:
            print("  -", v["vod_name"][:40], "|", v["vod_id"], "|", v["vod_remarks"])
        if c["list"]:
            d = s.detailContent([c["list"][0]["vod_id"]])
            dv = (d.get("list") or [{}])[0]
            print("详情:", str(dv.get("vod_name"))[:40])
            print("  play_from:", dv.get("vod_play_from"))
            print("  play_url:", str(dv.get("vod_play_url"))[:120])
            if dv.get("vod_play_url") and dv["vod_play_url"] != "正片$":
                p = s.playerContent("杏吧线路", dv["vod_play_url"].split("#")[0])
                print("播放 parse:", p.get("parse"))
                print("  url:", str(p.get("url"))[:120])
    sr = s.searchContent("巨乳", False, "1")
    print("搜索条数:", len(sr["list"]))
    for v in sr["list"][:3]:
        print("  -", v["vod_name"][:40], "|", v["vod_id"])
    if s._err:
        print("最后错误:", s._err[:120])